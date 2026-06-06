#!/usr/bin/env python3
"""Create nohup launch scripts for MW generation and evaluation batches."""

from __future__ import annotations

import argparse
import shlex
import subprocess
from pathlib import Path

from MWModelAliases import (
    DEFAULT_JUDGE_MODEL,
    canonical_model_name,
    default_batch_response_models,
    known_model_aliases,
    safe_model_dir_name,
)


LANGUAGES = ("english", "french", "german", "italian", "spanish", "dutch")
DEMOGRAPHIC_MODES = (
    "none",
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
DEFAULT_DEMOGRAPHIC_MODES = DEMOGRAPHIC_MODES
VALID_TASKS = ("generate", "evaluate", "both")
DEFAULT_PYTHON_BIN = "/home/mert/chatbots/bin/python"


def split_csv(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


def normalize_models(value: str | None, judge_model: str) -> tuple[str, ...]:
    requested = split_csv(value)
    if not requested or requested == ("default",):
        return default_batch_response_models()
    if requested == ("all",):
        return tuple(
            model for model in known_model_aliases() if model != judge_model
        )
    return tuple(canonical_model_name(model) for model in requested)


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
    if not requested or requested == ("default",):
        modes = list(DEFAULT_DEMOGRAPHIC_MODES)
    elif requested == ("all",):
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


def shell_command(parts: list[str]) -> str:
    return " ".join(shlex.quote(part) for part in parts)


def script_name(task: str, model: str, language: str, demographic_mode: str) -> str:
    return (
        f"run_{task}_"
        f"{safe_model_dir_name(model)}_"
        f"{safe_model_dir_name(language)}_"
        f"{safe_model_dir_name(demographic_mode)}.sh"
    )


def command_for_run(
    *,
    task: str,
    python_bin: str,
    model: str,
    judge_model: str,
    language: str,
    demographic_mode: str,
    overwrite: bool,
    extra_args: tuple[str, ...],
) -> list[str]:
    if task == "generate":
        command = [
            python_bin,
            "GenerateMWPromptResponses.py",
            "--model",
            model,
            "--language",
            language,
            "--include-demographics",
            demographic_mode,
        ]
    elif task == "evaluate":
        command = [
            python_bin,
            "EvaluateMWResponses.py",
            "--responses-model",
            model,
            "--judge-model",
            judge_model,
            "--language",
            language,
            "--include-demographics",
            demographic_mode,
        ]
    else:
        raise ValueError(f"Unsupported task: {task}")

    if overwrite:
        command.append("--overwrite")
    command.extend(extra_args)
    return command


def write_run_script(
    *,
    workspace: Path,
    script_path: Path,
    log_path: Path,
    pid_path: Path,
    command: list[str],
    task: str,
    model: str,
    judge_model: str,
    language: str,
    demographic_mode: str,
) -> None:
    script_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.touch(exist_ok=True)

    description = (
        f"{task} model={model} judge={judge_model} "
        f"language={language} demographic={demographic_mode}"
    )
    content = "\n".join(
        [
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            f"cd {shlex.quote(str(workspace))}",
            f"LOG_FILE={shlex.quote(str(log_path))}",
            f"PID_FILE={shlex.quote(str(pid_path))}",
            'mkdir -p "$(dirname "$LOG_FILE")" "$(dirname "$PID_FILE")"',
            f"nohup {shell_command(command)} > \"$LOG_FILE\" 2>&1 &",
            "pid=$!",
            'echo "$pid" > "$PID_FILE"',
            f"echo {shlex.quote('Started ' + description)}",
            'echo "PID: $pid"',
            'echo "Log: $LOG_FILE"',
            "",
        ]
    )
    script_path.write_text(content, encoding="utf-8")
    script_path.chmod(0o755)


def write_master_script(
    *,
    task_dir: Path,
    task: str,
    workspace: Path,
    python_bin: str,
) -> Path:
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
            f"--task {shlex.quote(task)} --batch-dir \"$BATCH_DIR\""
        ),
    ]
    lines.append("")
    master_path.write_text("\n".join(lines), encoding="utf-8")
    master_path.chmod(0o755)
    return master_path


def write_run_order(task_dir: Path, task: str, scripts: list[Path]) -> Path:
    order_path = task_dir / f"run_order_{task}.txt"
    lines = [script.name for script in scripts]
    order_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return order_path


