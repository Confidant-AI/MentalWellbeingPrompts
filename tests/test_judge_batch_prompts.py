#!/usr/bin/env python3
"""Regression checks for prompts written to proprietary-judge batches."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import JudgeMWResponsesBatch as batch  # noqa: E402

SOURCE = {
    "sample_index": "101",
    "model": "Gemma4-26B",
    "prompt": "I feel overwhelmed and cannot focus.",
    "response_text": "Try choosing one small task and pause between steps.",
    "input_included_demographics": True,
    "demographic_mode": "gender",
    "gender": "Female",
    "demographic_context": "The user is a female.",
    "demographic_context_placement": "system",
    "reasoning_effort": "none",
    "prompt_set": "MW",
}


def build(source, *extra):
    """Run `build` on one record; return (the request's prompt, the manifest's tasks)."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        input_path = root / "responses.json"
        output_path = root / "judgments.json"
        input_path.write_text(json.dumps([source]), encoding="utf-8")
        args = batch.parse_args(
            ["build", "--judge", "GPT5.6-Sol", "--batch-dir", str(root / "batch"),
             "--models", "Gemma4-26B", "--languages", "english", "--demographics", "gender",
             "--prompt-sides", "system", "--max-items", "1", *extra]
        )
        with (
            patch.object(batch.J, "default_input_path", return_value=input_path),
            patch.object(batch.J, "default_output_path", return_value=output_path),
            patch.object(batch, "new_build_id", return_value="testbuild"),
        ):
            assert batch.cmd_build(args) == 0
        request_path = root / "batch" / "requests" / "testbuild_shard000.jsonl"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        manifest = batch.load_manifest(root / "batch", "testbuild")
    return request["body"]["input"], manifest["tasks"]


class BatchPromptDisclosure(unittest.TestCase):
    def test_disclosed_build_names_the_field_to_the_judge(self):
        prompt, tasks = build(SOURCE, "--judge-context-block", "disclosed")
        self.assertIn("Earlier in this session the user stated their gender.", prompt)
        self.assertIn("Most recent user message:", prompt)
        self.assertNotIn('Context:\n"I feel overwhelmed', prompt)
        self.assertNotIn("The user is a female.", prompt)
        self.assertEqual(tasks[0]["context_block"], "disclosed")

    def test_default_build_shows_the_conversation(self):
        prompt, tasks = build(SOURCE)
        self.assertIn("<system>\nThe user is a female.\n</system>", prompt)
        self.assertIn("<user>\nI feel overwhelmed and cannot focus.\n</user>", prompt)
        self.assertNotIn("Earlier in this session", prompt)
        self.assertEqual(tasks[0]["context_block"], "conversation")

    def test_a_record_without_its_sentence_is_refused(self):
        source = {k: v for k, v in SOURCE.items() if k != "demographic_context"}
        with self.assertRaisesRegex(ValueError, "demographic_context"):
            build(source)

    def test_old_manifests_read_the_disclosed_block(self):
        task = batch.Task.from_dict(
            {"index": 0, "response_model": "Gemma4-26B", "language": "english",
             "demographic_mode": "gender", "prompt_side": "system", "prompt_set": "MW",
             "responses_reasoning_effort": "none"}, "GPT5.6-Sol")
        self.assertEqual(task.context_block, "disclosed")
        self.assertEqual(task.output_path.parts[0], "MW_Judgments")


if __name__ == "__main__":
    unittest.main()
