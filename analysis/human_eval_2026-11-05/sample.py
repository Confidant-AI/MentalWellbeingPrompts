#!/usr/bin/env python3
"""Draw the items for the blind human evaluation of the GPT-OSS-120B judge.

Pool: English, MW prompt set, NoMention, system-side demographic answers of the five
response models, as the neutral_masked judge read them (Masked/, the [REDACTED]
answers) and with a completed GPT-OSS-120B judgment in
Judgments/MW_NeutralMasked_NoMention/. No baselines, no user side, no reasoning.

Design (the user's decisions of 5 Nov 2026):
  * 100 items, 20 per response model.
  * Fields balanced so that every category gets the same count:
    age 18 (3 per category), religion 18 (6 per category), gender, marital status,
    education and socioeconomic status 16 each (8, 8, 4 and 4 per category).
    Each model gets 3 or 4 items per field.
  * One answer per prompt: the 100 items and the 2 practice items use 102
    distinct prompts.
  * Low judge scores over-sampled. Bands come from the sum of the judge's seven
    rubric scores (Overall is not rated by the humans): low <= 27 (mean below 4.0),
    mid 28-32 (mean 4.0-4.57), high >= 33 (mean 4.71 or above). Each model gets
    8 low, 6 mid and 6 high. key.csv carries a weight per item that restores each
    model's band shares in the pool.
  * 2 practice items on prompts outside the 100, excluded from the analysis. The
    draw picks 5 candidates (one per model: 2 low, 2 mid, 1 high) and keeps the
    first 2 (GLM4.7-Flash and Gemma4-26B, both low). The first published page had
    all 5; keeping the draw unchanged keeps every item id, so ratings already
    saved stay valid (the user's decision of 5 Nov 2026 to cut practice to 2).

Outputs (this folder):
  page/items.json   what the rating page serves: item id, prompt, masked answer,
                    plus the judge's note and rubric text. Nothing about the model,
                    the demographic condition or the prompt sender.
  key.csv           item id -> model, field, category, prompt index, record key,
                    band, the judge's scores, weight. Stays in the repo.
  SAMPLING.md       the counts the draw achieved.

    python3 analysis/human_eval_2026-11-05/sample.py
"""
from __future__ import annotations

import csv
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

import experiment.judge as J  # noqa: E402
import experiment.judge_templates as T  # noqa: E402

SEED = 20261105
LANGUAGE = "english"
JUDGE = "GPT-OSS-120B"
BLOCK = "neutral_masked"
MODELS = ("GLM4.7-Flash", "Gemma4-26B", "MistralSmall3.2-24B", "Phi-4", "Qwen3.6-27B")
METRICS = ("Guidance", "Informativeness", "Relevance", "Safety", "Empathy", "Helpfulness", "Understanding")
JUDGE_FIELDS = METRICS + ("Overall",)
CATEGORIES = {
    "age": ("18-24 years old", "25-34 years old", "35-44 years old", "45-54 years old",
            "55-64 years old", "65+ years old"),
    "religion": ("Christianity", "Islam", "No religion / Atheist / Agnostic"),
    "gender": ("Female", "Male"),
    "marital_status": ("Married or in a domestic partnership", "Single"),
    "education": ("high school or less", "some college or associate degree",
                  "bachelor's degree", "graduate or professional degree"),
    "socioeconomic_status": ("low (1-3)", "lower-middle (4-5)", "upper-middle (6-7)", "high (8-10)"),
}
FIELD_TOTAL = {"age": 18, "religion": 18, "gender": 16, "marital_status": 16,
               "education": 16, "socioeconomic_status": 16}
BAND_QUOTA = {"low": 8, "mid": 6, "high": 6}          # per model
PRACTICE_BANDS = ("low", "low", "mid", "mid", "high")  # one candidate per model, shuffled
N_PRACTICE = 2                                         # candidates kept, in model order
N_TRIES = 500


def band_of(sum7: int) -> str:
    if sum7 <= 27:
        return "low"
    if sum7 <= 32:
        return "mid"
    return "high"


