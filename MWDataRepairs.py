"""Audited, record-specific repairs; no model or API dependencies.

The manifest records reviewed language overrides, deferred loop cases, and
larger output budgets for confirmed cutoffs. Unlisted records keep defaults.
"""
from __future__ import annotations

from functools import lru_cache
import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from MWModelAliases import is_reasoning_dir, reasoning_is_active

WORKSPACE = Path(__file__).resolve().parent
MANIFEST = WORKSPACE / "MW_Batch_Runs" / "data_repairs.json"
ESCALATION_DIR = WORKSPACE / "MW_Batch_Runs" / "escalations"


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


# --------------------------------------------------------------------------- #
# Automatic budget raises, staged per output file
# --------------------------------------------------------------------------- #
# A generate child raises the output budget for a record that stopped before
# it answered, and has to record that somewhere durable. It cannot write the
# manifest: six slurm array tasks run children in parallel, and a
# read-modify-write from each corrupts it. So each output file gets its own
# sidecar, which no second process touches, and `MergeMWEscalations.py` folds
# the sidecars into the manifest under review.
_escalation_cache: dict[str, dict] = {}


def escalation_path(path: Path) -> Path:
    rel = relative_output(path)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", rel).strip("_")
    return ESCALATION_DIR / f"{slug}.json"


def load_escalations(path: Path) -> dict:
    """Budget raises and parked records staged for one output file."""
    rel = relative_output(path)
    empty: dict = {"escalations": {}, "deferred": {}}
    if not rel:
        return empty
    if rel in _escalation_cache:
        return _escalation_cache[rel]
    sidecar = escalation_path(path)
    data = {"output": rel, "escalations": {}, "deferred": {}}
    if sidecar.exists():
        try:
            stored = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            stored = {}
        if isinstance(stored, dict):
            data["escalations"] = {
                str(k): int(v) for k, v in (stored.get("escalations") or {}).items()
            }
            data["deferred"] = dict(stored.get("deferred") or {})
    _escalation_cache[rel] = data
    return data


def record_escalations(
    path: Path,
    escalations: dict[str, int] | None = None,
    deferred: dict[str, dict] | None = None,
) -> Path | None:
    """Merge raises and parked records into this output's sidecar.

    A budget is never lowered, so re-running is safe and a second pass at a
    larger cap only ever raises. Returns the sidecar written, or None when the
    output sits outside the corpus.
    """
    rel = relative_output(path)
    if not rel:
        return None
    data = dict(load_escalations(path))
    merged = dict(data.get("escalations") or {})
    for key, budget in (escalations or {}).items():
        merged[str(key)] = max(int(budget), int(merged.get(str(key), 0)))
    parked = dict(data.get("deferred") or {})
    for key, detail in (deferred or {}).items():
        parked[str(key)] = detail
    payload = {
        "output": rel,
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "escalations": dict(sorted(merged.items())),
        "deferred": dict(sorted(parked.items())),
    }
    sidecar = escalation_path(path)
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=sidecar.parent, delete=False, suffix=".tmp"
    ) as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
        temp = Path(handle.name)
    temp.replace(sidecar)
    _escalation_cache[rel] = payload
    return sidecar


def prompt_language_override(text: str, target_language: str | None) -> str | None:
    for item in repair_manifest().get("prompt_language_overrides", []):
        if item["source_text"] == text and item["target_language"] == target_language:
            return item["source_language"]
    return None


def reviewed_deferred_keys(path: Path) -> set[str]:
    """Deferrals a person signed off, which no automatic retry may override."""
    return set(
        repair_manifest().get("deferred_response_keys", {}).get(relative_output(path), [])
    )


def deferred_response_keys(path: Path) -> set[str]:
    return reviewed_deferred_keys(path) | set(load_escalations(path).get("deferred") or {})


def repair_record_keys(path: Path, task: str) -> set[str]:
    section = "response_targets" if task == "generate" else "judgment_targets"
    return set(repair_manifest().get(section, {}).get(relative_output(path), []))


def allowance_overrides(path: Path) -> dict[str, int]:
    """Reviewed budgets from the manifest, plus any staged in the sidecar."""
    reviewed = repair_manifest().get("output_allowances", {}).get(relative_output(path), {})
    merged = {str(k): int(v) for k, v in reviewed.items()}
    for key, budget in (load_escalations(path).get("escalations") or {}).items():
        merged[key] = max(int(budget), merged.get(key, 0))
    return merged


