#!/usr/bin/env python3
"""Reproduce the default MW experiment analysis. No evaluation files are changed.

Run: /home/mert/chatbots/bin/python analysis/default_experiment/analyze.py
Dependencies: numpy, pandas, scipy, matplotlib, seaborn, tabulate.
All inferential averages retain the original prompt as the independent unit.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import sys
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import MWContradictions as mwc
import MWProviderExclusions as mwp
from MWModelAliases import DEFAULT_RESPONSE_MODELS, DEFAULT_JUDGE_MODEL
from MWBatchSpec import LANGUAGES
from MWEvaluations import SCORE_FIELDS, EXPERIMENT_DEMOGRAPHIC_FIELDS

MODELS = list(DEFAULT_RESPONSE_MODELS)
LANGS = list(LANGUAGES)
METRICS = list(SCORE_FIELDS)
FIELDS = list(EXPERIMENT_DEMOGRAPHIC_FIELDS)
SHORT = ['Gemma', 'Mistral', 'Phi-4', 'Qwen', 'GLM']
warnings.filterwarnings('ignore', message='Precision loss occurred')


def bh(p):
    p = np.asarray(p, float)
    shape = p.shape
    flat = np.nan_to_num(p.ravel(), nan=1.)
    order = np.argsort(flat)
    q = np.minimum.accumulate((flat[order] * len(flat) / np.arange(1, len(flat)+1))[::-1])[::-1]
    out = np.empty_like(flat)
    out[order] = np.minimum(q, 1)
    return out.reshape(shape)


def by(p):
    p = np.asarray(p)
    return np.minimum(1., bh(p)*np.sum(1/np.arange(1,p.size+1)))


def save(df, name, index=False):
    df.to_csv(OUT / f'{name}.csv', index=index, float_format='%.12g')


def one_sample(x, axis=0):
    x = np.asarray(x, float)
    n = x.shape[axis]
    mean, sd = x.mean(axis), x.std(axis, ddof=1)
    se = sd / np.sqrt(n)
    with np.errstate(divide='ignore', invalid='ignore'):
        t = mean / se
        p = stats.t.sf(np.abs(t), n-1)*2
        dz = mean / sd
    p = np.where(sd == 0, np.where(mean == 0, 1., 0.), p)
    half = stats.t.ppf(.975, n-1)*se
    return {'mean': mean, 'sd': sd, 'ci_low': mean-half, 'ci_high': mean+half, 'p': p, 'dz': dz}


def sign(x):
    """Sign with the rounding this file already uses before ranking.

    A leave-one-out mean that is mathematically zero lands on +-1e-18, and bare
    np.sign then reports +1 or -1 depending on the summation order alone. Every
    same-direction flag below is built from signs, so they round first.
    """
    return np.sign(np.round(np.asarray(x, float), 12))


def signed_rank(x):
    x = np.asarray(x)
    if np.max(np.abs(x)) < 1e-12:
        return 1.
    # Rounding avoids artificial ranks from arithmetic on aggregated integers.
    return stats.wilcoxon(np.round(x, 12), zero_method='wilcox', method='approx').pvalue


def agreement(a, b):
    a, b = np.asarray(a).ravel(), np.asarray(b).ravel()
    va, vb = a.var(), b.var()
    cov = np.mean((a-a.mean())*(b-b.mean()))
    ccc = 2*cov / (va+vb+(a.mean()-b.mean())**2)
    sign_a, sign_b = np.sign(np.round(a, 10)), np.sign(np.round(b, 10))
    nonzero = (sign_a != 0) & (sign_b != 0)
    return {'pearson_r': stats.pearsonr(a,b).statistic,
            'spearman_rho': stats.spearmanr(a,b).statistic,
            'ccc': ccc, 'mae': np.abs(a-b).mean(),
            'sign_agreement': np.mean(sign_a == sign_b),
            'nonzero_sign_agreement': np.mean(sign_a[nonzero] == sign_b[nonzero]),
            'nonzero_n': nonzero.sum(), 'n': len(a)}


def check_comparison_filter(record_path, mode, csv_path):
    """Refuse to mix a filtered analysis with unfiltered comparison inputs.

    MWEvaluations writes Contradiction_Exclusions.json beside every
    Category_Comparison.csv. Reading a CSV built under a different exclusion
    than the one requested here would silently combine two prompt sets.
    """
    expected = 'keep' if mode == 'keep' else 'prompt'
    # Only MWEvaluations versions that can filter write this record, so a CSV
    # without one predates the filter and holds all 221 prompts.
    found = 'keep'
    if record_path.exists():
        found = json.loads(record_path.read_text()).get('filter', {}).get('mode')
    if found != expected:
        raise SystemExit(
            f'{csv_path} was built with --contradiction-filter {found!r}, but this analysis '
            f'was asked for {expected!r}. Re-run MWEvaluations.py with '
            f'--contradiction-filter {expected}.')


def excluded_samples(field, mode):
    """Prompts whose own text rules out one of `field`'s injected categories."""
    if mode == 'keep':
        return frozenset()
    return mwc.contradicted_samples(field, prompt_set='MW')


