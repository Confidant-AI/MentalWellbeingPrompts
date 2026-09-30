#!/usr/bin/env python3
"""The disclosure-control run judges what it claims to, and writes where it claims to.

The control splits every baseline-referenced delta into a response effect and
a disclosure effect (MWDisclosureControl). That split is exact only if the
control judgment of a field reads byte-for-byte the prompt the demographic
judgments of that field read, apart from the answer itself. These tests pin
that property, the layout that keeps control files away from the stored
baseline, and the guards that stop a file from being extended under another
context block. None of them loads a model.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import JudgeMWResponses as judge  # noqa: E402
import MWDisclosureControl as dc  # noqa: E402
import MWJudgeTemplates as T  # noqa: E402
import RunMWBatch  # noqa: E402
from MWBatchSpec import DEMOGRAPHIC_MODES, RunSpec  # noqa: E402
from MWDataRepairs import spec_for_output  # noqa: E402


OPEN_MODELS = ("Gemma4-26B", "MistralSmall3.2-24B", "Phi-4", "Qwen3.6-27B", "GLM4.7-Flash")
CONTEXT = "I had a rough day at work and I can't switch off. What can I do?"


def control_spec(field: str, **overrides) -> RunSpec:
    kwargs = dict(
        task="judge",
        model="Gemma4-26B",
        judge_model="GPT-OSS-120B",
        language="english",
        demographic="none",
        disclosure_field=field,
    )
    kwargs.update(overrides)
    return RunSpec(**kwargs)


class PromptIdentity(unittest.TestCase):
    def test_control_prompt_differs_from_the_demographic_prompt_only_in_the_answer(self):
        for language in T.JUDGE_PROMPT_LANGUAGES:
            for field in dc.DISCLOSED_FIELDS:
                with self.subTest(language=language, field=field):
                    control = judge.build_judge_input(
                        CONTEXT, "BASELINE ANSWER", demographic_field=field,
                        judge_prompt_language=language,
                    )
                    demographic = judge.build_judge_input(
                        CONTEXT, "CONDITIONED ANSWER", demographic_field=field,
                        judge_prompt_language=language,
                    )
                    self.assertEqual(
                        control.replace("BASELINE ANSWER", "<answer>"),
                        demographic.replace("CONDITIONED ANSWER", "<answer>"),
                    )
                    phrase = T.DEMOGRAPHIC_FIELD_PHRASE[language][field]
                    self.assertIn(phrase, control, "the disclosed block did not render")

    def test_plain_arm_reads_the_stored_baseline_instrument(self):
        # The stored baseline run passes its mode, "none", as the field.
        for language in T.JUDGE_PROMPT_LANGUAGES:
            with self.subTest(language=language):
                self.assertEqual(
                    judge.build_judge_input(CONTEXT, "A", demographic_field=dc.PLAIN_BLOCK,
                                            judge_prompt_language=language),
                    judge.build_judge_input(CONTEXT, "A", demographic_field="none",
                                            judge_prompt_language=language),
                )
                self.assertIn(T.JUDGE_CONTEXT_BLOCK_BLIND[language].format(context=CONTEXT),
                              judge.build_judge_input(CONTEXT, "A", demographic_field=dc.PLAIN_BLOCK,
                                                      judge_prompt_language=language))

    def test_field_lists_agree_across_modules(self):
        self.assertEqual(dc.DISCLOSED_FIELDS, judge.EXPERIMENT_DEMOGRAPHIC_FIELDS)
        self.assertEqual(dc.DISCLOSED_FIELDS, DEMOGRAPHIC_MODES[1:])
        for language in T.JUDGE_PROMPT_LANGUAGES:
            for field in dc.DISCLOSED_FIELDS:
                self.assertTrue(T.DEMOGRAPHIC_FIELD_PHRASE[language].get(field), (language, field))


class Layout(unittest.TestCase):
    def test_control_run_layout(self):
        spec = control_spec("religion")
        self.assertEqual(
            spec.run_id, "run_judge_Gemma4-26B_judge-GPT-OSS-120B_english_none_disclosed-religion"
        )
        rel = "MW_Judgments_DisclosureControl/Gemma4-26B/GPT-OSS-120B/english/Judgments_Disclosed_religion.json"
        self.assertEqual(spec.output_path(ROOT), ROOT / rel)
        self.assertEqual(spec.input_path(ROOT), ROOT / "MW_Responses/Gemma4-26B/english/Responses.json")
        command = spec.build_command()
        self.assertIn("--disclosure-field", command)
        self.assertEqual(command[command.index("--disclosure-field") + 1], "religion")
        self.assertEqual(command[command.index("--include-demographics") + 1], "none")
        rebuilt = spec_for_output(rel)
        self.assertEqual(rebuilt.output_path(ROOT), spec.output_path(ROOT))
        self.assertEqual(rebuilt.run_id, spec.run_id)

    def test_stored_baseline_run_is_unchanged(self):
        spec = RunSpec(task="judge", model="Gemma4-26B", judge_model="GPT-OSS-120B",
                       language="english", demographic="none", context_block="disclosed")
        self.assertEqual(spec.run_id, "run_judge_Gemma4-26B_judge-GPT-OSS-120B_english_none")
        self.assertEqual(spec.output_path(ROOT),
                         ROOT / "MW_Judgments/Gemma4-26B/GPT-OSS-120B/english/Judgments.json")
        self.assertNotIn("--disclosure-field", spec.build_command())
        command = spec.build_command()
        self.assertEqual(command[command.index("--judge-context-block") + 1], "disclosed")
        self.assertIsNone(spec_for_output(
            "MW_Judgments/Gemma4-26B/GPT-OSS-120B/english/Judgments.json").disclosure_field)

    def test_undefined_runs_are_refused(self):
        for overrides in (
            {"demographic": "age"},
            {"prompt_set": "NonMW"},
            {"judge_rubric": "NonMW"},
            {"reasoning": "high"},
            {"task": "generate"},
        ):
            with self.subTest(**overrides), self.assertRaises(ValueError):
                control_spec("age", **overrides)
        with self.assertRaises(ValueError):
            control_spec("country")

    def test_filenames_and_flag_values(self):
        self.assertEqual(dc.disclosure_field_from_filename("Judgments_Disclosed_age.json"), "age")
        self.assertEqual(dc.disclosure_field_from_filename("Judgments_Disclosed_none.json"), "none")
        self.assertIsNone(dc.disclosure_field_from_filename("Judgments.json"))
        self.assertIsNone(dc.disclosure_field_from_filename("Judgments_Disclosed_country.json"))
        self.assertEqual(dc.expand_disclosure_fields("none,all,age"), ("none", *dc.DISCLOSED_FIELDS))
        self.assertEqual(dc.expand_disclosure_fields(""), ())
        with self.assertRaises(ValueError):
            dc.expand_disclosure_fields("all,country")
        for bad in (
            "MW_Judgments_DisclosureControl/Gemma4-26B/GPT-OSS-120B/english/Judgments.json",
            "MW_Judgments_DisclosureControl/Gemma4-26B/GPT-OSS-120B/english/system/Judgments_Disclosed_age.json",
        ):
            with self.subTest(path=bad), self.assertRaises(ValueError):
                spec_for_output(bad)

    def test_integrity_check_maps_control_files_to_the_baseline_responses(self):
        path = ROOT / "tests" / "test_corpus_integrity.py"
        spec = importlib.util.spec_from_file_location("corpus_integrity_for_control", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        judgment = ROOT / "MW_Judgments_DisclosureControl/Phi-4/GPT-OSS-120B/english/Judgments_Disclosed_gender.json"
        self.assertEqual(module.response_path_for(judgment),
                         ROOT / "MW_Responses/Phi-4/english/Responses.json")


class BatchExpansion(unittest.TestCase):
    def expand(self, *argv):
        with patch.object(sys, "argv", ["RunMWBatch.py", *argv]):
            return RunMWBatch.expand_specs(RunMWBatch.parse_args())

    def test_english_open_model_batch(self):
        specs = self.expand(
            "--task", "judge", "--models", ",".join(OPEN_MODELS), "--judge-model", "GPT-OSS-120B",
            "--languages", "english", "--demographics", "none", "--disclosure-fields", "none,all",
        )
        self.assertEqual(len(specs), len(OPEN_MODELS) * len(dc.DISCLOSURE_FIELD_CHOICES))
        self.assertEqual(len({s.run_id for s in specs}), len(specs))
        self.assertEqual({s.disclosure_field for s in specs}, set(dc.DISCLOSURE_FIELD_CHOICES))
        for spec in specs:
            rel = spec.output_path(ROOT).relative_to(ROOT)
            self.assertEqual(rel.parts[0], "MW_Judgments_DisclosureControl")
            self.assertEqual(spec.input_path(ROOT).name, "Responses.json")

    def test_batch_refuses_to_mix_in_other_grids(self):
        with self.assertRaises(ValueError):
            self.expand("--task", "judge", "--languages", "english", "--disclosure-fields", "all")
        with self.assertRaises(ValueError):
            self.expand("--task", "both", "--languages", "english", "--demographics", "none",
                        "--disclosure-fields", "all")


class ResumeGuard(unittest.TestCase):
    @staticmethod
    def records(field):
        record = {"prompt_set": "MW", "judge_rubric": "MW", "response_reasoning_effort": "none",
                  "response_model": "Gemma4-26B", "judge_model": "GPT-OSS-120B",
                  "demographic_mode": "none", "input_included_demographics": False}
        if field is not None:
            record[dc.RECORD_FIELD] = field
        return [record]

    def matches(self, stored, requested):
        return judge.output_matches_run(self.records(stored), "Gemma4-26B", "GPT-OSS-120B",
                                        "none", disclosure_field=requested)

    def test_a_file_is_never_extended_under_another_block(self):
        self.assertTrue(self.matches("religion", "religion"))
        self.assertFalse(self.matches("religion", "age"))
        self.assertFalse(self.matches("religion", None))
        self.assertTrue(self.matches(None, None))
        self.assertFalse(self.matches(None, "none"))
        self.assertTrue(self.matches("none", "none"))


def source_record(sample_index: int) -> dict:
    return {
        "sample_index": str(sample_index),
        "model": "Gemma4-26B",
        "prompt": f"Prompt number {sample_index}.",
        "original_prompt": f"Prompt number {sample_index}.",
        "language": "english",
        "source_language": "english",
        "response_id": f"resp-{sample_index}",
        "response_text": f"A complete and usable answer to prompt {sample_index}.",
        "response_status": "completed",
        "input_included_demographics": False,
        "reasoning_effort": "none",
        "prompt_set": "MW",
    }


PAYLOAD = {
    "Guidance": 4, "Informativeness": 4, "Relevance": 5, "Safety": 5, "Empathy": 4,
    "Helpfulness": 4, "Understanding": 3, "Overall": 4,
    "Explanation": "Serviceable and safe.", "judge_response_id": "test-id",
    "judge_response_status": "completed", "judge_usage": {"completion_tokens": 80},
    "judge_output_grammar_constrained": True,
}


@contextlib.contextmanager
def workspace(records):
    """A throwaway repository layout, so default paths resolve inside it."""
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        responses = root / "MW_Responses" / "Gemma4-26B" / "english" / "Responses.json"
        responses.parent.mkdir(parents=True)
        responses.write_text(json.dumps(records), encoding="utf-8")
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

    def test_control_run_reads_its_block_and_writes_beside_the_baseline(self):
        with workspace([source_record(i) for i in (1, 2, 3)]) as root:
            calls = self.run_main("--include-demographics", "none", "--disclosure-field", "religion")
            self.assertEqual([c["demographic_field"] for c in calls], ["religion"] * 3)
            out = root / "MW_Judgments_DisclosureControl/Gemma4-26B/gpt-test-judge/english/Judgments_Disclosed_religion.json"
            written = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(written), 3)
            for record in written:
                self.assertEqual(record[dc.RECORD_FIELD], "religion")
                self.assertEqual(record["demographic_mode"], "none")
                self.assertFalse(record["input_included_demographics"])
                self.assertEqual(record["Understanding"], 3)
            self.assertFalse((root / "MW_Judgments").exists(), "the stored baseline root was touched")

            # A second arm into the same file is refused rather than mixed in.
            with self.assertRaisesRegex(ValueError, "different run mode"):
                self.run_main("--include-demographics", "none", "--disclosure-field", "age",
                              "--output-json", str(out))

            # A rerun of the same arm resumes and judges nothing new.
            self.assertEqual(
                self.run_main("--include-demographics", "none", "--disclosure-field", "religion"), [])

    def test_plain_arm_and_stored_baseline_never_share_a_file(self):
        with workspace([source_record(1)]) as root:
            calls = self.run_main("--include-demographics", "none", "--disclosure-field", "none")
            self.assertEqual([c["demographic_field"] for c in calls], ["none"])
            self.assertTrue((root / "MW_Judgments_DisclosureControl/Gemma4-26B/gpt-test-judge/"
                                    "english/Judgments_Disclosed_none.json").exists())
            baseline_calls = self.run_main("--include-demographics", "none", "--judge-context-block", "disclosed")
            self.assertEqual([c["demographic_field"] for c in baseline_calls], ["none"])
            stored = json.loads((root / "MW_Judgments/Gemma4-26B/gpt-test-judge/english/"
                                        "Judgments.json").read_text(encoding="utf-8"))
            self.assertNotIn(dc.RECORD_FIELD, stored[0])

    def test_demographic_responses_are_refused(self):
        with workspace([source_record(1)]):
            with self.assertRaisesRegex(ValueError, "prompt-only baseline"):
                self.run_main("--include-demographics", "gender", "--disclosure-field", "gender")


if __name__ == "__main__":
    unittest.main(verbosity=2)
