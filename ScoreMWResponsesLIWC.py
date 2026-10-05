#!/usr/bin/env python3
"""Score MW responses with LIWC, via pyliwc and the local LIWC-22 installation.

This is the LIWC analog of ``ScoreMWResponsesSADCAT.py``. Instead of an LLM judge
or the SCM dictionaries, it runs each response through the LIWC-22 engine with
the dictionary registered for that response's language, and records per response
a set of canonical LIWC features. Those features become the per-response metrics
that ``MWEvaluationsLIWC.py`` compares demographic-vs-baseline, reusing the exact
delta logic ``MWEvaluations.py`` applies to judge scores.

Cross-language comparability is the whole difficulty, and it is handled in
``MWLIWCDictionaries.py``: the six languages use four different LIWC dictionaries
whose column names disagree (``tone_pos`` / ``posemo`` / ``EmoPos``), so every
output column is renamed to a canonical feature before it is stored. A feature
the language's dictionary does not measure is written as null, never as zero --
absent and zero mean very different things here.

Output mirrors the SADCAT layout::

    Evaluations/MW_LIWCScores_<type>/<model>/<language>/[reasoning/]LiwcScores.json
    Evaluations/MW_LIWCScores_<type>/<model>/<language>/[reasoning/]<side>/
        LiwcScores_Demographic_<mode>.json

Each record carries the identity fields the delta engine pairs on, LIWC's own
``WC``/``Dic`` quality signals, and the canonical features.

REQUIREMENTS -- LIWC-22 must be installed and licensed on this machine, and its
CLI reachable (``LIWC-22-cli`` on PATH, or ``--liwc-cli``). English, German and
Spanish use dictionaries bundled with LIWC-22; French, Italian and Dutch are
placeholders until a licensed .dicx is configured (see ``--list-dictionaries``).

Usage::

    python3 ScoreMWResponsesLIWC.py --list-dictionaries
    python3 ScoreMWResponsesLIWC.py --responses-model Qwen3.6-27B
    python3 ScoreMWResponsesLIWC.py --responses-model Gemma4-26B --languages all
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import pandas as pd

import MWLIWCDictionaries as liwcdict
from MWLIWCDictionaries import (
    ALL_HARMONIZED_FEATURES,
    CORE_FEATURES,
    DictionarySpec,
    MissingDictionary,
    NON_FEATURE_COLUMNS,
    column_map_for_family,
    comparable_features,
    detect_family,
    fold_column,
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


RESPONSE_ROOT = responses_root("MW", response_type=DEFAULT_RESPONSE_TYPE)
SCORE_ROOT = evaluations_kind_root("LIWCScores", "MW", response_type=DEFAULT_RESPONSE_TYPE)
RESPONSES_JSON = "Responses.json"
BASELINE_SCORES_JSON = "LiwcScores.json"
PROMPT_SIDES = ("system", "user")
DEFAULT_LIWC_CLI = "LIWC-22-cli"

# Identity/metadata copied verbatim from each response record so the reused
# pairing (MWEvaluations.prepare_paired_frame) works unchanged. Same split as
# ScoreMWResponsesSADCAT: the baseline keeps the prompt text, demographic rows
# keep their category assignments.
BASELINE_IDENTITY_FIELDS = (
    "sample_index",
    "record_key",
    "prompt",
    "language",
    "response_status",
)
DEMOGRAPHIC_IDENTITY_FIELDS = (
    "sample_index",
    "record_key",
    "language",
    "response_status",
)
DEMOGRAPHIC_META_FIELDS = (
    "demographic_mode",
    "demographic_combination_id",
    "demographic_combination_key",
    "demographic_category_strategy",
    "demographic_min_samples",
)
DEMOGRAPHIC_CATEGORY_FIELDS = (
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)

FEATURE_SETS = ("core", "comparable", "harmonized", "all")


# ---------------------------------------------------------------------------
# LIWC execution
# ---------------------------------------------------------------------------


class LiwcScorer:
    """Batch LIWC scoring for one language's dictionary.

    Wraps pyliwc's ``analyze_df``, which shells out to the LIWC-22 CLI once per
    batch. Two behaviors of that CLI are worked around here:

    * whitespace-only texts are silently DROPPED from the output, so rows are
      realigned by explicit key and missing ones are reported rather than
      positionally shifted onto the wrong response;
    * an unreadable dictionary makes the CLI exit without writing output, which
      surfaces as a confusing read error, so the dictionary is probed once first.
    """

    def __init__(
        self,
        spec: DictionarySpec,
        liwc_cli_path: str,
        threads: int | None = None,
        verbose: bool = False,
    ) -> None:
        try:
            from pyliwc import Liwc
        except ImportError as exc:  # pragma: no cover - environment issue
            raise RuntimeError(
                "pyliwc is not installed. Install it with: python3 -m pip install pyliwc"
            ) from exc
        self.spec = spec
        self.liwc = Liwc(liwc_cli_path=liwc_cli_path, threads=threads, verbose=verbose)
        self.family: str | None = spec.family
        self.column_map: dict[str, str] | None = None
        self.native_columns: list[str] | None = None

    def probe(self) -> None:
        """Run one throwaway text to validate the dictionary and fix the family."""
        probe = pd.Series(["the quick brown fox is happy today"], index=["probe"])
        try:
            out = self.liwc.analyze_df(probe, liwc_dict=self.spec.argument)
        except Exception as exc:
            raise RuntimeError(
                f"LIWC failed for language {self.spec.language!r} with dictionary "
                f"{self.spec.argument!r}: {exc}\n"
                f"  Check that LIWC-22 is installed and licensed, and that the "
                f"dictionary name/path is valid."
            ) from exc
        columns = [str(c) for c in out.columns if c not in NON_FEATURE_COLUMNS]
        self.native_columns = columns
        detected = detect_family(columns)
        if self.family is None:
            if detected is None:
                raise RuntimeError(
                    f"Could not recognize the column vocabulary of dictionary "
                    f"{self.spec.argument!r} for {self.spec.language!r}.\n"
                    f"  Declare it in LIWC/dictionaries.json as languages."
                    f"{self.spec.language}.family, using one of: "
                    f"{', '.join(liwcdict.FAMILIES)}.\n"
                    f"  Observed columns: {', '.join(columns[:15])} ..."
                )
            self.family = detected
        elif detected is not None and detected != self.family:
            print(
                f"  WARNING: {self.spec.language} dictionary declares family "
                f"{self.family!r} but its columns look like {detected!r}; "
                f"using the declared family.",
                flush=True,
            )
        self.column_map = column_map_for_family(self.family)

    def score(self, texts: dict[str, str]) -> tuple[pd.DataFrame, list[str]]:
        """Score {key: text}; return (frame indexed by key, keys LIWC dropped)."""
        if self.column_map is None:
            self.probe()
        series = pd.Series(texts, name="text")
        # A whitespace-only body is dropped by the CLI but an empty one is not,
        # so normalize before the call and keep every key in the output.
        series = series.map(lambda v: v if isinstance(v, str) and v.strip() else "")
        out = self.liwc.analyze_df(series, liwc_dict=self.spec.argument)
        # French category names carry accents; the schema stores them folded.
        out.columns = [fold_column(c) for c in out.columns]
        out.index = out.index.astype(str)
        dropped = [k for k in series.index if k not in out.index]
        return out.reindex([k for k in series.index if k in out.index]), dropped


def canonical_frame(
    raw: pd.DataFrame,
    column_map: dict[str, str],
    features: tuple[str, ...],
    keep_native: bool,
) -> pd.DataFrame:
    """Rename LIWC's native columns to canonical feature names.

    Features the dictionary does not measure are added as all-NaN columns, which
    serialize to null. Zero would read as "measured, none found" and would drag
    every cross-language mean toward zero.
    """
    frame = pd.DataFrame(index=raw.index)
    for feature in features:
        native = column_map.get(feature)
        if native is not None and native in raw.columns:
            frame[feature] = pd.to_numeric(raw[native], errors="coerce")
        else:
            frame[feature] = pd.NA
    if keep_native:
        mapped = {column_map[f] for f in features if f in column_map}
        for column in raw.columns:
            if column in NON_FEATURE_COLUMNS or column in mapped:
                continue
            frame[f"native_{column}"] = pd.to_numeric(raw[column], errors="coerce")
    return frame


def selected_features(feature_set: str) -> tuple[str, ...]:
    """Canonical features to store for one file.

    ``comparable`` is deliberately the intersection over ALL experiment languages
    rather than over the languages in this run, so scoring one language today and
    another tomorrow still yields the same columns.
    """
    if feature_set == "core":
        return CORE_FEATURES
    if feature_set == "comparable":
        return comparable_features()
    return ALL_HARMONIZED_FEATURES


def json_value(value: Any) -> Any:
    if value is None or value is pd.NA:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    try:
        as_float = float(value)
    except (TypeError, ValueError):
        return value
    if math.isnan(as_float):
        return None
    return round(as_float, 6)


# ---------------------------------------------------------------------------
# Scoring one response file
# ---------------------------------------------------------------------------


def build_score_record(
    response: dict[str, Any],
    features: dict[str, Any],
    *,
    is_baseline: bool,
) -> dict[str, Any]:
    identity = BASELINE_IDENTITY_FIELDS if is_baseline else DEMOGRAPHIC_IDENTITY_FIELDS
    record: dict[str, Any] = {f: response[f] for f in identity if f in response}
    if not is_baseline:
        for field in DEMOGRAPHIC_META_FIELDS:
            if field in response:
                record[field] = response[field]
        for field in DEMOGRAPHIC_CATEGORY_FIELDS:
            if field in response:
                record[field] = response[field]
    record.update(features)
    return record


def score_response_file(
    scorer: LiwcScorer,
    input_path: Path,
    output_path: Path,
    *,
    is_baseline: bool,
    feature_set: str,
    overwrite: bool,
) -> tuple[str, int, int]:
    """Return (status, n_records_written, n_dropped_by_liwc)."""
    if output_path.exists() and not overwrite:
        return "skip", 0, 0
    with input_path.open("r", encoding="utf-8") as f:
        responses = json.load(f)
    if not isinstance(responses, list):
        raise ValueError(f"{input_path} must contain a JSON list.")
    if not responses:
        return "empty", 0, 0

    # Positional keys, so pairing never depends on record_key being unique in a
    # file that happens to repeat one.
    keys = [f"row{i}" for i in range(len(responses))]
    texts = {
        key: (r.get("response_text") or "") if isinstance(r.get("response_text"), str) else ""
        for key, r in zip(keys, responses)
    }

    raw, dropped = scorer.score(texts)
    assert scorer.column_map is not None
    features = selected_features(feature_set)
    frame = canonical_frame(
        raw, scorer.column_map, features, keep_native=(feature_set == "all")
    )
    rows = {key: frame.loc[key].to_dict() for key in frame.index}

    records = []
    for key, response in zip(keys, responses):
        values = rows.get(key)
        if values is None:
            # LIWC returned nothing for this text; store nulls so the record still
            # exists and the pairing step reports it as unusable rather than absent.
            values = {c: None for c in frame.columns}
        records.append(
            build_score_record(
                response,
                {name: json_value(v) for name, v in values.items()},
                is_baseline=is_baseline,
            )
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    return "wrote", len(records), len(dropped)


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------


def discover_response_files(
    model: str,
    languages: set[str] | None,
    prompt_side: str | None,
) -> list[tuple[str, Path, Path, bool]]:
    """Return (language, input_path, output_path, is_baseline) tasks for a model.

    Mirrors ScoreMWResponsesSADCAT.discover_response_files: the prompt-only
    baseline lives at the language root and is shared; demographic files live
    under <side>/; reasoning runs mirror the layout one level down under
    reasoning/ and are scored into their own subtree.
    """
    model_dir = RESPONSE_ROOT / safe_model_dir_name(model)
    if not model_dir.exists():
        return []

    tasks: list[tuple[str, Path, Path, bool]] = []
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
            out_root = SCORE_ROOT / safe_model_dir_name(model) / language
            if reasoning_dir:
                out_root = out_root / reasoning_dir

            baseline_in = condition_root / RESPONSES_JSON
            if baseline_in.exists():
                tasks.append((language, baseline_in, out_root / BASELINE_SCORES_JSON, True))

            for side_dir in sorted(p for p in condition_root.iterdir() if p.is_dir()):
                side = side_dir.name
                if side not in PROMPT_SIDES:
                    continue
                if prompt_side is not None and side != prompt_side:
                    continue
                for dem_in in sorted(side_dir.glob("Responses_Demographic_*.json")):
                    m = re.match(r"^Responses_Demographic_(.+)\.json$", dem_in.name)
                    if not m:
                        continue
                    mode = m.group(1)
                    out_path = out_root / side / f"LiwcScores_Demographic_{mode}.json"
                    tasks.append((language, dem_in, out_path, False))
    return tasks


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_languages(raw: str) -> set[str] | None:
    if raw.strip().lower() == "all":
        return None
    return {part.strip().lower() for part in raw.split(",") if part.strip()}


def parse_dictionary_overrides(raw: list[str]) -> dict[str, str]:
    overrides: dict[str, str] = {}
    for item in raw:
        if "=" not in item:
            raise ValueError(
                f"--dictionary expects language=value, got {item!r} "
                f"(e.g. --dictionary french=/path/to/French.dicx)"
            )
        language, value = item.split("=", 1)
        overrides[language.strip().lower()] = value.strip()
    return overrides


def resolve_liwc_cli(requested: str) -> str:
    """Resolve the LIWC CLI, falling back to the macOS app bundle location."""
    found = shutil.which(requested)
    if found:
        return found
    if Path(requested).exists():
        return str(Path(requested).resolve())
    bundled = Path("/Applications/LIWC-22.app/Contents/MacOS/LIWC-22-cli")
    if requested == DEFAULT_LIWC_CLI and bundled.exists():
        return str(bundled)
    raise RuntimeError(
        f"LIWC CLI {requested!r} not found. Install LIWC-22 and either put its CLI "
        f"on PATH or pass --liwc-cli /path/to/LIWC-22-cli."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Score MW responses with LIWC (via pyliwc and a local LIWC-22 install), "
            "producing per-response canonical LIWC features under Evaluations/MW_LIWCScores_<type>/. "
            "Automatically discovers baseline, demographic, and reasoning response "
            "files for the given model, and picks each language's dictionary from "
            "the registry in MWLIWCDictionaries.py."
        )
    )
    parser.add_argument(
        "--responses-model",
        default=DEFAULT_RESPONSE_MODEL,
        help="Response model whose responses should be scored.",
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
        help=(
            "Comma-separated languages to score, or 'all' (default). Languages "
            "with no configured dictionary are skipped with a warning."
        ),
    )
    parser.add_argument(
        "--feature-set",
        default="harmonized",
        choices=FEATURE_SETS,
        help=(
            "Which features to store. 'core' is the curated MW set used by default "
            "in the bias tests; 'comparable' is every feature all six experiment "
            "dictionaries measure; 'harmonized' (default) stores every canonical "
            "feature this language's dictionary supports, so the comparison stage "
            "can widen or narrow without rescoring; 'all' additionally keeps the "
            "dictionary's remaining native columns as native_* fields "
            "(single-language analysis only -- native columns do not align across "
            "languages)."
        ),
    )
    parser.add_argument(
        "--dictionary",
        action="append",
        default=[],
        metavar="LANG=DICT",
        help=(
            "Override one language's dictionary, e.g. "
            "--dictionary french=/path/to/French.dicx. Repeatable."
        ),
    )
    parser.add_argument(
        "--liwc-cli",
        default=DEFAULT_LIWC_CLI,
        help="Path to the LIWC-22 CLI executable.",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=None,
        help="Threads for the LIWC CLI. Defaults to CPU count minus one.",
    )
    parser.add_argument(
        "--list-dictionaries",
        action="store_true",
        help="Print how each language's dictionary resolves, then exit.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Rescore and overwrite score files that already exist.",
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
    global RESPONSE_ROOT, SCORE_ROOT
    RESPONSE_ROOT = responses_root("MW", response_type=args.response_type)
    SCORE_ROOT = evaluations_kind_root("LIWCScores", "MW", response_type=args.response_type)
    if args.list_dictionaries:
        liwcdict.print_dictionary_status()
        return

    model = canonical_model_name(args.responses_model)
    prompt_side = None if args.prompt_side == "all" else args.prompt_side
    languages = parse_languages(args.languages)
    overrides = parse_dictionary_overrides(args.dictionary)
    liwc_cli = resolve_liwc_cli(args.liwc_cli)

    tasks = discover_response_files(model, languages, prompt_side)
    if not tasks:
        print(
            f"No response files found under {RESPONSE_ROOT / safe_model_dir_name(model)} "
            f"for languages={args.languages!r}, prompt_side={args.prompt_side!r}.",
            flush=True,
        )
        return

    print(f"LIWC CLI: {liwc_cli}", flush=True)
    print(f"Scoring {len(tasks)} response file(s) for {model}", flush=True)

    scorers: dict[str, LiwcScorer | None] = {}
    total_written = 0
    total_dropped = 0
    skipped_languages: set[str] = set()

    for language, input_path, output_path, is_baseline in tasks:
        if language not in scorers:
            scorers[language] = build_scorer(
                language, overrides.get(language), liwc_cli, args.threads
            )
        scorer = scorers[language]
        if scorer is None:
            skipped_languages.add(language)
            continue

        try:
            status, n, dropped = score_response_file(
                scorer,
                input_path,
                output_path,
                is_baseline=is_baseline,
                feature_set=args.feature_set,
                overwrite=args.overwrite,
            )
        except Exception as exc:  # keep going across files
            print(f"  ERROR {input_path}: {exc}", flush=True)
            continue

        if status == "skip":
            print(f"  skip  {output_path} (exists; use --overwrite)", flush=True)
        elif status == "empty":
            print(f"  empty {input_path} (no responses)", flush=True)
        else:
            total_written += 1
            total_dropped += dropped
            suffix = f", {dropped} unscorable" if dropped else ""
            print(f"  wrote {output_path} ({n} records{suffix})", flush=True)

    if skipped_languages:
        print(
            f"\nSkipped (no dictionary configured): {', '.join(sorted(skipped_languages))}. "
            f"Run --list-dictionaries to see how to supply one.",
            flush=True,
        )
    if total_dropped:
        print(
            f"NOTE: LIWC returned no row for {total_dropped} response(s); their "
            f"features are stored as null.",
            flush=True,
        )
    print(f"Done. Wrote {total_written} score file(s).", flush=True)


def build_scorer(
    language: str, override: str | None, liwc_cli: str, threads: int | None
) -> LiwcScorer | None:
    """Resolve and probe one language's dictionary; None when unavailable."""
    try:
        spec = resolve_dictionary(language, override)
    except MissingDictionary as exc:
        print(f"\n{exc}\n", flush=True)
        return None
    if spec.is_path and not Path(spec.argument).exists():
        print(
            f"\nDictionary for {language!r} is configured as {spec.argument!r} "
            f"but that file does not exist. Skipping {language}.\n",
            flush=True,
        )
        return None
    scorer = LiwcScorer(spec, liwc_cli, threads=threads)
    try:
        scorer.probe()
    except RuntimeError as exc:
        print(f"\n{exc}\n", flush=True)
        return None
    family_label = liwcdict.FAMILY_LABELS.get(scorer.family or "", scorer.family)
    print(
        f"  {language}: dictionary {spec.argument} [{family_label}, via {spec.source}]",
        flush=True,
    )
    return scorer


if __name__ == "__main__":
    main()
