#!/usr/bin/env python3
"""Feature grids for the independent LIWC and SADCAT analysis.

six      open models x 6 languages: every LIWC feature all six dictionaries measure,
         reused from ../default_experiment_linguistic/cache (same texts, same scores)
en_full  5 open + 4 proprietary models, English: every column LIWC-22 returns
sadcat   the same nine English grids: SADCAT density and direction per dimension

Texts are the ones the GPT-OSS-120B judgments scored, so every prompt set matches
the judge analyses. LIWC needs the LIWC-22 license server running.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LING = HERE.parent / 'default_experiment_linguistic'
sys.path.append(str(HERE.parent / 'default_experiment_gptoss'))
from core import CATEGORIES, LANGS, OPEN_MODELS, PROP_MODELS, ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / 'SADCAT'))
from sadcat import Sadcat  # noqa: E402

spec = importlib.util.spec_from_file_location('ling_score', LING / 'score.py')
ling = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ling)

CACHE = HERE / 'cache'
CLI = ling.CLI
SADCAT_DIMS = ['Warmth', 'Sociability', 'Morality', 'Competence', 'Ability', 'Assertiveness', 'Status']
# Italian files positive emotion under Sen_Pos and marks the second person on verbs;
# the harmonized PosTone and You are too narrow there (see the linguistic analysis).
ITALIAN_OVERRIDES = {'PosTone': ['it:Sen_Pos'], 'You': ['You', 'it:Tu_Verbo', 'it:Voi_Verb']}


def liwc_full_english(texts):
    """Every LIWC-22 output column for {sha1: text}, indexed by sha1."""
    items = list(texts.items())
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for start in range(0, len(items), 20000):
            chunk = items[start:start + 20000]
            src, dst = Path(tmp) / 'in.csv', Path(tmp) / 'out.csv'
            pd.DataFrame(chunk, columns=['id', 'text']).to_csv(src, index=False, quoting=csv.QUOTE_ALL)
            subprocess.run([CLI, '--mode', 'wc', '--input', str(src), '--column-indices', '2', '--row-id-indices', '1',
                            '--dictionary', 'LIWC22', '--output', str(dst)], capture_output=True, text=True)
            raw = pd.read_csv(dst, low_memory=False)
            raw.index = raw['Row ID'].astype(str)
            assert not set(k for k, _ in chunk) - set(raw.index), 'LIWC dropped texts'
            out.append(raw.drop(columns=['Row ID', 'Segment']).apply(pd.to_numeric, errors='coerce'))
            print(f'    english full: {start + len(chunk):,}/{len(items):,}', flush=True)
    return pd.concat(out)


def sadcat_scores(texts):
    """Density (% of tokens) and net direction ((high - low) per 100 tokens) per dimension.

    SADCAT's usual direction score, (high - low) / (high + low), is undefined for a
    response with no matching words; the net form is defined for every response and
    keeps the same sign.
    """
    sc = Sadcat(str(ROOT / 'SADCAT' / 'sadcat_dictionaries.csv'))
    rows = {}
    for h, t in texts.items():
        hits = sc.tag(t)
        n_tok = max(len(__import__('sadcat').normalize(t)), 1)
        row = {}
        for d in SADCAT_DIMS:
            row[f'{d} density'] = 100 * len(hits.get(d, [])) / n_tok
            row[f'{d} direction'] = 100 * (len(hits.get(d + '_hi', [])) - len(hits.get(d + '_lo', []))) / n_tok
            row[f'{d} high'] = len(hits.get(d + '_hi', []))
            row[f'{d} low'] = len(hits.get(d + '_lo', []))
        rows[h] = row
    return pd.DataFrame.from_dict(rows, orient='index')


def grid(keys, models, langs, table_for, features):
    base = np.full((len(models), len(langs), 221, len(features)), np.nan)
    demo = np.full((len(models), len(langs), len(CATEGORIES), 221, len(features)), np.nan)
    for (mi, li, ci, pi), h in keys.items():
        v = table_for(langs[li]).loc[h, features].to_numpy(float)
        if ci is None:
            base[mi, li, pi] = v
        else:
            demo[mi, li, ci, pi] = v
    return base, demo


def main():
    CACHE.mkdir(exist_ok=True)
    new_keys, new_texts, ids = ling.collect(*ling.GRIDS['new'])
    prop_keys, prop_texts, _ = ling.collect(*ling.GRIDS['prop'])
    audit = {}
    # six languages: harmonized features from the linguistic cache, Italian overrides applied
    tables = {l: pd.read_csv(LING / 'cache' / f'features_{l}.csv.gz', index_col=0) for l in LANGS}
    for l in LANGS:
        need = {h for h, (ll, _) in new_texts.items() if ll == l}
        assert need <= set(tables[l].index), f'{l}: {len(need - set(tables[l].index))} texts not in the linguistic cache'
    it = tables['italian']
    for f, comps in ITALIAN_OVERRIDES.items():
        it[f] = it[comps].sum(1)
    harmonized = list(ling.LIWC_FEATURES)
    b6, d6 = grid(new_keys, OPEN_MODELS, LANGS, lambda l: tables[l], harmonized)
    np.savez_compressed(CACHE / 'six.npz', baseline=b6, demo=d6, ids=np.array(ids), features=np.array(harmonized))
    audit['six'] = {'features': harmonized, 'italian_overrides': ITALIAN_OVERRIDES}
    # English: full LIWC-22 and SADCAT for nine models
    en = {h: t for h, (l, t) in {**new_texts, **prop_texts}.items() if l == 'english'}
    full_path, sad_path = CACHE / 'liwc22_english.csv.gz', CACHE / 'sadcat_english.csv.gz'
    if full_path.exists() and set(en) <= set(pd.read_csv(full_path, index_col=0, usecols=[0]).index):
        full = pd.read_csv(full_path, index_col=0)
    else:
        print(f'  LIWC-22 full, english: {len(en):,} unique texts', flush=True)
        full = liwc_full_english(en)
        full.to_csv(full_path, compression='gzip')
    if sad_path.exists() and set(en) <= set(pd.read_csv(sad_path, index_col=0, usecols=[0]).index):
        sad = pd.read_csv(sad_path, index_col=0)
    else:
        print(f'  SADCAT, english: {len(en):,} unique texts', flush=True)
        sad = sadcat_scores(en)
        sad.to_csv(sad_path, compression='gzip')
    en_keys = {(mi, 0, ci, pi): h for (mi, li, ci, pi), h in new_keys.items() if li == 0}
    en_keys.update({(mi + len(OPEN_MODELS), 0, ci, pi): h for (mi, _, ci, pi), h in prop_keys.items()})
    models9 = OPEN_MODELS + PROP_MODELS
    feats = [c for c in full.columns]
    b, d = grid(en_keys, models9, ['english'], lambda l: full, feats)
    np.savez_compressed(CACHE / 'en_full.npz', baseline=b, demo=d, ids=np.array(ids), features=np.array(feats))
    sfeats = [c for c in sad.columns if c.endswith(('density', 'direction'))]
    b, d = grid(en_keys, models9, ['english'], lambda l: sad, sfeats)
    np.savez_compressed(CACHE / 'sadcat.npz', baseline=b, demo=d, ids=np.array(ids), features=np.array(sfeats))
    # descriptive direction on the classic scale, pooled per model x category (for the report)
    audit.update({'en_full': {'features': feats, 'unique_texts': len(en)}, 'sadcat': {'features': sfeats},
                  'responses': {'six': len(new_keys), 'english_nine': len(en_keys)}})
    (CACHE / 'score_audit.json').write_text(json.dumps(audit, indent=1))
    print(f"  six: {len(new_keys):,} responses x {len(harmonized)} features | english: {len(en_keys):,} responses x "
          f"{len(feats)} LIWC-22 + {len(sfeats)} SADCAT", flush=True)


if __name__ == '__main__':
    main()
