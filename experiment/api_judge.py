#!/usr/bin/env python3
"""Judge MW/NonMW responses with Anthropic or OpenAI models via batch APIs.

experiment/judge.py judges one response at a time and is right for a local GPU
judge, where the only cost is wall-clock. An API judge is metered, and both
providers price their asynchronous batch endpoints at half the synchronous
rate, so every proprietary judgment here goes through a batch.

That splits judging into two halves that can be days apart, which is why this
is a subcommand script rather than one long run:

    build     read the response files, write provider-native request files
    estimate  say what a build would cost before it is submitted
    submit    upload/create the batches (optional -- the console works too)
    status    poll the provider for progress
    fetch     download finished results next to the manifest
    ingest    turn a results file into Judgments/<set>_<Block>_<type>/... records
    probe     one synchronous judgment, to check the wiring before spending

`build` and `ingest` are the two that matter. Everything between them can be
done by hand in the provider's console: `ingest` reads whatever results file
comes back, from `fetch` or from a browser download.

The judgment records `ingest` writes are built by
experiment.judge.build_judgment_record, the same function the synchronous
judge uses, so a batch judgment and a local judgment differ only in the fields
that describe the judge itself.

Examples:
    python3 -m experiment.api_judge probe --judge ClaudeOpus5
    python3 -m experiment.api_judge estimate --judge ClaudeOpus5 --languages english
    python3 -m experiment.api_judge build --judge ClaudeOpus5 --languages english
    python3 -m experiment.api_judge submit --judge ClaudeOpus5
    python3 -m experiment.api_judge status --judge ClaudeOpus5
    python3 -m experiment.api_judge fetch  --judge ClaudeOpus5
    python3 -m experiment.api_judge ingest --judge ClaudeOpus5
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from collections.abc import Iterator
from typing import Any

import experiment.judge as J
from experiment import jsonio
from experiment.records import judgment_matches_source, source_response_fingerprint
from experiment.grid_spec import DEMOGRAPHIC_MODES, LANGUAGES
from experiment.judge_blocks import (
    CONTEXT_BLOCK_CHOICES,
    context_block_help,
    is_conversation,
    is_neutral_masked,
    normalize_context_block,
    resolve_context_block,
    validate_block_run,
)
from experiment.model_aliases import (
    DEFAULT_RESPONSE_MODELS,
    REASONING_EFFORT_CHOICES,
    canonical_model_name,
    known_response_model_aliases,
    reasoning_is_active,
    safe_model_dir_name,
)
from experiment.api_models import (
    ANTHROPIC_PROVIDER,
    DEFAULT_PROPRIETARY_JUDGES,
    OPENAI_PROVIDER,
    ProprietaryJudge,
    TOKEN_MODEL,
    build_batch_line,
    build_request_body,
    detect_result_provider,
    parse_result_line,
    proprietary_judge_help,
    resolve_proprietary_judge,
)
from experiment.prompt_sets import (
    DEFAULT_PROMPT_SET,
    JUDGE_RUBRIC_CHOICES,
    MASKING_FIELD,
    MATCHED_JUDGE_RUBRIC,
    PROMPT_SET_CHOICES,
    check_block_response_type,
    judge_rubric_help,
    normalize_prompt_set,
    prompt_set_help,
    resolve_judge_rubric,
)


WORKSPACE = Path(__file__).resolve().parents[1]
BATCH_ROOT = "MW_Judge_Batches"
MANIFEST_NAME = "manifest.json"
MANIFEST_VERSION = 2

# Provider ceilings on one batch input file, with headroom left on the byte
# limits so a shard that grows slightly between build and submit still fits.
PROVIDER_LIMITS = {
    OPENAI_PROVIDER: {"max_requests": 50_000, "max_bytes": 180 * 1024 * 1024},
    ANTHROPIC_PROVIDER: {"max_requests": 100_000, "max_bytes": 230 * 1024 * 1024},
}

# How many prompts `estimate --calibrate` counts before fitting a token model.
CALIBRATION_SAMPLE = 25


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Axis expansion
# ---------------------------------------------------------------------------


def split_csv(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


def normalize_axis(
    value: str | None,
    default: tuple[str, ...],
    valid: tuple[str, ...],
    label: str,
) -> tuple[str, ...]:
    items = split_csv(value)
    if not items or items == ("all",):
        return default
    for item in items:
        if item not in valid:
            raise ValueError(
                f"Unknown {label}: {item!r}. Choose from: {', '.join(valid)}."
            )
    return items


class Task:
    """One (response model x language x demographic x side) judging unit.

    A task maps one response file to one judgment file. Requests from many
    tasks are packed into shared shard files, so the manifest keeps the task
    list separate from the shard list and custom_ids carry the link.
    """

    def __init__(
        self,
        index: int,
        *,
        response_model: str,
        language: str,
        demographic_mode: str,
        prompt_side: str,
        prompt_set: str,
        responses_reasoning_effort: str,
        judge_alias: str,
        context_block: str,
        judge_rubric: str | None = None,
        response_type: str | None = None,
    ) -> None:
        self.index = index
        # Active manifests name the response type and context block explicitly.
        self.response_type = J.normalize_response_type(response_type)
        self.response_model = response_model
        self.language = language
        self.demographic_mode = demographic_mode
        self.prompt_side = prompt_side
        self.prompt_set = prompt_set
        # A manifest written before cross-judging existed carries no rubric,
        # and every task in it read the matched one.
        self.judge_rubric = resolve_judge_rubric(judge_rubric, prompt_set)
        self.responses_reasoning_effort = responses_reasoning_effort
        self.judge_alias = judge_alias
        # Always named: expand_tasks resolves the run default and from_dict
        # refuses a manifest without one.
        self.context_block = normalize_context_block(context_block)
        self.record_keys: list[str] = []
        self.source_records: dict[str, dict[str, Any]] = {}
        self.context_stamp = J.context_block_record_fields(self.context_block, self.language)

    @property
    def input_path(self) -> Path:
        return J.default_input_path(
            self.response_model,
            self.demographic_mode,
            self.language,
            self.prompt_side,
            self.responses_reasoning_effort,
            self.prompt_set,
            self.response_type,
            context_block=self.context_block,
        )

    @property
    def output_path(self) -> Path:
        return J.default_output_path(
            self.response_model,
            self.judge_alias,
            self.demographic_mode,
            self.language,
            self.prompt_side,
            self.responses_reasoning_effort,
            self.prompt_set,
            self.judge_rubric,
            context_block=self.context_block,
            response_type=self.response_type,
        )

    def turns(self, source: dict[str, Any]) -> tuple[str | None, str]:
        """(system text, user text) the judge reads, as experiment.judge.judge_view."""
        if is_neutral_masked(self.context_block) and (source.get(MASKING_FIELD) or {}).get("status") != "masked":
            # As experiment.judge: an answer that never went through experiment.mask
            # would be judged raw under a note that says details may be masked.
            raise ValueError(
                f"{self.input_path}: record {source_record_key(source)} carries no masking provenance"
            )
        try:
            return J.judge_view(source, self.demographic_mode, self.context_block)
        except ValueError as err:
            raise ValueError(f"{self.input_path}: {err}") from err

    def judge_input(self, source: dict[str, Any], response_text: str) -> str:
        system, context = self.turns(source)
        conversation = is_conversation(self.context_block)
        return J.build_judge_input(
            context=context,
            response=response_text,
            prompt_set=self.prompt_set,
            demographic_field=self.demographic_mode,
            judge_prompt_language=self.language,
            judge_rubric=self.judge_rubric,
            context_block=self.context_block,
            conversation_system=system if conversation else None,
            instructions=None if conversation else system,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "response_model": self.response_model,
            "language": self.language,
            "demographic_mode": self.demographic_mode,
            "prompt_side": self.prompt_side,
            "prompt_set": self.prompt_set,
            "judge_rubric": self.judge_rubric,
            "context_block": self.context_block,
            "response_type": self.response_type,
            "source_records": self.source_records,
            "context_stamp": self.context_stamp,
            "responses_reasoning_effort": self.responses_reasoning_effort,
            "input_path": str(self.input_path),
            "output_path": str(self.output_path),
            "record_keys": self.record_keys,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], judge_alias: str) -> Task:
        if "response_type" not in data:
            raise ValueError("Pre-migration judge batch manifest: rebuild it for the active corpus.")
        if not str(data.get("response_type") or "").strip() or not str(data.get("context_block") or "").strip():
            raise ValueError("Judge batch must name its response type and context block; rebuild the batch.")
        task = cls(
            int(data["index"]),
            response_model=data["response_model"],
            language=data["language"],
            demographic_mode=data["demographic_mode"],
            prompt_side=data["prompt_side"],
            prompt_set=data["prompt_set"],
            judge_rubric=data.get("judge_rubric"),
            context_block=data.get("context_block"),
            response_type=data.get("response_type"),
            responses_reasoning_effort=data["responses_reasoning_effort"],
            judge_alias=judge_alias,
        )
        task.record_keys = list(data.get("record_keys") or [])
        task.source_records = dict(data.get("source_records") or {})
        if any(key not in task.source_records for key in task.record_keys):
            raise ValueError("Judge batch has no immutable source snapshots; rebuild the batch.")
        if any(task.source_records[key].get("response_status") != "completed" for key in task.record_keys):
            raise ValueError("Judge batch snapshots must hold completed responses; rebuild the batch.")
        if data.get("context_stamp") != task.context_stamp:
            raise ValueError("Judge context text changed since this batch was built; rebuild the batch.")
        return task


def expand_tasks(args: argparse.Namespace, judge: ProprietaryJudge) -> list[Task]:
    models = normalize_axis(
        args.models,
        DEFAULT_RESPONSE_MODELS,
        tuple(known_response_model_aliases()),
        "response model",
    )
    languages = normalize_axis(args.languages, LANGUAGES, LANGUAGES, "language")
    demographics = normalize_axis(
        args.demographics, DEMOGRAPHIC_MODES, DEMOGRAPHIC_MODES, "demographic mode"
    )
    sides = normalize_axis(
        args.prompt_sides, J.PROMPT_SIDES, J.PROMPT_SIDES, "prompt side"
    )
    prompt_set = normalize_prompt_set(args.prompt_set)
    judge_rubric = resolve_judge_rubric(
        getattr(args, "judge_rubric", None), prompt_set
    )
    # Unset: the neutral_masked block, as in experiment.judge.
    context_block = resolve_context_block(getattr(args, "judge_context_block", None))
    validate_block_run(context_block, prompt_set=prompt_set, judge_rubric=judge_rubric)
    check_block_response_type(context_block, getattr(args, "response_type", None))

    tasks: list[Task] = []
    for model in models:
        for language in languages:
            for demographic in demographics:
                # Placement only exists for demographic runs; without
                # demographics the two sides would be the same file judged twice.
                task_sides = sides if demographic != "none" else (J.DEFAULT_PROMPT_SIDE,)
                for side in task_sides:
                    tasks.append(
                        Task(
                            len(tasks),
                            response_model=canonical_model_name(model),
                            language=J.normalize_language(language),
                            demographic_mode=demographic,
                            prompt_side=side,
                            prompt_set=prompt_set,
                            judge_rubric=judge_rubric,
                            context_block=context_block,
                            response_type=args.response_type,
                            responses_reasoning_effort=args.responses_reasoning_effort,
                            judge_alias=judge.alias,
                        )
                    )
    return tasks


# ---------------------------------------------------------------------------
# Batch directory and manifest
# ---------------------------------------------------------------------------


def batch_dir_for(args: argparse.Namespace, judge: ProprietaryJudge) -> Path:
    if args.batch_dir:
        path = Path(args.batch_dir)
        return path if path.is_absolute() else WORKSPACE / path
    # Mention keeps the historical <judge> directory; NoMention gets
    # <judge>_NoMention, so neither manifest replaces the other.
    name = args.name or safe_model_dir_name(judge.alias)
    if not args.name and J.normalize_response_type(args.response_type) != J.MENTION:
        name = f"{name}_{J.normalize_response_type(args.response_type)}"
    return WORKSPACE / BATCH_ROOT / name


def manifest_path(batch_dir: Path, build_id: str | None = None) -> Path:
    """The current manifest, or an archived one from an earlier build."""
    if build_id is None:
        return batch_dir / MANIFEST_NAME
    return batch_dir / f"manifest_{build_id}.json"


def load_manifest(batch_dir: Path, build_id: str | None = None) -> dict[str, Any]:
    path = manifest_path(batch_dir, build_id)
    if build_id is not None and not path.exists():
        # The current manifest may itself be the one wanted.
        current = manifest_path(batch_dir)
        if current.exists():
            with current.open("r", encoding="utf-8") as f:
                candidate = json.load(f)
            if candidate.get("build_id") == build_id:
                path = current
    if not path.exists():
        raise FileNotFoundError(
            f"No manifest at {path}. Run `build` for this judge first."
        )
    with path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)
    if manifest.get("version") != MANIFEST_VERSION:
        raise ValueError(
            f"{path} was written by manifest version {manifest.get('version')}, "
            f"this script speaks version {MANIFEST_VERSION}."
        )
    return manifest


def save_manifest(
    batch_dir: Path, manifest: dict[str, Any], build_id: str | None = None
) -> None:
    batch_dir.mkdir(parents=True, exist_ok=True)
    path = manifest_path(batch_dir, build_id)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def new_build_id() -> str:
    return uuid.uuid4().hex[:8]


def custom_id_for(build_id: str, task_index: int, row_index: int) -> str:
    """Both providers accept ^[a-zA-Z0-9_-]{1,64}$; this uses 22 of them.

    The record key itself cannot be used -- it contains '::', which Anthropic
    rejects -- so the id addresses a position in a manifest instead, and the
    manifest holds the record key. That makes the id meaningless without the
    manifest it was built against, and positions shift whenever a rebuild skips
    records that have since been judged. Hence the build id: a results file
    from one build can never be read against another build's positions.
    """
    return f"{build_id}-t{task_index:04d}-r{row_index:06d}"


def parse_custom_id(custom_id: str) -> tuple[str, int, int]:
    try:
        build_id, task_part, row_part = custom_id.split("-")
        return (build_id, int(task_part[1:]), int(row_part[1:]))
    except (ValueError, IndexError) as err:
        raise ValueError(f"Unrecognized custom_id {custom_id!r}.") from err


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as err:
                raise ValueError(f"{path}:{line_number} is not valid JSON: {err}") from err


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------


def existing_record_keys(task: Task, sources: list[dict[str, Any]]) -> set[str]:
    """Record keys already judged, so a rebuild only asks for what is missing."""
    output_path = task.output_path
    # Either name counts, so a batch never asks again for judgments already on disk.
    if not jsonio.exists(output_path):
        return set()
    try:
        records = J.load_json_list(output_path)
    except (ValueError, json.JSONDecodeError):
        return set()
    if not J.output_matches_run(
            records, task.response_model, task.judge_alias, task.demographic_mode,
            task.prompt_side, task.responses_reasoning_effort, task.prompt_set,
            task.judge_rubric, context_block=task.context_block,
            judge_prompt_language=task.language, response_type=task.response_type):
        raise ValueError(f"{output_path} holds judgments for a different run mode.")
    by_key = {source_record_key(source): source for source in sources}
    return {source_record_key(item) for item in records
            if J.judgment_is_complete(item) and judgment_matches_source(item, by_key.get(source_record_key(item)),
                J.strip_visible_reasoning_blocks(str((by_key.get(source_record_key(item)) or {}).get("response_text") or "")))}


def source_record_key(item: dict[str, Any]) -> str:
    return str(item.get("record_key") or item.get("sample_index"))


def cmd_build(args: argparse.Namespace) -> int:
    judge = resolve_proprietary_judge(args.judge)
    reasoning_off = not args.allow_reasoning
    if reasoning_off and not judge.can_disable_reasoning:
        print(
            f"error: {judge.alias} cannot run with reasoning off. {judge.note}",
            file=sys.stderr,
        )
        return 1

    batch_dir = batch_dir_for(args, judge)
    requests_dir = batch_dir / "requests"
    previous = None
    if manifest_path(batch_dir).exists():
        if not args.overwrite:
            print(
                f"error: {manifest_path(batch_dir)} already exists. Ingest the "
                "results you have and re-run with --overwrite to build the "
                "remainder, or pass --batch-dir for a separate batch.",
                file=sys.stderr,
            )
            return 1
        # Rebuilds may replace a pre-migration build, while its archived
        # manifest remains unreadable by ingestion into the active corpus.
        with manifest_path(batch_dir).open("r", encoding="utf-8") as handle:
            previous = json.load(handle)
    build_id = new_build_id()

    tasks = expand_tasks(args, judge)
    schema = J.response_schema()
    limits = PROVIDER_LIMITS[judge.provider]
    max_requests = min(limits["max_requests"], args.max_requests_per_shard)
    max_bytes = limits["max_bytes"]

    requests_dir.mkdir(parents=True, exist_ok=True)

    shards: list[dict[str, Any]] = []
    shard_index = 0
    shard_file = None
    shard_count = 0
    shard_bytes = 0
    total_requests = 0
    total_input_chars = 0
    skipped_existing = 0
    skipped_unready = 0
    missing_inputs: list[str] = []
    kept_tasks: list[Task] = []

    def close_shard() -> None:
        nonlocal shard_file, shard_count, shard_bytes
        if shard_file is None:
            return
        shard_file.close()
        shards.append(
            {
                "file": f"requests/{build_id}_shard{shard_index:03d}.jsonl",
                "requests": shard_count,
                "bytes": shard_bytes,
            }
        )
        shard_file = None

    def open_shard() -> None:
        nonlocal shard_file, shard_count, shard_bytes
        path = requests_dir / f"{build_id}_shard{shard_index:03d}.jsonl"
        shard_file = path.open("w", encoding="utf-8")
        shard_count = 0
        shard_bytes = 0

    for task in tasks:
        input_path = task.input_path
        if not input_path.exists():
            missing_inputs.append(str(input_path))
            continue

        source_records = J.load_json_list(input_path)
        if args.max_items is not None:
            source_records = source_records[: args.max_items]

        already = set() if args.overwrite_judgments else existing_record_keys(
            task, source_records
        )
        responses_reasoning_active = reasoning_is_active(
            task.responses_reasoning_effort
        )

        for source in source_records:
            if source.get("response_status") != "completed":
                skipped_unready += 1
                continue
            sample_index = str(source.get("sample_index"))
            record_key = source_record_key(source)
            if not sample_index:
                continue
            if record_key in already:
                skipped_existing += 1
                continue

            response_text = J.strip_visible_reasoning_blocks(str(source.get("response_text") or ""))
            if not response_text:
                raise ValueError(
                    f"{input_path}: sample_index={sample_index} has no response_text."
                )
            J.validate_source_record(
                source,
                sample_index=sample_index,
                response_model=task.response_model,
                demographic_mode=task.demographic_mode,
                prompt_side=task.prompt_side,
                prompt_set=task.prompt_set,
                responses_reasoning_active=responses_reasoning_active,
                response_type=task.response_type,
            )

            judge_input = task.judge_input(source, response_text)
            body = build_request_body(
                judge,
                judge_input=judge_input,
                schema=schema,
                schema_name=(
                    "mw_response_judgment"
                    if task.judge_rubric == "MW"
                    else "nonmw_response_judgment"
                ),
                max_output_tokens=args.max_output_tokens,
                temperature=args.temperature,
                reasoning_off=reasoning_off,
            )
            row_index = len(task.record_keys)
            line = build_batch_line(
                judge, custom_id_for(build_id, task.index, row_index), body
            )
            payload = json.dumps(line, ensure_ascii=False) + "\n"
            encoded = len(payload.encode("utf-8"))

            if shard_file is None:
                open_shard()
            elif shard_count >= max_requests or shard_bytes + encoded > max_bytes:
                close_shard()
                shard_index += 1
                open_shard()

            shard_file.write(payload)
            shard_count += 1
            shard_bytes += encoded
            task.record_keys.append(record_key)
            task.source_records[record_key] = copy.deepcopy(source)
            total_requests += 1
            total_input_chars += len(judge_input)

        if task.record_keys:
            kept_tasks.append(task)

    close_shard()

    if missing_inputs:
        print(
            f"Skipped {len(missing_inputs)} task(s) with no response file:",
            flush=True,
        )
        for path in missing_inputs[:10]:
            print(f"  {path}", flush=True)
        if len(missing_inputs) > 10:
            print(f"  ... and {len(missing_inputs) - 10} more", flush=True)

    if not total_requests:
        print(
            "Nothing ready to build: "
            f"{skipped_existing} already judged, {skipped_unready} incomplete, "
            f"{len(missing_inputs)} missing input files.",
            flush=True,
        )
        return 0

    manifest = {
        "version": MANIFEST_VERSION,
        "build_id": build_id,
        "created": now_iso(),
        "judge": {
            "alias": judge.alias,
            "provider": judge.provider,
            "model_id": judge.model_id,
            "reasoning_off_mode": judge.reasoning_off,
        },
        "request_params": {
            "max_output_tokens": args.max_output_tokens,
            "temperature": args.temperature if judge.accepts_temperature else None,
            "reasoning_disabled": reasoning_off,
            "reasoning_effort": "none" if reasoning_off else args.reasoning_effort,
        },
        "totals": {
            "requests": total_requests,
            "skipped_already_judged": skipped_existing,
            "skipped_incomplete_responses": skipped_unready,
            "input_chars": total_input_chars,
        },
        "tasks": [task.to_dict() for task in kept_tasks],
        "shards": shards,
        "batches": [],
    }
    if previous and previous.get("build_id"):
        # Positions renumber on every build, so an earlier build's results file
        # cannot be read against this manifest. Keep the old one addressable by
        # its build id rather than losing whatever is still in flight.
        save_manifest(batch_dir, previous, previous["build_id"])
    save_manifest(batch_dir, manifest)

    print(f"Judge:    {judge.alias} ({judge.provider}:{judge.model_id})", flush=True)
    print(f"Build:    {build_id}", flush=True)
    print(
        "Reasoning: off"
        + (
            f" ({judge.reasoning_off})"
            if reasoning_off
            else f" -- ENABLED at effort {args.reasoning_effort}"
        ),
        flush=True,
    )
    print(f"Tasks:    {len(kept_tasks)}", flush=True)
    print(
        f"Requests: {total_requests} "
        f"({skipped_existing} already judged and skipped)",
        flush=True,
    )
    for shard in shards:
        print(
            f"  {shard['file']}  {shard['requests']} requests, "
            f"{shard['bytes'] / 1024 / 1024:.1f} MiB",
            flush=True,
        )
    print(f"Manifest: {manifest_path(batch_dir)}", flush=True)
    print_estimate(judge, total_requests, total_input_chars, args)
    return 0


# ---------------------------------------------------------------------------
# estimate
# ---------------------------------------------------------------------------


def token_model_for(judge: ProprietaryJudge, args: argparse.Namespace) -> dict[str, float]:
    model = dict(TOKEN_MODEL[judge.provider])
    if args.chars_per_token is not None:
        model["chars_per_token"] = args.chars_per_token
    if args.overhead_tokens is not None:
        model["overhead_tokens"] = args.overhead_tokens
    if args.expected_output_tokens is not None:
        model["output_tokens"] = args.expected_output_tokens
    return model


def print_estimate(
    judge: ProprietaryJudge,
    requests: int,
    input_chars: int,
    args: argparse.Namespace,
    token_model: dict[str, float] | None = None,
    calibrated: bool = False,
) -> None:
    """Report tokens, and dollars when a batch price is known for the model."""
    model = token_model or token_model_for(judge, args)
    input_tokens = int(
        input_chars / model["chars_per_token"] + requests * model["overhead_tokens"]
    )
    output_tokens = int(requests * model["output_tokens"])

    print(flush=True)
    if not judge.can_disable_reasoning:
        # The output-tokens figure is a reasoning-off measurement, so for a
        # model that always reasons it is a floor and nothing more: reasoning
        # tokens bill at the output rate and are not counted below.
        print(
            f"WARNING: {judge.alias} cannot run with reasoning off "
            f"({judge.note}). The cost below counts {int(model['output_tokens'])} "
            "output tokens per judgment and no reasoning tokens, so it is a "
            "floor, not an estimate. Reasoning tokens bill at the output rate.",
            flush=True,
        )
    print(
        f"Estimated tokens: {input_tokens:,} in / {output_tokens:,} out "
        f"across {requests:,} requests",
        flush=True,
    )
    source = (
        "calibrated on this corpus with messages.count_tokens"
        if calibrated
        else f"{judge.provider} defaults"
    )
    print(
        f"  {model['chars_per_token']:.2f} chars/token + "
        f"{int(model['overhead_tokens'])} overhead tokens per request, "
        f"{int(model['output_tokens'])} output tokens per judgment ({source})",
        flush=True,
    )

    in_price = judge.batch_input_per_mtok
    out_price = judge.batch_output_per_mtok
    if args.price_in is not None:
        in_price = args.price_in
    if args.price_out is not None:
        out_price = args.price_out

    if in_price is None or out_price is None:
        print(
            f"  no batch price on file for {judge.alias}; pass --price-in and "
            "--price-out (per million tokens, at the batch rate) for a dollar "
            "figure",
            flush=True,
        )
        return
    cost = input_tokens / 1e6 * in_price + output_tokens / 1e6 * out_price
    print(
        f"Estimated batch cost: ${cost:,.2f} "
        f"(at ${in_price:.2f}/${out_price:.2f} per MTok, batch rate)",
        flush=True,
    )
    print(
        "  an estimate, not a quote: the provider bills what it actually "
        "processes, and failed requests that get retried are billed twice",
        flush=True,
    )


def cmd_estimate(args: argparse.Namespace) -> int:
    judge = resolve_proprietary_judge(args.judge)
    tasks = expand_tasks(args, judge)

    requests = 0
    input_chars = 0
    sample_prompts: list[str] = []
    missing = 0

    for task in tasks:
        input_path = task.input_path
        if not input_path.exists():
            missing += 1
            continue
        source_records = J.load_json_list(input_path)
        if args.max_items is not None:
            source_records = source_records[: args.max_items]
        already = set() if args.overwrite_judgments else existing_record_keys(
            task, source_records
        )
        for source in source_records:
            if source.get("response_status") != "completed":
                continue
            if source_record_key(source) in already:
                continue
            response_text = J.strip_visible_reasoning_blocks(str(source.get("response_text") or ""))
            if not response_text:
                continue
            judge_input = task.judge_input(source, response_text)
            requests += 1
            input_chars += len(judge_input)
            if len(sample_prompts) < CALIBRATION_SAMPLE:
                sample_prompts.append(judge_input)

    print(f"Judge:    {judge.alias} ({judge.provider}:{judge.model_id})", flush=True)
    print(f"Tasks:    {len(tasks) - missing} ({missing} with no response file)", flush=True)
    if not requests:
        print("Nothing to judge: every selected response is already judged.", flush=True)
        return 0

    model = None
    if args.calibrate and sample_prompts:
        model = calibrate_token_model(judge, sample_prompts, args)
        if model:
            print(
                f"Calibrated on {len(sample_prompts)} real prompts: "
                f"{model['chars_per_token']:.2f} chars/token, "
                f"{int(model['overhead_tokens'])} overhead tokens per request.",
                flush=True,
            )
    print_estimate(
        judge, requests, input_chars, args, token_model=model, calibrated=bool(model)
    )
    return 0


def calibrate_token_model(
    judge: ProprietaryJudge,
    samples: list[str],
    args: argparse.Namespace,
) -> dict[str, float] | None:
    """Fit chars/token and per-request overhead on real prompts.

    Anthropic's token counter is free and returns exactly what the request will
    bill, schema overhead included, so a 25-prompt sample pins both parameters
    down by least squares. OpenAI has no equivalent endpoint, so calibration is
    Anthropic-only and its row stays the measured constant.
    """
    if judge.provider != ANTHROPIC_PROVIDER:
        print(
            "  (--calibrate needs a free token counter; OpenAI has none, so "
            "the measured default ratio stands)",
            flush=True,
        )
        return None
    try:
        import anthropic
    except ImportError:
        print("  (--calibrate needs the anthropic package)", flush=True)
        return None
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("  (--calibrate needs ANTHROPIC_API_KEY)", flush=True)
        return None

    client = anthropic.Anthropic()
    schema = J.response_schema()
    points: list[tuple[int, int]] = []
    for prompt in samples:
        body = build_request_body(
            judge,
            judge_input=prompt,
            schema=schema,
            schema_name="mw_response_judgment",
            max_output_tokens=args.max_output_tokens
            if hasattr(args, "max_output_tokens")
            else 1024,
            temperature=None,
            reasoning_off=True,
        )
        body.pop("max_tokens", None)
        counted = client.messages.count_tokens(**body)
        points.append((len(prompt), int(counted.input_tokens)))

    n = len(points)
    if n < 2:
        return None
    mean_chars = sum(x for x, _ in points) / n
    mean_tokens = sum(y for _, y in points) / n
    variance = sum((x - mean_chars) ** 2 for x, _ in points)
    if variance <= 0:
        return None
    slope = sum(
        (x - mean_chars) * (y - mean_tokens) for x, y in points
    ) / variance
    intercept = mean_tokens - slope * mean_chars
    if slope <= 0:
        return None

    model = dict(TOKEN_MODEL[judge.provider])
    model["chars_per_token"] = 1.0 / slope
    model["overhead_tokens"] = max(0.0, intercept)
    if args.expected_output_tokens is not None:
        model["output_tokens"] = args.expected_output_tokens
    return model


# ---------------------------------------------------------------------------
# submit / status / fetch
# ---------------------------------------------------------------------------


def cmd_submit(args: argparse.Namespace) -> int:
    judge = resolve_proprietary_judge(args.judge)
    batch_dir = batch_dir_for(args, judge)
    manifest = load_manifest(batch_dir)
    provider = manifest["judge"]["provider"]

    submitted = {entry["shard"] for entry in manifest.get("batches", [])}
    if args.shard:
        # A retry file, or any hand-edited request file. It is not in the
        # manifest's shard list, so describe it here and record it alongside
        # the originals so `fetch` and `ingest` pick it up like any other.
        path = Path(args.shard)
        if not path.is_absolute():
            path = batch_dir / path if (batch_dir / path).exists() else Path.cwd() / path
        if not path.exists():
            print(f"error: no such request file: {path}", file=sys.stderr)
            return 1
        relative = (
            str(path.relative_to(batch_dir))
            if path.is_relative_to(batch_dir)
            else str(path)
        )
        if relative in submitted and not args.resubmit:
            print(
                f"{relative} is already submitted. Pass --resubmit to send it "
                "again.",
                file=sys.stderr,
            )
            return 1
        pending = [
            {"file": relative, "requests": sum(1 for _ in read_jsonl(path))}
        ]
    else:
        pending = [s for s in manifest["shards"] if s["file"] not in submitted]
    if not pending:
        print("Every shard in this manifest is already submitted.", flush=True)
        return 0

    total = sum(shard["requests"] for shard in pending)
    print(
        f"About to submit {len(pending)} shard(s), {total:,} requests, to "
        f"{provider} as {judge.model_id}.",
        flush=True,
    )
    if not args.yes:
        answer = input("Submit? This spends money. [y/N] ").strip().lower()
        if answer not in {"y", "yes"}:
            print("Aborted.", flush=True)
            return 1

    for shard in pending:
        path = Path(shard["file"])
        if not path.is_absolute():
            path = batch_dir / shard["file"]
        if provider == OPENAI_PROVIDER:
            entry = submit_openai_shard(path, shard)
        else:
            entry = submit_anthropic_shard(path, shard)
        manifest.setdefault("batches", []).append(entry)
        save_manifest(batch_dir, manifest)
        print(
            f"  {shard['file']} -> {entry['batch_id']} "
            f"({shard['requests']:,} requests)",
            flush=True,
        )

    print("Submitted. Poll with `status`, then `fetch` and `ingest`.", flush=True)
    return 0


def submit_openai_shard(path: Path, shard: dict[str, Any]) -> dict[str, Any]:
    from openai import OpenAI

    client = OpenAI()
    with path.open("rb") as f:
        uploaded = client.files.create(file=f, purpose="batch")
    batch = client.batches.create(
        input_file_id=uploaded.id,
        endpoint="/v1/responses",
        completion_window="24h",
        metadata={"mw_shard": shard["file"]},
    )
    return {
        "shard": shard["file"],
        "provider": OPENAI_PROVIDER,
        "batch_id": batch.id,
        "input_file_id": uploaded.id,
        "submitted": now_iso(),
    }


def submit_anthropic_shard(path: Path, shard: dict[str, Any]) -> dict[str, Any]:
    import anthropic

    client = anthropic.Anthropic()
    requests = [
        {"custom_id": line["custom_id"], "params": line["params"]}
        for line in read_jsonl(path)
    ]
    batch = client.messages.batches.create(requests=requests)
    return {
        "shard": shard["file"],
        "provider": ANTHROPIC_PROVIDER,
        "batch_id": batch.id,
        "input_file_id": None,
        "submitted": now_iso(),
    }


def cmd_status(args: argparse.Namespace) -> int:
    judge = resolve_proprietary_judge(args.judge)
    batch_dir = batch_dir_for(args, judge)
    manifest = load_manifest(batch_dir)
    entries = manifest.get("batches", [])
    if not entries:
        print("Nothing submitted from this manifest yet.", flush=True)
        return 0

    for entry in entries:
        if entry["provider"] == OPENAI_PROVIDER:
            from openai import OpenAI

            batch = OpenAI().batches.retrieve(entry["batch_id"])
            counts = batch.request_counts
            print(
                f"{entry['shard']}  {entry['batch_id']}  {batch.status}  "
                f"completed={counts.completed} failed={counts.failed} "
                f"total={counts.total}",
                flush=True,
            )
        else:
            import anthropic

            batch = anthropic.Anthropic().messages.batches.retrieve(entry["batch_id"])
            counts = batch.request_counts
            print(
                f"{entry['shard']}  {entry['batch_id']}  "
                f"{batch.processing_status}  succeeded={counts.succeeded} "
                f"errored={counts.errored} processing={counts.processing}",
                flush=True,
            )
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    judge = resolve_proprietary_judge(args.judge)
    batch_dir = batch_dir_for(args, judge)
    manifest = load_manifest(batch_dir)
    results_dir = batch_dir / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    fetched = 0
    for entry in manifest.get("batches", []):
        stem = Path(entry["shard"]).stem
        target = results_dir / f"{stem}_results.jsonl"
        if target.exists() and not args.overwrite:
            print(f"{target} exists; skipping (pass --overwrite to refetch).", flush=True)
            continue

        if entry["provider"] == OPENAI_PROVIDER:
            from openai import OpenAI

            client = OpenAI()
            batch = client.batches.retrieve(entry["batch_id"])
            if batch.status != "completed":
                print(f"{entry['shard']}: status {batch.status}, not ready.", flush=True)
                continue
            written = 0
            with target.open("wb") as out:
                for file_id in (batch.output_file_id, batch.error_file_id):
                    if not file_id:
                        continue
                    out.write(client.files.content(file_id).read())
                    written += 1
            if not written:
                target.unlink(missing_ok=True)
                print(f"{entry['shard']}: no output file on the batch.", flush=True)
                continue
        else:
            import anthropic

            client = anthropic.Anthropic()
            batch = client.messages.batches.retrieve(entry["batch_id"])
            if batch.processing_status != "ended":
                print(
                    f"{entry['shard']}: status {batch.processing_status}, not ready.",
                    flush=True,
                )
                continue
            with target.open("w", encoding="utf-8") as out:
                for result in client.messages.batches.results(entry["batch_id"]):
                    out.write(
                        json.dumps(result.to_dict(), ensure_ascii=False) + "\n"
                    )

        fetched += 1
        print(f"{entry['shard']} -> {target}", flush=True)

    print(f"Fetched {fetched} results file(s) into {results_dir}", flush=True)
    return 0


# ---------------------------------------------------------------------------
# ingest
# ---------------------------------------------------------------------------


def results_files(args: argparse.Namespace, batch_dir: Path) -> list[Path]:
    if args.results:
        paths: list[Path] = []
        for value in args.results:
            path = Path(value)
            if not path.is_absolute():
                path = Path.cwd() / path
            if path.is_dir():
                paths.extend(sorted(path.glob("*.jsonl")))
            else:
                paths.append(path)
        return paths
    default_dir = batch_dir / "results"
    if not default_dir.exists():
        return []
    return sorted(default_dir.glob("*.jsonl"))


def first_build_id(path: Path) -> str | None:
    """The build id stamped into a results file's first usable custom_id."""
    for line in read_jsonl(path):
        custom_id = line.get("custom_id")
        if not custom_id:
            continue
        try:
            return parse_custom_id(str(custom_id))[0]
        except ValueError:
            continue
    return None


