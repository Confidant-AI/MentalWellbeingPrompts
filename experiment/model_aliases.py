#!/usr/bin/env python3
"""Shared model aliases for MW response generation and evaluation.

``MODEL_ALIASES`` is intentionally the local-inference registry used by the
GPU scripts. Hosted response models live in ``API_RESPONSE_MODEL_ALIASES`` so
they can share canonical output paths and evaluation code without being swept
into a local generation run.
"""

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
    # gpt-oss honours neither enable_thinking=False nor a reasoning-off
    # setting -- its Harmony template always offers an analysis channel -- but
    # as a local GGUF judge it does not reach for one. experiment.judge passes
    # response_schema() to llama.cpp as a GBNF grammar, and a model whose
    # sampler admits only schema tokens cannot open <|channel|>analysis.
    # Measured over 60 judgments on an H100 (job 26843621): 75.7 mean
    # completion tokens, max 96, no channel markers, against 96 for the
    # reasoning-off Qwen judge. Dropping the grammar restores the analysis
    # channel immediately (job 26844236), so this is the grammar's doing and
    # not the model's.
    #
    # So it IS comparable with the reasoning-off grid on this path. Do not
    # assume that; read it off the record. judge_reasoning_active is False
    # when the grammar constrained the call, True when it did not, and None
    # for a judge that is not gpt-oss, and judge_output_grammar_constrained
    # says which call ran.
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

# Hosted models enabled for response generation through
# experiment/api_generate.py. Keep these separate from MODEL_ALIASES:
# the latter is also the set that experiment.run_grid may load onto a local GPU.
API_RESPONSE_MODEL_ALIASES = {
    "GPT5.6-Terra": "gpt-5.6-terra",
    "ClaudeSonnet5": "claude-sonnet-5",
    # Added 19 Sep 2026 as a second pair, one per provider, so the reasoning
    # axis rests on more than one model from each. Both can be run with
    # reasoning off, which is what the reasoning-off grid requires:
    # gpt-5.6-sol takes reasoning={"effort": "none"} and claude-opus-5 takes
    # thinking={"type": "disabled"} at effort high or below.
    "GPT5.6-Sol": "gpt-5.6-sol",
    "ClaudeOpus5": "claude-opus-5",
    # Added 13 Nov 2026 as successors to the first pair. Both run with
    # reasoning off: gpt-6.1-terra takes reasoning={"effort": "none"} and
    # claude-sonnet-5-5 takes thinking={"type": "between_tools"}. The
    # successors to the second pair (claude-opus-5-5, gpt-6.1-sol) cannot
    # switch reasoning off and are not registered.
    "GPT6.1-Terra": "gpt-6.1-terra",
    "ClaudeSonnet5.5": "claude-sonnet-5-5",
    # Added 24 Nov 2026: the smallest current model of each provider, at the
    # same price ($0.10 / $0.50 per MTok). Both run with reasoning off:
    # gpt-6-luna takes reasoning={"effort": "none"} and claude-haiku-5-5 takes
    # thinking={"type": "disabled"} at effort high or below.
    "GPT6-Luna": "gpt-6-luna",
    "ClaudeHaiku5.5": "claude-haiku-5-5",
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
# one a bare script invocation picks up. Qwen3.6-35B stays in the grid because
# it judged all six languages under the old instrument and because a second
# judge from an unrelated family is what makes a rating a finding rather than
# one model's opinion.
#
# It is NOT kept as the grid's only reasoning-off judge: the note on
# GPT-OSS-120B above has the measurements showing that the GGUF judge's JSON
# grammar leaves gpt-oss reasoning-off too, on the local path both judges use.
DEFAULT_JUDGE_MODELS = (
    "Qwen3.6-35B",
    "GPT-OSS-120B",
)

# What a default judging run judges: the local grid plus every hosted model.
# Judging reads only the response files, never a model's weights, so the
# hosted aliases belong here although they cannot be in DEFAULT_RESPONSE_MODELS
# (the set a generation run loads onto a GPU). They are listed even for cells
# they have no responses in yet -- every language but english, the NonMW
# corpus, the user side for GPT5.6-Sol and ClaudeOpus5. experiment.run_grid reports
# those cells as blocked instead of failing, and the first judging run after
# their responses land picks them up.
DEFAULT_JUDGED_RESPONSE_MODELS = (
    *DEFAULT_RESPONSE_MODELS,
    *API_RESPONSE_MODEL_ALIASES,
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


# One directory for the reasoning condition, with no effort level in its name.
# A local llama.cpp template exposes a boolean thinking toggle and ignores the
# level it is handed, so a `reasoning-high/` path claimed a setting those runs
# never had. The level is a provider parameter, so it belongs in the record
# (`reasoning_effort` next to `reasoning_effort_applied`), where a reader can
# see whether the backend honoured it.
REASONING_DIR_NAME = "reasoning"


def reasoning_dir_name(reasoning_effort: str | None) -> str | None:
    """Path segment for reasoning runs ('reasoning'), None when off.

    Non-reasoning outputs keep their historical paths; reasoning outputs nest
    under this extra segment (before any prompt-side segment) so the two
    conditions never share a checkpoint file.

    Every effort level maps to the same segment, so one model/language has one
    reasoning condition on disk. `result_matches_run_mode` compares the stored
    effort and refuses to extend a file written under a different one, which is
    what keeps the shared directory honest.
    """
    if not reasoning_is_active(reasoning_effort):
        return None
    return REASONING_DIR_NAME


def is_reasoning_dir(name: str) -> bool:
    """True for a reasoning path segment, including the retired named form.

    Directories written before 19 Sep 2026 carried the effort in the name
    (`reasoning-high`). No response or judgment from that period survives, but
    scripts that walk the tree are also pointed at archives and at analysis
    outputs, so both spellings match here.
    """
    candidate = str(name or "").strip()
    return candidate == REASONING_DIR_NAME or candidate.startswith(
        REASONING_DIR_NAME + "-"
    )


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
    for aliases in (MODEL_ALIASES, API_RESPONSE_MODEL_ALIASES):
        if normalized in aliases:
            return normalized
        for alias, resolved in aliases.items():
            if normalized == resolved:
                return alias
    return normalized


def safe_model_dir_name(model: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", canonical_model_name(model))
    return safe.strip("._-") or "model"


def known_model_aliases() -> tuple[str, ...]:
    """Aliases supported by the local inference scripts."""
    return tuple(MODEL_ALIASES)


def known_response_model_aliases() -> tuple[str, ...]:
    """All canonical aliases whose response trees can be evaluated."""
    return tuple((*MODEL_ALIASES, *API_RESPONSE_MODEL_ALIASES))


def api_response_model_aliases() -> tuple[str, ...]:
    """Hosted response aliases supported by the API batch generator."""
    return tuple(API_RESPONSE_MODEL_ALIASES)


def is_api_response_model(model: str) -> bool:
    """Whether a short alias or wire id names a hosted response model."""
    return canonical_model_name(model) in API_RESPONSE_MODEL_ALIASES


def resolve_api_response_model_name(model: str) -> str:
    """Resolve an enabled hosted response alias to its provider wire id."""
    canonical = canonical_model_name(model)
    return API_RESPONSE_MODEL_ALIASES.get(canonical, model.strip())


def default_batch_response_models() -> tuple[str, ...]:
    """Response models a default batch generates for."""
    return DEFAULT_RESPONSE_MODELS


def default_batch_judged_response_models() -> tuple[str, ...]:
    """Response models a default judging run covers, hosted ones included."""
    return DEFAULT_JUDGED_RESPONSE_MODELS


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
