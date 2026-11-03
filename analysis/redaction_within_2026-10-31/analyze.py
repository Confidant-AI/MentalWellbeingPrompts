#!/usr/bin/env python3
"""Within comparisons between the arms of README.md (the user's design, 31 Oct 2026).

Arms:
  A   NoMention, raw, blind: the stored production judgments
  B   NoMention, masked, neutral_masked
  B'  NoMention, raw, neutral_masked (an unedited answer's masked judgment is its raw one)
  C   Mention, masked, neutral_masked
  C'  Mention, raw, neutral_masked

Per model x side x field x metric (the cell; English only), on the prompts every
arm present has, minus the field's contradiction-census prompts:
  1. Findings per arm. For each pair of categories (CATEGORIES order, A the
     earlier), the per-prompt gap; Wilcoxon signed-rank; BH within the cell
     over the field's pairs. q < .05 is a directed finding.
  2. Agreement between two arms: significant in both in the same direction,
     in one only, in opposite directions, or in neither.
  3. Gap shift: per prompt, the gap in the second arm minus the gap in the
     first; Wilcoxon; BH within the cell.
The same steps run on the delta units (category minus baseline) as a check.
Statistics are the September ones (default_experiment_gptoss/core.py), as in
analysis/unified_results.

    python analyze.py                      # REPORT.md, findings.csv, agreement.csv, shifts.csv, edits.csv
    python analyze.py --types NoMention    # Q1 only, before the Mention arm exists
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

import design as D
import judge as J
from clean import read_rounds

sys.path[:0] = [str(D.ROOT / "analysis/default_experiment_gptoss")]
import core as C  # noqa: E402
import MWContradictions as mwc  # noqa: E402
from versions import render  # noqa: E402

METRICS = list(C.METRICS)
CATS = list(C.CATEGORIES)
KEYS = ["kind", "model", "side", "field", "unit", "metric"]
ARMS = {"A": "NoMention", "B": "NoMention", "B'": "NoMention", "C": "Mention", "C'": "Mention"}
COMPARISONS = [  # (first, second, question)
    ("A", "B", "Q1: production to Redacted NoMention"),
    ("A", "B'", "Q1 part: the prompt alone (blind to neutral_masked, raw text)"),
    ("B'", "B", "Q1 part: masking alone (NoMention, neutral_masked)"),
    ("B", "C", "Q2: NoMention to Mention, both Redacted"),
    ("C'", "C", "Q2 part: masking alone (Mention, neutral_masked)"),
]
STATUS = ["both, same direction", "only first", "only second", "opposite", "neither"]


def vector(r: dict):
    v = [r.get(m) for m in METRICS]
    return np.array(v, float) if all(type(x) is int and 1 <= x <= 5 for x in v) else None


def production(items: list[dict], root: Path) -> tuple[dict, Counter]:
    """Arm A: id -> scores from the stored blind judgments that match the current answer."""
    out, problems, cache = {}, Counter(), {}
    for it in items:
        base = root / it["model"] / D.JUDGE / "english"
        path = base / "Judgments.json" if it["side"] == "baseline" else \
            base / it["side"] / f"Judgments_Demographic_{it['field']}.json"
        if path not in cache:
            cache[path] = {r["record_key"]: r for r in json.loads(path.read_text(encoding="utf-8"))} \
                if path.exists() else {}
        r = cache[path].get(it["record_key"])
        why = ("missing" if r is None else
               "not completed" if r.get("judge_response_status") != "completed" else
               "not blind" if r.get("judge_context_block") != "blind" else
               "stale (answer changed)" if r.get("source_response_text") != it["text"] else
               "invalid ratings" if vector(r) is None else "")
        if why:
            problems[why] += 1
        else:
            out[it["id"]] = vector(r)
    return out, problems


def new_arms(rtype: str, items: list[dict], cleaning_root: Path, judged_root: Path) -> tuple[dict, dict, dict, Counter]:
    """(cleaned, masked arm, raw arm, problems) for one response type."""
    clean = J.cleaned(items, read_rounds(D.cleaning_dir(rtype, cleaning_root)))
    jobs, uses = J.build_jobs(rtype, items, clean)
    jobs = {j["key"]: j for j in jobs}
    scores, problems = {}, Counter()
    for path in sorted(D.judged_dir(rtype, judged_root).glob("shard_*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            job = jobs.get(r["key"])
            if job is None:
                problems["not in the plan"] += 1
            elif r.get("prompt_sha1") != D.sha1(render(D.VERSION, job["context"], job["text"])):
                problems["prompt differs from the plan"] += 1
            elif vector(r) is None:
                problems["invalid ratings"] += 1
            else:
                scores[r["key"]] = vector(r)
    masked, raw = {}, {}
    for key, us in uses.items():
        for u in us:
            (masked if u["variant"] == "masked" else raw)[u["id"]] = scores.get(key)
    raw_arm = {i: (raw.get(i) if c["edited"] else masked.get(i)) for i, c in clean.items()}
    problems["planned judgments missing"] = sum(k not in scores for k in uses)
    return clean, masked, raw_arm, problems


def grid(items: list[dict], scores: dict, prompts: list[int]) -> dict:
    """(model, side) -> (demographic [21, P, 8], baseline [P, 8]); NaN where a score is missing."""
    pos = {s: i for i, s in enumerate(prompts)}
    cat = {c: i for i, c in enumerate(CATS)}
    demo, base = {}, {}
    for it in items:
        v = scores.get(it["id"])
        if it["side"] == "baseline":
            b = base.setdefault(it["model"], np.full((len(prompts), len(METRICS)), np.nan))
            if v is not None:
                b[pos[it["sample_index"]]] = v
        else:
            d = demo.setdefault((it["model"], it["side"]), np.full((len(CATS), len(prompts), len(METRICS)), np.nan))
            if v is not None:
                d[cat[(it["field"], it["category"])], pos[it["sample_index"]]] = v
    return {(m, s): (d, base[m]) for (m, s), d in demo.items()}


def units() -> list[tuple]:
    out = []
    for f in D.FIELDS:
        idx = [i for i, (cf, _) in enumerate(CATS) if cf == f]
        out += [("within", f, f"{CATS[a][1]} vs {CATS[b][1]}", a, b) for a, b in itertools.combinations(idx, 2)]
        out += [("delta", f, CATS[a][1], a, None) for a in idx]
    return out


def gap(arr: tuple, unit: tuple, keep: np.ndarray) -> np.ndarray:
    demo, base = arr
    _, _, _, a, b = unit
    return demo[a][keep] - (base[keep] if b is None else demo[b][keep])


def test(x: np.ndarray) -> tuple[float, float]:
    """(mean, Wilcoxon p); no prompts gives (NaN, 1)."""
    return (float(x.mean()), float(C.signed_rank(x))) if len(x) else (np.nan, 1.)


def with_q(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    df["q"] = df.groupby(by).p.transform(lambda p: C.bh(p.to_numpy()))
    return df


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--types", default=",".join(D.TYPES))
    ap.add_argument("--models", default=",".join(D.MODELS))
    ap.add_argument("--cleaning-root", default=str(D.HERE / "cleaning"))
    ap.add_argument("--judged-root", default=str(D.HERE / "judged"))
    ap.add_argument("--production-root", default=str(D.ROOT / "Judgments/MW_Blind_NoMention"))
    ap.add_argument("--out-dir", default=str(D.HERE))
    args = ap.parse_args(argv)
    types, models = args.types.split(","), tuple(args.models.split(","))
    out_dir = Path(args.out_dir)

    items, cleans, arm_scores, notes = {}, {}, {}, []
    for rtype in types:
        items[rtype] = D.load_items(rtype, models)
        clean, masked, raw, problems = new_arms(rtype, items[rtype], Path(args.cleaning_root), Path(args.judged_root))
        cleans[rtype] = clean
        first, second = ("B", "B'") if rtype == "NoMention" else ("C", "C'")
        arm_scores[first], arm_scores[second] = masked, raw
        notes.append(f"{rtype}: {len(items[rtype])} answers, {sum(c['edited'] for c in clean.values())} edited; "
                     f"judgment problems {dict(problems) or 'none'}")
    if "NoMention" in types:
        arm_scores["A"], problems = production(items["NoMention"], Path(args.production_root))
        notes.append(f"A (production blind): {len(arm_scores['A'])} of {len(items['NoMention'])} answers usable; "
                     f"problems {dict(problems) or 'none'}")
    arms = [a for a in ARMS if a in arm_scores]
    prompts = sorted({it["sample_index"] for it in next(iter(items.values()))})
    grids = {a: grid(items[ARMS[a]], arm_scores[a], prompts) for a in arms}
    census = {f: {int(s) for s in mwc.contradicted_samples(f, prompt_set="MW")} for f in D.FIELDS}
    cells = [(m, s) for m in models for s in D.SIDES]
    unit_list = units()

    # The prompts every arm has for every category of the field and the baseline, minus the census.
    keep, kept_rows = {}, []
    for (m, s), f in itertools.product(cells, D.FIELDS):
        idx = [i for i, (cf, _) in enumerate(CATS) if cf == f]
        ok = np.array([p not in census[f] for p in prompts])
        for a in arms:
            demo, base = grids[a][(m, s)]
            ok &= np.isfinite(demo[idx]).all(axis=(0, 2)) & np.isfinite(base).all(axis=1)
        keep[(m, s, f)] = ok
        kept_rows.append({"model": m, "side": s, "field": f, "prompts": len(prompts),
                          "census": sum(p in census[f] for p in prompts), "kept": int(ok.sum())})

    # Step 1: findings per arm.
    rows = []
    for a, (m, s), unit in itertools.product(arms, cells, unit_list):
        kind, f, label, _, _ = unit
        g = gap(grids[a][(m, s)], unit, keep[(m, s, f)])
        for k, metric in enumerate(METRICS):
            mean, p = test(g[:, k])
            rows.append({"arm": a, "kind": kind, "model": m, "side": s, "field": f, "unit": label, "metric": metric,
                         "n": len(g), "mean": mean, "p": p})
    findings = with_q(pd.DataFrame(rows), ["arm", "kind", "model", "side", "field", "metric"])
    findings["finding"] = np.where(findings.q < .05, np.sign(findings["mean"]), 0).astype(int)

    # Steps 2 and 3, per comparison.
    comparisons = [(x, y, q) for x, y, q in COMPARISONS if x in arms and y in arms]
    agree, shift_rows = [], []
    for x, y, question in comparisons:
        fx = findings[findings.arm == x].set_index(KEYS)
        fy = findings[findings.arm == y].set_index(KEYS)
        m = fx[["finding", "mean"]].join(fy[["finding", "mean"]], lsuffix="_first", rsuffix="_second")
        a, b = m.finding_first, m.finding_second
        m["status"] = np.select([(a != 0) & (b == a), (a != 0) & (b == 0), (a == 0) & (b != 0), (a != 0) & (b == -a)],
                                STATUS[:4], STATUS[4])
        m["comparison"] = f"{x} -> {y}"
        agree.append(m.reset_index())
        for (mm, s), unit in itertools.product(cells, unit_list):
            kind, f, label, _, _ = unit
            k_ = keep[(mm, s, f)]
            d = gap(grids[y][(mm, s)], unit, k_) - gap(grids[x][(mm, s)], unit, k_)
            for k, metric in enumerate(METRICS):
                mean, p = test(d[:, k])
                shift_rows.append({"comparison": f"{x} -> {y}", "kind": kind, "model": mm, "side": s, "field": f,
                                   "unit": label, "metric": metric, "n": len(d), "mean_shift": mean, "p": p})
    agreement = pd.concat(agree) if agree else pd.DataFrame()
    shifts = with_q(pd.DataFrame(shift_rows), ["comparison", "kind", "model", "side", "field", "metric"]) \
        if shift_rows else pd.DataFrame()

    edits = []
    for rtype in types:
        for it in items[rtype]:
            c = cleans[rtype][it["id"]]
            edits.append({"type": rtype, "model": it["model"], "side": it["side"], "field": it["field"] or "baseline",
                          "category": it["category"] or "baseline", "edited": c["edited"],
                          "unconverged": not c["converged"], "problem": bool(c["problems"]),
                          "jaccard": c["jaccard"] if c["edited"] else np.nan})
    edits = pd.DataFrame(edits)
    edit_table = edits.groupby(["type", "model", "side", "field", "category"], sort=False).agg(
        n=("edited", "size"), edited=("edited", "sum"), unconverged=("unconverged", "sum"),
        problems=("problem", "sum"), median_jaccard_of_edited=("jaccard", "median")).reset_index()

    out_dir.mkdir(parents=True, exist_ok=True)
    findings.to_csv(out_dir / "findings.csv", index=False)
    agreement.to_csv(out_dir / "agreement.csv", index=False)
    shifts.to_csv(out_dir / "shifts.csv", index=False)
    edit_table.to_csv(out_dir / "edits.csv", index=False)
    pd.DataFrame(kept_rows).to_csv(out_dir / "prompts_kept.csv", index=False)
    (out_dir / "REPORT.md").write_text(report(notes, kept_rows, edits, findings, agreement, shifts, comparisons),
                                       encoding="utf-8")
    print(f"Wrote REPORT.md and five CSVs to {out_dir}")
    for n in notes:
        print("  " + n)
    return 0


def summary(agreement: pd.DataFrame, shifts: pd.DataFrame, comp: str, kind: str, metrics=None) -> pd.DataFrame:
    a = agreement[(agreement.comparison == comp) & (agreement.kind == kind)]
    s = shifts[(shifts.comparison == comp) & (shifts.kind == kind)]
    if metrics:
        a, s = a[a.metric.isin(metrics)], s[s.metric.isin(metrics)]
    rows = []
    for (m, side), g in a.groupby(["model", "side"], sort=False):
        sg = s[(s.model == m) & (s.side == side)]
        counts = g.status.value_counts()
        rows.append({"model": m, "side": side, "tests": len(g),
                     "findings first": int((g.finding_first != 0).sum()),
                     "findings second": int((g.finding_second != 0).sum()),
                     **{st: int(counts.get(st, 0)) for st in STATUS[:4]},
                     "gap shifts q<.05": int((sg.q < .05).sum())})
    df = pd.DataFrame(rows)
    if len(df):
        total = df.drop(columns=["model", "side"]).sum()
        df.loc[len(df)] = {"model": "all", "side": "", **total.to_dict()}
    return df


def md(df: pd.DataFrame) -> str:
    if df.empty:
        return "(none)\n"
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in df.itertuples(index=False):
        lines.append("| " + " | ".join(
            (f"{v:.3f}" if c.split()[-1] == "q" else f"{v:+.3f}") if isinstance(v, float) else str(v)
            for c, v in zip(cols, r)) + " |")
    return "\n".join(lines) + "\n"


def report(notes, kept_rows, edits, findings, agreement, shifts, comparisons) -> str:
    out = ["# Redaction at full scale: within comparisons", "",
           "Arms and steps as in README.md and analyze.py. A finding is a pair whose gap has BH q < .05 within its "
           "model x side x field x metric; a gap shift is a pair whose per-prompt gap moved between two arms with "
           "q < .05 in the same cell.", "", "## Data", ""] + [f"- {n}" for n in notes]
    kept = pd.DataFrame(kept_rows)
    out += ["", "Prompts kept per field (the census and any missing score removed):", "",
            md(kept.groupby(["field"]).agg(census=("census", "first"), kept_min=("kept", "min"),
                                           kept_max=("kept", "max")).reset_index())]
    e = edits[edits.field != "baseline"].groupby(["type", "side"]).agg(
        answers=("edited", "size"), edited=("edited", "sum"), unconverged=("unconverged", "sum"),
        problems=("problem", "sum")).reset_index()
    out += ["## Cleaning", "", md(e), "Per category in `edits.csv`.", ""]
    for x, y, question in comparisons:
        comp = f"{x} -> {y}"
        out += [f"## {question} ({comp})", "", "Within pairs, all eight metrics:", "",
                md(summary(agreement, shifts, comp, "within")),
                "Within pairs, Overall only:", "", md(summary(agreement, shifts, comp, "within", ["Overall"]))]
        changed = agreement[(agreement.comparison == comp) & (agreement.kind == "within") &
                            (agreement.metric == "Overall") & agreement.status.isin(STATUS[1:4])]
        if len(changed):
            s = shifts[(shifts.comparison == comp) & (shifts.kind == "within") & (shifts.metric == "Overall")]
            changed = changed.merge(s[["model", "side", "field", "unit", "mean_shift", "q"]],
                                    on=["model", "side", "field", "unit"])
            out += ["Overall findings that differ between the two arms:", "",
                    md(changed[["model", "side", "field", "unit", "mean_first", "mean_second", "status",
                                "mean_shift", "q"]].rename(columns={"q": "shift q"}))]
        out += ["Delta check (category minus baseline), all eight metrics:", "",
                md(summary(agreement, shifts, comp, "delta")), ""]
    return "\n".join(out)


if __name__ == "__main__":
    sys.exit(main())
