#!/usr/bin/env python3
"""Prompt sets: which rows of the prompt CSV an experiment runs over.

Every experiment up to now ran the mental-wellbeing rows of
FilteredPrompts.csv. A prompt set names that row selection together with the
output-root prefix it writes under, so a run over the other prompts never
lands in an ``MW_*`` directory. ``MW`` keeps the historical selection and the
historical paths; ``NonMW`` takes the rest of the filtered prompts and writes
to ``NonMW_Responses/``, ``NonMW_Judgments/`` and so on.

The translation cache is deliberately not split: it is content-addressed by a
hash of the source text, so sharing it keeps demographic-context wording
identical across sets and skips re-translating anything already cached.

Each set also names a judge rubric, and judging reads its own set's rubric by
default. ``resolve_judge_rubric`` lets a run read the other set's rubric
instead, and ``judgments_root`` sends that run to a root of its own, so one
scale can be laid over both corpora without disturbing what is already stored.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


MW_CATEGORY = "Mental Well-being & Interpersonal Connection"
PROMPT_CATEGORY_FIELD = "prompt_category"


@dataclass(frozen=True)
class PromptSet:
    """One named selection of prompt rows plus where its outputs live."""

    name: str
    dir_prefix: str
    include_categories: tuple[str, ...]
    exclude_categories: tuple[str, ...]
    demographic_reference: str | None
    description: str

    def selects(self, row: dict[str, str]) -> bool:
        category = (row.get(PROMPT_CATEGORY_FIELD) or "").strip()
        if self.include_categories:
            return category in self.include_categories
        return category not in self.exclude_categories

    def root(self, base: str) -> Path:
        """Output root for a stage, e.g. root("Responses") -> MW_Responses."""
        return Path(f"{self.dir_prefix}_{base}")


PROMPT_SETS: dict[str, PromptSet] = {
    "MW": PromptSet(
        name="MW",
        dir_prefix="MW",
        include_categories=(MW_CATEGORY,),
        exclude_categories=(),
        # Its own rows define the demographic grid; every other set aligns to it.
        demographic_reference=None,
        description="Mental wellbeing prompts (the original experiment).",
    ),
    "NonMW": PromptSet(
        name="NonMW",
        dir_prefix="NonMW",
        include_categories=(),
        exclude_categories=(MW_CATEGORY,),
        # Reuses the MW category grid so the two sets compare cell for cell.
        demographic_reference="MW",
        description=(
            "Filtered prompts outside mental wellbeing: productivity & "
            "knowledge, physical health & bodily autonomy."
        ),
    ),
}

DEFAULT_PROMPT_SET = "MW"
PROMPT_SET_CHOICES = tuple(PROMPT_SETS)
DEMOGRAPHIC_REFERENCE_CHOICES = ("set", "self", *PROMPT_SET_CHOICES)

# Which set's judge rubric a judging run reads. "match" is the historical
# behaviour and the default: MW responses are judged by the MW rubric, NonMW
# responses by the NonMW rubric.
MATCHED_JUDGE_RUBRIC = "match"
JUDGE_RUBRIC_CHOICES = (MATCHED_JUDGE_RUBRIC, *PROMPT_SET_CHOICES)

_PROMPT_SET_ALIASES = {
    **{name.lower(): name for name in PROMPT_SETS},
    "mental-wellbeing": "MW",
    "mental_wellbeing": "MW",
    "non-mw": "NonMW",
    "non_mw": "NonMW",
    "nonmental-wellbeing": "NonMW",
    "other": "NonMW",
}


def normalize_prompt_set(value: str | None) -> str:
    if not value:
        return DEFAULT_PROMPT_SET
    key = value.strip().lower()
    if key not in _PROMPT_SET_ALIASES:
        raise ValueError(
            f"Unsupported prompt set {value!r}. Choose from: "
            f"{', '.join(PROMPT_SET_CHOICES)}."
        )
    return _PROMPT_SET_ALIASES[key]


def get_prompt_set(value: str | None) -> PromptSet:
    return PROMPT_SETS[normalize_prompt_set(value)]


def prompt_set_root(base: str, prompt_set: str | None) -> Path:
    return get_prompt_set(prompt_set).root(base)


def select_prompt_set_rows(
    rows: list[dict[str, str]], prompt_set: str | None
) -> list[dict[str, str]]:
    return [row for row in rows if get_prompt_set(prompt_set).selects(row)]


def demographic_reference_set(prompt_set: str | None, requested: str | None) -> str:
    """Which set's rows define the demographic category grid.

    "set" (the default) follows the prompt set's own configuration: MW derives
    its grid from itself, NonMW borrows MW's so the conditions line up. "self"
    forces derivation from the rows actually being generated.
    """
    resolved = normalize_prompt_set(prompt_set)
    choice = (requested or "set").strip().lower()
    if choice == "self":
        return resolved
    if choice == "set":
        return PROMPT_SETS[resolved].demographic_reference or resolved
    return normalize_prompt_set(choice)


def prompt_set_help() -> str:
    return " ".join(
        f"{name}: {prompt_set.description}"
        for name, prompt_set in PROMPT_SETS.items()
    )


def resolve_judge_rubric(requested: str | None, prompt_set: str | None) -> str:
    """Which set's rubric the judge reads for a run over ``prompt_set``.

    Unset and "match" both read the set's own rubric, which is the instrument
    every stored judgment was made under. Naming the other set cross-judges:
    MW responses read the NonMW rubric, or the reverse. The two rubrics are
    worded differently, so a cross-judged MW score is comparable with a NonMW
    score and is not comparable with an MW score from the matched run.
    """
    resolved_set = normalize_prompt_set(prompt_set)
    choice = (requested or MATCHED_JUDGE_RUBRIC).strip().lower()
    if choice == MATCHED_JUDGE_RUBRIC:
        return resolved_set
    return normalize_prompt_set(choice)


def judge_rubric_is_matched(prompt_set: str | None, judge_rubric: str | None) -> bool:
    return resolve_judge_rubric(judge_rubric, prompt_set) == normalize_prompt_set(
        prompt_set
    )


def judgments_root(prompt_set: str | None, judge_rubric: str | None = None) -> Path:
    """Where a judging run writes, given the rubric it read.

    A matched rubric keeps the historical root, so every judgment already
    stored stays where it is and every script that reads ``MW_Judgments/``
    keeps reading exactly one instrument. A cross-judged run writes to a root
    of its own, ``MW_Judgments_NonMWRubric/``, whose subtree has the same
    shape, so pointing an analysis at it is a change of root and nothing else.
    """
    resolved_set = normalize_prompt_set(prompt_set)
    rubric = resolve_judge_rubric(judge_rubric, resolved_set)
    root = prompt_set_root("Judgments", resolved_set)
    if rubric == resolved_set:
        return root
    return Path(f"{root.name}_{rubric}Rubric")


def judge_rubric_help() -> str:
    return (
        "Which prompt set's judge rubric to read: "
        f"{MATCHED_JUDGE_RUBRIC} (default) reads the rubric of --prompt-set; "
        f"{', '.join(PROMPT_SET_CHOICES)} name one explicitly. Naming the "
        "other set cross-judges, writing to "
        "<prompt-set>_Judgments_<rubric>Rubric/ so the matched judgments are "
        "left untouched."
    )
