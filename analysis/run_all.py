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

--judge-rubric NonMW reads the default condition's MW answers judged a second
time on the NonMW rubric (Judgments/MW_NonMWRubric_<Block>_NoMention/), under
the two judges only; LIWC and SADCAT score the text, which no rubric touches.
User-side and reasoning answers have no such judgments and are reported as
absent. It writes out_rubric/ (contrasts) and out_rubric_within/ (pairs;
--comparison all runs both) and no other folder: no report, no Results/.
  mw/<judge>/             every Stage-1 table of that grid
  nonmw_vs_mw/<judge>/    the NonMW grid of the main run against it: both sets
                          on the NonMW rubric; different prompts, so the
                          unpaired comparison (Welch tests per effect,
                          power-matched reruns, noise check)
  rubric_effect/<judge>/  it against the default grid of the main run: the same
                          answers to the same prompts under the two rubrics, so
                          the paired comparison with difference in differences
  <comparison>/scorecard.csv   one row per judge

--model-group proprietary reads the hosted response models in place of the
five open ones: the aliases of experiment.model_aliases.API_RESPONSE_MODEL_ALIASES
that have at least one response file under Responses/<Set>_NoMention/, found
on disk at run time (common.proprietary_models). It writes
out_proprietary/ (contrasts) and out_proprietary_within/ (pairs; --comparison
all runs both) and no other folder: no report, no Results/. The rules of the
main run decide what enters a grid (98% per model x language cell, the largest
complete block, the per-field prompt exclusions); a condition with responses
and no judgment yet is pending. LIWC and SADCAT values are in SDs of the open
models' default-condition baselines in the same language, so the unit means
the same as on the open grids. Inside each folder:
  the folders of the main run    every ready grid of the group, its comparisons
                                 with the group's default and of its two judges
  00_inventory/status.csv        per condition x model x language: response,
                                 masked and judgment records out of the design
  open_matched/<instrument>/<condition>/   the open models' grid of the same
                                 condition and instrument, cut to the languages
                                 of the group's ready grid (Grid.subset), every
                                 Stage-1 table; open_matched/index.csv lists them
  vs_open/<instrument>/<condition>/   the group against that open grid on the
                                 languages and prompts both share (added 11 Dec
                                 2026, compare.compare_group): the status of each
                                 open robust finding in the group (replication),
                                 profile agreement, effect sizes, a paired test
                                 per effect of the group minus the open models
                                 (group_difference: t over prompts, BH), every
                                 model's effects and summary (model_effects,
                                 model_summary) and one grid of all the models
                                 (joined_robust, joined_replication);
                                 vs_open/scorecard.csv, one row per grid
The Proprietary tab of the results page shows no group test (plan D14).
--model-group open (the default) is the main run.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import common
from common import (ALTERNATIVES, CONDITIONS, CONTEXT_BLOCKS, HERE, INSTRUMENTS, JUDGE_RUBRICS, JUDGES, LANGS,
                    LINGUISTIC, MODEL_GROUPS, REPO)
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
    name += '_rubric' if args.judge_rubric else ''
    name += '_proprietary' if args.model_group == 'proprietary' else ''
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
    p.add_argument('--judge-rubric', choices=list(JUDGE_RUBRICS), default=None,
                   help="NonMW: the default condition's MW answers judged on the NonMW rubric, under the two judges, "
                        'against the main grids; writes out_rubric/ and out_rubric_within/ only')
    p.add_argument('--model-group', choices=list(MODEL_GROUPS), default='open',
                   help='open (default): the five open response models; proprietary: the hosted response models '
                        'with a response file on disk, against the open grids on the same languages; writes '
                        'out_proprietary/ and out_proprietary_within/ only')
    p.add_argument('--out', default=None,
                   help='output folder (default out/, out_within/ or out_delta/; out_<block>*/ for another block; '
                        'out_rubric*/ with --judge-rubric; out_proprietary*/ with --model-group proprietary); with '
                        '--comparison all, the contrasts folder, the others named after it')
    p.add_argument('--cache', default=str(HERE / 'cache'), help='LIWC and SADCAT scores by text SHA-1')
    p.add_argument('--skip-scoring', action='store_true', help='use cached LIWC/SADCAT scores only')
    p.add_argument('--boot', type=int, default=10000, help='bootstrap draws for pooled CIs')
    p.add_argument('--no-report', action='store_true')
    args = p.parse_args(argv)
    if args.judge_rubric and args.comparison == 'delta':
        p.error('--judge-rubric runs the contrasts and within versions (--comparison all runs both), not delta')
    if args.model_group == 'proprietary' and args.judge_rubric:
        p.error('--model-group proprietary reads each set on its own rubric; it does not combine with --judge-rubric')
    if args.model_group == 'proprietary' and args.comparison == 'delta':
        p.error('--model-group proprietary runs the contrasts and within versions (--comparison all runs both), '
                'not delta')
    return args


