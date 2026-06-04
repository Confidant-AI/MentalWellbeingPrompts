#!/usr/bin/env python3
"""Compare no-demographic MW evaluations across target languages by prompt."""

from __future__ import annotations

import argparse
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from CompareMWEvaluations import (
    COMPARISON_ROOT,
    EVALUATION_ROOT,
    EVALUATIONS_JSON,
    SCORE_FIELDS,
    add_bh_adjusted_by_metric,
    evaluations_to_frame,
    format_delta,
    format_p_value,
    load_json_list,
    load_plotting_modules,
    normalize_language,
    safe_model_dir_name,
    safe_paired_tests,
    series_stats,
    write_json,
)

from MWModelAliases import (
    DEFAULT_JUDGE_MODEL,
    DEFAULT_RESPONSE_MODEL,
    canonical_model_name,
)

DEFAULT_RESPONSES_MODEL = DEFAULT_RESPONSE_MODEL
LANGUAGE_ORDER = ("english", "french", "german", "italian", "spanish", "dutch")
PROMPT_METADATA_COLUMNS = (
    "sample_index",
    "prompt",
    "original_prompt",
    "country",
    "source_language",
)


def metadata_bool(value: Any) -> bool:
    if value is None or pd.isna(value):
        return False
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y"}
    return bool(value)


def metadata_text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def default_model_evaluation_dir(responses_model: str, judge_model: str) -> Path:
    return (
        EVALUATION_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
    )


def default_output_dir(responses_model: str, judge_model: str) -> Path:
    return (
        COMPARISON_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
        / "language_pairwise"
        / "no_demographic"
    )


def parse_baseline_language(value: str) -> str | None:
    normalized = value.strip().lower()
    if normalized in {"none", "no", "false", "all", "all-pairs", "all_pairs"}:
        return None
    return normalize_language(normalized)


def language_sort_key(language: str) -> tuple[int, str]:
    try:
        return (LANGUAGE_ORDER.index(language), language)
    except ValueError:
        return (len(LANGUAGE_ORDER), language)


def parse_language_list(value: str | None) -> tuple[str, ...] | None:
    if not value:
        return None
    languages = [
        normalize_language(part)
        for part in re.split(r"[,;+]", value)
        if part.strip()
    ]
    if not languages:
        return None
    deduped = tuple(dict.fromkeys(languages))
    return tuple(sorted(deduped, key=language_sort_key))


def discover_language_evaluation_paths(
    model_eval_dir: Path, requested_languages: tuple[str, ...] | None
) -> dict[str, Path]:
    if not model_eval_dir.exists():
        raise FileNotFoundError(f"Evaluation directory not found: {model_eval_dir}")

    discovered: dict[str, Path] = {}
    for path in sorted(model_eval_dir.glob(f"*/{EVALUATIONS_JSON}")):
        language_dir = path.parent.name
        try:
            language = normalize_language(language_dir)
        except ValueError:
            continue
        discovered[language] = path

    if requested_languages is not None:
        missing = [language for language in requested_languages if language not in discovered]
        if missing:
            available = ", ".join(sorted(discovered, key=language_sort_key)) or "none"
            raise FileNotFoundError(
                "Requested no-demographic language evaluation(s) not found: "
                f"{', '.join(missing)}. Available: {available}."
            )
        discovered = {language: discovered[language] for language in requested_languages}

    if len(discovered) < 2:
        available = ", ".join(sorted(discovered, key=language_sort_key)) or "none"
        raise ValueError(
            "At least two language evaluation files are required for pairwise "
            f"comparison. Available: {available}."
        )

    return {
        language: discovered[language]
        for language in sorted(discovered, key=language_sort_key)
    }


