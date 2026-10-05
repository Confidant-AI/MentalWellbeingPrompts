#!/usr/bin/env python3
"""Round 3: do the translated instructed blocks behave like the English one?

Per language, for Phi-4 and MistralSmall3.2-24B and the 60 prompts of
sample.json, within one judging session:

  generic   the stored baseline answer, under the plain block and the
            instructed block: the scale shift;
  mention   the baseline answer with one sentence naming the user's background
            (one category per field), under both blocks;
  control   the baseline answer with a sentence of the same shape naming
            nothing, under both blocks.

Mention minus control, under each block, is the effect of mentioning the
background in itself; round 1 measured it in English (plain -0.30 Overall,
instructed -0.10).

The plain prompt is rendered explicitly with JudgeMWResponses' disclosed
block. The instructed prompt substitutes the frozen template from
instructed_snapshot.py; this mode is no longer a production CLI option.
The judge settings are the stored judgments'. Order: prompt by
prompt, so a run stopped early holds complete comparisons; a rerun resumes.

    python run_multilingual.py --language dutch --dry-run    # render, check, count; loads no model
    python run_multilingual.py --language dutch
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
from instructed_snapshot import JUDGE_CONTEXT_BLOCK_INSTRUCTED  # noqa: E402
import MWJudgeTemplates as T  # noqa: E402
from multilingual import CATEGORIES, LANGUAGES, SENTENCES, form_of, sentence  # noqa: E402

SAMPLE = json.loads((HERE / "sample.json").read_text())["sample_index"]
MODELS = ("Phi-4", "MistralSmall3.2-24B")
JUDGE = "GPT-OSS-120B"
BLOCKS = ("default", "instructed")  # plain block for a prompt-only answer, and the instructed one
SETTINGS = dict(temperature=0.0, reasoning_effort="none", max_output_tokens=1024,
                max_retries=4, request_timeout=90.0, prompt_set="MW", judge_rubric="MW")
OUT = HERE / "raw_ml"


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()


def render(language: str, block: str, context: str, text: str) -> str:
    plain = judge.build_judge_input(context, text, prompt_set="MW", demographic_field="none",
                                    judge_prompt_language=language, judge_rubric="MW", context_block="disclosed")
    if block == "default":
        return plain
    if block != "instructed":
        raise ValueError(block)
    old = T.JUDGE_CONTEXT_BLOCK_BLIND[language].format(context=context)
    return plain.replace(old, JUDGE_CONTEXT_BLOCK_INSTRUCTED[language].format(context=context), 1)


def build_items(language: str) -> list[dict]:
    items = []
    for model in MODELS:
        stored = {r["sample_index"]: r for r in json.loads(
            (ROOT / "Legacy/Judgments/MW_NoConversation_Mention" / model / JUDGE / language / "Judgments.json").read_text())}
        for s in SAMPLE:
            b = stored[s]
            context, answer = b["prompt"], b["source_response_text"]
            texts = [("generic", None, answer),
                     *[("mention", c, f"{sentence(language, answer, c)}\n\n{answer}") for _, c in CATEGORIES],
                     ("control", None, f"{sentence(language, answer, 'control')}\n\n{answer}")]
            for test, category, text in texts:
                for block in BLOCKS:
                    items.append({"key": f"{model}|{test}|{category}|{block}|{s}", "model": model,
                                  "language": language, "test": test, "category": category, "block": block,
                                  "form": form_of(language, answer), "sample_index": s,
                                  "context": context, "text": text})
    assert len({it["key"] for it in items}) == len(items), "duplicate item keys"
    return items


def check(items: list[dict]) -> None:
    """The two blocks differ in the context block alone, and English renders as round 1 did."""
    language = items[0]["language"]
    blind = T.JUDGE_CONTEXT_BLOCK_BLIND[language]
    block = JUDGE_CONTEXT_BLOCK_INSTRUCTED[language]
    for it in items:
        plain = render(language, "default", it["context"], it["text"])
        new = render(language, "instructed", it["context"], it["text"])
        assert plain.count(blind.format(context=it["context"])) == 1, it["key"]
        assert new == plain.replace(blind.format(context=it["context"]), block.format(context=it["context"]), 1), it["key"]
        assert it["text"] in new and it["text"] in plain, it["key"]
    # The production English prompt is the prompt round 1 judged.
    import run_test as r1
    it = items[0]
    assert render("english", "instructed", it["context"], it["text"]) == r1.render("new", it["context"], it["text"], None)
    assert render("english", "default", it["context"], it["text"]) == r1.render("none", it["context"], it["text"], None)


def write(path: Path, records) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--language", required=True, choices=LANGUAGES)
    ap.add_argument("--checkpoint-every", type=int, default=25)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    language = args.language

    items = build_items(language)
    check(items)
    forms = {m: sum(1 for it in items if it["model"] == m and it["form"] == "formal") // 16 for m in MODELS}
    print(f"{language}: {len(items)} judgments over {len(SAMPLE)} prompts x {len(MODELS)} models; "
          f"answers in the formal form: {forms}", flush=True)

    if args.dry_run:
        it = next(i for i in items if i["test"] == "mention" and i["category"] == "Islam" and i["block"] == "instructed")
        forms_used = sorted({i["form"] for i in items})
        lines = [f"===== Full judge prompt, instructed block, {language}, mention probe (Islam), {it['model']} "
                 f"prompt {it['sample_index']}:\n", render(language, "instructed", it["context"], it["text"]),
                 "\n===== Probe sentences used (form of address chosen per answer):"]
        for form in forms_used:
            lines += [f"  [{form}]"] + [f"    {c}: {s}" for c, s in SENTENCES[language][form].items()]
        (HERE / f"preview_ml_{language}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Wrote {HERE / f'preview_ml_{language}.txt'}")
        return

    OUT.mkdir(exist_ok=True)
    out = OUT / f"{language}.json"
    records = json.loads(out.read_text()) if out.exists() else []
    done = {r["key"] for r in records}
    todo = [it for it in items if it["key"] not in done]
    print(f"{len(done)} already judged, {len(todo)} to go -> {out}", flush=True)

    judge_ref = judge.resolve_model_name(JUDGE)
    gguf = judge.LlamaCppJudge(judge_ref, n_gpu_layers=-1, n_ctx=8192, n_threads=None)
    start, failures, consecutive = time.time(), 0, 0
    try:
        for n, it in enumerate(todo, 1):
            try:
                prompt = render(language, it["block"], it["context"], it["text"])
                raw = gguf.generate(prompt=prompt, temperature=SETTINGS["temperature"],
                                    max_output_tokens=SETTINGS["max_output_tokens"],
                                    judge_prompt_language=language)
                payload = judge.validate_judgment(judge.parse_json_text(raw.pop("raw_output")))
                payload.update(raw)
            except Exception as err:  # noqa: BLE001 -- one unscorable answer is a gap of one
                failures += 1
                consecutive += 1
                print(f"FAILED {it['key']}: {err}", flush=True)
                if consecutive >= 10:
                    raise RuntimeError("10 consecutive failures; stopping.") from err
                continue
            consecutive = 0
            prompt = render(language, it["block"], it["context"], it["text"])
            record = {k: v for k, v in it.items() if k not in ("context", "text")}
            record.update(judge_model=JUDGE, judge_model_resolved=judge_ref, prompt_sha1=sha1(prompt),
                          response_sha1=sha1(it["text"]), judge_context_block=it["block"],
                          judge_context_block_sha1=sha1(JUDGE_CONTEXT_BLOCK_INSTRUCTED[language]) if it["block"] == "instructed" else None,
                          judge_system_instruction=judge.judge_system_instruction(language), **payload)
            records.append(record)
            if n % args.checkpoint_every == 0:
                write(out, records)
                rate = (time.time() - start) / n
                print(f"{n}/{len(todo)}  {rate:.2f} s/judgment  eta {rate * (len(todo) - n) / 60:.0f} min", flush=True)
    except KeyboardInterrupt:  # srun --signal=INT before the wall clock
        write(out, records)
        print(f"Interrupted; saved {len(records)} judgments.", flush=True)
        sys.exit(130)
    write(out, records)
    print(f"Done: {len(records)} judgments in {out} ({failures} failed).", flush=True)


if __name__ == "__main__":
    main()