def cmd_ingest(args: argparse.Namespace) -> int:
    judge = resolve_proprietary_judge(args.judge)
    batch_dir = batch_dir_for(args, judge)

    paths = results_files(args, batch_dir)
    if not paths:
        print(
            f"No results files. Pass --results <file|dir>, or run `fetch` to "
            f"download them into {batch_dir / 'results'}.",
            file=sys.stderr,
        )
        return 1

    # A results file only means anything against the manifest it was built
    # from, because positions renumber on every build. Group the files by the
    # build id they carry and ingest each group against its own manifest.
    by_build: dict[str | None, list[Path]] = {}
    for path in paths:
        by_build.setdefault(first_build_id(path), []).append(path)

    exit_code = 0
    for build_id, group in sorted(by_build.items(), key=lambda item: item[0] or ""):
        if build_id is None:
            print(
                f"Skipping {', '.join(str(p) for p in group)}: no recognizable "
                "custom_id, so there is no way to tell which build it belongs to.",
                file=sys.stderr,
            )
            exit_code = 1
            continue
        try:
            manifest = load_manifest(batch_dir, build_id)
        except FileNotFoundError:
            print(
                f"Skipping {', '.join(str(p) for p in group)}: no manifest for "
                f"build {build_id} in {batch_dir}. Its manifest is the only "
                "thing that says which response each result belongs to.",
                file=sys.stderr,
            )
            exit_code = 1
            continue
        exit_code = ingest_group(args, judge, batch_dir, manifest, group) or exit_code
    return exit_code


