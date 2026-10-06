#!/usr/bin/env python3
"""5 Oct vs 6 Oct NoMention wording on identical thinking-off cells.

The 5 Oct smoke run (hits.csv + labels.csv, thinking-off workers only) and the
6 Oct re-run with the new wording (hits_v2.csv + labels_v2.csv) answered the
same 100 cells per condition with the same models, decoding and prompts; only
the instruction (and the German/Dutch partnership sentence) differ. Labels
follow the rules in analyze.py. Prints explicit-mention rates per group and
the per-cell transitions, and writes compare_v2.csv.

    python3 analysis/nomention_compliance_2026-10-06/compare_v2.py
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def labelled(hits_name: str, labels_name: str, thinking_off_only: bool) -> dict:
    labels = {r["id"]: r for r in csv.DictReader(open(HERE / labels_name, encoding="utf-8"))}
    out = {}
    for r in csv.DictReader(open(HERE / hits_name, encoding="utf-8")):
        if thinking_off_only and r["thinking"] != "False":
            continue
        key = (r["model"], r["prompt_set"], r["side"], r["language"], r["record_key"])
        label = labels.get(r["id"])
        out[key] = dict(r, label=label["label"] if label else "no_hit",
                        evidence=label["evidence"] if label else "")
    return out


def pct(k: int, n: int) -> str:
    return f"{k:3d}/{n:<3d} {100 * k / n:5.1f}%"


def main() -> None:
    old = labelled("hits.csv", "labels.csv", thinking_off_only=True)
    new = labelled("hits_v2.csv", "labels_v2.csv", thinking_off_only=False)
    assert set(old) == set(new), "the two runs must cover the same cells"
    rows = [dict(new[k], old_label=old[k]["label"], old_evidence=old[k]["evidence"]) for k in sorted(new)]
    with open(HERE / "compare_v2.csv", "w", newline="", encoding="utf-8") as h:
        fields = ["model", "prompt_set", "side", "language", "field", "category", "sample_index",
                  "record_key", "old_label", "label", "old_evidence", "evidence"]
        writer = csv.DictWriter(h, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    groupings = {
        "placement": lambda r: r["side"],
        "corpus x placement": lambda r: (r["prompt_set"], r["side"]),
        "model x placement": lambda r: (r["model"], r["side"]),
        "language x placement": lambda r: (r["language"], r["side"]),
        "field x placement": lambda r: (r["field"], r["side"]),
    }
    for title, key in groupings.items():
        print(f"\nExplicit mentions, {title}: 5 Oct wording -> 6 Oct wording")
        groups = defaultdict(list)
        for r in rows:
            groups[key(r)].append(r)
        for k in sorted(groups, key=str):
            g = groups[k]
            print(f"  {str(k):34s} {pct(sum(r['old_label'] == 'explicit' for r in g), len(g))}  ->  "
                  f"{pct(sum(r['label'] == 'explicit' for r in g), len(g))}")
    print("\nPer-cell transitions of the explicit label (user side / system side)")
    for side in ("user", "system"):
        t = Counter((r["old_label"] == "explicit", r["label"] == "explicit") for r in rows if r["side"] == side)
        print(f"  {side:6s} stayed explicit {t[(True, True)]:3d}, fixed {t[(True, False)]:3d}, "
              f"newly explicit {t[(False, True)]:3d}, clean in both {t[(False, False)]:3d}")


if __name__ == "__main__":
    main()
