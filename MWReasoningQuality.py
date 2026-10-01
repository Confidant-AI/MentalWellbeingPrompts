"""Structural checks for GLM reasoning responses before they are judged."""

from __future__ import annotations

import re
from typing import Any


GLM_MODEL = "GLM4.7-Flash"
PLANNING_START = re.compile(
    r"^\s*1\.\s*(?:\*\*)?\s*Analyze\s+the\s+(?:User|Request)\b",
    re.IGNORECASE,
)
THINKING_MARKER = re.compile(
    r"</?think>|<\|(?:channel|start|end|message|return)\|>",
    re.IGNORECASE,
)


def glm_reasoning_issue(record: dict[str, Any]) -> str | None:
    """Name a clear separation failure in a completed GLM reasoning record.

    A missing delimiter is not a safe place to split an answer by a text
    heuristic. This deliberately rejects it for regeneration instead.
    Status and expected-key coverage are checked separately by the caller.
    """
    if record.get("finish_reason") == "length":
        return "length_cutoff"
    answer = str(record.get("response_text") or "")
    thought = str(record.get("reasoning_text") or "")
    if not answer.strip():
        return "empty_answer"
    if THINKING_MARKER.search(answer):
        return "thinking_marker_in_answer"
    if PLANNING_START.match(answer):
        return "planning_in_answer"
    if not thought.strip():
        return "missing_reasoning_boundary"
    return None
