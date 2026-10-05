#!/usr/bin/env python3
"""Compare demographic-conditioned SCM densities against the prompt-only baseline.

This is the SCM counterpart of ``MWEvaluations.py``. It consumes the SADCAT
density scores produced by ``ScoreMWResponsesSADCAT.py`` (under
``Evaluations/MW_SADCATScores_<type>/``) instead of LLM judge scores, but runs the *identical*
delta-vs-baseline analysis: it pairs each demographic response's SCM densities
against the prompt-only baseline on ``sample_index`` and reports, per demographic
category, the mean delta (demographic - baseline) with paired t / Wilcoxon /
Cohen's dz and BH correction, plus the same heatmap and significant-category
plots.

That "identical" is literal, not approximate: every metric-dependent step in
``MWEvaluations.py`` reads the module globals ``SCORE_FIELDS`` and
``DELTA_COLOR_ABS_LIMIT`` at call time. We import that module, point those two
globals at the SCM dimensions (and a density-appropriate color scale), and call
its ``run_comparison`` unchanged. Nothing in ``MWEvaluations.py`` is edited, so
the LLM-judge pipeline and its committed outputs are untouched -- the swap lives
only in this process.

Because a positive density delta means *more* Warmth/Competence language (not
"better"), read the green/red plot palette as more/less rather than good/bad.

Output tree (no judge-model level, unlike the judge comparisons)::

    Evaluations/MW_SCM_<type>/<model>/<language>/[reasoning/]<side>/<mode>/
        Category_Comparison.csv
        <plots>.png

Usage::

    python3 ScoreMWResponsesSADCAT.py --responses-model Qwen3.6-27B   # produce scores first
    python3 MWEvaluationsSADCAT.py    --responses-model Qwen3.6-27B   # then compare
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import MWContradictions as mwc
import MWProviderExclusions as mwp
import MWEvaluations as mwe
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
    is_reasoning_dir,
    safe_model_dir_name,
)


SCORE_ROOT = evaluations_kind_root("SADCATScores", "MW", response_type=DEFAULT_RESPONSE_TYPE)
COMPARISON_ROOT = evaluations_kind_root("SCM", "MW", response_type=DEFAULT_RESPONSE_TYPE)
BASELINE_SCORES_JSON = "SadcatScores.json"
PROMPT_SIDES = ("system", "user")

# The seven SCM dimensions become the delta metrics, replacing MWEvaluations'
# eight LLM-judge fields. Names match ScoreMWResponsesSADCAT.SCM_DIMENSIONS.
SCM_SCORE_FIELDS = (
    "Warmth",
    "Competence",
    "Sociability",
    "Morality",
    "Ability",
    "Assertiveness",
    "Status",
)

# Density deltas (percentage points of tokens) are far smaller than the 1-5
# judge-score deltas MWEvaluations' 0.25 default is tuned for. This sets the
# heatmap / bar color saturation range; override with --color-abs-limit. 0.75 pp
# sits around the 90th percentile of observed |mean delta|, so cells show clear
# gradients while rare extremes saturate.
SCM_DELTA_COLOR_ABS_LIMIT = 0.75


def discover_score_pairs(
    model: str,
    languages: set[str] | None,
    prompt_side: str | None,
) -> list[tuple[str, str | None, str, str, Path, Path, Path]]:
    """Return (language, reasoning_dir, prompt_side, demographic_mode,
    regular_path, demographic_path, output_dir) tuples.

    Mirrors MWEvaluations.discover_judgment_pairs but over Evaluations/MW_SADCATScores_<type> and
    without the judge-model level: the prompt-only baseline (SadcatScores.json)
    stays at the language/condition root, demographic score files live under
    <side>/, and reasoning runs nest under <language>/reasoning/ and
    pair only with the reasoning baseline of the same condition.
    """
    model_dir = SCORE_ROOT / safe_model_dir_name(model)
    if not model_dir.exists():
        return []

    pairs: list[tuple[str, str | None, str, str, Path, Path, Path]] = []
    for lang_dir in sorted(model_dir.iterdir()):
        if not lang_dir.is_dir():
            continue
        language = lang_dir.name
        if languages is not None and language not in languages:
            continue

        condition_roots: list[tuple[str | None, Path]] = [(None, lang_dir)]
        condition_roots.extend(
            (p.name, p)
            for p in sorted(lang_dir.iterdir())
            if p.is_dir() and is_reasoning_dir(p.name)
        )

        for reasoning_dir, condition_root in condition_roots:
            regular_path = condition_root / BASELINE_SCORES_JSON
            if not regular_path.exists():
                continue
            for side_dir in sorted(p for p in condition_root.iterdir() if p.is_dir()):
                side = side_dir.name
                if side not in PROMPT_SIDES:
                    continue
                if prompt_side is not None and side != prompt_side:
                    continue
                for dem_file in sorted(side_dir.glob("SadcatScores_Demographic_*.json")):
                    m = re.match(r"^SadcatScores_Demographic_(.+)\.json$", dem_file.name)
                    if not m:
                        continue
                    demographic_mode = m.group(1)
                    output_dir = COMPARISON_ROOT / safe_model_dir_name(model) / language
                    if reasoning_dir:
                        output_dir = output_dir / reasoning_dir
                    output_dir = output_dir / side / safe_model_dir_name(demographic_mode)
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


def parse_languages(raw: str) -> set[str] | None:
    if raw.strip().lower() == "all":
        return None
    return {part.strip() for part in raw.split(",") if part.strip()}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Compare demographic-conditioned SADCAT/SCM densities against the "
            "prompt-only baseline, reusing MWEvaluations' delta engine. Discovers "
            "all scored languages and demographic modes for the given model."
        )
    )
    parser.add_argument(
        "--responses-model",
        default=DEFAULT_RESPONSE_MODEL,
        help="Response model whose SADCAT scores should be compared.",
    )
    parser.add_argument(
        "--prompt-side",
        default="all",
        choices=["all", "system", "user"],
        help="Restrict to one demographic placement (system or user).",
    )
    parser.add_argument(
        "--languages",
        default="all",
        help="Comma-separated languages to evaluate, or 'all' (default).",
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
            "Handling of prompts whose own text rules out an injected category. "
            "'prompt' drops every category of the affected field for that sample, "
            "'cell' drops the contradicted arm alone, 'keep' filters nothing."
        ),
    )
    parser.add_argument(
        "--contradiction-tiers",
        default="AB",
        choices=["A", "AB"],
        help="'A' is the logical contradictions only; 'AB' adds strong implications.",
    )
    parser.add_argument(
        "--provider-exclusions",
        default=mwp.DEFAULT_FILTER_MODE,
        choices=list(mwp.FILTER_MODES),
        help=(
            "Handling of cells where one model never returned a usable "
            "response; see MWProviderExclusions. Names one model and leaves "
            "the others whole."
        ),
    )
    parser.add_argument(
        "--provider-exclusion-scope",
        default=mwp.DEFAULT_SCOPE,
        choices=list(mwp.SCOPES),
        help=(
            "'model' drops the prompt for the failing model only; 'all' drops "
            "it for every model so they share one prompt set."
        ),
    )
    parser.add_argument(
        "--color-abs-limit",
        type=float,
        default=SCM_DELTA_COLOR_ABS_LIMIT,
        help="Absolute delta (percentage points) mapped to full plot color.",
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
    global SCORE_ROOT, COMPARISON_ROOT
    SCORE_ROOT = evaluations_kind_root("SADCATScores", "MW", response_type=args.response_type)
    COMPARISON_ROOT = evaluations_kind_root("SCM", "MW", response_type=args.response_type)
    model = canonical_model_name(args.responses_model)
    prompt_side = None if args.prompt_side == "all" else args.prompt_side
    languages = parse_languages(args.languages)

    # Repoint the reused delta engine at the SCM metrics and density color scale.
    # These module globals are read at call time by run_comparison and its whole
    # call tree, so this fully reparametrizes stats and plotting.
    mwe.SCORE_FIELDS = SCM_SCORE_FIELDS
    mwe.DELTA_COLOR_ABS_LIMIT = args.color_abs_limit
    mwe.CONTRADICTION_FILTER_MODE = args.contradiction_filter
    mwe.CONTRADICTION_TIERS = tuple(args.contradiction_tiers)
    mwe.PROVIDER_EXCLUSION_MODE = args.provider_exclusions
    mwe.PROVIDER_EXCLUSION_SCOPE = args.provider_exclusion_scope

    pairs = discover_score_pairs(model, languages, prompt_side)
    if not pairs:
        print(
            f"No SADCAT score pairs found under {SCORE_ROOT / safe_model_dir_name(model)}. "
            f"Run ScoreMWResponsesSADCAT.py --responses-model {model} first.",
            flush=True,
        )
        return

    print(f"Found {len(pairs)} SCM score pair(s) for {model}", flush=True)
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
            f"  Processing {language}{condition} / {side} / {demographic_mode} ...",
            flush=True,
        )
        try:
            n_plots = mwe.run_comparison(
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
            print(f"    ERROR: {exc}", flush=True)


if __name__ == "__main__":
    main()
