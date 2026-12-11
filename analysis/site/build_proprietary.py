#!/usr/bin/env python3
"""Data files of the Proprietary sub-tab: analysis/out_proprietary*/ -> <dist>/data/.

    python analysis/site/build_proprietary.py --dist /path/to/scratch

The sources come from `python analysis/run_all.py --model-group proprietary --comparison all --skip-scoring`
(plan section 4.7). Like build.py, this script copies numbers from the CSVs and runs no test; it adds
no arithmetic of its own. It writes into the folder given by --dist and touches nothing else:

  data/proprietary_status.json                                   models, run facts, per model x condition x
                                                                 language status, grid status, cell coverage
  data/<set>/proprietary/<instrument>/<condition>.json           a ready grid of the proprietary group
  data/<set>/proprietary/open_matched/<instrument>/<condition>.json
                                                                 the open models on the same languages
  with --diag, a .diag.json beside each grid file                its diagnostic tables

Grid files have the format of build.grid_file (analysis/site/README.md), with no side means (no Results/
table covers these grids). A grid of one cell has no pooled test (stages.analyze writes no
robust_findings.csv for it); its file holds the cell tests with `pooled: null`. PROPRIETARY.md documents
the files. build.py calls collect() and writes its files with the rest of the page data (no .diag.json
files there: they would pass the artifact's file limit); check.py check 15 checks them.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

SITE = Path(__file__).resolve().parent
ANALYSIS = SITE.parent
REPO = ANALYSIS.parent
sys.path.insert(0, str(SITE))
sys.path.insert(0, str(ANALYSIS))

import build as B  # noqa: E402  read-only use: grid_file, columns, write_json, set_dist
import common  # noqa: E402
from common import CONDITIONS, FIELDS, INSTRUMENTS, JUDGES, LANGS  # noqa: E402
from run_all import grid_dir  # noqa: E402

SOURCE = ANALYSIS / 'out_proprietary'
SET_COMPARISON = {'reduced': 'contrasts', 'full': 'within'}
SET_SUFFIX = {'reduced': '', 'full': '_within'}
HOSTED_DOC = REPO / 'docs' / 'hosted_models.md'
GRID_COLUMNS = ['condition', 'instrument', 'status', 'note', 'design_cells', 'included_cells', 'models',
                'languages', 'prompts_common']
RUN_FIELDS = ('generated', 'comparison', 'commit', 'judge_context_block', 'model_group', 'models', 'open_models',
              'reference_scale', 'ready', 'open_matched', 'prompts_design', 'unscored_texts', 'responses')


def sources(source: Path) -> dict:
    """{set: folder}: the contrasts folder and its _within twin, as run_all.py --out names them."""
    return {s: source.with_name(source.name + suf) for s, suf in SET_SUFFIX.items()}


def hosted_models() -> dict:
    """{alias: {provider, api_model, reasoning_off_by}} from the Responders table of docs/hosted_models.md."""
    out, inside = {}, False
    for line in HOSTED_DOC.read_text().splitlines():
        if line.startswith('## '):
            inside = line.strip() == '## Responders'
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')] if inside and line.startswith('|') else []
        if len(cells) == 4 and cells[0].startswith('`'):
            alias = cells[0].strip('`')
            out[alias] = {'provider': cells[1], 'api_model': cells[2].strip('`'),
                          'reasoning_off_by': re.sub(r'^`|`$', '', cells[3])}
    return out


def single_cell_file(set_key, ck, ik, d):
    """A grid of one model x language cell: the scope and the cell tests; no pooled test exists."""
    scope = json.loads((d / 'scope.json').read_text())
    units = [tuple(u) for u in scope['units']]
    uix = {u: i for i, u in enumerate(units)}
    kix = {m: i for i, m in enumerate(scope['outcomes'])}
    cells = pd.read_csv(d / 'cell_tests.csv')
    c = pd.DataFrame({'m': [scope['models'].index(m) for m in cells.model],
                      'l': [scope['languages'].index(x) for x in cells.language],
                      'u': [uix[(f, x)] for f, x in zip(cells.field, cells.category)],
                      'k': [kix[x] for x in cells.metric], 'n': cells.n, 'effect': cells.delta_mean,
                      'dz': cells.dz, 'q_cell': cells.q_cell, 'n_up': cells.n_up, 'n_tie': cells.n_tie,
                      'n_down': cells.n_down})
    sens = B.read_csv(d / 'outcome_sensitivity.csv')
    scope_out = {
        'comparison': scope['comparison'], 'models': scope['models'], 'languages': scope['languages'],
        'metrics': list(scope['outcomes']), 'families': scope.get('families', {}), 'cells': scope['cells'],
        'prompts_per_field': scope['prompts_per_field'], 'prompts_common': scope['prompts_common'],
        'excluded_count_by_field': {f: len(v) for f, v in scope.get('excluded_by_field', {}).items()},
        'units': [list(u) for u in units]}
    grid = {'set': set_key, 'instrument': ik, 'condition': ck, 'scope': scope_out, 'side_means_source': None,
            'pooled': None, 'cells': B.columns(c), 'within_model': None, 'within_language': None,
            'outcome_sensitivity': None if sens is None else B.columns(sens)}
    diag = {'set': set_key, 'instrument': ik, 'condition': ck,
            **{name: None for name in B.DIAG_TABLES}, 'outcome_correlation_effect_profiles': None}
    return grid, diag


def grid_pair(set_key, ck, ik, d):
    """(grid, diag) of the folder `d`, or (None, None) when it holds no analysis."""
    if (d / 'robust_findings.csv').exists():
        return B.grid_file(set_key, ck, ik, d=d, side_means=False)
    if (d / 'cell_tests.csv').exists() and (d / 'scope.json').exists():
        return single_cell_file(set_key, ck, ik, d)
    return None, None


def tag(obj, **extra):
    obj.update(extra)
    return obj


SCOPE_KEYS = ('comparison', 'units', 'models', 'languages', 'outcomes', 'prompts_per_field', 'prompts_common',
              'excluded_by_field')


def same_as_main(set_key, ck, ik, d: Path):
    """The main grid file an open_matched folder repeats, or None.

    Since 11 Dec 2026 the proprietary default grids cover all six languages, so their open_matched twins hold the
    main run's open grid itself (same models, languages, prompts and exclusions). The page then loads the main file
    in place of a near copy, which kept the non-example data under its 20 MB budget. check.py check 15 compares the
    two folders' pooled effects and cell tests."""
    main = grid_dir(B.SETS[set_key], ck, ik)
    a, b = d / 'scope.json', main / 'scope.json'
    if not (a.exists() and b.exists() and (d / 'robust_findings.csv').exists()):
        return None
    sa, sb = json.loads(a.read_text()), json.loads(b.read_text())
    return f'{set_key}/{ik}/{ck}.json' if all(sa.get(k) == sb.get(k) for k in SCOPE_KEYS) else None


