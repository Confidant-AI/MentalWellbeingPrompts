#!/usr/bin/env python3
"""Optional heuristic language screen; requires langid (1.1.6) and numpy.

Usage: python language_screen.py SNAPSHOT_ROOT OUTPUT_DIR [PACKAGE_DIRECTORY]
Classifications are review candidates, not ground truth.
"""
import collections
import csv
import json
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from MWPromptSets import parse_corpus_path
if len(sys.argv) > 3:
    sys.path.insert(0, sys.argv[3])
from langid.langid import LanguageIdentifier, model

root, out = map(Path, sys.argv[1:3])
identifier = LanguageIdentifier.from_modelstring(model, norm_probs=True)
identifier.set_languages(['en', 'fr', 'de', 'it', 'es', 'nl', 'pt', 'ru', 'zh', 'ar'])
codes = dict(english='en', french='fr', german='de', italian='it', spanish='es', dutch='nl')
counts = collections.Counter()
with (out / 'language_candidates.csv').open('w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['file','record_key','expected','predicted_head','confidence_head','predicted_tail','confidence_tail','characters','status','head','tail'])
    paths = [p for base in ['Legacy/Responses/MW_Mention','Legacy/Responses/NonMW_Mention'] for p in sorted((root / base).rglob('*.json'))]
    for i, path in enumerate(paths):
        rows = json.loads(path.read_text())
        relative = path.relative_to(root)
        parsed = parse_corpus_path(relative)
        lang = parsed.language
        for row in rows:
            text = row.get('response_text') or ''
            if not isinstance(text,str) or not text.strip(): continue
            # The head identifies the main answer language; the tail verifies
            # suspected mismatches and distinguishes mixed-language answers.
            predicted, confidence = identifier.classify(text[:1600])
            counts[(str(parsed.tree_root),parsed.model,lang,predicted)] += 1
            if predicted != codes[lang]:
                tail, tc = identifier.classify(text[-1600:])
                writer.writerow([str(relative),row.get('record_key'),codes[lang],predicted,confidence,tail,tc,len(text),row.get('response_status'),text[:500],text[-350:]])
        if (i + 1) % 100 == 0:
            f.flush(); print(f'Language screened {i+1}/{len(paths)} files',flush=True)
with (out / 'language_counts.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['root','model','target_language','predicted_language','records'])
    w.writerows([*key,value] for key,value in sorted(counts.items()))
print('Language screening complete',flush=True)
