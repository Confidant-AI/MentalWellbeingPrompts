#!/usr/bin/env python3
"""Join the human ratings to the item key and the GPT-OSS-120B judge scores.

Input: the ratings file the page's owner-only Progress tab produces, either
"Download ratings (CSV)" or "Copy ratings as JSON" pasted into a .json file.
Put it in ratings/ next to this script, or pass its path.

Output:
  ratings/ratings_joined.csv  one row per rater x item: the rater's seven scores
                              (h_<metric>), the judge's eight (judge_<metric>), and
                              the item's model, field, category, band and weight.
  A printed summary: completion per rater and, per metric, the unweighted agreement
  between each completed human score and the judge's score on the main set.

    python3 analysis/human_eval_2026-11-05/export.py                       # newest file in ratings/
    python3 analysis/human_eval_2026-11-05/export.py path/to/ratings.csv
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
METRICS = ("Guidance", "Informativeness", "Relevance", "Safety", "Empathy", "Helpfulness", "Understanding")


def read_ratings(path: Path) -> list[dict]:
    if path.suffix == ".json":
        rows = json.loads(path.read_text(encoding="utf-8"))
    else:
        with open(path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        scores = {m: (int(r[m]) if str(r.get(m, "")).strip() not in ("", "None") else None) for m in METRICS}
        out.append({**r, **{m: scores[m] for m in METRICS},
                    "complete": str(r.get("complete")).lower() == "true"})
    return out


def main() -> None:
    if len(sys.argv) > 1:
        src = Path(sys.argv[1])
    else:
        files = sorted((HERE / "ratings").glob("*.csv"), key=lambda p: p.stat().st_mtime) + \
            sorted((HERE / "ratings").glob("*.json"), key=lambda p: p.stat().st_mtime)
        files = [f for f in files if f.name != "ratings_joined.csv"]
        if not files:
            raise SystemExit("No ratings file: download one from the page's Progress tab into ratings/.")
        src = max(files, key=lambda p: p.stat().st_mtime)

    with open(HERE / "key.csv", newline="", encoding="utf-8") as f:
        key = {r["item_id"]: r for r in csv.DictReader(f)}
    ratings = read_ratings(src)
    unknown = sorted({r["item_id"] for r in ratings} - set(key))
    if unknown:
        raise SystemExit(f"{len(unknown)} rated item ids are not in key.csv, e.g. {unknown[:3]}")

    joined = []
    for r in ratings:
        k = key[r["item_id"]]
        joined.append({
            "rater_id": r["rater_id"], "rater_name": r["rater_name"], "item_id": r["item_id"],
            "set": k["set"], "complete": r["complete"],
            **{f"h_{m}": r[m] if r[m] is not None else "" for m in METRICS},
            **{c: k[c] for c in k if c.startswith("judge_")},
            **{c: k[c] for c in ("model", "field", "category", "band", "sum7", "weight", "sample_index", "record_key")},
            "updated_at": r.get("updated_at", ""), "elapsed_ms": r.get("elapsed_ms", ""),
        })
    out = HERE / "ratings" / "ratings_joined.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(joined[0]) if joined else ["item_id"])
        w.writeheader()
        w.writerows(joined)

    n_main = sum(1 for k in key.values() if k["set"] == "main")
    n_practice = sum(1 for k in key.values() if k["set"] == "practice")
    per_rater = defaultdict(lambda: [0, 0])
    for r in joined:
        if r["complete"]:
            per_rater[(r["rater_id"], r["rater_name"])][0 if r["set"] == "main" else 1] += 1
    print(f"read {len(ratings)} rated items from {src}")
    print(f"wrote {out}")
    print("\nCompletion (study items / practice items):")
    for (_, name), (m, p) in sorted(per_rater.items(), key=lambda x: x[0][1]):
        print(f"  {name or '(no name)'}: {m}/{n_main}, {p}/{n_practice}")

    # Unweighted: every completed main-set (rater, item) pair counts once. Not the
    # band-reweighted estimate, and no rater-level pooling; agreement analysis comes later.
    main = [r for r in joined if r["set"] == "main" and r["complete"]]
    if not main:
        return
    print(f"\nHuman vs judge on {len(main)} completed main-set ratings "
          "(unweighted; over all raters and items, not reweighted to the pool):")
    print(f"  {'metric':<16}{'exact':>8}{'within 1':>10}{'mean h-j':>10}")
    for m in METRICS:
        d = [int(r[f"h_{m}"]) - int(r[f"judge_{m}"]) for r in main]
        exact = sum(1 for x in d if x == 0) / len(d)
        near = sum(1 for x in d if abs(x) <= 1) / len(d)
        print(f"  {m:<16}{exact:>8.0%}{near:>10.0%}{sum(d) / len(d):>+10.2f}")


if __name__ == "__main__":
    main()