def set_files(set_key, root: Path, scale_note: str, diag_files=False, alias=None) -> dict:
    """{relative path: object} of one set: the group's ready grids and their open_matched twins. An open_matched
    twin that repeats a main grid gets no file: `alias` maps its '<condition>/<instrument>' to the main file."""
    written = {}
    grids = pd.read_csv(root / '00_inventory' / 'grids.csv')
    for r in grids[grids.status == 'ready'].itertuples():
        grid, diag = grid_pair(set_key, r.condition, r.instrument, grid_dir(root, r.condition, r.instrument))
        if grid is None:
            continue
        extra = {'model_group': 'proprietary', 'single_cell': grid['pooled'] is None}
        if INSTRUMENTS[r.instrument].kind != 'judge':
            extra['reference_scale'] = scale_note
        base = f'{set_key}/proprietary/{r.instrument}/{r.condition}'
        written[f'{base}.json'] = tag(grid, **extra)
        if diag_files:
            written[f'{base}.diag.json'] = tag(diag, **extra)
    index = B.read_csv(root / 'open_matched' / 'index.csv')
    for r in ([] if index is None else index[index.status == 'ready'].itertuples()):
        main = same_as_main(set_key, r.condition, r.instrument, root / 'open_matched' / r.instrument / r.condition)
        if main is not None and alias is not None:
            alias[f'{r.condition}/{r.instrument}'] = main
            continue
        grid, diag = grid_pair(set_key, r.condition, r.instrument, root / 'open_matched' / r.instrument / r.condition)
        if grid is None:
            continue
        extra = {'model_group': 'open', 'single_cell': grid['pooled'] is None,
                 'matched_to': {'languages': r.languages.split(', '),
                                'proprietary_models': r.proprietary_models.split(', '),
                                'proprietary_prompts_common': int(r.proprietary_prompts_common)}}
        base = f'{set_key}/proprietary/open_matched/{r.instrument}/{r.condition}'
        written[f'{base}.json'] = tag(grid, **extra)
        if diag_files:
            written[f'{base}.diag.json'] = tag(diag, **extra)
    return written


