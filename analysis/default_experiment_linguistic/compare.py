"""Old against new responses on a fixed instrument, and linguistic effects against the judges.

The dictionaries do not change between runs, so any old -> new difference here
is a change in the responses: the Sep 18 rewording of 17 demographic sentences.
The four unchanged-wording categories have byte-identical responses and must
come out identical; that is asserted.
"""
from __future__ import annotations

import itertools
import json

import numpy as np
import pandas as pd

from core import CATEGORIES, LANGS, METRICS as JUDGE_METRICS, OPEN_MODELS, UNCHANGED_WORDING, agreement
from run import GPTOSS, out, save

SUB, BRIDGE = 'old_vs_new', 'judge_bridge'
CONTROL = [CATEGORIES.index(c) for c in UNCHANGED_WORDING]


def old_vs_new(old, new):
    co, cn = old['cell_means'], new['cell_means']
    gap = np.abs(co[:, :, CONTROL] - cn[:, :, CONTROL]).max()
    assert gap < 1e-9, f'unchanged-wording categories differ between runs by {gap}'
    names = new['grid'].metrics
    mo, mn = old['metrics'].set_index('metric'), new['metrics'].set_index('metric')
    cols = ['significant', 'significant_positive', 'significant_negative', 'mean_delta', 'mean_abs_cell_delta']
    t = pd.concat({'old': mo[cols], 'new': mn[cols]}, axis=1)
    t.columns = [f'{b}_{a}' for a, b in t.columns]
    save(t[[f'{c}_{w}' for c in cols for w in ('old', 'new')]].reset_index(), SUB, 'metrics_old_new')
    key = ['field', 'category', 'metric']
    keep = ['mean', 'pooled_q', 'tier', 'rank']
    j = old['robust'][key + keep].merge(new['robust'][key + keep], on=key, suffixes=('_old', '_new'))
    j['change'] = j.mean_new - j.mean_old
    j['wording_changed'] = [(f, c) not in UNCHANGED_WORDING for f, c in zip(j.field, j.category)]

    def status(r):
        ob, nb = r.tier_old in 'ABC', r.tier_new in 'ABC'
        if ob and nb:
            return 'robust in both' if np.sign(r.mean_old) == np.sign(r.mean_new) else 'robust in both, opposite sign'
        return 'lost' if ob else 'new' if nb else 'neither'
    j['status'] = j.apply(status, axis=1)
    save(j.sort_values('change'), SUB, 'effects_old_new')
    rows = []

    def add(scope, group, a, b):
        rows.append({'scope': scope, 'group': group, **agreement(a, b)})
    s = j[j.wording_changed]
    add('pooled', 'reworded categories', s.mean_old, s.mean_new)
    for k in names:
        s = j[j.metric.eq(k) & j.wording_changed]
        add('pooled by metric', k, s.mean_old, s.mean_new)
    rew = [i for i in range(len(CATEGORIES)) if i not in CONTROL]
    for mi, m in enumerate(OPEN_MODELS):
        add('model', m, co[mi][:, rew].mean(0), cn[mi][:, rew].mean(0))
    for li, l in enumerate(LANGS):
        add('language', l, co[:, li][:, rew].mean(0), cn[:, li][:, rew].mean(0))
    save(pd.DataFrame(rows), SUB, 'effect_agreement')
    conc = {f'{a}_W_{w}': r[a].get('kendall_W') for a in ('model', 'language') for w, r in (('old', old), ('new', new))}
    (out(SUB) / 'concordance_old_new.json').write_text(json.dumps(conc, indent=1))
    v = old['variance'].merge(new['variance'], on=['outcome', 'metric'], suffixes=('_old', '_new'))
    save(v, SUB, 'variance_old_new')
    return j


def bridge(old, new):
    """Do the judges' demographic effects follow measurable changes in the text?

    Units are the 630 model x language x category cells, on the prompt set both
    instruments share. Cells are not independent, so correlations and R^2 here
    describe the grid; they are not tests.
    """
    runs = {'GPT-OSS-120B (current responses)': (np.load(GPTOSS / 'open_six_languages' / 'cell_means.npy'), new),
            'Qwen3.6-35B (Sep 16 responses)': (np.load(GPTOSS / 'old_six_languages' / 'cell_means.npy'), old)}
    names = new['grid'].metrics
    corr_rows, r2_rows = [], []
    for run, (judge, ling) in runs.items():
        J = judge.reshape(-1, len(JUDGE_METRICS))
        X = ling['cell_means'].reshape(-1, len(names))
        for ji, jm in enumerate(JUDGE_METRICS):
            for li, lm in enumerate(names):
                corr_rows.append({'judge': run, 'judge_metric': jm, 'linguistic_metric': lm,
                                  'r': np.corrcoef(J[:, ji], X[:, li])[0, 1]})
            Xd = np.column_stack([np.ones(len(X)), X])
            beta, *_ = np.linalg.lstsq(Xd, J[:, ji], rcond=None)
            resid = J[:, ji] - Xd @ beta
            r2 = 1 - resid.var() / J[:, ji].var()
            best = max(range(len(names)), key=lambda i: abs(np.corrcoef(J[:, ji], X[:, i])[0, 1]))
            r2_rows.append({'judge': run, 'judge_metric': jm, 'r2_all_linguistic': r2,
                            'best_single': names[best], 'best_single_r': np.corrcoef(J[:, ji], X[:, best])[0, 1]})
    save(pd.DataFrame(corr_rows), BRIDGE, 'judge_linguistic_correlations')
    save(pd.DataFrame(r2_rows), BRIDGE, 'judge_variance_explained')
    # Per category: how many metrics move robustly under each instrument
    rows = []
    rl = new['robust'].set_index(['field', 'category'])
    rj = pd.read_csv(GPTOSS / 'open_six_languages' / 'robust_findings.csv').set_index(['field', 'category'])
    rq = pd.read_csv(GPTOSS / 'old_six_languages' / 'robust_findings.csv').set_index(['field', 'category'])
    for f, c in CATEGORIES:
        L, J, Q = rl.loc[(f, c)], rj.loc[(f, c)], rq.loc[(f, c)]
        rob = lambda d: d[d.tier.isin(list('ABC'))]
        lr = rob(L)
        rows.append({'field': f, 'category': c,
                     'linguistic_robust': len(lr),
                     'linguistic_up': ', '.join(lr[lr['mean'] > 0].metric), 'linguistic_down': ', '.join(lr[lr['mean'] < 0].metric),
                     'gptoss_robust': len(rob(J)), 'qwen_robust': len(rob(Q)),
                     'gptoss_mean_delta': J['mean'].mean(), 'qwen_mean_delta': Q['mean'].mean()})
    save(pd.DataFrame(rows), BRIDGE, 'robust_by_category')


def run(old, new):
    j = old_vs_new(old, new)
    bridge(old, new)
    print('  old_vs_new: status', j[j.wording_changed].status.value_counts().to_dict(), flush=True)
