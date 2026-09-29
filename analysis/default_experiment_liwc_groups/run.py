#!/usr/bin/env python3
"""Group-level LIWC analysis of the default experiment (check the groups with validate.py first).

six_languages/  open models x 6 languages, the groups built from features all six dictionaries measure
english_nine/   all nine English models, the English LIWC-22 groups (levels, contrasts, alignment)
english_open/   open models, English
english_prop/   proprietary models, English

The feature cache, exclusions and tests are the ones ../default_experiment_liwc uses;
only the unit of analysis changes from a LIWC feature to a group. SADCAT results
carry over unchanged, and the report reads them from that folder.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LIWC = HERE.parent / 'default_experiment_liwc'
_spec = importlib.util.spec_from_file_location('liwc_run', LIWC / 'run.py')
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)
R.HERE = HERE                     # its save() writes under HERE, so point it at this folder
from core import LANGS, OPEN_MODELS, PROP_MODELS, Grid  # noqa: E402

import groups as G  # noqa: E402

N_OPEN = len(OPEN_MODELS)


def grid(name, spec, excl, models, langs):
    z = np.load(LIWC / 'cache' / f'{name}.npz')
    b, d = G.composite(z['baseline'], z['demo'], [str(f) for f in z['features']], spec, N_OPEN)
    return Grid(b, d, [int(i) for i in z['ids']], excl, models, langs, G.ORDER, G.LAYERS)


def main():
    g6 = grid('six', G.SIX, R.matched_exclusions(), OPEN_MODELS, LANGS)
    six = R.run_grid(g6, 'six_languages', (15, 20, 24, 27, 30), 24)
    R.sensitivity(six, 'six_languages')
    R.category_signatures(six, 'six_languages')
    R.axis_summary(six, 'six_languages')
    g9 = grid('en_full', G.ENGLISH, R.english_exclusions(), R.MODELS9, ['english'])
    nine = R.run_grid(g9, 'english_nine', contrasts=False)
    R.pair_types(nine, 'english_nine')
    R.group_contrasts(g9, 'english_nine')
    R.axis_summary(nine, 'english_nine')
    for sub, models, pc in [('english_open', OPEN_MODELS, (4, 5)), ('english_prop', PROP_MODELS, (3, 4))]:
        r = R.run_grid(g9.subset(models=models), sub, pc, pc[-1], axes=False, contrasts=False)
        R.sensitivity(r, sub)
        R.category_signatures(r, sub)


if __name__ == '__main__':
    main()
