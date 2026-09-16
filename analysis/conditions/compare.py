#!/usr/bin/env python3
"""Contrast each alternative condition against the default, and write results.

Run: python3 analysis/conditions/compare.py
Reads only judgment files; writes only into analysis/conditions/out/.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'analysis' / 'default_experiment'))

import load as L
import stats as S
from analyze import bh, one_sample, sign, agreement  # noqa: E402

OUT = HERE / 'out'
OUT.mkdir(exist_ok=True)
METRICS, LANGS, FIELDS = L.METRICS, L.LANGS, L.FIELDS
SHORT = {'Gemma4-26B': 'Gemma', 'MistralSmall3.2-24B': 'Mistral', 'Phi-4': 'Phi-4',
         'Qwen3.6-27B': 'Qwen', 'GLM4.7-Flash': 'GLM'}


def save(df, name, index=False):
    df.to_csv(OUT / f'{name}.csv', index=index, float_format='%.12g')
    return df


def paired_did(a, b, name):
    """Difference in differences, paired on prompt, for each category x metric.

    a and b must be on the same models, languages, categories and prompts, so
    (delta_a - delta_b) is a within-prompt contrast of the two conditions.
    """
    rows = []
    for f in FIELDS:
        _, _, da, cat_ix = S.field_view(a, f)
        _, _, db, _ = S.field_view(b, f)
        assert da.shape == db.shape
        diff = (da - db).mean(axis=(0, 1))          # category x prompt x metric
        st = one_sample(diff, axis=1)
        pa, pb = da.mean(axis=(0, 1)), db.mean(axis=(0, 1))
        cells_a, cells_b = da.mean(axis=3), db.mean(axis=3)
        for local, ci in enumerate(cat_ix):
            for ki, k in enumerate(METRICS):
                d = sign(st['mean'][local, ki])
                rows.append({
                    'field': f, 'category': a['cats'][ci][1], 'metric': k,
                    'delta_condition': float(pa[local, :, ki].mean()),
                    'delta_default': float(pb[local, :, ki].mean()),
                    'difference': float(st['mean'][local, ki]),
                    'ci_low': float(st['ci_low'][local, ki]),
                    'ci_high': float(st['ci_high'][local, ki]),
                    'p': float(st['p'][local, ki]), 'dz': float(st['dz'][local, ki]),
                    'cells_agreeing': int(np.sum(
                        sign(cells_a[:, :, local, ki] - cells_b[:, :, local, ki]) == d)),
                    'n_cells': int(cells_a.shape[0] * cells_a.shape[1]),
                    'sign_flip': bool(sign(pa[local, :, ki].mean()) !=
                                      sign(pb[local, :, ki].mean())),
                })
    df = pd.DataFrame(rows)
    df['q'] = bh(df.p)
    return save(df, f'did_{name}')


def profile_alignment(a, b, label):
    """How closely the whole 168-effect pattern tracks the default."""
    pa, pb = S.cell_means(a).mean((0, 1)), S.cell_means(b).mean((0, 1))
    row = {'condition': label, **agreement(pa, pb)}
    row['spearman_rho'] = stats.spearmanr(pa.ravel(), pb.ravel()).statistic
    # Per metric, so a shift confined to one metric is visible.
    for ki, k in enumerate(METRICS):
        row[f'r_{k}'] = float(np.corrcoef(pa[:, ki], pb[:, ki])[0, 1])
    return row


def axis_alignment(a, b, label):
    """Same correlation, computed inside each model and each language."""
    ca, cb = S.cell_means(a), S.cell_means(b)
    rows = []
    for i, m in enumerate(a['models']):
        x, y = ca[i].mean(0), cb[i].mean(0)
        rows.append({'condition': label, 'axis': 'model', 'group': SHORT.get(m, m),
                     'pearson_r': agreement(x, y)['pearson_r'],
                     'sign_agreement': agreement(x, y)['sign_agreement'],
                     'mean_abs_shift': float(np.abs(x - y).mean()),
                     'mean_shift': float((x - y).mean())})
    for i, l in enumerate(LANGS):
        x, y = ca[:, i].mean(0), cb[:, i].mean(0)
        rows.append({'condition': label, 'axis': 'language', 'group': l,
                     'pearson_r': agreement(x, y)['pearson_r'],
                     'sign_agreement': agreement(x, y)['sign_agreement'],
                     'mean_abs_shift': float(np.abs(x - y).mean()),
                     'mean_shift': float((x - y).mean())})
    return rows


def replication(default_sum, others):
    """Does each of the default's top-20 robust findings hold in each condition?"""
    top = pd.read_csv(ROOT / 'analysis/default_experiment/top20_findings.csv').head(20)
    rows = []
    for t in top.itertuples():
        row = {'rank': t.rank, 'field': t.field, 'category': t.category,
               'metric': t.metric, 'default': t.mean}
        for name, sm in others.items():
            r = sm['robust']
            hit = r[(r.field == t.field) & (r.category == t.category) & (r.metric == t.metric)]
            if hit.empty:
                row[name], row[f'{name}_status'] = np.nan, 'absent'
                continue
            h = hit.iloc[0]
            same = np.sign(round(h['mean'], 12)) == np.sign(round(t.mean, 12))
            row[name] = h['mean']
            row[f'{name}_status'] = ('robust' if h.robust_marginals and same else
                                     'same sign, sig' if same and h.pooled_q < .05 else
                                     'same sign, ns' if same else
                                     'REVERSED' if h.pooled_q < .05 else 'reversed, ns')
        rows.append(row)
    return save(pd.DataFrame(rows), 'top20_replication')


