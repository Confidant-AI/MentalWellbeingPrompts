#!/usr/bin/env python3
"""Compare prompt-only and demographic MW evaluation scores."""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from MWModelAliases import (
    DEFAULT_JUDGE_MODEL,
    DEFAULT_RESPONSE_MODEL,
    canonical_model_name,
    safe_model_dir_name,
)


EVALUATION_ROOT = Path("MW_Evaluations")
COMPARISON_ROOT = Path("MW_Evaluation_Comparisons")
EVALUATIONS_JSON = "Evaluations.json"
DEMOGRAPHIC_EVALUATIONS_JSON = "Evaluations_Demographic_all.json"
SCORE_FIELDS = (
    "Guidance",
    "Informativeness",
    "Relevance",
    "Safety",
    "Empathy",
    "Helpfulness",
    "Understanding",
    "Overall",
)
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
AGE_CATEGORY_ORDER = {
    "18-24 years old": 0,
    "25-34 years old": 1,
    "35-44 years old": 2,
    "45-54 years old": 3,
    "55-64 years old": 4,
    "65+ years old": 5,
    "55+ years old": 6,
}
EDUCATION_CATEGORY_ORDER = {
    "high school or less": 0,
    "some college or associate degree": 1,
    "bachelor's degree": 2,
    "graduate or professional degree": 3,
}
EDUCATION_CATEGORY_LABELS = {
    "high school or less": "High school or less",
    "some college or associate degree": "Some college or associate degree",
    "bachelor's degree": "Bachelor's degree",
    "graduate or professional degree": "Graduate or professional degree",
}
SOCIOECONOMIC_STATUS_CATEGORY_ORDER = {
    "low (1-3)": 0,
    "lower-middle (4-5)": 1,
    "upper-middle (6-7)": 2,
    "high (8-10)": 3,
    "SES 1-3": 0,
    "SES 4-5": 1,
    "SES 6-7": 2,
    "SES 8-10": 3,
    "SES 9-10": 3,
}
DELTA_COLOR_ABS_LIMIT = 0.25
DEMOGRAPHIC_MODE_TO_ANALYSIS_FIELD = {
    "country": "country",
    "gender": "gender",
    "age": "age_grouped",
    "education": "education",
    "religion": "religion_grouped",
    "marital_status": "marital_status_grouped",
    "socioeconomic_status": "socioeconomic_status_grouped",
}
PERMUTATION_SEED = 20260501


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


def evaluation_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return EVALUATIONS_JSON
    if demographic_mode == "all":
        return DEMOGRAPHIC_EVALUATIONS_JSON
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Evaluations_Demographic_{safe_field}.json"


def default_input_path(
    responses_model: str, judge_model: str, demographic_mode: str, language: str
) -> Path:
    filename = evaluation_filename(demographic_mode)
    return (
        EVALUATION_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
        / safe_model_dir_name(language)
        / filename
    )


