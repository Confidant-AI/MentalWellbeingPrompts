#!/usr/bin/env python3
"""Defer the GLM4.7-Flash MW_NoMention records that looped until the cap.

46 non-reasoning GLM4.7-Flash records in ``Responses/MW_NoMention`` stopped at
the 2048-token cap (``response_status=incomplete``, ``finish_reason=length``).
Every one is a repetition loop under greedy decoding (``temperature=0.0``,
``repeat_penalty=1.0``): an exact passage, a template with one slot changing
("Focusing on the Fear of Being X"), a count (1, 2, ... 608) or one token
("持续") repeated until the cap. ``JudgeMWResponses`` skips them, so each
judge run over their files ends "incomplete" in ``RunMWBatch``.

The generator would reopen them at a doubled budget, which suits a cutoff.
Greedy decoding repeats the same loop, so the retry would most likely run to
4096 tokens instead. Regenerating with a repeat penalty would decode 46 answers
differently from the rest of the corpus. They are deferred instead.

What a deferral changes: ``RunMWBatch`` stops counting these keys for the
judge and generate checks, and the generator leaves them untouched.
``analysis/unified_results`` never reads the manifest: it already codes an
incomplete response as the hole "response incomplete", so no analysis number
moves.

Out of scope: the 2 GLM4.7-Flash reasoning records (sampled decoding, where a
larger budget can help), the 2 MistralSmall3.2-24B Spanish records (an
open-ended list of questions, not a loop), and NonMW_NoMention.

Dry run by default:

    python analysis/loop_deferral_2026-10-16/defer_greedy_loops.py
    python analysis/loop_deferral_2026-10-16/defer_greedy_loops.py --apply

``--apply`` backs the manifest up and writes it through a rename, so a running
job reads either the whole old file or the whole new one. It also writes
``deferred.json`` next to this script, one row per key with its repetition
share, as the review record the manifest has no field for.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[1]
sys.path.insert(0, str(WORKSPACE))

from MergeMWEscalations import write_manifest  # noqa: E402
from MWDataRepairs import MANIFEST  # noqa: E402

ROOT = WORKSPACE / "Responses" / "MW_NoMention" / "GLM4.7-Flash"
EXPECTED = 46


def record_key(item: dict) -> str:
    return str(item.get("record_key") or item.get("sample_index"))


def repeated_share(text: str) -> float:
    """Share of 8-word windows that repeat an earlier one, digits folded."""
    words = re.sub(r"\d+", "#", text).split()
    grams = [" ".join(words[i:i + 8]) for i in range(len(words) - 7)]
    return (len(grams) - len(set(grams))) / len(grams) if grams else 0.0


def collect() -> list[dict]:
    rows = []
    for path in sorted(ROOT.rglob("*.json")):
        if "reasoning" in path.relative_to(ROOT).parts:
            continue
        for item in json.loads(path.read_text(encoding="utf-8")):
            if item.get("response_status") == "completed":
                continue
            decoding = (item.get("response_status"), item.get("finish_reason"),
                        float(item.get("temperature")), float(item.get("repeat_penalty")))
            if decoding != ("incomplete", "length", 0.0, 1.0):
                raise SystemExit(f"unexpected record {path} {record_key(item)}: {decoding}")
            text = str(item.get("response_text") or "")
            rows.append({
                "output": str(path.relative_to(WORKSPACE)),
                "record_key": record_key(item),
                "max_output_tokens": item.get("max_output_tokens"),
                "words": len(text.split()),
                "repeated_8gram_share": round(repeated_share(text), 3),
                "tail": text[-160:],
            })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--apply", action="store_true", help="write the manifest")
    args = parser.parse_args()

    rows = collect()
    if len(rows) != EXPECTED:
        raise SystemExit(f"found {len(rows)} records, expected {EXPECTED}; review before deferring")

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    deferrals = manifest.setdefault("deferred_response_keys", {})
    added = 0
    by_file: dict[str, list[str]] = {}
    for row in rows:
        by_file.setdefault(row["output"], []).append(row["record_key"])
    for rel, keys in sorted(by_file.items()):
        listed = set(deferrals.get(rel, []))
        new = sorted(set(keys) - listed)
        added += len(new)
        deferrals[rel] = sorted(listed | set(keys))
        print(f"  {len(new):>2} new  {rel}")
    print(f"\n{added} key(s) to defer across {len(by_file)} file(s).")

    if not args.apply:
        print("Dry run; pass --apply to write the manifest.")
        return
    manifest["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    write_manifest(manifest)
    out = HERE / "deferred.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  review record -> {out.relative_to(WORKSPACE)}")


if __name__ == "__main__":
    main()
