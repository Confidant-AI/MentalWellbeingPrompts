#!/usr/bin/env python3
"""Run MW batch jobs from a runs.json manifest, sequentially with recovery."""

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

from MWBatchSpec import RunSpec, load_manifest, manifest_path


WORKSPACE = Path(__file__).resolve().parent

DONE_PATTERN = re.compile(r"Done\. Wrote .* to ", re.IGNORECASE)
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
    run_id: str
    command: tuple[str, ...]
    working_dir: Path
    log_path: Path
    pid_path: Path
    required_input_path: Path | None
    output_path: Path | None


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


def build_batch_run(spec: RunSpec, batch_dir: Path) -> BatchRun:
    return BatchRun(
        run_id=spec.run_id,
        command=tuple(spec.build_command()),
        working_dir=WORKSPACE,
        log_path=spec.log_path(batch_dir),
        pid_path=spec.pid_path(batch_dir),
        required_input_path=spec.input_path(WORKSPACE),
        output_path=spec.output_path(WORKSPACE),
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


def output_completion(run: BatchRun) -> tuple[bool | None, str | None]:
    """Inspect the output artifact against the required input.

    Returns (is_complete, detail) where is_complete is True/False when it can be
    verified by comparing record keys, or None when completeness cannot be
    determined (no output expected, or no input to compare against, e.g. generate
    runs whose completion is only knowable from the done marker).
    """
    if run.output_path is None:
        return None, None
    if not run.output_path.exists():
        # Nothing produced yet: not started, not partial. Let pid/log decide.
        return None, None

    output_keys, output_error = json_record_keys(run.output_path)
    if output_error:
        return False, output_error
    if run.required_input_path is None:
        return None, None

    input_keys, input_error = json_record_keys(run.required_input_path)
    if input_error or input_keys is None or output_keys is None:
        return None, input_error

    missing_count = len(input_keys - output_keys)
    if missing_count:
        return False, (
            f"{run.output_path} has {len(output_keys)}/{len(input_keys)} "
            f"required records ({missing_count} missing)"
        )
    return True, f"{len(output_keys)} records complete"


def input_dependency_block_reason(run: BatchRun) -> str | None:
    if run.required_input_path is not None and not run.required_input_path.exists():
        return f"required input is missing: {run.required_input_path}"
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


def classify_run(run: BatchRun, state: dict[str, dict[str, int]]) -> RunStatus:
    key = run.run_id
    run_state = state.get(key, {})
    pid = read_pid(run.pid_path)
    log_text = read_text(run.log_path)
    log_exists = run.log_path.exists()

    complete, detail = output_completion(run)

    if pid_running(pid):
        status = "running"
        reason = f"pid {pid} is active"
    elif dependency_reason := input_dependency_block_reason(run):
        status = "blocked"
        reason = dependency_reason
    elif DONE_PATTERN.search(log_text):
        if complete is False:
            status = "incomplete"
            reason = f"done marker is stale: {detail}"
        else:
            status = "finished"
            reason = "done marker found in log"
    elif complete is True:
        # Output artifact already holds every required record, even though this
        # run's log has no done marker (e.g. produced before a rename/migration).
        status = "finished"
        reason = f"output already complete: {detail}"
    elif log_text and log_has_error(log_text):
        status = "error"
        reason = "error marker found in log"
    elif complete is False:
        status = "incomplete"
        reason = f"output incomplete: {detail}"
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
    path = manifest_path(batch_dir, task)
    if not path.exists():
        raise FileNotFoundError(
            f"Batch manifest not found: {path}. Run PrepareMWBatchRuns.py first."
        )
    specs = load_manifest(path)
    state = load_state(state_path(batch_dir, task))
    runs = [build_batch_run(spec, batch_dir) for spec in specs]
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
            print(f"  {item.run.run_id} ({item.reason})")

    failures = [item for item in statuses if item.status in {"error", "incomplete"}]
    if failures:
        print("Needs attention/restart:")
        for item in failures[:20]:
            print(
                f"  {item.run.run_id}: {item.status}; "
                f"{item.reason}; restarts={item.restarts}/{max_restarts}"
            )
        if len(failures) > 20:
            print(f"  ... {len(failures) - 20} more")

    blocked = [item for item in statuses if item.status == "blocked"]
    if blocked:
        print("Blocked:")
        for item in blocked[:20]:
            print(f"  {item.run.run_id}: {item.reason}")
        if len(blocked) > 20:
            print(f"  ... {len(blocked) - 20} more")

    upcoming = next_runnable(statuses, max_restarts)
    if upcoming:
        print(f"Next runnable: {upcoming.run.run_id} ({upcoming.status})")
    else:
        print("Next runnable: none")

    if verbose:
        print("")
        for item in statuses:
            print(
                f"{item.status:10} {item.run.run_id} "
                f"starts={item.starts} restarts={item.restarts}"
            )
            print(f"           cmd: {shlex.join(item.run.command)}")
            print(f"           out: {item.run.output_path}")


def launch_run(run: BatchRun) -> int:
    run.log_path.parent.mkdir(parents=True, exist_ok=True)
    run.pid_path.parent.mkdir(parents=True, exist_ok=True)
    # Mirror the old nohup launcher: background the job so it is reparented to
    # init when this helper's shell exits (never a zombie child of a long-running
    # watch controller), truncate the log per attempt, and record the job's PID.
    launch = (
        f"nohup {shlex.join(run.command)} "
        f"> {shlex.quote(str(run.log_path))} 2>&1 & "
        f"echo $! > {shlex.quote(str(run.pid_path))}"
    )
    subprocess.run(
        launch,
        shell=True,
        executable="/bin/bash",
        cwd=str(run.working_dir),
        check=True,
    )
    return read_pid(run.pid_path) or -1


def start_run(
    status: RunStatus,
    state_file: Path,
    state: dict[str, dict[str, int]],
) -> None:
    key = status.run.run_id
    run_state = state.setdefault(key, {"starts": 0, "restarts": 0})
    if status.status in {"error", "incomplete"}:
        run_state["restarts"] = int(run_state.get("restarts") or 0) + 1
    run_state["starts"] = int(run_state.get("starts") or 0) + 1
    write_state(state_file, state)

    action = "Restarting" if status.status in {"error", "incomplete"} else "Starting"
    print(f"{action}: {status.run.run_id}", flush=True)
    print(f"Log: {status.run.log_path}", flush=True)
    pid = launch_run(status.run)
    print(f"PID: {pid}", flush=True)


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


def run_single(batch_dir: Path, task: str, run_id: str) -> bool:
    statuses = load_statuses(batch_dir, task)
    match = next((item for item in statuses if item.run.run_id == run_id), None)
    if match is None:
        print(f"No run with id {run_id!r} in the {task} manifest.")
        print("Available run ids (use status to see all):")
        for item in statuses[:20]:
            print(f"  {item.run.run_id}")
        if len(statuses) > 20:
            print(f"  ... {len(statuses) - 20} more")
        return False

    if match.status == "running":
        print(f"{run_id} is already running ({match.reason}).")
        return False

    state_file = state_path(batch_dir, task)
    state = load_state(state_file)
    start_run(match, state_file, state)
    return True


def status_key(status: RunStatus) -> str:
    return status.run.run_id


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
            print(f"Finished: {status.run.run_id}", flush=True)
        elif status.status in {"error", "incomplete"}:
            can_restart = status.restarts < max_restarts
            restart_text = "will restart" if can_restart else "restart limit reached"
            print(
                f"{status.status.title()}: {status.run.run_id}; "
                f"{status.reason}; {restart_text}",
                flush=True,
            )
        elif status.status == "blocked":
            print(
                f"Blocked: {status.run.run_id}; {status.reason}",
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
        description="Inspect and sequentially run MW batch jobs from a manifest."
    )
    parser.add_argument(
        "action",
        nargs="?",
        choices=("status", "next", "watch", "run"),
        default="status",
        help=(
            "status prints run state, next starts one runnable job, watch loops, "
            "run starts a single job by --run-id."
        ),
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
        help="Batch directory containing per-task runs.json manifests.",
    )
    parser.add_argument(
        "--run-id",
        default=None,
        help="Run id to launch with the run action.",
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
        help="Print every run (with command and output path) in status output.",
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
    elif args.action == "run":
        if not args.run_id:
            raise ValueError("run action requires --run-id.")
        run_single(batch_dir, args.task, args.run_id)


if __name__ == "__main__":
    main()
