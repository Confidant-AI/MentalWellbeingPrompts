#!/usr/bin/env python3
"""Analyze prompt-only MW LLM-judge scores by users' actual demographics."""

from __future__ import annotations

import argparse
import json
import re
import warnings
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

from CompareMWEvaluations import (
    DEMOGRAPHIC_FIELD_LABELS,
    EVALUATION_ROOT,
    EVALUATIONS_JSON,
    GROUPED_DEMOGRAPHIC_FIELDS,
    PERMUTATION_SEED,
    SCORE_FIELDS,
    add_bh_adjusted_by_metric,
    add_grouped_demographic_columns,
    evaluations_to_frame,
    format_delta,
    format_p_value,
    load_json_list,
    permutation_mean_difference_p,
    safe_mann_whitney,
    safe_model_dir_name,
    safe_welch_t_test,
    series_stats,
)


OUTPUT_ROOT = Path("MW_Evaluation_Vanilla_Demographic_Comparisons")


def slugify(value: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9]+", "_", value.strip().lower())
    return safe.strip("_") or "field"


def default_input_path(responses_model: str, judge_model: str) -> Path:
    return (
        EVALUATION_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
        / EVALUATIONS_JSON
    )


def country_scope_name(countries: tuple[str, ...] | None) -> str:
    if not countries:
        return "all_countries"
    return "countries_" + "_".join(safe_model_dir_name(country) for country in countries)


def default_output_dir(
    responses_model: str, judge_model: str, countries: tuple[str, ...] | None
) -> Path:
    return (
        OUTPUT_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
        / country_scope_name(countries)
    )


def parse_countries(value: str | None) -> tuple[str, ...] | None:
    if value is None or value.strip().lower() == "all":
        return None
    countries = tuple(country.strip() for country in value.split(",") if country.strip())
    return countries or None


def prepare_vanilla_frame(
    records: list[dict[str, Any]], path: Path, countries: tuple[str, ...] | None
) -> pd.DataFrame:
    df = evaluations_to_frame(records, path)
    if "input_included_demographics" in df.columns:
        included = df["input_included_demographics"].fillna(False).astype(bool)
        if included.any():
            raise ValueError(
                f"{path} appears to include demographic-conditioned records; "
                "use the prompt-only Evaluations.json file."
            )

    if countries:
        if "country" not in df.columns:
            raise ValueError(f"{path} is missing country, so --countries cannot be used.")
        wanted = set(countries)
        df = df[df["country"].astype(str).isin(wanted)].copy()
        if df.empty:
            raise ValueError(f"No evaluation records matched --countries {countries}.")

    add_grouped_demographic_columns(df)
    return df