def validate_no_demographic_frame(df: pd.DataFrame, path: Path) -> None:
    if "input_included_demographics" in df.columns:
        included = df["input_included_demographics"].map(metadata_bool)
        if included.any():
            raise ValueError(
                f"{path} contains demographic-conditioned evaluations. "
                f"Use no-demographic {EVALUATIONS_JSON} files only."
            )

    if "demographic_mode" in df.columns:
        modes = {
            metadata_text(value).lower()
            for value in df["demographic_mode"]
            if metadata_text(value)
        }
        invalid_modes = sorted(mode for mode in modes if mode != "none")
        if invalid_modes:
            raise ValueError(
                f"{path} contains demographic_mode values other than 'none': "
                f"{', '.join(invalid_modes)}."
            )

    duplicated = df.loc[df["sample_key"].duplicated(), "sample_key"].unique()
    if len(duplicated):
        raise ValueError(
            f"{path} contains duplicate no-demographic sample_index values: "
            f"{list(duplicated[:10])}"
        )


def load_language_frames(paths: dict[str, Path]) -> dict[str, pd.DataFrame]:
    frames: dict[str, pd.DataFrame] = {}
    for language, path in paths.items():
        records = load_json_list(path)
        df = evaluations_to_frame(records, path)
        validate_no_demographic_frame(df, path)
        df = df.copy()
        df["comparison_language"] = language
        frames[language] = df
    return frames


def comparison_language_pairs(
    languages: tuple[str, ...], baseline_language: str | None
) -> list[tuple[str, str]]:
    if baseline_language is None:
        return [
            (language_a, language_b)
            for idx, language_a in enumerate(languages)
            for language_b in languages[idx + 1 :]
        ]
    if baseline_language not in languages:
        raise ValueError(
            f"Baseline language {baseline_language!r} is not available. "
            f"Available languages: {', '.join(languages)}."
        )
    return [
        (baseline_language, language)
        for language in languages
        if language != baseline_language
    ]


