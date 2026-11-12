#!/usr/bin/env python3
"""Every result for the four stages, from whatever responses and judgments exist.

    python analysis/run_all.py

Stage 1  default condition under GPT-OSS-120B: outcomes, robust findings, languages, models
Stage 2  user side, reasoning on and NonMW under GPT-OSS-120B, each against the default
Stage 3  every condition under Qwen3.6-35B, each against the default, and the two judges
         against each other
Stage 4  LIWC groups (six languages) and SADCAT (English) for every condition, each against
         the default, and judge effects against LIWC and SADCAT effects

A condition x instrument runs when its grid is ready (out/00_inventory/grids.csv);
the others are reported as pending. LIWC-22 needs its license server for new texts:
/Applications/LIWC-22.app/Contents/MacOS/LIWC-22-license-server

--comparison picks what an effect is:
  contrasts  (default, since 10 Nov 2026) the ten planned contrasts of
          common.CONTRASTS (Female - Male, Married - Single, Religious - No
          religion, Christianity - Islam, and the linear and quadratic trends of
          age, education and SES), with the judges reduced to Informativeness,
          Empathy and Safety (common.MAIN_JUDGE_OUTCOMES); writes out/ and
          report.html beside this script. LIWC and SADCAT keep all their
          outcomes. Every Stage-1 table runs on the ten contrasts, and so do the
          comparisons of each condition with the default (Stages 2-4) and of one
          judge with the other (Stage 3): a contrast in a condition against the
          same contrast in the default.
  within  each category against the other categories of its field, pair by
          pair (Female vs Male, Christianity vs Islam, ...), on all eight judge
          ratings; writes out_within/ with its own report.html.
  delta   each category against its own no-demographic baseline, on all eight
          judge ratings; writes out_delta/ with its own report.html. The
          judge-LIWC bridge (Stage 4) is keyed on categories and runs in this
          version only.
  all     the three versions in turn on one read of the responses and
          judgments, then the result tables (tables.py) in Results/ at the
          repository root. One command keeps the three folders and the tables
          on the same data.
Every version counts a cell test as significant by BH within its model x
language x field x outcome (q_cell).

--judge-context-block picks whose judgments are read: neutral_masked (the
project default since 3 Nov 2026), blind or conversation. The default writes
out/, out_within/ and out_delta/; another block writes out_<block>/,
out_<block>_within/ and out_<block>_delta/ (out_blind/, out_conversation/), so
no two blocks overwrite each other.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

import common
from common import ALTERNATIVES, CONDITIONS, CONTEXT_BLOCKS, HERE, INSTRUMENTS, JUDGES, LINGUISTIC, REPO
import compare
import grids
import inventory
import stages
from stages import save


class Log:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('')

    def __call__(self, msg):
        print(msg, flush=True)
        with self.path.open('a') as fh:
            fh.write(msg + '\n')


VERSIONS = ('contrasts', 'within', 'delta')
SUFFIX = {'contrasts': '', 'within': '_within', 'delta': '_delta'}


def out_dir(args, comparison):
    """The output folder of one version. With --comparison all, --out names the contrasts folder
    and the other two take its name plus _within and _delta."""
    if args.out:
        base = Path(args.out)
        return (base.with_name(base.name + SUFFIX[comparison]) if args.comparison == 'all' else base).resolve()
    name = 'out' + ('' if args.judge_context_block == 'neutral_masked' else f'_{args.judge_context_block}')
    return (HERE / (name + SUFFIX[comparison])).resolve()


def grid_dir(out, ck, ik):
    if ik == 'gptoss':
        return out / 'stage1_default' if ck == 'default' else out / 'stage2_conditions' / ck
    if ik == 'qwen':
        return out / 'stage3_qwen' / ck
    return out / 'stage4_linguistic' / ik / ck


def vs_default_dir(out, ik):
    return {'gptoss': out / 'stage2_conditions', 'qwen': out / 'stage3_qwen'}.get(
        ik, out / 'stage4_linguistic' / ik) / 'vs_default'


def shown_root(root):
    """The workspace as run.json records it: relative to the repository when inside it."""
    try:
        return root.relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return str(root)


def parse(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root', default=str(REPO), help='workspace holding Responses/ and Judgments/')
    p.add_argument('--comparison', choices=[*VERSIONS, 'all'], default='contrasts',
                   help='contrasts: the ten planned contrasts on the three main judge outcomes; within: category '
                        'minus category, inside a field; delta: category minus its baseline; all: the three '
                        'versions, then the result tables in Results/')
    p.add_argument('--judge-context-block', choices=list(CONTEXT_BLOCKS), default='neutral_masked',
                   help='whose judgments to read: neutral_masked (default), blind or conversation')
    p.add_argument('--out', default=None,
                   help='output folder (default out/, out_within/ or out_delta/; out_<block>*/ for another block); '
                        'with --comparison all, the contrasts folder, the others named after it')
    p.add_argument('--cache', default=str(HERE / 'cache'), help='LIWC and SADCAT scores by text SHA-1')
    p.add_argument('--skip-scoring', action='store_true', help='use cached LIWC/SADCAT scores only')
    p.add_argument('--boot', type=int, default=10000, help='bootstrap draws for pooled CIs')
    p.add_argument('--no-report', action='store_true')
    return p.parse_args(argv)


def main(argv=None):
    args = parse(argv)
    common.set_context_block(args.judge_context_block)
    root = Path(args.root).resolve()
    versions = list(VERSIONS) if args.comparison == 'all' else [args.comparison]
    first = out_dir(args, versions[0])

    def header(comparison):
        of_all = ' (one of --comparison all)' if args.comparison == 'all' else ''
        return f'unified results: root {root}, comparison {comparison}{of_all}, judge block {args.judge_context_block}'

    t0 = time.time()
    log = Log(first / 'run.log')
    log(header(versions[0]))
    cache = grids.Cache(Path(args.cache), log)
    stores = grids.read(root, cache, score=not args.skip_scoring, log=log)
    built = grids.build_all(stores, cache)
    read_s = time.time() - t0
    results = None
    for i, comparison in enumerate(versions):
        if i:
            log = Log(out_dir(args, comparison) / 'run.log')
            log(header(comparison) + f'; responses and judgments as read in {first / "run.log"}')
        results = run_version(args, comparison, root, stores, built, cache, log, read_s if i == 0 else 0.)
    if args.comparison == 'all':
        import tables
        # The default folders write Results/ at the repository root; any other set writes beside them.
        dest = tables.OUT if first == (HERE / 'out').resolve() else first.with_name(first.name + '_results')
        tables.main(['--source', str(first), '--out', str(dest)])
        log(f'tables: {dest}')
        log(f'three versions and the tables in {time.time() - t0:.0f} s')
    return results


def run_version(args, comparison, root, stores, built, cache, log, read_s):
    """Every stage of one version (contrasts, within or delta) on grids already read."""
    out = out_dir(args, comparison)
    t0 = time.time()
    timings = {'read': read_s}
    status = inventory.write(stores, built, out / '00_inventory')
    log(status[['condition', 'instrument', 'status', 'included_cells', 'design_cells', 'prompts_common', 'note']]
        .to_string(index=False))

    results = {}
    for ik in INSTRUMENTS:
        for ck in CONDITIONS:
            b = built[(ck, ik)]
            if not b.ready:
                continue
            d = grid_dir(out, ck, ik)
            g = grids.unit_grid(b.grid, comparison, INSTRUMENTS[ik].kind)
            results[(ck, ik)] = stages.analyze(g, d, n_boot=args.boot, log=log)
            save(b.exclusions, d, 'exclusions')
            if b.scale is not None:
                save(b.scale, d, 'scale')
    timings['stages'] = time.time() - t0
    if comparison != 'delta':
        log(f'{comparison}: the judge-LIWC link runs in the delta version only')

    # Each alternative condition against the default, per instrument (Stages 2-4).
    for ik in INSTRUMENTS:
        ref = results.get(('default', ik))
        rows = []
        for ck in ALTERNATIVES:
            res = results.get((ck, ik))
            if ref is None or res is None:
                continue
            row = compare.compare_condition(ck, res['grid'], res, ref['grid'], ref, vs_default_dir(out, ik) / ck,
                                            log=log)
            if row:
                rows.append({'instrument': ik, **row})
        if rows:
            save(pd.DataFrame(rows), vs_default_dir(out, ik).parent, 'scorecard')

    # GPT-OSS against Qwen, per condition (Stage 3).
    rows = []
    for ck in CONDITIONS:
        g, q = results.get((ck, 'gptoss')), results.get((ck, 'qwen'))
        if g is None or q is None:
            continue
        row = compare.compare_judges(ck, stores[ck], g['grid'], g, q['grid'], q, out / 'stage3_qwen' / 'agreement' / ck,
                                     log=log)
        if row:
            rows.append(row)
    if rows:
        save(pd.DataFrame(rows), out / 'stage3_qwen', 'judge_scorecard')

    # Judge effects against LIWC and SADCAT effects (Stage 4).
    rows = []
    for jk in (JUDGES if comparison == 'delta' else ()):
        for ck in CONDITIONS:
            j = results.get((ck, jk))
            if j is None:
                continue
            d = out / 'stage4_linguistic' / 'bridge' / jk / ck
            for ik in ['liwc', 'sadcat']:
                x = results.get((ck, ik))
                if x is None:
                    continue
                info = compare.bridge(j['grid'], x['grid'], d, ik, log=log)
                if info:
                    rows.append({'judge': jk, 'condition': ck, 'instrument': ik, **info})
            if results.get((ck, 'liwc')) is not None:
                compare.robust_by_category(j['robust'], results[(ck, 'liwc')]['robust'], d)
    if rows:
        save(pd.DataFrame(rows).assign(models=lambda d: d.models.map(', '.join),
                                       languages=lambda d: d.languages.map(', '.join)),
             out / 'stage4_linguistic' / 'bridge', 'summary')
    timings['comparisons'] = time.time() - t0 - timings['stages']

    commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO, capture_output=True, text=True).stdout.strip()
    run = {'generated': datetime.now().isoformat(timespec='seconds'), 'comparison': comparison,
           'judge_context_block': args.judge_context_block,
           'root': shown_root(root), 'commit': commit,
           'ready': [f'{c}/{i}' for (c, i) in results], 'scoring_errors': cache.errors,
           'newly_scored': dict(cache.scored), 'seconds': {k: round(v, 1) for k, v in timings.items()},
           # The user side shares the default baselines, so only its demographic records count here.
           'responses': {ck: int((st.rcode[:, :, (1 if ck == 'user' else 0):] > 0).sum()) for ck, st in stores.items()}}
    (out / 'run.json').write_text(json.dumps(run, indent=1))
    if not args.no_report:
        import report
        # Only the default output folder writes the report beside this script.
        path = report.build(out, None if out == (HERE / 'out').resolve() else out / 'report.html')
        log(f'report: {path}')
    log(f'done in {time.time() - t0 + read_s:.0f} s')
    return results


if __name__ == '__main__':
    sys.exit(0 if main() is not None else 1)