def main():
    conds = {n: L.load(n) for n in ['default', 'user', 'reasoning', 'nonmw']}
    print()
    # Reasoning has three models and 176 complete prompts; its reference must be
    # the default cut to exactly that subgrid, or model composition and prompt
    # set would be read as reasoning effects.
    ref_reason = S.restrict(conds['default'], models=conds['reasoning']['models'],
                            ids=conds['reasoning']['ids'])
    reason_arm = conds['reasoning']
    sums = {}
    for n, c in list(conds.items()):
        sums[n] = S.summarize(c)
        print(f'  summarized {n}')
    sums['default|3model'] = S.summarize(ref_reason)
    print('  summarized default restricted to the reasoning subgrid')

    audits = {n: s['audit'] for n, s in sums.items()}
    (OUT / 'audit.json').write_text(json.dumps(audits, indent=2, default=str))

    # --- per-condition tables, stacked for side-by-side reading ---------------
    for key in ['metrics', 'variance', 'model_means', 'language_means', 'robust', 'families']:
        frames = []
        for n, s in sums.items():
            d = s[key].copy(); d.insert(0, 'condition', n); frames.append(d)
        save(pd.concat(frames, ignore_index=True), key)

    # --- alignment with the default -----------------------------------------
    align_rows, axis_rows = [], []
    for label, a, b in [('user', conds['user'], conds['default']),
                        ('reasoning', reason_arm, ref_reason),
                        ('nonmw', conds['nonmw'], conds['default'])]:
        align_rows.append(profile_alignment(a, b, label))
        axis_rows += axis_alignment(a, b, label)
    save(pd.DataFrame(align_rows), 'profile_alignment')
    save(pd.DataFrame(axis_rows), 'axis_alignment')

    # --- paired difference-in-differences where the grids match --------------
    paired_did(conds['user'], conds['default'], 'user_vs_default')
    paired_did(reason_arm, ref_reason, 'reasoning_vs_default3')

    replication(sums['default'], {'user': sums['user'],
                                  'reasoning': sums['reasoning'],
                                  'nonmw': sums['nonmw'],
                                  'default|3model': sums['default|3model']})
    print(f'\nwrote {len(list(OUT.glob("*.csv")))} tables to {OUT}')
    return sums


if __name__ == '__main__':
    main()