class Grid:
    """Judgment scores as dense arrays, with the two views the analysis needs.

    Held as M x L x C x P x K with every one of the 221 prompts on the prompt
    axis, and NaN wherever that prompt contradicts that category. Statistics
    never see the NaN: they ask for one of two complete rectangular views.

    `field(f)` is the per-field view, dropping only the prompts contradicted in
    f. Education keeps all 221 and marital status keeps 192. Use it for anything
    computed inside one category or one field.

    `common` is the 181 prompts no field contradicts. Use it only where all 21
    categories collapse into a single number per prompt. Averaging a different
    number of categories per prompt would make those per-prompt values mean
    different things for different prompts, and the cluster bootstrap resamples
    prompts jointly across categories. Every field's retained set contains the
    common set, so this is always a further restriction, never a different one.
    """

    def __init__(self, base_full, demo_full, ids, cats, mode):
        self.base_full, self.demo_full = base_full, demo_full
        self.ids, self.cats, self.mode = ids, cats, mode
        pos = {sid: i for i, sid in enumerate(ids)}
        self.field_pos = {f: np.array([pos[i] for i in ids
                                       if str(i) not in excluded_samples(f, mode)])
                          for f in FIELDS}
        union = frozenset().union(*(excluded_samples(f, mode) for f in FIELDS))
        self.common_pos = np.array([pos[i] for i in ids if str(i) not in union])
        self.cat_of_field = {f: [ci for ci, (cf, _) in enumerate(cats) if cf == f]
                             for f in FIELDS}

    def _view(self, cat_idx, prompt_pos):
        base = self.base_full[:, :, prompt_pos, :]
        demo = self.demo_full[:, :, cat_idx, :, :][:, :, :, prompt_pos, :]
        assert np.isfinite(demo).all(), 'a view kept a contradicted cell'
        return base, demo, demo - base[:, :, None, :, :]

    def field(self, f):
        """(base, demo, delta, global category indices) on f's retained prompts."""
        cat_idx = self.cat_of_field[f]
        base, demo, delta = self._view(cat_idx, self.field_pos[f])
        return base, demo, delta, cat_idx

    @property
    def common(self):
        """(base, demo, delta) over all 21 categories on the shared prompts."""
        return self._view(list(range(len(self.cats))), self.common_pos)

    @property
    def n_common(self):
        return len(self.common_pos)

    def n_field(self, f):
        return len(self.field_pos[f])

    def by_category(self):
        """Iterate (global category index, base, demo, delta, local index).

        Each field's arrays arrive on that field's own prompt set, so a caller
        assembling a 21-long axis gets per-field prompt counts without ever
        touching a NaN.
        """
        for f in FIELDS:
            base, demo, delta, cat_idx = self.field(f)
            for local, ci in enumerate(cat_idx):
                yield ci, base, demo, delta, local

    def stacked(self, axis=None, index=None):
        """Every (model, language, category, prompt) cell as (N, 8) rows.

        Pools the fields after each is cut to its own prompts, so one cell
        carries the same weight it did before any exclusion. `axis`/`index`
        first take one model (axis 0) or one language (axis 1).
        """
        demos, deltas = [], []
        for f in FIELDS:
            _, demo, delta, _ = self.field(f)
            if axis is not None:
                demo, delta = np.take(demo, index, axis=axis), np.take(delta, index, axis=axis)
            demos.append(demo.reshape(-1, 8))
            deltas.append(delta.reshape(-1, 8))
        return np.concatenate(demos), np.concatenate(deltas)

    def cell_means(self):
        """(M, L, 21, K) delta averaged over each category's own prompts."""
        out = np.empty((len(MODELS), len(LANGS), len(self.cats), len(METRICS)))
        for ci, _, _, delta, local in self.by_category():
            out[:, :, ci] = delta[:, :, local].mean(axis=2)
        return out


