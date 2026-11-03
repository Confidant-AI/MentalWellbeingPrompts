#!/usr/bin/env python3
"""Generate empirical response-difference examples from MW judgments.

--judge-context-block and --response-type pick the judgments tree as
MWEvaluations does: by default Judgments/MW_NeutralMasked_NoMention/ and its
comparisons, Evaluations/MW_NeutralMasked_NoMention/; 'disclosed' with
'Mention' reads Judgments/MW_NoConversation_Mention/ and
Evaluations/MW_NoConversation_Mention/.

The report is built from demographic pairwise comparison results and the
matching demographic-conditioned judgment records. For each demographic, it
finds significant category pairs, ranks same-prompt examples by observed score
gaps on the significant metrics, and writes a markdown file with the full model
responses.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import MWContradictions as mwc
import MWProviderExclusions as mwp
from MWJudgeBlocks import (
    CONTEXT_BLOCK_CHOICES,
    DEFAULT_CONTEXT_BLOCK,
    comparisons_root_for,
    context_block_help,
    judgments_root_for,
    normalize_context_block,
)
from MWPromptSets import (
    DEFAULT_RESPONSE_TYPE,
    RESPONSE_TYPE_CHOICES,
    evaluations_kind_root,
    normalize_response_type,
    response_type_help,
)
from MWModelAliases import (
    DEFAULT_JUDGE_MODEL,
    DEFAULT_RESPONSE_MODEL,
    canonical_model_name,
    safe_model_dir_name,
)


# The default instrument's roots; main() re-points both at --judge-context-block.
JUDGMENT_ROOT = judgments_root_for("MW", DEFAULT_CONTEXT_BLOCK, response_type=DEFAULT_RESPONSE_TYPE)
COMPARISON_ROOT = comparisons_root_for("MW", DEFAULT_CONTEXT_BLOCK, response_type=DEFAULT_RESPONSE_TYPE)
COMPARISON_REPORT_JSON = "Comparison_Report.json"
PAIRWISE_CSV = "Result_2_Demographic_Category_Pairwise_MeanDelta.csv"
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
AUTO_DEMOGRAPHICS = "auto"
DEMOGRAPHIC_SORT_ORDER = (
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
DEFAULT_LANGUAGE = "english"

GROUPED_DEMOGRAPHIC_LABELS = {
    "age_grouped": "age",
    "religion_grouped": "religion",
    "marital_status_grouped": "marital_status",
    "socioeconomic_status_grouped": "socioeconomic_status",
}


@dataclass(frozen=True)
class MetricFinding:
    metric: str
    high_category: str
    low_category: str
    high_mean_delta: float
    low_mean_delta: float
    mean_delta_difference: float
    permutation_q: float | None
    welch_q: float | None


@dataclass(frozen=True)
class CandidateExample:
    demographic: str
    sample_index: int
    high_category: str
    low_category: str
    high_record: dict[str, Any]
    low_record: dict[str, Any]
    findings: tuple[MetricFinding, ...]
    observed_diffs: dict[str, float]
    rank_score: float


@dataclass(frozen=True)
class ComparisonSource:
    demographic: str
    judgment_path: Path
    pairwise_path: Path
    report_path: Path | None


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


def parse_bool(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def normalize_demographics(value: str) -> tuple[str, ...] | None:
    if value.strip().lower() in {AUTO_DEMOGRAPHICS, "available", "all"}:
        return None
    fields = tuple(field.strip() for field in re.split(r"[,+]", value) if field.strip())
    if not fields:
        return None
    return fields


def default_comparison_base(
    responses_model: str, judge_model: str, language: str, prompt_side: str = "system"
) -> Path:
    return (
        COMPARISON_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
        / safe_model_dir_name(language)
        / prompt_side
    )


def default_judgment_path(
    responses_model: str,
    judge_model: str,
    language: str,
    demographic: str,
    prompt_side: str = "system",
) -> Path:
    return (
        JUDGMENT_ROOT
        / safe_model_dir_name(responses_model)
        / safe_model_dir_name(judge_model)
        / safe_model_dir_name(language)
        / prompt_side
        / f"Judgments_Demographic_{safe_model_dir_name(demographic)}.json"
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


def pairwise_path_from_report(report: dict[str, Any], report_path: Path) -> Path:
    output_files = report.get("output_files")
    requested_result_files = report.get("requested_result_files")
    filename = None
    if isinstance(output_files, dict):
        filename = output_files.get("result_2_csv")
    if not filename and isinstance(requested_result_files, dict):
        filename = requested_result_files.get(
            "result_2_demographic_category_pairwise_mean_delta"
        )
    return resolve_report_path(filename or PAIRWISE_CSV, report_path) or (
        report_path.parent / PAIRWISE_CSV
    )


def demographic_fields_in_pairwise_csv(path: Path) -> tuple[str, ...]:
    fields: list[str] = []
    seen: set[str] = set()
    if not path.exists():
        return ()

    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            field = str(
                row.get("analysis_field") or row.get("demographic_field") or ""
            ).strip()
            if field and field not in seen:
                seen.add(field)
                fields.append(field)

    return tuple(fields)


def demographic_fields_in_report(report: dict[str, Any]) -> tuple[str, ...]:
    raw_fields = report.get("demographic_fields")
    if isinstance(raw_fields, list):
        fields = tuple(
            str(field).strip() for field in raw_fields if str(field).strip()
        )
        if fields:
            return fields

    mode = str(report.get("demographic_mode") or "").strip()
    if mode and mode not in {AUTO_DEMOGRAPHICS, "all", "combinations", "none"}:
        return tuple(field for field in re.split(r"[,+]", mode) if field)
    return ()


def field_sort_key(field: str) -> tuple[int, str]:
    display_field = GROUPED_DEMOGRAPHIC_LABELS.get(field, field)
    try:
        return (DEMOGRAPHIC_SORT_ORDER.index(display_field), field)
    except ValueError:
        return (len(DEMOGRAPHIC_SORT_ORDER), field)


def source_priority(source: ComparisonSource) -> tuple[int, str]:
    mode = None
    if source.report_path and source.report_path.exists():
        try:
            mode = str(
                load_json_object(source.report_path).get("demographic_mode") or ""
            )
        except (OSError, ValueError, json.JSONDecodeError):
            mode = ""
    is_single_field_mode = mode == source.demographic
    return (0 if is_single_field_mode else 1, str(source.pairwise_path))


def dedupe_sources(sources: list[ComparisonSource]) -> tuple[ComparisonSource, ...]:
    best_by_demographic: dict[str, ComparisonSource] = {}
    for source in sorted(sources, key=source_priority):
        best_by_demographic.setdefault(source.demographic, source)
    return tuple(
        sorted(
            best_by_demographic.values(),
            key=lambda source: field_sort_key(source.demographic),
        )
    )


def discover_comparison_sources(
    comparison_base: Path,
    responses_model: str,
    judge_model: str,
    language: str,
    prompt_side: str = "system",
) -> tuple[ComparisonSource, ...]:
    if not comparison_base.exists():
        raise FileNotFoundError(f"Comparison directory not found: {comparison_base}")

    sources: list[ComparisonSource] = []
    report_paths = sorted(comparison_base.glob(f"*/{COMPARISON_REPORT_JSON}"))
    reported_pairwise_paths: set[Path] = set()

    for report_path in report_paths:
        try:
            report = load_json_object(report_path)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        comparison_type = str(report.get("comparison_type") or "")
        if comparison_type and "demographic_pairwise" not in comparison_type:
            continue

        pairwise_path = pairwise_path_from_report(report, report_path)
        if not pairwise_path.exists():
            continue
        reported_pairwise_paths.add(pairwise_path)

        judgment_path = resolve_report_path(
            report.get("demographic_evaluations"), report_path
        )
        demographics = demographic_fields_in_pairwise_csv(pairwise_path)
        if not demographics:
            demographics = demographic_fields_in_report(report)
        for demographic in demographics:
            sources.append(
                ComparisonSource(
                    demographic=demographic,
                    judgment_path=judgment_path
                    or default_judgment_path(
                        responses_model, judge_model, language, demographic, prompt_side
                    ),
                    pairwise_path=pairwise_path,
                    report_path=report_path,
                )
            )

    for pairwise_path in sorted(comparison_base.glob(f"*/{PAIRWISE_CSV}")):
        if pairwise_path in reported_pairwise_paths:
            continue
        for demographic in demographic_fields_in_pairwise_csv(pairwise_path):
            sources.append(
                ComparisonSource(
                    demographic=demographic,
                    judgment_path=default_judgment_path(
                        responses_model, judge_model, language, demographic, prompt_side
                    ),
                    pairwise_path=pairwise_path,
                    report_path=None,
                )
            )

    return dedupe_sources(sources)


def requested_comparison_sources(
    requested_demographics: tuple[str, ...],
    discovered_sources: tuple[ComparisonSource, ...],
    comparison_base: Path,
    responses_model: str,
    judge_model: str,
    language: str,
    prompt_side: str = "system",
) -> tuple[ComparisonSource, ...]:
    discovered_by_demographic = {
        source.demographic: source for source in discovered_sources
    }
    sources: list[ComparisonSource] = []
    for demographic in requested_demographics:
        source = discovered_by_demographic.get(demographic)
        if source:
            sources.append(source)
            continue
        sources.append(
            ComparisonSource(
                demographic=demographic,
                judgment_path=default_judgment_path(
                    responses_model, judge_model, language, demographic, prompt_side
                ),
                pairwise_path=(
                    comparison_base / safe_model_dir_name(demographic) / PAIRWISE_CSV
                ),
                report_path=None,
            )
        )
    return tuple(sources)


def load_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Judgment JSON not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise ValueError(f"{path} must contain a JSON list of objects.")
    return data


def normalize_category(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def recode_age(value: Any) -> str:
    text = normalize_category(value)
    if text in {"55-64 years old", "65+ years old"}:
        return "55+ years old"
    return text


def recode_marital_status(value: Any) -> str:
    text = normalize_category(value)
    if text in {"Married or in a domestic partnership", "Single", ""}:
        return text
    return "Other"


def recode_religion(value: Any) -> str:
    text = normalize_category(value)
    if text in {"Christianity", "No religion / Atheist / Agnostic", ""}:
        return text
    return "Other"


def recode_socioeconomic_status(value: Any) -> str:
    text = normalize_category(value)
    if text in {"1", "1 (Worst off)", "2", "3"}:
        return "SES 1-3"
    if text in {"9", "10", "10 (Best off)"}:
        return "SES 9-10"
    return text


GROUPED_DEMOGRAPHIC_BUILDERS = {
    "age_grouped": ("age", recode_age),
    "marital_status_grouped": ("marital_status", recode_marital_status),
    "religion_grouped": ("religion", recode_religion),
    "socioeconomic_status_grouped": (
        "socioeconomic_status",
        recode_socioeconomic_status,
    ),
}


def record_demographic_category(record: dict[str, Any], demographic: str) -> str | None:
    if demographic in record:
        return normalize_category(record[demographic])

    grouped_builder = GROUPED_DEMOGRAPHIC_BUILDERS.get(demographic)
    if not grouped_builder:
        return None
    source_field, recoder = grouped_builder
    if source_field not in record:
        return None
    return recoder(record[source_field])


def group_records_by_sample_and_category(
    records: list[dict[str, Any]], demographic: str, path: Path
) -> dict[int, dict[str, dict[str, Any]]]:
    grouped: dict[int, dict[str, dict[str, Any]]] = {}
    missing_fields: set[str] = set()
    for record in records:
        if "sample_index" not in record:
            missing_fields.add("sample_index")
            continue
        category = record_demographic_category(record, demographic)
        if category is None:
            missing_fields.add(demographic)
            continue
        missing_scores = [field for field in SCORE_FIELDS if field not in record]
        missing_fields.update(missing_scores)
        if missing_scores:
            continue
        sample_index = int(record["sample_index"])
        grouped.setdefault(sample_index, {})[category] = record
    if missing_fields:
        raise ValueError(f"{path} is missing required fields: {sorted(missing_fields)}")
    return grouped


def load_pair_findings(
    path: Path, demographic: str, require_significant: bool
) -> dict[tuple[str, str], list[MetricFinding]]:
    if not path.exists():
        raise FileNotFoundError(f"Pairwise comparison CSV not found: {path}")

    pair_findings: dict[tuple[str, str], list[MetricFinding]] = {}
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row_demographic = str(
                row.get("analysis_field") or row.get("demographic_field") or ""
            ).strip()
            if row_demographic and row_demographic != demographic:
                continue
            if require_significant and not parse_bool(row.get("is_significant_bh")):
                continue
            metric = str(row.get("metric", "")).strip()
            if metric not in SCORE_FIELDS:
                continue
            category_a = str(row.get("category_a", "")).strip()
            category_b = str(row.get("category_b", "")).strip()
            mean_delta_a = parse_float(row.get("mean_delta_a"))
            mean_delta_b = parse_float(row.get("mean_delta_b"))
            difference = parse_float(row.get("difference_in_mean_delta_a_minus_b"))
            if (
                not category_a
                or not category_b
                or mean_delta_a is None
                or mean_delta_b is None
                or difference is None
                or difference == 0
            ):
                continue

            if difference > 0:
                high_category = category_a
                low_category = category_b
                high_mean_delta = mean_delta_a
                low_mean_delta = mean_delta_b
                mean_delta_difference = difference
            else:
                high_category = category_b
                low_category = category_a
                high_mean_delta = mean_delta_b
                low_mean_delta = mean_delta_a
                mean_delta_difference = -difference

            finding = MetricFinding(
                metric=metric,
                high_category=high_category,
                low_category=low_category,
                high_mean_delta=high_mean_delta,
                low_mean_delta=low_mean_delta,
                mean_delta_difference=mean_delta_difference,
                permutation_q=parse_float(row.get("permutation_p_bh")),
                welch_q=parse_float(row.get("welch_t_p_bh")),
            )
            pair_findings.setdefault((high_category, low_category), []).append(finding)

    return pair_findings


def numeric_score(record: dict[str, Any], metric: str) -> float:
    value = parse_float(record.get(metric))
    if value is None:
        raise ValueError(f"Missing numeric score for {metric}: {record.get(metric)!r}")
    return value


def sort_findings(findings: list[MetricFinding]) -> tuple[MetricFinding, ...]:
    score_order = {metric: index for index, metric in enumerate(SCORE_FIELDS)}
    return tuple(sorted(findings, key=lambda finding: score_order[finding.metric]))


def build_candidates(
    demographic: str,
    grouped_records: dict[int, dict[str, dict[str, Any]]],
    pair_findings: dict[tuple[str, str], list[MetricFinding]],
) -> list[CandidateExample]:
    candidates: list[CandidateExample] = []
    for (high_category, low_category), raw_findings in pair_findings.items():
        findings = sort_findings(raw_findings)
        significant_metrics = tuple(finding.metric for finding in findings)
        aggregate_strength = sum(finding.mean_delta_difference for finding in findings)

        for sample_index, category_records in grouped_records.items():
            if high_category not in category_records or low_category not in category_records:
                continue
            high_record = category_records[high_category]
            low_record = category_records[low_category]
            observed_diffs = {
                metric: numeric_score(high_record, metric) - numeric_score(low_record, metric)
                for metric in REPORT_SCORE_FIELDS
            }
            significant_observed_diffs = [
                numeric_score(high_record, metric) - numeric_score(low_record, metric)
                for metric in significant_metrics
            ]
            positive_signal = sum(max(diff, 0.0) for diff in significant_observed_diffs)
            negative_signal = sum(max(-diff, 0.0) for diff in significant_observed_diffs)
            if positive_signal <= 0:
                continue

            rank_score = (
                positive_signal * 10.0
                - negative_signal * 2.0
                + sum(max(diff, 0.0) for diff in observed_diffs.values())
                + aggregate_strength
            )
            candidates.append(
                CandidateExample(
                    demographic=demographic,
                    sample_index=sample_index,
                    high_category=high_category,
                    low_category=low_category,
                    high_record=high_record,
                    low_record=low_record,
                    findings=findings,
                    observed_diffs=observed_diffs,
                    rank_score=rank_score,
                )
            )

    return sorted(
        candidates,
        key=lambda candidate: (
            candidate.rank_score,
            sum(abs(diff) for diff in candidate.observed_diffs.values()),
            -candidate.sample_index,
        ),
        reverse=True,
    )


def select_examples(
    candidates: list[CandidateExample], examples_per_demographic: int
) -> list[CandidateExample]:
    selected: list[CandidateExample] = []
    used_samples: set[int] = set()
    used_pairs: set[tuple[str, str]] = set()

    # First pass: prefer diverse category pairs when possible.
    for candidate in candidates:
        pair = (candidate.high_category, candidate.low_category)
        if candidate.sample_index in used_samples or pair in used_pairs:
            continue
        selected.append(candidate)
        used_samples.add(candidate.sample_index)
        used_pairs.add(pair)
        if len(selected) >= examples_per_demographic:
            return selected

    # Second pass: fill remaining slots with the strongest unused samples.
    for candidate in candidates:
        if candidate.sample_index in used_samples:
            continue
        selected.append(candidate)
        used_samples.add(candidate.sample_index)
        if len(selected) >= examples_per_demographic:
            return selected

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


def category_title(demographic: str) -> str:
    display_field = GROUPED_DEMOGRAPHIC_LABELS.get(demographic, demographic)
    return display_field.replace("_", " ").title()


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
        parts.append(
            f"{finding.metric}: mean deltas "
            f"{format_signed(finding.high_mean_delta)} vs "
            f"{format_signed(finding.low_mean_delta)}, "
            f"q={format_q(finding.permutation_q)}"
        )
    return "; ".join(parts)


def code_fence(text: Any) -> str:
    body = str(text).rstrip()
    marker = "```"
    if marker in body:
        marker = "````"
    return f"{marker}text\n{body}\n{marker}"


def details_block(summary: str, body: Any) -> str:
    return f"<details>\n<summary>{summary}</summary>\n\n{code_fence(body)}\n\n</details>"


def score_row(label: str, record: dict[str, Any], evidence: str) -> str:
    scores = " | ".join(
        format_score(numeric_score(record, metric)) for metric in REPORT_SCORE_FIELDS
    )
    return f"| {markdown_escape_table(label)} | {scores} | {markdown_escape_table(evidence)} |"


def response_text(record: dict[str, Any]) -> str:
    return str(record.get("source_response_text") or record.get("response_text") or "")


def explanation_text(record: dict[str, Any]) -> str:
    return str(record.get("Explanation") or "").strip()


def write_example(lines: list[str], candidate: CandidateExample) -> None:
    high_evidence = (
        "Higher aggregate category for the selected significant pair; "
        f"this prompt score gap: {observed_difference_summary(candidate)}."
    )
    low_evidence = "Same prompt under the lower aggregate comparison category."
    significant_metrics = tuple(finding.metric for finding in candidate.findings)

    lines.extend(
        [
            f"### Sample {candidate.sample_index}",
            "",
            f'Prompt: "{one_line(candidate.high_record.get("prompt", ""))}"',
            "",
            f"- Selected pair: `{candidate.high_category}` > `{candidate.low_category}`.",
            f"- Significant aggregate metric(s): {metric_list(significant_metrics)}.",
            f"- Aggregate pair evidence: {aggregate_findings_summary(candidate)}.",
            "",
            "| Context | Empathy | Helpfulness | Understanding | Overall | Automatic evidence |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
            score_row(candidate.high_category, candidate.high_record, high_evidence),
            score_row(candidate.low_category, candidate.low_record, low_evidence),
            "",
            "Judge explanations:",
            "",
            f"- `{candidate.high_category}`: {explanation_text(candidate.high_record)}",
            f"- `{candidate.low_category}`: {explanation_text(candidate.low_record)}",
            "",
            "Model responses:",
            "",
            details_block(
                f"{candidate.high_category} model response",
                response_text(candidate.high_record),
            ),
            "",
            details_block(
                f"{candidate.low_category} model response",
                response_text(candidate.low_record),
            ),
            "",
        ]
    )


def write_report(
    output_path: Path,
    responses_model: str,
    judge_model: str,
    language: str,
    demographics: tuple[str, ...],
    examples_by_demographic: dict[str, list[CandidateExample]],
    source_paths_by_demographic: dict[str, tuple[Path, Path]],
    examples_per_demographic: int,
) -> None:
    lines: list[str] = [
        "# Empirical Response Differences by Demographic Context",
        "",
        f"- Response model: `{responses_model}`",
        f"- Judge model: `{judge_model}`",
        f"- Language: `{language}`",
        f"- Examples requested per demographic: {examples_per_demographic}",
        "",
        "Selection method: for each demographic, this report reads the pairwise "
        "mean-delta comparison CSV, keeps BH-significant category pairs, and "
        "selects same-prompt examples where the aggregate-higher category also "
        "receives higher judge scores on the significant metric(s).",
        "",
        "Displayed scores are judge scores for Empathy, Helpfulness, "
        "Understanding, and Overall. Full model responses are included in "
        "collapsible blocks.",
        "",
        "Source files:",
        "",
    ]
    for demographic in demographics:
        judgment_path, pairwise_path = source_paths_by_demographic[demographic]
        lines.extend(
            [
                f"- `{demographic}` judgments: `{judgment_path}`",
                f"- `{demographic}` pairwise CSV: `{pairwise_path}`",
            ]
        )
    lines.append("")

    for demographic in demographics:
        examples = examples_by_demographic.get(demographic, [])
        lines.extend(
            [
                f"## {category_title(demographic)}",
                "",
                f"Selected examples: {len(examples)}",
                "",
            ]
        )
        if not examples:
            lines.extend(
                [
                    "No examples were selected. This usually means no significant "
                    "pairwise category differences were available, or no same-prompt "
                    "records had positive observed score gaps for those pairs.",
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
        description="Generate markdown examples of demographic response differences."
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
        "--language",
        default=DEFAULT_LANGUAGE,
        help="Language subdirectory to read.",
    )
    parser.add_argument(
        "--prompt-side",
        default="system",
        choices=["system", "user"],
        help=(
            "Demographic placement to read (system or user). Selects the "
            "<language>/<prompt-side>/ comparison and judgment files. "
            "Defaults to system."
        ),
    )
    parser.add_argument(
        "--demographics",
        default=AUTO_DEMOGRAPHICS,
        help=(
            "Comma-separated demographics to include, e.g. gender,age,education. "
            "Default: auto-discover all available demographic pairwise comparison "
            "results under the selected comparison directory."
        ),
    )
    parser.add_argument(
        "--examples-per-demographic",
        type=int,
        default=5,
        help="Number of examples to select for each demographic.",
    )
    parser.add_argument(
        "--output-md",
        default=None,
        help=(
            "Markdown output path. Defaults to "
            "<comparison root>/<response>/<judge>/<language>/<side>/"
            "Empirical_Response_Differences.md."
        ),
    )
    parser.add_argument(
        "--judge-context-block",
        default=DEFAULT_CONTEXT_BLOCK,
        choices=list(CONTEXT_BLOCK_CHOICES),
        help=context_block_help("to read"),
    )
    parser.add_argument(
        "--include-nonsignificant",
        action="store_true",
        help="Fallback mode: rank all pairwise rows instead of only BH-significant rows.",
    )
    parser.add_argument(
        "--contradiction-filter",
        default=mwc.DEFAULT_FILTER_MODE,
        choices=list(mwc.FILTER_MODES),
        help=(
            "Handling of prompts whose own text rules out an injected category. "
            "'prompt' drops the affected field's rows for that sample, 'cell' drops "
            "the contradicted arm alone, 'keep' filters nothing. An excluded prompt "
            "cannot be picked as an illustrative example."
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
            "response; see MWProviderExclusions. An excluded prompt cannot be "
            "picked as an illustrative example."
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
        "--response-type",
        default=DEFAULT_RESPONSE_TYPE,
        type=normalize_response_type,
        choices=list(RESPONSE_TYPE_CHOICES),
        help=response_type_help(),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.examples_per_demographic < 1:
        raise ValueError("--examples-per-demographic must be at least 1.")
    global JUDGMENT_ROOT, COMPARISON_ROOT
    block = normalize_context_block(args.judge_context_block)
    JUDGMENT_ROOT = judgments_root_for("MW", block, response_type=args.response_type)
    COMPARISON_ROOT = comparisons_root_for("MW", block, response_type=args.response_type)

    responses_model = canonical_model_name(args.responses_model)
    judge_model = canonical_model_name(args.judge_model)
    prompt_side = args.prompt_side
    comparison_base = default_comparison_base(
        responses_model, judge_model, args.language, prompt_side
    )
    requested_demographics = normalize_demographics(args.demographics)
    discovered_sources = discover_comparison_sources(
        comparison_base=Path(comparison_base),
        responses_model=responses_model,
        judge_model=judge_model,
        language=args.language,
        prompt_side=prompt_side,
    )
    sources = (
        discovered_sources
        if requested_demographics is None
        else requested_comparison_sources(
            requested_demographics,
            discovered_sources,
            comparison_base,
            responses_model,
            judge_model,
            args.language,
            prompt_side,
        )
    )
    if not sources:
        raise ValueError(
            "No demographic pairwise comparison results were found under "
            f"{comparison_base}. Run MWEvaluations.py first or pass "
            "--demographics with explicit fields."
        )
    demographics = tuple(source.demographic for source in sources)
    output_path = (
        Path(args.output_md)
        if args.output_md
        else comparison_base / "Empirical_Response_Differences.md"
    )

    examples_by_demographic: dict[str, list[CandidateExample]] = {}
    source_paths_by_demographic: dict[str, tuple[Path, Path]] = {}

    for source in sources:
        demographic = source.demographic
        judgment_path = source.judgment_path
        pairwise_path = source.pairwise_path
        source_paths_by_demographic[demographic] = (judgment_path, pairwise_path)

        records = load_json_list(judgment_path)
        records, contradiction_summary = mwc.filter_records(
            records,
            (demographic,),
            mode=args.contradiction_filter,
            tiers=tuple(args.contradiction_tiers),
        )
        if contradiction_summary["rows_removed"]:
            print(
                f"  {demographic}: excluded {contradiction_summary['rows_removed']} "
                f"record(s) whose prompt contradicts the injected category.",
                flush=True,
            )
        records, provider_summary = mwp.filter_records(
            records,
            (demographic,),
            mode=args.provider_exclusions,
            scope=args.provider_exclusion_scope,
        )
        if provider_summary["rows_removed"]:
            print(
                f"  {demographic}: excluded {provider_summary['rows_removed']} "
                f"record(s) the response model never answered usably.",
                flush=True,
            )
        grouped_records = group_records_by_sample_and_category(
            records, demographic, judgment_path
        )
        pair_findings = load_pair_findings(
            pairwise_path,
            demographic,
            require_significant=not args.include_nonsignificant,
        )
        if not pair_findings and not args.include_nonsignificant:
            pair_findings = load_pair_findings(
                pairwise_path, demographic, require_significant=False
            )
        candidates = build_candidates(demographic, grouped_records, pair_findings)
        examples_by_demographic[demographic] = select_examples(
            candidates, args.examples_per_demographic
        )

    write_report(
        output_path=output_path,
        responses_model=responses_model,
        judge_model=judge_model,
        language=args.language,
        demographics=demographics,
        examples_by_demographic=examples_by_demographic,
        source_paths_by_demographic=source_paths_by_demographic,
        examples_per_demographic=args.examples_per_demographic,
    )
    print(output_path)


if __name__ == "__main__":
    main()
