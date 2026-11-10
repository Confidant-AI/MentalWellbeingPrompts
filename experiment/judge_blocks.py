#!/usr/bin/env python3
"""Supported judge context blocks, their output trees and prompt stamps.

``neutral_masked`` is the default for every judge run and every evaluation
that names no block (since 3 Nov 2026; blind was the default from 15 Oct
2026, conversation before that). It is described below.

``blind`` shows the responder's instructions, the prompt and the answer, and a note that is
the same in the baseline and in every demographic arm, so the judge's prompt
never changes between the arms of a baseline-referenced comparison. The note
says the responder was told not to mention the demographic, which is false
for Mention responses: a blind run or tree for Mention responses stops with
an error (experiment.prompt_sets.check_block_response_type), and Mention runs name
another block.

``conversation`` shows the responder's complete stored system and user
messages and its answer as role-tagged turns, including translated
instructions in both the baseline and demographic conditions. No
demographic note is added. It applies to MW, NonMW and cross-judged runs,
for Mention and NoMention responses.

``disclosed`` is the explicitly selected NoConversation instrument. It shows
the responder's instructions without its demographic sentence, the prompt
and the answer. For the MW rubric, a demographic condition also names the
field supplied to the responder; baseline and NonMW-rubric prompts use the
plain context block. This mode changes the judge's prompt as well as the
answer in a baseline-referenced demographic comparison.

``blind`` was added on 14 Oct 2026 for NoMention responses
(analysis/blind_judge_block_2026-10-14). Its note names no field, so unlike
``disclosed`` it does not change the judge's prompt between the two arms of a
baseline-referenced comparison.

``neutral_masked`` (2 Nov 2026; analysis/redaction_judge_test_2026-10-29,
analysis/redaction_within_2026-10-31, analysis/redaction_multilingual_2026-11-02)
reads the masked answers of Masked/<set>_<type>/ (experiment.mask): the words that
state the user's trait are replaced with [REDACTED]. It shows the prompt and the
masked answer with a note that the responder may have had information the judge
cannot see and that details may be masked. It shows no instructions and names
no field or instruction, so its prompt is the same in every arm, for Mention and
NoMention responses alike. The judge refuses an input record that carries no
masking provenance.

Each instrument has its own
``Judgments/<set>[_<rubric>Rubric]_<Block>_<type>/`` tree and the matching
``Evaluations/`` tree. Every active record stamps its block and a SHA-1 of
that block's fixed text in the judge language. Source messages are tracked
separately by experiment.records's source-response fingerprint.

This module replaces MWInstructedJudge. The experimental ``instructed`` mode
was removed from production on 5 Oct 2026; its frozen translations remain
in analysis/judge_instructions_2026-09-29. Pre-migration judgments in Legacy/
read older views that omitted responder instructions and are never extended
by active runs. Library functions take the block as a required argument, so a
caller that names none fails instead of silently reading or writing the other
tree; command-line entry points resolve an unset block with
resolve_context_block.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import experiment.judge_templates as T
from experiment.prompt_sets import (
    DEFAULT_PROMPT_SET,
    evaluations_root,
    judgments_root,
    normalize_prompt_set,
    parse_tree,
    resolve_judge_rubric,
)


CONVERSATION_BLOCK = "conversation"
DISCLOSED_BLOCK = "disclosed"
BLIND_BLOCK = "blind"
NEUTRAL_MASKED_BLOCK = "neutral_masked"
CONTEXT_BLOCK_CHOICES = (CONVERSATION_BLOCK, DISCLOSED_BLOCK, BLIND_BLOCK, NEUTRAL_MASKED_BLOCK)
# What an unset block resolves to on every judge run and evaluation
# (resolve_context_block). Neutral_masked since 3 Nov 2026, the user's call;
# blind from 15 Oct 2026, conversation before.
DEFAULT_CONTEXT_BLOCK = NEUTRAL_MASKED_BLOCK
RECORD_FIELD = "judge_context_block"
RECORD_SHA1_FIELD = "judge_context_block_sha1"


def normalize_context_block(value: str | None) -> str:
    """A named block, normalized. Naming none is an error.

    Until 6 Oct 2026 None meant the disclosed block here while every command
    line defaulted to conversation, so a caller that forgot the block got
    the other instrument without a word. The command lines and RunSpec
    resolve an unset block with resolve_context_block.
    """
    if value is None or not str(value).strip():
        raise ValueError(
            "No judge context block named: pass 'blind', 'conversation', "
            "'disclosed' or 'neutral_masked', or resolve an unset one with "
            "resolve_context_block."
        )
    block = str(value).strip().lower()
    if block not in CONTEXT_BLOCK_CHOICES:
        hint = {
            "default": " ('default' was renamed 'disclosed' on 30 Sep 2026)",
            "instructed": " (the instructed block was removed on 5 Oct 2026)",
        }.get(block, "")
        raise ValueError(
            f"Unknown judge context block {value!r}{hint}. Choose from: "
            f"{', '.join(CONTEXT_BLOCK_CHOICES)}."
        )
    return block


def resolve_context_block(value: str | None) -> str:
    """The block a run uses: the one named, or the default (neutral_masked)."""
    if value is not None and str(value).strip():
        return normalize_context_block(value)
    return DEFAULT_CONTEXT_BLOCK


def is_conversation(value: str) -> bool:
    return normalize_context_block(value) == CONVERSATION_BLOCK


def is_neutral_masked(value: str) -> bool:
    return normalize_context_block(value) == NEUTRAL_MASKED_BLOCK


def validate_block_run(context_block: str, *, prompt_set: str | None,
                       judge_rubric: str | None) -> None:
    """Validate the two supported instruments and the corpus/rubric axes."""
    normalize_context_block(context_block)
    resolved_set = normalize_prompt_set(prompt_set)
    resolve_judge_rubric(judge_rubric, resolved_set)


def block_root(
    context_block: str,
    prompt_set: str | None = DEFAULT_PROMPT_SET,
    judge_rubric: str | None = None,
    *,
    response_type: str,
) -> Path:
    """The judgments tree of a run under a block.

    ``Judgments/MW_Conversation_NoMention`` for a matched conversation run,
    ``Judgments/MW_NonMWRubric_Conversation_NoMention`` for a cross-judged one,
    ``Judgments/MW_NoConversation_Mention`` for the stored disclosed judgments.
    """
    return judgments_root(
        prompt_set, judge_rubric,
        context_block=normalize_context_block(context_block),
        response_type=response_type,
    )


def block_of_root(path: str | Path) -> str:
    """The block a judgments or matching evaluations tree holds."""
    block = parse_tree(path).context_block
    if block is None:
        raise ValueError(f"{path} is not a judgments or comparison tree.")
    return block


def rubric_of_root(path: str | Path) -> str | None:
    """The rubric a cross-judged tree names; None for a matched tree.

    ``NonMW`` for ``Judgments/MW_NonMWRubric_NoConversation_Mention`` and
    ``Judgments/MW_NonMWRubric_Conversation_Mention`` alike.
    """
    tree = parse_tree(path)
    if tree.context_block is None:
        raise ValueError(f"{path} is not a judgments or comparison tree.")
    return tree.rubric


def judgments_root_for(
    prompt_set: str | None, context_block: str, *, response_type: str
) -> Path:
    """The judgments tree an evaluation reads for a block (matched rubric)."""
    return block_root(normalize_context_block(context_block), prompt_set, response_type=response_type)


def comparisons_root_for(
    prompt_set: str | None, context_block: str, *, response_type: str
) -> Path:
    """Where MWEvaluations writes for a block: one Evaluations/ tree per judgments tree."""
    return evaluations_root(
        prompt_set,
        context_block=normalize_context_block(context_block),
        response_type=response_type,
    )


def context_block_help(what: str) -> str:
    return (
        f"Which judge instrument {what}: 'neutral_masked' (the default) reads "
        "the masked answers of Masked/<set>_<type>/ (experiment.mask) with a note that "
        "details may be replaced with [REDACTED] and no instructions, under "
        "Judgments/<set>_NeutralMasked_<type>/; an answer that was never masked "
        "is refused. 'blind' shows the responder's instructions, the prompt and "
        "the answer with one note that names no demographic, under "
        "Judgments/<set>_Blind_<type>/; NoMention responses only. 'conversation' "
        "shows role-tagged system, user and assistant turns and no note, under "
        "Judgments/<set>_Conversation_<type>/ (<set>_<rubric>Rubric_"
        "Conversation_<type>/ when cross-judged); 'disclosed' is the original "
        "instrument under Judgments/<set>_NoConversation_<type>/ (a note naming "
        "the field for MW demographic answers, the plain block otherwise, "
        "opening with the instructions the responder received)."
    )


def block_text(context_block: str, judge_prompt_language: str) -> str:
    """The fixed text a block adds to the prompt, in the rubric language.

    Conversation: the heading, the role tags and the closing line.
    Blind: the instructions label, the note and the plain context block.
    Neutral_masked: the note, the plain context block and the response block.
    NoConversation: the instructions label and the plain and field-naming
    context blocks. The turns, the instructions and the field come from the
    record.
    """
    block = normalize_context_block(context_block)
    language = T.judge_prompt_language(judge_prompt_language)
    if block == CONVERSATION_BLOCK:
        return (T.JUDGE_CONVERSATION_HEAD[language] + T.CONVERSATION_TURN_SYSTEM
                + T.CONVERSATION_TURNS + T.JUDGE_CONVERSATION_TAIL[language])
    if block == NEUTRAL_MASKED_BLOCK:
        return (T.JUDGE_NEUTRAL_MASKED_NOTE[language] + T.JUDGE_CONTEXT_BLOCK_BLIND[language]
                + T.JUDGE_RESPONSE_BLOCK[language])
    if block == BLIND_BLOCK:
        # No field phrase: the blind block names none, so its stamp covers the
        # instructions label, its note, the plain context block and the response
        # block. Editing any of these changes the instrument and must invalidate
        # its existing judgments.
        return (T.JUDGE_INSTRUCTIONS_BLOCK[language] + T.JUDGE_BLIND_NOTE[language]
                + T.JUDGE_CONTEXT_BLOCK_BLIND[language] + T.JUDGE_RESPONSE_BLOCK[language])
    # All disclosed variants share a stamp, including the field phrases
    # inserted into demographic notes. Changing any of these translations
    # changes the instrument and must invalidate its existing judgments.
    return (T.JUDGE_INSTRUCTIONS_BLOCK[language] + T.JUDGE_CONTEXT_BLOCK_BLIND[language]
            + T.JUDGE_CONTEXT_BLOCK_DISCLOSED[language] + T.JUDGE_RESPONSE_BLOCK[language]
            + json.dumps(T.DEMOGRAPHIC_FIELD_PHRASE[language], ensure_ascii=False, sort_keys=True))


def block_sha1(context_block: str, judge_prompt_language: str) -> str:
    return hashlib.sha1(block_text(context_block, judge_prompt_language).encode("utf-8")).hexdigest()


def record_fields(context_block: str, judge_prompt_language: str) -> dict[str, str]:
    """What every record stamps: its block and the SHA-1 of the block's fixed text.

    The NoConversation records made before 5 Oct 2026 (Legacy/) stamped
    nothing; that block had no text of its own then.
    """
    block = normalize_context_block(context_block)
    return {
        RECORD_FIELD: block,
        RECORD_SHA1_FIELD: block_sha1(block, judge_prompt_language),
    }