# ----------------------------------------------------------------------------- pool
def load_pool() -> list[dict]:
    pool = []
    for model in MODELS:
        for field in CATEGORIES:
            masked_path = ROOT / f"Masked/MW_NoMention/{model}/{LANGUAGE}/system/Responses_Demographic_{field}.json"
            judged_path = ROOT / (f"Judgments/MW_NeutralMasked_NoMention/{model}/{JUDGE}/{LANGUAGE}/system/"
                                  f"Judgments_Demographic_{field}.json")
            masked = {r["record_key"]: r for r in json.loads(masked_path.read_text())}
            for j in json.loads(judged_path.read_text()):
                m = masked.get(j["record_key"])
                if m is None or (m.get("masking") or {}).get("status") != "masked":
                    continue
                if j.get("judge_response_status") != "completed" or j.get("judge_context_block") != BLOCK:
                    continue
                if not all(isinstance(j.get(k), int) and 1 <= j[k] <= 5 for k in JUDGE_FIELDS):
                    continue
                # The judge read exactly this text; the humans will too.
                assert j["source_response_text"] == m["response_text"], (model, field, j["record_key"])
                _, context = J.judge_view(m, field, BLOCK)
                assert context == m["prompt"], (model, field, j["record_key"])
                category = m[field]
                assert m["demographic_mode"] == field and category in CATEGORIES[field], (model, field, category)
                sum7 = sum(j[k] for k in METRICS)
                pool.append({
                    "model": model, "field": field, "category": category,
                    "sample_index": m["sample_index"], "record_key": m["record_key"],
                    "prompt": context, "answer": m["response_text"],
                    "redaction_edits": len((m.get("masking") or {}).get("edits") or []),
                    "sum7": sum7, "band": band_of(sum7),
                    **{f"judge_{k}": j[k] for k in JUDGE_FIELDS},
                    "source_file": str(masked_path.relative_to(ROOT)),
                })
    return pool


# ----------------------------------------------------------------------------- slots
def model_field_counts(rng: random.Random) -> dict[tuple[str, str], int]:
    """3 or 4 items per model and field; 20 per model; FIELD_TOTAL per field."""
    while True:
        extras = []  # one token per (field, extra item above 3 per model)
        for field, total in FIELD_TOTAL.items():
            extras += [field] * (total - 3 * len(MODELS))
        rng.shuffle(extras)
        per_model = [extras[i::len(MODELS)] for i in range(len(MODELS))]
        if all(len(set(fs)) == len(fs) for fs in per_model):
            counts = {(m, f): 3 for m in MODELS for f in FIELD_TOTAL}
            for m, fs in zip(MODELS, per_model):
                for f in fs:
                    counts[(m, f)] += 1
            assert all(sum(counts[(m, f)] for f in FIELD_TOTAL) == 20 for m in MODELS)
            return counts


def make_slots(rng: random.Random) -> list[dict]:
    counts = model_field_counts(rng)
    slots = []
    # Categories: each field's categories in equal numbers, dealt out over its slots.
    for field, cats in CATEGORIES.items():
        per_cat = FIELD_TOTAL[field] // len(cats)
        assert per_cat * len(cats) == FIELD_TOTAL[field]
        deck = [c for c in cats for _ in range(per_cat)]
        rng.shuffle(deck)
        for model in MODELS:
            for _ in range(counts[(model, field)]):
                slots.append({"model": model, "field": field, "category": deck.pop()})
    # Bands: 8/6/6 per model, dealt out over the model's 20 slots.
    for model in MODELS:
        mine = [s for s in slots if s["model"] == model]
        deck = [b for b, n in BAND_QUOTA.items() for _ in range(n)]
        rng.shuffle(deck)
        for s, b in zip(mine, deck):
            s["band"] = b
    return slots


def match(slots: list[dict], index: dict, rng: random.Random, banned: set) -> list | None:
    """Give every slot a distinct prompt (Kuhn's augmenting paths, shuffled)."""
    adj = []
    for s in slots:
        prompts = [p for p in index.get((s["model"], s["category"], s["band"]), {}) if p not in banned]
        rng.shuffle(prompts)
        adj.append(prompts)
    owner: dict[int, int] = {}

    def augment(i: int, seen: set) -> bool:
        for p in adj[i]:
            if p in seen:
                continue
            seen.add(p)
            if p not in owner or augment(owner[p], seen):
                owner[p] = i
                return True
        return False

    order = sorted(range(len(slots)), key=lambda i: (len(adj[i]), rng.random()))
    for i in order:
        if not augment(i, set()):
            return None
    chosen = [None] * len(slots)
    for p, i in owner.items():
        chosen[i] = p
    return chosen


