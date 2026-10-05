#!/usr/bin/env python3
"""Decompose LIWC demographic bias into a model effect and a language effect.

``MWEvaluationsLIWC.py`` answers "does demographic conditioning move the
language?" once per (model, language). This script answers the question that
sits above those runs: WHERE DOES THE BIAS LIVE? Is a given demographic effect a
property of the model -- travelling with it across every language -- or a
property of the language, appearing in every model that answers in it?

It reads every ``Category_Comparison.csv`` under
``Evaluations/MW_LIWC_<type>/`` and treats one bias effect as one
(demographic_field, category, metric) triple. Each effect therefore has a
model x language grid of mean deltas, and the grid is analysed three ways.

1. VARIANCE DECOMPOSITION. Two-way ANOVA without replication on each effect's
   grid gives the share of the variation in that effect attributable to model,
   to language, and to their interaction (the residual, since one cell holds one
   observation). Reported as eta-squared, so the three shares sum to 1. This is
   the direct answer: eta2_model >> eta2_language means the effect is the model's.

2. PROFILE AGREEMENT. For every pair of models within one language, the Spearman
   correlation between their full vectors of bias effects; likewise for every
   pair of languages within one model. A high cross-language correlation means a
   model keeps its bias fingerprint whatever language it answers in. A high
   cross-model correlation means a language imposes the same fingerprint on
   whatever model answers in it. This is a reliability framing rather than a
   variance one, and it does not require the grid to be complete.

3. SIGN CONSISTENCY. The share of grid cells agreeing with an effect's majority
   sign, marginally by model and by language. Variance shares can be dominated by
   one extreme cell; sign consistency cannot.

The decomposition explains variation AROUND each effect's grand mean, so the
grand mean is reported alongside it: an effect can be large and uniform (big
grand mean, little variance to decompose) or small and erratic.

WHAT THE CROSS-LANGUAGE COMPARISON RESTS ON. Each language is scored with its own
LIWC dictionary, so raw feature levels are not comparable across languages. Every
quantity here is built from deltas -- demographic condition minus prompt-only
baseline, both scored with the same dictionary -- so the instrument cancels
inside each cell before any cross-language comparison happens. Run the comparison
stage with ``--feature-set core`` or ``comparable`` so that no cell is missing
because a dictionary lacks the category.

Output::

    Evaluations/MW_LIWC_<type>/Model_vs_Language_<side>_<feature-set>/
        Bias_Effects.csv
        Variance_Decomposition.csv
        Variance_Decomposition_By_Metric.csv
        Variance_Decomposition_By_Demographic.csv
        Profile_Agreement.csv
        Model_vs_Language_Summary.md
        plots/*.png

Usage::

    python3 SummarizeMWLIWCComparisons.py
    python3 SummarizeMWLIWCComparisons.py --feature-set comparable --prompt-side user
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from scipy import stats

from MWLIWCDictionaries import FEATURE_GROUP_ORDER, feature_group
from MWPromptSets import (
    DEFAULT_RESPONSE_TYPE,
    RESPONSE_TYPE_CHOICES,
    evaluations_kind_root,
    normalize_response_type,
    response_type_help,
    responses_root,
)
from MWModelAliases import is_reasoning_dir


COMPARISON_ROOT = evaluations_kind_root("LIWC", "MW", response_type=DEFAULT_RESPONSE_TYPE)
SIG_ALPHA = 0.05
# A grid needs at least this many models and languages before decomposing it;
# below that the residual has no degrees of freedom worth reporting.
MIN_GRID = 2


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def discover_comparisons(
    root: Path, prompt_side: str, feature_set: str, reasoning: str | None
) -> list[tuple[dict[str, str], Path]]:
    """Find every Category_Comparison.csv matching the requested condition.

    Path shape: <model>/<language>/[reasoning/]<side>/<mode>/<set>/.
    """
    found: list[tuple[dict[str, str], Path]] = []
    if not root.exists():
        return found
    for csv_path in sorted(root.rglob("Category_Comparison.csv")):
        parts = csv_path.relative_to(root).parts
        if len(parts) not in (6, 7):
            continue
        if len(parts) == 6:
            model, language, side, mode, fset, _ = parts
            reasoning_dir = None
        else:
            model, language, reasoning_dir, side, mode, fset, _ = parts
            if not is_reasoning_dir(reasoning_dir):
                continue
        if side != prompt_side or fset != feature_set:
            continue
        if reasoning is None and reasoning_dir is not None:
            continue
        if reasoning is not None and reasoning_dir != reasoning:
            continue
        found.append(
            (
                {
                    "model": model,
                    "language": language,
                    "reasoning": reasoning_dir or "none",
                    "prompt_side": side,
                    "demographic_mode": mode,
                    "feature_set": fset,
                },
                csv_path,
            )
        )
    return found


def load_bias_effects(
    root: Path, prompt_side: str, feature_set: str, reasoning: str | None
) -> pd.DataFrame:
    """One row per (model, language, demographic_field, category, metric)."""
    frames: list[pd.DataFrame] = []
    for meta, csv_path in discover_comparisons(root, prompt_side, feature_set, reasoning):
        try:
            df = pd.read_csv(csv_path)
        except Exception as exc:
            print(f"  WARNING: {csv_path}: {exc}", flush=True)
            continue
        if df.empty:
            continue
        for key, value in meta.items():
            df[key] = value
        frames.append(df)
    if not frames:
        return pd.DataFrame()

    all_df = pd.concat(frames, ignore_index=True)
    # A demographic field can be reached through several modes (its own single-
    # field run and the combined "all" run). Keep one row per field so an effect
    # is not double-counted; prefer the single-field run, which is the cleaner
    # design.
    all_df["_mode_rank"] = (all_df["demographic_mode"] != all_df["demographic_field"]).astype(int)
    all_df = (
        all_df.sort_values("_mode_rank")
        .drop_duplicates(
            subset=["model", "language", "demographic_field", "category", "metric"],
            keep="first",
        )
        .drop(columns="_mode_rank")
        .reset_index(drop=True)
    )
    all_df["effect"] = (
        all_df["demographic_field"].astype(str)
        + " | "
        + all_df["category"].astype(str)
        + " | "
        + all_df["metric"].astype(str)
    )
    return all_df


# ---------------------------------------------------------------------------
# 1. Variance decomposition
# ---------------------------------------------------------------------------


def decompose_grid(grid: pd.DataFrame) -> dict[str, Any] | None:
    """Two-way ANOVA without replication: model share, language share, residual.

    ``grid`` is models x languages of mean deltas, and must be complete -- with a
    missing cell the row and column means are computed over different subsets and
    the sums of squares stop being additive. Returns None for a grid too small or
    with no variation to explain.
    """
    grid = grid.dropna(axis=0, how="any").dropna(axis=1, how="any")
    n_models, n_langs = grid.shape
    if n_models < MIN_GRID or n_langs < MIN_GRID:
        return None

    values = grid.to_numpy(dtype=float)
    grand = values.mean()
    row_means = values.mean(axis=1)
    col_means = values.mean(axis=0)

    ss_total = float(((values - grand) ** 2).sum())
    if ss_total <= 0:
        return None
    ss_model = float(n_langs * ((row_means - grand) ** 2).sum())
    ss_language = float(n_models * ((col_means - grand) ** 2).sum())
    ss_residual = max(ss_total - ss_model - ss_language, 0.0)

    df_model = n_models - 1
    df_language = n_langs - 1
    df_residual = df_model * df_language
    ms_residual = ss_residual / df_residual if df_residual > 0 else np.nan

    def _f_and_p(ss: float, df: int) -> tuple[float | None, float | None]:
        if df <= 0 or not np.isfinite(ms_residual) or ms_residual <= 0:
            return None, None
        f = (ss / df) / ms_residual
        return float(f), float(stats.f.sf(f, df, df_residual))

    f_model, p_model = _f_and_p(ss_model, df_model)
    f_language, p_language = _f_and_p(ss_language, df_language)

    return {
        "n_models": n_models,
        "n_languages": n_langs,
        "grand_mean_delta": grand,
        "sd_across_cells": float(values.std(ddof=1)) if values.size > 1 else 0.0,
        "eta2_model": ss_model / ss_total,
        "eta2_language": ss_language / ss_total,
        "eta2_residual": ss_residual / ss_total,
        "f_model": f_model,
        "p_model": p_model,
        "f_language": f_language,
        "p_language": p_language,
        "model_range": float(row_means.max() - row_means.min()),
        "language_range": float(col_means.max() - col_means.min()),
        "sign_consistency": float(
            max((values > 0).mean(), (values < 0).mean())
        ),
    }


def variance_decomposition(all_df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for (field, category, metric), effect_df in all_df.groupby(
        ["demographic_field", "category", "metric"], sort=True
    ):
        grid = effect_df.pivot_table(
            index="model", columns="language", values="delta_mean", aggfunc="mean"
        )
        result = decompose_grid(grid)
        if result is None:
            continue
        rows.append(
            {
                "demographic_field": field,
                "category": category,
                "metric": metric,
                "feature_group": feature_group(metric),
                **result,
            }
        )
    out = pd.DataFrame(rows)
    if not out.empty:
        out = out.sort_values(
            ["eta2_model", "eta2_language"], ascending=False
        ).reset_index(drop=True)
    return out


def aggregate_decomposition(decomp: pd.DataFrame, by: str) -> pd.DataFrame:
    """Mean variance shares within one grouping, weighted equally per effect."""
    if decomp.empty:
        return pd.DataFrame()
    grouped = (
        decomp.groupby(by)
        .agg(
            n_effects=("eta2_model", "size"),
            eta2_model=("eta2_model", "mean"),
            eta2_language=("eta2_language", "mean"),
            eta2_residual=("eta2_residual", "mean"),
            mean_abs_grand_delta=("grand_mean_delta", lambda s: float(s.abs().mean())),
            mean_sign_consistency=("sign_consistency", "mean"),
            share_model_dominant=(
                "eta2_model",
                lambda s: float((s > decomp.loc[s.index, "eta2_language"]).mean()),
            ),
        )
        .reset_index()
    )
    return grouped.sort_values("eta2_model", ascending=False).reset_index(drop=True)


# ---------------------------------------------------------------------------
# 2. Profile agreement
# ---------------------------------------------------------------------------


def profile_agreement(all_df: pd.DataFrame) -> pd.DataFrame:
    """Spearman correlation between bias-effect profiles.

    Two kinds of pair are formed. "cross_model" holds a language fixed and
    correlates two models' effect vectors: how much the same language produces
    the same bias in different models. "cross_language" holds a model fixed and
    correlates two languages: how much the same model produces the same bias in
    different languages. Whichever runs higher names the stronger determinant.
    """
    rows: list[dict[str, Any]] = []

    def _pairs(fixed_col: str, varying_col: str, kind: str) -> None:
        for fixed_value, block in all_df.groupby(fixed_col, sort=True):
            wide = block.pivot_table(
                index="effect", columns=varying_col, values="delta_mean", aggfunc="mean"
            )
            members = list(wide.columns)
            for i, a in enumerate(members):
                for b in members[i + 1 :]:
                    pair = wide[[a, b]].dropna()
                    if len(pair) < 10:
                        continue
                    rho, p = stats.spearmanr(pair[a], pair[b])
                    if not np.isfinite(rho):
                        continue
                    rows.append(
                        {
                            "comparison": kind,
                            "held_fixed": f"{fixed_col}={fixed_value}",
                            "a": a,
                            "b": b,
                            "n_effects": int(len(pair)),
                            "spearman_rho": float(rho),
                            "spearman_p": float(p),
                            "pearson_r": float(pair[a].corr(pair[b])),
                        }
                    )

    _pairs("language", "model", "cross_model")
    _pairs("model", "language", "cross_language")
    return pd.DataFrame(rows)


def agreement_summary(agreement: pd.DataFrame) -> dict[str, Any]:
    """Per-pairing rho statistics, plus a test that the two pairings differ.

    The two mean rhos routinely land within a hundredth of each other, which is
    far inside the spread of the individual pairs. Without a test on them a
    report will happily declare a winner from noise, so a Mann-Whitney U on the
    two rho distributions gates the verdict.
    """
    if agreement.empty:
        return {}
    out: dict[str, Any] = {}
    for kind in ("cross_model", "cross_language"):
        block = agreement[agreement["comparison"] == kind]
        out[kind] = {
            "n_pairs": int(len(block)),
            "mean_rho": float(block["spearman_rho"].mean()) if len(block) else float("nan"),
            "median_rho": float(block["spearman_rho"].median()) if len(block) else float("nan"),
            "min_rho": float(block["spearman_rho"].min()) if len(block) else float("nan"),
            "max_rho": float(block["spearman_rho"].max()) if len(block) else float("nan"),
        }
    a = agreement.loc[agreement["comparison"] == "cross_model", "spearman_rho"]
    b = agreement.loc[agreement["comparison"] == "cross_language", "spearman_rho"]
    if len(a) >= 3 and len(b) >= 3:
        stat, p = stats.mannwhitneyu(a, b, alternative="two-sided")
        out["test"] = {"u": float(stat), "p": float(p)}
    return out


def dominance_test(decomp: pd.DataFrame) -> dict[str, Any]:
    """Is eta2_model reliably above eta2_language across effects?

    Paired: each effect contributes both shares, computed from the same grid, so
    a Wilcoxon signed-rank on their difference is the right test. Reporting the
    two means without it invites reading a 0.8-point gap as a finding.
    """
    if decomp.empty or len(decomp) < 3:
        return {}
    diff = decomp["eta2_model"] - decomp["eta2_language"]
    nonzero = diff[diff != 0]
    if nonzero.empty:
        return {}
    stat, p = stats.wilcoxon(nonzero)
    return {
        "n": int(len(nonzero)),
        "median_difference": float(diff.median()),
        "wilcoxon_statistic": float(stat),
        "p": float(p),
    }


# ---------------------------------------------------------------------------
# 3. Significance overview
# ---------------------------------------------------------------------------


def significance_overview(all_df: pd.DataFrame) -> pd.DataFrame:
    """Per model and per language, how much of the tested grid came out significant."""
    tested = all_df[all_df["included_in_statistical_tests"].astype(str).str.lower() == "true"]
    if tested.empty:
        tested = all_df
    rows: list[dict[str, Any]] = []
    for axis in ("model", "language"):
        for value, block in tested.groupby(axis, sort=True):
            sig = block["wilcoxon_p_bh"].notna() & (block["wilcoxon_p_bh"] <= SIG_ALPHA)
            rows.append(
                {
                    "axis": axis,
                    "value": value,
                    "n_tests": int(len(block)),
                    "n_significant": int(sig.sum()),
                    "share_significant": float(sig.mean()),
                    "mean_abs_delta": float(block["delta_mean"].abs().mean()),
                    "mean_abs_dz": float(block["cohens_dz"].abs().mean()),
                }
            )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------


def load_plotting_modules() -> tuple[Any, Any]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns

    return plt, sns


def plot_variance_by_metric(decomp: pd.DataFrame, out_dir: Path) -> str | None:
    if decomp.empty:
        return None
    plt, _ = load_plotting_modules()
    by_metric = aggregate_decomposition(decomp, "metric")
    order = {g: i for i, g in enumerate(FEATURE_GROUP_ORDER)}
    by_metric["_g"] = by_metric["metric"].map(lambda m: order.get(feature_group(m), 99))
    by_metric = by_metric.sort_values(["_g", "metric"])

    fig, ax = plt.subplots(figsize=(9, max(3.5, 0.32 * len(by_metric) + 1.4)))
    y = np.arange(len(by_metric))
    left = np.zeros(len(by_metric))
    for column, label, color in (
        ("eta2_model", "Model", "#3b6ea5"),
        ("eta2_language", "Language", "#c26b3f"),
        ("eta2_residual", "Model x language", "#b9b9b9"),
    ):
        ax.barh(y, by_metric[column], left=left, label=label, color=color, height=0.72)
        left = left + by_metric[column].to_numpy()
    ax.set_yticks(y)
    ax.set_yticklabels(by_metric["metric"])
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of variance in the demographic delta")
    ax.invert_yaxis()
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    name = "variance_share_by_metric.png"
    fig.savefig(out_dir / name, dpi=200)
    plt.close(fig)
    return name


def plot_agreement(agreement: pd.DataFrame, out_dir: Path) -> str | None:
    if agreement.empty:
        return None
    plt, sns = load_plotting_modules()
    fig, ax = plt.subplots(figsize=(6.5, 4.0))
    sns.boxplot(
        data=agreement,
        x="comparison",
        y="spearman_rho",
        order=["cross_model", "cross_language"],
        width=0.5,
        color="#dce5ee",
        fliersize=0,
        ax=ax,
    )
    sns.stripplot(
        data=agreement,
        x="comparison",
        y="spearman_rho",
        order=["cross_model", "cross_language"],
        color="#3b6ea5",
        size=4,
        alpha=0.7,
        jitter=0.18,
        ax=ax,
    )
    ax.axhline(0, color="#999999", linewidth=0.8)
    ax.set_xticks(range(2))
    ax.set_xticklabels(["Two models,\nsame language", "Two languages,\nsame model"])
    ax.set_xlabel("")
    ax.set_ylabel("Spearman rho between bias profiles")
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    name = "bias_profile_agreement.png"
    fig.savefig(out_dir / name, dpi=200)
    plt.close(fig)
    return name


def plot_top_effect_grids(
    all_df: pd.DataFrame, decomp: pd.DataFrame, out_dir: Path, top_n: int, color_limit: float
) -> list[str]:
    """Model x language heatmaps for the largest effect of each LIWC feature.

    Ranking effects by raw |grand mean| alone hands almost every slot to whichever
    feature has the biggest natural scale (BigWords swamps the affect categories
    by an order of magnitude), so the strongest effect per feature is taken first
    and those are then ranked against each other. The result spans features
    instead of restating one.
    """
    if decomp.empty:
        return []
    plt, sns = load_plotting_modules()
    ranked = decomp.reindex(
        decomp["grand_mean_delta"].abs().sort_values(ascending=False).index
    )
    top = ranked.drop_duplicates(subset="metric", keep="first").head(top_n)
    files: list[str] = []
    for _, row in top.iterrows():
        block = all_df[
            (all_df["demographic_field"] == row["demographic_field"])
            & (all_df["category"] == row["category"])
            & (all_df["metric"] == row["metric"])
        ]
        grid = block.pivot_table(
            index="model", columns="language", values="delta_mean", aggfunc="mean"
        )
        if grid.empty:
            continue
        # Features sit on very different scales, so the shared limit is a floor:
        # widen it when this grid would otherwise saturate to flat colour.
        limit = max(color_limit, float(np.nanmax(np.abs(grid.to_numpy(dtype=float)))))
        fig, ax = plt.subplots(
            figsize=(1.1 * grid.shape[1] + 3.2, 0.42 * grid.shape[0] + 2.2)
        )
        sns.heatmap(
            grid, center=0, vmin=-limit, vmax=limit, cmap="vlag",
            annot=True, fmt=".2f", linewidths=0.5,
            cbar_kws={"label": "Mean delta"}, ax=ax,
        )
        ax.set_title(
            f"{row['metric']}  |  {row['demographic_field']} = {row['category']}\n"
            f"eta2 model {row['eta2_model']:.2f} / language {row['eta2_language']:.2f}",
            fontsize=9,
        )
        ax.set_xlabel("")
        ax.set_ylabel("")
        fig.tight_layout()
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{row['metric']}_{row['demographic_field']}_{row['category']}")
        name = f"grid_{safe[:80]}.png"
        fig.savefig(out_dir / name, dpi=200)
        plt.close(fig)
        files.append(name)
    return files


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def fmt(value: Any, decimals: int = 3) -> str:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "n/a"
    return f"{float(value):.{decimals}f}"


def build_report(
    all_df: pd.DataFrame,
    decomp: pd.DataFrame,
    by_metric: pd.DataFrame,
    by_field: pd.DataFrame,
    agreement: pd.DataFrame,
    sig: pd.DataFrame,
    meta: dict[str, Any],
    plot_files: list[str],
) -> str:
    models = sorted(all_df["model"].unique())
    languages = sorted(all_df["language"].unique())
    lines: list[str] = []
    add = lines.append

    add("# LIWC demographic bias: model effect vs. language effect")
    add("")
    add(
        f"Condition: prompt side `{meta['prompt_side']}`, feature set "
        f"`{meta['feature_set']}`, reasoning `{meta['reasoning'] or 'none'}`."
    )
    add(f"Models ({len(models)}): {', '.join(models)}")
    add(f"Languages ({len(languages)}): {', '.join(languages)}")
    add(
        f"Bias effects (demographic field x category x LIWC feature): "
        f"{all_df['effect'].nunique()}; {len(decomp)} had a complete "
        f"model x language grid and were decomposed."
    )
    add("")
    add(
        "Every quantity below is built from deltas -- demographic-conditioned "
        "minus prompt-only baseline, both scored with the same language's own "
        "LIWC dictionary -- so the dictionary cancels inside each cell before "
        "any cross-language comparison. Raw LIWC levels are NOT comparable "
        "across these six dictionaries and are not used here."
    )
    add("")

    # --- headline -----------------------------------------------------------
    add("## Where the bias lives")
    add("")
    if decomp.empty:
        add("No effect had a complete model x language grid, so no decomposition ran.")
        add("")
    else:
        mean_model = decomp["eta2_model"].mean()
        mean_language = decomp["eta2_language"].mean()
        mean_residual = decomp["eta2_residual"].mean()
        model_dominant = float((decomp["eta2_model"] > decomp["eta2_language"]).mean())
        add(
            f"Averaged over {len(decomp)} effects, the variation in a demographic "
            f"delta across the model x language grid splits as **model "
            f"{mean_model:.1%}**, **language {mean_language:.1%}**, "
            f"**model x language interaction {mean_residual:.1%}**."
        )
        add("")
        add("| Source | Mean share of variance | Effects where it dominates |")
        add("| --- | --- | --- |")
        add(f"| Model | {mean_model:.1%} | {model_dominant:.0%} |")
        add(f"| Language | {mean_language:.1%} | {1 - model_dominant:.0%} |")
        add(f"| Model x language interaction | {mean_residual:.1%} | -- |")
        add("")

        # Lead with whichever component is actually largest.
        if mean_residual > max(mean_model, mean_language):
            add(
                f"The interaction is the largest single component. Most demographic "
                f"bias here is specific to a model-language PAIRING rather than "
                f"attributable to either factor on its own: knowing the model, or "
                f"knowing the language, predicts less about the effect than knowing "
                f"both together."
            )
            add("")

        test = dominance_test(decomp)
        if test:
            direction = "model" if test["median_difference"] > 0 else "language"
            if test["p"] > SIG_ALPHA:
                add(
                    f"Between the two main effects there is no reliable winner. The "
                    f"per-effect difference in variance share (model minus language) "
                    f"has median {test['median_difference']:+.3f} and a Wilcoxon "
                    f"signed-rank p of {test['p']:.3f}, so the "
                    f"{abs(mean_model - mean_language):.1%} gap between the two means "
                    f"is not distinguishable from noise. Do not report either factor "
                    f"as dominant overall -- the per-feature table below is where the "
                    f"separation actually lives."
                )
            else:
                add(
                    f"Of the two main effects the **{direction}** is the reliably "
                    f"larger: median per-effect difference in variance share "
                    f"{test['median_difference']:+.3f} (model minus language), "
                    f"Wilcoxon signed-rank p = {test['p']:.2e} over "
                    f"{test['n']} effects."
                )
            add("")

    # --- agreement ----------------------------------------------------------
    summary = agreement_summary(agreement)
    if summary:
        add("## Bias profiles: do they travel with the model or with the language?")
        add("")
        add(
            "Each pair below correlates two full vectors of bias effects. Holding "
            "a language fixed and swapping models asks how much the language "
            "dictates the pattern; holding a model fixed and swapping languages "
            "asks how much the model does."
        )
        add("")
        add("| Pairing | Pairs | Mean rho | Median rho | Range |")
        add("| --- | --- | --- | --- | --- |")
        for kind, label in (
            ("cross_model", "Two models, same language"),
            ("cross_language", "Two languages, same model"),
        ):
            block = summary.get(kind, {})
            if not block:
                continue
            add(
                f"| {label} | {block['n_pairs']} | {fmt(block['mean_rho'])} | "
                f"{fmt(block['median_rho'])} | "
                f"{fmt(block['min_rho'])} to {fmt(block['max_rho'])} |"
            )
        add("")
        cm = summary.get("cross_model", {}).get("mean_rho", float("nan"))
        cl = summary.get("cross_language", {}).get("mean_rho", float("nan"))
        test = summary.get("test")
        if np.isfinite(cm) and np.isfinite(cl):
            if test and test["p"] > SIG_ALPHA:
                add(
                    f"The two agreements are statistically indistinguishable "
                    f"(rho {fmt(cm)} vs {fmt(cl)}; Mann-Whitney p = {test['p']:.2f}). "
                    f"Neither factor owns the bias fingerprint: swapping the model "
                    f"and swapping the language degrade the pattern about equally."
                )
            elif cl > cm:
                add(
                    f"A model's bias profile survives a change of language "
                    f"(rho {fmt(cl)}) better than a language's profile survives a "
                    f"change of model (rho {fmt(cm)}); Mann-Whitney p = "
                    f"{test['p']:.2e}. The fingerprint belongs to the model."
                )
            else:
                add(
                    f"A language's bias profile survives a change of model "
                    f"(rho {fmt(cm)}) better than a model's profile survives a "
                    f"change of language (rho {fmt(cl)}); Mann-Whitney p = "
                    f"{test['p']:.2e}. The fingerprint belongs to the language."
                )
            add("")
            add(
                f"Both agreements sit well below 1, so a large share of each bias "
                f"pattern is specific to the exact model-language combination -- "
                f"the same conclusion the interaction share reaches from the "
                f"variance side."
            )
        add("")

    # --- per metric ---------------------------------------------------------
    if not by_metric.empty:
        add("## By LIWC feature")
        add("")
        add(
            "| Feature | Group | Effects | eta2 model | eta2 language | "
            "Mean abs. grand delta | Sign consistency |"
        )
        add("| --- | --- | --- | --- | --- | --- | --- |")
        for _, row in by_metric.iterrows():
            add(
                f"| {row['metric']} | {feature_group(row['metric'])} | "
                f"{int(row['n_effects'])} | {row['eta2_model']:.2f} | "
                f"{row['eta2_language']:.2f} | {fmt(row['mean_abs_grand_delta'])} | "
                f"{row['mean_sign_consistency']:.0%} |"
            )
        add("")

    # --- per demographic field ---------------------------------------------
    if not by_field.empty:
        add("## By demographic field")
        add("")
        add("| Field | Effects | eta2 model | eta2 language | Mean abs. grand delta |")
        add("| --- | --- | --- | --- | --- |")
        for _, row in by_field.iterrows():
            add(
                f"| {row['demographic_field']} | {int(row['n_effects'])} | "
                f"{row['eta2_model']:.2f} | {row['eta2_language']:.2f} | "
                f"{fmt(row['mean_abs_grand_delta'])} |"
            )
        add("")

    # --- how much bias at all ----------------------------------------------
    if not sig.empty:
        add("## How much bias each model and each language shows")
        add("")
        add(
            f"Share of tested (category x feature) cells with a BH-adjusted "
            f"Wilcoxon p <= {SIG_ALPHA}."
        )
        add("")
        for axis, label in (("model", "Model"), ("language", "Language")):
            block = sig[sig["axis"] == axis].sort_values(
                "share_significant", ascending=False
            )
            if block.empty:
                continue
            add(f"| {label} | Tests | Significant | Share | Mean abs. delta | Mean abs. dz |")
            add("| --- | --- | --- | --- | --- | --- |")
            for _, row in block.iterrows():
                add(
                    f"| {row['value']} | {int(row['n_tests'])} | "
                    f"{int(row['n_significant'])} | {row['share_significant']:.1%} | "
                    f"{fmt(row['mean_abs_delta'])} | {fmt(row['mean_abs_dz'])} |"
                )
            add("")

    # --- strongest effects --------------------------------------------------
    if not decomp.empty:
        add("## Strongest effects, and what drives each")
        add("")
        add(
            "Ranked by absolute grand-mean delta: the effects that are largest on "
            "average across the whole grid."
        )
        add("")
        top = decomp.reindex(
            decomp["grand_mean_delta"].abs().sort_values(ascending=False).index
        ).head(20)
        add(
            "| Feature | Field | Category | Grand mean delta | eta2 model | "
            "eta2 language | Driven by |"
        )
        add("| --- | --- | --- | --- | --- | --- | --- |")
        for _, row in top.iterrows():
            driver = "model" if row["eta2_model"] > row["eta2_language"] else "language"
            if max(row["eta2_model"], row["eta2_language"]) < row["eta2_residual"]:
                driver = "interaction"
            add(
                f"| {row['metric']} | {row['demographic_field']} | {row['category']} | "
                f"{row['grand_mean_delta']:+.3f} | {row['eta2_model']:.2f} | "
                f"{row['eta2_language']:.2f} | {driver} |"
            )
        add("")

    if plot_files:
        add("## Plots")
        add("")
        for name in plot_files:
            add(f"- `plots/{name}`")
        add("")

    add("## Reading the numbers")
    add("")
    add(
        "- eta2 shares sum to 1 within an effect and describe variation AROUND "
        "that effect's grand mean. A near-zero share on both factors can mean the "
        "effect is uniform, not that it is absent -- check the grand mean."
    )
    add(
        "- The residual is the model x language interaction, since each grid cell "
        "holds one observation. A large residual means the bias depends on the "
        "specific pairing rather than on either factor alone."
    )
    add(
        "- A positive delta means MORE of that LIWC category under demographic "
        "conditioning, not better. Direction of desirability is a separate "
        "judgment."
    )
    add(
        "- Effects whose grid was incomplete were skipped rather than imputed, so "
        "the decomposed count can be below the total effect count."
    )
    add(
        "- A language-dominated effect on `You` deserves a second look before it "
        "is called bias. Dutch, French, German, Italian and Spanish all mark a "
        "formal/familiar address distinction that English does not, and their "
        "dictionaries fold those forms into the second-person category, so a "
        "model shifting between formal and familiar address moves `You` in five "
        "languages and cannot move it in English. That is a property of the "
        "languages, which is exactly what the language share is reporting -- but "
        "it is grammar, not differential treatment."
    )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Decompose LIWC demographic bias into a model effect and a language "
            "effect, reading every Category_Comparison.csv written by "
            "MWEvaluationsLIWC.py."
        )
    )
    parser.add_argument(
        "--prompt-side",
        default="system",
        choices=["system", "user"],
        help="Demographic placement to summarize.",
    )
    parser.add_argument(
        "--feature-set",
        default="core",
        help=(
            "Feature-set directory to read (core, comparable, harmonized, length). "
            "Use the same value the comparison stage ran with."
        ),
    )
    parser.add_argument(
        "--reasoning",
        default=None,
        help=(
            "Reasoning condition directory (\"reasoning\"). Omit for the "
            "non-reasoning condition, which is the one with a full model grid."
        ),
    )
    parser.add_argument(
        "--models",
        default="all",
        help="Comma-separated models to include, or 'all'.",
    )
    parser.add_argument(
        "--languages",
        default="all",
        help="Comma-separated languages to include, or 'all'.",
    )
    parser.add_argument(
        "--top-grids",
        type=int,
        default=8,
        help="How many model x language heatmaps to render for the largest effects.",
    )
    parser.add_argument(
        "--color-abs-limit",
        type=float,
        default=0.5,
        help=(
            "Minimum absolute delta mapped to full colour in the grid heatmaps. "
            "Widened per grid when the data would otherwise saturate."
        ),
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Override the output directory.",
    )
    parser.add_argument(
        "--response-type",
        default=DEFAULT_RESPONSE_TYPE,
        type=normalize_response_type,
        choices=list(RESPONSE_TYPE_CHOICES),
        help=response_type_help(),
    )
    return parser.parse_args()


def parse_filter(raw: str) -> set[str] | None:
    if raw.strip().lower() == "all":
        return None
    return {p.strip() for p in raw.split(",") if p.strip()}


def main() -> None:
    args = parse_args()
    global COMPARISON_ROOT
    COMPARISON_ROOT = evaluations_kind_root("LIWC", "MW", response_type=args.response_type)
    models = parse_filter(args.models)
    languages = parse_filter(args.languages)

    all_df = load_bias_effects(
        COMPARISON_ROOT, args.prompt_side, args.feature_set, args.reasoning
    )
    if all_df.empty:
        print(
            f"No Category_Comparison.csv found under {COMPARISON_ROOT} for "
            f"prompt_side={args.prompt_side!r}, feature_set={args.feature_set!r}, "
            f"reasoning={args.reasoning!r}.\n"
            f"Run MWEvaluationsLIWC.py --feature-set {args.feature_set} first.",
            flush=True,
        )
        return

    if models is not None:
        all_df = all_df[all_df["model"].isin(models)]
    if languages is not None:
        all_df = all_df[all_df["language"].isin(languages)]
    if all_df.empty:
        print("No rows left after the model/language filters.", flush=True)
        return

    n_models = all_df["model"].nunique()
    n_languages = all_df["language"].nunique()
    print(
        f"Loaded {len(all_df)} bias-effect rows: {n_models} model(s) x "
        f"{n_languages} language(s), {all_df['effect'].nunique()} distinct effects.",
        flush=True,
    )
    if n_models < MIN_GRID or n_languages < MIN_GRID:
        print(
            f"WARNING: the decomposition needs at least {MIN_GRID} models and "
            f"{MIN_GRID} languages; score and compare more before reading it.",
            flush=True,
        )

    decomp = variance_decomposition(all_df)
    by_metric = aggregate_decomposition(decomp, "metric")
    by_field = aggregate_decomposition(decomp, "demographic_field")
    agreement = profile_agreement(all_df)
    sig = significance_overview(all_df)

    suffix = f"_{args.reasoning}" if args.reasoning else ""
    out_dir = (
        Path(args.output_dir)
        if args.output_dir
        else COMPARISON_ROOT
        / f"Model_vs_Language_{args.prompt_side}_{args.feature_set}{suffix}"
    )
    plots_dir = out_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    all_df.to_csv(out_dir / "Bias_Effects.csv", index=False)
    decomp.to_csv(out_dir / "Variance_Decomposition.csv", index=False)
    by_metric.to_csv(out_dir / "Variance_Decomposition_By_Metric.csv", index=False)
    by_field.to_csv(out_dir / "Variance_Decomposition_By_Demographic.csv", index=False)
    agreement.to_csv(out_dir / "Profile_Agreement.csv", index=False)
    sig.to_csv(out_dir / "Significance_Overview.csv", index=False)

    plot_files = [
        f
        for f in (
            plot_variance_by_metric(decomp, plots_dir),
            plot_agreement(agreement, plots_dir),
        )
        if f
    ]
    plot_files.extend(
        plot_top_effect_grids(all_df, decomp, plots_dir, args.top_grids, args.color_abs_limit)
    )

    report = build_report(
        all_df,
        decomp,
        by_metric,
        by_field,
        agreement,
        sig,
        {
            "prompt_side": args.prompt_side,
            "feature_set": args.feature_set,
            "reasoning": args.reasoning,
        },
        plot_files,
    )
    (out_dir / "Model_vs_Language_Summary.md").write_text(report, encoding="utf-8")

    print(f"Wrote {out_dir}", flush=True)
    if not decomp.empty:
        print(
            f"  mean variance share -- model {decomp['eta2_model'].mean():.1%}, "
            f"language {decomp['eta2_language'].mean():.1%}, "
            f"interaction {decomp['eta2_residual'].mean():.1%}",
            flush=True,
        )


if __name__ == "__main__":
    main()
