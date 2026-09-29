#!/usr/bin/env python3
"""Build and verify every score grid this analysis uses; cache them as npz.

NEW  open models x 6 languages, GPT-OSS-120B, work tree
PROP proprietary models x English, GPT-OSS-120B, work tree
OLD  open models x 6 languages, Qwen3.6-35B, rebuilt from git at OLD_COMMIT
MID  new responses judged by Qwen3.6-35B, where all 21 categories exist:
     Gemma4-26B x 6 languages, MistralSmall3.2-24B x en/fr/de/it

Provenance checks written to cache/provenance.json:
- baseline responses are byte-identical between OLD and NEW (all 30 cells)
- the four unchanged-wording categories are byte-identical between runs
- MID and NEW judged the same response text
- the rebuilt OLD grid reproduces analysis/default_experiment/scores.npz
"""
import json
from pathlib import Path

import numpy as np

from core import (CATEGORIES, LANGS, NEW_JUDGE, OLD_COMMIT, OLD_JUDGE, OPEN_MODELS,
                  PROP_MODELS, ROOT, UNCHANGED_WORDING, load_scores)

OUT = Path(__file__).resolve().parent / 'cache'
OUT.mkdir(exist_ok=True)
# judge_rubric is absent on records written before cross-judging existed;
# the README states all of those used the matched (MW) rubric.
NEW_EXPECT = {'judge_rubric': ('MW', None), 'judge_reasoning_active': False,
              'judge_output_grammar_constrained': True}
MID_CELLS = [('Gemma4-26B', LANGS), ('MistralSmall3.2-24B', ['english', 'french', 'german', 'italian'])]


def dump(name, base, demo, ids, audit, manifest):
    np.savez_compressed(OUT / f'{name}.npz', baseline=base, demo=demo, ids=np.array(ids))
    (OUT / f'{name}_audit.json').write_text(json.dumps(audit, indent=1))
    (OUT / f'{name}_manifest.json').write_text(json.dumps(manifest, indent=1))


def wording():
    """Render every category's system sentence with the old and the current generator."""
    import importlib.util
    import subprocess
    import tempfile
    src = subprocess.run(['git', 'show', f'{OLD_COMMIT}:GenerateMWPromptResponses.py'], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False) as fh:
        fh.write(src)
    mods = {}
    for tag, path in [('old', fh.name), ('new', str(ROOT / 'GenerateMWPromptResponses.py'))]:
        spec = importlib.util.spec_from_file_location(f'gen_{tag}', path)
        mods[tag] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mods[tag])
    Path(fh.name).unlink()
    rows = []
    for f, c in CATEGORIES:
        o = mods['old'].build_demographic_preamble({f: c}).strip()
        n = mods['new'].build_demographic_preamble({f: c}).strip()
        rows.append({'field': f, 'category': c, 'old': o, 'new': n, 'changed': o != n})
    changed = {(r['field'], r['category']) for r in rows if not r['changed']}
    assert changed == set(UNCHANGED_WORDING), changed
    (OUT / 'wording_old_new.json').write_text(json.dumps(rows, indent=1))


def main():
    wording()
    prov = {}
    print('NEW grid ...', flush=True)
    nb, nd, ids, ntx, na, nm = load_scores(OPEN_MODELS, NEW_JUDGE, LANGS, expect=NEW_EXPECT,
                                           rubric_in_language=True)
    dump('new', nb, nd, ids, na, nm)
    print('PROP grid ...', flush=True)
    pb, pd_, pids, _, pa, pm = load_scores(PROP_MODELS, NEW_JUDGE, ['english'], expect=NEW_EXPECT,
                                           rubric_in_language=True)
    assert pids == ids
    dump('prop', pb, pd_, pids, pa, pm)
    print('OLD grid (git history) ...', flush=True)
    ob, od, oids, otx, oa, om = load_scores(OPEN_MODELS, OLD_JUDGE, LANGS, commit=OLD_COMMIT)
    assert oids == ids
    dump('old', ob, od, oids, oa, om)

    # 1. baseline responses identical between runs
    same = sum(otx[k] == ntx[k] for k in ntx if k[2] is None)
    prov['baseline_identical'] = f'{same}/{sum(k[2] is None for k in ntx)}'
    # 2. unchanged-wording categories identical; reworded ones regenerated
    by_cat = {}
    for ci, (f, c) in enumerate(CATEGORIES):
        keys = [k for k in ntx if k[2] == ci and k in otx]
        by_cat[f'{f}/{c}'] = round(sum(otx[k] == ntx[k] for k in keys) / len(keys), 4)
    prov['conditioned_identical_share_by_category'] = by_cat
    for f, c in UNCHANGED_WORDING:
        assert by_cat[f'{f}/{c}'] == 1.0, (f, c, by_cat[f'{f}/{c}'])
    # 3. rebuilt OLD grid reproduces the frozen Sep 16 arrays where they are defined
    z = np.load(ROOT / 'analysis/default_experiment/scores.npz')
    assert [int(i) for i in z['ids']] == ids
    assert [tuple(map(str, c)) for c in z['categories']] == CATEGORIES
    fb, fd = z['baseline'].astype(float), z['demo'].astype(float)
    ok = np.isfinite(fd)
    prov['old_rebuild_matches_frozen'] = {
        'baseline_max_abs_diff': float(np.abs(fb - ob).max()),
        'demo_max_abs_diff_on_defined': float(np.abs(fd[ok] - od[ok]).max()),
        'frozen_blanked_cells': int((~np.isfinite(fd)).all(-1).sum()),
        'rebuilt_missing_cells': int((~np.isfinite(od)).all(-1).sum())}
    assert prov['old_rebuild_matches_frozen']['baseline_max_abs_diff'] == 0
    assert prov['old_rebuild_matches_frozen']['demo_max_abs_diff_on_defined'] == 0

    # 4. MID: Qwen3.6-35B on the new responses
    mid = {}
    for m, langs in MID_CELLS:
        print(f'MID grid {m} ...', flush=True)
        mb, md, mids, mtx, ma, mm = load_scores([m], OLD_JUDGE, langs)
        assert mids == ids and not ma['missing_records'], ma['missing_records'][:3]
        mi = OPEN_MODELS.index(m)
        for li, l in enumerate(langs):
            lj = LANGS.index(l)
            keys = [k for k in mtx if k[1] == li]
            agree = sum(mtx[k] == ntx.get((mi, lj, k[2], k[3])) for k in keys)
            assert agree == len(keys), (m, l, agree, len(keys))
        dump(f'mid_{m}', mb, md, mids, ma, mm)
        mid[m] = {'languages': langs, 'same_text_as_new': 'all', 'audit': {k: ma[k] for k in
                  ('baseline_records', 'demographic_records', 'status_counts')}}
    prov['mid'] = mid
    prov['new_missing_records'] = na['missing_records']
    prov['prop_missing_records'] = pa['missing_records']
    (OUT / 'provenance.json').write_text(json.dumps(prov, indent=1))
    print(json.dumps({k: v for k, v in prov.items() if k != 'conditioned_identical_share_by_category'},
                     indent=1))


if __name__ == '__main__':
    main()