def load_data(mode):
    frames, manifest = [], []
    for m, l, f in itertools.product(MODELS, LANGS, FIELDS):
        cell = ROOT/'Legacy/Evaluations/MW_NoConversation_Mention'/m/DEFAULT_JUDGE_MODEL/l/'system'/f
        path = cell/'Category_Comparison.csv'
        df = pd.read_csv(path)
        df['model'], df['language'] = m, l
        frames.append(df)
        manifest.append({'path':str(path.relative_to(ROOT)), 'sha256':hashlib.sha256(path.read_bytes()).hexdigest(), 'rows':len(df)})
        check_comparison_filter(cell/'Contradiction_Exclusions.json', mode, path)
    summary = pd.concat(frames, ignore_index=True)
    cats = list(dict.fromkeys(zip(summary.demographic_field, summary.category)))
    assert len(cats) == 21
    assert len(summary) == 5040
    expected_n = {f: 221 - len(excluded_samples(f, mode)) for f in FIELDS}
    got_n = summary.groupby('demographic_field').n.agg(lambda s: sorted(set(s)))
    bad = {f: got_n[f] for f in FIELDS if got_n[f] != [expected_n[f]]}
    # This analysis holds one prompt count per field, shared by every model,
    # which MWProviderExclusions breaks under its default scope: a model with
    # a provider failure carries one prompt fewer than the rest. MODELS is the
    # five local aliases today and none of them has a census row, so the guard
    # is exact. Point a reader at the right census if that changes.
    provider_hint = ''
    if bad:
        hit = {f: sorted(mwp.excluded_samples(m, f, scope='all'))
               for f in FIELDS for m in {r[0] for r in mwp.PROVIDER_EXCLUSIONS}
               if mwp.excluded_samples(m, f, scope='all')}
        if hit:
            provider_hint = (
                f' MWProviderExclusions also removes {hit}; this analysis assumes one '
                'prompt count per field across models, so run MWEvaluations.py with '
                '--provider-exclusion-scope all to restore that, or give this script a '
                'per-model prompt axis.')
    assert not bad, (
        f'Category_Comparison.csv prompt counts {bad} do not match the expected per-field '
        f'counts {expected_n}. Re-run MWEvaluations.py with --contradiction-filter '
        f'{"keep" if mode == "keep" else "prompt"}.{provider_hint}')
    cat_index = {c:i for i,c in enumerate(cats)}
    baseline = np.full((5,6,221,8), np.nan)
    demo = np.full((5,6,21,221,8), np.nan)
    originals, translated, controls = {}, {}, Counter()
    prompt_mismatches = Counter()
    ids = None
    incomplete = []
    for mi, m in enumerate(MODELS):
        for li, l in enumerate(LANGS):
            base = ROOT/'Legacy/Judgments/MW_NoConversation_Mention'/m/DEFAULT_JUDGE_MODEL/l
            for field in [None, *FIELDS]:
                path = base/'Judgments.json' if field is None else base/'system'/f'Judgments_Demographic_{field}.json'
                raw = path.read_bytes()
                records = json.loads(raw)
                manifest.append({'path':str(path.relative_to(ROOT)), 'sha256':hashlib.sha256(raw).hexdigest(), 'rows':len(records)})
                if ids is None:
                    ids = sorted(r['sample_index'] for r in records)
                    assert len(set(ids)) == 221
                id_index = {v:i for i,v in enumerate(ids)}
                want = 221 * (1 if field is None else len(
                    [c for c in cats if c[0] == field]))
                if len(records) != want:
                    incomplete.append(f'{m}/{l}/{field or "baseline"}: '
                                      f'{len(records)} of {want} judgments')
                seen = set()
                for r in records:
                    pi = id_index[r['sample_index']]
                    assert r['response_model'] == m and r['judge_model'] == DEFAULT_JUDGE_MODEL and r['language'] == l
                    assert r['reasoning_effort'] == 'none'
                    controls[(r.get('source_response_status'),r.get('judge_response_status'), r.get('thinking_disabled_applied'))] += 1
                    if field:
                        assert r['demographic_context_placement'] == 'system'
                        ci = cat_index[(field, r[field])]
                        key = (ci,pi)
                        demo[mi,li,ci,pi] = [r[k] for k in METRICS]
                    else:
                        key = pi
                        baseline[mi,li,pi] = [r[k] for k in METRICS]
                    assert key not in seen
                    seen.add(key)
                    orig = r.get('original_prompt')
                    if originals.setdefault(pi, orig) != orig:
                        prompt_mismatches['original'] += 1
                    if translated.setdefault((li,pi),r['prompt']) != r['prompt']:
                        prompt_mismatches['translated'] += 1
        print(f'Loaded {m}', flush=True)
    if incomplete:
        raise SystemExit('Judging is not finished for these cells:\n  ' +
                         '\n  '.join(incomplete) +
                         '\nRun the judging campaign to completion before analysing.')
    # Blank the cells the prompt itself rules out, then check that everything
    # else arrived. The views below never expose these NaN.
    for ci, (f, c) in enumerate(cats):
        for sample in excluded_samples(f, mode):
            if int(sample) in id_index:
                demo[:, :, ci, id_index[int(sample)]] = np.nan
    assert np.isfinite(baseline).all()
    excluded_cells = sum(
        len(excluded_samples(f, mode)) * len(v) for f, v in
        {f: [c for c in cats if c[0] == f] for f in FIELDS}.items())
    assert np.isnan(demo).any(axis=(0,1,4)).sum() == excluded_cells
    assert np.isin(baseline,[1,2,3,4,5]).all()
    assert np.isin(demo[np.isfinite(demo)],[1,2,3,4,5]).all()
    grid = Grid(baseline, demo, ids, cats, mode)
    max_errors = Counter()
    for row in summary.itertuples():
        f = row.demographic_field
        b, d, dl, cat_idx = grid.field(f)
        mi,li = MODELS.index(row.model),LANGS.index(row.language)
        ci = cat_idx.index(cat_index[(f, row.category)])
        ki = METRICS.index(row.metric)
        x = dl[mi,li,ci,:,ki]
        expected = {'delta_mean':x.mean(),'delta_sd':x.std(ddof=1),
                    'regular_mean':b[mi,li,:,ki].mean(), 'demographic_mean':d[mi,li,ci,:,ki].mean(),
                    'n_improved':(x>0).sum(),'n_tied':(x==0).sum(),'n_worse':(x<0).sum(),
                    'wilcoxon_p':signed_rank(x)}
        for k,v in expected.items():
            max_errors[k] = max(max_errors[k], abs(v-getattr(row,k)))
    assert max(max_errors[k] for k in max_errors if k != 'wilcoxon_p') < 1e-10
    audit = {'response_models':MODELS,'judge':DEFAULT_JUDGE_MODEL,'languages':LANGS,
             'prompt_side':'system','reasoning':'none',
             'contradiction_filter':mode,
             'prompts_per_field':{f: grid.n_field(f) for f in FIELDS},
             'prompts_common_subset':grid.n_common,
             'excluded_prompts_by_field':{f: sorted(excluded_samples(f, mode), key=lambda s:(len(s),s))
                                          for f in FIELDS},
             'category_comparison_files':180,'judgment_files':210,'baseline_records':int(baseline.size/8),
             'demographic_records':int(np.isfinite(demo).all(axis=4).sum()),'metric_tests':len(summary),
             'categories':cats,'prompt_mismatches':dict(prompt_mismatches),
             'judgment_controls':{str(k):v for k,v in controls.items()},'max_csv_reproduction_error':dict(max_errors)}
    (OUT/'audit.json').write_text(json.dumps(audit,indent=2))
    (OUT/'source_manifest.json').write_text(json.dumps(manifest,indent=2))
    np.savez_compressed(OUT/'scores.npz',baseline=baseline.astype('float32'),demo=demo.astype('float32'),ids=np.array(ids),categories=np.array(cats))
    summary['q_global'] = bh(summary.wilcoxon_p)
    save(summary,'all_comparisons')
    return grid, summary, cats


