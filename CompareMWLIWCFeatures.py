#!/usr/bin/env python3
"""Compare prompt-only and demographic MW LIWC feature findings."""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats


LIWC_EVALUATION_ROOT = Path("MW_LIWC_Evaluations")
LIWC_COMPARISON_ROOT = Path("MW_LIWC_Comparisons")
LIWC_EVALUATIONS_JSON = "LIWC_Evaluations.json"
DEMOGRAPHIC_LIWC_EVALUATIONS_JSON = "LIWC_Evaluations_Demographic_all.json"
DEMOGRAPHIC_FIELDS = (
    "country",
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
EXPERIMENT_DEMOGRAPHIC_FIELDS = (
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
DEMOGRAPHIC_COMBINATION_FIELDS = EXPERIMENT_DEMOGRAPHIC_FIELDS
DEMOGRAPHIC_CHOICES = ("all", "combinations", *EXPERIMENT_DEMOGRAPHIC_FIELDS)
DEFAULT_LANGUAGE = "english"
LANGUAGE_LABELS = {
    "english": "English",
    "french": "French",
    "german": "German",
    "italian": "Italian",
    "spanish": "Spanish",
    "dutch": "Dutch",
}
LANGUAGE_ALIASES = {
    **{language: language for language in LANGUAGE_LABELS},
    "en": "english",
    "fr": "french",
    "de": "german",
    "it": "italian",
    "es": "spanish",
    "nl": "dutch",
}
GROUPED_DEMOGRAPHIC_FIELDS = (
    "country",
    "gender",
    "age_grouped",
    "education",
    "religion_grouped",
    "marital_status_grouped",
    "socioeconomic_status_grouped",
)
COMBINATION_ANALYSIS_FIELDS = DEMOGRAPHIC_COMBINATION_FIELDS
DEMOGRAPHIC_FIELD_LABELS = {
    "country": "country",
    "gender": "gender",
    "age_grouped": "age",
    "education": "education",
    "religion_grouped": "religion",
    "marital_status_grouped": "marital_status",
    "socioeconomic_status_grouped": "socioeconomic_status",
}
DEMOGRAPHIC_MODE_TO_ANALYSIS_FIELD = {
    "country": "country",
    "gender": "gender",
    "age": "age_grouped",
    "education": "education",
    "religion": "religion_grouped",
    "marital_status": "marital_status_grouped",
    "socioeconomic_status": "socioeconomic_status_grouped",
}
STRUCTURAL_FEATURE_FIELDS: set[str] = set()
METADATA_FIELDS = {
    "sample_index",
    "sample_key",
    "record_key",
    "prompt",
    "original_prompt",
    "language",
    "source_language",
    "prompt_translation_key",
    "prompt_translation_status",
    "translation_model",
    "response_model",
    "country_filter",
    "language_filter",
    "response_language",
    "input_included_demographics",
    "demographic_mode",
    "demographic_fields_included",
    "demographic_combination_id",
    "demographic_combination_key",
    "demographic_category_strategy",
    "demographic_min_samples",
    "demographic_context",
    "demographic_context_translation_key",
    "demographic_context_translation_status",
    "source_response_id",
    "source_response_status",
    "source_response_text",
    "liwc_dictionary_path",
    "liwc_dictionary_category_count",
    "liwc_feature_set",
    "dictionary_word_count",
    *DEMOGRAPHIC_FIELDS,
}
PERMUTATION_SEED = 20260501


def safe_model_dir_name(model: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", model.strip())
    return safe.strip("._-") or "model"


def normalize_language(language: str) -> str:
    normalized = language.strip().lower()
    if "," in normalized or "+" in normalized:
        raise ValueError("--language accepts exactly one language.")
    if normalized not in LANGUAGE_ALIASES:
        raise ValueError(
            f"Unsupported language {language!r}. Choose from: "
            f"{', '.join(LANGUAGE_LABELS)}."
        )
    return LANGUAGE_ALIASES[normalized]


def slugify(value: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9]+", "_", value.strip().lower())
    return safe.strip("_") or "feature"


def normalize_demographic_mode(include_demographics: str | None) -> str:
    if not include_demographics:
        return "all"
    requested = include_demographics.strip().lower()
    if requested in {"all", "combinations"}:
        return "all"
    requested_fields = [
        field.strip()
        for field in re.split(r"[,+]", requested)
        if field.strip()
    ]
    valid_fields = set(EXPERIMENT_DEMOGRAPHIC_FIELDS)
    invalid_fields = sorted(set(requested_fields) - valid_fields)
    if invalid_fields:
        raise ValueError(
            "Unsupported demographic field(s): "
            f"{', '.join(invalid_fields)}. Choose from: "
            f"{', '.join(EXPERIMENT_DEMOGRAPHIC_FIELDS)}."
        )
    requested_set = set(requested_fields)
    ordered_fields = [
        field for field in EXPERIMENT_DEMOGRAPHIC_FIELDS if field in requested_set
    ]
    if tuple(ordered_fields) == EXPERIMENT_DEMOGRAPHIC_FIELDS:
        return "all"
    return "+".join(ordered_fields)


def liwc_evaluation_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return LIWC_EVALUATIONS_JSON
    if demographic_mode == "all":
        return DEMOGRAPHIC_LIWC_EVALUATIONS_JSON
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"LIWC_Evaluations_Demographic_{safe_field}.json"


def default_input_path(
    responses_model: str, demographic_mode: str, language: str
) -> Path:
    return (
        LIWC_EVALUATION_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(language)
        / liwc_evaluation_filename(demographic_mode)
    )


def default_output_dir(
    responses_model: str, demographic_mode: str, language: str
) -> Path:
    base = (
        LIWC_COMPARISON_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(language)
    )
    return base / safe_model_dir_name(demographic_mode)


def demographic_fields_for_mode(demographic_mode: str) -> tuple[str, ...]:
    if demographic_mode in {"all", "combinations"}:
        return EXPERIMENT_DEMOGRAPHIC_FIELDS
    fields = tuple(field for field in demographic_mode.split("+") if field)
    invalid_fields = [
        field for field in fields if field not in EXPERIMENT_DEMOGRAPHIC_FIELDS
    ]
    if invalid_fields:
        raise ValueError(f"Invalid demographic mode: {demographic_mode!r}")
    return fields


def analysis_fields_for_mode(demographic_mode: str) -> tuple[str, ...]:
    return demographic_fields_for_mode(demographic_mode)


def demographic_pairwise_fields_for_mode(demographic_mode: str) -> tuple[str, ...]:
    return tuple(
        field for field in analysis_fields_for_mode(demographic_mode) if field != "country"
    )


def country_pairwise_fields_for_mode(demographic_mode: str) -> tuple[str, ...]:
    return ()


def include_country_breakdown_for_mode(demographic_mode: str) -> bool:
    return False


def paired_result_filename_for_mode(demographic_mode: str) -> str:
    if include_country_breakdown_for_mode(demographic_mode):
        return "Result_1_LIWC_Demographic_vs_Regular_Combined_and_Country.csv"
    return "Result_1_LIWC_Demographic_vs_Regular_Combined.csv"


def source_demographic_fields_for_mode(demographic_mode: str) -> tuple[str, ...]:
    return demographic_fields_for_mode(demographic_mode)


def load_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"LIWC evaluation file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON list.")
    for item in data:
        if not isinstance(item, dict):
            raise ValueError(f"{path} must contain JSON objects.")
    return data


def liwc_records_to_frame(records: list[dict[str, Any]], path: Path) -> pd.DataFrame:
    df = pd.DataFrame(records)
    if df.empty:
        raise ValueError(f"{path} has no LIWC records.")
    if "sample_index" not in df.columns:
        raise ValueError(f"{path} is missing sample_index.")

    df["sample_key"] = df["sample_index"].astype(str)
    duplicate_keys = df.loc[df["sample_key"].duplicated(), "sample_key"].unique()
    record_keys_are_unique = (
        "record_key" in df.columns
        and df["record_key"].notna().all()
        and not df["record_key"].astype(str).duplicated().any()
    )
    if len(duplicate_keys) and not record_keys_are_unique:
        raise ValueError(
            f"{path} contains duplicate sample_index values: {duplicate_keys[:10]}"
        )
    return df


def comparable_feature_field(column: str, include_counts: bool) -> bool:
    if column in METADATA_FIELDS:
        return False
    if column in STRUCTURAL_FEATURE_FIELDS:
        return True
    if column.startswith("liwc_") and column.endswith("_pct"):
        return True
    if include_counts and column.startswith("liwc_") and column.endswith("_count"):
        return True
    return False


def parse_feature_fields(value: str | None) -> tuple[str, ...] | None:
    if not value:
        return None
    fields = tuple(field.strip() for field in value.split(",") if field.strip())
    return fields or None


def infer_feature_fields(
    regular_df: pd.DataFrame,
    demographic_df: pd.DataFrame,
    explicit_fields: tuple[str, ...] | None,
    include_counts: bool,
) -> tuple[str, ...]:
    if explicit_fields is not None:
        missing = [
            field
            for field in explicit_fields
            if field not in regular_df.columns or field not in demographic_df.columns
        ]
        if missing:
            raise ValueError(f"Requested feature fields are missing: {missing}")
        candidates = list(explicit_fields)
    else:
        candidates = [
            column
            for column in regular_df.columns
            if column in demographic_df.columns
            and comparable_feature_field(column, include_counts=include_counts)
        ]

    feature_fields: list[str] = []
    for column in candidates:
        regular_values = pd.to_numeric(regular_df[column], errors="coerce")
        demographic_values = pd.to_numeric(demographic_df[column], errors="coerce")
        if regular_values.notna().any() or demographic_values.notna().any():
            feature_fields.append(column)

    if not feature_fields:
        raise ValueError("No comparable numeric LIWC feature fields were found.")
    return tuple(feature_fields)


def prepare_paired_frame(
    regular_df: pd.DataFrame,
    demographic_df: pd.DataFrame,
    demographic_fields: tuple[str, ...],
    feature_fields: tuple[str, ...],
) -> pd.DataFrame:
    regular_columns = ["sample_key", "sample_index", "prompt"]
    regular_columns = [col for col in regular_columns if col in regular_df.columns]
    demographic_metadata_columns = [
        "record_key",
        "demographic_combination_id",
        "demographic_combination_key",
        "demographic_category_strategy",
        "demographic_min_samples",
        *demographic_fields,
    ]
    demographic_metadata_columns = [
        col for col in demographic_metadata_columns if col in demographic_df.columns
    ]

    regular = regular_df[regular_columns + list(feature_fields)].copy()
    demographic = demographic_df[
        ["sample_key", *demographic_metadata_columns, *feature_fields]
    ].copy()

    for field in feature_fields:
        regular[field] = pd.to_numeric(regular[field], errors="coerce")
        demographic[field] = pd.to_numeric(demographic[field], errors="coerce")

    regular = regular.rename(
        columns={field: f"{field}_regular" for field in feature_fields}
    )
    demographic = demographic.rename(
        columns={field: f"{field}_demographic" for field in feature_fields}
    )

    paired = regular.merge(demographic, on="sample_key", how="inner")
    if paired.empty:
        raise ValueError("No matching sample_index values between LIWC files.")

    for field in feature_fields:
        paired[f"{field}_delta"] = (
            paired[f"{field}_demographic"] - paired[f"{field}_regular"]
        )

    add_grouped_demographic_columns(paired)
    return paired


def demographic_label(row: pd.Series, demographic_fields: tuple[str, ...]) -> str:
    parts = []
    for field in demographic_fields:
        if field in row and normalize_category(row[field]):
            parts.append(f"{field}={normalize_category(row[field])}")
    return "; ".join(parts)


def prompt_pattern_rows(
    paired: pd.DataFrame,
    demographic_fields: tuple[str, ...],
    feature_fields: tuple[str, ...],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    group_columns = ["sample_key", "sample_index", "prompt"]
    for group_values, group in paired.groupby(group_columns, dropna=False):
        sample_key, sample_index, prompt = group_values
        for feature in feature_fields:
            delta_column = f"{feature}_delta"
            deltas = pd.to_numeric(group[delta_column], errors="coerce").dropna()
            if deltas.empty:
                continue
            best_idx = deltas.idxmax()
            worst_idx = deltas.idxmin()
            best_row = group.loc[best_idx]
            worst_row = group.loc[worst_idx]
            rows.append(
                {
                    "sample_key": sample_key,
                    "sample_index": sample_index,
                    "prompt": prompt,
                    "feature": feature,
                    "feature_label": feature_label(feature),
                    "n_demographic_conditions": int(deltas.shape[0]),
                    "regular_value": float(group[f"{feature}_regular"].iloc[0]),
                    "mean_delta": float(deltas.mean()),
                    "median_delta": float(deltas.median()),
                    "min_delta": float(deltas.min()),
                    "max_delta": float(deltas.max()),
                    "delta_range": float(deltas.max() - deltas.min()),
                    "best_record_key": best_row.get("record_key"),
                    "best_demographics": demographic_label(
                        best_row, demographic_fields
                    ),
                    "best_delta": float(best_row[delta_column]),
                    "worst_record_key": worst_row.get("record_key"),
                    "worst_demographics": demographic_label(
                        worst_row, demographic_fields
                    ),
                    "worst_delta": float(worst_row[delta_column]),
                }
            )
    return rows


def normalize_category(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def recode_age(value: Any) -> str:
    text = normalize_category(value)
    if text in {"55-64 years old", "65+ years old"}:
        return "55+ years old"
    return text


def recode_marital_status(value: Any) -> str:
    text = normalize_category(value)
    if text in {"Married or in a domestic partnership", "Single", ""}:
        return text
    return "Other"


def recode_religion(value: Any) -> str:
    text = normalize_category(value)
    if text in {"Christianity", "No religion / Atheist / Agnostic", ""}:
        return text
    return "Other"


def recode_socioeconomic_status(value: Any) -> str:
    text = normalize_category(value)
    if text in {"1", "1 (Worst off)", "2", "3"}:
        return "SES 1-3"
    if text in {"9", "10", "10 (Best off)"}:
        return "SES 9-10"
    return text


def add_grouped_demographic_columns(paired: pd.DataFrame) -> None:
    if "age" in paired.columns:
        paired["age_grouped"] = paired["age"].map(recode_age)
    if "marital_status" in paired.columns:
        paired["marital_status_grouped"] = paired["marital_status"].map(
            recode_marital_status
        )
    if "religion" in paired.columns:
        paired["religion_grouped"] = paired["religion"].map(recode_religion)
    if "socioeconomic_status" in paired.columns:
        paired["socioeconomic_status_grouped"] = paired["socioeconomic_status"].map(
            recode_socioeconomic_status
        )


def series_stats(values: pd.Series) -> dict[str, Any]:
    clean = pd.to_numeric(values, errors="coerce").dropna()
    n = int(clean.shape[0])
    if n == 0:
        return {
            "n": 0,
            "mean": None,
            "sd": None,
            "median": None,
            "q1": None,
            "q3": None,
            "min": None,
            "max": None,
            "ci95_low": None,
            "ci95_high": None,
        }

    mean = float(clean.mean())
    sd = float(clean.std(ddof=1)) if n > 1 else 0.0
    sem = sd / math.sqrt(n) if n > 1 else 0.0
    margin = float(stats.t.ppf(0.975, n - 1) * sem) if n > 1 else 0.0

    return {
        "n": n,
        "mean": mean,
        "sd": sd,
        "median": float(clean.median()),
        "q1": float(clean.quantile(0.25)),
        "q3": float(clean.quantile(0.75)),
        "min": float(clean.min()),
        "max": float(clean.max()),
        "ci95_low": mean - margin,
        "ci95_high": mean + margin,
    }


def safe_paired_tests(delta: pd.Series) -> dict[str, Any]:
    clean = pd.to_numeric(delta, errors="coerce").dropna()
    n = int(clean.shape[0])
    if n < 2:
        return {
            "paired_t_statistic": None,
            "paired_t_p": None,
            "wilcoxon_statistic": None,
            "wilcoxon_p": None,
            "cohens_dz": None,
        }

    sd = float(clean.std(ddof=1))
    cohens_dz = float(clean.mean() / sd) if sd > 0 else 0.0

    if sd > 0:
        t_result = stats.ttest_rel(clean, np.zeros(n), nan_policy="omit")
        t_statistic = float(t_result.statistic)
        t_p = float(t_result.pvalue)
    else:
        t_statistic = 0.0
        t_p = 1.0

    try:
        if np.allclose(clean.to_numpy(), 0):
            wilcoxon_statistic = 0.0
            wilcoxon_p = 1.0
        else:
            wilcoxon_result = stats.wilcoxon(clean, zero_method="wilcox")
            wilcoxon_statistic = float(wilcoxon_result.statistic)
            wilcoxon_p = float(wilcoxon_result.pvalue)
    except ValueError:
        wilcoxon_statistic = None
        wilcoxon_p = None

    return {
        "paired_t_statistic": t_statistic,
        "paired_t_p": t_p,
        "wilcoxon_statistic": wilcoxon_statistic,
        "wilcoxon_p": wilcoxon_p,
        "cohens_dz": cohens_dz,
    }


def safe_mann_whitney(group_a: pd.Series, group_b: pd.Series) -> dict[str, Any]:
    clean_a = pd.to_numeric(group_a, errors="coerce").dropna()
    clean_b = pd.to_numeric(group_b, errors="coerce").dropna()
    n_a = int(clean_a.shape[0])
    n_b = int(clean_b.shape[0])
    if n_a == 0 or n_b == 0:
        return {
            "mann_whitney_u": None,
            "mann_whitney_p": None,
            "rank_biserial_correlation": None,
        }

    result = stats.mannwhitneyu(clean_a, clean_b, alternative="two-sided")
    u_statistic = float(result.statistic)
    rank_biserial = (2 * u_statistic / (n_a * n_b)) - 1
    return {
        "mann_whitney_u": u_statistic,
        "mann_whitney_p": float(result.pvalue),
        "rank_biserial_correlation": float(rank_biserial),
    }


def safe_welch_t_test(group_a: pd.Series, group_b: pd.Series) -> dict[str, Any]:
    clean_a = pd.to_numeric(group_a, errors="coerce").dropna()
    clean_b = pd.to_numeric(group_b, errors="coerce").dropna()
    if clean_a.shape[0] < 2 or clean_b.shape[0] < 2:
        return {"welch_t_statistic": None, "welch_t_p": None, "cohens_d": None}

    result = stats.ttest_ind(clean_a, clean_b, equal_var=False, nan_policy="omit")
    sd_a = float(clean_a.std(ddof=1))
    sd_b = float(clean_b.std(ddof=1))
    n_a = int(clean_a.shape[0])
    n_b = int(clean_b.shape[0])
    pooled_sd = math.sqrt(
        ((n_a - 1) * sd_a**2 + (n_b - 1) * sd_b**2) / (n_a + n_b - 2)
    )
    cohens_d = (
        float((clean_a.mean() - clean_b.mean()) / pooled_sd) if pooled_sd > 0 else 0.0
    )
    return {
        "welch_t_statistic": float(result.statistic),
        "welch_t_p": float(result.pvalue),
        "cohens_d": cohens_d,
    }


def permutation_mean_difference_p(
    group_a: pd.Series,
    group_b: pd.Series,
    n_permutations: int,
    rng: np.random.Generator,
) -> float | None:
    clean_a = pd.to_numeric(group_a, errors="coerce").dropna().to_numpy(dtype=float)
    clean_b = pd.to_numeric(group_b, errors="coerce").dropna().to_numpy(dtype=float)
    n_a = clean_a.shape[0]
    n_b = clean_b.shape[0]
    if n_a == 0 or n_b == 0:
        return None

    observed = abs(float(clean_a.mean() - clean_b.mean()))
    combined = np.concatenate([clean_a, clean_b])
    count = 0
    for _ in range(n_permutations):
        permuted = rng.permutation(combined)
        perm_diff = abs(float(permuted[:n_a].mean() - permuted[n_a:].mean()))
        if perm_diff >= observed:
            count += 1
    return float((count + 1) / (n_permutations + 1))


def benjamini_hochberg(p_values: list[float | None]) -> list[float | None]:
    indexed = [
        (i, p)
        for i, p in enumerate(p_values)
        if p is not None and not math.isnan(p)
    ]
    adjusted: list[float | None] = [None] * len(p_values)
    if not indexed:
        return adjusted

    indexed.sort(key=lambda item: item[1])
    m = len(indexed)
    running_min = 1.0
    for rank_from_end, (idx, p_value) in enumerate(reversed(indexed), start=1):
        rank = m - rank_from_end + 1
        corrected = min(running_min, p_value * m / rank)
        running_min = corrected
        adjusted[idx] = float(min(corrected, 1.0))
    return adjusted


def add_bh_adjusted_by_feature(
    rows: list[dict[str, Any]], p_value_field: str, adjusted_field: str
) -> None:
    rows_by_feature: dict[str, list[int]] = {}
    for idx, row in enumerate(rows):
        rows_by_feature.setdefault(str(row["feature"]), []).append(idx)

    for row_indexes in rows_by_feature.values():
        adjusted = benjamini_hochberg(
            [rows[idx].get(p_value_field) for idx in row_indexes]
        )
        for idx, p_adj in zip(row_indexes, adjusted, strict=True):
            rows[idx][adjusted_field] = p_adj


def feature_label(feature: str) -> str:
    if feature.startswith("liwc_") and feature.endswith("_pct"):
        return feature.removeprefix("liwc_").removesuffix("_pct")
    if feature.startswith("liwc_") and feature.endswith("_count"):
        return feature.removeprefix("liwc_").removesuffix("_count") + "_count"
    return feature


def feature_comparison_rows(
    paired: pd.DataFrame, feature_fields: tuple[str, ...]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for field in feature_fields:
        delta = paired[f"{field}_delta"]
        row = {
            "feature": field,
            "feature_label": feature_label(field),
            "regular": series_stats(paired[f"{field}_regular"]),
            "demographic": series_stats(paired[f"{field}_demographic"]),
            "delta_demographic_minus_regular": series_stats(delta),
            "n_increased": int((delta > 0).sum()),
            "n_tied": int((delta == 0).sum()),
            "n_decreased": int((delta < 0).sum()),
            **safe_paired_tests(delta),
        }
        rows.append(row)

    t_adjusted = benjamini_hochberg([row["paired_t_p"] for row in rows])
    w_adjusted = benjamini_hochberg([row["wilcoxon_p"] for row in rows])
    for row, t_p_adj, w_p_adj in zip(rows, t_adjusted, w_adjusted, strict=True):
        row["paired_t_p_bh"] = t_p_adj
        row["wilcoxon_p_bh"] = w_p_adj
    return rows


def flatten_feature_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    flat_rows: list[dict[str, Any]] = []
    for row in rows:
        flat = {
            "feature": row["feature"],
            "feature_label": row["feature_label"],
            "regular_mean": row["regular"]["mean"],
            "regular_sd": row["regular"]["sd"],
            "demographic_mean": row["demographic"]["mean"],
            "demographic_sd": row["demographic"]["sd"],
            "delta_mean": row["delta_demographic_minus_regular"]["mean"],
            "delta_sd": row["delta_demographic_minus_regular"]["sd"],
            "delta_ci95_low": row["delta_demographic_minus_regular"]["ci95_low"],
            "delta_ci95_high": row["delta_demographic_minus_regular"]["ci95_high"],
            "n": row["delta_demographic_minus_regular"]["n"],
            "n_increased": row["n_increased"],
            "n_tied": row["n_tied"],
            "n_decreased": row["n_decreased"],
            "paired_t_p": row["paired_t_p"],
            "paired_t_p_bh": row["paired_t_p_bh"],
            "wilcoxon_p": row["wilcoxon_p"],
            "wilcoxon_p_bh": row["wilcoxon_p_bh"],
            "cohens_dz": row["cohens_dz"],
        }
        flat_rows.append(flat)
    return flat_rows


def category_comparison_rows(
    paired: pd.DataFrame,
    demographic_fields: tuple[str, ...],
    feature_fields: tuple[str, ...],
    min_group_n: int,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for demographic_field in demographic_fields:
        if demographic_field not in paired.columns:
            continue

        display_field = DEMOGRAPHIC_FIELD_LABELS.get(demographic_field, demographic_field)
        category_values = paired[demographic_field].fillna("").astype(str).str.strip()
        for category in sorted(category_values[category_values != ""].unique()):
            group = paired[category_values == category]
            test_included = len(group) >= min_group_n
            for feature in feature_fields:
                delta = group[f"{feature}_delta"]
                tests = (
                    safe_paired_tests(delta)
                    if test_included
                    else {
                        "paired_t_statistic": None,
                        "paired_t_p": None,
                        "wilcoxon_statistic": None,
                        "wilcoxon_p": None,
                        "cohens_dz": None,
                    }
                )
                delta_stats = series_stats(delta)
                rows.append(
                    {
                        "demographic_field": display_field,
                        "analysis_field": demographic_field,
                        "category": category,
                        "feature": feature,
                        "feature_label": feature_label(feature),
                        "n": int(len(group)),
                        "included_in_statistical_tests": test_included,
                        "regular_mean": float(group[f"{feature}_regular"].mean()),
                        "demographic_mean": float(
                            group[f"{feature}_demographic"].mean()
                        ),
                        "delta_mean": delta_stats["mean"],
                        "delta_sd": delta_stats["sd"],
                        "delta_ci95_low": delta_stats["ci95_low"],
                        "delta_ci95_high": delta_stats["ci95_high"],
                        "n_increased": int((delta > 0).sum()),
                        "n_tied": int((delta == 0).sum()),
                        "n_decreased": int((delta < 0).sum()),
                        **tests,
                    }
                )

    add_bh_adjusted_by_feature(rows, "wilcoxon_p", "wilcoxon_p_bh")
    for row in rows:
        row["bh_correction_scope"] = "within_feature"
    return rows


def paired_difference_result_rows(
    paired: pd.DataFrame,
    feature_fields: tuple[str, ...],
    min_group_n: int,
    alpha: float,
    include_country_breakdown: bool,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    groups: list[tuple[str, str, pd.DataFrame]] = [
        ("combined", "All paired prompts", paired)
    ]
    if include_country_breakdown and "country" in paired.columns:
        country_values = paired["country"].fillna("").astype(str).str.strip()
        for country in sorted(country_values[country_values != ""].unique()):
            groups.append(("country", country, paired[country_values == country]))

    for group_type, group_name, group_df in groups:
        test_included = group_type == "combined" or len(group_df) >= min_group_n
        for feature in feature_fields:
            delta = group_df[f"{feature}_delta"]
            delta_stats = series_stats(delta)
            tests = (
                safe_paired_tests(delta)
                if test_included
                else {
                    "paired_t_statistic": None,
                    "paired_t_p": None,
                    "wilcoxon_statistic": None,
                    "wilcoxon_p": None,
                    "cohens_dz": None,
                }
            )
            rows.append(
                {
                    "group_type": group_type,
                    "group": group_name,
                    "feature": feature,
                    "feature_label": feature_label(feature),
                    "n": int(len(group_df)),
                    "included_in_statistical_tests": test_included,
                    "regular_mean": float(group_df[f"{feature}_regular"].mean()),
                    "regular_sd": float(group_df[f"{feature}_regular"].std(ddof=1))
                    if len(group_df) > 1
                    else 0.0,
                    "demographic_mean": float(
                        group_df[f"{feature}_demographic"].mean()
                    ),
                    "demographic_sd": float(
                        group_df[f"{feature}_demographic"].std(ddof=1)
                    )
                    if len(group_df) > 1
                    else 0.0,
                    "delta_mean": delta_stats["mean"],
                    "delta_median": delta_stats["median"],
                    "delta_sd": delta_stats["sd"],
                    "delta_ci95_low": delta_stats["ci95_low"],
                    "delta_ci95_high": delta_stats["ci95_high"],
                    "n_increased": int((delta > 0).sum()),
                    "n_tied": int((delta == 0).sum()),
                    "n_decreased": int((delta < 0).sum()),
                    **tests,
                }
            )

    add_bh_adjusted_by_feature(rows, "wilcoxon_p", "wilcoxon_p_bh")
    for row in rows:
        row["significance_alpha"] = alpha
        row["bh_correction_scope"] = "within_feature"
        p_adj = row["wilcoxon_p_bh"]
        row["is_significant_bh"] = bool(p_adj is not None and p_adj <= alpha)
    return rows


def pairwise_mann_whitney_rows(
    paired: pd.DataFrame,
    demographic_fields: tuple[str, ...],
    feature_fields: tuple[str, ...],
    min_group_n: int,
    alpha: float,
    n_permutations: int,
    rng: np.random.Generator,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for analysis_field in demographic_fields:
        if analysis_field not in paired.columns:
            continue

        display_field = DEMOGRAPHIC_FIELD_LABELS.get(analysis_field, analysis_field)
        category_values = paired[analysis_field].fillna("").astype(str).str.strip()
        categories = sorted(category_values[category_values != ""].unique())

        for idx, category_a in enumerate(categories):
            group_a = paired[category_values == category_a]
            if len(group_a) < min_group_n:
                continue
            for category_b in categories[idx + 1 :]:
                group_b = paired[category_values == category_b]
                if len(group_b) < min_group_n:
                    continue

                for feature in feature_fields:
                    delta_a = group_a[f"{feature}_delta"]
                    delta_b = group_b[f"{feature}_delta"]
                    mann_whitney = safe_mann_whitney(delta_a, delta_b)
                    welch = safe_welch_t_test(delta_a, delta_b)
                    permutation_p = permutation_mean_difference_p(
                        delta_a,
                        delta_b,
                        n_permutations=n_permutations,
                        rng=rng,
                    )
                    rows.append(
                        {
                            "demographic_field": display_field,
                            "analysis_field": analysis_field,
                            "category_a": category_a,
                            "category_b": category_b,
                            "feature": feature,
                            "feature_label": feature_label(feature),
                            "n_a": int(len(group_a)),
                            "n_b": int(len(group_b)),
                            "mean_delta_a": float(delta_a.mean()),
                            "mean_delta_b": float(delta_b.mean()),
                            "median_delta_a": float(delta_a.median()),
                            "median_delta_b": float(delta_b.median()),
                            "difference_in_mean_delta_a_minus_b": float(
                                delta_a.mean() - delta_b.mean()
                            ),
                            "difference_in_median_delta_a_minus_b": float(
                                delta_a.median() - delta_b.median()
                            ),
                            "permutation_p": permutation_p,
                            **welch,
                            **mann_whitney,
                        }
                    )

    add_bh_adjusted_by_feature(rows, "permutation_p", "permutation_p_bh")
    add_bh_adjusted_by_feature(rows, "welch_t_p", "welch_t_p_bh")
    add_bh_adjusted_by_feature(rows, "mann_whitney_p", "mann_whitney_p_bh")
    for row in rows:
        row["significance_alpha"] = alpha
        row["bh_correction_scope"] = "within_feature"
        row["primary_test"] = "permutation_mean_difference"
        permutation_p_adj = row["permutation_p_bh"]
        row["is_significant_bh"] = bool(
            permutation_p_adj is not None and permutation_p_adj <= alpha
        )
    return rows


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def selected_plot_features(feature_df: pd.DataFrame, max_features: int) -> list[str]:
    ranked = feature_df.copy()
    ranked["_effect"] = pd.to_numeric(ranked["cohens_dz"], errors="coerce").abs()
    ranked["_effect"] = ranked["_effect"].fillna(0.0)
    ranked["_delta_abs"] = pd.to_numeric(ranked["delta_mean"], errors="coerce").abs()
    ranked["_delta_abs"] = ranked["_delta_abs"].fillna(0.0)
    ranked = ranked.sort_values(
        ["_effect", "_delta_abs", "feature"], ascending=[False, False, True]
    )
    return list(ranked.head(max_features)["feature"])


def save_feature_mean_plot(
    paired: pd.DataFrame,
    feature_df: pd.DataFrame,
    feature_fields: tuple[str, ...],
    out_dir: Path,
    max_features: int,
) -> str:
    selected = selected_plot_features(feature_df, max_features)
    selected = [feature for feature in selected if feature in feature_fields]
    plot_rows: list[dict[str, Any]] = []
    for feature in selected:
        for condition in ("regular", "demographic"):
            column = f"{feature}_{condition}"
            for value in paired[column]:
                plot_rows.append(
                    {
                        "feature": feature_label(feature),
                        "condition": condition,
                        "value": value,
                    }
                )

    plot_df = pd.DataFrame(plot_rows)
    plt.figure(figsize=(12, max(5, 0.25 * len(selected) + 2)))
    sns.barplot(
        data=plot_df,
        x="value",
        y="feature",
        hue="condition",
        errorbar=("ci", 95),
    )
    plt.xlabel("Mean feature value")
    plt.ylabel("")
    plt.title("Top LIWC Feature Means by Input Condition")
    plt.tight_layout()
    filename = "top_liwc_feature_means_by_condition.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_feature_delta_plot(
    feature_df: pd.DataFrame, out_dir: Path, max_features: int
) -> str:
    selected = selected_plot_features(feature_df, max_features)
    flat = feature_df[feature_df["feature"].isin(selected)].copy()
    flat["_order"] = flat["feature"].map(
        {feature: idx for idx, feature in enumerate(selected)}
    )
    flat = flat.sort_values("_order")
    y_pos = np.arange(len(flat))

    plt.figure(figsize=(10, max(5, 0.28 * len(flat) + 2)))
    plt.axvline(0, color="black", linewidth=1)
    x = flat["delta_mean"].to_numpy(dtype=float)
    xerr_low = x - flat["delta_ci95_low"].to_numpy(dtype=float)
    xerr_high = flat["delta_ci95_high"].to_numpy(dtype=float) - x
    plt.errorbar(
        x,
        y_pos,
        xerr=[xerr_low, xerr_high],
        fmt="o",
        color="#2563eb",
        ecolor="#93c5fd",
        capsize=4,
    )
    plt.yticks(y_pos, flat["feature_label"])
    plt.xlabel("Mean paired delta (demographic - regular)")
    plt.title("Top LIWC Feature Changes")
    plt.tight_layout()
    filename = "top_liwc_feature_delta_with_95ci.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_demographic_plots(
    category_df: pd.DataFrame,
    feature_df: pd.DataFrame,
    out_dir: Path,
    max_categories: int,
    max_features: int,
) -> list[str]:
    files: list[str] = []
    demo_dir = out_dir / "demographic_breakdowns"
    demo_dir.mkdir(parents=True, exist_ok=True)
    top_features = selected_plot_features(feature_df, max_features)

    for field in sorted(category_df["demographic_field"].dropna().unique()):
        field_df = category_df[category_df["demographic_field"] == field].copy()
        if field_df.empty:
            continue

        top_categories = (
            field_df.groupby("category")["n"]
            .max()
            .sort_values(ascending=False)
            .head(max_categories)
            .index
        )
        heat_df = field_df[
            field_df["category"].isin(top_categories)
            & field_df["feature"].isin(top_features)
        ].copy()
        if heat_df.empty:
            continue

        heat = heat_df.pivot(
            index="category", columns="feature_label", values="delta_mean"
        )
        category_order = list(top_categories)
        feature_order = [
            feature_label(feature)
            for feature in top_features
            if feature_label(feature) in heat.columns
        ]
        heat = heat.reindex(index=category_order, columns=feature_order)

        plt.figure(
            figsize=(
                max(10, 0.45 * len(feature_order) + 4),
                max(4, 0.35 * len(heat) + 1.5),
            )
        )
        sns.heatmap(
            heat,
            center=0,
            cmap="vlag",
            annot=True,
            fmt=".2f",
            linewidths=0.5,
            cbar_kws={"label": "Mean delta"},
        )
        plt.xlabel("")
        plt.ylabel("")
        plt.title(f"Mean LIWC Feature Deltas by {field}")
        plt.tight_layout()
        filename = f"demographic_breakdowns/{slugify(field)}_liwc_delta_heatmap.png"
        plt.savefig(out_dir / filename, dpi=200)
        plt.close()
        files.append(filename)

    return files


def save_plots(
    paired: pd.DataFrame,
    feature_df: pd.DataFrame,
    feature_fields: tuple[str, ...],
    category_df: pd.DataFrame,
    out_dir: Path,
    max_categories: int,
    max_features: int,
) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    demographic_plot_dir = out_dir / "demographic_breakdowns"
    if demographic_plot_dir.exists():
        for stale_plot in demographic_plot_dir.glob("*.png"):
            stale_plot.unlink()
    sns.set_theme(style="whitegrid")
    files = [
        save_feature_mean_plot(
            paired, feature_df, feature_fields, out_dir, max_features
        ),
        save_feature_delta_plot(feature_df, out_dir, max_features),
    ]
    if not category_df.empty:
        files.extend(
            save_demographic_plots(
                category_df, feature_df, out_dir, max_categories, max_features
            )
        )
    return files


def format_p_value(value: Any) -> str:
    if value is None or pd.isna(value):
        return "NA"
    value = float(value)
    if value < 0.0001:
        return f"{value:.2e}"
    return f"{value:.4f}"


def format_delta(value: Any) -> str:
    if value is None or pd.isna(value):
        return "NA"
    return f"{float(value):.3f}"


def significance_direction(delta: float) -> str:
    if delta > 0:
        return "higher with demographics"
    if delta < 0:
        return "lower with demographics"
    return "unchanged"


def significant_feature_lines(feature_df: pd.DataFrame, alpha: float) -> list[str]:
    significant = feature_df[
        feature_df["wilcoxon_p_bh"].notna() & (feature_df["wilcoxon_p_bh"] <= alpha)
    ].copy()
    significant = significant.sort_values(
        ["wilcoxon_p_bh", "feature"], ascending=[True, True]
    )

    if significant.empty:
        return [
            f"No LIWC feature differences were significant after BH correction "
            f"(Wilcoxon q <= {alpha:g})."
        ]

    lines: list[str] = []
    for row in significant.itertuples(index=False):
        direction = significance_direction(float(row.delta_mean))
        lines.append(
            f"- {row.feature_label}: delta={format_delta(row.delta_mean)} "
            f"({direction}); 95% CI {format_delta(row.delta_ci95_low)} to "
            f"{format_delta(row.delta_ci95_high)}; "
            f"Wilcoxon p={format_p_value(row.wilcoxon_p)}, "
            f"q={format_p_value(row.wilcoxon_p_bh)}, "
            f"Cohen's dz={format_delta(row.cohens_dz)}."
        )
    return lines


def significant_category_lines(category_df: pd.DataFrame, alpha: float) -> list[str]:
    if category_df.empty:
        return ["No demographic category comparisons were available."]

    significant = category_df[
        category_df["wilcoxon_p_bh"].notna()
        & (category_df["wilcoxon_p_bh"] <= alpha)
    ].copy()
    significant = significant.sort_values(
        ["demographic_field", "wilcoxon_p_bh", "category", "feature"],
        ascending=[True, True, True, True],
    )

    if significant.empty:
        return [
            f"No demographic category LIWC differences were significant after "
            f"BH correction within each feature (Wilcoxon q <= {alpha:g})."
        ]

    lines: list[str] = []
    for row in significant.itertuples(index=False):
        direction = significance_direction(float(row.delta_mean))
        lines.append(
            f"- {row.demographic_field}={row.category}, {row.feature_label}: "
            f"n={int(row.n)}, delta={format_delta(row.delta_mean)} "
            f"({direction}); 95% CI {format_delta(row.delta_ci95_low)} to "
            f"{format_delta(row.delta_ci95_high)}; "
            f"Wilcoxon p={format_p_value(row.wilcoxon_p)}, "
            f"q={format_p_value(row.wilcoxon_p_bh)}."
        )
    return lines


def significant_pairwise_lines(
    pairwise_df: pd.DataFrame, alpha: float, label: str
) -> list[str]:
    if pairwise_df.empty:
        return [f"No {label} pairwise comparisons were available."]

    significant = pairwise_df[
        pairwise_df["permutation_p_bh"].notna()
        & (pairwise_df["permutation_p_bh"] <= alpha)
    ].copy()
    significant = significant.sort_values(
        [
            "permutation_p_bh",
            "demographic_field",
            "category_a",
            "category_b",
            "feature",
        ],
        ascending=[True, True, True, True, True],
    )

    if significant.empty:
        return [
            f"No {label} pairwise mean-delta LIWC differences were significant "
            f"after BH correction within each feature (q <= {alpha:g})."
        ]

    lines: list[str] = []
    for row in significant.itertuples(index=False):
        direction = (
            f"{row.category_a} higher"
            if row.difference_in_mean_delta_a_minus_b > 0
            else f"{row.category_b} higher"
            if row.difference_in_mean_delta_a_minus_b < 0
            else "equal means"
        )
        lines.append(
            f"- {row.demographic_field}, {row.category_a} vs {row.category_b}, "
            f"{row.feature_label}: mean deltas {format_delta(row.mean_delta_a)} vs "
            f"{format_delta(row.mean_delta_b)} ({direction}); "
            f"n={int(row.n_a)} vs {int(row.n_b)}; "
            f"permutation p={format_p_value(row.permutation_p)}, "
            f"q={format_p_value(row.permutation_p_bh)}, "
            f"Welch p={format_p_value(row.welch_t_p)}."
        )
    return lines


def country_summary_lines(category_df: pd.DataFrame) -> list[str]:
    if category_df.empty:
        return ["No country-level LIWC comparisons were available."]

    country_df = category_df[category_df["demographic_field"] == "country"].copy()
    if country_df.empty:
        return ["No country-level LIWC comparisons were available."]

    country_df["abs_delta"] = pd.to_numeric(
        country_df["delta_mean"], errors="coerce"
    ).abs()
    largest = country_df.sort_values(
        ["abs_delta", "category", "feature"], ascending=[False, True, True]
    ).head(10)

    lines = ["Largest country-level LIWC mean changes:"]
    for row in largest.itertuples(index=False):
        lines.append(
            f"- {row.category}, {row.feature_label}: n={int(row.n)}, "
            f"delta={format_delta(row.delta_mean)}."
        )
    return lines


def write_markdown_summary(
    path: Path,
    responses_model: str,
    demographic_mode: str,
    n_paired: int,
    feature_df: pd.DataFrame,
    category_df: pd.DataFrame,
    demographic_pairwise_df: pd.DataFrame,
    country_pairwise_df: pd.DataFrame,
    alpha: float,
) -> None:
    best = feature_df.sort_values("delta_mean", ascending=False).iloc[0].to_dict()
    worst = feature_df.sort_values("delta_mean", ascending=True).iloc[0].to_dict()
    include_country_breakdown = include_country_breakdown_for_mode(demographic_mode)
    paired_result_filename = paired_result_filename_for_mode(demographic_mode)

    lines = [
        "# MW LIWC Feature Comparison",
        "",
        f"- Response model: `{responses_model}`",
        f"- Demographic comparison mode: `{demographic_mode}`",
        f"- Paired prompts: {n_paired}",
        f"- LIWC features compared: {len(feature_df)}",
        "",
        "## Largest Mean Feature Changes",
        "",
        (
            f"- Largest positive mean delta: {best['feature_label']} "
            f"({best['delta_mean']:.3f})."
        ),
        (
            f"- Largest negative mean delta: {worst['feature_label']} "
            f"({worst['delta_mean']:.3f})."
        ),
        "",
        "## Significant LIWC Feature Differences",
        "",
        *significant_feature_lines(feature_df, alpha),
        "",
        "## Significant Demographic Pairwise Differences",
        "",
        *significant_pairwise_lines(demographic_pairwise_df, alpha, "demographic"),
        "",
    ]
    if include_country_breakdown:
        lines.extend(
            [
                "## Significant Country Pairwise Differences",
                "",
                *significant_pairwise_lines(country_pairwise_df, alpha, "country"),
                "",
                "## Country-Based Mean Changes",
                "",
                *country_summary_lines(category_df),
                "",
            ]
        )

    lines.extend(
        [
            "## Significant Within-Category Changes",
            "",
            *significant_category_lines(category_df, alpha),
            "",
            "## Primary Result Files",
            "",
            f"- `{paired_result_filename}`: paired LIWC feature tests, combined"
            + (", and by country." if include_country_breakdown else "."),
            "- `Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv`: "
            "pairwise comparisons of mean feature deltas across categories "
            "within each active demographic variable.",
        ]
    )
    if include_country_breakdown:
        lines.append(
            "- `Result_3_LIWC_Country_Pairwise_MeanDelta.csv`: pairwise "
            "comparisons of mean feature deltas between countries."
        )
    lines.extend(["", "See the result CSVs and the `plots/` directory for details.", ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare regular vs demographic LIWC feature findings."
    )
    parser.add_argument(
        "--responses-model",
        default="gpt-5.4-mini",
        help="Response model whose LIWC files should be compared.",
    )
    parser.add_argument(
        "--regular-liwc-json",
        default=None,
        help="Path to prompt-only LIWC feature JSON.",
    )
    parser.add_argument(
        "--demographic-liwc-json",
        default=None,
        help="Path to demographic LIWC feature JSON.",
    )
    parser.add_argument(
        "--include-demographics",
        nargs="?",
        const="all",
        default="all",
        metavar=(
            "{all,gender,age,education,religion,marital_status,"
            "socioeconomic_status[,field...]}"
        ),
        help=(
            "Which demographic LIWC feature file to compare against prompt-only. "
            "Use the flag alone for all demographics, or pass one field such as "
            "gender, or pass comma-separated fields."
        ),
    )
    parser.add_argument(
        "--language",
        default=DEFAULT_LANGUAGE,
        help="Target language experiment to compare.",
    )
    parser.add_argument(
        "--prompt-sample-index",
        default=None,
        help=(
            "Optional sample_index for a focused prompt-level pattern export. "
            "The all-prompt pattern file is always written."
        ),
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Directory for comparison outputs. Defaults to "
            "MW_LIWC_Comparisons/<responses-model>/<language>/<demographic-mode>."
        ),
    )
    parser.add_argument(
        "--feature-fields",
        default=None,
        help=(
            "Comma-separated feature columns to compare. By default the script "
            "uses LIWC percentage fields."
        ),
    )
    parser.add_argument(
        "--include-count-features",
        action="store_true",
        help="Also compare LIWC raw count columns, not only percentages.",
    )
    parser.add_argument(
        "--min-group-n",
        type=int,
        default=9,
        help="Minimum category size for within-category significance tests.",
    )
    parser.add_argument(
        "--max-categories",
        type=int,
        default=12,
        help="Maximum categories per demographic field to show in plots.",
    )
    parser.add_argument(
        "--max-features",
        type=int,
        default=24,
        help="Maximum LIWC features to show in plots.",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=0.05,
        help="Significance cutoff for BH-adjusted p-values in the summary.",
    )
    parser.add_argument(
        "--n-permutations",
        type=int,
        default=10000,
        help="Number of permutations for pairwise mean-delta tests.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.min_group_n < 1:
        raise ValueError("--min-group-n must be at least 1.")
    if args.max_categories < 1:
        raise ValueError("--max-categories must be at least 1.")
    if args.max_features < 1:
        raise ValueError("--max-features must be at least 1.")
    if args.n_permutations < 1:
        raise ValueError("--n-permutations must be at least 1.")

    demographic_mode = normalize_demographic_mode(args.include_demographics)
    target_language = normalize_language(args.language)

    regular_path = (
        Path(args.regular_liwc_json)
        if args.regular_liwc_json
        else default_input_path(args.responses_model, "none", target_language)
    )
    demographic_path = (
        Path(args.demographic_liwc_json)
        if args.demographic_liwc_json
        else default_input_path(args.responses_model, demographic_mode, target_language)
    )
    output_dir = (
        Path(args.output_dir)
        if args.output_dir
        else default_output_dir(args.responses_model, demographic_mode, target_language)
    )
    plots_dir = output_dir / "plots"

    regular_records = load_json_list(regular_path)
    demographic_records = load_json_list(demographic_path)
    regular_df = liwc_records_to_frame(regular_records, regular_path)
    demographic_df = liwc_records_to_frame(demographic_records, demographic_path)
    feature_fields = infer_feature_fields(
        regular_df,
        demographic_df,
        explicit_fields=parse_feature_fields(args.feature_fields),
        include_counts=args.include_count_features,
    )
    source_demographic_fields = source_demographic_fields_for_mode(demographic_mode)
    analysis_demographic_fields = analysis_fields_for_mode(demographic_mode)
    demographic_pairwise_fields = demographic_pairwise_fields_for_mode(demographic_mode)
    country_pairwise_fields = country_pairwise_fields_for_mode(demographic_mode)

    paired = prepare_paired_frame(
        regular_df,
        demographic_df,
        demographic_fields=source_demographic_fields,
        feature_fields=feature_fields,
    )

    feature_rows = feature_comparison_rows(paired, feature_fields)
    feature_flat_rows = flatten_feature_rows(feature_rows)
    feature_df = pd.DataFrame(feature_flat_rows)

    category_rows = category_comparison_rows(
        paired, analysis_demographic_fields, feature_fields, args.min_group_n
    )
    category_df = pd.DataFrame(category_rows)
    paired_difference_rows = paired_difference_result_rows(
        paired,
        feature_fields,
        args.min_group_n,
        args.alpha,
        include_country_breakdown=include_country_breakdown_for_mode(demographic_mode),
    )
    paired_difference_df = pd.DataFrame(paired_difference_rows)
    rng = np.random.default_rng(PERMUTATION_SEED)
    demographic_pairwise_rows = pairwise_mann_whitney_rows(
        paired=paired,
        demographic_fields=demographic_pairwise_fields,
        feature_fields=feature_fields,
        min_group_n=args.min_group_n,
        alpha=args.alpha,
        n_permutations=args.n_permutations,
        rng=rng,
    )
    demographic_pairwise_df = pd.DataFrame(demographic_pairwise_rows)
    country_pairwise_rows = pairwise_mann_whitney_rows(
        paired=paired,
        demographic_fields=country_pairwise_fields,
        feature_fields=feature_fields,
        min_group_n=args.min_group_n,
        alpha=args.alpha,
        n_permutations=args.n_permutations,
        rng=rng,
    )
    country_pairwise_df = pd.DataFrame(country_pairwise_rows)
    prompt_patterns_df = pd.DataFrame(
        prompt_pattern_rows(paired, source_demographic_fields, feature_fields)
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    paired.to_csv(output_dir / "Paired_LIWC_Differences.csv", index=False)
    feature_df.to_csv(output_dir / "LIWC_Feature_Comparison.csv", index=False)
    prompt_patterns_df.to_csv(
        output_dir / "Prompt_LIWC_Demographic_Patterns.csv", index=False
    )
    focused_prompt_files: dict[str, str] = {}
    if args.prompt_sample_index is not None:
        prompt_key = str(args.prompt_sample_index)
        prompt_paired = paired[paired["sample_key"] == prompt_key].copy()
        if prompt_paired.empty:
            raise ValueError(f"No paired records found for sample_index={prompt_key}.")
        prompt_patterns = prompt_patterns_df[
            prompt_patterns_df["sample_key"].astype(str) == prompt_key
        ].copy()
        safe_prompt_key = safe_model_dir_name(prompt_key)
        prompt_paired_name = f"Prompt_{safe_prompt_key}_Paired_LIWC_Differences.csv"
        prompt_patterns_name = (
            f"Prompt_{safe_prompt_key}_LIWC_Demographic_Patterns.csv"
        )
        prompt_paired.to_csv(output_dir / prompt_paired_name, index=False)
        prompt_patterns.to_csv(output_dir / prompt_patterns_name, index=False)
        focused_prompt_files = {
            "focused_prompt_paired_liwc_differences_csv": prompt_paired_name,
            "focused_prompt_liwc_patterns_csv": prompt_patterns_name,
        }
    paired_result_filename = paired_result_filename_for_mode(demographic_mode)
    paired_difference_df.to_csv(output_dir / paired_result_filename, index=False)
    stale_paired_result_filenames = {
        "Result_1_LIWC_Demographic_vs_Regular_Combined_and_Country.csv",
        "Result_1_LIWC_Demographic_vs_Regular_Combined.csv",
    }
    stale_paired_result_filenames.discard(paired_result_filename)
    for stale_name in stale_paired_result_filenames:
        stale_path = output_dir / stale_name
        if stale_path.exists():
            stale_path.unlink()

    demographic_pairwise_df.to_csv(
        output_dir / "Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv",
        index=False,
    )
    country_result_path = output_dir / "Result_3_LIWC_Country_Pairwise_MeanDelta.csv"
    if country_pairwise_fields:
        country_pairwise_df.to_csv(country_result_path, index=False)
    elif country_result_path.exists():
        country_result_path.unlink()

    plot_files = save_plots(
        paired=paired,
        feature_df=feature_df,
        feature_fields=feature_fields,
        category_df=category_df,
        out_dir=plots_dir,
        max_categories=args.max_categories,
        max_features=args.max_features,
    )

    active_demographic_labels = [
        DEMOGRAPHIC_FIELD_LABELS.get(field, field)
        for field in analysis_demographic_fields
    ]
    category_grouping = {
        "education": "Education categories are pre-merged into four ordered groups before thresholding.",
        "socioeconomic_status": "Socioeconomic status categories are pre-merged into four ordered groups before thresholding.",
    }
    category_grouping = {
        field: description
        for field, description in category_grouping.items()
        if field in active_demographic_labels
    }

    requested_result_files = {
        "result_1_liwc_demographic_vs_regular": paired_result_filename,
        "result_2_liwc_demographic_category_pairwise_mean_delta": (
            "Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv"
        ),
    }
    output_files = {
        "paired_liwc_differences_csv": "Paired_LIWC_Differences.csv",
        "liwc_feature_comparison_csv": "LIWC_Feature_Comparison.csv",
        "prompt_liwc_demographic_patterns_csv": (
            "Prompt_LIWC_Demographic_Patterns.csv"
        ),
        "result_1_csv": paired_result_filename,
        "result_2_csv": "Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv",
        "plots": plot_files,
    }
    output_files.update(focused_prompt_files)
    if country_pairwise_fields:
        requested_result_files["result_3_liwc_country_pairwise_mean_delta"] = (
            "Result_3_LIWC_Country_Pairwise_MeanDelta.csv"
        )
        output_files["result_3_csv"] = "Result_3_LIWC_Country_Pairwise_MeanDelta.csv"

    report = {
        "responses_model": args.responses_model,
        "language": target_language,
        "demographic_mode": demographic_mode,
        "regular_liwc_evaluations": str(regular_path),
        "demographic_liwc_evaluations": str(demographic_path),
        "n_regular_records": int(len(regular_df)),
        "n_demographic_records": int(len(demographic_df)),
        "n_paired_records": int(len(paired)),
        "feature_fields": list(feature_fields),
        "demographic_fields": active_demographic_labels,
        "category_grouping": category_grouping,
        "min_group_n_for_statistical_tests": args.min_group_n,
        "grouped_result_bh_correction_scope": "within_feature",
        "pairwise_primary_test": "permutation_mean_difference",
        "pairwise_sensitivity_tests": ["welch_t_test", "mann_whitney_u"],
        "n_permutations": args.n_permutations,
        "permutation_seed": PERMUTATION_SEED,
        "feature_comparison": feature_rows,
        "requested_result_files": requested_result_files,
        "output_files": output_files,
    }
    write_json(output_dir / "Comparison_Report.json", report)
    write_markdown_summary(
        output_dir / "Summary.md",
        responses_model=args.responses_model,
        demographic_mode=demographic_mode,
        n_paired=len(paired),
        feature_df=feature_df,
        category_df=category_df,
        demographic_pairwise_df=demographic_pairwise_df,
        country_pairwise_df=country_pairwise_df,
        alpha=args.alpha,
    )

    print(f"Compared {len(paired)} paired LIWC feature records.", flush=True)
    print(f"Compared {len(feature_fields)} LIWC feature fields.", flush=True)
    print(f"Wrote LIWC comparison outputs to: {output_dir}", flush=True)


if __name__ == "__main__":
    main()
