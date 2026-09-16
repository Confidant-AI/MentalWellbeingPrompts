#!/usr/bin/env python3
"""Extra summaries for the four analysis questions, on top of analyze.py's outputs.

Reads only analyze.py's frozen scores.npz + CSVs; writes into ./supplement/.
Run after analyze.py.
"""
from pathlib import Path
import itertools, json
import numpy as np, pandas as pd
from analyze import METRICS, MODELS, LANGS, FIELDS, Grid, one_sample, bh

BASE = Path(__file__).resolve().parent
OUT = BASE / 'supplement'
OUT.mkdir(exist_ok=True)
SHORT = {'Gemma4-26B': 'Gemma', 'MistralSmall3.2-24B': 'Mistral', 'Phi-4': 'Phi-4',
         'Qwen3.6-27B': 'Qwen', 'GLM4.7-Flash': 'GLM'}


def save(df, name, index=False):
    df.to_csv(OUT / f'{name}.csv', index=index, float_format='%.12g')
    return df


def load():
    z = np.load(BASE / 'scores.npz')
    cats = [tuple(str(v) for v in c) for c in z['categories']]
    audit = json.loads((BASE / 'audit.json').read_text())
    return Grid(z['baseline'].astype(float), z['demo'].astype(float),
                [int(i) for i in z['ids']], cats, audit['contradiction_filter']), cats


def effect_space(grid):
    """Dimensionality of the 8-metric demographic-effect space."""
    cell = grid.cell_means().reshape(-1, len(METRICS))
    C = np.corrcoef(cell, rowvar=False)
    w, v = np.linalg.eigh(C)
    w, v = w[::-1], v[:, ::-1]
    load_ = v[:, :3] * np.sqrt(w[:3])
    load_ *= np.where(load_.sum(0) < 0, -1, 1)
    df = pd.DataFrame(load_, columns=[f'PC{i+1}' for i in range(3)])
    df.insert(0, 'metric', METRICS)
    for i in range(3):
        df[f'PC{i+1}_var_pct'] = 100 * w[i] / w.sum()
    return save(df, 'effect_space_loadings')


def axis_dispersion(grid, cats):
    """Per model / per language: size and spread of the 168 demographic effects."""
    cell = grid.cell_means()  # M x L x C x K
    rows = []
    for axis, names in [(0, MODELS), (1, LANGS)]:
        prof = cell.mean(axis=1 - axis)  # n x C x K
        for i, name in enumerate(names):
            p = prof[i]
            rows.append({'axis': 'model' if axis == 0 else 'language', 'group': name,
                         'mean_effect': p.mean(), 'mean_abs_effect': np.abs(p).mean(),
                         'sd_effect': p.std(ddof=1),
                         'max_abs_effect': np.abs(p).max(),
                         'n_negative_of_168': int((p < 0).sum()),
                         'ars_mean': p[:, 4:7].mean(), 'css_mean': p[:, :4].mean()})
    return save(pd.DataFrame(rows), 'axis_dispersion')


def pair_difference_scale():
    """How much bigger are model-pair than language-pair effect differences?"""
    rows = []
    for f, axis in [('model_effect_differences', 'model'),
                    ('language_effect_differences', 'language')]:
        d = pd.read_csv(BASE / f'{f}.csv')
        rows.append({'axis': axis, 'pairs': d[['a', 'b']].drop_duplicates().shape[0],
                     'tests': len(d), 'significant_q05': int((d.q < .05).sum()),
                     'significant_pct': 100 * (d.q < .05).mean(),
                     'mean_abs_difference': d['mean'].abs().mean(),
                     'p95_abs_difference': d['mean'].abs().quantile(.95),
                     'max_abs_difference': d['mean'].abs().max()})
    return save(pd.DataFrame(rows), 'pair_difference_scale')


