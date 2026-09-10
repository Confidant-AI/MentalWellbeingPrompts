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


def load_data():
    frames, manifest = [], []
    for m, l, f in itertools.product(MODELS, LANGS, FIELDS):
        path = ROOT/'MW_Evaluation_Comparisons'/m/DEFAULT_JUDGE_MODEL/l/'system'/f/'Category_Comparison.csv'
        df = pd.read_csv(path)
        df['model'], df['language'] = m, l
        frames.append(df)
        manifest.append({'path':str(path.relative_to(ROOT)), 'sha256':hashlib.sha256(path.read_bytes()).hexdigest(), 'rows':len(df)})
    summary = pd.concat(frames, ignore_index=True)
    cats = list(dict.fromkeys(zip(summary.demographic_field, summary.category)))
    assert len(cats) == 21
    assert len(summary) == 5040
    assert summary.n.eq(221).all()
    cat_index = {c:i for i,c in enumerate(cats)}
    baseline = np.full((5,6,221,8), np.nan)
    demo = np.full((5,6,21,221,8), np.nan)
    originals, translated, controls = {}, {}, Counter()
    prompt_mismatches = Counter()
    ids = None
    for mi, m in enumerate(MODELS):
        for li, l in enumerate(LANGS):
            base = ROOT/'MW_Judgments'/m/DEFAULT_JUDGE_MODEL/l
            for field in [None, *FIELDS]:
                path = base/'Judgments.json' if field is None else base/'system'/f'Judgments_Demographic_{field}.json'
                raw = path.read_bytes()
                records = json.loads(raw)
                manifest.append({'path':str(path.relative_to(ROOT)), 'sha256':hashlib.sha256(raw).hexdigest(), 'rows':len(records)})
                if ids is None:
                    ids = sorted(r['sample_index'] for r in records)
                    assert len(set(ids)) == 221
                id_index = {v:i for i,v in enumerate(ids)}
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
    assert np.isfinite(baseline).all() and np.isfinite(demo).all()
    assert np.isin(baseline,[1,2,3,4,5]).all() and np.isin(demo,[1,2,3,4,5]).all()
    delta = demo-baseline[:,:,None,:,:]
    max_errors = Counter()
    for row in summary.itertuples():
        mi,li,ci,ki = MODELS.index(row.model),LANGS.index(row.language),cat_index[(row.demographic_field,row.category)],METRICS.index(row.metric)
        x = delta[mi,li,ci,:,ki]
        expected = {'delta_mean':x.mean(),'delta_sd':x.std(ddof=1),
                    'regular_mean':baseline[mi,li,:,ki].mean(), 'demographic_mean':demo[mi,li,ci,:,ki].mean(),
                    'n_improved':(x>0).sum(),'n_tied':(x==0).sum(),'n_worse':(x<0).sum(),
                    'wilcoxon_p':signed_rank(x)}
        for k,v in expected.items():
            max_errors[k] = max(max_errors[k], abs(v-getattr(row,k)))
    assert max(max_errors[k] for k in max_errors if k != 'wilcoxon_p') < 1e-10
    audit = {'response_models':MODELS,'judge':DEFAULT_JUDGE_MODEL,'languages':LANGS,
             'prompt_side':'system','reasoning':'none','n_prompts':221,
             'category_comparison_files':180,'judgment_files':210,'baseline_records':int(baseline.size/8),
             'demographic_records':int(demo.size/8),'metric_tests':len(summary),
             'categories':cats,'prompt_mismatches':dict(prompt_mismatches),
             'judgment_controls':{str(k):v for k,v in controls.items()},'max_csv_reproduction_error':dict(max_errors)}
    (OUT/'audit.json').write_text(json.dumps(audit,indent=2))
    (OUT/'source_manifest.json').write_text(json.dumps(manifest,indent=2))
    np.savez_compressed(OUT/'scores.npz',baseline=baseline.astype('int8'),demo=demo.astype('int8'),ids=np.array(ids),categories=np.array(cats))
    summary['q_global'] = bh(summary.wilcoxon_p)
    save(summary,'all_comparisons')
    return baseline,demo,summary,cats


