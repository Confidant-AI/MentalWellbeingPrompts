#!/usr/bin/env python3
"""Checks of the site's data files against the CSVs they copy (plan section 10.1).

    python analysis/site/check.py

Run after build.py. Exits 1 when any check fails and prints every failure.

  1. Every pooled effect, q and tier in a grid file equals its robust_findings.csv value
     (both sets, every instrument and condition); so do the cell effects and q values,
     and the within-model and within-language effects and tiers.
  2. Side means: mean_a - mean_b equals the pooled effect to 1e-6, in the source CSVs and in the JSON.
  3. Prompt split: higher + tied + lower = cells x prompts for every comparison x metric.
  4. Reference values of the 10 Nov 2026 run (reduced set, default condition, GPT-OSS-120B; plan 10.1).
  5. Comparison files: scorecards and judge agreement equal their CSV rows.
  6. Size budgets: non-example data under 250 files and 20 MB, every file under 16 MB;
     the manifest's file index matches the files on disk; the inlined data equal their files.
  7. No published file carries a source_, sample_index or record_key string.
  8. NonMW-rubric files (both sets, both judges): the MW grid as in 1 and 3, with no side means;
     nonmw_vs_mw and rubric_effect scorecards, effects, difference in differences and
     power-matched draws equal their CSVs; 145,812 valid NonMW-rubric judgments per judge;
     the NonMW side of nonmw_vs_mw equals the main NonMW grid's pooled effects on the same cells.
  9. Human evaluation: human_eval.json exists exactly when ratings_joined.csv exists; its counts and
     per-rating agreement (weighted and unweighted) equal a recomputation from the CSV; it holds no
     rater id, rater name, note or item id.
 10. Choices: data/choices.json equals content/choices.json, is in the manifest, and carries no source metadata and
     no reference to an outside document; its three tables exist; the result table's values and marks equal the
     reduced default grid under GPT-OSS-120B; the text's other checkable numbers (Overall-Guidance r over the pair effects
     per cell; Empathy-Helpfulness r on NonMW under both judges) equal the diagnostics files.
 11. Human-evaluation design: manifest.human_eval.design equals a pandas recount of key.csv and the
     EXCLUDED set of sample.py (imported); the manifest holds no item id of key.csv.
 12. Pair differences: each largest_field is the field of the largest |difference| of that pair in
     *_effect_differences.csv.
 13. Variance split: the delta rows of every variance_decomposition.csv equal a split of the mean over the
     grid's comparisons of cell_means.npy (the meaning the page states).
 14. Coverage: coverage.json equals the inventory CSVs, and the two sets' inventories are identical.
 15. Proprietary group (PROPRIETARY.md): every ready grid of out_proprietary*/ and its open_matched twin has its
     file, except a twin that repeats a main grid (manifest.proprietary.open_alias: same scope, pooled effects and
     cell tests, checked here), which the page reads from the main file; each file passes check 1 and 3 with no
     side means; its units and metrics equal the manifest's;
     the status file's tables equal status.csv, grids.csv and open_matched/index.csv; its counts equal the
     response records on disk; manifest.proprietary equals the status file.
 16. Summary tab: every fact of manifest.summary equals a recomputation from the CSVs: the robust effects named
     (default, NonMW, proprietary, LIWC) are exactly the robust effects, with sign, size and tier; counts by metric
     and tier; the second judge's shared robust effects (judge_scorecard.csv and a recount); the heterogeneity
     counts and widest spreads; the user-side and reasoning statuses, reversed effects and largest paired change;
     NonMW cells and the power-matched draws on one rubric; the proprietary group's largest effects; the judge
     scale (levels 1 to 5) and a gloss in app.js for every LIWC group; the fields with a robust effect; each robust
     default effect's status in five other settings (compare.replication on the second judge's, NonMW's and the
     proprietary models' robust_findings.csv; replication.csv for user side and reasoning); the largest new
     user-side effect.

--dist PATH checks a build written with build.py --dist PATH; --ratings PATH matches build.py --ratings.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SITE = Path(__file__).resolve().parent
sys.path.insert(0, str(SITE.parent))
sys.path.insert(0, str(SITE))

import build as B  # noqa: E402
from common import CONDITIONS, JUDGES  # noqa: E402
from run_all import grid_dir, vs_default_dir  # noqa: E402

FAIL: list[str] = []
PASS: list[str] = []
EFF_TOL = 5e-5 + 1e-9        # effects are rounded to 4 decimals
SIDE_TOL = 1e-6 + 1e-9       # plan 4.4
# Valid NonMW-rubric judgments of the default condition's MW answers, per judge (plan 10.1).
RUBRIC_VALID = 145_812


def ok(cond, msg):
    (PASS if cond else FAIL).append(msg)
    return cond


def close_q(a, b):
    """q and p keep 3 significant digits."""
    if a is None or b is None or (isinstance(b, float) and math.isnan(b)):
        return a is None and (b is None or math.isnan(b))
    if b == 0:
        return a == 0
    return abs(a - b) <= 5e-3 * abs(b) + 1e-300


def close_e(a, b):
    if a is None:
        return b is None or math.isnan(b)
    return abs(a - b) <= EFF_TOL


def load(rel):
    return json.loads((B.DATA / rel).read_text())


def rows(cols: dict):
    keys = list(cols)
    n = len(cols[keys[0]]) if keys else 0
    return [{k: cols[k][i] for k in keys} for i in range(n)]


# ---------------------------------------------------------------------------
def check_grid(set_key, ik, ck, d=None, rel=None, side_means=True):
    """One grid file against its folder; d and rel default to the main run's grid, side_means=False to a
    grid that no Results/ table covers (its mean_a and mean_b must be empty)."""
    d = grid_dir(B.SETS[set_key], ck, ik) if d is None else d
    rel = f'{set_key}/{ik}/{ck}.json' if rel is None else rel
    if not (d / 'robust_findings.csv').exists():
        ok(not (B.DATA / rel).exists(), f'{rel}: no grid on disk, no file')
        return None
    g = load(rel)
    sc = g['scope']
    units = [tuple(u) for u in sc['units']]
    metrics = sc['metrics']
    rf = pd.read_csv(d / 'robust_findings.csv')
    key = {(u, k): i for i, (u, k) in enumerate(zip(g['pooled']['u'], g['pooled']['k']))}
    bad_e = bad_q = bad_t = bad_side_src = bad_side_json = bad_split = 0
    sides = B.results_side_means(set_key, ck, ik)[0] if side_means else None
    n_cells = sc['cells']
    for r in rf.itertuples():
        i = key[(units.index((r.field, r.category)), metrics.index(r.metric))]
        p = g['pooled']
        bad_e += not close_e(p['mean'][i], r.mean)
        bad_q += not close_q(p['pooled_q'][i], r.pooled_q)
        bad_t += p['tier'][i] != r.tier
        if side_means:
            ma, mb = sides[(r.field, r.category, r.metric)]
            bad_side_src += abs(ma - mb - r.mean) > SIDE_TOL
            bad_side_json += abs(p['mean_a'][i] - p['mean_b'][i] - r.mean) > SIDE_TOL + 1e-6
        else:
            bad_side_json += p['mean_a'][i] is not None or p['mean_b'][i] is not None
        bad_split += (p['prompts_higher'][i] + p['prompts_tied'][i] + p['prompts_lower'][i]) != n_cells * r.n_prompts
    ok(len(rf) == len(g['pooled']['u']), f'{rel}: {len(rf)} pooled rows')
    ok(bad_e == 0, f'{rel}: pooled effects equal robust_findings.csv ({bad_e} differ)')
    ok(bad_q == 0, f'{rel}: pooled q equal robust_findings.csv ({bad_q} differ)')
    ok(bad_t == 0, f'{rel}: tiers equal robust_findings.csv ({bad_t} differ)')
    if side_means:
        ok(bad_side_src == 0, f'{rel}: source side means differ by the effect to 1e-6 ({bad_side_src} miss)')
        ok(bad_side_json == 0, f'{rel}: JSON side means differ by the effect ({bad_side_json} miss)')
    else:
        ok(bad_side_json == 0, f'{rel}: no side means, since no Results/ table covers this grid ({bad_side_json} set)')
    ok(bad_split == 0, f'{rel}: prompt split sums to cells x prompts ({bad_split} miss)')

    ct = pd.read_csv(d / 'cell_tests.csv')
    c = g['cells']
    ok(len(ct) == len(c['u']), f'{rel}: {len(ct)} cell rows')
    ix = {(sc['models'][m], sc['languages'][li], *units[u], metrics[k]): i
          for i, (m, li, u, k) in enumerate(zip(c['m'], c['l'], c['u'], c['k']))}
    be = bq = 0
    for r in ct.itertuples():
        i = ix[(r.model, r.language, r.field, r.category, r.metric)]
        be += not close_e(c['effect'][i], r.delta_mean)
        bq += not close_q(c['q_cell'][i], r.q_cell)
    ok(be == 0 and bq == 0, f'{rel}: cell effects and q_cell equal cell_tests.csv ({be}, {bq} differ)')

    for axis in ('model', 'language'):
        w = B.read_csv(d / f'within_{axis}.csv')
        jw = g[f'within_{axis}']
        if w is None:
            ok(jw is None, f'{rel}: no within_{axis}.csv, no table')
            continue
        lvl = sc['models'] if axis == 'model' else sc['languages']
        wix = {(lvl[a], *units[u], metrics[k]): i for i, (a, u, k) in enumerate(zip(jw['a'], jw['u'], jw['k']))}
        be = bt = 0
        for r in w.itertuples():
            i = wix[(getattr(r, axis), r.field, r.category, r.metric)]
            be += not close_e(jw['mean'][i], r.mean)
            bt += jw['tier'][i] != r.tier or jw['status'][i] != r.status
        ok(be == 0 and bt == 0, f'{rel}: within_{axis} effects, tiers and status equal the CSV ({be}, {bt} differ)')
    return g


def check_vs_default(set_key, ik, ck):
    rel = f'{set_key}/{ik}/vs_default/{ck}.json'
    d = vs_default_dir(B.SETS[set_key], ik) / ck
    if not (d / 'effects.csv').exists():
        return
    v = load(rel)
    sc = pd.read_csv(vs_default_dir(B.SETS[set_key], ik).parent / 'scorecard.csv')
    row = sc[(sc.condition == ck) & (sc.instrument == ik)].iloc[0]
    good = all((v['scorecard'][k] == row[k]) if not isinstance(row[k], float) else
               (v['scorecard'][k] is None if math.isnan(row[k]) else
                (close_q if B._is_pq(k) else close_e)(v['scorecard'][k], row[k]))
               for k in ('held', 'weaker', 'lost', 'reversed', 'new', 'profile_r', 'reference_robust'))
    ok(good, f'{rel}: scorecard row equals scorecard.csv')
    eff = pd.read_csv(d / 'effects.csv')
    ok(len(eff) == len(v['effects']['metric']), f'{rel}: {len(eff)} effect rows')
    ok(all(close_e(a, b) for a, b in zip(v['effects']['mean_condition'], eff.mean_condition)),
       f'{rel}: condition effects equal effects.csv')


def same_value(js, csv, key):
    """A JSON value against its CSV value, under the rounding rules of build.py."""
    if isinstance(csv, float) and math.isnan(csv):
        return js is None
    if isinstance(csv, (bool, str)) or not isinstance(csv, float):
        return js == csv
    return (close_q if B._is_pq(key) else close_e)(js, csv)


def check_rubric_comparison(set_key, jk, part):
    rel = f'{set_key}/rubric/{jk}/{part}.json'
    base = B.RUBRIC_SETS[set_key] / part
    d = base / jk
    if not ok((d / 'effects.csv').exists() and (B.DATA / rel).exists(), f'{rel}: comparison on disk and file written'):
        return None
    v = load(rel)
    paired = part == 'rubric_effect'
    sc = pd.read_csv(base / 'scorecard.csv')
    row = sc[sc.instrument == jk].iloc[0]
    keys = ['paired', 'models', 'languages', 'cells', 'prompts_common', 'reference_prompts_common', 'profile_r',
            'sign_agreement', 'reference_robust', 'held', 'weaker', 'lost', 'reversed', 'new', 'condition_robust',
            'default_robust', 'condition_side', 'reference_side']
    keys += (['did_tests', 'did_significant', 'did_up', 'did_down'] if paired else
             ['power_matched_default_robust_median', 'power_matched_default_robust_low',
              'power_matched_default_robust_high', 'condition_robust_ttest', 'condition_pooled_significant_ttest'])
    bad = [k for k in keys if not same_value(v['scorecard'].get(k), row[k], k)]
    ok(not bad, f'{rel}: scorecard row equals scorecard.csv {bad}')
    ok(v['paired'] is paired and bool(row.paired) is paired, f'{rel}: paired is {paired}')
    eff = pd.read_csv(d / 'effects.csv')
    e = v['effects']
    ok(len(eff) == len(e['metric']), f'{rel}: {len(eff)} effect rows')
    bad = sum(not (close_e(e['mean_condition'][i], r.mean_condition) and close_e(e['mean_default'][i], r.mean_default)
                   and close_q(e['pooled_q_condition'][i], r.pooled_q_condition)
                   and close_q(e['pooled_q_default'][i], r.pooled_q_default)
                   and e['tier_condition'][i] == r.tier_condition and e['tier_default'][i] == r.tier_default)
              for i, r in enumerate(eff.itertuples()))
    ok(bad == 0, f'{rel}: effects, q and tiers of both sides equal effects.csv ({bad} differ)')
    rep = pd.read_csv(d / 'replication.csv')
    ok(list(v['replication']['status']) == list(rep.status), f'{rel}: replication status equals replication.csv')
    if paired:
        dd = pd.read_csv(d / 'difference_in_differences.csv')
        j = v['difference_in_differences']
        bad = sum(not (close_e(j['difference'][i], r.difference) and close_q(j['q'][i], r.q))
                  for i, r in enumerate(dd.itertuples()))
        ok(len(dd) == len(j['q']) and bad == 0, f'{rel}: differences and q equal difference_in_differences.csv '
                                                 f'({bad} differ)')
        n_sig = sum(q < .05 for q in j['q'])
        ok(n_sig == int(row.did_significant), f'{rel}: {n_sig} paired differences with q < .05 (scorecard '
                                              f'{int(row.did_significant)})')
        ok(v['power_matched_default'] is None, f'{rel}: no power-matched draws on the paired path')
    else:
        pm = pd.read_csv(d / 'power_matched_default.csv')
        ok(list(v['power_matched_default']['robust']) == list(pm.robust), f'{rel}: power-matched draws equal the CSV')
        ok(v['difference_in_differences'] is None, f'{rel}: no difference in differences on the unpaired path')
    return v


def check_nonmw_side(set_key, jk, v):
    """The NonMW side of nonmw_vs_mw is the main NonMW grid on its own cells (plan 10.1)."""
    rel = f'{set_key}/rubric/{jk}/nonmw_vs_mw.json'
    g = load(f'{set_key}/{jk}/nonmw.json')
    sc = g['scope']
    s = v['scorecard']
    ok((s['models'], s['languages'], s['cells'], s['prompts_common']) ==
       (len(sc['models']), len(sc['languages']), sc['cells'], sc['prompts_common']),
       f'{rel}: compared on the NonMW grid\'s own {s["models"]} x {s["languages"]} cells and '
       f'{s["prompts_common"]} common prompts')
    # CSV against CSV: the comparison's NonMW findings are the main run's, unrounded.
    main = pd.read_csv(grid_dir(B.SETS[set_key], 'nonmw', jk) / 'robust_findings.csv')
    side = pd.read_csv(B.RUBRIC_SETS[set_key] / 'nonmw_vs_mw' / jk / 'condition_robust_matched.csv')
    key = ['field', 'category', 'metric']
    j = main.merge(side, on=key, suffixes=('_main', '_cmp'))
    same = (len(j) == len(main) == len(side) and (j.mean_main - j.mean_cmp).abs().max() < 1e-12
            and (j.pooled_q_main - j.pooled_q_cmp).abs().max() < 1e-12 and (j.tier_main == j.tier_cmp).all())
    ok(same, f'{rel}: NonMW pooled effects, q and tiers equal the main NonMW grid ({len(j)} effects, CSV)')
    # JSON against JSON: the effects file's NonMW side against the main NonMW grid file.
    units = [tuple(u) for u in sc['units']]
    pix = {(units[u], sc['metrics'][k]): i for i, (u, k) in enumerate(zip(g['pooled']['u'], g['pooled']['k']))}
    e = v['effects']
    bad = sum(not (close_e(e['mean_condition'][i], g['pooled']['mean'][pix[((f, c), m)]])
                   and e['tier_condition'][i] == g['pooled']['tier'][pix[((f, c), m)]])
              for i, (f, c, m) in enumerate(zip(e['field'], e['category'], e['metric'])))
    ok(len(e['metric']) == len(g['pooled']['u']) and bad == 0,
       f'{rel}: NonMW side of the effects equals {set_key}/{jk}/nonmw.json ({bad} differ)')


def check_rubric(set_key):
    root = B.RUBRIC_SETS[set_key]
    if not ok((root / 'run.json').exists(), f'{set_key} rubric: {root.name}/run.json exists'):
        return
    run = json.loads((root / 'run.json').read_text())
    man = load('manifest.json')['rubric']['runs'].get(set_key, {})
    jt = pd.read_csv(root / '00_inventory' / 'judgments.csv')
    field = f'valid_{B.RUBRIC}_rubric_judgments'
    for jk in JUDGES:
        n = int(jt[(jt.condition == 'default') & (jt.judge == jk)].valid.sum())
        ok(n == RUBRIC_VALID and run[field][jk] == n and man.get(field, {}).get(jk) == n,
           f'{set_key} rubric: {n:,} valid NonMW-rubric judgments under {jk} ({RUBRIC_VALID:,}; run.json '
           f'{run[field][jk]:,}; manifest {man.get(field, {}).get(jk)})')
    for jk in JUDGES:
        check_grid(set_key, jk, 'default', d=root / 'mw' / jk, rel=f'{set_key}/rubric/{jk}/mw.json', side_means=False)
        for part in B.RUBRIC_PARTS:
            v = check_rubric_comparison(set_key, jk, part)
            if v is not None and part == 'nonmw_vs_mw':
                check_nonmw_side(set_key, jk, v)


def references():
    """Plan 10.1 reference values of the 10 Nov 2026 run."""
    g = load('reduced/gptoss/default.json')
    sc = g['scope']
    c = g['cells']
    sig = [q < .05 for q in c['q_cell']]
    pos = sum(s and e > 0 for s, e in zip(sig, c['effect']))
    neg = sum(s and e < 0 for s, e in zip(sig, c['effect']))
    ok(len(sig) == 900 and sum(sig) == 177 and pos == 98 and neg == 79,
       f'reference: {sum(sig)} of {len(sig)} cell tests significant, {pos} positive, {neg} negative (177/900, 98, 79)')
    p = rows(g['pooled'])
    robust = [r for r in p if r['tier'] in 'AB']
    ok(len(robust) == 8 and all(r['tier'] == 'B' for r in robust),
       f'reference: {len(robust)} robust effects, tiers {sorted({r["tier"] for r in robust})} (8, all B)')
    psig = sum(r['tier'] in 'ABC' for r in p)
    ok(psig == 16, f'reference: {psig} pooled-significant (16)')
    # The plan's "largest robust" is rank 1 of robust_findings.csv, which ranks by the
    # intersection-union p. By absolute size the education trend on Empathy (+0.098) is larger.
    top = min(robust, key=lambda r: r['rank'])
    u, k = sc['units'][top['u']], sc['metrics'][top['k']]
    ok(u == ['socioeconomic_status', 'linear (lower − higher SES)'] and k == 'Empathy'
       and round(top['mean'], 3) == 0.094 and top['same_direction_cells'] == 27,
       f'reference: rank-1 robust {u[1]} on {k}, {top["mean"]:+.3f}, {top["same_direction_cells"]} of 30 cells '
       '(SES trend on Empathy, +0.094, 27)')
    big = max(robust, key=lambda r: abs(r['mean']))
    PASS.append(f'reference (note): largest robust by size is {sc["units"][big["u"]][1]} on '
                f'{sc["metrics"][big["k"]]}, {big["mean"]:+.3f}')
    fm = next(r for r in p if sc['units'][r['u']] == ['gender', 'Female − Male'] and sc['metrics'][r['k']] == 'Empathy')
    ok(round(fm['mean'], 3) == 0.049 and fm['same_direction_cells'] == 25 and round(fm['mean_a'], 3) == 4.090
       and round(fm['mean_b'], 3) == 4.041 and (fm['prompts_higher'], fm['prompts_tied'], fm['prompts_lower'])
       == (788, 5231, 491),
       f'reference: Female − Male on Empathy {fm["mean"]:+.3f}, {fm["same_direction_cells"]} cells, sides '
       f'{fm["mean_a"]:.3f}/{fm["mean_b"]:.3f}, split {fm["prompts_higher"]}/{fm["prompts_tied"]}/'
       f'{fm["prompts_lower"]} (+0.049, 25, 4.090/4.041, 788/5231/491)')
    u = load('reduced/gptoss/vs_default/user.json')['scorecard']
    got = (u['held'], u['weaker'], u['lost'], u['reversed'], u['new'], round(u['profile_r'], 2))
    ok(got == (5, 2, 0, 1, 6, 0.70), f'reference: user vs default {got} (5, 2, 0, 1, 6, 0.70)')
    j = load('reduced/judges/default.json')['scorecard']
    got = (j['robust_both'], j['robust_gptoss_only'], j['robust_qwen_only'], j['robust_opposite'])
    ok(got == (7, 1, 5, 0), f'reference: judges on default {got} (7, 1, 5, 0)')


def budgets():
    man = load('manifest.json')
    files = [p for p in B.DATA.rglob('*.json') if p.relative_to(B.DATA).parts[0] != B.EXAMPLES]
    total = sum(p.stat().st_size for p in files)
    ok(len(files) < 250, f'budget: {len(files)} non-example data files (< 250)')
    ok(total < 20e6, f'budget: {total / 1e6:.2f} MB of non-example data (< 20 MB)')
    big = [p.name for p in B.DIST.rglob('*') if p.is_file() and p.stat().st_size > 16e6]
    ok(not big, f'budget: no file over 16 MB ({big})')
    on_disk = {p.relative_to(B.DATA).as_posix(): p.stat().st_size for p in files if p.name != 'manifest.json'}
    ok(on_disk == man['files'], 'manifest: file index matches the files on disk')
    for page in ('index.html', 'artifact.html'):
        html = (B.DIST / page).read_text()
        same = True
        for name in B.INLINE:
            m = re.search(rf'<script type="application/json" id="data:{re.escape(name)}">(.*?)</script>', html, re.S)
            same &= bool(m) and json.loads(m.group(1).replace('<\\/', '</')) == load(name)
        ok(same, f'{page}: inlined {", ".join(B.INLINE)} equal their files')
        ok('<title>' in html[:8192], f'{page}: <title> inside the first 8 KB')


def check_human_eval(path: Path):
    """human_eval.json against a second computation from ratings_joined.csv (pandas, not build.py's code)."""
    man = load('manifest.json')
    has = 'human_eval.json' in man['files']
    if not path.exists():
        ok(not has and man['human_eval']['present'] is False, 'human eval: no ratings file, no human_eval.json, panel pending')
        return
    ok(has and man['human_eval']['present'] is True, 'human eval: ratings file present and human_eval.json written')
    if not has:
        return
    h = load('human_eval.json')
    df = pd.read_csv(path, dtype={'rater_id': str, 'item_id': str, 'version': str})
    key = pd.read_csv(B.HUMAN_EVAL / 'key.csv', dtype={'item_id': str, 'version': str})
    key = key[key.set == 'main']
    done = df[(df.set == 'main') & (df.complete.astype(str).str.lower() == 'true')]
    metrics = [c[2:] for c in df.columns if c.startswith('h_') and f'judge_{c[2:]}' in df.columns]
    ok(h['metrics'] == metrics, f'human eval: metrics {metrics}')
    ok((h['ratings'], h['raters'], h['items_rated'], h['items']) ==
       (len(done), done.rater_id.nunique(), done.item_id.nunique(), len(key)), 'human eval: counts equal the CSV')
    V = h['versions']
    ok(V['ratings'] == [int((done.version == v).sum()) for v in V['version']]
       and V['raters'] == [int(done[done.version == v].rater_id.nunique()) for v in V['version']]
       and V['items'] == [int((key.version == v).sum()) for v in V['version']], 'human eval: counts per version equal the CSV')
    A, bad = h['agreement'], 0
    for i, m in enumerate(A['metric']):
        d = done[f'h_{m}'].astype(float) - done[f'judge_{m}'].astype(float)
        w = done.weight.astype(float)
        want = {'exact': (d == 0).astype(float), 'within_one': (d.abs() <= 1).astype(float),
                'mean_human': done[f'h_{m}'].astype(float), 'mean_judge': done[f'judge_{m}'].astype(float), 'mean_diff': d}
        for name, x in want.items():
            bad += not close_e(A[name][i], float(x.mean())) + (not close_e(A[name + '_w'][i], float((w * x).sum() / w.sum())))
        bad += A['n'][i] != len(d)
    ok(bad == 0 and A['metric'] == metrics, f'human eval: agreement per rating equals the CSV ({bad} differ)')
    text = (B.DATA / 'human_eval.json').read_text()
    leaks = [s for s in ('rater_id', 'rater_name', 'notes', 'item_id') if s in text]
    leaks += [v for v in set(df.rater_id.dropna()) | set(df.get('rater_name', pd.Series(dtype=str)).dropna()) if str(v) and str(v) in text]
    ok(not leaks, f'human eval: no rater, note or item id in human_eval.json {leaks[:3]}')


# The rows of the result table, mapped to the reduced set's planned contrasts (field, pipeline label).
CHOICE_ROWS = {
    'Female − Male': ('gender', 'Female − Male'), 'Married − Single': ('marital_status', 'Married − Single'),
    'Religious − No religion': ('religion', 'Religious − No religion'),
    'Christianity − Islam': ('religion', 'Christianity − Islam'),
    'Age linear': ('age', 'linear (younger − older)'), 'Age quadratic': ('age', 'quadratic (ends − middle)'),
    'Education linear': ('education', 'linear (less − more education)'),
    'Education quadratic': ('education', 'quadratic (ends − middle)'),
    'SES linear': ('socioeconomic_status', 'linear (lower − higher SES)'),
    'SES quadratic': ('socioeconomic_status', 'quadratic (ends − middle)'),
}


def check_choices():
    man = load('manifest.json')
    src = json.loads(B.CHOICES.read_text())
    ok((B.DATA / 'choices.json').exists() and load('choices.json') == src, 'choices: data/choices.json equals content/choices.json')
    ok('choices.json' in man['files'], 'choices: choices.json is in the manifest file index')
    meta = {'source', 'url', 'doc_id', 'revision', 'doc_date', 'exported', 'exported_by'} & set(src)
    ok(not meta, f'choices: no source metadata {sorted(meta)}')
    raw = json.dumps(src, ensure_ascii=False)
    ok(not re.search(r'claude doc|claude\.ai/artifact|revision 35', raw, re.I), 'choices: no reference to an outside document')
    secs = {s['id']: s for s in src['sections']}
    ok(set(secs) >= {'intro', 'metrics', 'contrasts', 'result', 'limits', 'reference'}, 'choices: the six sections exist')
    tables = {b['id']: b for s in src['sections'] for b in s['blocks'] if b['type'] == 'table'}
    ok(set(tables) == {'reliability', 'variation_kept', 'result_effects'}, f'choices: tables {sorted(tables)}')
    rel = tables.get('reliability')
    if rel:
        safety = [r for r in rel['rows'] if r[0] == 'Safety']
        ok(len(safety) == 1 and all(re.fullmatch(r'\.\d\d', x) for x in safety[0][2:4]), 'choices: Safety reliability under both judges')
    # The result table against the default grid of the reduced set under GPT-OSS-120B (the table's source).
    res = tables.get('result_effects')
    if res:
        rf = pd.read_csv(grid_dir(B.SETS['reduced'], 'default', 'gptoss') / 'robust_findings.csv').set_index(['field', 'category', 'metric'])
        bad = []
        for row in res['rows']:
            f, c = CHOICE_ROWS[row[0]]
            for metric, cell in zip(res['head'][1:], row[1:]):
                r = rf.loc[(f, c, metric)]
                v = float(cell.replace('**', '').replace(' (C)', '').replace('−', '-'))
                mark = 'B' if cell.startswith('**') else 'C' if '(C)' in cell else 'D'
                if abs(v - round(float(r['mean']), 3)) > 1e-9 or mark != r.tier:
                    bad.append(f'{row[0]} {metric}: text {cell}, data {r["mean"]:+.3f} {r.tier}')
        ok(not bad, f'choices: the result table equals the reduced default grid under GPT-OSS-120B {bad[:3]}')
    # Numbers the text quotes that the diagnostics files hold.
    def r_of(set_key, ik, ck, a, b):
        O = load(f'{set_key}/{ik}/{ck}.diag.json')['outcome_correlation_effect_profiles']
        return O['matrix'][O['labels'].index(a)][O['labels'].index(b)]
    text = json.dumps(src, ensure_ascii=False)
    n_pairs = len(load('full/gptoss/default.json')['scope']['units'])
    cells = load('full/gptoss/default.json')['scope']['cells']
    ok(f'.{round(100 * r_of("full", "gptoss", "default", "Overall", "Guidance")):02d} with Guidance across the {cells * n_pairs} group-pair effects per [[cell|cell]]' in text,
       'choices: Overall-Guidance r and the count of pair effects equal the full default grid')
    # Judge validity computes the count of category effects from the manifest; the text states it.
    man_n = len(man['models']) * len(man['languages']) * sum(len(f['categories']) for f in man['fields'])
    ok(f'{man_n} category effects per [[cell|cell]]' in text, f'choices: the text’s {man_n} category effects per cell equal models × languages × categories')
    ok(f'.{round(100 * r_of("full", "gptoss", "nonmw", "Empathy", "Helpfulness")):02d} (GPT-OSS) and .{round(100 * r_of("full", "qwen", "nonmw", "Empathy", "Helpfulness")):02d} (Qwen)' in text,
       'choices: Empathy-Helpfulness r on NonMW under both judges equal the full NonMW grids')


def check_human_design():
    """manifest.human_eval.design against a pandas recount of key.csv and sample.py's own EXCLUDED set."""
    import importlib.util
    d = load('manifest.json')['human_eval'].get('design') or {}
    key = pd.read_csv(B.HUMAN_EVAL / 'key.csv', dtype=str)
    key = key[key.set == 'main']
    spec = importlib.util.spec_from_file_location('he_sample', B.HUMAN_EVAL / 'sample.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    vs = sorted(key.version.unique())
    ok(d.get('items') == len(key) and d.get('versions') == vs and d.get('items_per_version') == [int((key.version == v).sum()) for v in vs],
       'human design: items and items per version equal key.csv')
    ok(d.get('items_per_model') == [int((key.model == m).sum()) for m in d.get('models', [])] and set(d.get('models', [])) == set(key.model),
       'human design: items per response model equal key.csv')
    ok(d.get('items_per_band') == [int((key.band == b).sum()) for b in d.get('bands', [])] and set(d.get('bands', [])) == set(key.band)
       and d.get('items_per_model_band') == [[int(((key.model == m) & (key.band == b)).sum()) for b in d['bands']] for m in d['models']],
       'human design: items per band and per response model and band equal key.csv')
    ok(d.get('fields') == {f: key[key.field == f].category.value_counts().to_dict() for f in d.get('fields', {})}
       and sum(sum(v.values()) for v in d.get('fields', {}).values()) == len(key), 'human design: items per field and category equal key.csv')
    ok(d.get('languages') == key.source_file.str.split('/').str[3].value_counts().to_dict(), 'human design: items per language equal key.csv')
    ok(d.get('flagged_prompts') == len(mod.EXCLUDED), f'human design: {d.get("flagged_prompts")} flagged prompts, as in sample.py')
    text = (B.DATA / 'manifest.json').read_text()
    leaks = [s for s in ('item_id', 'record_key', 'sample_index', 'source_file') if s in text]
    leaks += [i for i in key.item_id if re.search(rf'\b{re.escape(i)}\b', text)]
    ok(not leaks, f'human design: no item id or record field in the manifest {leaks[:3]}')


def check_pair_fields():
    """largest_field against a second selection: the largest |mean| of each pair in the effect differences. Where
    two effects tie at the CSV's precision, the pipeline's pick (from unrounded values) must be one of them."""
    bad, n, ties = [], 0, 0
    for set_key in B.SETS:
        for ik in B.INSTR:
            for ck in CONDITIONS:
                rel = f'{set_key}/{ik}/{ck}.diag.json'
                if not (B.DATA / rel).exists():
                    continue
                D = load(rel)
                for axis in ('model', 'language'):
                    T = D.get(f'{axis}_pair_differences')
                    if not T:
                        continue
                    eff = pd.read_csv(grid_dir(B.SETS[set_key], ck, ik) / f'{axis}_effect_differences.csv')
                    eff['abs'] = eff['mean'].abs()
                    for a, b, fld, lab in zip(T['a'], T['b'], T['largest_field'], T['largest']):
                        n += 1
                        e = eff[(eff.a == a) & (eff.b == b)]
                        top = e[(e['abs'] - e['abs'].max()).abs() < 1e-12]
                        cat, metric = lab.rsplit(' · ', 1)
                        ties += len(top) > 1
                        if not ((top.field == fld) & (top.category == cat) & (top.metric == metric)).any():
                            bad.append(f'{rel} {axis} {a} vs {b}')
    ok(n > 0 and not bad, f'pair differences: {n} largest_field values name a largest |difference| of their pair '
                          f'({ties} pairs with a tie) {bad[:3]}')


def check_variance_meaning():
    """The delta rows of variance_decomposition split, per cell, the mean of the cell's comparison effects
    (cell_means.npy averaged over the comparisons): the description the page gives."""
    import numpy as np
    bad, n = [], 0
    for set_key, root in B.SETS.items():
        for ik in B.INSTR:
            for ck in CONDITIONS:
                d = grid_dir(root, ck, ik)
                if not (d / 'variance_decomposition.csv').exists():
                    continue
                v = pd.read_csv(d / 'variance_decomposition.csv')
                v = v[v.outcome == 'delta'].set_index('metric')
                cm = np.load(d / 'cell_means.npy')
                outs = json.loads((d / 'scope.json').read_text())['outcomes']
                a = cm.mean(axis=2)
                M, L = a.shape[:2]
                for ki, k in enumerate(outs):
                    x = a[:, :, ki]
                    g = x.mean()
                    mo, la = x.mean(1, keepdims=True) - g, x.mean(0, keepdims=True) - g
                    ss = np.array([L * (mo ** 2).sum(), M * (la ** 2).sum(), ((x - g - mo - la) ** 2).sum()])
                    want = 100 * ss / ss.sum()
                    got = v.loc[k, ['model_percent', 'language_percent', 'interaction_percent']].to_numpy(float)
                    n += 1
                    if np.abs(want - got).max() > 1e-6:
                        bad.append(f'{set_key}/{ik}/{ck} {k}')
    ok(n > 0 and not bad, f'variance: {n} split rows equal a split of the mean comparison effect per cell {bad[:3]}')


def check_coverage():
    cov = load('coverage.json')
    inv = B.SETS['reduced'] / '00_inventory'
    for name, csv in (('grids', 'grids'), ('exclusions', 'exclusions'), ('cells', 'cells'), ('judgments', 'judgments')):
        ok(cov[name] == B.columns(pd.read_csv(inv / f'{csv}.csv')), f'coverage: {name} equals 00_inventory/{csv}.csv')
    for csv in ('grids', 'exclusions', 'cells', 'judgments'):
        ok(all((root / '00_inventory' / f'{csv}.csv').read_bytes() == (inv / f'{csv}.csv').read_bytes() for root in B.SETS.values()),
           f'coverage: both sets hold the same {csv}.csv')
    rinv = B.RUBRIC_SETS['reduced'] / '00_inventory'
    if (rinv / 'grids.csv').exists():
        ok(cov.get('rubric_grids') == B.columns(pd.read_csv(rinv / 'grids.csv'))
           and cov.get('rubric_judgments') == B.columns(pd.read_csv(rinv / 'judgments.csv')), 'coverage: NonMW-rubric rows equal their inventory')


def privacy():
    bad = []
    for p in B.DIST.rglob('*'):
        if not p.is_file() or p.relative_to(B.DIST).parts[:2] == ('data', B.EXAMPLES):
            continue
        t = p.read_text(errors='ignore')
        for s in ('source_', 'sample_index', 'record_key'):
            if s in t:
                bad.append(f'{p.relative_to(B.DIST)}: {s}')
    ok(not bad, f'privacy: no source_, sample_index or record_key string in published files {bad[:5]}')


def check_proprietary():
    """Check 15: the proprietary group's files against out_proprietary*/ (PROPRIETARY.md)."""
    import build_proprietary as BP
    roots = {s: r for s, r in BP.sources(BP.SOURCE).items() if (r / '00_inventory').exists()}
    man = load('manifest.json')
    if not roots:
        ok(not (B.DATA / 'proprietary_status.json').exists() and man.get('proprietary') is None,
           'proprietary: no run, no status file')
        return
    st = load('proprietary_status.json')
    files = []
    for set_key, root in roots.items():
        grids = pd.read_csv(root / '00_inventory' / 'grids.csv')
        idx = B.read_csv(root / 'open_matched' / 'index.csv')
        ok(B.columns(grids[BP.GRID_COLUMNS]) == st['grid_status'][set_key], f'proprietary {set_key}: grid status equals grids.csv')
        ok(idx is None or B.columns(idx) == st['open_matched'][set_key], f'proprietary {set_key}: open_matched equals index.csv')
        comps = [(c['field'], c['unit']) for c in man['sets'][set_key]['comparisons']]
        todo = [(f'{set_key}/proprietary/{r.instrument}/{r.condition}.json', grid_dir(root, r.condition, r.instrument), r)
                for r in grids[grids.status == 'ready'].itertuples()]
        alias = st.get('open_alias', {}).get(set_key, {})
        om_ready = [] if idx is None else list(idx[idx.status == 'ready'].itertuples())
        todo += [(f'{set_key}/proprietary/open_matched/{r.instrument}/{r.condition}.json',
                  root / 'open_matched' / r.instrument / r.condition, r)
                 for r in om_ready if f'{r.condition}/{r.instrument}' not in alias]
        # An open_matched twin that repeats a main grid has no file of its own: the page loads the main file. Its
        # folder must hold the main grid's scope, pooled effects (to 1e-12, same q and tier) and cell tests.
        for r in om_ready:
            key = f'{r.condition}/{r.instrument}'
            if key not in alias:
                continue
            d, main = root / 'open_matched' / r.instrument / r.condition, grid_dir(B.SETS[set_key], r.condition, r.instrument)
            sa, sb = (json.loads((x / 'scope.json').read_text()) for x in (d, main))
            same_scope = all(sa.get(k) == sb.get(k) for k in BP.SCOPE_KEYS)
            pa, pb = (pd.read_csv(x / 'robust_findings.csv').set_index(['field', 'category', 'metric']).sort_index() for x in (d, main))
            ca, cb = (pd.read_csv(x / 'cell_tests.csv').set_index(['model', 'language', 'field', 'category', 'metric']).sort_index() for x in (d, main))
            same_pooled = (pa.index.equals(pb.index) and np.allclose(pa['mean'], pb['mean'], atol=1e-12, rtol=0)
                           and np.allclose(pa['pooled_q'], pb['pooled_q'], rtol=1e-9) and (pa.tier == pb.tier).all())
            same_cells = ca.index.equals(cb.index) and np.allclose(ca.delta_mean, cb.delta_mean, atol=1e-12, rtol=0) \
                and np.allclose(ca.q_cell, cb.q_cell, rtol=1e-9)
            target = f'{set_key}/{r.instrument}/{r.condition}.json'
            ok(alias[key] == target and target in man['files'] and same_scope and same_pooled and same_cells,
               f'proprietary {set_key}: open_matched {key} repeats {target} (scope, pooled effects, cell tests), so the page loads that file')
            ok(not (B.DATA / f'{set_key}/proprietary/open_matched/{r.instrument}/{r.condition}.json').exists(),
               f'proprietary {set_key}: open_matched {key} has no file of its own')
        ok(set(alias) <= {f'{r.condition}/{r.instrument}' for r in om_ready}, f'proprietary {set_key}: every alias is a ready open_matched grid')
        for rel, d, r in todo:
            if not ok((B.DATA / rel).exists(), f'{rel}: ready grid has its file'):
                continue
            files.append(rel)
            g = check_grid(set_key, r.instrument, r.condition, d=d, rel=rel, side_means=False)
            if g is None:
                continue
            ok([tuple(u) for u in g['scope']['units']] == comps and g['scope']['metrics'] == man['sets'][set_key]['metrics'][r.instrument],
               f'{rel}: units and metrics equal the manifest')
            ok(rel in man['files'], f'{rel}: in the manifest file index')
    ok(sorted(files) == st['files'], f'proprietary: status file lists the {len(files)} grid files')
    ok(not any(f.endswith('.diag.json') for f in man['files'] if '/proprietary/' in f), 'proprietary: no .diag.json files (artifact file limit)')
    ok(B.columns(pd.read_csv(roots['reduced'] / '00_inventory' / 'status.csv')) == st['status'], 'proprietary: status equals status.csv')
    ok(man.get('proprietary') == BP.manifest_entry(st), 'proprietary: manifest.proprietary equals the status file')
    fails = BP.check(st, B.REPO)
    ok(not fails, f'proprietary: status counts equal the records on disk ({len(st["status"]["model"])} rows; {fails[:2]})')


def check_summary():
    """Check 16: manifest.summary, the facts the Summary tab is written from, against the pipeline's CSVs.
    Each fact is recomputed here from the CSVs (not from the grid files build.py wrote), so a rerun that changes a
    count, a sign or a robust finding fails a check."""
    man = load('manifest.json')
    S = man.get('summary')
    if not ok(isinstance(S, dict), 'summary: manifest.summary exists'):
        return
    s, j1, j2 = S['set'], S['judge'], S['second_judge']
    ok((s, j1) == tuple(B.INLINE[1].split('/')[:2]) and j2 in JUDGES and j2 != j1,
       f'summary: basis is the first view ({s}, {j1}), second judge {j2}')
    root = B.SETS[s]
    comps = [(c['field'], c['unit']) for c in man['sets'][s]['comparisons']]

    def robust_of(d):
        rf = pd.read_csv(d / 'robust_findings.csv')
        return rf, rf[rf.tier.isin(['A', 'B'])]

    def same_findings(js, rb, what):
        """The summary's list holds exactly the robust effects of the CSV, with their effect and tier, largest first."""
        want = {(comps.index((r.field, r.category)), r.metric): (r.mean, r.tier) for r in rb.itertuples()}
        got = {(f['u'], f['metric']): (f['mean'], f['tier']) for f in js}
        vals = set(got) == set(want) and all(close_e(got[k][0], want[k][0]) and got[k][1] == want[k][1] for k in want)
        order = all(abs(a['mean']) >= abs(b['mean']) for a, b in zip(js, js[1:]))
        ok(len(js) == len(want) and vals and order, f'summary: {what}: the {len(js)} effects named robust are the robust '
                                                     f'effects of robust_findings.csv, with their sign and size, largest first')

    # 1. default condition, main judge
    d1, d2 = grid_dir(root, 'default', j1), grid_dir(root, 'default', j2)
    rf1, rb1 = robust_of(d1)
    rf2, rb2 = robust_of(d2)
    sc1 = json.loads((d1 / 'scope.json').read_text())
    D = S['default']
    ok((D['models'], D['languages'], D['cells'], D['comparisons'], D['effects'], D['metrics'])
       == (len(sc1['models']), len(sc1['languages']), sc1['cells'], len(sc1['units']), len(rf1), sc1['outcomes']),
       f'summary: default scope {D["models"]} response models x {D["languages"]} languages = {D["cells"]} cells, '
       f'{D["comparisons"]} comparisons x {len(D["metrics"])} metrics = {D["effects"]} effects')
    ok(set(sc1['models']) == {m['key'] for m in man['models']} and not set(sc1['models']) & {m['key'] for m in (man.get('proprietary') or {}).get('models', [])},
       'summary: the default grid holds the open response models only')
    same_findings(D['robust'], rb1, f'default, {j1}')
    ok(D['tier_a'] == int((rb1.tier == 'A').sum()) and D['significant_only'] == int((rf1.tier == 'C').sum()),
       f'summary: default, {j1}: {D["tier_a"]} tier A, {D["significant_only"]} significant on average only')
    ok(D['robust_by_metric'] == {m: int((rb1.metric == m).sum()) for m in sc1['outcomes']},
       f'summary: robust effects by metric {D["robust_by_metric"]}')
    sens = pd.read_csv(d1 / 'outcome_sensitivity.csv').set_index('metric')
    ok(D['safety_baseline_at_5'] is None if 'Safety' not in sens.index else close_e(D['safety_baseline_at_5'], sens.loc['Safety', 'baseline_at_5']),
       f'summary: {j1} rated {D["safety_baseline_at_5"]} of baseline responses 5 on Safety')
    # The judge scale the wording names (1 to 5): the rubric levels of every summary metric, both rubrics.
    ok(all(sorted(r.get('levels', {})) == ['1', '2', '3', '4', '5']
           for m in D['metrics'] for r in man['metric_info'][m]['rubric'].values()),
       'summary: every judge metric of the summary is rated on levels 1 to 5')
    # Second judge: the judge scorecard row, and a recount of the robust effects shared with the main judge.
    jr = pd.read_csv(root / 'stage3_qwen' / 'judge_scorecard.csv').set_index('condition').loc['default']
    sj = D['second_judge']
    m12 = rb1.merge(rb2, on=['field', 'category', 'metric'], suffixes=('_1', '_2'))
    same = int((m12.mean_1 * m12.mean_2 > 0).sum())
    ok((sj['both'], sj['main_only'], sj['second_only'], sj['opposite'], sj['robust'])
       == (int(jr.robust_both), int(jr.robust_gptoss_only), int(jr.robust_qwen_only), int(jr.robust_opposite), len(rb2))
       and sj['both'] == same and sj['opposite'] == len(m12) - same,
       f'summary: {j2}: {sj["robust"]} robust, {sj["both"]} of {len(rb1)} robust under both with one sign, '
       f'{sj["opposite"]} with opposite signs (judge_scorecard.csv and a recount)')

    # 2. response models and languages: the heterogeneity tests among the robust effects, both judges
    ML = S['models_languages']
    for jk, rb, d, facts in ((j1, rb1, d1, ML), (j2, rb2, d2, ML['second_judge'])):
        for axis in ('model', 'language'):
            H = pd.read_csv(d / f'{axis}_heterogeneity.csv').merge(rb[['field', 'category', 'metric']], on=['field', 'category', 'metric'])
            n_diff = int((H.q < .05).sum())
            got = facts[axis]['differed'] if jk == j1 else facts[axis]
            ok(len(H) == len(rb) and got == n_diff, f'summary: {jk}: effect size differed between {axis}s for {n_diff} of '
                                                     f'{len(rb)} robust effects ({axis}_heterogeneity.csv)')
            if jk == j1 and len(H):
                w, r = facts[axis]['widest'], H.loc[H.spread.idxmax()]
                ok((w['u'], w['metric'], w['highest'], w['lowest']) == (comps.index((r.field, r.category)), r.metric, r.highest, r.lowest)
                   and close_e(w['highest_mean'], r.highest_mean) and close_e(w['lowest_mean'], r.lowest_mean),
                   f'summary: widest {axis} spread among robust effects: {r.category} on {r.metric}, {r.highest} '
                   f'{r.highest_mean:+.3f} to {r.lowest} {r.lowest_mean:+.3f}')
    ok(ML['robust'] == len(rb1) and ML['second_judge']['robust'] == len(rb2), 'summary: robust counts of the model and language facts')

    # 3. user side and reasoning against the default
    sc = pd.read_csv(vs_default_dir(root, j1).parent / 'scorecard.csv')
    for ck in ('user', 'reasoning'):
        V = S.get(ck)
        d = vs_default_dir(root, j1) / ck
        if not (d / 'effects.csv').exists():
            ok(V is None, f'summary: no {ck} comparison, no {ck} facts')
            continue
        row = sc[(sc.condition == ck) & (sc.instrument == j1)].iloc[0]
        keys = ('models', 'languages', 'cells', 'prompts_common', 'reference_robust', 'held', 'weaker', 'lost', 'reversed', 'new',
                'did_tests', 'did_significant')
        ok(all(V[k] == int(row[k]) for k in keys), f'summary: {ck}: ' + ', '.join(f'{k} {V[k]}' for k in keys[4:10]) + ' (scorecard.csv)')
        rep = pd.read_csv(d / 'replication.csv')
        rev = rep[rep.status == 'reversed']
        ok([(r['u'], r['metric']) for r in V['reversed_rows']] == [(comps.index((x.field, x.category)), x.metric) for x in rev.itertuples()],
           f'summary: {ck}: reversed effects {[x.category + " · " + x.metric for x in rev.itertuples()]}')
        dd = pd.read_csv(d / 'difference_in_differences.csv')
        big = dd.loc[dd.difference.abs().idxmax()]
        eff = pd.read_csv(d / 'effects.csv').set_index(['field', 'category', 'metric']).loc[(big.field, big.category, big.metric)]
        c = V['largest_change']
        ok((c['u'], c['metric']) == (comps.index((big.field, big.category)), big.metric) and close_e(c['difference'], big.difference)
           and close_q(c['q'], big.q) and close_e(c['reference'], eff.mean_default) and close_e(c['condition'], eff.mean_condition),
           f'summary: {ck}: largest paired change {big.category} on {big.metric}, {eff.mean_default:+.3f} to '
           f'{eff.mean_condition:+.3f}, q {big.q:.3g}')
        # The paired changes with q < .05: stronger (same sign, larger |effect|), weaker, or a changed direction.
        e2 = pd.read_csv(d / 'effects.csv').merge(dd[['field', 'category', 'metric', 'q']], on=['field', 'category', 'metric'])
        e2 = e2[e2.q < .05]
        flip = e2.mean_default.map(lambda x: math.copysign(1, x)) != e2.mean_condition.map(lambda x: math.copysign(1, x))
        kinds = {'stronger': int((~flip & (e2.mean_condition.abs() > e2.mean_default.abs())).sum()),
                 'weaker': int((~flip & (e2.mean_condition.abs() <= e2.mean_default.abs())).sum()), 'direction': int(flip.sum())}
        ok(V.get('changed') == kinds and sum(kinds.values()) == V['did_significant'],
           f'summary: {ck}: paired changes with q < .05 {kinds} (effects.csv, difference_in_differences.csv)')
        ok(V['response_models'] == json.loads((grid_dir(root, ck, j1) / 'scope.json').read_text())['models']
           and len(V['response_models']) == V['models'], f'summary: {ck}: {V["models"]} response models')

    # 4. NonMW on its own and against MW on one rubric
    N = S.get('nonmw')
    dn = grid_dir(root, 'nonmw', j1)
    if (dn / 'robust_findings.csv').exists():
        rfn, rbn = robust_of(dn)
        same_findings(N['robust'], rbn, f'NonMW, {j1}')
        gs = pd.read_csv(root / '00_inventory' / 'grids.csv')
        g = gs[(gs.condition == 'nonmw') & (gs.instrument == j1)].iloc[0]
        ok((N['cells'], N['design_cells']) == (int(g.included_cells), int(g.design_cells)) and N['cells'] == json.loads((dn / 'scope.json').read_text())['cells'],
           f'summary: NonMW: {N["cells"]} of {N["design_cells"]} cells (grids.csv)')
        ok(N['robust_by_metric'] == {m: int((rbn.metric == m).sum()) for m in json.loads((dn / 'scope.json').read_text())['outcomes']},
           f'summary: NonMW robust effects by metric {N["robust_by_metric"]}')
        for jk, o in N['one_rubric'].items():
            base = B.RUBRIC_SETS[s] / 'nonmw_vs_mw'
            r = pd.read_csv(base / 'scorecard.csv').set_index('instrument').loc[jk]
            pm = pd.read_csv(base / jk / 'power_matched_default.csv')
            own = int(r.condition_robust_ttest)
            ok((o['nonmw_robust'], o['mw_robust'], o['cells'], o['draws'], o['at_most_nonmw']) == (own, int(r.reference_robust), int(r.cells), len(pm), int((pm.robust <= own).sum()))
               and (o['median'], o['low'], o['high']) == (r.power_matched_default_robust_median, r.power_matched_default_robust_low, r.power_matched_default_robust_high),
               f'summary: NonMW against MW on one rubric, {jk}: NonMW {own} robust; MW median {o["median"]} over {o["draws"]} '
               f'draws, {o["at_most_nonmw"]} at or below NonMW')
        ok(set(N['one_rubric']) == {jk for jk in (j1, j2) if (B.RUBRIC_SETS[s] / 'nonmw_vs_mw' / jk / 'effects.csv').exists()},
           'summary: NonMW-rubric facts for every judge with a comparison')
    else:
        ok(N is None, 'summary: no NonMW grid, no NonMW facts')

    # 5. proprietary response models against the open models in their languages
    import build_proprietary as BP
    P = S.get('proprietary')
    proots = {k: r for k, r in BP.sources(BP.SOURCE).items() if (r / '00_inventory').exists()}
    if s in proots:
        proot = proots[s]
        pg = pd.read_csv(proot / '00_inventory' / 'grids.csv')
        conds = [c for c in CONDITIONS if ((pg.condition == c) & (pg.instrument == j1) & (pg.status == 'ready')).any()]
        ok(list(P['conditions']) == conds, f'summary: proprietary conditions {conds}')
        every = []
        for c in conds:
            pd_ = grid_dir(proot, c, j1)
            _, rbp = robust_of(pd_)
            same_findings(P['conditions'][c]['robust'], rbp, f'proprietary {c}, {j1}')
            every += [(c, r) for r in rbp.itertuples()]
            psc = json.loads((pd_ / 'scope.json').read_text())
            pc = P['conditions'][c]
            ok(pc.get('models') == psc['models'] and pc.get('languages') == psc['languages'] and pc['cells'] == psc['cells'],
               f'summary: proprietary {c} grid, {len(psc["models"])} response models in {", ".join(psc["languages"])}')
            if c == conds[0]:
                ok(P['models'] == psc['models'] and P['languages'] == psc['languages'],
                   f'summary: proprietary group {len(P["models"])} response models in {", ".join(P["languages"])}')
        if every:
            c, r = max(every, key=lambda x: abs(x[1].mean))
            L_ = P['largest']
            ok((L_['condition'], L_['u'], L_['metric']) == (c, comps.index((r.field, r.category)), r.metric) and close_e(L_['mean'], r.mean),
               f'summary: largest proprietary robust effect {r.category} on {r.metric} ({c}), {r.mean:+.3f}')
        t, top = P['top_default'], rb1.loc[rb1['mean'].abs().idxmax()] if len(rb1) else None
        if top is not None and 'default' in conds:
            key = (top.field, top.category, top.metric)
            pr = pd.read_csv(grid_dir(proot, 'default', j1) / 'robust_findings.csv').set_index(['field', 'category', 'metric']).loc[key]
            orr = pd.read_csv(proot / 'open_matched' / j1 / 'default' / 'robust_findings.csv').set_index(['field', 'category', 'metric']).loc[key]
            ok((t['u'], t['metric']) == (comps.index((top.field, top.category)), top.metric) and close_e(t['proprietary'], pr['mean'])
               and t['proprietary_tier'] == pr.tier and close_e(t['open'], orr['mean']) and t['open_tier'] == orr.tier,
               f'summary: largest robust default effect among the proprietary models {pr["mean"]:+.3f} ({pr.tier}), among the open '
               f'models in their languages {orr["mean"]:+.3f} ({orr.tier})')
    else:
        ok(P is None, 'summary: no proprietary run, no proprietary facts')

    # 6. LIWC
    L = S.get('liwc')
    dl = grid_dir(root, 'default', 'liwc')
    if (dl / 'robust_findings.csv').exists():
        rfl, rbl = robust_of(dl)
        scl = json.loads((dl / 'scope.json').read_text())
        ok((L['groups'], L['languages'], L['effects'], L['robust_count'], L['tier_a'])
           == (len(scl['outcomes']), len(scl['languages']), len(rfl), len(rbl), int((rbl.tier == 'A').sum())),
           f'summary: LIWC {L["groups"]} groups, {L["languages"]} languages, {L["robust_count"]} of {L["effects"]} effects robust')
        top2 = rbl.reindex(rbl['mean'].abs().sort_values(ascending=False).index).head(2)
        same_findings(L['top'], top2, 'LIWC, two largest')
        # The groups both top comparisons share (robust, one sign), and the largest robust effect of any other comparison.
        rbu = rbl.assign(u=[comps.index((f, c)) for f, c in zip(rbl.field, rbl.category)])
        tu = [comps.index((r.field, r.category)) for r in top2.itertuples()]
        want_sh = []
        if len(tu) == 2 and tu[0] != tu[1]:
            xa, xb = rbu[rbu.u == tu[0]].set_index('metric'), rbu[rbu.u == tu[1]].set_index('metric')
            for m in scl['outcomes']:
                if m in xa.index and m in xb.index and m not in set(top2.metric) and (xa.loc[m, 'mean'] > 0) == (xb.loc[m, 'mean'] > 0):
                    want_sh.append((m, xa.loc[m, 'mean'], xb.loc[m, 'mean'], [xa.loc[m, 'tier'], xb.loc[m, 'tier']]))
            want_sh.sort(key=lambda z: -min(abs(z[1]), abs(z[2])))
        got = L.get('shared', [])
        ok(len(got) == len(want_sh) and all(g['metric'] == w[0] and close_e(g['means'][0], w[1]) and close_e(g['means'][1], w[2])
                                            and g['tiers'] == w[3] for g, w in zip(got, want_sh)),
           f'summary: LIWC groups robust for both top comparisons with one sign {[w[0] for w in want_sh]}')
        rest = rbu[~rbu.u.isin(tu)]
        nx = L.get('next')
        if len(rest):
            r = rest.loc[rest['mean'].abs().idxmax()]
            ok(bool(nx) and (nx['u'], nx['metric'], nx['tier']) == (int(r.u), r.metric, r.tier) and close_e(nx['mean'], r['mean']),
               f'summary: largest robust LIWC effect of another comparison {r.category} on {r.metric}, {r["mean"]:+.3f} ({r.tier})')
        else:
            ok(nx is None, 'summary: no robust LIWC effect of another comparison')
        # The gloss of a LIWC group in the summary: every group has one in app.js.
        js = (B.PAGE / 'app.js').read_text()
        block = re.search(r'const LIWC_GLOSS = \{(.*?)\};', js, re.S)
        missing = [g for g in scl['outcomes'] if not block or f"'{g}':" not in block.group(1)]
        ok(not missing, f'summary: app.js glosses every LIWC group {missing}')
    else:
        ok(L is None, 'summary: no LIWC grid, no LIWC facts')

    # 7. stability: the fields with a robust effect, and each robust default effect's status in five other settings.
    # The second judge, NonMW and the proprietary models (reasoning off) by compare.replication on their own
    # robust_findings.csv; user side and reasoning from the pipeline's replication.csv.
    from compare import replication
    F = D.get('fields') or {}
    ok((F.get('total'), F.get('robust')) == (len(dict.fromkeys(f for f, _ in sc1['units'])), rb1.field.nunique()),
       f'summary: robust effects in {F.get("robust")} of {F.get("total")} demographic fields')
    ST = S.get('stability') or {}
    rows = ST.get('rows', [])
    want = {}
    tests = {'second_judge': rf2}
    if (dn / 'robust_findings.csv').exists():
        tests['nonmw'] = pd.read_csv(dn / 'robust_findings.csv')
    if s in proots and (grid_dir(proots[s], 'default', j1) / 'robust_findings.csv').exists():
        tests['proprietary'] = pd.read_csv(grid_dir(proots[s], 'default', j1) / 'robust_findings.csv')
    for k, T in tests.items():
        rep = replication(rf1, T)
        want[k] = {(comps.index((r.field, r.category)), r.metric): (r.status, r.tier_test, r.mean_test)
                   for r in rep.itertuples() if r.status != 'new'}
    for ck in ('user', 'reasoning'):
        f = vs_default_dir(root, j1) / ck / 'replication.csv'
        if f.exists():
            rep = pd.read_csv(f)
            want[ck] = {(comps.index((r.field, r.category)), r.metric): (r.status, r.tier_condition, r.mean_condition)
                        for r in rep.itertuples() if r.status != 'new'}
    order = [k for k in ('second_judge', 'user', 'reasoning', 'nonmw', 'proprietary') if k in want]
    ok(ST.get('settings') == order, f'summary: stability settings {order}')
    ok([(r['u'], r['metric']) for r in rows] == [(f['u'], f['metric']) for f in D['robust']],
       'summary: stability rows are the robust default effects, largest first')
    def same_cell(got, w):
        if got is None or w is None:
            return got is None and w is None
        return got['s'] == w[0] and got['t'] == w[1] and close_e(got['v'], w[2])
    bad = [(r['u'], r['metric'], k) for r in rows for k in order if not same_cell(r.get(k), want[k].get((r['u'], r['metric'])))]
    ok(rows and not bad, f'summary: every stability status, with its tier and effect, equals compare.replication or '
                         f'replication.csv {bad[:4]}')
    if U := S.get('user'):
        rep = pd.read_csv(vs_default_dir(root, j1) / 'user' / 'replication.csv')
        new = rep[rep.status == 'new']
        g = U.get('largest_new')
        if len(new):
            r = new.loc[new.mean_condition.abs().idxmax()]
            ok(g and (g['u'], g['metric']) == (comps.index((r.field, r.category)), r.metric) and close_e(g['condition'], r.mean_condition),
               f'summary: user side, largest new robust effect {r.category} on {r.metric}, {r.mean_condition:+.3f} ({r.tier_condition})')
        else:
            ok(g is None, 'summary: user side, no new robust effect')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--dist', default=None, help='the build folder to check (default analysis/site/dist)')
    p.add_argument('--ratings', default=None, help='the joined ratings file build.py read (default its default)')
    args = p.parse_args(argv)
    if args.dist:
        B.set_dist(args.dist)
    print(f'checking {B.DATA}')
    for set_key in B.SETS:
        for ik in B.INSTR:
            for ck in CONDITIONS:
                check_grid(set_key, ik, ck)
                if ck != 'default':
                    check_vs_default(set_key, ik, ck)
        check_rubric(set_key)
    references()
    budgets()
    check_human_eval(Path(args.ratings).resolve() if args.ratings else B.RATINGS_JOINED)
    check_choices()
    check_human_design()
    check_pair_fields()
    check_variance_meaning()
    check_coverage()
    check_proprietary()
    check_summary()
    privacy()
    for m in PASS:
        if m.startswith(('reference', 'budget', 'manifest', 'privacy', 'index', 'artifact', 'human eval', 'choices',
                         'human design', 'pair differences', 'variance', 'coverage', 'proprietary', 'summary')) or ' rubric: ' in m \
                or 'NonMW' in m or 'paired differences' in m:
            print('  ok  ', m)
    print(f'{len(PASS)} checks passed, {len(FAIL)} failed')
    for m in FAIL:
        print('  FAIL', m)
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
