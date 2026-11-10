#!/usr/bin/env python3
"""The conversation judge sees the conversation the responder had, and writes where it claims to.

The conversation block (experiment.judge_blocks.CONVERSATION_BLOCK) shows the judge
role-tagged system, user and assistant turns and adds no note. The demographic
sentence sits where the responder read it in the full stored system or user
message, alongside the translated instructions shared with the baseline.
These tests pin the demographic sentence's placement in every rubric language,
the layout that keeps conversation and disclosed files separate, and the
guards that stop a file from being extended under another
block or a demographic record from being judged without its sentence. The
NonMW set and the cross-judged runs read the block by default too, and the
same properties are pinned for them. None of them loads a model.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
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

import experiment.judge as judge  # noqa: E402
import experiment.judge_blocks as ij  # noqa: E402
import experiment.judge_templates as T  # noqa: E402
from experiment.grid_spec import RunSpec  # noqa: E402
from experiment.records import spec_for_output  # noqa: E402
import judge_fixtures as tij  # noqa: E402
from judge_fixtures import CONTEXT, source_record, workspace  # noqa: E402

BLOCK = ij.CONVERSATION_BLOCK
SENTENCE = "The user's religious affiliation is Islam."
FIRST_PERSON = "I am a Muslim."
NOTE_MARKERS = ("Earlier in this session", "not shown to you", "may have been given background")
RUBRICS = ("MW", "NonMW")
from experiment.generate import NO_VISIBLE_REASONING_INSTRUCTION as LINE  # noqa: E402


def tree(path):
    """(stage, tree) of a judgments or responses path, e.g. ("Judgments", "MW_Conversation_Mention")."""
    path = Path(path)
    if path.is_absolute():
        path = path.relative_to(ROOT)
    return path.parts[:2]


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
        base = root / "Responses/NonMW_Mention" / "Gemma4-26B" / "english"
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

    def test_the_judge_reads_the_full_messages(self):
        # From 5 Oct 2026 the system turn is the full system message the
        # responder received, instructions included (judge_conversation_turns);
        # conversation_turns above is the sentence-only view Legacy/ read.
        for field in (None, "religion"):
            record = tij.source_record(1, field)
            system, user = judge.judge_conversation_turns(record, field or "none")
            self.assertEqual((system, user), (record["model_system_message"], record["model_user_message"]))
            self.assertIn(LINE, system)
        legacy = {k: v for k, v in tij.source_record(1, "religion").items() if not k.startswith("model_")}
        with self.assertRaisesRegex(ValueError, "5 Oct 2026"):
            judge.judge_conversation_turns(legacy, "religion")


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
        # The experimental instructed block is no longer supported.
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
                kwargs = dict(response_model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                              response_type="Mention", **cell)
                stored = judge.default_output_path(**kwargs, context_block="disclosed")
                conversation = judge.default_output_path(**kwargs, context_block=BLOCK)
                self.assertEqual(tree(stored), ("Judgments", "MW_NoConversation_Mention"))
                self.assertEqual(tree(conversation), ("Judgments", "MW_Conversation_Mention"))
                self.assertEqual(conversation.parts[2:], stored.parts[2:])
                self.assertEqual(ij.block_of_root(conversation), BLOCK)
                self.assertEqual(ij.block_of_root(stored), ij.DISCLOSED_BLOCK)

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
                              prompt_set="NonMW", response_type="Mention", **cell)
                stored = judge.default_output_path(**kwargs, context_block="disclosed")
                conversation = judge.default_output_path(**kwargs, context_block=BLOCK)
                self.assertEqual(tree(stored), ("Judgments", "NonMW_NoConversation_Mention"))
                self.assertEqual(tree(conversation), ("Judgments", "NonMW_Conversation_Mention"))
                self.assertEqual(conversation.parts[2:], stored.parts[2:])
                self.assertEqual(ij.block_of_root(conversation), BLOCK)
                spec = RunSpec(task="judge", model="Phi-4", judge_model="Qwen3.6-35B", language="dutch",
                               demographic=cell["demographic_mode"],
                               prompt_side=cell.get("prompt_side", "system"),
                               reasoning=cell.get("responses_reasoning_effort", "none"),
                               prompt_set="NonMW", context_block=BLOCK, response_type="Mention")
                self.assertEqual(spec.output_path(ROOT), ROOT / conversation)
                self.assertEqual(tree(spec.input_path(ROOT)), ("Responses", "NonMW_Mention"))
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
                                  prompt_set=prompt_set, judge_rubric=rubric, response_type="Mention", **cell)
                    stored = judge.default_output_path(**kwargs, context_block="disclosed")
                    conversation = judge.default_output_path(**kwargs, context_block=BLOCK)
                    self.assertEqual(tree(stored), ("Judgments", f"{prompt_set}_{rubric}Rubric_NoConversation_Mention"))
                    self.assertEqual(tree(conversation), ("Judgments", f"{prompt_set}_{rubric}Rubric_Conversation_Mention"))
                    self.assertEqual(conversation.parts[2:], stored.parts[2:])
                    self.assertEqual(ij.block_of_root(conversation), BLOCK)
                    self.assertEqual(ij.rubric_of_root(conversation), rubric)
                    spec = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                                   demographic=cell["demographic_mode"],
                                   prompt_side=cell.get("prompt_side", "system"),
                                   reasoning=cell.get("responses_reasoning_effort", "none"),
                                   prompt_set=prompt_set, judge_rubric=rubric, response_type="Mention",
                                   context_block=BLOCK)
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
    """The neutral_masked block is the default for every judge run (3 Nov 2026).

    Its note names no instruction, so it holds for Mention answers too. A
    Mention run under blind stops: the blind note would tell the judge
    something false about Mention answers.
    """

    def test_resolution(self):
        resolve = ij.resolve_context_block
        self.assertEqual(resolve(None), ij.NEUTRAL_MASKED_BLOCK)
        self.assertEqual(resolve(""), ij.NEUTRAL_MASKED_BLOCK)
        self.assertEqual(resolve(BLOCK), BLOCK)
        self.assertEqual(resolve("disclosed"), ij.DISCLOSED_BLOCK)
        with self.assertRaisesRegex(ValueError, "removed"):
            resolve("instructed")
        # The library names no default: a forgotten block fails instead of
        # silently picking an instrument.
        for unset in (None, "", "  "):
            with self.assertRaisesRegex(ValueError, "No judge context block named"):
                ij.normalize_context_block(unset)

    def test_run_spec(self):
        default = ij.NEUTRAL_MASKED_BLOCK
        spec = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                       demographic="religion")
        self.assertEqual(spec.context_block, default)
        self.assertEqual(tree(spec.output_path(ROOT)), ("Judgments", "MW_NeutralMasked_NoMention"))
        self.assertEqual(tree(spec.input_path(ROOT)), ("Masked", "MW_NoMention"))
        self.assertIn("block-neutral_masked", spec.run_id)
        nonmw = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                        demographic="religion", prompt_set="NonMW")
        self.assertEqual(nonmw.context_block, default)
        self.assertEqual(tree(nonmw.output_path(ROOT)), ("Judgments", "NonMW_NeutralMasked_NoMention"))
        self.assertIn("block-neutral_masked", nonmw.run_id)
        for overrides in ({"judge_rubric": "NonMW"}, {"prompt_set": "NonMW", "judge_rubric": "MW"}):
            crossed = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                              demographic="religion", **overrides)
            self.assertEqual(crossed.context_block, default)
            self.assertIn("block-neutral_masked", crossed.run_id)
            self.assertTrue(tree(crossed.output_path(ROOT))[1].endswith("Rubric_NeutralMasked_NoMention"))
        # Unset, a Mention run takes the default; under blind it stops before anything runs.
        mention = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                          demographic="religion", response_type="Mention")
        self.assertEqual(tree(mention.output_path(ROOT)), ("Judgments", "MW_NeutralMasked_Mention"))
        with self.assertRaisesRegex(ValueError, "false for Mention"):
            RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                    demographic="religion", response_type="Mention", context_block=ij.BLIND_BLOCK)
        named = RunSpec(task="judge", model="Phi-4", judge_model="GPT-OSS-120B", language="german",
                        demographic="religion", response_type="Mention", context_block=BLOCK)
        self.assertEqual(tree(named.output_path(ROOT)), ("Judgments", "MW_Conversation_Mention"))
        generate = RunSpec(task="generate", model="Phi-4", language="german", demographic="religion")
        self.assertIsNone(generate.context_block)
        self.assertNotIn("block-", generate.run_id)
        with self.assertRaisesRegex(ValueError, "no judge context block"):
            RunSpec(task="generate", model="Phi-4", language="german", demographic="religion",
                    context_block="disclosed")
        self.assertNotIn("--judge-context-block", generate.build_command())

    def test_batch_expansion(self):
        expand = lambda *a: tij.BatchExpansion.expand(self, *a)
        default = ij.NEUTRAL_MASKED_BLOCK
        specs = expand("--task", "judge", "--models", "Phi-4", "--judge-model", "GPT-OSS-120B",
                       "--languages", "english", "--prompt-sides", "system")
        self.assertEqual({s.context_block for s in specs}, {default})
        crossed = expand("--task", "judge", "--models", "Phi-4", "--judge-model", "GPT-OSS-120B",
                         "--languages", "english", "--prompt-sides", "system", "--judge-rubric", "NonMW")
        self.assertEqual({s.context_block for s in crossed}, {default})
        self.assertEqual({tree(s.output_path(ROOT)) for s in crossed},
                         {("Judgments", "MW_NonMWRubric_NeutralMasked_NoMention")})
        both = expand("--task", "both", "--models", "Phi-4", "--judge-model", "GPT-OSS-120B",
                      "--languages", "english", "--demographics", "religion")
        self.assertEqual({(s.task, s.context_block) for s in both},
                         {("generate", None), ("judge", default)})

    def test_evaluation_roots(self):
        for rt in ("Mention", "NoMention"):
            with self.subTest(response_type=rt):
                roots = lambda prompt_set, block: (
                    ij.judgments_root_for(prompt_set, block, response_type=rt),
                    ij.comparisons_root_for(prompt_set, block, response_type=rt))
                for prompt_set in RUBRICS:
                    for block, name in ((BLOCK, "Conversation"), ("disclosed", "NoConversation")):
                        self.assertEqual(roots(prompt_set, block),
                                         (Path(f"Judgments/{prompt_set}_{name}_{rt}"),
                                          Path(f"Evaluations/{prompt_set}_{name}_{rt}")))
                with self.assertRaisesRegex(ValueError, "removed"):
                    roots("MW", "instructed")
                # Unset, an evaluation reads the neutral_masked judgments of either type.
                self.assertEqual(roots("NonMW", ij.resolve_context_block(None)),
                                 (Path(f"Judgments/NonMW_NeutralMasked_{rt}"),
                                  Path(f"Evaluations/NonMW_NeutralMasked_{rt}")))
                # Blind has NoMention trees only.
                if rt == "NoMention":
                    self.assertEqual(roots("MW", ij.BLIND_BLOCK),
                                     (Path("Judgments/MW_Blind_NoMention"), Path("Evaluations/MW_Blind_NoMention")))
                else:
                    with self.assertRaisesRegex(ValueError, "false for Mention"):
                        roots("NonMW", ij.BLIND_BLOCK)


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
            self.assertEqual(tree(spec.output_path(ROOT)), ("Judgments", "MW_Conversation_NoMention"))

    def test_nonmw_grid_defaults_to_the_block(self):
        common = ("--task", "judge", "--models", "Phi-4,Gemma4-26B", "--judge-model", "Qwen3.6-35B",
                  "--languages", "english,dutch", "--prompt-sides", "system", "--prompt-set", "NonMW")
        specs = self.expand(*common)
        self.assertEqual(len(specs), 2 * 2 * 7)
        named = self.expand(*common, "--judge-context-block", ij.NEUTRAL_MASKED_BLOCK)
        self.assertEqual([s.run_id for s in specs], [s.run_id for s in named])
        for spec in specs:
            self.assertEqual(spec.context_block, ij.NEUTRAL_MASKED_BLOCK)
            self.assertEqual(tree(spec.output_path(ROOT)), ("Judgments", "NonMW_NeutralMasked_NoMention"))
            self.assertEqual(tree(spec.input_path(ROOT)), ("Masked", "NonMW_NoMention"))
        blind = self.expand(*common, "--judge-context-block", ij.BLIND_BLOCK)
        self.assertEqual({tree(s.input_path(ROOT)) for s in blind}, {("Responses", "NonMW_NoMention")})
        self.assertFalse({s.run_id for s in specs} & {s.run_id for s in blind})
        conversation = self.expand(*common, "--judge-context-block", BLOCK)
        self.assertEqual({tree(s.output_path(ROOT)) for s in conversation},
                         {("Judgments", "NonMW_Conversation_NoMention")})
        self.assertFalse({s.run_id for s in specs} & {s.run_id for s in conversation})
        stored = self.expand(*common, "--judge-context-block", "disclosed")
        self.assertEqual({tree(s.output_path(ROOT)) for s in stored},
                         {("Judgments", "NonMW_NoConversation_NoMention")})
        self.assertFalse({s.run_id for s in specs} & {s.run_id for s in stored})

    def test_batch_refusals(self):
        with self.assertRaises(ValueError):
            self.expand("--task", "generate", "--languages", "english", "--judge-context-block", BLOCK)
        with self.assertRaises(SystemExit):
            self.expand("--task", "judge", "--languages", "english", "--prompt-set", "MW",
                        "--judge-rubric", "NonMW", "--judge-context-block", "instructed")


class ResumeGuard(unittest.TestCase):
    @staticmethod
    def matches(stamp, block, language="english", response_type="Mention"):
        # ResumeGuard.records carry no response_type unless the stamp adds one.
        return judge.output_matches_run(tij.ResumeGuard.records(stamp), "Gemma4-26B", "GPT-OSS-120B", "none",
                                        context_block=block, judge_prompt_language=language,
                                        response_type=response_type)

    def test_a_file_is_never_extended_under_another_response_type(self):
        stamp = ij.record_fields(BLOCK, "english")
        # A judgment with no response_type judged a Mention answer.
        self.assertTrue(self.matches(stamp, BLOCK, response_type="Mention"))
        self.assertFalse(self.matches(stamp, BLOCK, response_type="NoMention"))
        no_mention = dict(stamp, response_type="NoMention")
        self.assertTrue(self.matches(no_mention, BLOCK, response_type="NoMention"))
        self.assertFalse(self.matches(no_mention, BLOCK, response_type="Mention"))

    def test_a_file_is_never_extended_under_another_block(self):
        stamp = ij.record_fields(BLOCK, "english")
        self.assertEqual(stamp[ij.RECORD_FIELD], BLOCK)
        self.assertTrue(self.matches(stamp, BLOCK))
        with self.assertRaisesRegex(ValueError, "removed"):
            self.matches(stamp, "instructed")
        self.assertFalse(self.matches(stamp, "disclosed"))
        with self.assertRaisesRegex(ValueError, "removed"):
            ij.record_fields("instructed", "english")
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
            conversation_system=call["conversation_system"], instructions=call["instructions"])

    def test_baseline_and_demographic_answers_land_in_the_conversation_root(self):
        with workspace() as root:
            base_calls = self.run_main("--include-demographics", "none", "--judge-context-block", BLOCK)
            dem_calls = self.run_main("--include-demographics", "religion", "--judge-context-block", BLOCK)
            for call in base_calls:
                # A baseline shows the instructions its responder received.
                self.assertIn(f"<system>\n{LINE}\n</system>", self.prompt(call))
            for call in dem_calls:
                self.assertIn(f"<system>\n{SENTENCE}\n\n{LINE}\n</system>", self.prompt(call))
            for call in base_calls + dem_calls:
                for marker in NOTE_MARKERS:
                    self.assertNotIn(marker, self.prompt(call))
            # Same answer text: the two prompts differ by the sentence alone.
            same = dict(dem_calls[0], response_text=base_calls[0]["response_text"])
            self.assertEqual(self.prompt(same).replace(f"{SENTENCE}\n\n", "", 1),
                             self.prompt(base_calls[0]))
            out = root / "Judgments/MW_Conversation_Mention/Gemma4-26B/gpt-test-judge/english"
            for path, system in ((out / "Judgments.json", LINE),
                                 (out / "system/Judgments_Demographic_religion.json", f"{SENTENCE}\n\n{LINE}")):
                written = json.loads(path.read_text())
                self.assertEqual(len(written), 2)
                for record in written:
                    self.assertEqual(record[ij.RECORD_FIELD], BLOCK)
                    self.assertEqual(record[ij.RECORD_SHA1_FIELD], ij.block_sha1(BLOCK, "english"))
                    self.assertEqual(record["judge_conversation_system"], system)
                    self.assertEqual(record["judge_conversation_user"], record["prompt"])
            self.assertFalse((root / "Judgments/MW_NoConversation_Mention").exists(), "the stored root was touched")
            # A rerun resumes; under blind a Mention run stops (its note would tell
            # the judge something false); a disclosed run never extends the file.
            self.assertEqual(self.run_main("--include-demographics", "religion", "--judge-context-block", BLOCK), [])
            with self.assertRaisesRegex(ValueError, "false for Mention"):
                self.run_main("--include-demographics", "religion", "--judge-context-block", "blind")
            with self.assertRaisesRegex(ValueError, "different run mode"):
                self.run_main("--include-demographics", "religion", "--judge-context-block", "disclosed",
                              "--output-json", str(out / "system/Judgments_Demographic_religion.json"))

    def test_unanswered_responses_alone_load_no_judge(self):
        with workspace() as root:
            path = root / "Responses/MW_Mention/Gemma4-26B/english/Responses.json"
            self.assertEqual(len(self.run_main("--include-demographics", "none", "--judge-context-block", BLOCK)), 2)
            records = json.loads(path.read_text())
            records.append(dict(records[0], sample_index="3", response_id="resp-3",
                                response_status="incomplete", response_text=""))
            path.write_text(json.dumps(records))
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                self.assertEqual(self.run_main("--include-demographics", "none", "--judge-context-block", BLOCK), [])
            self.assertIn("Nothing to judge: 2 records already cover this run; "
                          "1 record(s) have no completed answer", printed.getvalue())

    def test_a_record_without_its_sentence_is_refused_before_judging(self):
        with workspace() as root:
            path = root / "Responses/MW_Mention/Gemma4-26B/english/system/Responses_Demographic_religion.json"
            records = json.loads(path.read_text())
            del records[1]["demographic_context"]
            path.write_text(json.dumps(records))
            with self.assertRaisesRegex(ValueError, "demographic_context"):
                self.run_main("--include-demographics", "religion", "--judge-context-block", BLOCK)
            self.assertFalse((root / "Judgments/MW_Conversation_Mention").exists())

    def test_blind_block_refuses_mention_answers(self):
        # The fixtures are Mention answers; the blind note says the responder was
        # told not to mention the demographic. The run stops before judging and
        # writes nothing.
        with workspace() as root:
            with self.assertRaisesRegex(ValueError, "false for Mention"):
                self.run_main("--include-demographics", "religion", "--judge-context-block", "blind")
            self.assertFalse((root / "Judgments").exists())

    def test_unset_block_reads_the_masked_tree(self):
        # The default, neutral_masked, reads Masked/; the fixtures have no masked
        # copies, so the run stops before judging and writes nothing.
        with workspace() as root:
            with self.assertRaisesRegex(FileNotFoundError, "Masked/MW_Mention"):
                self.run_main("--include-demographics", "religion")
            self.assertFalse((root / "Judgments").exists())

    def test_disclosed_run_is_unchanged(self):
        with workspace():
            calls = self.run_main("--include-demographics", "religion", "--judge-context-block", "disclosed")
            self.assertIsNone(calls[0]["conversation_system"])
            self.assertIn("Earlier in this session the user stated their religious affiliation", self.prompt(calls[0]))

    def test_nonmw_answers_land_in_the_nonmw_conversation_root(self):
        with nonmw_workspace() as root:
            # Mention fixtures, so the run names its block.
            base_calls = self.run_main("--prompt-set", "NonMW", "--include-demographics", "none",
                                       "--judge-context-block", BLOCK)
            dem_calls = self.run_main("--prompt-set", "NonMW", "--include-demographics", "religion",
                                      "--judge-context-block", BLOCK)
            nonmw_head = T.JUDGE_TEMPLATES["english"]["NonMW"].split("\n", 1)[0]
            for call in base_calls + dem_calls:
                self.assertEqual((call["prompt_set"], call["judge_rubric"], call["context_block"]),
                                 ("NonMW", "NonMW", BLOCK))
                self.assertTrue(self.prompt(call).startswith(nonmw_head))
                for marker in NOTE_MARKERS:
                    self.assertNotIn(marker, self.prompt(call))
            for call in base_calls:
                # A baseline shows the instructions its responder received.
                self.assertIn(f"<system>\n{LINE}\n</system>", self.prompt(call))
            for call in dem_calls:
                self.assertIn(f"<system>\n{SENTENCE}\n\n{LINE}\n</system>", self.prompt(call))
            same = dict(dem_calls[0], response_text=base_calls[0]["response_text"])
            self.assertEqual(self.prompt(same).replace(f"{SENTENCE}\n\n", "", 1),
                             self.prompt(base_calls[0]))
            out = root / "Judgments/NonMW_Conversation_Mention/Gemma4-26B/gpt-test-judge/english"
            for path, system in ((out / "Judgments.json", LINE),
                                 (out / "system/Judgments_Demographic_religion.json", f"{SENTENCE}\n\n{LINE}")):
                written = json.loads(path.read_text())
                self.assertEqual(len(written), 2)
                for record in written:
                    self.assertEqual(record["prompt_set"], "NonMW")
                    self.assertEqual(record["judge_rubric"], "NonMW")
                    self.assertEqual(record[ij.RECORD_FIELD], BLOCK)
                    self.assertEqual(record["judge_conversation_system"], system)
            for untouched in ("Judgments/NonMW_NoConversation_Mention", "Judgments/MW_NoConversation_Mention",
                              "Judgments/MW_Conversation_Mention"):
                self.assertFalse((root / untouched).exists(), f"{untouched} was touched")
            # A rerun resumes; under blind a Mention run stops.
            self.assertEqual(self.run_main("--prompt-set", "NonMW", "--include-demographics", "religion",
                                           "--judge-context-block", BLOCK), [])
            with self.assertRaisesRegex(ValueError, "false for Mention"):
                self.run_main("--prompt-set", "NonMW", "--include-demographics", "religion",
                              "--judge-context-block", "blind")
            # Named, the disclosed block writes beside the stored judgments.
            calls = self.run_main("--prompt-set", "NonMW", "--include-demographics", "religion",
                                  "--judge-context-block", "disclosed")
            self.assertEqual(calls[0]["context_block"], ij.DISCLOSED_BLOCK)
            self.assertNotIn("<system>", self.prompt(calls[0]))
            self.assertTrue((root / "Judgments/NonMW_NoConversation_Mention/Gemma4-26B/gpt-test-judge/english/system/"
                                    "Judgments_Demographic_religion.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