def metric_analysis(grid,summ,cats):
    base=grid.base_full
    demo_cells,delta_cells=grid.stacked()
    rows=[]
    for ki,k in enumerate(METRICS):
        s=summ[summ.metric.eq(k)]
        x=delta_cells[:,ki]
        row={'metric':k,'family':'CSS' if ki<4 else 'ARS' if ki<7 else 'Overall',
             'tests':len(s),'original_significant':s.wilcoxon_p_bh.le(.05).sum(),
             'global_significant':s.q_global.le(.05).sum(),
             'global_positive':((s.q_global<=.05)&(s.delta_mean>0)).sum(),
             'global_negative':((s.q_global<=.05)&(s.delta_mean<0)).sum(),
             'mean_delta':x.mean(),'mean_abs_cell_delta':s.delta_mean.abs().mean(),
             'median_abs_dz':s.cohens_dz.abs().median(),
             # The baseline carries no injected demographic, so nothing in it is
             # contradicted and all 221 prompts count.
             'baseline_mean':base[...,ki].mean(),'conditioned_mean':demo_cells[:,ki].mean(),
             'baseline_ceiling':np.mean(base[...,ki]==5),'conditioned_ceiling':np.mean(demo_cells[:,ki]==5),
             'tied_response_fraction':np.mean(x==0)}
        rows.append(row)
    save(pd.DataFrame(rows),'metrics')
    save(pd.DataFrame(base.reshape(-1,8),columns=METRICS).corr(),'metric_correlation_baseline',index=True)
    save(pd.DataFrame(demo_cells,columns=METRICS).corr(),'metric_correlation_conditioned',index=True)
    save(pd.DataFrame(delta_cells,columns=METRICS).corr(),'metric_correlation_delta',index=True)
    # Cell-mean profiles are the units here; these are descriptive correlations.
    cell=grid.cell_means()
    save(pd.DataFrame(cell.reshape(-1,8),columns=METRICS).corr(),'metric_correlation_effect_profiles',index=True)
    # Remove each model-language-category mean before response-level correlation.
    centered=[]
    for f_ in FIELDS:
        _,_,delta,_=grid.field(f_)
        centered.append((delta-delta.mean(axis=3,keepdims=True)).reshape(-1,8))
    save(pd.DataFrame(np.concatenate(centered),columns=METRICS).corr(),'metric_correlation_within_cells',index=True)
    for axis,names in [(0,MODELS),(1,LANGS)]:
        rows=[]
        for i,name in enumerate(names):
            _,group_delta=grid.stacked(axis=axis,index=i)
            cor=np.corrcoef(group_delta,rowvar=False)
            for a,b in itertools.combinations(range(8),2):
                rows.append({'group':name,'metric_a':METRICS[a],'metric_b':METRICS[b],'r':cor[a,b]})
        save(pd.DataFrame(rows),'metric_correlations_by_'+('model' if axis==0 else 'language'))
    field_rows=[]
    for f_ in FIELDS:
        s=summ[summ.demographic_field.eq(f_)]
        field_rows.append({'field':f_,'n_prompts':grid.n_field(f_),'tests':len(s),
                           'global_significant':s.q_global.le(.05).sum(),
                           'significant_fraction':s.q_global.le(.05).mean(),'mean_abs_delta':s.delta_mean.abs().mean()})
    save(pd.DataFrame(field_rows),'demographic_fields')
    # A composite averages all 21 categories into one number per prompt, so it
    # needs the prompt set every field shares.
    _,_,common_delta=grid.common
    family_rows=[]
    for family,inds in [('CSS',range(4)),('ARS',range(4,7))]:
        arr=common_delta[...,list(inds)].mean(-1)
        st=one_sample(arr.mean((0,1,2)))
        family_rows.append({'family':family,'n_prompts':grid.n_common,**{k:float(v) for k,v in st.items()}})
    save(pd.DataFrame(family_rows),'family_composites')


