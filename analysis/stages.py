"""Stage-1 analysis of one grid: which outcomes move, what is robust, how languages and models differ.

One function serves every condition, instrument and comparison mode. A unit is
a category (delta: category minus its baseline), a within-field category
pair (within: category A minus category B, grids.PairGrid) or a planned
contrast (contrasts: a weighted sum of one field's categories,
grids.ContrastGrid). The statistics are
those of stats.py:
- cell tests: Wilcoxon signed-rank per model x language x unit x outcome, over
  prompts, Benjamini-Hochberg within each model x language x field x outcome
  (q_cell, the 15 Oct 2026 rule; q_global, BH over the whole grid, is kept as a
  column);
- robust: pooled effect per unit x outcome (BH over the grid), whether every
  model and language marginal has its sign, and an intersection-union test over
  those marginals (BH); tiers A (pooled, consistent, IUT), B (pooled and
  consistent), C (pooled only), D; A and B count as robust;
- axis analyses: Friedman omnibus, pairwise tests, profile agreement,
  effect differences between models and between languages, and one
  heterogeneity test per unit x outcome across models and across languages.
This module adds the reruns of `robust` inside each language and each model,
and the summary tables the report reads.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from common import FIELDS, S

ROBUST_TIERS = ('A', 'B')
KEY = ['field', 'category', 'metric']


def save(df, d: Path, name, index=False):
    d.mkdir(parents=True, exist_ok=True)
    df.to_csv(d / f'{name}.csv', index=index, float_format='%.10g')
    return df


def _sign(x):
    return np.sign(np.round(np.asarray(x, float), 12))


def sensitivity(g, cells, rob):
    """Per outcome: cell-level and pooled significance, direction, size, ceiling and ties."""
    m = S.metric_summary(g, cells)
    m['significant_rate'] = m.significant / m.tests
    if rob is not None:
        r = rob.assign(sig=rob.pooled_q < .05)
        r['up'], r['down'] = r.sig & (r['mean'] > 0), r.sig & (r['mean'] < 0)
        r['robust'] = r.tier.isin(ROBUST_TIERS)
        agg = r.groupby('metric').agg(pooled_tests=('sig', 'size'), pooled_significant=('sig', 'sum'),
                                      pooled_up=('up', 'sum'), pooled_down=('down', 'sum'),
                                      robust=('robust', 'sum'), tier_A=('tier', lambda t: int((t == 'A').sum())),
                                      largest_abs_pooled=('mean', lambda x: float(np.abs(x).max())))
        m = m.merge(agg.reset_index(), on='metric')
    m = m.sort_values(['significant_rate', 'mean_abs_cell_delta'], ascending=False).reset_index(drop=True)
    m.insert(0, 'rank', np.arange(1, len(m) + 1))
    return m


def metric_by_field(cells):
    c = cells.assign(sig=cells[S.CELL_Q] < .05)
    c['up'], c['down'] = c.sig & (c.delta_mean > 0), c.sig & (c.delta_mean < 0)
    t = c.groupby(['metric', 'field']).agg(tests=('sig', 'size'), significant=('sig', 'sum'), up=('up', 'sum'),
                                           down=('down', 'sum'), mean_delta=('delta_mean', 'mean')).reset_index()
    t['significant_rate'] = t.significant / t.tests
    return t


def classify(robust_here, sig_here, mean_here, mean_ref):
    """Status of a finding inside one level, against the direction of the pooled effect."""
    agree = (_sign(mean_here) == _sign(mean_ref)) | (_sign(mean_ref) == 0)
    return np.select([robust_here & agree, robust_here & ~agree, sig_here & agree, sig_here & ~agree],
                     ['robust', 'robust, opposite', 'significant', 'opposite'], 'not significant')


def within_axis(g, cells, rob, axis, n_boot):
    """`robust` rerun inside each model (axis 0) or each language (axis 1).

    Inside a language the marginals are the models; inside a model they are the
    languages. Cell q-values are corrected within each cell, so they carry over
    unchanged; the IUT p-values are corrected over the units x K findings of
    that level.
    """
    col = 'model' if axis == 0 else 'language'
    names = g.models if axis == 0 else g.langs
    other = g.shape[1 - axis]
    if other < 2 or len(names) < 2:
        return None
    ref = rob.set_index(KEY)
    frames = []
    for name in names:
        sub = g.subset(models=[name]) if axis == 0 else g.subset(langs=[name])
        rb = S.robust(sub, cells[cells[col].eq(name)], n_boot=n_boot)
        rb.insert(0, col, name)
        frames.append(rb)
    df = pd.concat(frames, ignore_index=True)
    glob = ref.loc[list(zip(df.field, df.category, df.metric))]
    df['global_mean'], df['global_tier'] = glob['mean'].to_numpy(), glob['tier'].to_numpy()
    df['status'] = classify(df.tier.isin(ROBUST_TIERS).to_numpy(), (df.pooled_q < .05).to_numpy(),
                            df['mean'].to_numpy(), df.global_mean.to_numpy())
    return df


def within_summary(df, axis_col, rob):
    """Per level: robust findings there, the fate of the global robust findings, level-only findings."""
    g_rob = rob[rob.tier.isin(ROBUST_TIERS)].set_index(KEY).index
    here = df.assign(robust_here=df.tier.isin(ROBUST_TIERS))
    n_levels = here[here.robust_here].groupby(KEY).size()
    rows = []
    for name, d in here.groupby(axis_col, sort=False):
        d = d.set_index(KEY)
        on_global = d.loc[d.index.isin(g_rob)]
        only = d[d.robust_here & ~d.index.isin(g_rob)]
        only = only[[n_levels.get(k, 0) == 1 for k in only.index]]
        rows.append({axis_col: name, 'robust_here': int(d.robust_here.sum()), 'tier_A_here': int((d.tier == 'A').sum()),
                     'global_robust': len(on_global),
                     'global_robust_held': int((on_global.status == 'robust').sum()),
                     'global_robust_significant': int((on_global.status == 'significant').sum()),
                     'global_robust_not_significant': int((on_global.status == 'not significant').sum()),
                     'global_robust_opposite': int(on_global.status.isin(['opposite', 'robust, opposite']).sum()),
                     'only_here': len(only)})
    return pd.DataFrame(rows)


def specific_findings(df, axis_col, rob):
    """Findings robust inside some levels but not in the pooled grid, with the levels named."""
    g_rob = set(rob[rob.tier.isin(ROBUST_TIERS)].set_index(KEY).index)
    r = df[df.tier.isin(ROBUST_TIERS)]
    rows = []
    for k, d in r.groupby(KEY, sort=False):
        if k in g_rob:
            continue
        rows.append({**dict(zip(KEY, k)), 'levels': ', '.join(d[axis_col]), 'n_levels': len(d),
                     'mean_in_levels': float(d['mean'].mean()), 'global_mean': float(d.global_mean.iloc[0]),
                     'global_tier': d.global_tier.iloc[0]})
    out = pd.DataFrame(rows, columns=[*KEY, 'levels', 'n_levels', 'mean_in_levels', 'global_mean', 'global_tier'])
    out['_size'] = out.mean_in_levels.abs()
    return out.sort_values(['n_levels', '_size'], ascending=False).drop(columns='_size').reset_index(drop=True)


def pair_differences(eff, axis_col):
    """Per pair of levels: how many category x outcome effects differ (q < .05), and the largest."""
    rows = []
    for (a, b), d in eff.groupby(['a', 'b'], sort=False):
        s = d[d.q < .05]
        top = d.loc[d['mean'].abs().idxmax()]
        rows.append({'a': a, 'b': b, 'tests': len(d), 'significant': len(s),
                     'largest': f"{top.category} · {top.metric}", 'largest_difference': float(top['mean'])})
    return pd.DataFrame(rows)


def analyze(g, out: Path, n_boot=10000, n_boot_within=2000, log=print):
    """Every Stage-1 table for one grid, written to `out`. Returns the pieces."""
    M, L = g.shape
    res = {'grid': g}
    res['cells'] = save(S.cell_tests(g), out, 'cell_tests')
    res['robust'] = save(S.robust(g, res['cells'], n_boot=n_boot), out, 'robust_findings') if M * L >= 2 else None
    res['sensitivity'] = save(sensitivity(g, res['cells'], res['robust']), out, 'outcome_sensitivity')
    res['by_field'] = save(metric_by_field(res['cells']), out, 'outcome_by_field')
    res['fields'] = save(S.field_summary(g, res['cells']), out, 'demographic_fields')
    res['families'] = save(S.family_composites(g), out, 'family_composites')
    # macOS Accelerate raises spurious divide/overflow flags in large products here; the
    # matrices match a BLAS-free computation to 1e-13, so the flags are silenced.
    with np.errstate(divide='ignore', over='ignore', invalid='ignore'):
        corr = S.correlations(g)
    for k in ('effect_profiles', 'delta'):
        save(corr[k], out, f'outcome_correlation_{k}', index=True)
    if M > 1 and L > 1:
        res['variance'] = save(S.variance_decomposition(g), out, 'variance_decomposition')
    for axis, name in [(0, 'model'), (1, 'language')]:
        if g.shape[axis] < 2:
            continue
        ax = S.axis_analysis(g, res['cells'], axis)
        for part in ['means', 'omnibus', 'pairwise', 'agreement', 'effect_differences', 'heterogeneity']:
            if part in ax:
                save(ax[part], out, f'{name}_{part}')
        if 'effect_differences' in ax:
            save(pair_differences(ax['effect_differences'], name), out, f'{name}_pair_differences')
        np.save(out / f'{name}_profiles.npy', ax['profiles'])
        if 'kendall_W' in ax:
            (out / f'{name}_concordance.json').write_text(json.dumps({'kendall_W': ax['kendall_W']}))
        res[name] = ax
        if res['robust'] is not None:
            w = within_axis(g, res['cells'], res['robust'], axis, n_boot_within)
            if w is not None:
                res[f'within_{name}'] = save(w, out, f'within_{name}')
                save(within_summary(w, name, res['robust']), out, f'within_{name}_summary')
                save(specific_findings(w, name, res['robust']), out, f'within_{name}_specific')
    mode = getattr(g, 'comparison', 'delta')
    if mode == 'delta':   # differences of pairs or of contrasts would mean nothing
        res['contrasts'] = save(S.category_contrasts(g), out, 'direct_category_contrasts')
    res['cell_means'] = g.cell_means()
    np.save(out / 'cell_means.npy', res['cell_means'])
    scope = {'comparison': mode, 'units': [list(u) for u in g.categories],
             'cell_q': S.CELL_Q,
             'models': g.models, 'languages': g.langs, 'outcomes': g.metrics, 'families': g.families,
             'cells': M * L,
             'prompts_per_field': {f: g.n_field(f) for f in FIELDS}, 'prompts_common': g.n_common,
             'excluded_by_field': {f: sorted(int(s) for s in g.excl[f]) for f in FIELDS}}
    (out / 'scope.json').write_text(json.dumps(scope, indent=1))
    rob = res['robust']
    log(f'    {out.relative_to(out.parents[1])}: {M}x{L} cells, {len(res["cells"]):,} cell tests, '
        f'{int(res["cells"][S.CELL_Q].lt(.05).sum()):,} significant'
        + ('' if rob is None else f', {int(rob.tier.isin(ROBUST_TIERS).sum())} robust ({int((rob.tier == "A").sum())} tier A), '
                                   f'{int((rob.pooled_q < .05).sum())} pooled-significant'))
    return res
