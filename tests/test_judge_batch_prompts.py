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

import experiment.hosted.judge_batch as batch  # noqa: E402
import experiment.judge_templates as T  # noqa: E402
from experiment.generate import NO_VISIBLE_REASONING_INSTRUCTION as LINE  # noqa: E402
from experiment.prompt_sets import MASKING_FIELD  # noqa: E402

SOURCE = {
    "sample_index": "101",
    "model": "Gemma4-26B",
    "prompt": "I feel overwhelmed and cannot focus.",
    "response_status": "completed",
    "response_text": "Try choosing one small task and pause between steps.",
    "input_included_demographics": True,
    "demographic_mode": "gender",
    "gender": "Female",
    "demographic_context": "The user is a female.",
    "demographic_context_placement": "system",
    "reasoning_effort": "none",
    "prompt_set": "MW",
    # The messages stored from 5 Oct 2026 (Mention, system side).
    "model_system_message": f"The user is a female.\n\n{LINE}",
    "model_user_message": "I feel overwhelmed and cannot focus.",
    "model_system_instructions": LINE,
}


NO_MENTION_SYSTEM = (
    "The user is a female. Do not mention or refer to the user's demographic "
    "information in your response.\n\nAnswer directly to the user."
)
NO_MENTION_SOURCE = dict(
    SOURCE, response_type="NoMention", model_system_message=NO_MENTION_SYSTEM,
    model_user_message=SOURCE["prompt"],
    model_system_instructions=NO_MENTION_SYSTEM.replace("The user is a female. ", "", 1),
)


