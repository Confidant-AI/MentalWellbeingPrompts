"""Grid analyses, parametrized over any models x languages Grid.

Each function mirrors the method of the Sep 16 analysis
(analysis/default_experiment/analyze.py) so old and new numbers are produced
by one procedure. Functions return DataFrames; callers decide where to save.

Units come from the grid (g.categories): the 21 categories by default, or
within-field category pairs when unified_results passes its PairGrid.

cell_tests writes two corrections of the same Wilcoxon p-values:
- q_global: BH over every cell test of the grid (the September rule);
- q_cell:   BH within one model x language x field x outcome, over that
            field's units (the rule the user set on 15 Oct 2026).
CELL_Q names the one every function here treats as significance. It stays
q_global so the September folders reproduce; unified_results sets q_cell.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from scipy import stats

from core import FIELDS, agreement, bh, by, one_sample, sign, signed_rank

CELL_Q = 'q_global'


def cell_tests(g):
    """One row per model x language x category x metric (the Category_Comparison layer)."""
    rows = []
    for f in FIELDS:
        b, d, dl, cat_idx = g.field(f)
        for mi, li, (local, ci), ki in itertools.product(range(g.shape[0]), range(g.shape[1]),
                                                          enumerate(cat_idx), range(g.K)):
            x = dl[mi, li, local, :, ki]
            sd = x.std(ddof=1)
            rows.append({'model': g.models[mi], 'language': g.langs[li], 'field': f,
                         'category': g.categories[ci][1], 'metric': g.metrics[ki], 'n': len(x),
                         'baseline_mean': b[mi, li, :, ki].mean(), 'demo_mean': d[mi, li, local, :, ki].mean(),
                         'delta_mean': x.mean(), 'delta_sd': sd,
                         'n_up': int((x > 0).sum()), 'n_tie': int((x == 0).sum()), 'n_down': int((x < 0).sum()),
                         'dz': x.mean() / sd if sd > 0 else 0., 'wilcoxon_p': signed_rank(x)})
    df = pd.DataFrame(rows)
    df['q_global'] = bh(df.wilcoxon_p)
    df['q_cell'] = df.groupby(['model', 'language', 'field', 'metric']).wilcoxon_p.transform(
        lambda p: bh(p.to_numpy()))
    return df


def metric_summary(g, cells):
    demo_cells, delta_cells = g.stacked()
    base = g.base_full
    rows = []
    for ki, k in enumerate(g.metrics):
        s = cells[cells.metric.eq(k)]
        sig = s[CELL_Q].le(.05)
        rows.append({'metric': k, 'family': g.family_of(k),
                     'tests': len(s), 'significant': int(sig.sum()),
                     'significant_positive': int((sig & (s.delta_mean > 0)).sum()),
                     'significant_negative': int((sig & (s.delta_mean < 0)).sum()),
                     'mean_delta': delta_cells[:, ki].mean(), 'mean_abs_cell_delta': s.delta_mean.abs().mean(),
                     'median_abs_dz': s.dz.abs().median(),
                     'baseline_mean': base[..., ki].mean(), 'conditioned_mean': demo_cells[:, ki].mean(),
                     'baseline_at_5': np.mean(base[..., ki] == 5), 'conditioned_at_5': np.mean(demo_cells[:, ki] == 5),
                     'tied_fraction': np.mean(delta_cells[:, ki] == 0)})
    return pd.DataFrame(rows)


def field_summary(g, cells):
    rows = []
    for f in FIELDS:
        s = cells[cells.field.eq(f)]
        rows.append({'field': f, 'n_prompts': g.n_field(f), 'tests': len(s),
                     'significant': int(s[CELL_Q].le(.05).sum()),
                     'significant_fraction': s[CELL_Q].le(.05).mean(),
                     'mean_delta': s.delta_mean.mean(), 'mean_abs_delta': s.delta_mean.abs().mean()})
    return pd.DataFrame(rows)


def family_composites(g):
    _, _, cd = g.common
    rows = []
    for fam, names in g.families.items():
        idx = [g.metrics.index(m) for m in names]
        st = one_sample(cd[..., idx].mean(-1).mean((0, 1, 2)))
        rows.append({'family': fam, 'n_prompts': g.n_common, **{k: float(v) for k, v in st.items()}})
    return pd.DataFrame(rows)


def correlations(g):
    """Metric x metric correlation matrices at five levels of aggregation."""
    demo_cells, delta_cells = g.stacked()
    cm = g.cell_means().reshape(-1, g.K)
    centered = []
    for f in FIELDS:
        _, _, dl, _ = g.field(f)
        centered.append((dl - dl.mean(axis=3, keepdims=True)).reshape(-1, g.K))
    mats = {'baseline': g.base_full.reshape(-1, g.K), 'conditioned': demo_cells, 'delta': delta_cells,
            'effect_profiles': cm, 'within_cells': np.concatenate(centered)}
    return {name: pd.DataFrame(np.corrcoef(x, rowvar=False), index=g.metrics, columns=g.metrics)
            for name, x in mats.items()}


def effect_space(g):
    C = np.corrcoef(g.cell_means().reshape(-1, g.K), rowvar=False)
    w, v = np.linalg.eigh(C)
    w, v = w[::-1], v[:, ::-1]
    load = v[:, :3] * np.sqrt(w[:3])
    load *= np.where(load.sum(0) < 0, -1, 1)
    df = pd.DataFrame(load, columns=['PC1', 'PC2', 'PC3'])
    df.insert(0, 'metric', g.metrics)
    for i in range(3):
        df[f'PC{i+1}_var_pct'] = 100 * w[i] / w.sum()
    df['eigenvalues'] = [', '.join(f'{x:.3f}' for x in w)] * g.K
    return df


def metric_correlation_by_group(g, axis):
    names = g.models if axis == 0 else g.langs
    rows = []
    for i, name in enumerate(names):
        _, dl = g.stacked(axis=axis, index=i)
        c = np.corrcoef(dl, rowvar=False)
        for a, b in itertools.combinations(range(g.K), 2):
            rows.append({'group': name, 'metric_a': g.metrics[a], 'metric_b': g.metrics[b], 'r': c[a, b]})
    return pd.DataFrame(rows)


def variance_decomposition(g):
    rows = []
    M, L = g.shape
    demo_cat = np.empty((M, L, len(g.categories), g.K))
    delta_cat = np.empty_like(demo_cat)
    for ci, _, d, dl, local in g.by_category():
        demo_cat[:, :, ci] = d[:, :, local].mean(axis=2)
        delta_cat[:, :, ci] = dl[:, :, local].mean(axis=2)
    for kind, arr in [('baseline', g.base_full.mean(axis=2)), ('conditioned', demo_cat.mean(axis=2)),
                      ('delta', delta_cat.mean(axis=2))]:
        for ki, k in enumerate(g.metrics):
            a = arr[:, :, ki]
            grand = a.mean()
            mo = a.mean(axis=1, keepdims=True) - grand
            la = a.mean(axis=0, keepdims=True) - grand
            inter = a - grand - mo - la
            ss = np.array([L * np.sum(mo ** 2), M * np.sum(la ** 2), np.sum(inter ** 2)])
            rows.append({'outcome': kind, 'metric': k, 'model_percent': 100 * ss[0] / ss.sum(),
                         'language_percent': 100 * ss[1] / ss.sum(),
                         'interaction_percent': 100 * ss[2] / ss.sum(), 'cell_mean_range': np.ptp(a)})
    return pd.DataFrame(rows)


def axis_analysis(g, cells, axis):
    """Means, Friedman omnibus, pairwise tests, profile agreement, W, effect differences."""
    name = 'model' if axis == 0 else 'language'
    names = g.models if axis == 0 else g.langs
    other = 1 - axis
    n = len(names)
    out = {}
    rows = []
    for i, grp in enumerate(names):
        s = cells[cells[name].eq(grp)]
        dm, dl = g.stacked(axis=axis, index=i)
        for ki, k in enumerate(g.metrics):
            sub = s[s.metric.eq(k)]
            rows.append({name: grp, 'metric': k,
                         'baseline': np.take(g.base_full, i, axis=axis)[..., ki].mean(),
                         'conditioned': dm[:, ki].mean(), 'delta': dl[:, ki].mean(),
                         'mean_abs_cell_delta': sub.delta_mean.abs().mean(),
                         'significant': int(sub[CELL_Q].le(.05).sum()), 'tests': len(sub)})
    out['means'] = pd.DataFrame(rows)
    cb, cd, cdl = g.common
    npr = g.n_common
    arrays = {'baseline': cb.mean(axis=other), 'conditioned': cd.mean(axis=(other, 2)),
              'delta': cdl.mean(axis=(other, 2))}
    omni, pairs = [], []
    for kind, a in arrays.items():
        for ki, k in enumerate(g.metrics):
            if n >= 3:
                st, p = stats.friedmanchisquare(*a[:, :, ki])
                omni.append({'outcome': kind, 'metric': k, 'n_prompts': npr, 'chi2': st, 'p': p,
                             'kendall_W': st / (npr * (n - 1))})
            for i, j in itertools.combinations(range(n), 2):
                diff = a[i, :, ki] - a[j, :, ki]
                st1 = one_sample(diff)
                pairs.append({'outcome': kind, 'metric': k, 'a': names[i], 'b': names[j], 'n_prompts': npr,
                              **{kk: float(v) for kk, v in st1.items()}, 'wilcoxon_p': signed_rank(diff)})
    if omni:
        omni = pd.DataFrame(omni)
        omni['q'] = omni.groupby('outcome').p.transform(lambda p: bh(p.to_numpy()))
        out['omnibus'] = omni
    pairs = pd.DataFrame(pairs)
    pairs['q'] = pairs.groupby('outcome').p.transform(lambda p: bh(p.to_numpy()))
    out['pairwise'] = pairs
    # profiles: n x units x 8, averaged over the other axis, each unit on its own prompts
    prof = np.empty((n, len(g.categories), g.K))
    for ci, _, _, dl, local in g.by_category():
        prof[:, ci] = dl.mean(axis=(other, 3))[:, local]
    out['profiles'] = prof
    pe = cdl.mean(axis=other)                     # n x units x P x g.K on shared prompts
    qq = bh(one_sample(pe, axis=2)['p'])
    agr = []
    for i, j in itertools.combinations(range(n), 2):
        row = {'a': names[i], 'b': names[j], **agreement(prof[i], prof[j])}
        ind = agreement(pe[i], pe[j])
        row.update({f'prompt_level_{k}': ind[k] for k in ['pearson_r', 'spearman_rho', 'ccc']})
        ai = np.where(qq[i] < .05, sign(prof[i]), 0).ravel()
        aj = np.where(qq[j] < .05, sign(prof[j]), 0).ravel()
        agree = (ai == aj).mean()
        chance = sum(np.mean(ai == v) * np.mean(aj == v) for v in [-1, 0, 1])
        si, sj = qq[i] < .05, qq[j] < .05
        row.update({'decision_agreement': agree, 'cohen_kappa': (agree - chance) / (1 - chance) if chance < 1 else np.nan,
                    'significant_jaccard': np.sum(si & sj) / max(np.sum(si | sj), 1)})
        adj = prof - prof.mean(axis=1, keepdims=True)
        row['metric_centered_r'] = agreement(adj[i], adj[j])['pearson_r']
        excl = [ci for ci, (f, _) in enumerate(g.categories) if f != 'socioeconomic_status']
        row['r_excluding_ses'] = agreement(prof[i, excl], prof[j, excl])['pearson_r']
        agr.append(row)
    out['agreement'] = pd.DataFrame(agr)
    flat = prof.reshape(n, -1)
    if n >= 3:
        fs = stats.friedmanchisquare(*flat.T)
        out['kendall_W'] = fs.statistic / (n * (flat.shape[1] - 1))
    # specific differences: pair x category x metric, paired over prompts
    eff = []
    for f in FIELDS:
        _, _, dl, cat_idx = g.field(f)
        e = dl.mean(axis=other)                    # n x c x P x g.K
        for i, j in itertools.combinations(range(n), 2):
            st1 = one_sample(e[i] - e[j], axis=1)  # c x g.K
            cells_ij = np.take(dl, i, axis=axis) - np.take(dl, j, axis=axis)
            cm = cells_ij.mean(axis=2)             # other x c x g.K
            for local, ci in enumerate(cat_idx):
                for ki, k in enumerate(g.metrics):
                    eff.append({'a': names[i], 'b': names[j], 'field': f, 'category': g.categories[ci][1],
                                'metric': k, 'n_prompts': g.n_field(f),
                                'a_delta': e[i, local, :, ki].mean(), 'b_delta': e[j, local, :, ki].mean(),
                                **{kk: float(v[local, ki]) for kk, v in st1.items()},
                                'same_direction_other_axis': int(np.sum(sign(cm[:, local, ki]) == sign(st1['mean'][local, ki])))})
    eff = pd.DataFrame(eff)
    eff['q'] = bh(eff.p)
    out['effect_differences'] = eff
    return out


def robust(g, cells, pc_thresholds=(), tier_pc=None, n_boot=10000, seed=20260909):
    """Effects that hold across every model marginal and every language marginal.

    Marginals are prompt-level means over the other axis; an axis with one level
    contributes no marginals. The intersection-union test takes the largest
    marginal p when every marginal agrees with the pooled sign. Partial
    conjunction (at least r of the M x L cells) uses one-sided Wilcoxon p-values
    combined with Bonferroni's bound on the largest ones. Tier A needs the
    BY-corrected IUT and the partial conjunction at `tier_pc` cells (24 of 30
    in the Sep 16 analysis).
    """
    M, L = g.shape
    NC = len(g.categories)
    KEYS = ('mean', 'sd', 'ci_low', 'ci_high', 'p', 'dz')
    pooled = {k: np.empty((NC, g.K)) for k in KEYS}
    mst = {k: np.empty((M, NC, g.K)) for k in KEYS}
    lst = {k: np.empty((L, NC, g.K)) for k in KEYS}
    cell_one = np.empty((M, L, NC, g.K))
    for f in FIELDS:
        _, _, dl, cat_idx = g.field(f)
        p_ = one_sample(dl.mean(axis=(0, 1)), axis=1)
        ms = one_sample(dl.mean(axis=1), axis=2)
        ls = one_sample(dl.mean(axis=0), axis=2)
        for local, ci in enumerate(cat_idx):
            for k in KEYS:
                pooled[k][ci] = p_[k][local]
                mst[k][:, ci] = ms[k][:, local]
                lst[k][:, ci] = ls[k][:, local]
        direction_f = sign(p_['mean'])
        for mi, li, (local, ci), ki in itertools.product(range(M), range(L), enumerate(cat_idx), range(g.K)):
            x = dl[mi, li, local, :, ki]
            alt = 'greater' if direction_f[local, ki] > 0 else 'less'
            cell_one[mi, li, ci, ki] = signed_rank(x, alternative=alt)
    direction = sign(pooled['mean'])
    msign = sign(mst['mean']) == direction[None]
    lsign = sign(lst['mean']) == direction[None]
    marg_p = mst['p'].max(0) if M > 1 else np.zeros((NC, g.K))
    if L > 1:
        marg_p = np.maximum(marg_p, lst['p'].max(0))
    agree_all = msign.all(0) & (lsign.all(0) if L > 1 else True)
    marg_p = np.where(agree_all & (direction != 0), marg_p, 1.)
    means = g.cell_means()
    cell_sign = sign(means) == direction[None, None]
    ci_map = {(f, c): i for i, (f, c) in enumerate(g.categories)}
    cell_q = np.empty((M, L, NC, g.K))
    for r in cells.itertuples():
        cell_q[g.models.index(r.model), g.langs.index(r.language), ci_map[(r.field, r.category)],
               g.metrics.index(r.metric)] = getattr(r, CELL_Q)
    ncell = M * L
    sp = np.sort(cell_one.reshape(ncell, NC, g.K), axis=0)
    pc = {r: np.minimum(1., 2 * (ncell + 1 - r) * sp[r - 1]) for r in pc_thresholds}
    rng = np.random.default_rng(seed)
    _, _, cdl = g.common
    npr = g.n_common
    pp = cdl.mean((0, 1)).transpose(1, 0, 2).reshape(npr, -1)
    w = rng.multinomial(npr, np.full(npr, 1 / npr), size=n_boot) / npr
    lo, hi = np.quantile(np.einsum('bp,pk->bk', w, pp), [.025, .975], axis=0).reshape(2, NC, g.K)
    mq, mby, pq = bh(marg_p), by(marg_p), bh(pooled['p'])
    pcq = {r: bh(v) for r, v in pc.items()}
    rows = []
    field_of = {ci: f for f in FIELDS for ci in g.cat_of_field[f]}
    for ci, (f, c) in enumerate(g.categories):
        for ki, k in enumerate(g.metrics):
            sig = cell_q[:, :, ci, ki] < .05
            same = cell_sign[:, :, ci, ki]
            row = {'field': f, 'category': c, 'metric': k, 'n_prompts': g.n_field(field_of[ci]),
                   **{kk: float(v[ci, ki]) for kk, v in pooled.items()}, 'pooled_q': pq[ci, ki],
                   'bootstrap_low': lo[ci, ki], 'bootstrap_high': hi[ci, ki],
                   'cells': ncell, 'same_direction_cells': int(same.sum()),
                   'sig_same_direction_cells': int((same & sig).sum()), 'sig_opposite_cells': int((~same & sig).sum()),
                   'cell_min': means[:, :, ci, ki].min(), 'cell_max': means[:, :, ci, ki].max(),
                   'models_same_direction': int(msign[:, ci, ki].sum()),
                   'models_significant': int(((mst['p'][:, ci, ki] < .05) & msign[:, ci, ki]).sum()),
                   'languages_same_direction': int(lsign[:, ci, ki].sum()) if L > 1 else None,
                   'languages_significant': int(((lst['p'][:, ci, ki] < .05) & lsign[:, ci, ki]).sum()) if L > 1 else None,
                   'marginal_iut_p': marg_p[ci, ki], 'marginal_iut_q': mq[ci, ki], 'marginal_iut_by': mby[ci, ki]}
            for m_i, m in enumerate(g.models):
                row[f'delta_{m}'] = mst['mean'][m_i, ci, ki]
            for r in pc:
                row[f'pc_{r}_q'] = pcq[r][ci, ki]
            rows.append(row)
    df = pd.DataFrame(rows)
    df['robust_bh'] = df.marginal_iut_q < .05
    df['robust_by'] = df.marginal_iut_by < .05
    df['robust_pc'] = (df[f'pc_{tier_pc}_q'] < .05) if tier_pc else False
    df['tier'] = np.select([df.robust_by & df.robust_pc, df.robust_by, df.robust_bh], ['A', 'B', 'C'], 'D')
    df['abs_mean'] = df['mean'].abs()
    df = df.sort_values(['robust_by', 'robust_bh', 'robust_pc', 'sig_same_direction_cells',
                         'same_direction_cells', 'abs_mean'], ascending=False).reset_index(drop=True)
    df.insert(0, 'rank', np.arange(1, len(df) + 1))
    return df


def category_contrasts(g):
    """Within-field category A minus category B, with the same marginal IUT."""
    M, L = g.shape
    rows = []
    for f in FIELDS:
        _, d, _, cat_idx = g.field(f)
        for la, lb in itertools.combinations(range(len(cat_idx)), 2):
            x = d[:, :, la] - d[:, :, lb]
            pooled = one_sample(x.mean((0, 1)))
            ms = one_sample(x.mean(1), axis=1)
            ls = one_sample(x.mean(0), axis=1)
            direction = sign(pooled['mean'])
            same = (sign(ms['mean']) == direction).all(0)
            p = ms['p'].max(0) if M > 1 else np.zeros(g.K)
            if L > 1:
                same = same & (sign(ls['mean']) == direction).all(0)
                p = np.maximum(p, ls['p'].max(0))
            p = np.where(same & (direction != 0), p, 1.)
            for ki, k in enumerate(g.metrics):
                rows.append({'field': f, 'a': g.categories[cat_idx[la]][1], 'b': g.categories[cat_idx[lb]][1],
                             'metric': k, 'n_prompts': g.n_field(f),
                             **{kk: float(v[ki]) for kk, v in pooled.items()}, 'marginal_iut_p': p[ki],
                             'same_direction_cells': int(np.sum(sign(x.mean(2)[:, :, ki]) == direction[ki]))})
    df = pd.DataFrame(rows)
    df['q'] = bh(df.p)
    df['marginal_iut_q'] = bh(df.marginal_iut_p)
    return df