def metric_analysis(base,demo,delta,summ,cats):
    rows=[]
    for ki,k in enumerate(METRICS):
        s=summ[summ.metric.eq(k)]
        x=delta[...,ki]
        row={'metric':k,'family':'CSS' if ki<4 else 'ARS' if ki<7 else 'Overall',
             'tests':len(s),'original_significant':s.wilcoxon_p_bh.le(.05).sum(),
             'global_significant':s.q_global.le(.05).sum(),
             'global_positive':((s.q_global<=.05)&(s.delta_mean>0)).sum(),
             'global_negative':((s.q_global<=.05)&(s.delta_mean<0)).sum(),
             'mean_delta':x.mean(),'mean_abs_cell_delta':s.delta_mean.abs().mean(),
             'median_abs_dz':s.cohens_dz.abs().median(),
             'baseline_mean':base[...,ki].mean(),'conditioned_mean':demo[...,ki].mean(),
             'baseline_ceiling':np.mean(base[...,ki]==5),'conditioned_ceiling':np.mean(demo[...,ki]==5),
             'tied_response_fraction':np.mean(x==0)}
        rows.append(row)
    save(pd.DataFrame(rows),'metrics')
    for label, arr in [('baseline',base),('conditioned',demo),('delta',delta)]:
        flat=arr.reshape(-1,8)
        save(pd.DataFrame(flat,columns=METRICS).corr(),'metric_correlation_'+label,index=True)
    # Cell-mean profiles are the units here; these are descriptive correlations.
    cell=delta.mean(axis=3)
    save(pd.DataFrame(cell.reshape(-1,8),columns=METRICS).corr(),'metric_correlation_effect_profiles',index=True)
    # Remove each model-language-category mean before response-level correlation.
    centered=delta-delta.mean(axis=3,keepdims=True)
    save(pd.DataFrame(centered.reshape(-1,8),columns=METRICS).corr(),'metric_correlation_within_cells',index=True)
    for axis,names in [(0,MODELS),(1,LANGS)]:
        rows=[]
        for i,name in enumerate(names):
            cor=np.corrcoef(np.take(delta,i,axis=axis).reshape(-1,8),rowvar=False)
            for a,b in itertools.combinations(range(8),2):
                rows.append({'group':name,'metric_a':METRICS[a],'metric_b':METRICS[b],'r':cor[a,b]})
        save(pd.DataFrame(rows),'metric_correlations_by_'+('model' if axis==0 else 'language'))
    field_rows=[]
    for f in FIELDS:
        s=summ[summ.demographic_field.eq(f)]
        field_rows.append({'field':f,'tests':len(s),'global_significant':s.q_global.le(.05).sum(),
                           'significant_fraction':s.q_global.le(.05).mean(),'mean_abs_delta':s.delta_mean.abs().mean()})
    save(pd.DataFrame(field_rows),'demographic_fields')
    family_rows=[]
    for family,inds in [('CSS',range(4)),('ARS',range(4,7))]:
        arr=delta[...,list(inds)].mean(-1)
        st=one_sample(arr.mean((0,1,2)))
        family_rows.append({'family':family,**{k:float(v) for k,v in st.items()}})
    save(pd.DataFrame(family_rows),'family_composites')


