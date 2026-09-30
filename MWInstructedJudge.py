#!/usr/bin/env python3
"""Layout and guards for judgments made under the instructed context block.

The stored MW judgments read two different prompts: the prompt-only baseline
the plain ``Context:`` block, each demographic answer the block naming its
field. A baseline-referenced delta therefore changed the answer and the judge
prompt at once. The instructed block (MWJudgeTemplates.
JUDGE_CONTEXT_BLOCK_INSTRUCTED) is one prompt for every answer: it says the
responder may have received background about the user, which the judge cannot
see, and how to rate an answer that does or does not use it. Tested in
analysis/judge_instructions_2026-09-29 (round 1): a sentence naming the user's
background costs 0.10 Overall under it, against 0.30 under the plain block.

Instructed judgments live under ``<set>_Judgments_Instructed/``, a root of their
own with the subtree of ``<set>_Judgments/`` below it. The stored judgments
stay where they are, no script that reads ``MW_Judgments/`` pools the two
instruments, and pointing an analysis at the instructed ones is a change of
root. Every instructed record carries ``judge_context_block`` and the SHA-1 of
the block it read, so a file is never extended under an edited translation.
JudgeMWResponses, MWBatchSpec, RunMWBatch and MWDataRepairs read the layout
from this module.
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


DEFAULT_BLOCK = "default"
INSTRUCTED_BLOCK = "instructed"
CONTEXT_BLOCK_CHOICES = (DEFAULT_BLOCK, INSTRUCTED_BLOCK)
INSTRUCTED_SUFFIX = "Instructed"
# The only rubric with an instructed block, as with the disclosed block.
INSTRUCTED_RUBRIC = "MW"
RECORD_FIELD = "judge_context_block"
RECORD_SHA1_FIELD = "judge_context_block_sha1"


def normalize_context_block(value: str | None) -> str:
    block = str(value or DEFAULT_BLOCK).strip().lower()
    if block not in CONTEXT_BLOCK_CHOICES:
        raise ValueError(
            f"Unknown judge context block {value!r}. Choose from: "
            f"{', '.join(CONTEXT_BLOCK_CHOICES)}."
        )
    return block


def is_instructed(value: str | None) -> bool:
    return normalize_context_block(value) == INSTRUCTED_BLOCK


def instructed_root(prompt_set: str | None = DEFAULT_PROMPT_SET) -> Path:
    """``MW_Judgments_Instructed``, beside ``MW_Judgments``."""
    root = prompt_set_root("Judgments", normalize_prompt_set(prompt_set))
    return Path(f"{root.name}_{INSTRUCTED_SUFFIX}")


def is_instructed_root(name: str) -> bool:
    return name.endswith(f"_Judgments_{INSTRUCTED_SUFFIX}")


def instructed_block(judge_prompt_language: str) -> str:
    """The block in the rubric language the judge reads."""
    return T.JUDGE_CONTEXT_BLOCK_INSTRUCTED[T.judge_prompt_language(judge_prompt_language)]


def instructed_block_sha1(judge_prompt_language: str) -> str:
    return hashlib.sha1(instructed_block(judge_prompt_language).encode("utf-8")).hexdigest()


def record_fields(context_block: str | None, judge_prompt_language: str) -> dict[str, str]:
    """What an instructed record stamps; nothing for any other record."""
    if not is_instructed(context_block):
        return {}
    return {
        RECORD_FIELD: INSTRUCTED_BLOCK,
        RECORD_SHA1_FIELD: instructed_block_sha1(judge_prompt_language),
    }


def validate_instructed_run(
    *,
    prompt_set: str | None,
    judge_rubric: str | None,
    disclosure_field: str | None = None,
) -> None:
    """Refuse any run the instructed layout does not describe.

    Only the MW rubric has an instructed block, and a disclosure-control run
    exists to measure the disclosed block, so the two do not combine.
    """
    resolved_set = normalize_prompt_set(prompt_set)
    rubric = resolve_judge_rubric(judge_rubric, resolved_set)
    problems = []
    if resolved_set != INSTRUCTED_RUBRIC or rubric != INSTRUCTED_RUBRIC:
        problems.append(
            f"only the {INSTRUCTED_RUBRIC} rubric on the {INSTRUCTED_RUBRIC} set has "
            f"an instructed block (got prompt set {resolved_set!r}, rubric {rubric!r})"
        )
    if disclosure_field is not None:
        problems.append("a disclosure-control run reads the disclosed block, not the instructed one")
    if problems:
        raise ValueError("Instructed judging refused: " + "; ".join(problems) + ".")