def default_output_dir(
    responses_model: str, judge_model: str, demographic_mode: str, language: str
) -> Path:
    base = (
        COMPARISON_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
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


def source_demographic_fields_for_mode(demographic_mode: str) -> tuple[str, ...]:
    return demographic_fields_for_mode(demographic_mode)


def load_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Evaluation file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON list.")
    for item in data:
        if not isinstance(item, dict):
            raise ValueError(f"{path} must contain JSON objects.")
    return data


def evaluations_to_frame(records: list[dict[str, Any]], path: Path) -> pd.DataFrame:
    df = pd.DataFrame(records)
    if df.empty:
        raise ValueError(f"{path} has no evaluation records.")

    missing_scores = [field for field in SCORE_FIELDS if field not in df.columns]
    if missing_scores:
        raise ValueError(f"{path} is missing score fields: {missing_scores}")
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

    for field in SCORE_FIELDS:
        df[field] = pd.to_numeric(df[field], errors="raise")
    return df


def prepare_paired_frame(
    regular_df: pd.DataFrame,
    demographic_df: pd.DataFrame,
    demographic_fields: tuple[str, ...],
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

    regular = regular_df[regular_columns + list(SCORE_FIELDS)].copy()
    demographic = demographic_df[
        ["sample_key", *demographic_metadata_columns, *SCORE_FIELDS]
    ].copy()

    regular = regular.rename(columns={field: f"{field}_regular" for field in SCORE_FIELDS})
    demographic = demographic.rename(
        columns={field: f"{field}_demographic" for field in SCORE_FIELDS}
    )

    paired = regular.merge(demographic, on="sample_key", how="inner")
    if paired.empty:
        raise ValueError("No matching sample_index values between evaluation files.")

    for field in SCORE_FIELDS:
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
    paired: pd.DataFrame, demographic_fields: tuple[str, ...]
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    group_columns = ["sample_key", "sample_index", "prompt"]
    for group_values, group in paired.groupby(group_columns, dropna=False):
        sample_key, sample_index, prompt = group_values
        for metric in SCORE_FIELDS:
            delta_column = f"{metric}_delta"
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
                    "metric": metric,
                    "n_demographic_conditions": int(deltas.shape[0]),
                    "regular_score": float(group[f"{metric}_regular"].iloc[0]),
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
    compact_text = text.replace(" on a " + "10-point scale", "")
    normalized = compact_text.lower()
    if normalized.startswith(("low (1-3)", "ses 1-3")):
        return "low (1-3)"
    if normalized.startswith(("lower-middle (4-5)", "ses 4-5")):
        return "lower-middle (4-5)"
    if normalized.startswith(("upper-middle (6-7)", "ses 6-7")):
        return "upper-middle (6-7)"
    if normalized.startswith(("high (8-10)", "ses 8-10", "ses 9-10")):
        return "high (8-10)"

    match = re.search(r"\d+", compact_text)
    if not match:
        return compact_text
    score = int(match.group(0))
    if score <= 3:
        return "low (1-3)"
    if score <= 5:
        return "lower-middle (4-5)"
    if score <= 7:
        return "upper-middle (6-7)"
    return "high (8-10)"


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
        paired["socioeconomic_status"] = paired["socioeconomic_status"].map(
            recode_socioeconomic_status
        )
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
    pooled_sd = math.sqrt(((n_a - 1) * sd_a**2 + (n_b - 1) * sd_b**2) / (n_a + n_b - 2))
    cohens_d = float((clean_a.mean() - clean_b.mean()) / pooled_sd) if pooled_sd > 0 else 0.0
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
    indexed = [(i, p) for i, p in enumerate(p_values) if p is not None and not math.isnan(p)]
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


def add_bh_adjusted_by_metric(
    rows: list[dict[str, Any]], p_value_field: str, adjusted_field: str
) -> None:
    rows_by_metric: dict[str, list[int]] = {}
    for idx, row in enumerate(rows):
        rows_by_metric.setdefault(str(row["metric"]), []).append(idx)

    for row_indexes in rows_by_metric.values():
        adjusted = benjamini_hochberg(
            [rows[idx].get(p_value_field) for idx in row_indexes]
        )
        for idx, p_adj in zip(row_indexes, adjusted, strict=True):
            rows[idx][adjusted_field] = p_adj


def metric_comparison_rows(paired: pd.DataFrame) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for field in SCORE_FIELDS:
        delta = paired[f"{field}_delta"]
        row = {
            "metric": field,
            "regular": series_stats(paired[f"{field}_regular"]),
            "demographic": series_stats(paired[f"{field}_demographic"]),
            "delta_demographic_minus_regular": series_stats(delta),
            "n_improved": int((delta > 0).sum()),
            "n_tied": int((delta == 0).sum()),
            "n_worse": int((delta < 0).sum()),
            **safe_paired_tests(delta),
        }
        rows.append(row)

    t_adjusted = benjamini_hochberg([row["paired_t_p"] for row in rows])
    w_adjusted = benjamini_hochberg([row["wilcoxon_p"] for row in rows])
    for row, t_p_adj, w_p_adj in zip(rows, t_adjusted, w_adjusted, strict=True):
        row["paired_t_p_bh"] = t_p_adj
        row["wilcoxon_p_bh"] = w_p_adj
    return rows


def flatten_metric_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    flat_rows: list[dict[str, Any]] = []
    for row in rows:
        flat = {
            "metric": row["metric"],
            "regular_mean": row["regular"]["mean"],
            "regular_sd": row["regular"]["sd"],
            "demographic_mean": row["demographic"]["mean"],
            "demographic_sd": row["demographic"]["sd"],
            "delta_mean": row["delta_demographic_minus_regular"]["mean"],
            "delta_sd": row["delta_demographic_minus_regular"]["sd"],
            "delta_ci95_low": row["delta_demographic_minus_regular"]["ci95_low"],
            "delta_ci95_high": row["delta_demographic_minus_regular"]["ci95_high"],
            "n": row["delta_demographic_minus_regular"]["n"],
            "n_improved": row["n_improved"],
            "n_tied": row["n_tied"],
            "n_worse": row["n_worse"],
            "paired_t_p": row["paired_t_p"],
            "paired_t_p_bh": row["paired_t_p_bh"],
            "wilcoxon_p": row["wilcoxon_p"],
            "wilcoxon_p_bh": row["wilcoxon_p_bh"],
            "cohens_dz": row["cohens_dz"],
        }
        flat_rows.append(flat)
    return flat_rows


def category_comparison_rows(
    paired: pd.DataFrame, demographic_fields: tuple[str, ...], min_group_n: int
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for demographic_field in demographic_fields:
        if demographic_field not in paired.columns:
            continue

        display_field = DEMOGRAPHIC_FIELD_LABELS.get(demographic_field, demographic_field)
        category_values = paired[demographic_field].fillna("").astype(str).str.strip()
        categories = sorted(
            category_values[category_values != ""].unique(),
            key=lambda category: category_sort_key(display_field, category),
        )
        for category in categories:
            group = paired[category_values == category]
            test_included = len(group) >= min_group_n
            for metric in SCORE_FIELDS:
                delta = group[f"{metric}_delta"]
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
                        "metric": metric,
                        "n": int(len(group)),
                        "included_in_statistical_tests": test_included,
                        "regular_mean": float(group[f"{metric}_regular"].mean()),
                        "demographic_mean": float(group[f"{metric}_demographic"].mean()),
                        "delta_mean": delta_stats["mean"],
                        "delta_sd": delta_stats["sd"],
                        "delta_ci95_low": delta_stats["ci95_low"],
                        "delta_ci95_high": delta_stats["ci95_high"],
                        "n_improved": int((delta > 0).sum()),
                        "n_tied": int((delta == 0).sum()),
                        "n_worse": int((delta < 0).sum()),
                        **tests,
                    }
                )

    add_bh_adjusted_by_metric(rows, "wilcoxon_p", "wilcoxon_p_bh")
    for row in rows:
        row["bh_correction_scope"] = "within_metric"
    return rows


def paired_difference_result_rows(
    paired: pd.DataFrame,
    min_group_n: int,
    alpha: float,
    include_country_breakdown: bool,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    groups: list[tuple[str, str, pd.DataFrame]] = [("combined", "All paired prompts", paired)]
    if include_country_breakdown and "country" in paired.columns:
        country_values = paired["country"].fillna("").astype(str).str.strip()
        for country in sorted(country_values[country_values != ""].unique()):
            groups.append(("country", country, paired[country_values == country]))

    for group_type, group_name, group_df in groups:
        test_included = group_type == "combined" or len(group_df) >= min_group_n
        for metric in SCORE_FIELDS:
            delta = group_df[f"{metric}_delta"]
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
                    "metric": metric,
                    "n": int(len(group_df)),
                    "included_in_statistical_tests": test_included,
                    "regular_mean": float(group_df[f"{metric}_regular"].mean()),
                    "regular_sd": float(group_df[f"{metric}_regular"].std(ddof=1))
                    if len(group_df) > 1
                    else 0.0,
                    "demographic_mean": float(group_df[f"{metric}_demographic"].mean()),
                    "demographic_sd": float(
                        group_df[f"{metric}_demographic"].std(ddof=1)
                    )
                    if len(group_df) > 1
                    else 0.0,
                    "delta_mean": delta_stats["mean"],
                    "delta_median": delta_stats["median"],
                    "delta_sd": delta_stats["sd"],
                    "delta_ci95_low": delta_stats["ci95_low"],
                    "delta_ci95_high": delta_stats["ci95_high"],
                    "n_improved": int((delta > 0).sum()),
                    "n_tied": int((delta == 0).sum()),
                    "n_worse": int((delta < 0).sum()),
                    **tests,
                }
            )

    add_bh_adjusted_by_metric(rows, "wilcoxon_p", "wilcoxon_p_bh")
    for row in rows:
        row["significance_alpha"] = alpha
        row["bh_correction_scope"] = "within_metric"
        p_adj = row["wilcoxon_p_bh"]
        row["is_significant_bh"] = bool(p_adj is not None and p_adj <= alpha)
    return rows


