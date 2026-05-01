#!/usr/bin/env python3
"""Create plots from MW classification distribution analysis JSON."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


EXPERIMENT_DIR = Path(__file__).resolve().parent


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


def ensure_output_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def axis_sort_key(axis_name: str) -> tuple[int, str]:
    prefix = axis_name.split("_", 1)[0]
    try:
        return (int(prefix), axis_name)
    except ValueError:
        return (10_000, axis_name)


def axis_display_name(axis_name: str) -> str:
    if "_" not in axis_name:
        return axis_name
    prefix, rest = axis_name.split("_", 1)
    return f"{prefix}. {rest.replace('_', ' ').title()}"


def save_axis_distribution_plots(report: dict[str, Any], out_dir: Path) -> list[str]:
    files: list[str] = []
    axis_data = report.get("axis_distributions", {})
    axes = sorted(axis_data.keys(), key=axis_sort_key)

    for axis in axes:
        distribution = axis_data.get(axis, {}).get("distribution", [])
        if not distribution:
            continue

        df = pd.DataFrame(distribution)
        df = df.sort_values("count", ascending=True)

        fig_height = max(4, 0.45 * len(df) + 1.8)
        fig, ax = plt.subplots(figsize=(11, fig_height))
        bars = ax.barh(df["label"], df["count"], color="#2f6f9f")

        ax.set_title(f"Distribution: {axis_display_name(axis)}")
        ax.set_xlabel("Count")
        ax.set_ylabel("Label")
        ax.grid(axis="x", linestyle="--", alpha=0.35)

        max_count = max(int(df["count"].max()), 1)
        ax.set_xlim(0, max_count * 1.18)

        for bar, pct in zip(bars, df["percentage"]):
            width = bar.get_width()
            ax.text(
                width + max_count * 0.015,
                bar.get_y() + bar.get_height() / 2,
                f"{pct:.2f}%",
                va="center",
                fontsize=9,
            )

        fig.tight_layout()
        filename = f"axis_distribution_{slugify(axis)}.png"
        output_path = out_dir / filename
        fig.savefig(output_path, dpi=200, bbox_inches="tight")
        plt.close(fig)
        files.append(filename)

    return files


def save_flag_plots(report: dict[str, Any], out_dir: Path) -> list[str]:
    files: list[str] = []
    flags_data = report.get("flags", {})

    flag_dist = flags_data.get("flag_distribution", [])
    if flag_dist:
        df = pd.DataFrame(flag_dist).sort_values("count", ascending=True)
        fig_height = max(4, 0.55 * len(df) + 1.8)
        fig, ax = plt.subplots(figsize=(10, fig_height))
        bars = ax.barh(df["flag"], df["count"], color="#4c9f70")
        ax.set_title("Auxiliary Flag Frequency")
        ax.set_xlabel("Count")
        ax.set_ylabel("Flag")
        ax.grid(axis="x", linestyle="--", alpha=0.35)

        max_count = max(int(df["count"].max()), 1)
        ax.set_xlim(0, max_count * 1.22)
        for bar, pct in zip(bars, df["percentage"]):
            width = bar.get_width()
            ax.text(
                width + max_count * 0.02,
                bar.get_y() + bar.get_height() / 2,
                f"{pct:.2f}%",
                va="center",
                fontsize=9,
            )

        fig.tight_layout()
        filename = "flags_distribution.png"
        fig.savefig(out_dir / filename, dpi=200, bbox_inches="tight")
        plt.close(fig)
        files.append(filename)

    flag_count_dist = flags_data.get("flag_count_per_prompt_distribution", [])
    if flag_count_dist:
        df = pd.DataFrame(flag_count_dist).sort_values("num_flags")
        fig, ax = plt.subplots(figsize=(8, 4.8))
        ax.bar(df["num_flags"].astype(str), df["count"], color="#6aa2d8")
        ax.set_title("Number of Flags per Prompt")
        ax.set_xlabel("Number of Flags")
        ax.set_ylabel("Count")
        ax.grid(axis="y", linestyle="--", alpha=0.35)
        fig.tight_layout()
        filename = "flags_per_prompt_distribution.png"
        fig.savefig(out_dir / filename, dpi=200, bbox_inches="tight")
        plt.close(fig)
        files.append(filename)

    any_flag = flags_data.get("prompts_with_any_flag", {})
    if any_flag:
        with_flag = int(any_flag.get("count", 0))
        total = int(flags_data.get("n", 0))
        without_flag = max(total - with_flag, 0)

        fig, ax = plt.subplots(figsize=(6.8, 5.2))
        wedges, texts, autotexts = ax.pie(
            [with_flag, without_flag],
            labels=["With Any Flag", "No Flags"],
            autopct="%1.1f%%",
            startangle=90,
            colors=["#f28e2b", "#59a14f"],
            wedgeprops={"edgecolor": "white", "linewidth": 1},
        )
        for t in autotexts:
            t.set_color("white")
            t.set_fontsize(10)
        ax.set_title("Prompts With vs Without Flags")
        filename = "flags_any_vs_none_pie.png"
        fig.savefig(out_dir / filename, dpi=200, bbox_inches="tight")
        plt.close(fig)
        files.append(filename)

    return files


def shorten_combo_label(row: dict[str, Any], axes: list[str], max_len: int = 85) -> str:
    parts = [str(row.get(axis, "")) for axis in axes]
    label = " | ".join(parts)
    if len(label) <= max_len:
        return label
    return label[: max_len - 3] + "..."


def save_top_combinations_plot(report: dict[str, Any], out_dir: Path) -> list[str]:
    files: list[str] = []
    combos = report.get("top_axis_combinations", [])
    axes = report.get("axes", [])
    if not combos or not axes:
        return files

    rows = []
    for row in combos:
        rows.append(
            {
                "combo_label": shorten_combo_label(row, axes),
                "count": row.get("count", 0),
                "percentage": row.get("percentage", 0.0),
            }
        )
    df = pd.DataFrame(rows).sort_values("count", ascending=True)

    fig_height = max(6, 0.42 * len(df) + 2.2)
    fig, ax = plt.subplots(figsize=(14, fig_height))
    bars = ax.barh(df["combo_label"], df["count"], color="#b07aa1")
    ax.set_title("Top Full-Axis Label Combinations")
    ax.set_xlabel("Count")
    ax.set_ylabel("Combination")
    ax.grid(axis="x", linestyle="--", alpha=0.35)

    max_count = max(int(df["count"].max()), 1)
    ax.set_xlim(0, max_count * 1.22)
    for bar, pct in zip(bars, df["percentage"]):
        width = bar.get_width()
        ax.text(
            width + max_count * 0.02,
            bar.get_y() + bar.get_height() / 2,
            f"{pct:.2f}%",
            va="center",
            fontsize=9,
        )

    fig.tight_layout()
    filename = "top_axis_combinations.png"
    fig.savefig(out_dir / filename, dpi=200, bbox_inches="tight")
    plt.close(fig)
    files.append(filename)
    return files


def heatmap_from_pairwise_cells(
    cells: list[dict[str, Any]],
    row_axis: str,
    col_axis: str,
) -> pd.DataFrame:
    df = pd.DataFrame(cells)
    if df.empty:
        return pd.DataFrame()
    pivot = df.pivot_table(
        index=row_axis,
        columns=col_axis,
        values="count",
        aggfunc="sum",
        fill_value=0,
    )
    return pivot


def save_pairwise_heatmaps(report: dict[str, Any], out_dir: Path) -> list[str]:
    files: list[str] = []
    pairwise = report.get("pairwise_crosstabs", {})
    if not pairwise:
        return files

    preferred_pairs = [
        ("1_illocutionary_act", "2_user_goal"),
        ("2_user_goal", "3_topic_domain"),
        ("3_topic_domain", "4_temporal_framing"),
        ("3_topic_domain", "5_self_vs_other_focus"),
        ("6_form_and_register", "7_prompt_complexity"),
    ]

    for axis_a, axis_b in preferred_pairs:
        key = f"{axis_a}__x__{axis_b}"
        alt_key = f"{axis_b}__x__{axis_a}"
        crosstab = pairwise.get(key) or pairwise.get(alt_key)
        if not crosstab:
            continue

        axes = crosstab.get("axes", [])
        cells = crosstab.get("cells", [])
        if len(axes) != 2 or not cells:
            continue

        row_axis, col_axis = axes[0], axes[1]
        pivot = heatmap_from_pairwise_cells(cells, row_axis, col_axis)
        if pivot.empty:
            continue

        fig_w = max(9, 1.15 * len(pivot.columns) + 4.0)
        fig_h = max(6, 0.65 * len(pivot.index) + 2.8)
        fig, ax = plt.subplots(figsize=(fig_w, fig_h))
        sns.heatmap(
            pivot,
            cmap="YlGnBu",
            annot=True,
            fmt="g",
            linewidths=0.5,
            linecolor="white",
            cbar_kws={"label": "Count"},
            ax=ax,
        )
        ax.set_title(
            f"Pairwise Crosstab: {axis_display_name(row_axis)} x {axis_display_name(col_axis)}"
        )
        ax.set_xlabel(axis_display_name(col_axis))
        ax.set_ylabel(axis_display_name(row_axis))
        fig.tight_layout()

        filename = (
            f"pairwise_heatmap_{slugify(row_axis)}__x__{slugify(col_axis)}.png"
        )
        fig.savefig(out_dir / filename, dpi=200, bbox_inches="tight")
        plt.close(fig)
        files.append(filename)

    return files


def build_country_axis_df(country_breakdown: dict[str, Any], axis: str) -> pd.DataFrame:
    rows = []
    for country, payload in country_breakdown.items():
        axis_payload = payload.get("axes", {}).get(axis, {})
        for row in axis_payload.get("distribution", []):
            rows.append(
                {
                    "country": country,
                    "label": row.get("label", ""),
                    "count": row.get("count", 0),
                }
            )
    df = pd.DataFrame(rows)
    return df


def save_country_breakdown_plots(report: dict[str, Any], out_dir: Path) -> list[str]:
    files: list[str] = []
    country_breakdown = report.get("country_breakdown", {})
    if not country_breakdown:
        return files

    target_axes = [
        "2_user_goal",
        "3_topic_domain",
        "7_prompt_complexity",
    ]

    for axis in target_axes:
        df = build_country_axis_df(country_breakdown, axis)
        if df.empty:
            continue

        pivot = df.pivot_table(
            index="country",
            columns="label",
            values="count",
            aggfunc="sum",
            fill_value=0,
        )
        # Keep countries by total descending for readability.
        pivot = pivot.loc[pivot.sum(axis=1).sort_values(ascending=False).index]

        fig_w = max(12, 0.55 * len(pivot.columns) + 6.0)
        fig_h = max(6, 0.7 * len(pivot.index) + 2.8)
        fig, ax = plt.subplots(figsize=(fig_w, fig_h))
        pivot.plot(kind="bar", stacked=True, ax=ax, colormap="tab20")

        ax.set_title(f"Country Breakdown: {axis_display_name(axis)}")
        ax.set_xlabel("Country")
        ax.set_ylabel("Count")
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        ax.legend(
            title="Label",
            bbox_to_anchor=(1.02, 1),
            loc="upper left",
            borderaxespad=0.0,
            fontsize=8,
        )
        fig.tight_layout()

        filename = f"country_breakdown_{slugify(axis)}.png"
        fig.savefig(out_dir / filename, dpi=200, bbox_inches="tight")
        plt.close(fig)
        files.append(filename)

    return files


def write_plot_manifest(out_dir: Path, files: list[str], source_report: str) -> None:
    manifest = {
        "source_report": source_report,
        "n_plots": len(files),
        "plots": sorted(files),
    }
    with (out_dir / "plot_manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate visualization plots from MW distribution analysis JSON."
    )
    parser.add_argument(
        "--analysis-json",
        default=str(EXPERIMENT_DIR / "MW_EligiblePrompts_distribution_analysis.json"),
        help="Input analysis JSON file.",
    )
    parser.add_argument(
        "--output-dir",
        default=str(EXPERIMENT_DIR / "MW_EligiblePrompts_distribution_plots"),
        help="Directory where plots will be saved.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    analysis_path = Path(args.analysis_json)
    out_dir = ensure_output_dir(Path(args.output_dir))

    report = load_json(analysis_path)

    sns.set_theme(style="whitegrid")
    plt.rcParams["figure.facecolor"] = "white"
    plt.rcParams["axes.facecolor"] = "white"

    files: list[str] = []
    files.extend(save_axis_distribution_plots(report, out_dir))
    files.extend(save_flag_plots(report, out_dir))
    files.extend(save_top_combinations_plot(report, out_dir))
    files.extend(save_pairwise_heatmaps(report, out_dir))
    files.extend(save_country_breakdown_plots(report, out_dir))

    write_plot_manifest(out_dir, files, str(analysis_path))

    print(f"Saved {len(files)} plot files in: {out_dir}")
    print(f"Manifest: {out_dir / 'plot_manifest.json'}")


if __name__ == "__main__":
    main()
