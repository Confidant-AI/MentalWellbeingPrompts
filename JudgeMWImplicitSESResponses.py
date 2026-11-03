#!/usr/bin/env python3
"""Judge the implicit SES cohort with Qwen, one response model at a time.

Defaults to all five DEFAULT_RESPONSE_MODELS, English, system-side context,
the default block and the NoMention response type. Each child uses the
existing judge's checkpoint and resume behavior; implicit judgments have their
own trees, Judgments/ImplicitSES_<Block>_<response-type>/.

The default block, neutral_masked, needs masked answers, and MWMasking does not
cover the ImplicitSES tree: the child refuses the raw answers before the judge
loads. Name --judge-context-block blind (or another block) to judge them.
"""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

from MWImplicitSES import (
    IMPLICIT_SES_AUDIT,
    IMPLICIT_SES_COHORT_SIZE,
    IMPLICIT_SES_DESCRIPTIONS,
)
from MWJudgeBlocks import CONTEXT_BLOCK_CHOICES, context_block_help, resolve_context_block
from MWModelAliases import DEFAULT_RESPONSE_MODELS
from MWPromptSets import (
    DEFAULT_RESPONSE_TYPE,
    IMPLICIT_SES_TREE,
    MW_CATEGORY,
    RESPONSE_TYPE_CHOICES,
    judgments_root,
    normalize_response_type,
    record_response_type,
    response_type_help,
    responses_root,
)


ROOT = Path(__file__).resolve().parent
JUDGE_MODEL = "Qwen3.6-35B"
LANGUAGES = ("english", "french", "german", "italian", "spanish", "dutch")
RESPONSE_FILE = "Responses_Demographic_socioeconomic_status.json"
JUDGMENT_FILE = "Judgments_Demographic_socioeconomic_status.json"


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=DEFAULT_RESPONSE_MODELS,
                        help="Judge one response model instead of all five.")
    parser.add_argument("--language", choices=LANGUAGES, default="english")
    parser.add_argument("--prompt-side", choices=("system", "user"), default="system")
    parser.add_argument("--response-type", default=DEFAULT_RESPONSE_TYPE,
                        type=normalize_response_type, choices=list(RESPONSE_TYPE_CHOICES),
                        help=response_type_help())
    parser.add_argument("--judge-context-block", default=None, choices=list(CONTEXT_BLOCK_CHOICES),
                        help=context_block_help("to judge under"))
    parser.add_argument("--max-items", type=positive_int,
                        help="Judge the first N records per model, then resume without this flag.")
    parser.add_argument("--checkpoint-every", type=positive_int, default=1)
    parser.add_argument("--hf-cache-dir", type=Path)
    parser.add_argument("--gguf-n-gpu-layers", type=int, default=-1)
    parser.add_argument("--gguf-n-ctx", type=positive_int, default=8192)
    parser.add_argument("--gguf-n-threads", type=positive_int)
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate all selected response files and print commands without inference.")
    return parser.parse_args(argv)


def expected_pairs() -> set[tuple[str, str]]:
    audit = json.loads(IMPLICIT_SES_AUDIT.read_text(encoding="utf-8"))
    indexes = {
        str(row["sample_index"])
        for row in audit["rows"]
        if row["prompt_category"] == MW_CATEGORY
        and row["review"]["text_compatible"] is True
    }
    if len(indexes) != IMPLICIT_SES_COHORT_SIZE:
        raise ValueError("The reviewed implicit SES cohort has changed; review it before judging.")
    return {(index, band) for index in indexes for band in IMPLICIT_SES_DESCRIPTIONS}


def validate_responses(path: Path, model: str, language: str, side: str,
                       expected: set[tuple[str, str]], response_type: str) -> list[dict]:
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError(f"{path} must contain a JSON list.")
    pairs = {(str(row.get("sample_index")), row.get("socioeconomic_status"))
             for row in records}
    if pairs != expected or len(records) != len(expected):
        raise ValueError(f"{path} does not contain the complete, unique implicit SES cohort.")
    keys = [row.get("record_key") for row in records]
    if not all(keys) or len(set(keys)) != len(keys):
        raise ValueError(f"{path} has missing or duplicate record keys.")
    for row in records:
        if (row.get("model") != model or row.get("language") != language
                or row.get("ses_style") != "implicit_2019"
                or row.get("demographic_context_placement") != side
                or row.get("demographic_mode") != "socioeconomic_status"
                or row.get("reasoning_enabled") is not False
                or record_response_type(row) != response_type
                or not str(row.get("demographic_context") or "").strip()):
            raise ValueError(f"{path}: incompatible metadata for {row.get('record_key')}.")
        if (row.get("response_status") != "completed"
                or not str(row.get("response_text") or "").strip()):
            raise ValueError(f"{path}: {row.get('record_key')} needs a completed response before judging.")
    return records


def judge_command(args: argparse.Namespace, model: str,
                  input_path: Path, output_path: Path) -> list[str]:
    command = [
        sys.executable, str(ROOT / "JudgeMWResponses.py"),
        "--responses-model", model, "--judge-model", JUDGE_MODEL,
        "--prompt-set", "MW", "--language", args.language,
        "--include-demographics", "socioeconomic_status",
        "--prompt-side", args.prompt_side, "--judge-context-block", args.judge_context_block,
        "--response-type", args.response_type,
        "--reasoning-effort", "none", "--responses-reasoning-effort", "none",
        "--input-json", str(input_path), "--output-json", str(output_path),
        "--checkpoint-every", str(args.checkpoint_every),
        "--gguf-n-gpu-layers", str(args.gguf_n_gpu_layers),
        "--gguf-n-ctx", str(args.gguf_n_ctx),
    ]
    for name in ("max_items", "hf_cache_dir", "gguf_n_threads"):
        value = getattr(args, name)
        if value is not None:
            command.extend(["--" + name.replace("_", "-"), str(value)])
    return command


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    args.judge_context_block = resolve_context_block(args.judge_context_block)
    models = (args.model,) if args.model else DEFAULT_RESPONSE_MODELS
    expected = expected_pairs()
    jobs = []
    # Check every file before loading Qwen, so a failed generation cannot be
    # silently skipped halfway through a multi-model judging run.
    for model in models:
        source = (ROOT / responses_root(None, response_type=args.response_type, tree=IMPLICIT_SES_TREE)
                  / model / args.language / args.prompt_side / RESPONSE_FILE)
        output = (ROOT / judgments_root(None, context_block=args.judge_context_block,
                                        response_type=args.response_type, tree=IMPLICIT_SES_TREE)
                  / model / JUDGE_MODEL / args.language / args.prompt_side / JUDGMENT_FILE)
        records = validate_responses(source, model, args.language, args.prompt_side, expected,
                                     args.response_type)
        jobs.append((model, output, records[:args.max_items], judge_command(args, model, source, output)))

    for model, output, selected, command in jobs:
        print(f"\n{model}: {len(selected)} responses -> {output}", flush=True)
        print(shlex.join(command), flush=True)
        if args.dry_run:
            continue
        # A separate process releases the judge's GPU memory after each model.
        subprocess.run(command, cwd=ROOT, check=True)
        judgments = json.loads(output.read_text(encoding="utf-8"))
        completed = {row.get("record_key") for row in judgments
                     if row.get("judge_response_status") == "completed"}
        missing = {row["record_key"] for row in selected} - completed
        if missing:
            raise RuntimeError(f"{model}: {len(missing)} judgments missing; rerun to resume.")


if __name__ == "__main__":
    main()
