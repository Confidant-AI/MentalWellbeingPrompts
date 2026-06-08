#!/usr/bin/env python3
"""Run MW batch launchers sequentially and recover incomplete runs."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from MWModelAliases import canonical_model_name, safe_model_dir_name


DONE_PATTERN = re.compile(r"Done\. Wrote .* to ", re.IGNORECASE)
CD_PATTERN = re.compile(r"^cd\s+(.+)$", re.MULTILINE)
ERROR_PATTERNS = (
    "Traceback (most recent call last)",
    "ModuleNotFoundError",
    "RuntimeError",
    "ValueError",
    "Error:",
    "Exception:",
    "Failed ",
)


@dataclass(frozen=True)
class BatchRun:
    script_path: Path
    log_path: Path
    pid_path: Path
    command: str
    working_dir: Path
    required_input_path: Path | None
    output_path: Path | None
    upstream_script_path: Path | None
    upstream_log_path: Path | None


@dataclass(frozen=True)
class RunStatus:
    run: BatchRun
    status: str
    reason: str
    pid: int | None
    starts: int
    restarts: int


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return ""


def extract_assignment(script_text: str, name: str) -> Path:
    pattern = re.compile(rf"^{re.escape(name)}=(.+)$", re.MULTILINE)
    match = pattern.search(script_text)
    if not match:
        raise ValueError(f"Could not find {name}=... in launcher script.")
    return Path(match.group(1).strip().strip("'\""))


def extract_command(script_text: str) -> str:
    for line in script_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("nohup "):
            return stripped.removeprefix("nohup ").split(" > ", 1)[0].strip()
    raise ValueError("Could not find nohup command in launcher script.")


def extract_working_dir(script_text: str, script_path: Path) -> Path:
    match = CD_PATTERN.search(script_text)
    if not match:
        return script_path.parent
    return Path(match.group(1).strip().strip("'\""))


def option_value(tokens: list[str], name: str, default: str | None = None) -> str | None:
    prefix = f"{name}="
    for index, token in enumerate(tokens):
        if token == name and index + 1 < len(tokens):
            return tokens[index + 1]
        if token.startswith(prefix):
            return token.removeprefix(prefix)
    return default


def response_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return "Responses.json"
    if demographic_mode == "all":
        return "Responses_Demographic_all.json"
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Responses_Demographic_{safe_field}.json"


def evaluation_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return "Evaluations.json"
    if demographic_mode == "all":
        return "Evaluations_Demographic_all.json"
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Evaluations_Demographic_{safe_field}.json"


def launcher_filename(
    task: str,
    model: str,
    language: str,
    demographic_mode: str,
) -> str:
    return (
        f"run_{task}_"
        f"{safe_model_dir_name(model)}_"
        f"{safe_model_dir_name(language)}_"
        f"{safe_model_dir_name(demographic_mode)}.sh"
    )


def normalize_demographic_mode(include_demographics: str | None) -> str:
    if not include_demographics:
        return "none"
    requested = include_demographics.strip().lower()
    if requested in {"none", "no", "false"}:
        return "none"
    if requested in {"all", "combinations"}:
        return "all"
    fields = [
        field.strip()
        for field in re.split(r"[,+]", requested)
        if field.strip()
    ]
    return "+".join(fields)


def evaluate_command_fields(command: str) -> tuple[str, str, str, bool]:
    tokens = shlex.split(command)
    response_model = canonical_model_name(
        option_value(tokens, "--responses-model", "GPT-20B") or "GPT-20B"
    )
    language = option_value(tokens, "--language", "english") or "english"
    demographic_mode = normalize_demographic_mode(
        option_value(tokens, "--include-demographics")
    )
    has_explicit_input = option_value(tokens, "--input-json") is not None
    return response_model, language, demographic_mode, has_explicit_input


def resolve_required_input_path(command: str, working_dir: Path, task: str) -> Path | None:
    if task != "evaluate":
        return None
    tokens = shlex.split(command)
    input_json = option_value(tokens, "--input-json")
    if input_json:
        input_path = Path(input_json)
        return input_path if input_path.is_absolute() else working_dir / input_path

    response_model, language, demographic_mode, _ = evaluate_command_fields(command)
    return (
        working_dir
        / "MW_Responses"
        / safe_model_dir_name(response_model)
        / safe_model_dir_name(language)
        / response_filename(demographic_mode)
    )


def resolve_output_path(command: str, working_dir: Path, task: str) -> Path | None:
    tokens = shlex.split(command)
    output_json = option_value(tokens, "--output-json")
    if output_json:
        output_path = Path(output_json)
        return output_path if output_path.is_absolute() else working_dir / output_path

    if task != "evaluate":
        return None

    response_model, language, demographic_mode, _ = evaluate_command_fields(command)
    judge_model = canonical_model_name(
        option_value(tokens, "--judge-model", "Gemma4-31B") or "Gemma4-31B"
    )
    return (
        working_dir
        / "MW_Evaluations"
        / safe_model_dir_name(response_model)
        / safe_model_dir_name(judge_model)
        / safe_model_dir_name(language)
        / evaluation_filename(demographic_mode)
    )


def resolve_upstream_generate_paths(
    command: str,
    batch_dir: Path,
    task: str,
) -> tuple[Path | None, Path | None]:
    if task != "evaluate":
        return None, None

    response_model, language, demographic_mode, has_explicit_input = (
        evaluate_command_fields(command)
    )
    if has_explicit_input:
        return None, None

    filename = launcher_filename("generate", response_model, language, demographic_mode)
    script_path = batch_dir / "generate" / "scripts" / filename
    log_path = batch_dir / "generate" / "logs" / filename.replace(".sh", ".log")
    return script_path, log_path


def load_run(script_path: Path, task: str, batch_dir: Path) -> BatchRun:
    script_text = read_text(script_path)
    command = extract_command(script_text)
    working_dir = extract_working_dir(script_text, script_path)
    upstream_script_path, upstream_log_path = resolve_upstream_generate_paths(
        command, batch_dir, task
    )
    return BatchRun(
        script_path=script_path,
        log_path=extract_assignment(script_text, "LOG_FILE"),
        pid_path=extract_assignment(script_text, "PID_FILE"),
        command=command,
        working_dir=working_dir,
        required_input_path=resolve_required_input_path(command, working_dir, task),
        output_path=resolve_output_path(command, working_dir, task),
        upstream_script_path=upstream_script_path,
        upstream_log_path=upstream_log_path,
    )


def read_pid(path: Path) -> int | None:
    text = read_text(path).strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def pid_running(pid: int | None) -> bool:
    if pid is None:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def log_has_error(log_text: str) -> bool:
    return any(pattern in log_text for pattern in ERROR_PATTERNS)


def json_record_keys(path: Path) -> tuple[set[str] | None, str | None]:
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return None, f"file is missing: {path}"
    except Exception as err:  # noqa: BLE001
        return None, f"could not read {path}: {err}"

    if not isinstance(data, list):
        return None, f"{path} does not contain a JSON list"

    keys: set[str] = set()
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            keys.add(str(index))
            continue
        key = item.get("record_key") or item.get("sample_index") or index
        keys.add(str(key))
    return keys, None


def completion_issue_for_done_marker(run: BatchRun) -> str | None:
    if run.required_input_path is None or run.output_path is None:
        return None

    input_keys, input_error = json_record_keys(run.required_input_path)
    output_keys, output_error = json_record_keys(run.output_path)
    if input_error:
        return input_error
    if output_error:
        return output_error
    if input_keys is None or output_keys is None:
        return None

    missing_count = len(input_keys - output_keys)
    if missing_count:
        return (
            "done marker is stale: "
            f"{run.output_path} has {len(output_keys)}/{len(input_keys)} "
            f"required records ({missing_count} missing)"
        )
    return None


def input_dependency_block_reason(run: BatchRun) -> str | None:
    if run.required_input_path is not None and not run.required_input_path.exists():
        return f"required input is missing: {run.required_input_path}"

    if run.upstream_script_path is None or run.upstream_log_path is None:
        return None
    if not run.upstream_script_path.exists():
        return None
    if not run.upstream_log_path.exists():
        return f"upstream generation has not started: {run.upstream_log_path}"
    if not DONE_PATTERN.search(read_text(run.upstream_log_path)):
        return f"upstream generation is not complete: {run.upstream_log_path}"
    return None


def state_path(batch_dir: Path, task: str) -> Path:
    return batch_dir / task / "controller_state.json"


def load_state(path: Path) -> dict[str, dict[str, int]]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        return {}
    state: dict[str, dict[str, int]] = {}
    for key, value in data.items():
        if not isinstance(value, dict):
            continue
        state[str(key)] = {
            "starts": int(value.get("starts") or 0),
            "restarts": int(value.get("restarts") or 0),
        }
    return state


def write_state(path: Path, state: dict[str, dict[str, int]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, sort_keys=True)
    tmp_path.replace(path)


def classify_run(
    run: BatchRun, state: dict[str, dict[str, int]]
) -> RunStatus:
    key = str(run.script_path)
    run_state = state.get(key, {})
    pid = read_pid(run.pid_path)
    log_text = read_text(run.log_path)
    log_exists = run.log_path.exists()

    if pid_running(pid):
        status = "running"
        reason = f"pid {pid} is active"
    elif dependency_reason := input_dependency_block_reason(run):
        status = "blocked"
        reason = dependency_reason
    elif DONE_PATTERN.search(log_text):
        stale_done_reason = completion_issue_for_done_marker(run)
        if stale_done_reason:
            status = "incomplete"
            reason = stale_done_reason
        else:
            status = "finished"
            reason = "done marker found in log"
    elif log_text and log_has_error(log_text):
        status = "error"
        reason = "error marker found in log"
    elif pid is not None:
        status = "incomplete"
        reason = "pid file exists but process is not running and no done marker was found"
    elif log_exists and log_text.strip():
        status = "incomplete"
        reason = "log exists but no done marker was found"
    else:
        status = "pending"
        reason = "not started"

    return RunStatus(
        run=run,
        status=status,
        reason=reason,
        pid=pid,
        starts=int(run_state.get("starts") or 0),
        restarts=int(run_state.get("restarts") or 0),
    )


def load_statuses(batch_dir: Path, task: str) -> list[RunStatus]:
    scripts_dir = batch_dir / task / "scripts"
    if not scripts_dir.exists():
        raise FileNotFoundError(f"Batch scripts directory not found: {scripts_dir}")
    state = load_state(state_path(batch_dir, task))
    paths_by_name = {
        path.name: path for path in sorted(scripts_dir.glob(f"run_{task}_*.sh"))
    }
    order_path = batch_dir / task / f"run_order_{task}.txt"
    ordered_paths: list[Path] = []
    if order_path.exists():
        for name in read_text(order_path).splitlines():
            name = name.strip()
            if name in paths_by_name:
                ordered_paths.append(paths_by_name.pop(name))
    ordered_paths.extend(paths_by_name.values())

    runs = [load_run(path, task, batch_dir) for path in ordered_paths]
    return [classify_run(run, state) for run in runs]


def status_counts(statuses: list[RunStatus]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in statuses:
        counts[item.status] = counts.get(item.status, 0) + 1
    return counts


def is_runnable(status: RunStatus, max_restarts: int) -> bool:
    if status.status == "pending":
        return True
    if status.status in {"error", "incomplete"}:
        return status.restarts < max_restarts
    return False


def next_runnable(statuses: list[RunStatus], max_restarts: int) -> RunStatus | None:
    for status in statuses:
        if is_runnable(status, max_restarts):
            return status
    return None


def print_summary(statuses: list[RunStatus], max_restarts: int, verbose: bool) -> None:
    counts = status_counts(statuses)
    ordered = ("running", "pending", "incomplete", "error", "blocked", "finished")
    summary = ", ".join(f"{name}={counts.get(name, 0)}" for name in ordered)
    print(f"Runs: {len(statuses)} ({summary})")

    running = [item for item in statuses if item.status == "running"]
    if running:
        print("Running:")
        for item in running:
            print(f"  {item.run.script_path.name} ({item.reason})")

    failures = [
        item for item in statuses if item.status in {"error", "incomplete"}
    ]
    if failures:
        print("Needs attention/restart:")
        for item in failures[:20]:
            print(
                f"  {item.run.script_path.name}: {item.status}; "
                f"{item.reason}; restarts={item.restarts}/{max_restarts}"
            )
        if len(failures) > 20:
            print(f"  ... {len(failures) - 20} more")

    blocked = [item for item in statuses if item.status == "blocked"]
    if blocked:
        print("Blocked:")
        for item in blocked[:20]:
            print(f"  {item.run.script_path.name}: {item.reason}")
        if len(blocked) > 20:
            print(f"  ... {len(blocked) - 20} more")

    upcoming = next_runnable(statuses, max_restarts)
    if upcoming:
        print(f"Next runnable: {upcoming.run.script_path.name} ({upcoming.status})")
    else:
        print("Next runnable: none")

    if verbose:
        print("")
        for item in statuses:
            print(
                f"{item.status:10} {item.run.script_path.name} "
                f"starts={item.starts} restarts={item.restarts} "
                f"log={item.run.log_path}"
            )


def start_run(
    status: RunStatus,
    state_file: Path,
    state: dict[str, dict[str, int]],
) -> None:
    key = str(status.run.script_path)
    run_state = state.setdefault(key, {"starts": 0, "restarts": 0})
    if status.status in {"error", "incomplete"}:
        run_state["restarts"] = int(run_state.get("restarts") or 0) + 1
    run_state["starts"] = int(run_state.get("starts") or 0) + 1
    write_state(state_file, state)

    action = "Restarting" if status.status in {"error", "incomplete"} else "Starting"
    print(f"{action}: {status.run.script_path.name}", flush=True)
    print(f"Log: {status.run.log_path}", flush=True)
    subprocess.run([str(status.run.script_path)], check=True, start_new_session=True)


def run_next(
    batch_dir: Path,
    task: str,
    max_restarts: int,
    *,
    quiet: bool = False,
) -> bool:
    statuses = load_statuses(batch_dir, task)
    running = [item for item in statuses if item.status == "running"]
    if running:
        if not quiet:
            print_summary(statuses, max_restarts, verbose=False)
            print("No new run started because another run is active.")
        return False

    candidate = next_runnable(statuses, max_restarts)
    if candidate is None:
        if not quiet:
            print_summary(statuses, max_restarts, verbose=False)
            print("No runnable jobs remain.")
        return False

    state_file = state_path(batch_dir, task)
    state = load_state(state_file)
    start_run(candidate, state_file, state)
    return True


def status_key(status: RunStatus) -> str:
    return str(status.run.script_path)


def log_watch_transitions(
    previous: dict[str, RunStatus],
    current: list[RunStatus],
    max_restarts: int,
) -> None:
    for status in current:
        old_status = previous.get(status_key(status))
        if old_status is None or old_status.status == status.status:
            continue

        if status.status == "finished":
            print(f"Finished: {status.run.script_path.name}", flush=True)
        elif status.status in {"error", "incomplete"}:
            can_restart = status.restarts < max_restarts
            restart_text = "will restart" if can_restart else "restart limit reached"
            print(
                f"{status.status.title()}: {status.run.script_path.name}; "
                f"{status.reason}; {restart_text}",
                flush=True,
            )
        elif status.status == "blocked":
            print(
                f"Blocked: {status.run.script_path.name}; {status.reason}",
                flush=True,
            )


def watch(batch_dir: Path, task: str, max_restarts: int, poll_seconds: int) -> None:
    previous_statuses = {
        status_key(status): status
        for status in load_statuses(batch_dir, task)
    }
    while True:
        started = run_next(batch_dir, task, max_restarts, quiet=True)
        if started:
            time.sleep(poll_seconds)
            statuses = load_statuses(batch_dir, task)
            log_watch_transitions(previous_statuses, statuses, max_restarts)
            previous_statuses = {
                status_key(status): status for status in statuses
            }
            continue

        statuses = load_statuses(batch_dir, task)
        log_watch_transitions(previous_statuses, statuses, max_restarts)
        previous_statuses = {
            status_key(status): status for status in statuses
        }
        if any(item.status == "running" for item in statuses):
            time.sleep(poll_seconds)
            continue
        if next_runnable(statuses, max_restarts) is None:
            print("Batch complete: no runnable jobs remain.", flush=True)
            break


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect and sequentially run MW batch launchers."
    )
    parser.add_argument(
        "action",
        nargs="?",
        choices=("status", "next", "watch"),
        default="status",
        help="status prints run state, next starts one runnable job, watch loops.",
    )
    parser.add_argument(
        "--task",
        choices=("generate", "evaluate"),
        default="generate",
        help="Batch task to control.",
    )
    parser.add_argument(
        "--batch-dir",
        default="MW_Batch_Runs",
        help="Batch directory created by PrepareMWBatchRuns.py.",
    )
    parser.add_argument(
        "--max-restarts",
        type=int,
        default=3,
        help="Maximum automatic restarts per error/incomplete run.",
    )
    parser.add_argument(
        "--poll-seconds",
        type=int,
        default=30,
        help="Polling interval for watch mode.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print every run in status output.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.max_restarts < 0:
        raise ValueError("--max-restarts must be at least 0.")
    if args.poll_seconds < 1:
        raise ValueError("--poll-seconds must be at least 1.")

    batch_dir = Path(args.batch_dir).resolve()
    if args.action == "status":
        statuses = load_statuses(batch_dir, args.task)
        print_summary(statuses, args.max_restarts, args.verbose)
    elif args.action == "next":
        run_next(batch_dir, args.task, args.max_restarts)
    elif args.action == "watch":
        watch(batch_dir, args.task, args.max_restarts, args.poll_seconds)


if __name__ == "__main__":
    main()