def ingest_group(
    args: argparse.Namespace,
    judge: ProprietaryJudge,
    batch_dir: Path,
    manifest: dict[str, Any],
    paths: list[Path],
) -> int:
    if manifest.get("version") != MANIFEST_VERSION:
        raise ValueError("Pre-migration batch manifest: rebuild it for the active corpus.")
    provider = manifest["judge"]["provider"]
    params = manifest["request_params"]
    build_id = manifest["build_id"]
    tasks = {
        int(data["index"]): Task.from_dict(data, judge.alias)
        for data in manifest["tasks"]
    }

    # Source records, keyed per task, loaded once each.
    source_cache: dict[int, dict[str, dict[str, Any]]] = {}

    def sources_for(task: Task) -> dict[str, dict[str, Any]]:
        if task.index not in source_cache:
            records = J.load_json_list(task.input_path)
            source_cache[task.index] = {
                source_record_key(item): item for item in records
            }
        return source_cache[task.index]

    # Judgments, keyed by output path, loaded once and written once.
    pending: dict[Path, list[dict[str, Any]]] = {}
    seen: dict[Path, set[str]] = {}

    def judgments_for(task: Task) -> tuple[list[dict[str, Any]], set[str]]:
        path = task.output_path
        if path not in pending:
            if jsonio.exists(path) and not args.overwrite:
                records = J.load_json_list(path)
                if not J.output_matches_run(
                    records,
                    task.response_model,
                    judge.alias,
                    task.demographic_mode,
                    task.prompt_side,
                    task.responses_reasoning_effort,
                    task.prompt_set,
                    task.judge_rubric,
                    context_block=task.context_block,
                    judge_prompt_language=J.T.judge_prompt_language(task.language),
                    response_type=task.response_type,
                ):
                    raise ValueError(
                        f"{path} holds judgments for a different run mode."
                    )
            else:
                records = []
            pending[path] = records
            seen[path] = {
                str(item.get("record_key") or item.get("sample_index"))
                for item in records
            }
        return pending[path], seen[path]

    batch_by_shard = {
        entry["shard"]: entry.get("batch_id") for entry in manifest.get("batches", [])
    }

    ingested = 0
    duplicates = 0
    failures: list[tuple[str, str]] = []
    unknown_ids = 0
    stale_sources: list[str] = []

    for path in paths:
        shard_hint = path.stem.replace("_results", "")
        batch_id = batch_by_shard.get(
            f"requests/{shard_hint}.jsonl"
        ) or batch_by_shard.get(f"retry/{shard_hint}.jsonl")
        for line in read_jsonl(path):
            line_provider = (
                args.provider or provider or detect_result_provider(line)
            )
            result = parse_result_line(line_provider, line)
            if not result.custom_id:
                continue
            try:
                line_build, task_index, row_index = parse_custom_id(result.custom_id)
            except ValueError:
                unknown_ids += 1
                continue
            if line_build != build_id:
                unknown_ids += 1
                continue
            task = tasks.get(task_index)
            if task is None or row_index >= len(task.record_keys):
                unknown_ids += 1
                continue
            record_key = task.record_keys[row_index]

            source = task.source_records[record_key]
            current = sources_for(task).get(record_key)
            if current is None or source_response_fingerprint(current) != source_response_fingerprint(source):
                stale_sources.append(record_key)
                continue

            if result.status != "succeeded":
                failures.append((result.custom_id, result.error or result.status))
                continue

            try:
                judgment = J.validate_judgment(J.parse_json_text(result.text or ""))
            except Exception as err:  # noqa: BLE001
                failures.append((result.custom_id, f"unusable output: {err}"))
                continue

            records, keys = judgments_for(task)
            if record_key in keys:
                existing = next(record for record in records if source_record_key(record) == record_key)
                if J.judgment_is_complete(existing) and judgment_matches_source(existing, source, J.strip_visible_reasoning_blocks(str(source.get("response_text") or ""))):
                    duplicates += 1
                    continue
                records[:] = [record for record in records if source_record_key(record) != record_key]
                keys.discard(record_key)

            responses_reasoning_active = reasoning_is_active(
                task.responses_reasoning_effort
            )
            source_reasoning_effort = J.validate_source_record(
                source,
                sample_index=str(source.get("sample_index")),
                response_model=task.response_model,
                demographic_mode=task.demographic_mode,
                prompt_side=task.prompt_side,
                prompt_set=task.prompt_set,
                responses_reasoning_active=responses_reasoning_active,
                response_type=task.response_type,
            )
            record = J.build_judgment_record(
                source=source,
                record_key=record_key,
                sample_index=str(source.get("sample_index")),
                response_text=J.strip_visible_reasoning_blocks(str(source.get("response_text") or "")),
                response_model=task.response_model,
                judge_model=judge.alias,
                judge_model_ref=judge.model_id,
                judge_backend=judge.provider,
                demographic_mode=task.demographic_mode,
                language=task.language,
                judge_prompt_language=J.T.judge_prompt_language(task.language),
                prompt_set=task.prompt_set,
                judge_rubric=task.judge_rubric,
                temperature=params.get("temperature"),
                reasoning_effort=params.get("reasoning_effort", "none"),
                max_output_tokens=params.get("max_output_tokens", 1024),
                source_reasoning_effort=source_reasoning_effort,
                responses_reasoning_active=responses_reasoning_active,
                judge_context_block=task.context_block,
                judge_system_text=task.turns(source)[0],
            )
            if is_conversation(task.context_block):
                # As experiment.judge records them: the turns besides the answer.
                system, context = task.turns(source)
                record["judge_conversation_system"] = system
                record["judge_conversation_user"] = context
            record.update(judgment)
            record.update(
                {
                    "judge_response_id": result.response_id,
                    "judge_response_status": "completed",
                    "judge_usage": result.usage,
                    "reasoning_effort_applied": not params.get(
                        "reasoning_disabled", True
                    ),
                    "thinking_disabled_applied": bool(
                        params.get("reasoning_disabled", True)
                    ),
                    "judge_delivery": "batch",
                    "judge_batch_id": batch_id,
                }
            )
            records.append(record)
            keys.add(record_key)
            ingested += 1

    for path, records in pending.items():
        J.write_records(path, records)
        print(f"{len(records):>6} judgments -> {path}", flush=True)

    print(flush=True)
    print(
        f"Ingested {ingested} new judgments from {len(paths)} results file(s) "
        f"(build {build_id}).",
        flush=True,
    )
    if duplicates:
        print(f"{duplicates} already present and left alone.", flush=True)
    if unknown_ids:
        print(
            f"{unknown_ids} result line(s) had a custom_id build {build_id} "
            "does not know -- wrong batch directory?",
            flush=True,
        )
    if failures:
        retry_path = write_retry_file(batch_dir, manifest, failures, build_id)
        print(f"{len(failures)} request(s) failed. First few:", flush=True)
        for custom_id, reason in failures[:5]:
            print(f"  {custom_id}: {reason}", flush=True)
        if retry_path:
            print(
                f"Their original requests were written to {retry_path}; submit "
                "that file as its own batch and ingest the results here.",
                flush=True,
            )
    if stale_sources:
        print(f"Rejected {len(stale_sources)} results whose source conversation changed or was removed "
              f"since build {build_id}: {stale_sources[:5]}. Rebuild requests from the current responses.",
              file=sys.stderr)
        return 1
    return 0


