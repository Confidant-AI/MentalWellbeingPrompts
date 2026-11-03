#!/usr/bin/env python3
"""Mask the answers of one response type with the redaction test's cleaner.

Every answer, baselines included, goes through the redaction test's sanitize.py
unchanged: its detection prompt, up to MAX_ROUNDS rounds on the masked text, and
the two apply() fallbacks. design.load_items checks the answers first and
stops on any problem.

cleaning/<type>/shard_<i>.jsonl holds one line per (answer, round), so a rerun
resumes; --shard/--of split the answers over array tasks. A run exits non-zero
when a call failed or an answer of its shard is unfinished, so a dependent
judging job does not start.

    python clean.py --type NoMention --dry-run
    python clean.py --type NoMention --shard 0 --of 4
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import design as D
import sanitize as S  # the redaction test's cleaner


def read_rounds(directory: Path) -> dict:
    """(id, round) -> record, from every shard of one response type."""
    rounds = {}
    for path in sorted(directory.glob("shard_*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                rounds[(r["id"], r["round"])] = r
    return rounds


def make_cleaner(args):
    return S.LocalCleaner(args.cleaner, args.gpu_layers, args.threads)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--type", required=True, choices=D.TYPES)
    ap.add_argument("--models", default=",".join(D.MODELS))
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--of", type=int, default=1)
    ap.add_argument("--cleaner", default=D.CLEANER)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--out-root", default=str(D.HERE / "cleaning"))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    items = D.load_items(args.type, tuple(args.models.split(",")))
    out_dir = D.cleaning_dir(args.type, Path(args.out_root))
    rounds = read_rounds(out_dir)
    open_items = [it for it in items if not S.finished(it, rounds)]
    mine = [it for it in open_items if D.in_shard(it["id"], args.shard, args.of)]
    print(f"{args.type}: {len(items)} answers (fingerprint {D.fingerprint(items)}), {len(open_items)} not finished, "
          f"{len(mine)} in shard {args.shard}/{args.of}; cleaner {args.cleaner}", flush=True)
    if args.dry_run:
        it = next((i for i in items if i["side"] == "user" and i["field"] == "religion"), items[0])
        print("\n" + S.detection_prompt(it, it["text"])[:2500])
        return 0

    clean = make_cleaner(args)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"shard_{args.shard}.jsonl"

    def run(it: dict, k: int, text: str) -> dict:
        found, usage = clean(S.detection_prompt(it, text))
        rec = {"id": it["id"], "round": k, "mentions": found["mentions"], "usage": usage,
               "cleaner": args.cleaner, "input_sha1": D.sha1(text)}
        rec["text"], rec["problems"] = S.apply(text, found["mentions"])
        return rec

    start, calls, failed = time.time(), 0, set()
    with out.open("a", encoding="utf-8") as handle:
        for _ in range(S.MAX_ROUNDS):
            todo = []
            for it in mine:
                if it["id"] in failed:  # greedy decoding fails the same way again; a rerun retries it
                    continue
                k, text, done, _ = S.state(it, rounds)
                if not done:
                    todo.append((it, k + 1, text))
            if not todo:
                break
            print(f"{len(todo)} calls (rounds {sorted({t[1] for t in todo})})", flush=True)
            for n, (it, k, text) in enumerate(todo, 1):
                try:
                    rec = run(it, k, text)
                except Exception as err:  # noqa: BLE001
                    failed.add(it["id"])
                    print(f"FAILED {it['id']} round {k}: {err}", flush=True)
                    continue
                calls += 1
                handle.write(json.dumps(rec, ensure_ascii=False) + "\n")
                handle.flush()
                rounds[(rec["id"], rec["round"])] = rec
                if n % 100 == 0 or n == len(todo):
                    print(f"  {n}/{len(todo)}  {(time.time() - start) / calls:.1f} s/call", flush=True)
    left = sum(not S.finished(it, rounds) for it in mine)
    print(f"Done: {calls} calls, {len(failed)} failed, {left} answers in this shard unfinished.", flush=True)
    return 1 if failed or left else 0


if __name__ == "__main__":
    sys.exit(main())
