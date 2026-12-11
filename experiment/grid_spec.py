#!/usr/bin/env python3
"""Shared run specification for MW generation/judging batches.

This module is the single source of truth for how a batch run is identified
(`run_id`), which command it executes, and where its inputs/outputs/logs live.
experiment/run_grid.py imports it so command and path logic never has to be re-derived
from shell text.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

from experiment.judge_blocks import (
    DISCLOSED_BLOCK,
    NEUTRAL_MASKED_BLOCK,
    block_root,
    resolve_context_block,
    validate_block_run,
)
from experiment.model_aliases import (
    DEFAULT_JUDGE_MODEL,
    reasoning_dir_name,
    reasoning_is_active,
    safe_model_dir_name,
)
from experiment.prompt_sets import (
    DEFAULT_PROMPT_SET,
    DEFAULT_RESPONSE_TYPE,
    MATCHED_JUDGE_RUBRIC,
    check_block_response_type,
    masked_root,
    normalize_prompt_set,
    normalize_response_type,
    resolve_judge_rubric,
    responses_root,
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

# A child run is `python -m <module>` from the repository root.
GENERATE_MODULE = "experiment.generate"
JUDGE_MODULE = "experiment.judge"
# The interpreter running the batch, so children get the same environment.
DEFAULT_PYTHON_BIN = sys.executable


def response_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return "Responses.json.gz"
    if demographic_mode == "all":
        return "Responses_Demographic_all.json.gz"
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Responses_Demographic_{safe_field}.json.gz"


def judgment_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return "Judgments.json.gz"
    if demographic_mode == "all":
        return "Judgments_Demographic_all.json.gz"
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Judgments_Demographic_{safe_field}.json.gz"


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
    # Judge context block (experiment.judge_blocks). Unset, a judge run resolves it
    # to "neutral_masked". A generation run has none and keeps None.
    context_block: str | None = None
    # experiment.prompt_sets response type: what the responder was told. A judge run
    # judges responses of this type and writes to that type's trees.
    response_type: str = DEFAULT_RESPONSE_TYPE

    def __post_init__(self) -> None:
        object.__setattr__(self, "response_type", normalize_response_type(self.response_type))
        if self.task == "judge":
            block = resolve_context_block(self.context_block)
            validate_block_run(
                block, prompt_set=self.prompt_set, judge_rubric=self.judge_rubric,
            )
            check_block_response_type(block, self.response_type)
        elif self.context_block is not None:
            raise ValueError(f"A {self.task} run has no judge context block ({self.context_block!r}).")
        else:
            block = None
        object.__setattr__(self, "context_block", block)

    @property
    def alternative_block(self) -> bool:
        """A judge run under a block other than the original disclosed one; its run id names the block."""
        return self.task == "judge" and self.context_block != DISCLOSED_BLOCK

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
        """Stable identity of a run, used for its log file and --only.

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
            # Every prompt set other than MW gets its own segment so two
            # runs never share a log.
            parts.append(safe_model_dir_name(self.effective_prompt_set))
        # Every run names its response type, for the same reason.
        parts.append(self.response_type)
        parts.append(safe_model_dir_name(self.model))
        if self.task == "judge":
            parts.append("judge-" + safe_model_dir_name(self.effective_judge))
            if self.cross_judged:
                # A cross-judged run gets its own segment so it never shares
                # a log with the matched run.
                parts.append(
                    "rubric-" + safe_model_dir_name(self.effective_judge_rubric)
                )
            if self.alternative_block:
                # Same reason: the two judge blocks of one cell never share a log.
                parts.append("block-" + self.context_block)
        parts.append(safe_model_dir_name(self.language))
        if self.includes_reasoning:
            parts.append(safe_model_dir_name(reasoning_dir_name(self.reasoning)))
        parts.append(safe_model_dir_name(self.demographic))
        if self.includes_demographics:
            parts.append(safe_model_dir_name(self.prompt_side))
        return "_".join(parts)

    def build_command(self) -> list[str]:
        if self.task == "generate":
            command = [
                self.python_bin,
                "-m",
                GENERATE_MODULE,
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
                "-m",
                JUDGE_MODULE,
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
            # MW is the child's default, so its commands leave the flag out.
            command.extend(["--prompt-set", self.effective_prompt_set])
        # Always named, so a log shows which type a run wrote.
        command.extend(["--response-type", self.response_type])
        if self.task == "judge" and self.cross_judged:
            # The matched rubric is the child's default.
            command.extend(["--judge-rubric", self.effective_judge_rubric])
        if self.includes_demographics:
            command.extend(["--prompt-side", self.prompt_side])
        if self.task == "judge":
            # Always named, so a log shows which block a run judged under.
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
                / responses_root(self.effective_prompt_set, response_type=self.response_type)
                / safe_model_dir_name(self.model)
                / safe_model_dir_name(self.language)
            )
            if self.includes_reasoning:
                base = base / reasoning_dir_name(self.reasoning)
            if self.includes_demographics:
                base = base / self.prompt_side
            return base / response_filename(self.demographic)
        root = block_root(
            self.context_block, self.effective_prompt_set, self.effective_judge_rubric,
            response_type=self.response_type,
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
        """Generated responses a judge run depends on (None for generate); their
        masked copies (Masked/) for the neutral_masked block."""
        if self.task != "judge":
            return None
        override = self._extra_option("--input-json")
        if override:
            path = Path(override)
            return path if path.is_absolute() else workspace / path
        root = masked_root if self.context_block == NEUTRAL_MASKED_BLOCK else responses_root
        base = (
            workspace
            / root(self.effective_prompt_set, response_type=self.response_type)
            / safe_model_dir_name(self.model)
            / safe_model_dir_name(self.language)
        )
        if self.includes_reasoning:
            base = base / reasoning_dir_name(self.reasoning)
        if self.includes_demographics:
            base = base / self.prompt_side
        return base / response_filename(self.demographic)

    def log_path(self, log_dir: Path) -> Path:
        # Flat per-run log; run_id already encodes the task, so no subdir split.
        return log_dir / f"{self.run_id}.log"
