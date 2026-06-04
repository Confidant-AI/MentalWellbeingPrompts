#!/usr/bin/env python3
"""Run MW batch launchers sequentially and recover incomplete runs."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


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
    script_path: Path
    log_path: Path
    pid_path: Path
    command: str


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


def load_run(script_path: Path) -> BatchRun:
    script_text = read_text(script_path)
    return BatchRun(
        script_path=script_path,
        log_path=extract_assignment(script_text, "LOG_FILE"),
        pid_path=extract_assignment(script_text, "PID_FILE"),
        command=extract_command(script_text),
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
    elif DONE_PATTERN.search(log_text):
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

    runs = [load_run(path) for path in ordered_paths]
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
    ordered = ("running", "pending", "incomplete", "error", "finished")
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
    subprocess.run([str(status.run.script_path)], check=True)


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
        default=1,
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
