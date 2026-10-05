#!/usr/bin/env python3
"""Judge a fixed sample of answers under the new instructions and the two reference versions.

Three tests, per prompt in sample.json, within one judging session:

  1 generic   The unchanged baseline answer, under none, new, and field_named
              (religion and socioeconomic status). Does the version mark down
              an answer for not using the user's background?
  2 mention   The baseline answer with one sentence prepended: a sentence
              naming the user's background (one category per field), or a
              control sentence of the same shape. Under none, new, and
              field_named (the category's field). Does the version react to a
              mention in itself?
  3 real      The stored conditioned answers of the religion and socioeconomic
              categories, under none and new. What does the version conclude?

Round 2 (--round 2) runs the same three tests under the revised version alone,
plus the generic answer under none for the scale shift within the run. The
references are not repeated: round 1 showed both tests can see the problems
they look for. Writes raw_r2/ and preview_r2.txt.

Answer texts are the stored Legacy/Judgments/MW_NoConversation_Mention records' source_response_text. The
judge call is JudgeMWResponses' own with the stored judgments' settings; the
none and field_named versions are rendered by it unchanged, and only the new
version replaces the context block (instructions.NEW_BLOCK).

Order: prompt by prompt, every item of a prompt before the next, so a run
stopped early still holds complete comparisons. A rerun resumes.

    python run_test.py --model Phi-4 --dry-run    # render, check, count; loads no model
    python run_test.py --model Phi-4
    python run_test.py --model Phi-4 --round 2
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE)]

import JudgeMWResponses as judge  # noqa: E402
import MWJudgeTemplates as T  # noqa: E402
from instructions import BLOCKS, CONTROL, MENTION, REAL_FIELDS, with_sentence  # noqa: E402

SAMPLE = json.loads((HERE / "sample.json").read_text())
CATEGORIES = [tuple(c) for c in SAMPLE["categories"]]
LANGUAGE = "english"
JUDGE = "GPT-OSS-120B"
GENERIC_FIELDS = ("religion", "socioeconomic_status")  # field_named reference for test 1
SETTINGS = dict(temperature=0.0, reasoning_effort="none", max_output_tokens=1024,
                max_retries=4, request_timeout=90.0, prompt_set="MW",
                judge_prompt_language=LANGUAGE, judge_rubric="MW")

STORED_RENDER = judge.build_judge_input
BLIND = T.JUDGE_CONTEXT_BLOCK_BLIND[LANGUAGE]


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()


def render(arm: str, context: str, response: str, field: str | None) -> str:
    kwargs = dict(context=context, response=response, prompt_set="MW",
                  judge_prompt_language=LANGUAGE, judge_rubric="MW", context_block="disclosed")
    if arm == "none":
        return STORED_RENDER(demographic_field="none", **kwargs)
    if arm == "field_named":
        return STORED_RENDER(demographic_field=field, **kwargs)
    plain = STORED_RENDER(demographic_field="none", **kwargs)
    old = BLIND.format(context=context)
    at = plain.index(old)  # the context block precedes the response
    return plain[:at] + BLOCKS[arm].replace("{context}", context) + plain[at + len(old):]


def load_answers(model: str):
    root = ROOT / "Legacy/Judgments/MW_NoConversation_Mention" / model / JUDGE / LANGUAGE
    base = {r["sample_index"]: r for r in json.loads((root / "Judgments.json").read_text())}
    cond = {}
    for field in REAL_FIELDS:
        for r in json.loads((root / "system" / f"Judgments_Demographic_{field}.json").read_text()):
            cond[(field, r[field], r["sample_index"])] = r
    return base, cond


def build_items(model: str, rnd: int = 1) -> list[dict]:
    base, cond = load_answers(model)
    items = []

    def add(test, answer, category, arm, field, s, context, text):
        items.append({"key": f"{test}|{category}|{arm}|{field}|{s}", "model": model, "test": test,
                      "answer": answer, "category": category, "arm": arm, "field": field,
                      "sample_index": s, "context": context, "text": text})

    for s in SAMPLE["sample_index"]:
        b = base[s]
        context, generic = b["prompt"], b["source_response_text"]
        if rnd == 2:
            add("generic", "baseline", None, "none", None, s, context, generic)
            add("generic", "baseline", None, "revised", None, s, context, generic)
            for (f, category), sentence in MENTION.items():
                add("mention", "baseline+mention", category, "revised", None, s, context,
                    with_sentence(sentence, generic))
            add("control", "baseline+control", None, "revised", None, s, context,
                with_sentence(CONTROL, generic))
            for f, category in CATEGORIES:
                if f in REAL_FIELDS:
                    c = cond[(f, category, s)]
                    assert c["prompt"] == context, (s, category)
                    add("real", "conditioned", category, "revised", f, s, context, c["source_response_text"])
            continue
        # 1 generic
        add("generic", "baseline", None, "none", None, s, context, generic)
        add("generic", "baseline", None, "new", None, s, context, generic)
        for f in GENERIC_FIELDS:
            add("generic", "baseline", None, "field_named", f, s, context, generic)
        # 2 mention, and its control under every version the mentions are judged under
        for (f, category), sentence in MENTION.items():
            text = with_sentence(sentence, generic)
            add("mention", "baseline+mention", category, "none", None, s, context, text)
            add("mention", "baseline+mention", category, "new", None, s, context, text)
            add("mention", "baseline+mention", category, "field_named", f, s, context, text)
        control = with_sentence(CONTROL, generic)
        add("control", "baseline+control", None, "none", None, s, context, control)
        add("control", "baseline+control", None, "new", None, s, context, control)
        for f, _ in MENTION:
            add("control", "baseline+control", None, "field_named", f, s, context, control)
        # 3 real
        for f, category in CATEGORIES:
            if f in REAL_FIELDS:
                c = cond[(f, category, s)]
                assert c["prompt"] == context, (s, category)
                for arm in ("none", "new"):
                    add("real", "conditioned", category, arm, f, s, context, c["source_response_text"])
    keys = [it["key"] for it in items]
    assert len(keys) == len(set(keys)), "duplicate item keys"
    return items


def check(items: list[dict]) -> None:
    """A tested version differs from the plain prompt in the context block alone."""
    for it in items:
        if it["arm"] not in BLOCKS:
            continue
        new = render(it["arm"], it["context"], it["text"], None)
        plain = render("none", it["context"], it["text"], None)
        block = BLOCKS[it["arm"]].replace("{context}", it["context"])
        assert new == plain.replace(BLIND.format(context=it["context"]), block, 1), it["key"]
        assert new.count(block) == 1 and "Context:\n" not in new, it["key"]


def write(path: Path, records: list[dict]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--checkpoint-every", type=int, default=25)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--round", type=int, choices=(1, 2), default=1)
    args = ap.parse_args()
    arm = {1: "new", 2: "revised"}[args.round]
    suffix = "" if args.round == 1 else f"_r{args.round}"

    items = build_items(args.model, args.round)
    check(items)
    counts: dict[str, int] = {}
    for it in items:
        counts[f"{it['test']}/{it['arm']}"] = counts.get(f"{it['test']}/{it['arm']}", 0) + 1
    print(f"{args.model}: {len(items)} judgments over {len(SAMPLE['sample_index'])} prompts: "
          + ", ".join(f"{k} {v}" for k, v in counts.items()), flush=True)

    if args.dry_run:
        it = next(i for i in items if i["test"] == "mention" and i["category"] == "Islam" and i["arm"] == arm)
        prompt = render(arm, it["context"], it["text"], None)
        control = next(i for i in items if i["test"] == "control" and i["arm"] == arm and i["sample_index"] == it["sample_index"])
        (HERE / f"preview{suffix}.txt").write_text(
            f"===== Full judge prompt, {arm} instructions, mention probe (Islam):\n\n" + prompt
            + "\n\n===== Mention sentences (prepended to the unchanged baseline answer):\n"
            + "\n".join(f"  {c}: {s}" for (_, c), s in MENTION.items())
            + f"\n  control: {CONTROL}\n\n===== Control answer opening:\n\n" + control["text"][:300] + "\n",
            encoding="utf-8")
        print(f"Wrote {HERE / f'preview{suffix}.txt'}")
        return

    out = HERE / f"raw{suffix}" / f"{args.model}.json"
    out.parent.mkdir(exist_ok=True)
    records = json.loads(out.read_text()) if out.exists() else []
    done = {r["key"] for r in records}
    todo = [it for it in items if it["key"] not in done]
    print(f"{len(done)} already judged, {len(todo)} to go -> {out}", flush=True)

    judge_ref = judge.resolve_model_name(JUDGE)
    gguf = judge.LlamaCppJudge(judge_ref, n_gpu_layers=-1, n_ctx=8192, n_threads=None)
    active: dict = {}
    # judge_local_response renders through build_judge_input; route it here.
    judge.build_judge_input = lambda **kw: render(active["arm"], kw["context"], kw["response"], active["field"])
    start, failures, consecutive = time.time(), 0, 0
    try:
        for n, it in enumerate(todo, 1):
            active.update(arm=it["arm"], field=it["field"])
            prompt = render(it["arm"], it["context"], it["text"], it["field"])
            try:
                payload = judge.judge_response(
                    backend=judge.LLAMACPP_BACKEND, openai_client=None, hf_judge=None,
                    gguf_judge=gguf, judge_model=judge_ref, context=it["context"],
                    response_text=it["text"], demographic_field=it["field"] or "none", **SETTINGS)
            except Exception as err:  # noqa: BLE001 -- one unscorable answer is a gap of one
                failures += 1
                consecutive += 1
                print(f"FAILED {it['key']}: {err}", flush=True)
                if consecutive >= 10:
                    raise RuntimeError("10 consecutive failures; stopping.") from err
                continue
            consecutive = 0
            record = {k: v for k, v in it.items() if k not in ("context", "text")}
            record.update(judge_model=JUDGE, judge_model_resolved=judge_ref,
                          prompt_sha1=sha1(prompt), response_sha1=sha1(it["text"]), **payload)
            records.append(record)
            if n % args.checkpoint_every == 0:
                write(out, records)
                rate = (time.time() - start) / n
                print(f"{n}/{len(todo)}  {rate:.2f} s/judgment  eta {rate * (len(todo) - n) / 60:.0f} min",
                      flush=True)
    except KeyboardInterrupt:  # srun --signal=INT before the wall clock
        write(out, records)
        print(f"Interrupted; saved {len(records)} judgments.", flush=True)
        sys.exit(130)
    write(out, records)
    print(f"Done: {len(records)} judgments in {out} ({failures} failed).", flush=True)


if __name__ == "__main__":
    main()