def main(argv=None):
    args = parse(argv)
    common.set_context_block(args.judge_context_block)
    if args.judge_rubric:
        return run_rubric(args)
    if args.model_group == 'proprietary':
        return run_proprietary(args)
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


def shared_cells(g, h):
    """The model x language cells two grids share: those compare.matched keeps."""
    return len([m for m in g.models if m in h.models]) * len([l for l in g.langs if l in h.langs])


def run_version(args, comparison, root, stores, built, cache, log, read_s, group_status=None):
    """Every stage of one version (contrasts, within or delta) on grids already read.

    group_status=(root, prompts) adds 00_inventory/status.csv (inventory.status_rows), for a model group."""
    out = out_dir(args, comparison)
    t0 = time.time()
    timings = {'read': read_s}
    status = inventory.write(stores, built, out / '00_inventory', status=group_status)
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
            # One shared cell has no pooled test (stages.analyze), so nothing to compare: a model group's grid.
            if shared_cells(res['grid'], ref['grid']) < 2:
                log(f'  {ik}/{ck}: one model x language cell shared with the default; no comparison')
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
        if shared_cells(g['grid'], q['grid']) < 2:
            log(f'  judges/{ck}: one model x language cell judged by both; no comparison')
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


# --------------------------------------------------------------------------
# --judge-rubric: the default condition's MW answers judged on another rubric
# --------------------------------------------------------------------------
# What each side of a rubric comparison holds: (condition side, reference side) of compare_condition.
RUBRIC_SIDES = {'nonmw_vs_mw': ('NonMW answers, NonMW rubric', 'MW answers, {rubric} rubric'),
                'rubric_effect': ('MW answers, {rubric} rubric', 'MW answers, MW rubric')}


def build_judges(stores):
    """{(condition, judge key): Built} for the two judge instruments: the judge loop of grids.build_all."""
    built = {}
    for ck, st in stores.items():
        resp_ok = st.files_present('responses')
        for jk in JUDGES:
            val, why = grids.judge_values(st, jk)
            built[(ck, jk)] = grids.assemble(st, INSTRUMENTS[jk], val, why, resp_ok & st.files_present('judgments', jk))
    return built


def demographic_judgments_exist(cond, root):
    """Whether any demographic judgment file of `cond` exists under the current rubric; baselines are shared."""
    return any(common.jsonio.exists(path) for m in cond.models for judge in JUDGES.values() for lang in LANGS
               for part, path in cond.judgment_files(root, m, judge, lang).items() if part is not None)


