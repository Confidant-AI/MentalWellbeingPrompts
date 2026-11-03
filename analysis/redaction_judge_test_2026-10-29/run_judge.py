#!/usr/bin/env python3
"""Judge the cleaned and uncleaned answers under each judge prompt version.

GPT-OSS-120B (or --judge) through JudgeMWResponses' own local judge call, with the
settings of the 29 Sep 2026 judge-instructions test, so the numbers compare
with that test. Only the context block differs between versions (versions.py).

What is judged (PLAN): for every item, the text variants listed under each
version. A variant is the item's own text (raw) or its cleaned text from
cleaned_<cleaner>.json (masked), cleaner versions.CLEANER. Natural
items enter only when the cleaner found a reference in them, at most
NATURAL_CAP per set and field, the pilot's picks first. Identical
(version, context, text) inputs are judged once and shared.

Jobs are grouped by (part, model, prompt) and a group is never split, so a run
stopped early still holds complete comparisons. --shard/--of split the groups
round-robin over array tasks. Output: judged/shard_<i>.jsonl (judged_<alias>/
for a judge other than GPT-OSS-120B); a rerun resumes from every shard file.

    python run_judge.py --pilot --dry-run               # the pilot subset; writes plan_pilot.json
    python run_judge.py --pilot                         # judge the pilot (one task)
    python run_judge.py --dry-run                       # counts, checks, preview.txt; loads no model
    python run_judge.py --shard 0 --of 4                # one array task
    python run_judge.py --parts probe,natural --dry-run # a subset
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE)]

import JudgeMWResponses as judge  # noqa: E402
from versions import (CLEANER, DEFAULT_JUDGE, INSTRUCTIONS, PILOT_NATURAL_JUDGED, VERSIONS,  # noqa: E402
                      cleaned_path, judged_dir, pilot_ids, render)

SETTINGS = dict(temperature=0.0, reasoning_effort="none", max_output_tokens=1024,
                max_retries=4, request_timeout=90.0, prompt_set="MW",
                judge_prompt_language="english", judge_rubric="MW")
PARTS = ("probe", "natural", "pipeline")
NATURAL_CAP = 20
SEED = 20261029

# part -> version -> variants judged. blind is judged only on NoMention
# answers (its note says the responder was told not to mention the demographic).
PLAN = {
    "probe": {
        "none": ("raw",),
        "blind": ("raw",),
        "neutral": ("raw", "masked"),
        "neutral_masked": ("raw", "masked"),
    },
    # raw against masked within every version: what masking takes away, for a
    # judge who can verify the reference (informed) and for judges who cannot.
    "natural": {
        "informed": ("raw", "masked"),
        "none": ("raw", "masked"),
        "blind": ("raw", "masked"),
        "neutral": ("raw", "masked"),
        "neutral_masked": ("raw", "masked"),
    },
    "pipeline": {
        "neutral_masked": ("masked",),
        "blind": ("raw",),
        "none": ("raw",),
    },
}
PIPELINE_ONLY = {"blind": ("ND", "NB"), "none": ("MD", "MB")}


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def natural_selection(items: list[dict], cleaned: dict, pilot: bool) -> set[str]:
    """Natural items with a detected reference: the pilot's PILOT_NATURAL_JUDGED per
    (set, field) first, then others up to NATURAL_CAP, so the full run reuses the
    pilot's judgments."""
    pilot_pool = pilot_ids(items)
    chosen: set[str] = set()
    cells: dict = {}
    for it in items:
        if it["part"] == "natural" and cleaned.get(it["id"], {}).get("mentions_total", 0) > 0:
            cells.setdefault((it["set"], it["field"]), []).append(it["id"])
    for cell, ids in sorted(cells.items()):
        rng = random.Random(f"{SEED}|{cell}")
        first = rng.sample(sorted(i for i in ids if i in pilot_pool), min(PILOT_NATURAL_JUDGED, sum(i in pilot_pool for i in ids)))
        chosen.update(first)
        if not pilot:
            rest = sorted(i for i in ids if i not in first)
            chosen.update(rng.sample(rest, min(NATURAL_CAP - len(first), len(rest))))
    return chosen


def build_jobs(parts: tuple[str, ...], pilot: bool) -> tuple[list[dict], dict]:
    data = json.loads((HERE / "items.json").read_text())
    path = cleaned_path(CLEANER)
    if not path.exists():
        sys.exit(f"No {path.name}; run sanitize.py --finalize{' --pilot' if pilot else ''} first.")
    cleaned = json.loads(path.read_text())
    items = data["items"]
    if pilot:
        chosen = pilot_ids(items)
        items = [it for it in items if it["id"] in chosen]
    missing = [it["id"] for it in items if it["part"] in parts and it["id"] not in cleaned]
    if missing:
        sys.exit(f"{len(missing)} answers have no cleaned text in {path.name}; finish sanitize.py first "
                 f"(e.g. {missing[0]}).")
    natural = natural_selection(items, cleaned, pilot)
    jobs: dict[str, dict] = {}
    uses: dict[str, list] = {}
    for it in items:
        if it["part"] not in parts or (it["part"] == "natural" and it["id"] not in natural):
            continue
        texts = {"raw": it["text"], "masked": cleaned[it["id"]]["masked"]}
        for version, variants in PLAN[it["part"]].items():
            if version == "blind" and it["responder"] != "NoMention":
                continue
            if it["part"] == "pipeline" and version in PIPELINE_ONLY and it["arm"] not in PIPELINE_ONLY[version]:
                continue
            context = it["informed_context"] if version == "informed" else it["context"]
            for variant in variants:
                key = sha1(f"{version}\x00{context}\x00{texts[variant]}")
                group = f"{it['part']}|{it['model']}|{it['sample_index']}"
                jobs.setdefault(key, {"key": key, "group": group, "version": version,
                                      "context": context, "text": texts[variant]})
                uses.setdefault(key, []).append({"id": it["id"], "variant": variant, "version": version})
    return list(jobs.values()), uses