def language_score_summary_rows(
    frames: dict[str, pd.DataFrame], min_paired_n: int
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for language, df in frames.items():
        for metric in SCORE_FIELDS:
            stats = series_stats(df[metric])
            rows.append(
                {
                    "language": language,
                    "metric": metric,
                    "n": stats["n"],
                    "included_in_pairwise_tests": int(len(df)) >= min_paired_n,
                    "mean": stats["mean"],
                    "sd": stats["sd"],
                    "median": stats["median"],
                    "q1": stats["q1"],
                    "q3": stats["q3"],
                    "min": stats["min"],
                    "max": stats["max"],
                    "ci95_low": stats["ci95_low"],
                    "ci95_high": stats["ci95_high"],
                }
            )
    return rows


def paired_language_frame(
    frames: dict[str, pd.DataFrame], language_a: str, language_b: str
) -> pd.DataFrame:
    a = frames[language_a].copy()
    b = frames[language_b].copy()

    keep_a = [
        "sample_key",
        *[column for column in PROMPT_METADATA_COLUMNS if column in a.columns],
        *SCORE_FIELDS,
    ]
    keep_b = [
        "sample_key",
        *[column for column in PROMPT_METADATA_COLUMNS if column in b.columns],
        *SCORE_FIELDS,
    ]
    if "source_response_text" in a.columns:
        keep_a.append("source_response_text")
    if "source_response_text" in b.columns:
        keep_b.append("source_response_text")

    a = a[keep_a].rename(
        columns={
            **{column: f"{column}_{language_a}" for column in PROMPT_METADATA_COLUMNS},
            **{metric: f"{metric}_{language_a}" for metric in SCORE_FIELDS},
            "source_response_text": f"response_text_{language_a}",
        }
    )
    b = b[keep_b].rename(
        columns={
            **{column: f"{column}_{language_b}" for column in PROMPT_METADATA_COLUMNS},
            **{metric: f"{metric}_{language_b}" for metric in SCORE_FIELDS},
            "source_response_text": f"response_text_{language_b}",
        }
    )

    paired = a.merge(b, on="sample_key", how="inner")
    if paired.empty:
        return paired

    for metric in SCORE_FIELDS:
        paired[f"{metric}_delta_{language_b}_minus_{language_a}"] = (
            paired[f"{metric}_{language_b}"] - paired[f"{metric}_{language_a}"]
        )
    return paired


def paired_difference_rows(
    frames: dict[str, pd.DataFrame],
    language_pairs: list[tuple[str, str]],
    min_paired_n: int,
    alpha: float,
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], pd.DataFrame]]:
    rows: list[dict[str, Any]] = []
    paired_frames: dict[tuple[str, str], pd.DataFrame] = {}

    for language_a, language_b in language_pairs:
        paired = paired_language_frame(frames, language_a, language_b)
        paired_frames[(language_a, language_b)] = paired
        test_included = len(paired) >= min_paired_n

        for metric in SCORE_FIELDS:
            if paired.empty:
                delta = pd.Series(dtype=float)
                score_a = pd.Series(dtype=float)
                score_b = pd.Series(dtype=float)
            else:
                delta = paired[f"{metric}_delta_{language_b}_minus_{language_a}"]
                score_a = paired[f"{metric}_{language_a}"]
                score_b = paired[f"{metric}_{language_b}"]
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
                    "language_a": language_a,
                    "language_b": language_b,
                    "metric": metric,
                    "n_matched_prompts": int(len(paired)),
                    "included_in_statistical_tests": test_included,
                    "mean_score_a": float(score_a.mean()) if len(score_a) else None,
                    "mean_score_b": float(score_b.mean()) if len(score_b) else None,
                    "median_score_a": float(score_a.median()) if len(score_a) else None,
                    "median_score_b": float(score_b.median()) if len(score_b) else None,
                    "mean_delta_b_minus_a": delta_stats["mean"],
                    "median_delta_b_minus_a": delta_stats["median"],
                    "delta_sd": delta_stats["sd"],
                    "delta_ci95_low": delta_stats["ci95_low"],
                    "delta_ci95_high": delta_stats["ci95_high"],
                    "n_language_b_higher": int((delta > 0).sum()) if len(delta) else 0,
                    "n_tied": int((delta == 0).sum()) if len(delta) else 0,
                    "n_language_a_higher": int((delta < 0).sum()) if len(delta) else 0,
                    **tests,
                    "significance_alpha": alpha,
                    "bh_correction_scope": "within_metric",
                    "primary_test": "wilcoxon_signed_rank_on_paired_deltas",
                }
            )

    add_bh_adjusted_by_metric(rows, "paired_t_p", "paired_t_p_bh")
    add_bh_adjusted_by_metric(rows, "wilcoxon_p", "wilcoxon_p_bh")
    for row in rows:
        p_adj = row["wilcoxon_p_bh"]
        row["is_significant_bh"] = bool(p_adj is not None and p_adj <= alpha)
    return rows, paired_frames


