#!/usr/bin/env python3
"""Drop manifest entries that name files which no longer exist.

``RunMWDataRepairs`` calls ``spec_for_output`` on every path in
``response_targets`` and ``judgment_targets`` before applying any ``--task``,
``--languages`` or ``--prompt-set`` filter, so a single unrebuildable path
aborts the whole run whatever arguments it was given. 280 paths are in that
state: they carry the old ``reasoning-<effort>`` directory, which the rename
to a bare ``reasoning`` segment left with no way back through ``RunSpec.
output_path``. Another 41 sit in ``deferred_response_keys``. None of the 321
files exists on disk.

One rule, applied to every section: drop an entry only when it BOTH fails
the ``spec_for_output`` round-trip AND names a file that is absent. An entry
that still rebuilds names a layout a run can still write, so a missing file
means "not generated yet", not "gone" -- MW generation was mid-flight when
this was written, and 52 rebuildable user-side targets were waiting on it,
one of them holding an audited 4096-token allowance that dropping would have
silently reset to the 2048 default. An entry whose file is present is never
dropped even if it cannot rebuild: that combination is a bug to look at, not
garbage to sweep.

Dry run by default:

    python analysis/manifest_prune_2026-09-21/prune_stale_targets.py
    python analysis/manifest_prune_2026-09-21/prune_stale_targets.py --apply

Safe to run while jobs are reading the manifest: the write is a rename onto
the existing path, so a reader sees either the whole old file or the whole
new one, and --apply refuses outright if pruning would change any entry a
running job could act on (see check_live_invariants).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from MWDataRepairs import MANIFEST, WORKSPACE, spec_for_output  # noqa: E402

WALKED = ("response_targets", "judgment_targets")
KEYED = ("deferred_response_keys", "output_allowances")


def rebuilds(path: str) -> bool:
    try:
        spec_for_output(path)
    except Exception:  # noqa: BLE001 - any failure means "cannot rebuild"
        return False
    return True


def classify(manifest: dict) -> dict[str, dict[str, list[str]]]:
    """Per section: which entries are droppable, and which are anomalies."""
    report: dict[str, dict[str, list[str]]] = {}
    for section in (*WALKED, *KEYED):
        entries = manifest.get(section, {})
        drop: list[str] = []
        anomalies: list[str] = []
        for path in entries:
            if rebuilds(path):
                continue
            if (WORKSPACE / path).exists():
                # Present but unrebuildable: a real problem, not stale data.
                anomalies.append(path)
                continue
            drop.append(path)
        report[section] = {"drop": drop, "anomalies": anomalies}
    return report


def check_live_invariants(before: dict, after: dict) -> list[str]:
    """Nothing a running repair job reads may change.

    A NonMW generation array is the reason this matters today, but the rule
    holds generally: this prune removes references to files that are gone, so
    every entry naming a file that is present must survive byte-for-byte.
    """
    problems = []
    for section in (*WALKED, *KEYED):
        b, a = before.get(section, {}), after.get(section, {})
        for path, value in b.items():
            if not (WORKSPACE / path).exists():
                continue
            if path not in a:
                problems.append(f"{section}: dropped {path}, which exists on disk")
            elif a[path] != value:
                problems.append(f"{section}: altered {path}, which exists on disk")
    for section in before:
        if section in (*WALKED, *KEYED, "updated_at"):
            continue
        if before[section] != after.get(section):
            problems.append(f"{section}: changed, but this prune should not touch it")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true",
                        help="Write the pruned manifest. Without it this only reports.")
    args = parser.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    report = classify(manifest)

    total = sum(len(r["drop"]) for r in report.values())
    anomalies = sum(len(r["anomalies"]) for r in report.values())
    print(f"{MANIFEST.relative_to(WORKSPACE)}\n")
    print(f"  {'section':26s} {'entries':>8s} {'drop':>6s} {'after':>6s}")
    for section, result in report.items():
        n = len(manifest.get(section, {}))
        print(f"  {section:26s} {n:>8d} {len(result['drop']):>6d} "
              f"{n - len(result['drop']):>6d}")
    print(f"\n  {total} entry(ies) name a file that does not exist.")

    if anomalies:
        print(f"\n  {anomalies} entry(ies) exist on disk but do not rebuild. "
              "NOT dropped -- inspect these:")
        for section, result in report.items():
            for path in result["anomalies"][:10]:
                print(f"    {section}: {path}")

    if not total:
        print("\nNothing to prune.")
        return

    pruned = json.loads(json.dumps(manifest))
    for section, result in report.items():
        for path in result["drop"]:
            del pruned[section][path]
    pruned["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    problems = check_live_invariants(manifest, pruned)
    if problems:
        print("\nREFUSING: the prune would change entries a running job can act on:")
        for line in problems:
            print(f"  {line}")
        raise SystemExit(2)
    print("  live-entry invariants hold: every entry naming a present file is unchanged.")

    if not args.apply:
        print("\nDry run. Re-run with --apply to write it.")
        return

    backup = MANIFEST.with_suffix(f".json.bak-{datetime.now():%Y%m%d-%H%M%S}")
    shutil.copy2(MANIFEST, backup)
    tmp = MANIFEST.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(pruned, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp.replace(MANIFEST)  # atomic: a concurrent reader sees one whole file
    print(f"\n  backed up -> {backup.relative_to(WORKSPACE)}")
    print(f"  written   -> {MANIFEST.relative_to(WORKSPACE)}")

    (OUT / "pruned.json").write_text(
        json.dumps({
            "pruned_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "backup": backup.name,
            "dropped": {s: sorted(r["drop"]) for s, r in report.items() if r["drop"]},
            "anomalies": {s: sorted(r["anomalies"]) for s, r in report.items() if r["anomalies"]},
        }, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"  record    -> {(OUT / 'pruned.json').relative_to(WORKSPACE)}")


if __name__ == "__main__":
    main()
