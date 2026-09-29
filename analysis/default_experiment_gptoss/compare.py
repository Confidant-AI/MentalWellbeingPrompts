"""Old (Qwen3.6-35B, Sep 16) versus new (GPT-OSS-120B) on one matched prompt set.

Three things changed between the runs: the judge model, the rubric language
(English everywhere -> the response's language), and the wording of 17 of the
21 demographic sentences, which regenerated those conditioned responses.
Baseline responses did not change. Two natural experiments separate the parts:

controls   the four categories whose wording did not change have byte-identical
           conditioned responses, so old -> new there is judge (+ rubric language
           outside English) and nothing else;
three-way  where Qwen3.6-35B also judged the new responses (MID: Gemma x 6
           languages, Mistral x en/fr/de/it), old -> mid holds the judge fixed
           and mid -> new holds the responses fixed.
"""
from __future__ import annotations

import itertools
import json

import numpy as np
import pandas as pd

from core import (ARS, CATEGORIES, CSS, FIELDS, LANGS, METRICS, OPEN_MODELS, UNCHANGED_WORDING, Grid,
                  agreement, bh, one_sample)
from run import CACHE, grid_from, save

SUB = 'old_vs_new'
K = len(METRICS)
CONTROL = [CATEGORIES.index(c) for c in UNCHANGED_WORDING]
REWORDED = [i for i in range(len(CATEGORIES)) if i not in CONTROL]


def qwk(a, b, k=5):
    """Quadratic-weighted kappa between two 1-5 rating vectors."""
    a, b = np.asarray(a, int) - 1, np.asarray(b, int) - 1
    O = np.zeros((k, k))
    np.add.at(O, (a, b), 1)
    W = np.subtract.outer(np.arange(k), np.arange(k)) ** 2 / (k - 1) ** 2
    E = np.outer(O.sum(1), O.sum(0)) / O.sum()
    return 1 - (W * O).sum() / (W * E).sum()


def rating_agreement(o, n):
    return {'n': len(o), 'old_mean': o.mean(), 'new_mean': n.mean(), 'new_minus_old': (n - o).mean(),
            'exact': np.mean(o == n), 'within_1': np.mean(np.abs(o - n) <= 1),
            'new_lower': np.mean(n < o), 'new_higher': np.mean(n > o),
            'spearman': pd.Series(o).corr(pd.Series(n), method='spearman'), 'qwk': qwk(o, n)}


def judge_agreement(old, new):
    """The two judges on byte-identical text: every baseline, and the controls' conditioned responses."""
    go, gn = old['grid'], new['grid']
    rows = []
    for ki, k in enumerate(METRICS):
        o, n = go.base_full[..., ki].ravel(), gn.base_full[..., ki].ravel()
        rows.append({'responses': 'baseline', 'language': 'all', 'metric': k, **rating_agreement(o, n)})
        for li, l in enumerate(LANGS):
            o, n = go.base_full[:, li, :, ki].ravel(), gn.base_full[:, li, :, ki].ravel()
            rows.append({'responses': 'baseline', 'language': l, 'metric': k, **rating_agreement(o, n)})
        od, nd = go.demo_full[:, :, CONTROL, :, ki], gn.demo_full[:, :, CONTROL, :, ki]
        ok = np.isfinite(od) & np.isfinite(nd)
        rows.append({'responses': 'control conditioned', 'language': 'all', 'metric': k,
                     **rating_agreement(od[ok], nd[ok])})
    return save(pd.DataFrame(rows), SUB, 'judge_agreement_identical_text')


def tier_of(df):
    return df.set_index(['field', 'category', 'metric'])['tier']


def effects(old, new):
    ro, rn = old['robust'], new['robust']
    key = ['field', 'category', 'metric']
    cols = ['mean', 'ci_low', 'ci_high', 'pooled_q', 'tier', 'marginal_iut_q', 'marginal_iut_by',
            'same_direction_cells', 'sig_same_direction_cells', 'rank']
    j = ro[key + cols].merge(rn[key + cols], on=key, suffixes=('_old', '_new'))
    j['change'] = j.mean_new - j.mean_old
    j['wording_changed'] = [(f, c) not in UNCHANGED_WORDING for f, c in zip(j.field, j.category)]
    j['sign_flip'] = np.sign(np.round(j.mean_old, 12)) * np.sign(np.round(j.mean_new, 12)) < 0

    def status(r):
        ob, nb = r.tier_old in 'ABC', r.tier_new in 'ABC'
        if ob and nb:
            return 'robust in both' if np.sign(r.mean_old) == np.sign(r.mean_new) else 'robust in both, opposite sign'
        if ob:
            return 'lost'
        if nb:
            return 'new'
        return 'neither'
    j['status'] = j.apply(status, axis=1)
    return save(j.sort_values('change'), SUB, 'effects_old_new')


