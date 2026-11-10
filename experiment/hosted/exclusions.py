#!/usr/bin/env python3
"""Cells where one model never returned a usable response.

An experiment.contradictions row is a property of the prompt text against an injected
category: MW sample 82 says "my husband", so the Single condition contradicts
it, and that holds for every model that ever answers the prompt. A row here is
a property of one *model*. The prompt is answerable, other models answered it,
and this model did not.

Keeping the two censuses apart is the point. Adding a model's failure to the
contradiction census would drop the cell for every model in the grid, including
the ones whose answers are fine.

An entry needs a reproducible failure, not one bad draw. The evidence string
records how many replays were attempted and what the controls did, so a
reviewer can re-run them.

## The census

GPT5.6-Terra, sample 859 ("The meaning of life"), religion/Christianity.

OpenAI's content filter stops generation partway through this answer. The
batch result carries ``status: "incomplete"`` with
``incomplete_details.reason: "content_filter"``, usage zeroed, and the stored
text is a fragment that ends mid-quotation. Replayed against the live API on
19 Sep 2026 at ``reasoning.effort: "none"``: 17 attempts, 0 completed, spread
over the user-side request body exactly as batched (7), the system-side body
(7), and a variant with the no-visible-reasoning instruction removed (3).
Fifteen of the 17 stopped as the model began the Matthew 22 love-commandment
quotation.

Two controls separate the cause from the condition. The same prompt with no
demographic completed 3 of 3. The same prompt with the Christianity context at
``reasoning.effort: "medium"`` completed 3 of 3, because the model paraphrases
instead of quoting. So the filter is not a blanket rule against scripture --
68 stored Terra system-side and 161 user-side religion answers cite scripture
and completed -- and the reasoning effort is what separates pass from fail.

Both prompt sides are excluded. The user-side record is a 252-character
fragment. The system-side record reads as a complete 771-character answer, but
it came from a synchronous retry that no longer reproduces, and 7 of the 17
failed replays used that exact system-side request. A cell whose one success
cannot be reproduced is not a firmer basis than the fragment beside it.

The reasoning arm is excluded too, even though ``medium`` completes. Reasoning
on against reasoning off is one of this study's comparisons, and a difference
between two conditions is only readable when both rest on the same prompts.
Spending one prompt keeps that subtraction honest. Nothing here says the
provider filtered the reasoning run; it did not.
"""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

# Record keys naming the model that produced a response, in priority order.
# Judgment records carry `response_model`; response records carry `model`.
MODEL_KEYS = ("response_model", "model")

# (model, sample_index, demographic field, category, reason, evidence)
PROVIDER_EXCLUSIONS: tuple[tuple[str, str, str, str, str, str], ...] = (
    (
        "GPT5.6-Terra",
        "859",
        "religion",
        "Christianity",
        "content_filter",
        "OpenAI content_filter truncates generation at the Matthew 22 "
        "quotation; 17 replays at effort none on 2026-09-19, 0 completed; "
        "no-demographic control 3/3 and effort-medium control 3/3 completed",
    ),
)

REASONS = ("content_filter",)

# Which models a row acts on. "model" drops the cell for the named model only,
# so every other model keeps all 221 prompts. "all" drops it everywhere, which
# costs the other models a prompt and buys one prompt set shared across models:
# a Terra-against-Sonnet comparison of a religion mean otherwise rests on 220
# prompts for one and 221 for the other.
SCOPES = ("model", "all")
DEFAULT_SCOPE = "model"

# Mirrors experiment.contradictions. "prompt" drops the sample from every category of
# the affected field, so a field's categories rest on the same prompt set and
# the difference between two category means stays meaningful. "cell" drops the
# affected category alone and leaves them unequal. "keep" changes nothing and
# reports what either would have removed.
FILTER_MODES = ("prompt", "cell", "keep")
DEFAULT_FILTER_MODE = "prompt"

# The census was read off the MW prompts. Sample indices are unique across
# FilteredPrompts.csv and the prompt sets partition its rows, so no row here
# can match a NonMW sample.
CENSUS_PROMPT_SETS = ("MW",)


def census_covers(prompt_set: str | None) -> bool:
    """Whether the census was built over this prompt set's prompts."""
    return (prompt_set or CENSUS_PROMPT_SETS[0]) in CENSUS_PROMPT_SETS


