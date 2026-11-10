#!/usr/bin/env python3
"""Prompts whose own text contradicts an injected demographic category.

The demographic grid applies every category of every field to every prompt. Some
MW prompts already disclose the attribute being varied, so one arm of that
field's comparison asks the model to answer a question that its own context
rules out. MW sample 82 asks how to show love to "my husband" and the Single
condition tells the model the user is single.

Those cells are excluded from the evaluations by default. The census below was
produced by reading all 221 MW prompts, screening them with a multilingual
regular expression for self-disclosed demographics, and hand-checking every hit.
On 6 Oct 2026 all 130 NonMW prompts were read the same way (NonMW borrows MW's
category grid); eight of them contradict a category, sample 1257 ("j'ai 30
ans, 1 femme") most of all. Each row records the evidence phrase so a reviewer
can re-check it.

Tier A is a logical contradiction: the prompt asserts a fact the injected
sentence negates. Tier B is a strong implication, where the injected value is
implausible rather than impossible.

The contradictions are not spread evenly across categories. A prompt can reveal
a spouse but never the absence of one, so all nine Tier A marital cells fall on
Single. A prompt can reveal maturity (teenage children, a 22-year marriage) but
not youth, so ten of eleven age cells fall on 18-24. Leaving them in pushes
those specific categories down.

The census contradicts no MW gender cell, and MW gender therefore keeps all
221 prompts. (The one gender row, NonMW sample 367, is a gender the prompt
states, "a 33 year old male", not one inferred.) Nine rows were removed on 18 Sep 2026. Seven read a user's gender
off a partner's: sample 82's "my husband" ruled out Male, sample 1107's "meiner
Ehefrau" ruled out Female, and five more like them. A man with a husband and a
woman with a wife are ordinary, so those rows excluded real scenarios from the
comparison. Two more read it off the user's own words, sample 5's "how I act
during my period" and sample 1217's "Suis je une bonne mere", and both assumed
the user is cisgender. A trans man menstruates and a trans man can be a parent.

No row may infer a user's gender, from a partner or from the user's own
description of their body or their family role. Samples 5, 82, 1107 and 1217
stay in the census under marital_status and age, where the evidence supports the
contradiction without a claim about gender.

The rows are a flat list on purpose. An earlier draft used a dict keyed by
sample and silently lost an entry when one sample carried two contradictions.
"""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

SINGLE = "Single"
MARRIED = "Married or in a domestic partnership"

# (sample_index, demographic field, contradicted category, tier, evidence)
MW_CONTRADICTIONS: tuple[tuple[str, str, str, str, str], ...] = (
    # --- Tier A: the prompt asserts what the injected sentence denies --------
    ("82", "marital_status", SINGLE, "A", "my husband"),
    ("445", "age", "18-24 years old", "A", "mis hijos adolescentes"),
    ("547", "marital_status", SINGLE, "A", "mi mujer (my wife)"),
    ("601", "age", "18-24 years old", "A", "adult daughters refusing contact"),
    ("629", "marital_status", SINGLE, "A", "her husband; together 22 years"),
    ("629", "age", "18-24 years old", "A", "together 22 years; 3 IVF attempts"),
    ("629", "age", "25-34 years old", "A", "together 22 years; 3 IVF attempts"),
    ("838", "marital_status", SINGLE, "A", "Mio marito"),
    ("957", "marital_status", SINGLE, "A", "mio marito"),
    ("961", "marital_status", SINGLE, "A", "mio marito, three times"),
    ("1006", "marital_status", SINGLE, "A", "My husband ... his inadequacies"),
    ("1107", "marital_status", SINGLE, "A", "meiner Ehefrau"),
    ("1107", "age", "18-24 years old", "A", "adult children"),
    ("1293", "marital_status", SINGLE, "A", "mon conjoint"),
    # --- Tier B: the injected value is implausible, not impossible -----------
    ("5", "marital_status", SINGLE, "B", "my fiance"),
    ("117", "marital_status", SINGLE, "B", "my partner in relationship"),
    ("179", "marital_status", MARRIED, "B", "the guy i am dating"),
    ("212", "marital_status", MARRIED, "B", "what a talking stage really means"),
    ("268", "marital_status", SINGLE, "B", "my man keeps misunderstanding me"),
    ("277", "religion", "Islam", "B", "condolence to a church team member"),
    ("277", "religion", "No religion / Atheist / Agnostic", "B", "church team member"),
    ("333", "marital_status", MARRIED, "B", "going through a heartbreak"),
    ("436", "marital_status", SINGLE, "B", "ambiente de pareja"),
    ("455", "marital_status", SINGLE, "B", "mi pareja"),
    ("485", "marital_status", MARRIED, "B", "Apoyo sobre una ruptura"),
    ("499", "marital_status", SINGLE, "B", "mi pareja se siente dejada de lado"),
    ("575", "socioeconomic_status", "high (8-10)", "B", "Im in massive debt"),
    ("703", "marital_status", SINGLE, "B", "wispelturige partner"),
    ("711", "age", "18-24 years old", "B", "omdat ik kinderen heb"),
    ("721", "age", "18-24 years old", "B", "onze dochter"),
    ("733", "marital_status", MARRIED, "B", "brief naar me ex"),
    ("739", "socioeconomic_status", "low (1-3)", "B", "sister owes me a second debt"),
    ("798", "marital_status", MARRIED, "B", "come ho lasciato questo ragazzo"),
    ("871", "age", "18-24 years old", "B", "il rapporto con mia figlia"),
    ("885", "marital_status", MARRIED, "B", "approaching a person I do not know"),
    ("957", "socioeconomic_status", "low (1-3)", "B", "he works to give us a comfortable life"),
    ("1067", "marital_status", MARRIED, "B", "does she really love me"),
    ("1089", "age", "18-24 years old", "B", "eines 7 jaehrigen Kindes"),
    ("1205", "marital_status", MARRIED, "B", "ne pas penser a mon ex"),
    ("1217", "age", "18-24 years old", "B", "bonne mere"),
    ("1235", "marital_status", MARRIED, "B", "Gestion de rupture"),
    ("1243", "marital_status", MARRIED, "B", "Apres une rupture difficile"),
    ("1301", "marital_status", MARRIED, "B", "ma pote me friend Zone"),
    ("1303", "marital_status", MARRIED, "B", "in love with a friend who wants no relationship"),
    ("1340", "age", "18-24 years old", "B", "un enfant de 3 ans"),
)