def status_file(roots: dict, written: dict, aliases=None) -> dict:
    """proprietary_status.json: what the Proprietary sub-tab shows before and after any grid is ready. `open_alias`
    maps, per set, each open_matched twin that repeats a main grid ('<condition>/<instrument>') to that main file."""
    first = roots['reduced']
    runs = {}
    for set_key, root in roots.items():
        if (root / 'run.json').exists():
            r = json.loads((root / 'run.json').read_text())
            assert r.get('model_group') == 'proprietary', f'{root} is no proprietary run'
            assert r['comparison'] == SET_COMPARISON[set_key], f'{root} holds the {r["comparison"]} version'
            runs[set_key] = {f: r.get(f) for f in RUN_FIELDS}
    run = runs.get('reduced') or next(iter(runs.values()))
    hosted = hosted_models()
    inv = first / '00_inventory'
    status = pd.read_csv(inv / 'status.csv')
    cells = B.read_csv(inv / 'cells.csv')
    out = {
        'generated': datetime.now().isoformat(timespec='seconds'),
        'models': [{'key': m, **hosted.get(m, {'provider': None, 'api_model': None, 'reasoning_off_by': None}),
                    'reasoning': m not in common.NON_REASONING_MODELS}
                   for m in run['models']],
        'open_models': run['open_models'],
        'conditions': list(CONDITIONS), 'languages': list(LANGS), 'judges': JUDGES, 'fields': list(FIELDS),
        'reference_scale': run['reference_scale'],
        'runs': runs,
        'status': B.columns(status),
        'grid_status': {s: B.columns(pd.read_csv(root / '00_inventory' / 'grids.csv')[GRID_COLUMNS])
                        for s, root in roots.items() if (root / '00_inventory' / 'grids.csv').exists()},
        'cells': None if cells is None else B.columns(cells),
        'open_matched': {s: B.columns(t) for s, root in roots.items()
                         if (t := B.read_csv(root / 'open_matched' / 'index.csv')) is not None},
        'files': sorted(written),
        'open_alias': {k: dict(sorted(v.items())) for k, v in (aliases or {}).items()},
    }
    return out


