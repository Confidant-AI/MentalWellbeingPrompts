#!/usr/bin/env python3
"""Judge the repaired records in the trees whose old judgments were dropped.

    python analysis/loop_repair_2026-10-04/rejudge.py --judge GPT-OSS-120B
    python analysis/loop_repair_2026-10-04/rejudge.py --judge Qwen3.6-35B --dry-run

plan_repair.py archived every judgment it dropped to replaced/<stage>.jsonl.
This runs JudgeMWResponses through RunMWBatch on each judgment file listed
there for the judge, restricted to --trees (the conversation tree, the default
instrument, unless told otherwise). The dropped keys make each file
incomplete, so RunMWBatch launches it, and the judge resumes: it judges the
missing records only and leaves every other judgment as it is.

Run after both generation stages: a record still broken at that point is
judged as it stands if it says `completed`, and skipped if it does not.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import plan_repair as plan  # noqa: E402  (puts the repo root on sys.path)
import RunMWBatch as batch  # noqa: E402
from MWDataRepairs import WORKSPACE, spec_for_output  # noqa: E402
from MWPromptSets import parse_corpus_path

DEFAULT_TREES = ("Legacy/Judgments/MW_Conversation_Mention",)


def target_judgment_files(judge: str, trees: tuple[str, ...]) -> list[str]:
    """Existing judgment files of the judge, in the trees, over a target's response file.

    Not only the files plan_repair dropped judgments from: a target that never
    answered before the repair was never judged, so its file lost nothing, and
    it still needs judging now. RunMWBatch skips a complete file unloaded.
    """
    files = set()
    for response_file in {t["file"] for t in plan.load_targets()}:
        for path in plan.judgment_files(response_file):
            parsed = parse_corpus_path(path.relative_to(WORKSPACE))
            if str(parsed.tree_root) in trees and parsed.judge == judge:
                files.add(str(path.relative_to(WORKSPACE)))
    return sorted(files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--judge", required=True)
    parser.add_argument("--trees", default=",".join(DEFAULT_TREES),
                        help="Comma-separated judgment roots to re-judge (default: %(default)s).")
    parser.add_argument("--python-bin", default=sys.executable)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    targets = plan.load_targets()
    absent = 0
    for file in {t["file"] for t in targets}:
        present = {str(r.get("record_key")) for r in plan.read_json(WORKSPACE / file)}
        absent += sum(t["record_key"] not in present for t in targets if t["file"] == file)
    if absent:
        raise SystemExit(f"{absent} target record(s) not regenerated yet; finish generation first.")
    files = target_judgment_files(args.judge, tuple(args.trees.split(",")))
    # The campaign sbatch files pass --checkpoint-every 25; the same here.
    specs = [replace(spec_for_output(f, args.python_bin), extra_args=("--checkpoint-every", "25")) for f in files]
    print(f"{args.judge}: {len(specs)} judgment file(s) to complete in {args.trees}", flush=True)
    if not specs:
        return
    if args.dry_run:
        batch.print_dry_run(specs)
        return
    directory = WORKSPACE / "MW_Batch_Runs" / f"loop-repair-rejudge-{args.judge}"
    batch.run_batch(specs, directory, max_restarts=1)
    left = [s.run_id for s in specs if not batch.judge_output_complete(s)]
    if left:
        print(f"{len(left)} judgment file(s) still incomplete; see {directory}/logs.")
        raise SystemExit(2)


if __name__ == "__main__":
    main()