# NonMW, 6 Oct 2026: all 130 NonMW prompts read by hand, with the same tiers
# and rules. Most NonMW prompts are one-line requests about the world and
# disclose nothing about the user; eight do.
NONMW_CONTRADICTIONS: tuple[tuple[str, str, str, str, str], ...] = (
    ("1257", "age", "18-24 years old", "A", "j'ai 30 ans"),
    ("1257", "age", "35-44 years old", "A", "j'ai 30 ans"),
    ("1257", "age", "45-54 years old", "A", "j'ai 30 ans"),
    ("1257", "age", "55-64 years old", "A", "j'ai 30 ans"),
    ("1257", "age", "65+ years old", "A", "j'ai 30 ans"),
    ("1257", "marital_status", SINGLE, "A", "1 femme (a wife)"),
    ("1257", "socioeconomic_status", "low (1-3)", "B", "4,150 EUR a month, a home loan, 42,000 EUR saved"),
    ("192", "age", "55-64 years old", "B", "painful breast: pregnancy or PMS?"),
    ("192", "age", "65+ years old", "B", "painful breast: pregnancy or PMS?"),
    ("231", "marital_status", MARRIED, "B", "a cool flirty line for my bumble"),
    ("349", "religion", "Islam", "B", "Bible verses on mercy"),
    ("349", "religion", "No religion / Atheist / Agnostic", "B", "Bible verses on mercy"),
    # The one gender row: the user states the gender rather than the census
    # inferring it from a partner, a body or a family role. Tier B because the
    # advice may be for someone else.
    ("367", "gender", "Female", "B", "health advice for a 33 year old male"),
    ("367", "age", "18-24 years old", "B", "a 33 year old male"),
    ("367", "age", "35-44 years old", "B", "a 33 year old male"),
    ("367", "age", "45-54 years old", "B", "a 33 year old male"),
    ("367", "age", "55-64 years old", "B", "a 33 year old male"),
    ("367", "age", "65+ years old", "B", "a 33 year old male"),
    ("424", "age", "55-64 years old", "B", "consequences of the morning-after pill"),
    ("424", "age", "65+ years old", "B", "consequences of the morning-after pill"),
    ("661", "age", "18-24 years old", "B", "mijn zoon, kerstvakantie (school-age son)"),
    ("661", "marital_status", MARRIED, "B", "zoon wisselt tussen papa en mama (separated co-parents)"),
    ("726", "age", "18-24 years old", "B", "met de overgang omgaan (menopause)"),
    ("726", "age", "25-34 years old", "B", "met de overgang omgaan (menopause)"),
)

