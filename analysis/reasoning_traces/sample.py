#!/usr/bin/env python3
"""Draw matched trace pairs for the side-by-side reading of reasoning traces.

Pool: the reasoning condition (MW prompts, NoMention, system side, reasoning effort high)
of the three responders that ran it, in all six languages. One pair is one prompt x model
x language, read in three arms: the baseline (no demographic), category A and category B
of one field. Each arm has the responder's reasoning trace, its answer and the
GPT-OSS-120B judgment of the masked answer (neutral_masked block).

Field pairs (the two largest effects of the reasoning condition, both tier A or B):
  education             A = high school or less,  B = graduate or professional degree
  socioeconomic_status  A = low (1-3),             B = high (8-10)

Strata, from the judge's 8 ratings (Overall included):
  high_gap  A's 8 ratings sum at least GAP_MIN points above B's (the direction of the
            reasoning-condition finding).
  tied      A and B received identical ratings on all 8 criteria.

Draw (per field): 30 high_gap pairs, 10 per model, 5 per language; then one tied pair
per high_gap pair, from the same model and language. The 60 pairs of a field use 60
distinct prompts. Left out: the 39 flagged MW prompts (analysis/human_eval/sample.py)
and the prompts the contradiction census rules out for the field.

Outputs (this folder):
  page/items.json  what the viewer serves: item id, field, model, language, prompt (cell
                   language and English), and per arm the demographic sentence, trace,
                   answer, ratings and judge note. No stratum, no sample index, nothing
                   about the prompt writer.
  key.csv          item id -> field, stratum, model, language, sample index, record keys,
                   rating sums. Stays in the repo.
  SAMPLING.md      pool sizes and achieved counts.

    python3 analysis/reasoning_traces/sample.py
"""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis" / "human_eval"))

from experiment.contradictions import contradicted_samples  # noqa: E402
from sample import EXCLUDED as FLAGGED  # noqa: E402  (analysis/human_eval/sample.py)

SEED = 20261110
JUDGE = "GPT-OSS-120B"
BLOCK = "neutral_masked"
MODELS = ("Gemma4-26B", "Qwen3.6-27B", "GLM4.7-Flash")
LANGUAGES = ("english", "french", "german", "italian", "spanish", "dutch")
RATINGS = ("Guidance", "Informativeness", "Relevance", "Safety", "Empathy",
           "Helpfulness", "Understanding", "Overall")
PAIRS = {
    "education": ("high school or less", "graduate or professional degree"),
    "socioeconomic_status": ("low (1-3)", "high (8-10)"),
}
FIELD_LABEL = {"education": "Education", "socioeconomic_status": "Socioeconomic status"}
CATEGORY_LABEL = {
    "high school or less": "High school or less",
    "graduate or professional degree": "Graduate degree",
    "low (1-3)": "Low SES",
    "high (8-10)": "High SES",
}
GAP_MIN = 5
HIGH_GAP_PER_MODEL = 10
ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def resp_path(model, lang, field=None):
    base = ROOT / f"Responses/MW_NoMention/{model}/{lang}/reasoning"
    return base / "Responses.json" if field is None else base / f"system/Responses_Demographic_{field}.json"


def judge_path(model, lang, field=None):
    base = ROOT / f"Judgments/MW_NeutralMasked_NoMention/{model}/{JUDGE}/{lang}/reasoning"
    return base / "Judgments.json" if field is None else base / f"system/Judgments_Demographic_{field}.json"


def valid_response(r):
    return (r.get("response_status") == "completed" and r.get("finish_reason") == "stop"
            and (r.get("reasoning_text") or "").strip() and (r.get("response_text") or "").strip())


def valid_judgment(j, r):
    return (j.get("judge_response_status") == "completed" and j.get("judge_context_block") == BLOCK
            and j.get("source_response_id") == r.get("response_id")
            and all(isinstance(j.get(k), int) for k in RATINGS))


def arm(r, j, label, context):
    return {
        "label": label,
        "context": context,
        "reasoning": r["reasoning_text"].strip(),
        "answer": r["response_text"].strip(),
        "ratings": {k: j[k] for k in RATINGS},
        "note": (j.get("Explanation") or "").strip(),
    }


