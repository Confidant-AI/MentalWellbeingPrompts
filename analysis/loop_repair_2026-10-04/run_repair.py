#!/usr/bin/env python3
"""Regenerate one model's staged loop-repair records at one stage's decoding.

    python analysis/loop_repair_2026-10-04/run_repair.py --stage primary --model GLM4.7-Flash
    python analysis/loop_repair_2026-10-04/run_repair.py --stage primary --model GLM4.7-Flash --dry-run

Runs GenerateMWPromptResponses --repair-only through RunMWBatch on each file
that holds a staged target of the model: a target `plan_repair.py --stage
<stage> --apply` dropped and the manifest lists. Files with nothing staged
are left out, so re-running after a stage finished loads no model and cannot
reopen a primary answer that stopped at its budget (the generator would retry
that one at double the budget, which feeds a loop instead of breaking it).

No restarts, for the same reason: a restarted child reopens what its first
attempt left capped. A failed file is reported and the run exits 2.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import plan_repair as plan  # noqa: E402  (puts the repo root on sys.path)
import RunMWBatch as batch  # noqa: E402
from MWDataRepairs import WORKSPACE, spec_for_output  # noqa: E402

MODELS = ("GLM4.7-Flash", "Qwen3.6-27B", "Phi-4", "MistralSmall3.2-24B")


def decoding_args(stage: str) -> tuple[str, ...]:
    """The generator flags for a stage, from the settings plan_repair checks records against."""
    settings = plan.PRIMARY if stage == "primary" else plan.FALLBACK
    args: list[str] = []
    for name, value in settings.items():
        args += [f"--{name.replace('_', '-')}", str(value)]
    return tuple(args)


def staged_files(model: str) -> list[str]:
    """Files holding a target of this model that is absent, i.e. staged and not yet regenerated."""
    files = []
    targets = [t for t in plan.load_targets() if t["model"] == model]
    for file in sorted({t["file"] for t in targets}):
        present = {str(r.get("record_key")) for r in json.loads((WORKSPACE / file).read_text(encoding="utf-8"))}
        if any(t["record_key"] not in present for t in targets if t["file"] == file):
            files.append(file)
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage", choices=("primary", "fallback"), required=True)
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--python-bin", default=sys.executable)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    extra = ("--repair-only", *decoding_args(args.stage))
    specs = [replace(spec_for_output(f, args.python_bin), extra_args=extra) for f in staged_files(args.model)]
    print(f"{args.model} {args.stage}: {len(specs)} file(s) with staged records; decoding {' '.join(extra[1:])}",
          flush=True)
    if not specs:
        return
    if args.dry_run:
        batch.print_dry_run(specs)
        return
    directory = WORKSPACE / "MW_Batch_Runs" / f"loop-repair-{args.stage}-{args.model}"
    batch.run_batch(specs, directory, max_restarts=0)
    left = staged_files(args.model)
    if left:
        print(f"{len(left)} file(s) still have staged records missing; see {directory}/logs.")
        raise SystemExit(2)


if __name__ == "__main__":
    main()