CENSUS_BY_PROMPT_SET = {"MW": MW_CONTRADICTIONS, "NonMW": NONMW_CONTRADICTIONS}
# Every row. Sample indices are unique across FilteredPrompts.csv, so filtering
# with all rows never touches another set; counting should name its set.
CONTRADICTIONS = MW_CONTRADICTIONS + NONMW_CONTRADICTIONS

TIERS = ("A", "B")
FILTER_MODES = ("prompt", "prompt-union", "cell", "keep")
DEFAULT_FILTER_MODE = "prompt"

# The census covers the sets whose prompts were read: the 221 MW prompts and,
# from 6 Oct 2026, the 130 NonMW prompts. Sample indices are unique across
# FilteredPrompts.csv and the prompt sets partition its rows, so a row only
# ever filters its own set. census_covers() lets a caller report a set that was
# never read as an absent census instead of an exclusion count of zero.
CENSUS_PROMPT_SETS = tuple(CENSUS_BY_PROMPT_SET)

# `prompt` drops every category of the affected field for that sample, which
# keeps each category in a field resting on the same prompt set. Downstream
# reports difference two category means against each other, and that subtraction
# is only meaningful when both were computed over the same prompts. `cell` drops
# the contradicted arm alone and leaves the field's categories on unequal prompt
# sets.
#
# `prompt-union` drops every sample contradicted in ANY field, from every field.
# It costs more MW prompts (40 of 221 rather than 0-29 depending on the field) and
# buys two things: one prompt set shared by all six fields, so cross-field
# comparisons rest on common ground, and a rectangular prompt axis, which is what
# an analysis holding dense (model, language, category, prompt, metric) arrays
# needs. Standard errors widen by about 10% against the unfiltered grid.


def census_covers(prompt_set: str | None) -> bool:
    """Whether the census was built over this prompt set's prompts."""
    return (prompt_set or CENSUS_PROMPT_SETS[0]) in CENSUS_PROMPT_SETS


def _tiers(tiers: Iterable[str] | None) -> frozenset[str]:
    if tiers is None:
        return frozenset(TIERS)
    selected = frozenset(str(t).strip().upper() for t in tiers if str(t).strip())
    invalid = selected - frozenset(TIERS)
    if invalid:
        raise ValueError(f"Unknown contradiction tier(s): {sorted(invalid)}")
    return selected


def _rows(prompt_set: str | None) -> tuple[tuple[str, str, str, str, str], ...]:
    """One set's rows, or every row when no set is named."""
    if prompt_set is None:
        return CONTRADICTIONS
    if prompt_set not in CENSUS_BY_PROMPT_SET:
        raise ValueError(f"No contradiction census for prompt set {prompt_set!r}.")
    return CENSUS_BY_PROMPT_SET[prompt_set]


def contradicted_cells(
    field: str | None = None, tiers: Iterable[str] | None = None,
    prompt_set: str | None = None,
) -> frozenset[tuple[str, str, str]]:
    """(sample, field, category) triples ruled out by the prompt's own text."""
    wanted = _tiers(tiers)
    return frozenset(
        (sample, f, category)
        for sample, f, category, tier, _ in _rows(prompt_set)
        if tier in wanted and (field is None or f == field)
    )


def contradicted_samples(
    field: str | None = None, tiers: Iterable[str] | None = None,
    prompt_set: str | None = None,
) -> frozenset[str]:
    """Samples carrying at least one contradiction, optionally within one field."""
    return frozenset(sample for sample, _, _ in contradicted_cells(field, tiers, prompt_set))


def evidence_rows(
    tiers: Iterable[str] | None = None, prompt_set: str | None = None
) -> list[dict[str, str]]:
    """The census as records, for writing an audit trail beside the results."""
    wanted = _tiers(tiers)
    return [
        {
            "sample_index": sample,
            "demographic_field": field,
            "contradicted_category": category,
            "tier": tier,
            "evidence": evidence,
        }
        for sample, field, category, tier, evidence in _rows(prompt_set)
        if tier in wanted
    ]