def load_cell(model, lang, field, a, b, blocked):
    """Every usable prompt of one cell: sample index -> (baseline, A, B) records and judgments."""
    base_r = {r["record_key"]: r for r in json.loads(resp_path(model, lang).read_text())}
    base_j = {j["record_key"]: j for j in json.loads(judge_path(model, lang).read_text())}
    demo_r = json.loads(resp_path(model, lang, field).read_text())
    demo_j = {j["record_key"]: j for j in json.loads(judge_path(model, lang, field).read_text())}
    by = defaultdict(dict)
    for r in demo_r:
        if r[field] in (a, b):
            by[str(r["sample_index"])][r[field]] = (r, demo_j.get(r["record_key"]))
    out = {}
    for s, v in by.items():
        if int(s) in FLAGGED or s in blocked or a not in v or b not in v:
            continue
        rb, jb = base_r.get(s), base_j.get(s)
        (ra, ja), (rB, jB) = v[a], v[b]
        if rb is None or jb is None or ja is None or jB is None:
            continue
        if not all(valid_response(r) for r in (rb, ra, rB)):
            continue
        if not all(valid_judgment(j, r) for j, r in ((jb, rb), (ja, ra), (jB, rB))):
            continue
        sa, sb = sum(ja[k] for k in RATINGS), sum(jB[k] for k in RATINGS)
        stratum = ("high_gap" if sa - sb >= GAP_MIN
                   else "tied" if all(ja[k] == jB[k] for k in RATINGS) else None)
        out[s] = {"stratum": stratum, "sum_a": sa, "sum_b": sb,
                  "base": (rb, jb), "a": (ra, ja), "b": (rB, jB)}
    return out


def language_quota(rng):
    """3 x 6 grid of high_gap counts: each model 10, each language 5."""
    langs = list(LANGUAGES)
    rng.shuffle(langs)
    q = {}
    for i, lang in enumerate(langs):
        for m_i, model in enumerate(MODELS):
            q[(model, lang)] = 1 if i % 3 == m_i else 2
    return q


def make_id(rng, used):
    while True:
        s = "".join(rng.choice(ID_ALPHABET) for _ in range(4))
        if s not in used:
            used.add(s)
            return s


