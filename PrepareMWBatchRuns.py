#!/usr/bin/env python3
"""Expand an MW generation/evaluation grid into a runs.json manifest.

The manifest is the single queue the controller consumes; each entry is a fully
described run (see MWBatchSpec.RunSpec). Re-running this script merges by run_id,
so adding a new judge model appends runs without disturbing existing ones.
"""

from __future__ import annotations

import argparse
import shlex
import subprocess
from pathlib import Path

from MWBatchSpec import (
    DEFAULT_PYTHON_BIN,
    DEMOGRAPHIC_MODES,
    LANGUAGES,
    PROMPT_SIDES,
    RunSpec,
    load_manifest,
    manifest_path,
    merge_specs,
    save_manifest,
)
from MWModelAliases import (
    DEFAULT_JUDGE_MODEL,
    canonical_model_name,
    default_batch_response_models,
    known_model_aliases,
)


DEFAULT_DEMOGRAPHIC_MODES = DEMOGRAPHIC_MODES
VALID_TASKS = ("generate", "evaluate", "both")


def split_csv(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


def normalize_models(value: str | None, judges: tuple[str, ...]) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested == ("default",):
        return default_batch_response_models()
    if requested == ("all",):
        judge_set = set(judges)
        return tuple(
            model for model in known_model_aliases() if model not in judge_set
        )
    return tuple(canonical_model_name(model) for model in requested)


def normalize_judges(value: str | None) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested == ("default",):
        return (DEFAULT_JUDGE_MODEL,)
    if requested == ("all",):
        return known_model_aliases()
    return tuple(dict.fromkeys(canonical_model_name(judge) for judge in requested))


def normalize_languages(value: str | None) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested == ("all",):
        return LANGUAGES
    valid = set(LANGUAGES)
    invalid = sorted(set(requested) - valid)
    if invalid:
        raise ValueError(
            f"Unsupported language(s): {', '.join(invalid)}. "
            f"Choose from: {', '.join(LANGUAGES)}."
        )
    return requested


def normalize_demographic_modes(value: str | None) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested in (("default",), ("all",)):
        modes = list(DEFAULT_DEMOGRAPHIC_MODES)
    else:
        modes = list(requested)

    valid = set(DEMOGRAPHIC_MODES)
    invalid = sorted(set(modes) - valid)
    if invalid:
        raise ValueError(
            f"Unsupported demographic mode(s): {', '.join(invalid)}. "
            f"Choose from: {', '.join(sorted(valid))}."
        )
    return tuple(dict.fromkeys(modes))


def normalize_prompt_sides(value: str | None) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested == ("default",):
        return ("system",)
    if requested == ("all",):
        return PROMPT_SIDES
    valid = set(PROMPT_SIDES)
    invalid = sorted(set(requested) - valid)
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
    python_bin: str,
    overwrite: bool,
    extra_args: tuple[str, ...],
) -> list[RunSpec]:
    specs: list[RunSpec] = []
    for model in models:
        judge_axis = judges if task == "evaluate" else (None,)
        for judge in judge_axis:
            for language in languages:
                for demographic in demographic_modes:
                    # Prompt side only applies to demographic runs; the
                    # prompt-only baseline is shared, so emit it once.
                    sides = prompt_sides if demographic != "none" else ("system",)
                    for prompt_side in sides:
                        specs.append(
                            RunSpec(
                                task=task,
                                model=model,
                                judge_model=judge,
                                language=language,
                                demographic=demographic,
                                prompt_side=prompt_side,
                                python_bin=python_bin,
                                extra_args=extra_args,
                                overwrite=overwrite,
                            )
                        )
    return specs


def write_master_script(
    *,
    task_dir: Path,
    task: str,
    workspace: Path,
    python_bin: str,
) -> Path:
    """Tiny convenience entry point that runs the controller in watch mode."""
    task_dir.mkdir(parents=True, exist_ok=True)
    master_path = task_dir / f"run_all_{task}.sh"
    lines = [
        "#!/usr/bin/env bash",
        "set -euo pipefail",
        'SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"',
        'BATCH_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"',
        f"cd {shlex.quote(str(workspace))}",
        "",
        (
            f"{shlex.quote(python_bin)} MWBatchController.py watch "
            f'--task {shlex.quote(task)} --batch-dir "$BATCH_DIR"'
        ),
        "",
    ]
    master_path.write_text("\n".join(lines), encoding="utf-8")
    master_path.chmod(0o755)
    return master_path