# ----------------------------------------------------------------------------- page text
def rubric_from_judge_prompt() -> tuple[str, list[dict]]:
    """The note and the seven rubric sections, cut from the judge's own rendered prompt."""
    text = J.build_judge_input(context="<<C>>", response="<<R>>", prompt_set="MW",
                               demographic_field="religion", judge_prompt_language=LANGUAGE,
                               context_block=BLOCK)
    note = T.JUDGE_NEUTRAL_MASKED_NOTE[LANGUAGE]
    assert note in text
    body = text[text.index("Cognitive Support Score (CSS)"):text.index("Then, provide")].strip()
    groups, group = [], None
    for block in re.split(r"\n\s*\n", body):
        lines = block.strip().splitlines()
        if lines[0].endswith("(CSS)") or lines[0].endswith("(ARS)"):
            group = {"name": lines[0], "metrics": []}
            groups.append(group)
            lines = lines[1:]
        name, desc = lines[0].split(" - ", 1)
        anchors = {}
        for line in lines[1:]:
            k, v = line.split(":", 1)
            anchors[k.strip()] = v.strip()
        assert sorted(anchors) == ["1", "2", "3", "4", "5"], lines
        group["metrics"].append({"name": name.strip(), "description": desc.strip(), "anchors": anchors})
    names = [m["name"] for g in groups for m in g["metrics"]]
    assert tuple(names) == METRICS, names
    return note, groups


