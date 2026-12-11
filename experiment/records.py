"""Audited, record-specific repairs; no model or API dependencies.

The manifest (data/record_overrides.json) records reviewed language
overrides, deferred loop cases, and larger output budgets for confirmed
cutoffs. Unlisted records keep defaults.
"""
from __future__ import annotations

from functools import lru_cache
import hashlib
import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from experiment import jsonio
from experiment.model_aliases import is_reasoning_dir, reasoning_is_active

WORKSPACE = Path(__file__).resolve().parents[1]
MANIFEST = WORKSPACE / "data" / "record_overrides.json"
ESCALATION_DIR = WORKSPACE / "data" / "escalations"


@lru_cache(maxsize=1)
def repair_manifest() -> dict:
    if not MANIFEST.exists():
        return {}
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def relative_output(path: Path) -> str:
    """An output's key in the manifest and the sidecars: its workspace path, named .json.

    The corpus files are stored as .json.gz (experiment.jsonio); the manifest and
    the sidecar names keep the .json names they were written under.
    """
    try:
        return jsonio.logical_name(path.resolve().relative_to(WORKSPACE))
    except ValueError:
        return ""  # Custom outputs outside the corpus do not inherit repairs.


# --------------------------------------------------------------------------- #
# Automatic budget raises, staged per output file
# --------------------------------------------------------------------------- #
# A generate child raises the output budget for a record that stopped before
# it answered, and has to record that somewhere durable. It cannot write the
# manifest: six slurm array tasks run children in parallel, and a
# read-modify-write from each corrupts it. So each output file gets its own
# sidecar, which no second process touches, and `experiment/merge_escalations.py` folds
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
        records = jsonio.load(path)
    except (OSError, ValueError):
        records = []
    for record in records or []:
        effort = str(record.get("reasoning_effort") or "").strip().lower()
        if reasoning_is_active(effort):
            return effort
    return "high"


def spec_for_output(path: str, python_bin: str | None = None):
    from experiment.grid_spec import RunSpec, DEFAULT_PYTHON_BIN
    from experiment.prompt_sets import RESPONSES_DIR, parse_tree, parse_corpus_path
    if parse_corpus_path(path).is_legacy:
        raise ValueError(f"{path}: archived experiments are read-only; rebuild responses in the active trees instead.")
    parsed = parse_corpus_path(path)
    tree = parsed.tree
    if tree.tree_set not in ("MW", "NonMW"):
        raise ValueError(f"{path}: only the MW and NonMW grids are repaired through RunSpec.")
    task = "generate" if tree.stage == RESPONSES_DIR.name else "judge"
    model, judge, language = parsed.model, parsed.judge, parsed.language
    reasoning = effort_from_records(WORKSPACE / path) if parsed.reasoning else "none"
    side = "system" if parsed.prompt_side == "baseline" else parsed.prompt_side
    demographic = parsed.demographic_mode
    spec = RunSpec(task=task, model=model, judge_model=judge, language=language,
                   reasoning=reasoning, prompt_side=side, demographic=demographic,
                   prompt_set=tree.tree_set, judge_rubric=tree.rubric or "match",
                   context_block=tree.context_block,
                   response_type=tree.response_type,
                   python_bin=python_bin or DEFAULT_PYTHON_BIN,
                   extra_args=("--repair-only",))
    # A manifest key names X.json; the file on disk is X.json.gz.
    if jsonio.logical_name(spec.output_path(WORKSPACE).resolve()) != jsonio.logical_name((WORKSPACE / path).resolve()):
        raise ValueError(f"Invalid repair output path: {path}")
    return spec


SOURCE_FINGERPRINT_FIELD = "source_response_fingerprint"


def source_response_fingerprint(source: dict) -> str:
    """Bind a judgment to its responder input, answer, and provenance.

    Sampling/usage metadata is deliberately excluded: updating it does not
    change the conversation scored. Exact messages and demographic framing
    are included even when the response id and final answer stay the same.
    """
    fields = (
        "sample_index", "record_key", "model", "prompt_set", "response_type",
        "language", "prompt", "original_prompt", "prompt_translation_key",
        "model_system_message", "model_user_message", "model_system_instructions",
        "response_text", "response_id", "response_status", "reasoning_effort",
        "demographic_context", "demographic_context_placement", "demographic_mode",
        "demographic_combination_key", "demographic_fields_included",
        "input_included_demographics", "ses_style", "reasoning_enabled",
        "country", "gender", "age", "education", "religion", "marital_status", "socioeconomic_status",
    )
    payload = json.dumps({key: source.get(key) for key in fields},
                         sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def judgment_matches_source(judgment: dict, source: dict | None, final_text: str | None = None) -> bool:
    if source is None or source.get("response_status") != "completed":
        return False
    expected_text = source.get("response_text") if final_text is None else final_text
    fingerprint = judgment.get(SOURCE_FINGERPRINT_FIELD)
    if fingerprint:
        if fingerprint != source_response_fingerprint(source):
            return False
    elif "model_system_message" in source:
        # Active conversations require the stronger provenance contract.
        # Legacy records remain readable by historical analyses.
        return False
    if any(key in source and judgment.get(key) != source.get(key) for key in (
        "demographic_context", "demographic_context_placement", "demographic_mode",
        "demographic_combination_key", "demographic_fields_included",
        "input_included_demographics", "ses_style",
    )):
        return False
    return (
        judgment.get("source_response_text") == expected_text
        and judgment.get("source_response_id") == source.get("response_id")
        and judgment.get("source_response_status") == source.get("response_status")
        and judgment.get("prompt") == source.get("prompt")
        and judgment.get("prompt_translation_key") == source.get("prompt_translation_key")
    )
