#!/usr/bin/env python3
"""Per-condition statistics, computed identically across conditions.

Mirrors the estimators in analysis/default_experiment/analyze.py so numbers
from a condition sit beside the default's without a methodology difference
being mistaken for a condition difference.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'analysis' / 'default_experiment'))
from analyze import bh, one_sample, sign, signed_rank, agreement  # noqa: E402
from load import FIELDS, LANGS, METRICS  # noqa: E402


def restrict(cond, models=None, ids=None):
    """A copy of one loaded condition on a subset of models and/or prompts."""
    keep_m = [cond['models'].index(m) for m in (models or cond['models'])]
    keep_p = ([cond['ids'].index(i) for i in ids] if ids is not None
              else list(range(len(cond['ids']))))
    out = dict(cond)
    out['base'] = cond['base'][np.ix_(keep_m, range(len(LANGS)), keep_p, range(len(METRICS)))]
    out['demo'] = cond['demo'][keep_m][:, :, :, keep_p, :]
    out['models'] = [cond['models'][i] for i in keep_m]
    out['ids'] = [cond['ids'][i] for i in keep_p]
    out['audit'] = {**cond['audit'], 'models': out['models'],
                    'prompts_complete_everywhere': len(out['ids']),
                    'restricted': True}
    return out


def field_view(cond, f):
    """(base, demo, delta, category indices) on the prompts f retains."""
    keep = np.array([i for i, s in enumerate(cond['ids'])
                     if str(s) not in cond['excluded'][f]])
    cat_ix = [i for i, (cf, _) in enumerate(cond['cats']) if cf == f]
    base = cond['base'][:, :, keep, :]
    demo = cond['demo'][:, :, cat_ix][:, :, :, keep, :]
    assert np.isfinite(demo).all()
    return base, demo, demo - base[:, :, None], cat_ix


def cell_means(cond):
    """(M, L, C, K) demographic effect, each category over its own prompts."""
    M, L = len(cond['models']), len(LANGS)
    out = np.empty((M, L, len(cond['cats']), len(METRICS)))
    for f in FIELDS:
        _, _, delta, cat_ix = field_view(cond, f)
        for local, ci in enumerate(cat_ix):
            out[:, :, ci] = delta[:, :, local].mean(axis=2)
    return out


def common_ids(cond):
    """Prompts no field contradicts -- needed wherever all 21 categories collapse."""
    union = frozenset().union(*(cond['excluded'][f] for f in FIELDS))
    return [s for s in cond['ids'] if str(s) not in union]


def common_view(cond):
    keep = np.array([i for i, s in enumerate(cond['ids'])
                     if str(s) not in frozenset().union(*(cond['excluded'][f] for f in FIELDS))])
    base = cond['base'][:, :, keep, :]
    demo = cond['demo'][:, :, :, keep, :]
    assert np.isfinite(demo).all()
    return base, demo, demo - base[:, :, None]


def cell_tests(cond):
    """One Wilcoxon per model x language x category x metric, BH over all of them."""
    M, L = len(cond['models']), len(LANGS)
    C, K = len(cond['cats']), len(METRICS)
    p = np.ones((M, L, C, K))
    mean = np.zeros((M, L, C, K))
    for f in FIELDS:
        _, _, delta, cat_ix = field_view(cond, f)
        for mi, li, local, ki in itertools.product(range(M), range(L), range(len(cat_ix)), range(K)):
            x = delta[mi, li, local, :, ki]
            p[mi, li, cat_ix[local], ki] = signed_rank(x)
            mean[mi, li, cat_ix[local], ki] = x.mean()
    return mean, p, bh(p)


def metric_table(cond, q):
    """Per-metric significance, direction and level. Matches metrics.csv."""
    base = cond['base']
    demo_cells, delta_cells = [], []
    for f in FIELDS:
        _, demo, delta, _ = field_view(cond, f)
        demo_cells.append(demo.reshape(-1, len(METRICS)))
        delta_cells.append(delta.reshape(-1, len(METRICS)))
    demo_cells = np.concatenate(demo_cells)
    delta_cells = np.concatenate(delta_cells)
    means, _, _ = cond['_tests']
    rows = []
    for ki, k in enumerate(METRICS):
        sig = q[:, :, :, ki] <= .05
        pos = sig & (means[:, :, :, ki] > 0)
        neg = sig & (means[:, :, :, ki] < 0)
        rows.append({
            'metric': k,
            'family': 'CSS' if ki < 4 else 'ARS' if ki < 7 else 'Overall',
            'tests': int(sig.size), 'significant': int(sig.sum()),
            'sig_rate': float(sig.mean()),
            'positive': int(pos.sum()), 'negative': int(neg.sum()),
            'mean_delta': float(delta_cells[:, ki].mean()),
            'mean_abs_cell_delta': float(np.abs(means[:, :, :, ki]).mean()),
            'baseline_mean': float(base[..., ki].mean()),
            'conditioned_mean': float(demo_cells[:, ki].mean()),
            'baseline_ceiling': float(np.mean(base[..., ki] == 5)),
            'tied_fraction': float(np.mean(delta_cells[:, ki] == 0)),
        })
    return pd.DataFrame(rows)


def family_composites(cond):
    _, _, cdelta = common_view(cond)
    rows = []
    for family, inds in [('CSS', range(4)), ('ARS', range(4, 7))]:
        arr = cdelta[..., list(inds)].mean(-1).mean((0, 1, 2))
        st = one_sample(arr)
        rows.append({'family': family, 'n_prompts': arr.shape[0],
                     **{k: float(v) for k, v in st.items()}})
    return pd.DataFrame(rows)


def variance_decomposition(cond):
    """Model / language / interaction split of the 30 (or 18) cell means."""
    M, L = len(cond['models']), len(LANGS)
    cells = cell_means(cond)
    rows = []
    for kind, arr in [('baseline', cond['base'].mean(axis=2)),
                      ('delta', cells.mean(axis=2))]:
        for ki, k in enumerate(METRICS):
            a = arr[:, :, ki]
            grand = a.mean()
            model = a.mean(axis=1, keepdims=True) - grand
            language = a.mean(axis=0, keepdims=True) - grand
            inter = a - grand - model - language
            ss = np.array([L * np.sum(model**2), M * np.sum(language**2), np.sum(inter**2)])
            rows.append({'outcome': kind, 'metric': k,
                         'model_percent': 100 * ss[0] / ss.sum(),
                         'language_percent': 100 * ss[1] / ss.sum(),
                         'interaction_percent': 100 * ss[2] / ss.sum(),
                         'cell_mean_range': float(np.ptp(a))})
    return pd.DataFrame(rows)


def axis_means(cond, axis, q):
    """Per-model (axis 0) or per-language (axis 1) baseline, delta and sig count."""
    names = cond['models'] if axis == 0 else LANGS
    means = cond['_tests'][0]
    rows = []
    for i, g in enumerate(names):
        delta_cells = []
        for f in FIELDS:
            _, _, delta, _ = field_view(cond, f)
            delta_cells.append(np.take(delta, i, axis=axis).reshape(-1, len(METRICS)))
        delta_cells = np.concatenate(delta_cells)
        for ki, k in enumerate(METRICS):
            rows.append({'axis': 'model' if axis == 0 else 'language', 'group': g,
                         'metric': k,
                         'baseline': float(np.take(cond['base'], i, axis=axis)[..., ki].mean()),
                         'delta': float(delta_cells[:, ki].mean()),
                         'significant': int((np.take(q, i, axis=axis)[..., ki] <= .05).sum()),
                         'tests': int(np.take(q, i, axis=axis)[..., ki].size)})
    return pd.DataFrame(rows)


def robust(cond):
    """Pooled effect plus the marginal intersection-union tests, per category x metric."""
    M, L = len(cond['models']), len(LANGS)
    C, K = len(cond['cats']), len(METRICS)
    KEYS = ('mean', 'sd', 'ci_low', 'ci_high', 'p', 'dz')
    pooled = {k: np.empty((C, K)) for k in KEYS}
    mst = {k: np.empty((M, C, K)) for k in KEYS}
    lst = {k: np.empty((L, C, K)) for k in KEYS}
    for f in FIELDS:
        _, _, delta, cat_ix = field_view(cond, f)
        p_ = one_sample(delta.mean(axis=(0, 1)), axis=1)
        ms = one_sample(delta.mean(axis=1), axis=2)
        ls = one_sample(delta.mean(axis=0), axis=2)
        for local, ci in enumerate(cat_ix):
            for key in KEYS:
                pooled[key][ci] = p_[key][local]
                mst[key][:, ci] = ms[key][:, local]
                lst[key][:, ci] = ls[key][:, local]
    direction = sign(pooled['mean'])
    msign = sign(mst['mean']) == direction[None]
    lsign = sign(lst['mean']) == direction[None]
    marg_p = np.where(msign.all(0) & lsign.all(0),
                      np.maximum(mst['p'].max(0), lst['p'].max(0)), 1.)
    mq = bh(marg_p)
    pq = bh(pooled['p'])
    cells = cell_means(cond)
    csign = sign(cells) == direction[None, None]
    _, _, cq = cond['_tests']
    rows = []
    for ci, (f, c) in enumerate(cond['cats']):
        for ki, k in enumerate(METRICS):
            rows.append({'field': f, 'category': c, 'metric': k,
                         **{key: float(v[ci, ki]) for key, v in pooled.items()},
                         'pooled_q': pq[ci, ki],
                         'same_direction_cells': int(csign[:, :, ci, ki].sum()),
                         'sig_same_direction_cells': int(np.sum(csign[:, :, ci, ki] &
                                                                (cq[:, :, ci, ki] <= .05))),
                         'n_cells': int(M * L),
                         'model_same_direction': int(msign[:, ci, ki].sum()),
                         'language_same_direction': int(lsign[:, ci, ki].sum()),
                         'marginal_iut_p': marg_p[ci, ki], 'marginal_iut_q': mq[ci, ki],
                         'robust_marginals': bool(mq[ci, ki] < .05)})
    return pd.DataFrame(rows)


def summarize(cond):
    """Everything above, once, cached on the condition dict."""
    cond['_tests'] = cell_tests(cond)
    means, p, q = cond['_tests']
    return {
        'audit': cond['audit'], 'cells': cell_means(cond),
        'metrics': metric_table(cond, q), 'families': family_composites(cond),
        'variance': variance_decomposition(cond),
        'model_means': axis_means(cond, 0, q), 'language_means': axis_means(cond, 1, q),
        'robust': robust(cond),
    }