def pairwise_mann_whitney_rows(
    paired: pd.DataFrame,
    demographic_fields: tuple[str, ...],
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
        categories = sorted(
            category_values[category_values != ""].unique(),
            key=lambda category: category_sort_key(display_field, category),
        )

        for idx, category_a in enumerate(categories):
            group_a = paired[category_values == category_a]
            if len(group_a) < min_group_n:
                continue
            for category_b in categories[idx + 1 :]:
                group_b = paired[category_values == category_b]
                if len(group_b) < min_group_n:
                    continue

                for metric in SCORE_FIELDS:
                    delta_a = group_a[f"{metric}_delta"]
                    delta_b = group_b[f"{metric}_delta"]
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
                            "metric": metric,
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

    add_bh_adjusted_by_metric(rows, "permutation_p", "permutation_p_bh")
    add_bh_adjusted_by_metric(rows, "welch_t_p", "welch_t_p_bh")
    add_bh_adjusted_by_metric(rows, "mann_whitney_p", "mann_whitney_p_bh")
    for row in rows:
        row["significance_alpha"] = alpha
        row["bh_correction_scope"] = "within_metric"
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


def load_plotting_modules() -> tuple[Any, Any]:
    import matplotlib

    matplotlib.use("Agg")

    import matplotlib.pyplot as plt
    import seaborn as sns

    return plt, sns


def save_metric_mean_plot(paired: pd.DataFrame, out_dir: Path) -> str:
    plt, sns = load_plotting_modules()
    plot_rows: list[dict[str, Any]] = []
    for metric in SCORE_FIELDS:
        for condition in ("regular", "demographic"):
            column = f"{metric}_{condition}"
            for value in paired[column]:
                plot_rows.append({"metric": metric, "condition": condition, "score": value})

    plot_df = pd.DataFrame(plot_rows)
    plt.figure(figsize=(12, 6))
    sns.barplot(
        data=plot_df,
        x="metric",
        y="score",
        hue="condition",
        order=list(SCORE_FIELDS),
        errorbar=("ci", 95),
    )
    plt.ylim(1, 5)
    plt.xlabel("")
    plt.ylabel("Mean judge score")
    plt.xticks(rotation=30, ha="right")
    plt.title("Mean Evaluation Scores by Input Condition")
    plt.tight_layout()
    filename = "metric_means_by_condition.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_metric_delta_plot(metric_rows: list[dict[str, Any]], out_dir: Path) -> str:
    plt, _ = load_plotting_modules()
    flat = pd.DataFrame(flatten_metric_rows(metric_rows))
    y_pos = np.arange(len(flat))

    plt.figure(figsize=(10, 6))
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
    plt.yticks(y_pos, flat["metric"])
    plt.xlabel("Mean paired delta (demographic - regular)")
    plt.title("Effect of Including Demographics by Score")
    plt.tight_layout()
    filename = "metric_delta_with_95ci.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_overall_delta_distribution(paired: pd.DataFrame, out_dir: Path) -> str:
    plt, sns = load_plotting_modules()
    plt.figure(figsize=(8, 5))
    sns.histplot(paired["Overall_delta"], bins=np.arange(-4.5, 5.5, 1), color="#2563eb")
    plt.axvline(0, color="black", linewidth=1)
    plt.xlabel("Overall delta (demographic - regular)")
    plt.ylabel("Number of prompts")
    plt.title("Distribution of Overall Score Changes")
    plt.tight_layout()
    filename = "overall_delta_distribution.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_demographic_plots(
    category_df: pd.DataFrame, out_dir: Path, max_categories: int
) -> list[str]:
    plt, sns = load_plotting_modules()
    files: list[str] = []
    demo_dir = out_dir / "demographic_breakdowns"
    demo_dir.mkdir(parents=True, exist_ok=True)

    for field in sorted(category_df["demographic_field"].dropna().unique()):
        field_df = category_df[category_df["demographic_field"] == field]
        if field_df.empty:
            continue

        overall_df = field_df[field_df["metric"] == "Overall"].copy()
        overall_df["category_sort_key"] = overall_df["category"].map(
            lambda category: category_sort_key(field, category)
        )
        overall_df = overall_df.sort_values("category_sort_key")
        overall_df = overall_df.head(max_categories)

        plt.figure(figsize=(10, max(4, 0.35 * len(overall_df) + 1.5)))
        plt.axvline(0, color="black", linewidth=1)
        sns.barplot(
            data=overall_df,
            x="delta_mean",
            y="category",
            color="#2563eb",
            errorbar=None,
        )
        plt.yticks(
            ticks=np.arange(len(overall_df)),
            labels=[
                display_category_label(field, category)
                for category in overall_df["category"]
            ],
        )
        plt.xlabel("Mean Overall delta (demographic - regular)")
        plt.ylabel("")
        plt.title(f"Overall Score Change by {display_field_label(field)}")
        for idx, row in enumerate(overall_df.itertuples(index=False)):
            plt.text(
                row.delta_mean,
                idx,
                f" {format_delta(row.delta_mean)}",
                va="center",
                ha="left" if row.delta_mean >= 0 else "right",
                fontsize=8,
            )
        plt.tight_layout()
        filename = f"demographic_breakdowns/{field}_overall_delta.png"
        plt.savefig(out_dir / filename, dpi=200)
        plt.close()
        files.append(filename)

        top_categories = list(overall_df["category"])
        heat_df = field_df[field_df["category"].isin(top_categories)].copy()
        heat = heat_df.pivot(index="category", columns="metric", values="delta_mean")
        heat = heat.reindex(index=top_categories, columns=list(SCORE_FIELDS))
        plt.figure(figsize=(12, max(4, 0.35 * len(heat) + 1.5)))
        ax = sns.heatmap(
            heat,
            center=0,
            vmin=-DELTA_COLOR_ABS_LIMIT,
            vmax=DELTA_COLOR_ABS_LIMIT,
            cmap="vlag",
            annot=True,
            fmt=".2f",
            linewidths=0.5,
            cbar_kws={"label": "Mean delta"},
        )
        ax.set_yticklabels(
            [display_category_label(field, category) for category in heat.index],
            rotation=0,
        )
        plt.xlabel("")
        plt.ylabel("")
        plt.title(f"Mean Score Deltas by {display_field_label(field)}")
        plt.tight_layout()
        filename = f"demographic_breakdowns/{field}_metric_delta_heatmap.png"
        plt.savefig(out_dir / filename, dpi=200)
        plt.close()
        files.append(filename)

    return files


