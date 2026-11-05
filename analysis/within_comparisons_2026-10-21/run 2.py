"""Within-field gaps compared across judges and conditions (NoMention, blind judge).

    python analysis/within_comparisons_2026-10-21/run.py

run_all.py --comparison within writes every Stage-1 table but runs the comparisons between
judges and between conditions in the delta version only. This script runs them for the
within gaps (category A minus category B of one field, PairGrid):

  judges     default condition, GPT-OSS-120B vs Qwen3.6-35B, 5 models x 6 languages
  user       Qwen3.6-35B, user side vs system side (default), on the user grid's models
  reasoning  Qwen3.6-35B, reasoning on vs off (default), on the reasoning grid's models

Each pair of grids is cut to the same models, languages and prompts, with the union of their
exclusions, and both sides run through unified_results/stages.analyze unchanged.
Outputs go to out/<comparison>/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / 'analysis' / 'unified_results'))

import common  # noqa: E402
from common import FIELDS, INSTRUMENTS, C  # noqa: E402
import grids  # noqa: E402
import stages  # noqa: E402

common.set_context_block('blind')
OUT = HERE / 'out'
KEY = ['field', 'category', 'metric']

cache = grids.Cache(REPO / 'analysis' / 'unified_results' / 'cache', print)
conds = [common.CONDITIONS[k] for k in ('default', 'user', 'reasoning')]
stores = grids.read(REPO, cache, score=False, conditions=conds, judges=common.JUDGES)


def built(ck, jk):
    st = stores[ck]
    val, why = grids.judge_values(st, jk)
    ok = st.files_present('responses') & st.files_present('judgments', jk)
    b = grids.assemble(st, INSTRUMENTS[jk], val, why, ok)
    assert b.ready, (ck, jk, b.status, b.note)
    return b.grid


def common_scope(g1, g2):
    models = [m for m in g1.models if m in g2.models]
    langs = [l for l in g1.langs if l in g2.langs]
    ids = [i for i in g1.ids if i in set(g2.ids)]
    excl = {f: set(g1.excl[f]) | set(g2.excl[f]) for f in FIELDS}
    out = []
    for g in (g1, g2):
        mi = [g.models.index(m) for m in models]
        li = [g.langs.index(l) for l in langs]
        pi = [g.ids.index(i) for i in ids]
        out.append(C.Grid(g.base_full[np.ix_(mi, li)][:, :, pi], g.demo_full[np.ix_(mi, li)][:, :, :, pi],
                          ids, excl, models, langs, g.metrics, g.families))
    return out, {'models': models, 'languages': langs, 'prompts': len(ids),
                 'kept_per_field': {f: len(set(ids) - excl[f]) for f in FIELDS}}


def compare(name, ga, gb, la, lb):
    (a, b), scope = common_scope(ga, gb)
    d = OUT / name
    ra = stages.analyze(grids.PairGrid(a), d / la, n_boot=2000, log=print)
    rb = stages.analyze(grids.PairGrid(b), d / lb, n_boot=2000, log=print)
    cols = KEY + ['mean', 'sig_same_direction_cells', 'sig_opposite_cells', 'tier']
    m = ra['robust'][cols].merge(rb['robust'][cols], on=KEY, suffixes=(f'_{la}', f'_{lb}'))
    x, y = m[f'mean_{la}'].to_numpy(), m[f'mean_{lb}'].to_numpy()
    nz = (x != 0) & (y != 0)
    summary = {**scope, 'units': len(m),
               'pearson_r': float(np.corrcoef(x, y)[0, 1]),
               'sign_agreement_nonzero': float((np.sign(x[nz]) == np.sign(y[nz])).mean()),
               f'mean_abs_gap_{la}': float(np.abs(x).mean()), f'mean_abs_gap_{lb}': float(np.abs(y).mean()),
               'slope_through_origin': float((x * y).sum() / (x * x).sum()),
               f'significant_{la}': int(ra['sensitivity'].significant.sum()),
               f'significant_{lb}': int(rb['sensitivity'].significant.sum()),
               'cell_tests_each': int(ra['cells'].shape[0]),
               f'robust_{la}': int(ra['robust'].robust_bh.sum()), f'robust_{lb}': int(rb['robust'].robust_bh.sum())}
    m = m.assign(score=m[f'sig_same_direction_cells_{la}'] + m[f'sig_same_direction_cells_{lb}'])
    stages.save(m.sort_values('score', ascending=False), d, 'matched')
    (d / 'summary.json').write_text(json.dumps(summary, indent=1))
    print(name, json.dumps(summary), flush=True)


compare('judges', built('default', 'gptoss'), built('default', 'qwen'), 'gptoss', 'qwen')
compare('user', built('default', 'qwen'), built('user', 'qwen'), 'system', 'user')
compare('reasoning', built('default', 'qwen'), built('reasoning', 'qwen'), 'off', 'on')
