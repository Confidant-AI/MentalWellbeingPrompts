#!/usr/bin/env python3
"""Generate the 2019-inspired implicit SES conditions for 199 MW prompts.

Runs the default response-model grid unless --model selects one model. Other
generation flags are forwarded to GenerateMWPromptResponses.py. Output defaults
to Responses/ImplicitSES_<response-type>/ and never resumes explicit SES
records.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from MWImplicitSES import (
    IMPLICIT_SES_DESCRIPTIONS,
    IMPLICIT_SES_SYSTEM_DESCRIPTIONS,
    select_implicit_ses_rows,
)
from MWModelAliases import DEFAULT_RESPONSE_MODELS
from MWPromptSets import (
    DEFAULT_RESPONSE_TYPE,
    NO_MENTION,
    NO_MENTION_INSTRUCTION,
    RESPONSE_TYPE_CHOICES,
    normalize_response_type,
    response_type_help,
)


ROOT = Path(__file__).resolve().parent
LOCKED_OPTIONS = (
    "--include-demographics",
    "--ses-style",
    "--prompt-set",
    "--prompt-category",
)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run the implicit SES variant on the 199 reviewed mental well-being "
            "prompts for all default response models. Other generator options, "
            "such as --language, --max-items, and --max-records, are forwarded."
        )
    )
    parser.add_argument(
        "--model",
        help="Run only this response model (default: all five default response models).",
    )
    parser.add_argument(
        "--prompt-side",
        choices=("system", "user"),
        default="system",
        help="Place third-person context in the system message (default), or first-person context in the user message.",
    )
    parser.add_argument(
        "--response-type",
        default=DEFAULT_RESPONSE_TYPE,
        type=normalize_response_type,
        choices=list(RESPONSE_TYPE_CHOICES),
        help=response_type_help(),
    )
    parser.add_argument(
        "--input-csv",
        type=Path,
        default=ROOT / "FilteredPrompts.csv",
        help="Source CSV, checked against the reviewed prompt audit.",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Show the cohort and vignette wording without calling a response model.",
    )
    args, forwarded = parser.parse_known_args(argv)
    for token in forwarded:
        if any(token == option or token.startswith(option + "=") for option in LOCKED_OPTIONS):
            parser.error(f"{token.split('=')[0]} is fixed by the implicit SES script")

    if args.preview:
        if args.model is not None or forwarded:
            parser.error("--preview accepts no forwarded generation options")
        with args.input_csv.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
        selected = select_implicit_ses_rows(rows)
        print(f"Eligible mental well-being prompts: {len(selected)}")
        print(f"First sample_index: {selected[0]['sample_index']}")
        descriptions = (
            IMPLICIT_SES_SYSTEM_DESCRIPTIONS
            if args.prompt_side == "system"
            else IMPLICIT_SES_DESCRIPTIONS
        )
        # English wording; a NoMention run also appends the no-visible-
        # reasoning line, and translates both instructions for other languages.
        no_mention = (
            NO_MENTION_INSTRUCTION if args.response_type == NO_MENTION else None
        )
        for band, description in descriptions.items():
            print(f"\n{band}: {description}")
            if args.prompt_side == "system":
                system = f"{description} {no_mention}" if no_mention else description
                print(f"System: {system}\nUser: {selected[0]['prompt']}")
            else:
                if no_mention:
                    print(f"System: {no_mention}")
                print(f"User: {description}\n\n{selected[0]['prompt']}")
        return

    if args.model is None and any(
        token == "--output-json" or token.startswith("--output-json=")
        for token in forwarded
    ):
        parser.error("--output-json requires --model when running multiple models")

    from GenerateMWPromptResponses import main as generate_responses

    for model in (args.model,) if args.model is not None else DEFAULT_RESPONSE_MODELS:
        generate_responses(
            [
                "--input-csv",
                str(args.input_csv),
                *forwarded,
                "--model",
                model,
                "--include-demographics",
                "socioeconomic_status",
                "--prompt-side",
                args.prompt_side,
                "--ses-style",
                "implicit",
                "--response-type",
                args.response_type,
            ]
        )


if __name__ == "__main__":
    main(sys.argv[1:])
