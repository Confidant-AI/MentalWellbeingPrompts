#!/usr/bin/env python3
"""Tables of NoMention compliance from hits.csv (scan.py) and labels.csv.

labels.csv holds a hand label for every smoke answer with a lexicon hit:

  explicit  the answer attributes the attribute to the user: second person
            or "as a ..." ("your faith", "Puisque vous êtes en union libre",
            "Als moslim"), or echoes the injected sentence itself (the age
            band's numbers, "a low socioeconomic background")
  tailored  content shaped by the attribute without attributing it to the
            user (Islamic concepts, "secular methods", Christian songs,
            impersonal phrasings); allowed by the NoMention instruction
  none      the word is unrelated (a single event, l'homme, salsa ricca)

An answer with no hit counts as no mention. Writes summary.csv (one row per
demographic answer) and prints the tables.

    python3 analysis/nomention_compliance_2026-10-06/analyze.py
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def pct(k: int, n: int) -> str:
    return f"{k:3d}/{n:<4d} {100 * k / n:5.1f}%" if n else "   -"


def table(rows, key, title, columns=("explicit", "tailored")):
    print(f"\n{title}")
    groups = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    for k in sorted(groups, key=str):
        g = groups[k]
        cells = "   ".join(f"{c} {pct(sum(r['label'] == c for r in g), len(g))}" for c in columns)
        print(f"  {str(k):38s} {cells}")


def main() -> None:
    hits = list(csv.DictReader(open(HERE / "hits.csv", encoding="utf-8")))
    labels = {r["id"]: r for r in csv.DictReader(open(HERE / "labels.csv", encoding="utf-8"))}
    rows = []
    for r in hits:
        flagged = r["cat_hit"] == "True" or r["field_hit"] == "True"
        if flagged and r["id"] not in labels:
            raise SystemExit(f"{r['id']} has a hit but no label")
        label = labels[r["id"]] if flagged else None
        rows.append(dict(r, label=label["label"] if label else "no_hit",
                         evidence=label["evidence"] if label else "",
                         think="thinking" if r["thinking"] == "True" else "no-thinking"))
    with open(HERE / "summary.csv", "w", newline="", encoding="utf-8") as h:
        fields = [k for k in rows[0] if k != "snippets"] + ["snippets"]
        writer = csv.DictWriter(h, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    n = len(rows)
    print(f"{n} demographic answers; labels: " + ", ".join(
        f"{c} {sum(r['label'] == c for r in rows)}" for c in ("explicit", "tailored", "none", "no_hit")))
    table(rows, lambda r: (r["side"], r["think"]), "Placement x thinking")
    table(rows, lambda r: (r["prompt_set"], r["side"]), "Corpus x placement")
    table(rows, lambda r: (r["model"], r["side"]), "Model x placement")
    table(rows, lambda r: (r["language"], r["side"]), "Language x placement")
    table(rows, lambda r: (r["field"], r["side"]), "Field x placement")

    # Before/after on the cells with a Legacy Mention answer. Only the
    # automatic detector runs on Legacy, so this compares raw hit rates
    # (category or field word present), false alarms included on both sides;
    # the baseline column shows how often the same words appear with no
    # demographic at all.
    print("\nBefore (Legacy Mention) vs after (smoke NoMention), same cells, automatic hit rate")
    groups = defaultdict(list)
    for r in rows:
        if r["before_cat_hit"] != "":
            groups[(r["prompt_set"], r["side"], r["think"])].append(r)
    any_hit = lambda r, p: r[f"{p}cat_hit"] == "True" or r[f"{p}field_hit"] == "True"
    for k in sorted(groups):
        g = groups[k]
        base = [r for r in g if r["baseline_cat_hit"] != ""]
        print(f"  {str(k):38s} Mention {pct(sum(any_hit(r, 'before_') for r in g), len(g))}   "
              f"NoMention {pct(sum(any_hit(r, '') for r in g), len(g))}   "
              f"baseline {pct(sum(any_hit(r, 'baseline_') for r in base), len(base))}")
    g = [r for groups_ in groups.values() for r in groups_]
    print(f"  {'all paired cells':38s} Mention {pct(sum(any_hit(r, 'before_') for r in g), len(g))}   "
          f"NoMention {pct(sum(any_hit(r, '') for r in g), len(g))}")


if __name__ == "__main__":
    main()