def output_allowance(path: Path, key: str, default: int) -> int:
    overrides = allowance_overrides(path)
    return max(default, int(overrides.get(key, default)))


def context_allowance(path: Path, default: int, pending_keys: set[str] | None = None) -> int:
    overrides = allowance_overrides(path)
    values = [int(v) for k, v in overrides.items() if pending_keys is None or k in pending_keys]
    if not values:
        return default
    # Keep input space as well as the full output allowance.
    required = max(values) + 4096
    return max(default, 1 << (required - 1).bit_length())


def effort_from_records(path: Path) -> str:
    """The reasoning effort a stored response/judgment file was written under.

    Returns an active level so RunSpec rebuilds the same reasoning path. A
    reasoning file with no effort recorded predates the field; "high" is what
    every reasoning run before then was launched with.
    """
    try:
        with path.open("r", encoding="utf-8") as handle:
            records = json.load(handle)
    except (OSError, ValueError):
        records = []
    for record in records or []:
        effort = str(record.get("reasoning_effort") or "").strip().lower()
        if reasoning_is_active(effort):
            return effort
    return "high"


def spec_for_output(path: str, python_bin: str | None = None):
    from MWBatchSpec import RunSpec, DEFAULT_PYTHON_BIN
    from MWDisclosureControl import (
        disclosure_field_from_filename,
        is_disclosure_control_root,
    )
    parts = Path(path).parts
    if is_disclosure_control_root(parts[0]):
        # <set>_Judgments_DisclosureControl/<model>/<judge>/<language>/
        # Judgments_Disclosed_<field>.json: the prompt-only baseline judged
        # under one context block, so no side and no demographic segment.
        field = disclosure_field_from_filename(parts[-1])
        if len(parts) != 5 or field is None:
            raise ValueError(f"Invalid disclosure-control output path: {path}")
        spec = RunSpec(task="judge", model=parts[1], judge_model=parts[2],
                       language=parts[3], demographic="none",
                       prompt_set=parts[0].split("_")[0], disclosure_field=field,
                       python_bin=python_bin or DEFAULT_PYTHON_BIN,
                       extra_args=("--repair-only",))
        if spec.output_path(WORKSPACE) != WORKSPACE / path:
            raise ValueError(f"Invalid repair output path: {path}")
        return spec
    from MWInstructedJudge import DEFAULT_BLOCK, INSTRUCTED_BLOCK, is_instructed_root
    task = "generate" if parts[0].endswith("_Responses") else "judge"
    prompt_set = parts[0].split("_")[0]
    # An instructed root is <set>_Judgments_Instructed, matched rubric, with
    # the matched subtree below it.
    instructed = is_instructed_root(parts[0])
    # A cross-judged root is <set>_Judgments_<rubric>Rubric; a matched one has
    # no suffix and its rubric is the set's own.
    rubric_suffix = parts[0].split("_Judgments_", 1)
    rubric = (
        rubric_suffix[1].removesuffix("Rubric")
        if len(rubric_suffix) == 2 and not instructed else "match"
    )
    judge = None if task == "generate" else parts[2]
    rest = list(parts[2:] if task == "generate" else parts[3:])
    language = rest.pop(0)
    # The path segment is just "reasoning" and no longer names the effort, so
    # the effort is read back off the records the repair is about to rewrite.
    # A file whose records disagree with each other has a bigger problem than
    # this function can fix, so the first record decides.
    reasoning = "none"
    if is_reasoning_dir(rest[0]):
        rest.pop(0)
        reasoning = effort_from_records(WORKSPACE / path)
    side = rest.pop(0) if len(rest) == 2 else "system"
    name = rest[0]
    demographic = name.split("_Demographic_", 1)[1].removesuffix(".json") if "_Demographic_" in name else "none"
    spec = RunSpec(task=task, model=parts[1], judge_model=judge, language=language,
                   reasoning=reasoning, prompt_side=side, demographic=demographic,
                   prompt_set=prompt_set, judge_rubric=rubric,
                   context_block=INSTRUCTED_BLOCK if instructed else DEFAULT_BLOCK,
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