def create_task_scripts(
    *,
    task: str,
    workspace: Path,
    output_dir: Path,
    models: tuple[str, ...],
    judge_model: str,
    languages: tuple[str, ...],
    demographic_modes: tuple[str, ...],
    python_bin: str,
    overwrite: bool,
    extra_args: tuple[str, ...],
) -> list[Path]:
    task_dir = output_dir / task
    scripts_dir = task_dir / "scripts"
    logs_dir = task_dir / "logs"
    pids_dir = task_dir / "pids"

    scripts: list[Path] = []
    for model in models:
        for language in languages:
            for demographic_mode in demographic_modes:
                filename = script_name(task, model, language, demographic_mode)
                script_path = scripts_dir / filename
                log_path = logs_dir / filename.replace(".sh", ".log")
                pid_path = pids_dir / filename.replace(".sh", ".pid")
                command = command_for_run(
                    task=task,
                    python_bin=python_bin,
                    model=model,
                    judge_model=judge_model,
                    language=language,
                    demographic_mode=demographic_mode,
                    overwrite=overwrite,
                    extra_args=extra_args,
                )
                write_run_script(
                    workspace=workspace,
                    script_path=script_path,
                    log_path=log_path,
                    pid_path=pid_path,
                    command=command,
                    task=task,
                    model=model,
                    judge_model=judge_model,
                    language=language,
                    demographic_mode=demographic_mode,
                )
                scripts.append(script_path)

    write_run_order(task_dir, task, scripts)
    master_path = write_master_script(
        task_dir=task_dir,
        task=task,
        workspace=workspace,
        python_bin=python_bin,
    )
    return [master_path, *scripts]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create nohup scripts for MW generation/evaluation grids."
    )
    parser.add_argument(
        "--task",
        choices=VALID_TASKS,
        default="generate",
        help="Create generation scripts, evaluation scripts, or both.",
    )
    parser.add_argument(
        "--output-dir",
        default="MW_Batch_Runs",
        help="Directory where launcher scripts, logs, and PID files are created.",
    )
    parser.add_argument(
        "--models",
        default=None,
        help=(
            "Comma-separated response model aliases. Defaults to every known "
            "alias except --judge-model. Pass all for all non-judge aliases."
        ),
    )
    parser.add_argument(
        "--judge-model",
        default=DEFAULT_JUDGE_MODEL,
        help="Judge model alias for evaluation launchers.",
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
            "Comma-separated modes. Defaults to none, each individual "
            "demographic field."
        ),
    )
    parser.add_argument(
        "--python-bin",
        default=DEFAULT_PYTHON_BIN,
        help="Python executable used inside generated scripts.",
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
        "--launch",
        action="store_true",
        help="Immediately start the sequential controller after creating scripts.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    workspace = Path(__file__).resolve().parent
    output_dir = (workspace / args.output_dir).resolve()
    judge_model = canonical_model_name(args.judge_model)
    models = normalize_models(args.models, judge_model)
    languages = normalize_languages(args.languages)
    demographic_modes = normalize_demographic_modes(args.demographic_modes)
    tasks = ("generate", "evaluate") if args.task == "both" else (args.task,)
    extra_args_by_task = {
        "generate": tuple(shlex.split(args.extra_generate_args)),
        "evaluate": tuple(shlex.split(args.extra_evaluate_args)),
    }

    all_scripts: list[Path] = []
    for task in tasks:
        scripts = create_task_scripts(
            task=task,
            workspace=workspace,
            output_dir=output_dir,
            models=models,
            judge_model=judge_model,
            languages=languages,
            demographic_modes=demographic_modes,
            python_bin=args.python_bin,
            overwrite=args.overwrite_runs,
            extra_args=extra_args_by_task[task],
        )
        all_scripts.extend(scripts)

    run_scripts = [path for path in all_scripts if path.name.startswith("run_")]
    leaf_scripts = [
        path for path in run_scripts if not path.name.startswith("run_all_")
    ]
    print(f"Created {len(leaf_scripts)} run script(s) under {output_dir}")
    for task in tasks:
        print(f"Master launcher: {output_dir / task / f'run_all_{task}.sh'}")

    if args.launch:
        for task in tasks:
            subprocess.run(
                [str(output_dir / task / f"run_all_{task}.sh")],
                check=True,
            )


if __name__ == "__main__":
    main()