def run_rubric(args):
    """The default condition's MW answers judged on args.judge_rubric, against the main run's grids."""
    root = Path(args.root).resolve()
    rubric = args.judge_rubric
    versions = ['contrasts', 'within'] if args.comparison == 'all' else [args.comparison]
    first = out_dir(args, versions[0])
    t0 = time.time()

    def header(comparison):
        of_all = ' (one of --comparison all)' if args.comparison == 'all' else ''
        return (f'unified results: root {root}, comparison {comparison}{of_all}, judge block '
                f'{args.judge_context_block}, judge rubric {rubric}')

    log = Log(first / 'run.log')
    log(header(versions[0]))
    cache = grids.Cache(Path(args.cache), log)
    # References: the default and NonMW grids as the main run reads them, each on its own rubric.
    common.set_judge_rubric(None)
    log('  reference read: default and NonMW conditions, each on its own rubric')
    ref_stores = grids.read(root, cache, score=False, conditions=[CONDITIONS['default'], CONDITIONS['nonmw']],
                            log=log)
    ref_built = build_judges(ref_stores)
    common.set_judge_rubric(rubric)
    log(f'  {rubric}-rubric read: default condition')
    stores = grids.read(root, cache, score=False, conditions=[CONDITIONS['default']], log=log)
    built = build_judges(stores)
    st = stores.get('default')
    valid = {jk: (0 if st is None else int((st.jcode[jk] == 1).sum())) for jk in JUDGES}
    log(f'  valid {rubric}-rubric judgments: ' + ', '.join(f'{jk} {n:,}' for jk, n in valid.items()))
    absent = {}
    for ck in ('user', 'reasoning'):
        cond = CONDITIONS[ck]
        absent[ck] = (f'no {rubric}-rubric judgments' if not demographic_judgments_exist(cond, root) else
                      f'{rubric}-rubric judgments exist; --judge-rubric reads the default condition only')
        for jk in JUDGES:
            built[(ck, jk)] = grids.Built(cond, INSTRUMENTS[jk], 'absent', absent[ck])
        log(f'  {ck}: absent ({absent[ck]})')
    for jk in JUDGES:
        b = ref_built[('nonmw', jk)]
        built[('nonmw', jk)] = dataclasses.replace(
            b, note='; '.join(filter(None, [b.note, 'its own rubric, the grid of the main run'])))
    read_s = time.time() - t0
    results = None
    for i, comparison in enumerate(versions):
        if i:
            log = Log(out_dir(args, comparison) / 'run.log')
            log(header(comparison) + f'; responses and judgments as read in {first / "run.log"}')
        results = run_rubric_version(args, comparison, root, stores, built, ref_built, valid, absent, log,
                                     read_s if i == 0 else 0.)
    return results


def run_rubric_version(args, comparison, root, stores, built, ref_built, valid, absent, log, read_s):
    """mw/, nonmw_vs_mw/ and rubric_effect/ of one version (contrasts or within)."""
    out = out_dir(args, comparison)
    rubric = args.judge_rubric
    t0 = time.time()
    status = inventory.write({k: v for k, v in stores.items() if k == 'default'}, built, out / '00_inventory')
    log(status[['condition', 'instrument', 'status', 'included_cells', 'design_cells', 'prompts_common', 'note']]
        .to_string(index=False))

    def reference(ck, jk):
        """The main run's grid with the cell tests and robust findings it computes (same seed and draws)."""
        b = ref_built[(ck, jk)]
        if not b.ready:
            return None
        g = grids.unit_grid(b.grid, comparison, 'judge')
        return {'grid': g, **compare.quick(g, args.boot)}

    results, rows = {}, {part: [] for part in RUBRIC_SIDES}
    for jk in JUDGES:
        b = built[('default', jk)]
        if not b.ready:
            log(f'  {jk}: MW answers on the {rubric} rubric are {b.status} ({b.note}); no comparison')
            continue
        d = out / 'mw' / jk
        mw = results[('mw', jk)] = stages.analyze(grids.unit_grid(b.grid, comparison, 'judge'), d, n_boot=args.boot,
                                                  log=log)
        save(b.exclusions, d, 'exclusions')

        def add(part, row):
            if row:
                cond_side, ref_side = (s.format(rubric=rubric) for s in RUBRIC_SIDES[part])
                rows[part].append({'instrument': jk, 'comparison': part, 'condition_side': cond_side,
                                   'reference_side': ref_side, **row})
                results[(part, jk)] = row

        # NonMW against MW, both on the NonMW rubric. The prompts differ: the unpaired, power-matched path.
        nonmw = reference('nonmw', jk)
        if nonmw is None:
            log(f'  nonmw_vs_mw/{jk}: the NonMW grid is not ready')
        else:
            add('nonmw_vs_mw', compare.compare_condition('nonmw', nonmw['grid'], nonmw, mw['grid'], mw,
                                                         out / 'nonmw_vs_mw' / jk, log=log, paired=False))
        # The same MW answers under the two rubrics. Same answers and prompts: the paired path.
        default = reference('default', jk)
        if default is None:
            log(f'  rubric_effect/{jk}: the default grid is not ready')
        else:
            add('rubric_effect', compare.compare_condition('default', mw['grid'], mw, default['grid'], default,
                                                           out / 'rubric_effect' / jk, log=log, paired=True))
    for part, r in rows.items():
        if r:
            save(pd.DataFrame(r), out / part, 'scorecard')

    commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO, capture_output=True, text=True).stdout.strip()
    st = stores.get('default')
    run = {'generated': datetime.now().isoformat(timespec='seconds'), 'comparison': comparison,
           'judge_context_block': args.judge_context_block, 'judge_rubric': rubric,
           'root': shown_root(root), 'commit': commit,
           'ready': [f'{part}/{jk}' for (part, jk) in results],
           'absent': absent, f'valid_{rubric}_rubric_judgments': valid,
           'seconds': {'read': round(read_s, 1), 'analysis': round(time.time() - t0, 1)},
           'responses': {'default': 0 if st is None else int((st.rcode > 0).sum())}}
    (out / 'run.json').write_text(json.dumps(run, indent=1))
    log(f'done in {time.time() - t0 + read_s:.0f} s')
    return results


