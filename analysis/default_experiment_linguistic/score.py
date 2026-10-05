#!/usr/bin/env python3
"""Score every judged response with LIWC (6 languages) and SADCAT (English).

The texts are taken from the judgment records, so the linguistic grids hold
exactly the responses the GPT-OSS-120B and Sep 16 Qwen3.6-35B analyses judged:

  new   open models x 6 languages, current responses (GPT-OSS judgment records)
  prop  proprietary models x English (GPT-OSS judgment records)
  old   open models x 6 languages, Sep 16 responses (Qwen records at OLD_COMMIT)

Each unique text is scored once. LIWC runs through the LIWC-22 CLI (the license
server must be running) with each language's own dictionary, and native columns
are renamed to the repo's canonical names (MWLIWCDictionaries). Every feature
measured by all six dictionaries is kept, so metric definitions can change in
metrics.py without rescoring. Output: cache/<grid>.npz holding baseline
(M, L, 221, F) and demo (M, L, 21, 221, F) feature arrays, NaN where absent.
"""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
# Appended, not prepended: both folders define run/compare/proprietary/report,
# and this folder's own modules must win.
sys.path.append(str(HERE.parent / 'default_experiment_gptoss'))
from core import (CATEGORIES, FIELDS, LANGS, NEW_JUDGE, OLD_COMMIT, OLD_JUDGE, OPEN_MODELS,  # noqa: E402
                  PROP_MODELS, ROOT, _read)

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'SADCAT'))
import MWLIWCDictionaries as liwcdict  # noqa: E402
from sadcat import Sadcat  # noqa: E402

CLI = '/Applications/LIWC-22.app/Contents/MacOS/LIWC-22-cli'
CACHE = HERE / 'cache'
LIWC_FEATURES = list(liwcdict.comparable_features())
SADCAT_DIMS = ['Warmth', 'Competence', 'Sociability', 'Morality', 'Ability', 'Assertiveness', 'Status']
# Native columns kept beyond the harmonized set, for per-language metric overrides
# in metrics.py. The Italian dictionary files positive emotion under Sen_Pos (Emo_Pos
# is a 200-term subset of it) and marks the second person on verbs (Tu_Verbo,
# Voi_Verb) rather than on pronouns, so the harmonized PosTone and You are too narrow
# there.
NATIVE_EXTRAS = {'italian': ['Sen_Pos', 'Tu_Verbo', 'Voi_Verb']}
EXTRA_FEATURES = [f'{l[:2]}:{c}' for l, cols in NATIVE_EXTRAS.items() for c in cols]
GRIDS = {'new': (OPEN_MODELS, LANGS, NEW_JUDGE, None),
         'prop': (PROP_MODELS, ['english'], NEW_JUDGE, None),
         'old': (OPEN_MODELS, LANGS, OLD_JUDGE, OLD_COMMIT)}


def sha(t):
    return hashlib.sha1(t.encode()).hexdigest()


def collect(models, langs, judge, commit):
    """{(mi, li, ci or None, pi): sha1} plus {sha1: (language, text)}."""
    cat_ix = {c: i for i, c in enumerate(CATEGORIES)}
    keys, texts, ids = {}, {}, None
    for mi, m in enumerate(models):
        for li, l in enumerate(langs):
            for field in [None, *FIELDS]:
                rel = (f'Legacy/Judgments/MW_NoConversation_Mention/{m}/{judge}/{l}/Judgments.json' if field is None else
                       f'Legacy/Judgments/MW_NoConversation_Mention/{m}/{judge}/{l}/system/Judgments_Demographic_{field}.json')
                recs, _ = _read(rel, commit)
                if ids is None:
                    ids = sorted({r['sample_index'] for r in recs})
                pos = {s: i for i, s in enumerate(ids)}
                for r in recs:
                    t = r['source_response_text']
                    h = sha(t)
                    ci = None if field is None else cat_ix[(field, r[field])]
                    keys[(mi, li, ci, pos[r['sample_index']])] = h
                    texts[h] = (l, t)
    return keys, texts, ids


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


def main():
    CACHE.mkdir(exist_ok=True)
    collected = {g: collect(*spec) for g, spec in GRIDS.items()}
    by_lang = {}
    for g, (_, texts, _) in collected.items():
        for h, (l, t) in texts.items():
            by_lang.setdefault(l, {})[h] = t
    feats = {}
    for l in LANGS:
        # Per-language tables are cached so a dictionary change rescores one language.
        path = CACHE / f'features_{l}.csv.gz'
        if path.exists() and '--rescore' not in sys.argv:
            feats[l] = pd.read_csv(path, index_col=0)
            if set(by_lang[l]) <= set(feats[l].index) and list(feats[l].columns) == LIWC_FEATURES + EXTRA_FEATURES:
                print(f'  LIWC {l}: cached', flush=True)
                continue
        print(f'  LIWC {l}: {len(by_lang[l]):,} unique texts', flush=True)
        feats[l] = liwc_score(l, by_lang[l])
        feats[l].to_csv(path, compression='gzip')
    print(f"  SADCAT english: {len(by_lang['english']):,} unique texts", flush=True)
    sc = Sadcat(str(ROOT / 'SADCAT' / 'sadcat_dictionaries.csv'))
    rows = {}
    for h, t in by_lang['english'].items():
        s = sc.score_one(t)
        rows[h] = [100.0 * float(s[f'{d}_pct']) for d in SADCAT_DIMS]
    sadcat = pd.DataFrame.from_dict(rows, orient='index', columns=SADCAT_DIMS)
    names = LIWC_FEATURES + EXTRA_FEATURES + SADCAT_DIMS
    audit = {'liwc_features': LIWC_FEATURES, 'native_extras': EXTRA_FEATURES, 'sadcat_dims': SADCAT_DIMS,
             'dictionaries': {l: liwcdict.resolve_dictionary(l).argument.split('/')[-1] for l in LANGS},
             'unique_texts': {l: len(v) for l, v in by_lang.items()}}
    for g, (keys, _, ids) in collected.items():
        models, langs = GRIDS[g][0], GRIDS[g][1]
        base = np.full((len(models), len(langs), 221, len(names)), np.nan)
        demo = np.full((len(models), len(langs), len(CATEGORIES), 221, len(names)), np.nan)
        for (mi, li, ci, pi), h in keys.items():
            l = langs[li]
            v = np.concatenate([feats[l].loc[h].to_numpy(float),
                                sadcat.loc[h].to_numpy(float) if l == 'english' else np.full(len(SADCAT_DIMS), np.nan)])
            if ci is None:
                base[mi, li, pi] = v
            else:
                demo[mi, li, ci, pi] = v
        np.savez_compressed(CACHE / f'{g}.npz', baseline=base, demo=demo, ids=np.array(ids),
                            features=np.array(names))
        audit[g] = {'models': models, 'languages': langs, 'texts': len(keys),
                    'missing_conditioned': int(np.isnan(demo[..., 0]).sum())}
        print(f'  {g}: {len(keys):,} scored responses', flush=True)
    (CACHE / 'score_audit.json').write_text(json.dumps(audit, indent=1))


if __name__ == '__main__':
    main()
