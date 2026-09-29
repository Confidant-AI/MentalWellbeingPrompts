"""Proprietary response models (English only) against the open models.

The hosted models answered English prompts only, so they sit outside every
language comparison and outside the six-language robustness test. Everything
here is English, one judge (GPT-OSS-120B), one prompt set shared by all nine
models: the contradiction census plus the provider census at scope 'all'
(GPT5.6-Terra's content-filtered sample 859 leaves religion for every model).

english_nine_models/  the nine-model grid: levels, sensitivity, pair alignment
proprietary/          robust across the 4 proprietary models; the same test across
                      the 5 open models in English; open vs proprietary contrasts
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from core import (ARS, CATEGORIES, CSS, FIELDS, METRICS, OPEN_MODELS, PROP_MODELS, Grid, bh, one_sample,
                  sign)
from run import CACHE, run_grid, save

SUB = 'proprietary'
ALL9 = OPEN_MODELS + PROP_MODELS


def nine_grid(excl):
    zo, zp = np.load(CACHE / 'new.npz'), np.load(CACHE / 'prop.npz')
    li = 0                                                   # english is LANGS[0]
    base = np.concatenate([zo['baseline'][:, [li]], zp['baseline']], axis=0)
    demo = np.concatenate([zo['demo'][:, [li]], zp['demo']], axis=0)
    return Grid(base, demo, [int(i) for i in zo['ids']], excl, ALL9, ['english'])


def model_table(res9):
    """Per model: level, sensitivity and how many of its 168 effects are significant."""
    g, cells = res9['grid'], res9['cells']
    rows = []
    for mi, m in enumerate(g.models):
        _, dl = g.stacked(axis=0, index=mi)
        dm, _ = g.stacked(axis=0, index=mi)
        b = g.base_full[mi]
        s = cells[cells.model.eq(m)]
        cm = res9['cell_means'][mi, 0]                       # 21 x K
        rows.append({'model': m, 'group': 'proprietary' if m in PROP_MODELS else 'open',
                     'baseline_all': b.mean(), 'baseline_CSS': b[..., :4].mean(), 'baseline_ARS': b[..., 4:7].mean(),
                     'baseline_Overall': b[..., 7].mean(),
                     'conditioned_Overall': dm[:, 7].mean(),
                     'delta_all': dl.mean(), 'delta_CSS': dl[:, :4].mean(), 'delta_ARS': dl[:, 4:7].mean(),
                     'delta_Overall': dl[:, 7].mean(), 'mean_abs_effect': np.abs(cm).mean(),
                     'max_abs_effect': np.abs(cm).max(),
                     'negative_effects_of_168': int((cm < 0).sum()),
                     'significant_of_168': int(s.q_global.le(.05).sum()),
                     'significant_positive': int((s.q_global.le(.05) & (s.delta_mean > 0)).sum())})
    return save(pd.DataFrame(rows), SUB, 'nine_model_summary')


def group_contrasts(g):
    """Proprietary mean minus open mean, paired over prompts, for levels and for each effect."""
    op = [g.models.index(m) for m in OPEN_MODELS]
    pr = [g.models.index(m) for m in PROP_MODELS]
    rows = []
    cb, cd, cdl = g.common
    for kind, arr in [('baseline', cb[:, 0]), ('conditioned', cd[:, 0].mean(1)), ('delta (all 21)', cdl[:, 0].mean(1))]:
        for ki, k in enumerate(METRICS):
            diff = arr[pr, :, ki].mean(0) - arr[op, :, ki].mean(0)
            st = one_sample(diff)
            rows.append({'outcome': kind, 'metric': k, 'n_prompts': g.n_common,
                         'open_mean': arr[op, :, ki].mean(), 'proprietary_mean': arr[pr, :, ki].mean(),
                         **{kk: float(v) for kk, v in st.items()}})
    lv = pd.DataFrame(rows)
    lv['q'] = lv.groupby('outcome').p.transform(lambda p: bh(p.to_numpy()))
    save(lv, SUB, 'group_level_contrasts')
    rows = []
    for f in FIELDS:
        _, _, dl, cat_idx = g.field(f)
        d = dl[:, 0]                                         # M x c x P x K
        diff = d[pr].mean(0) - d[op].mean(0)                 # c x P x K
        st = one_sample(diff, axis=1)
        for local, ci in enumerate(cat_idx):
            for ki, k in enumerate(METRICS):
                po = d[op, local, :, ki].mean(1)             # per open model
                pp = d[pr, local, :, ki].mean(1)
                rows.append({'field': f, 'category': CATEGORIES[ci][1], 'metric': k, 'n_prompts': g.n_field(f),
                             'open_delta': po.mean(), 'proprietary_delta': pp.mean(),
                             'open_min': po.min(), 'open_max': po.max(),
                             'proprietary_min': pp.min(), 'proprietary_max': pp.max(),
                             # no overlap: every proprietary model lies beyond every open model
                             'separated': bool(pp.min() > po.max() or pp.max() < po.min()),
                             **{kk: float(v[local, ki]) for kk, v in st.items()}})
    df = pd.DataFrame(rows)
    df['q'] = bh(df.p)
    return save(df.sort_values('p'), SUB, 'group_effect_contrasts')


def pair_summary(res9):
    a = res9['model']['agreement']
    kind = lambda m: 'P' if m in PROP_MODELS else 'O'
    a['pair_type'] = [{'OO': 'open-open', 'PP': 'proprietary-proprietary'}.get(kind(x) + kind(y), 'open-proprietary')
                      for x, y in zip(a.a, a.b)]
    s = a.groupby('pair_type')[['pearson_r', 'spearman_rho', 'ccc', 'sign_agreement', 'cohen_kappa']].agg(['median', 'min', 'max'])
    s.columns = [f'{c}_{st}' for c, st in s.columns]
    save(s.reset_index(), SUB, 'pair_alignment_by_type')
    # each model's closest partner, and its mean alignment with each group
    rows = []
    for m in ALL9:
        sub = a[(a.a == m) | (a.b == m)].copy()
        sub['other'] = np.where(sub.a == m, sub.b, sub.a)
        best = sub.sort_values('spearman_rho', ascending=False).iloc[0]
        rows.append({'model': m, 'closest': best.other, 'closest_rho': best.spearman_rho,
                     'mean_rho_with_open': sub[sub.other.isin(OPEN_MODELS)].spearman_rho.mean(),
                     'mean_rho_with_proprietary': sub[sub.other.isin(PROP_MODELS)].spearman_rho.mean()})
    return save(pd.DataFrame(rows), SUB, 'closest_partner')


def robust_comparison(rp, ro, r6):
    key = ['field', 'category', 'metric']
    keep = ['mean', 'tier', 'marginal_iut_by', 'same_direction_cells', 'sig_same_direction_cells', 'rank']
    j = (rp[key + keep + [f'delta_{m}' for m in PROP_MODELS]]
         .merge(ro[key + keep].rename(columns={c: f'{c}_open_en' for c in keep}), on=key)
         .merge(r6[key + ['mean', 'tier', 'rank']].rename(columns={'mean': 'mean_open_6lang', 'tier': 'tier_open_6lang',
                                                                    'rank': 'rank_open_6lang'}), on=key))
    j['robust_prop'] = j.tier.isin(list('ABC'))
    j['robust_open_en'] = j.tier_open_en.isin(list('ABC'))
    j['robust_open_6lang'] = j.tier_open_6lang.isin(list('ABC'))
    j['same_sign_prop_open'] = sign(j['mean']) == sign(j.mean_open_en)
    save(j.sort_values('rank'), SUB, 'robust_prop_vs_open')
    ct = pd.crosstab(j.tier.rename('proprietary tier'), j.tier_open_en.rename('open (English) tier'))
    save(ct, SUB, 'robust_tier_crosstab', index=True)
    return j


def run(new6, excl_pack):
    excl, extra = excl_pack
    print('  english prompt set: census +', extra, flush=True)
    g9 = nine_grid(excl)
    res9 = run_grid(g9, 'english_nine_models')
    model_table(res9)
    pair_summary(res9)
    group_contrasts(g9)
    rp = run_grid(g9.subset(models=PROP_MODELS), SUB, pc_thresholds=(3, 4), tier_pc=4)
    ro = run_grid(g9.subset(models=OPEN_MODELS), 'open_english', pc_thresholds=(4, 5), tier_pc=5)
    j = robust_comparison(rp['robust'], ro['robust'], new6['robust'])
    print('  proprietary robust (BH/BY):', int(rp['robust'].robust_bh.sum()), int(rp['robust'].robust_by.sum()),
          '| open English:', int(ro['robust'].robust_bh.sum()), int(ro['robust'].robust_by.sum()),
          '| both:', int((j.robust_prop & j.robust_open_en).sum()), flush=True)
