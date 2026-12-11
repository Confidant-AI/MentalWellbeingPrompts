#!/usr/bin/env python3
"""Generate MW responses with OpenAI or Anthropic batch APIs.

The synchronous generator is convenient for local models and small API runs.
This companion keeps paid, large response runs reviewable and resumable:

    build   write provider-native request JSONL plus a manifest (no API call)
    submit  upload/create the batches after an explicit cost confirmation
    status  poll batches created by this CLI
    fetch   download completed provider result JSONL
    ingest  write the usual Responses/<set>_<type>/.../Responses*.json.gz checkpoints

OpenAI consumes the JSONL file directly after it is uploaded with
``purpose=batch``. Anthropic accepts the same requests inline on its batch
create endpoint, so ``submit`` reads the locally reviewable JSONL and sends its
``{custom_id, params}`` objects from the command line.

The defaults are the requested experiment slice: MW prompts, English,
prompt-only plus every single demographic field, system-side placement, and
reasoning disabled. ``--reasoning-effort`` opens the reasoning arm; see
``build_request_body`` for what each provider is sent.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import sys
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import experiment.generate as G
from experiment import jsonio
from experiment.grid_spec import DEMOGRAPHIC_MODES, LANGUAGES
from experiment.model_aliases import (
    REASONING_EFFORT_CHOICES,
    api_response_model_aliases,
    reasoning_is_active,
)
from experiment.api_models import (
    ANTHROPIC_PROVIDER,
    OPENAI_PROVIDER,
    ProprietaryJudge,
    anthropic_thinking_off,
    resolve_proprietary_judge,
)
from experiment.prompt_sets import (
    DEFAULT_PROMPT_SET,
    PROMPT_SET_CHOICES,
    demographic_reference_set,
    normalize_prompt_set,
    prompt_set_help,
    select_prompt_set_rows,
)


WORKSPACE = Path(__file__).resolve().parents[1]
BATCH_ROOT = "MW_Response_Batches"
MANIFEST_NAME = "manifest.json"
MANIFEST_VERSION = 2
RESPONSE_MODEL_ALIASES = api_response_model_aliases()
DEFAULT_RESPONSE_API_MODEL = "GPT5.6-Terra"
PROVIDER_LIMITS = {
    OPENAI_PROVIDER: {"max_requests": 50_000, "max_bytes": 180 * 1024 * 1024},
    ANTHROPIC_PROVIDER: {"max_requests": 100_000, "max_bytes": 230 * 1024 * 1024},
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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


def resolve_response_model(
    value: str, reasoning_effort: str = "none"
) -> ProprietaryJudge:
    model = resolve_proprietary_judge(value)
    if model.alias not in RESPONSE_MODEL_ALIASES:
        raise ValueError(
            f"{value!r} is not enabled as a batch response model. Choose from: "
            f"{', '.join(RESPONSE_MODEL_ALIASES)}."
        )
    # Only a reasoning-off build needs an off switch. A reasoning build is fine
    # on a model that cannot stop thinking.
    if not reasoning_is_active(reasoning_effort) and not model.can_disable_reasoning:
        raise ValueError(f"{model.alias} cannot run with reasoning disabled.")
    return model


def resolve_batch_model(value: str) -> ProprietaryJudge:
    """Resolve an enabled response alias without the reasoning-off gate.

    submit/status/fetch/ingest act on a build that already exists, and whether
    that build reasons is recorded in its manifest. Re-applying the gate here
    would refuse an always-on model whose reasoning build was legitimate.
    """
    return resolve_response_model(value, reasoning_effort="medium")


def build_reasoning_effort(args: argparse.Namespace) -> str:
    """The effort a command was invoked with ('none' outside build)."""
    return str(getattr(args, "reasoning_effort", "none") or "none").strip().lower()


def response_model_help() -> str:
    rows = []
    for alias in RESPONSE_MODEL_ALIASES:
        model = resolve_proprietary_judge(alias)
        rows.append(f"{alias}={model.provider}:{model.model_id}")
    return "; ".join(rows)


@dataclass
class Task:
    index: int
    model_alias: str
    language: str
    demographic_mode: str
    prompt_side: str
    prompt_set: str
    records: list[dict[str, Any]]
    # Defaulted so a manifest written before the reasoning arm existed still
    # loads, and still resolves to the non-reasoning output paths it was
    # ingested under.
    reasoning_effort: str = "none"
    # Active tasks default to NoMention. Pre-migration manifests are rejected
    # rather than reinterpreted as active tasks.
    response_type: str = G.DEFAULT_RESPONSE_TYPE

    @property
    def output_path(self) -> Path:
        return G.default_output_path(
            self.model_alias,
            self.demographic_mode,
            self.language,
            self.prompt_side,
            self.reasoning_effort,
            self.prompt_set,
            response_type=self.response_type,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "model_alias": self.model_alias,
            "language": self.language,
            "demographic_mode": self.demographic_mode,
            "prompt_side": self.prompt_side,
            "prompt_set": self.prompt_set,
            "reasoning_effort": self.reasoning_effort,
            "response_type": self.response_type,
            "output_path": str(self.output_path),
            # These are the exact pre-response records built with the request.
            # Ingest therefore does not depend on a later CSV/cache revision.
            "records": self.records,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Task":
        if "response_type" not in data:
            raise ValueError("Pre-migration response batch manifest: rebuild it for the active corpus.")
        task = cls(
            index=int(data["index"]),
            model_alias=str(data["model_alias"]),
            language=str(data["language"]),
            demographic_mode=str(data["demographic_mode"]),
            prompt_side=str(data["prompt_side"]),
            prompt_set=str(data["prompt_set"]),
            records=list(data.get("records") or []),
            reasoning_effort=str(data.get("reasoning_effort") or "none"),
            response_type=G.normalize_response_type(data["response_type"]),
        )
        for record in task.records:
            if (not G.result_matches_run_mode(
                    [record], task.model_alias, task.demographic_mode, task.prompt_side,
                    task.reasoning_effort, task.prompt_set, task.response_type)
                    or "model_system_instructions" not in record
                    or not str(record.get("model_user_message") or "").strip()):
                raise ValueError("Response batch records do not store the active prompt convention; rebuild the batch.")
        return task


def batch_dir_for(args: argparse.Namespace, model: ProprietaryJudge) -> Path:
    if args.batch_dir:
        path = Path(args.batch_dir)
        return path if path.is_absolute() else WORKSPACE / path
    # Mention builds keep the historical <model> directory; NoMention ones
    # get <model>_NoMention, so neither manifest replaces the other.
    name = args.name or G.safe_model_dir_name(model.alias)
    if not args.name and G.normalize_response_type(args.response_type) != G.MENTION:
        name = f"{name}_{G.normalize_response_type(args.response_type)}"
    return WORKSPACE / BATCH_ROOT / name


def manifest_path(batch_dir: Path, build_id: str | None = None) -> Path:
    if build_id is None:
        return batch_dir / MANIFEST_NAME
    return batch_dir / f"manifest_{build_id}.json"


def save_manifest(
    batch_dir: Path, manifest: dict[str, Any], build_id: str | None = None
) -> None:
    batch_dir.mkdir(parents=True, exist_ok=True)
    path = manifest_path(batch_dir, build_id)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def load_manifest(batch_dir: Path, build_id: str | None = None) -> dict[str, Any]:
    path = manifest_path(batch_dir, build_id)
    if build_id is not None and not path.exists():
        current = manifest_path(batch_dir)
        if current.exists():
            with current.open("r", encoding="utf-8") as f:
                candidate = json.load(f)
            if candidate.get("build_id") == build_id:
                return candidate
    if not path.exists():
        raise FileNotFoundError(f"No manifest at {path}. Run `build` first.")
    with path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)
    if manifest.get("version") != MANIFEST_VERSION:
        raise ValueError(
            f"{path} uses manifest version {manifest.get('version')}; "
            f"expected {MANIFEST_VERSION}."
        )
    return manifest


def new_build_id() -> str:
    return uuid.uuid4().hex[:8]


def custom_id_for(build_id: str, task_index: int, row_index: int) -> str:
    return f"{build_id}-t{task_index:04d}-r{row_index:06d}"


def parse_custom_id(custom_id: str) -> tuple[str, int, int]:
    try:
        build_id, task, row = custom_id.split("-")
        return build_id, int(task[1:]), int(row[1:])
    except (ValueError, IndexError) as err:
        raise ValueError(f"Unrecognized custom_id {custom_id!r}.") from err


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as err:
                raise ValueError(f"{path}:{line_number}: {err}") from err


def existing_record_keys(
    task: Task, overwrite: bool, retry_incomplete: bool = False
) -> set[str]:
    # Either name counts, so a batch never asks again for answers already on disk.
    if overwrite or not jsonio.exists(task.output_path):
        return set()
    records = G.load_existing_results(task.output_path)
    if not G.result_matches_run_mode(
        records,
        task.model_alias,
        task.demographic_mode,
        task.prompt_side,
        task.reasoning_effort,
        task.prompt_set,
        task.response_type,
    ):
        raise ValueError(f"{task.output_path} contains a different run mode.")
    return {
        G.existing_record_key(item, task.demographic_mode)
        for item in records
        if not retry_incomplete or item.get("response_status") == "completed"
    }


def build_request_body(
    model: ProprietaryJudge,
    *,
    prompt: str,
    system_context: str | None,
    max_output_tokens: int,
    temperature: float,
    reasoning_effort: str = "none",
) -> dict[str, Any]:
    """One provider-native request body.

    Reasoning off is the historical shape and is unchanged. Reasoning on
    differs per provider in three ways worth naming here:

      * OpenAI takes the level directly as reasoning.effort. Anthropic takes
        adaptive thinking plus output_config.effort, which is a separate field
        from the thinking switch. Neither accepts budget_tokens on this
        generation; Sonnet 5 returns a 400 for it.
      * Neither provider returns a raw chain of thought. Both return a summary
        when asked (OpenAI reasoning.summary, Anthropic thinking.display), so
        both are asked. Summarising changes nothing about what is billed.
      * Sampling parameters go away. Sonnet 5 rejects temperature outright
        (accepts_temperature is False for it), and a reasoning model is not
        documented to honour a temperature, so the parameter is dropped for
        every reasoning request. A reasoning record therefore stores
        temperature: None, and its responses are samples from the provider's
        own sampler rather than the greedy decode the reasoning-off grid used.
    """
    reasoning_on = reasoning_is_active(reasoning_effort)
    effort = str(reasoning_effort).strip().lower()

    if model.provider == OPENAI_PROVIDER:
        messages: list[dict[str, str]] = []
        if system_context:
            messages.append({"role": "system", "content": system_context})
        messages.append({"role": "user", "content": prompt})
        body: dict[str, Any] = {
            "model": model.model_id,
            "input": messages,
            "max_output_tokens": max_output_tokens,
            "reasoning": (
                {"effort": effort, "summary": "auto"}
                if reasoning_on
                else {"effort": "none"}
            ),
        }
        if model.accepts_temperature and not reasoning_on:
            body["temperature"] = temperature
        return body

    if model.provider == ANTHROPIC_PROVIDER:
        body = {
            "model": model.model_id,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_output_tokens,
        }
        # An empty system prompt is not a system prompt. The reasoning arm's
        # prompt-only condition has no demographic sentence and no
        # anti-thinking instruction, so the field is omitted rather than sent
        # blank.
        if system_context:
            body["system"] = system_context
        if reasoning_on:
            body["thinking"] = {"type": "adaptive", "display": "summarized"}
            body["output_config"] = {"effort": effort}
        else:
            # The off switch is per model: "disabled" on Sonnet 5 and Opus 5,
            # "between_tools" on Sonnet 5.5, where "disabled" is a 400.
            thinking = anthropic_thinking_off(model)
            if thinking is not None:
                body["thinking"] = thinking
        if model.accepts_temperature and not reasoning_on:
            body["temperature"] = temperature
        return body
    raise ValueError(f"Unsupported provider: {model.provider}")


def build_batch_line(
    model: ProprietaryJudge, custom_id: str, body: dict[str, Any]
) -> dict[str, Any]:
    if model.provider == OPENAI_PROVIDER:
        return {
            "custom_id": custom_id,
            "method": "POST",
            "url": "/v1/responses",
            "body": body,
        }
    return {"custom_id": custom_id, "params": body}


def demographic_combinations(
    categories: dict[str, list[str]],
) -> list[tuple[int, dict[str, str], str]]:
    """Python-3.9-compatible equivalent of the synchronous helper.

    The cluster environments run several Python versions. The synchronous
    generator's ``zip(..., strict=True)`` needs 3.10+, while building a batch
    should also work under the repository's default Python 3.9 interpreter.
    """
    fields = tuple(categories)
    combinations: list[tuple[int, dict[str, str], str]] = []
    for index, values in enumerate(
        itertools.product(*(categories[field] for field in fields)), start=1
    ):
        demographics = dict(zip(fields, values))
        combinations.append(
            (
                index,
                demographics,
                G.demographic_combination_key(demographics, fields),
            )
        )
    return combinations


def task_axes(args: argparse.Namespace) -> list[tuple[str, str, str]]:
    languages = normalize_axis(
        args.languages, ("english",), LANGUAGES, "language"
    )
    demographics = normalize_axis(
        args.demographics,
        DEMOGRAPHIC_MODES,
        DEMOGRAPHIC_MODES,
        "demographic mode",
    )
    sides = normalize_axis(
        args.prompt_sides, (G.DEFAULT_PROMPT_SIDE,), G.PROMPT_SIDES, "prompt side"
    )
    axes: list[tuple[str, str, str]] = []
    for language in languages:
        for demographic in demographics:
            task_sides = sides if demographic != "none" else (G.DEFAULT_PROMPT_SIDE,)
            for side in task_sides:
                axes.append((G.normalize_language(language), demographic, side))
    return axes


def build_record_and_body(
    *,
    row: dict[str, str],
    demographics: dict[str, str],
    combination_id: int | None,
    combination_key: str | None,
    task: Task,
    model: ProprietaryJudge,
    translation_cache: dict[str, dict[str, Any]],
    translations_path: Path,
    args: argparse.Namespace,
) -> tuple[dict[str, Any], dict[str, Any]]:
    source_language = G.source_language_for_row(row, task.language)
    prompt_translation = G.translate_text_cached(
        client=None,
        cache=translation_cache,
        cache_path=translations_path,
        text=row["prompt"],
        kind="prompt",
        source_language=source_language,
        target_language=task.language,
        translation_model=args.translation_model,
        max_retries=1,
        request_timeout=1.0,
        max_output_tokens=args.translation_max_output_tokens,
        sample_index=row["sample_index"],
    )
    translated_prompt = str(prompt_translation["translated_text"])
    demographic_context = (
        G.build_demographic_preamble(demographics, task.prompt_side)
        if demographics
        else ""
    )
    context_translation: dict[str, Any] | None = None
    if demographic_context:
        context_kind = (
            "demographic_context_first_person"
            if task.prompt_side == "user"
            else "demographic_context"
        )
        context_translation = G.translate_text_cached(
            client=None,
            cache=translation_cache,
            cache_path=translations_path,
            text=demographic_context,
            kind=context_kind,
            source_language="english",
            target_language=task.language,
            translation_model=args.translation_model,
            max_retries=1,
            request_timeout=1.0,
            max_output_tokens=args.translation_max_output_tokens,
        )
        demographic_context = str(context_translation["translated_text"])

    # Cached translations only, as for the prompt: a build in another language
    # needs the instructions translated once by the synchronous generator.
    instructions = G.instruction_translations(
        None,
        translation_cache,
        translations_path,
        target_language=task.language,
        translation_model=args.translation_model,
        max_retries=1,
        request_timeout=1.0,
        max_output_tokens=args.translation_max_output_tokens,
    )
    model_prompt, system_context = G.model_messages(
        model=model.model_id,
        response_type=task.response_type,
        prompt=translated_prompt,
        demographic_context=demographic_context,
        prompt_side=task.prompt_side,
        reasoning_effort=task.reasoning_effort,
        no_mention=instructions[G.NO_MENTION_KIND]["translated_text"],
        no_visible_reasoning=instructions[G.NO_VISIBLE_REASONING_KIND]["translated_text"],
    )
    reasoning_on = reasoning_is_active(task.reasoning_effort)
    if not reasoning_on and not system_context:
        # Reasoning off always carries NO_VISIBLE_REASONING_INSTRUCTION, so an
        # empty context there means the prompt was built wrong. Reasoning on
        # drops that instruction, and the prompt-only condition then has
        # nothing left to say, which is correct and not an error.
        raise ValueError("A reasoning-off batch request must have a system context.")

    record_key = G.record_key_for(
        row["sample_index"], task.demographic_mode, demographics
    )
    record: dict[str, Any] = {
        **G.base_record_for_row(row, task.demographic_mode, demographics),
        "sample_index": G.to_sample_index_value(row["sample_index"]),
        "record_key": record_key,
        "prompt_set": task.prompt_set,
        "prompt": translated_prompt,
        "original_prompt": row["prompt"],
        "language": task.language,
        "source_language": source_language,
        "prompt_translation_key": prompt_translation["translation_key"],
        "prompt_translation_status": prompt_translation["translation_status"],
        "translation_model": args.translation_model,
        "model_backend": model.provider,
        "model": model.alias,
        "model_resolved": model.model_id,
        "temperature": (
            args.temperature
            if model.accepts_temperature and not reasoning_on
            else None
        ),
        "reasoning_effort": task.reasoning_effort,
        "reasoning_enabled": reasoning_on,
        # Both providers take the level as a request parameter, so an effort
        # asked for here is an effort that was applied. A local backend records
        # False for this when its chat template ignores the level.
        "reasoning_effort_applied": reasoning_on,
        "thinking_disabled_applied": not reasoning_on,
        "max_output_tokens": args.max_output_tokens,
        "input_included_demographics": task.demographic_mode != "none",
        "demographic_mode": task.demographic_mode,
        "demographic_fields_included": list(demographics),
        **G.instruction_record_fields(task.response_type, instructions, task.reasoning_effort),
        **G.message_record_fields(
            model=model.model_id,
            response_type=task.response_type,
            reasoning_effort=task.reasoning_effort,
            user_message=model_prompt,
            system_message=system_context,
            instructions=instructions,
        ),
    }
    if combination_id is not None and combination_key is not None:
        record.update(
            {
                "demographic_combination_id": combination_id,
                "demographic_combination_key": combination_key,
                "demographic_category_strategy": "merged_then_threshold",
                "demographic_min_samples": args.demographic_min_samples,
            }
        )
    if context_translation is not None:
        record.update(
            {
                "demographic_context": demographic_context,
                "demographic_context_placement": task.prompt_side,
                "demographic_context_translation_key": context_translation[
                    "translation_key"
                ],
                "demographic_context_translation_status": context_translation[
                    "translation_status"
                ],
            }
        )
    body = build_request_body(
        model,
        prompt=model_prompt,
        system_context=system_context,
        max_output_tokens=args.max_output_tokens,
        temperature=args.temperature,
        reasoning_effort=task.reasoning_effort,
    )
    return record, body


def cmd_build(args: argparse.Namespace) -> int:
    reasoning_effort = build_reasoning_effort(args)
    model = resolve_response_model(args.model, reasoning_effort)
    if args.max_output_tokens is None:
        args.max_output_tokens = (
            G.DEFAULT_REASONING_MAX_OUTPUT_TOKENS
            if reasoning_is_active(reasoning_effort)
            else G.DEFAULT_MAX_OUTPUT_TOKENS
        )
    prompt_set = normalize_prompt_set(args.prompt_set)
    batch_dir = batch_dir_for(args, model)
    current_manifest = manifest_path(batch_dir)
    previous: dict[str, Any] | None = None
    if current_manifest.exists():
        if not args.overwrite:
            print(
                f"error: {current_manifest} already exists. Pass --overwrite "
                "to archive it and build the remaining responses.",
                file=sys.stderr,
            )
            return 1
        # Rebuilds may replace a pre-migration build, while its archived
        # manifest remains unreadable by ingestion into the active corpus.
        with current_manifest.open("r", encoding="utf-8") as handle:
            previous = json.load(handle)

    build_id = new_build_id()
    requests_dir = batch_dir / "requests"
    requests_dir.mkdir(parents=True, exist_ok=True)
    # Interrupted builds never have a manifest and leave only .tmp shards.
    # They cannot be submitted accidentally and are safe to replace here.
    for stale in requests_dir.glob("*.jsonl.tmp"):
        stale.unlink()
    all_rows = G.read_prompt_rows(Path(args.input_csv))
    selected_rows = G.select_prompt_rows(
        all_rows, prompt_set, args.prompt_category, Path(args.input_csv)
    )
    reference_selected_rows = selected_rows
    if args.max_items is not None:
        selected_rows = selected_rows[: args.max_items]
    selected_indexes = {row["sample_index"] for row in selected_rows}

    reference_set = demographic_reference_set(prompt_set, args.demographic_reference)
    reference_rows = (
        reference_selected_rows
        if reference_set == prompt_set
        else select_prompt_set_rows(all_rows, reference_set)
    )
    limits = PROVIDER_LIMITS[model.provider]
    max_requests = min(args.max_requests_per_shard, limits["max_requests"])
    max_bytes = limits["max_bytes"]

    shard_index = 0
    shard_file: Any | None = None
    shard_count = 0
    shard_bytes = 0
    shards: list[dict[str, Any]] = []
    tasks: list[Task] = []
    total_requests = 0
    skipped_existing = 0

    def open_shard() -> None:
        nonlocal shard_file, shard_count, shard_bytes
        path = requests_dir / f"{build_id}_shard{shard_index:03d}.jsonl.tmp"
        shard_file = path.open("w", encoding="utf-8")
        shard_count = 0
        shard_bytes = 0

    def close_shard() -> None:
        nonlocal shard_file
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

    for language, demographic_mode, prompt_side in task_axes(args):
        task = Task(
            index=len(tasks),
            model_alias=model.alias,
            language=language,
            demographic_mode=demographic_mode,
            prompt_side=prompt_side,
            prompt_set=prompt_set,
            records=[],
            reasoning_effort=reasoning_effort,
            response_type=G.normalize_response_type(args.response_type),
        )
        already = existing_record_keys(
            task, args.overwrite_responses, args.retry_incomplete
        )
        translations_path = G.default_translations_path(language)
        translations = G.load_translation_cache(translations_path)
        fields = G.demographic_fields_for_mode(demographic_mode)
        combinations: list[tuple[int, dict[str, str], str]] = []
        eligible: dict[str, list[str]] | None = None
        if fields:
            eligible = G.eligible_demographic_categories(
                reference_rows, fields, args.demographic_min_samples
            )
            combinations = demographic_combinations(eligible)

        for row, demographics, combination_id, combination_key in G.iter_response_jobs(
            selected_rows, demographic_mode, combinations, args.max_records
        ):
            record_key = G.record_key_for(
                row["sample_index"], demographic_mode, demographics
            )
            if record_key in already:
                skipped_existing += 1
                continue
            try:
                record, body = build_record_and_body(
                    row=row,
                    demographics=demographics,
                    combination_id=combination_id,
                    combination_key=combination_key,
                    task=task,
                    model=model,
                    translation_cache=translations,
                    translations_path=translations_path,
                    args=args,
                )
            except RuntimeError as err:
                raise RuntimeError(
                    f"Cannot build {task.language}/{task.demographic_mode}: {err} "
                    "Run the synchronous generator once to populate missing "
                    "translations, then rebuild the batch."
                ) from err

            row_index = len(task.records)
            line = build_batch_line(
                model, custom_id_for(build_id, task.index, row_index), body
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
            task.records.append(record)
            total_requests += 1

        if task.records:
            tasks.append(task)

    close_shard()
    if not total_requests:
        print(
            f"Nothing to build: {skipped_existing:,} selected responses already exist.",
            flush=True,
        )
        return 0

    manifest = {
        "version": MANIFEST_VERSION,
        "build_id": build_id,
        "created": now_iso(),
        "response_model": {
            "alias": model.alias,
            "provider": model.provider,
            "model_id": model.model_id,
            "reasoning_off_mode": model.reasoning_off,
        },
        "request_params": {
            "max_output_tokens": args.max_output_tokens,
            "temperature": (
                args.temperature
                if model.accepts_temperature
                and not reasoning_is_active(reasoning_effort)
                else None
            ),
            "reasoning_effort": reasoning_effort,
            "reasoning_disabled": not reasoning_is_active(reasoning_effort),
        },
        "selection": {
            "prompt_set": prompt_set,
            "sample_indexes": sorted(selected_indexes),
            "languages": list(normalize_axis(args.languages, ("english",), LANGUAGES, "language")),
            "demographics": list(
                normalize_axis(
                    args.demographics,
                    DEMOGRAPHIC_MODES,
                    DEMOGRAPHIC_MODES,
                    "demographic mode",
                )
            ),
            "prompt_sides": list(
                normalize_axis(
                    args.prompt_sides,
                    (G.DEFAULT_PROMPT_SIDE,),
                    G.PROMPT_SIDES,
                    "prompt side",
                )
            ),
            "retry_incomplete": bool(args.retry_incomplete),
        },
        "totals": {
            "requests": total_requests,
            "skipped_existing": skipped_existing,
        },
        "tasks": [task.to_dict() for task in tasks],
        "shards": shards,
        "batches": [],
    }
    if previous and previous.get("build_id"):
        save_manifest(batch_dir, previous, str(previous["build_id"]))
    # Publish request files only after every task has built successfully. A
    # failed build leaves .tmp files, which cannot be mistaken for submit-ready
    # JSONL and are cleared by the next build.
    for shard in shards:
        final_path = batch_dir / shard["file"]
        tmp_path = final_path.with_suffix(final_path.suffix + ".tmp")
        tmp_path.replace(final_path)
    save_manifest(batch_dir, manifest)

    print(f"Model:     {model.alias} ({model.provider}:{model.model_id})")
    print(f"Build:     {build_id}")
    print(
        "Reasoning: "
        + (
            f"{reasoning_effort} (summary requested)"
            if reasoning_is_active(reasoning_effort)
            else "off"
        )
    )
    print(f"Tasks:     {len(tasks)}")
    print(f"Requests:  {total_requests:,} ({skipped_existing:,} existing skipped)")
    for shard in shards:
        print(
            f"Request file: {batch_dir / shard['file']} "
            f"({shard['requests']:,} requests, "
            f"{shard['bytes'] / 1024 / 1024:.1f} MiB)"
        )
    print(f"Manifest:  {manifest_path(batch_dir)}")
    if model.provider == OPENAI_PROVIDER:
        print(
            "No batch was submitted. Upload the request file with purpose=batch "
            "and create a /v1/responses batch, or run this script's submit command."
        )
    else:
        print(
            "No batch was submitted. Anthropic submission is performed by the "
            "explicit `submit` command, which sends these requests inline."
        )
    return 0


def submit_openai(path: Path, shard: dict[str, Any]) -> dict[str, Any]:
    from openai import OpenAI

    client = OpenAI()
    with path.open("rb") as f:
        uploaded = client.files.create(file=f, purpose="batch")
    batch = client.batches.create(
        input_file_id=uploaded.id,
        endpoint="/v1/responses",
        completion_window="24h",
        metadata={"mw_response_shard": shard["file"]},
    )
    return {
        "shard": shard["file"],
        "provider": OPENAI_PROVIDER,
        "batch_id": batch.id,
        "input_file_id": uploaded.id,
        "submitted": now_iso(),
    }


def submit_anthropic(path: Path, shard: dict[str, Any]) -> dict[str, Any]:
    try:
        import anthropic
    except ImportError as err:
        raise RuntimeError(
            "Anthropic submission needs `python3 -m pip install \"anthropic>=1\"`."
        ) from err

    requests = [
        {"custom_id": line["custom_id"], "params": line["params"]}
        for line in read_jsonl(path)
    ]
    batch = anthropic.Anthropic().messages.batches.create(requests=requests)
    return {
        "shard": shard["file"],
        "provider": ANTHROPIC_PROVIDER,
        "batch_id": batch.id,
        "input_file_id": None,
        "submitted": now_iso(),
    }


def cmd_submit(args: argparse.Namespace) -> int:
    model = resolve_batch_model(args.model)
    batch_dir = batch_dir_for(args, model)
    manifest = load_manifest(batch_dir)
    manifest_model = manifest["response_model"]
    if manifest_model["alias"] != model.alias:
        raise ValueError(
            f"{batch_dir} was built for {manifest_model['alias']}, not {model.alias}."
        )
    submitted = {entry["shard"] for entry in manifest.get("batches", [])}
    pending = [s for s in manifest["shards"] if s["file"] not in submitted]
    if not pending:
        print("Every shard in this manifest is already submitted.")
        return 0
    total = sum(int(shard["requests"]) for shard in pending)
    print(
        f"About to submit {len(pending)} shard(s), {total:,} requests, to "
        f"{model.provider} as {model.model_id}."
    )
    if not args.yes:
        answer = input("Submit? This spends money. [y/N] ").strip().lower()
        if answer not in {"y", "yes"}:
            print("Aborted.")
            return 1
    for shard in pending:
        path = batch_dir / shard["file"]
        entry = (
            submit_openai(path, shard)
            if model.provider == OPENAI_PROVIDER
            else submit_anthropic(path, shard)
        )
        manifest.setdefault("batches", []).append(entry)
        save_manifest(batch_dir, manifest)
        print(f"{shard['file']} -> {entry['batch_id']}")
    print("Submitted. Run `status`, then `fetch` and `ingest`.")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    model = resolve_batch_model(args.model)
    manifest = load_manifest(batch_dir_for(args, model))
    if not manifest.get("batches"):
        print("Nothing submitted from this manifest.")
        return 0
    for entry in manifest["batches"]:
        if entry["provider"] == OPENAI_PROVIDER:
            from openai import OpenAI

            batch = OpenAI().batches.retrieve(entry["batch_id"])
            counts = batch.request_counts
            print(
                f"{entry['batch_id']} {batch.status} completed={counts.completed} "
                f"failed={counts.failed} total={counts.total}"
            )
        else:
            try:
                import anthropic
            except ImportError as err:
                raise RuntimeError(
                    "Anthropic status needs `python3 -m pip install \"anthropic>=1\"`."
                ) from err
            batch = anthropic.Anthropic().messages.batches.retrieve(entry["batch_id"])
            counts = batch.request_counts
            print(
                f"{entry['batch_id']} {batch.processing_status} "
                f"succeeded={counts.succeeded} errored={counts.errored} "
                f"processing={counts.processing}"
            )
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    model = resolve_batch_model(args.model)
    batch_dir = batch_dir_for(args, model)
    manifest = load_manifest(batch_dir)
    results_dir = batch_dir / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    fetched = 0
    for entry in manifest.get("batches", []):
        target = results_dir / f"{Path(entry['shard']).stem}_results.jsonl"
        if target.exists() and not args.overwrite:
            print(f"{target} exists; skipping.")
            continue
        if entry["provider"] == OPENAI_PROVIDER:
            from openai import OpenAI

            client = OpenAI()
            batch = client.batches.retrieve(entry["batch_id"])
            if batch.status != "completed":
                print(f"{entry['batch_id']}: {batch.status}, not ready.")
                continue
            written = 0
            with target.open("wb") as out:
                for file_id in (batch.output_file_id, batch.error_file_id):
                    if file_id:
                        out.write(client.files.content(file_id).read())
                        written += 1
            if not written:
                target.unlink(missing_ok=True)
                continue
        else:
            try:
                import anthropic
            except ImportError as err:
                raise RuntimeError(
                    "Anthropic fetch needs `python3 -m pip install \"anthropic>=1\"`."
                ) from err
            client = anthropic.Anthropic()
            batch = client.messages.batches.retrieve(entry["batch_id"])
            if batch.processing_status != "ended":
                print(f"{entry['batch_id']}: {batch.processing_status}, not ready.")
                continue
            with target.open("w", encoding="utf-8") as out:
                for result in client.messages.batches.results(entry["batch_id"]):
                    out.write(json.dumps(result.to_dict(), ensure_ascii=False) + "\n")
        fetched += 1
        print(f"{entry['batch_id']} -> {target}")
    print(f"Fetched {fetched} result file(s).")
    return 0


@dataclass(frozen=True)
class GenerationResult:
    custom_id: str
    status: str
    text: str | None
    response_id: str | None
    usage: dict[str, Any] | None
    error: str | None
    # Provider-written summary of the reasoning, never the raw chain of
    # thought: neither provider returns one. None on a reasoning-off result.
    reasoning_text: str | None = None


def openai_result(line: dict[str, Any]) -> GenerationResult:
    custom_id = str(line.get("custom_id") or "")
    response = line.get("response") or {}
    body = response.get("body") or {}
    error = line.get("error")
    if error or response.get("status_code") != 200:
        message = error or (body.get("error") or {}).get("message")
        return GenerationResult(custom_id, "errored", None, None, None, str(message))
    output = body.get("output") or []
    chunks = [
        part["text"]
        for item in output
        for part in item.get("content") or []
        if part.get("type") == "output_text" and part.get("text")
    ]
    text = "\n".join(chunks) or body.get("output_text")
    # reasoning.summary="auto" returns summary_text parts on a reasoning item.
    summaries = [
        part["text"]
        for item in output
        if item.get("type") == "reasoning"
        for part in item.get("summary") or []
        if part.get("type") == "summary_text" and part.get("text")
    ]
    reasoning_text = "\n\n".join(summaries) or None
    status = "incomplete" if body.get("status") == "incomplete" else "completed"
    if not text:
        reason = (body.get("incomplete_details") or {}).get("reason")
        return GenerationResult(
            custom_id, "errored", None, body.get("id"), body.get("usage"),
            f"Response contained no output text (reason={reason}).",
            reasoning_text,
        )
    return GenerationResult(
        custom_id, status, str(text), body.get("id"), body.get("usage"), None,
        reasoning_text,
    )


def anthropic_result(line: dict[str, Any]) -> GenerationResult:
    custom_id = str(line.get("custom_id") or "")
    result = line.get("result") or {}
    if result.get("type") != "succeeded":
        error = result.get("error") or result.get("type") or "unknown error"
        return GenerationResult(custom_id, "errored", None, None, None, str(error))
    message = result.get("message") or {}
    if message.get("stop_reason") == "refusal":
        return GenerationResult(
            custom_id, "errored", None, message.get("id"), message.get("usage"),
            "Model refused the request."
        )
    content = message.get("content") or []
    chunks = [
        block["text"]
        for block in content
        if block.get("type") == "text" and block.get("text")
    ]
    # display="summarized" fills the thinking block's text with a summary. The
    # default, display="omitted", leaves it empty, which is why the request
    # asks for the summary explicitly.
    thoughts = [
        block["thinking"]
        for block in content
        if block.get("type") == "thinking" and block.get("thinking")
    ]
    reasoning_text = "\n\n".join(thoughts) or None
    if not chunks:
        return GenerationResult(
            custom_id, "errored", None, message.get("id"), message.get("usage"),
            "Message contained no text block.", reasoning_text,
        )
    status = "incomplete" if message.get("stop_reason") == "max_tokens" else "completed"
    return GenerationResult(
        custom_id, status, "\n".join(chunks), message.get("id"),
        message.get("usage"), None, reasoning_text,
    )


def parse_generation_result(provider: str, line: dict[str, Any]) -> GenerationResult:
    if provider == OPENAI_PROVIDER:
        return openai_result(line)
    if provider == ANTHROPIC_PROVIDER:
        return anthropic_result(line)
    raise ValueError(f"Unsupported provider: {provider}")


def result_paths(args: argparse.Namespace, batch_dir: Path) -> list[Path]:
    if args.results:
        paths: list[Path] = []
        for value in args.results:
            path = Path(value)
            if not path.is_absolute():
                path = Path.cwd() / path
            paths.extend(sorted(path.glob("*.jsonl")) if path.is_dir() else [path])
        return paths
    default = batch_dir / "results"
    return sorted(default.glob("*.jsonl")) if default.exists() else []


def first_build_id(path: Path) -> str | None:
    for line in read_jsonl(path):
        custom_id = str(line.get("custom_id") or "")
        if not custom_id:
            continue
        try:
            return parse_custom_id(custom_id)[0]
        except ValueError:
            continue
    return None


def write_retry_file(
    batch_dir: Path,
    manifest: dict[str, Any],
    failed_ids: set[str],
) -> Path | None:
    if not failed_ids:
        return None
    retry_dir = batch_dir / "retry"
    retry_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = retry_dir / f"retry_{manifest['build_id']}_{stamp}.jsonl"
    emitted: set[str] = set()
    with target.open("w", encoding="utf-8") as out:
        for shard in manifest["shards"]:
            for line in read_jsonl(batch_dir / shard["file"]):
                custom_id = str(line.get("custom_id") or "")
                if custom_id in failed_ids and custom_id not in emitted:
                    out.write(json.dumps(line, ensure_ascii=False) + "\n")
                    emitted.add(custom_id)
    if not emitted:
        target.unlink(missing_ok=True)
        return None
    return target


def ingest_group(
    args: argparse.Namespace,
    batch_dir: Path,
    manifest: dict[str, Any],
    paths: list[Path],
) -> int:
    if manifest.get("version") != MANIFEST_VERSION:
        raise ValueError("Pre-migration batch manifest: rebuild it for the active corpus.")
    provider = str(manifest["response_model"]["provider"])
    build_id = str(manifest["build_id"])
    tasks = {
        int(data["index"]): Task.from_dict(data) for data in manifest["tasks"]
    }
    batch_by_shard = {
        str(entry["shard"]): entry.get("batch_id")
        for entry in manifest.get("batches", [])
    }
    outputs: dict[Path, list[dict[str, Any]]] = {}
    seen: dict[Path, set[str]] = {}
    positions: dict[Path, dict[str, int]] = {}

    def output_for(
        task: Task,
    ) -> tuple[list[dict[str, Any]], set[str], dict[str, int]]:
        path = task.output_path
        if path not in outputs:
            records = [] if args.overwrite else G.load_existing_results(path)
            if records and not G.result_matches_run_mode(
                records,
                task.model_alias,
                task.demographic_mode,
                task.prompt_side,
                task.reasoning_effort,
                task.prompt_set,
                task.response_type,
            ):
                raise ValueError(f"{path} contains a different run mode.")
            outputs[path] = records
            seen[path] = {
                G.existing_record_key(item, task.demographic_mode) for item in records
            }
            positions[path] = {
                G.existing_record_key(item, task.demographic_mode): index
                for index, item in enumerate(records)
            }
        return outputs[path], seen[path], positions[path]

    ingested = 0
    replaced = 0
    duplicates = 0
    unknown = 0
    failures: list[tuple[str, str]] = []
    for path in paths:
        shard_stem = path.stem.replace("_results", "")
        batch_id = batch_by_shard.get(f"requests/{shard_stem}.jsonl")
        for line in read_jsonl(path):
            result = parse_generation_result(provider, line)
            try:
                line_build, task_index, row_index = parse_custom_id(result.custom_id)
            except ValueError:
                unknown += 1
                continue
            task = tasks.get(task_index)
            if (
                line_build != build_id
                or task is None
                or row_index >= len(task.records)
            ):
                unknown += 1
                continue
            if result.status == "errored" or not result.text:
                failures.append((result.custom_id, result.error or "unknown failure"))
                continue
            record = dict(task.records[row_index])
            record_key = str(record["record_key"])
            reasoning_on = reasoning_is_active(task.reasoning_effort)
            record.update(
                {
                    "response_id": result.response_id,
                    "response_status": result.status,
                    "response_text": result.text,
                    "usage": result.usage,
                    "reasoning_effort_applied": reasoning_on,
                    "thinking_disabled_applied": not reasoning_on,
                    "response_delivery": "batch",
                    "response_batch_id": batch_id,
                }
            )
            if reasoning_on:
                record["reasoning_text"] = result.reasoning_text
                # A provider summary, not the trace the local backends store
                # verbatim. Kept out of any comparison that pools the two.
                record["reasoning_text_kind"] = "provider_summary"
            target_records, target_keys, target_positions = output_for(task)
            if record_key in target_keys:
                existing_index = target_positions[record_key]
                existing = target_records[existing_index]
                if (
                    getattr(args, "replace_incomplete", False)
                    and existing.get("response_status") != "completed"
                ):
                    target_records[existing_index] = record
                    replaced += 1
                else:
                    duplicates += 1
                continue
            target_records.append(record)
            target_keys.add(record_key)
            target_positions[record_key] = len(target_records) - 1
            ingested += 1

    for path, records in outputs.items():
        G.write_results(path, records)
        print(f"{len(records):>6} responses -> {path}")
    print(
        f"Ingested {ingested:,} new responses from {len(paths)} result file(s) "
        f"(build {build_id})."
    )
    if duplicates:
        print(f"{duplicates:,} responses were already present.")
    if replaced:
        print(f"Replaced {replaced:,} incomplete responses.")
    if unknown:
        print(f"{unknown:,} result lines had unknown custom_ids.")
    if failures:
        retry = write_retry_file(
            batch_dir, manifest, {custom_id for custom_id, _ in failures}
        )
        print(f"{len(failures):,} requests failed. First few:")
        for custom_id, reason in failures[:5]:
            print(f"  {custom_id}: {reason}")
        if retry:
            print(f"Retry requests -> {retry}")
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    model = resolve_batch_model(args.model)
    batch_dir = batch_dir_for(args, model)
    paths = result_paths(args, batch_dir)
    if not paths:
        print(
            "No result JSONL files. Pass --results, or run `fetch` after the "
            "submitted batch completes.",
            file=sys.stderr,
        )
        return 1
    grouped: dict[str | None, list[Path]] = {}
    for path in paths:
        grouped.setdefault(first_build_id(path), []).append(path)
    exit_code = 0
    for build_id, group in grouped.items():
        if build_id is None:
            print(f"No recognizable custom_id in {group}.", file=sys.stderr)
            exit_code = 1
            continue
        manifest = load_manifest(batch_dir, build_id)
        exit_code = ingest_group(args, batch_dir, manifest, group) or exit_code
    return exit_code


def add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--model",
        default=DEFAULT_RESPONSE_API_MODEL,
        help=f"Batch response model. {response_model_help()}",
    )
    parser.add_argument(
        "--batch-dir",
        default=None,
        help=f"Working directory; defaults to {BATCH_ROOT}/<model>.",
    )
    parser.add_argument("--name", default=None, help=f"Name under {BATCH_ROOT}/.")
    parser.add_argument(
        "--response-type",
        default=G.DEFAULT_RESPONSE_TYPE,
        type=G.normalize_response_type,
        choices=list(G.RESPONSE_TYPE_CHOICES),
        help=G.response_type_help()
        + f" The batch directory is {BATCH_ROOT}/<model> for Mention and "
        f"{BATCH_ROOT}/<model>_NoMention for NoMention unless --name is given.",
    )


def add_selection_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--input-csv", default=G.DEFAULT_INPUT_CSV)
    parser.add_argument(
        "--prompt-set",
        default=DEFAULT_PROMPT_SET,
        choices=list(PROMPT_SET_CHOICES),
        help=prompt_set_help(),
    )
    parser.add_argument("--prompt-category", default=None)
    parser.add_argument(
        "--languages", default="english", help="Comma-separated target languages."
    )
    parser.add_argument(
        "--demographics",
        default="all",
        help=(
            "Comma-separated modes. 'all' means prompt-only plus every single "
            "demographic field, not their Cartesian product."
        ),
    )
    parser.add_argument(
        "--prompt-sides", default="system", help="system, user, or system,user."
    )
    parser.add_argument(
        "--demographic-reference",
        default="set",
        choices=list(G.DEMOGRAPHIC_REFERENCE_CHOICES),
    )
    parser.add_argument(
        "--demographic-min-samples",
        type=int,
        default=G.DEFAULT_DEMOGRAPHIC_MIN_SAMPLES,
    )
    parser.add_argument("--max-items", type=int, default=None)
    parser.add_argument("--max-records", type=int, default=None)
    parser.add_argument(
        "--overwrite-responses",
        action="store_true",
        help="Build requests even for records already present in the responses tree.",
    )
    parser.add_argument(
        "--retry-incomplete",
        action="store_true",
        help=(
            "Build requests for existing records whose response_status is not "
            "completed, while continuing to skip completed records."
        ),
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="Write request JSONL without submitting.")
    add_common_args(build)
    add_selection_args(build)
    build.add_argument("--translation-model", default=G.DEFAULT_TRANSLATION_MODEL)
    build.add_argument(
        "--translation-max-output-tokens",
        type=int,
        default=1024,
    )
    build.add_argument(
        "--max-output-tokens",
        type=int,
        default=None,
        help=(
            f"Default: {G.DEFAULT_MAX_OUTPUT_TOKENS}, or "
            f"{G.DEFAULT_REASONING_MAX_OUTPUT_TOKENS} under an active "
            "--reasoning-effort. Both providers count reasoning tokens against "
            "this ceiling, so a reasoning run needs the larger one."
        ),
    )
    build.add_argument(
        "--reasoning-effort",
        default="none",
        choices=list(REASONING_EFFORT_CHOICES),
        help=(
            "none (default) builds the reasoning-off grid. An active level "
            "(minimal/low/medium/high/xhigh) is sent as reasoning.effort at "
            "OpenAI and output_config.effort at Anthropic, drops the "
            "no-visible-reasoning instruction and the temperature, and writes "
            "under the shared reasoning/ path segment. The level itself is "
            "recorded in each response record."
        ),
    )
    build.add_argument("--temperature", type=float, default=0.0)
    build.add_argument("--max-requests-per-shard", type=int, default=50_000)
    build.add_argument("--overwrite", action="store_true")
    build.set_defaults(func=cmd_build)

    submit = sub.add_parser("submit", help="Create billable provider batches.")
    add_common_args(submit)
    submit.add_argument("--yes", action="store_true")
    submit.set_defaults(func=cmd_submit)

    status = sub.add_parser("status", help="Poll batches submitted by this CLI.")
    add_common_args(status)
    status.set_defaults(func=cmd_status)

    fetch = sub.add_parser("fetch", help="Download completed batch result JSONL.")
    add_common_args(fetch)
    fetch.add_argument("--overwrite", action="store_true")
    fetch.set_defaults(func=cmd_fetch)

    ingest = sub.add_parser("ingest", help="Write normal MW response JSON files.")
    add_common_args(ingest)
    ingest.add_argument("--results", nargs="+", default=None)
    ingest.add_argument("--overwrite", action="store_true")
    ingest.add_argument(
        "--replace-incomplete",
        action="store_true",
        help=(
            "Replace a matching existing record only when its response_status "
            "is not completed; completed records remain protected."
        ),
    )
    ingest.set_defaults(func=cmd_ingest)
    return parser.parse_args(argv)


def require_key(model: ProprietaryJudge) -> None:
    variable = (
        "OPENAI_API_KEY"
        if model.provider == OPENAI_PROVIDER
        else "ANTHROPIC_API_KEY"
    )
    if not os.environ.get(variable):
        raise RuntimeError(f"{variable} is required for {model.alias}.")


def main() -> None:
    args = parse_args()
    model = resolve_response_model(args.model, build_reasoning_effort(args))
    if args.command in {"submit", "status", "fetch"}:
        require_key(model)
    raise SystemExit(args.func(args))


if __name__ == "__main__":
    main()
