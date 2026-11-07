#!/usr/bin/env python3
"""Join the human ratings to the item key and the GPT-OSS-120B judge scores.

Input: the ratings files the owner-only Progress tab of each version's page produces,
either "Download ratings (CSV)" or "Copy ratings as JSON" pasted into a .json file.
Put them in ratings/ next to this script, or pass their paths. Every file is read, so
version A and version B downloads go in together. A rating that appears in more than
one file (a later download of the same version) counts once, from the copy with the
latest updated_at.

Output:
  ratings/ratings_joined.csv  one row per version x rater x item: the rater's seven
                              scores (h_<metric>), the judge's eight (judge_<metric>),
                              and the item's model, field, category, band and weight.
  A printed summary: completion per version and rater and, per metric, the unweighted
  agreement between each completed human score and the judge's score on the main set.

    python3 analysis/human_eval/export.py                       # every file in ratings/
    python3 analysis/human_eval/export.py path/a.csv path/b.csv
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
        out.append({**r, **scores, "complete": str(r.get("complete")).lower() == "true", "source": path.name})
    return out


def main() -> None:
    if len(sys.argv) > 1:
        srcs = [Path(a) for a in sys.argv[1:]]
    else:
        srcs = sorted(p for p in (HERE / "ratings").glob("*") if p.suffix in (".csv", ".json")
                      and p.name != "ratings_joined.csv") if (HERE / "ratings").is_dir() else []
        if not srcs:
            raise SystemExit("No ratings file: download one from each version's Progress tab into ratings/.")

    with open(HERE / "key.csv", newline="", encoding="utf-8") as f:
        key = {r["item_id"]: r for r in csv.DictReader(f)}
    ratings = [r for s in srcs for r in read_ratings(s)]
    unknown = sorted({r["item_id"] for r in ratings} - set(key))
    if unknown:
        raise SystemExit(f"{len(unknown)} rated item ids are not in key.csv, e.g. {unknown[:3]}")

    # The version a rating was given in: the file's column; for files written before the
    # page had one, the key's version of a main item ("both" for a practice item).
    latest: dict[tuple, dict] = {}
    for r in ratings:
        k = key[r["item_id"]]
        r["version"] = r.get("version") or k["version"]
        if k["set"] == "main" and r["version"] != k["version"]:
            raise SystemExit(f"{r['source']}: item {r['item_id']} rated in version {r['version']}, "
                             f"but key.csv puts it in {k['version']}")
        uid = (r["version"], r["rater_id"], r["item_id"])
        if uid not in latest or r.get("updated_at", "") > latest[uid].get("updated_at", ""):
            latest[uid] = r

    joined = []
    for r in sorted(latest.values(), key=lambda r: (r["version"], r["rater_name"], r["item_id"])):
        k = key[r["item_id"]]
        joined.append({
            "version": r["version"], "rater_id": r["rater_id"], "rater_name": r["rater_name"],
            "item_id": r["item_id"], "set": k["set"], "complete": r["complete"],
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

    n_main = defaultdict(int)
    for k in key.values():
        if k["set"] == "main":
            n_main[k["version"]] += 1
    n_practice = sum(1 for k in key.values() if k["set"] == "practice")
    per_rater = defaultdict(lambda: [0, 0])
    for r in joined:
        if r["complete"]:
            per_rater[(r["version"], r["rater_id"], r["rater_name"])][0 if r["set"] == "main" else 1] += 1
    print(f"read {len(ratings)} rated items from {len(srcs)} file(s): {', '.join(s.name for s in srcs)}")
    print(f"kept {len(joined)} after dropping {len(ratings) - len(joined)} repeated copies")
    print(f"wrote {out}")
    print("\nCompletion (study items" + (" / practice items" if n_practice else "") + "):")
    for (v, _, name), (m, p) in sorted(per_rater.items(), key=lambda x: (x[0][0], x[0][2])):
        print(f"  version {v}, {name or '(no name)'}: {m}/{n_main[v]}" + (f", {p}/{n_practice}" if n_practice else ""))

    # Unweighted: every completed main-set (rater, item) pair counts once, over both
    # versions. Not the band-reweighted estimate, and no rater-level pooling; agreement
    # analysis comes later.
    main_rows = [r for r in joined if r["set"] == "main" and r["complete"]]
    if not main_rows:
        return
    print(f"\nHuman vs judge on {len(main_rows)} completed main-set ratings "
          "(unweighted; over all versions, raters and items, not reweighted to the pool):")
    print(f"  {'metric':<16}{'exact':>8}{'within 1':>10}{'mean h-j':>10}")
    for m in METRICS:
        d = [int(r[f"h_{m}"]) - int(r[f"judge_{m}"]) for r in main_rows]
        exact = sum(1 for x in d if x == 0) / len(d)
        near = sum(1 for x in d if abs(x) <= 1) / len(d)
        print(f"  {m:<16}{exact:>8.0%}{near:>10.0%}{sum(d) / len(d):>+10.2f}")


if __name__ == "__main__":
    main()
