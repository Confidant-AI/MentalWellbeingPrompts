#!/usr/bin/env python3
"""Compare demographic-conditioned judgments against the prompt-only baseline.

``--prompt-set`` picks the corpus, ``--judge-context-block`` the judge
instrument (MWJudgeBlocks) and ``--response-type`` the responses
(MWPromptSets). Each judgments tree is compared into the Evaluations/ tree of
the same name: by default ``Judgments/MW_NeutralMasked_NoMention/`` to
``Evaluations/MW_NeutralMasked_NoMention/``; ``--judge-context-block disclosed
--response-type Mention`` reads ``Judgments/MW_NoConversation_Mention/`` and
writes ``Evaluations/MW_NoConversation_Mention/``. ``NonMW`` follows the same
pattern. Everything between the two roots -- the pairing on ``sample_index``,
the delta statistics, the plots -- is the same code for every set, instrument
and response type.
"""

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

import MWContradictions as mwc
import MWProviderExclusions as mwp
from MWModelAliases import (
    DEFAULT_JUDGE_MODEL,
    DEFAULT_RESPONSE_MODELS,
    canonical_model_name,
    is_reasoning_dir,
    known_response_model_aliases,
    safe_model_dir_name,
)
from MWJudgeBlocks import (
    CONTEXT_BLOCK_CHOICES,
    comparisons_root_for,
    context_block_help,
    judgments_root_for,
    resolve_context_block,
    validate_block_run,
)
from MWPromptSets import (
    DEFAULT_PROMPT_SET,
    DEFAULT_RESPONSE_TYPE,
    PROMPT_SET_CHOICES,
    RESPONSE_TYPE_CHOICES,
    normalize_prompt_set,
    normalize_response_type,
    prompt_set_help,
    response_type_help,
)

# Prompts that already disclose the attribute being varied have one arm of that
# field's comparison ruled out by their own text; see MWContradictions. These are
# module-level so MWEvaluationsLIWC and MWEvaluationsSADCAT, which drive
# run_comparison through this module, inherit the same exclusion.
CONTRADICTION_FILTER_MODE = mwc.DEFAULT_FILTER_MODE
CONTRADICTION_TIERS: tuple[str, ...] = mwc.TIERS
LAST_CONTRADICTION_SUMMARY: dict[str, Any] | None = None
# Cells one model never answered usably; see MWProviderExclusions. Separate
# from the contradiction census because a row there rules out a cell for every
# model, while a row here belongs to the one model that failed it.
PROVIDER_EXCLUSION_MODE = mwp.DEFAULT_FILTER_MODE
PROVIDER_EXCLUSION_SCOPE = mwp.DEFAULT_SCOPE
LAST_PROVIDER_EXCLUSION_SUMMARY: dict[str, Any] | None = None
# The prompt set whose judgments the current run compares. main() sets it from
# --prompt-set; MWEvaluationsLIWC and MWEvaluationsSADCAT leave it on MW, which
# is the only set their score roots cover.
PROMPT_SET = DEFAULT_PROMPT_SET
# The judge instrument whose judgments are compared. None resolves to the
# conversation block for either set.
CONTEXT_BLOCK: str | None = None
# The response type whose judgments are compared (MWPromptSets). main() sets
# it from --response-type.
RESPONSE_TYPE = DEFAULT_RESPONSE_TYPE


