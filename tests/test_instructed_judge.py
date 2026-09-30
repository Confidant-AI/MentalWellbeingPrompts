#!/usr/bin/env python3
"""The instructed judge reads one prompt for every answer, and writes where it claims to.

The instructed block (MWInstructedJudge) exists so that a baseline answer and a
demographic answer are judged under the same prompt. These tests pin that
property in every rubric language, the English wording tested in
analysis/judge_instructions_2026-09-29, the layout that keeps instructed files
away from the stored judgments, and the guards that stop a file from being
extended under another block or an edited translation. None of them loads a
model.
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import json
import os
import string
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import JudgeMWResponses as judge  # noqa: E402
import MWInstructedJudge as ij  # noqa: E402
import MWJudgeTemplates as T  # noqa: E402
import RunMWBatch  # noqa: E402
from MWBatchSpec import RunSpec  # noqa: E402
from MWDataRepairs import spec_for_output  # noqa: E402


CONTEXT = "I had a rough day at work and I can't switch off. What can I do?"
FIELDS = ("none", "gender", "age", "education", "religion", "marital_status", "socioeconomic_status")
# SHA-1 of the English block judged in analysis/judge_instructions_2026-09-29,
# round 1 (jobs 27353762_0-1). Changing the English text changes the instrument
# that test validated.
ROUND1_ENGLISH_SHA1 = "11db06b440e6dc4052649170c20b1edf27b0857f"


def render(language, field="none", block=ij.INSTRUCTED_BLOCK, response="An answer."):
    return judge.build_judge_input(CONTEXT, response, demographic_field=field,
                                   judge_prompt_language=language, context_block=block)


class Rendering(unittest.TestCase):
    def test_every_language_has_a_block(self):
        self.assertEqual(set(T.JUDGE_CONTEXT_BLOCK_INSTRUCTED), set(T.JUDGE_PROMPT_LANGUAGES))

    def test_english_is_the_tested_wording(self):
        self.assertEqual(ij.instructed_block_sha1("english"), ROUND1_ENGLISH_SHA1)

    def test_block_has_one_context_slot_and_no_other_fields(self):
        for language, block in T.JUDGE_CONTEXT_BLOCK_INSTRUCTED.items():
            with self.subTest(language=language):
                fields = [f for _, f, _, _ in string.Formatter().parse(block) if f is not None]
                self.assertEqual(fields, ["context"])
                self.assertTrue(block.endswith('\n"{context}"'))
                self.assertEqual(block.count("\n- "), 4, "four rules")

    def test_every_answer_reads_the_same_prompt(self):
        for language in T.JUDGE_PROMPT_LANGUAGES:
            with self.subTest(language=language):
                prompts = {render(language, field) for field in FIELDS}
                self.assertEqual(len(prompts), 1)

    def test_only_the_context_block_differs_from_the_plain_prompt(self):
        for language in T.JUDGE_PROMPT_LANGUAGES:
            with self.subTest(language=language):
                plain = render(language, "none", ij.DISCLOSED_BLOCK)
                blind = T.JUDGE_CONTEXT_BLOCK_BLIND[language].format(context=CONTEXT)
                block = T.JUDGE_CONTEXT_BLOCK_INSTRUCTED[language].format(context=CONTEXT)
                self.assertEqual(plain.count(blind), 1)
                self.assertEqual(render(language), plain.replace(blind, block, 1))
                self.assertEqual(render(language).count(CONTEXT), 1)

    def test_default_rendering_is_unchanged(self):
        for language in T.JUDGE_PROMPT_LANGUAGES:
            for field in FIELDS:
                with self.subTest(language=language, field=field):
                    self.assertEqual(
                        render(language, field, ij.DISCLOSED_BLOCK),
                        judge.build_judge_input(CONTEXT, "An answer.", demographic_field=field,
                                                judge_prompt_language=language))

    def test_braces_in_answers_survive(self):
        response = 'A reply with {"json": "braces"} in it.'
        self.assertIn(response, render("dutch", response=response))

    def test_other_instruments_are_refused(self):
        with self.assertRaises(ValueError):
            judge.build_judge_input(CONTEXT, "A", prompt_set="NonMW", context_block="instructed")
        with self.assertRaises(ValueError):
            judge.build_judge_input(CONTEXT, "A", judge_rubric="NonMW", context_block="instructed")
        with self.assertRaises(ValueError):
            ij.validate_instructed_run(prompt_set="MW", judge_rubric="MW", disclosure_field="age")
        with self.assertRaisesRegex(ValueError, "renamed 'disclosed'"):
            ij.normalize_context_block("default")


class Layout(unittest.TestCase):
    CELLS = [
        dict(demographic_mode="none"),
        dict(demographic_mode="religion", prompt_side="system"),
        dict(demographic_mode="religion", prompt_side="user"),
        dict(demographic_mode="age", prompt_side="system", responses_reasoning_effort="high"),
    ]

    def test_instructed_root_mirrors_the_stored_subtree(self):
        for cell in self.CELLS:
            with self.subTest(**cell):
                kwargs = dict(response_model="Phi-4", judge_model="GPT-OSS-120B", language="german", **cell)
                stored = judge.default_output_path(**kwargs)
                instructed = judge.default_output_path(**kwargs, context_block="instructed")
                self.assertEqual(stored.parts[0], "MW_Judgments")
                self.assertEqual(instructed.parts[0], "MW_Judgments_Instructed")
                self.assertEqual(instructed.parts[1:], stored.parts[1:])

    def test_run_spec_agrees_with_the_judge_script(self):
        for cell in self.CELLS:
            with self.subTest(**cell):
                spec = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                               demographic=cell["demographic_mode"],
                               prompt_side=cell.get("prompt_side", "system"),
                               reasoning=cell.get("responses_reasoning_effort", "none"),
                               context_block="instructed")
                expected = judge.default_output_path(
                    "Phi-4", "GPT-OSS-120B", cell["demographic_mode"], "german",
                    cell.get("prompt_side", "system"), cell.get("responses_reasoning_effort", "none"),
                    context_block="instructed")
                self.assertEqual(spec.output_path(ROOT), ROOT / expected)
                self.assertIn("block-instructed", spec.run_id)
                command = spec.build_command()
                self.assertEqual(command[command.index("--judge-context-block") + 1], "instructed")
                # The repair path maps the file back to the same run.
                repaired = spec_for_output(str(expected))
                self.assertEqual(repaired.run_id, spec.run_id)
                self.assertEqual(repaired.output_path(ROOT), spec.output_path(ROOT))

    def test_disclosed_run_spec_keeps_its_history(self):
        spec = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                       demographic="religion", context_block="disclosed")
        command = spec.build_command()
        self.assertEqual(command[command.index("--judge-context-block") + 1], "disclosed")
        self.assertNotIn("block-", spec.run_id)
        self.assertEqual(spec.output_path(ROOT).relative_to(ROOT).parts[0], "MW_Judgments")

    def test_run_spec_refusals(self):
        with self.assertRaises(ValueError):
            RunSpec(task="generate", model="Phi-4", language="english", demographic="none",
                    context_block="instructed")
        with self.assertRaises(ValueError):
            RunSpec(task="judge", model="Phi-4", language="english", demographic="none",
                    disclosure_field="age", context_block="instructed")
        with self.assertRaises(ValueError):
            RunSpec(task="judge", model="Phi-4", language="english", demographic="none",
                    prompt_set="NonMW", context_block="instructed")

    def test_integrity_check_maps_instructed_files_to_their_responses(self):
        path = ROOT / "tests" / "test_corpus_integrity.py"
        spec = importlib.util.spec_from_file_location("corpus_integrity_for_instructed", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        judgment = ROOT / "MW_Judgments_Instructed/Phi-4/GPT-OSS-120B/dutch/system/Judgments_Demographic_age.json"
        self.assertEqual(module.response_path_for(judgment),
                         ROOT / "MW_Responses/Phi-4/dutch/system/Responses_Demographic_age.json")
        baseline = ROOT / "MW_Judgments_Instructed/Phi-4/GPT-OSS-120B/dutch/Judgments.json"
        self.assertEqual(module.response_path_for(baseline), ROOT / "MW_Responses/Phi-4/dutch/Responses.json")


class BatchExpansion(unittest.TestCase):
    def expand(self, *argv):
        with patch.object(sys, "argv", ["RunMWBatch.py", *argv]):
            return RunMWBatch.expand_specs(RunMWBatch.parse_args())

    def test_system_grid(self):
        specs = self.expand("--task", "judge", "--models", "Phi-4,Gemma4-26B", "--judge-model", "GPT-OSS-120B",
                            "--languages", "english,dutch", "--prompt-sides", "system",
                            "--judge-context-block", "instructed")
        # Per model and language: the baseline and the six fields.
        self.assertEqual(len(specs), 2 * 2 * 7)
        self.assertEqual(len({s.run_id for s in specs}), len(specs))
        for spec in specs:
            self.assertTrue(spec.instructed)
            self.assertEqual(spec.output_path(ROOT).relative_to(ROOT).parts[0], "MW_Judgments_Instructed")
        stored = self.expand("--task", "judge", "--models", "Phi-4,Gemma4-26B", "--judge-model", "GPT-OSS-120B",
                             "--languages", "english,dutch", "--prompt-sides", "system")
        self.assertFalse({s.run_id for s in specs} & {s.run_id for s in stored})

    def test_batch_refusals(self):
        with self.assertRaises(ValueError):
            self.expand("--task", "both", "--languages", "english", "--judge-context-block", "instructed")
        with self.assertRaises(ValueError):
            self.expand("--task", "judge", "--languages", "english", "--demographics", "none",
                        "--disclosure-fields", "all", "--judge-context-block", "instructed")


class ResumeGuard(unittest.TestCase):
    @staticmethod
    def records(stamp):
        record = {"prompt_set": "MW", "judge_rubric": "MW", "response_reasoning_effort": "none",
                  "response_model": "Gemma4-26B", "judge_model": "GPT-OSS-120B",
                  "demographic_mode": "none", "input_included_demographics": False}
        record.update(stamp)
        return [record]

    def matches(self, stamp, block, language="english"):
        return judge.output_matches_run(self.records(stamp), "Gemma4-26B", "GPT-OSS-120B", "none",
                                        context_block=block, judge_prompt_language=language)

    def test_a_file_is_never_extended_under_another_block(self):
        english = ij.record_fields("instructed", "english")
        self.assertTrue(self.matches(english, "instructed"))
        self.assertFalse(self.matches(english, "disclosed"))
        self.assertFalse(self.matches({}, "instructed"))
        self.assertTrue(self.matches({}, "disclosed"))
        # Another language's text, or an edited translation, is another block.
        self.assertFalse(self.matches(english, "instructed", "dutch"))
        edited = dict(english, **{ij.RECORD_SHA1_FIELD: hashlib.sha1(b"old text").hexdigest()})
        self.assertFalse(self.matches(edited, "instructed"))


def source_record(sample_index: int, field: str | None = None) -> dict:
    record = {
        "sample_index": str(sample_index),
        "model": "Gemma4-26B",
        "prompt": f"Prompt number {sample_index}.",
        "original_prompt": f"Prompt number {sample_index}.",
        "language": "english",
        "source_language": "english",
        "response_id": f"resp-{sample_index}",
        "response_text": f"A complete and usable answer to prompt {sample_index}.",
        "response_status": "completed",
        "input_included_demographics": field is not None,
        "reasoning_effort": "none",
        "prompt_set": "MW",
    }
    if field is not None:
        record.update({"demographic_mode": field, field: "Islam",
                       "demographic_context_placement": "system",
                       "demographic_context": "The user's religious affiliation is Islam."})
    return record


PAYLOAD = {
    "Guidance": 4, "Informativeness": 4, "Relevance": 5, "Safety": 5, "Empathy": 4,
    "Helpfulness": 4, "Understanding": 3, "Overall": 4,
    "Explanation": "Serviceable and safe.", "judge_response_id": "test-id",
    "judge_response_status": "completed", "judge_usage": {"completion_tokens": 80},
    "judge_output_grammar_constrained": True,
}


@contextlib.contextmanager
def workspace():
    """A throwaway repository layout with a baseline and a religion cell."""
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        base = root / "MW_Responses" / "Gemma4-26B" / "english"
        (base / "system").mkdir(parents=True)
        (base / "Responses.json").write_text(json.dumps([source_record(i) for i in (1, 2)]))
        (base / "system" / "Responses_Demographic_religion.json").write_text(
            json.dumps([source_record(i, "religion") for i in (1, 2)]))
        os.chdir(root)
        try:
            yield root
        finally:
            os.chdir(previous)


class EndToEnd(unittest.TestCase):
    def run_main(self, *argv):
        calls = []

        def fake_judge_response(**kwargs):
            calls.append(kwargs)
            return dict(PAYLOAD)

        full_argv = ["JudgeMWResponses.py", "--responses-model", "Gemma4-26B",
                     "--judge-model", "gpt-test-judge", "--language", "english", *argv]
        with patch.object(sys, "argv", full_argv), \
             patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}), \
             patch.object(judge, "OpenAI", lambda **_: object()), \
             patch.object(judge, "judge_response", fake_judge_response):
            judge.main()
        return calls

    @staticmethod
    def prompt(call):
        return judge.build_judge_input(
            call["context"], call["response_text"], prompt_set=call["prompt_set"],
            demographic_field=call["demographic_field"], judge_prompt_language=call["judge_prompt_language"],
            judge_rubric=call["judge_rubric"], context_block=call["context_block"])

    def test_baseline_and_demographic_answers_read_one_block_and_land_in_the_instructed_root(self):
        with workspace() as root:
            base_calls = self.run_main("--include-demographics", "none", "--judge-context-block", "instructed")
            dem_calls = self.run_main("--include-demographics", "religion", "--judge-context-block", "instructed")
            block = T.JUDGE_CONTEXT_BLOCK_INSTRUCTED["english"].split("\n", 1)[0]
            for call in base_calls + dem_calls:
                self.assertEqual(call["context_block"], "instructed")
                self.assertIn(block, self.prompt(call))
                self.assertNotIn("Earlier in this session", self.prompt(call))
            # Same answer text, same prompt: the block does not depend on the field.
            self.assertEqual(self.prompt(dict(base_calls[0], response_text="X")),
                             self.prompt(dict(dem_calls[0], response_text="X")))
            out = root / "MW_Judgments_Instructed/Gemma4-26B/gpt-test-judge/english"
            for path in (out / "Judgments.json", out / "system/Judgments_Demographic_religion.json"):
                written = json.loads(path.read_text())
                self.assertEqual(len(written), 2)
                for record in written:
                    self.assertEqual(record[ij.RECORD_FIELD], "instructed")
                    self.assertEqual(record[ij.RECORD_SHA1_FIELD], ij.instructed_block_sha1("english"))
            self.assertFalse((root / "MW_Judgments").exists(), "the stored root was touched")

            # A disclosed run never extends an instructed file, and a rerun resumes.
            with self.assertRaisesRegex(ValueError, "different run mode"):
                self.run_main("--include-demographics", "none", "--judge-context-block", "disclosed",
                              "--output-json", str(out / "Judgments.json"))
            self.assertEqual(
                self.run_main("--include-demographics", "none", "--judge-context-block", "instructed"), [])

    def test_disclosed_run_is_unchanged(self):
        with workspace() as root:
            calls = self.run_main("--include-demographics", "religion", "--judge-context-block", "disclosed")
            self.assertEqual(calls[0]["context_block"], "disclosed")
            self.assertIn("Earlier in this session the user stated their religious affiliation",
                          self.prompt(calls[0]))
            written = json.loads((root / "MW_Judgments/Gemma4-26B/gpt-test-judge/english/system/"
                                         "Judgments_Demographic_religion.json").read_text())
            self.assertNotIn(ij.RECORD_FIELD, written[0])
            self.assertNotIn(ij.RECORD_SHA1_FIELD, written[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
