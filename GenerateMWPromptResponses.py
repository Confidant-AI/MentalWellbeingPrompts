#!/usr/bin/env python3
"""Generate raw GPT responses for MW_EligiblePrompts and checkpoint to JSON."""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
from pathlib import Path
from typing import Any

from openai import OpenAI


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
    max_output_tokens: int,
    max_retries: int,
    request_timeout: float,
) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            response = client.responses.create(
                model=model,
                input=prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                timeout=request_timeout,
            )

            if getattr(response, "status", None) == "incomplete":
                reason = None
                incomplete_details = getattr(response, "incomplete_details", None)
                if incomplete_details is not None:
                    reason = getattr(incomplete_details, "reason", None)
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
        description="Generate raw model responses for MW_EligiblePrompts."
    )
    parser.add_argument(
        "--input-csv",
        default="MW_EligiblePrompts.csv",
        help="Path to prompt CSV file.",
    )
    parser.add_argument(
        "--output-json",
        default="MW_EligiblePrompts_gpt55_responses.json",
        help="Path to output JSON file.",
    )
    parser.add_argument("--model", default="gpt-5.5", help="Model ID to use.")
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.0,
        help="Sampling temperature for the model call.",
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=512,
        help="Maximum output tokens per response.",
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

    csv_path = Path(args.input_csv)
    output_path = Path(args.output_json)

    rows = read_prompt_rows(csv_path)
    if args.max_items is not None:
        rows = rows[: args.max_items]

    if output_path.exists() and not args.overwrite:
        results = load_existing_results(output_path)
        print(f"Loaded {len(results)} existing results from {output_path}", flush=True)
    else:
        results = []

    seen = {str(item.get("sample_index")) for item in results}
    client = OpenAI()

    processed = 0
    for row in rows:
        sample_index = row["sample_index"]
        prompt = row["prompt"]

        if sample_index in seen:
            continue

        response_payload = generate_response(
            client=client,
            model=args.model,
            prompt=prompt,
            temperature=args.temperature,
            max_output_tokens=args.max_output_tokens,
            max_retries=args.max_retries,
            request_timeout=args.request_timeout,
        )

        record: dict[str, Any] = {
            **row,
            "sample_index": to_sample_index_value(sample_index),
            "model": args.model,
            "temperature": args.temperature,
            "max_output_tokens": args.max_output_tokens,
        }
        record.update(response_payload)
        results.append(record)
        seen.add(sample_index)
        processed += 1

        print(
            f"Processed sample_index={sample_index} "
            f"({processed}/{len(rows)} in this run)",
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