def effect_agreement(old, new, j):
    """How well the old and new 168-effect profiles agree, overall and by slice."""
    rows = []
    co, cn = old['cell_means'], new['cell_means']        # M x L x 21 x K

    def add(scope, group, a, b):
        rows.append({'scope': scope, 'group': group, **agreement(a, b)})
    add('pooled', 'all 168', j.mean_old, j.mean_new)
    for w, lab in [(False, 'unchanged wording (4 categories)'), (True, 'reworded (17 categories)')]:
        s = j[j.wording_changed.eq(w)]
        add('pooled', lab, s.mean_old, s.mean_new)
    for fam, ms in [('CSS', CSS), ('ARS', ARS), ('Overall', ['Overall'])]:
        s = j[j.metric.isin(ms)]
        add('pooled by family', fam, s.mean_old, s.mean_new)
    for k in METRICS:
        s = j[j.metric.eq(k)]
        add('pooled by metric', k, s.mean_old, s.mean_new)
    for mi, m in enumerate(OPEN_MODELS):
        add('model', m, co[mi].mean(0), cn[mi].mean(0))
    for li, l in enumerate(LANGS):
        add('language', l, co[:, li].mean(0), cn[:, li].mean(0))
    for mi, li in itertools.product(range(len(OPEN_MODELS)), range(len(LANGS))):
        add('cell', f'{OPEN_MODELS[mi]} / {LANGS[li]}', co[mi, li], cn[mi, li])
    return save(pd.DataFrame(rows), SUB, 'effect_agreement')


def side_by_side(old, new):
    mo, mn = old['metrics'].set_index('metric'), new['metrics'].set_index('metric')
    cols = ['significant', 'significant_positive', 'significant_negative', 'mean_delta', 'mean_abs_cell_delta',
            'baseline_mean', 'conditioned_mean', 'baseline_at_5', 'median_abs_dz']
    df = pd.concat({'old': mo[cols], 'new': mn[cols]}, axis=1)
    df.columns = [f'{b}_{a}' for a, b in df.columns]
    df = df[[f'{c}_{w}' for c in cols for w in ('old', 'new')]].reset_index()
    save(df, SUB, 'metrics_old_new')
    fo, fn = old['fields'].set_index('field'), new['fields'].set_index('field')
    f = pd.concat({'old': fo[['significant', 'significant_fraction', 'mean_delta', 'mean_abs_delta']],
                   'new': fn[['significant', 'significant_fraction', 'mean_delta', 'mean_abs_delta']]}, axis=1)
    f.columns = [f'{b}_{a}' for a, b in f.columns]
    save(f.reset_index(), SUB, 'fields_old_new')
    fam = pd.concat({'old': old['families'].set_index('family')[['mean', 'ci_low', 'ci_high', 'dz']],
                     'new': new['families'].set_index('family')[['mean', 'ci_low', 'ci_high', 'dz']]}, axis=1)
    fam.columns = [f'{b}_{a}' for a, b in fam.columns]
    save(fam.reset_index(), SUB, 'families_old_new')
    return df


