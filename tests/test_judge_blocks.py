"""Regression coverage for the retained blocks and removal of instructed."""
import unittest
import sys
from pathlib import Path
from unittest.mock import patch

import experiment.judge as judge
import experiment.hosted.judge_batch as batch
import experiment.judge_blocks as blocks
import experiment.prompt_sets as sets
import experiment.judge_templates as templates
import experiment.run_grid as runner
from experiment.grid_spec import RunSpec


class JudgeBlocks(unittest.TestCase):
    def test_only_retained_blocks_are_accepted(self):
        self.assertEqual(blocks.CONTEXT_BLOCK_CHOICES, ("conversation", "disclosed", "blind", "neutral_masked"))
        for block in blocks.CONTEXT_BLOCK_CHOICES:
            for corpus in sets.PROMPT_SET_CHOICES:
                for rubric in ("match", *sets.PROMPT_SET_CHOICES):
                    blocks.validate_block_run(block, prompt_set=corpus, judge_rubric=rubric)
        with self.assertRaisesRegex(ValueError, "removed"):
            blocks.resolve_context_block("instructed")
        with self.assertRaisesRegex(ValueError, "removed"):
            RunSpec(task="judge", model="Phi-4", language="english", demographic="none",
                    context_block="instructed")

    def test_neutral_masked_is_the_default_and_blind_refuses_mention_answers(self):
        # The user's call of 3 Nov 2026: neutral_masked is the default (blind was,
        # from 15 Oct 2026). A blind run on Mention answers stops (its note says
        # the responder was told not to mention the demographic, which Mention
        # responders never were).
        self.assertEqual(blocks.DEFAULT_CONTEXT_BLOCK, blocks.NEUTRAL_MASKED_BLOCK)
        self.assertEqual(blocks.resolve_context_block(None), "neutral_masked")
        sets.check_block_response_type("blind", "NoMention")
        sets.check_block_response_type("blind", None)        # unset is NoMention
        for block in ("conversation", "disclosed"):
            sets.check_block_response_type(block, "Mention")
        refused = "false for Mention"
        with self.assertRaisesRegex(ValueError, refused):
            sets.check_block_response_type("blind", "Mention")
        for root in (sets.judgments_root, sets.evaluations_root):
            with self.assertRaisesRegex(ValueError, refused):
                root("MW", context_block="blind", response_type="Mention")
            self.assertEqual(root("MW", context_block="blind", response_type="NoMention").name,
                             "MW_Blind_NoMention")
        # A record with no response_type is a Mention answer.
        with self.assertRaisesRegex(ValueError, refused):
            judge.judge_view({"prompt": "p", "model_system_instructions": "x"}, "none", "blind")
        with self.assertRaisesRegex(ValueError, refused):
            RunSpec(task="judge", model="Phi-4", language="english", demographic="none",
                    response_type="Mention", context_block="blind")
        # Unset, a Mention run takes the default, whose note holds for Mention answers.
        unset = RunSpec(task="judge", model="Phi-4", language="english", demographic="none",
                        response_type="Mention")
        self.assertEqual(unset.context_block, "neutral_masked")
        named = RunSpec(task="judge", model="Phi-4", language="english", demographic="none",
                        response_type="Mention", context_block="conversation")
        self.assertEqual(named.context_block, "conversation")

    def test_every_block_has_a_language_stamp(self):
        for block in blocks.CONTEXT_BLOCK_CHOICES:
            english = blocks.record_fields(block, "english")
            dutch = blocks.record_fields(block, "dutch")
            self.assertEqual(english[blocks.RECORD_FIELD], block)
            self.assertNotEqual(english[blocks.RECORD_SHA1_FIELD], dutch[blocks.RECORD_SHA1_FIELD])

    def test_disclosed_layout_stays_separate(self):
        spec = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B",
                       language="german", demographic="religion", context_block="disclosed",
                       response_type="Mention")
        self.assertEqual(spec.output_path(Path(".")), Path(
            "Judgments/MW_NoConversation_Mention/Phi-4/GPT-OSS-120B/german/system/Judgments_Demographic_religion.json"))

    def test_matched_rubric_renders_in_every_block_and_language(self):
        for block in blocks.CONTEXT_BLOCK_CHOICES:
            for corpus in sets.PROMPT_SET_CHOICES:
                for language in templates.JUDGE_TEMPLATES:
                    with self.subTest(block=block, corpus=corpus, language=language):
                        args = dict(context="A user message.", response="An answer.",
                                    prompt_set=corpus, demographic_field="gender",
                                    judge_prompt_language=language, context_block=block,
                                    conversation_system="Responder instructions.",
                                    instructions="Responder instructions.")
                        self.assertEqual(judge.build_judge_input(**args, judge_rubric="match"),
                                         judge.build_judge_input(**args, judge_rubric=corpus))

    def test_blind_block_prompt_is_identical_in_every_arm(self):
        """The property the blind instrument rests on: the judge's prompt never
        names the field, so the baseline and all 21 categories read the same
        prompt and only the answer differs."""
        for language in templates.JUDGE_TEMPLATES:
            rendered = set()
            for field in (None, "gender", "age", "education", "religion",
                          "marital_status", "socioeconomic_status"):
                rendered.add(judge.build_judge_input(
                    context="A user message.", response="An answer.", prompt_set="MW",
                    demographic_field=field, judge_prompt_language=language,
                    context_block="blind", instructions="Responder instructions."))
            with self.subTest(language=language):
                self.assertEqual(len(rendered), 1)
                self.assertNotIn(templates.DEMOGRAPHIC_FIELD_PHRASE[language]["religion"],
                                 rendered.pop())

    def test_blind_stamp_tracks_every_fixed_component(self):
        old = blocks.record_fields("blind", "english")
        for component in (templates.JUDGE_INSTRUCTIONS_BLOCK, templates.JUDGE_BLIND_NOTE,
                          templates.JUDGE_CONTEXT_BLOCK_BLIND, templates.JUDGE_RESPONSE_BLOCK):
            with patch.dict(component, english=component["english"] + " revised"):
                self.assertNotEqual(old, blocks.record_fields("blind", "english"))
        self.assertEqual(old, blocks.record_fields("blind", "english"))
        self.assertNotEqual(old[blocks.RECORD_SHA1_FIELD],
                            blocks.record_fields("disclosed", "english")[blocks.RECORD_SHA1_FIELD])

    def test_blind_layout_stays_separate(self):
        spec = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B",
                       language="german", demographic="religion", context_block="blind",
                       response_type="NoMention")
        self.assertEqual(spec.output_path(Path(".")), Path(
            "Judgments/MW_Blind_NoMention/Phi-4/GPT-OSS-120B/german/system/Judgments_Demographic_religion.json"))

    def test_disclosed_stamp_tracks_every_fixed_component(self):
        old = blocks.record_fields("disclosed", "english")
        for component in (templates.JUDGE_INSTRUCTIONS_BLOCK, templates.JUDGE_CONTEXT_BLOCK_BLIND,
                          templates.JUDGE_CONTEXT_BLOCK_DISCLOSED, templates.JUDGE_RESPONSE_BLOCK):
            with patch.dict(component, english=component["english"] + " revised"):
                self.assertNotEqual(old, blocks.record_fields("disclosed", "english"))
        for field, phrase in templates.DEMOGRAPHIC_FIELD_PHRASE["english"].items():
            with self.subTest(field=field), patch.dict(
                templates.DEMOGRAPHIC_FIELD_PHRASE["english"], {field: phrase + " revised"}
            ):
                self.assertNotEqual(old, blocks.record_fields("disclosed", "english"))
        self.assertEqual(old, blocks.record_fields("disclosed", "english"))

    def test_an_edited_disclosed_phrase_refuses_resume_and_batch_ingestion(self):
        task = batch.Task(0, response_model="Phi-4", judge_alias="GPT5.6-Sol",
                          language="english", demographic_mode="none", prompt_side="system",
                          prompt_set="MW", responses_reasoning_effort="none",
                          response_type="NoMention", context_block="disclosed")
        data = task.to_dict()
        records = [dict(blocks.record_fields("disclosed", "english"),
                        judge_system_text="Responder instructions.", response_type="NoMention",
                        prompt_set="MW", judge_rubric="MW", response_model="Phi-4",
                        judge_model="GPT5.6-Sol", demographic_mode="none",
                        input_included_demographics=False)]
        args = (records, "Phi-4", "GPT5.6-Sol", "none")
        self.assertTrue(judge.output_matches_run(*args, context_block="disclosed"))
        with patch.dict(templates.DEMOGRAPHIC_FIELD_PHRASE["english"], gender="a revised phrase"):
            self.assertFalse(judge.output_matches_run(*args, context_block="disclosed"))
            with self.assertRaisesRegex(ValueError, "context text changed"):
                batch.Task.from_dict(data, "GPT5.6-Sol")

    def test_manifest_requires_explicit_instrument_axes(self):
        for block in blocks.CONTEXT_BLOCK_CHOICES:
            task = batch.Task(0, response_model="Phi-4", judge_alias="GPT5.6-Sol",
                              language="english", demographic_mode="none", prompt_side="system",
                              prompt_set="MW", responses_reasoning_effort="none",
                              response_type="NoMention", context_block=block)
            data = task.to_dict()
            self.assertEqual(batch.Task.from_dict(data, "GPT5.6-Sol").context_block, block)
            for axis in ("context_block", "response_type"):
                for value in (None, "", "   "):
                    with self.subTest(block=block, axis=axis, value=value):
                        with self.assertRaisesRegex(ValueError, "must name"):
                            batch.Task.from_dict(dict(data, **{axis: value}), "GPT5.6-Sol")
                missing = dict(data)
                del missing[axis]
                with self.assertRaisesRegex(ValueError, "must name|Pre-migration"):
                    batch.Task.from_dict(missing, "GPT5.6-Sol")

    def test_named_block_applies_to_judging_when_running_both_stages(self):
        for block in blocks.CONTEXT_BLOCK_CHOICES:
            with patch.object(sys, "argv", ["experiment/run_grid.py", "--task", "both", "--models", "Phi-4",
                                           "--judge-model", "GPT-OSS-120B", "--languages", "english",
                                           "--demographics", "none", "--judge-context-block", block]):
                specs = runner.expand_specs(runner.parse_args())
            self.assertEqual([spec.task for spec in specs], ["generate", "judge"])
            self.assertNotIn("--judge-context-block", specs[0].build_command())
            self.assertEqual(specs[1].context_block, block)
            command = specs[1].build_command()
            self.assertEqual(command[command.index("--judge-context-block") + 1], block)

    def test_generation_alone_refuses_either_judge_block(self):
        for block in blocks.CONTEXT_BLOCK_CHOICES:
            with patch.object(sys, "argv", ["experiment/run_grid.py", "--task", "generate",
                                           "--judge-context-block", block]):
                with self.assertRaisesRegex(ValueError, "needs --task judge or --task both"):
                    runner.expand_specs(runner.parse_args())

    def test_root_readers_accept_judgments_and_comparisons_only(self):
        for block in blocks.CONTEXT_BLOCK_CHOICES:
            for corpus in sets.PROMPT_SET_CHOICES:
                for rubric in sets.PROMPT_SET_CHOICES:
                    for layout in (sets.judgments_root, sets.evaluations_root):
                        root = layout(corpus, rubric, context_block=block, response_type="NoMention")
                        for path in (root, Path("Legacy") / root, Path("/tmp/experiment") / root):
                            self.assertEqual(blocks.block_of_root(path), block)
                            self.assertEqual(blocks.rubric_of_root(path), None if corpus == rubric else rubric)
        for reader in (blocks.block_of_root, blocks.rubric_of_root):
            with self.assertRaisesRegex(ValueError, "not a judgments or comparison tree"):
                reader("Responses/MW_NoMention")

    def test_disclosed_runs_validate_the_rubric_too(self):
        with self.assertRaisesRegex(ValueError, "Unsupported prompt set"):
            RunSpec(task="judge", model="Phi-4", language="english", demographic="none",
                    context_block="disclosed", judge_rubric="missing")


if __name__ == "__main__":
    unittest.main()