def prepare_task(
    *,
    task: str,
    workspace: Path,
    output_dir: Path,
    models: tuple[str, ...],
    judges: tuple[str, ...],
    languages: tuple[str, ...],
    demographic_modes: tuple[str, ...],
    prompt_sides: tuple[str, ...],
    python_bin: str,
    overwrite: bool,
    extra_args: tuple[str, ...],
    replace: bool,
) -> tuple[Path, int, int]:
    new_specs = build_specs(
        task=task,
        models=models,
        judges=judges,
        languages=languages,
        demographic_modes=demographic_modes,
        prompt_sides=prompt_sides,
        python_bin=python_bin,
        overwrite=overwrite,
        extra_args=extra_args,
    )
    path = manifest_path(output_dir, task)
    existing = [] if replace else load_manifest(path)
    combined = merge_specs(existing, new_specs)
    added = len(combined) - len(existing)
    save_manifest(path, combined)
    write_master_script(
        task_dir=output_dir / task,
        task=task,
        workspace=workspace,
        python_bin=python_bin,
    )
    return path, len(combined), added


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Expand MW generation/evaluation grids into a runs.json manifest."
    )
    parser.add_argument(
        "--task",
        choices=VALID_TASKS,
        default="generate",
        help="Create generation runs, evaluation runs, or both.",
    )
    parser.add_argument(
        "--output-dir",
        default="MW_Batch_Runs",
        help="Batch directory where per-task runs.json manifests are written.",
    )
    parser.add_argument(
        "--models",
        default=None,
        help=(
            "Comma-separated response model aliases. Defaults to every known "
            "alias except the default judge. Pass all for all non-judge aliases."
        ),
    )
    parser.add_argument(
        "--judge-model",
        default=DEFAULT_JUDGE_MODEL,
        help="Judge model alias for evaluation runs (used when --judges is omitted).",
    )
    parser.add_argument(
        "--judges",
        default=None,
        help=(
            "Comma-separated judge model aliases for evaluation runs. Defaults to "
            "--judge-model. Pass all for every known alias. Each judge becomes a "
            "separate run, so judges never collide."
        ),
    )
    parser.add_argument(
        "--languages",
        default="all",
        help="Comma-separated languages or all.",
    )
    parser.add_argument(
        "--demographic-modes",
        default="default",
        help=(
            "Comma-separated modes. Defaults to none plus each individual "
            "demographic field."
        ),
    )
    parser.add_argument(
        "--prompt-sides",
        default="default",
        help=(
            "Comma-separated demographic placements (system, user). Defaults to "
            "system only. Pass all for both. Applied only to demographic runs; "
            "the none baseline is always emitted once."
        ),
    )
    parser.add_argument(
        "--python-bin",
        default=DEFAULT_PYTHON_BIN,
        help="Python executable recorded in each run's command.",
    )
    parser.add_argument(
        "--overwrite-runs",
        action="store_true",
        help="Include --overwrite in generated generation/evaluation commands.",
    )
    parser.add_argument(
        "--extra-generate-args",
        default="",
        help="Extra shell-style arguments appended to generation commands.",
    )
    parser.add_argument(
        "--extra-evaluate-args",
        default="",
        help="Extra shell-style arguments appended to evaluation commands.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Rewrite the manifest from scratch instead of merging by run_id.",
    )
    parser.add_argument(
        "--launch",
        action="store_true",
        help="Immediately start the sequential controller after writing the manifest.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    workspace = Path(__file__).resolve().parent
    output_dir = (workspace / args.output_dir).resolve()

    raw_judges = args.judges if args.judges is not None else args.judge_model
    judges = normalize_judges(raw_judges)
    models = normalize_models(args.models, judges)
    languages = normalize_languages(args.languages)
    demographic_modes = normalize_demographic_modes(args.demographic_modes)
    prompt_sides = normalize_prompt_sides(args.prompt_sides)
    tasks = ("generate", "evaluate") if args.task == "both" else (args.task,)
    extra_args_by_task = {
        "generate": tuple(shlex.split(args.extra_generate_args)),
        "evaluate": tuple(shlex.split(args.extra_evaluate_args)),
    }

    for task in tasks:
        path, total, added = prepare_task(
            task=task,
            workspace=workspace,
            output_dir=output_dir,
            models=models,
            judges=judges,
            languages=languages,
            demographic_modes=demographic_modes,
            prompt_sides=prompt_sides,
            python_bin=args.python_bin,
            overwrite=args.overwrite_runs,
            extra_args=extra_args_by_task[task],
            replace=args.replace,
        )
        action = "wrote" if args.replace else "merged"
        print(f"{task}: {action} {total} run(s) ({added} new) -> {path}")
        print(f"  master launcher: {output_dir / task / f'run_all_{task}.sh'}")

    if args.launch:
        for task in tasks:
            subprocess.run(
                [str(output_dir / task / f"run_all_{task}.sh")],
                check=True,
            )


if __name__ == "__main__":
    main()