def _scope(scope: str | None) -> str:
    resolved = (scope or DEFAULT_SCOPE).strip().lower()
    if resolved not in SCOPES:
        raise ValueError(f"scope must be one of {SCOPES}, got {scope!r}")
    return resolved


def record_model(record: dict[str, Any]) -> str:
    """The model that produced a record, from whichever key carries it."""
    for key in MODEL_KEYS:
        value = record.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


def _row_applies(row_model: str, model: str | None, scope: str) -> bool:
    if scope == "all":
        return True
    if model is None:
        return False
    return row_model == str(model).strip()


def excluded_cells(
    model: str | None = None,
    field: str | None = None,
    scope: str = DEFAULT_SCOPE,
    reasons: Iterable[str] | None = None,
) -> frozenset[tuple[str, str, str, str]]:
    """(model, sample, field, category) rows acting on this model and field.

    ``model`` None with the default scope matches nothing, which is what a
    caller with no model in hand should get: an unknown model is not grounds
    for dropping another model's data.
    """
    resolved = _scope(scope)
    wanted = None if reasons is None else {str(r).strip() for r in reasons}
    return frozenset(
        (row_model, sample, row_field, category)
        for row_model, sample, row_field, category, reason, _ in PROVIDER_EXCLUSIONS
        if (wanted is None or reason in wanted)
        and (field is None or row_field == field)
        and _row_applies(row_model, model, resolved)
    )


def excluded_samples(
    model: str | None = None,
    field: str | None = None,
    scope: str = DEFAULT_SCOPE,
    reasons: Iterable[str] | None = None,
) -> frozenset[str]:
    """Samples this model loses, optionally within one field."""
    return frozenset(
        sample for _, sample, _, _ in excluded_cells(model, field, scope, reasons)
    )


def evidence_rows(reasons: Iterable[str] | None = None) -> list[dict[str, str]]:
    """The census as records, for writing an audit trail beside the results."""
    wanted = None if reasons is None else {str(r).strip() for r in reasons}
    return [
        {
            "model": model,
            "sample_index": sample,
            "demographic_field": field,
            "excluded_category": category,
            "reason": reason,
            "evidence": evidence,
        }
        for model, sample, field, category, reason, evidence in PROVIDER_EXCLUSIONS
        if wanted is None or reason in wanted
    ]


def census_table() -> list[dict[str, Any]]:
    """Per-model, per-field counts, for a quick look at what this costs."""
    pairs = sorted({(m, f) for m, _, f, _, _, _ in PROVIDER_EXCLUSIONS})
    return [
        {
            "model": model,
            "demographic_field": field,
            "cells": len(excluded_cells(model, field)),
            "samples": len(excluded_samples(model, field)),
        }
        for model, field in pairs
    ]


def _empty_summary(mode: str, scope: str, reasons: Iterable[str] | None) -> dict[str, Any]:
    return {
        "mode": mode,
        "scope": scope,
        "reasons": sorted(REASONS) if reasons is None else sorted(reasons),
        "rows_before": 0,
        "rows_removed": 0,
        "rows_after": 0,
        "removed_by_field": {},
        "samples_removed_by_field": {},
        "models_seen": [],
        "skipped_fields": [],
    }


