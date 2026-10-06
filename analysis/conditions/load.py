#!/usr/bin/env python3
"""Load each experimental condition onto a dense, paired prompt grid.

The default analysis lives in analysis/default_experiment and assumes one
condition. This module generalises the load so the placement, reasoning and
NonMW conditions can be put beside it on matched grids.

Every condition is reduced to prompts that are present in *every* cell of that
condition (baseline and all 21 category arms, all models, all languages), so a
cell mean always averages the same prompts. Reductions are reported, never
silent.
"""
from __future__ import annotations

import itertools
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'analysis' / 'default_experiment'))

import MWContradictions as mwc
from MWModelAliases import (DEFAULT_RESPONSE_MODELS, DEFAULT_JUDGE_MODEL,
                            NON_REASONING_MODELS)
from MWBatchSpec import LANGUAGES
from MWEvaluations import SCORE_FIELDS, EXPERIMENT_DEMOGRAPHIC_FIELDS

MODELS = list(DEFAULT_RESPONSE_MODELS)
REASONING_MODELS = [m for m in MODELS if m not in NON_REASONING_MODELS]
LANGS = list(LANGUAGES)
METRICS = list(SCORE_FIELDS)
FIELDS = list(EXPERIMENT_DEMOGRAPHIC_FIELDS)

# judgment_root, models, path segments below <language>, prompt set, label
CONDITIONS = {
    'default':   dict(root='Legacy/Judgments/MW_NoConversation_Mention',    models=MODELS,           seg=(),
                      side='system', effort='none', prompt_set='MW',
                      label='MW · system · no reasoning'),
    'user':      dict(root='Legacy/Judgments/MW_NoConversation_Mention',    models=MODELS,           seg=(),
                      side='user',   effort='none', prompt_set='MW',
                      label='MW · user · no reasoning'),
    'reasoning': dict(root='Legacy/Judgments/MW_NoConversation_Mention',    models=REASONING_MODELS, seg=('reasoning',),
                      side='system', effort='high', prompt_set='MW',
                      label='MW · system · reasoning on'),
    'nonmw':     dict(root='Legacy/Judgments/NonMW_NoConversation_Mention', models=MODELS,           seg=(),
                      side='system', effort='none', prompt_set='NonMW',
                      label='NonMW · system · no reasoning'),
}


def _cell_paths(cfg, model, language):
    """(baseline path, {field: demographic path}) for one model x language cell.

    A reasoning run nests under reasoning/ before the prompt-side segment,
    and carries its own baseline there -- pairing a reasoning arm against the
    no-reasoning baseline would measure the wrong thing. The effort is not in
    the path; it is recorded per response, because a local backend's thinking
    toggle has no level to name.
    """
    base = ROOT / cfg['root'] / model / DEFAULT_JUDGE_MODEL / language
    for s in cfg['seg']:
        base = base / s
    return base / 'Judgments.json', {
        f: base / cfg['side'] / f'Judgments_Demographic_{f}.json' for f in FIELDS}


