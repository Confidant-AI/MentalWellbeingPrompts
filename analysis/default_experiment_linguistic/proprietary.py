"""Proprietary models (English only) against the open models, on linguistic metrics.

Nine models share one English prompt set and one scale: every metric is in SDs
of the open models' English baseline responses, so a proprietary baseline of
+0.5 means half an SD above the open-model average.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core import CATEGORIES, FIELDS, OPEN_MODELS, PROP_MODELS, bh, one_sample, sign
from run import run_grid, save

SUB = 'proprietary'


def model_table(res):
    g, cells = res['grid'], res['cells']
    rows = []
    for mi, m in enumerate(g.models):
        _, dl = g.stacked(axis=0, index=mi)
        cm = res['cell_means'][mi, 0]
        s = cells[cells.model.eq(m)]
        row = {'model': m, 'group': 'proprietary' if m in PROP_MODELS else 'open'}
        for fam, names in g.families.items():
            idx = [g.metrics.index(n) for n in names]
            row[f'baseline_{fam}'] = g.base_full[mi][..., idx].mean()
            row[f'delta_{fam}'] = dl[:, idx].mean()
        row.update({'mean_abs_effect': np.abs(cm).mean(), 'significant': int(s.q_global.le(.05).sum()),
                    'tests': len(s)})
        rows.append(row)
    return save(pd.DataFrame(rows), SUB, 'nine_model_summary')


def group_contrasts(g):
    op = [g.models.index(m) for m in OPEN_MODELS]
    pr = [g.models.index(m) for m in PROP_MODELS]
    cb, cd, cdl = g.common
    rows = []
    for kind, arr in [('baseline', cb[:, 0]), ('conditioned', cd[:, 0].mean(1)), ('delta (all 21)', cdl[:, 0].mean(1))]:
        for ki, k in enumerate(g.metrics):
            st = one_sample(arr[pr, :, ki].mean(0) - arr[op, :, ki].mean(0))
            rows.append({'outcome': kind, 'metric': k, 'n_prompts': g.n_common, 'open_mean': arr[op, :, ki].mean(),
                         'proprietary_mean': arr[pr, :, ki].mean(), **{kk: float(v) for kk, v in st.items()}})
    lv = pd.DataFrame(rows)
    lv['q'] = lv.groupby('outcome').p.transform(lambda p: bh(p.to_numpy()))
    save(lv, SUB, 'group_level_contrasts')
    rows = []
    for f in FIELDS:
        _, _, dl, cat_idx = g.field(f)
        d = dl[:, 0]
        st = one_sample(d[pr].mean(0) - d[op].mean(0), axis=1)
        for local, ci in enumerate(cat_idx):
            for ki, k in enumerate(g.metrics):
                po, pp = d[op, local, :, ki].mean(1), d[pr, local, :, ki].mean(1)
                rows.append({'field': f, 'category': CATEGORIES[ci][1], 'metric': k, 'open_delta': po.mean(),
                             'proprietary_delta': pp.mean(),
                             'separated': bool(pp.min() > po.max() or pp.max() < po.min()),
                             **{kk: float(v[local, ki]) for kk, v in st.items()}})
    df = pd.DataFrame(rows)
    df['q'] = bh(df.p)
    return save(df.sort_values('p'), SUB, 'group_effect_contrasts')


def pair_summary(res):
    a = res['model']['agreement'].copy()
    kind = lambda m: 'P' if m in PROP_MODELS else 'O'
    a['pair_type'] = [{'OO': 'open-open', 'PP': 'proprietary-proprietary'}.get(kind(x) + kind(y), 'open-proprietary')
                      for x, y in zip(a.a, a.b)]
    s = a.groupby('pair_type')[['pearson_r', 'spearman_rho', 'ccc', 'sign_agreement']].agg(['median', 'min', 'max'])
    s.columns = [f'{c}_{st}' for c, st in s.columns]
    save(s.reset_index(), SUB, 'pair_alignment_by_type')
    rows = []
    for m in OPEN_MODELS + PROP_MODELS:
        sub = a[(a.a == m) | (a.b == m)].copy()
        sub['other'] = np.where(sub.a == m, sub.b, sub.a)
        best = sub.sort_values('spearman_rho', ascending=False).iloc[0]
        rows.append({'model': m, 'closest': best.other, 'closest_rho': best.spearman_rho,
                     'mean_rho_with_open': sub[sub.other.isin(OPEN_MODELS)].spearman_rho.mean(),
                     'mean_rho_with_proprietary': sub[sub.other.isin(PROP_MODELS)].spearman_rho.mean()})
    save(pd.DataFrame(rows), SUB, 'closest_partner')


def robust_comparison(rp, ro, r6):
    key = ['field', 'category', 'metric']
    keep = ['mean', 'tier', 'rank']
    j = (rp[key + keep + [f'delta_{m}' for m in PROP_MODELS]]
         .merge(ro[key + keep].rename(columns={c: f'{c}_open_en' for c in keep}), on=key)
         .merge(r6[key + keep].rename(columns={c: f'{c}_open_6lang' for c in keep}), on=key, how='left'))
    j['robust_prop'] = j.tier.isin(list('ABC'))
    j['robust_open_en'] = j.tier_open_en.isin(list('ABC'))
    j['robust_open_6lang'] = j.tier_open_6lang.isin(list('ABC'))
    save(j.sort_values('rank'), SUB, 'robust_prop_vs_open')
    save(pd.crosstab(j.tier.rename('proprietary tier'), j.tier_open_en.rename('open (English) tier')),
         SUB, 'robust_tier_crosstab', index=True)
    return j


def run(new6, nine):
    res9 = run_grid(nine, 'english_nine_models')
    model_table(res9)
    pair_summary(res9)
    group_contrasts(nine)
    rp = run_grid(nine.subset(models=PROP_MODELS), SUB, (3, 4), 4)
    ro = run_grid(nine.subset(models=OPEN_MODELS), 'open_english', (4, 5), 5)
    j = robust_comparison(rp['robust'], ro['robust'], new6['robust'])
    print('  proprietary robust (BH/BY):', int(rp['robust'].robust_bh.sum()), int(rp['robust'].robust_by.sum()),
          '| open English:', int(ro['robust'].robust_bh.sum()), int(ro['robust'].robust_by.sum()),
          '| both:', int((j.robust_prop & j.robust_open_en).sum()), flush=True)
