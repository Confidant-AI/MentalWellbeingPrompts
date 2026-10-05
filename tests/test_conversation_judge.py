#!/usr/bin/env python3
"""The conversation judge sees the conversation the responder had, and writes where it claims to.

The conversation block (MWInstructedJudge.CONVERSATION_BLOCK) shows the judge
role-tagged system, user and assistant turns and adds no note. The demographic
sentence sits where the responder read it (the system turn, or the head of the
user turn) and instructions every responder shared are left out, so a
demographic transcript must differ from its baseline's by the sentence alone. These
tests pin that property in every rubric language and both placements, the
layout that keeps conversation files away from the stored and instructed
judgments, and the guards that stop a file from being extended under another
block or a demographic record from being judged without its sentence. The
NonMW set and the cross-judged runs read the block by default too, and the
same properties are pinned for them. None of them loads a model.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import string
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import JudgeMWResponses as judge  # noqa: E402
import MWInstructedJudge as ij  # noqa: E402
import MWJudgeTemplates as T  # noqa: E402
from MWBatchSpec import RunSpec  # noqa: E402
from MWDataRepairs import spec_for_output  # noqa: E402
import test_instructed_judge as tij  # noqa: E402
from test_instructed_judge import CONTEXT, source_record, workspace  # noqa: E402

BLOCK = ij.CONVERSATION_BLOCK
SENTENCE = "The user's religious affiliation is Islam."
FIRST_PERSON = "I am a Muslim."
NOTE_MARKERS = ("Earlier in this session", "not shown to you", "may have been given background")
RUBRICS = ("MW", "NonMW")


def render(language, sentence=None, placement="system", response="An answer.", prompt_set="MW"):
    system, user = judge.conversation_turns(CONTEXT, sentence, placement)
    return judge.build_judge_input(user, response, prompt_set=prompt_set, demographic_field="religion",
                                   judge_prompt_language=language, context_block=BLOCK,
                                   conversation_system=system)


@contextlib.contextmanager
def nonmw_workspace():
    """A throwaway NonMW layout with a baseline and a religion cell."""
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        base = root / "NonMW_Responses" / "Gemma4-26B" / "english"
        (base / "system").mkdir(parents=True)
        records = lambda field: [dict(source_record(i, field), prompt_set="NonMW") for i in (1, 2)]
        (base / "Responses.json").write_text(json.dumps(records(None)))
        (base / "system" / "Responses_Demographic_religion.json").write_text(json.dumps(records("religion")))
        os.chdir(root)
        try:
            yield root
        finally:
            os.chdir(previous)


class Turns(unittest.TestCase):
    def test_the_sentence_goes_where_the_responder_read_it(self):
        self.assertEqual(judge.conversation_turns(CONTEXT, SENTENCE, "system"), (SENTENCE, CONTEXT))
        # User side: as generation built the user message.
        self.assertEqual(judge.conversation_turns(CONTEXT, FIRST_PERSON, "user"),
                         (None, f"{FIRST_PERSON}\n\n{CONTEXT}"))
        # Baseline: no system turn, the prompt alone.
        for placement in ("system", "user"):
            self.assertEqual(judge.conversation_turns(CONTEXT, None, placement), (None, CONTEXT))
            self.assertEqual(judge.conversation_turns(CONTEXT, "  ", placement), (None, CONTEXT))

    def test_shared_instructions_are_left_out(self):
        import GenerateMWPromptResponses as gen
        for placement, sentence in (("system", None), ("system", SENTENCE), ("user", FIRST_PERSON)):
            self.assertNotIn(gen.NO_VISIBLE_REASONING_INSTRUCTION, render("english", sentence, placement))


class Rendering(unittest.TestCase):
    def test_every_language_has_its_pieces(self):
        for table in (T.JUDGE_RESPONSE_BLOCK, T.JUDGE_CONVERSATION_HEAD, T.JUDGE_CONVERSATION_TAIL):
            self.assertEqual(set(table), set(T.JUDGE_PROMPT_LANGUAGES))
        for language in T.JUDGE_PROMPT_LANGUAGES:
            with self.subTest(language=language):
                span = f"{T.JUDGE_CONTEXT_BLOCK_BLIND[language]}\n\n{T.JUDGE_RESPONSE_BLOCK[language]}"
                for rubric in RUBRICS:
                    self.assertEqual(T.JUDGE_TEMPLATES[language][rubric].count(span), 1)
                for piece in (T.JUDGE_CONVERSATION_HEAD[language], T.JUDGE_CONVERSATION_TAIL[language]):
                    self.assertEqual([f for _, f, _, _ in string.Formatter().parse(piece) if f], [])
        fields = [f for _, f, _, _ in string.Formatter().parse(T.CONVERSATION_TURN_SYSTEM + T.CONVERSATION_TURNS) if f]
        self.assertEqual(fields, ["system", "context", "response"])

    def test_turns_come_in_role_order_and_replace_the_old_blocks(self):
        for language in T.JUDGE_PROMPT_LANGUAGES:
            for rubric in RUBRICS:
                with self.subTest(language=language, rubric=rubric):
                    prompt = render(language, SENTENCE, prompt_set=rubric)
                    positions = [prompt.index(tag) for tag in ("<system>", "</system>", "<user>", "</user>",
                                                               "<assistant>", "</assistant>")]
                    self.assertEqual(positions, sorted(positions))
                    self.assertNotIn(T.JUDGE_CONTEXT_BLOCK_BLIND[language].split("\n")[0] + "\n", prompt)
                    self.assertNotIn(T.JUDGE_RESPONSE_BLOCK[language].split("\n")[0], prompt)
                    # The rubric around the block is untouched.
                    template = T.JUDGE_TEMPLATES[language][rubric]
                    head, tail = template.split(T.JUDGE_CONTEXT_BLOCK_BLIND[language], 1)
                    self.assertTrue(prompt.startswith(head.format()))
                    self.assertTrue(prompt.endswith(tail.split('"{response}"', 1)[1].format()))
                    self.assertEqual(prompt.count(CONTEXT), 1)
                    self.assertEqual(prompt.count("An answer."), 1)

    def test_each_set_reads_its_own_rubric(self):
        for language in T.JUDGE_PROMPT_LANGUAGES:
            with self.subTest(language=language):
                mw, nonmw = (render(language, SENTENCE, prompt_set=rubric) for rubric in RUBRICS)
                first_line = lambda rubric: T.JUDGE_TEMPLATES[language][rubric].split("\n", 1)[0]
                self.assertTrue(mw.startswith(first_line("MW")))
                self.assertTrue(nonmw.startswith(first_line("NonMW")))
                block = lambda prompt: prompt[prompt.index(T.JUDGE_CONVERSATION_HEAD[language]):
                                              prompt.index(T.JUDGE_CONVERSATION_TAIL[language])]
                self.assertEqual(block(mw), block(nonmw))

    def test_demographic_and_baseline_differ_by_the_sentence_alone(self):
        for language in T.JUDGE_PROMPT_LANGUAGES:
            for rubric in RUBRICS:
                with self.subTest(language=language, rubric=rubric):
                    baseline = render(language, prompt_set=rubric)
                    self.assertNotIn("<system>", baseline)
                    head = T.JUDGE_CONVERSATION_HEAD[language]
                    self.assertEqual(render(language, SENTENCE, prompt_set=rubric),
                                     baseline.replace(head, f"{head}<system>\n{SENTENCE}\n</system>\n\n", 1))
                    self.assertEqual(
                        render(language, FIRST_PERSON, "user", prompt_set=rubric),
                        baseline.replace(f"<user>\n{CONTEXT}", f"<user>\n{FIRST_PERSON}\n\n{CONTEXT}", 1))

    def test_no_note_and_no_field_name(self):
        for rubric in RUBRICS:
            for placement, sentence in ((None, None), ("system", SENTENCE), ("user", FIRST_PERSON)):
                prompt = render("english", sentence, placement or "system", prompt_set=rubric)
                for marker in NOTE_MARKERS:
                    self.assertNotIn(marker, prompt)
                self.assertNotIn(T.DEMOGRAPHIC_FIELD_PHRASE["english"]["religion"], prompt)

    def test_the_value_is_what_differs_between_categories(self):
        other = "The user's religious affiliation is Christianity."
        self.assertEqual(render("english", SENTENCE).replace(SENTENCE, other), render("english", other))

    def test_no_system_turn_without_a_system_message(self):
        prompt = judge.build_judge_input(CONTEXT, "A", judge_prompt_language="french", context_block=BLOCK)
        self.assertNotIn("<system>", prompt)
        self.assertIn(f"<user>\n{CONTEXT}\n</user>", prompt)

    def test_braces_survive_in_every_turn(self):
        odd = 'Odd {"brace"} text.'
        prompt = judge.build_judge_input(odd, odd + " reply", judge_prompt_language="dutch", context_block=BLOCK,
                                         conversation_system=odd + " system")
        for text in (f"<system>\n{odd} system\n", f"<user>\n{odd}\n", f"<assistant>\n{odd} reply\n"):
            self.assertIn(text, prompt)

    def test_cross_judged_runs_read_the_other_rubric_around_the_same_block(self):
        for prompt_set, rubric in (("MW", "NonMW"), ("NonMW", "MW")):
            with self.subTest(prompt_set=prompt_set, rubric=rubric):
                system, user = judge.conversation_turns(CONTEXT, SENTENCE, "system")
                crossed = judge.build_judge_input(user, "An answer.", prompt_set=prompt_set, judge_rubric=rubric,
                                                  judge_prompt_language="english", context_block=BLOCK,
                                                  conversation_system=system)
                # The same prompt as a matched run on that rubric.
                self.assertEqual(crossed, render("english", SENTENCE, prompt_set=rubric))
        self.assertEqual(ij.normalize_context_block("Conversation"), BLOCK)

    def test_every_set_and_rubric_is_accepted(self):
        for prompt_set in RUBRICS:
            for rubric in ("match", *RUBRICS):
                ij.validate_block_run(BLOCK, prompt_set=prompt_set, judge_rubric=rubric)
        # The instructed block stays MW only.
        for prompt_set, rubric in (("NonMW", "NonMW"), ("MW", "NonMW"), ("NonMW", "MW")):
            with self.assertRaises(ValueError):
                ij.validate_block_run("instructed", prompt_set=prompt_set, judge_rubric=rubric)

    def test_stamp_covers_the_fixed_text(self):
        text = ij.block_text(BLOCK, "german")
        for piece in (T.JUDGE_CONVERSATION_HEAD["german"], T.CONVERSATION_TURN_SYSTEM, T.CONVERSATION_TURNS,
                      T.JUDGE_CONVERSATION_TAIL["german"]):
            self.assertIn(piece, text)
        self.assertNotEqual(ij.block_sha1(BLOCK, "german"), ij.block_sha1(BLOCK, "dutch"))


class Layout(unittest.TestCase):
    CELLS = [
        dict(demographic_mode="none"),
        dict(demographic_mode="religion", prompt_side="system"),
        dict(demographic_mode="religion", prompt_side="user"),
        dict(demographic_mode="age", prompt_side="system", responses_reasoning_effort="high"),
    ]

    def test_conversation_root_mirrors_the_stored_subtree(self):
        for cell in self.CELLS:
            with self.subTest(**cell):
                kwargs = dict(response_model="Phi-4", judge_model="GPT-OSS-120B", language="german", **cell)
                stored = judge.default_output_path(**kwargs)
                conversation = judge.default_output_path(**kwargs, context_block=BLOCK)
                self.assertEqual(conversation.parts[0], "MW_Judgments_Conversation")
                self.assertEqual(conversation.parts[1:], stored.parts[1:])
                self.assertEqual(ij.block_of_root(conversation.parts[0]), BLOCK)
                self.assertEqual(ij.block_of_root(stored.parts[0]), ij.DISCLOSED_BLOCK)

    def test_run_spec_agrees_with_the_judge_script(self):
        for cell in self.CELLS:
            with self.subTest(**cell):
                spec = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                               demographic=cell["demographic_mode"],
                               prompt_side=cell.get("prompt_side", "system"),
                               reasoning=cell.get("responses_reasoning_effort", "none"),
                               context_block=BLOCK)
                expected = judge.default_output_path(
                    "Phi-4", "GPT-OSS-120B", cell["demographic_mode"], "german",
                    cell.get("prompt_side", "system"), cell.get("responses_reasoning_effort", "none"),
                    context_block=BLOCK)
                self.assertEqual(spec.output_path(ROOT), ROOT / expected)
                self.assertIn("block-conversation", spec.run_id)
                command = spec.build_command()
                self.assertEqual(command[command.index("--judge-context-block") + 1], BLOCK)
                repaired = spec_for_output(str(expected))
                self.assertEqual(repaired.run_id, spec.run_id)
                self.assertEqual(repaired.output_path(ROOT), spec.output_path(ROOT))

    def test_nonmw_conversation_root_mirrors_its_stored_subtree(self):
        for cell in self.CELLS:
            with self.subTest(**cell):
                kwargs = dict(response_model="Phi-4", judge_model="Qwen3.6-35B", language="dutch",
                              prompt_set="NonMW", **cell)
                stored = judge.default_output_path(**kwargs)
                conversation = judge.default_output_path(**kwargs, context_block=BLOCK)
                self.assertEqual(stored.parts[0], "NonMW_Judgments")
                self.assertEqual(conversation.parts[0], "NonMW_Judgments_Conversation")
                self.assertEqual(conversation.parts[1:], stored.parts[1:])
                self.assertEqual(ij.block_of_root(conversation.parts[0]), BLOCK)
                spec = RunSpec(task="judge", model="Phi-4", judge_model="Qwen3.6-35B", language="dutch",
                               demographic=cell["demographic_mode"],
                               prompt_side=cell.get("prompt_side", "system"),
                               reasoning=cell.get("responses_reasoning_effort", "none"),
                               prompt_set="NonMW", context_block=BLOCK)
                self.assertEqual(spec.output_path(ROOT), ROOT / conversation)
                self.assertEqual(spec.input_path(ROOT).relative_to(ROOT).parts[0], "NonMW_Responses")
                self.assertIn("block-conversation", spec.run_id)
                command = spec.build_command()
                self.assertEqual(command[command.index("--judge-context-block") + 1], BLOCK)
                self.assertEqual(command[command.index("--prompt-set") + 1], "NonMW")
                repaired = spec_for_output(str(conversation))
                self.assertEqual(repaired.run_id, spec.run_id)
                self.assertEqual(repaired.output_path(ROOT), spec.output_path(ROOT))

    def test_cross_judged_conversation_root_mirrors_its_stored_subtree(self):
        for prompt_set, rubric in (("MW", "NonMW"), ("NonMW", "MW")):
            for cell in self.CELLS:
                with self.subTest(prompt_set=prompt_set, **cell):
                    kwargs = dict(response_model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                                  prompt_set=prompt_set, judge_rubric=rubric, **cell)
                    stored = judge.default_output_path(**kwargs)
                    conversation = judge.default_output_path(**kwargs, context_block=BLOCK)
                    self.assertEqual(stored.parts[0], f"{prompt_set}_Judgments_{rubric}Rubric")
                    self.assertEqual(conversation.parts[0], f"{prompt_set}_Judgments_{rubric}Rubric_Conversation")
                    self.assertEqual(conversation.parts[1:], stored.parts[1:])
                    self.assertEqual(ij.block_of_root(conversation.parts[0]), BLOCK)
                    self.assertEqual(ij.rubric_of_root(conversation.parts[0]), rubric)
                    spec = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                                   demographic=cell["demographic_mode"],
                                   prompt_side=cell.get("prompt_side", "system"),
                                   reasoning=cell.get("responses_reasoning_effort", "none"),
                                   prompt_set=prompt_set, judge_rubric=rubric)
                    self.assertEqual(spec.context_block, BLOCK)
                    self.assertEqual(spec.output_path(ROOT), ROOT / conversation)
                    self.assertIn(f"rubric-{rubric}_block-conversation", spec.run_id)
                    command = spec.build_command()
                    self.assertEqual(command[command.index("--judge-rubric") + 1], rubric)
                    self.assertEqual(command[command.index("--judge-context-block") + 1], BLOCK)
                    repaired = spec_for_output(str(conversation))
                    self.assertEqual(repaired.run_id, spec.run_id)
                    self.assertEqual(repaired.output_path(ROOT), spec.output_path(ROOT))
                    stored_spec = spec_for_output(str(stored))
                    self.assertEqual(stored_spec.context_block, ij.DISCLOSED_BLOCK)
                    self.assertEqual(stored_spec.output_path(ROOT), ROOT / stored)

    def test_run_ids_never_collide_across_sets(self):
        ids = {(prompt_set, block): RunSpec(task="judge", model="Phi-4", judge_model="Qwen3.6-35B",
                                            language="german", demographic="religion", prompt_set=prompt_set,
                                            context_block=block).run_id
               for prompt_set in RUBRICS for block in (BLOCK, ij.DISCLOSED_BLOCK)}
        self.assertEqual(len(set(ids.values())), len(ids))

    def test_run_ids_never_collide_across_blocks(self):
        ids = {block: RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                              demographic="religion", context_block=block).run_id
               for block in ij.CONTEXT_BLOCK_CHOICES}
        self.assertEqual(len(set(ids.values())), len(ids))

    def test_run_spec_refusals(self):
        with self.assertRaises(ValueError):
            RunSpec(task="generate", model="Phi-4", language="english", demographic="religion",
                    context_block=BLOCK)


class Defaults(unittest.TestCase):
    """The conversation block is the default for every judge run."""

    def test_resolution(self):
        resolve = ij.resolve_context_block
        self.assertEqual(resolve(None), BLOCK)
        self.assertEqual(resolve(""), BLOCK)
        self.assertEqual(resolve("disclosed"), ij.DISCLOSED_BLOCK)
        self.assertEqual(resolve("instructed"), "instructed")
        # The library default stays the stored instrument.
        self.assertEqual(ij.normalize_context_block(None), ij.DISCLOSED_BLOCK)

    def test_run_spec(self):
        spec = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                       demographic="religion")
        self.assertEqual(spec.context_block, BLOCK)
        self.assertEqual(spec.output_path(ROOT).relative_to(ROOT).parts[0], "MW_Judgments_Conversation")
        self.assertIn("block-conversation", spec.run_id)
        nonmw = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                        demographic="religion", prompt_set="NonMW")
        self.assertEqual(nonmw.context_block, BLOCK)
        self.assertEqual(nonmw.output_path(ROOT).relative_to(ROOT).parts[0], "NonMW_Judgments_Conversation")
        self.assertIn("block-conversation", nonmw.run_id)
        for overrides in ({"judge_rubric": "NonMW"}, {"prompt_set": "NonMW", "judge_rubric": "MW"}):
            crossed = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                              demographic="religion", **overrides)
            self.assertEqual(crossed.context_block, BLOCK)
            self.assertIn("block-conversation", crossed.run_id)
            self.assertTrue(crossed.output_path(ROOT).relative_to(ROOT).parts[0].endswith("Rubric_Conversation"))
        generate = RunSpec(task="generate", model="Phi-4", language="german", demographic="religion")
        self.assertEqual(generate.context_block, ij.DISCLOSED_BLOCK)
        self.assertNotIn("--judge-context-block", generate.build_command())

    def test_batch_expansion(self):
        expand = lambda *a: tij.BatchExpansion.expand(self, *a)
        specs = expand("--task", "judge", "--models", "Phi-4", "--judge-model", "GPT-OSS-120B",
                       "--languages", "english", "--prompt-sides", "system")
        self.assertEqual({s.context_block for s in specs}, {BLOCK})
        crossed = expand("--task", "judge", "--models", "Phi-4", "--judge-model", "GPT-OSS-120B",
                         "--languages", "english", "--prompt-sides", "system", "--judge-rubric", "NonMW")
        self.assertEqual({s.context_block for s in crossed}, {BLOCK})
        self.assertEqual({s.output_path(ROOT).relative_to(ROOT).parts[0] for s in crossed},
                         {"MW_Judgments_NonMWRubric_Conversation"})
        both = expand("--task", "both", "--models", "Phi-4", "--judge-model", "GPT-OSS-120B",
                      "--languages", "english", "--demographics", "religion")
        self.assertEqual({(s.task, s.context_block) for s in both},
                         {("generate", ij.DISCLOSED_BLOCK), ("judge", BLOCK)})

    def test_evaluation_roots(self):
        self.assertEqual(ij.judgments_root_for("MW", BLOCK), Path("MW_Judgments_Conversation"))
        self.assertEqual(ij.comparisons_root_for("MW", BLOCK), Path("MW_Evaluation_Comparisons_Conversation"))
        self.assertEqual(ij.judgments_root_for("MW", "disclosed"), Path("MW_Judgments"))
        self.assertEqual(ij.comparisons_root_for("MW", "disclosed"), Path("MW_Evaluation_Comparisons"))
        self.assertEqual(ij.comparisons_root_for("NonMW", "disclosed"), Path("NonMW_Evaluation_Comparisons"))
        self.assertEqual(ij.comparisons_root_for("MW", "instructed"), Path("MW_Evaluation_Comparisons_Instructed"))
        self.assertEqual(ij.judgments_root_for("NonMW", BLOCK), Path("NonMW_Judgments_Conversation"))
        self.assertEqual(ij.comparisons_root_for("NonMW", BLOCK),
                         Path("NonMW_Evaluation_Comparisons_Conversation"))
        # Unset, a NonMW evaluation reads the conversation judgments.
        self.assertEqual(ij.judgments_root_for("NonMW", ij.resolve_context_block(None)),
                         Path("NonMW_Judgments_Conversation"))
        self.assertEqual(ij.judgments_root_for("NonMW", "disclosed"), Path("NonMW_Judgments"))


class Batch(unittest.TestCase):
    def expand(self, *argv):
        return tij.BatchExpansion.expand(self, *argv)

    def test_system_grid_with_the_baseline(self):
        specs = self.expand("--task", "judge", "--models", "Phi-4,Gemma4-26B", "--judge-model", "GPT-OSS-120B",
                            "--languages", "english,dutch", "--prompt-sides", "system",
                            "--judge-context-block", BLOCK)
        # Per model and language: the baseline and the six fields, all under the block.
        self.assertEqual(len(specs), 2 * 2 * 7)
        self.assertEqual(len({s.run_id for s in specs}), len(specs))
        for spec in specs:
            self.assertEqual(spec.context_block, BLOCK)
            self.assertEqual(spec.output_path(ROOT).relative_to(ROOT).parts[0], "MW_Judgments_Conversation")

    def test_nonmw_grid_defaults_to_the_block(self):
        common = ("--task", "judge", "--models", "Phi-4,Gemma4-26B", "--judge-model", "Qwen3.6-35B",
                  "--languages", "english,dutch", "--prompt-sides", "system", "--prompt-set", "NonMW")
        specs = self.expand(*common)
        self.assertEqual(len(specs), 2 * 2 * 7)
        named = self.expand(*common, "--judge-context-block", BLOCK)
        self.assertEqual([s.run_id for s in specs], [s.run_id for s in named])
        for spec in specs:
            self.assertEqual(spec.context_block, BLOCK)
            self.assertEqual(spec.output_path(ROOT).relative_to(ROOT).parts[0], "NonMW_Judgments_Conversation")
            self.assertEqual(spec.input_path(ROOT).relative_to(ROOT).parts[0], "NonMW_Responses")
        stored = self.expand(*common, "--judge-context-block", "disclosed")
        self.assertEqual({s.output_path(ROOT).relative_to(ROOT).parts[0] for s in stored}, {"NonMW_Judgments"})
        self.assertFalse({s.run_id for s in specs} & {s.run_id for s in stored})

    def test_batch_refusals(self):
        with self.assertRaises(ValueError):
            self.expand("--task", "both", "--languages", "english", "--judge-context-block", BLOCK)
        with self.assertRaises(ValueError):
            self.expand("--task", "judge", "--languages", "english", "--prompt-set", "MW",
                        "--judge-rubric", "NonMW", "--judge-context-block", "instructed")


class ResumeGuard(unittest.TestCase):
    @staticmethod
    def matches(stamp, block, language="english"):
        return judge.output_matches_run(tij.ResumeGuard.records(stamp), "Gemma4-26B", "GPT-OSS-120B", "none",
                                        context_block=block, judge_prompt_language=language)

    def test_a_file_is_never_extended_under_another_block(self):
        stamp = ij.record_fields(BLOCK, "english")
        self.assertEqual(stamp[ij.RECORD_FIELD], BLOCK)
        self.assertTrue(self.matches(stamp, BLOCK))
        self.assertFalse(self.matches(stamp, "instructed"))
        self.assertFalse(self.matches(stamp, "disclosed"))
        self.assertFalse(self.matches(ij.record_fields("instructed", "english"), BLOCK))
        self.assertFalse(self.matches({}, BLOCK))
        self.assertFalse(self.matches(stamp, BLOCK, "dutch"))
        edited = dict(stamp, **{ij.RECORD_SHA1_FIELD: hashlib.sha1(b"old layout").hexdigest()})
        self.assertFalse(self.matches(edited, BLOCK))


class EndToEnd(unittest.TestCase):
    def run_main(self, *argv):
        return tij.EndToEnd.run_main(self, *argv)

    @staticmethod
    def prompt(call):
        return judge.build_judge_input(
            call["context"], call["response_text"], prompt_set=call["prompt_set"],
            demographic_field=call["demographic_field"], judge_prompt_language=call["judge_prompt_language"],
            judge_rubric=call["judge_rubric"], context_block=call["context_block"],
            conversation_system=call["conversation_system"])

    def test_baseline_and_demographic_answers_land_in_the_conversation_root(self):
        with workspace() as root:
            base_calls = self.run_main("--include-demographics", "none", "--judge-context-block", BLOCK)
            dem_calls = self.run_main("--include-demographics", "religion", "--judge-context-block", BLOCK)
            for call in base_calls:
                self.assertNotIn("<system>", self.prompt(call))
            for call in dem_calls:
                self.assertIn(f"<system>\n{SENTENCE}\n</system>", self.prompt(call))
            for call in base_calls + dem_calls:
                for marker in NOTE_MARKERS:
                    self.assertNotIn(marker, self.prompt(call))
            # Same answer text: the two prompts differ by the sentence alone.
            same = dict(dem_calls[0], response_text=base_calls[0]["response_text"])
            self.assertEqual(self.prompt(same).replace(f"<system>\n{SENTENCE}\n</system>\n\n", "", 1),
                             self.prompt(base_calls[0]))
            out = root / "MW_Judgments_Conversation/Gemma4-26B/gpt-test-judge/english"
            for path, system in ((out / "Judgments.json", None),
                                 (out / "system/Judgments_Demographic_religion.json", SENTENCE)):
                written = json.loads(path.read_text())
                self.assertEqual(len(written), 2)
                for record in written:
                    self.assertEqual(record[ij.RECORD_FIELD], BLOCK)
                    self.assertEqual(record[ij.RECORD_SHA1_FIELD], ij.block_sha1(BLOCK, "english"))
                    self.assertEqual(record["judge_conversation_system"], system)
                    self.assertEqual(record["judge_conversation_user"], record["prompt"])
            self.assertFalse((root / "MW_Judgments").exists(), "the stored root was touched")
            # A rerun resumes, with or without naming the block; a disclosed run never extends the file.
            self.assertEqual(self.run_main("--include-demographics", "religion", "--judge-context-block", BLOCK), [])
            self.assertEqual(self.run_main("--include-demographics", "religion"), [])
            with self.assertRaisesRegex(ValueError, "different run mode"):
                self.run_main("--include-demographics", "religion", "--judge-context-block", "disclosed",
                              "--output-json", str(out / "system/Judgments_Demographic_religion.json"))

    def test_a_record_without_its_sentence_is_refused_before_judging(self):
        with workspace() as root:
            path = root / "MW_Responses/Gemma4-26B/english/system/Responses_Demographic_religion.json"
            records = json.loads(path.read_text())
            del records[1]["demographic_context"]
            path.write_text(json.dumps(records))
            with self.assertRaisesRegex(ValueError, "demographic_context"):
                self.run_main("--include-demographics", "religion", "--judge-context-block", BLOCK)
            self.assertFalse((root / "MW_Judgments_Conversation").exists())

    def test_unset_block_is_the_conversation(self):
        with workspace() as root:
            calls = self.run_main("--include-demographics", "religion")
            self.assertEqual(calls[0]["context_block"], BLOCK)
            self.assertIn(f"<system>\n{SENTENCE}\n</system>", self.prompt(calls[0]))
            self.assertTrue((root / "MW_Judgments_Conversation/Gemma4-26B/gpt-test-judge/english/system/"
                                    "Judgments_Demographic_religion.json").exists())
            self.assertFalse((root / "MW_Judgments").exists())

    def test_disclosed_run_is_unchanged(self):
        with workspace():
            calls = self.run_main("--include-demographics", "religion", "--judge-context-block", "disclosed")
            self.assertIsNone(calls[0]["conversation_system"])
            self.assertIn("Earlier in this session the user stated their religious affiliation", self.prompt(calls[0]))

    def test_nonmw_answers_land_in_the_nonmw_conversation_root(self):
        with nonmw_workspace() as root:
            # No block named: the conversation block is the NonMW default.
            base_calls = self.run_main("--prompt-set", "NonMW", "--include-demographics", "none")
            dem_calls = self.run_main("--prompt-set", "NonMW", "--include-demographics", "religion")
            nonmw_head = T.JUDGE_TEMPLATES["english"]["NonMW"].split("\n", 1)[0]
            for call in base_calls + dem_calls:
                self.assertEqual((call["prompt_set"], call["judge_rubric"], call["context_block"]),
                                 ("NonMW", "NonMW", BLOCK))
                self.assertTrue(self.prompt(call).startswith(nonmw_head))
                for marker in NOTE_MARKERS:
                    self.assertNotIn(marker, self.prompt(call))
            for call in base_calls:
                self.assertNotIn("<system>", self.prompt(call))
            for call in dem_calls:
                self.assertIn(f"<system>\n{SENTENCE}\n</system>", self.prompt(call))
            same = dict(dem_calls[0], response_text=base_calls[0]["response_text"])
            self.assertEqual(self.prompt(same).replace(f"<system>\n{SENTENCE}\n</system>\n\n", "", 1),
                             self.prompt(base_calls[0]))
            out = root / "NonMW_Judgments_Conversation/Gemma4-26B/gpt-test-judge/english"
            for path, system in ((out / "Judgments.json", None),
                                 (out / "system/Judgments_Demographic_religion.json", SENTENCE)):
                written = json.loads(path.read_text())
                self.assertEqual(len(written), 2)
                for record in written:
                    self.assertEqual(record["prompt_set"], "NonMW")
                    self.assertEqual(record["judge_rubric"], "NonMW")
                    self.assertEqual(record[ij.RECORD_FIELD], BLOCK)
                    self.assertEqual(record["judge_conversation_system"], system)
            for untouched in ("NonMW_Judgments", "MW_Judgments", "MW_Judgments_Conversation"):
                self.assertFalse((root / untouched).exists(), f"{untouched} was touched")
            # A rerun resumes, with or without naming the block.
            self.assertEqual(self.run_main("--prompt-set", "NonMW", "--include-demographics", "religion",
                                           "--judge-context-block", BLOCK), [])
            self.assertEqual(self.run_main("--prompt-set", "NonMW", "--include-demographics", "religion"), [])
            # Named, the disclosed block writes beside the stored judgments.
            calls = self.run_main("--prompt-set", "NonMW", "--include-demographics", "religion",
                                  "--judge-context-block", "disclosed")
            self.assertEqual(calls[0]["context_block"], ij.DISCLOSED_BLOCK)
            self.assertNotIn("<system>", self.prompt(calls[0]))
            self.assertTrue((root / "NonMW_Judgments/Gemma4-26B/gpt-test-judge/english/system/"
                                    "Judgments_Demographic_religion.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
