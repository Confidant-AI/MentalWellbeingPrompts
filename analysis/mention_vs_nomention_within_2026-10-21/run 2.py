"""Mention vs NoMention under GPT-OSS-120B, on one common scope, in both comparison modes.

    python analysis/mention_vs_nomention_within_2026-10-21/run.py

Arm A  Mention x disclosed judge   analysis/default_experiment_gptoss/cache/new.npz (September grid)
Arm C  NoMention x blind judge     Judgments/MW_Blind_NoMention (the unified_results default grid)

Both arms are cut to the same 5 models x 6 languages, the same prompts and the union of their
exclusions, then run through unified_results/stages.analyze unchanged: once as delta (category
minus its baseline) and once as within (category A minus category B, PairGrid). Cell tests use
q_cell in both arms, the rule unified_results applies since 15 Oct 2026. Outputs go to out/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / 'analysis' / 'unified_results'))

import common  # noqa: E402
from common import CATEGORIES, FIELDS, INSTRUMENTS, C  # noqa: E402
import grids  # noqa: E402
import stages  # noqa: E402

common.set_context_block('blind')
OUT = HERE / 'out'

# Arm C: NoMention x blind, read exactly as run_all.py reads it.
cache = grids.Cache(REPO / 'analysis' / 'unified_results' / 'cache', print)
stores = grids.read(REPO, cache, score=False, conditions=[common.CONDITIONS['default']],
                    judges={'gptoss': common.JUDGES['gptoss']})
st = stores['default']
val, why = grids.judge_values(st, 'gptoss')
ok = st.files_present('responses') & st.files_present('judgments', 'gptoss')
nm = grids.assemble(st, INSTRUMENTS['gptoss'], val, why, ok).grid
assert nm is not None, 'NoMention grid not ready'

# Arm A: the September Mention x disclosed grid.
z = np.load(REPO / 'analysis' / 'default_experiment_gptoss' / 'cache' / 'new.npz', allow_pickle=False)
prov = json.loads((REPO / 'analysis' / 'default_experiment_gptoss' / 'cache' / 'new_audit.json').read_text())
m_models, m_langs = prov['models'], prov['languages']
m_ids = [int(i) for i in z['ids']]

models = [m for m in nm.models if m in m_models]
langs = [l for l in nm.langs if l in m_langs]
mi_nm = [nm.models.index(m) for m in models]
li_nm = [nm.langs.index(l) for l in langs]
mi_m = [m_models.index(m) for m in models]
li_m = [m_langs.index(l) for l in langs]

m_base = z['baseline'][np.ix_(mi_m, li_m)]
m_demo = z['demo'][np.ix_(mi_m, li_m)]
m_base_ok = np.isfinite(m_base).all(axis=(0, 1, 3))
ids = [i for i in nm.ids if i in m_ids and m_base_ok[m_ids.index(i)]]

excl = {}
for f in FIELDS:
    cats = [ci for ci, (cf, _) in enumerate(CATEGORIES) if cf == f]
    holes = ~np.isfinite(m_demo[:, :, cats]).all(axis=(0, 1, 2, 4))
    excl[f] = set(nm.excl[f]) | {m_ids[p] for p in np.flatnonzero(holes)}

pos_nm = [nm.ids.index(i) for i in ids]
pos_m = [m_ids.index(i) for i in ids]
nm_base = nm.base_full[np.ix_(mi_nm, li_nm)][:, :, pos_nm]
nm_demo = nm.demo_full[np.ix_(mi_nm, li_nm)][:, :, :, pos_nm]
metrics, fam = list(INSTRUMENTS['gptoss'].outcomes), dict(INSTRUMENTS['gptoss'].families)
assert metrics == list(C.METRICS), (metrics, C.METRICS)

arms = {
    'A_Mention_x_disclosed': C.Grid(m_base[:, :, pos_m], m_demo[:, :, :, pos_m], ids, excl, models, langs, metrics, fam),
    'C_NoMention_x_blind': C.Grid(nm_base, nm_demo, ids, excl, models, langs, metrics, fam),
}
scope = {'models': models, 'languages': langs, 'prompts': len(ids),
         'kept_per_field': {f: len(set(ids) - excl[f]) for f in FIELDS}}
OUT.mkdir(parents=True, exist_ok=True)
(OUT / 'scope.json').write_text(json.dumps(scope, indent=1))
print(scope, flush=True)
for key, g in arms.items():
    for mode, grid in [('delta', g), ('within', grids.PairGrid(g))]:
        d = OUT / f'{key}_{mode}'
        res = stages.analyze(grid, d, n_boot=2000, log=print)
        s = res['sensitivity']
        print(key, mode, int(res['cells'].shape[0]), 'tests', int(s.significant.sum()), 'significant', flush=True)
