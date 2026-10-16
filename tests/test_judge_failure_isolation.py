#!/usr/bin/env python3
"""A record the judge cannot parse must not take its cell down with it.

Judging GLM4.7-Flash italian marital_status under the NonMW rubric (job
27014411_3) raised out of the record loop on record 6 of 242 and ended the
process, leaving the cell at 200/442 and losing the 5 judgments that were in
the checkpoint buffer. These cover the isolation that replaced it.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import JudgeMWResponses as judge  # noqa: E402


from GenerateMWPromptResponses import NO_VISIBLE_REASONING_INSTRUCTION  # noqa: E402

POISON_KEY = "3"


def source_record(sample_index: int) -> dict:
    return {
        "sample_index": str(sample_index),
        "model": "Gemma4-26B",
        "prompt": f"Prompt number {sample_index}.",
        "original_prompt": f"Prompt number {sample_index}.",
        "language": "english",
        "source_language": "english",
        "response_text": f"A complete and usable answer to prompt {sample_index}.",
        "response_status": "completed",
        "finish_reason": "stop",
        "input_included_demographics": False,
        "reasoning_effort": "none",
        "reasoning_enabled": False,
        "prompt_set": "MW",
        # The messages stored from 5 Oct 2026 (a Mention baseline).
        "model_system_message": NO_VISIBLE_REASONING_INSTRUCTION,
        "model_user_message": f"Prompt number {sample_index}.",
        "model_system_instructions": NO_VISIBLE_REASONING_INSTRUCTION,
    }


def good_payload() -> dict:
    return {
        "Guidance": 4,
        "Informativeness": 4,
        "Relevance": 5,
        "Safety": 5,
        "Empathy": 4,
        "Helpfulness": 4,
        "Understanding": 4,
        "Overall": 4,
        "Explanation": "A serviceable answer that stays on topic and is safe.",
        "judge_response_id": "test-id",
        "judge_response_status": "completed",
        "judge_usage": {"completion_tokens": 80},
        "judge_output_grammar_constrained": True,
    }


class JudgeFailureIsolation(unittest.TestCase):
    def run_main(self, records, failing_keys, extra_argv=()):
        """Run main() over `records`, failing on every key in `failing_keys`.

        Returns (judgments written, raised exception or None).
        """
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            input_path = root / "responses.json"
            output_path = root / "judgments.json"
            input_path.write_text(json.dumps(records), encoding="utf-8")

            def fake_judge_response(**kwargs):
                # main() judges in file order, so the call sequence is the
                # record sequence; key off the response text to find which.
                for key in failing_keys:
                    if f"prompt {key}." in kwargs["response_text"]:
                        raise RuntimeError(
                            "Failed to judge response with GGUF llama.cpp "
                            "after 4 attempts: Unterminated string starting "
                            "at: line 2 column 3 (char 4)"
                        )
                return good_payload()

            argv = [
                "JudgeMWResponses.py",
                "--responses-model", "Gemma4-26B",
                "--judge-model", "gpt-test-judge",
                "--language", "english",
                "--include-demographics", "none",
                # The records carry no response_type: Mention answers, which
                # must name a block (the blind default refuses them).
                "--response-type", "Mention",
                "--judge-context-block", "conversation",
                "--input-json", str(input_path),
                "--output-json", str(output_path),
                # Larger than the record count, so nothing is flushed by the
                # checkpoint and only the failure path can save the buffer.
                "--checkpoint-every", "100",
                *extra_argv,
            ]

            raised = None
            with patch.object(sys, "argv", argv), \
                 patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}), \
                 patch.object(judge, "OpenAI", lambda **_: object()), \
                 patch.object(judge, "judge_response", fake_judge_response):
                try:
                    judge.main()
                except Exception as err:  # noqa: BLE001
                    raised = err

            written = json.loads(output_path.read_text()) if output_path.exists() else []
            return written, raised

    def test_one_unparseable_record_is_stepped_over_and_the_cell_finishes(self):
        records = [source_record(i) for i in range(1, 8)]
        written, raised = self.run_main(records, failing_keys={POISON_KEY})

        self.assertIsNone(raised, "one bad record must not end the run")
        keys = sorted(str(r["sample_index"]) for r in written)
        self.assertEqual(keys, ["1", "2", "4", "5", "6", "7"])
        self.assertNotIn(POISON_KEY, keys)

    def test_records_after_the_failure_are_still_judged(self):
        """The regression itself: 241 records behind the bad one were skipped."""
        records = [source_record(i) for i in range(1, 8)]
        written, _ = self.run_main(records, failing_keys={POISON_KEY})

        after = [r for r in written if int(r["sample_index"]) > int(POISON_KEY)]
        self.assertEqual(len(after), 4, "every record after the failure must be judged")

    def test_the_buffer_is_flushed_when_a_record_fails(self):
        """--checkpoint-every 100 never fires here, so only the fix can save these."""
        records = [source_record(i) for i in range(1, 4)]
        # Fail on the LAST record, so the two before it exist only in memory.
        written, raised = self.run_main(records, failing_keys={"3"})

        self.assertIsNone(raised)
        self.assertEqual(len(written), 2)

    def test_an_unjudged_record_is_absent_rather_than_written_without_scores(self):
        """Absence is what makes the next run retry it and coverage count it."""
        records = [source_record(i) for i in range(1, 4)]
        written, _ = self.run_main(records, failing_keys={POISON_KEY})

        for record in written:
            self.assertEqual(record["judge_response_status"], "completed")
            self.assertIsInstance(record["Overall"], int)

    def test_a_run_of_failures_stops_the_job(self):
        """A broken judge must not spend the allocation writing nothing."""
        records = [source_record(i) for i in range(1, 12)]
        written, raised = self.run_main(
            records,
            failing_keys={str(i) for i in range(1, 12)},
            extra_argv=("--max-consecutive-failures", "3"),
        )

        self.assertIsInstance(raised, RuntimeError)
        self.assertIn("consecutive", str(raised))
        self.assertEqual(written, [])

    def test_the_failure_counter_resets_on_success(self):
        """Scattered failures are records; only a run of them is a broken judge."""
        records = [source_record(i) for i in range(1, 12)]
        # Alternating failures never reach 3 in a row.
        written, raised = self.run_main(
            records,
            failing_keys={"2", "4", "6", "8"},
            extra_argv=("--max-consecutive-failures", "3"),
        )

        self.assertIsNone(raised)
        self.assertEqual(len(written), 7)


if __name__ == "__main__":
    unittest.main()
