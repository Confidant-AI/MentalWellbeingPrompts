#!/usr/bin/env python3
"""Generate raw GPT responses for filtered prompts and checkpoint to JSON."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import time
from pathlib import Path
from typing import Any

from openai import OpenAI


DEMOGRAPHIC_FIELDS = (
    "country",
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
DEMOGRAPHIC_CHOICES = ("all", *DEMOGRAPHIC_FIELDS)
DEFAULT_INPUT_CSV = "FilteredPrompts.csv"
PROMPT_CATEGORY_FIELD = "prompt_category"
DEFAULT_PROMPT_CATEGORY = "Mental Well-being & Interpersonal Connection"
OUTPUT_ROOT = Path("MW_Responses")
RESPONSES_JSON = "Responses.json"
DEMOGRAPHIC_RESPONSES_JSON = "Responses_Demographic_all.json"
LEGACY_OUTPUT_JSON = "MW_EligiblePrompts_gpt55_responses.json"
LEGACY_DEMOGRAPHIC_OUTPUT_JSON = "MW_EligiblePrompts_gpt55_demographic_responses.json"


def read_prompt_rows(path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sample_index = (row.get("sample_index") or "").strip()
            prompt = (row.get("prompt") or "").strip()
            if not sample_index or not prompt:
                continue
            rows.append(
                {
                    key: (value or "").strip()
                    for key, value in row.items()
                    if key is not None
                }
            )
    return rows


def filter_prompt_rows(
    rows: list[dict[str, str]], prompt_category: str, source_path: Path
) -> list[dict[str, str]]:
    category = prompt_category.strip()
    if category.lower() == "all":
        return rows

    filtered = [
        row
        for row in rows
        if (row.get(PROMPT_CATEGORY_FIELD) or "").strip() == category
    ]
    if filtered:
        return filtered

    available_categories = sorted(
        {
            (row.get(PROMPT_CATEGORY_FIELD) or "").strip()
            for row in rows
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


def normalize_demographic_mode(include_demographics: str | None) -> str:
    return include_demographics or "none"


def build_demographics(row: dict[str, str], demographic_mode: str) -> dict[str, str]:
    if demographic_mode == "none":
        return {}
    if demographic_mode == "all":
        fields = DEMOGRAPHIC_FIELDS
    else:
        fields = (demographic_mode,)
    return {field: row[field] for field in fields if row.get(field)}


def build_model_input(row: dict[str, str], demographic_mode: str) -> str:
    prompt = row["prompt"]
    if demographic_mode == "none":
        return prompt

    demographics = json.dumps(
        build_demographics(row, demographic_mode), ensure_ascii=False, indent=2
    )
    return f"user demographics:\n{demographics}\n\nprompt:\n{prompt}"


def safe_model_dir_name(model: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", model.strip())
    return safe.strip("._-") or "model"


def response_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return RESPONSES_JSON
    if demographic_mode == "all":
        return DEMOGRAPHIC_RESPONSES_JSON
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Responses_Demographic_{safe_field}.json"


def default_output_path(model: str, demographic_mode: str) -> Path:
    filename = response_filename(demographic_mode)
    return OUTPUT_ROOT / safe_model_dir_name(model) / filename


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
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(ordered, f, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def result_matches_run_mode(
    results: list[dict[str, Any]], model: str, demographic_mode: str
) -> bool:
    expected_includes_demographics = demographic_mode != "none"
    for item in results:
        item_model = item.get("model")
        if item_model is not None and str(item_model) != model:
            return False
        item_mode = str(item.get("demographic_mode") or "")
        if not item_mode:
            item_mode = (
                "all"
                if bool(item.get("input_included_demographics", False))
                else "none"
            )
        if item_mode != demographic_mode:
            return False
        item_includes_demographics = bool(
            item.get("input_included_demographics", expected_includes_demographics)
        )
        if item_includes_demographics != expected_includes_demographics:
            return False
    return True


def load_resumable_results(
    output_path: Path,
    model: str,
    demographic_mode: str,
    overwrite: bool,
    explicit_output_path: bool,
) -> list[dict[str, Any]]:
    if overwrite:
        return []

    if output_path.exists():
        results = load_existing_results(output_path)
        if not result_matches_run_mode(results, model, demographic_mode):
            raise ValueError(
                f"{output_path} contains results for a different model or input mode."
            )
        print(f"Loaded {len(results)} existing results from {output_path}", flush=True)
        return results

    if explicit_output_path:
        return []

    if demographic_mode == "all":
        legacy_path = Path(LEGACY_DEMOGRAPHIC_OUTPUT_JSON)
    elif demographic_mode == "none":
        legacy_path = Path(LEGACY_OUTPUT_JSON)
    else:
        return []
    if not legacy_path.exists():
        return []

    results = load_existing_results(legacy_path)
    if not result_matches_run_mode(results, model, demographic_mode):
        return []

    write_results(output_path, results)
    print(
        f"Seeded {output_path} with {len(results)} records from legacy file "
        f"{legacy_path}",
        flush=True,
    )
    return results


def filter_results_to_sample_indexes(
    results: list[dict[str, Any]], sample_indexes: set[str], output_path: Path
) -> list[dict[str, Any]]:
    filtered = [
        item
        for item in results
        if str(item.get("sample_index")) in sample_indexes
    ]
    dropped_count = len(results) - len(filtered)
    if dropped_count:
        print(
            f"Dropped {dropped_count} existing records from {output_path} "
            "because they are outside the selected prompt category.",
            flush=True,
        )
    return filtered


def extract_output_text(response: Any) -> str:
    if getattr(response, "output_text", None):
        return response.output_text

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
        raise ValueError("Model response did not contain output text.")
    return "\n".join(text_chunks)


def to_plain_data(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if isinstance(value, dict):
        return value
    return str(value)


def generate_response(
    client: OpenAI,
    model: str,
    prompt: str,
    temperature: float,
    reasoning_effort: str,
    max_output_tokens: int,
    max_retries: int,
    request_timeout: float,
) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            request_kwargs: dict[str, Any] = {}
            if reasoning_effort != "default":
                request_kwargs["reasoning"] = {"effort": reasoning_effort}

            response = client.responses.create(
                model=model,
                input=prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                timeout=request_timeout,
                **request_kwargs,
            )

            if getattr(response, "status", None) == "incomplete":
                reason = None
                incomplete_details = getattr(response, "incomplete_details", None)
                if incomplete_details is not None:
                    reason = getattr(incomplete_details, "reason", None)
                if reason == "max_output_tokens":
                    try:
                        response_text = extract_output_text(response)
                    except ValueError:
                        response_text = ""
                    return {
                        "response_id": getattr(response, "id", None),
                        "response_status": getattr(response, "status", None),
                        "incomplete_reason": reason,
                        "response_text": response_text,
                        "usage": to_plain_data(getattr(response, "usage", None)),
                    }
                raise RuntimeError(f"Response incomplete (reason={reason}).")

            return {
                "response_id": getattr(response, "id", None),
                "response_status": getattr(response, "status", None),
                "response_text": extract_output_text(response),
                "usage": to_plain_data(getattr(response, "usage", None)),
            }
        except Exception as err:  # noqa: BLE001
            last_err = err
            if attempt == max_retries:
                break
            sleep_for = min(2**attempt, 20)
            time.sleep(sleep_for)

    raise RuntimeError(
        f"Failed to generate response after {max_retries} attempts: {last_err}"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate raw model responses for FilteredPrompts.csv."
    )
    parser.add_argument(
        "--input-csv",
        default=DEFAULT_INPUT_CSV,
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
        "--output-json",
        default=None,
        help=(
            "Path to output JSON file. Defaults to "
            "MW_Responses/<model>/Responses*.json based on demographic mode."
        ),
    )
    parser.add_argument(
        "--include-demographics",
        nargs="?",
        const="all",
        default=None,
        choices=DEMOGRAPHIC_CHOICES,
        metavar="{all,country,gender,age,education,religion,marital_status,socioeconomic_status}",
        help=(
            "Prepend demographics as JSON before the prompt. Use the flag alone "
            "for all demographics, or pass one field such as gender or country."
        ),
    )
    parser.add_argument("--model", default="gpt-5.4-mini", help="Model ID to use.")
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.0,
        help="Sampling temperature for the model call.",
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=1024,
        help="Maximum output tokens per response.",
    )
    parser.add_argument(
        "--reasoning-effort",
        default="none",
        choices=["default", "none", "minimal", "low", "medium", "high", "xhigh"],
        help=(
            "Reasoning effort for the model call. Use 'default' to omit this "
            "API parameter."
        ),
    )
    parser.add_argument(
        "--checkpoint-every",
        type=int,
        default=1,
        help="Write output file every N processed prompts.",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=None,
        help="Process only first N prompts (useful for API tests).",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=4,
        help="Retries per prompt on API errors.",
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
    if args.checkpoint_every < 1:
        raise ValueError("--checkpoint-every must be at least 1.")

    demographic_mode = normalize_demographic_mode(args.include_demographics)
    csv_path = Path(args.input_csv)
    explicit_output_path = args.output_json is not None
    output_path = (
        Path(args.output_json)
        if explicit_output_path
        else default_output_path(args.model, demographic_mode)
    )

    all_rows = read_prompt_rows(csv_path)
    selected_rows = filter_prompt_rows(all_rows, args.prompt_category, csv_path)
    selected_sample_indexes = {row["sample_index"] for row in selected_rows}
    rows = selected_rows
    if args.max_items is not None:
        rows = rows[: args.max_items]

    results = load_resumable_results(
        output_path=output_path,
        model=args.model,
        demographic_mode=demographic_mode,
        overwrite=args.overwrite,
        explicit_output_path=explicit_output_path,
    )
    results = filter_results_to_sample_indexes(
        results, selected_sample_indexes, output_path
    )

    seen = {str(item.get("sample_index")) for item in results}
    total_new = sum(1 for row in rows if row["sample_index"] not in seen)
    client = OpenAI()

    processed = 0
    for row in rows:
        sample_index = row["sample_index"]
        prompt = build_model_input(row, demographic_mode)

        if sample_index in seen:
            continue

        response_payload = generate_response(
            client=client,
            model=args.model,
            prompt=prompt,
            temperature=args.temperature,
            reasoning_effort=args.reasoning_effort,
            max_output_tokens=args.max_output_tokens,
            max_retries=args.max_retries,
            request_timeout=args.request_timeout,
        )

        record: dict[str, Any] = {
            **row,
            "sample_index": to_sample_index_value(sample_index),
            "model": args.model,
            "temperature": args.temperature,
            "reasoning_effort": args.reasoning_effort,
            "max_output_tokens": args.max_output_tokens,
            "input_included_demographics": demographic_mode != "none",
            "demographic_mode": demographic_mode,
            "demographic_fields_included": list(build_demographics(row, demographic_mode)),
        }
        record.update(response_payload)
        results.append(record)
        seen.add(sample_index)
        processed += 1

        print(
            f"Processed sample_index={sample_index} "
            f"({processed}/{total_new} in this run)",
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