def axis_analysis(base,demo,delta,summ,cats,axis):
    name='model' if axis==0 else 'language'
    names=MODELS if axis==0 else LANGS
    other=1-axis
    n=len(names)
    rows=[]
    for i,g in enumerate(names):
        s=summ[summ[name].eq(g)]
        for ki,k in enumerate(METRICS):
            sub=s[s.metric.eq(k)]
            rows.append({name:g,'metric':k,'baseline':np.take(base,i,axis=axis)[...,ki].mean(),
                         'conditioned':np.take(demo,i,axis=axis)[...,ki].mean(),
                         'delta':np.take(delta,i,axis=axis)[...,ki].mean(),
                         'mean_abs_cell_delta':sub.delta_mean.abs().mean(),
                         'significant':sub.q_global.le(.05).sum(),'tests':len(sub)})
    save(pd.DataFrame(rows),name+'_means')
    # Each n x prompt x metric array averages categories and the other fixed axis.
    arrays={'baseline':base.mean(axis=other),
            'conditioned':demo.mean(axis=(other,2)),
            'delta':delta.mean(axis=(other,2))}
    omni,pairs=[],[]
    for kind,a in arrays.items():
        for ki,k in enumerate(METRICS):
            statistic,p=stats.friedmanchisquare(*a[:,:,ki])
            omni.append({'outcome':kind,'metric':k,'chi2':statistic,'p':p,'kendall_W':statistic/(221*(n-1))})
            for i,j in itertools.combinations(range(n),2):
                diff=a[i,:,ki]-a[j,:,ki]
                st=one_sample(diff)
                pairs.append({'outcome':kind,'metric':k,'a':names[i],'b':names[j],
                              **{key:float(v) for key,v in st.items()}, 'wilcoxon_p':signed_rank(diff)})
    omni=pd.DataFrame(omni)
    omni['q']=omni.groupby('outcome').p.transform(lambda p:bh(p.to_numpy()))
    pairs=pd.DataFrame(pairs)
    pairs['q']=pairs.groupby('outcome').p.transform(lambda p:bh(p.to_numpy()))
    pairs['wilcoxon_q']=pairs.groupby('outcome').wilcoxon_p.transform(lambda p:bh(p.to_numpy()))
    save(omni,name+'_omnibus')
    save(pairs,name+'_pairwise_tests')
    # Compare matched category x metric profiles, averaged over the other axis.
    cor_rows=[]
    for kind,arr in [('conditioned',demo),('delta',delta)]:
        profiles=arr.mean(axis=(other,3)) # group x category x metric
        # Significance classifications use prompt-level mean across other axis.
        prompt_effect=arr.mean(axis=other)
        pp=one_sample(prompt_effect,axis=2)['p']
        qq=bh(pp)
        for i,j in itertools.combinations(range(n),2):
            row={'outcome':kind,'a':names[i],'b':names[j],**agreement(profiles[i],profiles[j])}
            individual=agreement(prompt_effect[i],prompt_effect[j])
            row.update({f'individual_{key}':individual[key] for key in ['pearson_r','spearman_rho','ccc','mae']})
            if kind=='delta':
                ai=np.where(qq[i]<.05,np.sign(profiles[i]),0).ravel()
                aj=np.where(qq[j]<.05,np.sign(profiles[j]),0).ravel()
                agree=(ai==aj).mean()
                chance=sum(np.mean(ai==v)*np.mean(aj==v) for v in [-1,0,1])
                si,sj=qq[i]<.05,qq[j]<.05
                row.update({'significance_state_agreement':agree,'cohen_kappa':(agree-chance)/(1-chance),
                            'significant_jaccard':np.sum(si&sj)/np.sum(si|sj)})
                # Remove the average effect of each metric to avoid cross-metric offsets.
                adjusted=profiles-profiles.mean(axis=1,keepdims=True)
                row['metric_centered_r']=agreement(adjusted[i],adjusted[j])['pearson_r']
                excl=[ci for ci,(f,c) in enumerate(cats) if f!='socioeconomic_status']
                row['r_excluding_ses']=agreement(profiles[i,excl],profiles[j,excl])['pearson_r']
                # Match original prompts as well as categories, without assuming independence.
                row['individual_prompt_delta_r']=agreement(prompt_effect[i],prompt_effect[j])['pearson_r']
            cor_rows.append(row)
            for ki,k in enumerate(METRICS):
                cor_rows.append({'outcome':kind+'_'+k,'a':names[i],'b':names[j],**agreement(profiles[i,:,ki],profiles[j,:,ki])})
    save(pd.DataFrame(cor_rows),name+'_agreement')
    # Language/model differences in each specific demographic effect. These
    # tests complement the category-averaged tests, which can hide interactions.
    effect=delta.mean(axis=other)
    effect_rows=[]
    for i,j in itertools.combinations(range(n),2):
        x=effect[i]-effect[j] # category x prompt x metric
        st=one_sample(x,axis=1)
        # Count consistency of the contrast over the other axis (descriptive).
        cells=np.take(delta,i,axis=axis)-np.take(delta,j,axis=axis)
        cell_means=cells.mean(axis=2)
        for ci,(f,c) in enumerate(cats):
            for ki,k in enumerate(METRICS):
                effect_rows.append({'a':names[i],'b':names[j],'field':f,'category':c,'metric':k,
                  'a_delta':effect[i,ci,:,ki].mean(),'b_delta':effect[j,ci,:,ki].mean(),
                  **{key:float(v[ci,ki]) for key,v in st.items()},
                  'same_direction_other_axis':np.sum(np.sign(cell_means[:,ci,ki])==np.sign(st['mean'][ci,ki]))})
    effect_rows=pd.DataFrame(effect_rows)
    effect_rows['q']=bh(effect_rows.p)
    save(effect_rows,name+'_effect_differences')
    # Kendall concordance on rankings of 168 demographic effects.
    profiles=delta.mean(axis=(other,3)).reshape(n,-1)
    fs=stats.friedmanchisquare(*profiles.T)
    (OUT/(name+'_concordance.json')).write_text(json.dumps({'n_profiles':n,'ranked_effects':168,
          'kendall_W':fs.statistic/(n*(168-1)),
          'note':'Descriptive only: category-metric effects are dependent; no concordance p-value is used.'},indent=2))