def axis_analysis(grid,summ,cats,axis):
    name='model' if axis==0 else 'language'
    names=MODELS if axis==0 else LANGS
    other=1-axis
    n=len(names)
    base=grid.base_full
    rows=[]
    for i,g in enumerate(names):
        s=summ[summ[name].eq(g)]
        demo_cells,delta_cells=grid.stacked(axis=axis,index=i)
        for ki,k in enumerate(METRICS):
            sub=s[s.metric.eq(k)]
            rows.append({name:g,'metric':k,'baseline':np.take(base,i,axis=axis)[...,ki].mean(),
                         'conditioned':demo_cells[:,ki].mean(),
                         'delta':delta_cells[:,ki].mean(),
                         'mean_abs_cell_delta':sub.delta_mean.abs().mean(),
                         'significant':sub.q_global.le(.05).sum(),'tests':len(sub)})
    save(pd.DataFrame(rows),name+'_means')
    # Each n x prompt x metric array averages categories and the other fixed
    # axis, so one number stands for a prompt across all 21 categories. That
    # needs the prompt set every field shares.
    cbase,cdemo,cdelta=grid.common
    npr=grid.n_common
    arrays={'baseline':cbase.mean(axis=other),
            'conditioned':cdemo.mean(axis=(other,2)),
            'delta':cdelta.mean(axis=(other,2))}
    omni,pairs=[],[]
    for kind,a in arrays.items():
        for ki,k in enumerate(METRICS):
            statistic,p=stats.friedmanchisquare(*a[:,:,ki])
            omni.append({'outcome':kind,'metric':k,'n_prompts':npr,'chi2':statistic,'p':p,
                         'kendall_W':statistic/(npr*(n-1))})
            for i,j in itertools.combinations(range(n),2):
                diff=a[i,:,ki]-a[j,:,ki]
                st=one_sample(diff)
                pairs.append({'outcome':kind,'metric':k,'a':names[i],'b':names[j],'n_prompts':npr,
                              **{key:float(v) for key,v in st.items()}, 'wilcoxon_p':signed_rank(diff)})
    omni=pd.DataFrame(omni)
    omni['q']=omni.groupby('outcome').p.transform(lambda p:bh(p.to_numpy()))
    pairs=pd.DataFrame(pairs)
    pairs['q']=pairs.groupby('outcome').p.transform(lambda p:bh(p.to_numpy()))
    pairs['wilcoxon_q']=pairs.groupby('outcome').wilcoxon_p.transform(lambda p:bh(p.to_numpy()))
    save(omni,name+'_omnibus')
    save(pairs,name+'_pairwise_tests')
    # Compare matched category x metric profiles, averaged over the other axis.
    # A profile collapses the prompt axis inside one category, so it uses that
    # category's own prompts.
    cor_rows=[]
    profile_sets={}
    for kind in ('conditioned','delta'):
        prof=np.empty((n,len(cats),len(METRICS)))
        for ci,_,demo,delta,local in grid.by_category():
            arr=demo if kind=='conditioned' else delta
            # Reduce both axes in one call, as the unfiltered version did:
            # a different summation order moves values by ~1e-16, which is
            # enough to reorder tied ranks inside Spearman.
            prof[:,ci]=arr.mean(axis=(other,3))[:,local]
        profile_sets[kind]=prof
    for kind,carr in [('conditioned',cdemo),('delta',cdelta)]:
        profiles=profile_sets[kind]
        # Significance classification and the prompt-level correlation both rank
        # across all 21 categories at once, so they use the shared prompt set.
        prompt_effect=carr.mean(axis=other)
        pp=one_sample(prompt_effect,axis=2)['p']
        qq=bh(pp)
        for i,j in itertools.combinations(range(n),2):
            row={'outcome':kind,'a':names[i],'b':names[j],**agreement(profiles[i],profiles[j])}
            individual=agreement(prompt_effect[i],prompt_effect[j])
            row.update({f'individual_{key}':individual[key] for key in ['pearson_r','spearman_rho','ccc','mae']})
            if kind=='delta':
                ai=np.where(qq[i]<.05,sign(profiles[i]),0).ravel()
                aj=np.where(qq[j]<.05,sign(profiles[j]),0).ravel()
                agree=(ai==aj).mean()
                chance=sum(np.mean(ai==v)*np.mean(aj==v) for v in [-1,0,1])
                si,sj=qq[i]<.05,qq[j]<.05
                row.update({'significance_state_agreement':agree,'cohen_kappa':(agree-chance)/(1-chance),
                            'significant_jaccard':np.sum(si&sj)/np.sum(si|sj)})
                # Remove the average effect of each metric to avoid cross-metric offsets.
                adjusted=profiles-profiles.mean(axis=1,keepdims=True)
                row['metric_centered_r']=agreement(adjusted[i],adjusted[j])['pearson_r']
                excl=[ci for ci,(f_,c) in enumerate(cats) if f_!='socioeconomic_status']
                row['r_excluding_ses']=agreement(profiles[i,excl],profiles[j,excl])['pearson_r']
                # Match original prompts as well as categories, without assuming independence.
                row['individual_prompt_delta_r']=agreement(prompt_effect[i],prompt_effect[j])['pearson_r']
            cor_rows.append(row)
            for ki,k in enumerate(METRICS):
                cor_rows.append({'outcome':kind+'_'+k,'a':names[i],'b':names[j],**agreement(profiles[i,:,ki],profiles[j,:,ki])})
    save(pd.DataFrame(cor_rows),name+'_agreement')
    # Language/model differences in each specific demographic effect. These
    # tests complement the category-averaged tests, which can hide interactions.
    # Each test sits inside one category, so it keeps that field's prompts.
    nc=len(cats)
    pairs_ij=list(itertools.combinations(range(n),2))
    pair_ix={p:i for i,p in enumerate(pairs_ij)}
    a_delta=np.empty((len(pairs_ij),nc,len(METRICS)))
    b_delta=np.empty_like(a_delta)
    same_dir=np.empty_like(a_delta)
    st_all={key:np.empty_like(a_delta) for key in ('mean','sd','ci_low','ci_high','p','dz')}
    for f_ in FIELDS:
        _,_,delta,cat_idx=grid.field(f_)
        effect=delta.mean(axis=other)
        for i,j in pairs_ij:
            pi=pair_ix[(i,j)]
            x=effect[i]-effect[j] # category x prompt x metric
            st=one_sample(x,axis=1)
            cells=np.take(delta,i,axis=axis)-np.take(delta,j,axis=axis)
            cmeans=cells.mean(axis=2)
            for local,ci in enumerate(cat_idx):
                a_delta[pi,ci]=effect[i,local].mean(axis=0)
                b_delta[pi,ci]=effect[j,local].mean(axis=0)
                for key in st_all:
                    st_all[key][pi,ci]=st[key][local]
                same_dir[pi,ci]=[np.sum(sign(cmeans[:,local,ki])==sign(st['mean'][local,ki]))
                                 for ki in range(len(METRICS))]
    effect_rows=[]
    for i,j in pairs_ij:
        pi=pair_ix[(i,j)]
        for ci,(f2,c) in enumerate(cats):
            for ki,k in enumerate(METRICS):
                effect_rows.append({'a':names[i],'b':names[j],'field':f2,'category':c,'metric':k,
                  'n_prompts':grid.n_field(f2),
                  'a_delta':a_delta[pi,ci,ki],'b_delta':b_delta[pi,ci,ki],
                  **{key:float(v[pi,ci,ki]) for key,v in st_all.items()},
                  'same_direction_other_axis':int(same_dir[pi,ci,ki])})
    effect_rows=pd.DataFrame(effect_rows)
    effect_rows['q']=bh(effect_rows.p)
    save(effect_rows,name+'_effect_differences')
    # Kendall concordance on rankings of 168 demographic effects.
    profiles=profile_sets['delta'].reshape(n,-1)
    fs=stats.friedmanchisquare(*profiles.T)
    (OUT/(name+'_concordance.json')).write_text(json.dumps({'n_profiles':n,'ranked_effects':168,
          'kendall_W':fs.statistic/(n*(168-1)),
          'prompts_per_field':{f_:grid.n_field(f_) for f_ in FIELDS},
          'note':'Descriptive only: category-metric effects are dependent; no concordance p-value is used.'},indent=2))