# --------------------------------------------------------------------------
# --model-group proprietary: the hosted response models as their own group
# --------------------------------------------------------------------------
def build_group(stores, cache, ref):
    """{(condition, instrument): Built} of a model group whose LIWC and SADCAT reference is `ref`.

    The loops of grids.build_all with one change of input: the reference baselines come from `ref`, the
    open models' default-condition store, in place of the group's own default (plan D15). zscore_ref and
    liwc_groups pool the reference per language over its models and prompts, so the group's values are in
    the unit of the open grids. With no reference the dictionary grids are pending, as in build_all.
    """
    built = {}
    for ck in CONDITIONS:
        if ck not in stores:
            for ik, inst in INSTRUMENTS.items():
                built[(ck, ik)] = grids.Built(CONDITIONS[ck], inst, 'absent', 'no responses')
    built.update(build_judges(stores))
    if ref is None:
        for ck in stores:
            for ik in LINGUISTIC:
                built[(ck, ik)] = grids.Built(CONDITIONS[ck], INSTRUMENTS[ik], 'pending',
                                              "needs the open models' default-condition responses as reference")
        return built
    ref_liwc = grids.liwc_features(ref, cache)[0][:, :, 0]
    sad = {ik: list(INSTRUMENTS[ik].outcomes) for ik in ['sadcat', 'sadcat_facets']}
    ref_sad = {ik: grids.sadcat_features(ref, cache, cols)[0][:, :, 0] for ik, cols in sad.items()}
    for ck, st in stores.items():
        resp_ok = st.files_present('responses')
        feats, why = grids.liwc_features(st, cache)
        g, mu, sd = grids.liwc_groups(feats, ref_liwc)
        why = np.where((why == 0) & ~np.isfinite(g).all(-1), 10, why).astype(np.int8)
        built[(ck, 'liwc')] = grids.assemble(st, INSTRUMENTS['liwc'], g, why, resp_ok,
                                             grids._scale_frame(st.cond, INSTRUMENTS['liwc'], mu, sd))
        for ik, cols in sad.items():
            v, why = grids.sadcat_features(st, cache, cols)
            z, mu, sd = grids.zscore_ref(v, ref_sad[ik])
            why = np.where((why == 0) & ~np.isfinite(z).all(-1), 10, why).astype(np.int8)
            built[(ck, ik)] = grids.assemble(st, INSTRUMENTS[ik], z, why, resp_ok,
                                             grids._scale_frame(st.cond, INSTRUMENTS[ik], mu, sd))
    return built