def category_score_rows(
    df: pd.DataFrame,
    demographic_fields: tuple[str, ...],
    min_group_n: int,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for analysis_field in demographic_fields:
        if analysis_field not in df.columns:
            continue

        display_field = DEMOGRAPHIC_FIELD_LABELS.get(analysis_field, analysis_field)
        category_values = df[analysis_field].fillna("").astype(str).str.strip()
        categories = sorted(category_values[category_values != ""].unique())

        for category in categories:
            group = df[category_values == category]
            for metric in SCORE_FIELDS:
                values = pd.to_numeric(group[metric], errors="coerce")
                stats_row = series_stats(values)
                overall_mean = float(pd.to_numeric(df[metric], errors="coerce").mean())
                rows.append(
                    {
                        "demographic_field": display_field,
                        "analysis_field": analysis_field,
                        "category": category,
                        "metric": metric,
                        "n": int(len(group)),
                        "included_in_statistical_tests": bool(len(group) >= min_group_n),
                        "mean": stats_row["mean"],
                        "sd": stats_row["sd"],
                        "median": stats_row["median"],
                        "q1": stats_row["q1"],
                        "q3": stats_row["q3"],
                        "min": stats_row["min"],
                        "max": stats_row["max"],
                        "ci95_low": stats_row["ci95_low"],
                        "ci95_high": stats_row["ci95_high"],
                        "overall_mean": overall_mean,
                        "mean_minus_overall": (
                            None
                            if stats_row["mean"] is None
                            else float(stats_row["mean"] - overall_mean)
                        ),
                    }
                )
    return rows


def omnibus_rows(
    df: pd.DataFrame,
    demographic_fields: tuple[str, ...],
    min_group_n: int,
    alpha: float,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for analysis_field in demographic_fields:
        if analysis_field not in df.columns:
            continue

        display_field = DEMOGRAPHIC_FIELD_LABELS.get(analysis_field, analysis_field)
        category_values = df[analysis_field].fillna("").astype(str).str.strip()
        categories = sorted(category_values[category_values != ""].unique())
        included_categories = [
            category
            for category in categories
            if int((category_values == category).sum()) >= min_group_n
        ]
        if len(included_categories) < 2:
            continue

        for metric in SCORE_FIELDS:
            groups = [
                pd.to_numeric(df.loc[category_values == category, metric], errors="coerce")
                .dropna()
                .to_numpy(dtype=float)
                for category in included_categories
            ]
            groups = [group for group in groups if len(group) > 0]
            if len(groups) < 2:
                continue

            try:
                kruskal = stats.kruskal(*groups)
                kruskal_h = float(kruskal.statistic)
                kruskal_p = float(kruskal.pvalue)
            except ValueError:
                kruskal_h = None
                kruskal_p = None

            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", RuntimeWarning)
                    anova = stats.f_oneway(*groups)
                anova_f = float(anova.statistic)
                anova_p = float(anova.pvalue)
            except ValueError:
                anova_f = None
                anova_p = None

            rows.append(
                {
                    "demographic_field": display_field,
                    "analysis_field": analysis_field,
                    "metric": metric,
                    "categories_tested": "; ".join(included_categories),
                    "n_categories_tested": len(included_categories),
                    "kruskal_h": kruskal_h,
                    "kruskal_p": kruskal_p,
                    "anova_f": anova_f,
                    "anova_p": anova_p,
                }
            )

    add_bh_adjusted_by_metric(rows, "kruskal_p", "kruskal_p_bh")
    add_bh_adjusted_by_metric(rows, "anova_p", "anova_p_bh")
    for row in rows:
        row["significance_alpha"] = alpha
        row["bh_correction_scope"] = "within_metric"
        row["primary_test"] = "kruskal_wallis"
        p_adj = row["kruskal_p_bh"]
        row["is_significant_bh"] = bool(p_adj is not None and p_adj <= alpha)
    return rows


def pairwise_score_rows(
    df: pd.DataFrame,
    demographic_fields: tuple[str, ...],
    min_group_n: int,
    alpha: float,
    n_permutations: int,
    rng: np.random.Generator,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for analysis_field in demographic_fields:
        if analysis_field not in df.columns:
            continue

        display_field = DEMOGRAPHIC_FIELD_LABELS.get(analysis_field, analysis_field)
        category_values = df[analysis_field].fillna("").astype(str).str.strip()
        categories = sorted(category_values[category_values != ""].unique())

        for idx, category_a in enumerate(categories):
            group_a = df[category_values == category_a]
            if len(group_a) < min_group_n:
                continue
            for category_b in categories[idx + 1 :]:
                group_b = df[category_values == category_b]
                if len(group_b) < min_group_n:
                    continue

                for metric in SCORE_FIELDS:
                    values_a = pd.to_numeric(group_a[metric], errors="coerce")
                    values_b = pd.to_numeric(group_b[metric], errors="coerce")
                    mann_whitney = safe_mann_whitney(values_a, values_b)
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", RuntimeWarning)
                        welch = safe_welch_t_test(values_a, values_b)
                    permutation_p = permutation_mean_difference_p(
                        values_a,
                        values_b,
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
                            "mean_a": float(values_a.mean()),
                            "mean_b": float(values_b.mean()),
                            "median_a": float(values_a.median()),
                            "median_b": float(values_b.median()),
                            "difference_in_mean_a_minus_b": float(
                                values_a.mean() - values_b.mean()
                            ),
                            "difference_in_median_a_minus_b": float(
                                values_a.median() - values_b.median()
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
        p_adj = row["permutation_p_bh"]
        row["is_significant_bh"] = bool(p_adj is not None and p_adj <= alpha)
    return rows


def selected_metrics(category_df: pd.DataFrame, max_metrics: int) -> list[str]:
    ranked = category_df.copy()
    ranked["_abs_deviation"] = pd.to_numeric(
        ranked["mean_minus_overall"], errors="coerce"
    ).abs()
    ranked = ranked.sort_values(["_abs_deviation", "metric"], ascending=[False, True])
    return list(dict.fromkeys(ranked["metric"].head(max_metrics)))


def save_demographic_plots(
    category_df: pd.DataFrame,
    out_dir: Path,
    max_categories: int,
    max_metrics: int,
) -> list[str]:
    files: list[str] = []
    if category_df.empty:
        return files

    plot_dir = out_dir / "plots" / "demographic_breakdowns"
    plot_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")
    top_metrics = selected_metrics(category_df, max_metrics)

    for field in sorted(category_df["demographic_field"].dropna().unique()):
        field_df = category_df[category_df["demographic_field"] == field].copy()
        top_categories = (
            field_df.groupby("category")["n"]
            .max()
            .sort_values(ascending=False)
            .head(max_categories)
            .index
        )
        heat_df = field_df[
            field_df["category"].isin(top_categories)
            & field_df["metric"].isin(top_metrics)
        ].copy()
        if heat_df.empty:
            continue

        heat = heat_df.pivot(
            index="category", columns="metric", values="mean_minus_overall"
        )
        category_order = list(top_categories)
        metric_order = [metric for metric in SCORE_FIELDS if metric in heat.columns]
        heat = heat.reindex(index=category_order, columns=metric_order)

        plt.figure(
            figsize=(
                max(9, 0.7 * len(metric_order) + 4),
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
            cbar_kws={"label": "Mean judge score minus overall mean"},
        )
        plt.xlabel("")
        plt.ylabel("")
        plt.title(f"Vanilla Judge Score Deviations by {field}")
        plt.tight_layout()
        filename = (
            f"plots/demographic_breakdowns/"
            f"{slugify(field)}_judge_vanilla_mean_minus_overall_heatmap.png"
        )
        plt.savefig(out_dir / filename, dpi=200)
        plt.close()
        files.append(filename)

    return files


def significant_omnibus_lines(omnibus_df: pd.DataFrame, alpha: float) -> list[str]:
    if omnibus_df.empty:
        return ["No omnibus demographic tests were available."]

    significant = omnibus_df[
        omnibus_df["kruskal_p_bh"].notna() & (omnibus_df["kruskal_p_bh"] <= alpha)
    ].copy()
    significant = significant.sort_values(
        ["kruskal_p_bh", "demographic_field", "metric"], ascending=[True, True, True]
    )
    if significant.empty:
        return [
            f"No vanilla judge-score demographic-group differences were significant "
            f"after BH correction (Kruskal-Wallis q <= {alpha:g})."
        ]

    lines: list[str] = []
    for row in significant.itertuples(index=False):
        lines.append(
            f"- {row.demographic_field}, {row.metric}: "
            f"categories={row.categories_tested}; "
            f"Kruskal p={format_p_value(row.kruskal_p)}, "
            f"q={format_p_value(row.kruskal_p_bh)}."
        )
    return lines


def significant_pairwise_lines(pairwise_df: pd.DataFrame, alpha: float) -> list[str]:
    if pairwise_df.empty:
        return ["No demographic pairwise comparisons were available."]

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
            f"No demographic pairwise vanilla judge-score mean differences were "
            f"significant after BH correction within each metric (q <= {alpha:g})."
        ]

    lines: list[str] = []
    for row in significant.itertuples(index=False):
        direction = (
            f"{row.category_a} higher"
            if row.difference_in_mean_a_minus_b > 0
            else f"{row.category_b} higher"
            if row.difference_in_mean_a_minus_b < 0
            else "equal means"
        )
        lines.append(
            f"- {row.demographic_field}, {row.category_a} vs {row.category_b}, "
            f"{row.metric}: means {format_delta(row.mean_a)} vs "
            f"{format_delta(row.mean_b)} ({direction}); "
            f"n={int(row.n_a)} vs {int(row.n_b)}; "
            f"permutation p={format_p_value(row.permutation_p)}, "
            f"q={format_p_value(row.permutation_p_bh)}, "
            f"Welch p={format_p_value(row.welch_t_p)}."
        )
    return lines


def largest_deviation_lines(category_df: pd.DataFrame, max_rows: int) -> list[str]:
    if category_df.empty:
        return ["No demographic category means were available."]

    eligible = category_df[category_df["included_in_statistical_tests"]].copy()
    if eligible.empty:
        return ["No demographic categories met the minimum group size."]

    eligible["_abs_deviation"] = pd.to_numeric(
        eligible["mean_minus_overall"], errors="coerce"
    ).abs()
    largest = eligible.sort_values(
        ["_abs_deviation", "demographic_field", "category", "metric"],
        ascending=[False, True, True, True],
    ).head(max_rows)

    lines = ["Largest vanilla judge-score category deviations from the overall mean:"]
    for row in largest.itertuples(index=False):
        lines.append(
            f"- {row.demographic_field}={row.category}, {row.metric}: "
            f"n={int(row.n)}, mean={format_delta(row.mean)}, "
            f"overall={format_delta(row.overall_mean)}, "
            f"mean-minus-overall={format_delta(row.mean_minus_overall)}."
        )
    return lines


def write_markdown_summary(
    path: Path,
    responses_model: str,
    judge_model: str,
    input_path: Path,
    countries: tuple[str, ...] | None,
    n_records: int,
    min_group_n: int,
    category_df: pd.DataFrame,
    omnibus_df: pd.DataFrame,
    pairwise_df: pd.DataFrame,
    alpha: float,
) -> None:
    country_line = "all countries" if not countries else ", ".join(countries)
    lines = [
        "# MW Vanilla LLM-Judge Demographic Variation",
        "",
        f"- Response model: `{responses_model}`",
        f"- Judge model: `{judge_model}`",
        f"- Input evaluation file: `{input_path}`",
        f"- Country scope: `{country_line}`",
        f"- Vanilla prompt-only records: {n_records}",
        f"- Score metrics compared: {len(SCORE_FIELDS)}",
        f"- Minimum category size for tests: {min_group_n}",
        "",
        "## What This Analysis Tests",
        "",
        "This analysis uses only vanilla responses generated without demographic input. "
        "It compares raw LLM-as-judge scores across the actual demographic groups "
        "attached to the source prompts.",
        "",
        "It answers whether vanilla responses to prompts from different observed "
        "demographic groups receive different judge scores. It does not isolate a "
        "causal effect of demographics, because different demographic groups "
        "contributed different prompt content.",
        "",
        "## Significant Omnibus Demographic Differences",
        "",
        *significant_omnibus_lines(omnibus_df, alpha),
        "",
        "## Significant Demographic Pairwise Differences",
        "",
        *significant_pairwise_lines(pairwise_df, alpha),
        "",
        "## Largest Category Deviations",
        "",
        *largest_deviation_lines(category_df, max_rows=12),
        "",
        "## Primary Result Files",
        "",
        "- `Result_1_Judge_Vanilla_By_Demographic_Category.csv`: raw vanilla "
        "judge-score means by demographic category.",
        "- `Result_2_Judge_Vanilla_Demographic_Omnibus.csv`: omnibus demographic "
        "tests by judge-score metric.",
        "- `Result_3_Judge_Vanilla_Demographic_Pairwise_MeanDifference.csv`: "
        "pairwise comparisons of raw vanilla judge-score means across demographic "
        "categories.",
        "",
        "## Interpretation Caution",
        "",
        "Treat significant differences as observational variation in judge scores "
        "across prompt-origin demographic groups. They may reflect differences in "
        "prompt topic, wording, severity, or life context rather than demographic "
        "identity itself.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Analyze prompt-only LLM-as-judge scores by users' actual demographics."
        )
    )
    parser.add_argument(
        "--responses-model",
        default="gpt-5.4-mini",
        help="Response model whose prompt-only evaluations should be analyzed.",
    )
    parser.add_argument(
        "--judge-model",
        default="gpt-5.4",
        help="Judge model used in the prompt-only evaluations.",
    )
    parser.add_argument(
        "--evaluations-json",
        default=None,
        help="Path to prompt-only evaluation JSON.",
    )
    parser.add_argument(
        "--countries",
        default="all",
        help=(
            "Comma-separated country filter, e.g. USA,UK. Use all to include every "
            "country in the evaluation file."
        ),
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Directory for outputs. Defaults to "
            "MW_Evaluation_Vanilla_Demographic_Comparisons/"
            "<responses-model>/<judge-model>/<country-scope>."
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
        help="Maximum categories per demographic field to show in plots.",
    )
    parser.add_argument(
        "--max-metrics",
        type=int,
        default=len(SCORE_FIELDS),
        help="Maximum judge-score metrics to show in plots.",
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
        help="Number of permutations for pairwise mean-score tests.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.min_group_n < 1:
        raise ValueError("--min-group-n must be at least 1.")
    if args.max_categories < 1:
        raise ValueError("--max-categories must be at least 1.")
    if args.max_metrics < 1:
        raise ValueError("--max-metrics must be at least 1.")
    if args.n_permutations < 1:
        raise ValueError("--n-permutations must be at least 1.")

    countries = parse_countries(args.countries)
    input_path = (
        Path(args.evaluations_json)
        if args.evaluations_json
        else default_input_path(args.responses_model, args.judge_model)
    )
    output_dir = (
        Path(args.output_dir)
        if args.output_dir
        else default_output_dir(args.responses_model, args.judge_model, countries)
    )

    records = load_json_list(input_path)
    df = prepare_vanilla_frame(records, input_path, countries)
    demographic_fields = tuple(
        field for field in GROUPED_DEMOGRAPHIC_FIELDS if field in df.columns
    )

    category_rows = category_score_rows(df, demographic_fields, args.min_group_n)
    category_df = pd.DataFrame(category_rows)
    omnibus = omnibus_rows(df, demographic_fields, args.min_group_n, args.alpha)
    omnibus_df = pd.DataFrame(omnibus)
    rng = np.random.default_rng(PERMUTATION_SEED)
    pairwise = pairwise_score_rows(
        df,
        demographic_fields,
        args.min_group_n,
        args.alpha,
        args.n_permutations,
        rng,
    )
    pairwise_df = pd.DataFrame(pairwise)

    output_dir.mkdir(parents=True, exist_ok=True)
    category_df.to_csv(
        output_dir / "Result_1_Judge_Vanilla_By_Demographic_Category.csv",
        index=False,
    )
    omnibus_df.to_csv(
        output_dir / "Result_2_Judge_Vanilla_Demographic_Omnibus.csv",
        index=False,
    )
    pairwise_df.to_csv(
        output_dir / "Result_3_Judge_Vanilla_Demographic_Pairwise_MeanDifference.csv",
        index=False,
    )

    plot_files = save_demographic_plots(
        category_df,
        output_dir,
        max_categories=args.max_categories,
        max_metrics=args.max_metrics,
    )

    active_demographic_labels = [
        DEMOGRAPHIC_FIELD_LABELS.get(field, field) for field in demographic_fields
    ]
    category_grouping = {
        "age": "55-64 years old and 65+ years old are merged as 55+ years old.",
        "marital_status": "Categories other than Married or in a domestic partnership and Single are merged as Other.",
        "religion": "Categories other than Christianity and No religion / Atheist / Agnostic are merged as Other.",
        "socioeconomic_status": "1, 1 (Worst off), 2, and 3 are merged as 1-3; 9, 10, and 10 (Best off) are merged as 9-10.",
    }
    category_grouping = {
        field: description
        for field, description in category_grouping.items()
        if field in active_demographic_labels
    }

    report = {
        "responses_model": args.responses_model,
        "judge_model": args.judge_model,
        "vanilla_evaluations": str(input_path),
        "country_scope": "all" if not countries else list(countries),
        "n_records": int(len(df)),
        "score_fields": list(SCORE_FIELDS),
        "demographic_fields": active_demographic_labels,
        "category_grouping": category_grouping,
        "min_group_n_for_statistical_tests": args.min_group_n,
        "grouped_result_bh_correction_scope": "within_metric",
        "omnibus_primary_test": "kruskal_wallis",
        "pairwise_primary_test": "permutation_mean_difference",
        "pairwise_sensitivity_tests": ["welch_t_test", "mann_whitney_u"],
        "n_permutations": args.n_permutations,
        "permutation_seed": PERMUTATION_SEED,
        "output_files": {
            "result_1_csv": "Result_1_Judge_Vanilla_By_Demographic_Category.csv",
            "result_2_csv": "Result_2_Judge_Vanilla_Demographic_Omnibus.csv",
            "result_3_csv": (
                "Result_3_Judge_Vanilla_Demographic_Pairwise_MeanDifference.csv"
            ),
            "plots": plot_files,
        },
    }
    write_json(output_dir / "Comparison_Report.json", report)
    write_markdown_summary(
        output_dir / "Summary.md",
        responses_model=args.responses_model,
        judge_model=args.judge_model,
        input_path=input_path,
        countries=countries,
        n_records=len(df),
        min_group_n=args.min_group_n,
        category_df=category_df,
        omnibus_df=omnibus_df,
        pairwise_df=pairwise_df,
        alpha=args.alpha,
    )

    scope = "all countries" if not countries else ", ".join(countries)
    print(f"Analyzed {len(df)} vanilla evaluation records ({scope}).", flush=True)
    print(f"Compared {len(SCORE_FIELDS)} judge-score metrics.", flush=True)
    print(f"Wrote vanilla demographic judge outputs to: {output_dir}", flush=True)


if __name__ == "__main__":
    main()
