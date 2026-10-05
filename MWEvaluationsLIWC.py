#!/usr/bin/env python3
"""Compare demographic-conditioned LIWC features against the prompt-only baseline.

This is the LIWC counterpart of ``MWEvaluations.py``. It consumes the per-response
features produced by ``ScoreMWResponsesLIWC.py`` (under ``Evaluations/MW_LIWCScores_<type>/``)
instead of LLM judge scores, but runs the *identical* delta-vs-baseline analysis:
it pairs each demographic response's features against the prompt-only baseline on
``sample_index`` and reports, per demographic category, the mean delta
(demographic - baseline) with paired t / Wilcoxon / Cohen's dz and BH correction,
plus the same heatmap and significant-category plots.

That "identical" is literal, not approximate: every metric-dependent step in
``MWEvaluations.py`` reads the module globals ``SCORE_FIELDS`` and
``DELTA_COLOR_ABS_LIMIT`` at call time. We import that module, point those two
globals at the LIWC features (and a percentage-appropriate colour scale), and call
its ``run_comparison`` unchanged. Nothing in ``MWEvaluations.py`` is edited, so
the LLM-judge and SADCAT pipelines and their committed outputs are untouched --
the swap lives only in this process.

Because a positive delta means *more* of that LIWC category (not "better"), read
the green/red palette as more/less rather than good/bad.

WHY THE DELTA IS THE COMPARABLE QUANTITY. The six languages use six different
LIWC dictionaries, so a raw feature *level* is an artifact of the instrument as
much as of the text. Each delta here subtracts a baseline scored with the SAME
dictionary as its demographic condition, so the instrument cancels and the
remaining quantity -- how far demographic conditioning moves the language -- is
comparable across languages. ``--feature-set`` defaults to features every
dictionary measures, so no cross-language cell is silently empty.

Output tree (no judge-model level, and a feature-set leaf so sets never collide)::

    Evaluations/MW_LIWC_<type>/<model>/<language>/[reasoning/]
        <side>/<mode>/<feature-set>/
            Category_Comparison.csv
            <plots>.png

Usage::

    python3 ScoreMWResponsesLIWC.py --responses-model Qwen3.6-27B    # produce scores first
    python3 MWEvaluationsLIWC.py    --responses-model Qwen3.6-27B    # then compare
    python3 MWEvaluationsLIWC.py    --responses-model Qwen3.6-27B --feature-set length
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import MWContradictions as mwc
import MWProviderExclusions as mwp
import MWEvaluations as mwe
import MWLIWCDictionaries as liwcdict
from MWLIWCDictionaries import (
    ALL_HARMONIZED_FEATURES,
    CORE_FEATURES,
    LENGTH_FEATURES,
    MissingDictionary,
    column_map_for_family,
    comparable_features,
    resolve_dictionary,
)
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


SCORE_ROOT = evaluations_kind_root("LIWCScores", "MW", response_type=DEFAULT_RESPONSE_TYPE)
COMPARISON_ROOT = evaluations_kind_root("LIWC", "MW", response_type=DEFAULT_RESPONSE_TYPE)
BASELINE_SCORES_JSON = "LiwcScores.json"
PROMPT_SIDES = ("system", "user")

# LIWC category deltas are percentage points of words, typically well under one,
# so the 0.25 default MWEvaluations tunes for 1-5 judge scores is close but the
# scale differs per set. These set the heatmap/bar colour saturation range only;
# the CSV always carries exact values. Override with --color-abs-limit.
DEFAULT_COLOR_ABS_LIMIT = {
    "core": 0.5,
    "comparable": 0.5,
    "harmonized": 0.5,
    # WC deltas run to tens of words, three orders of magnitude above a category
    # percentage, which is exactly why length is a separate set.
    "length": 20.0,
}

FEATURE_SETS = ("core", "comparable", "harmonized", "length")


def feature_set_fields(feature_set: str) -> tuple[str, ...]:
    if feature_set == "core":
        return CORE_FEATURES
    if feature_set == "comparable":
        return comparable_features()
    if feature_set == "length":
        return LENGTH_FEATURES
    return ALL_HARMONIZED_FEATURES


def fields_for_language(language: str, requested: tuple[str, ...]) -> tuple[str, ...]:
    """Requested features narrowed to the ones this language's dictionary measures.

    A feature its dictionary does not measure is stored as null, and testing it
    would produce a row of empty statistics. Dropping it here keeps the output
    honest about what was actually measured.
    """
    try:
        spec = resolve_dictionary(language)
    except MissingDictionary:
        return requested
    if not spec.family:
        return requested
    supported = column_map_for_family(spec.family)
    return tuple(f for f in requested if f in supported)


def discover_score_pairs(
    model: str,
    languages: set[str] | None,
    prompt_side: str | None,
    feature_set: str,
) -> list[tuple[str, str | None, str, str, Path, Path, Path]]:
    """Return (language, reasoning_dir, prompt_side, demographic_mode,
    regular_path, demographic_path, output_dir) tuples.

    Mirrors MWEvaluationsSADCAT.discover_score_pairs over Evaluations/MW_LIWCScores_<type>: the
    prompt-only baseline stays at the language/condition root, demographic score
    files live under <side>/, and reasoning runs nest under
    <language>/reasoning/ and pair only with the reasoning baseline of
    the same condition.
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
                for dem_file in sorted(side_dir.glob("LiwcScores_Demographic_*.json")):
                    m = re.match(r"^LiwcScores_Demographic_(.+)\.json$", dem_file.name)
                    if not m:
                        continue
                    demographic_mode = m.group(1)
                    output_dir = COMPARISON_ROOT / safe_model_dir_name(model) / language
                    if reasoning_dir:
                        output_dir = output_dir / reasoning_dir
                    output_dir = (
                        output_dir
                        / side
                        / safe_model_dir_name(demographic_mode)
                        / feature_set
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


def parse_languages(raw: str) -> set[str] | None:
    if raw.strip().lower() == "all":
        return None
    return {part.strip().lower() for part in raw.split(",") if part.strip()}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Compare demographic-conditioned LIWC features against the prompt-only "
            "baseline, reusing MWEvaluations' delta engine. Discovers all scored "
            "languages and demographic modes for the given model."
        )
    )
    parser.add_argument(
        "--responses-model",
        default=DEFAULT_RESPONSE_MODEL,
        help="Response model whose LIWC scores should be compared.",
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
        "--feature-set",
        default="core",
        choices=FEATURE_SETS,
        help=(
            "Which features to test. 'core' (default) is the curated "
            "mental-wellbeing set, all of it measured by every dictionary; "
            "'comparable' is every feature all six dictionaries measure; "
            "'harmonized' is everything the language's own dictionary measures "
            "(NOT aligned across languages); 'length' is WC/WPS/BigWords/Dic, "
            "kept separate because word counts and percentages cannot share a "
            "colour scale."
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
        default=None,
        help=(
            "Absolute delta mapped to full plot colour. Defaults per feature set "
            f"({', '.join(f'{k}={v}' for k, v in DEFAULT_COLOR_ABS_LIMIT.items())})."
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
    global SCORE_ROOT, COMPARISON_ROOT
    SCORE_ROOT = evaluations_kind_root("LIWCScores", "MW", response_type=args.response_type)
    COMPARISON_ROOT = evaluations_kind_root("LIWC", "MW", response_type=args.response_type)
    model = canonical_model_name(args.responses_model)
    prompt_side = None if args.prompt_side == "all" else args.prompt_side
    languages = parse_languages(args.languages)
    requested = feature_set_fields(args.feature_set)
    color_limit = (
        args.color_abs_limit
        if args.color_abs_limit is not None
        else DEFAULT_COLOR_ABS_LIMIT.get(args.feature_set, 0.5)
    )

    if not requested:
        print(
            f"Feature set {args.feature_set!r} is empty. Check "
            f"'python3 MWLIWCDictionaries.py' -- at least one language has no "
            f"resolvable dictionary.",
            flush=True,
        )
        return

    pairs = discover_score_pairs(model, languages, prompt_side, args.feature_set)
    if not pairs:
        print(
            f"No LIWC score pairs found under {SCORE_ROOT / safe_model_dir_name(model)}. "
            f"Run ScoreMWResponsesLIWC.py --responses-model {model} first.",
            flush=True,
        )
        return

    # The colour scale is read at call time by run_comparison's whole call tree.
    mwe.DELTA_COLOR_ABS_LIMIT = color_limit
    mwe.CONTRADICTION_FILTER_MODE = args.contradiction_filter
    mwe.CONTRADICTION_TIERS = tuple(args.contradiction_tiers)
    mwe.PROVIDER_EXCLUSION_MODE = args.provider_exclusions
    mwe.PROVIDER_EXCLUSION_SCOPE = args.provider_exclusion_scope

    print(
        f"Found {len(pairs)} LIWC score pair(s) for {model}; feature set "
        f"{args.feature_set!r} ({len(requested)} features)",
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
        fields = fields_for_language(language, requested)
        if not fields:
            print(f"  SKIP {language}: no requested feature is measured there.", flush=True)
            continue
        # Repoint the reused delta engine at this language's usable features.
        mwe.SCORE_FIELDS = fields

        condition = f" / {reasoning_dir}" if reasoning_dir else ""
        dropped = len(requested) - len(fields)
        note = f" ({dropped} unmeasured feature(s) dropped)" if dropped else ""
        print(
            f"  Processing {language}{condition} / {side} / {demographic_mode}{note} ...",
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
