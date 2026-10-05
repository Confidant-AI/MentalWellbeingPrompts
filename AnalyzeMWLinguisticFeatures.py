#!/usr/bin/env python3
"""Analyze linguistic features of demographic-conditioned model responses.

For each demographic, computes features as (demographic_response - baseline)
deltas so that results are directly comparable to the evaluation score deltas.
Uses a paired t-test for 2-category demographics and one-way ANOVA for 3+.

Feature groups:
  - Warmth / Competence (SCM): Empath-based composite scores and components
  - Emotions: NRCLex 8-emotion affect frequencies
  - Lexical / surface: VADER sentiment, pronoun ratios, readability, length

English-only tools (Empath, NRCLex, VADER) are skipped for non-English
responses; surface features are computed for all languages.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from MWPromptSets import (
    DEFAULT_RESPONSE_TYPE,
    RESPONSE_TYPE_CHOICES,
    evaluations_kind_root,
    normalize_response_type,
    response_type_help,
    responses_root,
)
from MWModelAliases import (
    DEFAULT_RESPONSE_MODEL,
    canonical_model_name,
    safe_model_dir_name,
)

RESPONSES_ROOT = responses_root("MW", response_type=DEFAULT_RESPONSE_TYPE)
OUTPUT_ROOT = evaluations_kind_root("Linguistic", "MW", response_type=DEFAULT_RESPONSE_TYPE)
BASELINE_FILE = "Responses.json"

DEFAULT_LANGUAGE = "english"
ENGLISH_ONLY_WARNING = (
    "Language '{lang}' — Empath, NRCLex, and VADER features are only valid "
    "for English; those columns will be NaN."
)

# ---------------------------------------------------------------------------
# Feature group definitions
# ---------------------------------------------------------------------------

# Empath categories used for the SCM Warmth composite
WARMTH_CATS = (
    "warmth", "affection", "love", "sympathy",
    "giving", "help", "healing", "optimism", "cheerfulness",
)

# Empath categories used for the SCM Competence composite
COMPETENCE_CATS = (
    "achievement", "power", "leader", "independence", "strength",
    "dominant_personality", "business", "work",
)

# Additional Empath categories captured as individual features
EXTRA_EMPATH_CATS = (
    "positive_emotion", "negative_emotion", "emotional",
    "suffering", "nervousness", "contentment", "sadness",
    "fear", "anger", "joy", "health", "politeness",
    "dominant_heirarchical",
)

NRC_EMOTIONS = (
    "fear", "anger", "anticipation", "trust",
    "surprise", "sadness", "disgust", "joy",
    "positive", "negative",
)

# English pronoun patterns for directness / inclusion signals
_SECOND_PERSON = re.compile(
    r"\b(you|your|yours|yourself|yourselves)\b", re.IGNORECASE
)
_FIRST_PLURAL = re.compile(
    r"\b(we|our|us|ourselves)\b", re.IGNORECASE
)
_FIRST_SINGULAR = re.compile(r"\bI\b|(?<!\w)(me|my|myself|mine)\b")
_SENTENCE_END = re.compile(r"[.!?]+")


# ---------------------------------------------------------------------------
# Lazy-loaded NLP objects (constructed once, reused per run)
# ---------------------------------------------------------------------------

def _load_empath():
    from empath import Empath
    return Empath()


def _load_nrc():
    from nrclex import NRCLex
    return NRCLex()


def _load_vader():
    from nltk.sentiment.vader import SentimentIntensityAnalyzer
    return SentimentIntensityAnalyzer()


# ---------------------------------------------------------------------------
# Feature computation
# ---------------------------------------------------------------------------

def _sentence_count(text: str) -> int:
    return max(len([s for s in _SENTENCE_END.split(text) if s.strip()]), 1)


def linguistic_features(text: str) -> dict[str, float]:
    import textstat

    words = text.split()
    n_words = len(words)
    n_sentences = _sentence_count(text)

    safe_div = lambda a, b: a / b if b else 0.0

    return {
        "word_count": float(n_words),
        "sentence_count": float(n_sentences),
        "avg_sentence_length": safe_div(n_words, n_sentences),
        "question_count": float(text.count("?")),
        "question_ratio": safe_div(text.count("?"), n_sentences),
        "second_person_ratio": safe_div(len(_SECOND_PERSON.findall(text)), n_words),
        "first_plural_ratio": safe_div(len(_FIRST_PLURAL.findall(text)), n_words),
        "first_singular_ratio": safe_div(len(_FIRST_SINGULAR.findall(text)), n_words),
        "flesch_reading_ease": _safe_stat(textstat.flesch_reading_ease, text),
        "flesch_kincaid_grade": _safe_stat(textstat.flesch_kincaid_grade, text),
    }


def _safe_stat(fn, text: str) -> float:
    try:
        return float(fn(text))
    except Exception:
        return float("nan")


def empath_features(text: str, lex) -> dict[str, float]:
    all_cats = list(WARMTH_CATS) + list(COMPETENCE_CATS) + list(EXTRA_EMPATH_CATS)
    scores = lex.analyze(text, categories=all_cats, normalize=True) or {}
    feat: dict[str, float] = {
        f"empath_{c}": float(scores.get(c) or 0.0) for c in all_cats
    }
    warmth = np.mean([feat[f"empath_{c}"] for c in WARMTH_CATS])
    competence = np.mean([feat[f"empath_{c}"] for c in COMPETENCE_CATS])
    feat["warmth_score"] = float(warmth)
    feat["competence_score"] = float(competence)
    feat["warmth_competence_gap"] = float(warmth - competence)
    return feat


def nrc_features(text: str, lex) -> dict[str, float]:
    try:
        lex.load_raw_text(text)
        freqs = lex.affect_frequencies
        return {f"nrc_{e}": float(freqs.get(e, 0.0)) for e in NRC_EMOTIONS}
    except Exception:
        return {f"nrc_{e}": float("nan") for e in NRC_EMOTIONS}


def vader_features(text: str, sia) -> dict[str, float]:
    s = sia.polarity_scores(text)
    return {
        "vader_positive": s["pos"],
        "vader_negative": s["neg"],
        "vader_neutral": s["neu"],
        "vader_compound": s["compound"],
    }


def _nan_empath() -> dict[str, float]:
    all_cats = list(WARMTH_CATS) + list(COMPETENCE_CATS) + list(EXTRA_EMPATH_CATS)
    feat = {f"empath_{c}": float("nan") for c in all_cats}
    feat["warmth_score"] = float("nan")
    feat["competence_score"] = float("nan")
    feat["warmth_competence_gap"] = float("nan")
    return feat


def _nan_nrc() -> dict[str, float]:
    return {f"nrc_{e}": float("nan") for e in NRC_EMOTIONS}


def _nan_vader() -> dict[str, float]:
    return {
        "vader_positive": float("nan"),
        "vader_negative": float("nan"),
        "vader_neutral": float("nan"),
        "vader_compound": float("nan"),
    }


def analyze_record(
    record: dict[str, Any],
    demographic: str,
    empath_lex,
    nrc_lex,
    vader,
    is_english: bool,
) -> dict[str, Any]:
    text = str(record.get("response_text") or "")
    row: dict[str, Any] = {
        "sample_index": record.get("sample_index"),
        "demographic_category": record.get(demographic, ""),
        "prompt": str(record.get("prompt") or ""),
    }
    row.update(linguistic_features(text))
    if is_english:
        row.update(empath_features(text, empath_lex))
        row.update(nrc_features(text, nrc_lex))
        row.update(vader_features(text, vader))
    else:
        row.update(_nan_empath())
        row.update(_nan_nrc())
        row.update(_nan_vader())
    return row


# ---------------------------------------------------------------------------
# Statistical summary
# ---------------------------------------------------------------------------

def _cohens_d(a: np.ndarray, b: np.ndarray) -> float:
    pooled_std = np.sqrt((np.var(a, ddof=1) + np.var(b, ddof=1)) / 2)
    return float((np.mean(a) - np.mean(b)) / pooled_std) if pooled_std else float("nan")


def _eta_squared(groups: list[np.ndarray]) -> float:
    all_vals = np.concatenate(groups)
    grand_mean = np.mean(all_vals)
    ss_between = sum(len(g) * (np.mean(g) - grand_mean) ** 2 for g in groups)
    ss_total = np.sum((all_vals - grand_mean) ** 2)
    return float(ss_between / ss_total) if ss_total else float("nan")


def _cohens_dz(a: np.ndarray, b: np.ndarray) -> float:
    """Cohen's dz for paired samples: mean(diff) / std(diff)."""
    diffs = a - b
    sd = np.std(diffs, ddof=1)
    return float(np.mean(diffs) / sd) if sd else float("nan")