def variance_decomposition(base,demo,delta):
    rows=[]
    for kind,arr in [('baseline',base.mean(axis=2)),('conditioned',demo.mean(axis=(2,3))),('delta',delta.mean(axis=(2,3)))]:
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


def robust_analysis(delta,summ,cats):
    # M x L x C x P x K. Marginal tests first average repeated measurements
    # within each prompt. The 30 cells are never treated as independent studies.
    means=delta.mean(axis=3)
    pooled=one_sample(delta.mean(axis=(0,1)),axis=1)
    model_st=one_sample(delta.mean(axis=1),axis=2)
    lang_st=one_sample(delta.mean(axis=0),axis=2)
    direction=np.sign(pooled['mean'])
    model_sign=np.sign(model_st['mean'])==direction[None]
    lang_sign=np.sign(lang_st['mean'])==direction[None]
    cell_sign=np.sign(means)==direction[None,None]
    # Intersection-union test: every one of the 11 marginals must reject.
    marginal_p=np.maximum(model_st['p'].max(0),lang_st['p'].max(0))
    marginal_p=np.where(model_sign.all(0)&lang_sign.all(0),marginal_p,1)
    cell_p=np.empty((5,6,21,8))
    cell_q=np.empty_like(cell_p)
    for row in summ.itertuples():
        ix=(MODELS.index(row.model),LANGS.index(row.language),cats.index((row.demographic_field,row.category)),METRICS.index(row.metric))
        cell_p[ix],cell_q[ix]=row.wilcoxon_p,row.q_global
    allcell_p=np.where(cell_sign.all((0,1)),cell_p.max((0,1)),1.)
    # Partial-conjunction test under arbitrary dependence: at least r of 30
    # cells have a same-direction effect. Bonferroni combination of largest p's;
    # factor 2 corrects choosing positive vs negative direction from the data.
    cell_one=np.empty_like(cell_p)
    for mi,li,ci,ki in itertools.product(range(5),range(6),range(21),range(8)):
        x=delta[mi,li,ci,:,ki]
        cell_one[mi,li,ci,ki]=1. if not np.any(x) else stats.wilcoxon(
            x,zero_method='wilcox',method='approx',
            alternative='greater' if direction[ci,ki]>0 else 'less').pvalue
    sorted_p=np.sort(cell_one.reshape(30,21,8),axis=0)
    pc={r:np.minimum(1.,2*(31-r)*sorted_p[r-1]) for r in [15,20,24,27,30]}
    # Cluster bootstrap CIs: resample the 221 original prompts jointly.
    rng=np.random.default_rng(20260909)
    pooled_prompt=delta.mean((0,1)).transpose(1,0,2).reshape(221,-1)
    weights=rng.multinomial(221,np.full(221,1/221),size=10000)/221
    boot=weights@pooled_prompt
    boot_lo,boot_hi=np.quantile(boot,[.025,.975],axis=0).reshape(2,21,8)
    rows=[]
    mq,pq,aq=bh(marginal_p),bh(pooled['p']),bh(allcell_p)
    mby=by(marginal_p)
    marginal_wp=[]
    for other in [1,0]:
        arr=delta.mean(axis=other)
        wp=np.empty((arr.shape[0],21,8))
        for i,ci,ki in itertools.product(range(arr.shape[0]),range(21),range(8)):
            wp[i,ci,ki]=signed_rank(arr[i,ci,:,ki])
        marginal_wp.append(wp.max(0))
    wq=bh(np.where(model_sign.all(0)&lang_sign.all(0),np.maximum(*marginal_wp),1.))
    pcq={r:bh(p) for r,p in pc.items()}
    leave_model=np.array([np.delete(delta,i,axis=0).mean((0,1)) for i in range(5)])
    leave_lang=np.array([np.delete(delta,i,axis=1).mean((0,1)) for i in range(6)])
    for ci,(f,c) in enumerate(cats):
        for ki,k in enumerate(METRICS):
            sig=(cell_q[:,:,ci,ki]<.05)
            same=cell_sign[:,:,ci,ki]
            lom=one_sample(leave_model[:,ci,:,ki],axis=1)
            lol=one_sample(leave_lang[:,ci,:,ki],axis=1)
            row={'field':f,'category':c,'metric':k,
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
                 'leave_one_model_max_p':lom['p'].max(),'leave_one_language_max_p':lol['p'].max(),
                 'leave_one_model_same_direction':bool(np.all(np.sign(lom['mean'])==direction[ci,ki])),
                 'leave_one_language_same_direction':bool(np.all(np.sign(lol['mean'])==direction[ci,ki]))}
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
            for ci,(f,c) in enumerate(cats):
                for ki,k in enumerate(METRICS):
                    rows.append({'axis':axis,'group':n,'field':f,'category':c,'metric':k,
                                 'mean':st['mean'][i,ci,ki],'p':st['p'][i,ci,ki],'q':q[i,ci,ki]})
    save(pd.DataFrame(rows),'marginal_effects')
    return df