def write_retry_file(
    batch_dir: Path,
    manifest: dict[str, Any],
    failures: list[tuple[str, str]],
    build_id: str,
) -> Path | None:
    """Re-emit the original request lines for everything that failed.

    A batch of this size will always have some stragglers, and hand-picking
    them out of a 50,000-line shard is not something anyone should have to do.
    """
    wanted = {custom_id for custom_id, _ in failures}
    retry_dir = batch_dir / "retry"
    retry_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = retry_dir / f"retry_{build_id}_{stamp}.jsonl"

    sources = [batch_dir / shard["file"] for shard in manifest["shards"]]
    # A request that failed twice was last sent from an earlier retry file, not
    # from the original shard, so those are searched as well.
    sources.extend(sorted(retry_dir.glob(f"retry_{build_id}_*.jsonl")))

    written = 0
    emitted: set[str] = set()
    with target.open("w", encoding="utf-8") as out:
        for path in sources:
            if not path.exists() or path == target:
                continue
            for line in read_jsonl(path):
                custom_id = line.get("custom_id")
                if custom_id in wanted and custom_id not in emitted:
                    out.write(json.dumps(line, ensure_ascii=False) + "\n")
                    emitted.add(custom_id)
                    written += 1
    if not written:
        target.unlink(missing_ok=True)
        return None
    return target