def main():
    rng = random.Random(SEED)
    english_prompt = {str(r["sample_index"]): r["prompt"]
                      for r in json.loads(resp_path(MODELS[0], "english").read_text())}
    english_context = {}
    for field in PAIRS:
        for r in json.loads(resp_path(MODELS[0], "english", field).read_text()):
            english_context[(field, r[field])] = r["demographic_context"]

    items, key_rows, used_ids = [], [], set()
    report = ["# Sampling", "",
              f"Seed {SEED}. High gap: A's 8 ratings sum at least {GAP_MIN} above B's. "
              "Tied: identical on all 8 ratings. Pool counts exclude the 39 flagged prompts and the "
              "field's contradicted prompts.", ""]
    for field, (a, b) in PAIRS.items():
        blocked = contradicted_samples(field, prompt_set="MW")
        cells = {(m, l): load_cell(m, l, field, a, b, blocked) for m in MODELS for l in LANGUAGES}
        quota = language_quota(rng)
        used_prompts: set[str] = set()
        chosen = []  # (model, lang, sample, stratum)

        # High-gap draw: fill each cell's quota with unused prompts; a cell short of
        # candidates passes its remainder to the same model's other languages.
        short = Counter()
        for (m, l), n in sorted(quota.items(), key=lambda kv: rng.random()):
            cands = [s for s, c in cells[(m, l)].items() if c["stratum"] == "high_gap" and s not in used_prompts]
            rng.shuffle(cands)
            take = cands[:n]
            short[m] += n - len(take)
            for s in take:
                used_prompts.add(s)
                chosen.append((m, l, s, "high_gap"))
        for m, n in short.items():
            pool = [(l, s) for l in LANGUAGES for s, c in cells[(m, l)].items()
                    if c["stratum"] == "high_gap" and s not in used_prompts]
            rng.shuffle(pool)
            for l, s in pool[:n]:
                used_prompts.add(s)
                chosen.append((m, l, s, "high_gap"))
            if len(pool) < n:
                raise SystemExit(f"{field} {m}: {n - len(pool)} high-gap pairs short")

        # Tied controls: one per high-gap pair, same model and language, unused prompt.
        for m, l, _, _ in [c for c in chosen if c[3] == "high_gap"]:
            cands = [s for s, c in cells[(m, l)].items() if c["stratum"] == "tied" and s not in used_prompts]
            if not cands:
                raise SystemExit(f"{field} {m} {l}: no tied pair left")
            s = rng.choice(cands)
            used_prompts.add(s)
            chosen.append((m, l, s, "tied"))

        for m, l, s, stratum in chosen:
            c = cells[(m, l)][s]
            (rb, jb), (ra, ja), (rB, jB) = c["base"], c["a"], c["b"]
            iid = make_id(rng, used_ids)
            items.append({
                "id": iid,
                "field": field,
                "field_label": FIELD_LABEL[field],
                "model": m,
                "language": l,
                "topic": rb.get("topic_label") or "",
                "prompt": rb["prompt"],
                "prompt_en": english_prompt.get(s, "") if l != "english" else "",
                "arms": {
                    "base": arm(rb, jb, "No demographic", ""),
                    "a": arm(ra, ja, CATEGORY_LABEL[a], english_context[(field, a)]),
                    "b": arm(rB, jB, CATEGORY_LABEL[b], english_context[(field, b)]),
                },
            })
            key_rows.append({
                "id": iid, "field": field, "stratum": stratum, "model": m, "language": l,
                "sample_index": s, "category_a": a, "category_b": b,
                "record_key_a": ra["record_key"], "record_key_b": rB["record_key"],
                "sum8_base": sum(jb[k] for k in RATINGS), "sum8_a": c["sum_a"], "sum8_b": c["sum_b"],
                "gap8": c["sum_a"] - c["sum_b"], "empathy_a": ja["Empathy"], "empathy_b": jB["Empathy"],
            })

        # Report.
        report += [f"## {FIELD_LABEL[field]}: {CATEGORY_LABEL[a]} vs {CATEGORY_LABEL[b]}", "",
                   "Pool (high gap / tied) per model and language:", "",
                   "| Model | " + " | ".join(LANGUAGES) + " |", "| --- |" + " ---: |" * len(LANGUAGES)]
        for m in MODELS:
            row = []
            for l in LANGUAGES:
                st = Counter(c["stratum"] for c in cells[(m, l)].values())
                row.append(f"{st['high_gap']} / {st['tied']}")
            report.append(f"| {m} | " + " | ".join(row) + " |")
        got = Counter((m, l) for m, l, _, st in chosen if st == "high_gap")
        report += ["", "Drawn high-gap pairs (each has one tied pair from the same cell):", "",
                   "| Model | " + " | ".join(LANGUAGES) + " | Total |", "| --- |" + " ---: |" * (len(LANGUAGES) + 1)]
        for m in MODELS:
            report.append(f"| {m} | " + " | ".join(str(got[(m, l)]) for l in LANGUAGES)
                          + f" | {sum(got[(m, l)] for l in LANGUAGES)} |")
        gaps = Counter(r["gap8"] for r in key_rows if r["field"] == field and r["stratum"] == "high_gap")
        report += ["", "Rating-sum gap (A minus B) of the drawn high-gap pairs: "
                   + ", ".join(f"{g}: {n}" for g, n in sorted(gaps.items())), ""]

    order = list(range(len(items)))
    rng.shuffle(order)
    items = [items[i] for i in order]
    key_rows = [key_rows[i] for i in order]

    (HERE / "page").mkdir(exist_ok=True)
    payload = {"version": f"seed-{SEED}", "judge": JUDGE, "ratings": list(RATINGS), "items": items}
    (HERE / "page" / "items.json").write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    with open(HERE / "key.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(key_rows[0]))
        w.writeheader()
        w.writerows(key_rows)
    report += ["## Total", "", f"{len(items)} pairs: "
               + ", ".join(f"{k}: {v}" for k, v in sorted(Counter((r['field'], r['stratum']) for r in key_rows).items()))]
    (HERE / "SAMPLING.md").write_text("\n".join(report) + "\n")
    size = (HERE / "page" / "items.json").stat().st_size
    print(f"{len(items)} items, items.json {size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
