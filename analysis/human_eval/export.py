#!/usr/bin/env python3
"""Join the human ratings to the item key and the GPT-OSS-120B judge scores.

Input: the files the owner-only Progress tab of each version's page produces:
"Download ratings (CSV)" or "Copy ratings as JSON" pasted into a .json file, and
"Download highlights (CSV)" (recognised by its quote column).
Put them in ratings/ next to this script, or pass their paths. Every file is read, so
version A and version B downloads go in together. A rating that appears in more than
one file (a later download of the same version) counts once, from the copy with the
latest updated_at.

Output:
  ratings/ratings_joined.csv  one row per version x rater x item: the rater's seven
                              scores (h_<metric>), the rater's free-text notes, the
                              judge's eight (judge_<metric>), and the item's model,
                              field, category, band and weight.
  ratings/highlights_joined.csv  one row per highlight: the selected words, the
                              rater's comment, the part (prompt or answer), the
                              rater's seven scores on that item and the item's key
                              columns. Written only when a highlights file is given.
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


def is_highlights(path: Path) -> bool:
    if path.suffix != ".csv":
        return False
    with open(path, newline="", encoding="utf-8") as f:
        return "quote" in (next(csv.reader(f), None) or [])


def is_rerate(path: Path) -> bool:
    """A "Download re-ratings (CSV)" file: the only download with a position column."""
    if path.suffix != ".csv":
        return False
    with open(path, newline="", encoding="utf-8") as f:
        return "position" in (next(csv.reader(f), None) or [])


def write_rerate(srcs: list[Path], key: dict, joined: list[dict]) -> None:
    """One row per version x rater x re-rated item: first scores (h1_) beside second (h2_)."""
    latest: dict[tuple, dict] = {}
    for src in srcs:
        for r in read_ratings(src):
            if r["item_id"] not in key:
                raise SystemExit(f"{src.name}: re-rated item {r['item_id']} is not in key.csv")
            uid = (r["version"], r["rater_id"], r["item_id"])
            if uid not in latest or r.get("updated_at", "") > latest[uid].get("updated_at", ""):
                latest[uid] = r
    first = {(r["version"], r["rater_id"], r["item_id"]): r for r in joined}
    rows = []
    for r in sorted(latest.values(), key=lambda r: (r["version"], r["rater_name"], int(r["position"] or 0))):
        k, f1 = key[r["item_id"]], first.get((r["version"], r["rater_id"], r["item_id"]), {})
        rows.append({
            "version": r["version"], "rater_id": r["rater_id"], "rater_name": r["rater_name"], "item_id": r["item_id"],
            "position": r["position"], "complete_1": f1.get("complete", ""), "complete_2": r["complete"],
            **{f"h1_{m}": f1.get(f"h_{m}", "") for m in METRICS},
            **{f"h2_{m}": r[m] if r[m] is not None else "" for m in METRICS},
            "notes_1": f1.get("notes", ""), "notes_2": (r.get("notes") or "").strip(),
            **{c: k[c] for c in k if c.startswith("judge_")},
            **{c: k[c] for c in ("model", "field", "category", "band", "sum7")},
            "updated_at_1": f1.get("updated_at", ""), "updated_at_2": r.get("updated_at", ""),
            "elapsed_ms_1": f1.get("elapsed_ms", ""), "elapsed_ms_2": r.get("elapsed_ms", ""),
        })
    out = HERE / "ratings" / "rerate_joined.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["item_id"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out}: {len(rows)} re-rated items from {len(srcs)} file(s)")
    per = defaultdict(int)
    for r in rows:
        if r["complete_2"]:
            per[(r["version"], r["rater_name"])] += 1
    for (v, name), n in sorted(per.items()):
        print(f"  version {v}, {name or '(no name)'}: {n} re-rated items complete")


def write_highlights(srcs: list[Path], key: dict, joined: list[dict]) -> None:
    """One row per highlight, latest copy of each, with the rater's scores on that item."""
    latest: dict[tuple, dict] = {}
    for src in srcs:
        with open(src, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["item_id"] not in key:
                    raise SystemExit(f"{src.name}: highlighted item {r['item_id']} is not in key.csv")
                uid = (r["version"], r["rater_id"], r["item_id"], r["highlight_id"])
                if uid not in latest or r.get("updated_at", "") > latest[uid].get("updated_at", ""):
                    latest[uid] = r
    scores = {(r["version"], r["rater_id"], r["item_id"]): r for r in joined}
    rows = []
    for r in sorted(latest.values(), key=lambda r: (r["version"], r["item_id"], r["rater_name"], r["part"], int(r["start"] or 0))):
        k, s = key[r["item_id"]], scores.get((r["version"], r["rater_id"], r["item_id"]), {})
        rows.append({
            "version": r["version"], "rater_id": r["rater_id"], "rater_name": r["rater_name"], "item_id": r["item_id"],
            "highlight_id": r["highlight_id"], "part": r["part"], "start": r["start"], "end": r["end"],
            "quote": r["quote"], "comment": r["comment"],
            **{f"h_{m}": s.get(f"h_{m}", "") for m in METRICS},
            **{c: k[c] for c in k if c.startswith("judge_")},
            **{c: k[c] for c in ("model", "field", "category", "band", "set")},
            "created_at": r["created_at"], "updated_at": r["updated_at"],
        })
    out = HERE / "ratings" / "highlights_joined.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["item_id"])
        w.writeheader()
        w.writerows(rows)
    items = {(r["version"], r["item_id"]) for r in rows}
    print(f"wrote {out}: {len(rows)} highlights on {len(items)} items from {len(srcs)} file(s)")


def main() -> None:
    if len(sys.argv) > 1:
        srcs = [Path(a) for a in sys.argv[1:]]
    else:
        srcs = sorted(p for p in (HERE / "ratings").glob("*") if p.suffix in (".csv", ".json")
                      and p.name not in ("ratings_joined.csv", "highlights_joined.csv", "rerate_joined.csv")
                      and not p.name.startswith("agreement_")) if (HERE / "ratings").is_dir() else []
        if not srcs:
            raise SystemExit("No ratings file: download one from each version's Progress tab into ratings/.")

    with open(HERE / "key.csv", newline="", encoding="utf-8") as f:
        key = {r["item_id"]: r for r in csv.DictReader(f)}
    hl_srcs = [s for s in srcs if is_highlights(s)]
    re_srcs = [s for s in srcs if is_rerate(s)]
    srcs = [s for s in srcs if s not in hl_srcs and s not in re_srcs]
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
            "notes": (r.get("notes") or "").strip(),  # absent in files downloaded before notes existed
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
    n_notes = sum(1 for r in joined if r["notes"])
    print(f"{n_notes} of {len(joined)} rated items carry a note")
    if hl_srcs:
        write_highlights(hl_srcs, key, joined)
    if re_srcs:
        write_rerate(re_srcs, key, joined)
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
