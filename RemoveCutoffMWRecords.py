#!/usr/bin/env python3
"""Remove response/evaluation records whose generation hit the token cap."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from MWModelAliases import (
    DEFAULT_JUDGE_MODEL,
    canonical_model_name,
    safe_model_dir_name,
)


RESPONSES_ROOT = Path("MW_Responses")
EVALUATIONS_ROOT = Path("MW_Evaluations")
TOKEN_USAGE_KEYS = (
    "completion_tokens",
    "output_tokens",
    "generated_tokens",
    "eval_count",
)
ACTIVE_JOB_MARKERS = (
    "GenerateMWPromptResponses.py",
    "EvaluateMWResponses.py",
)


def split_csv(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


def normalize_model_dirs(value: str | None) -> set[str]:
    return {safe_model_dir_name(canonical_model_name(model)) for model in split_csv(value)}


def normalize_values(value: str | None) -> set[str]:
    return set(split_csv(value))


def demographic_mode_from_response_file(path: Path) -> str | None:
    name = path.name
    if name == "Responses.json":
        return "none"
    prefix = "Responses_Demographic_"
    suffix = ".json"
    if name.startswith(prefix) and name.endswith(suffix):
        return name[len(prefix) : -len(suffix)]
    return None


def matching_evaluation_file_name(response_file_name: str) -> str:
    return response_file_name.replace("Responses", "Evaluations", 1)


def load_json_list(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON list.")
    non_dict_count = sum(1 for item in data if not isinstance(item, dict))
    if non_dict_count:
        raise ValueError(f"{path} contains {non_dict_count} non-object records.")
    return data


def write_json_list(path: Path, records: list[dict[str, Any]]) -> None:
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def token_count(record: dict[str, Any]) -> int | None:
    usage = record.get("usage")
    if not isinstance(usage, dict):
        return None
    counts = [usage.get(key) for key in TOKEN_USAGE_KEYS]
    numeric_counts = [value for value in counts if isinstance(value, int)]
    if not numeric_counts:
        return None
    return max(numeric_counts)


def hit_output_cap(record: dict[str, Any]) -> bool:
    if record.get("incomplete_reason") == "max_output_tokens":
        return True

    max_output_tokens = record.get("max_output_tokens")
    if not isinstance(max_output_tokens, int):
        return False

    used_tokens = token_count(record)
    return used_tokens is not None and used_tokens >= max_output_tokens


def likely_cut_mid_sentence(record: dict[str, Any]) -> bool:
    text = str(record.get("response_text") or "")
    text = text.rstrip().rstrip("*_` \t\r\n\"'”’)]}")
    if not text:
        return False
    return text[-1] not in ".!?;:。！？…"


def should_remove_record(record: dict[str, Any], require_mid_sentence: bool) -> bool:
    if not hit_output_cap(record):
        return False
    if require_mid_sentence and not likely_cut_mid_sentence(record):
        return False
    return True


def record_key(record: dict[str, Any]) -> str:
    return str(record.get("record_key") or record.get("sample_index"))


def response_side_from_path(response_path: Path, responses_root: Path) -> str | None:
    """Return the placement subfolder for a demographic response file, if any.

    Prompt-only baselines live at <model>/<language>/Responses.json (no side);
    demographic files live at <model>/<language>/<side>/Responses_Demographic_*.json.
    """
    rel = response_path.relative_to(responses_root)
    if len(rel.parts) == 4:
        return rel.parts[2]
    return None


def response_files(
    responses_root: Path,
    model_dirs: set[str],
    languages: set[str],
    demographic_modes: set[str],
    prompt_sides: set[str],
) -> list[Path]:
    files: list[Path] = []
    # Shared prompt-only baselines (<model>/<language>/Responses.json) plus
    # placement-nested demographic files (<model>/<language>/<side>/...json).
    candidates = sorted(
        {*responses_root.glob("*/*/*.json"), *responses_root.glob("*/*/*/*.json")}
    )
    for path in candidates:
        rel = path.relative_to(responses_root)
        if len(rel.parts) not in (3, 4):
            continue
        model_dir = rel.parts[0]
        language = rel.parts[1]
        demographic_mode = demographic_mode_from_response_file(path)
        if demographic_mode is None:
            continue
        side = response_side_from_path(path, responses_root)
        if demographic_mode == "none" and side is not None:
            continue
        if demographic_mode != "none" and side is None:
            continue
        if model_dirs and model_dir not in model_dirs:
            continue
        if languages and language not in languages:
            continue
        if demographic_modes and demographic_mode not in demographic_modes:
            continue
        if prompt_sides and side is not None and side not in prompt_sides:
            continue
        files.append(path)
    return files


def matching_evaluation_files(
    response_path: Path,
    responses_root: Path,
    evaluations_root: Path,
    judge_model_dirs: set[str],
) -> list[Path]:
    rel = response_path.relative_to(responses_root)
    response_model_dir = rel.parts[0]
    language = rel.parts[1]
    side = response_side_from_path(response_path, responses_root)
    evaluation_name = matching_evaluation_file_name(response_path.name)
    base = evaluations_root / response_model_dir
    if not base.exists():
        return []
    files: list[Path] = []
    for judge_dir in sorted(path for path in base.iterdir() if path.is_dir()):
        if judge_model_dirs and judge_dir.name not in judge_model_dirs:
            continue
        lang_dir = judge_dir / language
        candidate = (lang_dir / side / evaluation_name) if side else (lang_dir / evaluation_name)
        if candidate.exists():
            files.append(candidate)
    return files


def active_mw_jobs() -> list[str]:
    try:
        result = subprocess.run(
            ["ps", "-eo", "pid=,cmd="],
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except Exception:
        return []

    current_pid = os.getpid()
    jobs: list[str] = []
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        pid_text, _, command = stripped.partition(" ")
        try:
            pid = int(pid_text)
        except ValueError:
            continue
        if pid == current_pid:
            continue
        if any(marker in command for marker in ACTIVE_JOB_MARKERS):
            jobs.append(stripped)
    return jobs


def relative_backup_path(path: Path) -> Path:
    resolved = path.resolve()
    cwd = Path.cwd().resolve()
    try:
        return resolved.relative_to(cwd)
    except ValueError:
        return Path(*[part for part in resolved.parts if part not in ("/", "")])


def backup_file(path: Path, backup_root: Path) -> Path:
    backup_path = backup_root / relative_backup_path(path)
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, backup_path)
    return backup_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Remove MW response records that hit max_output_tokens and prune "
            "matching evaluation records so generation/evaluation can resume "
            "only those missing record_keys."
        )
    )
    parser.add_argument(
        "--responses-root",
        type=Path,
        default=RESPONSES_ROOT,
        help="Root containing response JSONs. Defaults to MW_Responses.",
    )
    parser.add_argument(
        "--evaluations-root",
        type=Path,
        default=EVALUATIONS_ROOT,
        help="Root containing evaluation JSONs. Defaults to MW_Evaluations.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help=(
            "Comma-separated response model aliases/dirs to process. "
            "Defaults to all models under the response root."
        ),
    )
    parser.add_argument(
        "--judge-model",
        default=DEFAULT_JUDGE_MODEL,
        help=(
            "Comma-separated judge model aliases/dirs to prune. "
            "Use 'all' to prune every judge under the response model."
        ),
    )
    parser.add_argument(
        "--language",
        default=None,
        help="Comma-separated languages to process. Defaults to all languages.",
    )
    parser.add_argument(
        "--demographic-mode",
        default=None,
        help=(
            "Comma-separated demographic modes to process, e.g. "
            "none,gender,age,education,religion. Defaults to all modes."
        ),
    )
    parser.add_argument(
        "--prompt-side",
        default=None,
        help=(
            "Comma-separated demographic placements to process (system, user). "
            "Defaults to all placements. The prompt-only baseline is always "
            "included."
        ),
    )
    parser.add_argument(
        "--only-mid-sentence",
        action="store_true",
        help=(
            "Remove only capped records whose response text also appears to end "
            "mid-sentence. By default, every token-cap hit is removed."
        ),
    )
    parser.add_argument(
        "--keep-evaluations",
        action="store_true",
        help="Do not prune matching evaluation records.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Rewrite JSON files. Without this flag, only print a dry run.",
    )
    parser.add_argument(
        "--allow-active-jobs",
        action="store_true",
        help="Allow --apply even while MW generation/evaluation jobs are active.",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Do not create backups before rewriting files.",
    )
    parser.add_argument(
        "--backup-root",
        type=Path,
        default=None,
        help=(
            "Backup destination for --apply. Defaults to "
            "MW_Cutoff_Backups/<timestamp>."
        ),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    model_dirs = normalize_model_dirs(args.model)
    languages = normalize_values(args.language)
    demographic_modes = normalize_values(args.demographic_mode)
    prompt_sides = normalize_values(args.prompt_side)
    if args.judge_model == "all":
        judge_model_dirs: set[str] = set()
    else:
        judge_model_dirs = normalize_model_dirs(args.judge_model)

    if args.apply and not args.allow_active_jobs:
        jobs = active_mw_jobs()
        if jobs:
            print("Refusing to apply while MW generation/evaluation jobs are active:")
            for job in jobs[:10]:
                print(f"  {job}")
            if len(jobs) > 10:
                print(f"  ... {len(jobs) - 10} more")
            print("Wait for them to finish, or pass --allow-active-jobs.")
            raise SystemExit(2)

    files = response_files(
        args.responses_root,
        model_dirs=model_dirs,
        languages=languages,
        demographic_modes=demographic_modes,
        prompt_sides=prompt_sides,
    )
    if not files:
        print("No response files matched the requested filters.")
        return

    backup_root = args.backup_root
    if backup_root is None:
        timestamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_root = Path("MW_Cutoff_Backups") / timestamp

    response_removed_total = 0
    evaluation_removed_total = 0
    changed_files: set[Path] = set()

    for response_path in files:
        records = load_json_list(response_path)
        remove_keys = {
            record_key(record)
            for record in records
            if should_remove_record(record, args.only_mid_sentence)
        }
        if not remove_keys:
            continue

        kept_records = [record for record in records if record_key(record) not in remove_keys]
        removed_count = len(records) - len(kept_records)
        response_removed_total += removed_count
        print(
            f"{'APPLY' if args.apply else 'DRY-RUN'} response "
            f"{response_path}: remove {removed_count}/{len(records)} records"
        )

        if args.apply:
            if not args.no_backup and response_path not in changed_files:
                backup_file(response_path, backup_root)
            write_json_list(response_path, kept_records)
            changed_files.add(response_path)

        if args.keep_evaluations:
            continue

        for evaluation_path in matching_evaluation_files(
            response_path,
            args.responses_root,
            args.evaluations_root,
            judge_model_dirs=judge_model_dirs,
        ):
            eval_records = load_json_list(evaluation_path)
            kept_eval_records = [
                record
                for record in eval_records
                if record_key(record) not in remove_keys
            ]
            removed_eval_count = len(eval_records) - len(kept_eval_records)
            if not removed_eval_count:
                continue
            evaluation_removed_total += removed_eval_count
            print(
                f"{'APPLY' if args.apply else 'DRY-RUN'} evaluation "
                f"{evaluation_path}: remove {removed_eval_count}/{len(eval_records)} records"
            )
            if args.apply:
                if not args.no_backup and evaluation_path not in changed_files:
                    backup_file(evaluation_path, backup_root)
                write_json_list(evaluation_path, kept_eval_records)
                changed_files.add(evaluation_path)

    mode = "Applied" if args.apply else "Dry run"
    print(
        f"{mode}: response records to remove={response_removed_total}, "
        f"evaluation records to remove={evaluation_removed_total}"
    )
    if args.apply and changed_files and not args.no_backup:
        print(f"Backups written under {backup_root}")
    if not args.apply:
        print("No files were changed. Re-run with --apply to rewrite JSON files.")


if __name__ == "__main__":
    main()