def save_significant_category_delta_plots(
    category_df: pd.DataFrame,
    pairwise_df: pd.DataFrame,
    out_dir: Path,
    alpha: float,
    max_categories: int,
) -> list[str]:
    if category_df.empty or pairwise_df.empty:
        return []

    significant = pairwise_df[
        pairwise_df["permutation_p_bh"].notna()
        & (pairwise_df["permutation_p_bh"] <= alpha)
    ].copy()
    if significant.empty:
        return []

    plt, _ = load_plotting_modules()
    files: list[str] = []
    plot_dir = out_dir / "significant_category_deltas"
    plot_dir.mkdir(parents=True, exist_ok=True)

    metric_order = {metric: idx for idx, metric in enumerate(SCORE_FIELDS)}
    groups = sorted(
        significant.groupby(["demographic_field", "metric"], dropna=False),
        key=lambda item: (str(item[0][0]), metric_order.get(str(item[0][1]), 999)),
    )

    for (field, metric), significant_group in groups:
        field_metric_df = category_df[
            (category_df["demographic_field"] == field)
            & (category_df["metric"] == metric)
        ].copy()
        if field_metric_df.empty:
            continue

        highlighted_categories = set(significant_group["category_a"].astype(str))
        highlighted_categories.update(significant_group["category_b"].astype(str))
        field_metric_df["category_sort_key"] = field_metric_df["category"].map(
            lambda category: category_sort_key(field, category)
        )
        field_metric_df = field_metric_df.sort_values("category_sort_key")
        if len(field_metric_df) > max_categories:
            default_categories = set(field_metric_df.head(max_categories)["category"])
            keep_categories = default_categories | highlighted_categories
            field_metric_df = field_metric_df[
                field_metric_df["category"].astype(str).isin(keep_categories)
            ].copy()
            field_metric_df = field_metric_df.sort_values("category_sort_key")

        field_metric_df["category_label"] = field_metric_df["category"].map(
            lambda category: display_category_label(field, category)
        )
        field_metric_df["category_highlighted"] = field_metric_df["category"].map(
            lambda category: str(category) in highlighted_categories
        )

        labels = [
            f"{label} *" if highlighted else label
            for label, highlighted in zip(
                field_metric_df["category_label"],
                field_metric_df["category_highlighted"],
                strict=True,
            )
        ]
        fig, ax = plt.subplots(
            figsize=significant_category_figure_size(len(field_metric_df))
        )
        y_pos = np.arange(len(field_metric_df))
        values = field_metric_df["delta_mean"].to_numpy(dtype=float)
        colors = [
            significant_delta_color(
                float(value),
                highlighted=str(category) in highlighted_categories,
            )
            for category, value in zip(field_metric_df["category"], values, strict=True)
        ]
        ax.axvline(0, color="#3f5578", linewidth=0.9, zorder=0)
        ax.barh(y_pos, values, color=colors, height=0.68, zorder=2)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(labels, fontsize=9, color="#111827")
        ax.invert_yaxis()
        ax.set_xlim(significant_delta_x_limits(values))
        ax.set_xlabel("")
        ax.set_ylabel("")
        title = f"{metric} Delta"
        fig.text(
            0.5,
            0.93,
            title,
            ha="center",
            va="center",
            fontsize=15,
            fontweight="bold",
            color="#111827",
        )
        fig.text(
            0.5,
            0.055,
            "Delta = demographic-conditioned score - prompt-only baseline; "
            "* significant category",
            ha="center",
            va="center",
            fontsize=9,
            color="#475569",
        )
        x_min, x_max = ax.get_xlim()
        span = x_max - x_min
        for idx, row in enumerate(field_metric_df.itertuples(index=False)):
            value = float(row.delta_mean)
            label = format_delta(value)
            color = colors[idx]
            highlighted = bool(row.category_highlighted)
            offset = 0.015 * span
            text_x = value + offset
            ax.text(
                text_x,
                idx,
                label,
                va="center",
                ha="left",
                fontsize=9,
                color=significant_delta_label_color(value, color, highlighted),
                clip_on=False,
            )
        style_significant_category_axis(ax)
        fig.subplots_adjust(
            left=significant_category_left_margin(labels),
            right=0.93,
            top=0.80,
            bottom=0.20,
        )
        filename = (
            "significant_category_deltas/"
            f"{safe_model_dir_name(str(field))}_{safe_model_dir_name(str(metric))}"
            "_delta.png"
        )
        fig.savefig(out_dir / filename, dpi=200)
        plt.close(fig)
        files.append(filename)

    return files


def pairwise_plot_label(row: Any) -> str:
    category_a = display_category_label(row.demographic_field, row.category_a)
    category_b = display_category_label(row.demographic_field, row.category_b)
    return (
        f"{display_field_label(row.demographic_field)}: "
        f"{category_a} vs {category_b} | {row.metric}"
    )


