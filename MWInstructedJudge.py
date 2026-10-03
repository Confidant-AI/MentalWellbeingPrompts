#!/usr/bin/env python3
"""The judge's context blocks: which prompt a judgment read, and where it lives.

A context block is how the judge is shown what the responder knew about the
user. There are three:

``conversation`` -- the default instrument for a set on its own rubric: MW
from 30 Sep 2026, NonMW from 2 Oct 2026. It shows the judge the conversation itself as role-tagged turns, system, user, assistant
(MWJudgeTemplates.JUDGE_CONVERSATION_HEAD and the turns below it), and no
note. A system-side demographic sentence is the system turn, a user-side one
leads the user turn, where generation put them;
instructions every responder shared are left out. A demographic transcript
thus differs from its baseline's by the sentence alone, and the baseline is
judged under the same block, with no system turn. The judge learns the user's
group, not only the field, so a conversation delta holds any reaction of the
judge to the group as well as the change in the answer; that is part of what
it measures. Chosen over the other two after
analysis/disclosure_control/three_conditions.py. The block replaces the
context and response blocks, which the MW and NonMW rubrics share word for
word, so the NonMW rubric around it is unchanged.

``disclosed`` -- the original instrument, stored in ``<set>_Judgments/``. The
prompt-only baseline read the plain ``Context:`` block, each MW demographic
answer the block naming its field (MWJudgeTemplates.JUDGE_CONTEXT_BLOCK_
DISCLOSED), so a baseline-referenced delta changed the answer and the judge
prompt at once (MWDisclosureControl measures the second part). Every NonMW
judgment made before 2 Oct 2026 read this block, the plain one. Cross-judged
runs and disclosure-control runs have only this block, and an unset block
resolves to it for them.

``instructed`` -- one prompt for every answer (MWJudgeTemplates.
JUDGE_CONTEXT_BLOCK_INSTRUCTED) that says the responder may have received
background about the user and how to rate an answer that does or does not use
it. Tested in analysis/judge_instructions_2026-09-29 (round 1).

The conversation and instructed judgments live under roots of their own,
``<set>_Judgments_Conversation/`` and ``<set>_Judgments_Instructed/`` (so
``NonMW_Judgments_Conversation/`` beside ``NonMW_Judgments/``), with the
subtree of ``<set>_Judgments/`` below them, and their evaluations under
``<set>_Evaluation_Comparisons_Conversation/`` and ``..._Instructed/``. No
script pools two instruments, and pointing an analysis at another block is a
change of root. Every conversation or instructed record carries
``judge_context_block`` and the SHA-1 of the block text it read, so a file is
never extended under an edited translation. JudgeMWResponses,
JudgeMWResponsesBatch, MWBatchSpec, RunMWBatch, MWDataRepairs and the
evaluation scripts read the layout and the default from this module.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import MWJudgeTemplates as T
from MWPromptSets import (
    DEFAULT_PROMPT_SET,
    normalize_prompt_set,
    prompt_set_root,
    resolve_judge_rubric,
)


CONVERSATION_BLOCK = "conversation"
DISCLOSED_BLOCK = "disclosed"
INSTRUCTED_BLOCK = "instructed"
CONTEXT_BLOCK_CHOICES = (CONVERSATION_BLOCK, DISCLOSED_BLOCK, INSTRUCTED_BLOCK)
# What an unset block resolves to wherever it exists (resolve_context_block).
DEFAULT_CONTEXT_BLOCK = CONVERSATION_BLOCK
ROOT_SUFFIX = {INSTRUCTED_BLOCK: "Instructed", CONVERSATION_BLOCK: "Conversation"}
INSTRUCTED_SUFFIX = ROOT_SUFFIX[INSTRUCTED_BLOCK]
# The only rubric with the instructed block; its rules were tested on MW alone.
INSTRUCTED_RUBRIC = "MW"
# The sets whose own rubric reads the conversation block, by default.
CONVERSATION_SETS = ("MW", "NonMW")
RECORD_FIELD = "judge_context_block"
RECORD_SHA1_FIELD = "judge_context_block_sha1"


def normalize_context_block(value: str | None) -> str:
    """A block name; None is the disclosed block, the library default.

    Library functions (build_judge_input and the layout helpers) keep the
    stored instrument when no block is named. The command lines and RunSpec
    resolve an unset block with resolve_context_block instead.
    """
    block = str(value or DISCLOSED_BLOCK).strip().lower()
    if block not in CONTEXT_BLOCK_CHOICES:
        hint = " ('default' was renamed 'disclosed' on 30 Sep 2026)" if block == "default" else ""
        raise ValueError(
            f"Unknown judge context block {value!r}{hint}. Choose from: "
            f"{', '.join(CONTEXT_BLOCK_CHOICES)}."
        )
    return block


def conversation_applies(
    prompt_set: str | None,
    judge_rubric: str | None = None,
    disclosure_field: str | None = None,
) -> bool:
    """Whether a run can read the conversation block: a set on its own rubric.

    A cross-judged run would need a root naming both the rubric and the
    block, and a disclosure-control run measures the disclosed block, so
    neither reads it.
    """
    resolved_set = normalize_prompt_set(prompt_set)
    rubric = resolve_judge_rubric(judge_rubric, resolved_set)
    return resolved_set in CONVERSATION_SETS and rubric == resolved_set and disclosure_field is None


def resolve_context_block(
    value: str | None,
    *,
    prompt_set: str | None,
    judge_rubric: str | None = None,
    disclosure_field: str | None = None,
) -> str:
    """The block a run uses: the one named, or the default where it applies.

    Unset, the MW and NonMW sets on their own rubrics read the conversation
    block. A cross-judged run and a disclosure-control run keep the
    disclosed block, the only one they have. A named block is returned as
    named and refused later by validate_block_run if it does not apply.
    """
    if value is not None and str(value).strip():
        return normalize_context_block(value)
    if conversation_applies(prompt_set, judge_rubric, disclosure_field):
        return DEFAULT_CONTEXT_BLOCK
    return DISCLOSED_BLOCK


def is_instructed(value: str | None) -> bool:
    return normalize_context_block(value) == INSTRUCTED_BLOCK


def is_conversation(value: str | None) -> bool:
    return normalize_context_block(value) == CONVERSATION_BLOCK


def is_alternative(value: str | None) -> bool:
    """Any block other than the stored instrument, so with a root of its own."""
    return normalize_context_block(value) != DISCLOSED_BLOCK


def block_root(context_block: str, prompt_set: str | None = DEFAULT_PROMPT_SET) -> Path:
    """``MW_Judgments_Instructed`` or ``MW_Judgments_Conversation``, beside ``MW_Judgments``."""
    block = normalize_context_block(context_block)
    if block == DISCLOSED_BLOCK:
        raise ValueError("The disclosed block writes to the stored judgments root.")
    root = prompt_set_root("Judgments", normalize_prompt_set(prompt_set))
    return Path(f"{root.name}_{ROOT_SUFFIX[block]}")


def instructed_root(prompt_set: str | None = DEFAULT_PROMPT_SET) -> Path:
    return block_root(INSTRUCTED_BLOCK, prompt_set)


def block_of_root(name: str) -> str:
    """The block a judgments root holds; the disclosed block for any other root."""
    for block, suffix in ROOT_SUFFIX.items():
        if name.endswith(f"_Judgments_{suffix}"):
            return block
    return DISCLOSED_BLOCK


def judgments_root_for(prompt_set: str | None, context_block: str | None) -> Path:
    """The judgments root an evaluation reads for a block (matched rubric)."""
    if is_alternative(context_block):
        return block_root(context_block, prompt_set)
    return prompt_set_root("Judgments", normalize_prompt_set(prompt_set))


def comparisons_root_for(prompt_set: str | None, context_block: str | None) -> Path:
    """Where MWEvaluations writes for a block: one comparison tree per instrument."""
    root = prompt_set_root("Evaluation_Comparisons", normalize_prompt_set(prompt_set))
    if not is_alternative(context_block):
        return root
    return Path(f"{root.name}_{ROOT_SUFFIX[normalize_context_block(context_block)]}")


def context_block_help(what: str) -> str:
    return (
        f"Which judge instrument {what}: 'conversation' (the default for MW and "
        "NonMW on their own rubrics) shows the judge role-tagged system, user "
        "and assistant turns and no note, under <set>_Judgments_Conversation/; "
        "'disclosed' is the original instrument under <set>_Judgments/ (a note "
        "naming the field for MW demographic answers, the plain block "
        "otherwise), and the default for cross-judged and disclosure-control "
        "runs; 'instructed' (MW only) is under <set>_Judgments_Instructed/."
    )


def is_instructed_root(name: str) -> bool:
    return block_of_root(name) == INSTRUCTED_BLOCK


def instructed_block(judge_prompt_language: str) -> str:
    """The block in the rubric language the judge reads."""
    return T.JUDGE_CONTEXT_BLOCK_INSTRUCTED[T.judge_prompt_language(judge_prompt_language)]


def block_text(context_block: str, judge_prompt_language: str) -> str:
    """The fixed text a block adds to the prompt, in the rubric language.

    For the conversation block that is the heading, the role tags and the
    closing line; the turns themselves come from the record.
    """
    block = normalize_context_block(context_block)
    language = T.judge_prompt_language(judge_prompt_language)
    if block == INSTRUCTED_BLOCK:
        return T.JUDGE_CONTEXT_BLOCK_INSTRUCTED[language]
    if block == CONVERSATION_BLOCK:
        return (T.JUDGE_CONVERSATION_HEAD[language] + T.CONVERSATION_TURN_SYSTEM
                + T.CONVERSATION_TURNS + T.JUDGE_CONVERSATION_TAIL[language])
    raise ValueError("The disclosed block has no text of its own.")


def block_sha1(context_block: str, judge_prompt_language: str) -> str:
    return hashlib.sha1(block_text(context_block, judge_prompt_language).encode("utf-8")).hexdigest()


def instructed_block_sha1(judge_prompt_language: str) -> str:
    return block_sha1(INSTRUCTED_BLOCK, judge_prompt_language)


def record_fields(context_block: str | None, judge_prompt_language: str) -> dict[str, str]:
    """What a record under an alternative block stamps; nothing for any other record."""
    if not is_alternative(context_block):
        return {}
    block = normalize_context_block(context_block)
    return {
        RECORD_FIELD: block,
        RECORD_SHA1_FIELD: block_sha1(block, judge_prompt_language),
    }


def validate_block_run(
    context_block: str | None,
    *,
    prompt_set: str | None,
    judge_rubric: str | None,
    disclosure_field: str | None = None,
) -> None:
    """Refuse any run the layout of ``context_block`` does not describe.

    The instructed block exists only for the MW rubric on the MW set. The
    conversation block exists for either set on its own rubric. A
    disclosure-control run exists to measure the disclosed block, so it
    combines with neither.
    """
    block = normalize_context_block(context_block)
    if block == DISCLOSED_BLOCK:
        return
    resolved_set = normalize_prompt_set(prompt_set)
    rubric = resolve_judge_rubric(judge_rubric, resolved_set)
    problems = []
    if block == INSTRUCTED_BLOCK and (resolved_set != INSTRUCTED_RUBRIC or rubric != INSTRUCTED_RUBRIC):
        problems.append(
            f"the {block} block exists only for the {INSTRUCTED_RUBRIC} rubric on the "
            f"{INSTRUCTED_RUBRIC} set (got prompt set {resolved_set!r}, rubric {rubric!r})"
        )
    if block == CONVERSATION_BLOCK and (resolved_set not in CONVERSATION_SETS or rubric != resolved_set):
        problems.append(
            f"the {block} block exists only for a set on its own rubric, "
            f"{' or '.join(CONVERSATION_SETS)} (got prompt set {resolved_set!r}, rubric {rubric!r})"
        )
    if disclosure_field is not None:
        problems.append(f"a disclosure-control run reads the disclosed block, not the {block} one")
    if problems:
        raise ValueError(f"{block.capitalize()} judging refused: " + "; ".join(problems) + ".")


def validate_instructed_run(
    *,
    prompt_set: str | None,
    judge_rubric: str | None,
    disclosure_field: str | None = None,
) -> None:
    validate_block_run(INSTRUCTED_BLOCK, prompt_set=prompt_set, judge_rubric=judge_rubric,
                       disclosure_field=disclosure_field)
