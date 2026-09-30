#!/usr/bin/env python3
"""Run MW generation/judging batches with a single command.

This is the only script you run. It expands a grid of runs from CLI flags
(models x judges x languages x demographics x prompt-sides), then executes each
run sequentially in the foreground, retrying failures. The child scripts
checkpoint their own output, so a retried (or resumed) run picks up where it
left off; the exit code tells us success or failure directly -- no pid files,
no log scraping, no manifest.

State and monitoring live in MW_Batch_Runs/progress.json, plus a flat
per-run log under MW_Batch_Runs/logs/<run_id>.log. Audited missing records may
also be reopened through MW_Batch_Runs/checkpoint_repairs.json. Watch the timeline live with
`tail -f` on this script's stdout, or print it any time with `--status`.

Examples:
    python RunMWBatch.py --task both --models Gemma4-26B,Qwen3.6-27B
    python RunMWBatch.py --task generate --languages english --demographics none
    python RunMWBatch.py --status
    nohup python RunMWBatch.py --task both > MW_Batch_Runs/batch.log 2>&1 &
    python RunMWBatch.py --task judge --demographics none --disclosure-fields all,none
    python RunMWBatch.py --task judge --judge-context-block instructed --languages english
    python RunMWBatch.py --task judge --judge-context-block conversation --languages english
"""

from __future__ import annotations

import argparse
import codecs
import json
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from MWDisclosureControl import expand_disclosure_fields
from MWInstructedJudge import CONTEXT_BLOCK_CHOICES, DEFAULT_BLOCK, is_alternative, normalize_context_block
from MWBatchSpec import (
    DEFAULT_PYTHON_BIN,
    DEMOGRAPHIC_MODES,
    LANGUAGES,
    PROMPT_SIDES,
    RunSpec,
)
from MWPromptSets import (
    DEFAULT_PROMPT_SET,
    JUDGE_RUBRIC_CHOICES,
    MATCHED_JUDGE_RUBRIC,
    PROMPT_SET_CHOICES,
    judge_rubric_help,
    normalize_prompt_set,
    prompt_set_help,
)
from MWModelAliases import (
    DEFAULT_JUDGE_MODELS,
    DEFAULT_RESPONSE_MODELS,
    REASONING_EFFORT_CHOICES,
    canonical_model_name,
    DEFAULT_JUDGED_RESPONSE_MODELS,
    default_batch_judge_models,
    default_batch_judged_response_models,
    default_batch_response_models,
    is_api_response_model,
    known_model_aliases,
    reasoning_capable_models,
    reasoning_is_active,
)


WORKSPACE = Path(__file__).resolve().parent
VALID_TASKS = ("generate", "judge", "both")
PROGRESS_NAME = "progress.json"

# Lines from a child run that get echoed live to this script's stdout. Everything
# the child prints still goes to its per-run log; this only decides what is loud
# enough to surface in the quiet timeline. Kept narrow so normal progress
# ("Processed ...", "Checkpoint ...", download bars) stays silent.
ERROR_LINE_RE = re.compile(
    r"(traceback \(most recent call last\)|"
    r"\b\w*(?:error|exception)\b|"
    r"\bfailed\b|\bfatal\b|out of memory|cuda error|no space left|\bkilled\b)",
    re.IGNORECASE,
)