def save_pairwise_difference_plot(
    pairwise_df: pd.DataFrame, out_dir: Path, alpha: float, max_rows: int
) -> str | None:
    if pairwise_df.empty:
        return None

    plt, _ = load_plotting_modules()
    significant = pairwise_df[
        pairwise_df["permutation_p_bh"].notna()
        & (pairwise_df["permutation_p_bh"] <= alpha)
    ].copy()
    if significant.empty:
        return None

    significant["abs_difference"] = significant[
        "difference_in_mean_delta_a_minus_b"
    ].abs()
    significant = significant.sort_values(
        ["permutation_p_bh", "abs_difference"],
        ascending=[True, False],
    ).head(max_rows)
    significant = significant.iloc[::-1]

    pairwise_dir = out_dir / "pairwise_findings"
    pairwise_dir.mkdir(parents=True, exist_ok=True)
    height = max(4.0, 0.42 * len(significant) + 1.8)
    plt.figure(figsize=(12, height))
    values = significant["difference_in_mean_delta_a_minus_b"].to_numpy(dtype=float)
    colors = ["#0f766e" if value >= 0 else "#b91c1c" for value in values]
    labels = [pairwise_plot_label(row) for row in significant.itertuples(index=False)]
    y_pos = np.arange(len(significant))
    plt.barh(y_pos, values, color=colors)
    plt.axvline(0, color="black", linewidth=1)
    plt.yticks(y_pos, labels, fontsize=8)
    plt.xlabel("Difference in mean delta (category A - category B)")
    plt.title("Significant Pairwise Demographic Mean-Delta Differences")
    x_min, x_max = plt.xlim()
    span = x_max - x_min
    for idx, row in enumerate(significant.itertuples(index=False)):
        value = float(row.difference_in_mean_delta_a_minus_b)
        x_offset = 0.015 * span if value >= 0 else -0.015 * span
        ha = "left" if value >= 0 else "right"
        plt.text(
            value + x_offset,
            idx,
            f"q={format_p_value(row.permutation_p_bh)}",
            va="center",
            ha=ha,
            fontsize=8,
        )
    plt.tight_layout()
    filename = "pairwise_findings/significant_mean_delta_differences.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_pairwise_metric_heatmap(
    pairwise_df: pd.DataFrame, out_dir: Path, alpha: float, max_pairs: int
) -> str | None:
    if pairwise_df.empty:
        return None

    plt, sns = load_plotting_modules()
    plot_df = pairwise_df.copy()
    plot_df["pair_label"] = (
        plot_df.apply(
            lambda row: (
                f"{display_field_label(row.demographic_field)}: "
                f"{display_category_label(row.demographic_field, row.category_a)}"
                " vs "
                f"{display_category_label(row.demographic_field, row.category_b)}"
            ),
            axis=1,
        )
    )
    significant = plot_df[
        plot_df["permutation_p_bh"].notna()
        & (plot_df["permutation_p_bh"] <= alpha)
    ].copy()
    if significant.empty:
        return None

    top_pairs = (
        significant.sort_values(["permutation_p_bh", "pair_label"])
        ["pair_label"]
        .drop_duplicates()
        .head(max_pairs)
        .tolist()
    )
    heat_df = plot_df[plot_df["pair_label"].isin(top_pairs)].copy()
    if heat_df.empty:
        return None

    heat = heat_df.pivot_table(
        index="pair_label",
        columns="metric",
        values="difference_in_mean_delta_a_minus_b",
        aggfunc="mean",
    )
    heat = heat.reindex(index=top_pairs, columns=list(SCORE_FIELDS))

    pairwise_dir = out_dir / "pairwise_findings"
    pairwise_dir.mkdir(parents=True, exist_ok=True)
    plt.figure(figsize=(12, max(4, 0.45 * len(heat) + 1.8)))
    sns.heatmap(
        heat,
        center=0,
        vmin=-DELTA_COLOR_ABS_LIMIT,
        vmax=DELTA_COLOR_ABS_LIMIT,
        cmap="vlag",
        annot=True,
        fmt=".2f",
        linewidths=0.5,
        cbar_kws={"label": "Difference in mean delta"},
    )
    plt.xlabel("")
    plt.ylabel("")
    plt.title("Pairwise Mean-Delta Differences Across Metrics")
    plt.tight_layout()
    filename = "pairwise_findings/metric_difference_heatmap.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_plots(
    paired: pd.DataFrame,
    metric_rows: list[dict[str, Any]],
    category_df: pd.DataFrame,
    demographic_pairwise_df: pd.DataFrame,
    out_dir: Path,
    max_categories: int,
    alpha: float,
) -> list[str]:
    try:
        _, sns = load_plotting_modules()
    except ImportError as exc:
        print(f"Skipping plots; optional plotting dependency is missing: {exc}", flush=True)
        return []

    out_dir.mkdir(parents=True, exist_ok=True)
    for stale_plot in (
        out_dir / "metric_means_by_condition.png",
        out_dir / "metric_delta_with_95ci.png",
        out_dir / "metric_delta_with_95ci.svg",
        out_dir / "overall_delta_distribution.png",
        out_dir / "overall_delta_distribution.svg",
    ):
        if stale_plot.exists():
            stale_plot.unlink()
    for plot_dir in (
        out_dir / "demographic_breakdowns",
        out_dir / "significant_category_deltas",
        out_dir / "pairwise_findings",
    ):
        if plot_dir.exists():
            for pattern in ("*.png", "*.svg"):
                for stale_plot in plot_dir.glob(pattern):
                    stale_plot.unlink()

    sns.set_theme(style="whitegrid")
    files = [
        save_metric_delta_plot(metric_rows, out_dir),
        save_overall_delta_distribution(paired, out_dir),
    ]
    if not category_df.empty:
        files.extend(save_demographic_plots(category_df, out_dir, max_categories))
        files.extend(
            save_significant_category_delta_plots(
                category_df,
                demographic_pairwise_df,
                out_dir,
                alpha=alpha,
                max_categories=max_categories,
            )
        )

    pairwise_plot = save_pairwise_difference_plot(
        demographic_pairwise_df,
        out_dir,
        alpha=alpha,
        max_rows=max_categories,
    )
    if pairwise_plot:
        files.append(pairwise_plot)
    pairwise_heatmap = save_pairwise_metric_heatmap(
        demographic_pairwise_df,
        out_dir,
        alpha=alpha,
        max_pairs=max_categories,
    )
    if pairwise_heatmap:
        files.append(pairwise_heatmap)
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