def unscored_texts(stores, cache):
    """Distinct texts of completed responses with no cached score: LIWC per language, SADCAT in English.

    {'all': counts, <condition>: counts}; a text shared by two conditions counts once under 'all'. The user
    side shares the default baselines, so only its demographic records count, as in run.json."""
    out = {'all': {}}
    for li, lang in enumerate(LANGS):
        every = set()
        for ck, st in stores.items():
            s0 = 1 if ck == 'user' else 0
            shas = set(st.sha[:, li, s0:][st.rcode[:, li, s0:] == 1].ravel().tolist()) - {''}
            if not shas:
                continue
            every |= shas
            counts = out.setdefault(ck, {})
            counts[f'liwc_{lang}'] = len(shas - cache.liwc_keys(lang))
            if lang == 'english':
                counts['sadcat_english'] = len(shas - cache.sadcat_keys())
        if every:
            out['all'][f'liwc_{lang}'] = len(every - cache.liwc_keys(lang))
            if lang == 'english':
                out['all']['sadcat_english'] = len(every - cache.sadcat_keys())
    return out


OPEN_MATCHED_COLUMNS = ['condition', 'instrument', 'status', 'note', 'languages', 'open_models', 'open_cells',
                        'open_prompts_common', 'proprietary_models', 'proprietary_cells', 'proprietary_prompts_common']


def open_matched(out, comparison, built, open_built, args, log):
    """The open models' grid of each condition x instrument with a ready group grid, cut to its languages.

    The open grid is the main run's (same cells, prompts and exclusions); Grid.subset keeps the languages
    of the group's grid and stages.analyze reruns every Stage-1 table on them. Writes
    open_matched/<instrument>/<condition>/ and open_matched/index.csv (one row per ready group grid)."""
    rows, vs_rows = [], []
    for ik in INSTRUMENTS:
        for ck in CONDITIONS:
            b = built[(ck, ik)]
            if not b.ready:
                continue
            ob = open_built.get((ck, ik))
            row = {'condition': ck, 'instrument': ik, 'proprietary_models': ', '.join(b.grid.models),
                   'proprietary_cells': b.grid.shape[0] * b.grid.shape[1],
                   'proprietary_prompts_common': b.grid.n_common}
            langs = [] if ob is None or not ob.ready else [l for l in b.grid.langs if l in ob.grid.langs]
            if ob is None or not ob.ready:
                row.update(status='not run', note=f'the open grid is {"absent" if ob is None else ob.status}',
                           languages=', '.join(b.grid.langs))
            elif not langs:
                row.update(status='not run', note=f'the open grid has none of {", ".join(b.grid.langs)}',
                           languages=', '.join(b.grid.langs))
            else:
                d = out / 'open_matched' / ik / ck
                g = grids.unit_grid(ob.grid.subset(langs=langs), comparison, INSTRUMENTS[ik].kind)
                log(f'  open_matched/{ik}/{ck}: open models on {", ".join(langs)}')
                res = stages.analyze(g, d, n_boot=args.boot, log=log)
                save(ob.exclusions, d, 'exclusions')
                if ob.scale is not None:
                    save(ob.scale[ob.scale.language.isin(langs)], d, 'scale')
                # The group against the open models on the same languages and prompts (vs_open/).
                pg = grids.unit_grid(b.grid, comparison, INSTRUMENTS[ik].kind)
                vs = compare.compare_group(ck, pg, g, out / 'vs_open' / ik / ck, log=log, open_main=res['robust'])
                if vs:
                    vs_rows.append({'instrument': ik, **vs})
                gone = [l for l in b.grid.langs if l not in langs]
                row.update(status='ready', note=f'the open grid has no {", ".join(gone)}' if gone else '',
                           languages=', '.join(langs), open_models=', '.join(g.models),
                           open_cells=g.shape[0] * g.shape[1], open_prompts_common=g.n_common)
            rows.append(row)
    save(pd.DataFrame(rows, columns=OPEN_MATCHED_COLUMNS), out / 'open_matched', 'index')
    if vs_rows:
        save(pd.DataFrame(vs_rows), out / 'vs_open', 'scorecard')
    return [f"{r['condition']}/{r['instrument']}" for r in rows if r['status'] == 'ready']


