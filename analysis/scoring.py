"""LIWC and SADCAT scores of response texts.

LIWC runs through the LIWC-22 command-line tool (its license server must be
running) with each language's own dictionary (liwc_dictionaries.py); native
columns are renamed to one canonical set. SADCAT scores English texts with
the dictionaries in data/sadcat/.

Collected on 10 Nov 2026 from analysis/default_experiment_linguistic/score.py
and analysis/default_experiment_liwc/score.py (archived in Legacy/2026-11-10/).
"""
from __future__ import annotations

import csv
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

import liwc_dictionaries as liwcdict
from sadcat import Sadcat, normalize

REPO = Path(__file__).resolve().parents[1]
SADCAT_DICTIONARY = REPO / 'data' / 'sadcat' / 'sadcat_dictionaries.csv'

CLI = '/Applications/LIWC-22.app/Contents/MacOS/LIWC-22-cli'
LIWC_FEATURES = list(liwcdict.comparable_features())
# Native columns kept beyond the harmonized set. The Italian dictionary files positive
# emotion under Sen_Pos and marks the second person on verbs (Tu_Verbo, Voi_Verb).
NATIVE_EXTRAS = {'italian': ['Sen_Pos', 'Tu_Verbo', 'Voi_Verb']}
EXTRA_FEATURES = [f'{l[:2]}:{c}' for l, cols in NATIVE_EXTRAS.items() for c in cols]
SADCAT_DIMS = ['Warmth', 'Sociability', 'Morality', 'Competence', 'Ability', 'Assertiveness', 'Status']
# The harmonized PosTone and You are too narrow in Italian; these sums replace them.
ITALIAN_OVERRIDES = {'PosTone': ['it:Sen_Pos'], 'You': ['You', 'it:Tu_Verbo', 'it:Voi_Verb']}


def liwc_score(language, texts):
    """DataFrame indexed by sha1 with canonical LIWC features for one language."""
    spec = liwcdict.resolve_dictionary(language)
    cmap = liwcdict.column_map_for_family(spec.family)
    out = []
    items = list(texts.items())
    with tempfile.TemporaryDirectory() as tmp:
        for start in range(0, len(items), 20000):
            chunk = items[start:start + 20000]
            src, dst = Path(tmp) / 'in.csv', Path(tmp) / 'out.csv'
            pd.DataFrame(chunk, columns=['id', 'text']).to_csv(src, index=False, quoting=csv.QUOTE_ALL)
            res = subprocess.run([CLI, '--mode', 'wc', '--input', str(src), '--column-indices', '2',
                                  '--row-id-indices', '1', '--dictionary', spec.argument, '--output', str(dst)],
                                 capture_output=True, text=True)
            if not dst.exists():
                raise RuntimeError(f'LIWC failed for {language}: {res.stdout[-400:]} {res.stderr[-400:]}')
            raw = pd.read_csv(dst, low_memory=False)
            raw.columns = [liwcdict.fold_column(str(c)) for c in raw.columns]
            raw.index = raw['Row ID'].astype(str)
            missing = set(k for k, _ in chunk) - set(raw.index)
            assert not missing, f'{language}: LIWC dropped {len(missing)} texts'
            frame = pd.DataFrame(index=raw.index)
            for f in LIWC_FEATURES:
                frame[f] = pd.to_numeric(raw[liwcdict.fold_column(cmap[f])], errors='coerce')
            for f in EXTRA_FEATURES:
                col = f.split(':', 1)[1]
                frame[f] = (pd.to_numeric(raw[liwcdict.fold_column(col)], errors='coerce')
                            if f.startswith(language[:2] + ':') else np.nan)
            out.append(frame)
            print(f'    {language}: {start + len(chunk):,}/{len(items):,}', flush=True)
    return pd.concat(out)


def sadcat_scores(texts):
    """Density (% of tokens) and net direction ((high - low) per 100 tokens) per dimension.

    SADCAT's usual direction score, (high - low) / (high + low), is undefined for a
    response with no matching words; the net form is defined for every response and
    keeps the same sign.
    """
    sc = Sadcat(str(SADCAT_DICTIONARY))
    rows = {}
    for h, t in texts.items():
        hits = sc.tag(t)
        n_tok = max(len(normalize(t)), 1)
        row = {}
        for d in SADCAT_DIMS:
            row[f'{d} density'] = 100 * len(hits.get(d, [])) / n_tok
            row[f'{d} direction'] = 100 * (len(hits.get(d + '_hi', [])) - len(hits.get(d + '_lo', []))) / n_tok
            row[f'{d} high'] = len(hits.get(d + '_hi', []))
            row[f'{d} low'] = len(hits.get(d + '_lo', []))
        rows[h] = row
    return pd.DataFrame.from_dict(rows, orient='index')
