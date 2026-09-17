"""Audited, record-specific repairs; no model or API dependencies.

The manifest records reviewed language overrides, deferred loop cases, and
larger output budgets for confirmed cutoffs. Unlisted records keep defaults.
"""
from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parent
MANIFEST = WORKSPACE / "MW_Batch_Runs" / "data_repairs.json"


@lru_cache(maxsize=1)
def repair_manifest() -> dict:
    if not MANIFEST.exists():
        return {}
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def relative_output(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(WORKSPACE))
    except ValueError:
        return ""  # Custom outputs outside the corpus do not inherit repairs.


def prompt_language_override(text: str, target_language: str | None) -> str | None:
    for item in repair_manifest().get("prompt_language_overrides", []):
        if item["source_text"] == text and item["target_language"] == target_language:
            return item["source_language"]
    return None


def deferred_response_keys(path: Path) -> set[str]:
    return set(repair_manifest().get("deferred_response_keys", {}).get(relative_output(path), []))


def repair_record_keys(path: Path, task: str) -> set[str]:
    section = "response_targets" if task == "generate" else "judgment_targets"
    return set(repair_manifest().get(section, {}).get(relative_output(path), []))


def output_allowance(path: Path, key: str, default: int) -> int:
    overrides = repair_manifest().get("output_allowances", {}).get(relative_output(path), {})
    return max(default, int(overrides.get(key, default)))


def context_allowance(path: Path, default: int, pending_keys: set[str] | None = None) -> int:
    overrides = repair_manifest().get("output_allowances", {}).get(relative_output(path), {})
    values = [int(v) for k, v in overrides.items() if pending_keys is None or k in pending_keys]
    if not values:
        return default
    # Keep input space as well as the full output allowance.
    required = max(values) + 4096
    return max(default, 1 << (required - 1).bit_length())


def spec_for_output(path: str, python_bin: str | None = None):
    from MWBatchSpec import RunSpec, DEFAULT_PYTHON_BIN
    parts = Path(path).parts
    task = "generate" if parts[0].endswith("_Responses") else "judge"
    prompt_set = parts[0].split("_")[0]
    # A cross-judged root is <set>_Judgments_<rubric>Rubric; a matched one has
    # no suffix and its rubric is the set's own.
    rubric_suffix = parts[0].split("_Judgments_", 1)
    rubric = (
        rubric_suffix[1].removesuffix("Rubric") if len(rubric_suffix) == 2 else "match"
    )
    judge = None if task == "generate" else parts[2]
    rest = list(parts[2:] if task == "generate" else parts[3:])
    language = rest.pop(0)
    reasoning = rest.pop(0).removeprefix("reasoning-") if rest[0].startswith("reasoning-") else "none"
    side = rest.pop(0) if len(rest) == 2 else "system"
    name = rest[0]
    demographic = name.split("_Demographic_", 1)[1].removesuffix(".json") if "_Demographic_" in name else "none"
    spec = RunSpec(task=task, model=parts[1], judge_model=judge, language=language,
                   reasoning=reasoning, prompt_side=side, demographic=demographic,
                   prompt_set=prompt_set, judge_rubric=rubric,
                   python_bin=python_bin or DEFAULT_PYTHON_BIN,
                   extra_args=("--repair-only",))
    if spec.output_path(WORKSPACE) != WORKSPACE / path:
        raise ValueError(f"Invalid repair output path: {path}")
    return spec


def judgment_matches_source(judgment: dict, source: dict | None, final_text: str | None = None) -> bool:
    if source is None or source.get("response_status") != "completed":
        return False
    expected_text = source.get("response_text") if final_text is None else final_text
    return (
        judgment.get("source_response_text") == expected_text
        and judgment.get("source_response_id") == source.get("response_id")
        and judgment.get("source_response_status") == source.get("response_status")
        and judgment.get("prompt") == source.get("prompt")
        and judgment.get("prompt_translation_key") == source.get("prompt_translation_key")
    )
