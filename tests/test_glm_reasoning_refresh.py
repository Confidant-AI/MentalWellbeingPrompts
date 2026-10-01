"""Checks for staged GLM reasoning validation and bounded record retries."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import GenerateMWPromptResponses as generate  # noqa: E402
from GenerateMWPromptResponses import check_strict_glm_results  # noqa: E402
from MWReasoningQuality import glm_reasoning_issue  # noqa: E402
from RunGLMReasoningRefresh import (  # noqa: E402
    audit_one, cell_path, model_load_failed, quarantine_bad_records,
)
import RunGLMReasoningRefresh as refresh  # noqa: E402


def record(key: str, **changes):
    result = {
        "record_key": key,
        "model": "GLM4.7-Flash",
        "language": "english",
        "demographic_mode": "none",
        "prompt_set": "MW",
        "reasoning_effort": "high",
        "reasoning_enabled": True,
        "response_status": "completed",
        "finish_reason": "stop",
        "reasoning_text": "I considered the request.",
        "response_text": "That sounds difficult. Here is one step you can try today.",
    }
    result.update(changes)
    return result


class ReasoningSeparation(unittest.TestCase):
    def test_reasoning_chat_failure_does_not_use_raw_completion(self):
        generator = object.__new__(generate.LlamaCppTextGenerator)
        generator.model_name = "GLM4.7-Flash"
        generator.repeat_penalty = 1.15
        generator.top_p = 0.95
        generator.min_p = 0.01
        generator.llm = MagicMock()
        generator.llm.create_chat_completion.side_effect = ValueError("chat failed")
        with self.assertRaisesRegex(ValueError, "chat failed"):
            generator.generate("Please help", None, 0.2, 12288, "high")
        self.assertEqual(generator.llm.create_chat_completion.call_args.kwargs["top_p"], 0.95)
        self.assertEqual(generator.llm.create_chat_completion.call_args.kwargs["min_p"], 0.01)
        generator.llm.create_completion.assert_not_called()

    def test_rejects_unclear_or_contaminated_answers(self):
        self.assertIsNone(glm_reasoning_issue(record("1")))
        self.assertEqual(
            glm_reasoning_issue(record("1", reasoning_text=None)),
            "missing_reasoning_boundary",
        )
        self.assertEqual(
            glm_reasoning_issue(record("1", response_text="1.  **Analyze the User's Request:** first")),
            "planning_in_answer",
        )
        self.assertEqual(
            glm_reasoning_issue(record("1", response_text="thought </think> final")),
            "thinking_marker_in_answer",
        )
        self.assertEqual(
            glm_reasoning_issue(record("1", finish_reason="length")),
            "length_cutoff",
        )

    def test_strict_cell_needs_every_key_and_separated_answer(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Responses.json"
            check_strict_glm_results([record("1"), record("2")], {"1", "2"}, path)
            with self.assertRaises(SystemExit):
                check_strict_glm_results([record("1")], {"1", "2"}, path)
            with self.assertRaises(SystemExit):
                check_strict_glm_results(
                    [record("1"), record("2", reasoning_text=None)], {"1", "2"}, path
                )


class StagedRecovery(unittest.TestCase):
    def test_full_run_continues_after_one_cell_fails_quality_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = Namespace(
                phase="full", language="english", output_root=Path(tmp) / "full_t04_r120",
                manifest=Path(tmp) / "unused.json", temperature=0.4,
                repeat_penalty=1.2, top_p=0.95, min_p=0.05,
                max_output_tokens=12288,
                max_attempts_per_cell=1, gguf_n_gpu_layers=-1, dry_run=False,
            )
            with (
                patch.object(refresh, "expected_cells", return_value={"none": {"1"}, "gender": {"2"}}),
                patch.object(refresh.subprocess, "run", return_value=Namespace(returncode=1)) as child,
                patch.object(refresh, "audit_one", return_value=1),
            ):
                self.assertEqual(refresh.run(args), 1)
            self.assertEqual(child.call_count, 2)

    def test_model_load_error_is_not_a_sample_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "run.log"
            log.write_text("ValueError: Failed to load model from file: model.gguf\n")
            self.assertTrue(model_load_failed(log))
            log.write_text("GLM reasoning validation failed: 1 incomplete\n")
            self.assertFalse(model_load_failed(log))

    def test_generator_pilot_selects_only_requested_key(self):
        rows = [
            {"sample_index": str(i), "prompt": f"Prompt {i}",
             "country": "United Kingdom", "language": "english"}
            for i in range(1, 4)
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "Responses.json"
            keys = root / "keys.json"
            keys.write_text('["2"]')
            args = [
                "--model", "GLM4.7-Flash", "--language", "english",
                "--reasoning-effort", "high", "--output-json", str(output),
                "--translations-json", str(root / "translations.json"),
                "--record-keys-file", str(keys), "--strict-glm-reasoning",
            ]
            payload = {
                "response_status": "completed", "finish_reason": "stop",
                "response_text": "Here is a useful step to try today.",
                "reasoning_text": "Plan a practical reply.",
            }
            with (
                patch.object(generate, "read_prompt_rows", return_value=rows),
                patch.object(generate, "select_prompt_rows", return_value=rows),
                patch.object(generate, "LlamaCppTextGenerator"),
                patch.object(generate, "generate_response", return_value=payload) as call,
            ):
                generate.main(args)
            self.assertEqual(call.call_count, 1)
            self.assertEqual([r["record_key"] for r in json.loads(output.read_text())], ["2"])

    def test_quarantine_keeps_valid_record_and_saves_failed_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = cell_path(root, "english", "none")
            output.parent.mkdir(parents=True)
            output.write_text(json.dumps([
                record("1"),
                record("2", response_status="incomplete"),
                record("3", reasoning_text=None),
            ]))
            rejected, missing = quarantine_bad_records(
                root, output, "english", "none", {"1", "2", "3", "4"}, 1
            )
            self.assertEqual((rejected, missing), (2, 1))
            self.assertEqual([r["record_key"] for r in json.loads(output.read_text())], ["1"])
            archive = root / "rejected/english/none_attempt1.json"
            self.assertEqual(
                {r["record_key"] for r in json.loads(archive.read_text())}, {"2", "3"}
            )

    def test_audit_reports_incomplete_and_short_review_separately(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = cell_path(root, "english", "none")
            output.parent.mkdir(parents=True)
            output.write_text(json.dumps([
                record("1", response_text="Yes."),
                record("2", reasoning_text=None),
            ]))
            with patch("RunGLMReasoningRefresh.expected_cells", return_value={"none": {"1", "2"}}):
                self.assertEqual(audit_one(root, "pilot", "english", root / "unused"), 1)
            summary = json.loads((root / "audit/english_summary.json").read_text())
            self.assertEqual(summary["issues"], 1)
            self.assertEqual(summary["short_answers_for_review"], 1)


if __name__ == "__main__":
    unittest.main()