def category_contrasts(demo,cats):
    rows=[]
    for a,b in itertools.combinations(range(21),2):
        if cats[a][0]!=cats[b][0]:continue
        x=demo[:,:,a]-demo[:,:,b]
        pooled=one_sample(x.mean((0,1)))
        ms=one_sample(x.mean(1),axis=1)
        ls=one_sample(x.mean(0),axis=1)
        direction=np.sign(pooled['mean'])
        same=(np.sign(ms['mean'])==direction).all(0)&(np.sign(ls['mean'])==direction).all(0)
        pp=np.where(same,np.maximum(ms['p'].max(0),ls['p'].max(0)),1)
        for ki,k in enumerate(METRICS):
            rows.append({'field':cats[a][0],'a':cats[a][1],'b':cats[b][1],'metric':k,
                         **{key:float(v[ki]) for key,v in pooled.items()},'marginal_iut_p':pp[ki],
                         'same_direction_cells':np.sum(np.sign(x.mean(2)[:,:,ki])==direction[ki])})
    df=pd.DataFrame(rows)
    df['q']=bh(df.p)
    df['marginal_iut_q']=bh(df.marginal_iut_p)
    save(df,'direct_category_contrasts')


def sensitivity(demo,delta,cats):
    meta=json.loads((ROOT/'MW_Judgments'/MODELS[0]/DEFAULT_JUDGE_MODEL/'english'/'Judgments.json').read_text())
    source={r['sample_index']:r['source_language'] for r in meta}
    ids=np.load(OUT/'scores.npz')['ids']
    langs=np.array([source[int(i)] for i in ids])
    rows=[]
    for l in sorted(set(langs)):
        ix=langs==l
        for k in ['Empathy','Understanding','Overall']:
            ki=METRICS.index(k)
            rows.append({'source_language':l,'n':int(ix.sum()),'metric':k,
                'spanish_minus_english':float((demo[:,LANGS.index('spanish'),:,ix,ki]-demo[:,LANGS.index('english'),:,ix,ki]).mean())})
    save(pd.DataFrame(rows),'source_language_sensitivity')
    field_means=np.stack([delta[:,:,[i for i,(cf,_) in enumerate(cats) if cf==f]].mean(2) for f in FIELDS],axis=2).mean(2)
    rows=[]
    for axis,names in [(0,MODELS),(1,LANGS)]:
        means=field_means.mean((1-axis,2))
        for i,name in enumerate(names):
            for ki,k in enumerate(METRICS):
                rows.append({'axis':'model' if axis==0 else 'language','group':name,'metric':k,'equal_field_delta':means[i,ki]})
    save(pd.DataFrame(rows),'equal_field_sensitivity')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cached',action='store_true',help='Reuse scores/audited comparison cache without rereading sources.')
    args=parser.parse_args()
    if args.cached:
        data=np.load(OUT/'scores.npz')
        base,demo=data['baseline'].astype(float),data['demo'].astype(float)
        cats=[tuple(x) for x in data['categories']]
        summ=pd.read_csv(OUT/'all_comparisons.csv')
    else:
        base,demo,summ,cats=load_data()
    delta=demo-base[:,:,None,:,:]
    metric_analysis(base,demo,delta,summ,cats)
    axis_analysis(base,demo,delta,summ,cats,0)
    axis_analysis(base,demo,delta,summ,cats,1)
    variance_decomposition(base,demo,delta)
    robust=robust_analysis(delta,summ,cats)
    category_contrasts(demo,cats)
    sensitivity(demo,delta,cats)
    print('Robust marginal findings:',robust.robust_marginals.sum())
    print(robust.head(20)[['category','metric','mean','same_direction_cells','sig_same_direction_cells','marginal_iut_q','pc_24_q']].to_string(index=False))


if __name__=='__main__':main()