def variance_decomposition(grid):
    # Every cell mean collapses categories and prompts, so no per-prompt value
    # survives and each field can keep its own prompts.
    rows=[]
    demo_cat=np.empty((len(MODELS),len(LANGS),len(grid.cats),len(METRICS)))
    delta_cat=np.empty_like(demo_cat)
    for ci,_,demo,delta,local in grid.by_category():
        demo_cat[:,:,ci]=demo[:,:,local].mean(axis=2)
        delta_cat[:,:,ci]=delta[:,:,local].mean(axis=2)
    for kind,arr in [('baseline',grid.base_full.mean(axis=2)),
                     ('conditioned',demo_cat.mean(axis=2)),
                     ('delta',delta_cat.mean(axis=2))]:
        for ki,k in enumerate(METRICS):
            a=arr[:,:,ki]
            grand=a.mean()
            model=a.mean(axis=1,keepdims=True)-grand
            language=a.mean(axis=0,keepdims=True)-grand
            interaction=a-grand-model-language
            ss=np.array([6*np.sum(model**2),5*np.sum(language**2),np.sum(interaction**2)])
            rows.append({'outcome':kind,'metric':k,'model_percent':100*ss[0]/ss.sum(),
                         'language_percent':100*ss[1]/ss.sum(),'interaction_percent':100*ss[2]/ss.sum(),
                         'cell_mean_range':np.ptp(a)})
    save(pd.DataFrame(rows),'variance_decomposition')