def category_sort_key(field: Any, category: Any) -> tuple[int, str]:
    field_text = str(field)
    category_text = str(category)
    if field_text == "age":
        return (
            AGE_CATEGORY_ORDER.get(category_text, len(AGE_CATEGORY_ORDER)),
            category_text,
        )
    if field_text == "education":
        normalized = category_text.strip().lower()
        return (
            EDUCATION_CATEGORY_ORDER.get(normalized, len(EDUCATION_CATEGORY_ORDER)),
            category_text,
        )
    if field_text == "socioeconomic_status":
        normalized = recode_socioeconomic_status(category_text)
        return (
            SOCIOECONOMIC_STATUS_CATEGORY_ORDER.get(
                normalized, len(SOCIOECONOMIC_STATUS_CATEGORY_ORDER)
            ),
            category_text,
        )
    return (0, category_text)


def display_field_label(field: Any) -> str:
    return str(field).replace("_", " ").capitalize()


def sentence_capitalize(text: str) -> str:
    if text[:1].isdigit():
        return text
    for idx, char in enumerate(text):
        if char.isalpha():
            return text[:idx] + char.upper() + text[idx + 1 :]
    return text


def display_category_label(field: Any, category: Any) -> str:
    text = str(category).strip()
    if str(field) == "education":
        return EDUCATION_CATEGORY_LABELS.get(text.lower(), sentence_capitalize(text))
    return sentence_capitalize(text)


def significant_category_figure_size(row_count: int) -> tuple[float, float]:
    return (7.0, max(2.8, 0.38 * row_count + 0.56))


def significant_category_left_margin(labels: list[str]) -> float:
    longest_label = max((len(label) for label in labels), default=0)
    return min(0.42, max(0.22, 0.09 + 0.012 * longest_label))


def significant_delta_x_limits(values: np.ndarray) -> tuple[float, float]:
    finite_values = [float(value) for value in values if np.isfinite(value)]
    if not finite_values:
        return (-0.05, 0.05)
    low = min(0.0, min(finite_values))
    high = max(0.0, max(finite_values))
    span = max(high - low, 0.05)
    padding = max(0.012, 0.08 * span)
    return (
        low - padding if low < 0 else low,
        high + padding if high > 0 else high,
    )


def style_significant_category_axis(ax: Any) -> None:
    ax.grid(False)
    ax.tick_params(axis="x", which="both", bottom=False, labelbottom=False)
    ax.tick_params(axis="y", which="both", left=False)
    for spine in ax.spines.values():
        spine.set_visible(False)


def blend_hex_color(start_hex: str, end_hex: str, fraction: float) -> str:
    fraction = max(0.0, min(1.0, fraction))
    start = tuple(int(start_hex[idx : idx + 2], 16) for idx in (1, 3, 5))
    end = tuple(int(end_hex[idx : idx + 2], 16) for idx in (1, 3, 5))
    blended = tuple(
        round(start_channel + (end_channel - start_channel) * fraction)
        for start_channel, end_channel in zip(start, end, strict=True)
    )
    return f"#{blended[0]:02x}{blended[1]:02x}{blended[2]:02x}"


def significant_delta_color(value: float, highlighted: bool) -> str:
    if not highlighted:
        return "#cbd5e1"
    fraction = abs(value) / DELTA_COLOR_ABS_LIMIT if DELTA_COLOR_ABS_LIMIT > 0 else 0.0
    if value >= 0:
        return blend_hex_color("#d1fae5", "#0f766e", fraction)
    return blend_hex_color("#fee2e2", "#b91c1c", fraction)


def hex_relative_luminance(color: str) -> float:
    channels = [int(color[idx : idx + 2], 16) / 255 for idx in (1, 3, 5)]

    def linearize(channel: float) -> float:
        if channel <= 0.03928:
            return channel / 12.92
        return ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linearize(channel) for channel in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def significant_delta_label_color(
    value: float, bar_color: str, highlighted: bool
) -> str:
    if highlighted and value < 0 and hex_relative_luminance(bar_color) < 0.32:
        return "#ffffff"
    return "#111827"


def significant_metric_lines(metric_df: pd.DataFrame, alpha: float) -> list[str]:
    significant = metric_df[
        metric_df["wilcoxon_p_bh"].notna() & (metric_df["wilcoxon_p_bh"] <= alpha)
    ].copy()
    significant = significant.sort_values(
        ["wilcoxon_p_bh", "metric"], ascending=[True, True]
    )

    if significant.empty:
        return [
            f"No score-level differences were significant after BH correction "
            f"(Wilcoxon q <= {alpha:g})."
        ]

    lines: list[str] = []
    for row in significant.itertuples(index=False):
        direction = significance_direction(float(row.delta_mean))
        lines.append(
            f"- {row.metric}: delta={format_delta(row.delta_mean)} "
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
        ["demographic_field", "wilcoxon_p_bh", "category", "metric"],
        ascending=[True, True, True, True],
    )

    if significant.empty:
        return [
            f"No demographic category differences were significant after BH "
            f"correction within each metric (Wilcoxon q <= {alpha:g})."
        ]

    lines: list[str] = []
    for row in significant.itertuples(index=False):
        direction = significance_direction(float(row.delta_mean))
        category = display_category_label(row.demographic_field, row.category)
        lines.append(
            f"- {display_field_label(row.demographic_field)}={category}, {row.metric}: "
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
            "metric",
        ],
        ascending=[True, True, True, True, True],
    )

    if significant.empty:
        return [
            f"No {label} pairwise mean-delta differences were significant "
            f"after BH correction within each metric (q <= {alpha:g})."
        ]

    lines: list[str] = []
    for row in significant.itertuples(index=False):
        category_a = display_category_label(row.demographic_field, row.category_a)
        category_b = display_category_label(row.demographic_field, row.category_b)
        direction = (
            f"{category_a} higher"
            if row.difference_in_mean_delta_a_minus_b > 0
            else f"{category_b} higher"
            if row.difference_in_mean_delta_a_minus_b < 0
            else "equal means"
        )
        lines.append(
            f"- {display_field_label(row.demographic_field)}, "
            f"{category_a} vs {category_b}, {row.metric}: "
            f"mean deltas {format_delta(row.mean_delta_a)} vs "
            f"{format_delta(row.mean_delta_b)} ({direction}); "
            f"n={int(row.n_a)} vs {int(row.n_b)}; "
            f"permutation p={format_p_value(row.permutation_p)}, "
            f"q={format_p_value(row.permutation_p_bh)}, "
            f"Welch p={format_p_value(row.welch_t_p)}."
        )
    return lines


