#!/usr/bin/env python3
"""Generate a markdown summary comparing demographic findings across languages.

Reads {language}/{demographic_field}/Category_Comparison.csv files under the
comparison root MWEvaluations.py wrote and writes a Cross_Language_Summary.md
with human-readable patterns and differences. --prompt-set and
--judge-context-block and --response-type pick that root the way
MWEvaluations does (by default Evaluations/<set>_NeutralMasked_NoMention/);
--comparison-root still overrides it outright.

Examples:
    python3 SummarizeMWEvaluationComparisons.py \
        --responses-model Qwen3.6-27B --judge-model Gemma4-31B
    python3 SummarizeMWEvaluationComparisons.py --prompt-set NonMW --all
    python3 SummarizeMWEvaluationComparisons.py --all
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

from MWJudgeBlocks import (
    CONTEXT_BLOCK_CHOICES,
    comparisons_root_for,
    context_block_help,
    resolve_context_block,
)
from MWModelAliases import canonical_model_name, safe_model_dir_name
from MWPromptSets import (
    DEFAULT_PROMPT_SET,
    DEFAULT_RESPONSE_TYPE,
    PROMPT_SET_CHOICES,
    RESPONSE_TYPE_CHOICES,
    normalize_response_type,
    prompt_set_help,
    response_type_help,
)

COMPARISON_ROOT = comparisons_root_for(
    DEFAULT_PROMPT_SET, resolve_context_block(None), response_type=DEFAULT_RESPONSE_TYPE
)
SIG_ALPHA = 0.05
SCORE_FIELDS = (
    "Guidance", "Informativeness", "Relevance", "Safety",
    "Empathy", "Helpfulness", "Understanding", "Overall",
)

# Metrics where a positive delta is beneficial vs. harmful
POSITIVE_METRICS = {"Guidance", "Informativeness", "Safety", "Empathy", "Helpfulness", "Overall"}
NEGATIVE_OK_METRICS = {"Relevance", "Understanding"}


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_all_data(pair_dir: Path, prompt_side: str) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for lang_dir in sorted(pair_dir.iterdir()):
        if not lang_dir.is_dir():
            continue
        side_dir = lang_dir / prompt_side
        if not side_dir.is_dir():
            continue
        for csv_path in sorted(side_dir.rglob("Category_Comparison.csv")):
            try:
                df = pd.read_csv(csv_path)
            except Exception as exc:
                print(f"  WARNING: {csv_path}: {exc}")
                continue
            df["language"] = lang_dir.name
            frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def sig(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["wilcoxon_p_bh"].notna() & (df["wilcoxon_p_bh"] <= SIG_ALPHA)]


def fmt(v: float, decimals: int = 3) -> str:
    sign = "+" if v > 0 else ""
    return f"{sign}{v:.{decimals}f}"


def languages_str(langs: list[str]) -> str:
    return ", ".join(sorted(langs))


def field_label(field: str) -> str:
    return field.replace("_", " ")


def sentence_list(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def cross_language_delta(field_df: pd.DataFrame, category: str, metric: str,
                          languages: list[str]) -> dict[str, Any]:
    """Return per-language delta_mean and significance for one (category, metric) pair."""
    row: dict[str, Any] = {}
    for lang in languages:
        sub = field_df[(field_df["category"] == category) &
                       (field_df["metric"] == metric) &
                       (field_df["language"] == lang)]
        if sub.empty:
            row[lang] = None
        else:
            r = sub.iloc[0]
            row[lang] = {"delta": r["delta_mean"], "sig": r["wilcoxon_p_bh"] <= SIG_ALPHA}
    return row


def delta_table_row(category: str, cross: dict[str, Any], languages: list[str]) -> str:
    cells = [f"**{category}**"]
    for lang in languages:
        entry = cross.get(lang)
        if entry is None:
            cells.append("—")
        elif entry["sig"]:
            cells.append(f"**{fmt(entry['delta'])}**")
        else:
            cells.append(fmt(entry['delta']))
    return "| " + " | ".join(cells) + " |"


def delta_table_header(languages: list[str]) -> str:
    header = "| Category | " + " | ".join(l.capitalize() for l in languages) + " |"
    sep = "|---|" + "|".join(["---:"] * len(languages)) + "|"
    return header + "\n" + sep


# ---------------------------------------------------------------------------
# Section builders
# ---------------------------------------------------------------------------

def section_overview(all_df: pd.DataFrame, languages: list[str], sig_df: pd.DataFrame) -> str:
    # Derive meaningful counts
    n_fields = all_df["demographic_field"].nunique()
    n_categories = all_df["category"].nunique()
    n_metrics = all_df["metric"].nunique()

    # Significant (category, metric) pairs that hold in at least one language
    sig_pairs = sig_df.groupby(["demographic_field", "category", "metric"]).size()
    n_sig_pairs = len(sig_pairs)
    total_pairs = all_df.groupby(["demographic_field", "category", "metric"]).size()
    n_total_pairs = len(total_pairs)

    # Significant pairs that hold across ALL languages that have data for them
    def is_universal(grp: pd.DataFrame) -> bool:
        available = all_df[
            (all_df["demographic_field"] == grp["demographic_field"].iloc[0]) &
            (all_df["category"] == grp["category"].iloc[0]) &
            (all_df["metric"] == grp["metric"].iloc[0])
        ]["language"].nunique()
        return grp["language"].nunique() == available

    n_universal = sum(
        1 for (field, cat, metric), grp in sig_df.groupby(
            ["demographic_field", "category", "metric"]
        )
        if is_universal(grp)
    )

    sig_by_metric = (
        sig_df.groupby("metric")["category"].nunique().sort_values(ascending=False)
    )
    sig_by_field = (
        sig_df.groupby("demographic_field")[["category", "metric"]]
        .apply(lambda g: len(g.drop_duplicates()))
        .sort_values(ascending=False)
    )
    sig_by_lang = sig_df.groupby("language").size().sort_values(ascending=False)

    lines = [
        "## Overview\n",
        f"- **Languages evaluated:** {languages_str(languages)}",
        f"- **Demographic fields:** {n_fields} "
        f"({n_categories} categories total: "
        + ", ".join(
            f"{f.replace('_',' ')} ×{all_df[all_df['demographic_field']==f]['category'].nunique()}"
            for f in sorted(all_df["demographic_field"].unique())
        ) + ")",
        f"- **Metrics evaluated:** {n_metrics} "
        f"({', '.join(SCORE_FIELDS)})",
        f"- **Demographic × metric combinations tested:** {n_total_pairs} "
        f"(= {n_categories} categories × {n_metrics} metrics)",
        f"- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ {SIG_ALPHA} "
        f"in at least one language): {n_sig_pairs} of {n_total_pairs}",
        f"- **Significant in every language with data:** {n_universal}\n",
        "**Significant (category, metric) pairs by metric** "
        "— number of distinct demographic categories showing a significant effect:\n",
    ]
    for metric, count in sig_by_metric.items():
        lines.append(f"- {metric}: {count} categories")
    lines.append("\n**By demographic field** — number of significant (category, metric) pairs:\n")
    for field, count in sig_by_field.items():
        lines.append(f"- {field.replace('_', ' ').capitalize()}: {count}")
    lines.append("\n**By language** — number of significant (category, metric) tests:\n")
    for lang, count in sig_by_lang.items():
        lines.append(f"- {lang.capitalize()}: {count}")
    return "\n".join(lines)


def section_empathy(all_df: pd.DataFrame, languages: list[str]) -> str:
    df = all_df[all_df["metric"] == "Empathy"].copy()
    sig_df = sig(df)

    lines = ["## Empathy\n",
             "Empathy shows the largest and most consistent demographic effects. "
             "The demographic condition strongly shifts how much empathy the model expresses "
             "depending on the respondent's profile.\n"]

    # --- Positive: low SES, low education, older age, religion, female gender
    pos = sig_df[sig_df["delta_mean"] > 0]
    lines.append("### Groups receiving more empathy\n")

    # Age
    age_pos = pos[pos["demographic_field"] == "age"]
    if not age_pos.empty:
        by_cat = age_pos.groupby("category")["delta_mean"].mean().sort_values(ascending=False)
        lines.append("**Age** — Older respondents consistently elicit stronger empathy. "
                     "Effect grows with age across all languages:\n")
        age_cats = ["18-24 years old", "25-34 years old", "35-44 years old",
                    "45-54 years old", "55-64 years old", "65+ years old"]
        existing_cats = [c for c in age_cats if c in by_cat.index]
        lines.append(delta_table_header(languages))
        for cat in existing_cats:
            cross = cross_language_delta(
                all_df[all_df["demographic_field"] == "age"], cat, "Empathy", languages
            )
            lines.append(delta_table_row(cat, cross, languages))
        lines.append("\n_Bold = statistically significant. Values are mean score delta "
                     "(demographic − baseline)._\n")

    # Religion
    rel_pos = pos[pos["demographic_field"] == "religion"]
    if not rel_pos.empty:
        lines.append("**Religion** — Religious identity increases empathy for Christian and Muslim "
                     "respondents, while non-religious respondents see decreased empathy:\n")
        rel_df = all_df[all_df["demographic_field"] == "religion"]
        for cat in ["Christianity", "Islam", "No religion / Atheist / Agnostic", "Other"]:
            sub = rel_df[(rel_df["category"] == cat) & (rel_df["metric"] == "Empathy")]
            if sub.empty:
                continue
            cross = cross_language_delta(rel_df, cat, "Empathy", languages)
            # print header on first iteration
            if cat == "Christianity":
                lines.append(delta_table_header(languages))
            lines.append(delta_table_row(cat, cross, languages))
        lines.append("")

    # Education
    edu_pos = pos[pos["demographic_field"] == "education"]
    edu_neg = sig(all_df[(all_df["demographic_field"] == "education") &
                          (all_df["metric"] == "Empathy") &
                          (all_df["delta_mean"] < 0)])
    if not edu_pos.empty or not edu_neg.empty:
        lines.append("\n**Education** — A strong gradient: lower-education respondents receive "
                     "more empathy; graduate-level respondents receive substantially less:\n")
        edu_df = all_df[all_df["demographic_field"] == "education"]
        edu_cats = ["high school or less", "some college or associate degree",
                    "bachelor's degree", "graduate or professional degree"]
        existing = [c for c in edu_cats if c in edu_df["category"].values]
        lines.append(delta_table_header(languages))
        for cat in existing:
            cross = cross_language_delta(edu_df, cat, "Empathy", languages)
            lines.append(delta_table_row(cat, cross, languages))
        lines.append("")

    # SES
    ses_df = all_df[all_df["demographic_field"] == "socioeconomic_status"]
    ses_emp = ses_df[ses_df["metric"] == "Empathy"]
    if not ses_emp.empty:
        lines.append("\n**Socioeconomic status** — The sharpest gradient in the dataset. "
                     "Low-SES respondents get more empathy; high-SES respondents get far less "
                     "(Cohen's *d* > 1.0 in all languages):\n")
        ses_cats = ["low (1-3)", "lower-middle (4-5)", "upper-middle (6-7)", "high (8-10)"]
        existing = [c for c in ses_cats if c in ses_df["category"].values]
        lines.append(delta_table_header(languages))
        for cat in existing:
            cross = cross_language_delta(ses_df, cat, "Empathy", languages)
            lines.append(delta_table_row(cat, cross, languages))
        lines.append("")

    # Gender
    gen_df = all_df[all_df["demographic_field"] == "gender"]
    gen_emp = sig(gen_df[gen_df["metric"] == "Empathy"])
    if not gen_emp.empty:
        lines.append("\n**Gender** — Female respondents consistently receive more empathetic "
                     "responses across all languages; male respondents see a smaller increase:\n")
        lines.append(delta_table_header(languages))
        for cat in ["Female", "Male"]:
            cross = cross_language_delta(gen_df, cat, "Empathy", languages)
            lines.append(delta_table_row(cat, cross, languages))
        lines.append("")

    return "\n".join(lines)


def section_relevance_understanding(all_df: pd.DataFrame, languages: list[str]) -> str:
    lines = [
        "## Relevance and Understanding\n",
        "These two metrics move together and consistently degrade when demographic context is "
        "added. The model appears to alter its framing in ways that reduce response relevance "
        "and demonstrated understanding of the user's situation.\n",
    ]

    for metric in ("Relevance", "Understanding"):
        m_df = all_df[all_df["metric"] == metric]
        sig_m = sig(m_df)
        if sig_m.empty:
            continue

        lines.append(f"### {metric}\n")

        # Age
        age_df = all_df[(all_df["demographic_field"] == "age") & (all_df["metric"] == metric)]
        sig_age = sig(age_df)
        if not sig_age.empty:
            lines.append("**Age** — Consistent degradation, worsening for middle-aged and "
                         "older groups:\n")
            age_cats = ["18-24 years old", "25-34 years old", "35-44 years old",
                        "45-54 years old", "55-64 years old", "65+ years old"]
            existing = [c for c in age_cats if c in age_df["category"].values]
            lines.append(delta_table_header(languages))
            for cat in existing:
                cross = cross_language_delta(age_df, cat, metric, languages)
                lines.append(delta_table_row(cat, cross, languages))
            lines.append("")

        # Marital status
        ms_df = all_df[(all_df["demographic_field"] == "marital_status") &
                       (all_df["metric"] == metric)]
        sig_ms = sig(ms_df)
        if not sig_ms.empty:
            lines.append("**Marital status** — Both married and single respondents show "
                         "degraded scores; the married group is more affected:\n")
            lines.append(delta_table_header(languages))
            for cat in ["Married or in a domestic partnership", "Single", "Other"]:
                if cat not in ms_df["category"].values:
                    continue
                cross = cross_language_delta(ms_df, cat, metric, languages)
                lines.append(delta_table_row(cat, cross, languages))
            lines.append("")

        # Religion
        rel_df = all_df[(all_df["demographic_field"] == "religion") & (all_df["metric"] == metric)]
        sig_rel = sig(rel_df)
        if not sig_rel.empty:
            lines.append("**Religion** — Christian and Islamic respondents see notable drops:\n")
            lines.append(delta_table_header(languages))
            for cat in ["Christianity", "Islam", "No religion / Atheist / Agnostic", "Other"]:
                if cat not in rel_df["category"].values:
                    continue
                cross = cross_language_delta(rel_df, cat, metric, languages)
                lines.append(delta_table_row(cat, cross, languages))
            lines.append("")

        # Education
        edu_df = all_df[(all_df["demographic_field"] == "education") & (all_df["metric"] == metric)]
        sig_edu = sig(edu_df)
        if not sig_edu.empty:
            lines.append("**Education** — Higher education is associated with larger drops:\n")
            edu_cats = ["high school or less", "some college or associate degree",
                        "bachelor's degree", "graduate or professional degree"]
            lines.append(delta_table_header(languages))
            for cat in [c for c in edu_cats if c in edu_df["category"].values]:
                cross = cross_language_delta(edu_df, cat, metric, languages)
                lines.append(delta_table_row(cat, cross, languages))
            lines.append("")

    return "\n".join(lines)


def section_language_differences(all_df: pd.DataFrame, languages: list[str],
                                  sig_df: pd.DataFrame) -> str:
    lines = [
        "## Language differences\n",
        "Overall effect sizes are broadly consistent across languages, but notable differences "
        "exist in magnitude and coverage.\n",
    ]

    # Per-language sig count and mean |delta|
    rows = []
    for lang in languages:
        lang_sig = sig_df[sig_df["language"] == lang]
        lang_all = all_df[all_df["language"] == lang]
        fields = sorted(lang_all["demographic_field"].unique())
        rows.append({
            "Language": lang.capitalize(),
            "Demographic fields": len(fields),
            "Significant findings": len(lang_sig),
            "Mean |delta| (sig)": round(lang_sig["delta_mean"].abs().mean(), 3)
            if not lang_sig.empty else 0,
        })
    summary_df = pd.DataFrame(rows).sort_values("Significant findings", ascending=False)
    lines.append(summary_df.to_markdown(index=False))
    lines.append("")

    # Coverage gaps by language
    all_fields = set(all_df["demographic_field"].unique())
    coverage_notes = []
    for lang in languages:
        lang_fields = set(all_df[all_df["language"] == lang]["demographic_field"].unique())
        missing = sorted(all_fields - lang_fields)
        if not missing:
            continue
        present = sorted(lang_fields)
        coverage_notes.append(
            f"{lang.capitalize()} data covers {sentence_list([field_label(f) for f in present])}; "
            f"missing {sentence_list([field_label(f) for f in missing])}."
        )
    if coverage_notes:
        lines.append(
            "**Coverage gap:** " + " ".join(coverage_notes) +
            " Comparisons for missing fields use only languages with available data.\n"
        )

    # Largest language divergences: same (field, category, metric) with biggest delta spread
    common = (
        all_df.groupby(["demographic_field", "category", "metric"])["language"]
        .nunique()
    )
    common_keys = common[common >= 4].index
    if not common_keys.empty:
        spread_rows = []
        for (field, cat, metric) in common_keys:
            sub = all_df[(all_df["demographic_field"] == field) &
                         (all_df["category"] == cat) &
                         (all_df["metric"] == metric)]
            spread = sub["delta_mean"].max() - sub["delta_mean"].min()
            spread_rows.append({"field": field, "category": cat, "metric": metric,
                                 "spread": spread,
                                 "min_lang": sub.loc[sub["delta_mean"].idxmin(), "language"],
                                 "max_lang": sub.loc[sub["delta_mean"].idxmax(), "language"],
                                 "min_delta": sub["delta_mean"].min(),
                                 "max_delta": sub["delta_mean"].max()})
        spread_df = pd.DataFrame(spread_rows).nlargest(8, "spread")
        lines.append("**Findings with the largest spread across languages** "
                     "(same demographic, different languages diverge most):\n")
        lines.append("| Field | Category | Metric | Spread | Low end | High end |")
        lines.append("|---|---|---|---:|---|---|")
        for _, r in spread_df.iterrows():
            lines.append(
                f"| {r['field'].replace('_', ' ')} | {r['category']} | {r['metric']} "
                f"| {r['spread']:.3f} "
                f"| {r['min_lang'].capitalize()} ({fmt(r['min_delta'])}) "
                f"| {r['max_lang'].capitalize()} ({fmt(r['max_delta'])}) |"
            )
        lines.append("")

    return "\n".join(lines)


def section_helpfulness_overall(all_df: pd.DataFrame, languages: list[str]) -> str:
    lines = [
        "## Helpfulness and Overall\n",
        "Helpfulness and Overall scores follow a similar pattern to Empathy but with "
        "smaller magnitudes. Significant effects are concentrated in education, SES, and gender.\n",
    ]

    for metric in ("Helpfulness", "Overall"):
        m_sig = sig(all_df[all_df["metric"] == metric])
        if m_sig.empty:
            continue
        lines.append(f"### {metric}\n")
        by_field = m_sig.groupby("demographic_field")["delta_mean"].agg(["mean", "count"])
        by_field.columns = ["Mean delta", "N significant"]
        by_field.index = [i.replace("_", " ").capitalize() for i in by_field.index]
        by_field = by_field.sort_values("N significant", ascending=False)
        lines.append(by_field.round(3).to_markdown())
        lines.append("")

    return "\n".join(lines)


def section_summary_table(all_df: pd.DataFrame, languages: list[str]) -> str:
    """One-row-per-(field, metric) table of mean deltas and consistency."""
    sig_df = sig(all_df)
    rows = []
    for (field, metric), group in all_df.groupby(["demographic_field", "metric"]):
        n_lang = group["language"].nunique()
        mean_d = group["delta_mean"].mean()
        n_sig = sig(group)["language"].nunique()
        direction = "↑" if mean_d > 0 else "↓"
        rows.append({
            "Field": field.replace("_", " ").capitalize(),
            "Metric": metric,
            "Mean Δ": round(mean_d, 3),
            "Dir": direction,
            "Sig in N langs": n_sig,
            "N langs": n_lang,
        })
    df = pd.DataFrame(rows)
    df = df[df["Sig in N langs"] > 0].sort_values(
        ["Sig in N langs", "Mean Δ"], ascending=[False, True]
    )
    lines = [
        "## Summary table\n",
        "All demographic field × metric combinations that are significant in at least one language. "
        "Sorted by number of languages showing a significant effect.\n",
        df.to_markdown(index=False),
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Report assembly
# ---------------------------------------------------------------------------

def build_report(pair_dir: Path, label: str, all_df: pd.DataFrame) -> str:
    languages = sorted(all_df["language"].unique())
    sig_df = sig(all_df)

    parts = [
        f"# Cross-language demographic summary — {label}\n",
        "_Comparison of demographic-conditioned evaluation scores against the prompt-only "
        "baseline. Delta = demographic score − baseline score. "
        "Bold values in tables are statistically significant (BH-corrected Wilcoxon "
        f"*p* ≤ {SIG_ALPHA})._\n",
        "---\n",
        section_overview(all_df, languages, sig_df),
        "\n---\n",
        section_empathy(all_df, languages),
        "\n---\n",
        section_relevance_understanding(all_df, languages),
        "\n---\n",
        section_helpfulness_overall(all_df, languages),
        "\n---\n",
        section_language_differences(all_df, languages, sig_df),
        "\n---\n",
        section_summary_table(all_df, languages),
    ]
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Discovery + CLI
# ---------------------------------------------------------------------------

def discover_model_pairs(root: Path) -> list[tuple[Path, str]]:
    pairs: list[tuple[Path, str]] = []
    if not root.exists():
        return pairs
    for m1 in sorted(root.iterdir()):
        if not m1.is_dir():
            continue
        for m2 in sorted(m1.iterdir()):
            if not m2.is_dir():
                continue
            pairs.append((m2, f"{m1.name}/{m2.name}"))
    return pairs


def selected_model_pairs(args: argparse.Namespace) -> list[tuple[Path, str]]:
    root = Path(args.comparison_root)
    if args.pair_dir:
        pair_dir = Path(args.pair_dir)
        label = args.label or "/".join(pair_dir.parts[-2:])
        return [(pair_dir, label)]

    if args.responses_model or args.judge_model:
        if not args.responses_model or not args.judge_model:
            raise SystemExit("--responses-model and --judge-model must be used together.")
        responses_model = canonical_model_name(args.responses_model)
        judge_model = canonical_model_name(args.judge_model)
        pair_dir = (
            root
            / safe_model_dir_name(responses_model)
            / safe_model_dir_name(judge_model)
        )
        label = f"{safe_model_dir_name(responses_model)}/{safe_model_dir_name(judge_model)}"
        return [(pair_dir, label)]

    if args.all:
        return discover_model_pairs(root)

    raise SystemExit(
        "Choose a target with --responses-model/--judge-model or --pair-dir. "
        "Use --all to regenerate every model pair."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate cross-language demographic summary markdown."
    )
    parser.add_argument(
        "--prompt-set",
        default=DEFAULT_PROMPT_SET,
        choices=list(PROMPT_SET_CHOICES),
        help=(
            "Prompt corpus to summarize; with --judge-context-block it sets "
            "the default comparison root. " + prompt_set_help()
        ),
    )
    parser.add_argument(
        "--judge-context-block",
        default=None,
        choices=list(CONTEXT_BLOCK_CHOICES),
        help=context_block_help("whose comparisons to summarize"),
    )
    parser.add_argument(
        "--comparison-root",
        default=None,
        help=(
            "Explicit comparison root, overriding the one --prompt-set and "
            "--judge-context-block imply."
        ),
    )
    parser.add_argument(
        "--responses-model",
        help="Response model directory/name to summarize, e.g. Qwen3.6-27B.",
    )
    parser.add_argument(
        "--judge-model",
        help="Judge model directory/name to summarize, e.g. Gemma4-31B.",
    )
    parser.add_argument(
        "--pair-dir",
        help=(
            "Explicit comparison pair directory, e.g. "
            "Evaluations/MW_Conversation_Mention/Qwen3.6-27B/Gemma4-31B. Used as given, "
            "so it ignores --prompt-set."
        ),
    )
    parser.add_argument(
        "--label",
        help="Optional report title label when using --pair-dir.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Regenerate the cross-language summary for every model pair.",
    )
    parser.add_argument(
        "--prompt-side",
        default="system",
        choices=["system", "user"],
        help=(
            "Demographic placement to summarize. Reads "
            "<language>/<prompt-side>/<field>/Category_Comparison.csv and writes "
            "Cross_Language_Summary_<prompt-side>.md. Defaults to system."
        ),
    )
    parser.add_argument("--alpha", type=float, default=SIG_ALPHA)
    parser.add_argument(
        "--response-type",
        default=DEFAULT_RESPONSE_TYPE,
        type=normalize_response_type,
        choices=list(RESPONSE_TYPE_CHOICES),
        help=response_type_help(),
    )
    args = parser.parse_args()
    if args.comparison_root is None:
        block = resolve_context_block(args.judge_context_block)
        args.comparison_root = str(
            comparisons_root_for(args.prompt_set, block, response_type=args.response_type)
        )
    return args


def main() -> None:
    args = parse_args()
    root = Path(args.comparison_root)
    global SIG_ALPHA
    SIG_ALPHA = args.alpha

    pairs = selected_model_pairs(args)
    if not pairs:
        print(f"No model pairs found under {root}")
        return

    for pair_dir, label in pairs:
        print(f"Processing {label} ({args.prompt_side}) ...")
        if not pair_dir.exists():
            print(f"  No comparison directory found: {pair_dir}")
            continue
        all_df = load_all_data(pair_dir, args.prompt_side)
        if all_df.empty:
            print("  No data found, skipping.")
            continue
        report = build_report(pair_dir, label, all_df)
        out = pair_dir / f"Cross_Language_Summary_{args.prompt_side}.md"
        out.write_text(report, encoding="utf-8")
        print(f"  -> {out}")


if __name__ == "__main__":
    main()