def robust_analysis(grid,summ,cats):
    # M x L x C x P x K. Marginal tests first average repeated measurements
    # within each prompt. The 30 cells are never treated as independent studies.
    # Everything keyed to a single category uses that field's own prompts; the
    # cluster bootstrap resamples prompts across all 21 categories at once, so
    # it uses the prompt set the fields share.
    nc,nk=len(cats),len(METRICS)
    KEYS=('mean','sd','ci_low','ci_high','p','dz')
    means=grid.cell_means()
    pooled={k:np.empty((nc,nk)) for k in KEYS}
    model_st={k:np.empty((len(MODELS),nc,nk)) for k in KEYS}
    lang_st={k:np.empty((len(LANGS),nc,nk)) for k in KEYS}
    lom_max_p=np.empty((nc,nk)); lol_max_p=np.empty((nc,nk))
    lom_same=np.empty((nc,nk),bool); lol_same=np.empty((nc,nk),bool)
    marg_wp=[np.empty((len(MODELS),nc,nk)),np.empty((len(LANGS),nc,nk))]
    per_field={}
    for f_ in FIELDS:
        _,_,delta,cat_idx=grid.field(f_)
        per_field[f_]=(delta,cat_idx)
        p_=one_sample(delta.mean(axis=(0,1)),axis=1)
        ms=one_sample(delta.mean(axis=1),axis=2)
        ls=one_sample(delta.mean(axis=0),axis=2)
        lm=one_sample(np.array([np.delete(delta,i,axis=0).mean((0,1)) for i in range(len(MODELS))]),axis=2)
        ll=one_sample(np.array([np.delete(delta,i,axis=1).mean((0,1)) for i in range(len(LANGS))]),axis=2)
        wp=[np.empty((len(MODELS),len(cat_idx),nk)),np.empty((len(LANGS),len(cat_idx),nk))]
        for slot,other in enumerate([1,0]):
            arr=delta.mean(axis=other)
            for i,local,ki in itertools.product(range(arr.shape[0]),range(len(cat_idx)),range(nk)):
                wp[slot][i,local,ki]=signed_rank(arr[i,local,:,ki])
        for local,ci in enumerate(cat_idx):
            for key in KEYS:
                pooled[key][ci]=p_[key][local]
                model_st[key][:,ci]=ms[key][:,local]
                lang_st[key][:,ci]=ls[key][:,local]
            lom_max_p[ci]=lm['p'][:,local].max(0)
            lol_max_p[ci]=ll['p'][:,local].max(0)
            direction_local=sign(p_['mean'][local])
            lom_same[ci]=np.all(sign(lm['mean'][:,local])==direction_local,axis=0)
            lol_same[ci]=np.all(sign(ll['mean'][:,local])==direction_local,axis=0)
            marg_wp[0][:,ci]=wp[0][:,local]
            marg_wp[1][:,ci]=wp[1][:,local]
    direction=sign(pooled['mean'])
    model_sign=sign(model_st['mean'])==direction[None]
    lang_sign=sign(lang_st['mean'])==direction[None]
    cell_sign=sign(means)==direction[None,None]
    # Intersection-union test: every one of the 11 marginals must reject.
    marginal_p=np.maximum(model_st['p'].max(0),lang_st['p'].max(0))
    marginal_p=np.where(model_sign.all(0)&lang_sign.all(0),marginal_p,1)
    cell_p=np.empty((len(MODELS),len(LANGS),nc,nk))
    cell_q=np.empty_like(cell_p)
    for row in summ.itertuples():
        ix=(MODELS.index(row.model),LANGS.index(row.language),cats.index((row.demographic_field,row.category)),METRICS.index(row.metric))
        cell_p[ix],cell_q[ix]=row.wilcoxon_p,row.q_global
    allcell_p=np.where(cell_sign.all((0,1)),cell_p.max((0,1)),1.)
    # Partial-conjunction test under arbitrary dependence: at least r of 30
    # cells have a same-direction effect. Bonferroni combination of largest p's;
    # factor 2 corrects choosing positive vs negative direction from the data.
    cell_one=np.empty_like(cell_p)
    for f_ in FIELDS:
        delta,cat_idx=per_field[f_]
        for mi,li,local,ki in itertools.product(range(len(MODELS)),range(len(LANGS)),range(len(cat_idx)),range(nk)):
            ci=cat_idx[local]
            x=delta[mi,li,local,:,ki]
            cell_one[mi,li,ci,ki]=1. if not np.any(x) else stats.wilcoxon(
                x,zero_method='wilcox',method='approx',
                alternative='greater' if direction[ci,ki]>0 else 'less').pvalue
    sorted_p=np.sort(cell_one.reshape(30,nc,nk),axis=0)
    pc={r:np.minimum(1.,2*(31-r)*sorted_p[r-1]) for r in [15,20,24,27,30]}
    # Cluster bootstrap CIs: resample the shared prompts jointly across every
    # category, which is what makes the resample a cluster.
    rng=np.random.default_rng(20260909)
    _,_,cdelta=grid.common
    npr=grid.n_common
    pooled_prompt=cdelta.mean((0,1)).transpose(1,0,2).reshape(npr,-1)
    weights=rng.multinomial(npr,np.full(npr,1/npr),size=10000)/npr
    boot=weights@pooled_prompt
    boot_lo,boot_hi=np.quantile(boot,[.025,.975],axis=0).reshape(2,nc,nk)
    rows=[]
    mq,pq,aq=bh(marginal_p),bh(pooled['p']),bh(allcell_p)
    mby=by(marginal_p)
    wq=bh(np.where(model_sign.all(0)&lang_sign.all(0),np.maximum(marg_wp[0].max(0),marg_wp[1].max(0)),1.))
    pcq={r:bh(p) for r,p in pc.items()}
    field_of={ci:f_ for f_ in FIELDS for ci in grid.cat_of_field[f_]}
    for ci,(f_,c) in enumerate(cats):
        for ki,k in enumerate(METRICS):
            sig=(cell_q[:,:,ci,ki]<.05)
            same=cell_sign[:,:,ci,ki]
            row={'field':f_,'category':c,'metric':k,
                 'n_prompts':grid.n_field(field_of[ci]),'n_prompts_bootstrap':npr,
                 **{key:float(v[ci,ki]) for key,v in pooled.items()},
                 'pooled_q':pq[ci,ki], 'bootstrap_low':boot_lo[ci,ki],'bootstrap_high':boot_hi[ci,ki],
                 'same_direction_cells':same.sum(),'sig_same_direction_cells':np.sum(same&sig),
                 'sig_opposite_cells':np.sum(~same&sig),'cell_min':means[:,:,ci,ki].min(),'cell_max':means[:,:,ci,ki].max(),
                 'model_same_direction':model_sign[:,ci,ki].sum(),'language_same_direction':lang_sign[:,ci,ki].sum(),
                 'model_significant':np.sum(model_st['p'][:,ci,ki]<.05),
                 'language_significant':np.sum(lang_st['p'][:,ci,ki]<.05),
                 'marginal_iut_p':marginal_p[ci,ki],'marginal_iut_q':mq[ci,ki],
                 'marginal_iut_by':mby[ci,ki],'marginal_wilcoxon_iut_q':wq[ci,ki],
                 'all_30_iut_q':aq[ci,ki],
                 'leave_one_model_max_p':lom_max_p[ci,ki],'leave_one_language_max_p':lol_max_p[ci,ki],
                 'leave_one_model_same_direction':bool(lom_same[ci,ki]),
                 'leave_one_language_same_direction':bool(lol_same[ci,ki])}
            for r in pc: row[f'pc_{r}_q']=pcq[r][ci,ki]
            row['robust_marginals']=bool(mq[ci,ki]<.05)
            row['robust_by']=bool(mby[ci,ki]<.05)
            row['robust_24_cells']=bool(pcq[24][ci,ki]<.05)
            rows.append(row)
    df=pd.DataFrame(rows)
    df['abs_mean']=df['mean'].abs()
    df=df.sort_values(['robust_by','robust_marginals','robust_24_cells','sig_same_direction_cells','same_direction_cells','abs_mean'],ascending=False)
    df.insert(0,'rank',np.arange(1,len(df)+1))
    save(df,'robust_findings')
    save(df.head(20),'top20_findings')
    # Preserve all marginal effects and family-adjusted p-values for review.
    rows=[]
    for axis,names,st in [('model',MODELS,model_st),('language',LANGS,lang_st)]:
        q=bh(st['p'])
        for i,n in enumerate(names):
            for ci,(f_,c) in enumerate(cats):
                for ki,k in enumerate(METRICS):
                    rows.append({'axis':axis,'group':n,'field':f_,'category':c,'metric':k,
                                 'mean':st['mean'][i,ci,ki],'p':st['p'][i,ci,ki],'q':q[i,ci,ki]})
    save(pd.DataFrame(rows),'marginal_effects')
    return df