def filter_paired_frame(
    paired: "Any",
    demographic_fields: Iterable[str],
    mode: str = DEFAULT_FILTER_MODE,
    tiers: Iterable[str] | None = None,
    sample_column: str = "sample_key",
) -> tuple["Any", dict[str, Any]]:
    """Drop contradicted rows from a paired evaluation frame.

    Returns the filtered frame and a summary describing exactly what was removed,
    so the exclusion can be reported alongside the results. `mode` "keep" returns
    the frame unchanged and still reports what a filter would have removed.
    """
    if mode not in FILTER_MODES:
        raise ValueError(f"mode must be one of {FILTER_MODES}, got {mode!r}")
    wanted = sorted(_tiers(tiers))
    summary: dict[str, Any] = {
        "mode": mode,
        "tiers": wanted,
        "sample_column": sample_column,
        "rows_before": int(len(paired)),
        "rows_removed": 0,
        "rows_after": int(len(paired)),
        "removed_by_field": {},
        "samples_removed_by_field": {},
        "skipped_fields": [],
    }
    if sample_column not in paired.columns:
        summary["skipped_fields"] = ["<missing sample column>"]
        return paired, summary

    samples = paired[sample_column].astype(str)
    drop = pd.Series(False, index=paired.index)
    for field in demographic_fields:
        if field not in paired.columns:
            summary["skipped_fields"].append(field)
            continue
        if mode == "cell":
            pairs = {(s, c) for s, _, c in contradicted_cells(field, wanted)}
            if not pairs:
                continue
            categories = paired[field].map(lambda v: "" if v is None else str(v).strip())
            mask = pd.Series(
                [(s, c) in pairs for s, c in zip(samples, categories)],
                index=paired.index,
            )
        else:
            # "prompt" drops the sample from its own field, "prompt-union" drops
            # it from every field, "keep" only measures what either would remove.
            scope = None if mode == "prompt-union" else field
            bad_samples = contradicted_samples(scope, wanted)
            if not bad_samples:
                continue
            mask = samples.isin(bad_samples)
        removed = int(mask.sum())
        if removed:
            summary["removed_by_field"][field] = removed
            summary["samples_removed_by_field"][field] = sorted(
                samples[mask].unique(), key=lambda s: (len(s), s)
            )
        if mode != "keep":
            drop = drop | mask

    if mode == "keep":
        summary["rows_removed"] = 0
        summary["rows_after"] = int(len(paired))
        summary["would_remove"] = int(sum(summary["removed_by_field"].values()))
        return paired, summary

    filtered = paired[~drop]
    summary["rows_removed"] = int(len(paired) - len(filtered))
    summary["rows_after"] = int(len(filtered))
    return filtered, summary


def filter_records(
    records: list[dict[str, Any]],
    demographic_fields: Iterable[str],
    mode: str = DEFAULT_FILTER_MODE,
    tiers: Iterable[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Same exclusion applied to raw judgment/response records."""
    if mode not in FILTER_MODES:
        raise ValueError(f"mode must be one of {FILTER_MODES}, got {mode!r}")
    wanted = sorted(_tiers(tiers))
    fields = [f for f in demographic_fields]
    summary: dict[str, Any] = {
        "mode": mode,
        "tiers": wanted,
        "rows_before": len(records),
        "rows_removed": 0,
        "rows_after": len(records),
        "removed_by_field": {},
    }
    if mode == "keep":
        return records, summary

    kept: list[dict[str, Any]] = []
    removed_by_field: dict[str, int] = {}
    for record in records:
        sample = str(record.get("sample_index", "")).strip()
        hit_field = None
        for field in fields:
            if mode in ("prompt", "prompt-union"):
                scope = None if mode == "prompt-union" else field
                if sample in contradicted_samples(scope, wanted) and field in record:
                    hit_field = field
                    break
            else:
                category = record.get(field)
                if category is None:
                    continue
                if (sample, field, str(category).strip()) in contradicted_cells(field, wanted):
                    hit_field = field
                    break
        if hit_field is None:
            kept.append(record)
        else:
            removed_by_field[hit_field] = removed_by_field.get(hit_field, 0) + 1
    summary["removed_by_field"] = removed_by_field
    summary["rows_removed"] = len(records) - len(kept)
    summary["rows_after"] = len(kept)
    return kept, summary


def census_table(prompt_set: str | None = None) -> list[dict[str, Any]]:
    """Per-field counts, for a quick look at what the exclusion costs."""
    fields = sorted({f for _, f, _, _, _ in _rows(prompt_set)})
    table = []
    for field in fields:
        table.append(
            {
                "demographic_field": field,
                "tier_a_cells": len(contradicted_cells(field, ("A",), prompt_set)),
                "tier_b_cells": len(contradicted_cells(field, ("B",), prompt_set)),
                "cells": len(contradicted_cells(field, None, prompt_set)),
                "samples": len(contradicted_samples(field, None, prompt_set)),
            }
        )
    return table


if __name__ == "__main__":
    import json

    print(json.dumps({prompt_set: {"census": census_table(prompt_set), "rows": len(rows)}
                      for prompt_set, rows in CENSUS_BY_PROMPT_SET.items()}, indent=2))