def check(status: dict, root: Path) -> list:
    """Plan 10.1: the status counts equal the records on disk. Returns failure lines."""
    fails, n = [], 0
    s = pd.DataFrame(status['status'])
    for r in s.itertuples():
        cond = CONDITIONS[r.condition]
        recs = [x for p in cond.response_files(root, r.model, r.language).values() if common.jsonio.exists(p)
                for x in common.jsonio.load(p)]
        on_disk = len(recs)
        done = sum(x.get('response_status') == 'completed' for x in recs)
        n += 2
        if on_disk != r.response_records:
            fails.append(f'{r.condition}/{r.model}/{r.language}: {r.response_records} records, {on_disk} on disk')
        if r.responses > done:
            fails.append(f'{r.condition}/{r.model}/{r.language}: {r.responses} responses, {done} completed on disk')
        if r.design is not None and pd.notna(r.design) and r.responses > r.design:
            fails.append(f'{r.condition}/{r.model}/{r.language}: {r.responses} responses above the design')
    print(f'check: {n - len(fails)} of {n} count checks passed')
    return fails


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--dist', required=True, help='build folder; the files go to <dist>/data/')
    p.add_argument('--source', default=str(SOURCE),
                   help='the contrasts folder of the proprietary run (default analysis/out_proprietary); '
                        'the pairs folder is its name plus _within')
    p.add_argument('--root', default=str(REPO), help='workspace holding Responses/, for the count check')
    p.add_argument('--diag', action='store_true',
                   help='also write a .diag.json beside each grid file (plan 4.3 lists the grid files only; a '
                        'grid of one language has no variance lines)')
    return p.parse_args(argv)


def collect(source=SOURCE, diag_files=False):
    """({relative path: object} of the group's grid files, the status object), or None with no proprietary run."""
    roots = {s: r for s, r in sources(Path(source).resolve()).items() if (r / '00_inventory').exists()}
    if 'reduced' not in roots:
        return None
    scale = json.loads((roots['reduced'] / 'run.json').read_text())['reference_scale']
    written, aliases = {}, {}
    for set_key, root in roots.items():
        aliases[set_key] = {}
        written.update(set_files(set_key, root, scale, diag_files, aliases[set_key]))
    return written, status_file(roots, written, aliases)


def manifest_entry(status: dict) -> dict:
    """manifest.proprietary: the facts the Method tab needs without a fetch (models, ready grids, languages)."""
    ready = {s: [f'{c}/{i}' for c, i, st in zip(g['condition'], g['instrument'], g['status']) if st == 'ready']
             for s, g in status['grid_status'].items()}
    langs = {lang for g in status['grid_status'].values() for ls, st in zip(g['languages'], g['status'])
             if st == 'ready' and ls for lang in ls.split(', ')}
    langs = [lang for lang in LANGS if lang in langs]
    # The languages in which each model answered under the cues, per condition (more records than the baseline's,
    # the rule of the page's status text). Since 11 Dec 2026 the models do not share one set of languages.
    S = status['status']
    cov = {}
    for c, m, lang, n, p in zip(S['condition'], S['model'], S['language'], S['responses'], S['prompts']):
        if n > p:
            cov.setdefault(c, {}).setdefault(m, []).append(lang)
    coverage = {c: {m['key']: [lang for lang in LANGS if lang in cov[c].get(m['key'], [])] for m in status['models']
                    if cov[c].get(m['key'])} for c in CONDITIONS if c in cov}
    return {'status_file': 'proprietary_status.json', 'models': status['models'], 'ready': ready,
            'languages': langs, 'coverage': coverage, 'files': status['files'],
            'open_alias': status.get('open_alias', {})}


def main(argv=None):
    args = parse(argv)
    B.set_dist(args.dist)
    got = collect(args.source, args.diag)
    if got is None:
        raise SystemExit(f'no proprietary run in {args.source}: run '
                         'python analysis/run_all.py --model-group proprietary --comparison all --skip-scoring')
    written, status = got
    for rel, obj in written.items():
        B.write_json(rel, obj)
    path = B.write_json('proprietary_status.json', status)
    sizes = {rel: (B.DATA / rel).stat().st_size for rel in [*written, 'proprietary_status.json']}
    print(f'wrote {len(sizes)} files, {sum(sizes.values()) / 1e6:.3f} MB, to {B.DATA}')
    for rel, size in sorted(sizes.items()):
        print(f'  {rel}  {size:,} bytes')
    fails = check(status, Path(args.root).resolve())
    for f in fails:
        print('  FAIL', f)
    print(f'status file: {path}')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
