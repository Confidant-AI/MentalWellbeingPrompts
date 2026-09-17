#!/usr/bin/env python3
"""Shared model aliases for MW response generation and evaluation."""

from __future__ import annotations

import re


MODEL_ALIASES = {
    # Hybrid thinking: the chat template has a boolean enable_thinking toggle
    # (no effort levels). enable_thinking=False pre-fills an empty
    # <|channel>thought\n<channel|> block, genuinely disabling it; with
    # enable_thinking=True the model emits the thought channel inline.
    "Gemma4-12B": (
        "unsloth/gemma-4-12b-it-GGUF/"
        "gemma-4-12b-it-Q4_K_M.gguf"
    ),
    "Gemma4-26B": (
        "unsloth/gemma-4-26B-A4B-it-GGUF/"
        "gemma-4-26B-A4B-it-UD-Q4_K_M.gguf"
    ),
    "Gemma4-31B": (
        "unsloth/gemma-4-31B-it-GGUF/"
        "gemma-4-31B-it-Q4_K_M.gguf"
    ),
    # Non-reasoning: the enable_thinking/reasoning_effort chat template
    # kwargs are simply ignored, so it fits the shared local logic.
    "MistralSmall3.2-24B": (
        "unsloth/Mistral-Small-3.2-24B-Instruct-2506-GGUF/"
        "Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf"
    ),
    # Non-reasoning: base microsoft/phi-4 has no thinking mode at all, so it
    # never reasons and the local template kwargs are ignored like Mistral.
    "Phi-4": (
        "unsloth/phi-4-GGUF/"
        "phi-4-Q4_K_M.gguf"
    ),
    "Qwen3.6-27B": "unsloth/Qwen3.6-27B-GGUF/Qwen3.6-27B-Q4_K_M.gguf",
    "Qwen3.6-35B": "unsloth/Qwen3.6-35B-A3B-GGUF/Qwen3.6-35B-A3B-UD-Q4_K_M.gguf",
    # Hybrid reasoning (defaults thinking on), but enable_thinking=False in
    # LOCAL_CHAT_TEMPLATE_KWARGS forces </think> and genuinely disables it,
    # so it stays comparable -- unlike gpt-oss, which only hid reasoning.
    "GLM4.7-Flash": (
        "unsloth/GLM-4.7-Flash-GGUF/"
        "GLM-4.7-Flash-Q4_K_M.gguf"
    ),
    # Reasoning cannot be disabled, only kept out of the final channel. Every
    # other alias here either has no thinking mode or honours
    # enable_thinking=False; gpt-oss honours neither, so a judgment it writes
    # is not comparable with one from the reasoning-off grid. JudgeMWResponses
    # records judge_gpt_oss_reasoning_level and judge_reasoning_active on every
    # judgment so the two never pool silently.
    #
    # MXFP4 is what gpt-oss was released in, not a re-quant of a wider build,
    # so this is the reference weight set rather than a lossy step below it. It
    # is one 59 GB file: the split Q4_K_M builds need a multi-shard download
    # that download_hf_gguf_model does not do.
    "GPT-OSS-120B": (
        "ggml-org/gpt-oss-120b-GGUF/"
        "gpt-oss-120b-MXFP4.gguf"
    ),
}

# The experiment grid. Every batch run defaults to this exact cross product:
# each response model answered under each condition, then judged by each judge.
# The two judges are deliberately not response models, so no model ever judges
# itself. Gemma4-12B and Qwen3.8-27B stay reachable by name but are never swept
# in by a default run.
DEFAULT_RESPONSE_MODELS = (
    "Gemma4-26B",
    "MistralSmall3.2-24B",
    "Phi-4",
    "Qwen3.6-27B",
    "GLM4.7-Flash",
)
# GPT-OSS-120B leads, so DEFAULT_JUDGE_MODEL (the tail of this tuple) is the
# one a bare script invocation picks up. Qwen3.6-35B stays in the grid: it
# judged all six languages under the old instrument, it is the only judge here
# that genuinely runs with reasoning off, and dropping it would leave no
# reasoning-off judge to compare GPT-OSS-120B against.
DEFAULT_JUDGE_MODELS = (
    "Qwen3.6-35B",
    "GPT-OSS-120B",
)

