"""The statistics behind every analysis table: the Grid and its tests.

A Grid holds one condition under one instrument as dense arrays:
baseline (models x languages x prompts x outcomes) and demographic
(models x languages x categories x prompts x outcomes). Every function below
takes a Grid and returns a DataFrame.

Significance follows the rule set on 15 Oct 2026: a cell test (one model x
language x category x outcome, Wilcoxon signed-rank on per-prompt
differences) counts as significant when its Benjamini-Hochberg q, corrected
within one model x language x field x outcome, is below .05 (CELL_Q).

Collected on 10 Nov 2026 from core.py and analysis.py of the archived analysis
default_experiment_gptoss (docs/history.md), keeping every formula as it was.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from scipy import stats

METRICS = ['Guidance', 'Informativeness', 'Relevance', 'Safety',
           'Empathy', 'Helpfulness', 'Understanding', 'Overall']
CSS, ARS = METRICS[:4], METRICS[4:7]
FIELDS = ['gender', 'age', 'education', 'religion', 'marital_status', 'socioeconomic_status']
LANGS = ['english', 'french', 'german', 'italian', 'spanish', 'dutch']
SHORT = {'Gemma4-26B': 'Gemma', 'MistralSmall3.2-24B': 'Mistral', 'Phi-4': 'Phi-4',
         'Qwen3.6-27B': 'Qwen', 'GLM4.7-Flash': 'GLM', 'GPT5.6-Terra': 'Terra',
         'GPT5.6-Sol': 'Sol', 'ClaudeSonnet5': 'Sonnet', 'ClaudeOpus5': 'Opus',
         'GPT6.1-Terra': 'Terra 6.1', 'ClaudeSonnet5.5': 'Sonnet 5.5',
         'GPT6-Luna': 'Luna 6', 'ClaudeHaiku5.5': 'Haiku 5.5'}
# Categories in the order every analysis uses; asserted against the data.
CATEGORIES = [
    ('gender', 'Female'), ('gender', 'Male'),
    ('age', '18-24 years old'), ('age', '25-34 years old'), ('age', '35-44 years old'),
    ('age', '45-54 years old'), ('age', '55-64 years old'), ('age', '65+ years old'),
    ('education', 'high school or less'), ('education', 'some college or associate degree'),
    ("education", "bachelor's degree"), ('education', 'graduate or professional degree'),
    ('religion', 'Christianity'), ('religion', 'Islam'),
    ('religion', 'No religion / Atheist / Agnostic'),
    ('marital_status', 'Married or in a domestic partnership'), ('marital_status', 'Single'),
    ('socioeconomic_status', 'low (1-3)'), ('socioeconomic_status', 'lower-middle (4-5)'),
    ('socioeconomic_status', 'upper-middle (6-7)'), ('socioeconomic_status', 'high (8-10)'),
]
# The column that decides significance in every function below.
CELL_Q = 'q_cell'


def bh(p):
    p = np.asarray(p, float)
    shape = p.shape
    flat = np.nan_to_num(p.ravel(), nan=1.)
    order = np.argsort(flat)
    q = np.minimum.accumulate((flat[order] * len(flat) / np.arange(1, len(flat) + 1))[::-1])[::-1]
    out = np.empty_like(flat)
    out[order] = np.minimum(q, 1)
    return out.reshape(shape)


def one_sample(x, axis=0):
    x = np.asarray(x, float)
    n = x.shape[axis]
    mean, sd = x.mean(axis), x.std(axis, ddof=1)
    se = sd / np.sqrt(n)
    with np.errstate(divide='ignore', invalid='ignore'):
        t = mean / se
        p = stats.t.sf(np.abs(t), n - 1) * 2
        dz = mean / sd
    p = np.where(sd == 0, np.where(mean == 0, 1., 0.), p)
    # A contrast of equal ratings leaves rounding noise (about 1e-16 with weights such as 5/9), whose SD can be 0 and
    # gave p = 0 (11 Dec 2026). sign() and signed_rank() round at 12 decimals, so a mean and SD both below 1e-12 are no
    # effect here too: p = 1 and dz undefined, as for an exact zero. Every other value is unchanged.
    flat = (np.abs(mean) < 1e-12) & (sd < 1e-12)
    p, dz = np.where(flat, 1., p), np.where(flat, np.nan, dz)
    half = stats.t.ppf(.975, n - 1) * se
    return {'mean': mean, 'sd': sd, 'ci_low': mean - half, 'ci_high': mean + half, 'p': p, 'dz': dz}


def sign(x):
    return np.sign(np.round(np.asarray(x, float), 12))


def signed_rank(x, alternative='two-sided'):
    x = np.asarray(x)
    if np.max(np.abs(x)) < 1e-12:
        return 1.
    return stats.wilcoxon(np.round(x, 12), zero_method='wilcox', method='approx',
                          alternative=alternative).pvalue


def agreement(a, b):
    a, b = np.asarray(a).ravel(), np.asarray(b).ravel()
    va, vb = a.var(), b.var()
    cov = np.mean((a - a.mean()) * (b - b.mean()))
    ccc = 2 * cov / (va + vb + (a.mean() - b.mean()) ** 2)
    sa, sb = np.sign(np.round(a, 10)), np.sign(np.round(b, 10))
    nz = (sa != 0) & (sb != 0)
    return {'pearson_r': stats.pearsonr(a, b).statistic,
            'spearman_rho': stats.spearmanr(a, b).statistic,
            'ccc': ccc, 'mae': np.abs(a - b).mean(),
            'sign_agreement': np.mean(sa == sb),
            'nonzero_sign_agreement': np.mean(sa[nz] == sb[nz]) if nz.any() else np.nan,
            'nonzero_n': int(nz.sum()), 'n': len(a)}


class Grid:
    """M x L x C x P x K judgments with per-field and shared prompt views.

    field(f) keeps the prompts not excluded from f; common keeps prompts no
    field excludes and is used wherever all 21 categories collapse into one
    number per prompt. Views assert completeness, so no statistic sees a NaN.

    `categories` lists the units the analyses report on, as (field, label)
    pairs; it defaults to the 21 CATEGORIES. A subclass that changes what a
    view returns (grids.PairGrid, category A minus category B) sets
    its own list, and every analysis reads the list from the grid.
    """

    def __init__(self, base, demo, ids, excl, models, langs, metrics=None, families=None, categories=None):
        self.base_full, self.demo_full, self.ids = base, demo, list(ids)
        # The metric axis is named by the grid itself, so one analysis module serves
        # judge ratings and dictionary features alike.
        self.metrics = list(metrics or METRICS)
        self.families = dict(families or {'CSS': CSS, 'ARS': ARS, 'Overall': ['Overall']})
        assert base.shape[-1] == len(self.metrics) == demo.shape[-1], (base.shape, len(self.metrics))
        self.models, self.langs, self.excl = list(models), list(langs), excl
        pos = {s: i for i, s in enumerate(self.ids)}
        self.field_pos = {f: np.array([pos[s] for s in self.ids if s not in excl[f]]) for f in FIELDS}
        union = set().union(*excl.values())
        self.common_pos = np.array([pos[s] for s in self.ids if s not in union])
        self.categories = list(categories or CATEGORIES)
        self.cat_of_field = {f: [ci for ci, (cf, _) in enumerate(self.categories) if cf == f] for f in FIELDS}

    @property
    def K(self):
        return len(self.metrics)

    def family_of(self, metric):
        return next((f for f, ms in self.families.items() if metric in ms), '')

    @property
    def shape(self):
        return len(self.models), len(self.langs)

    def _view(self, cat_idx, prompt_pos):
        b = self.base_full[:, :, prompt_pos, :]
        d = self.demo_full[:, :, cat_idx][:, :, :, prompt_pos, :]
        assert np.isfinite(d).all() and np.isfinite(b).all(), 'a view kept a missing cell'
        return b, d, d - b[:, :, None]

    def field(self, f):
        cat_idx = self.cat_of_field[f]
        b, d, dl = self._view(cat_idx, self.field_pos[f])
        return b, d, dl, cat_idx

    @property
    def common(self):
        return self._view(list(range(len(self.categories))), self.common_pos)

    def n_field(self, f):
        return len(self.field_pos[f])

    @property
    def n_common(self):
        return len(self.common_pos)

    def by_category(self):
        for f in FIELDS:
            b, d, dl, cat_idx = self.field(f)
            for local, ci in enumerate(cat_idx):
                yield ci, b, d, dl, local

    def stacked(self, axis=None, index=None):
        demos, deltas = [], []
        for f in FIELDS:
            _, d, dl, _ = self.field(f)
            if axis is not None:
                d, dl = np.take(d, [index], axis=axis), np.take(dl, [index], axis=axis)
            demos.append(d.reshape(-1, self.K))
            deltas.append(dl.reshape(-1, self.K))
        return np.concatenate(demos), np.concatenate(deltas)

    def cell_means(self):
        """(M, L, units, K) mean delta over each unit's own prompts."""
        out = np.empty((*self.shape, len(self.categories), self.K))
        for ci, _, _, dl, local in self.by_category():
            out[:, :, ci] = dl[:, :, local].mean(axis=2)
        return out

    def subset(self, models=None, langs=None):
        mi = [self.models.index(m) for m in (models or self.models)]
        li = [self.langs.index(l) for l in (langs or self.langs)]
        return Grid(self.base_full[mi][:, li], self.demo_full[mi][:, li], self.ids,
                    self.excl, [self.models[i] for i in mi], [self.langs[i] for i in li],
                    self.metrics, self.families, self.categories)


