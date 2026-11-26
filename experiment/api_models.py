#!/usr/bin/env python3
"""Proprietary (Anthropic/OpenAI) judge models and their batch request shapes.

The local judges run on our own GPUs, so judging with them costs nothing but
time and the grid can be swept freely. An Anthropic or OpenAI judge is metered
per token, which changes two things:

  * every request goes through the provider's batch endpoint (half price, up to
    24h turnaround) rather than the synchronous loop in experiment/judge.py, and
  * the reasoning axis has to be pinned off explicitly, because these models
    reason by default and a reasoning judge is not comparable with the local
    ones (which run with enable_thinking=False).

This module owns the per-model knowledge for both: which wire id an alias maps
to, how that model's reasoning is switched off, and how a request/result is
shaped for its provider. experiment/api_judge.py owns the file and path logic
and calls in here for anything provider-specific.

Judge aliases live in this provider registry rather than the local-inference
``experiment.model_aliases.MODEL_ALIASES`` table. The two models also enabled for hosted
response generation are mirrored in
``experiment.model_aliases.API_RESPONSE_MODEL_ALIASES`` so response paths, judging, and
evaluation share their canonical names without sweeping them onto local GPUs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


ANTHROPIC_PROVIDER = "anthropic"
OPENAI_PROVIDER = "openai"
PROVIDERS = (ANTHROPIC_PROVIDER, OPENAI_PROVIDER)

# How a model's reasoning is switched off. The two providers disagree about
# what "off" even is, and within Anthropic it changed across model generations.
#
#   thinking_disabled  send thinking={"type": "disabled"} (Opus 5, Sonnet 5,
#                      the 4.6/4.7/4.8 family). A genuine off switch.
#   thinking_between_tools
#                      send thinking={"type": "between_tools"} (Sonnet 5.5,
#                      which returns a 400 for "disabled"). The model does no
#                      extended thinking; it only writes short progress notes
#                      between tool calls, and our requests carry no tools.
#                      Accepted at effort high or below, and no other field
#                      may sit inside the thinking object.
#   thinking_omitted   send no thinking parameter at all. Correct for models
#                      that predate adaptive thinking (Haiku 4.5 and older),
#                      where thinking is opt-in and omitting it means off.
#   effort_none        send reasoning={"effort": "none"} (OpenAI, gpt-5.1 and
#                      later). Verified to return 0 reasoning tokens.
#   effort_minimal     send reasoning={"effort": "minimal"} (OpenAI gpt-5.0,
#                      which has no "none"). Not truly off -- the model still
#                      spends a few reasoning tokens.
#   always_on          the model cannot be run without reasoning. Building a
#                      reasoning-off batch for one is refused.
THINKING_DISABLED = "thinking_disabled"
THINKING_BETWEEN_TOOLS = "thinking_between_tools"
THINKING_OMITTED = "thinking_omitted"
EFFORT_NONE = "effort_none"
EFFORT_MINIMAL = "effort_minimal"
ALWAYS_ON = "always_on"

# Batch discount both providers apply. Used only for the cost estimate.
BATCH_DISCOUNT = 0.5

# What one judge request costs in tokens, per provider. These are measured, not
# guessed, and they are not interchangeable: the same 3,282-character rubric
# prompt counted 895 input tokens at OpenAI and 1,955 at Anthropic. Two things
# differ -- the tokenizers, and where the JSON schema is billed. Anthropic
# renders output_config.format into the request (a flat ~664 tokens on our
# schema); OpenAI's strict json_schema does not show up in input_tokens.
#
#   chars_per_token   prompt characters per input token
#   overhead_tokens   flat per-request input tokens on top of the prompt
#   output_tokens     what one judgment actually costs to write
#
# Anthropic's numbers can be re-derived exactly and for free with
# messages.count_tokens; `estimate --calibrate` does that. OpenAI has no free
# counter, so its row stays a measured constant.
TOKEN_MODEL = {
    OPENAI_PROVIDER: {
        # Re-measured 17 Sep 2026 against one real probe per language, after
        # the rubric itself was translated. A translated rubric tokenizes less
        # efficiently than the English one, so the old 3.78 (set when every
        # language read an English rubric) now under-predicts input tokens by
        # 8-22% outside English:
        #
        #   english 3.69   spanish 3.49   french 3.48
        #   dutch   3.34   german  3.38   italian 3.10
        #
        # 3.40 sits inside the translated range. A single-language run should
        # pass --chars-per-token with its own row above; an English-only run
        # wants 3.69.
        "chars_per_token": 3.40,
        "overhead_tokens": 0,
        # Three real judgments came back at 106, 90 and 89 output tokens.
        # The six probes above came back at 85-115, so 95 still holds: the
        # Explanation is one sentence in every language.
        "output_tokens": 95,
    },
    ANTHROPIC_PROVIDER: {
        # Checked against three real batch requests on Dutch prompts, where
        # 2.63 under-predicted the billed input by ~4.6%; English tokenizes
        # more efficiently, so 2.55 sits between the two. Expect a few percent
        # either way per language, and use `estimate --calibrate` when the
        # number has to be right.
        #
        # NOT re-measured since the rubric was translated. Those three requests
        # put a Dutch prompt inside an English rubric, so this row now
        # under-predicts non-English input the same way the OpenAI row did.
        # `estimate --calibrate` re-derives it exactly and for free; run it per
        # language before costing a non-English Anthropic batch.
        "chars_per_token": 2.55,
        "overhead_tokens": 664,
        # Three real judgments came back at 191, 189 and 218 output tokens.
        "output_tokens": 200,
    },
}


@dataclass(frozen=True)
class ProprietaryJudge:
    """One API judge: its directory name, wire id, and reasoning-off recipe."""

    alias: str
    provider: str
    model_id: str
    reasoning_off: str
    # Standard (non-batch) list price per million tokens. None where we have no
    # published figure to hand; the estimator then reports tokens and no dollars
    # rather than inventing a number.
    list_input_per_mtok: float | None = None
    list_output_per_mtok: float | None = None
    accepts_temperature: bool = True
    note: str = ""

    @property
    def can_disable_reasoning(self) -> bool:
        return self.reasoning_off != ALWAYS_ON

    @property
    def batch_input_per_mtok(self) -> float | None:
        if self.list_input_per_mtok is None:
            return None
        return self.list_input_per_mtok * BATCH_DISCOUNT

    @property
    def batch_output_per_mtok(self) -> float | None:
        if self.list_output_per_mtok is None:
            return None
        return self.list_output_per_mtok * BATCH_DISCOUNT


PROPRIETARY_JUDGES: dict[str, ProprietaryJudge] = {
    # --- Anthropic -------------------------------------------------------
    "ClaudeOpus5": ProprietaryJudge(
        alias="ClaudeOpus5",
        provider=ANTHROPIC_PROVIDER,
        model_id="claude-opus-5",
        # Thinking is on by default on Opus 5 (it was off by default on 4.8),
        # so the disable has to be explicit. It is accepted at effort high and
        # below, and high is the default effort, so we never send effort.
        reasoning_off=THINKING_DISABLED,
        list_input_per_mtok=5.00,
        list_output_per_mtok=25.00,
        # Sampling parameters were removed on this generation: sending
        # temperature returns a 400.
        accepts_temperature=False,
        note="Default Anthropic judge.",
    ),
    "ClaudeSonnet5": ProprietaryJudge(
        alias="ClaudeSonnet5",
        provider=ANTHROPIC_PROVIDER,
        model_id="claude-sonnet-5",
        reasoning_off=THINKING_DISABLED,
        list_input_per_mtok=2.00,
        list_output_per_mtok=10.00,
        accepts_temperature=False,
        note="Cheaper Anthropic judge for pilot runs.",
    ),
    "ClaudeSonnet5.5": ProprietaryJudge(
        alias="ClaudeSonnet5.5",
        provider=ANTHROPIC_PROVIDER,
        model_id="claude-sonnet-5-5",
        # Successor to Sonnet 5 at the same token prices. "disabled" is a 400
        # here; between_tools is the off switch. Same tokenizer as Sonnet 5,
        # so the Anthropic TOKEN_MODEL row carries over.
        reasoning_off=THINKING_BETWEEN_TOOLS,
        list_input_per_mtok=2.00,
        list_output_per_mtok=10.00,
        # Non-default sampling values return a 400.
        accepts_temperature=False,
        note="Successor to ClaudeSonnet5.",
    ),
    "ClaudeHaiku5.5": ProprietaryJudge(
        alias="ClaudeHaiku5.5",
        provider=ANTHROPIC_PROVIDER,
        model_id="claude-haiku-5-5",
        # Added 24 Nov 2026. Adaptive thinking is on by default; "disabled" is
        # accepted at effort high or below, and the default effort is medium, so
        # the reasoning-off build sends no effort. Prices are for prompts up to
        # 100,000 tokens ($0.50 / $2.50 beyond); our prompts are far shorter.
        reasoning_off=THINKING_DISABLED,
        list_input_per_mtok=0.10,
        list_output_per_mtok=0.50,
        # Non-default sampling values return a 400.
        accepts_temperature=False,
        note="Smallest current Anthropic model.",
    ),
    "ClaudeHaiku4.5": ProprietaryJudge(
        alias="ClaudeHaiku4.5",
        provider=ANTHROPIC_PROVIDER,
        model_id="claude-haiku-4-5",
        # Predates adaptive thinking: no thinking parameter means no thinking.
        reasoning_off=THINKING_OMITTED,
        list_input_per_mtok=1.00,
        list_output_per_mtok=5.00,
        accepts_temperature=True,
        note="Cheapest Anthropic judge; use for smoke tests.",
    ),
    "ClaudeFable5.1": ProprietaryJudge(
        alias="ClaudeFable5.1",
        provider=ANTHROPIC_PROVIDER,
        model_id="claude-fable-5-1",
        # Thinking is always on and an explicit {"type": "disabled"} is a 400.
        # Listed so the refusal is a clear message instead of an API error.
        reasoning_off=ALWAYS_ON,
        list_input_per_mtok=10.00,
        list_output_per_mtok=50.00,
        accepts_temperature=False,
        note="Cannot judge with reasoning off -- thinking cannot be disabled.",
    ),
    # --- OpenAI ----------------------------------------------------------
    "GPT5.6-Sol": ProprietaryJudge(
        alias="GPT5.6-Sol",
        provider=OPENAI_PROVIDER,
        model_id="gpt-5.6-sol",
        reasoning_off=EFFORT_NONE,
        # Promotional pricing, held at least through 2026-11-21. It reverts to
        # an unpublished list price after that, so a quote built on these
        # numbers has an expiry date.
        list_input_per_mtok=4.00,
        list_output_per_mtok=20.00,
        accepts_temperature=True,
        note="Default OpenAI judge.",
    ),
    "GPT5.6-Luna": ProprietaryJudge(
        alias="GPT5.6-Luna",
        provider=OPENAI_PROVIDER,
        model_id="gpt-5.6-luna",
        reasoning_off=EFFORT_NONE,
        list_input_per_mtok=0.20,
        list_output_per_mtok=1.20,
        accepts_temperature=True,
    ),
    "GPT5.6-Terra": ProprietaryJudge(
        alias="GPT5.6-Terra",
        provider=OPENAI_PROVIDER,
        model_id="gpt-5.6-terra",
        reasoning_off=EFFORT_NONE,
        list_input_per_mtok=2.00,
        list_output_per_mtok=12.00,
        accepts_temperature=True,
    ),
    "GPT6.1-Terra": ProprietaryJudge(
        alias="GPT6.1-Terra",
        provider=OPENAI_PROVIDER,
        model_id="gpt-6.1-terra",
        # Released 26 Oct 2026; successor to gpt-5.6-terra. OpenAI's GPT-6
        # migration guide lists it among the models that accept "none"
        # (gpt-6.1-sol does not), and says to drop temperature only when
        # effort is not "none".
        reasoning_off=EFFORT_NONE,
        list_input_per_mtok=1.00,
        list_output_per_mtok=5.00,
        accepts_temperature=True,
        note="Successor to GPT5.6-Terra.",
    ),
    "GPT6-Luna": ProprietaryJudge(
        alias="GPT6-Luna",
        provider=OPENAI_PROVIDER,
        model_id="gpt-6-luna",
        # Added 24 Nov 2026; the smallest model of the GPT-6 family (no
        # gpt-6.1-luna exists). reasoning.effort takes none through max, default
        # medium. Temperature is sent at effort none as for gpt-6.1-terra; the
        # 24 Nov test batch checks that the API accepts it.
        reasoning_off=EFFORT_NONE,
        list_input_per_mtok=0.10,
        list_output_per_mtok=0.50,
        accepts_temperature=True,
        note="Smallest current OpenAI model.",
    ),
    "GPT6-Astra": ProprietaryJudge(
        alias="GPT6-Astra",
        provider=OPENAI_PROVIDER,
        model_id="gpt-6-astra",
        # reasoning.effort takes low, medium, high, xhigh and max. There is no
        # "none", so the reasoning-off grid is closed to this model and the
        # refusal belongs here rather than in a 400 from the API.
        reasoning_off=ALWAYS_ON,
        list_input_per_mtok=10.00,
        list_output_per_mtok=50.00,
        accepts_temperature=True,
        note="Cannot judge with reasoning off -- effort has no 'none' setting.",
    ),
    "GPT5.5": ProprietaryJudge(
        alias="GPT5.5",
        provider=OPENAI_PROVIDER,
        model_id="gpt-5.5",
        reasoning_off=EFFORT_NONE,
        accepts_temperature=True,
    ),
}

DEFAULT_ANTHROPIC_JUDGE = "ClaudeOpus5"
DEFAULT_OPENAI_JUDGE = "GPT5.6-Sol"
DEFAULT_PROPRIETARY_JUDGES = (DEFAULT_ANTHROPIC_JUDGE, DEFAULT_OPENAI_JUDGE)

_ALIAS_LOOKUP = {
    **{alias.lower(): alias for alias in PROPRIETARY_JUDGES},
    **{judge.model_id.lower(): alias for alias, judge in PROPRIETARY_JUDGES.items()},
    # Conveniences for the way people actually type these.
    "opus5": "ClaudeOpus5",
    "opus-5": "ClaudeOpus5",
    "sonnet5": "ClaudeSonnet5",
    "sonnet-5": "ClaudeSonnet5",
    "sonnet5.5": "ClaudeSonnet5.5",
    "sonnet-5.5": "ClaudeSonnet5.5",
    "haiku4.5": "ClaudeHaiku4.5",
    "haiku5.5": "ClaudeHaiku5.5",
    "haiku-5.5": "ClaudeHaiku5.5",
    "gpt6-luna": "GPT6-Luna",
    "luna": "GPT6-Luna",
    "gpt6.1-terra": "GPT6.1-Terra",
    "gpt5.6-sol": "GPT5.6-Sol",
    "gpt-5.6-sol": "GPT5.6-Sol",
    "sol": "GPT5.6-Sol",
    "gpt6-astra": "GPT6-Astra",
    "gpt-6-astra": "GPT6-Astra",
    "astra": "GPT6-Astra",
}


def is_proprietary_judge(model: str) -> bool:
    return str(model).strip().lower() in _ALIAS_LOOKUP


def resolve_proprietary_judge(model: str) -> ProprietaryJudge:
    """Look up a judge by alias, wire id, or common shorthand."""
    key = str(model).strip().lower()
    if key not in _ALIAS_LOOKUP:
        raise ValueError(
            f"Unknown proprietary judge {model!r}. Choose from: "
            f"{', '.join(PROPRIETARY_JUDGES)}."
        )
    return PROPRIETARY_JUDGES[_ALIAS_LOOKUP[key]]


def anthropic_thinking_off(judge: ProprietaryJudge) -> dict[str, str] | None:
    """The ``thinking`` value that switches an Anthropic model's reasoning off.

    None means the request carries no ``thinking`` field at all, which is the
    off state for models that predate adaptive thinking.
    """
    if judge.reasoning_off == THINKING_DISABLED:
        return {"type": "disabled"}
    if judge.reasoning_off == THINKING_BETWEEN_TOOLS:
        return {"type": "between_tools"}
    if judge.reasoning_off == THINKING_OMITTED:
        return None
    raise ValueError(
        f"{judge.alias} has no Anthropic reasoning-off recipe "
        f"(reasoning_off={judge.reasoning_off!r})."
    )


def proprietary_judge_help() -> str:
    rows = []
    for alias, judge in PROPRIETARY_JUDGES.items():
        suffix = f" ({judge.note})" if judge.note else ""
        rows.append(f"{alias}={judge.provider}:{judge.model_id}{suffix}")
    return "Known API judges: " + "; ".join(rows) + "."


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------


def build_request_body(
    judge: ProprietaryJudge,
    *,
    judge_input: str,
    schema: dict[str, Any],
    schema_name: str,
    max_output_tokens: int,
    temperature: float | None,
    reasoning_off: bool = True,
) -> dict[str, Any]:
    """The provider-native request body for one judgment.

    ``judge_input`` is the fully rendered rubric prompt from
    ``experiment.judge.build_judge_input``, in the language of the responses
    being judged, and is sent verbatim as a single user message. Nothing is
    hoisted into a system prompt or a cached prefix: the local judges see
    exactly this string, and a judge comparison is only worth anything if every
    judge reads the same words.
    """
    if reasoning_off and not judge.can_disable_reasoning:
        raise ValueError(
            f"{judge.alias} cannot run with reasoning off ({judge.note}). "
            "Pick another judge, or pass --allow-reasoning to accept that its "
            "judgments are not comparable with the reasoning-off grid."
        )

    if judge.provider == ANTHROPIC_PROVIDER:
        body: dict[str, Any] = {
            "model": judge.model_id,
            "max_tokens": max_output_tokens,
            "messages": [{"role": "user", "content": judge_input}],
            "output_config": {
                "format": {"type": "json_schema", "schema": schema},
            },
        }
        if reasoning_off:
            thinking = anthropic_thinking_off(judge)
            if thinking is not None:
                body["thinking"] = thinking
        if temperature is not None and judge.accepts_temperature:
            body["temperature"] = temperature
        return body

    if judge.provider == OPENAI_PROVIDER:
        body = {
            "model": judge.model_id,
            "input": judge_input,
            "max_output_tokens": max_output_tokens,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": schema_name,
                    "schema": schema,
                    "strict": True,
                }
            },
        }
        if reasoning_off:
            effort = "minimal" if judge.reasoning_off == EFFORT_MINIMAL else "none"
            body["reasoning"] = {"effort": effort}
        if temperature is not None and judge.accepts_temperature:
            body["temperature"] = temperature
        return body

    raise ValueError(f"Unsupported provider: {judge.provider!r}")


def build_batch_line(
    judge: ProprietaryJudge, custom_id: str, body: dict[str, Any]
) -> dict[str, Any]:
    """One line of the provider's batch input file.

    OpenAI uploads a JSONL of ``{custom_id, method, url, body}`` records.
    Anthropic takes its requests inline on the create call rather than as an
    upload, but we write the same one-request-per-line file for it so both
    providers leave a reviewable artifact on disk and `submit` has one format
    to read back.
    """
    if judge.provider == OPENAI_PROVIDER:
        return {
            "custom_id": custom_id,
            "method": "POST",
            "url": "/v1/responses",
            "body": body,
        }
    return {"custom_id": custom_id, "params": body}


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BatchResult:
    """One line of a provider results file, normalized across providers."""

    custom_id: str
    status: str            # "succeeded" | "errored" | "canceled" | "expired"
    text: str | None       # the model's JSON output, when it succeeded
    response_id: str | None
    usage: dict[str, Any] | None
    error: str | None


def _plain_usage(usage: Any) -> dict[str, Any] | None:
    if usage is None:
        return None
    if isinstance(usage, dict):
        return usage
    if hasattr(usage, "model_dump"):
        return usage.model_dump()
    return {"raw": str(usage)}


def parse_openai_result_line(line: dict[str, Any]) -> BatchResult:
    """Normalize one line of an OpenAI batch output (or error) file."""
    custom_id = str(line.get("custom_id") or "")
    error = line.get("error")
    response = line.get("response") or {}
    status_code = response.get("status_code")
    body = response.get("body") or {}

    if error:
        message = error.get("message") if isinstance(error, dict) else str(error)
        return BatchResult(custom_id, "errored", None, None, None, str(message))
    if status_code != 200:
        message = None
        if isinstance(body, dict):
            message = (body.get("error") or {}).get("message")
        return BatchResult(
            custom_id,
            "errored",
            None,
            body.get("id") if isinstance(body, dict) else None,
            None,
            str(message or f"HTTP {status_code}"),
        )

    status = str(body.get("status") or "")
    if status == "incomplete":
        reason = (body.get("incomplete_details") or {}).get("reason")
        return BatchResult(
            custom_id,
            "errored",
            None,
            body.get("id"),
            _plain_usage(body.get("usage")),
            f"Response incomplete (reason={reason}).",
        )

    text_chunks: list[str] = []
    for item in body.get("output") or []:
        for part in item.get("content") or []:
            if part.get("type") == "output_text" and part.get("text"):
                text_chunks.append(part["text"])
    text = "\n".join(text_chunks) if text_chunks else body.get("output_text")

    if not text:
        return BatchResult(
            custom_id,
            "errored",
            None,
            body.get("id"),
            _plain_usage(body.get("usage")),
            "Response contained no output text.",
        )
    return BatchResult(
        custom_id,
        "succeeded",
        text,
        body.get("id"),
        _plain_usage(body.get("usage")),
        None,
    )


def parse_anthropic_result_line(line: dict[str, Any]) -> BatchResult:
    """Normalize one line of an Anthropic batch results file."""
    custom_id = str(line.get("custom_id") or "")
    result = line.get("result") or {}
    result_type = str(result.get("type") or "")

    if result_type != "succeeded":
        error = result.get("error") or {}
        message = error.get("message") if isinstance(error, dict) else None
        if isinstance(error, dict) and not message:
            message = (error.get("error") or {}).get("message")
        return BatchResult(
            custom_id,
            result_type or "errored",
            None,
            None,
            None,
            str(message or result_type or "unknown batch failure"),
        )

    message = result.get("message") or {}
    stop_reason = message.get("stop_reason")
    usage = _plain_usage(message.get("usage"))

    if stop_reason == "refusal":
        details = message.get("stop_details") or {}
        return BatchResult(
            custom_id,
            "errored",
            None,
            message.get("id"),
            usage,
            f"Model refused (category={details.get('category')}).",
        )
    if stop_reason == "max_tokens":
        return BatchResult(
            custom_id,
            "errored",
            None,
            message.get("id"),
            usage,
            "Response hit max_tokens before completing the JSON object.",
        )

    text_chunks = [
        block["text"]
        for block in message.get("content") or []
        if block.get("type") == "text" and block.get("text")
    ]
    if not text_chunks:
        return BatchResult(
            custom_id,
            "errored",
            None,
            message.get("id"),
            usage,
            "Message contained no text block.",
        )
    return BatchResult(
        custom_id,
        "succeeded",
        "\n".join(text_chunks),
        message.get("id"),
        usage,
        None,
    )


def parse_result_line(provider: str, line: dict[str, Any]) -> BatchResult:
    if provider == OPENAI_PROVIDER:
        return parse_openai_result_line(line)
    if provider == ANTHROPIC_PROVIDER:
        return parse_anthropic_result_line(line)
    raise ValueError(f"Unsupported provider: {provider!r}")


def detect_result_provider(line: dict[str, Any]) -> str:
    """Infer which provider wrote a results file from one of its lines.

    Anthropic wraps each result in ``result``; OpenAI wraps it in ``response``.
    Used so `ingest` can accept a file the user downloaded without making them
    also say where it came from.
    """
    if "result" in line:
        return ANTHROPIC_PROVIDER
    if "response" in line or "error" in line:
        return OPENAI_PROVIDER
    raise ValueError(
        "Cannot tell which provider wrote this results file: no 'result' "
        "(Anthropic) or 'response' (OpenAI) key. Pass --provider explicitly."
    )


def usage_token_counts(
    provider: str, usage: dict[str, Any] | None
) -> tuple[int, int]:
    """(input_tokens, output_tokens) from a normalized usage dict."""
    if not usage:
        return (0, 0)
    if provider == ANTHROPIC_PROVIDER:
        return (
            int(usage.get("input_tokens") or 0)
            + int(usage.get("cache_read_input_tokens") or 0)
            + int(usage.get("cache_creation_input_tokens") or 0),
            int(usage.get("output_tokens") or 0),
        )
    return (
        int(usage.get("input_tokens") or 0),
        int(usage.get("output_tokens") or 0),
    )