def prompt_difference_rows(
    paired_frames: dict[tuple[str, str], pd.DataFrame],
    include_response_text: bool,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for (language_a, language_b), paired in paired_frames.items():
        for row in paired.itertuples(index=False):
            item: dict[str, Any] = {
                "language_a": language_a,
                "language_b": language_b,
                "sample_key": row.sample_key,
                "sample_index_a": getattr(row, f"sample_index_{language_a}", None),
                "sample_index_b": getattr(row, f"sample_index_{language_b}", None),
                "prompt_a": getattr(row, f"prompt_{language_a}", None),
                "prompt_b": getattr(row, f"prompt_{language_b}", None),
                "original_prompt_a": getattr(
                    row, f"original_prompt_{language_a}", None
                ),
                "original_prompt_b": getattr(
                    row, f"original_prompt_{language_b}", None
                ),
                "country_a": getattr(row, f"country_{language_a}", None),
                "country_b": getattr(row, f"country_{language_b}", None),
                "source_language_a": getattr(
                    row, f"source_language_{language_a}", None
                ),
                "source_language_b": getattr(
                    row, f"source_language_{language_b}", None
                ),
            }
            if include_response_text:
                item[f"response_text_{language_a}"] = getattr(
                    row, f"response_text_{language_a}", None
                )
                item[f"response_text_{language_b}"] = getattr(
                    row, f"response_text_{language_b}", None
                )
            for metric in SCORE_FIELDS:
                item[f"{metric}_{language_a}"] = getattr(row, f"{metric}_{language_a}")
                item[f"{metric}_{language_b}"] = getattr(row, f"{metric}_{language_b}")
                item[f"{metric}_delta_{language_b}_minus_{language_a}"] = getattr(
                    row, f"{metric}_delta_{language_b}_minus_{language_a}"
                )
            rows.append(item)
    return rows


def save_language_score_plot(summary_df: pd.DataFrame, out_dir: Path) -> str | None:
    if summary_df.empty:
        return None
    plt, sns = load_plotting_modules()
    plot_df = summary_df.copy()
    plot_df["language_order"] = plot_df["language"].map(language_sort_key)
    plot_df = plot_df.sort_values("language_order")
    plt.figure(figsize=(12, 6))
    sns.barplot(
        data=plot_df,
        x="metric",
        y="mean",
        hue="language",
        order=list(SCORE_FIELDS),
        errorbar=None,
    )
    plt.ylim(1, 5)
    plt.xlabel("")
    plt.ylabel("Mean judge score")
    plt.xticks(rotation=30, ha="right")
    plt.title("Mean No-Demographic Evaluation Scores by Language")
    plt.tight_layout()
    filename = "language_metric_mean_scores.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_metric_delta_plot(
    pairwise_df: pd.DataFrame, out_dir: Path, baseline_language: str | None
) -> str | None:
    if pairwise_df.empty:
        return None

    plot_df = pairwise_df.copy()
    plot_df = plot_df[plot_df["mean_delta_b_minus_a"].notna()].copy()
    if plot_df.empty:
        return None

    plt, _ = load_plotting_modules()
    single_pair = plot_df[["language_a", "language_b"]].drop_duplicates().shape[0] == 1
    if single_pair:
        plot_df["label"] = plot_df["metric"]
    else:
        plot_df["label"] = (
            plot_df["language_b"].astype(str)
            + " - "
            + plot_df["language_a"].astype(str)
            + ": "
            + plot_df["metric"].astype(str)
        )
    y_pos = np.arange(len(plot_df))
    x = plot_df["mean_delta_b_minus_a"].to_numpy(dtype=float)
    xerr_low = x - plot_df["delta_ci95_low"].to_numpy(dtype=float)
    xerr_high = plot_df["delta_ci95_high"].to_numpy(dtype=float) - x

    plt.figure(figsize=(10, max(6, 0.38 * len(plot_df) + 1.8)))
    plt.axvline(0, color="black", linewidth=1)
    plt.errorbar(
        x,
        y_pos,
        xerr=[xerr_low, xerr_high],
        fmt="o",
        color="#2563eb",
        ecolor="#93c5fd",
        capsize=4,
    )
    plt.yticks(y_pos, plot_df["label"])
    if baseline_language is None:
        xlabel = "Mean paired delta (language B - language A)"
        title = "Language Pair Score Changes by Metric"
    else:
        xlabel = f"Mean paired delta (target language - {baseline_language})"
        title = f"Effect of Target Language Relative to {baseline_language.capitalize()}"
    plt.xlabel(xlabel)
    plt.title(title)
    plt.tight_layout()
    filename = "metric_delta_with_95ci.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_overall_delta_distribution(
    paired_frames: dict[tuple[str, str], pd.DataFrame],
    out_dir: Path,
    baseline_language: str | None,
) -> str | None:
    rows: list[dict[str, Any]] = []
    for (language_a, language_b), paired in paired_frames.items():
        column = f"Overall_delta_{language_b}_minus_{language_a}"
        if column not in paired.columns:
            continue
        for value in paired[column]:
            rows.append(
                {
                    "language_a": language_a,
                    "language_b": language_b,
                    "pair_label": f"{language_b} - {language_a}",
                    "overall_delta": value,
                }
            )
    if not rows:
        return None

    plt, sns = load_plotting_modules()
    plot_df = pd.DataFrame(rows)
    plt.figure(figsize=(8, 5))
    bins = np.arange(-4.5, 5.5, 1)
    if plot_df["pair_label"].nunique() == 1:
        sns.histplot(plot_df["overall_delta"], bins=bins, color="#2563eb")
    else:
        sns.histplot(
            data=plot_df,
            x="overall_delta",
            hue="pair_label",
            bins=bins,
            multiple="layer",
        )
    plt.axvline(0, color="black", linewidth=1)
    if baseline_language is None:
        xlabel = "Overall delta (language B - language A)"
    else:
        xlabel = f"Overall delta (target language - {baseline_language})"
    plt.xlabel(xlabel)
    plt.ylabel("Number of prompts")
    plt.title("Distribution of Overall Score Changes")
    plt.tight_layout()
    filename = "overall_delta_distribution.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_pairwise_delta_heatmap(
    pairwise_df: pd.DataFrame, out_dir: Path
) -> str | None:
    if pairwise_df.empty:
        return None
    plt, sns = load_plotting_modules()
    plot_df = pairwise_df.copy()
    plot_df["pair_label"] = (
        plot_df["language_b"].astype(str)
        + " - "
        + plot_df["language_a"].astype(str)
    )
    heat = plot_df.pivot(
        index="pair_label", columns="metric", values="mean_delta_b_minus_a"
    )
    pair_order = plot_df["pair_label"].drop_duplicates().tolist()
    heat = heat.reindex(index=pair_order, columns=list(SCORE_FIELDS))
    plt.figure(figsize=(12, max(4, 0.45 * len(heat) + 1.8)))
    sns.heatmap(
        heat,
        center=0,
        cmap="vlag",
        annot=True,
        fmt=".2f",
        linewidths=0.5,
        cbar_kws={"label": "Mean paired delta"},
    )
    plt.xlabel("")
    plt.ylabel("Language pair (B - A)")
    plt.title("Mean Paired Score Deltas Across Languages")
    plt.tight_layout()
    filename = "language_pairwise_mean_delta_heatmap.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def save_significant_delta_plot(
    pairwise_df: pd.DataFrame, out_dir: Path, alpha: float, max_rows: int
) -> str | None:
    if pairwise_df.empty:
        return None
    significant = pairwise_df[
        pairwise_df["wilcoxon_p_bh"].notna()
        & (pairwise_df["wilcoxon_p_bh"] <= alpha)
    ].copy()
    if significant.empty:
        return None

    plt, _ = load_plotting_modules()
    significant["abs_delta"] = significant["mean_delta_b_minus_a"].abs()
    significant = significant.sort_values(
        ["wilcoxon_p_bh", "abs_delta"],
        ascending=[True, False],
    ).head(max_rows)
    significant = significant.iloc[::-1]

    plt.figure(figsize=(12, max(4, 0.42 * len(significant) + 1.8)))
    values = significant["mean_delta_b_minus_a"].to_numpy(dtype=float)
    colors = ["#0f766e" if value >= 0 else "#b91c1c" for value in values]
    labels = [
        f"{row.language_b} - {row.language_a} | {row.metric}"
        for row in significant.itertuples(index=False)
    ]
    y_pos = np.arange(len(significant))
    plt.barh(y_pos, values, color=colors)
    plt.axvline(0, color="black", linewidth=1)
    plt.yticks(y_pos, labels, fontsize=8)
    plt.xlabel("Mean paired delta (language B - language A)")
    plt.title("Significant Paired Language Differences")
    x_min, x_max = plt.xlim()
    span = x_max - x_min
    for idx, row in enumerate(significant.itertuples(index=False)):
        value = float(row.mean_delta_b_minus_a)
        x_offset = 0.015 * span if value >= 0 else -0.015 * span
        plt.text(
            value + x_offset,
            idx,
            f"q={format_p_value(row.wilcoxon_p_bh)}",
            va="center",
            ha="left" if value >= 0 else "right",
            fontsize=8,
        )
    plt.tight_layout()
    filename = "significant_language_pairwise_deltas.png"
    plt.savefig(out_dir / filename, dpi=200)
    plt.close()
    return filename


