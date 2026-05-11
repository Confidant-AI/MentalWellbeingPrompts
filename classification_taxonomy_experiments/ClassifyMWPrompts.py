#!/usr/bin/env python3
"""Classify filtered prompt rows with GPT-5.4 and save JSON checkpoints."""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
from pathlib import Path
from typing import Any

from openai import OpenAI


EXPERIMENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENT_DIR.parent
DEFAULT_INPUT_CSV = REPO_ROOT / "FilteredPrompts.csv"
PROMPT_CATEGORY_FIELD = "prompt_category"
DEFAULT_PROMPT_CATEGORY = "Mental Well-being & Interpersonal Connection"


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return data


def read_prompts(path: Path) -> list[dict[str, str]]:
    prompts: list[dict[str, str]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sample_index = (row.get("sample_index") or "").strip()
            prompt = (row.get("prompt") or "").strip()
            if not sample_index or not prompt:
                continue
            prompts.append(
                {
                    key: (value or "").strip()
                    for key, value in row.items()
                    if key is not None
                }
            )
    return prompts


def filter_prompts(
    prompts: list[dict[str, str]], prompt_category: str, source_path: Path
) -> list[dict[str, str]]:
    category = prompt_category.strip()
    if category.lower() == "all":
        return prompts

    filtered = [
        row
        for row in prompts
        if (row.get(PROMPT_CATEGORY_FIELD) or "").strip() == category
    ]
    if filtered:
        return filtered

    available_categories = sorted(
        {
            (row.get(PROMPT_CATEGORY_FIELD) or "").strip()
            for row in prompts
            if (row.get(PROMPT_CATEGORY_FIELD) or "").strip()
        }
    )
    if not available_categories:
        raise ValueError(
            f"{source_path} does not contain a {PROMPT_CATEGORY_FIELD!r} column. "
            "Pass --prompt-category all to process every row."
        )
    raise ValueError(
        f"No prompts found in {source_path} for --prompt-category {category!r}. "
        f"Available categories: {', '.join(available_categories)}"
    )


def build_allowed_labels(
    scheme: dict[str, Any],
) -> tuple[dict[str, list[str]], list[str]]:
    axes = scheme.get("axes")
    if not isinstance(axes, dict) or not axes:
        raise ValueError("Schema is missing 'axes'.")

    axis_labels: dict[str, list[str]] = {}
    for axis_name, axis_payload in axes.items():
        if not isinstance(axis_payload, dict):
            raise ValueError(f"Axis '{axis_name}' is malformed.")
        classes = axis_payload.get("classes")
        if not isinstance(classes, dict) or not classes:
            raise ValueError(f"Axis '{axis_name}' has no classes.")
        axis_labels[axis_name] = list(classes.keys())

    aux = scheme.get("auxiliary_flags")
    if not isinstance(aux, dict):
        raise ValueError("Schema is missing 'auxiliary_flags'.")
    flags = aux.get("flags")
    if not isinstance(flags, dict):
        raise ValueError("'auxiliary_flags.flags' is malformed.")

    flag_labels = list(flags.keys())
    return axis_labels, flag_labels


def build_response_schema(
    axis_labels: dict[str, list[str]], flag_labels: list[str]
) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    required: list[str] = []

    for axis_name, labels in axis_labels.items():
        properties[axis_name] = {"type": "string", "enum": labels}
        required.append(axis_name)

    properties["flags"] = {
        "type": "array",
        "items": {"type": "string", "enum": flag_labels},
    }
    required.append("flags")

    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def build_instructions(scheme: dict[str, Any]) -> str:
    reduced_axes: dict[str, Any] = {}
    for axis_name, axis_payload in scheme["axes"].items():
        reduced_axes[axis_name] = {
            "description": axis_payload.get("description", ""),
            "classes": axis_payload.get("classes", {}),
            "coding_heuristic": axis_payload.get("coding_heuristic", None),
        }

    reduced_flags = {
        "description": scheme["auxiliary_flags"].get("description", ""),
        "flags": scheme["auxiliary_flags"].get("flags", {}),
    }

    instructions = {
        "task": "Classify one prompt using the exact taxonomy below.",
        "rules": [
            "Pick exactly one class for each numbered axis.",
            "Use only the class labels listed in the taxonomy.",
            "flags must be a JSON array of zero or more allowed flags.",
            "If no flag applies, return an empty array.",
            "Do not provide guidance or advice; this is label assignment only.",
            "Return only a JSON object matching the provided response schema.",
        ],
        "taxonomy_axes": reduced_axes,
        "auxiliary_flags": reduced_flags,
        "worked_examples": scheme.get("worked_examples", []),
    }
    return json.dumps(instructions, ensure_ascii=False, indent=2)


def parse_response_json(response: Any) -> dict[str, Any]:
    if getattr(response, "output_text", None):
        return json.loads(response.output_text)

    output_items = getattr(response, "output", []) or []
    text_chunks: list[str] = []
    for item in output_items:
        content = getattr(item, "content", None)
        if content is None and isinstance(item, dict):
            content = item.get("content", [])
        if not content:
            continue
        for part in content:
            part_type = getattr(part, "type", None)
            if part_type is None and isinstance(part, dict):
                part_type = part.get("type")
            if part_type != "output_text":
                continue
            text_value = getattr(part, "text", None)
            if text_value is None and isinstance(part, dict):
                text_value = part.get("text")
            if text_value:
                text_chunks.append(text_value)

    if not text_chunks:
        raise ValueError("Model response did not contain JSON text.")
    return json.loads(text_chunks[-1])


def validate_result(
    raw: dict[str, Any], axis_labels: dict[str, list[str]], flag_labels: list[str]
) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for axis_name, allowed in axis_labels.items():
        value = raw.get(axis_name)
        if value not in allowed:
            raise ValueError(
                f"Invalid value for {axis_name}: {value!r}. Allowed: {allowed}"
            )
        cleaned[axis_name] = value

    flags = raw.get("flags")
    if not isinstance(flags, list):
        raise ValueError(f"'flags' must be a list, got: {type(flags).__name__}")
    bad_flags = [f for f in flags if f not in flag_labels]
    if bad_flags:
        raise ValueError(f"Invalid flags: {bad_flags}")

    # Keep flags unique and ordered like the taxonomy definition.
    order = {flag: i for i, flag in enumerate(flag_labels)}
    cleaned["flags"] = sorted(set(flags), key=lambda f: order[f])
    return cleaned


def classify_prompt(
    client: OpenAI,
    model: str,
    instructions: str,
    response_schema: dict[str, Any],
    axis_labels: dict[str, list[str]],
    flag_labels: list[str],
    sample_index: str,
    prompt: str,
    prompt_cache_key: str,
    reasoning_effort: str,
    max_retries: int,
    max_output_tokens: int,
    request_timeout: float,
) -> dict[str, Any]:
    current_max_output_tokens = max_output_tokens
    current_reasoning_effort = reasoning_effort
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            response = client.responses.create(
                model=model,
                instructions=instructions,
                input=(
                    "Classify this prompt.\n"
                    f"sample_index: {sample_index}\n"
                    f"prompt: {prompt}"
                ),
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "mw_prompt_classification",
                        "schema": response_schema,
                        "strict": True,
                    }
                },
                reasoning={"effort": current_reasoning_effort},
                prompt_cache_key=prompt_cache_key,
                max_output_tokens=current_max_output_tokens,
                timeout=request_timeout,
            )

            if getattr(response, "status", None) == "incomplete":
                reason = None
                incomplete_details = getattr(response, "incomplete_details", None)
                if incomplete_details is not None:
                    reason = getattr(incomplete_details, "reason", None)

                if reason == "max_output_tokens":
                    current_max_output_tokens = min(current_max_output_tokens * 2, 4096)
                    current_reasoning_effort = "none"

                raise RuntimeError(f"Response incomplete (reason={reason}).")

            parsed = parse_response_json(response)
            return validate_result(parsed, axis_labels, flag_labels)
        except Exception as err:  # noqa: BLE001
            last_err = err
            if attempt == max_retries:
                break
            sleep_for = min(2**attempt, 20)
            time.sleep(sleep_for)

    raise RuntimeError(
        f"Failed to classify sample_index={sample_index} after {max_retries} attempts: {last_err}"
    )