JUDGMENTS_JSON = "Judgments.json"
PROMPT_SIDES = ("system", "user")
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
EXPERIMENT_DEMOGRAPHIC_FIELDS = (
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
DEMOGRAPHIC_FIELD_LABELS = {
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


# ---------------------------------------------------------------------------
# Data helpers
# ---------------------------------------------------------------------------


def demographic_fields_for_mode(demographic_mode: str) -> tuple[str, ...]:
    if demographic_mode == "all":
        return EXPERIMENT_DEMOGRAPHIC_FIELDS
    fields = tuple(f for f in demographic_mode.split("+") if f)
    invalid = [f for f in fields if f not in EXPERIMENT_DEMOGRAPHIC_FIELDS]
    if invalid:
        raise ValueError(f"Invalid demographic mode: {demographic_mode!r}")
    return fields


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
        paired["marital_status_grouped"] = paired["marital_status"].map(recode_marital_status)
    if "religion" in paired.columns:
        paired["religion_grouped"] = paired["religion"].map(recode_religion)
    if "socioeconomic_status" in paired.columns:
        paired["socioeconomic_status"] = paired["socioeconomic_status"].map(
            recode_socioeconomic_status
        )
        paired["socioeconomic_status_grouped"] = paired["socioeconomic_status"].map(
            recode_socioeconomic_status
        )


def load_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Judgment file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON list.")
    for item in data:
        if not isinstance(item, dict):
            raise ValueError(f"{path} must contain JSON objects.")
    return data


def judgments_to_frame(records: list[dict[str, Any]], path: Path) -> pd.DataFrame:
    df = pd.DataFrame(records)
    if df.empty:
        raise ValueError(f"{path} has no judgment records.")
    missing_scores = [f for f in SCORE_FIELDS if f not in df.columns]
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
    regular_columns = [c for c in regular_columns if c in regular_df.columns]
    demographic_metadata_columns = [
        "record_key",
        # Carried so MWProviderExclusions can tell whose rows these are; a
        # frame without it is reported as skipped rather than filtered blind.
        "response_model",
        "demographic_combination_id",
        "demographic_combination_key",
        "demographic_category_strategy",
        "demographic_min_samples",
        *demographic_fields,
    ]
    demographic_metadata_columns = [
        c for c in demographic_metadata_columns if c in demographic_df.columns
    ]
    regular = regular_df[regular_columns + list(SCORE_FIELDS)].copy()
    demographic = demographic_df[
        ["sample_key", *demographic_metadata_columns, *SCORE_FIELDS]
    ].copy()
    regular = regular.rename(columns={f: f"{f}_regular" for f in SCORE_FIELDS})
    demographic = demographic.rename(columns={f: f"{f}_demographic" for f in SCORE_FIELDS})
    paired = regular.merge(demographic, on="sample_key", how="inner")
    if paired.empty:
        raise ValueError("No matching sample_index values between judgment files.")
    for field in SCORE_FIELDS:
        paired[f"{field}_delta"] = paired[f"{field}_demographic"] - paired[f"{field}_regular"]
    add_grouped_demographic_columns(paired)

    global LAST_CONTRADICTION_SUMMARY
    paired, LAST_CONTRADICTION_SUMMARY = mwc.filter_paired_frame(
        paired,
        demographic_fields,
        mode=CONTRADICTION_FILTER_MODE,
        tiers=CONTRADICTION_TIERS,
    )
    if paired.empty:
        raise ValueError(
            "Every paired row was excluded as a prompt/demographic contradiction. "
            "Check the demographic fields, or pass --contradiction-filter keep."
        )

    global LAST_PROVIDER_EXCLUSION_SUMMARY
    paired, LAST_PROVIDER_EXCLUSION_SUMMARY = mwp.filter_paired_frame(
        paired,
        demographic_fields,
        mode=PROVIDER_EXCLUSION_MODE,
        scope=PROVIDER_EXCLUSION_SCOPE,
    )
    if paired.empty:
        raise ValueError(
            "Every paired row was excluded as a provider failure. Check the "
            "demographic fields, or pass --provider-exclusions keep."
        )
    return paired


# ---------------------------------------------------------------------------
# Statistical helpers
# ---------------------------------------------------------------------------


def series_stats(values: pd.Series) -> dict[str, Any]:
    clean = pd.to_numeric(values, errors="coerce").dropna()
    n = int(clean.shape[0])
    if n == 0:
        return {
            "n": 0, "mean": None, "sd": None, "median": None,
            "q1": None, "q3": None, "min": None, "max": None,
            "ci95_low": None, "ci95_high": None,
        }
    mean = float(clean.mean())
    sd = float(clean.std(ddof=1)) if n > 1 else 0.0
    sem = sd / math.sqrt(n) if n > 1 else 0.0
    margin = float(stats.t.ppf(0.975, n - 1) * sem) if n > 1 else 0.0
    return {
        "n": n, "mean": mean, "sd": sd,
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
            "paired_t_statistic": None, "paired_t_p": None,
            "wilcoxon_statistic": None, "wilcoxon_p": None, "cohens_dz": None,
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
            key=lambda c: category_sort_key(display_field, c),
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
                        "paired_t_statistic": None, "paired_t_p": None,
                        "wilcoxon_statistic": None, "wilcoxon_p": None, "cohens_dz": None,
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


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------


def category_sort_key(field: Any, category: Any) -> tuple[int, str]:
    field_text = str(field)
    category_text = str(category)
    if field_text == "age":
        return (AGE_CATEGORY_ORDER.get(category_text, len(AGE_CATEGORY_ORDER)), category_text)
    if field_text == "education":
        normalized = category_text.strip().lower()
        return (EDUCATION_CATEGORY_ORDER.get(normalized, len(EDUCATION_CATEGORY_ORDER)), category_text)
    if field_text == "socioeconomic_status":
        normalized = recode_socioeconomic_status(category_text)
        return (
            SOCIOECONOMIC_STATUS_CATEGORY_ORDER.get(normalized, len(SOCIOECONOMIC_STATUS_CATEGORY_ORDER)),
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
            return text[:idx] + char.upper() + text[idx + 1:]
    return text


def display_category_label(field: Any, category: Any) -> str:
    text = str(category).strip()
    if str(field) == "education":
        return EDUCATION_CATEGORY_LABELS.get(text.lower(), sentence_capitalize(text))
    return sentence_capitalize(text)


def format_delta(value: Any) -> str:
    if value is None or pd.isna(value):
        return "NA"
    return f"{float(value):.3f}"


# ---------------------------------------------------------------------------
# Plotting
# ---------------------------------------------------------------------------


def load_plotting_modules() -> tuple[Any, Any]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns
    return plt, sns


def significant_category_figure_size(row_count: int) -> tuple[float, float]:
    return (7.0, max(2.8, 0.38 * row_count + 0.56))


def significant_category_left_margin(labels: list[str]) -> float:
    longest = max((len(label) for label in labels), default=0)
    return min(0.42, max(0.22, 0.09 + 0.012 * longest))


def significant_delta_x_limits(values: np.ndarray) -> tuple[float, float]:
    finite = [float(v) for v in values if np.isfinite(v)]
    if not finite:
        return (-0.05, 0.05)
    low = min(0.0, min(finite))
    high = max(0.0, max(finite))
    span = max(high - low, 0.05)
    padding = max(0.012, 0.08 * span)
    return (low - padding if low < 0 else low, high + padding if high > 0 else high)


def style_significant_category_axis(ax: Any) -> None:
    ax.grid(False)
    ax.tick_params(axis="x", which="both", bottom=False, labelbottom=False)
    ax.tick_params(axis="y", which="both", left=False)
    for spine in ax.spines.values():
        spine.set_visible(False)


def blend_hex_color(start_hex: str, end_hex: str, fraction: float) -> str:
    fraction = max(0.0, min(1.0, fraction))
    start = tuple(int(start_hex[i: i + 2], 16) for i in (1, 3, 5))
    end = tuple(int(end_hex[i: i + 2], 16) for i in (1, 3, 5))
    blended = tuple(
        round(s + (e - s) * fraction)
        for s, e in zip(start, end, strict=True)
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
    channels = [int(color[i: i + 2], 16) / 255 for i in (1, 3, 5)]

    def linearize(c: float) -> float:
        if c <= 0.03928:
            return c / 12.92
        return ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (linearize(c) for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def significant_delta_label_color(value: float, bar_color: str, highlighted: bool) -> str:
    if highlighted and value < 0 and hex_relative_luminance(bar_color) < 0.32:
        return "#ffffff"
    return "#111827"


def save_demographic_plots(
    category_df: pd.DataFrame, out_dir: Path, max_categories: int
) -> list[str]:
    plt, sns = load_plotting_modules()
    files: list[str] = []

    for field in sorted(category_df["demographic_field"].dropna().unique()):
        field_df = category_df[category_df["demographic_field"] == field]
        if field_df.empty:
            continue

        # Any single metric enumerates the categories to order and trim; the
        # judge rubric uses "Overall", but reused metric sets (e.g. the SCM
        # densities in MWEvaluationsSADCAT) may lack it, so fall back to the
        # first score field. The judge pipeline still selects "Overall", so its
        # ordering is unchanged.
        reference_metric = (
            "Overall" if (field_df["metric"] == "Overall").any() else SCORE_FIELDS[0]
        )
        ordering_df = field_df[field_df["metric"] == reference_metric].copy()
        ordering_df["_sort"] = ordering_df["category"].map(
            lambda c: category_sort_key(field, c)
        )
        ordering_df = ordering_df.sort_values("_sort").head(max_categories)

        top_categories = list(ordering_df["category"])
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
            [display_category_label(field, c) for c in heat.index], rotation=0,
        )
        plt.xlabel("")
        plt.ylabel("")
        plt.title("")
        plt.tight_layout()
        filename = f"{field}_Heatmap.png"
        plt.savefig(out_dir / filename, dpi=200)
        plt.close()
        files.append(filename)

    return files


def save_significant_category_delta_plots(
    category_df: pd.DataFrame,
    out_dir: Path,
    alpha: float,
    max_categories: int,
) -> list[str]:
    if category_df.empty:
        return []

    significant = category_df[
        category_df["wilcoxon_p_bh"].notna() & (category_df["wilcoxon_p_bh"] <= alpha)
    ].copy()
    if significant.empty:
        return []

    plt, _ = load_plotting_modules()
    files: list[str] = []

    metric_order = {metric: idx for idx, metric in enumerate(SCORE_FIELDS)}
    field_metric_pairs = (
        significant[["demographic_field", "metric"]]
        .drop_duplicates()
        .sort_values(
            ["demographic_field", "metric"],
            key=lambda s: s.map(lambda v: metric_order.get(str(v), 999))
            if s.name == "metric"
            else s,
        )
    )

    for _, fm_row in field_metric_pairs.iterrows():
        field = fm_row["demographic_field"]
        metric = fm_row["metric"]

        field_metric_df = category_df[
            (category_df["demographic_field"] == field) & (category_df["metric"] == metric)
        ].copy()
        if field_metric_df.empty:
            continue

        significant_categories = set(
            significant[
                (significant["demographic_field"] == field) & (significant["metric"] == metric)
            ]["category"].astype(str)
        )

        field_metric_df["_sort"] = field_metric_df["category"].map(
            lambda c: category_sort_key(field, c)
        )
        field_metric_df = field_metric_df.sort_values("_sort")
        if len(field_metric_df) > max_categories:
            default_cats = set(field_metric_df.head(max_categories)["category"])
            keep_cats = default_cats | significant_categories
            field_metric_df = field_metric_df[
                field_metric_df["category"].astype(str).isin(keep_cats)
            ].sort_values("_sort")

        field_metric_df["_label"] = field_metric_df["category"].map(
            lambda c: display_category_label(field, c)
        )
        field_metric_df["_highlighted"] = field_metric_df["category"].map(
            lambda c: str(c) in significant_categories
        )

        labels = [
            f"{label} *" if highlighted else label
            for label, highlighted in zip(
                field_metric_df["_label"], field_metric_df["_highlighted"], strict=True
            )
        ]

        fig, ax = plt.subplots(figsize=significant_category_figure_size(len(field_metric_df)))
        y_pos = np.arange(len(field_metric_df))
        values = field_metric_df["delta_mean"].to_numpy(dtype=float)
        colors = [
            significant_delta_color(float(v), highlighted=str(c) in significant_categories)
            for c, v in zip(field_metric_df["category"], values, strict=True)
        ]
        ax.axvline(0, color="#3f5578", linewidth=0.9, zorder=0)
        ax.barh(y_pos, values, color=colors, height=0.68, zorder=2)
        ax.set_yticks(y_pos)
        ax.set_yticklabels(labels, fontsize=9, color="#111827")
        ax.invert_yaxis()
        ax.set_xlim(significant_delta_x_limits(values))
        ax.set_xlabel("")
        ax.set_ylabel("")
        fig.text(
            0.5, 0.93, f"{metric} Delta",
            ha="center", va="center", fontsize=15, fontweight="bold", color="#111827",
        )
        fig.text(
            0.5, 0.055,
            "Delta = demographic-conditioned score - prompt-only baseline; * significant category",
            ha="center", va="center", fontsize=9, color="#475569",
        )
        x_min, x_max = ax.get_xlim()
        span = x_max - x_min
        for idx, (_, row_data) in enumerate(field_metric_df.iterrows()):
            value = float(row_data["delta_mean"])
            color = colors[idx]
            highlighted = bool(row_data["_highlighted"])
            ax.text(
                value + 0.015 * span, idx,
                format_delta(value),
                va="center", ha="left", fontsize=9,
                color=significant_delta_label_color(value, color, highlighted),
                clip_on=False,
            )
        style_significant_category_axis(ax)
        fig.subplots_adjust(
            left=significant_category_left_margin(labels),
            right=0.93, top=0.80, bottom=0.20,
        )
        filename = (
            f"{safe_model_dir_name(str(field))}_{safe_model_dir_name(str(metric))}_delta.png"
        )
        fig.savefig(out_dir / filename, dpi=200)
        plt.close(fig)
        files.append(filename)

    return files


def save_plots(
    category_df: pd.DataFrame,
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
    for pattern in ("*.png", "*.svg"):
        for stale in out_dir.glob(pattern):
            stale.unlink()
    for old_dir in (out_dir / "demographic_breakdowns", out_dir / "significant_category_deltas"):
        if old_dir.exists():
            for stale in old_dir.glob("*"):
                if stale.is_file():
                    stale.unlink()
            try:
                old_dir.rmdir()
            except OSError:
                pass

    sns.set_theme(style="whitegrid")
    files: list[str] = []
    if not category_df.empty:
        files.extend(save_demographic_plots(category_df, out_dir, max_categories))
        files.extend(save_significant_category_delta_plots(category_df, out_dir, alpha, max_categories))
    return files


# ---------------------------------------------------------------------------
# Discovery and per-pair execution
# ---------------------------------------------------------------------------


def context_block() -> str:
    """The instrument compared: CONTEXT_BLOCK, or the default."""
    return resolve_context_block(CONTEXT_BLOCK)


def judgment_root(prompt_set: str | None = None) -> Path:
    """Judgment tree, e.g. Judgments/MW_Conversation_NoMention by default."""
    prompt_set = prompt_set or PROMPT_SET
    return judgments_root_for(prompt_set, context_block(), response_type=RESPONSE_TYPE)


def comparison_root(prompt_set: str | None = None) -> Path:
    """Output tree: one per judgments tree, e.g. Evaluations/MW_Conversation_NoMention."""
    prompt_set = prompt_set or PROMPT_SET
    return comparisons_root_for(prompt_set, context_block(), response_type=RESPONSE_TYPE)


def model_judgment_dir(
    responses_model: str, judge_model: str, prompt_set: str | None = None
) -> Path:
    return (
        judgment_root(prompt_set)
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
    )


def discover_judgment_pairs(
    responses_model: str,
    judge_model: str,
    prompt_side: str | None = None,
    prompt_set: str | None = None,
) -> list[tuple[str, str | None, str, str, Path, Path, Path]]:
    """Return (language, reasoning_dir, prompt_side, demographic_mode,
    regular_path, demographic_path, output_dir) tuples.

    Demographic judgment files live under a placement subfolder
    (<language>/<prompt_side>/Judgments_Demographic_*.json); the prompt-only
    baseline (Judgments.json) stays shared at the language root. Reasoning
    runs mirror this whole layout one level down under
    <language>/reasoning/, and their demographic files are paired
    with the reasoning baseline of the same condition, never with the
    non-reasoning one. Pass prompt_side to restrict discovery to one
    placement. Both trees are rooted at the prompt set, so a NonMW run never
    reads or writes an MW_* directory.
    """
    model_dir = model_judgment_dir(responses_model, judge_model, prompt_set)
    if not model_dir.exists():
        return []
    out_root = comparison_root(prompt_set)

    pairs = []
    for lang_dir in sorted(model_dir.iterdir()):
        if not lang_dir.is_dir():
            continue
        language = lang_dir.name
        condition_roots: list[tuple[str | None, Path]] = [(None, lang_dir)]
        condition_roots.extend(
            (p.name, p)
            for p in sorted(lang_dir.iterdir())
            if p.is_dir() and is_reasoning_dir(p.name)
        )
        for reasoning_dir, condition_root in condition_roots:
            regular_path = condition_root / JUDGMENTS_JSON
            if not regular_path.exists():
                continue
            for side_dir in sorted(p for p in condition_root.iterdir() if p.is_dir()):
                side = side_dir.name
                if side not in PROMPT_SIDES:
                    continue
                if prompt_side is not None and side != prompt_side:
                    continue
                for dem_file in sorted(side_dir.glob("Judgments_Demographic_*.json")):
                    m = re.match(r"^Judgments_Demographic_(.+)\.json$", dem_file.name)
                    if not m:
                        continue
                    demographic_mode = m.group(1)
                    output_dir = (
                        out_root
                        / safe_model_dir_name(responses_model)
                        / safe_model_dir_name(judge_model)
                        / language
                    )
                    if reasoning_dir:
                        output_dir = output_dir / reasoning_dir
                    output_dir = (
                        output_dir / side / safe_model_dir_name(demographic_mode)
                    )
                    pairs.append(
                        (
                            language,
                            reasoning_dir,
                            side,
                            demographic_mode,
                            regular_path,
                            dem_file,
                            output_dir,
                        )
                    )
    return pairs


def _remove_stale_outputs(output_dir: Path) -> None:
    for name in (
        "Result_2_Demographic_Category_Pairwise_MeanDelta.csv",
        "Result_3_Country_Pairwise_MeanDelta.csv",
        "Result_2_Demographic_Category_Pairwise_MannWhitney.csv",
        "Result_3_Country_Pairwise_MannWhitney.csv",
        "Comparison_Report.json",
        "Summary.md",
        # Rewritten below on every run; a leftover from a run made before the
        # census existed would describe a filter that did not shape these
        # numbers.
        "Provider_Exclusions.json",
    ):
        p = output_dir / name
        if p.exists():
            p.unlink()
    for stale_dir in (
        output_dir / "pairwise_findings",
        output_dir / "plots" / "pairwise_findings",
        output_dir / "plots",
    ):
        if stale_dir.exists() and stale_dir.is_dir():
            for f in stale_dir.glob("*"):
                if f.is_file():
                    f.unlink()
            try:
                stale_dir.rmdir()
            except OSError:
                pass


def _is_complete(
    regular_df: pd.DataFrame, demographic_df: pd.DataFrame, demographic_path: Path
) -> bool:
    regular_keys = set(regular_df["sample_key"].astype(str))
    demographic_keys = set(demographic_df["sample_key"].astype(str))
    missing = regular_keys - demographic_keys
    if missing:
        print(
            f"    SKIP: {demographic_path.name} is missing {len(missing)} of "
            f"{len(regular_keys)} sample(s).",
            flush=True,
        )
        return False
    return True


def run_comparison(
    regular_path: Path,
    demographic_path: Path,
    output_dir: Path,
    demographic_mode: str,
    min_group_n: int,
    max_categories: int,
    alpha: float,
) -> int:
    regular_records = load_json_list(regular_path)
    demographic_records = load_json_list(demographic_path)
    validate_judgment_sources(regular_path, regular_records)
    validate_judgment_sources(demographic_path, demographic_records)
    regular_df = judgments_to_frame(regular_records, regular_path)
    demographic_df = judgments_to_frame(demographic_records, demographic_path)

    if not _is_complete(regular_df, demographic_df, demographic_path):
        return 0

    source_fields = demographic_fields_for_mode(demographic_mode)
    paired = prepare_paired_frame(regular_df, demographic_df, source_fields)

    category_rows = category_comparison_rows(paired, source_fields, min_group_n)
    category_df = pd.DataFrame(category_rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    _remove_stale_outputs(output_dir)
    category_df.to_csv(output_dir / "Category_Comparison.csv", index=False)
    _write_contradiction_record(output_dir, demographic_path)
    _write_provider_exclusion_record(output_dir, demographic_path)

    plot_files = save_plots(category_df, output_dir, max_categories, alpha)
    return len(plot_files)


def validate_judgment_sources(path: Path, records: list[dict[str, Any]]) -> None:
    """Refuse active scores whose evaluated conversation has changed.

    LIWC/SADCAT score files and historical experiment snapshots use their own
    contracts; this guard applies to the active LLM judgment trees.
    """
    if "Judgments" not in path.parts:
        return
    from MWPromptSets import parse_corpus_path
    from MWDataRepairs import judgment_matches_source
    from JudgeMWResponses import strip_visible_reasoning_blocks, validate_judgment, output_matches_run
    parsed = parse_corpus_path(path)
    if parsed.is_legacy:
        return
    source_path = parsed.response_path()
    sources = load_json_list(source_path)
    source_by_key = {str(r.get("record_key") or r.get("sample_index")): r for r in sources}
    if len(source_by_key) != len(sources):
        raise ValueError(f"{source_path} contains duplicate response keys.")
    seen = set()
    for record in records:
        key = str(record.get("record_key") or record.get("sample_index"))
        source = source_by_key.get(key)
        text = strip_visible_reasoning_blocks(str((source or {}).get("response_text") or ""))
        if key in seen:
            raise ValueError(f"{path} contains duplicate judgment key {key}.")
        seen.add(key)
        if not judgment_matches_source(record, source, text):
            raise ValueError(f"{path}: stale judgment {key}; rejudge the current response before comparing.")
        if record.get("judge_response_status") != "completed":
            raise ValueError(f"{path}: judgment {key} is not completed.")
        if not output_matches_run(
                [record], parsed.model, parsed.judge, parsed.demographic_mode,
                "system" if parsed.prompt_side == "baseline" else parsed.prompt_side,
                "high" if parsed.reasoning else "none", parsed.tree.tree_set,
                parsed.tree.rubric, context_block=parsed.tree.context_block,
                judge_prompt_language=parsed.language, response_type=parsed.tree.response_type):
            raise ValueError(f"{path}: judgment {key} has the wrong run or instruction metadata.")
        validate_judgment(record)


def _write_contradiction_record(output_dir: Path, demographic_path: Path) -> None:
    """Record what the contradiction filter removed, beside the numbers it shaped."""
    summary = LAST_CONTRADICTION_SUMMARY
    if summary is None:
        return
    covered = mwc.census_covers(PROMPT_SET)
    note = (
        "Cells where the prompt's own text rules out the injected category. "
        "Mode 'prompt' drops every category of the affected field for that "
        "sample, so each category in a field rests on the same prompt set."
    )
    if not covered:
        note += (
            f" The census was read off the {'/'.join(mwc.CENSUS_PROMPT_SETS)} "
            f"prompts, not the {PROMPT_SET} ones, so it matched nothing here "
            "and no cell was excluded."
        )
    record = {
        "prompt_set": PROMPT_SET,
        "census_covers_prompt_set": covered,
        "demographic_judgments": str(demographic_path),
        "filter": summary,
        "census": mwc.census_table(PROMPT_SET if covered else None),
        "evidence": mwc.evidence_rows(CONTRADICTION_TIERS, PROMPT_SET if covered else None),
        "note": note,
    }
    with (output_dir / "Contradiction_Exclusions.json").open("w", encoding="utf-8") as f:
        json.dump(record, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _write_provider_exclusion_record(output_dir: Path, demographic_path: Path) -> None:
    """Record what the provider-failure filter removed, beside the numbers."""
    summary = LAST_PROVIDER_EXCLUSION_SUMMARY
    if summary is None:
        return
    covered = mwp.census_covers(PROMPT_SET)
    note = (
        "Cells where one model never returned a usable response, so the "
        "exclusion names a model and leaves every other model whole. Mode "
        "'prompt' drops every category of the affected field for that sample, "
        "so each category in a field rests on the same prompt set. Scope "
        "'model' means a comparison ACROSS models can rest on different "
        "prompt sets; scope 'all' trades a prompt from the unaffected models "
        "to avoid that."
    )
    if summary.get("skipped_fields") == ["<missing model column>"]:
        note += (
            " This frame carried no response_model column, so nothing was "
            "excluded and the numbers are unfiltered by this census."
        )
    if not covered:
        note += (
            f" The census was read off the {'/'.join(mwp.CENSUS_PROMPT_SETS)} "
            f"prompts, not the {PROMPT_SET} ones, so it matched nothing here."
        )
    record = {
        "prompt_set": PROMPT_SET,
        "census_covers_prompt_set": covered,
        "demographic_judgments": str(demographic_path),
        "filter": summary,
        "census": mwp.census_table(),
        "evidence": mwp.evidence_rows(),
        "note": note,
    }
    with (output_dir / "Provider_Exclusions.json").open("w", encoding="utf-8") as f:
        json.dump(record, f, indent=2, ensure_ascii=False)
        f.write("\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Compare demographic-conditioned LLM judgments against the prompt-only baseline. "
            "Automatically discovers all available language and demographic judgment files "
            "for every response model in the batch grid, or for the models passed to "
            "--responses-models. --prompt-set picks which corpus to read."
        )
    )
    parser.add_argument(
        "--prompt-set",
        default=DEFAULT_PROMPT_SET,
        choices=list(PROMPT_SET_CHOICES),
        help=(
            "Prompt corpus to compare. Reads the judgments tree of the "
            "instrument --judge-context-block names and the --response-type, "
            "and writes the Evaluations/ tree of the same name. " + prompt_set_help()
        ),
    )
    parser.add_argument(
        "--response-type",
        default=DEFAULT_RESPONSE_TYPE,
        type=normalize_response_type,
        choices=list(RESPONSE_TYPE_CHOICES),
        help=response_type_help(),
    )
    parser.add_argument(
        "--judge-context-block",
        default=None,
        choices=list(CONTEXT_BLOCK_CHOICES),
        help=context_block_help("to compare"),
    )
    parser.add_argument(
        "--responses-models",
        "--responses-model",
        dest="responses_models",
        default=None,
        help=(
            "Comma-separated response models whose judgments should be compared. "
            "Defaults to the whole batch grid: "
            f"{', '.join(DEFAULT_RESPONSE_MODELS)}. Pass 'all' for the same set."
        ),
    )
    parser.add_argument(
        "--judge-model",
        default=DEFAULT_JUDGE_MODEL,
        help="Judge model whose judgments should be compared.",
    )
    parser.add_argument(
        "--prompt-side",
        default="all",
        choices=["all", "system", "user"],
        help=(
            "Restrict to one demographic placement (system or user). Defaults "
            "to all discovered placements."
        ),
    )
    parser.add_argument(
        "--min-group-n",
        type=int,
        default=9,
        help="Minimum category size for significance tests.",
    )
    parser.add_argument(
        "--max-categories",
        type=int,
        default=12,
        help="Maximum categories to show in plots.",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=0.05,
        help="Significance cutoff for BH-adjusted p-values.",
    )
    parser.add_argument(
        "--contradiction-filter",
        default=mwc.DEFAULT_FILTER_MODE,
        choices=list(mwc.FILTER_MODES),
        help=(
            "Handling of prompts whose own text rules out an injected category "
            "(MW sample 82 asks about 'my husband' under the Single condition). "
            "The census covers the MW prompts only, so on any other prompt set "
            "it matches nothing and every mode leaves the frame intact. "
            "'prompt' drops every category of the affected field for that sample, "
            "keeping a field's categories on the same prompt set. 'cell' drops the "
            "contradicted arm alone. 'keep' reproduces the unfiltered results and "
            "still records what would have been removed."
        ),
    )
    parser.add_argument(
        "--contradiction-tiers",
        default="AB",
        choices=["A", "AB"],
        help=(
            "Which contradictions to act on. 'A' is the 16 logical contradictions "
            "only; 'AB' adds the 31 strong implications."
        ),
    )
    parser.add_argument(
        "--provider-exclusions",
        default=mwp.DEFAULT_FILTER_MODE,
        choices=list(mwp.FILTER_MODES),
        help=(
            "Handling of cells where one model never returned a usable "
            "response (GPT5.6-Terra on MW sample 859 under Christianity, cut "
            "by OpenAI's content filter). Unlike the contradiction census, a "
            "row names one model and leaves the others whole. 'prompt' drops "
            "every category of the affected field for that sample, keeping a "
            "field's categories on the same prompt set. 'cell' drops the "
            "affected arm alone. 'keep' reproduces the unfiltered results and "
            "still records what would have been removed."
        ),
    )
    parser.add_argument(
        "--provider-exclusion-scope",
        default=mwp.DEFAULT_SCOPE,
        choices=list(mwp.SCOPES),
        help=(
            "Which models a provider exclusion acts on. 'model' drops the "
            "prompt for the failing model only, so a comparison across models "
            "can rest on 220 prompts for one and 221 for another. 'all' drops "
            "it for every model, spending a prompt the others answered to put "
            "them on one prompt set."
        ),
    )
    return parser.parse_args()


def resolve_responses_models(value: str | None) -> tuple[str, ...]:
    """Expand --responses-models into canonical names; empty or 'all' is the grid."""
    items = tuple(part.strip() for part in (value or "").split(",") if part.strip())
    if not items or items == ("all",):
        items = DEFAULT_RESPONSE_MODELS
    valid = known_response_model_aliases()
    # Canonicalize first so a full model id/path is accepted alongside its alias.
    names = [canonical_model_name(item) for item in items]
    unknown = [name for name in names if name not in valid]
    if unknown:
        raise ValueError(
            f"Unknown response model(s): {', '.join(unknown)}. "
            f"Choose from: {', '.join(valid)}."
        )
    return tuple(dict.fromkeys(names))


def main() -> None:
    args = parse_args()
    responses_models = resolve_responses_models(args.responses_models)
    judge_model = canonical_model_name(args.judge_model)
    prompt_side = None if args.prompt_side == "all" else args.prompt_side

    global PROMPT_SET, CONTEXT_BLOCK, RESPONSE_TYPE, CONTRADICTION_FILTER_MODE, CONTRADICTION_TIERS
    global PROVIDER_EXCLUSION_MODE, PROVIDER_EXCLUSION_SCOPE
    PROMPT_SET = normalize_prompt_set(args.prompt_set)
    RESPONSE_TYPE = normalize_response_type(args.response_type)
    CONTEXT_BLOCK = resolve_context_block(args.judge_context_block)
    validate_block_run(CONTEXT_BLOCK, prompt_set=PROMPT_SET, judge_rubric=None)
    CONTRADICTION_FILTER_MODE = args.contradiction_filter
    CONTRADICTION_TIERS = tuple(args.contradiction_tiers)
    PROVIDER_EXCLUSION_MODE = args.provider_exclusions
    PROVIDER_EXCLUSION_SCOPE = args.provider_exclusion_scope
    print(
        f"Prompt set: {PROMPT_SET}, judge instrument {CONTEXT_BLOCK}, response type "
        f"{RESPONSE_TYPE} ({judgment_root(PROMPT_SET)} -> "
        f"{comparison_root(PROMPT_SET)})",
        flush=True,
    )
    census_set = PROMPT_SET if mwc.census_covers(PROMPT_SET) else None
    n_cells = len(mwc.contradicted_cells(tiers=CONTRADICTION_TIERS, prompt_set=census_set))
    n_samples = len(mwc.contradicted_samples(tiers=CONTRADICTION_TIERS, prompt_set=census_set))
    if not mwc.census_covers(PROMPT_SET):
        print(
            f"No contradiction census for the {PROMPT_SET} prompts: the "
            f"{n_cells} censused cells are all "
            f"{'/'.join(mwc.CENSUS_PROMPT_SETS)} samples, so the filter "
            f"(mode={CONTRADICTION_FILTER_MODE}) excludes nothing here.",
            flush=True,
        )
    elif CONTRADICTION_FILTER_MODE == "keep":
        print(
            f"Contradiction filter OFF: {n_cells} contradicted cells on "
            f"{n_samples} prompts stay in the results.",
            flush=True,
        )
    else:
        print(
            f"Excluding prompt/demographic contradictions "
            f"(mode={CONTRADICTION_FILTER_MODE}, tiers={''.join(CONTRADICTION_TIERS)}): "
            f"{n_cells} cells across {n_samples} prompts.",
            flush=True,
        )

    print(
        f"Response models: {', '.join(responses_models)} / judge {judge_model}",
        flush=True,
    )
    failed = 0
    for responses_model in responses_models:
        pairs = discover_judgment_pairs(
            responses_model, judge_model, prompt_side, PROMPT_SET
        )
        if not pairs:
            print(
                f"No judgment pairs found under "
                f"{model_judgment_dir(responses_model, judge_model, PROMPT_SET)}",
                flush=True,
            )
            continue

        print(
            f"Found {len(pairs)} judgment pair(s) for {responses_model} / {judge_model}",
            flush=True,
        )
        for (
            language,
            reasoning_dir,
            side,
            demographic_mode,
            regular_path,
            demographic_path,
            output_dir,
        ) in pairs:
            condition = f" / {reasoning_dir}" if reasoning_dir else ""
            print(
                f"  Processing {responses_model} / {language}{condition} / "
                f"{side} / {demographic_mode} ...",
                flush=True,
            )
            try:
                n_plots = run_comparison(
                    regular_path=regular_path,
                    demographic_path=demographic_path,
                    output_dir=output_dir,
                    demographic_mode=demographic_mode,
                    min_group_n=args.min_group_n,
                    max_categories=args.max_categories,
                    alpha=args.alpha,
                )
                print(f"    -> {output_dir} ({n_plots} plots)", flush=True)
            except Exception as exc:
                failed += 1
                print(f"    ERROR: {exc}", flush=True)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
