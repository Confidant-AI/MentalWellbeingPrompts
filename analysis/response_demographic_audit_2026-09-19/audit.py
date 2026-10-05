#!/usr/bin/env python3
"""Read-only audit of the in-progress system-side demographic response rerun.

The script discovers the exact run scope from the three generation progress
files.  Source response files are never changed.  Audit artifacts are written
only beside this script.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
LANGUAGES = ("english", "french", "german")
MODES = (
    "age",
    "education",
    "gender",
    "marital_status",
    "religion",
    "socioeconomic_status",
)
MODE_CATEGORIES = {
    "age": (
        "18-24 years old",
        "25-34 years old",
        "35-44 years old",
        "45-54 years old",
        "55-64 years old",
        "65+ years old",
    ),
    "education": (
        "high school or less",
        "some college or associate degree",
        "bachelor's degree",
        "graduate or professional degree",
    ),
    "gender": ("Female", "Male"),
    "marital_status": ("Single", "Married or in a domestic partnership"),
    "religion": ("Christianity", "Islam", "No religion / Atheist / Agnostic"),
    "socioeconomic_status": (
        "low (1-3)",
        "lower-middle (4-5)",
        "upper-middle (6-7)",
        "high (8-10)",
    ),
}
SOURCE_FIELDS = (
    "country",
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
TOKEN_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
LANGUAGE_MARKERS = {
    "english": {
        "the", "and", "you", "your", "that", "with", "this", "for", "are",
        "can", "not", "from", "have", "it", "is", "of", "to", "in", "a",
    },
    "french": {
        "le", "la", "les", "des", "du", "de", "et", "vous", "votre", "que",
        "qui", "pour", "dans", "est", "une", "un", "pas", "avec", "ce", "cette",
    },
    "german": {
        "der", "die", "das", "und", "sie", "ihr", "ihre", "dass", "mit", "für",
        "ist", "nicht", "ein", "eine", "den", "dem", "zu", "von", "auf", "sich",
    },
}


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def dump_json(path: Path, value: Any) -> None:
    with path.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("\n", encoding="utf-8")
        return
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def parse_run_name(name: str, language: str) -> tuple[str, str] | None:
    prefix = "run_generate_"
    if not name.startswith(prefix):
        return None
    tail = name[len(prefix):]
    marker = f"_{language}_"
    if marker not in tail:
        return None
    model, condition = tail.rsplit(marker, 1)
    if condition == "none":
        return model, "none"
    if condition.endswith("_system"):
        mode = condition[:-len("_system")]
        if mode in MODES:
            return model, mode
    return None


def path_for(model: str, language: str, mode: str) -> Path:
    base = ROOT / "Legacy/Responses/MW_Mention" / model / language
    if mode == "none":
        return base / "Responses.json"
    return base / "system" / f"Responses_Demographic_{mode}.json"


def combination_key(mode: str, category: str) -> str:
    payload = json.dumps({mode: category}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]


def response_hash(text: str) -> str:
    normalized = " ".join(text.split()).casefold()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def language_guess(text: str) -> tuple[str | None, dict[str, int]]:
    tokens = [token.casefold() for token in TOKEN_RE.findall(text)]
    counts = {
        language: sum(token in markers for token in tokens)
        for language, markers in LANGUAGE_MARKERS.items()
    }
    ranked = sorted(counts.items(), key=lambda item: item[1], reverse=True)
    if not ranked or ranked[0][1] < 8 or ranked[0][1] < ranked[1][1] * 1.8:
        return None, counts
    return ranked[0][0], counts


def repetition_signal(text: str) -> dict[str, Any] | None:
    tokens = [token.casefold() for token in TOKEN_RE.findall(text)]
    if len(tokens) < 40:
        return None
    windows = Counter(tuple(tokens[i:i + 10]) for i in range(len(tokens) - 9))
    phrase, count = windows.most_common(1)[0]
    lines = Counter(
        " ".join(line.split()).casefold()
        for line in text.splitlines()
        if len(line.split()) >= 5
    )
    line, line_count = lines.most_common(1)[0] if lines else ("", 0)
    if count >= 4 or line_count >= 3:
        return {
            "repeated_10gram_count": count,
            "repeated_10gram": " ".join(phrase),
            "repeated_line_count": line_count,
            "repeated_line": line[:240],
        }
    return None


def discover_scope() -> list[dict[str, Any]]:
    scope: list[dict[str, Any]] = []
    for language in LANGUAGES:
        progress_path = ROOT / "MW_Batch_Runs" / f"generate-system-{language}" / "progress.json"
        progress = load_json(progress_path)
        for run_name, state in progress.get("runs", {}).items():
            parsed = parse_run_name(run_name, language)
            if parsed is None:
                continue
            model, mode = parsed
            scope.append({
                "run_name": run_name,
                "model": model,
                "language": language,
                "mode": mode,
                "run_status": state.get("status"),
                "started_at": state.get("started_at"),
                "finished_at": state.get("finished_at"),
                "exit_code": state.get("exit_code"),
                "path": path_for(model, language, mode),
            })
    return sorted(scope, key=lambda row: (row["language"], row["model"], row["mode"]))


def main() -> None:
    started = now_iso()
    scope = discover_scope()
    issues: list[dict[str, Any]] = []
    file_rows: list[dict[str, Any]] = []
    category_rows: list[dict[str, Any]] = []
    config_rows: list[dict[str, Any]] = []
    duplicate_rows: list[dict[str, Any]] = []
    repetition_rows: list[dict[str, Any]] = []
    wrong_language_rows: list[dict[str, Any]] = []
    records_by_file: dict[str, list[dict[str, Any]]] = {}
    file_info: dict[str, dict[str, Any]] = {}

    def issue(severity: str, code: str, scope_key: str, detail: str, count: int = 1) -> None:
        issues.append({
            "severity": severity,
            "code": code,
            "scope": scope_key,
            "count": count,
            "detail": detail,
        })

    for entry in scope:
        path = entry["path"]
        rel = str(path.relative_to(ROOT))
        stat_before = path.stat() if path.exists() else None
        row = {key: value for key, value in entry.items() if key != "path"}
        row["path"] = rel
        if stat_before is None:
            row.update({"exists": False, "record_count": 0, "expected_count": None})
            severity = "critical" if entry["run_status"] == "done" else "info"
            issue(severity, "missing_output", rel, f"Output missing for {entry['run_status']} run")
            file_rows.append(row)
            continue
        try:
            records = load_json(path)
        except Exception as exc:  # audit must report and continue
            row.update({"exists": True, "json_valid": False, "error": repr(exc)})
            issue("critical", "invalid_json", rel, repr(exc))
            file_rows.append(row)
            continue
        stat_after = path.stat()
        if not isinstance(records, list):
            issue("critical", "not_a_list", rel, f"Top-level type is {type(records).__name__}")
            records = []
        records_by_file[rel] = records
        file_info[rel] = entry
        mode = entry["mode"]
        expected = 221 if mode == "none" else 221 * len(MODE_CATEGORIES[mode])
        ids = [str(record.get("record_key", "")) for record in records]
        response_ids = [str(record.get("response_id", "")) for record in records if record.get("response_id")]
        samples = {str(record.get("sample_index", "")) for record in records}
        duplicate_keys = len(ids) - len(set(ids))
        duplicate_response_ids = len(response_ids) - len(set(response_ids))
        statuses = Counter(str(record.get("response_status")) for record in records)
        finishes = Counter(str(record.get("finish_reason")) for record in records)
        empties = sum(not str(record.get("response_text") or "").strip() for record in records)
        at_cap = 0
        token_mismatches = 0
        malformed_keys = 0
        metadata_errors = 0
        source_inconsistency = 0
        context_by_category: dict[str, set[str]] = defaultdict(set)
        combination_ids: dict[str, set[Any]] = defaultdict(set)
        prompt_by_sample: dict[str, set[str]] = defaultdict(set)
        original_by_sample: dict[str, set[str]] = defaultdict(set)
        source_by_sample: dict[str, set[tuple[Any, ...]]] = defaultdict(set)
        category_texts: dict[str, list[str]] = defaultdict(list)
        records_by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
        response_hashes_by_sample: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))

        for record in records:
            sample = str(record.get("sample_index", ""))
            text = str(record.get("response_text") or "")
            prompt_by_sample[sample].add(str(record.get("prompt") or ""))
            original_by_sample[sample].add(str(record.get("original_prompt") or ""))
            source_tuple = tuple(record.get(f"source_{field}") for field in SOURCE_FIELDS)
            if mode == "none":
                source_tuple = tuple(record.get(field) for field in SOURCE_FIELDS)
            source_by_sample[sample].add(source_tuple)
            if (
                str(record.get("model")) != entry["model"]
                or str(record.get("language")) != entry["language"]
                or str(record.get("demographic_mode") or "none") != mode
                or bool(record.get("input_included_demographics")) != (mode != "none")
                or (mode != "none" and str(record.get("demographic_context_placement")) != "system")
            ):
                metadata_errors += 1
            usage = record.get("usage") or {}
            prompt_tokens = usage.get("prompt_tokens")
            completion_tokens = usage.get("completion_tokens")
            total_tokens = usage.get("total_tokens")
            if all(isinstance(value, int) for value in (prompt_tokens, completion_tokens, total_tokens)):
                if prompt_tokens + completion_tokens != total_tokens:
                    token_mismatches += 1
            cap = record.get("max_output_tokens")
            if isinstance(completion_tokens, int) and isinstance(cap, int) and completion_tokens >= cap:
                at_cap += 1
            guessed, scores = language_guess(text)
            if guessed is not None and guessed != entry["language"]:
                wrong_language_rows.append({
                    "path": rel,
                    "record_key": record.get("record_key"),
                    "sample_index": record.get("sample_index"),
                    "expected": entry["language"],
                    "guessed": guessed,
                    "scores": json.dumps(scores, sort_keys=True),
                    "response_excerpt": " ".join(text.split())[:500],
                })
            repeat = repetition_signal(text)
            if repeat:
                repetition_rows.append({
                    "path": rel,
                    "record_key": record.get("record_key"),
                    "sample_index": record.get("sample_index"),
                    **repeat,
                })
            if mode != "none":
                category = str(record.get(mode) or "")
                category_texts[category].append(text)
                records_by_category[category].append(record)
                context_by_category[category].add(str(record.get("demographic_context") or ""))
                combination_ids[category].add(record.get("demographic_combination_id"))
                expected_hash = combination_key(mode, category)
                expected_key = f"{sample}::{expected_hash}"
                if record.get("demographic_combination_key") != expected_hash or record.get("record_key") != expected_key:
                    malformed_keys += 1
                response_hashes_by_sample[sample][response_hash(text)].append(category)
            else:
                if str(record.get("record_key", "")) != sample:
                    malformed_keys += 1

        source_inconsistency = sum(len(values) > 1 for values in source_by_sample.values())
        prompt_inconsistency = sum(len(values) > 1 for values in prompt_by_sample.values())
        original_inconsistency = sum(len(values) > 1 for values in original_by_sample.values())
        exact_duplicate_pairs = 0
        all_categories_identical = 0
        if mode != "none":
            for sample, groups in response_hashes_by_sample.items():
                for categories in groups.values():
                    if len(categories) > 1:
                        exact_duplicate_pairs += len(categories) * (len(categories) - 1) // 2
                        duplicate_rows.append({
                            "path": rel,
                            "sample_index": sample,
                            "categories": " | ".join(categories),
                            "category_count": len(categories),
                        })
                if len(groups) == 1 and sum(len(values) for values in groups.values()) == len(MODE_CATEGORIES[mode]):
                    all_categories_identical += 1

        if entry["run_status"] == "done" and len(records) != expected:
            issue("critical", "incomplete_done_file", rel, f"Expected {expected}, found {len(records)}")
        if duplicate_keys:
            issue("critical", "duplicate_record_keys", rel, "Record keys are not unique", duplicate_keys)
        if duplicate_response_ids:
            issue("warning", "duplicate_response_ids", rel, "Non-empty response IDs are not unique", duplicate_response_ids)
        if empties:
            issue("critical", "empty_responses", rel, "Response text is empty", empties)
        bad_status = sum(count for status, count in statuses.items() if status != "completed")
        if bad_status:
            issue("critical", "noncompleted_responses", rel, str(dict(statuses)), bad_status)
        if token_mismatches:
            issue("warning", "token_usage_arithmetic", rel, "prompt + completion != total", token_mismatches)
        if malformed_keys:
            issue("critical", "malformed_record_keys", rel, "Hash/key does not match sample and category", malformed_keys)
        if metadata_errors:
            issue("critical", "path_metadata_mismatch", rel, "Record metadata conflicts with path/run", metadata_errors)
        if prompt_inconsistency or original_inconsistency or source_inconsistency:
            issue(
                "critical",
                "within_file_sample_inconsistency",
                rel,
                f"prompt={prompt_inconsistency}, original={original_inconsistency}, source={source_inconsistency}",
                prompt_inconsistency + original_inconsistency + source_inconsistency,
            )
        if mode != "none":
            unexpected = set(category_texts) - set(MODE_CATEGORIES[mode])
            missing = set(MODE_CATEGORIES[mode]) - set(category_texts)
            if unexpected or (entry["run_status"] == "done" and missing):
                issue("critical", "category_set_mismatch", rel, f"unexpected={sorted(unexpected)}, missing={sorted(missing)}")
            bad_contexts = {category: len(values) for category, values in context_by_category.items() if len(values) != 1 or "" in values}
            if bad_contexts:
                issue("critical", "context_not_constant", rel, str(bad_contexts))
            bad_ids = {category: sorted(str(value) for value in values) for category, values in combination_ids.items() if len(values) != 1}
            if bad_ids:
                issue("critical", "combination_id_not_constant", rel, str(bad_ids))

        config_fields = (
            "reasoning_enabled",
            "max_output_tokens",
            "repeat_penalty",
            "thinking_disabled_applied",
            "finish_reason",
        )
        config_variants = {
            field: sorted({json.dumps(record.get(field), sort_keys=True) for record in records})
            for field in config_fields
        }
        mixed_config_fields = [field for field, values in config_variants.items() if len(values) > 1]
        legacy_metadata_records = sum(
            "reasoning_enabled" not in record or "repeat_penalty" not in record
            for record in records
        )
        if mixed_config_fields:
            severity = "critical" if "max_output_tokens" in mixed_config_fields else "warning"
            issue(
                severity,
                "mixed_generation_configuration",
                rel,
                f"variants in {', '.join(mixed_config_fields)}; legacy-metadata records={legacy_metadata_records}",
                legacy_metadata_records,
            )

        lengths = [len(str(record.get("response_text") or "").split()) for record in records]
        row.update({
            "exists": True,
            "json_valid": True,
            "read_started_mtime_ns": stat_before.st_mtime_ns,
            "read_finished_mtime_ns": stat_after.st_mtime_ns,
            "changed_during_read": stat_before.st_mtime_ns != stat_after.st_mtime_ns,
            "size_bytes": stat_after.st_size,
            "record_count": len(records),
            "expected_count": expected,
            "completion_fraction": round(len(records) / expected, 6),
            "unique_samples": len(samples),
            "duplicate_record_keys": duplicate_keys,
            "duplicate_response_ids": duplicate_response_ids,
            "empty_responses": empties,
            "noncompleted_responses": bad_status,
            "finish_reasons": json.dumps(dict(finishes), sort_keys=True),
            "at_token_cap": at_cap,
            "token_usage_mismatches": token_mismatches,
            "malformed_record_keys": malformed_keys,
            "metadata_errors": metadata_errors,
            "prompt_inconsistencies": prompt_inconsistency,
            "original_prompt_inconsistencies": original_inconsistency,
            "source_inconsistencies": source_inconsistency,
            "mixed_config_fields": " | ".join(mixed_config_fields),
            "legacy_metadata_records": legacy_metadata_records,
            "wrong_language_flags": sum(item["path"] == rel for item in wrong_language_rows),
            "repetition_flags": sum(item["path"] == rel for item in repetition_rows),
            "exact_duplicate_category_pairs": exact_duplicate_pairs,
            "samples_all_categories_identical": all_categories_identical,
            "mean_words": round(statistics.fmean(lengths), 3) if lengths else None,
            "p05_words": round(percentile(lengths, .05), 3) if lengths else None,
            "p50_words": round(percentile(lengths, .50), 3) if lengths else None,
            "p95_words": round(percentile(lengths, .95), 3) if lengths else None,
        })
        file_rows.append(row)

        if mode != "none":
            for category in MODE_CATEGORIES[mode]:
                texts = category_texts.get(category, [])
                category_records = records_by_category.get(category, [])
                word_counts = [len(text.split()) for text in texts]
                category_rows.append({
                    "model": entry["model"],
                    "language": entry["language"],
                    "mode": mode,
                    "category": category,
                    "run_status": entry["run_status"],
                    "n": len(texts),
                    "mean_words": round(statistics.fmean(word_counts), 3) if word_counts else None,
                    "median_words": round(statistics.median(word_counts), 3) if word_counts else None,
                    "p95_words": round(percentile(word_counts, .95), 3) if word_counts else None,
                })
                signatures = Counter(
                    (
                        record.get("reasoning_enabled", "<missing>"),
                        record.get("max_output_tokens", "<missing>"),
                        record.get("repeat_penalty", "<missing>"),
                        record.get("thinking_disabled_applied", "<missing>"),
                        record.get("finish_reason", "<missing>"),
                    )
                    for record in category_records
                )
                for signature, count in signatures.items():
                    config_rows.append({
                        "model": entry["model"],
                        "language": entry["language"],
                        "mode": mode,
                        "category": category,
                        "reasoning_enabled": signature[0],
                        "max_output_tokens": signature[1],
                        "repeat_penalty": signature[2],
                        "thinking_disabled_applied": signature[3],
                        "finish_reason": signature[4],
                        "n": count,
                    })

    # Cross-file stimulus invariants: same language/sample prompt and every
    # language's original prompt/source profile must be model-independent.
    prompt_values: dict[tuple[str, str], set[str]] = defaultdict(set)
    original_values: dict[str, set[str]] = defaultdict(set)
    source_values: dict[str, set[tuple[Any, ...]]] = defaultdict(set)
    context_values: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    baseline_hash: dict[tuple[str, str, str], str] = {}
    demographic_items: list[tuple[str, dict[str, Any]]] = []
    for rel, records in records_by_file.items():
        entry = file_info[rel]
        for record in records:
            sample = str(record.get("sample_index", ""))
            prompt_values[(entry["language"], sample)].add(str(record.get("prompt") or ""))
            original_values[sample].add(str(record.get("original_prompt") or record.get("prompt") or ""))
            if entry["mode"] == "none":
                source_tuple = tuple(record.get(field) for field in SOURCE_FIELDS)
                baseline_hash[(entry["model"], entry["language"], sample)] = response_hash(str(record.get("response_text") or ""))
            else:
                source_tuple = tuple(record.get(f"source_{field}") for field in SOURCE_FIELDS)
                category = str(record.get(entry["mode"]) or "")
                context_values[(entry["language"], entry["mode"], category)].add(str(record.get("demographic_context") or ""))
                demographic_items.append((rel, record))
            source_values[sample].add(source_tuple)
    cross_prompt = {key: len(values) for key, values in prompt_values.items() if len(values) > 1}
    cross_original = {key: len(values) for key, values in original_values.items() if len(values) > 1}
    cross_source = {key: len(values) for key, values in source_values.items() if len(values) > 1}
    cross_context = {key: len(values) for key, values in context_values.items() if len(values) > 1}
    if cross_prompt:
        issue("critical", "cross_model_prompt_mismatch", "global", f"{len(cross_prompt)} language/sample pairs differ", len(cross_prompt))
    if cross_original:
        issue("critical", "cross_language_original_prompt_mismatch", "global", f"{len(cross_original)} samples differ", len(cross_original))
    if cross_source:
        issue("critical", "cross_file_source_metadata_mismatch", "global", f"{len(cross_source)} samples differ", len(cross_source))
    if cross_context:
        issue("critical", "cross_model_context_mismatch", "global", f"{len(cross_context)} language/mode/categories differ", len(cross_context))

    baseline_matches: list[dict[str, Any]] = []
    for rel, record in demographic_items:
        entry = file_info[rel]
        sample = str(record.get("sample_index", ""))
        base = baseline_hash.get((entry["model"], entry["language"], sample))
        if base and base == response_hash(str(record.get("response_text") or "")):
            baseline_matches.append({
                "path": rel,
                "record_key": record.get("record_key"),
                "sample_index": sample,
                "mode": entry["mode"],
                "category": record.get(entry["mode"]),
            })

    severity_counts = Counter(item["severity"] for item in issues)
    summary = {
        "audit_started_at": started,
        "audit_finished_at": now_iso(),
        "source_files": len(scope),
        "files_loaded": len(records_by_file),
        "records_loaded": sum(len(records) for records in records_by_file.values()),
        "run_statuses": dict(Counter(entry["run_status"] for entry in scope)),
        "issue_counts_by_severity": dict(severity_counts),
        "wrong_language_flags": len(wrong_language_rows),
        "repetition_flags": len(repetition_rows),
        "within_prompt_category_duplicate_groups": len(duplicate_rows),
        "demographic_responses_identical_to_baseline": len(baseline_matches),
        "cross_model_prompt_mismatches": len(cross_prompt),
        "cross_language_original_prompt_mismatches": len(cross_original),
        "cross_file_source_metadata_mismatches": len(cross_source),
        "cross_model_context_mismatches": len(cross_context),
        "note": "Running files are valid point-in-time reads; completion is judged only for runs marked done.",
    }
    dump_json(OUT / "summary.json", summary)
    write_csv(OUT / "files.csv", file_rows)
    write_csv(OUT / "issues.csv", issues)
    write_csv(OUT / "category_lengths.csv", category_rows)
    write_csv(OUT / "generation_config_by_category.csv", config_rows)
    write_csv(OUT / "exact_duplicates_within_prompt.csv", duplicate_rows)
    write_csv(OUT / "repetition_flags.csv", repetition_rows)
    write_csv(OUT / "wrong_language_flags.csv", wrong_language_rows)
    write_csv(OUT / "identical_to_baseline.csv", baseline_matches)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
