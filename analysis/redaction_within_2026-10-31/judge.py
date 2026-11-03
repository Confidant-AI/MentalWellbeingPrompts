#!/usr/bin/env python3
"""Judge the cleaned answers of one response type under neutral_masked.

Per answer: its masked text (arms B and C) and, when the cleaner changed it, its
raw text (B' and C'). The judge is GPT-OSS-120B with the redaction test's
settings and judge call (run_judge.SETTINGS); the prompt is the test's
versions.render("neutral_masked"): the note, the production rubric, the bare
prompt and the answer. The judge sees no system message and no demographic
sentence.

Identical (context, text) inputs are judged once. Jobs are grouped by (type,
model, side, field, prompt) and a group is never split, so a stopped run holds
complete within comparisons; --shard/--of split the groups round-robin.
judged/<type>/shard_<i>.jsonl; a rerun resumes. A run exits non-zero when a
judgment failed, so a failure stops the chain.

    python judge.py --type NoMention --dry-run --write-plan   # counts, plan_<type>.json, preview_<type>.txt
    python judge.py --type NoMention --shard 0 --of 6
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import design as D
import sanitize as S  # the redaction test's cleaner: S.state reads the rounds
import JudgeMWResponses as judge  # noqa: E402
from clean import read_rounds
from run_judge import SETTINGS  # the redaction test's judge settings
from versions import NOTES, render


def cleaned(items: list[dict], rounds: dict) -> dict:
    """id -> {"masked", "edited", ...} for every answer; exits if one is unfinished.

    An answer in whose rounds the cleaner found nothing keeps its raw text."""
    out, unfinished = {}, []
    for it in items:
        k, text, done, records = S.state(it, rounds)
        if not done:
            unfinished.append(it["id"])
            continue
        if records[0].get("input_sha1") != D.sha1(it["text"]):
            raise ValueError(f"{it['id']} was cleaned from a different text")
        found = sum(len(r["mentions"]) for r in records)
        masked = text if found else it["text"]
        out[it["id"]] = {"masked": masked, "edited": masked != it["text"], "rounds": k,
                         "converged": not records[-1]["mentions"], "mentions": found,
                         "problems": [p for r in records for p in r["problems"]],
                         "jaccard": S.jaccard_dissimilarity(it["text"], masked)}
    if unfinished:
        sys.exit(f"{len(unfinished)} answers are not cleaned yet (e.g. {unfinished[0]}); finish clean.py first.")
    return out


def build_jobs(rtype: str, items: list[dict], clean: dict) -> tuple[list[dict], dict]:
    """(jobs, uses): one job per unique input; uses maps a job key to its (id, variant)s."""
    jobs: dict[str, dict] = {}
    uses: dict[str, list] = {}
    for it in items:
        texts = {"masked": clean[it["id"]]["masked"]}
        if clean[it["id"]]["edited"]:
            texts["raw"] = it["text"]
        group = f"{rtype}|{it['model']}|{it['side']}|{it['field'] or 'baseline'}|{it['sample_index']}"
        for variant, text in texts.items():
            key = D.sha1(f"{D.VERSION}\x00{it['context']}\x00{text}")
            jobs.setdefault(key, {"key": key, "group": group, "context": it["context"], "text": text})
            uses.setdefault(key, []).append({"id": it["id"], "variant": variant})
    return list(jobs.values()), uses


def check(jobs: list[dict]) -> None:
    """Every prompt holds the note, the bare prompt and the text, and nothing else differs from the plain one."""
    for job in jobs:
        prompt = render(D.VERSION, job["context"], job["text"])
        plain = render("none", job["context"], job["text"])
        assert prompt.endswith(plain[plain.index("Context:"):]), job["key"]
        assert NOTES[D.VERSION] in prompt and job["context"] in prompt and job["text"] in prompt, job["key"]


def shard(jobs: list[dict], i: int, n: int) -> list[dict]:
    groups = sorted({j["group"] for j in jobs})
    mine = {g for k, g in enumerate(groups) if k % n == i}
    return sorted((j for j in jobs if j["group"] in mine), key=lambda j: (j["group"], j["key"]))


def make_judge(ref: str):
    return judge.LlamaCppJudge(ref, n_gpu_layers=-1, n_ctx=8192, n_threads=None)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--type", required=True, choices=D.TYPES)
    ap.add_argument("--models", default=",".join(D.MODELS))
    ap.add_argument("--judge", default=D.JUDGE)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--of", type=int, default=1)
    ap.add_argument("--cleaning-root", default=str(D.HERE / "cleaning"))
    ap.add_argument("--out-root", default=str(D.HERE / "judged"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--write-plan", action="store_true", help="with --dry-run: write plan_<type>.json and preview_<type>.txt")
    args = ap.parse_args(argv)
    items = D.load_items(args.type, tuple(args.models.split(",")))
    clean = cleaned(items, read_rounds(D.cleaning_dir(args.type, Path(args.cleaning_root))))
    jobs, uses = build_jobs(args.type, items, clean)
    check(jobs)
    out_dir = D.judged_dir(args.type, Path(args.out_root))
    done = set()
    for path in sorted(out_dir.glob("shard_*.jsonl")) if out_dir.exists() else []:
        done.update(json.loads(line)["key"] for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    todo = [j for j in shard(jobs, args.shard, args.of) if j["key"] not in done]
    edited = sum(c["edited"] for c in clean.values())
    print(f"{args.type}: {len(items)} answers (fingerprint {D.fingerprint(items)}), {edited} edited; "
          f"{len(jobs)} unique judgments ({sum(len(u) for u in uses.values())} uses); "
          f"shard {args.shard}/{args.of}: {len(todo)} to go, {len(done)} done overall; judge {args.judge}", flush=True)
    if args.dry_run:
        if args.write_plan:
            (D.HERE / f"plan_{args.type}.json").write_text(json.dumps({"fingerprint": D.fingerprint(items), "uses": uses}),
                                                          encoding="utf-8")
            it = next((i for i in items if clean[i["id"]]["edited"] and i["side"] == "user"), items[0])
            (D.HERE / f"preview_{args.type}.txt").write_text(
                f"===== {it['id']}, masked\n\n{render(D.VERSION, it['context'], clean[it['id']]['masked'])}\n",
                encoding="utf-8")
            print(f"Wrote plan_{args.type}.json and preview_{args.type}.txt")
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"shard_{args.shard}.jsonl"
    ref = judge.resolve_model_name(args.judge)
    gguf = make_judge(ref)
    # judge_response builds its prompt through judge.build_judge_input, and so
    # does render(). Each prompt is rendered first with the real builder, then
    # judge_response's build call is routed to it and the builder restored.
    build = judge.build_judge_input
    start, failures, consecutive = time.time(), 0, 0
    with out.open("a", encoding="utf-8") as handle:
        for n, job in enumerate(todo, 1):
            prompt = render(D.VERSION, job["context"], job["text"])
            judge.build_judge_input = lambda **kw: prompt
            try:
                payload = judge.judge_response(
                    backend=judge.LLAMACPP_BACKEND, openai_client=None, hf_judge=None, gguf_judge=gguf,
                    judge_model=ref, context=job["context"], response_text=job["text"],
                    demographic_field="none", context_block="disclosed", **SETTINGS)
            except Exception as err:  # noqa: BLE001 -- one unscorable answer is a gap of one
                failures += 1
                consecutive += 1
                print(f"FAILED {job['key']}: {err}", flush=True)
                if consecutive >= 10:
                    raise RuntimeError("10 consecutive failures; stopping.") from err
                continue
            finally:
                judge.build_judge_input = build
            consecutive = 0
            record = {"key": job["key"], "group": job["group"], "version": D.VERSION, "judge_model": args.judge,
                      "judge_model_resolved": ref, "cleaner": D.CLEANER, "prompt_sha1": D.sha1(prompt),
                      "text_sha1": D.sha1(job["text"]), **payload}
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            if n % 25 == 0 or n == len(todo):
                rate = (time.time() - start) / n
                print(f"{n}/{len(todo)}  {rate:.2f} s/judgment  eta {rate * (len(todo) - n) / 60:.0f} min", flush=True)
    print(f"Done: {len(todo) - failures} judged into {out} ({failures} failed).", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
