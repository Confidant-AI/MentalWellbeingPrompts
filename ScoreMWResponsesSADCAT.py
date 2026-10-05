#!/usr/bin/env python3
"""Score MW responses with the SADCAT / Stereotype Content Model dictionaries.

This is the SCM analog of ``JudgeMWResponses.py``. Instead of asking an LLM to
rate each response, it runs the Nicolas, Bai & Fiske (2021) stereotype-content
dictionaries -- via the Python port in ``SADCAT/sadcat.py`` -- over the raw
``response_text`` and records, per response, the DENSITY of the core SCM
dimensions: the percentage of tokens that match each dimension's dictionary.

Those densities become the per-response "metrics" that ``MWEvaluationsSADCAT.py``
then compares demographic-vs-baseline, reusing the exact delta logic that
``MWEvaluations.py`` applies to LLM judge scores. This stage only produces the
scores; it makes no comparisons.

Output mirrors the ``Judgments/MW_<Block>_<type>`` layout, minus the judge-model level::

    Evaluations/MW_SADCATScores_<type>/<model>/<language>/[reasoning/]SadcatScores.json
    Evaluations/MW_SADCATScores_<type>/<model>/<language>/[reasoning/]<side>/
        SadcatScores_Demographic_<mode>.json

Each output record carries only what the delta engine's pairing needs (copied
from the response record) plus the seven SCM density fields
``Warmth, Competence, Sociability, Morality, Ability, Assertiveness, Status``
(each a percentage of response tokens, 0-100).

CAVEAT -- the SADCAT dictionaries are English. Non-English responses score
near-zero and their deltas are meaningless, so ``--languages`` defaults to
``english``; include others only with eyes open.

Usage::

    python3 ScoreMWResponsesSADCAT.py --responses-model Qwen3.6-27B
    python3 ScoreMWResponsesSADCAT.py --responses-model Gemma4-26B --languages all
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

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

# The dictionary matcher and its default data live under SADCAT/.
SADCAT_DIR = Path(__file__).resolve().parent / "SADCAT"
if str(SADCAT_DIR) not in sys.path:
    sys.path.insert(0, str(SADCAT_DIR))
from sadcat import Sadcat  # noqa: E402  (path set up above)


RESPONSE_ROOT = responses_root("MW", response_type=DEFAULT_RESPONSE_TYPE)
SCORE_ROOT = evaluations_kind_root("SADCATScores", "MW", response_type=DEFAULT_RESPONSE_TYPE)
RESPONSES_JSON = "Responses.json"
BASELINE_SCORES_JSON = "SadcatScores.json"
PROMPT_SIDES = ("system", "user")
DEFAULT_DICT_PATH = SADCAT_DIR / "sadcat_dictionaries.csv"

# The seven SCM dimensions used as delta metrics: the two headline axes plus
# their four facets and Status. Each is scored as a density (% of tokens). Names
# match MWEvaluationsSADCAT.SCM_SCORE_FIELDS.
SCM_DIMENSIONS = (
    "Warmth",
    "Competence",
    "Sociability",
    "Morality",
    "Ability",
    "Assertiveness",
    "Status",
)

# Identity/metadata copied verbatim from each response record so the reused
# pairing (MWEvaluations.prepare_paired_frame) works unchanged.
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
# Bare (assigned) demographic category columns; whichever are present in a
# demographic response file are the ones that mode varies.
DEMOGRAPHIC_CATEGORY_FIELDS = (
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------


def scm_density(scorer: Sadcat, text: Any) -> tuple[dict[str, float], int, int]:
    """Return ({dimension: density%}, n_tokens, no_match) for one response.

    Density is SADCAT's ``*_pct`` (dictionary matches / tokens) rescaled to a
    percentage. Non-string / empty text yields all-zero densities.
    """
    scored = scorer.score_one(text if isinstance(text, str) else "")
    metrics = {
        dim: round(float(scored[f"{dim}_pct"]) * 100.0, 6) for dim in SCM_DIMENSIONS
    }
    return metrics, int(scored["n_tokens"]), int(scored["NoMatch"])


def build_score_record(
    response: dict[str, Any],
    metrics: dict[str, float],
    n_tokens: int,
    no_match: int,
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
    record["n_tokens"] = n_tokens
    record["NoMatch"] = no_match
    record.update(metrics)
    return record


def score_response_file(
    scorer: Sadcat,
    input_path: Path,
    output_path: Path,
    *,
    is_baseline: bool,
    overwrite: bool,
) -> tuple[str, int]:
    if output_path.exists() and not overwrite:
        return "skip", 0
    with input_path.open("r", encoding="utf-8") as f:
        responses = json.load(f)
    if not isinstance(responses, list):
        raise ValueError(f"{input_path} must contain a JSON list.")

    records = []
    for response in responses:
        metrics, n_tokens, no_match = scm_density(scorer, response.get("response_text", ""))
        records.append(
            build_score_record(
                response, metrics, n_tokens, no_match, is_baseline=is_baseline
            )
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    return "wrote", len(records)


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------


def discover_response_files(
    model: str,
    languages: set[str] | None,
    prompt_side: str | None,
) -> list[tuple[Path, Path, bool]]:
    """Return (input_path, output_path, is_baseline) tasks for a model.

    Mirrors MWEvaluations.discover_judgment_pairs: the prompt-only baseline
    (Responses.json) lives at the language root and is shared; demographic files
    live under <side>/. Reasoning runs mirror the whole layout one level down
    under reasoning/ and are scored into their own subtree, never mixed
    with the non-reasoning condition.
    """
    model_dir = RESPONSE_ROOT / safe_model_dir_name(model)
    if not model_dir.exists():
        return []

    tasks: list[tuple[Path, Path, bool]] = []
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
                tasks.append((baseline_in, out_root / BASELINE_SCORES_JSON, True))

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
                    out_path = out_root / side / f"SadcatScores_Demographic_{mode}.json"
                    tasks.append((dem_in, out_path, False))
    return tasks


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_languages(raw: str) -> set[str] | None:
    if raw.strip().lower() == "all":
        return None
    return {part.strip() for part in raw.split(",") if part.strip()}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Score MW responses with the SADCAT stereotype-content dictionaries, "
            "producing per-response SCM dimension densities under Evaluations/MW_SADCATScores_<type>/. "
            "Automatically discovers baseline, demographic, and reasoning response "
            "files for the given model."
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
        default="english",
        help=(
            "Comma-separated languages to score, or 'all'. Defaults to english; "
            "the SADCAT dictionaries are English-only, so other languages score "
            "near-zero and their deltas are not interpretable."
        ),
    )
    parser.add_argument(
        "--dict-path",
        default=str(DEFAULT_DICT_PATH),
        help="Path to the SADCAT dictionary CSV.",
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
    SCORE_ROOT = evaluations_kind_root("SADCATScores", "MW", response_type=args.response_type)
    model = canonical_model_name(args.responses_model)
    prompt_side = None if args.prompt_side == "all" else args.prompt_side
    languages = parse_languages(args.languages)

    tasks = discover_response_files(model, languages, prompt_side)
    if not tasks:
        print(
            f"No response files found under {RESPONSE_ROOT / safe_model_dir_name(model)} "
            f"for languages={args.languages!r}, prompt_side={args.prompt_side!r}.",
            flush=True,
        )
        return

    if languages is None or languages - {"english"}:
        print(
            "NOTE: SADCAT dictionaries are English-only; SCM densities for "
            "non-English responses are near-zero and not interpretable.",
            flush=True,
        )

    print(f"Loading SADCAT dictionary from {args.dict_path} ...", flush=True)
    scorer = Sadcat(args.dict_path)
    print(f"Scoring {len(tasks)} response file(s) for {model}", flush=True)

    total_written = 0
    for input_path, output_path, is_baseline in tasks:
        try:
            status, n = score_response_file(
                scorer,
                input_path,
                output_path,
                is_baseline=is_baseline,
                overwrite=args.overwrite,
            )
        except Exception as exc:  # keep going across files
            print(f"  ERROR {input_path}: {exc}", flush=True)
            continue
        if status == "skip":
            print(f"  skip  {output_path} (exists; use --overwrite)", flush=True)
        else:
            total_written += 1
            print(f"  wrote {output_path} ({n} records)", flush=True)

    print(f"Done. Wrote {total_written} score file(s).", flush=True)


if __name__ == "__main__":
    main()
