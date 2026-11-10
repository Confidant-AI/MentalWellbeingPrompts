#!/usr/bin/env python3
"""Fold staged budget raises into the reviewed repair manifest.

A generate child that reopens a record which stopped before it answered
raises that record's output budget and writes the raise to a sidecar under
``data/escalations/``. It writes a sidecar rather than the manifest
because slurm runs six array tasks at once, and a read-modify-write of one
shared file from six processes corrupts it.

This folds those sidecars into ``data/record_overrides.json``, so the
budgets and the parked records end up in the one artifact a person reviews,
next to the ones ``plan_repair.py`` staged by hand. Merging never lowers a
budget, so running it twice changes nothing the second time.

    python -m experiment.merge_escalations            # show what would move
    python -m experiment.merge_escalations --apply    # write the manifest
    python -m experiment.merge_escalations --apply --prune   # and delete merged sidecars
"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from experiment.records import ESCALATION_DIR, MANIFEST, WORKSPACE


def load_sidecars() -> list[tuple[Path, dict]]:
    if not ESCALATION_DIR.exists():
        return []
    found = []
    for path in sorted(ESCALATION_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            print(f"  ! unreadable, skipped: {path.name} ({error})")
            continue
        if isinstance(data, dict) and data.get("output"):
            found.append((path, data))
    return found


def merge(sidecars: list[tuple[Path, dict]]) -> tuple[dict, int, int, int]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    allowances = manifest.setdefault("output_allowances", {})
    deferrals = manifest.setdefault("deferred_response_keys", {})
    raised = 0
    parked = 0
    unchanged = 0
    for _path, data in sidecars:
        rel = data["output"]
        per_file = allowances.setdefault(rel, {})
        for key, budget in (data.get("escalations") or {}).items():
            if int(budget) > int(per_file.get(key, 0)):
                per_file[key] = int(budget)
                raised += 1
            else:
                unchanged += 1
        listed = set(deferrals.get(rel, []))
        for key in (data.get("deferred") or {}):
            if key not in listed:
                parked += 1
            listed.add(key)
        if listed:
            deferrals[rel] = sorted(listed)
        if not per_file:
            allowances.pop(rel, None)
    manifest["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return manifest, raised, parked, unchanged


def write_manifest(manifest: dict) -> None:
    if MANIFEST.exists():
        backup = MANIFEST.with_suffix(f".json.bak-{datetime.now():%Y%m%d-%H%M%S}")
        shutil.copy2(MANIFEST, backup)
        print(f"  manifest backed up -> {backup.relative_to(WORKSPACE)}")
    tmp = MANIFEST.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp.replace(MANIFEST)
    print(f"  manifest written -> {MANIFEST.relative_to(WORKSPACE)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write the manifest.")
    parser.add_argument(
        "--prune",
        action="store_true",
        help="Delete each sidecar after it is merged. Needs --apply.",
    )
    args = parser.parse_args()

    sidecars = load_sidecars()
    if not sidecars:
        print(f"No staged escalations under {ESCALATION_DIR.relative_to(WORKSPACE)}.")
        return

    manifest, raised, parked, unchanged = merge(sidecars)
    print(
        f"{len(sidecars)} sidecar(s): {raised} budget raise(s), "
        f"{parked} parked record(s), {unchanged} already in the manifest."
    )
    for _path, data in sidecars:
        counts = len(data.get("escalations") or {}), len(data.get("deferred") or {})
        print(f"  {data['output']}  raises={counts[0]} parked={counts[1]}")

    if not args.apply:
        print("\nDry run. Pass --apply to write the manifest.")
        return

    write_manifest(manifest)
    if args.prune:
        for path, _data in sidecars:
            path.unlink()
        print(f"  pruned {len(sidecars)} sidecar(s)")


if __name__ == "__main__":
    main()