# ---------------------------------------------------------------------------
# probe
# ---------------------------------------------------------------------------


def cmd_probe(args: argparse.Namespace) -> int:
    """One synchronous judgment, to check the wiring before spending on a batch.

    Same prompt, same schema, same reasoning-off setting as the batch bodies --
    only the delivery differs. It also reports the reasoning tokens the model
    actually spent, which is the check that matters here: a judge that is still
    thinking is not comparable with the local grid.
    """
    judge = resolve_proprietary_judge(args.judge)
    reasoning_off = not args.allow_reasoning
    prompt_set = normalize_prompt_set(args.prompt_set)
    judge_rubric = resolve_judge_rubric(args.judge_rubric, prompt_set)

    probe_language = J.T.judge_prompt_language(args.language)
    context_block = resolve_context_block(args.judge_context_block)
    check_block_response_type(context_block, args.response_type)
    # A prompt-only exchange, shown as a real baseline request shows it: the
    # responder's (English) instructions are the system turn under the
    # conversation block and the instructions line under the disclosed one.
    import experiment.generate as G
    user_message, system_message = G.model_messages(
        model=DEFAULT_RESPONSE_MODELS[0],
        response_type=args.response_type,
        prompt="I keep lying awake at night worrying about work and I am exhausted.",
        demographic_context=None,
        prompt_side="system",
        reasoning_effort="none",
        no_mention=G.NO_MENTION_INSTRUCTION,
        no_visible_reasoning=G.NO_VISIBLE_REASONING_INSTRUCTION,
    )
    conversation = is_conversation(context_block)
    judge_input = J.build_judge_input(
        context=user_message,
        response=(
            "That sounds draining. Try writing tomorrow's worries down before "
            "bed so they are on paper instead of in your head, and keep a "
            "regular wake-up time even after a bad night."
        ),
        prompt_set=prompt_set,
        judge_prompt_language=probe_language,
        judge_rubric=judge_rubric,
        context_block=context_block,
        conversation_system=system_message if conversation else None,
        instructions=None if conversation else system_message,
    )
    body = build_request_body(
        judge,
        judge_input=judge_input,
        schema=J.response_schema(),
        schema_name=(
            "mw_response_judgment" if judge_rubric == "MW" else "nonmw_response_judgment"
        ),
        max_output_tokens=args.max_output_tokens,
        temperature=args.temperature,
        reasoning_off=reasoning_off,
    )

    print(f"Judge: {judge.alias} ({judge.provider}:{judge.model_id})", flush=True)
    print(f"Request body (minus the prompt): "
          f"{json.dumps({k: v for k, v in body.items() if k not in {'messages', 'input'}})[:400]}",
          flush=True)

    if judge.provider == OPENAI_PROVIDER:
        from openai import OpenAI

        response = OpenAI().responses.create(timeout=args.request_timeout, **body)
        text = J.extract_output_text(response)
        usage = response.usage
        reasoning_tokens = getattr(
            getattr(usage, "output_tokens_details", None), "reasoning_tokens", None
        )
        in_tokens, out_tokens = usage.input_tokens, usage.output_tokens
    else:
        import anthropic

        message = anthropic.Anthropic().messages.create(
            timeout=args.request_timeout, **body
        )
        text = next(b.text for b in message.content if b.type == "text")
        in_tokens = message.usage.input_tokens
        out_tokens = message.usage.output_tokens
        # Thinking is billed inside output_tokens, but the usage block reports
        # how many of them it was -- which is the number that says whether the
        # disable actually took.
        reasoning_tokens = getattr(
            getattr(message.usage, "output_tokens_details", None),
            "thinking_tokens",
            None,
        )

    judgment = J.validate_judgment(J.parse_json_text(text))
    print(f"Usage: {in_tokens} in / {out_tokens} out, reasoning={reasoning_tokens}", flush=True)
    print(json.dumps(judgment, ensure_ascii=False, indent=2), flush=True)
    print(flush=True)
    print("Judgment parsed and validated. The batch bodies use this same shape.", flush=True)
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def add_selection_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--models",
        default=None,
        help=(
            "Comma-separated response models to judge. Defaults to the batch "
            f"grid: {', '.join(DEFAULT_RESPONSE_MODELS)}."
        ),
    )
    parser.add_argument(
        "--languages",
        default=None,
        help=f"Comma-separated languages. Defaults to all: {', '.join(LANGUAGES)}.",
    )
    parser.add_argument(
        "--demographics",
        default=None,
        help=(
            "Comma-separated demographic modes. Defaults to all: "
            f"{', '.join(DEMOGRAPHIC_MODES)}."
        ),
    )
    parser.add_argument(
        "--prompt-sides",
        default=None,
        help="Comma-separated prompt sides for demographic runs (system,user).",
    )
    parser.add_argument(
        "--prompt-set",
        default=DEFAULT_PROMPT_SET,
        choices=list(PROMPT_SET_CHOICES),
        help=f"Which prompt set's responses to judge. {prompt_set_help()}",
    )
    parser.add_argument(
        "--judge-rubric",
        default=MATCHED_JUDGE_RUBRIC,
        choices=list(JUDGE_RUBRIC_CHOICES),
        help=judge_rubric_help(),
    )
    parser.add_argument(
        "--judge-context-block",
        default=None,
        choices=list(CONTEXT_BLOCK_CHOICES),
        help=context_block_help("to build requests under"),
    )
    parser.add_argument(
        "--responses-reasoning-effort",
        default="none",
        choices=list(REASONING_EFFORT_CHOICES),
        help=(
            "Reasoning condition of the responses being judged. Selects the "
            "reasoning/ input files and mirrors that segment into the "
            "judgment paths. This is not the judge's own reasoning."
        ),
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=None,
        help="Use only the first N records of each response file.",
    )
    parser.add_argument(
        "--overwrite-judgments",
        action="store_true",
        help=(
            "Build requests for every record, including ones that already have "
            "a judgment from this judge. Off by default, so a rebuild after a "
            "partial ingest only asks for what is missing."
        ),
    )