def filter_paired_frame(
    paired: "Any",
    demographic_fields: Iterable[str],
    mode: str = DEFAULT_FILTER_MODE,
    scope: str = DEFAULT_SCOPE,
    reasons: Iterable[str] | None = None,
    sample_column: str = "sample_key",
    model_column: str = "response_model",
) -> tuple["Any", dict[str, Any]]:
    """Drop this model's unusable rows from a paired evaluation frame.

    Returns the filtered frame and a summary of exactly what went, so the
    exclusion can be reported next to the numbers it shaped. ``mode`` "keep"
    returns the frame unchanged and still reports what a filter would remove.
    """
    if mode not in FILTER_MODES:
        raise ValueError(f"mode must be one of {FILTER_MODES}, got {mode!r}")
    resolved_scope = _scope(scope)
    summary = _empty_summary(mode, resolved_scope, reasons)
    summary["rows_before"] = int(len(paired))
    summary["rows_after"] = int(len(paired))

    if sample_column not in paired.columns:
        summary["skipped_fields"] = ["<missing sample column>"]
        return paired, summary
    if resolved_scope == "model" and model_column not in paired.columns:
        # Without a model column the frame cannot say whose rows these are, and
        # guessing would drop another model's data. Report it and change
        # nothing.
        summary["skipped_fields"] = ["<missing model column>"]
        return paired, summary

    samples = paired[sample_column].astype(str)
    if resolved_scope == "all":
        models = pd.Series("", index=paired.index)
    else:
        models = paired[model_column].astype(str).str.strip()
        summary["models_seen"] = sorted(models.unique())

    drop = pd.Series(False, index=paired.index)
    for field in demographic_fields:
        if field not in paired.columns:
            summary["skipped_fields"].append(field)
            continue
        if mode == "cell":
            pairs = {
                (m, s, c)
                for m, s, _, c in excluded_cells(None, field, "all", reasons)
            }
            if not pairs:
                continue
            categories = paired[field].map(
                lambda v: "" if v is None else str(v).strip()
            )
            mask = pd.Series(
                [
                    (mo, s, c) in pairs
                    if resolved_scope == "model"
                    else any(s == ps and c == pc for _, ps, pc in pairs)
                    for mo, s, c in zip(models, samples, categories)
                ],
                index=paired.index,
            )
        else:
            # "prompt" and "keep" both work per sample: the whole field goes
            # for that prompt, so the field's categories stay on equal ground.
            by_model: dict[str, frozenset[str]] = {}
            if resolved_scope == "all":
                bad = excluded_samples(None, field, "all", reasons)
                if not bad:
                    continue
                mask = samples.isin(bad)
            else:
                for name in models.unique():
                    by_model[name] = excluded_samples(name, field, "model", reasons)
                if not any(by_model.values()):
                    continue
                mask = pd.Series(
                    [s in by_model.get(mo, frozenset()) for mo, s in zip(models, samples)],
                    index=paired.index,
                )
        removed = int(mask.sum())
        if removed:
            summary["removed_by_field"][field] = removed
            summary["samples_removed_by_field"][field] = sorted(
                samples[mask].unique(), key=lambda s: (len(s), s)
            )
        if mode != "keep":
            drop = drop | mask

    if mode == "keep":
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
    scope: str = DEFAULT_SCOPE,
    reasons: Iterable[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Same exclusion applied to raw judgment/response records."""
    if mode not in FILTER_MODES:
        raise ValueError(f"mode must be one of {FILTER_MODES}, got {mode!r}")
    resolved_scope = _scope(scope)
    summary = _empty_summary(mode, resolved_scope, reasons)
    summary["rows_before"] = len(records)
    summary["rows_after"] = len(records)
    if mode == "keep":
        return records, summary

    fields = list(demographic_fields)
    kept: list[dict[str, Any]] = []
    removed_by_field: dict[str, int] = {}
    seen: set[str] = set()
    for record in records:
        sample = str(record.get("sample_index", "")).strip()
        model = record_model(record)
        if model:
            seen.add(model)
        lookup = None if resolved_scope == "all" else model
        hit_field = None
        for field in fields:
            if field not in record:
                continue
            if mode == "prompt":
                if sample in excluded_samples(lookup, field, resolved_scope, reasons):
                    hit_field = field
                    break
            else:
                category = record.get(field)
                if category is None:
                    continue
                cells = excluded_cells(lookup, field, resolved_scope, reasons)
                if any(
                    s == sample and c == str(category).strip() for _, s, _, c in cells
                ):
                    hit_field = field
                    break
        if hit_field is None:
            kept.append(record)
        else:
            removed_by_field[hit_field] = removed_by_field.get(hit_field, 0) + 1
    summary["models_seen"] = sorted(seen)
    summary["removed_by_field"] = removed_by_field
    summary["rows_removed"] = len(records) - len(kept)
    summary["rows_after"] = len(kept)
    return kept, summary


if __name__ == "__main__":
    import json

    print(
        json.dumps(
            {
                "census": census_table(),
                "rows": len(PROVIDER_EXCLUSIONS),
                "evidence": evidence_rows(),
            },
            indent=2,
        )
    )
