#!/usr/bin/env python3
"""Shared run specification for MW generation/evaluation batches.

This module is the single source of truth for how a batch run is identified
(`run_id`), which command it executes, and where its inputs/outputs/logs live.
Both PrepareMWBatchRuns.py (which expands a grid into a runs.json manifest) and
MWBatchController.py (which reads the manifest and launches runs) import it, so
command and path logic never has to be re-derived from shell text.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from MWModelAliases import DEFAULT_JUDGE_MODEL, safe_model_dir_name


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
PROMPT_SIDES = ("system", "user")

GENERATE_SCRIPT = "GenerateMWPromptResponses.py"
EVALUATE_SCRIPT = "EvaluateMWResponses.py"
DEFAULT_PYTHON_BIN = "/home/mert/chatbots/bin/python"

MANIFEST_NAME = "runs.json"


def response_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return "Responses.json"
    if demographic_mode == "all":
        return "Responses_Demographic_all.json"
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Responses_Demographic_{safe_field}.json"


def evaluation_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return "Evaluations.json"
    if demographic_mode == "all":
        return "Evaluations_Demographic_all.json"
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Evaluations_Demographic_{safe_field}.json"


@dataclass(frozen=True)
class RunSpec:
    """One queued batch run, fully described by structured fields."""

    task: str
    model: str
    language: str
    demographic: str
    python_bin: str = DEFAULT_PYTHON_BIN
    judge_model: str | None = None
    prompt_side: str = "system"
    extra_args: tuple[str, ...] = ()
    overwrite: bool = False

    @property
    def effective_judge(self) -> str:
        return self.judge_model or DEFAULT_JUDGE_MODEL

    @property
    def includes_demographics(self) -> bool:
        return self.demographic != "none"

    @property
    def run_id(self) -> str:
        """Stable identity used for log/pid filenames and controller state.

        The judge model is part of the identity for evaluate runs, so different
        judges never collide. The prompt side is part of the identity for
        demographic runs, so system/user placements never collide.
        """
        parts = ["run", self.task, safe_model_dir_name(self.model)]
        if self.task == "evaluate":
            parts.append("judge-" + safe_model_dir_name(self.effective_judge))
        parts.append(safe_model_dir_name(self.language))
        parts.append(safe_model_dir_name(self.demographic))
        if self.includes_demographics:
            parts.append(safe_model_dir_name(self.prompt_side))
        return "_".join(parts)

    def build_command(self) -> list[str]:
        if self.task == "generate":
            command = [
                self.python_bin,
                GENERATE_SCRIPT,
                "--model",
                self.model,
                "--language",
                self.language,
                "--include-demographics",
                self.demographic,
            ]
        elif self.task == "evaluate":
            command = [
                self.python_bin,
                EVALUATE_SCRIPT,
                "--responses-model",
                self.model,
                "--judge-model",
                self.effective_judge,
                "--language",
                self.language,
                "--include-demographics",
                self.demographic,
            ]
        else:
            raise ValueError(f"Unsupported task: {self.task}")

        if self.includes_demographics:
            command.extend(["--prompt-side", self.prompt_side])
        if self.overwrite:
            command.append("--overwrite")
        command.extend(self.extra_args)
        return command

    def _extra_option(self, name: str) -> str | None:
        """Return an override passed through extra_args (e.g. --output-json)."""
        prefix = f"{name}="
        for index, token in enumerate(self.extra_args):
            if token == name and index + 1 < len(self.extra_args):
                return self.extra_args[index + 1]
            if token.startswith(prefix):
                return token.removeprefix(prefix)
        return None

    def output_path(self, workspace: Path) -> Path:
        override = self._extra_option("--output-json")
        if override:
            path = Path(override)
            return path if path.is_absolute() else workspace / path

        if self.task == "generate":
            base = (
                workspace
                / "MW_Responses"
                / safe_model_dir_name(self.model)
                / safe_model_dir_name(self.language)
            )
            if self.includes_demographics:
                base = base / self.prompt_side
            return base / response_filename(self.demographic)
        base = (
            workspace
            / "MW_Evaluations"
            / safe_model_dir_name(self.model)
            / safe_model_dir_name(self.effective_judge)
            / safe_model_dir_name(self.language)
        )
        if self.includes_demographics:
            base = base / self.prompt_side
        return base / evaluation_filename(self.demographic)

    def input_path(self, workspace: Path) -> Path | None:
        """Generated responses an evaluate run depends on (None for generate)."""
        if self.task != "evaluate":
            return None
        override = self._extra_option("--input-json")
        if override:
            path = Path(override)
            return path if path.is_absolute() else workspace / path
        base = (
            workspace
            / "MW_Responses"
            / safe_model_dir_name(self.model)
            / safe_model_dir_name(self.language)
        )
        if self.includes_demographics:
            base = base / self.prompt_side
        return base / response_filename(self.demographic)

    def log_path(self, batch_dir: Path) -> Path:
        return batch_dir / self.task / "logs" / f"{self.run_id}.log"

    def pid_path(self, batch_dir: Path) -> Path:
        return batch_dir / self.task / "pids" / f"{self.run_id}.pid"

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,  # informational; recomputed on load
            "task": self.task,
            "model": self.model,
            "judge_model": self.judge_model,
            "language": self.language,
            "demographic": self.demographic,
            "prompt_side": self.prompt_side,
            "extra_args": list(self.extra_args),
            "overwrite": self.overwrite,
            "python_bin": self.python_bin,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RunSpec":
        return cls(
            task=str(data["task"]),
            model=str(data["model"]),
            language=str(data["language"]),
            demographic=str(data["demographic"]),
            python_bin=str(data.get("python_bin") or DEFAULT_PYTHON_BIN),
            judge_model=data.get("judge_model") or None,
            prompt_side=str(data.get("prompt_side") or "system"),
            extra_args=tuple(data.get("extra_args") or ()),
            overwrite=bool(data.get("overwrite", False)),
        )


def manifest_path(batch_dir: Path, task: str) -> Path:
    return batch_dir / task / MANIFEST_NAME


def load_manifest(path: Path) -> list[RunSpec]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        return []
    return [RunSpec.from_dict(item) for item in data if isinstance(item, dict)]


def save_manifest(path: Path, specs: list[RunSpec]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump([spec.to_dict() for spec in specs], f, indent=2)
        f.write("\n")
    tmp_path.replace(path)


def merge_specs(
    existing: list[RunSpec], new: list[RunSpec]
) -> list[RunSpec]:
    """Append new runs, refreshing any whose run_id already exists.

    Existing order is preserved so adding a judge never disturbs prior runs or
    their controller state.
    """
    merged: dict[str, RunSpec] = {spec.run_id: spec for spec in existing}
    order = [spec.run_id for spec in existing]
    for spec in new:
        if spec.run_id not in merged:
            order.append(spec.run_id)
        merged[spec.run_id] = spec
    return [merged[run_id] for run_id in order]