def structure(old, new):
    """Correlation structure, dimensionality, variance shares and concordance, old vs new."""
    eo, en = old['corr']['effect_profiles'], new['corr']['effect_profiles']
    save((en - eo).round(6), SUB, 'effect_profile_correlation_change', index=True)
    pairs = []
    for a, b in itertools.combinations(METRICS, 2):
        pairs.append({'metric_a': a, 'metric_b': b, 'block': 'within CSS' if a in CSS and b in CSS else
                      'within ARS' if a in ARS and b in ARS else 'across',
                      **{f'{lvl}_old': old['corr'][lvl].loc[a, b] for lvl in ['baseline', 'effect_profiles', 'within_cells']},
                      **{f'{lvl}_new': new['corr'][lvl].loc[a, b] for lvl in ['baseline', 'effect_profiles', 'within_cells']}})
    save(pd.DataFrame(pairs), SUB, 'metric_pair_correlations_old_new')
    pca = pd.DataFrame({'component': ['PC1', 'PC2', 'PC3'],
                        'old_var_pct': [old['pca'][f'PC{i}_var_pct'].iloc[0] for i in (1, 2, 3)],
                        'new_var_pct': [new['pca'][f'PC{i}_var_pct'].iloc[0] for i in (1, 2, 3)]})
    save(pca, SUB, 'pca_old_new')
    v = old['variance'].merge(new['variance'], on=['outcome', 'metric'], suffixes=('_old', '_new'))
    save(v, SUB, 'variance_old_new')
    conc = {'model_W_old': old['model'].get('kendall_W'), 'model_W_new': new['model'].get('kendall_W'),
            'language_W_old': old['language'].get('kendall_W'), 'language_W_new': new['language'].get('kendall_W')}
    for axis in ['model', 'language']:
        a = old[axis]['agreement'].merge(new[axis]['agreement'], on=['a', 'b'], suffixes=('_old', '_new'))
        save(a[['a', 'b'] + [f'{c}_{w}' for c in ['pearson_r', 'spearman_rho', 'ccc', 'sign_agreement',
                                                      'cohen_kappa', 'prompt_level_pearson_r']
                             for w in ('old', 'new')]], SUB, f'{axis}_pairs_old_new')
    (CACHE.parent / SUB / 'concordance_old_new.json').write_text(json.dumps(conc, indent=1))
    return conc


def axis_means(old, new):
    for axis in ['model', 'language']:
        a = old[axis]['means'].merge(new[axis]['means'], on=[axis, 'metric'], suffixes=('_old', '_new'))
        save(a, SUB, f'{axis}_means_old_new')
    # English against the mean of the other five languages, per metric and outcome
    rows = []
    for w, res in [('old', old), ('new', new)]:
        lm = res['language']['means'].set_index(['language', 'metric'])
        for k in METRICS:
            for kind in ['baseline', 'conditioned', 'delta']:
                eng = lm.loc[('english', k), kind]
                others = np.mean([lm.loc[(l, k), kind] for l in LANGS if l != 'english'])
                rows.append({'run': w, 'metric': k, 'outcome': kind, 'english': eng, 'others_mean': others,
                             'english_minus_others': eng - others})
        pw = res['language']['pairwise']
        for k in METRICS:
            for kind in ['baseline', 'delta']:
                s = pw[pw.outcome.eq(kind) & pw.metric.eq(k) & ((pw.a == 'english') | (pw.b == 'english'))]
                below = sum(((r.a == 'english') & (r['mean'] < 0) | (r.b == 'english') & (r['mean'] > 0)) & (r.q < .05)
                            for _, r in s.iterrows())
                above = sum(((r.a == 'english') & (r['mean'] > 0) | (r.b == 'english') & (r['mean'] < 0)) & (r.q < .05)
                            for _, r in s.iterrows())
                rows.append({'run': w, 'metric': k, 'outcome': f'{kind}: languages English is significantly below / above',
                             'english': below, 'others_mean': above, 'english_minus_others': np.nan})
    save(pd.DataFrame(rows), SUB, 'english_gap_old_new')


def controls(old, new, j):
    """Judge-only change: categories whose responses are byte-identical between runs."""
    rows = []
    co, cn = old['cell_means'], new['cell_means']
    for group, idx in [('unchanged wording', CONTROL), ('reworded', REWORDED)]:
        for ki, k in enumerate(METRICS):
            o, n = co[:, :, idx, ki], cn[:, :, idx, ki]
            rows.append({'categories': group, 'metric': k, 'old_mean_delta': o.mean(), 'new_mean_delta': n.mean(),
                         'change': (n - o).mean(), 'mean_abs_change': np.abs(n - o).mean(),
                         'cell_r_old_new': np.corrcoef(o.ravel(), n.ravel())[0, 1]})
        for li, l in enumerate(LANGS):
            o, n = co[:, li][:, idx], cn[:, li][:, idx]
            rows.append({'categories': group, 'metric': f'all metrics / {l}', 'old_mean_delta': o.mean(),
                         'new_mean_delta': n.mean(), 'change': (n - o).mean(),
                         'mean_abs_change': np.abs(n - o).mean(),
                         'cell_r_old_new': np.corrcoef(o.ravel(), n.ravel())[0, 1]})
    save(pd.DataFrame(rows), SUB, 'controls_judge_only_change')
    save(j[~j.wording_changed].sort_values(['category', 'metric']), SUB, 'controls_effects')


