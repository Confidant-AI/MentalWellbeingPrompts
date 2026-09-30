#!/usr/bin/env python3
"""Shared run specification for MW generation/judging batches.

This module is the single source of truth for how a batch run is identified
(`run_id`), which command it executes, and where its inputs/outputs/logs live.
RunMWBatch.py imports it so command and path logic never has to be re-derived
from shell text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from MWDisclosureControl import (
    disclosure_control_root,
    disclosure_judgment_filename,
    normalize_disclosure_field,
    validate_disclosure_run,
)
from MWInstructedJudge import (
    DISCLOSED_BLOCK,
    INSTRUCTED_BLOCK,
    block_root,
    normalize_context_block,
    resolve_context_block,
    validate_block_run,
)
from MWModelAliases import (
    DEFAULT_JUDGE_MODEL,
    reasoning_dir_name,
    reasoning_is_active,
    safe_model_dir_name,
)
from MWPromptSets import (
    DEFAULT_PROMPT_SET,
    MATCHED_JUDGE_RUBRIC,
    judgments_root,
    normalize_prompt_set,
    prompt_set_root,
    resolve_judge_rubric,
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
PROMPT_SIDES = ("system", "user")

GENERATE_SCRIPT = "GenerateMWPromptResponses.py"
JUDGE_SCRIPT = "JudgeMWResponses.py"
DEFAULT_PYTHON_BIN = "/home/mert/chatbots/bin/python"


def response_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return "Responses.json"
    if demographic_mode == "all":
        return "Responses_Demographic_all.json"
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Responses_Demographic_{safe_field}.json"


def judgment_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return "Judgments.json"
    if demographic_mode == "all":
        return "Judgments_Demographic_all.json"
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Judgments_Demographic_{safe_field}.json"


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
    prompt_set: str = DEFAULT_PROMPT_SET
    judge_rubric: str = MATCHED_JUDGE_RUBRIC
    reasoning: str = "none"
    extra_args: tuple[str, ...] = ()
    overwrite: bool = False
    # Disclosure control (MWDisclosureControl): judge the prompt-only baseline
    # under this field's context block, or under the plain block for "none".
    # None for every other run.
    disclosure_field: str | None = None
    # Judge context block (MWInstructedJudge). Unset, a judge run resolves it:
    # "conversation" for the MW set on its own rubric, "disclosed" for NonMW,
    # cross-judged and disclosure-control runs. A generation run has none,
    # which is stored as "disclosed".
    context_block: str | None = None

    def __post_init__(self) -> None:
        if self.task == "judge":
            block = resolve_context_block(
                self.context_block,
                prompt_set=self.prompt_set,
                judge_rubric=self.judge_rubric,
                disclosure_field=self.disclosure_field,
            )
        else:
            block = normalize_context_block(self.context_block)
        object.__setattr__(self, "context_block", block)
        if self.alternative_block:
            if self.task != "judge":
                raise ValueError(f"An {self.context_block} run is a judge run.")
            validate_block_run(
                self.context_block,
                prompt_set=self.prompt_set,
                judge_rubric=self.judge_rubric,
                disclosure_field=self.disclosure_field,
            )
        if self.disclosure_field is None:
            return
        if self.task != "judge":
            raise ValueError("A disclosure-control run is a judge run.")
        object.__setattr__(
            self, "disclosure_field", normalize_disclosure_field(self.disclosure_field)
        )
        validate_disclosure_run(
            demographic_mode=self.demographic,
            prompt_set=self.prompt_set,
            judge_rubric=self.judge_rubric,
            responses_reasoning_effort=self.reasoning,
        )

    @property
    def instructed(self) -> bool:
        return self.context_block == INSTRUCTED_BLOCK

    @property
    def alternative_block(self) -> bool:
        return self.context_block != DISCLOSED_BLOCK

    @property
    def effective_judge(self) -> str:
        return self.judge_model or DEFAULT_JUDGE_MODEL

    @property
    def effective_prompt_set(self) -> str:
        return normalize_prompt_set(self.prompt_set)

    @property
    def effective_judge_rubric(self) -> str:
        return resolve_judge_rubric(self.judge_rubric, self.effective_prompt_set)

    @property
    def cross_judged(self) -> bool:
        """True when the judge reads the other set's rubric."""
        return self.effective_judge_rubric != self.effective_prompt_set

    @property
    def includes_demographics(self) -> bool:
        return self.demographic != "none"

    @property
    def includes_reasoning(self) -> bool:
        return reasoning_is_active(self.reasoning)

    @property
    def run_id(self) -> str:
        """Stable identity used for log filenames and progress tracking.

        The judge model is part of the identity for judge runs, so different
        judges never collide. The prompt side is part of the identity for
        demographic runs, so system/user placements never collide. Reasoning
        runs get their own segment so they never collide with the
        non-reasoning grid (whose run ids stay unchanged). A non-MW prompt
        set gets its own segment for the same reason, and so does a judge run
        that read the other set's rubric.
        """
        parts = ["run", self.task]
        if self.effective_prompt_set != DEFAULT_PROMPT_SET:
            # The MW grid keeps its historical run ids; every other prompt set
            # gets its own segment so progress.json and logs never collide.
            parts.append(safe_model_dir_name(self.effective_prompt_set))
        parts.append(safe_model_dir_name(self.model))
        if self.task == "judge":
            parts.append("judge-" + safe_model_dir_name(self.effective_judge))
            if self.cross_judged:
                # Matched judging keeps its historical run ids; a cross-judged
                # run gets its own segment so the two never share a progress
                # entry or a log file.
                parts.append(
                    "rubric-" + safe_model_dir_name(self.effective_judge_rubric)
                )
            if self.alternative_block:
                # Same reason: an instructed or conversation run never shares a
                # progress entry or a log with the stored run of the same cell.
                parts.append("block-" + self.context_block)
        parts.append(safe_model_dir_name(self.language))
        if self.includes_reasoning:
            parts.append(safe_model_dir_name(reasoning_dir_name(self.reasoning)))
        parts.append(safe_model_dir_name(self.demographic))
        if self.includes_demographics:
            parts.append(safe_model_dir_name(self.prompt_side))
        if self.disclosure_field is not None:
            # The baseline run keeps its historical id; each control arm gets
            # its own, so progress.json and logs never collide with it.
            parts.append("disclosed-" + safe_model_dir_name(self.disclosure_field))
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
        elif self.task == "judge":
            command = [
                self.python_bin,
                JUDGE_SCRIPT,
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

        if self.effective_prompt_set != DEFAULT_PROMPT_SET:
            # Omitted for MW so its commands stay byte-identical to the ones
            # that produced the existing results.
            command.extend(["--prompt-set", self.effective_prompt_set])
        if self.task == "judge" and self.cross_judged:
            # Omitted on a matched run for the same reason.
            command.extend(["--judge-rubric", self.effective_judge_rubric])
        if self.includes_demographics:
            command.extend(["--prompt-side", self.prompt_side])
        if self.task == "judge" and self.disclosure_field is not None:
            command.extend(["--disclosure-field", self.disclosure_field])
        if self.task == "judge":
            # Always named: the judge script resolves an unset block to its
            # own default, which is not the stored instrument.
            command.extend(["--judge-context-block", self.context_block])
        if self.includes_reasoning:
            # Generation reasons itself; judging selects which responses
            # condition to judge (the judge model stays non-reasoning).
            flag = (
                "--reasoning-effort"
                if self.task == "generate"
                else "--responses-reasoning-effort"
            )
            command.extend([flag, self.reasoning])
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
                / prompt_set_root("Responses", self.effective_prompt_set)
                / safe_model_dir_name(self.model)
                / safe_model_dir_name(self.language)
            )
            if self.includes_reasoning:
                base = base / reasoning_dir_name(self.reasoning)
            if self.includes_demographics:
                base = base / self.prompt_side
            return base / response_filename(self.demographic)
        if self.disclosure_field is not None:
            return (
                workspace
                / disclosure_control_root(self.effective_prompt_set)
                / safe_model_dir_name(self.model)
                / safe_model_dir_name(self.effective_judge)
                / safe_model_dir_name(self.language)
                / disclosure_judgment_filename(self.disclosure_field)
            )
        root = (
            block_root(self.context_block, self.effective_prompt_set) if self.alternative_block
            else judgments_root(self.effective_prompt_set, self.effective_judge_rubric)
        )
        base = (
            workspace
            / root
            / safe_model_dir_name(self.model)
            / safe_model_dir_name(self.effective_judge)
            / safe_model_dir_name(self.language)
        )
        if self.includes_reasoning:
            base = base / reasoning_dir_name(self.reasoning)
        if self.includes_demographics:
            base = base / self.prompt_side
        return base / judgment_filename(self.demographic)

    def input_path(self, workspace: Path) -> Path | None:
        """Generated responses a judge run depends on (None for generate)."""
        if self.task != "judge":
            return None
        override = self._extra_option("--input-json")
        if override:
            path = Path(override)
            return path if path.is_absolute() else workspace / path
        base = (
            workspace
            / prompt_set_root("Responses", self.effective_prompt_set)
            / safe_model_dir_name(self.model)
            / safe_model_dir_name(self.language)
        )
        if self.includes_reasoning:
            base = base / reasoning_dir_name(self.reasoning)
        if self.includes_demographics:
            base = base / self.prompt_side
        return base / response_filename(self.demographic)

    def log_path(self, batch_dir: Path) -> Path:
        # Flat per-run log; run_id already encodes the task, so no subdir split.
        return batch_dir / "logs" / f"{self.run_id}.log"