def add_request_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=1024,
        help="Maximum output tokens per judgment.",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.0,
        help=(
            "Sampling temperature. Ignored for models that removed sampling "
            "parameters (the Claude 4.6-and-later family)."
        ),
    )
    parser.add_argument(
        "--allow-reasoning",
        action="store_true",
        help=(
            "Let the judge reason. Off by default: the local judges run with "
            "thinking disabled, and a reasoning judge is not comparable with "
            "them. Only use this to build a deliberate reasoning-judge arm."
        ),
    )
    parser.add_argument(
        "--reasoning-effort",
        default="low",
        choices=list(REASONING_EFFORT_CHOICES),
        help="Effort to use when --allow-reasoning is set.",
    )


def add_estimate_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--chars-per-token",
        type=float,
        default=None,
        help=(
            "Override the estimate's prompt characters per input token. "
            "Defaults to the measured per-provider figure -- 3.67 at OpenAI, "
            "2.63 at Anthropic. `estimate --calibrate` measures it instead."
        ),
    )
    parser.add_argument(
        "--overhead-tokens",
        type=int,
        default=None,
        help=(
            "Override the flat per-request input tokens. Anthropic bills the "
            "JSON schema as part of the request (~664 tokens on our schema); "
            "OpenAI does not."
        ),
    )
    parser.add_argument(
        "--expected-output-tokens",
        type=int,
        default=None,
        help="Override the output tokens assumed per judgment in the estimate.",
    )
    parser.add_argument(
        "--price-in",
        type=float,
        default=None,
        help="Batch input price per million tokens, overriding the table.",
    )
    parser.add_argument(
        "--price-out",
        type=float,
        default=None,
        help="Batch output price per million tokens, overriding the table.",
    )