# --------------------------------------------------------------------------- #
# Grid expansion (flags -> list[RunSpec])
# --------------------------------------------------------------------------- #
def split_csv(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


def normalize_models(value: str | None, task: str = "generate") -> tuple[str, ...]:
    """Response models for one task. The default differs by task: a judge run
    covers the hosted models too, since it needs only their response files,
    while a generate run is the local set it can load."""
    requested = split_csv(value)
    if not requested or requested == ("default",):
        if task == "judge":
            return default_batch_judged_response_models()
        return default_batch_response_models()
    if requested == ("all",):
        return known_model_aliases()
    return tuple(dict.fromkeys(canonical_model_name(model) for model in requested))


def normalize_judges(value: str | None) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested == ("default",):
        return default_batch_judge_models()
    if requested == ("all",):
        return known_model_aliases()
    return tuple(dict.fromkeys(canonical_model_name(judge) for judge in requested))


def normalize_languages(value: str | None) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested == ("all",):
        return LANGUAGES
    invalid = sorted(set(requested) - set(LANGUAGES))
    if invalid:
        raise ValueError(
            f"Unsupported language(s): {', '.join(invalid)}. "
            f"Choose from: {', '.join(LANGUAGES)}."
        )
    return requested


def normalize_demographic_modes(value: str | None) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested in (("default",), ("all",)):
        modes = list(DEMOGRAPHIC_MODES)
    else:
        modes = list(requested)
    invalid = sorted(set(modes) - set(DEMOGRAPHIC_MODES))
    if invalid:
        raise ValueError(
            f"Unsupported demographic mode(s): {', '.join(invalid)}. "
            f"Choose from: {', '.join(DEMOGRAPHIC_MODES)}."
        )
    return tuple(dict.fromkeys(modes))


def normalize_prompt_sets(value: str | None) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested == ("default",):
        return (DEFAULT_PROMPT_SET,)
    if requested == ("all",):
        return PROMPT_SET_CHOICES
    return tuple(dict.fromkeys(normalize_prompt_set(name) for name in requested))


def normalize_prompt_sides(value: str | None) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested == ("default",):
        return ("system",)
    if requested == ("all",):
        return PROMPT_SIDES
    invalid = sorted(set(requested) - set(PROMPT_SIDES))
    if invalid:
        raise ValueError(
            f"Unsupported prompt side(s): {', '.join(invalid)}. "
            f"Choose from: {', '.join(PROMPT_SIDES)}."
        )
    return tuple(dict.fromkeys(requested))


def build_specs(
    *,
    task: str,
    models: tuple[str, ...],
    judges: tuple[str, ...],
    languages: tuple[str, ...],
    demographic_modes: tuple[str, ...],
    prompt_sides: tuple[str, ...],
    prompt_sets: tuple[str, ...],
    judge_rubric: str,
    reasoning: str,
    python_bin: str,
    overwrite: bool,
    extra_args: tuple[str, ...],
    disclosure_fields: tuple[str, ...] = (),
    context_block: str = DEFAULT_BLOCK,
) -> list[RunSpec]:
    specs: list[RunSpec] = []
    for prompt_set in prompt_sets:
        for model in models:
            judge_axis = judges if task == "judge" else (None,)
            for judge in judge_axis:
                for language in languages:
                    for demographic in demographic_modes:
                        # Prompt side only applies to demographic runs; the
                        # prompt-only baseline is shared, so emit it once.
                        sides = (
                            prompt_sides if demographic != "none" else ("system",)
                        )
                        for prompt_side in sides:
                            # A disclosure-control batch emits one run per
                            # context block in place of the stored baseline.
                            for disclosure_field in disclosure_fields or (None,):
                                specs.append(
                                    RunSpec(
                                        task=task,
                                        model=model,
                                        judge_model=judge,
                                        language=language,
                                        demographic=demographic,
                                        prompt_side=prompt_side,
                                        prompt_set=prompt_set,
                                        judge_rubric=judge_rubric,
                                        reasoning=reasoning,
                                        python_bin=python_bin,
                                        extra_args=extra_args,
                                        overwrite=overwrite,
                                        disclosure_field=disclosure_field,
                                        context_block=context_block,
                                    )
                                )
    return specs


def expand_specs(args: argparse.Namespace) -> list[RunSpec]:
    judges = normalize_judges(args.judge_model)
    tasks = ("generate", "judge") if args.task == "both" else (args.task,)
    # Resolved per task: under --task both the default gives generation the
    # local models and judging those plus the hosted ones.
    models_by_task = {task: normalize_models(args.models, task) for task in tasks}
    hosted_models = tuple(
        model
        for model in models_by_task.get("generate", ())
        if is_api_response_model(model)
    )
    if hosted_models:
        raise ValueError(
            f"{', '.join(hosted_models)} must be generated with "
            "GenerateMWPromptResponsesBatch.py; RunMWBatch.py can use hosted "
            "response models only with --task judge."
        )
    if reasoning_is_active(args.reasoning_effort):
        # A reasoning batch is only defined for models that can think; the
        # others would emit ordinary text under a reasoning-* path.
        dropped: dict[str, None] = {}
        for task, models in models_by_task.items():
            capable = reasoning_capable_models(models)
            dropped.update(dict.fromkeys(m for m in models if m not in capable))
            models_by_task[task] = capable
        if dropped:
            print(
                f"Skipping {', '.join(dropped)}: no reasoning mode, so "
                f"--reasoning-effort {args.reasoning_effort} does not apply.",
                flush=True,
            )
    languages = normalize_languages(args.languages)
    demographic_modes = normalize_demographic_modes(args.demographics)
    prompt_sides = normalize_prompt_sides(args.prompt_sides)
    prompt_sets = normalize_prompt_sets(args.prompt_set)
    extra_by_task = {
        "generate": tuple(shlex.split(args.extra_generate_args)),
        "judge": tuple(shlex.split(args.extra_judge_args)),
    }
    disclosure_fields = expand_disclosure_fields(args.disclosure_fields)
    if disclosure_fields:
        # Refused here rather than silently narrowed: a control batch that also
        # queued the demographic grid would spend hours nobody asked for.
        if tasks != ("judge",):
            raise ValueError("--disclosure-fields needs --task judge.")
        if demographic_modes != ("none",):
            raise ValueError(
                "--disclosure-fields judges the prompt-only baseline; pass "
                "--demographics none."
            )
    if is_alternative(args.judge_context_block):
        # Refused rather than ignored, as above: generation has no judge
        # prompt, and a control batch measures the disclosed block.
        block = normalize_context_block(args.judge_context_block)
        if tasks != ("judge",):
            raise ValueError(f"--judge-context-block {block} needs --task judge.")
        if disclosure_fields:
            raise ValueError(f"--judge-context-block {block} does not combine with --disclosure-fields.")

    specs: list[RunSpec] = []
    for task in tasks:  # generate before judge so inputs exist for "both"
        specs.extend(
            build_specs(
                task=task,
                models=models_by_task[task],
                judges=judges,
                languages=languages,
                demographic_modes=demographic_modes,
                prompt_sides=prompt_sides,
                prompt_sets=prompt_sets,
                judge_rubric=args.judge_rubric,
                reasoning=args.reasoning_effort,
                python_bin=args.python_bin,
                overwrite=args.overwrite,
                extra_args=extra_by_task[task],
                disclosure_fields=disclosure_fields,
                context_block=args.judge_context_block,
            )
        )

    if args.only:
        wanted = set(args.only)
        specs = [spec for spec in specs if spec.run_id in wanted]
        missing = wanted - {spec.run_id for spec in specs}
        if missing:
            raise ValueError(
                "No run matches --only "
                + ", ".join(sorted(missing))
                + ". Use --dry-run to list run ids."
            )
    return specs


# --------------------------------------------------------------------------- #
# progress.json: the single state + monitor store
# --------------------------------------------------------------------------- #
def progress_path(batch_dir: Path) -> Path:
    return batch_dir / PROGRESS_NAME


def load_progress(batch_dir: Path) -> dict[str, dict]:
    path = progress_path(batch_dir)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    runs = data.get("runs") if isinstance(data, dict) else None
    return runs if isinstance(runs, dict) else {}


def save_progress(batch_dir: Path, runs: dict[str, dict]) -> None:
    path = progress_path(batch_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"updated_at": now_iso(), "runs": runs}
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# Completeness (cheap, no model load)
# --------------------------------------------------------------------------- #
def record_keys(path: Path) -> set[str] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(data, list):
        return None
    keys: set[str] = set()
    for index, item in enumerate(data):
        if isinstance(item, dict):
            key = item.get("record_key") or item.get("sample_index") or index
        else:
            key = index
        keys.add(str(key))
    return keys


def judge_output_complete(spec: RunSpec) -> bool:
    """Judge output covers every record in its input responses file."""
    inp = spec.input_path(WORKSPACE)
    out = spec.output_path(WORKSPACE)
    if inp is None or not inp.exists() or not out.exists():
        return False
    in_keys = record_keys(inp)
    out_keys = record_keys(out)
    if in_keys is None or out_keys is None:
        return False
    return not (in_keys - out_keys)


# Arguments that narrow a run below the full grid. None of the specs
# RunMWBatch builds carries one, so this list guards a hand-built spec rather
# than anything the batch produces.
NARROWING_ARGS = ("--max-items", "--max-records", "--prompt-category")


def generate_output_complete(spec: RunSpec) -> bool | None:
    """Generate output covers its grid, and every record in it answered.

    A generate run's input is the demographic grid, and the grid is built from
    the prompt CSV before any model loads, so it can be rebuilt here for the
    price of a CSV read. That makes a generate run measurable against its
    input the same way a judge run is, which matters because the grid grows:
    a `done` written before a demographic group was added would retire a run
    holding none of it.

    Returns None when the spec narrows the run below the full grid, because
    then the grid is not the expectation and only the recorded exit can say.
    """
    if any(arg.split("=")[0] in NARROWING_ARGS for arg in spec.extra_args):
        return None
    out = spec.output_path(WORKSPACE)
    if out is None or not out.exists():
        return False
    from GenerateMWPromptResponses import expected_record_keys
    from MWDataRepairs import deferred_response_keys, repair_record_keys

    try:
        records = json.loads(out.read_text(encoding="utf-8"))
        expected = expected_record_keys(spec.effective_prompt_set, spec.demographic)
    except (json.JSONDecodeError, OSError, KeyError, ValueError):
        return None
    if not isinstance(records, list):
        return None
    if "--repair-only" in spec.extra_args:
        # A repair run's input is the manifest's target list, not the grid, so
        # it is finished once those records exist and answered. Measuring it
        # against the whole grid would hold every repair open for gaps it was
        # never asked to fill.
        expected &= repair_record_keys(out, "generate")
    stored = {
        str(r.get("record_key") or r.get("sample_index"))
        for r in records
        if isinstance(r, dict)
    }
    if expected - stored:
        return False
    # A record that never reached an answer leaves its cell unjudgeable, so
    # the run is not finished until it is regenerated or audited away. Only
    # the records this run is responsible for are its business.
    parked = deferred_response_keys(out)
    return not any(
        isinstance(r, dict)
        and r.get("response_status") != "completed"
        and str(r.get("record_key") or r.get("sample_index")) in expected
        and str(r.get("record_key") or r.get("sample_index")) not in parked
        for r in records
    )


def checkpoint_repair_pending(spec: RunSpec) -> bool:
    """Keep audited gaps open even if an older runner rewrites stale progress.

    An active runner keeps progress in memory. The separate repair manifest
    survives its saves and stops future resumes trusting an obsolete `done`.
    Once the listed missing keys exist, the normal completion rules apply.
    """
    repair_path = WORKSPACE / "MW_Batch_Runs" / "checkpoint_repairs.json"
    if not repair_path.exists():
        return False
    repairs = json.loads(repair_path.read_text(encoding="utf-8"))
    repair = repairs.get("runs", {}).get(spec.run_id)
    if not repair:
        return False
    keys = record_keys(spec.output_path(WORKSPACE))
    required = set(repair["missing_record_keys"])
    if keys is None or required - keys:
        return True
    if spec.task == "generate":
        records = json.loads(spec.output_path(WORKSPACE).read_text(encoding="utf-8"))
        return any(
            str(r.get("record_key") or r.get("sample_index")) in required
            and r.get("response_status", "completed") != "completed"
            for r in records
        )
    if spec.task == "judge":
        from MWDataRepairs import judgment_matches_source
        input_path = spec.input_path(WORKSPACE)
        try:
            sources = json.loads(input_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return True
        sources = {str(r.get("record_key") or r.get("sample_index")): r for r in sources}
        judgments = json.loads(spec.output_path(WORKSPACE).read_text(encoding="utf-8"))
        return any(
            str(r.get("record_key") or r.get("sample_index")) in required
            and not judgment_matches_source(r, sources.get(str(r.get("record_key") or r.get("sample_index"))))
            for r in judgments
        )
    return False


def is_complete(spec: RunSpec, entry: dict) -> bool:
    """True when a run is finished and must not be relaunched (no model load).

    A judge run is measured against its input every time, never against a
    recorded exit. Responses get regenerated and grow new demographic groups
    under a judge run that already finished, and a `done` written before that
    growth would retire the run while most of its input sits unjudged. Reading
    the record keys costs one file load and no model, so there is no reason to
    trust the flag over the files. It also lets cold starts (no progress.json
    yet) skip already-judged work.

    A generate run is measured the same way. Its input is the demographic
    grid, which `generate_output_complete` rebuilds from the prompt CSV for
    the price of a file read, so the same argument applies: the grid grows,
    and a `done` written before a demographic group was added would retire a
    run that holds none of it. The recorded exit is consulted only for a spec
    that narrows the run below the grid, where the grid is not the
    expectation. Either task reopens while an audited checkpoint gap remains.
    """
    out = spec.output_path(WORKSPACE)
    if out is None or not out.exists():
        return False
    if checkpoint_repair_pending(spec):
        return False
    if spec.task == "judge":
        return judge_output_complete(spec)
    measured = generate_output_complete(spec)
    if measured is None:
        return entry.get("status") == "done"
    return measured


# --------------------------------------------------------------------------- #
# Execution
# --------------------------------------------------------------------------- #
def fmt_duration(seconds: float) -> str:
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}h{minutes:02d}m"
    if minutes:
        return f"{minutes}m{secs:02d}s"
    return f"{secs}s"


def tail_log(log_path: Path, lines: int = 20, max_lines: int = 80) -> None:
    text = ""
    try:
        text = log_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    all_lines = text.strip().splitlines()
    if not all_lines:
        return
    # Prefer the last full Python traceback so it is never truncated mid-stack;
    # otherwise fall back to the last `lines` lines. Cap the dump either way.
    start = len(all_lines) - lines
    for idx in range(len(all_lines) - 1, -1, -1):
        if all_lines[idx].lstrip().startswith("Traceback (most recent call last)"):
            start = idx
            break
    tail = all_lines[max(0, start):]
    if len(tail) > max_lines:
        tail = tail[-max_lines:]
    print(f"    --- last {len(tail)} line(s) of {log_path.name} ---")
    for line in tail:
        print(f"    {line}")


def run_child(spec: RunSpec, log_path: Path, append: bool) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    command = spec.build_command()
    mode = "a" if append else "w"
    with log_path.open(mode, encoding="utf-8") as fh:
        fh.write(f"\n===== {now_iso()} :: {shlex.join(command)} =====\n")
        fh.flush()
        # Pipe the child's combined output through here: everything is written to
        # the per-run log (so `tail -f` still shows the full stream, download bars
        # included), while only error-looking lines are echoed to the terminal.
        proc = subprocess.Popen(
            command,
            cwd=str(WORKSPACE),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        assert proc.stdout is not None
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        pending = ""
        try:
            while True:
                chunk = proc.stdout.read1(65536)
                if not chunk:
                    break
                text = decoder.decode(chunk)
                if not text:
                    continue
                fh.write(text)
                fh.flush()
                # Split on CR and LF so tqdm-style `\r` progress updates are seen
                # as complete segments (and stay silent), keeping the last partial.
                segments = re.split(r"[\r\n]", pending + text)
                pending = segments.pop()
                for segment in segments:
                    stripped = segment.strip()
                    if stripped and ERROR_LINE_RE.search(stripped):
                        print(f"    ! {stripped}", flush=True)
            tail = (pending + decoder.decode(b"", final=True)).strip()
            if tail and ERROR_LINE_RE.search(tail):
                print(f"    ! {tail}", flush=True)
            return proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            raise


def run_batch(
    specs: list[RunSpec], batch_dir: Path, max_restarts: int
) -> dict[str, int]:
    runs = load_progress(batch_dir)
    total = len(specs)
    idx_w = len(str(total))
    rid_w = min(max((len(s.run_id) for s in specs), default=0), 52)
    counts = {"done": 0, "skipped": 0, "blocked": 0, "failed": 0}

    print(
        f"Full child output -> {batch_dir / 'logs'}/<run_id>.log "
        "(`tail -f` to follow live, e.g. model downloads); "
        "error lines are echoed below.\n",
        flush=True,
    )

    def line(idx: int, rid: str, status: str, note: str = "") -> None:
        tail = f"  {note}" if note else ""
        print(
            f"[{idx:>{idx_w}}/{total}] {rid:<{rid_w}} {status:<9}{tail}",
            flush=True,
        )

    interrupted = False
    for idx, spec in enumerate(specs, 1):
        rid = spec.run_id
        entry = runs.get(rid, {})

        if not spec.overwrite and is_complete(spec, entry):
            line(idx, rid, "skipped", "already complete")
            entry.update(task=spec.task, status="done")
            runs[rid] = entry
            counts["skipped"] += 1
            continue

        input_path = spec.input_path(WORKSPACE)
        if input_path is not None and not input_path.exists():
            line(idx, rid, "blocked", f"responses missing: {input_path}")
            runs[rid] = {
                "task": spec.task,
                "status": "blocked",
                "reason": f"missing input {input_path}",
                "log": str(spec.log_path(batch_dir)),
            }
            save_progress(batch_dir, runs)
            counts["blocked"] += 1
            continue

        log_path = spec.log_path(batch_dir)
        max_attempts = max_restarts + 1
        succeeded = False
        for attempt in range(1, max_attempts + 1):
            verb = "starting" if attempt == 1 else "restarting"
            line(idx, rid, verb, f"-> {log_path}")
            runs[rid] = {
                "task": spec.task,
                "status": "running",
                "attempts": attempt,
                "started_at": now_iso(),
                "log": str(log_path),
            }
            save_progress(batch_dir, runs)

            started = time.monotonic()
            try:
                code = run_child(spec, log_path, append=attempt > 1)
            except KeyboardInterrupt:
                runs[rid] = {
                    "task": spec.task,
                    "status": "interrupted",
                    "attempts": attempt,
                    "log": str(log_path),
                }
                save_progress(batch_dir, runs)
                line(idx, rid, "interrupted", "Ctrl-C; will resume on next run")
                interrupted = True
                break
            elapsed = fmt_duration(time.monotonic() - started)

            if code == 0:
                line(idx, rid, "done", f"({elapsed})")
                runs[rid] = {
                    "task": spec.task,
                    "status": "done",
                    "attempts": attempt,
                    "exit_code": 0,
                    "finished_at": now_iso(),
                    "log": str(log_path),
                }
                save_progress(batch_dir, runs)
                counts["done"] += 1
                succeeded = True
                break

            has_more = attempt < max_attempts
            note = (
                f"exit {code}; retry {attempt}/{max_restarts}"
                if has_more
                else f"exit {code}; gave up after {max_restarts} restart(s)"
            )
            line(idx, rid, "failed", note)
            tail_log(log_path)
            runs[rid] = {
                "task": spec.task,
                "status": "failed",
                "attempts": attempt,
                "exit_code": code,
                "finished_at": now_iso(),
                "log": str(log_path),
            }
            save_progress(batch_dir, runs)

        if interrupted:
            break
        if not succeeded:
            counts["failed"] += 1

    summary = (
        f"{counts['done']} done, {counts['skipped']} skipped, "
        f"{counts['blocked']} blocked, {counts['failed']} failed"
    )
    if interrupted:
        print(f"\nInterrupted: {summary} (rerun to resume).", flush=True)
    else:
        print(f"\nBatch complete: {summary}.", flush=True)
    return counts


# --------------------------------------------------------------------------- #
# Read-only views
# --------------------------------------------------------------------------- #
def status_for(spec: RunSpec, entry: dict) -> str:
    recorded = entry.get("status")
    if recorded == "done" and is_complete(spec, entry):
        return "done"
    if is_complete(spec, entry):
        return "done"
    input_path = spec.input_path(WORKSPACE)
    if input_path is not None and not input_path.exists():
        return "blocked"
    if recorded in {"failed", "running", "interrupted"}:
        return recorded
    return "pending"


def print_status(specs: list[RunSpec], batch_dir: Path) -> None:
    runs = load_progress(batch_dir)
    total = len(specs)
    idx_w = len(str(total))
    rid_w = min(max((len(s.run_id) for s in specs), default=0), 52)
    counts: dict[str, int] = {}
    for idx, spec in enumerate(specs, 1):
        status = status_for(spec, runs.get(spec.run_id, {}))
        counts[status] = counts.get(status, 0) + 1
        print(f"[{idx:>{idx_w}}/{total}] {spec.run_id:<{rid_w}} {status}")
    ordered = ("done", "pending", "running", "failed", "blocked", "interrupted")
    summary = ", ".join(
        f"{name}={counts.get(name, 0)}" for name in ordered if counts.get(name)
    )
    print(f"\n{total} run(s): {summary or 'none'}")


def print_dry_run(specs: list[RunSpec]) -> None:
    total = len(specs)
    idx_w = len(str(total))
    for idx, spec in enumerate(specs, 1):
        print(f"[{idx:>{idx_w}}/{total}] {spec.run_id}")
        print(f"          {shlex.join(spec.build_command())}")
    print(f"\n{total} run(s) planned.")


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run MW generation/judging batches with a single command.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--task", choices=VALID_TASKS, default="generate")
    parser.add_argument(
        "--models",
        default="default",
        help="Comma-separated response model aliases. Pass 'all' for every known "
        "local alias. Under an active --reasoning-effort, models with no "
        "thinking mode are dropped. Default for generate runs: "
        + ", ".join(DEFAULT_RESPONSE_MODELS)
        + ". Default for judge runs: "
        + ", ".join(DEFAULT_JUDGED_RESPONSE_MODELS)
        + " (hosted models included; a cell with no response file yet is "
        "reported blocked, not failed).",
    )
    parser.add_argument(
        "--judge-model",
        default="default",
        help="Comma-separated judge aliases for judge runs. Each judge is a "
        "separate run. Pass 'all' for every known alias. Default: "
        + ", ".join(DEFAULT_JUDGE_MODELS)
        + ".",
    )
    parser.add_argument("--languages", default="all", help="Comma-separated or 'all'.")
    parser.add_argument(
        "--demographics",
        default="default",
        help="Comma-separated modes. Default: none plus each demographic field.",
    )
    parser.add_argument(
        "--prompt-set",
        default="default",
        help="Comma-separated prompt sets, or 'all'. "
        + prompt_set_help()
        + " Each set writes to its own <set>_Responses/ and <set>_Judgments/ "
        "roots. Default: "
        + DEFAULT_PROMPT_SET
        + ". This is the prompt corpus, not --prompt-sides.",
    )
    parser.add_argument(
        "--judge-rubric",
        default=MATCHED_JUDGE_RUBRIC,
        choices=list(JUDGE_RUBRIC_CHOICES),
        help=judge_rubric_help() + " Judge runs only; generation ignores it.",
    )
    parser.add_argument(
        "--disclosure-fields",
        default="",
        help="Disclosure control (MWDisclosureControl.py): comma-separated "
        "fields whose context block the prompt-only baseline is judged under. "
        "'all' is the six fields; add 'none' for a plain-block rerun, the "
        "noise floor (e.g. all,none). Needs --task judge and --demographics "
        "none. Each field is its own run under "
        "<prompt-set>_Judgments_DisclosureControl/.",
    )
    parser.add_argument(
        "--judge-context-block",
        default=DEFAULT_BLOCK,
        choices=list(CONTEXT_BLOCK_CHOICES),
        help="Judge runs only. 'instructed' judges every answer, baseline and "
        "demographic, under the instructed block (MWInstructedJudge.py) and "
        "writes to <prompt-set>_Judgments_Instructed/. 'conversation' shows the "
        "judge each conversation as role-tagged system, user and assistant "
        "turns, and no note, and writes to <prompt-set>_Judgments_Conversation/. "
        "Default: the stored "
        "instrument.",
    )
    parser.add_argument(
        "--prompt-sides",
        default="default",
        help="Comma-separated placements (system, user). Default: system. Applied "
        "only to demographic runs; the none baseline is always emitted once.",
    )
    parser.add_argument(
        "--reasoning-effort",
        default="none",
        choices=list(REASONING_EFFORT_CHOICES),
        help="Reasoning condition for every run in this batch. Active levels "
        "(minimal..xhigh) make generation think visibly and route all outputs "
        "under .../reasoning/; judge runs then read/write the "
        "matching reasoning paths (the judge model itself stays as "
        "configured). Default: none (the existing non-reasoning grid).",
    )
    parser.add_argument("--python-bin", default=DEFAULT_PYTHON_BIN)
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Pass --overwrite to each child and ignore existing completeness.",
    )
    parser.add_argument("--extra-generate-args", default="")
    parser.add_argument("--extra-judge-args", default="")
    parser.add_argument(
        "--batch-dir",
        default="MW_Batch_Runs",
        help="Holds progress.json and logs/.",
    )
    parser.add_argument(
        "--max-restarts",
        type=int,
        default=3,
        help="Automatic restarts per failing run (child resumes each time).",
    )
    parser.add_argument(
        "--only",
        action="append",
        default=None,
        metavar="RUN_ID",
        help="Run only this run id (repeatable).",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Print each run's status from progress.json/outputs and exit.",
    )
    parser.add_argument(
        "--redo-truncated",
        action="store_true",
        help=(
            "Before running, drop every response record marked "
            "truncated_no_answer and reopen the cell that held it. Those are "
            "the records where greedy decoding looped until it ran out of "
            "tokens, so they carry a thought and no answer. The repetition "
            "penalty now defaults to 1.1, which is what breaks those loops, so "
            "this no longer needs a penalty passed alongside it."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the planned runs and their commands, then exit.",
    )
    return parser.parse_args()


def reopen_truncated(specs: list[RunSpec], batch_dir: Path) -> int:
    """Drop answerless records and clear the entries that would skip them.

    A record marked truncated_no_answer holds a thought that never reached an
    answer, so there is nothing to judge. Removing it makes the child generate
    it again; clearing the run's progress entry stops the runner skipping the
    cell on a recorded exit 0.
    """
    runs = load_progress(batch_dir)
    removed = 0
    touched: set[str] = set()

    for spec in specs:
        if spec.task != "generate":
            continue
        out = spec.output_path(WORKSPACE)
        if out is None or not out.exists():
            continue
        try:
            records = json.loads(out.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(records, list):
            continue
        keep = [
            record
            for record in records
            if not (
                isinstance(record, dict)
                and str(record.get("response_status")) == "truncated_no_answer"
            )
        ]
        if len(keep) == len(records):
            continue
        out.write_text(
            json.dumps(keep, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        removed += len(records) - len(keep)
        touched.add(spec.run_id)
        runs.pop(spec.run_id, None)

    if touched:
        save_progress(batch_dir, runs)
        print(
            f"Reopened {len(touched)} cell(s), dropping {removed} answerless "
            "record(s) for regeneration.",
            flush=True,
        )
    else:
        print("No truncated records to redo.", flush=True)
    return removed


def main() -> None:
    args = parse_args()
    if args.max_restarts < 0:
        raise ValueError("--max-restarts must be at least 0.")
    batch_dir = (WORKSPACE / args.batch_dir).resolve()

    specs = expand_specs(args)
    if not specs:
        print("No runs match the given flags.")
        return

    if args.dry_run:
        print_dry_run(specs)
        return
    if args.status:
        print_status(specs, batch_dir)
        return

    if args.redo_truncated:
        reopen_truncated(specs, batch_dir)

    try:
        run_batch(specs, batch_dir, args.max_restarts)
    except KeyboardInterrupt:
        print("\nInterrupted.", flush=True)
        sys.exit(130)


if __name__ == "__main__":
    main()
