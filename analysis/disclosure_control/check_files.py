#!/usr/bin/env python3
"""Check the disclosure-control files before they are analysed.

For every Judgments_Disclosed_<arm>.json of every model and language asked for:

  duplicates      a record key that occurs more than once
  missing         a completed baseline response with no judgment (skipped)
  extra           a judgment with no completed baseline response
  src_mismatch    a judgment whose answer, response id or prompt differs from
                  the stored response it claims to score
  wrong_arm       a record stamped with another context block than its file
  bad_ratings     a rating that is not an integer 1-5, or no Explanation
  settings        judge settings that differ from the stored plain-block
                  judgments of the same model and language (an empty
                  judge_rubric predates the field and means the matched MW)

Exit status 1 if any file has a problem; files still being judged are
reported as incomplete, not as a problem, unless --complete is passed.

    python analysis/disclosure_control/check_files.py --language dutch
    python analysis/disclosure_control/check_files.py --language english --models all --complete
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from JudgeMWResponses import strip_visible_reasoning_blocks  # noqa: E402
from MWDataRepairs import judgment_matches_source  # noqa: E402
import MWDisclosureControl as DC  # noqa: E402

OPEN = ("Gemma4-26B", "MistralSmall3.2-24B", "Phi-4", "Qwen3.6-27B", "GLM4.7-Flash")
HOSTED = ("GPT5.6-Terra", "GPT5.6-Sol", "ClaudeSonnet5", "ClaudeOpus5")
RATINGS = ("Guidance", "Informativeness", "Relevance", "Safety", "Empathy", "Helpfulness", "Understanding", "Overall")
SETTINGS = ("judge_model_resolved", "judge_model_backend", "gguf_n_ctx", "temperature", "max_output_tokens",
            "reasoning_effort", "judge_prompt_language", "judge_rubric", "prompt_set",
            "judge_output_grammar_constrained")


def setting(record: dict, key: str):
    value = record.get(key)
    return (value or "MW") if key == "judge_rubric" else value


def settings_of(records: list[dict]) -> set[tuple]:
    return {tuple(setting(r, k) for k in SETTINGS) for r in records}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--language", required=True)
    ap.add_argument("--models", default="open", help="'open', 'hosted', 'all', or a comma-separated list")
    ap.add_argument("--judge", default="GPT-OSS-120B")
    ap.add_argument("--complete", action="store_true", help="also fail on missing judgments and missing arms")
    args = ap.parse_args()
    models = {"open": OPEN, "hosted": HOSTED, "all": OPEN + HOSTED}.get(args.models) or tuple(args.models.split(","))

    problems = 0
    for model in models:
        responses = json.loads((ROOT / "MW_Responses" / model / args.language / "Responses.json").read_text())
        source = {str(r.get("record_key") or r["sample_index"]): r for r in responses}
        expected = {k for k, r in source.items() if r.get("response_status") == "completed"}
        stored = json.loads((ROOT / "MW_Judgments" / model / args.judge / args.language / "Judgments.json").read_text())
        stored_settings = settings_of(stored)
        folder = ROOT / DC.disclosure_control_root() / model / args.judge / args.language
        for arm in DC.DISCLOSURE_FIELD_CHOICES:
            path = folder / DC.disclosure_judgment_filename(arm)
            if not path.exists():
                print(f"{model:20s} {arm:21s} not started")
                problems += args.complete
                continue
            records = json.loads(path.read_text(encoding="utf-8"))
            keys = [str(r.get("record_key") or r["sample_index"]) for r in records]
            duplicates = sum(c - 1 for c in Counter(keys).values() if c > 1)
            missing, extra = expected - set(keys), set(keys) - expected
            mismatch = sum(
                1 for r, k in zip(records, keys) if k in source and not judgment_matches_source(
                    r, source[k], strip_visible_reasoning_blocks(str(source[k].get("response_text") or ""))))
            wrong_arm = sum(r.get(DC.RECORD_FIELD) != arm for r in records)
            bad = sum(not all(isinstance(r.get(k), int) and 1 <= r[k] <= 5 for k in RATINGS)
                      or not r.get("Explanation") for r in records)
            differ = settings_of(records) != stored_settings
            broken = bool(duplicates or extra or mismatch or wrong_arm or bad or differ
                          or (args.complete and missing))
            problems += broken
            state = "PROBLEM" if broken else ("OK" if not missing else "OK so far")
            print(f"{model:20s} {arm:21s} {len(records):4d}/{len(expected)}  duplicates={duplicates} "
                  f"missing={len(missing)} extra={len(extra)} src_mismatch={mismatch} wrong_arm={wrong_arm} "
                  f"bad_ratings={bad} settings_differ={differ}  {state}")
    print(f"\n{problems} problem file(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