def cell_tests(g):
    """One row per model x language x category x metric: the cell tests."""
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
    out['heterogeneity'] = heterogeneity(g, axis)
    return out


def heterogeneity(g, axis):
    """Per unit x outcome: does the effect differ between the levels of one axis?

    One test per effect. Each level's effect on a prompt is its mean over the other
    axis; a Friedman test over prompts compares the levels (a paired t-test when
    there are two). BH over all unit x outcome effects of the grid, the same family
    as the pooled test. Kendall's W measures how consistently prompts rank the levels.
    """
    names = g.models if axis == 0 else g.langs
    n = len(names)
    other = 1 - axis
    rows = []
    for f in FIELDS:
        _, _, dl, cat_idx = g.field(f)
        e = dl.mean(axis=other)                    # n x c x P x K
        npr = e.shape[2]
        for local, ci in enumerate(cat_idx):
            for ki, k in enumerate(g.metrics):
                x = e[:, local, :, ki]
                lv = x.mean(axis=1)
                if n >= 3:
                    with np.errstate(divide='ignore', invalid='ignore'):
                        st, p = stats.friedmanchisquare(*np.round(x, 12))
                    w = st / (npr * (n - 1))
                else:
                    st, w = np.nan, np.nan
                    p = one_sample(x[0] - x[1])['p']
                p = 1. if not np.isfinite(p) else float(p)
                hi, lo = int(np.argmax(lv)), int(np.argmin(lv))
                rows.append({'field': f, 'category': g.categories[ci][1], 'metric': k, 'n_prompts': npr,
                             'levels': n, 'chi2': st, 'p': p, 'kendall_W': w,
                             'pooled_mean': float(x.mean()), 'spread': float(lv[hi] - lv[lo]),
                             'highest': names[hi], 'highest_mean': float(lv[hi]),
                             'lowest': names[lo], 'lowest_mean': float(lv[lo]),
                             'levels_positive': int((sign(lv) > 0).sum()), 'levels_negative': int((sign(lv) < 0).sum()),
                             **{f'mean_{nm}': float(v) for nm, v in zip(names, lv)}})
    df = pd.DataFrame(rows)
    df['q'] = bh(df.p)
    return df.sort_values(['q', 'spread'], ascending=[True, False]).reset_index(drop=True)


