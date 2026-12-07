#!/usr/bin/env python3
"""Pick each version's 10 re-rate items and add them to that version's items.json.

A rater who has finished all 50 items of their version gets a Re-rate tab on the page.
It serves 10 of the 50 again, so each rater's second scores can be set against their
first (intra-rater consistency). Every rater of a version re-rates the same 10, each in
their own random order (the page shuffles them per rater).

The 10 are drawn at random within two constraints, from key.csv:
  - 2 items per response model (5 models);
  - 4 low, 3 mid, 3 high GPT-OSS bands, the version's own 8/6/6 band shares.

Writes the 10 item ids, in draw order, as "rerate" in page/A/items.json and
page/B/items.json and changes nothing else in those files. Seeded, so a rerun writes
the same ids. sample.py rewrites items.json without "rerate": run this script again
after it.

    python3 analysis/human_eval/rerate_sample.py
"""
from __future__ import annotations

import csv
import json
import random
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261203
N_PER_MODEL = 2
BANDS = {"low": 4, "mid": 3, "high": 3}


def draw(rows: list[dict], rng: random.Random) -> list[dict]:
    """Rejection sampling: bands by quota at random until every model has N_PER_MODEL."""
    by_band = {b: [r for r in rows if r["band"] == b] for b in BANDS}
    models = sorted({r["model"] for r in rows})
    for attempt in range(1, 100_001):
        pick = [r for b, n in BANDS.items() for r in rng.sample(by_band[b], n)]
        if all(Counter(r["model"] for r in pick)[m] == N_PER_MODEL for m in models):
            return pick
    raise SystemExit("no draw met the constraints")


def main() -> None:
    with open(HERE / "key.csv", newline="", encoding="utf-8") as f:
        key = [r for r in csv.DictReader(f) if r["set"] == "main"]
    for i, v in enumerate(sorted({r["version"] for r in key})):
        path = HERE / "page" / v / "items.json"
        page = json.loads(path.read_text(encoding="utf-8"))
        served = {it["id"] for it in page["items"]}
        rows = [r for r in key if r["version"] == v]
        assert {r["item_id"] for r in rows} == served, f"key.csv and {path} disagree on version {v}'s items"
        pick = draw(rows, random.Random(SEED + i))
        page["rerate"] = [r["item_id"] for r in pick]
        path.write_text(json.dumps(page, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"version {v}: wrote {len(pick)} re-rate ids to {path.relative_to(HERE)}")
        for r in pick:
            print(f"  {r['item_id']}  {r['model']:<20} {r['band']:<5} sum7={r['sum7']}")


if __name__ == "__main__":
    main()