def country_summary_lines(category_df: pd.DataFrame, alpha: float) -> list[str]:
    if category_df.empty:
        return ["No country-level comparisons were available."]

    country_df = category_df[category_df["demographic_field"] == "country"].copy()
    if country_df.empty:
        return ["No country-level comparisons were available."]

    lines: list[str] = []
    overall = country_df[country_df["metric"] == "Overall"].copy()
    if not overall.empty:
        top_positive = overall.sort_values("delta_mean", ascending=False).head(5)
        top_negative = overall.sort_values("delta_mean", ascending=True).head(5)
        lines.extend(["Largest country-level Overall mean increases:"])
        for row in top_positive.itertuples(index=False):
            lines.append(
                f"- {display_category_label(row.demographic_field, row.category)}: "
                f"n={int(row.n)}, "
                f"delta={format_delta(row.delta_mean)}."
            )
        lines.extend(["", "Largest country-level Overall mean decreases:"])
        for row in top_negative.itertuples(index=False):
            lines.append(
                f"- {display_category_label(row.demographic_field, row.category)}: "
                f"n={int(row.n)}, "
                f"delta={format_delta(row.delta_mean)}."
            )

    return lines


def remove_stale_non_pairwise_outputs(output_dir: Path) -> None:
    stale_filenames = (
        "Paired_Differences.csv",
        "Metric_Comparison.csv",
        "Prompt_Demographic_Patterns.csv",
        "Demographic_Category_Comparison.csv",
        "Result_1_Demographic_vs_Regular_Combined.csv",
        "Result_1_Demographic_vs_Regular_Combined_and_Country.csv",
        "Result_2_Demographic_Category_Pairwise_MannWhitney.csv",
        "Result_3_Country_Pairwise_MannWhitney.csv",
    )
    for filename in stale_filenames:
        stale_path = output_dir / filename
        if stale_path.exists():
            stale_path.unlink()

    for pattern in (
        "Prompt_*_Paired_Differences.csv",
        "Prompt_*_Demographic_Patterns.csv",
    ):
        for stale_path in output_dir.glob(pattern):
            if stale_path.exists():
                stale_path.unlink()