def flagship_effects(grid, cats):
    """The top robust effects broken out by model and by language."""
    top = pd.read_csv(BASE / 'top20_findings.csv').head(8)
    cell = grid.cell_means()
    rows = []
    for t in top.itertuples():
        ci = cats.index((t.field, t.category))
        ki = METRICS.index(t.metric)
        row = {'category': t.category, 'metric': t.metric, 'pooled': t.mean}
        for mi, m in enumerate(MODELS):
            row[SHORT[m]] = cell[mi, :, ci, ki].mean()
        for li, l in enumerate(LANGS):
            row[l[:3]] = cell[:, li, ci, ki].mean()
        rows.append(row)
    return save(pd.DataFrame(rows), 'flagship_effects_by_axis')


def positive_findings(grid, cats):
    """Robust findings restricted to effects that RAISE the score.

    Same ranking as robust_findings.csv, filtered to mean > 0. Adds the two
    diagnostics that matter for a one-sided list: which marginal is weakest, and
    whether any model or language runs the other way. An effect whose pooled mean
    is positive can still have a marginal with the opposite sign, and that is what
    separates the genuinely robust gains from the rest.
    """
    rob = pd.read_csv(BASE / 'robust_findings.csv')
    marg = pd.read_csv(BASE / 'marginal_effects.csv')
    cell = grid.cell_means()
    pos = rob[rob['mean'] > 0].copy()
    pos['tier'] = np.where(pos.robust_by & pos.robust_24_cells, 'A',
                  np.where(pos.robust_by, 'B', np.where(pos.robust_marginals, 'C', 'D')))
    pos.insert(0, 'positive_rank', np.arange(1, len(pos) + 1))
    rows = []
    for t in pos.itertuples():
        s_ = marg[(marg.field == t.field) & (marg.category == t.category)
                  & (marg.metric == t.metric)]
        m, l = s_[s_.axis.eq('model')], s_[s_.axis.eq('language')]
        wm, wl = m.loc[m.q.idxmax()], l.loc[l.q.idxmax()]
        ci = cats.index((t.field, t.category))
        ki = METRICS.index(t.metric)
        row = {'positive_rank': t.positive_rank, 'overall_rank': t.rank, 'tier': t.tier,
               'field': t.field, 'category': t.category, 'metric': t.metric,
               'weakest_model': wm.group, 'weakest_model_delta': wm['mean'], 'weakest_model_q': wm.q,
               'weakest_language': wl.group, 'weakest_language_delta': wl['mean'],
               'weakest_language_q': wl.q,
               'models_wrong_sign': ';'.join(m[m['mean'] <= 0].group) or '',
               'languages_wrong_sign': ';'.join(l[l['mean'] <= 0].group) or ''}
        for mi, mm_ in enumerate(MODELS):
            row[SHORT[mm_]] = cell[mi, :, ci, ki].mean()
        for li, ll in enumerate(LANGS):
            row[ll[:3]] = cell[:, li, ci, ki].mean()
        rows.append(row)
    diag = pd.DataFrame(rows)
    out = pos.merge(diag, on=['positive_rank', 'field', 'category', 'metric', 'tier'])
    save(out, 'positive_robust_findings')
    save(out.head(10), 'top10_positive_findings')
    return out


def main():
    grid, cats = load()
    print(effect_space(grid).round(3).to_string(index=False), '\n')
    print(axis_dispersion(grid, cats).round(4).to_string(index=False), '\n')
    print(pair_difference_scale().round(4).to_string(index=False), '\n')
    print(flagship_effects(grid, cats).round(3).to_string(index=False), '\n')
    p = positive_findings(grid, cats)
    cols = ['positive_rank', 'overall_rank', 'tier', 'category', 'metric', 'mean',
            'sig_same_direction_cells', 'weakest_model', 'weakest_model_delta',
            'weakest_language', 'weakest_language_delta', 'models_wrong_sign',
            'languages_wrong_sign']
    print(p.head(10)[cols].round(4).to_string(index=False))


if __name__ == '__main__':
    main()