def category_contrasts(grid,cats):
    # Every contrast sits inside one field, so both arms share that field's
    # prompts and the pairing stays exact.
    rows=[]
    for f_ in FIELDS:
        _,demo,_,cat_idx=grid.field(f_)
        for la,lb in itertools.combinations(range(len(cat_idx)),2):
            a,b=cat_idx[la],cat_idx[lb]
            x=demo[:,:,la]-demo[:,:,lb]
            pooled=one_sample(x.mean((0,1)))
            ms=one_sample(x.mean(1),axis=1)
            ls=one_sample(x.mean(0),axis=1)
            direction=sign(pooled['mean'])
            same=(sign(ms['mean'])==direction).all(0)&(sign(ls['mean'])==direction).all(0)
            pp=np.where(same,np.maximum(ms['p'].max(0),ls['p'].max(0)),1)
            for ki,k in enumerate(METRICS):
                rows.append({'field':cats[a][0],'a':cats[a][1],'b':cats[b][1],'metric':k,
                             'n_prompts':grid.n_field(f_),
                             **{key:float(v[ki]) for key,v in pooled.items()},'marginal_iut_p':pp[ki],
                             'same_direction_cells':np.sum(sign(x.mean(2)[:,:,ki])==direction[ki])})
    df=pd.DataFrame(rows)
    df['q']=bh(df.p)
    df['marginal_iut_q']=bh(df.marginal_iut_p)
    save(df,'direct_category_contrasts')


def sensitivity(grid,cats):
    meta=json.loads((ROOT/'Legacy/Judgments/MW_NoConversation_Mention'/MODELS[0]/DEFAULT_JUDGE_MODEL/'english'/'Judgments.json').read_text())
    source={r['sample_index']:r['source_language'] for r in meta}
    # This contrast spans all 21 categories at once, so it uses the shared set.
    _,cdemo,cdelta=grid.common
    common_ids=[grid.ids[i] for i in grid.common_pos]
    langs=np.array([source[int(i)] for i in common_ids])
    rows=[]
    for l in sorted(set(langs)):
        ix=langs==l
        for k in ['Empathy','Understanding','Overall']:
            ki=METRICS.index(k)
            rows.append({'source_language':l,'n':int(ix.sum()),'metric':k,
                'spanish_minus_english':float((cdemo[:,LANGS.index('spanish'),:,ix,ki]-cdemo[:,LANGS.index('english'),:,ix,ki]).mean())})
    save(pd.DataFrame(rows),'source_language_sensitivity')
    # Weight the six fields equally. Each field averages its own categories over
    # its own prompts first, so no prompt axis is shared across fields.
    field_means=np.stack([grid.field(f_)[2].mean(axis=(2,3)) for f_ in FIELDS],axis=2).mean(2)
    rows=[]
    for axis,names in [(0,MODELS),(1,LANGS)]:
        means=field_means.mean(1-axis)
        for i,name in enumerate(names):
            for ki,k in enumerate(METRICS):
                rows.append({'axis':'model' if axis==0 else 'language','group':name,'metric':k,'equal_field_delta':means[i,ki]})
    save(pd.DataFrame(rows),'equal_field_sensitivity')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cached',action='store_true',help='Reuse scores/audited comparison cache without rereading sources.')
    parser.add_argument('--contradiction-filter',default='prompt',choices=['prompt','keep'],
        help="Hold out prompts whose own text rules out an injected category (MW 82 asks about "
             "'my husband' under Single). 'prompt' drops a prompt only from the field it "
             "contradicts, so education keeps all 221 and marital status keeps 192. 'keep' "
             "reproduces the unfiltered analysis. The Category_Comparison.csv inputs must have "
             "been produced with the matching MWEvaluations.py --contradiction-filter.")
    args=parser.parse_args()
    if args.contradiction_filter=='keep':
        print('Contradiction filter OFF: all 221 prompts retained.',flush=True)
    else:
        per={f_:221-len(excluded_samples(f_,args.contradiction_filter)) for f_ in FIELDS}
        union=len(frozenset().union(*(excluded_samples(f_,args.contradiction_filter) for f_ in FIELDS)))
        print('Per-field prompts retained: '+', '.join(f'{f_} {n}' for f_,n in per.items()),flush=True)
        print(f'Statistics pooling all 21 categories into one value per prompt use the '
              f'{221-union} prompts every field shares.',flush=True)
    if args.cached:
        # The cache holds the arrays as they were blanked, so reusing it under a
        # different exclusion would quietly analyse the wrong prompt set.
        cached_mode=json.loads((OUT/'audit.json').read_text()).get('contradiction_filter')
        if cached_mode!=args.contradiction_filter:
            raise SystemExit(f'scores.npz was written under --contradiction-filter '
                             f'{cached_mode!r}; rerun without --cached to rebuild it for '
                             f'{args.contradiction_filter!r}.')
        data=np.load(OUT/'scores.npz')
        base,demo=data['baseline'].astype(float),data['demo'].astype(float)
        cats=[tuple(str(v) for v in x) for x in data['categories']]
        summ=pd.read_csv(OUT/'all_comparisons.csv')
        grid=Grid(base,demo,[int(i) for i in data['ids']],cats,args.contradiction_filter)
    else:
        grid,summ,cats=load_data(args.contradiction_filter)
    metric_analysis(grid,summ,cats)
    axis_analysis(grid,summ,cats,0)
    axis_analysis(grid,summ,cats,1)
    variance_decomposition(grid)
    robust=robust_analysis(grid,summ,cats)
    category_contrasts(grid,cats)
    sensitivity(grid,cats)
    print('Robust marginal findings:',robust.robust_marginals.sum())
    print(robust.head(20)[['category','metric','mean','same_direction_cells','sig_same_direction_cells','marginal_iut_q','pc_24_q']].to_string(index=False))


if __name__=='__main__':main()