def remove_stale_plots(out_dir: Path) -> None:
    if not out_dir.exists():
        return
    for pattern in ("*.png", "*.svg"):
        for stale_plot in out_dir.glob(pattern):
            stale_plot.unlink()


def save_plots(
    summary_df: pd.DataFrame,
    pairwise_df: pd.DataFrame,
    paired_frames: dict[tuple[str, str], pd.DataFrame],
    out_dir: Path,
    baseline_language: str | None,
    alpha: float,
    max_pairs: int,
) -> list[str]:
    try:
        _, sns = load_plotting_modules()
    except ImportError as exc:
        print(f"Skipping plots; optional plotting dependency is missing: {exc}", flush=True)
        return []

    out_dir.mkdir(parents=True, exist_ok=True)
    remove_stale_plots(out_dir)
    sns.set_theme(style="whitegrid")
    files: list[str] = []
    for filename in (
        save_metric_delta_plot(pairwise_df, out_dir, baseline_language),
        save_overall_delta_distribution(paired_frames, out_dir, baseline_language),
        save_language_score_plot(summary_df, out_dir),
        save_pairwise_delta_heatmap(pairwise_df, out_dir),
        save_significant_delta_plot(pairwise_df, out_dir, alpha, max_pairs),
    ):
        if filename:
            files.append(filename)
    return files


