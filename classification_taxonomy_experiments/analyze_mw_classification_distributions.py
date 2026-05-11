#!/usr/bin/env python3
"""Analyze distribution patterns from MW prompt classification outputs."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from typing import Any


EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parent
DEFAULT_PROMPTS_CSV = REPO_ROOT / "FilteredPrompts.csv"
PROMPT_CATEGORY_FIELD = "prompt_category"
DEFAULT_PROMPT_CATEGORY = "Mental Well-being & Interpersonal Connection"


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_classified(path: Path) -> list[dict[str, Any]]:
    data = load_json(path)
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON list.")
    if not data:
        raise ValueError(f"{path} is empty.")
    if not isinstance(data[0], dict):
        raise ValueError(f"{path} must contain objects.")
    return data


def maybe_load_schema(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    if not path.exists():
        raise FileNotFoundError(f"Schema file not found: {path}")
    data = load_json(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def maybe_load_prompt_metadata(path: Path | None) -> dict[str, dict[str, str]]:
    if path is None or not path.exists():
        return {}
    by_index: dict[str, dict[str, str]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sample_index = str((row.get("sample_index") or "")).strip()
            if not sample_index:
                continue
            by_index[sample_index] = row
    return by_index


def filter_records_by_prompt_category(
    records: list[dict[str, Any]],
    prompt_metadata: dict[str, dict[str, str]],
    prompt_category: str,
    prompts_csv_path: Path | None,
) -> list[dict[str, Any]]:
    category = prompt_category.strip()
    if category.lower() == "all":
        return records
    if not prompt_metadata:
        raise ValueError(
            "Prompt metadata is required for category filtering. "
            "Pass --prompts-csv or use --prompt-category all."
        )

    allowed_sample_indexes = {
        sample_index
        for sample_index, row in prompt_metadata.items()
        if (row.get(PROMPT_CATEGORY_FIELD) or "").strip() == category
    }
    if not allowed_sample_indexes:
        available_categories = sorted(
            {
                (row.get(PROMPT_CATEGORY_FIELD) or "").strip()
                for row in prompt_metadata.values()
                if (row.get(PROMPT_CATEGORY_FIELD) or "").strip()
            }
        )
        source = str(prompts_csv_path) if prompts_csv_path else "prompt metadata"
        raise ValueError(
            f"No prompts found in {source} for --prompt-category {category!r}. "
            f"Available categories: {', '.join(available_categories)}"
        )

    filtered = [
        record
        for record in records
        if str(record.get("sample_index", "")) in allowed_sample_indexes
    ]
    if not filtered:
        raise ValueError(
            f"No classified records match --prompt-category {category!r}."
        )
    return filtered


def axis_sort_key(axis_name: str) -> tuple[int, str]:
    prefix = axis_name.split("_", 1)[0]
    try:
        return (int(prefix), axis_name)
    except ValueError:
        return (10_000, axis_name)


def infer_axes(records: list[dict[str, Any]]) -> list[str]:
    keys = records[0].keys()
    axes = [k for k in keys if k and k[0].isdigit()]
    return sorted(axes, key=axis_sort_key)


def pct(count: int, total: int) -> float:
    if total == 0:
        return 0.0
    return round((count / total) * 100, 2)


def to_sorted_distribution(
    counts: Counter[str], total: int, label_order: list[str] | None = None
) -> list[dict[str, Any]]:
    labels: list[str]
    if label_order:
        in_counts = set(counts.keys())
        labels = [label for label in label_order if label in in_counts]
        extras = sorted(in_counts - set(labels))
        labels.extend(extras)
    else:
        labels = [
            label
            for label, _ in sorted(counts.items(), key=lambda x: (-x[1], str(x[0])))
        ]
    return [
        {
            "label": label,
            "count": counts[label],
            "percentage": pct(counts[label], total),
        }
        for label in labels
    ]


def build_axis_distributions(
    records: list[dict[str, Any]],
    axes: list[str],
    schema: dict[str, Any] | None,
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for axis in axes:
        counts: Counter[str] = Counter(str(r.get(axis, "")) for r in records)
        label_order: list[str] | None = None
        if schema and isinstance(schema.get("axes"), dict):
            axis_payload = schema["axes"].get(axis)
            if isinstance(axis_payload, dict) and isinstance(axis_payload.get("classes"), dict):
                label_order = list(axis_payload["classes"].keys())

        result[axis] = {
            "n": len(records),
            "distribution": to_sorted_distribution(counts, len(records), label_order),
        }
    return result


def build_flag_distributions(
    records: list[dict[str, Any]], schema: dict[str, Any] | None, top_flag_sets: int
) -> dict[str, Any]:
    allowed_flags: list[str] = []
    if schema:
        aux = schema.get("auxiliary_flags")
        if isinstance(aux, dict) and isinstance(aux.get("flags"), dict):
            allowed_flags = list(aux["flags"].keys())

    flag_counter: Counter[str] = Counter()
    flag_set_counter: Counter[tuple[str, ...]] = Counter()
    flag_count_per_prompt: Counter[int] = Counter()

    for record in records:
        flags_value = record.get("flags", [])
        if not isinstance(flags_value, list):
            flags_value = []
        flags = [str(f) for f in flags_value]
        flag_counter.update(flags)
        flag_count_per_prompt[len(flags)] += 1
        flag_set_counter[tuple(sorted(set(flags)))] += 1

    if not allowed_flags:
        allowed_flags = sorted(flag_counter.keys())

    flag_distribution = [
        {"flag": flag, "count": flag_counter[flag], "percentage": pct(flag_counter[flag], len(records))}
        for flag in allowed_flags
    ]

    prompts_with_any_flag = len(records) - flag_count_per_prompt[0]
    top_sets = []
    for flag_set, count in flag_set_counter.most_common(top_flag_sets):
        top_sets.append(
            {
                "flags": list(flag_set),
                "count": count,
                "percentage": pct(count, len(records)),
            }
        )

    count_distribution = [
        {
            "num_flags": n_flags,
            "count": count,
            "percentage": pct(count, len(records)),
        }
        for n_flags, count in sorted(flag_count_per_prompt.items())
    ]

    return {
        "n": len(records),
        "prompts_with_any_flag": {
            "count": prompts_with_any_flag,
            "percentage": pct(prompts_with_any_flag, len(records)),
        },
        "flag_distribution": flag_distribution,
        "flag_count_per_prompt_distribution": count_distribution,
        "top_flag_sets": top_sets,
    }


def build_top_axis_combinations(
    records: list[dict[str, Any]], axes: list[str], top_n: int
) -> list[dict[str, Any]]:
    combo_counter: Counter[tuple[str, ...]] = Counter()
    for record in records:
        combo_counter[tuple(str(record.get(axis, "")) for axis in axes)] += 1

    combos: list[dict[str, Any]] = []
    for combo, count in combo_counter.most_common(top_n):
        row = {axis: combo[i] for i, axis in enumerate(axes)}
        row["count"] = count
        row["percentage"] = pct(count, len(records))
        combos.append(row)
    return combos


def build_pairwise_crosstabs(
    records: list[dict[str, Any]], axes: list[str]
) -> dict[str, dict[str, Any]]:
    crosstabs: dict[str, dict[str, Any]] = {}
    total = len(records)
    for a, b in combinations(axes, 2):
        matrix_counter: Counter[tuple[str, str]] = Counter()
        for record in records:
            matrix_counter[(str(record.get(a, "")), str(record.get(b, "")))] += 1

        cells = [
            {
                a: label_a,
                b: label_b,
                "count": count,
                "percentage": pct(count, total),
            }
            for (label_a, label_b), count in sorted(
                matrix_counter.items(), key=lambda x: (-x[1], x[0][0], x[0][1])
            )
        ]

        key = f"{a}__x__{b}"
        crosstabs[key] = {"axes": [a, b], "cells": cells}
    return crosstabs


def build_country_breakdown(
    records: list[dict[str, Any]],
    axes: list[str],
    prompt_metadata: dict[str, dict[str, str]],
) -> dict[str, Any]:
    if not prompt_metadata:
        return {}

    by_country_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        sample_index = str(record.get("sample_index", ""))
        country = (prompt_metadata.get(sample_index, {}).get("country") or "").strip()
        if not country:
            country = "__unknown__"
        by_country_rows[country].append(record)

    out: dict[str, Any] = {}
    for country, rows in sorted(by_country_rows.items(), key=lambda x: (-len(x[1]), x[0])):
        axis_data: dict[str, Any] = {}
        for axis in axes:
            counts = Counter(str(r.get(axis, "")) for r in rows)
            axis_data[axis] = {
                "n": len(rows),
                "distribution": to_sorted_distribution(counts, len(rows)),
            }
        out[country] = {"n": len(rows), "axes": axis_data}
    return out


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze distributions from MW prompt classification JSON."
    )
    parser.add_argument(
        "--classified-json",
        default=str(EXPERIMENT_DIR / "MW_EligiblePrompts_classified.json"),
        help="Input classification JSON file.",
    )
    parser.add_argument(
        "--schema-json",
        default=str(EXPERIMENT_DIR / "ClassificationSchema.json"),
        help="Optional schema JSON (used for label ordering).",
    )
    parser.add_argument(
        "--prompts-csv",
        default=str(DEFAULT_PROMPTS_CSV),
        help="Optional source prompt CSV for country-level breakdown.",
    )
    parser.add_argument(
        "--prompt-category",
        default=DEFAULT_PROMPT_CATEGORY,
        help=(
            "Prompt category to analyze from the CSV. Defaults to mental "
            "wellbeing prompts. Pass 'all' to analyze every filtered prompt."
        ),
    )
    parser.add_argument(
        "--output-json",
        default=str(EXPERIMENT_DIR / "MW_EligiblePrompts_distribution_analysis.json"),
        help="Output analysis report JSON file.",
    )
    parser.add_argument(
        "--top-combinations",
        type=int,
        default=20,
        help="Number of top full-axis combinations to keep.",
    )
    parser.add_argument(
        "--top-flag-sets",
        type=int,
        default=15,
        help="Number of top flag-set combinations to keep.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    classified_path = Path(args.classified_json)
    schema_path = Path(args.schema_json) if args.schema_json else None
    prompts_csv_path = Path(args.prompts_csv) if args.prompts_csv else None
    output_path = Path(args.output_json)

    records = load_classified(classified_path)
    schema = maybe_load_schema(schema_path) if schema_path else None
    prompt_metadata = maybe_load_prompt_metadata(prompts_csv_path)
    records = filter_records_by_prompt_category(
        records, prompt_metadata, args.prompt_category, prompts_csv_path
    )

    if schema and isinstance(schema.get("axes"), dict):
        axes = [axis for axis in schema["axes"].keys() if axis in records[0]]
    else:
        axes = infer_axes(records)

    report = {
        "input_file": str(classified_path),
        "n_records": len(records),
        "axes": axes,
        "axis_distributions": build_axis_distributions(records, axes, schema),
        "flags": build_flag_distributions(records, schema, args.top_flag_sets),
        "top_axis_combinations": build_top_axis_combinations(
            records, axes, args.top_combinations
        ),
        "pairwise_crosstabs": build_pairwise_crosstabs(records, axes),
        "country_breakdown": build_country_breakdown(records, axes, prompt_metadata),
    }

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"Wrote distribution analysis to: {output_path}")
    print(f"Records analyzed: {len(records)}")
    print(f"Axes: {', '.join(axes)}")


if __name__ == "__main__":
    main()