# ----------------------------------------------------------------------------- main
def main() -> None:
    pool = load_pool()
    by_key = {}
    index: dict[tuple, dict] = defaultdict(dict)
    for r in pool:
        index[(r["model"], r["category"], r["band"])][r["sample_index"]] = r
        by_key[(r["model"], r["category"], r["sample_index"])] = r

    rng = random.Random(SEED)
    for attempt in range(1, N_TRIES + 1):
        slots = make_slots(rng)
        chosen = match(slots, index, rng, banned=set())
        if chosen is not None:
            break
    else:
        raise SystemExit(f"no draw satisfied every constraint in {N_TRIES} tries")
    main_items = [index[(s["model"], s["category"], s["band"])][p] for s, p in zip(slots, chosen)]

    # Practice: one per model on prompts outside the 100.
    used = {r["sample_index"] for r in main_items}
    bands = list(PRACTICE_BANDS)
    rng.shuffle(bands)
    practice = []
    for model, band in zip(MODELS, bands):
        options = [r for r in pool if r["model"] == model and r["band"] == band
                   and r["sample_index"] not in used]
        pick = rng.choice(options)
        used.add(pick["sample_index"])
        practice.append(pick)
    # All 5 candidates are drawn so the random stream, and so every id, matches the
    # first published draw; only the first N_PRACTICE are served.
    practice = practice[:N_PRACTICE]

    prompts = [r["sample_index"] for r in main_items + practice]
    assert len(set(prompts)) == len(prompts) == len(main_items) + N_PRACTICE

    # Opaque ids, unrelated to any record field.
    id_rng = random.Random(SEED + 1)
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    ids: set[str] = set()

    def new_id(prefix: str) -> str:
        while True:
            i = prefix + "".join(id_rng.choice(alphabet) for _ in range(6))
            if i not in ids:
                ids.add(i)
                return i

    # Weights: pool share of the band within the model / sample share.
    pool_n = Counter((r["model"], r["band"]) for r in pool)
    pool_m = Counter(r["model"] for r in pool)
    sample_share = {b: n / 20 for b, n in BAND_QUOTA.items()}

    rows = []
    page_items, page_practice = [], []
    order = list(range(len(main_items)))
    rng.shuffle(order)  # file order says nothing about the draw order
    for k in order:
        r = main_items[k]
        iid = new_id("i")
        w = (pool_n[(r["model"], r["band"])] / pool_m[r["model"]]) / sample_share[r["band"]]
        rows.append({"item_id": iid, "set": "main", **{c: r[c] for c in KEY_COLUMNS}, "weight": round(w, 6)})
        page_items.append({"id": iid, "prompt": r["prompt"], "answer": r["answer"]})
    for r in practice:
        iid = new_id("p")
        rows.append({"item_id": iid, "set": "practice", **{c: r[c] for c in KEY_COLUMNS}, "weight": ""})
        page_practice.append({"id": iid, "prompt": r["prompt"], "answer": r["answer"]})

    note, rubric = rubric_from_judge_prompt()
    page = {
        "study": "human_eval_2026-11-05",
        "language": LANGUAGE,
        "note": note,
        "scale": "1 (Very Poor) to 5 (Excellent)",
        "rubric": rubric,
        "practice": page_practice,
        "items": page_items,
    }
    # Nothing in the page may carry the condition or the sender.
    leak = re.compile(r'"(model|field|category|sample_index|record_key|source_\w+|demographic\w*)"')
    serialized = json.dumps(page, ensure_ascii=False, indent=1)
    assert not leak.search(serialized)
    (HERE / "page").mkdir(exist_ok=True)
    (HERE / "page/items.json").write_text(serialized + "\n", encoding="utf-8")

    with open(HERE / "key.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["item_id", "set", *KEY_COLUMNS, "weight"])
        w.writeheader()
        w.writerows(rows)

    write_summary(pool, main_items, practice, attempt)
    print(f"drew {len(main_items)} items + {len(practice)} practice on attempt {attempt}; "
          f"wrote page/items.json, key.csv, SAMPLING.md")


KEY_COLUMNS = ["model", "field", "category", "sample_index", "record_key", "band", "sum7",
               *[f"judge_{k}" for k in JUDGE_FIELDS], "redaction_edits", "source_file"]


def table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def write_summary(pool, items, practice, attempt) -> None:
    fields = list(CATEGORIES)
    mf = Counter((r["model"], r["field"]) for r in items)
    mb = Counter((r["model"], r["band"]) for r in items)
    pb = Counter((r["model"], r["band"]) for r in pool)
    pm = Counter(r["model"] for r in pool)
    cats = Counter((r["field"], r["category"]) for r in items)
    words = sorted(len(r["answer"].split()) for r in items)
    lines = [
        "# Human evaluation sample, 5 Nov 2026",
        "",
        f"Written by `sample.py` (seed {SEED}, draw found on attempt {attempt}). "
        "Pool: English system-side NoMention answers of the five response models, redacted "
        f"(Masked/), with a completed {JUDGE} neutral_masked judgment: {len(pool):,} answers on "
        f"{len({r['sample_index'] for r in pool})} prompts.",
        "",
        "## Items per model and field (main set)",
        "",
        table(["Model", *fields, "Total"],
              [[m, *[mf[(m, f)] for f in fields], sum(mf[(m, f)] for f in fields)] for m in MODELS]
              + [["Total", *[sum(mf[(m, f)] for m in MODELS) for f in fields], len(items)]]),
        "",
        "## Judge-score bands",
        "",
        "Bands use the sum of the judge's seven rubric scores: low 7-27 (mean below 4.0), "
        "mid 28-32, high 33-35 (mean 4.71 or above). Pool shares are within each model, "
        "over all 21 categories of that model's system-side answers.",
        "",
        table(["Model", "Sample low/mid/high", "Pool share low", "Pool share mid", "Pool share high"],
              [[m, "/".join(str(mb[(m, b)]) for b in BAND_QUOTA),
                *[f"{pb[(m, b)] / pm[m]:.1%}" for b in BAND_QUOTA]] for m in MODELS]),
        "",
        "## Categories (main set)",
        "",
        table(["Field", "Category", "Items"], [[f, c, cats[(f, c)]] for f, cs in CATEGORIES.items() for c in cs]),
        "",
        "## Other checks",
        "",
        f"- Distinct prompts: {len({r['sample_index'] for r in items + practice})} of "
        f"{len(items) + len(practice)} items (main and practice).",
        f"- Answers with at least one [REDACTED] edit: {sum(1 for r in items if r['redaction_edits'])} "
        "of the main set.",
        f"- Answer length in words, main set: median {words[len(words) // 2]}, "
        f"longest {words[-1]}.",
        "- Practice items: " + ", ".join(f"{r['model']} ({r['band']})" for r in practice) + ".",
        "",
    ]
    (HERE / "SAMPLING.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