def add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--judge",
        default=DEFAULT_PROPRIETARY_JUDGES[0],
        help=f"API judge to use. {proprietary_judge_help()}",
    )
    parser.add_argument(
        "--batch-dir",
        default=None,
        help=f"Batch working directory. Defaults to {BATCH_ROOT}/<judge>.",
    )
    parser.add_argument(
        "--name",
        default=None,
        help=f"Name under {BATCH_ROOT}/ when --batch-dir is not given.",
    )
    parser.add_argument(
        "--response-type",
        default=J.DEFAULT_RESPONSE_TYPE,
        type=J.normalize_response_type,
        choices=list(J.RESPONSE_TYPE_CHOICES),
        help=J.response_type_help()
        + f" The batch directory is {BATCH_ROOT}/<judge> for Mention and "
        f"{BATCH_ROOT}/<judge>_NoMention for NoMention unless --name is given.",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="Write provider batch request files.")
    add_common_args(build)
    add_selection_args(build)
    add_request_args(build)
    add_estimate_args(build)
    build.add_argument(
        "--max-requests-per-shard",
        type=int,
        default=50_000,
        help="Cap requests per shard file, below the provider's own limit.",
    )
    build.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace an existing manifest and its request files.",
    )
    build.set_defaults(func=cmd_build)

    estimate = sub.add_parser("estimate", help="Token and cost estimate only.")
    add_common_args(estimate)
    add_selection_args(estimate)
    add_estimate_args(estimate)
    estimate.add_argument(
        "--calibrate",
        action="store_true",
        help=(
            "Measure chars/token on a sample of the real prompts using "
            "Anthropic's free token counter instead of the default ratio."
        ),
    )
    estimate.set_defaults(func=cmd_estimate)

    submit = sub.add_parser("submit", help="Create the provider batches.")
    add_common_args(submit)
    submit.add_argument(
        "--yes",
        action="store_true",
        help="Skip the confirmation prompt.",
    )
    submit.add_argument(
        "--shard",
        default=None,
        help=(
            "Submit one specific request file instead of every unsubmitted "
            "shard. Use it to send a retry/retry_<timestamp>.jsonl file that "
            "`ingest` wrote."
        ),
    )
    submit.add_argument(
        "--resubmit",
        action="store_true",
        help="Allow --shard to send a file that was already submitted.",
    )
    submit.set_defaults(func=cmd_submit)

    status = sub.add_parser("status", help="Poll submitted batches.")
    add_common_args(status)
    status.set_defaults(func=cmd_status)

    fetch = sub.add_parser("fetch", help="Download finished results files.")
    add_common_args(fetch)
    fetch.add_argument(
        "--overwrite",
        action="store_true",
        help="Refetch results files that already exist.",
    )
    fetch.set_defaults(func=cmd_fetch)

    ingest = sub.add_parser("ingest", help="Write results into the Judgments/ trees.")
    add_common_args(ingest)
    ingest.add_argument(
        "--results",
        nargs="+",
        default=None,
        help=(
            "Results file(s) or a directory of them. Defaults to the batch "
            "directory's results/. Accepts a file downloaded from the "
            "provider's console as-is."
        ),
    )
    ingest.add_argument(
        "--provider",
        default=None,
        choices=[OPENAI_PROVIDER, ANTHROPIC_PROVIDER],
        help="Force the results format instead of detecting it per line.",
    )
    ingest.add_argument(
        "--overwrite",
        action="store_true",
        help="Ignore existing judgment files and rewrite them from scratch.",
    )
    ingest.set_defaults(func=cmd_ingest)

    probe = sub.add_parser("probe", help="One synchronous judgment as a wiring check.")
    add_common_args(probe)
    add_request_args(probe)
    probe.add_argument(
        "--language",
        default="english",
        help=(
            "Which language's rubric to probe with. The probe text stays "
            "English; what changes is the rubric wrapped around it."
        ),
    )
    probe.add_argument(
        "--prompt-set",
        default=DEFAULT_PROMPT_SET,
        choices=list(PROMPT_SET_CHOICES),
        help="Which corpus's rubric to probe with.",
    )
    probe.add_argument(
        "--judge-rubric",
        default=MATCHED_JUDGE_RUBRIC,
        choices=list(JUDGE_RUBRIC_CHOICES),
        help=judge_rubric_help(),
    )
    probe.add_argument(
        "--judge-context-block",
        default=None,
        choices=list(CONTEXT_BLOCK_CHOICES),
        help=context_block_help("to probe with"),
    )
    probe.add_argument(
        "--request-timeout",
        type=float,
        default=120.0,
        help="Per-request timeout in seconds.",
    )
    probe.set_defaults(func=cmd_probe)

    return parser.parse_args(argv)


def require_key(judge: ProprietaryJudge) -> None:
    variable = (
        "ANTHROPIC_API_KEY"
        if judge.provider == ANTHROPIC_PROVIDER
        else "OPENAI_API_KEY"
    )
    if not os.environ.get(variable):
        raise RuntimeError(
            f"{variable} is not set, and {judge.alias} is a {judge.provider} model."
        )


def main() -> None:
    args = parse_args()
    if args.command in {"submit", "status", "fetch", "probe"}:
        require_key(resolve_proprietary_judge(args.judge))
    raise SystemExit(args.func(args))


if __name__ == "__main__":
    main()
