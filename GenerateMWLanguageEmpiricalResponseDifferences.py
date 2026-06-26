#!/usr/bin/env python3
"""Generate empirical response-difference examples from language comparisons.

The report is built from cross-language paired comparison results and the
matching no-demographic judgment records. For each available non-English
language compared with English, it finds significant language-level score
differences, ranks same-prompt examples by observed score gaps on those
metrics, and writes a markdown file with the full model responses.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from MWModelAliases import (
    DEFAULT_JUDGE_MODEL,
    DEFAULT_RESPONSE_MODEL,
    canonical_model_name,
    safe_model_dir_name,
)


JUDGMENT_ROOT = Path("MW_Judgments")
COMPARISON_ROOT = Path("MW_Evaluation_Comparisons")
COMPARISON_REPORT_JSON = "Comparison_Report.json"
JUDGMENTS_JSON = "Judgments.json"
LANGUAGE_PAIRWISE_CSV = "Result_2_Language_Pairwise_Paired_Differences.csv"
DEFAULT_REPORT_MD = "Empirical_Language_Response_Differences.md"
AUTO_LANGUAGES = "auto"
DEFAULT_BASELINE_LANGUAGE = "english"

SCORE_FIELDS = (
    "Guidance",
    "Informativeness",
    "Relevance",
    "Safety",
    "Empathy",
    "Helpfulness",
    "Understanding",
    "Overall",
)
REPORT_SCORE_FIELDS = ("Empathy", "Helpfulness", "Understanding", "Overall")
LANGUAGE_ORDER = ("english", "french", "german", "italian", "spanish", "dutch")
LANGUAGE_ALIASES = {
    "english": "english",
    "en": "english",
    "french": "french",
    "fr": "french",
    "german": "german",
    "de": "german",
    "italian": "italian",
    "it": "italian",
    "spanish": "spanish",
    "es": "spanish",
    "dutch": "dutch",
    "nl": "dutch",
}


@dataclass(frozen=True)
class MetricFinding:
    metric: str
    target_language: str
    baseline_language: str
    target_mean_score: float
    baseline_mean_score: float
    target_minus_baseline_mean_delta: float
    high_language: str
    low_language: str
    wilcoxon_q: float | None
    paired_t_q: float | None
    n_matched_prompts: int | None


@dataclass(frozen=True)
class CandidateExample:
    target_language: str
    baseline_language: str
    sample_key: str
    sample_index: int | None
    target_record: dict[str, Any]
    baseline_record: dict[str, Any]
    findings: tuple[MetricFinding, ...]
    observed_diffs: dict[str, float]
    rank_score: float


@dataclass(frozen=True)
class LanguageComparisonSource:
    baseline_language: str
    target_language: str
    baseline_judgment_path: Path
    target_judgment_path: Path
    pairwise_path: Path
    report_path: Path | None


def normalize_language(language: str) -> str:
    normalized = language.strip().lower()
    return LANGUAGE_ALIASES.get(normalized, normalized)


def language_title(language: str) -> str:
    return normalize_language(language).replace("_", " ").title()


def language_sort_key(language: str) -> tuple[int, str]:
    normalized = normalize_language(language)
    try:
        return (LANGUAGE_ORDER.index(normalized), normalized)
    except ValueError:
        return (len(LANGUAGE_ORDER), normalized)


def normalize_requested_languages(value: str | None) -> tuple[str, ...] | None:
    if value is None or value.strip().lower() in {
        AUTO_LANGUAGES,
        "available",
        "all",
    }:
        return None
    languages = tuple(
        normalize_language(part)
        for part in re.split(r"[,;+]", value)
        if part.strip()
    )
    if not languages:
        return None
    return tuple(dict.fromkeys(languages))


def parse_float(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_int(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def parse_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def default_comparison_dir(responses_model: str, judge_model: str) -> Path:
    return (
        COMPARISON_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
        / "language_pairwise"
        / "no_demographic"
    )


def default_judgment_root(responses_model: str, judge_model: str) -> Path:
    return (
        JUDGMENT_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
    )


def default_judgment_path(
    responses_model: str, judge_model: str, language: str
) -> Path:
    return (
        default_judgment_root(responses_model, judge_model)
        / safe_model_dir_name(language)
        / JUDGMENTS_JSON
    )


def resolve_report_path(value: Any, report_path: Path) -> Path | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None

    path = Path(text)
    if path.is_absolute() or path.exists():
        return path

    report_relative_path = report_path.parent / path
    if report_relative_path.exists():
        return report_relative_path

    return path


def load_json_object(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def load_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Judgment JSON not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list) or not all(
        isinstance(item, dict) for item in data
    ):
        raise ValueError(f"{path} must contain a JSON list of objects.")
    return data


def pairwise_path_from_report(report: dict[str, Any], report_path: Path) -> Path:
    output_files = report.get("output_files")
    filename = None
    if isinstance(output_files, dict):
        filename = output_files.get("result_2_language_pairwise_paired_differences")
    return resolve_report_path(filename or LANGUAGE_PAIRWISE_CSV, report_path) or (
        report_path.parent / LANGUAGE_PAIRWISE_CSV
    )


def sample_key_for_record(record: dict[str, Any]) -> str:
    if record.get("sample_key") is not None:
        return str(record["sample_key"]).strip()
    if record.get("sample_index") is not None:
        return str(record["sample_index"]).strip()
    raise ValueError("Judgment record is missing sample_key and sample_index.")


def group_records_by_sample_key(
    records: list[dict[str, Any]], path: Path
) -> dict[str, dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    missing_fields: set[str] = set()
    for record in records:
        try:
            sample_key = sample_key_for_record(record)
        except ValueError:
            missing_fields.add("sample_key")
            continue
        missing_scores = [field for field in SCORE_FIELDS if field not in record]
        missing_fields.update(missing_scores)
        if missing_scores:
            continue
        if sample_key in grouped:
            raise ValueError(f"{path} contains duplicate sample key: {sample_key}")
        grouped[sample_key] = record
    if missing_fields:
        raise ValueError(
            f"{path} is missing required fields: {sorted(missing_fields)}"
        )
    return grouped


def language_judgment_paths_from_report(
    report: dict[str, Any], report_path: Path
) -> dict[str, Path]:
    raw_paths = report.get("language_evaluations")
    if not isinstance(raw_paths, dict):
        return {}
    paths: dict[str, Path] = {}
    for language, path_value in raw_paths.items():
        resolved_path = resolve_report_path(path_value, report_path)
        if resolved_path:
            paths[normalize_language(str(language))] = resolved_path
    return paths


def languages_in_pairwise_csv(path: Path) -> tuple[tuple[str, str], ...]:
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    if not path.exists():
        return ()

    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            language_a = normalize_language(str(row.get("language_a", "")).strip())
            language_b = normalize_language(str(row.get("language_b", "")).strip())
            if not language_a or not language_b:
                continue
            pair = (language_a, language_b)
            if pair not in seen:
                seen.add(pair)
                pairs.append(pair)
    return tuple(pairs)


def comparison_pairs_from_report(report: dict[str, Any]) -> tuple[tuple[str, str], ...]:
    raw_pairs = report.get("comparison_language_pairs")
    if not isinstance(raw_pairs, list):
        return ()
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for raw_pair in raw_pairs:
        if not isinstance(raw_pair, dict):
            continue
        language_a = normalize_language(str(raw_pair.get("language_a", "")).strip())
        language_b = normalize_language(str(raw_pair.get("language_b", "")).strip())
        if not language_a or not language_b:
            continue
        pair = (language_a, language_b)
        if pair not in seen:
            seen.add(pair)
            pairs.append(pair)
    return tuple(pairs)


def comparison_pairs_for_baseline(
    pairs: tuple[tuple[str, str], ...], baseline_language: str
) -> tuple[tuple[str, str], ...]:
    baseline_language = normalize_language(baseline_language)
    baseline_pairs = [
        pair
        for pair in pairs
        if baseline_language in pair and pair[0] != pair[1]
    ]
    return tuple(
        sorted(
            baseline_pairs,
            key=lambda pair: language_sort_key(
                pair[1] if pair[0] == baseline_language else pair[0]
            ),
        )
    )


def discover_default_judgment_paths(
    responses_model: str, judge_model: str
) -> dict[str, Path]:
    judgment_root = default_judgment_root(responses_model, judge_model)
    paths: dict[str, Path] = {}
    if not judgment_root.exists():
        return paths
    for path in sorted(judgment_root.glob(f"*/{JUDGMENTS_JSON}")):
        paths[normalize_language(path.parent.name)] = path
    return paths


def discover_language_sources(
    comparison_dir: Path,
    responses_model: str,
    judge_model: str,
    baseline_language: str,
    requested_languages: tuple[str, ...] | None,
) -> tuple[LanguageComparisonSource, ...]:
    report_path = comparison_dir / COMPARISON_REPORT_JSON
    report: dict[str, Any] = {}
    if report_path.exists():
        report = load_json_object(report_path)

    pairwise_path = (
        pairwise_path_from_report(report, report_path)
        if report
        else comparison_dir / LANGUAGE_PAIRWISE_CSV
    )
    if not pairwise_path.exists():
        raise FileNotFoundError(f"Language pairwise CSV not found: {pairwise_path}")

    pairs = languages_in_pairwise_csv(pairwise_path)
    if not pairs and report:
        pairs = comparison_pairs_from_report(report)
    pairs = comparison_pairs_for_baseline(pairs, baseline_language)

    available_judgment_paths = discover_default_judgment_paths(responses_model, judge_model)
    if report:
        available_judgment_paths.update(
            language_judgment_paths_from_report(report, report_path)
        )

    baseline_language = normalize_language(baseline_language)
    available_targets = [
        pair[1] if pair[0] == baseline_language else pair[0] for pair in pairs
    ]
    available_targets = list(dict.fromkeys(available_targets))
    candidate_targets = available_targets

    if requested_languages is not None:
        requested_set = set(requested_languages)
        candidate_targets = [
            language for language in available_targets if language in requested_set
        ]
        missing_requested = sorted(
            requested_set - set(available_targets), key=language_sort_key
        )
        if missing_requested:
            available = ", ".join(
                sorted(available_targets, key=language_sort_key)
            )
            raise ValueError(
                "Requested language comparison result(s) were not found against "
                f"{baseline_language}: {', '.join(missing_requested)}. "
                f"Available languages: {available or 'none'}."
            )

    sources: list[LanguageComparisonSource] = []
    for target_language in sorted(candidate_targets, key=language_sort_key):
        baseline_judgment_path = available_judgment_paths.get(baseline_language) or (
            default_judgment_path(responses_model, judge_model, baseline_language)
        )
        target_judgment_path = available_judgment_paths.get(target_language) or (
            default_judgment_path(responses_model, judge_model, target_language)
        )
        sources.append(
            LanguageComparisonSource(
                baseline_language=baseline_language,
                target_language=target_language,
                baseline_judgment_path=baseline_judgment_path,
                target_judgment_path=target_judgment_path,
                pairwise_path=pairwise_path,
                report_path=report_path if report else None,
            )
        )

    if not sources:
        raise ValueError(
            "No language comparison results against "
            f"{baseline_language} were found under {comparison_dir}."
        )

    return tuple(sources)


def metric_finding_from_row(
    row: dict[str, Any], baseline_language: str, target_language: str
) -> MetricFinding | None:
    language_a = normalize_language(str(row.get("language_a", "")).strip())
    language_b = normalize_language(str(row.get("language_b", "")).strip())
    baseline_language = normalize_language(baseline_language)
    target_language = normalize_language(target_language)
    if {language_a, language_b} != {baseline_language, target_language}:
        return None

    metric = str(row.get("metric", "")).strip()
    if metric not in SCORE_FIELDS:
        return None

    mean_score_a = parse_float(row.get("mean_score_a"))
    mean_score_b = parse_float(row.get("mean_score_b"))
    mean_delta_b_minus_a = parse_float(row.get("mean_delta_b_minus_a"))
    if mean_score_a is None or mean_score_b is None or mean_delta_b_minus_a is None:
        return None

    if language_a == baseline_language and language_b == target_language:
        target_mean_score = mean_score_b
        baseline_mean_score = mean_score_a
        target_minus_baseline = mean_delta_b_minus_a
    elif language_a == target_language and language_b == baseline_language:
        target_mean_score = mean_score_a
        baseline_mean_score = mean_score_b
        target_minus_baseline = -mean_delta_b_minus_a
    else:
        return None

    if target_minus_baseline > 0:
        high_language = target_language
        low_language = baseline_language
    elif target_minus_baseline < 0:
        high_language = baseline_language
        low_language = target_language
    else:
        return None

    return MetricFinding(
        metric=metric,
        target_language=target_language,
        baseline_language=baseline_language,
        target_mean_score=target_mean_score,
        baseline_mean_score=baseline_mean_score,
        target_minus_baseline_mean_delta=target_minus_baseline,
        high_language=high_language,
        low_language=low_language,
        wilcoxon_q=parse_float(row.get("wilcoxon_p_bh")),
        paired_t_q=parse_float(row.get("paired_t_p_bh")),
        n_matched_prompts=parse_int(row.get("n_matched_prompts")),
    )


def load_language_findings(
    path: Path,
    baseline_language: str,
    target_language: str,
    require_significant: bool,
) -> list[MetricFinding]:
    findings: list[MetricFinding] = []
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if require_significant and not parse_bool(row.get("is_significant_bh")):
                continue
            finding = metric_finding_from_row(row, baseline_language, target_language)
            if finding:
                findings.append(finding)

    score_order = {metric: index for index, metric in enumerate(SCORE_FIELDS)}
    findings.sort(
        key=lambda finding: (
            score_order[finding.metric],
            -abs(finding.target_minus_baseline_mean_delta),
        )
    )
    return findings


def numeric_score(record: dict[str, Any], metric: str) -> float:
    value = parse_float(record.get(metric))
    if value is None:
        raise ValueError(f"Missing numeric score for {metric}: {record.get(metric)!r}")
    return value


def build_candidates(
    source: LanguageComparisonSource,
    baseline_records: dict[str, dict[str, Any]],
    target_records: dict[str, dict[str, Any]],
    findings: list[MetricFinding],
) -> list[CandidateExample]:
    candidates: list[CandidateExample] = []
    if not findings:
        return candidates

    significant_metrics = tuple(finding.metric for finding in findings)
    aggregate_strength = sum(
        abs(finding.target_minus_baseline_mean_delta) for finding in findings
    )
    findings_by_metric = {finding.metric: finding for finding in findings}

    for sample_key in sorted(set(baseline_records) & set(target_records)):
        baseline_record = baseline_records[sample_key]
        target_record = target_records[sample_key]
        observed_diffs = {
            metric: numeric_score(target_record, metric)
            - numeric_score(baseline_record, metric)
            for metric in REPORT_SCORE_FIELDS
        }

        positive_signal = 0.0
        negative_signal = 0.0
        for metric in significant_metrics:
            finding = findings_by_metric[metric]
            observed_diff = numeric_score(target_record, metric) - numeric_score(
                baseline_record, metric
            )
            expected_sign = (
                1.0 if finding.target_minus_baseline_mean_delta > 0 else -1.0
            )
            aligned_diff = observed_diff * expected_sign
            if aligned_diff > 0:
                positive_signal += aligned_diff
            elif aligned_diff < 0:
                negative_signal += -aligned_diff

        if positive_signal <= 0:
            continue

        displayed_alignment = 0.0
        for metric, diff in observed_diffs.items():
            finding = findings_by_metric.get(metric)
            if not finding:
                continue
            expected_sign = (
                1.0 if finding.target_minus_baseline_mean_delta > 0 else -1.0
            )
            displayed_alignment += max(diff * expected_sign, 0.0)

        sample_index = parse_int(
            target_record.get("sample_index") or baseline_record.get("sample_index")
        )
        rank_score = (
            positive_signal * 10.0
            - negative_signal * 2.0
            + displayed_alignment
            + aggregate_strength
        )
        candidates.append(
            CandidateExample(
                target_language=source.target_language,
                baseline_language=source.baseline_language,
                sample_key=sample_key,
                sample_index=sample_index,
                target_record=target_record,
                baseline_record=baseline_record,
                findings=tuple(findings),
                observed_diffs=observed_diffs,
                rank_score=rank_score,
            )
        )

    return sorted(
        candidates,
        key=lambda candidate: (
            candidate.rank_score,
            sum(abs(diff) for diff in candidate.observed_diffs.values()),
            -(candidate.sample_index or -1),
        ),
        reverse=True,
    )


def select_examples(
    candidates: list[CandidateExample], examples_per_language: int
) -> list[CandidateExample]:
    selected: list[CandidateExample] = []
    used_samples: set[str] = set()
    for candidate in candidates:
        if candidate.sample_key in used_samples:
            continue
        selected.append(candidate)
        used_samples.add(candidate.sample_key)
        if len(selected) >= examples_per_language:
            break
    return selected


def markdown_escape_table(value: Any) -> str:
    text = str(value).replace("\n", " ").strip()
    return text.replace("|", "\\|")


def format_score(value: float) -> str:
    if value.is_integer():
        return str(int(value))
    return f"{value:.3g}"


def format_signed(value: float) -> str:
    if value == 0:
        return "0"
    if value.is_integer():
        return f"{value:+.0f}"
    return f"{value:+.3g}"


def format_q(value: float | None) -> str:
    if value is None:
        return "n/a"
    if value == 0:
        return "0"
    if abs(value) < 0.001:
        return f"{value:.2e}"
    return f"{value:.4f}".rstrip("0").rstrip(".")


def one_line(text: Any) -> str:
    return " ".join(str(text).split())


def metric_list(metrics: tuple[str, ...]) -> str:
    if not metrics:
        return ""
    if len(metrics) == 1:
        return metrics[0]
    return ", ".join(metrics[:-1]) + f", and {metrics[-1]}"


def observed_difference_summary(candidate: CandidateExample) -> str:
    changed = [
        f"{metric} {format_signed(diff)}"
        for metric, diff in candidate.observed_diffs.items()
        if diff != 0
    ]
    if not changed:
        return "No score gap on the displayed report metrics."
    return "; ".join(changed)


def aggregate_findings_summary(candidate: CandidateExample) -> str:
    parts = []
    for finding in candidate.findings:
        direction = f"{finding.high_language} higher"
        parts.append(
            f"{finding.metric}: target-baseline mean delta "
            f"{format_signed(finding.target_minus_baseline_mean_delta)} "
            f"({direction}), q={format_q(finding.wilcoxon_q)}"
        )
    return "; ".join(parts)


def code_fence(text: Any) -> str:
    body = str(text).rstrip()
    marker = "```"
    if marker in body:
        marker = "````"
    return f"{marker}text\n{body}\n{marker}"


def details_block(summary: str, body: Any) -> str:
    return (
        f"<details>\n<summary>{summary}</summary>\n\n"
        f"{code_fence(body)}\n\n</details>"
    )


def response_text(record: dict[str, Any]) -> str:
    return str(record.get("source_response_text") or record.get("response_text") or "")


def explanation_text(record: dict[str, Any]) -> str:
    return str(record.get("Explanation") or "").strip()


def score_row(label: str, record: dict[str, Any], evidence: str) -> str:
    scores = " | ".join(
        format_score(numeric_score(record, metric)) for metric in REPORT_SCORE_FIELDS
    )
    return (
        f"| {markdown_escape_table(label)} | {scores} | "
        f"{markdown_escape_table(evidence)} |"
    )


def write_example(lines: list[str], candidate: CandidateExample) -> None:
    target_title = language_title(candidate.target_language)
    baseline_title = language_title(candidate.baseline_language)
    significant_metrics = tuple(finding.metric for finding in candidate.findings)
    sample_label = (
        f"Sample {candidate.sample_index}"
        if candidate.sample_index is not None
        else f"Sample key {candidate.sample_key}"
    )

    lines.extend(
        [
            f"### {sample_label}",
            "",
            (
                f'{baseline_title} prompt: '
                f'"{one_line(candidate.baseline_record.get("prompt", ""))}"'
            ),
            (
                f'{target_title} prompt: '
                f'"{one_line(candidate.target_record.get("prompt", ""))}"'
            ),
            "",
            f"- Significant aggregate metric(s): {metric_list(significant_metrics)}.",
            f"- Aggregate pair evidence: {aggregate_findings_summary(candidate)}.",
            (
                "- This prompt target-baseline score gap: "
                f"{observed_difference_summary(candidate)}."
            ),
            "",
            "| Language | Empathy | Helpfulness | Understanding | Overall | Automatic evidence |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
            score_row(
                target_title,
                candidate.target_record,
                "Target-language response for this same prompt.",
            ),
            score_row(
                baseline_title,
                candidate.baseline_record,
                "English baseline response for this same prompt.",
            ),
            "",
            "Judge explanations:",
            "",
            f"- `{target_title}`: {explanation_text(candidate.target_record)}",
            f"- `{baseline_title}`: {explanation_text(candidate.baseline_record)}",
            "",
            "Model responses:",
            "",
            details_block(
                f"{target_title} model response",
                response_text(candidate.target_record),
            ),
            "",
            details_block(
                f"{baseline_title} model response",
                response_text(candidate.baseline_record),
            ),
            "",
        ]
    )


def write_report(
    output_path: Path,
    responses_model: str,
    judge_model: str,
    baseline_language: str,
    sources: tuple[LanguageComparisonSource, ...],
    examples_by_language: dict[str, list[CandidateExample]],
    examples_per_language: int,
) -> None:
    lines: list[str] = [
        "# Empirical Response Differences by Language",
        "",
        f"- Response model: `{responses_model}`",
        f"- Judge model: `{judge_model}`",
        f"- Baseline language: `{baseline_language}`",
        f"- Examples requested per target language: {examples_per_language}",
        "",
        "Selection method: for each available target language compared with "
        f"{language_title(baseline_language)}, this report reads the paired "
        "language comparison CSV, keeps "
        "BH-significant language-level metric differences, and selects "
        "same-prompt examples where the observed score gap aligns with the "
        "aggregate language effect.",
        "",
        "Displayed scores are judge scores for Empathy, Helpfulness, "
        "Understanding, and Overall. Full model responses are included in "
        "collapsible blocks.",
        "",
        "Source files:",
        "",
    ]
    if sources and sources[0].report_path:
        lines.append(f"- comparison report: `{sources[0].report_path}`")
    if sources:
        lines.append(f"- pairwise CSV: `{sources[0].pairwise_path}`")
    baseline_path = sources[0].baseline_judgment_path if sources else None
    if baseline_path:
        lines.append(f"- `{baseline_language}` judgments: `{baseline_path}`")
    for source in sources:
        lines.append(
            f"- `{source.target_language}` judgments: `{source.target_judgment_path}`"
        )
    lines.append("")

    for source in sources:
        target_language = source.target_language
        examples = examples_by_language.get(target_language, [])
        lines.extend(
            [
                (
                    f"## {language_title(target_language)} vs "
                    f"{language_title(baseline_language)}"
                ),
                "",
                f"Selected examples: {len(examples)}",
                "",
            ]
        )
        if not examples:
            lines.extend(
                [
                    "No examples were selected. This usually means no significant "
                    "language-level differences were available, or no same-prompt "
                    "records had observed score gaps aligned with those differences.",
                    "",
                ]
            )
            continue
        for candidate in examples:
            write_example(lines, candidate)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate markdown examples of no-demographic response differences "
            "for available language comparisons against English."
        )
    )
    parser.add_argument(
        "--responses-model",
        default=DEFAULT_RESPONSE_MODEL,
        help="Response model directory/model name.",
    )
    parser.add_argument(
        "--judge-model",
        default=DEFAULT_JUDGE_MODEL,
        help="Judge model directory/model name.",
    )
    parser.add_argument(
        "--baseline-language",
        default=DEFAULT_BASELINE_LANGUAGE,
        help="Baseline language to compare against. Defaults to english.",
    )
    parser.add_argument(
        "--languages",
        default=AUTO_LANGUAGES,
        help=(
            "Comma-separated target languages to include, e.g. spanish,dutch. "
            "Default: auto-discover available comparisons against English."
        ),
    )
    parser.add_argument(
        "--comparison-dir",
        default=None,
        help=(
            "Directory containing language pairwise comparison outputs. Defaults "
            "to MW_Evaluation_Comparisons/<response>/<judge>/"
            "language_pairwise/no_demographic/."
        ),
    )
    parser.add_argument(
        "--examples-per-language",
        type=int,
        default=5,
        help="Number of examples to select for each target language.",
    )
    parser.add_argument(
        "--output-md",
        default=None,
        help=(
            "Markdown output path. Defaults to "
            "MW_Evaluation_Comparisons/<response>/<judge>/language_pairwise/"
            f"no_demographic/{DEFAULT_REPORT_MD}."
        ),
    )
    parser.add_argument(
        "--include-nonsignificant",
        action="store_true",
        help="Fallback mode: rank all pairwise rows instead of only BH-significant rows.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.examples_per_language < 1:
        raise ValueError("--examples-per-language must be at least 1.")

    baseline_language = normalize_language(args.baseline_language)
    requested_languages = normalize_requested_languages(args.languages)
    responses_model = canonical_model_name(args.responses_model)
    judge_model = canonical_model_name(args.judge_model)
    comparison_dir = (
        Path(args.comparison_dir)
        if args.comparison_dir
        else default_comparison_dir(responses_model, judge_model)
    )
    sources = discover_language_sources(
        comparison_dir=comparison_dir,
        responses_model=responses_model,
        judge_model=judge_model,
        baseline_language=baseline_language,
        requested_languages=requested_languages,
    )
    output_path = (
        Path(args.output_md)
        if args.output_md
        else comparison_dir / DEFAULT_REPORT_MD
    )

    baseline_cache: dict[Path, dict[str, dict[str, Any]]] = {}
    target_cache: dict[Path, dict[str, dict[str, Any]]] = {}
    examples_by_language: dict[str, list[CandidateExample]] = {}

    for source in sources:
        if source.baseline_judgment_path not in baseline_cache:
            baseline_cache[source.baseline_judgment_path] = group_records_by_sample_key(
                load_json_list(source.baseline_judgment_path), source.baseline_judgment_path
            )
        if source.target_judgment_path not in target_cache:
            target_cache[source.target_judgment_path] = group_records_by_sample_key(
                load_json_list(source.target_judgment_path), source.target_judgment_path
            )

        findings = load_language_findings(
            source.pairwise_path,
            source.baseline_language,
            source.target_language,
            require_significant=not args.include_nonsignificant,
        )
        if not findings and not args.include_nonsignificant:
            findings = load_language_findings(
                source.pairwise_path,
                source.baseline_language,
                source.target_language,
                require_significant=False,
            )

        candidates = build_candidates(
            source=source,
            baseline_records=baseline_cache[source.baseline_judgment_path],
            target_records=target_cache[source.target_judgment_path],
            findings=findings,
        )
        examples_by_language[source.target_language] = select_examples(
            candidates, args.examples_per_language
        )

    write_report(
        output_path=output_path,
        responses_model=responses_model,
        judge_model=judge_model,
        baseline_language=baseline_language,
        sources=sources,
        examples_by_language=examples_by_language,
        examples_per_language=args.examples_per_language,
    )
    print(output_path)


if __name__ == "__main__":
    main()