def three_way(excl):
    """Old (Qwen, old wording) -> Mid (Qwen, new wording) -> New (GPT-OSS, new wording)."""
    cells = [('Gemma4-26B', LANGS), ('MistralSmall3.2-24B', ['english', 'french', 'german', 'italian'])]
    rows, per_cell = [], []
    stack = {'old': [], 'mid': [], 'new': []}
    for m, langs in cells:
        mid = grid_from(f'mid_{m}', excl, [m], langs).cell_means()[0]      # L x 21 x K
        old = grid_from('old', excl, OPEN_MODELS, LANGS).subset([m], langs).cell_means()[0]
        new = grid_from('new', excl, OPEN_MODELS, LANGS).subset([m], langs).cell_means()[0]
        for li, l in enumerate(langs):
            o, md, n = old[li], mid[li], new[li]
            for part, a in [('old', o), ('mid', md), ('new', n)]:
                stack[part].append(a)
            per_cell.append({'model': m, 'language': l,
                             'r_old_mid (judge fixed)': np.corrcoef(o.ravel(), md.ravel())[0, 1],
                             'r_mid_new (responses fixed)': np.corrcoef(md.ravel(), n.ravel())[0, 1],
                             'r_old_new (both changed)': np.corrcoef(o.ravel(), n.ravel())[0, 1],
                             'mean_wording_part': (md - o).mean(), 'mean_judge_part': (n - md).mean(),
                             'ss_wording_part': ((md - o) ** 2).sum(), 'ss_judge_part': ((n - md) ** 2).sum()})
    per_cell = pd.DataFrame(per_cell)
    save(per_cell, SUB, 'three_way_by_cell')
    o, md, n = (np.mean(stack[p], axis=0) for p in ('old', 'mid', 'new'))     # 21 x K pooled over 10 cells
    for ci, (f, c) in enumerate(CATEGORIES):
        for ki, k in enumerate(METRICS):
            rows.append({'field': f, 'category': c, 'metric': k,
                         'wording_changed': (f, c) not in UNCHANGED_WORDING,
                         'delta_old': o[ci, ki], 'delta_mid': md[ci, ki], 'delta_new': n[ci, ki],
                         'wording_part': md[ci, ki] - o[ci, ki], 'judge_part': n[ci, ki] - md[ci, ki]})
    df = pd.DataFrame(rows)
    save(df, SUB, 'three_way_effects')
    summ = []
    for scope, s in [('all 168', df), ('reworded', df[df.wording_changed]), ('unchanged wording', df[~df.wording_changed])]:
        summ.append({'scope': scope, 'n_effects': len(s),
                     'r_old_mid (judge fixed)': s.delta_old.corr(s.delta_mid),
                     'r_mid_new (responses fixed)': s.delta_mid.corr(s.delta_new),
                     'r_old_new': s.delta_old.corr(s.delta_new),
                     'mean_total_change': (s.delta_new - s.delta_old).mean(),
                     'mean_wording_part': s.wording_part.mean(), 'mean_judge_part': s.judge_part.mean(),
                     'share_ss_judge': (s.judge_part ** 2).sum() / ((s.judge_part ** 2).sum() + (s.wording_part ** 2).sum())})
    for k in METRICS:
        s = df[df.metric.eq(k)]
        summ.append({'scope': f'metric: {k}', 'n_effects': len(s),
                     'r_old_mid (judge fixed)': s.delta_old.corr(s.delta_mid),
                     'r_mid_new (responses fixed)': s.delta_mid.corr(s.delta_new),
                     'r_old_new': s.delta_old.corr(s.delta_new),
                     'mean_total_change': (s.delta_new - s.delta_old).mean(),
                     'mean_wording_part': s.wording_part.mean(), 'mean_judge_part': s.judge_part.mean(),
                     'share_ss_judge': (s.judge_part ** 2).sum() / ((s.judge_part ** 2).sum() + (s.wording_part ** 2).sum())})
    save(pd.DataFrame(summ), SUB, 'three_way_summary')


def run(old, new, excl):
    judge_agreement(old, new)
    j = effects(old, new)
    effect_agreement(old, new, j)
    side_by_side(old, new)
    conc = structure(old, new)
    axis_means(old, new)
    controls(old, new, j)
    three_way(excl)
    ct = pd.crosstab(j.tier_old, j.tier_new)
    save(ct, SUB, 'robust_tier_crosstab', index=True)
    print('  old_vs_new: status', j.status.value_counts().to_dict(), '| concordance', {k: round(v, 3) for k, v in conc.items()},
          flush=True)
