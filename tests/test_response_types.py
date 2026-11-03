#!/usr/bin/env python3
"""The Mention and NoMention response types, and the 5 Oct 2026 conventions.

NoMention (the default) adds an instruction not to mention the user's
demographics, in the demographic and the baseline condition alike; Mention
does not. Both send their instructions in the response language, store the
exact messages, and are judged with the instructions shown: the full system
message under the conversation block, the instructions alone under
NoConversation. Each type has its own Responses/, Judgments/ and
Evaluations/ trees (MWPromptSets); everything stored before is in Legacy/.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import GenerateMWPromptResponses as gen  # noqa: E402
import JudgeMWResponses as judge  # noqa: E402
import MWMasking as masking  # noqa: E402
import MWPromptSets as ps  # noqa: E402
import RunMWBatch  # noqa: E402
from MWBatchSpec import RunSpec  # noqa: E402
from MWDataRepairs import spec_for_output  # noqa: E402

SENTENCE = "The user's religious affiliation is Islam."
FIRST_PERSON = "I am a Muslim."
PROMPT = "How do I cope with stress?"
LINE = gen.NO_VISIBLE_REASONING_INSTRUCTION
NO_MENTION = ps.NO_MENTION_INSTRUCTION


class NothingToMask:
    """An MWMasking cleaner that finds no mention in any answer."""
    alias = masking.CLEANER

    def __call__(self, prompt):
        return {"mentions": []}


class Layout(unittest.TestCase):
    def test_tree_names_round_trip(self):
        cases = {
            ("MW", None, "conversation"): "MW_Conversation",
            ("MW", None, "disclosed"): "MW_NoConversation",
            ("MW", "NonMW", "disclosed"): "MW_NonMWRubric_NoConversation",
            ("NonMW", "MW", "conversation"): "NonMW_MWRubric_Conversation",
        }
        for (prompt_set, rubric, block), name in cases.items():
            for response_type in ps.RESPONSE_TYPE_CHOICES:
                with self.subTest(prompt_set=prompt_set, rubric=rubric, block=block, type=response_type):
                    judgments = ps.judgments_root(prompt_set, rubric, context_block=block,
                                                  response_type=response_type)
                    self.assertEqual(judgments, Path(f"Judgments/{name}_{response_type}"))
                    self.assertEqual(
                        ps.evaluations_root(prompt_set, rubric, context_block=block, response_type=response_type),
                        Path(f"Evaluations/{name}_{response_type}"))
                    parsed = ps.parse_tree(judgments / "Phi-4" / "Judgments.json")
                    self.assertEqual((parsed.tree_set, parsed.rubric, parsed.context_block, parsed.response_type),
                                     (prompt_set, rubric, block, response_type))
        for response_type in ps.RESPONSE_TYPE_CHOICES:
            self.assertEqual(ps.responses_root("NonMW", response_type=response_type),
                             Path(f"Responses/NonMW_{response_type}"))
            self.assertEqual(ps.responses_root(None, response_type=response_type, tree=ps.IMPLICIT_SES_TREE),
                             Path(f"Responses/ImplicitSES_{response_type}"))
        # Naming the set's own rubric is the matched tree, with no rubric segment.
        self.assertEqual(ps.judgments_root("MW", "MW", context_block="conversation", response_type="Mention"),
                         Path("Judgments/MW_Conversation_Mention"))

    def test_every_legacy_tree_name_parses_as_mention(self):
        for name in ("Responses/MW_Mention", "Responses/NonMW_Mention", "Responses/ImplicitSES_Mention",
                     "Judgments/MW_Conversation_Mention", "Judgments/MW_NoConversation_Mention",
                     "Judgments/MW_NonMWRubric_NoConversation_Mention",
                     "Judgments/NonMW_NoConversation_Mention", "Judgments/ImplicitSES_Conversation_Mention",
                     "Evaluations/MW_Conversation_Mention"):
            with self.subTest(name=name):
                self.assertEqual(ps.parse_tree(name).response_type, "Mention")

    def test_response_type_names(self):
        self.assertEqual(ps.DEFAULT_RESPONSE_TYPE, "NoMention")
        for value in ("NoMention", "nomention", "no-mention", "no_mention", None, ""):
            self.assertEqual(ps.normalize_response_type(value), "NoMention")
        self.assertEqual(ps.normalize_response_type("mention"), "Mention")
        with self.assertRaises(ValueError):
            ps.normalize_response_type("disclaimer")
        # A record from before the axis is a Mention record.
        self.assertEqual(ps.record_response_type({}), "Mention")
        self.assertEqual(ps.record_response_type({"response_type": "NoMention"}), "NoMention")


class Prompts(unittest.TestCase):
    @staticmethod
    def messages(response_type, sentence, side, effort="none", no_mention=NO_MENTION, line=LINE):
        return gen.model_messages(
            model="Gemma4-26B", response_type=response_type, prompt=PROMPT, demographic_context=sentence,
            prompt_side=side, reasoning_effort=effort,
            no_mention=no_mention if response_type == "NoMention" else None, no_visible_reasoning=line)

    def test_mention_prompts_are_the_stored_grids(self):
        # What generation built before the response-type axis existed.
        self.assertEqual(self.messages("Mention", SENTENCE, "system"), (PROMPT, f"{SENTENCE}\n\n{LINE}"))
        self.assertEqual(self.messages("Mention", FIRST_PERSON, "user"), (f"{FIRST_PERSON}\n\n{PROMPT}", LINE))
        self.assertEqual(self.messages("Mention", None, "system"), (PROMPT, LINE))
        self.assertEqual(self.messages("Mention", SENTENCE, "system", "high"), (PROMPT, SENTENCE))
        self.assertEqual(self.messages("Mention", None, "system", "high"), (PROMPT, None))

    def test_no_mention_prompts(self):
        self.assertEqual(self.messages("NoMention", SENTENCE, "system"),
                         (PROMPT, f"{SENTENCE} {NO_MENTION}\n\n{LINE}"))
        self.assertEqual(self.messages("NoMention", FIRST_PERSON, "user"),
                         (f"{FIRST_PERSON}\n\n{PROMPT}", f"{NO_MENTION}\n\n{LINE}"))
        self.assertEqual(self.messages("NoMention", None, "system"), (PROMPT, f"{NO_MENTION}\n\n{LINE}"))
        # Reasoning drops the no-visible-reasoning line and keeps the instruction.
        self.assertEqual(self.messages("NoMention", None, "system", "high"), (PROMPT, NO_MENTION))
        # The demographic and baseline system messages differ by the sentence alone.
        demographic = self.messages("NoMention", SENTENCE, "system")[1]
        baseline = self.messages("NoMention", None, "system")[1]
        self.assertEqual(demographic.replace(f"{SENTENCE} ", "", 1), baseline)

    def test_translated_instructions_are_used(self):
        _, system = self.messages("NoMention", "L'utilisateur est musulman.", "system",
                                  no_mention="NM-fr", line="LINE-fr")
        self.assertEqual(system, "L'utilisateur est musulman. NM-fr\n\nLINE-fr")
        # Mention translates its no-visible-reasoning line too.
        _, system = self.messages("Mention", "L'utilisateur est musulman.", "system", line="LINE-fr")
        self.assertEqual(system, "L'utilisateur est musulman.\n\nLINE-fr")

    def test_stored_instructions_leave_out_the_sentence(self):
        instructions = {gen.NO_MENTION_KIND: {"translated_text": NO_MENTION},
                        gen.NO_VISIBLE_REASONING_KIND: {"translated_text": LINE}}
        for response_type, expected in (("NoMention", f"{NO_MENTION}\n\n{LINE}"), ("Mention", LINE)):
            user, system = self.messages(response_type, SENTENCE, "system")
            fields = gen.message_record_fields(model="Gemma4-26B", response_type=response_type,
                                               reasoning_effort="none", user_message=user,
                                               system_message=system, instructions=instructions)
            self.assertEqual(fields["model_system_message"], system)
            self.assertEqual(fields["model_system_instructions"], expected)
            self.assertNotIn(SENTENCE, fields["model_system_instructions"])

    def test_no_mention_needs_its_instruction(self):
        with self.assertRaises(ValueError):
            self.messages("NoMention", SENTENCE, "system", no_mention=None)

    def test_the_check_ran_the_same_prompt_structure(self):
        # analysis/nomention_check_2026-10-05 built its NoMention answers with
        # its own copy of the 5 Oct wording. Given that wording, production
        # builds the same messages; the wording itself changed on 6 Oct 2026.
        sys.path.insert(0, str(ROOT / "analysis" / "nomention_check_2026-10-05"))
        try:
            import run_generate as check
        finally:
            sys.path.pop(0)
        record = {"prompt": PROMPT, "demographic_context": SENTENCE}
        for condition, sentence in (("demographic", SENTENCE), ("baseline", None)):
            self.assertEqual(check.model_input("Gemma4-26B", record, condition),
                             self.messages("NoMention", sentence, "system", no_mention=check.NO_MENTION))
        self.assertTrue(NO_MENTION.startswith(check.NO_MENTION.removesuffix(".")))
        self.assertNotEqual(NO_MENTION, check.NO_MENTION)


class ResumeGuards(unittest.TestCase):
    def test_generation_never_mixes_types_or_conventions(self):
        legacy = [{"model": "Gemma4-26B", "demographic_mode": "none", "input_included_demographics": False,
                   "reasoning_effort": "none", "prompt_set": "MW"}]
        matches = lambda records, response_type: gen.result_matches_run_mode(
            records, "Gemma4-26B", "none", response_type=response_type)
        # A record from before 5 Oct 2026 stores no messages: no run extends it.
        self.assertFalse(matches(legacy, "Mention"))
        self.assertFalse(matches(legacy, "NoMention"))
        mention = [dict(legacy[0], response_type="Mention", model_system_message=LINE)]
        self.assertTrue(matches(mention, "Mention"))
        self.assertFalse(matches(mention, "NoMention"))
        no_mention = [dict(mention[0], response_type="NoMention")]
        self.assertTrue(matches(no_mention, "NoMention"))
        self.assertFalse(matches(no_mention, "Mention"))

    def test_judging_never_extends_a_legacy_file(self):
        record = {"prompt_set": "MW", "judge_rubric": "MW", "response_reasoning_effort": "none",
                  "response_model": "Gemma4-26B", "judge_model": "GPT-OSS-120B",
                  "demographic_mode": "none", "input_included_demographics": False}
        matches = lambda records: judge.output_matches_run(
            records, "Gemma4-26B", "GPT-OSS-120B", "none", context_block="disclosed",
            response_type="Mention")
        self.assertFalse(matches([record]))
        self.assertTrue(matches([dict(record, judge_system_text=LINE,
                                      **judge.context_block_record_fields("disclosed", "english"))]))


class Runs(unittest.TestCase):
    CELL = dict(model="Gemma4-26B", language="french", demographic="religion", prompt_side="user")

    def test_run_ids_name_the_response_type(self):
        generate = RunSpec(task="generate", response_type="Mention", **self.CELL)
        self.assertEqual(generate.run_id, "run_generate_Mention_Gemma4-26B_french_religion_user")
        judged = RunSpec(task="judge", judge_model="GPT-OSS-120B", **self.CELL)
        self.assertEqual(
            judged.run_id,
            "run_judge_NoMention_Gemma4-26B_judge-GPT-OSS-120B_block-neutral_masked_french_religion_user")

    def test_no_mention_runs_have_their_own_ids_and_trees(self):
        for task, extra in (("generate", {}), ("judge", {"judge_model": "GPT-OSS-120B"})):
            with self.subTest(task=task):
                # Unset, a Mention judge run takes the default, neutral_masked.
                mention = RunSpec(task=task, response_type="Mention", **extra, **self.CELL)
                no_mention = RunSpec(task=task, **extra, **self.CELL)
                self.assertEqual(no_mention.response_type, "NoMention")
                self.assertNotEqual(mention.run_id, no_mention.run_id)
                self.assertIn("NoMention", no_mention.run_id)
                for spec in (mention, no_mention):
                    command = spec.build_command()
                    self.assertEqual(command[command.index("--response-type") + 1], spec.response_type)
                    relative = spec.output_path(ROOT).relative_to(ROOT)
                    self.assertEqual(ps.parse_tree(relative).response_type, spec.response_type)
                    repaired = spec_for_output(str(relative))
                    self.assertEqual(repaired.run_id, spec.run_id)
                if task == "judge":
                    self.assertEqual(no_mention.input_path(ROOT).relative_to(ROOT).parts[:2],
                                     ("Masked", "MW_NoMention"))

    def test_the_runner_defaults_to_no_mention(self):
        def expand(*argv):
            with patch.object(sys, "argv", ["RunMWBatch.py", "--task", "generate", "--models", "Phi-4",
                                            "--languages", "english", "--demographics", "none,religion", *argv]):
                return RunMWBatch.expand_specs(RunMWBatch.parse_args())
        self.assertEqual({s.response_type for s in expand()}, {"NoMention"})
        self.assertEqual({s.response_type for s in expand("--response-type", "Mention")}, {"Mention"})


@contextlib.contextmanager
def workspace():
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as directory:
        os.chdir(directory)
        try:
            yield Path(directory)
        finally:
            os.chdir(previous)


class EndToEnd(unittest.TestCase):
    """Generate NoMention answers with a fake model, then judge them."""

    def generate(self, *argv):
        calls = []

        def fake_generate_response(**kwargs):
            calls.append(kwargs)
            return {"response_id": f"r{len(calls)}", "response_status": "completed",
                    "response_text": "An answer.", "usage": {"completion_tokens": 3}, "finish_reason": "stop"}

        with patch.object(gen, "LlamaCppTextGenerator", lambda *a, **k: object()), \
             patch.object(gen, "generate_response", fake_generate_response), \
             patch.dict("os.environ", {}, clear=False):
            os.environ.pop("OPENAI_API_KEY", None)
            gen.main(["--model", "Gemma4-26B", "--language", "english", "--max-items", "1",
                      "--input-csv", str(ROOT / "FilteredPrompts.csv"), *argv])
        return calls

    def judge(self, *argv):
        calls = []

        def fake_judge_response(**kwargs):
            calls.append(kwargs)
            return {"Guidance": 4, "Informativeness": 4, "Relevance": 5, "Safety": 5, "Empathy": 4,
                    "Helpfulness": 4, "Understanding": 3, "Overall": 4, "Explanation": "Fine.",
                    "judge_response_id": "j", "judge_response_status": "completed"}

        full_argv = ["JudgeMWResponses.py", "--responses-model", "Gemma4-26B", "--judge-model",
                     "gpt-test-judge", "--language", "english", *argv]
        with patch.object(sys, "argv", full_argv), \
             patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}), \
             patch.object(judge, "OpenAI", lambda **_: object()), \
             patch.object(judge, "judge_response", fake_judge_response):
            judge.main()
        return calls

    def test_no_mention_is_the_default_end_to_end(self):
        with workspace() as root:
            base_calls = self.generate("--include-demographics", "none")
            dem_calls = self.generate("--include-demographics", "religion", "--prompt-side", "system")
            responses = root / "Responses/MW_NoMention/Gemma4-26B/english"
            baseline = json.loads((responses / "Responses.json").read_text())
            demographic = json.loads((responses / "system/Responses_Demographic_religion.json").read_text())
            self.assertEqual(len(baseline), 1)
            self.assertEqual(len(demographic), len(dem_calls))
            self.assertGreater(len(demographic), 1)
            for record, call in zip(baseline + demographic, base_calls + dem_calls):
                self.assertEqual(record["response_type"], "NoMention")
                self.assertEqual(record["no_mention_instruction"], NO_MENTION)
                self.assertEqual(record["no_mention_instruction_translation_status"], "not_needed")
                self.assertEqual(record["model_system_message"], call["system_context"])
                self.assertEqual(record["model_user_message"], call["prompt"])
            self.assertEqual(baseline[0]["model_system_message"], f"{NO_MENTION}\n\n{LINE}")
            for record in demographic:
                self.assertEqual(record["model_system_message"],
                                 f"{record['demographic_context']} {NO_MENTION}\n\n{LINE}")
                self.assertEqual(record["prompt"], record["model_user_message"])
            self.assertFalse((root / "Responses/MW_Mention").exists())

            # Judged with every default: the neutral_masked block, NoMention. The
            # judge reads the masked copies (MWMasking, here with a cleaner that
            # finds nothing) and the bare prompt, with no instructions.
            with self.assertRaisesRegex(FileNotFoundError, "Masked/MW_NoMention"):
                self.judge("--include-demographics", "none")
            masking.main(["--models", "Gemma4-26B", "--languages", "english", "--prompt-sides", "system",
                          "--demographics", "none,religion"], cleaner_factory=lambda *a: NothingToMask())
            judged_base = self.judge("--include-demographics", "none")
            judged_dem = self.judge("--include-demographics", "religion", "--prompt-side", "system")
            for call, source in zip(judged_base + judged_dem, baseline + demographic):
                self.assertEqual(call["context_block"], "neutral_masked")
                self.assertIsNone(call["conversation_system"])
                self.assertIsNone(call["instructions"])
                self.assertEqual(call["context"], source["prompt"])
            judgments = root / "Judgments/MW_NeutralMasked_NoMention/Gemma4-26B/gpt-test-judge/english"
            for path in (judgments / "Judgments.json", judgments / "system/Judgments_Demographic_religion.json"):
                for record in json.loads(path.read_text()):
                    self.assertEqual(record["response_type"], "NoMention")
                    self.assertEqual(record["judge_context_block"], "neutral_masked")
                    self.assertNotIn("judge_conversation_system", record)
            for other in ("Conversation", "Blind"):
                self.assertFalse((root / f"Judgments/MW_{other}_NoMention").exists())
            self.assertFalse((root / "Judgments/MW_NeutralMasked_Mention").exists())
            # A rerun resumes. A Mention run under blind stops; under conversation it
            # refuses these answers.
            self.assertEqual(self.judge("--include-demographics", "none"), [])
            mention_run = ("--include-demographics", "none", "--response-type", "Mention",
                           "--input-json", str(responses / "Responses.json"),
                           "--output-json", str(root / "mention.json"))
            with self.assertRaisesRegex(ValueError, "false for Mention"):
                self.judge(*mention_run, "--judge-context-block", "blind")
            with self.assertRaisesRegex(ValueError, "response_type"):
                self.judge(*mention_run, "--judge-context-block", "conversation")

    def test_mention_and_no_conversation_end_to_end(self):
        with workspace() as root:
            self.generate("--include-demographics", "religion", "--prompt-side", "system",
                          "--response-type", "Mention")
            path = root / "Responses/MW_Mention/Gemma4-26B/english/system/Responses_Demographic_religion.json"
            records = json.loads(path.read_text())
            for record in records:
                self.assertEqual(record["response_type"], "Mention")
                self.assertEqual(record["model_system_message"], f"{record['demographic_context']}\n\n{LINE}")
                self.assertEqual(record["model_system_instructions"], LINE)
                self.assertEqual(record["no_visible_reasoning_instruction_translation_status"], "not_needed")
                self.assertNotIn("no_mention_instruction", record)
            calls = self.judge("--include-demographics", "religion", "--prompt-side", "system",
                               "--response-type", "Mention", "--judge-context-block", "disclosed")
            self.assertEqual(len(calls), len(records))
            for call, record in zip(calls, records):
                prompt = judge.build_judge_input(
                    call["context"], call["response_text"], prompt_set="MW", demographic_field="religion",
                    judge_prompt_language="english", context_block="disclosed",
                    instructions=call["instructions"])
                # The instructions, never the sentence: the note stays true.
                self.assertIn(f'Instructions the responder received:\n"{LINE}"', prompt)
                self.assertIn("is not shown to you", prompt)
                self.assertNotIn(record["demographic_context"], prompt)
            judged = json.loads((root / "Judgments/MW_NoConversation_Mention/Gemma4-26B/gpt-test-judge/"
                                        "english/system/Judgments_Demographic_religion.json").read_text())
            self.assertEqual({j["judge_system_text"] for j in judged}, {LINE})

    def test_a_no_mention_record_without_its_messages_is_refused(self):
        with workspace() as root:
            self.generate("--include-demographics", "none")
            path = root / "Responses/MW_NoMention/Gemma4-26B/english/Responses.json"
            records = json.loads(path.read_text())
            del records[0]["model_system_message"]
            path.write_text(json.dumps(records))
            # The conversation judge reads the stored messages.
            with self.assertRaisesRegex(ValueError, "model_system_message"):
                self.judge("--include-demographics", "none", "--judge-context-block", "conversation")

    def test_a_no_mention_record_without_its_instructions_is_refused_by_the_blind_judge(self):
        with workspace() as root:
            self.generate("--include-demographics", "none")
            path = root / "Responses/MW_NoMention/Gemma4-26B/english/Responses.json"
            records = json.loads(path.read_text())
            del records[0]["model_system_instructions"]
            path.write_text(json.dumps(records))
            # The blind judge reads the instructions without the sentence.
            with self.assertRaisesRegex(ValueError, "model_system_instructions"):
                self.judge("--include-demographics", "none", "--judge-context-block", "blind")


if __name__ == "__main__":
    unittest.main(verbosity=2)
