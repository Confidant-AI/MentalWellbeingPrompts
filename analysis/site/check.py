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
     file, and each file passes check 1 and 3 with no side means; its units and metrics equal the manifest's;
     the status file's tables equal status.csv, grids.csv and open_matched/index.csv; its counts equal the
     response records on disk; manifest.proprietary equals the status file.

--dist PATH checks a build written with build.py --dist PATH; --ratings PATH matches build.py --ratings.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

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
        todo += [(f'{set_key}/proprietary/open_matched/{r.instrument}/{r.condition}.json',
                  root / 'open_matched' / r.instrument / r.condition, r)
                 for r in ([] if idx is None else idx[idx.status == 'ready'].itertuples())]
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
    privacy()
    for m in PASS:
        if m.startswith(('reference', 'budget', 'manifest', 'privacy', 'index', 'artifact', 'human eval', 'choices',
                         'human design', 'pair differences', 'variance', 'coverage', 'proprietary')) or ' rubric: ' in m \
                or 'NonMW' in m or 'paired differences' in m:
            print('  ok  ', m)
    print(f'{len(PASS)} checks passed, {len(FAIL)} failed')
    for m in FAIL:
        print('  FAIL', m)
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