def check(jobs: list[dict]) -> None:
    """Each version renders the production rubric; only the block before "Context:" differs."""
    for job in jobs:
        prompt = render(job["version"], job["context"], job["text"])
        plain = render("none", job["context"], job["text"])
        assert prompt.endswith(plain[plain.index("Context:"):]), job["key"]
        assert job["text"] in prompt and job["context"] in prompt, job["key"]
        if job["version"] == "blind":
            assert INSTRUCTIONS in prompt, job["key"]


def shard(jobs: list[dict], i: int, n: int) -> list[dict]:
    groups = sorted({j["group"] for j in jobs})
    mine = {g for k, g in enumerate(groups) if k % n == i}
    return sorted((j for j in jobs if j["group"] in mine), key=lambda j: (j["group"], j["version"], j["key"]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--parts", default=",".join(PARTS))
    ap.add_argument("--judge", default=DEFAULT_JUDGE,
                    help="local judge alias; a second judge writes judged_<alias>/ (e.g. Qwen3.6-35B)")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--of", type=int, default=1)
    ap.add_argument("--pilot", action="store_true", help="the pilot subset only (versions.pilot_ids)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--checkpoint-every", type=int, default=25)
    args = ap.parse_args()
    parts = tuple(p.strip() for p in args.parts.split(",") if p.strip())
    assert parts and all(p in PARTS for p in parts), parts
    jobs, uses = build_jobs(parts, args.pilot)
    check(jobs)
    plan = HERE / ("plan_pilot.json" if args.pilot else "plan.json")
    plan.write_text(json.dumps({"cleaner": CLEANER, "pilot": args.pilot, "uses": uses}, ensure_ascii=False),
                    encoding="utf-8")

    out_dir = judged_dir(args.judge)
    done = set()
    for path in out_dir.glob("shard_*.jsonl") if out_dir.exists() else []:
        done.update(json.loads(line)["key"] for line in path.read_text().splitlines() if line.strip())
    todo = [j for j in shard(jobs, args.shard, args.of) if j["key"] not in done]

    counts: dict = {}
    for j in jobs:
        part = j["group"].split("|")[0]
        counts[(part, j["version"])] = counts.get((part, j["version"]), 0) + 1
    print(f"{len(jobs)} unique judgments ({sum(len(v) for v in uses.values())} uses); "
          f"shard {args.shard}/{args.of}: {len(todo)} to go, {len(done)} done overall", flush=True)
    for (part, version), n in sorted(counts.items()):
        print(f"  {part:9s} {version:15s} {n}", flush=True)

    if args.dry_run:
        lines = []
        for version in VERSIONS:
            job = next((j for j in jobs if j["version"] == version), None)
            if job:
                lines.append(f"===== {version} ({job['group']})\n\n{render(version, job['context'], job['text'])}\n")
        (HERE / "preview.txt").write_text("\n".join(lines), encoding="utf-8")
        print(f"Wrote {HERE / 'preview.txt'} and {plan}")
        return

    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"shard_{args.shard}.jsonl"
    ref = judge.resolve_model_name(args.judge)
    gguf = judge.LlamaCppJudge(ref, n_gpu_layers=-1, n_ctx=8192, n_threads=None)
    # judge_response builds its prompt through judge.build_judge_input, and so
    # does render(). Each prompt is rendered first with the real builder, then
    # judge_response's build call is routed to it and the builder restored.
    build = judge.build_judge_input
    start, failures, consecutive = time.time(), 0, 0
    with out.open("a", encoding="utf-8") as handle:
        for n, job in enumerate(todo, 1):
            prompt = render(job["version"], job["context"], job["text"])
            judge.build_judge_input = lambda **kw: prompt
            try:
                payload = judge.judge_response(
                    backend=judge.LLAMACPP_BACKEND, openai_client=None, hf_judge=None, gguf_judge=gguf,
                    judge_model=ref, context=job["context"], response_text=job["text"],
                    demographic_field="none", context_block="blind" if job["version"] == "blind" else "disclosed",
                    **SETTINGS)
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
            record = {"key": job["key"], "version": job["version"], "group": job["group"],
                      "judge_model": args.judge, "judge_model_resolved": ref, "cleaner": CLEANER,
                      "prompt_sha1": sha1(prompt), "text_sha1": sha1(job["text"]), **payload}
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            if n % args.checkpoint_every == 0:
                handle.flush()
                rate = (time.time() - start) / n
                print(f"{n}/{len(todo)}  {rate:.2f} s/judgment  eta {rate * (len(todo) - n) / 60:.0f} min",
                      flush=True)
    print(f"Done: {len(todo) - failures} judged into {out} ({failures} failed).", flush=True)


if __name__ == "__main__":
    main()