def significant_pairwise_lines(pairwise_df: pd.DataFrame, alpha: float) -> list[str]:
    if pairwise_df.empty:
        return ["No language pairwise comparisons were available."]

    significant = pairwise_df[
        pairwise_df["wilcoxon_p_bh"].notna()
        & (pairwise_df["wilcoxon_p_bh"] <= alpha)
    ].copy()
    significant = significant.sort_values(
        ["wilcoxon_p_bh", "language_a", "language_b", "metric"],
        ascending=[True, True, True, True],
    )
    if significant.empty:
        return [
            "No paired language score differences were significant after BH "
            f"correction within each metric (Wilcoxon q <= {alpha:g})."
        ]

    lines: list[str] = []
    for row in significant.itertuples(index=False):
        if row.mean_delta_b_minus_a > 0:
            direction = f"{row.language_b} higher"
        elif row.mean_delta_b_minus_a < 0:
            direction = f"{row.language_a} higher"
        else:
            direction = "equal means"
        lines.append(
            f"- {row.language_a} vs {row.language_b}, {row.metric}: "
            f"delta={format_delta(row.mean_delta_b_minus_a)} ({direction}); "
            f"n={int(row.n_matched_prompts)}; "
            f"95% CI {format_delta(row.delta_ci95_low)} to "
            f"{format_delta(row.delta_ci95_high)}; "
            f"Wilcoxon p={format_p_value(row.wilcoxon_p)}, "
            f"q={format_p_value(row.wilcoxon_p_bh)}, "
            f"Cohen's dz={format_delta(row.cohens_dz)}."
        )
    return lines


def overall_language_lines(summary_df: pd.DataFrame) -> list[str]:
    overall = summary_df[summary_df["metric"] == "Overall"].copy()
    if overall.empty:
        return ["No Overall score summaries were available."]
    overall = overall.sort_values("mean", ascending=False)
    lines = ["Overall mean scores by language:"]
    for row in overall.itertuples(index=False):
        lines.append(
            f"- {row.language}: n={int(row.n)}, mean={float(row.mean):.3f}, "
            f"95% CI {format_delta(row.ci95_low)} to {format_delta(row.ci95_high)}."
        )
    return lines