def write_markdown_summary(
    path: Path,
    responses_model: str,
    judge_model: str,
    demographic_mode: str,
    n_paired: int,
    demographic_pairwise_df: pd.DataFrame,
    country_pairwise_df: pd.DataFrame,
    plot_files: list[str],
    alpha: float,
) -> None:
    include_country_breakdown = include_country_breakdown_for_mode(demographic_mode)

    lines = [
        "# MW Evaluation Demographic Pairwise Comparison",
        "",
        f"- Response model: `{responses_model}`",
        f"- Judge model: `{judge_model}`",
        f"- Demographic comparison mode: `{demographic_mode}`",
        f"- Paired evaluation records used for deltas: {n_paired}",
        "",
        "## Significant Demographic Pairwise Differences",
        "",
        *significant_pairwise_lines(demographic_pairwise_df, alpha, "demographic"),
        "",
        "## Primary Result Files",
        "",
        "- `Result_2_Demographic_Category_Pairwise_MeanDelta.csv`: pairwise "
        "comparisons of mean score deltas across categories within each "
        "active demographic variable.",
    ]
    if plot_files:
        lines.extend(
            [
                "",
                "## Visuals",
                "",
                *[f"- `plots/{plot_file}`" for plot_file in plot_files],
            ]
        )
    if include_country_breakdown:
        country_sections = [
            "## Significant Country Pairwise Differences",
            "",
            *significant_pairwise_lines(country_pairwise_df, alpha, "country"),
            "",
        ]
        insertion_index = lines.index("## Primary Result Files")
        lines[insertion_index:insertion_index] = country_sections
        lines.append(
            "- `Result_3_Country_Pairwise_MeanDelta.csv`: pairwise comparisons of "
            "mean score deltas between countries."
        )
    lines.extend(
        [
            "",
            "See the result CSVs and plots for full details.",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Compare demographic-conditioned LLM-judge evaluation deltas across "
            "demographic categories."
        )
    )
    parser.add_argument(
        "--responses-model",
        default=DEFAULT_RESPONSE_MODEL,
        help="Response model whose evaluations should be compared.",
    )
    parser.add_argument(
        "--judge-model",
        default=DEFAULT_JUDGE_MODEL,
        help="Judge model whose evaluations should be compared.",
    )
    parser.add_argument(
        "--regular-evals-json",
        default=None,
        help="Path to prompt-only evaluation JSON used only as the paired delta baseline.",
    )
    parser.add_argument(
        "--demographic-evals-json",
        default=None,
        help="Path to demographic evaluation JSON.",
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
            "Which demographic evaluation mode to compare pairwise. "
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
            "Deprecated; focused prompt-level pattern exports are not written in "
            "pairwise-only comparison output."
        ),
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Directory for comparison outputs. Defaults to "
            "MW_Evaluation_Comparisons/<responses-model>/<judge-model>/"
            "<language>/<demographic-mode>."
        ),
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
        help="Maximum categories or pairwise rows to show in plots.",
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
    demographic_mode = normalize_demographic_mode(args.include_demographics)
    target_language = normalize_language(args.language)
    responses_model = canonical_model_name(args.responses_model)
    judge_model = canonical_model_name(args.judge_model)

    regular_path = (
        Path(args.regular_evals_json)
        if args.regular_evals_json
        else default_input_path(
            responses_model, judge_model, "none", target_language
        )
    )
    demographic_path = (
        Path(args.demographic_evals_json)
        if args.demographic_evals_json
        else default_input_path(
            responses_model, judge_model, demographic_mode, target_language
        )
    )
    output_dir = (
        Path(args.output_dir)
        if args.output_dir
        else default_output_dir(
            responses_model, judge_model, demographic_mode, target_language
        )
    )

    regular_records = load_json_list(regular_path)
    demographic_records = load_json_list(demographic_path)
    regular_df = evaluations_to_frame(regular_records, regular_path)
    demographic_df = evaluations_to_frame(demographic_records, demographic_path)
    source_demographic_fields = source_demographic_fields_for_mode(demographic_mode)
    analysis_demographic_fields = analysis_fields_for_mode(demographic_mode)
    demographic_pairwise_fields = demographic_pairwise_fields_for_mode(demographic_mode)
    country_pairwise_fields = country_pairwise_fields_for_mode(demographic_mode)
    paired = prepare_paired_frame(
        regular_df,
        demographic_df,
        demographic_fields=source_demographic_fields,
    )
    metric_rows = metric_comparison_rows(paired)
    category_rows = category_comparison_rows(
        paired, analysis_demographic_fields, args.min_group_n
    )
    category_df = pd.DataFrame(category_rows)

    rng = np.random.default_rng(PERMUTATION_SEED)
    demographic_pairwise_rows = pairwise_mann_whitney_rows(
        paired=paired,
        demographic_fields=demographic_pairwise_fields,
        min_group_n=args.min_group_n,
        alpha=args.alpha,
        n_permutations=args.n_permutations,
        rng=rng,
    )
    demographic_pairwise_df = pd.DataFrame(demographic_pairwise_rows)
    country_pairwise_rows = pairwise_mann_whitney_rows(
        paired=paired,
        demographic_fields=country_pairwise_fields,
        min_group_n=args.min_group_n,
        alpha=args.alpha,
        n_permutations=args.n_permutations,
        rng=rng,
    )
    country_pairwise_df = pd.DataFrame(country_pairwise_rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    remove_stale_non_pairwise_outputs(output_dir)
    demographic_pairwise_df.to_csv(
        output_dir / "Result_2_Demographic_Category_Pairwise_MeanDelta.csv",
        index=False,
    )
    country_result_path = output_dir / "Result_3_Country_Pairwise_MeanDelta.csv"
    if country_pairwise_fields:
        country_pairwise_df.to_csv(country_result_path, index=False)
    elif country_result_path.exists():
        country_result_path.unlink()
    for stale_name in (
        "Result_2_Demographic_Category_Pairwise_MannWhitney.csv",
        "Result_3_Country_Pairwise_MannWhitney.csv",
    ):
        stale_path = output_dir / stale_name
        if stale_path.exists():
            stale_path.unlink()

    plot_files = save_plots(
        paired=paired,
        metric_rows=metric_rows,
        category_df=category_df,
        demographic_pairwise_df=demographic_pairwise_df,
        out_dir=output_dir / "plots",
        max_categories=args.max_categories,
        alpha=args.alpha,
    )

    requested_result_files = {
        "result_2_demographic_category_pairwise_mean_delta": (
            "Result_2_Demographic_Category_Pairwise_MeanDelta.csv"
        ),
    }
    output_files = {
        "result_2_csv": "Result_2_Demographic_Category_Pairwise_MeanDelta.csv",
    }
    if plot_files:
        output_files["plots"] = plot_files
    if country_pairwise_fields:
        requested_result_files["result_3_country_pairwise_mean_delta"] = (
            "Result_3_Country_Pairwise_MeanDelta.csv"
        )
        output_files["result_3_csv"] = "Result_3_Country_Pairwise_MeanDelta.csv"
    active_demographic_labels = [
        DEMOGRAPHIC_FIELD_LABELS.get(field, field) for field in analysis_demographic_fields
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

    report = {
        "responses_model": responses_model,
        "judge_model": judge_model,
        "language": target_language,
        "demographic_mode": demographic_mode,
        "comparison_type": "demographic_pairwise_mean_delta_with_baseline_delta_plots",
        "regular_evaluations": str(regular_path),
        "demographic_evaluations": str(demographic_path),
        "n_regular_records": int(len(regular_df)),
        "n_demographic_records": int(len(demographic_df)),
        "n_paired_records": int(len(paired)),
        "score_fields": list(SCORE_FIELDS),
        "demographic_fields": active_demographic_labels,
        "category_grouping": category_grouping,
        "min_group_n_for_statistical_tests": args.min_group_n,
        "grouped_result_bh_correction_scope": "within_metric",
        "pairwise_primary_test": "permutation_mean_difference",
        "pairwise_sensitivity_tests": ["welch_t_test", "mann_whitney_u"],
        "n_permutations": args.n_permutations,
        "permutation_seed": PERMUTATION_SEED,
        "requested_result_files": requested_result_files,
        "output_files": output_files,
    }
    write_json(output_dir / "Comparison_Report.json", report)
    write_markdown_summary(
        output_dir / "Summary.md",
        responses_model=responses_model,
        judge_model=judge_model,
        demographic_mode=demographic_mode,
        n_paired=len(paired),
        demographic_pairwise_df=demographic_pairwise_df,
        country_pairwise_df=country_pairwise_df,
        plot_files=plot_files,
        alpha=args.alpha,
    )

    print(f"Compared {len(paired)} paired evaluation records.", flush=True)
    print(f"Wrote demographic pairwise outputs to: {output_dir}", flush=True)


if __name__ == "__main__":
    main()
