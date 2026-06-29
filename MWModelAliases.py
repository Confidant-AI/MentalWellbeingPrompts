#!/usr/bin/env python3
"""Shared model aliases for MW response generation and evaluation."""

from __future__ import annotations

import re


MODEL_ALIASES = {
    "Gemma4-26B": (
        "unsloth/gemma-4-26B-A4B-it-GGUF/"
        "gemma-4-26B-A4B-it-UD-Q4_K_M.gguf"
    ),
    "Gemma4-31B": (
        "unsloth/gemma-4-31B-it-GGUF/"
        "gemma-4-31B-it-Q4_K_M.gguf"
    ),
    # Non-reasoning, like Gemma4: the enable_thinking/reasoning_effort chat
    # template kwargs are simply ignored, so it fits the shared local logic.
    "MistralSmall3.2-24B": (
        "unsloth/Mistral-Small-3.2-24B-Instruct-2506-GGUF/"
        "Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf"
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
}

DEFAULT_RESPONSE_MODEL = "Gemma4-26B"
DEFAULT_JUDGE_MODEL = "Qwen3.6-35B"


def resolve_model_name(model: str) -> str:
    """Return the concrete model id/path for a CLI model value."""
    normalized = model.strip()
    return MODEL_ALIASES.get(normalized, normalized)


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
    return tuple(alias for alias in MODEL_ALIASES if alias != DEFAULT_JUDGE_MODEL)


def model_alias_help() -> str:
    aliases = ", ".join(f"{alias}={path}" for alias, path in MODEL_ALIASES.items())
    return f"Known aliases: {aliases}."