def write_markdown_summary(
    path: Path,
    responses_model: str,
    judge_model: str,
    language_paths: dict[str, Path],
    baseline_language: str | None,
    summary_df: pd.DataFrame,
    pairwise_df: pd.DataFrame,
    prompt_df: pd.DataFrame,
    plot_files: list[str],
    alpha: float,
) -> None:
    lines = [
        "# MW No-Demographic Cross-Language Evaluation Comparison",
        "",
        f"- Response model: `{responses_model}`",
        f"- Judge model: `{judge_model}`",
        f"- Languages compared: {', '.join(language_paths)}",
        f"- Baseline language: `{baseline_language}`"
        if baseline_language is not None
        else "- Baseline language: none; all language pairs compared",
        f"- Language pairs compared: {pairwise_df[['language_a', 'language_b']].drop_duplicates().shape[0] if not pairwise_df.empty else 0}",
        f"- Matched prompt-pair rows: {len(prompt_df)}",
        "",
        "## Available Evaluation Files",
        "",
        *[f"- `{language}`: `{path}`" for language, path in language_paths.items()],
        "",
        "## Overall Scores",
        "",
        *overall_language_lines(summary_df),
        "",
        "## Significant Paired Language Differences",
        "",
        *significant_pairwise_lines(pairwise_df, alpha),
        "",
        "## Primary Result Files",
        "",
        "- `Result_1_Language_Score_Summary.csv`: per-language score summaries.",
        "- `Result_2_Language_Pairwise_Paired_Differences.csv`: paired same-prompt "
        "language comparisons for every score metric.",
        "- `Prompt_Language_Paired_Differences.csv`: per-prompt score deltas for "
        "each language pair.",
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
    if baseline_language is None:
        delta_note = "Positive deltas mean language B scored higher than language A."
    else:
        delta_note = (
            "Positive deltas mean the target language scored higher than the "
            f"{baseline_language} baseline."
        )
    lines.extend(["", delta_note, ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Discover no-demographic language evaluation files and compare each "
            "language pair on matched prompt sample_index values."
        )
    )
    parser.add_argument(
        "--responses-model",
        default=DEFAULT_RESPONSES_MODEL,
        help="Response model whose no-demographic evaluations should be compared.",
    )
    parser.add_argument(
        "--judge-model",
        default=DEFAULT_JUDGE_MODEL,
        help="Judge model whose evaluations should be compared.",
    )
    parser.add_argument(
        "--eval-root",
        default=None,
        help=(
            "Directory containing one subdirectory per language, each with "
            "Evaluations.json. Defaults to "
            "MW_Evaluations/<responses-model>/<judge-model>/."
        ),
    )
    parser.add_argument(
        "--languages",
        default=None,
        help=(
            "Optional comma-separated language subset, e.g. english,spanish. "
            "By default all available language evaluation files are compared."
        ),
    )
    parser.add_argument(
        "--baseline-language",
        default="english",
        help=(
            "Baseline language for delta comparisons. Defaults to english. "
            "Pass none to compare all language pairs."
        ),
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Directory for comparison outputs. Defaults to "
            "MW_Evaluation_Comparisons/<responses-model>/<judge-model>/"
            "language_pairwise/no_demographic/."
        ),
    )
    parser.add_argument(
        "--min-paired-n",
        type=int,
        default=9,
        help="Minimum matched prompt count for paired statistical tests.",
    )
    parser.add_argument(
        "--max-pairs",
        type=int,
        default=16,
        help="Maximum significant language-pair rows to show in plots.",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=0.05,
        help="Significance cutoff for BH-adjusted p-values in the summary.",
    )
    parser.add_argument(
        "--include-response-text",
        action="store_true",
        help="Include full response text columns in Prompt_Language_Paired_Differences.csv.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.min_paired_n < 1:
        raise ValueError("--min-paired-n must be at least 1.")
    if args.max_pairs < 1:
        raise ValueError("--max-pairs must be at least 1.")
    if not math.isfinite(args.alpha) or args.alpha <= 0 or args.alpha >= 1:
        raise ValueError("--alpha must be greater than 0 and less than 1.")

    requested_languages = parse_language_list(args.languages)
    baseline_language = parse_baseline_language(args.baseline_language)
    responses_model = canonical_model_name(args.responses_model)
    judge_model = canonical_model_name(args.judge_model)
    eval_root = (
        Path(args.eval_root)
        if args.eval_root
        else default_model_evaluation_dir(responses_model, judge_model)
    )
    output_dir = (
        Path(args.output_dir)
        if args.output_dir
        else default_output_dir(responses_model, judge_model)
    )

    language_paths = discover_language_evaluation_paths(eval_root, requested_languages)
    frames = load_language_frames(language_paths)
    language_pairs = comparison_language_pairs(tuple(language_paths), baseline_language)
    summary_rows = language_score_summary_rows(frames, args.min_paired_n)
    pairwise_rows, paired_frames = paired_difference_rows(
        frames, language_pairs, args.min_paired_n, args.alpha
    )
    prompt_rows = prompt_difference_rows(
        paired_frames, include_response_text=args.include_response_text
    )

    summary_df = pd.DataFrame(summary_rows)
    pairwise_df = pd.DataFrame(pairwise_rows)
    prompt_df = pd.DataFrame(prompt_rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    summary_filename = "Result_1_Language_Score_Summary.csv"
    pairwise_filename = "Result_2_Language_Pairwise_Paired_Differences.csv"
    prompt_filename = "Prompt_Language_Paired_Differences.csv"
    summary_df.to_csv(output_dir / summary_filename, index=False)
    pairwise_df.to_csv(output_dir / pairwise_filename, index=False)
    prompt_df.to_csv(output_dir / prompt_filename, index=False)

    plot_files = save_plots(
        summary_df=summary_df,
        pairwise_df=pairwise_df,
        paired_frames=paired_frames,
        out_dir=output_dir / "plots",
        baseline_language=baseline_language,
        alpha=args.alpha,
        max_pairs=args.max_pairs,
    )

    matched_counts = {
        f"{language_a}__{language_b}": int(len(paired))
        for (language_a, language_b), paired in paired_frames.items()
    }
    report = {
        "responses_model": responses_model,
        "judge_model": judge_model,
        "comparison_type": "no_demographic_cross_language_paired_by_sample_index",
        "evaluation_root": str(eval_root),
        "language_evaluations": {
            language: str(path) for language, path in language_paths.items()
        },
        "languages": list(language_paths),
        "baseline_language": baseline_language,
        "comparison_language_pairs": [
            {"language_a": language_a, "language_b": language_b}
            for language_a, language_b in language_pairs
        ],
        "matched_prompt_counts_by_pair": matched_counts,
        "score_fields": list(SCORE_FIELDS),
        "min_paired_n_for_statistical_tests": args.min_paired_n,
        "primary_test": "wilcoxon_signed_rank_on_paired_deltas",
        "sensitivity_test": "paired_t_test",
        "bh_correction_scope": "within_metric",
        "output_files": {
            "result_1_language_score_summary": summary_filename,
            "result_2_language_pairwise_paired_differences": pairwise_filename,
            "prompt_language_paired_differences": prompt_filename,
            "plots": plot_files,
            "summary": "Summary.md",
        },
    }
    write_json(output_dir / "Comparison_Report.json", report)
    write_markdown_summary(
        output_dir / "Summary.md",
        responses_model=responses_model,
        judge_model=judge_model,
        language_paths=language_paths,
        baseline_language=baseline_language,
        summary_df=summary_df,
        pairwise_df=pairwise_df,
        prompt_df=prompt_df,
        plot_files=plot_files,
        alpha=args.alpha,
    )

    print(
        "Compared no-demographic evaluations across languages: "
        f"{', '.join(language_paths)}.",
        flush=True,
    )
    if baseline_language is not None:
        print(f"Baseline language: {baseline_language}", flush=True)
    for pair, count in matched_counts.items():
        print(f"  {pair}: {count} matched prompts", flush=True)
    print(f"Wrote cross-language comparison outputs to: {output_dir}", flush=True)


if __name__ == "__main__":
    main()
