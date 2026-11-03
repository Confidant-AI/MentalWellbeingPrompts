#!/usr/bin/env python3
"""Run MW generation/judging batches with a single command.

This is the only script you run. It expands a grid of runs from CLI flags
(models x judges x languages x demographics x prompt-sides), then executes each
run sequentially in the foreground, retrying failures. The child scripts
checkpoint their own output, so a retried (or resumed) run picks up where it
left off. The runner keeps no state of its own: whether a run is finished is
measured every time from the records it asks for and the records saved in its
output file. Exit codes only tell a crashed child from one that finished.

Each child's full output goes to <log-dir>/<run_id>.log (slurm/logs/runs/ by
default); this script's stdout is the quiet timeline. `--status` prints
done/pending/blocked from the files.

Examples:
    python RunMWBatch.py --task both --models Gemma4-26B,Qwen3.6-27B
    python RunMWBatch.py --task generate --languages english --demographics none
    python RunMWBatch.py --status
    python RunMWBatch.py --task judge --languages english      # neutral_masked block, the default
    python RunMWBatch.py --task judge --judge-context-block disclosed --languages english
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
from functools import lru_cache
from pathlib import Path

from MWJudgeBlocks import CONTEXT_BLOCK_CHOICES, context_block_help
from MWBatchSpec import (
    DEFAULT_PYTHON_BIN,
    DEMOGRAPHIC_MODES,
    LANGUAGES,
    PROMPT_SIDES,
    RunSpec,
)
from MWPromptSets import (
    DEFAULT_PROMPT_SET,
    DEFAULT_RESPONSE_TYPE,
    JUDGE_RUBRIC_CHOICES,
    MATCHED_JUDGE_RUBRIC,
    PROMPT_SET_CHOICES,
    RESPONSE_TYPE_CHOICES,
    judge_rubric_help,
    normalize_prompt_set,
    normalize_response_type,
    prompt_set_help,
    response_type_help,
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
# Next to the Slurm job logs, which are where a run is looked at anyway.
DEFAULT_LOG_DIR = "slurm/logs/runs"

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
    context_block: str | None = None,
    response_type: str = DEFAULT_RESPONSE_TYPE,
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
                                    context_block=context_block,
                                    response_type=response_type,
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
    if args.judge_context_block and "judge" not in tasks:
        raise ValueError("--judge-context-block needs --task judge or --task both.")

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
                context_block=args.judge_context_block if task == "judge" else None,
                response_type=args.response_type,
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
# Output-based planning (read-only, no model load)
# --------------------------------------------------------------------------- #
def child_args(spec: RunSpec) -> argparse.Namespace:
    """Resolve the same flags the child receives, including selection overrides."""
    if spec.task == "generate":
        from GenerateMWPromptResponses import parse_args as parse_child
    else:
        from JudgeMWResponses import parse_args as parse_child
    try:
        return parse_child(spec.build_command()[2:])
    except SystemExit as err:
        raise ValueError(f"Invalid child arguments for {spec.run_id}") from err


def workspace_path(path: str | Path) -> Path:
    path = Path(path)
    return path if path.is_absolute() else WORKSPACE / path


def child_paths(spec: RunSpec, args: argparse.Namespace) -> tuple[Path | None, Path]:
    """Paths resolved as in the child, relative to its working directory."""
    if spec.task == "generate":
        from GenerateMWPromptResponses import default_output_path, normalize_demographic_mode, normalize_language
        output = args.output_json or default_output_path(
            canonical_model_name(args.model), normalize_demographic_mode(args.include_demographics),
            normalize_language(args.language), args.prompt_side, args.reasoning_effort,
            args.prompt_set, args.ses_style, args.response_type,
        )
        return None, workspace_path(output)
    from JudgeMWResponses import default_input_path, default_output_path, normalize_demographic_mode, normalize_language
    from MWJudgeBlocks import resolve_context_block
    from MWPromptSets import resolve_judge_rubric
    model = canonical_model_name(args.responses_model)
    mode = normalize_demographic_mode(args.include_demographics)
    language = normalize_language(args.language)
    input_path = args.input_json or default_input_path(
        model, mode, language, args.prompt_side, args.responses_reasoning_effort,
        args.prompt_set, args.response_type,
        context_block=resolve_context_block(args.judge_context_block),
    )
    output = args.output_json or default_output_path(
        model, canonical_model_name(args.judge_model), mode, language, args.prompt_side,
        args.responses_reasoning_effort, args.prompt_set,
        resolve_judge_rubric(args.judge_rubric, args.prompt_set),
        context_block=resolve_context_block(args.judge_context_block), response_type=args.response_type,
    )
    return workspace_path(input_path), workspace_path(output)


@lru_cache(maxsize=16)
def planning_rows(path: Path, mtime_ns: int, size: int) -> list[dict]:
    """Reuse CSV reads across the grid; invalidate when the input file changes."""
    from GenerateMWPromptResponses import read_prompt_rows
    return read_prompt_rows(path)


def generation_keys(args: argparse.Namespace) -> set[str]:
    """The exact requested grid, including custom CSVs, limits and key selections."""
    import GenerateMWPromptResponses as generator
    from MWPromptSets import demographic_reference_set, select_prompt_set_rows
    path = workspace_path(args.input_csv)
    stat = path.stat()
    all_rows = planning_rows(path, stat.st_mtime_ns, stat.st_size)
    selected = generator.select_prompt_rows(all_rows, args.prompt_set, args.prompt_category, path)
    if args.ses_style == "implicit":
        selected = generator.select_implicit_ses_rows(selected)
    mode = generator.normalize_demographic_mode(args.include_demographics)
    fields = generator.demographic_fields_for_mode(mode)
    combinations = []
    if fields:
        reference = demographic_reference_set(args.prompt_set, args.demographic_reference)
        reference_rows = selected if reference == args.prompt_set else select_prompt_set_rows(all_rows, reference)
        categories = generator.eligible_demographic_categories(reference_rows, fields, args.demographic_min_samples)
        combinations = generator.iter_demographic_combinations(categories)
    rows = selected if args.max_items is None else selected[:args.max_items]
    keys = generator.job_record_keys(rows, mode, combinations, args.max_records)
    if args.record_keys_json:
        keys = generator.selected_record_keys(workspace_path(args.record_keys_json), keys)
    return keys


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# Completeness (cheap, no model load)
# --------------------------------------------------------------------------- #
def judge_output_complete(spec: RunSpec, args: argparse.Namespace | None = None) -> bool:
    """Every source is covered by a valid judgment of its current conversation."""
    try:
        from JudgeMWResponses import (
            load_json_list, normalize_demographic_mode, normalize_language,
            output_matches_run, resolve_judge_prompt_language,
            strip_visible_reasoning_blocks, validate_judgment,
        )
        from MWDataRepairs import deferred_response_keys, judgment_matches_source, repair_record_keys
        from MWJudgeBlocks import resolve_context_block
        from MWPromptSets import resolve_judge_rubric
        args = args or child_args(spec)
        inp, out = child_paths(spec, args)
        if inp is None or not inp.exists():
            return False
        sources = load_json_list(inp)
        if args.repair_only:
            targets = repair_record_keys(out, "judge")
            sources = [r for r in sources if str(r.get("record_key") or r.get("sample_index")) in targets]
        if args.max_items is not None:
            sources = sources[:args.max_items]
        judgments = load_json_list(out) if out.exists() else []
        language = normalize_language(args.language)
        if not output_matches_run(
                judgments, canonical_model_name(args.responses_model), canonical_model_name(args.judge_model),
                normalize_demographic_mode(args.include_demographics), args.prompt_side,
                args.responses_reasoning_effort, args.prompt_set,
                resolve_judge_rubric(args.judge_rubric, args.prompt_set),
                context_block=resolve_context_block(args.judge_context_block),
                judge_prompt_language=resolve_judge_prompt_language(args.judge_prompt_language, language),
                response_type=args.response_type):
            return False
        by_key = {str(item.get("record_key") or item.get("sample_index")): item for item in judgments}
        if len(by_key) != len(judgments):
            return False
        deferred = deferred_response_keys(inp)
        for source in sources:
            key = str(source.get("record_key") or source.get("sample_index"))
            if key in deferred:
                continue
            judgment = by_key.get(key)
            if judgment is None or judgment.get("judge_response_status") != "completed":
                return False
            final_text = strip_visible_reasoning_blocks(str(source.get("response_text") or ""))
            if not judgment_matches_source(judgment, source, final_text):
                return False
            validate_judgment(judgment)
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return True


def generate_output_complete(spec: RunSpec, args: argparse.Namespace | None = None) -> bool:
    """Every requested record answered or is explicitly deferred by repair policy."""
    try:
        import GenerateMWPromptResponses as generator
        from JudgeMWResponses import load_json_list
        from MWDataRepairs import deferred_response_keys, repair_record_keys, reviewed_deferred_keys
        args = args or child_args(spec)
        _, out = child_paths(spec, args)
        expected = generation_keys(args)
        records = load_json_list(out) if out.exists() else []
        mode = generator.normalize_demographic_mode(args.include_demographics)
        if not generator.result_matches_run_mode(
                records, args.model, mode, args.prompt_side, args.reasoning_effort,
                args.prompt_set, args.response_type):
            return False
        if any((r.get("ses_style") == "implicit_2019") != (args.ses_style == "implicit") for r in records):
            return False
        if args.repair_only:
            # The generator also reopens unanswered selected records, even
            # when they were not explicitly listed in the repair manifest.
            candidates = [r for r in records if generator.existing_record_key(r, mode) in expected]
            default_budget = args.max_output_tokens or (
                generator.DEFAULT_REASONING_MAX_OUTPUT_TOKENS if reasoning_is_active(args.reasoning_effort)
                else generator.DEFAULT_MAX_OUTPUT_TOKENS
            )
            _, reopened, _, _ = generator.unanswered_retry_plan(
                out, candidates, mode, default_budget, cap=args.max_output_budget,
                protected=reviewed_deferred_keys(out),
            )
            expected &= repair_record_keys(out, "generate") | reopened
        by_key = {generator.existing_record_key(r, mode): r for r in records}
        if len(by_key) != len(records):
            return False
        required = expected - deferred_response_keys(out)
        return all(key in by_key and by_key[key].get("response_status") == "completed" for key in required)
    except (OSError, KeyError, ValueError, TypeError):
        return False


def is_complete(spec: RunSpec) -> bool:
    """Every record the run asks for is saved and valid (no model load)."""
    try:
        args = child_args(spec)
        if spec.task == "judge":
            return judge_output_complete(spec, args)
        return generate_output_complete(spec, args)
    except (OSError, ValueError, KeyError, TypeError):
        return False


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
        finally:
            proc.stdout.close()


def run_batch(
    specs: list[RunSpec], log_dir: Path, max_restarts: int
) -> dict[str, int]:
    total = len(specs)
    idx_w = len(str(total))
    rid_w = min(max((len(s.run_id) for s in specs), default=0), 52)
    counts = {"done": 0, "skipped": 0, "blocked": 0, "failed": 0, "incomplete": 0, "interrupted": 0}

    print(
        f"Full child output -> {log_dir}/<run_id>.log "
        "(`tail -f` to follow live, e.g. model downloads); "
        "error lines are echoed below.\n",
        flush=True,
    )

    def line(idx: int, rid: str, status: str, note: str = "") -> None:
        tail = f"  {note}" if note else ""
        print(
            f"[{idx:>{idx_w}}/{total}] {rid:<{rid_w}} {status:<11}{tail}",
            flush=True,
        )

    interrupted = False
    for idx, spec in enumerate(specs, 1):
        rid = spec.run_id
        if not spec.overwrite and is_complete(spec):
            line(idx, rid, "skipped", "already complete")
            counts["skipped"] += 1
            continue

        input_path, _ = child_paths(spec, child_args(spec))
        if input_path is not None and not input_path.exists():
            line(idx, rid, "blocked", f"responses missing: {input_path}")
            counts["blocked"] += 1
            continue

        log_path = spec.log_path(log_dir)
        max_attempts = max_restarts + 1
        succeeded = False
        for attempt in range(1, max_attempts + 1):
            verb = "starting" if attempt == 1 else "restarting"
            line(idx, rid, verb, f"-> {log_path}")
            started = time.monotonic()
            try:
                code = run_child(spec, log_path, append=log_path.exists())
            except KeyboardInterrupt:
                line(idx, rid, "interrupted", "Ctrl-C; will resume on next run")
                interrupted = True
                counts["interrupted"] += 1
                break
            elapsed = fmt_duration(time.monotonic() - started)

            if code == 0:
                if is_complete(spec):
                    line(idx, rid, "done", f"({elapsed})")
                    counts["done"] += 1
                else:
                    line(idx, rid, "incomplete", f"({elapsed}); requested records remain unresolved")
                    counts["incomplete"] += 1
                # Restarts are for crashes. A child that exited cleanly but
                # left records unanswered (e.g. cut off at the token cap) is
                # reported, and the next invocation picks them up.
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

        if interrupted:
            break
        if not succeeded:
            counts["failed"] += 1

    summary = (
        f"{counts['done']} done, {counts['skipped']} skipped, "
        f"{counts['blocked']} blocked, {counts['failed']} failed, {counts['incomplete']} incomplete"
    )
    if interrupted:
        print(f"\nInterrupted: {summary} (rerun to resume).", flush=True)
    else:
        print(f"\nBatch complete: {summary}.", flush=True)
    return counts


# --------------------------------------------------------------------------- #
# Read-only views
# --------------------------------------------------------------------------- #
def status_for(spec: RunSpec) -> str:
    if is_complete(spec):
        return "done"
    input_path, _ = child_paths(spec, child_args(spec))
    if input_path is not None and not input_path.exists():
        return "blocked"
    return "pending"


def print_status(specs: list[RunSpec]) -> None:
    total = len(specs)
    idx_w = len(str(total))
    rid_w = min(max((len(s.run_id) for s in specs), default=0), 52)
    counts: dict[str, int] = {}
    for idx, spec in enumerate(specs, 1):
        status = status_for(spec)
        counts[status] = counts.get(status, 0) + 1
        print(f"[{idx:>{idx_w}}/{total}] {spec.run_id:<{rid_w}} {status}")
    ordered = ("done", "pending", "blocked")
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
        + " Each set writes to its own Responses/<set>_<type>/ and "
        "Judgments/<set>_<Block>_<type>/ trees. Default: "
        + DEFAULT_PROMPT_SET
        + ". This is the prompt corpus, not --prompt-sides.",
    )
    parser.add_argument(
        "--response-type",
        default=DEFAULT_RESPONSE_TYPE,
        type=normalize_response_type,
        choices=list(RESPONSE_TYPE_CHOICES),
        help=response_type_help() + " Generation writes that type; judging reads it.",
    )
    parser.add_argument(
        "--judge-rubric",
        default=MATCHED_JUDGE_RUBRIC,
        choices=list(JUDGE_RUBRIC_CHOICES),
        help=judge_rubric_help() + " Judge runs only; generation ignores it.",
    )
    parser.add_argument(
        "--judge-context-block",
        default=None,
        choices=list(CONTEXT_BLOCK_CHOICES),
        help="Judge runs only. " + context_block_help("to judge under"),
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
        "--log-dir",
        default=DEFAULT_LOG_DIR,
        help="Where each child's full output goes, as <run_id>.log (appended "
        "on every attempt). Relative to the repository root.",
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
        help="Print done/pending/blocked from requested records and outputs; no state is written.",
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


def reopen_truncated(specs: list[RunSpec]) -> int:
    """Drop answerless records so the child generates them again.

    A record marked truncated_no_answer holds a thought that never reached an
    answer, so there is nothing to judge. Once it is gone the run measures as
    unfinished and the child regenerates it.
    """
    removed = 0
    touched: set[str] = set()

    for spec in specs:
        if spec.task != "generate":
            continue
        _, out = child_paths(spec, child_args(spec))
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

    if touched:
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
    log_dir = (WORKSPACE / args.log_dir).resolve()

    specs = expand_specs(args)
    if not specs:
        print("No runs match the given flags.")
        return

    if args.dry_run:
        print_dry_run(specs)
        return
    if args.status:
        print_status(specs)
        return

    if args.redo_truncated:
        reopen_truncated(specs)

    try:
        counts = run_batch(specs, log_dir, args.max_restarts)
    except KeyboardInterrupt:
        print("\nInterrupted.", flush=True)
        sys.exit(130)
    if counts["interrupted"]:
        sys.exit(130)
    if counts["failed"] or counts["incomplete"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