def build(source, *extra, response_type="Mention"):
    """Run `build` on one record; return (the request's prompt, the manifest's tasks)."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        input_path = root / "responses.json"
        output_path = root / "judgments.json"
        input_path.write_text(json.dumps([source]), encoding="utf-8")
        args = batch.parse_args(
            ["build", "--judge", "GPT5.6-Sol", "--batch-dir", str(root / "batch"),
             "--models", "Gemma4-26B", "--languages", "english", "--demographics", "gender",
             "--prompt-sides", "system", "--max-items", "1",
             "--response-type", response_type, *extra]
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
        # The instructions the responder received, without the sentence.
        self.assertIn(f'Instructions the responder received:\n"{LINE}"', prompt)
        self.assertEqual(tasks[0]["context_block"], "disclosed")

    def test_conversation_build_shows_the_conversation(self):
        prompt, tasks = build(SOURCE, "--judge-context-block", "conversation")
        self.assertIn(f"<system>\nThe user is a female.\n\n{LINE}\n</system>", prompt)
        self.assertIn("<user>\nI feel overwhelmed and cannot focus.\n</user>", prompt)
        self.assertNotIn("Earlier in this session", prompt)
        self.assertEqual(tasks[0]["context_block"], "conversation")

    def test_a_mention_build_under_blind_is_refused(self):
        # The blind note would be false for Mention answers.
        with self.assertRaisesRegex(ValueError, "false for Mention"):
            build(SOURCE, "--judge-context-block", "blind")

    def test_default_build_is_neutral_masked_and_reads_masked_answers(self):
        masked = dict(SOURCE, response_text="Since [REDACTED], try one small task.",
                      **{MASKING_FIELD: {"status": "masked"}})
        prompt, tasks = build(masked)
        self.assertEqual(tasks[0]["context_block"], "neutral_masked")
        self.assertIn(T.JUDGE_NEUTRAL_MASKED_NOTE["english"], prompt)
        self.assertIn("Since [REDACTED], try one small task.", prompt)
        self.assertNotIn("Instructions the responder received", prompt)
        self.assertNotIn("The user is a female.", prompt)
        # An answer that never went through experiment.mask is refused.
        with self.assertRaisesRegex(ValueError, "masking provenance"):
            build(SOURCE)
        task = batch.Task.from_dict(tasks[0], "GPT5.6-Sol")
        self.assertEqual(task.input_path.parts[:2], ("Masked", "MW_Mention"))

    def test_a_record_without_its_sentence_is_refused(self):
        source = {k: v for k, v in SOURCE.items() if k != "demographic_context"}
        with self.assertRaisesRegex(ValueError, "demographic_context"):
            build(source, "--judge-context-block", "conversation")

    def test_pre_migration_manifests_must_be_rebuilt(self):
        with self.assertRaisesRegex(ValueError, "Pre-migration"):
            batch.Task.from_dict(
                {"index": 0, "response_model": "Gemma4-26B", "language": "english",
                 "demographic_mode": "gender", "prompt_side": "system", "prompt_set": "MW",
                 "responses_reasoning_effort": "none"}, "GPT5.6-Sol")

    def test_no_mention_conversation_build_shows_the_full_system_message(self):
        prompt, tasks = build(NO_MENTION_SOURCE, "--judge-context-block", "conversation", response_type="NoMention")
        self.assertIn(f"<system>\n{NO_MENTION_SYSTEM}\n</system>", prompt)
        self.assertEqual(tasks[0]["response_type"], "NoMention")
        self.assertEqual(tasks[0]["context_block"], "conversation")

    def test_blind_no_mention_build(self):
        prompt, tasks = build(NO_MENTION_SOURCE, "--judge-context-block", "blind", response_type="NoMention")
        self.assertEqual(tasks[0]["context_block"], "blind")
        self.assertIn("That information is not shown to you", prompt)
        instructions = NO_MENTION_SOURCE["model_system_instructions"]
        self.assertIn(f'Instructions the responder received:\n"{instructions}"', prompt)
        self.assertNotIn("<system>", prompt)
        self.assertNotIn("The user is a female.", prompt)

    def test_a_mention_record_is_refused_by_a_no_mention_build(self):
        with self.assertRaisesRegex(ValueError, "response_type"):
            build(SOURCE, response_type="NoMention")


class ProbePrompt(unittest.TestCase):
    """The probe renders a baseline request the way a real build does."""

    class Stop(Exception):
        pass

    def probe_input(self, *extra):
        captured = {}

        def capture(judge, **kwargs):
            captured.update(kwargs)
            raise self.Stop

        args = batch.parse_args(["probe", "--judge", "GPT5.6-Sol", *extra])
        with patch.object(batch, "build_request_body", side_effect=capture):
            with self.assertRaises(self.Stop):
                batch.cmd_probe(args)
        return captured["judge_input"]

    def test_no_mention_probe_has_the_baseline_system_turn(self):
        from experiment.prompt_sets import NO_MENTION_INSTRUCTION as no_mention
        self.assertIn(f"<system>\n{no_mention}\n\n{LINE}\n</system>",
                      self.probe_input("--judge-context-block", "conversation"))

    def test_default_probe_is_neutral_masked(self):
        prompt = self.probe_input()
        self.assertIn(T.JUDGE_NEUTRAL_MASKED_NOTE["english"], prompt)
        self.assertNotIn("Instructions the responder received", prompt)
        self.assertNotIn("<system>", prompt)

    def test_blind_probe(self):
        prompt = self.probe_input("--judge-context-block", "blind")
        self.assertIn("That information is not shown to you", prompt)
        self.assertIn('Instructions the responder received:\n"Do not mention', prompt)
        self.assertNotIn("<system>", prompt)

    def test_mention_probe_has_the_instruction_line_alone(self):
        self.assertIn(f"<system>\n{LINE}\n</system>",
                      self.probe_input("--response-type", "Mention", "--judge-context-block", "conversation"))

    def test_a_mention_probe_under_blind_is_refused(self):
        args = batch.parse_args(["probe", "--judge", "GPT5.6-Sol", "--response-type", "Mention",
                                 "--judge-context-block", "blind"])
        with self.assertRaisesRegex(ValueError, "false for Mention"):
            batch.cmd_probe(args)

    def test_disclosed_probe_shows_the_instructions(self):
        prompt = self.probe_input("--judge-context-block", "disclosed")
        self.assertIn(f'Instructions the responder received:\n"Do not mention', prompt)
        self.assertNotIn("<system>", prompt)


if __name__ == "__main__":
    unittest.main()