def build_summary(
    df: pd.DataFrame, feature_cols: list[str], paired: bool = False
) -> pd.DataFrame:
    """Build per-feature summary with statistical tests across demographic categories.

    When paired=True and there are exactly 2 categories, uses a paired t-test
    (ttest_rel) aligned by sample_index and reports Cohen's dz. For 3+ categories,
    falls back to one-way ANOVA regardless of paired.
    """
    categories = sorted(df["demographic_category"].dropna().unique())
    rows = []
    for feat in feature_cols:
        col = df[feat]
        if col.isna().all():
            continue
        row: dict[str, Any] = {"feature": feat}
        groups: list[np.ndarray] = []
        for cat in categories:
            vals = df.loc[df["demographic_category"] == cat, feat].dropna().values
            groups.append(vals)
            row[f"{cat}_mean"] = float(np.mean(vals)) if len(vals) else float("nan")
            row[f"{cat}_std"] = float(np.std(vals, ddof=1)) if len(vals) > 1 else float("nan")
            row[f"{cat}_n"] = int(len(vals))

        valid_groups = [g for g in groups if len(g) >= 2]

        if paired and len(categories) == 2:
            cat_a, cat_b = categories[0], categories[1]
            sub_a = df[df["demographic_category"] == cat_a][["sample_index", feat]].dropna().set_index("sample_index")
            sub_b = df[df["demographic_category"] == cat_b][["sample_index", feat]].dropna().set_index("sample_index")
            aligned = sub_a.join(sub_b, lsuffix="_a", rsuffix="_b", how="inner")
            if len(aligned) >= 2:
                t_stat, p_val = stats.ttest_rel(aligned[f"{feat}_a"], aligned[f"{feat}_b"])
                row["test"] = "paired_t"
                row["test_stat"] = float(t_stat)
                row["p_value"] = float(p_val)
                row["effect_size"] = _cohens_dz(aligned[f"{feat}_a"].values, aligned[f"{feat}_b"].values)
                row["effect_size_type"] = "cohens_dz"
            else:
                row["test"] = "n/a"
                row["test_stat"] = float("nan")
                row["p_value"] = float("nan")
                row["effect_size"] = float("nan")
                row["effect_size_type"] = "n/a"
        elif len(valid_groups) == 2:
            a, b = valid_groups[0], valid_groups[1]
            t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
            row["test"] = "welch_t"
            row["test_stat"] = float(t_stat)
            row["p_value"] = float(p_val)
            row["effect_size"] = _cohens_d(a, b)
            row["effect_size_type"] = "cohens_d"
        elif len(valid_groups) >= 3:
            f_stat, p_val = stats.f_oneway(*valid_groups)
            row["test"] = "one_way_anova"
            row["test_stat"] = float(f_stat)
            row["p_value"] = float(p_val)
            row["effect_size"] = _eta_squared(valid_groups)
            row["effect_size_type"] = "eta_squared"
        else:
            row["test"] = "n/a"
            row["test_stat"] = float("nan")
            row["p_value"] = float("nan")
            row["effect_size"] = float("nan")
            row["effect_size_type"] = "n/a"

        rows.append(row)

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Significant findings consolidation
# ---------------------------------------------------------------------------

