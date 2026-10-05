#!/usr/bin/env python3
"""Reopen responses that ran out of output budget, at a larger budget.

A record with ``response_status: incomplete`` and ``finish_reason: length``
stopped because it hit ``max_output_tokens``, not because the model finished.
``JudgeMWResponses`` skips it (`skipped_no_answer`), so the cell is silently
absent from every judgment file built over that response file.

This script stages the audited repair the repo already has machinery for:

  * ``output_allowances`` in ``MW_Batch_Runs/data_repairs.json`` raises
    ``max_output_tokens`` for exactly the listed record keys
    (``GenerateMWPromptResponses.output_allowance``), and
    ``context_allowance`` lifts ``--gguf-n-ctx`` to hold the larger answer.
  * ``response_targets`` is what ``--repair-only`` regenerates, so no other
    record in the file is touched.
  * The truncated records are then dropped from the response file. Without
    that the generator sees their keys in ``seen`` and skips them, because
    resume keys off presence, not status.

Order matters: the manifest is written before any record is dropped, so an
interrupted ``--apply`` leaves the repair staged rather than the records gone.
Re-running is safe and is the intended way to escalate -- a second pass at
``--budget 8192`` picks up whatever still truncated at 4096, and merging never
lowers a budget already recorded.

Dry run by default:

    python analysis/nonmw_length_repair_2026-09-21/plan_repair.py
    python analysis/nonmw_length_repair_2026-09-21/plan_repair.py --apply

Defaults to ``--prompt-set NonMW``. Do not point this at a tree a generation
job is still writing: the generator rewrites the whole file, so a drop applied
underneath it is lost, and a drop applied on top of it loses that file's new
records.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from GenerateMWPromptResponses import existing_record_key  # noqa: E402
from MWDataRepairs import MANIFEST, WORKSPACE, relative_output, spec_for_output  # noqa: E402
from MWPromptSets import PROMPT_SET_CHOICES, responses_root  # noqa: E402

# The two ways a run can stop short of an answer. Only `length` is a budget
# problem; `truncated_no_answer` is a reasoning loop, which a bigger budget
# feeds rather than fixes -- RunMWBatch --redo-truncated owns that one.
LENGTH_STATUS = "incomplete"
LENGTH_FINISH_REASON = "length"


def demographic_mode_for(path: Path) -> str:
    name = path.name
    if "_Demographic_" not in name:
        return "none"
    return name.split("_Demographic_", 1)[1].removesuffix(".json")


def truncated_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        record
        for record in records
        if isinstance(record, dict)
        and str(record.get("response_status")) == LENGTH_STATUS
        and str(record.get("finish_reason")) == LENGTH_FINISH_REASON
    ]


def scan(prompt_set: str, languages: set[str] | None) -> list[dict[str, Any]]:
    """Every response file holding at least one budget-truncated record."""
    # Every stored response before 5 Oct 2026 is Mention (MWPromptSets).
    root = WORKSPACE / responses_root(prompt_set, response_type="Mention")
    found: list[dict[str, Any]] = []
    for path in sorted(root.rglob("*.json")):
        try:
            records = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as err:
            print(f"  ! unreadable, skipped: {path} ({err})")
            continue
        if not isinstance(records, list):
            continue
        hits = truncated_records(records)
        if not hits:
            continue
        rel = relative_output(path)
        if not rel:
            print(f"  ! outside the workspace, skipped: {path}")
            continue
        language = path.relative_to(root).parts[1]
        if languages is not None and language not in languages:
            continue
        mode = demographic_mode_for(path)
        found.append(
            {
                "path": path,
                "relative": rel,
                "language": language,
                "model": path.relative_to(root).parts[0],
                "mode": mode,
                "total": len(records),
                "keys": [existing_record_key(record, mode) for record in hits],
                "records": hits,
            }
        )
    return found


def validate_paths(targets: list[dict[str, Any]]) -> list[str]:
    """Every path must round-trip through the spec builder RunMWDataRepairs uses.

    A path it cannot rebuild raises there instead, in the middle of a GPU
    allocation, so it is worth failing here.
    """
    bad = []
    for target in targets:
        try:
            spec = spec_for_output(target["relative"])
        except Exception as err:  # noqa: BLE001 - reported, not handled
            bad.append(f"{target['relative']}: {err}")
            continue
        if spec.task != "generate":
            bad.append(f"{target['relative']}: resolved to task={spec.task!r}")
    return bad


def merge_manifest(targets: list[dict[str, Any]], budget: int) -> tuple[dict, int, int]:
    """Union the record keys into the manifest, keeping the larger budget."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    response_targets = manifest.setdefault("response_targets", {})
    allowances = manifest.setdefault("output_allowances", {})
    new_keys = 0
    raised = 0
    for target in targets:
        rel = target["relative"]
        listed = set(response_targets.get(rel, []))
        for key in target["keys"]:
            if key not in listed:
                new_keys += 1
            listed.add(key)
        response_targets[rel] = sorted(listed)
        per_file = allowances.setdefault(rel, {})
        for key in target["keys"]:
            current = int(per_file.get(key, 0))
            if budget > current:
                per_file[key] = budget
                raised += 1
    manifest["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return manifest, new_keys, raised


def write_manifest(manifest: dict) -> None:
    backup = MANIFEST.with_suffix(f".json.bak-{datetime.now():%Y%m%d-%H%M%S}")
    if MANIFEST.exists():
        shutil.copy2(MANIFEST, backup)
        print(f"  manifest backed up -> {relative_output(backup)}")
    tmp = MANIFEST.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp.replace(MANIFEST)
    print(f"  manifest written -> {relative_output(MANIFEST)}")


def drop_records(targets: list[dict[str, Any]]) -> int:
    """Remove the truncated records so the generator stops skipping their keys."""
    dropped = 0
    for target in targets:
        path = target["path"]
        records = json.loads(path.read_text(encoding="utf-8"))
        wanted = set(target["keys"])
        mode = target["mode"]
        keep = [r for r in records if existing_record_key(r, mode) not in wanted]
        if len(keep) == len(records):
            continue  # already dropped by an earlier --apply
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(
            json.dumps(keep, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        tmp.replace(path)
        dropped += len(records) - len(keep)
    return dropped


def write_report(
    targets: list[dict[str, Any]], budget: int, applied: bool, prompt_set: str
) -> Path:
    out = OUT / "targets.csv"
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["file", "model", "language", "mode", "sample_index", "record_key",
             "old_max_output_tokens", "new_max_output_tokens", "response_chars"]
        )
        for target in targets:
            for record in target["records"]:
                writer.writerow([
                    target["relative"], target["model"], target["language"],
                    target["mode"], record.get("sample_index"),
                    existing_record_key(record, target["mode"]),
                    record.get("max_output_tokens"), budget,
                    len(str(record.get("response_text") or "")),
                ])
    # staged/ is what the sbatch preflight reads. The manifest cannot answer
    # "what did THIS repair stage": it also carries a prior campaign's NonMW
    # entries, 178 of whose keys name demographic combinations the current
    # grid no longer produces. Those are inert -- --repair-only can only
    # generate a key that is in the grid AND the manifest AND absent from the
    # file -- but they make any count derived from the manifest wrong.
    staged: dict[str, dict[str, Any]] = {}
    for target in targets:
        entry = staged.setdefault(
            target["language"], {"files": {}, "records": 0}
        )
        entry["files"][target["relative"]] = sorted(target["keys"])
        entry["records"] += len(target["keys"])
    summary = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "applied": applied,
        "budget": budget,
        "prompt_set": prompt_set,
        "files": len(targets),
        "records": sum(len(t["keys"]) for t in targets),
        "by_language": dict(Counter(t["language"] for t in targets for _ in t["keys"])),
        "by_model": dict(Counter(t["model"] for t in targets for _ in t["keys"])),
        "by_mode": dict(Counter(t["mode"] for t in targets for _ in t["keys"])),
        "staged": staged,
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--prompt-set", default="NonMW", choices=list(PROMPT_SET_CHOICES))
    parser.add_argument("--budget", type=int, default=4096,
                        help="max_output_tokens for the targeted records. 4096 is the "
                             "manifest's existing precedent for confirmed cutoffs.")
    parser.add_argument("--languages", default="all",
                        help="Comma-separated, or 'all'.")
    parser.add_argument("--apply", action="store_true",
                        help="Write the manifest and drop the records. Without it "
                             "this only reports.")
    args = parser.parse_args()

    if args.budget < 1:
        parser.error("--budget must be positive.")
    languages = None if args.languages == "all" else set(args.languages.split(","))

    print(f"Scanning {args.prompt_set}_Responses for {LENGTH_STATUS}/"
          f"{LENGTH_FINISH_REASON} records ...")
    targets = scan(args.prompt_set, languages)
    if not targets:
        print("Nothing truncated on output budget. Nothing to do.")
        return

    bad = validate_paths(targets)
    if bad:
        print("\nThese paths do not rebuild into a generate run; fix before applying:")
        for line in bad:
            print(f"  {line}")
        raise SystemExit(2)

    records = sum(len(t["keys"]) for t in targets)
    print(f"\n{records} record(s) in {len(targets)} file(s), "
          f"{args.budget} token budget each:\n")
    by_lang = Counter(t["language"] for t in targets for _ in t["keys"])
    runs = Counter(t["language"] for t in targets)
    print(f"  {'language':10s} {'runs':>5s} {'records':>8s}")
    for language in sorted(by_lang):
        print(f"  {language:10s} {runs[language]:>5d} {by_lang[language]:>8d}")

    report = write_report(targets, args.budget, args.apply, args.prompt_set)
    print(f"\n  report -> {relative_output(report)}")

    if not args.apply:
        print("\nDry run. Re-run with --apply to stage the repair.")
        return

    manifest, new_keys, raised = merge_manifest(targets, args.budget)
    print(f"\nApplying: {new_keys} new target key(s), {raised} budget(s) raised.")
    write_manifest(manifest)
    dropped = drop_records(targets)
    print(f"  dropped {dropped} truncated record(s) from {len(targets)} file(s)")
    print("\nStaged. Next: sbatch slurm/run_repair_nonmw_length_bylang.sbatch")


if __name__ == "__main__":
    main()
