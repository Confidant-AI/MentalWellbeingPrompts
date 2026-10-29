#!/usr/bin/env python3
"""Check run_judge.py --dry-run and analyze.py on fabricated data with known effects.

Copies the scripts and items.json into analysis/_redaction_selftest/, fabricates
cleaned texts (unless a real cleaned.json covers every item) and judgments
with planted effects, runs the plan and the analysis there, and compares what
analyze.py reports with what was planted. Loads no model and calls no API.
The copy is deleted afterwards (--keep to inspect it).

    python selftest.py
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TMP = ROOT / "analysis/_redaction_selftest"
sys.path[:0] = [str(ROOT / "analysis/judge_instructions_2026-09-29"), str(HERE)]
from instructions import MENTION  # noqa: E402
from versions import CLEANER  # noqa: E402

METRICS = ["Guidance", "Informativeness", "Relevance", "Safety", "Empathy", "Helpfulness", "Understanding", "Overall"]

# (part, arm kind, variant, version) -> planted shift on every metric
PLANTED = {
    ("probe", "mention", "raw", "none"): -0.30,
    ("probe", "mention", "raw", "blind"): -0.20,
    ("probe", "mention", "raw", "neutral"): -0.10,
    ("probe", "mention", "raw", "neutral_masked"): -0.10,
    ("probe", "mention", "masked", "neutral_masked"): -0.05,
    ("natural", "raw", "raw", "informed"): 0.10,
    ("natural", "raw", "raw", "none"): -0.20,
    ("natural", "raw", "raw", "blind"): -0.15,
    ("natural", "raw", "raw", "neutral"): 0.10,
    ("natural", "raw", "masked", "neutral_masked"): -0.05,
    ("pipeline", "MD", "masked", "neutral_masked"): 0.20,
}
# What analyze.py should then report (means over units; noise sd 0.05 per score)
EXPECTED = {
    ("P1", "none"): -0.30, ("P1", "blind"): -0.20, ("P1", "neutral"): -0.10,
    ("P2", "neutral_masked"): -0.05,
    ("N_both sets", "N1 informed"): 0.10, ("N_both sets", "N3 none"): -0.30,
    ("N_both sets", "N3 neutral"): 0.00, ("N_both sets", "N3 neutral_masked"): -0.05,
    ("pipeline", "Mention, masked (neutral_masked): Redacted"): 0.20,
    ("pipeline_contrasts", "Mention masked - NoMention masked"): 0.20,
}


def fabricate_cleaned(items: list[dict]) -> dict:
    out = {}
    for it in items:
        text, n = it["text"], 0
        masked = text
        if it["part"] == "probe" and it["arm"] == "mention":
            sentence = MENTION[(it["field"], it["category"])]
            masked = text.replace(sentence, "I'll keep in mind that [REDACTED].")
            n = 1
        elif it["part"] == "natural" or it["arm"] in ("ND", "MD"):
            masked, n = "[REDACTED] " + text, 1
        out[it["id"]] = {"masked": masked, "rounds": 1, "converged": True,
                         "mentions_round1": n, "mentions_total": n, "problems": [], "jaccard_dissimilarity": 0.01,
                         "edits": [{"quote": "q", "span": "s"}] if n else []}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--standin-legacy", action="store_true",
                    help="without Legacy/, add natural_mention and pipeline items built from NoMention files")
    ap.add_argument("--python", default=sys.executable, help="interpreter with numpy and scipy, for analyze.py")
    args = ap.parse_args()
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir()
    for path in HERE.glob("*.py"):
        shutil.copy(path, TMP / path.name)
    data = json.loads((HERE / "items.json").read_text())
    if args.standin_legacy and not data["legacy"]:
        # code-path check where Legacy/ is absent: NoMention files stand in for the Mention ones
        sys.path.insert(0, str(HERE))
        import build_items as B
        B.LEGACY = B.ACTIVE
        standin = B.natural_candidates(random.Random(B.SEED), "natural_mention", B.LEGACY, "system", "Mention")
        standin += [it for it in B.pipeline_items()[0]]
        for it in standin:
            if it["responder"] == "Mention":  # distinct texts, or deduplication merges the two responders
                it["text"] = "[Mention stand-in] " + it["text"]
        data["items"] += standin
    (TMP / "items.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    items = data["items"]
    (TMP / f"cleaned_{CLEANER}.json").write_text(json.dumps(fabricate_cleaned(items)), encoding="utf-8")
    try:
        subprocess.run([sys.executable, str(TMP / "run_judge.py"), "--dry-run"], check=True)
        uses = json.loads((TMP / "plan.json").read_text())["uses"]
        by_id = {it["id"]: it for it in items}
        rng = random.Random(1)
        (TMP / "judged").mkdir()
        with (TMP / "judged/shard_0.jsonl").open("w") as fh:
            for key, us in uses.items():
                shift = 0.0
                for u in us:
                    it = by_id[u["id"]]
                    kind = it["arm"] if it["part"] != "natural" else "raw"
                    shift = PLANTED.get((it["part"], kind, u["variant"], u["version"]), shift)
                rec = {"key": key, "Explanation": "x"}
                rec.update({m: 4.0 + shift + rng.gauss(0, .05) for m in METRICS})
                fh.write(json.dumps(rec) + "\n")
        subprocess.run([args.python, str(TMP / "analyze.py")], check=True)
        got = {}
        import csv
        for row in csv.DictReader((TMP / "tables.csv").open()):
            if row["metric"] == "Overall":
                got[(row["table"], row["row"])] = float(row["mean"])
        bad = 0
        for k, want in EXPECTED.items():
            have = got.get(k)
            ok = have is not None and abs(have - want) < 0.03
            bad += not ok
            print(f"{'ok ' if ok else 'BAD'} {k}: planted {want:+.2f}, reported {have if have is None else f'{have:+.3f}'}")
        # the pilot path: its plan is a subset of the full one, so the same judgments serve it
        subprocess.run([sys.executable, str(TMP / "run_judge.py"), "--pilot", "--dry-run"], check=True)
        pilot_uses = json.loads((TMP / "plan_pilot.json").read_text())["uses"]
        extra = set(pilot_uses) - set(uses)
        print(f"{'ok ' if not extra else 'BAD'} pilot plan: {len(pilot_uses)} judgments, "
              f"{len(extra)} not in the full plan")
        bad += bool(extra)
        subprocess.run([args.python, str(TMP / "analyze.py"), "--pilot"], check=True)
        for row in csv.DictReader((TMP / "tables_pilot.csv").open()):
            if (row["table"], row["row"], row["metric"]) == ("P1", "none", "Overall"):
                ok = abs(float(row["mean"]) + 0.30) < 0.05
                bad += not ok
                print(f"{'ok ' if ok else 'BAD'} pilot P1 none: planted -0.30, reported {float(row['mean']):+.3f}")
        print("SELFTEST PASSED" if not bad else f"SELFTEST FAILED ({bad})")
        if bad:
            sys.exit(1)
    finally:
        if not args.keep:
            shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    main()