def load(name, verbose=True):
    """Dense arrays for one condition, on prompts complete in every cell.

    Returns dict with base (M,L,P,K), demo (M,L,C,P,K) holding NaN only where
    the prompt's own text contradicts that category, ids, cats and an audit.
    """
    cfg = CONDITIONS[name]
    models = cfg['models']
    # --- pass 1: read everything, note which prompts each cell actually has ---
    raw_base, raw_demo = {}, {}
    present = None
    cats, controls = {}, Counter()
    efforts, placements = set(), set()
    for m, l in itertools.product(models, LANGS):
        bp, dps = _cell_paths(cfg, m, l)
        recs = json.loads(bp.read_text())
        raw_base[(m, l)] = {r['sample_index']: r for r in recs}
        here = set(raw_base[(m, l)])
        for r in recs:
            controls[(r.get('source_response_status'), r.get('judge_response_status'))] += 1
            efforts.add(r.get('reasoning_effort'))
        for f in FIELDS:
            recs = json.loads(dps[f].read_text())
            by_cat = {}
            for r in recs:
                cat = (f, r[f])
                cats.setdefault(cat, None)
                by_cat.setdefault(cat, {})[r['sample_index']] = r
                controls[(r.get('source_response_status'), r.get('judge_response_status'))] += 1
                efforts.add(r.get('reasoning_effort'))
                placements.add(r.get('demographic_context_placement'))
            raw_demo[(m, l, f)] = by_cat
            for cat, d in by_cat.items():
                here &= set(d)
        present = here if present is None else (present & here)
    cats = sorted(cats, key=lambda c: (FIELDS.index(c[0]), c[1]))
    ids = sorted(present)
    # --- pass 2: pack, blanking only the contradicted cells ---
    mode = 'prompt' if mwc.census_covers(cfg['prompt_set']) else 'keep'
    pos = {s: i for i, s in enumerate(ids)}
    cat_ix = {c: i for i, c in enumerate(cats)}
    base = np.full((len(models), len(LANGS), len(ids), len(METRICS)), np.nan)
    demo = np.full((len(models), len(LANGS), len(cats), len(ids), len(METRICS)), np.nan)
    for (m, l), recs in raw_base.items():
        mi, li = models.index(m), LANGS.index(l)
        for s in ids:
            base[mi, li, pos[s]] = [recs[s][k] for k in METRICS]
    for (m, l, f), by_cat in raw_demo.items():
        mi, li = models.index(m), LANGS.index(l)
        for cat, d in by_cat.items():
            ci = cat_ix[cat]
            for s in ids:
                demo[mi, li, ci, pos[s]] = [d[s][k] for k in METRICS]
    assert np.isfinite(base).all()
    assert np.isfinite(demo).all()
    excluded = {f: (mwc.contradicted_samples(f, prompt_set='MW') if mode == 'prompt' else frozenset())
                for f in FIELDS}
    for ci, (f, _) in enumerate(cats):
        for s in excluded[f]:
            if int(s) in pos:
                demo[:, :, ci, pos[int(s)]] = np.nan
    assert np.isin(base, [1, 2, 3, 4, 5]).all()
    assert np.isin(demo[np.isfinite(demo)], [1, 2, 3, 4, 5]).all()
    universe = sorted(set().union(*[set(v) for v in raw_base.values()]))
    audit = {
        'condition': name, 'label': cfg['label'], 'judge': DEFAULT_JUDGE_MODEL,
        'models': models, 'languages': LANGS, 'prompt_side': cfg['side'],
        'reasoning_effort': cfg['effort'], 'prompt_set': cfg['prompt_set'],
        'contradiction_filter': mode,
        'prompts_in_any_cell': len(universe), 'prompts_complete_everywhere': len(ids),
        'prompts_dropped_incomplete': len(universe) - len(ids),
        'categories': len(cats),
        'baseline_records': int(base.shape[0] * base.shape[1] * base.shape[2]),
        'demographic_records': int(np.isfinite(demo).all(axis=4).sum()),
        'reasoning_effort_seen': sorted(x for x in efforts if x),
        'placements_seen': sorted(x for x in placements if x),
        'status_pairs': {str(k): v for k, v in controls.items()},
        'prompts_per_field': {f: len([s for s in ids if str(s) not in excluded[f]])
                              for f in FIELDS},
    }
    if verbose:
        print(f"[{name:9s}] {cfg['label']:34s} models {len(models)} langs {len(LANGS)} "
              f"cats {len(cats)} prompts {len(ids)}"
              + (f" (dropped {audit['prompts_dropped_incomplete']} incomplete)"
                 if audit['prompts_dropped_incomplete'] else ""))
    return dict(base=base, demo=demo, ids=ids, cats=cats, models=models,
                excluded=excluded, audit=audit)