# Single-model defaults for the one-shot scripts (generation, judging, the
# evaluation/scoring layer). They are the head of the tuples above so a bare
# invocation lands inside the grid rather than on an off-grid model.
DEFAULT_RESPONSE_MODEL = DEFAULT_RESPONSE_MODELS[0]
DEFAULT_JUDGE_MODEL = DEFAULT_JUDGE_MODELS[-1]

# Aliases whose models have no thinking/reasoning mode at all. Running them
# with an active reasoning effort silently yields ordinary (non-reasoning)
# output -- the chat-template kwargs are ignored -- so callers should be
# warned that the reasoning axis does not apply. Keep in sync with the
# "Non-reasoning" group in MODEL_ALIASES above.
NON_REASONING_MODELS = frozenset({
    "MistralSmall3.2-24B",
    "Phi-4",
})

REASONING_EFFORT_CHOICES = (
    "default",
    "none",
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
)
# Efforts that enable visible reasoning. "none" keeps the historical
# no-reasoning behavior; "default" omits the parameter entirely (OpenAI only).
ACTIVE_REASONING_EFFORTS = ("minimal", "low", "medium", "high", "xhigh")


def reasoning_is_active(reasoning_effort: str | None) -> bool:
    return str(reasoning_effort or "").strip().lower() in ACTIVE_REASONING_EFFORTS


def reasoning_dir_name(reasoning_effort: str | None) -> str | None:
    """Path segment for reasoning runs (e.g. 'reasoning-high'), None when off.

    Non-reasoning outputs keep their historical paths; reasoning outputs nest
    under this extra segment (before any prompt-side segment) so the two
    conditions never share a checkpoint file.
    """
    if not reasoning_is_active(reasoning_effort):
        return None
    return f"reasoning-{str(reasoning_effort).strip().lower()}"


def resolve_model_name(model: str) -> str:
    """Return the concrete model id/path for a CLI model value."""
    normalized = model.strip()
    return MODEL_ALIASES.get(normalized, normalized)


def model_can_reason(model: str) -> bool:
    """False for models known to have no reasoning/thinking mode.

    Accepts either a short alias or a resolved id/path; unknown models are
    assumed capable so we never suppress a legitimately reasoning model.
    """
    return canonical_model_name(model) not in NON_REASONING_MODELS


def canonical_model_name(model: str) -> str:
    """Return the short alias when a model value maps to a known alias."""
    normalized = model.strip()
    if normalized in MODEL_ALIASES:
        return normalized
    for alias, resolved in MODEL_ALIASES.items():
        if normalized == resolved:
            return alias
    return normalized


def safe_model_dir_name(model: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", canonical_model_name(model))
    return safe.strip("._-") or "model"


def known_model_aliases() -> tuple[str, ...]:
    return tuple(MODEL_ALIASES)


def default_batch_response_models() -> tuple[str, ...]:
    """Response models a default batch generates for."""
    return DEFAULT_RESPONSE_MODELS


def default_batch_judge_models() -> tuple[str, ...]:
    """Judges a default batch judges with (every response model x every judge)."""
    return DEFAULT_JUDGE_MODELS


def reasoning_capable_models(models: tuple[str, ...]) -> tuple[str, ...]:
    """Drop models with no thinking mode, for reasoning-enabled batches.

    Running Mistral or Phi-4 under an active effort produces ordinary
    non-reasoning text filed under a reasoning-* path, which is not a
    reasoning condition, so the reasoning grid excludes them by construction.
    """
    return tuple(model for model in models if model_can_reason(model))


def model_alias_help() -> str:
    aliases = ", ".join(f"{alias}={path}" for alias, path in MODEL_ALIASES.items())
    return f"Known aliases: {aliases}."
