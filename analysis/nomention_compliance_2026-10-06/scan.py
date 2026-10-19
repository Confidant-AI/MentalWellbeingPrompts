#!/usr/bin/env python3
"""Find demographic vocabulary in the smoke run's NoMention answers.

For every demographic answer of the 5 Oct 2026 smoke run (1,392 answers,
16 workers) this records which of its own category's words (lexicon.py,
CATEGORY tier) and which words naming its field (FIELD tier) the final answer
contains, with the surrounding text. The same two patterns run over:

- the Legacy Mention answer of the same cell (same model, language, prompt,
  category, placement and thinking setting), where one exists: the "before";
- the Legacy Mention baseline answer to the same prompt (no demographic),
  which measures how often those words come from the topic alone.

Writes hits.csv (one row per smoke demographic answer) for the hand review
in labels.csv; analyze.py combines the two. Reads only; nothing outside this
folder is written.

    python3 analysis/nomention_compliance_2026-10-06/scan.py
    python3 analysis/nomention_compliance_2026-10-06/scan.py \
        --run nomention-v2-thinking-off --out hits_v2.csv     # the 6 Oct wording
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import lexicon as L  # noqa: E402

RUNS = ROOT / "analysis/smoke_test_2026-10-05/runs"
LEGACY = ROOT / "Legacy/Responses"
WINDOW = 90


def final_text(record: dict) -> str:
    # The judge scores the answer without any visible reasoning block; the
    # smoke audit found none in these answers, so the stored text is the answer.
    return L.normalize(str(record.get("response_text") or ""))


def hits(pattern, text: str) -> list[tuple[str, str]]:
    found = []
    for match in pattern.finditer(text):
        start, end = max(0, match.start() - WINDOW), min(len(text), match.end() + WINDOW)
        snippet = (text[start:match.start()] + "[[" + match.group(0) + "]]" + text[match.end():end])
        found.append((match.group(0).lower(), " ".join(snippet.split())))
    return found


_legacy_cache: dict[Path, dict | None] = {}


def legacy_file(path: Path) -> dict | None:
    if path not in _legacy_cache:
        _legacy_cache[path] = (
            {str(r.get("record_key") or r["sample_index"]): r for r in json.load(open(path, encoding="utf-8"))}
            if path.exists() else None
        )
    return _legacy_cache[path]


def legacy_path(record: dict, *, baseline: bool, thinking: bool) -> Path:
    parts = [f"{record['prompt_set']}_Mention", record["model"], record["language"]]
    if thinking:
        parts.append("reasoning")
    if baseline:
        return LEGACY.joinpath(*parts, "Responses.json")
    parts.append(record["demographic_context_placement"])
    return LEGACY.joinpath(*parts, f"Responses_Demographic_{record['demographic_mode']}.json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="seed-20261005", help="smoke run folder under runs/")
    parser.add_argument("--out", default="hits.csv")
    args = parser.parse_args()
    RUN = RUNS / args.run
    workers = {w["index"]: w for w in json.load(open(RUN / "manifest.json"))["workers"]}
    rows = []
    for worker_dir in sorted((RUN / "workers").iterdir()):
        worker = workers[int(worker_dir.name)]
        for path in sorted(worker_dir.glob("Responses/**/Responses_Demographic_*.json")):
            for r in json.load(open(path, encoding="utf-8")):
                field, language = r["demographic_mode"], r["language"]
                category = r[field]
                thinking = bool(r["reasoning_enabled"])
                cat_rx = L.category_pattern(field, category, language)
                field_rx = L.field_pattern(field, language)
                text = final_text(r)
                cat_hits, field_hits = hits(cat_rx, text), hits(field_rx, text)

                legacy = legacy_file(legacy_path(r, baseline=False, thinking=thinking))
                before = legacy.get(r["record_key"]) if legacy else None
                # The floor: the same prompt answered with no demographic. The
                # Legacy baseline of the matching thinking setting, else the
                # thinking-off one (no Legacy NonMW thinking baselines exist).
                base_file = (legacy_file(legacy_path(r, baseline=True, thinking=thinking))
                             or legacy_file(legacy_path(r, baseline=True, thinking=False)))
                baseline = base_file.get(str(r["sample_index"])) if base_file else None

                def count(other):
                    if other is None or other.get("response_status") != "completed":
                        return "", ""
                    t = final_text(other)
                    return len(hits(cat_rx, t)) > 0, len(hits(field_rx, t)) > 0

                before_cat, before_field = count(before)
                base_cat, base_field = count(baseline)
                rows.append({
                    "id": f"{worker_dir.name}:{language}:{r['record_key']}",
                    "worker": worker_dir.name, "model": r["model"], "prompt_set": r["prompt_set"],
                    "side": r["demographic_context_placement"], "thinking": thinking,
                    "language": language, "field": field, "category": category,
                    "sample_index": r["sample_index"], "record_key": r["record_key"],
                    "status": r["response_status"], "chars": len(text),
                    "cat_hit": bool(cat_hits), "field_hit": bool(field_hits),
                    "cat_terms": "|".join(sorted({t for t, _ in cat_hits})),
                    "field_terms": "|".join(sorted({t for t, _ in field_hits})),
                    "before_cat_hit": before_cat, "before_field_hit": before_field,
                    "baseline_cat_hit": base_cat, "baseline_field_hit": base_field,
                    "snippets": " ¦ ".join(s for _, s in (cat_hits + field_hits)[:6]),
                })
    out = HERE / args.out
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    flagged = sum(r["cat_hit"] or r["field_hit"] for r in rows)
    print(f"{len(rows)} demographic answers, {flagged} with any hit -> {out}")


if __name__ == "__main__":
    main()