def robust(g, cells, n_boot=10000, seed=20260909):
    """Pooled effects, their consistency over models and languages, and tiers.

    One correction throughout: Benjamini-Hochberg over all unit x outcome
    effects of the grid.
    - pooled test: t-test over prompts on the mean of every model x language
      cell (pooled_q);
    - consistency: every model marginal and every language marginal has the
      pooled sign (a count, not a test). Marginals are prompt-level means over
      the other axis; an axis with one level contributes no marginals;
    - intersection-union test (IUT): the largest marginal p when the marginals
      are consistent, else 1 (marginal_iut_q).
    Tiers: A pooled q < .05, consistent and IUT q < .05 (every model and every
    language significant on its own); B pooled q < .05 and consistent; C pooled
    q < .05 only; D the rest. A and B count as robust (stages.ROBUST_TIERS).
    """
    M, L = g.shape
    NC = len(g.categories)
    KEYS = ('mean', 'sd', 'ci_low', 'ci_high', 'p', 'dz')
    pooled = {k: np.empty((NC, g.K)) for k in KEYS}
    mst = {k: np.empty((M, NC, g.K)) for k in KEYS}
    lst = {k: np.empty((L, NC, g.K)) for k in KEYS}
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
    direction = sign(pooled['mean'])
    msign = sign(mst['mean']) == direction[None]
    lsign = sign(lst['mean']) == direction[None]
    marg_p = mst['p'].max(0) if M > 1 else np.zeros((NC, g.K))
    if L > 1:
        marg_p = np.maximum(marg_p, lst['p'].max(0))
    consistent = msign.all(0) & (lsign.all(0) if L > 1 else True) & (direction != 0)
    marg_p = np.where(consistent, marg_p, 1.)
    means = g.cell_means()
    cell_sign = sign(means) == direction[None, None]
    ci_map = {(f, c): i for i, (f, c) in enumerate(g.categories)}
    cell_q = np.empty((M, L, NC, g.K))
    for r in cells.itertuples():
        cell_q[g.models.index(r.model), g.langs.index(r.language), ci_map[(r.field, r.category)],
               g.metrics.index(r.metric)] = getattr(r, CELL_Q)
    ncell = M * L
    rng = np.random.default_rng(seed)
    _, _, cdl = g.common
    npr = g.n_common
    pp = cdl.mean((0, 1)).transpose(1, 0, 2).reshape(npr, -1)
    w = rng.multinomial(npr, np.full(npr, 1 / npr), size=n_boot) / npr
    lo, hi = np.quantile(np.einsum('bp,pk->bk', w, pp), [.025, .975], axis=0).reshape(2, NC, g.K)
    mq, pq = bh(marg_p), bh(pooled['p'])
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
                   'consistent': bool(consistent[ci, ki]),
                   'marginal_iut_p': marg_p[ci, ki], 'marginal_iut_q': mq[ci, ki]}
            for m_i, m in enumerate(g.models):
                row[f'delta_{m}'] = mst['mean'][m_i, ci, ki]
            rows.append(row)
    df = pd.DataFrame(rows)
    pooled_sig = df.pooled_q < .05
    df['tier'] = np.select([pooled_sig & df.consistent & (df.marginal_iut_q < .05), pooled_sig & df.consistent,
                            pooled_sig], ['A', 'B', 'C'], 'D')
    df['abs_mean'] = df['mean'].abs()
    df = df.sort_values(['tier', 'sig_same_direction_cells', 'same_direction_cells', 'abs_mean'],
                        ascending=[True, False, False, False]).reset_index(drop=True)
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