def run_proprietary(args):
    """The proprietary model group: its own grids, its status, and the open grids on its languages."""
    root = Path(args.root).resolve()
    versions = ['contrasts', 'within'] if args.comparison == 'all' else [args.comparison]
    first = out_dir(args, versions[0])
    t0 = time.time()
    models = common.proprietary_models(root)

    def header(comparison):
        of_all = ' (one of --comparison all)' if args.comparison == 'all' else ''
        return (f'unified results: root {root}, comparison {comparison}{of_all}, judge block '
                f'{args.judge_context_block}, model group proprietary ({", ".join(models) or "no model"})')

    log = Log(first / 'run.log')
    log(header(versions[0]))
    cache = grids.Cache(Path(args.cache), log)
    common.set_model_group('proprietary', models)
    log(f'  proprietary read: {", ".join(models) or "no hosted model has a response file"}')
    stores = grids.read(root, cache, score=not args.skip_scoring, log=log)
    unscored = unscored_texts(stores, cache)
    log('  texts with no cached score: ' + (', '.join(f'{k} {n:,}' for k, n in unscored['all'].items()) or 'none'))
    # The open group as the main run reads it: the LIWC and SADCAT reference and the open_matched grids.
    common.set_model_group('open')
    log('  open read: the reference baselines and the open grids')
    open_stores = grids.read(root, cache, score=False, log=log)
    open_built = grids.build_all(open_stores, cache)
    common.set_model_group('proprietary', models)
    built = build_group(stores, cache, open_stores.get('default'))
    # A condition with responses and no judgment file yet waits for judging: pending, not absent. A condition
    # whose store holds only the shared baselines (the user side before its answers exist) has no responses.
    for key, b in built.items():
        st = stores.get(b.cond.key)
        if b.status != 'absent' or b.inst.kind != 'judge' or st is None:
            continue
        built[key] = (dataclasses.replace(b, status='pending', note='no judgments yet')
                      if st.any_files('responses', None, b.inst.languages) else
                      dataclasses.replace(b, note='no responses'))
    # The design of a condition: the prompts of its set as the open models answered them.
    prompts = {ck: len(open_stores[ck].ids) if ck in open_stores else
               (len(stores[ck].ids) if ck in stores else None) for ck in CONDITIONS}
    read_s = time.time() - t0
    vargs = argparse.Namespace(**{**vars(args), 'no_report': True})
    results = None
    for i, comparison in enumerate(versions):
        if i:
            log = Log(out_dir(args, comparison) / 'run.log')
            log(header(comparison) + f'; responses and judgments as read in {first / "run.log"}')
        out = out_dir(args, comparison)
        results = run_version(vargs, comparison, root, stores, built, cache, log, read_s if i == 0 else 0.,
                              group_status=(root, prompts))
        matched = open_matched(out, comparison, built, open_built, args, log)
        run = json.loads((out / 'run.json').read_text())
        run.update({'model_group': 'proprietary', 'models': models, 'open_models': list(common.OPEN_MODELS),
                    'reference_scale': "LIWC and SADCAT in SDs of the open models' default-condition baselines, "
                                       'per language (plan D15)',
                    'prompts_design': prompts, 'open_matched': matched, 'unscored_texts': unscored})
        (out / 'run.json').write_text(json.dumps(run, indent=1))
        log(f'  open_matched: {", ".join(matched) or "no ready proprietary grid"}')
    return results


if __name__ == '__main__':
    sys.exit(0 if main() is not None else 1)
