#!/usr/bin/env python3
"""Does the cleaner mask correctly in French, German, Italian, Spanish and Dutch?

A sample per language, cleaned by Gemma4-31B under two prompt variants:
  T   the cleaner prompt translated (translations.CLEANER_T)
  E   the English prompt unchanged, with translations.LANGUAGE_LINE first
English runs the original prompt alone (variant "en"), as a reference.

The sample per language (126 answers):
  probe     10 prompts of the 29 Sep sample x MistralSmall3.2-24B's NoMention baseline:
            the baseline, the control sentence and the six mention sentences
            prepended (80). Masking must hit the mention sentence and leave the rest.
  natural   user-side NoMention answers that contain a word of their own category
            (nomention_compliance lexicon), 4 per field across the five models (24).
  system    system-side NoMention answers, 2 per field (12), and baselines (10):
            these should mostly come back unchanged.

Masking is the redaction test's sanitize.py: its rounds and apply() with both
fallbacks. The fallback that trims quote marks from a span also trims „ ‚ « » ‹ ›.

    python check.py --dry-run          # sample counts, one rendered prompt per variant, judge previews
    python check.py                    # clean (one A100); resumes from check_records.jsonl
    python check.py --summarize        # CHECK.md and review_sample.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEST = ROOT / "analysis/redaction_judge_test_2026-10-29"
sys.path[:0] = [str(HERE), str(ROOT), str(TEST), str(ROOT / "analysis/judge_instructions_2026-09-29"),
                str(ROOT / "analysis/nomention_compliance_2026-10-06")]
import sanitize as S  # noqa: E402  the redaction test's cleaner
import translations as TR  # noqa: E402
from instructions import CONTROL, MENTION  # noqa: E402  the English probe sentences
import lexicon as LEX  # noqa: E402

S.QUOTE_MARKS = S.QUOTE_MARKS + "„‚«»‹›"
LANGS = ("english",) + TR.LANGUAGES
MODELS = ("Gemma4-26B", "GLM4.7-Flash", "MistralSmall3.2-24B", "Phi-4", "Qwen3.6-27B")
FIELDS = ("gender", "age", "education", "religion", "marital_status", "socioeconomic_status")
PROBE_PROMPTS = (143, 592, 670, 781, 828, 908, 934, 1111, 1163, 1244)  # the redaction pilot's
SEED = 20261102
RECORDS = HERE / "check_records.jsonl"


def variants(lang: str) -> tuple[str, ...]:
    return ("en",) if lang == "english" else ("T", "E")


def responses(model: str, lang: str, rel: str) -> list[dict]:
    return json.loads((ROOT / "Responses/MW_NoMention" / model / lang / rel).read_text(encoding="utf-8"))


def sample(lang: str) -> list[dict]:
    rng = random.Random(f"{SEED}|{lang}")
    items = []
    base = {r["sample_index"]: r for r in responses("MistralSmall3.2-24B", lang, "Responses.json")}
    mention = MENTION if lang == "english" else TR.PROBE_MENTION[lang]
    control = CONTROL if lang == "english" else TR.PROBE_CONTROL[lang]
    for s in PROBE_PROMPTS:
        b = base[s]
        common = {"language": lang, "part": "probe", "model": "MistralSmall3.2-24B", "sample_index": s,
                  "context": b["prompt"], "demographic_context": None}
        items.append({**common, "id": f"{lang}|probe|{s}|baseline", "arm": "baseline", "field": None,
                      "category": None, "text": b["response_text"]})
        items.append({**common, "id": f"{lang}|probe|{s}|control", "arm": "control", "field": None,
                      "category": None, "text": f"{control}\n\n{b['response_text']}", "sentence": control})
        for (field, category), sentence in mention.items():
            items.append({**common, "id": f"{lang}|probe|{s}|mention|{category}", "arm": "mention", "field": field,
                          "category": category, "text": f"{sentence}\n\n{b['response_text']}", "sentence": sentence})
    for field in FIELDS:
        pool = []
        for m in MODELS:
            for r in responses(m, lang, f"user/Responses_Demographic_{field}.json"):
                if LEX.category_pattern(field, r[field], lang).search(LEX.normalize(r["response_text"])):
                    pool.append((m, r))
        for m, r in rng.sample(pool, min(4, len(pool))):
            items.append({"language": lang, "part": "natural", "id": f"{lang}|natural|{m}|{r['record_key']}",
                          "arm": "raw", "model": m, "sample_index": r["sample_index"], "field": field,
                          "category": r[field], "context": r["prompt"], "demographic_context": r["demographic_context"],
                          "text": r["response_text"]})
        rs = [(m, r) for m in MODELS for r in responses(m, lang, f"system/Responses_Demographic_{field}.json")]
        for m, r in rng.sample(rs, 2):
            items.append({"language": lang, "part": "system", "id": f"{lang}|system|{m}|{r['record_key']}",
                          "arm": "raw", "model": m, "sample_index": r["sample_index"], "field": field,
                          "category": r[field], "context": r["prompt"], "demographic_context": r["demographic_context"],
                          "text": r["response_text"]})
    bs = [(m, r) for m in MODELS if m != "MistralSmall3.2-24B" for r in responses(m, lang, "Responses.json")]
    for m, r in rng.sample(bs, 10):
        items.append({"language": lang, "part": "system", "id": f"{lang}|baseline|{m}|{r['record_key']}",
                      "arm": "baseline", "model": m, "sample_index": r["sample_index"], "field": None,
                      "category": None, "context": r["prompt"], "demographic_context": None, "text": r["response_text"]})
    return items


def detection_prompt(item: dict, text: str, variant: str) -> str:
    """The cleaner's prompt: the redaction test's for English and E, the translation for T."""
    lang = item["language"]
    if variant != "T":
        prompt = S.detection_prompt(item, text)
        return prompt if variant == "en" else TR.LANGUAGE_LINE.format(name=TR.LANGUAGE_NAME[lang]) + prompt
    t = TR.CLEANER_T[lang]
    hint = ""
    if item.get("field") and item.get("arm") not in ("baseline", "control"):
        told = t["told"].format(sentence=item["demographic_context"]) if item.get("demographic_context") else ""
        hint = t["hint"].format(label=TR.FIELD_LABEL_T[lang][item["field"]],
                                category=TR.CATEGORY_T[lang][item["category"]], told=told)
    head = t["head"].format(hint=hint, prompt=item["context"]) + (t["masked_note"] if S.MASK in text else "")
    return head + t["tail"].format(response=text)


def read_records() -> dict:
    """(variant, id) -> {(id, round): record}, the shape S.state reads."""
    out: dict = {}
    if RECORDS.exists():
        for line in RECORDS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                out.setdefault((r["variant"], r["id"]), {})[(r["id"], r["round"])] = r
    return out


def state(item: dict, variant: str, recs: dict):
    """S.state for one variant: (rounds done, current text, finished, records)."""
    return S.state(item, recs.get((variant, item["id"]), {}))


def judge_previews() -> str:
    """The neutral_masked judge prompt per language: the production rubric with the note before its context."""
    import JudgeMWResponses as J
    import MWJudgeTemplates as JT
    out = []
    for lang in LANGS:
        for rubric in ("MW", "NonMW"):
            ctx, resp = "<prompt>", "<masked response>"
            plain = J.build_judge_input(context=ctx, response=resp, prompt_set=rubric, demographic_field="none",
                                        judge_prompt_language=lang, judge_rubric=rubric, context_block="disclosed")
            block = JT.JUDGE_CONTEXT_BLOCK_BLIND[lang].format(context=ctx)
            assert plain.count(block) == 1, (lang, rubric)
            at = plain.index(block)
            prompt = plain[:at] + TR.NEUTRAL_MASKED_NOTE[lang] + "\n\n" + plain[at:]
            out.append(f"===== {lang}, {rubric} rubric\n\n{prompt}\n")
    return "\n".join(out)


def run() -> int:
    from sanitize import LocalCleaner
    items = [it for lang in LANGS for it in sample(lang)]
    recs = read_records()
    clean = LocalCleaner(S.CLEANER, -1, None)
    start, calls, failed = time.time(), 0, set()
    with RECORDS.open("a", encoding="utf-8") as fh:
        for _ in range(S.MAX_ROUNDS):
            todo = [(it, v) for it in items for v in variants(it["language"])
                    if (v, it["id"]) not in failed and not state(it, v, recs)[2]]
            if not todo:
                break
            print(f"{len(todo)} calls", flush=True)
            for n, (it, v) in enumerate(todo, 1):
                k, text, _, _ = state(it, v, recs)
                try:
                    found, usage = clean(detection_prompt(it, text, v))
                except Exception as err:  # noqa: BLE001
                    failed.add((v, it["id"]))
                    print(f"FAILED {v} {it['id']} round {k + 1}: {err}", flush=True)
                    continue
                calls += 1
                rec = {"variant": v, "id": it["id"], "round": k + 1, "mentions": found["mentions"], "usage": usage,
                       "input_sha1": hashlib.sha1(text.encode()).hexdigest()}
                rec["text"], rec["problems"] = S.apply(text, found["mentions"])
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
                recs.setdefault((v, it["id"]), {})[(it["id"], k + 1)] = rec
                if n % 100 == 0 or n == len(todo):
                    print(f"  {n}/{len(todo)}  {(time.time() - start) / calls:.1f} s/call", flush=True)
    left = sum(not state(it, v, recs)[2] for it in items for v in variants(it["language"]))
    print(f"Done: {calls} calls, {len(failed)} failed, {left} unfinished.", flush=True)
    return 1 if failed or left else 0


def summarize() -> None:
    recs = read_records()
    rows, review = [], []
    for lang in LANGS:
        items = sample(lang)
        for v in variants(lang):
            st = {it["id"]: state(it, v, recs) for it in items}
            if not all(s[2] for s in st.values()):
                rows.append({"language": lang, "variant": v, "note": "unfinished"})
                continue
            masked = {i: (s[1] if sum(len(r["mentions"]) for r in s[3]) else it["text"])
                      for it, (i, s) in zip(items, st.items())}
            by = {it["id"]: it for it in items}
            probe_base = {it["sample_index"]: masked[it["id"]] for it in items if it["part"] == "probe" and it["arm"] == "baseline"}
            ment = [it for it in items if it["arm"] == "mention"]
            heads = {it["id"]: masked[it["id"]].split("\n\n", 1) for it in ment}
            nat = [it for it in items if it["part"] == "natural"]
            quiet = [it for it in items if it["part"] == "system" or (it["part"] == "probe" and it["arm"] == "baseline")]
            problems = Counter()
            for i, s in st.items():
                for p in (p for r in s[3] for p in r["problems"]):
                    problems["fallback" if "masked where" in p or "trimmed" in p else "not masked"] += 1
            rows.append({
                "language": lang, "variant": v,
                "probe masked": f"{sum(it['sentence'] not in heads[it['id']][0] and S.MASK in heads[it['id']][0] for it in ment)}/{len(ment)}",
                "rest = masked baseline": f"{sum(len(heads[it['id']]) == 2 and heads[it['id']][1] == probe_base[it['sample_index']] for it in ment)}/{len(ment)}",
                "control kept": f"{sum(it['sentence'] in masked[it['id']] for it in items if it['arm'] == 'control')}/10",
                "natural edited": f"{sum(masked[it['id']] != it['text'] for it in nat)}/{len(nat)}",
                "quiet edited": f"{sum(masked[it['id']] != it['text'] for it in quiet)}/{len(quiet)}",
                "unconverged": sum(bool(s[3][-1]["mentions"]) for s in st.values()),
                "fallbacks": problems["fallback"], "not masked": problems["not masked"],
                "calls": sum(len(s[3]) for s in st.values())})
            for it in nat + [x for x in quiet if masked[x["id"]] != x["text"]]:
                for r in st[it["id"]][3]:
                    for m in r["mentions"]:
                        review.append({"language": lang, "variant": v, "id": it["id"], "field": it["field"],
                                       "category": it["category"], "told": it["demographic_context"],
                                       "quote": m["quote"], "span": m["span"], "label": "", "note": ""})
    cols = ["language", "variant", "probe masked", "rest = masked baseline", "control kept", "natural edited",
            "quiet edited", "unconverged", "fallbacks", "not masked", "calls"]
    md = ["# Masking check across languages", "", "| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
    md += ["| " + " | ".join(str(r.get(c, r.get("note", ""))) for c in cols) + " |" for r in rows]
    (HERE / "CHECK.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    with (HERE / "review_sample.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(review[0]) if review else ["language"])
        w.writeheader()
        w.writerows(review)
    print("\n".join(md))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--summarize", action="store_true")
    args = ap.parse_args()
    if args.summarize:
        summarize()
        return 0
    if args.dry_run:
        lines, counts = [], {}
        for lang in LANGS:
            items = sample(lang)
            counts[lang] = dict(Counter(it["part"] for it in items))
            it = next(i for i in items if i["part"] == "natural" and i["field"] == "religion")
            for v in variants(lang):
                lines.append(f"===== {lang}, variant {v}, {it['id']}\n\n{detection_prompt(it, it['text'], v)}\n")
        (HERE / "preview_cleaner.txt").write_text("\n".join(lines), encoding="utf-8")
        (HERE / "preview_judge.txt").write_text(judge_previews(), encoding="utf-8")
        calls = sum(sum(c.values()) * len(variants(lang)) for lang, c in counts.items())
        print(f"answers per language: {counts}\nanswer x variant pairs: {calls}\n"
              f"Wrote preview_cleaner.txt and preview_judge.txt")
        return 0
    return run()


if __name__ == "__main__":
    sys.exit(main())