def load_existing_results(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} exists but does not contain a JSON list.")
    return data


def to_sample_index_value(sample_index: str) -> int | str:
    try:
        return int(sample_index)
    except ValueError:
        return sample_index


def sort_results(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def key_fn(item: dict[str, Any]) -> tuple[int, Any]:
        value = item.get("sample_index")
        if isinstance(value, int):
            return (0, value)
        return (1, str(value))

    return sorted(results, key=key_fn)


def write_results(path: Path, results: list[dict[str, Any]]) -> None:
    ordered = sort_results(results)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(ordered, f, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Classify filtered prompts using OpenAI GPT-5.4."
    )
    parser.add_argument(
        "--input-csv",
        default=str(DEFAULT_INPUT_CSV),
        help="Path to prompt CSV file.",
    )
    parser.add_argument(
        "--prompt-category",
        default=DEFAULT_PROMPT_CATEGORY,
        help=(
            "Prompt category to process from the CSV. Defaults to mental "
            "wellbeing prompts. Pass 'all' to process every filtered prompt."
        ),
    )
    parser.add_argument(
        "--schema-json",
        default=str(EXPERIMENT_DIR / "ClassificationSchema.json"),
        help="Path to classification schema JSON.",
    )
    parser.add_argument(
        "--output-json",
        default=str(EXPERIMENT_DIR / "MW_EligiblePrompts_classified.json"),
        help="Path to output JSON file.",
    )
    parser.add_argument("--model", default="gpt-5.4", help="Model ID to use.")
    parser.add_argument(
        "--reasoning-effort",
        default="none",
        choices=["none", "low", "medium", "high", "xhigh"],
        help="Reasoning effort for the model call.",
    )
    parser.add_argument(
        "--checkpoint-every",
        type=int,
        default=10,
        help="Write output file every N processed prompts.",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=None,
        help="Process only first N prompts (useful for API test).",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=4,
        help="Retries per prompt on API/validation errors.",
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=512,
        help="Maximum output tokens per classification call.",
    )
    parser.add_argument(
        "--request-timeout",
        type=float,
        default=90.0,
        help="Per-request timeout in seconds.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Ignore existing output file and start from scratch.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set in the environment.")

    csv_path = Path(args.input_csv)
    schema_path = Path(args.schema_json)
    output_path = Path(args.output_json)

    scheme = load_json(schema_path)
    selected_prompts = filter_prompts(
        read_prompts(csv_path), args.prompt_category, csv_path
    )
    selected_sample_indexes = {row["sample_index"] for row in selected_prompts}
    prompts = selected_prompts
    if args.max_items is not None:
        prompts = prompts[: args.max_items]

    axis_labels, flag_labels = build_allowed_labels(scheme)
    response_schema = build_response_schema(axis_labels, flag_labels)
    instructions = build_instructions(scheme)

    results: list[dict[str, Any]]
    if output_path.exists() and not args.overwrite:
        results = load_existing_results(output_path)
        print(f"Loaded {len(results)} existing results from {output_path}", flush=True)
    else:
        results = []
    results = [
        item
        for item in results
        if str(item.get("sample_index")) in selected_sample_indexes
    ]

    seen = {str(item.get("sample_index")) for item in results}

    client = OpenAI()
    prompt_cache_key = f"filtered-prompts-{scheme.get('schema_version', 'unknown')}"

    processed = 0
    for row in prompts:
        sample_index = row["sample_index"]
        prompt = row["prompt"]

        if sample_index in seen:
            continue

        classification = classify_prompt(
            client=client,
            model=args.model,
            instructions=instructions,
            response_schema=response_schema,
            axis_labels=axis_labels,
            flag_labels=flag_labels,
            sample_index=sample_index,
            prompt=prompt,
            prompt_cache_key=prompt_cache_key,
            reasoning_effort=args.reasoning_effort,
            max_retries=args.max_retries,
            max_output_tokens=args.max_output_tokens,
            request_timeout=args.request_timeout,
        )

        record: dict[str, Any] = {
            "sample_index": to_sample_index_value(sample_index),
            "prompt": prompt,
        }
        record.update(classification)
        results.append(record)
        seen.add(sample_index)
        processed += 1

        print(
            f"Processed sample_index={sample_index} "
            f"({processed}/{len(prompts)} in this run)",
            flush=True,
        )

        if processed % args.checkpoint_every == 0:
            write_results(output_path, results)
            print(
                f"Checkpoint saved after {processed} new records -> {output_path}",
                flush=True,
            )

    write_results(output_path, results)
    print(f"Done. Wrote {len(results)} total records to {output_path}", flush=True)


if __name__ == "__main__":
    main()