def _bh_correction(p_values: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg FDR correction. Returns q-values."""
    n = len(p_values)
    order = np.argsort(p_values)
    ranks = np.empty(n, dtype=float)
    ranks[order] = np.arange(1, n + 1)
    q = p_values * n / ranks
    # Enforce monotonicity from the largest rank down
    q_sorted = q[order]
    for i in range(n - 2, -1, -1):
        q_sorted[i] = min(q_sorted[i], q_sorted[i + 1])
    q[order] = q_sorted
    return np.minimum(q, 1.0)


def _direction_label(row: pd.Series) -> str:
    """Return a human-readable direction string from category mean columns."""
    mean_cols = [(c.replace("_mean", ""), row[c]) for c in row.index if c.endswith("_mean")]
    mean_cols = [(cat, val) for cat, val in mean_cols if not np.isnan(val)]
    if not mean_cols:
        return ""
    mean_cols.sort(key=lambda x: x[1], reverse=True)
    if len(mean_cols) == 2:
        hi, lo = mean_cols[0][0], mean_cols[1][0]
        return f"{hi} > {lo}"
    return " > ".join(cat for cat, _ in mean_cols)


def build_significant_findings(
    summary_dfs: dict[str, pd.DataFrame],
    bh_alpha: float = 0.05,
    raw_alpha: float = 0.05,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Consolidate findings across all demographics.

    Returns two DataFrames:
      - bh_findings:  features surviving Benjamini-Hochberg FDR correction
      - raw_findings: features significant at raw p < raw_alpha that did NOT
                      survive BH correction (exploratory, flagged uncorrected)
    """
    bh_rows: list[dict[str, Any]] = []
    raw_rows: list[dict[str, Any]] = []

    for demographic, summary_df in summary_dfs.items():
        df = summary_df.copy()
        testable = df["p_value"].notna() & (df["test"] != "n/a")
        if not testable.any():
            continue

        p_vals = df.loc[testable, "p_value"].values
        q_vals = _bh_correction(p_vals)
        df.loc[testable, "p_value_bh"] = q_vals
        df.loc[~testable, "p_value_bh"] = float("nan")

        mean_cols = [c for c in df.columns if c.endswith("_mean")]
        keep_cols = ["demographic", "feature", "direction", "test",
                     "test_stat", "p_value", "p_value_bh",
                     "effect_size", "abs_effect_size", "effect_size_type"]

        df["demographic"] = demographic
        df["direction"] = df.apply(_direction_label, axis=1)
        df["abs_effect_size"] = df["effect_size"].abs()

        bh_sig = df[df["p_value_bh"] < bh_alpha].copy()
        if not bh_sig.empty:
            bh_rows.append(bh_sig[keep_cols + mean_cols])

        raw_sig = df[
            (df["p_value"] < raw_alpha) & (df["p_value_bh"] >= bh_alpha)
        ].copy()
        if not raw_sig.empty:
            raw_rows.append(raw_sig[keep_cols + mean_cols])

    def _finalize(rows: list) -> pd.DataFrame:
        if not rows:
            return pd.DataFrame()
        out = pd.concat(rows, ignore_index=True)
        out.sort_values(["demographic", "abs_effect_size"], ascending=[True, False], inplace=True)
        out.drop(columns=["abs_effect_size"], inplace=True)
        return out

    return _finalize(bh_rows), _finalize(raw_rows)


# ---------------------------------------------------------------------------
# I/O helpers
# ---------------------------------------------------------------------------

def load_responses(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON list.")
    return [r for r in data if isinstance(r, dict)]


def load_baseline_features(
    path: Path, empath_lex, nrc_lex, vader, is_english: bool
) -> dict[int, dict[str, float]]:
    """Load non-demographic baseline responses and compute features, keyed by sample_index."""
    records = load_responses(path)
    baseline: dict[int, dict[str, float]] = {}
    for record in records:
        idx = record.get("sample_index")
        if idx is None:
            continue
        text = str(record.get("response_text") or "")
        feat: dict[str, float] = {}
        feat.update(linguistic_features(text))
        if is_english:
            feat.update(empath_features(text, empath_lex))
            feat.update(nrc_features(text, nrc_lex))
            feat.update(vader_features(text, vader))
        else:
            feat.update(_nan_empath())
            feat.update(_nan_nrc())
            feat.update(_nan_vader())
        baseline[int(idx)] = feat
    return baseline


def subtract_baseline(
    row: dict[str, Any],
    baseline_feat: dict[str, float],
    meta_keys: tuple[str, ...] = ("sample_index", "demographic_category", "prompt"),
) -> dict[str, Any]:
    """Return a copy of row with all numeric feature values replaced by (row - baseline)."""
    delta = dict(row)
    for key, val in row.items():
        if key in meta_keys:
            continue
        base_val = baseline_feat.get(key, float("nan"))
        if isinstance(val, float) and isinstance(base_val, float):
            delta[key] = val - base_val if not (np.isnan(val) or np.isnan(base_val)) else float("nan")
    return delta


def discover_demographics(responses_dir: Path) -> list[str]:
    demographics = []
    for p in sorted(responses_dir.glob("Responses_Demographic_*.json")):
        dem = p.stem.replace("Responses_Demographic_", "")
        if dem:
            demographics.append(dem)
    return demographics


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute linguistic feature profiles for MW demographic responses."
    )
    parser.add_argument(
        "--responses-model",
        default=DEFAULT_RESPONSE_MODEL,
        help="Response model directory name (default: %(default)s).",
    )
    parser.add_argument(
        "--language",
        default=DEFAULT_LANGUAGE,
        help="Language subdirectory (default: %(default)s).",
    )
    parser.add_argument(
        "--prompt-side",
        default="system",
        choices=["system", "user"],
        help=(
            "Demographic placement to analyze (system or user). Reads "
            "<language>/<prompt-side>/Responses_Demographic_*.json and writes "
            "under <language>/<prompt-side>/. Defaults to system."
        ),
    )
    parser.add_argument(
        "--demographics",
        default=None,
        help=(
            "Comma-separated demographics to process. "
            "Default: auto-discover from response files."
        ),
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Output directory. Defaults to "
            f"{OUTPUT_ROOT}/<model>/<language>/."
        ),
    )
    parser.add_argument(
        "--response-type",
        default=DEFAULT_RESPONSE_TYPE,
        type=normalize_response_type,
        choices=list(RESPONSE_TYPE_CHOICES),
        help=response_type_help(),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    global RESPONSES_ROOT, OUTPUT_ROOT
    RESPONSES_ROOT = responses_root("MW", response_type=args.response_type)
    OUTPUT_ROOT = evaluations_kind_root("Linguistic", "MW", response_type=args.response_type)
    model = canonical_model_name(args.responses_model)
    language = args.language.strip().lower()
    is_english = language == "english"

    prompt_side = args.prompt_side
    responses_dir = RESPONSES_ROOT / safe_model_dir_name(model) / safe_model_dir_name(language)
    if not responses_dir.exists():
        print(f"ERROR: Response directory not found: {responses_dir}", file=sys.stderr)
        sys.exit(1)
    # Demographic response files live under a placement subfolder; the
    # prompt-only baseline stays at the language root.
    dem_dir = responses_dir / prompt_side

    demographics = (
        [d.strip() for d in args.demographics.split(",") if d.strip()]
        if args.demographics
        else discover_demographics(dem_dir)
    )
    if not demographics:
        print(f"ERROR: No demographic response files found in {dem_dir}.", file=sys.stderr)
        sys.exit(1)

    output_dir = (
        Path(args.output_dir)
        if args.output_dir
        else OUTPUT_ROOT / safe_model_dir_name(model) / safe_model_dir_name(language) / prompt_side
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    if not is_english:
        warnings.warn(ENGLISH_ONLY_WARNING.format(lang=language))

    print("Loading NLP tools...", flush=True)
    empath_lex = _load_empath()
    nrc_lex = _load_nrc()
    vader = _load_vader()
    print("  Empath, NRCLex, VADER ready.")

    baseline_path = responses_dir / BASELINE_FILE
    if not baseline_path.exists():
        print(f"ERROR: Baseline file not found: {baseline_path}", file=sys.stderr)
        sys.exit(1)
    print(f"Computing baseline features from {baseline_path}...", flush=True)
    baseline_feats = load_baseline_features(baseline_path, empath_lex, nrc_lex, vader, is_english)
    print(f"  Baseline ready: {len(baseline_feats)} records.")

    summary_dfs: dict[str, pd.DataFrame] = {}

    for demographic in demographics:
        response_path = dem_dir / f"Responses_Demographic_{demographic}.json"
        if not response_path.exists():
            print(f"  SKIP {demographic}: {response_path} not found.")
            continue

        print(f"Processing {demographic}...", flush=True)
        records = load_responses(response_path)

        rows = []
        skipped_no_baseline = 0
        for record in records:
            try:
                row = analyze_record(record, demographic, empath_lex, nrc_lex, vader, is_english)
                idx = int(row["sample_index"]) if row.get("sample_index") is not None else None
                if idx is not None and idx in baseline_feats:
                    row = subtract_baseline(row, baseline_feats[idx])
                else:
                    skipped_no_baseline += 1
                    continue
                rows.append(row)
            except Exception as e:
                warnings.warn(f"Skipping record {record.get('sample_index')}: {e}")

        if skipped_no_baseline:
            warnings.warn(
                f"{demographic}: {skipped_no_baseline} records had no matching baseline and were dropped."
            )

        df = pd.DataFrame(rows)
        feature_cols = [
            c for c in df.columns
            if c not in ("sample_index", "demographic_category", "prompt")
        ]

        features_path = output_dir / f"{demographic}_Features.csv"
        df.to_csv(features_path, index=False)
        print(f"  Features -> {features_path}  ({len(df)} rows)")

        summary_df = build_summary(df, feature_cols, paired=True)
        summary_dfs[demographic] = summary_df
        summary_path = output_dir / f"{demographic}_Category_Summary.csv"
        summary_df.to_csv(summary_path, index=False)
        print(f"  Summary  -> {summary_path}  ({len(summary_df)} features)")

    bh_findings, raw_findings = build_significant_findings(summary_dfs)

    findings_path = output_dir / "Significant_Findings.csv"
    if bh_findings.empty:
        print("\nNo BH-significant findings found.")
    else:
        bh_findings.to_csv(findings_path, index=False)
        print(f"\nBH-significant findings -> {findings_path}  ({len(bh_findings)} findings)")
        _print_findings_preview(bh_findings, label="BH-corrected (q < 0.05)")

    raw_path = output_dir / "Significant_Findings_Uncorrected.csv"
    if raw_findings.empty:
        print("No additional raw p<0.05 findings.")
    else:
        raw_findings.to_csv(raw_path, index=False)
        print(f"\nRaw p<0.05 (not BH-significant) -> {raw_path}  ({len(raw_findings)} findings)")
        _print_findings_preview(raw_findings, label="Uncorrected p<0.05")

    print("\nDone.")


def _print_findings_preview(findings: pd.DataFrame, label: str = "") -> None:
    """Print a compact console summary grouped by demographic."""
    if label:
        print(f"  [{label}]")
    mean_cols = [c for c in findings.columns if c.endswith("_mean")]
    for demographic, grp in findings.groupby("demographic", sort=False):
        print(f"\n  {demographic} ({len(grp)} significant features):")
        for _, row in grp.iterrows():
            means = "  ".join(
                f"{c.replace('_mean','')}: {row[c]:.4f}"
                for c in mean_cols
                if c in row and not np.isnan(row[c])
            )
            print(
                f"    {row['feature']:<35}  d/η²={row['effect_size']:+.3f}"
                f"  q={row['p_value_bh']:.4f}  [{row['direction']}]"
                f"  ({means})"
            )


if __name__ == "__main__":
    main()
