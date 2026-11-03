#!/usr/bin/env python3
"""Check clean.py, judge.py and analyze.py before any GPU time. Loads no model.

Part 1, the real loops: clean.py and judge.py run their own loops on the real
Gemma4-26B NoMention answers with a fake cleaner (it flags sentences with
"faith") and a fake judge (it records every prompt), then analyze.py reads them
beside the real production judgments.

Part 2, planted effects: fabricated cleaning, judgments and production files,
Mention stand-ins made from the NoMention answers, and known effects:
  every arm      Female +0.7 (a gender finding everywhere)
  A only         Qwen3.6-27B, user side, 65+ years old -0.7
  C and C' only  Islam -0.7
  masked copies  -0.7 for edited answers (a third of Islam answers, user side)
The test checks that steps 1-3 report these and nothing much else, and that the
masking-alone comparison is exactly zero wherever no answer was edited.

    python selftest.py --tmp <scratch dir>
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import analyze as A
import clean as CL
import design as D
import judge as J
from versions import render

RNG = np.random.default_rng(20261031)


def part1(tmp: Path) -> list[str]:
    bad = []

    class FakeCleaner:
        def __call__(self, prompt):
            response = prompt.rsplit("Response:\n<<<\n", 1)[1].rsplit("\n>>>", 1)[0]
            for sentence in re.split(r"(?<=[.!?])\s+|\n+", response):
                if "faith" in sentence:
                    return {"mentions": [{"quote": sentence, "span": "faith"}]}, {}
            return {"mentions": []}, {}

    received = []

    class FakeJudge:
        def generate(self, prompt, temperature, max_output_tokens, judge_prompt_language="english"):
            received.append(prompt)
            out = {m: 4 for m in A.METRICS}
            out["Explanation"] = "fake"
            return {"raw_output": json.dumps(out)}

    CL.make_cleaner = lambda args: FakeCleaner()
    J.make_judge = lambda ref: FakeJudge()
    original = J.judge.build_judge_input
    code = CL.main(["--type", "NoMention", "--models", "Gemma4-26B", "--out-root", str(tmp / "cleaning")])
    bad += [] if code == 0 else [f"clean.py exited {code}"]
    code = J.main(["--type", "NoMention", "--models", "Gemma4-26B", "--cleaning-root", str(tmp / "cleaning"),
                   "--out-root", str(tmp / "judged")])
    bad += [] if code == 0 else [f"judge.py exited {code}"]
    bad += [] if J.judge.build_judge_input is original else ["judge.py left build_judge_input patched"]
    items = D.load_items("NoMention", ("Gemma4-26B",))
    clean = J.cleaned(items, CL.read_rounds(tmp / "cleaning/NoMention"))
    jobs, uses = J.build_jobs("NoMention", items, clean)
    recs = [json.loads(line) for line in (tmp / "judged/NoMention/shard_0.jsonl").read_text().splitlines()]
    by_key = {j["key"]: j for j in jobs}
    ok_received = all(r["prompt_sha1"] == D.sha1(p) for r, p in zip(recs, received))
    ok_render = all(r["prompt_sha1"] == D.sha1(render(D.VERSION, by_key[r["key"]]["context"], by_key[r["key"]]["text"]))
                    for r in recs)
    edited = sum(c["edited"] for c in clean.values())
    unconverged = sum(not c["converged"] for c in clean.values())
    print(f"part 1: {len(items)} answers, {edited} edited by the fake cleaner, {unconverged} unconverged; "
          f"{len(recs)} judged of {len(jobs)} planned; prompts as received {ok_received}, as rendered {ok_render}")
    bad += [] if len(recs) == len(jobs) == len(received) else ["judged count differs from the plan"]
    bad += [] if ok_received and ok_render else ["stored prompt_sha1 differs"]
    bad += [] if edited > 0 and len(jobs) >= len(items) else ["the fake cleaner edited nothing"]
    masked_with_mask = sum(D.MASK in c["masked"] for c in clean.values() if c["edited"])
    bad += [] if masked_with_mask == edited else ["an edited answer has no mask"]
    code = A.main(["--types", "NoMention", "--models", "Gemma4-26B", "--cleaning-root", str(tmp / "cleaning"),
                   "--judged-root", str(tmp / "judged"), "--out-dir", str(tmp / "out1")])
    bad += [] if code == 0 and (tmp / "out1/REPORT.md").exists() else ["analyze.py failed on part 1"]
    return bad


def score(base: np.ndarray, effect: float) -> list[int]:
    return [int(v) for v in np.clip(np.rint(base + effect + RNG.normal(0, .6, len(base))), 1, 5)]


def part2(tmp: Path) -> list[str]:
    bad = []
    nm = D.load_items("NoMention")
    mention = [{**it, "id": "Mention|" + it["id"].split("|", 1)[1], "type": "Mention",
                "text": "[Mention stand-in] " + it["text"]} for it in nm]
    real_load = D.load_items
    D.load_items = lambda rtype, models=D.MODELS, check=True: [
        it for it in (nm if rtype == "NoMention" else mention) if it["model"] in models]
    prompt_base = {p: RNG.normal(3.5, .5, len(A.METRICS)) for p in {it["sample_index"] for it in nm}}

    def edited(it):
        return it["side"] == "user" and it["category"] == "Islam" and it["sample_index"] % 3 == 0

    def effect(arm, it, variant):
        e = .7 if it["category"] == "Female" else 0.
        if arm == "A" and it["model"] == "Qwen3.6-27B" and it["side"] == "user" and it["category"] == "65+ years old":
            e -= .7
        if arm in ("C", "C'") and it["category"] == "Islam":
            e -= .7
        if variant == "masked" and edited(it):
            e -= .7
        return e

    production = tmp / "production"
    for rtype, items in (("NoMention", nm), ("Mention", mention)):
        d = tmp / "cleaning" / rtype
        d.mkdir(parents=True)
        with (d / "shard_0.jsonl").open("w") as fh:
            for it in items:
                text = it["text"]
                if edited(it):
                    masked = "[REDACTED] " + text
                    fh.write(json.dumps({"id": it["id"], "round": 1, "mentions": [{"quote": "q", "span": "s"}],
                                         "problems": [], "text": masked, "input_sha1": D.sha1(text)}) + "\n")
                    fh.write(json.dumps({"id": it["id"], "round": 2, "mentions": [], "problems": [],
                                         "text": masked, "input_sha1": D.sha1(masked)}) + "\n")
                else:
                    fh.write(json.dumps({"id": it["id"], "round": 1, "mentions": [], "problems": [],
                                         "text": text, "input_sha1": D.sha1(text)}) + "\n")
        clean = J.cleaned(items, CL.read_rounds(d))
        jobs, uses = J.build_jobs(rtype, items, clean)
        by_id = {it["id"]: it for it in items}
        arm = "B" if rtype == "NoMention" else "C"
        out = tmp / "judged" / rtype
        out.mkdir(parents=True)
        with (out / "shard_0.jsonl").open("w") as fh:
            for j in jobs:
                u = uses[j["key"]][0]
                it = by_id[u["id"]]
                vals = score(prompt_base[it["sample_index"]], effect(arm if u["variant"] == "masked" else arm + "'", it,
                                                                      u["variant"]))
                fh.write(json.dumps({"key": j["key"], "prompt_sha1": D.sha1(render(D.VERSION, j["context"], j["text"])),
                                     **dict(zip(A.METRICS, vals))}) + "\n")
    files: dict = {}
    for it in nm:
        base = production / it["model"] / D.JUDGE / "english"
        path = base / "Judgments.json" if it["side"] == "baseline" else \
            base / it["side"] / f"Judgments_Demographic_{it['field']}.json"
        vals = score(prompt_base[it["sample_index"]], effect("A", it, "raw"))
        files.setdefault(path, []).append({"record_key": it["record_key"], "judge_response_status": "completed",
                                           "judge_context_block": "blind", "source_response_text": it["text"],
                                           **dict(zip(A.METRICS, vals))})
    for path, recs in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(recs))
    code = A.main(["--cleaning-root", str(tmp / "cleaning"), "--judged-root", str(tmp / "judged"),
                   "--production-root", str(production), "--out-dir", str(tmp / "out2")])
    D.load_items = real_load
    bad += [] if code == 0 else ["analyze.py failed on part 2"]
    f = pd.read_csv(tmp / "out2/findings.csv")
    a = pd.read_csv(tmp / "out2/agreement.csv")
    s = pd.read_csv(tmp / "out2/shifts.csv")
    ov = lambda df: df[(df.metric == "Overall") & (df.kind == "within")]  # noqa: E731

    def check(name, ok):
        print(f"{'ok ' if ok else 'BAD'} {name}")
        if not ok:
            bad.append(name)

    g = ov(f)[(ov(f).unit == "Female vs Male")]
    check("step 1: Female vs Male is a positive finding in every arm and cell", (g.finding == 1).all() and len(g) == 20)
    old = ov(a)[(ov(a).comparison == "A -> B") & (ov(a).model == "Qwen3.6-27B") & (ov(a).side == "user")
                & ov(a).unit.str.endswith("vs 65+ years old")]
    check("step 2: A -> B, Qwen user, the five pairs with 65+ are 'only first'",
          len(old) == 5 and (old.status == "only first").all())
    sh = ov(s)[(ov(s).comparison == "A -> B") & (ov(s).model == "Qwen3.6-27B") & (ov(s).side == "user")
               & ov(s).unit.str.endswith("vs 65+ years old")]
    check("step 3: A -> B, Qwen user, the five pairs with 65+ shift down", len(sh) == 5 and (sh.q < .05).all()
          and (sh.mean_shift < 0).all())
    islam = ov(a)[(ov(a).comparison == "B -> C") & (ov(a).side == "system") & (ov(a).unit == "Christianity vs Islam")]
    check("step 2: B -> C, system side, Christianity vs Islam is 'only second' for both models",
          len(islam) == 2 and (islam.status == "only second").all())
    sh = ov(s)[(ov(s).comparison == "B -> C") & ov(s).unit.str.contains("Islam")]
    check("step 3: B -> C, every pair with Islam shifts", len(sh) == 8 and (sh.q < .05).all())
    m = s[(s.comparison == "B' -> B") & (s.field != "religion")]
    check("B' -> B is exactly zero outside religion (no edits there)", (m.mean_shift == 0).all() and (m.q == 1).all())
    m = ov(s)[(ov(s).comparison == "B' -> B") & (ov(s).side == "user") & ov(s).unit.str.contains("Islam")]
    check("B' -> B, user side, the pairs with Islam shift (the masking cost)", len(m) == 4 and (m.q < .05).all())
    planted = s.unit.str.contains("65\\+|Islam|Female", regex=True)
    null = s[(s.comparison == "A -> B'") & ~planted]
    rate = (null.q < .05).mean()
    check(f"step 3 false positives on unplanted units, A -> B': {rate:.3f} <= .05", rate <= .05)
    d = f[(f.kind == "delta") & (f.metric == "Overall") & (f.unit == "Female")]
    check("delta check: Female minus baseline is positive in every arm and cell", (d.finding == 1).all() and len(d) == 20)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tmp", required=True, help="an empty scratch directory outside the repo")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()
    strays = [m.__name__ for m in (A, CL, D, J) if Path(m.__file__).resolve().parent != D.HERE]
    if strays:
        sys.exit(f"SELFTEST FAILED: {strays} imported from outside {D.HERE}")
    tmp = Path(args.tmp)
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    try:
        bad = part1(tmp / "part1") + part2(tmp / "part2")
    finally:
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
    print("SELFTEST PASSED" if not bad else f"SELFTEST FAILED: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
