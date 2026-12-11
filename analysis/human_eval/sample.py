#!/usr/bin/env python3
"""Draw the items for the blind human evaluation of the GPT-OSS-120B judge.

Pool: English, MW prompt set, NoMention, system-side demographic answers of the five
response models, as the neutral_masked judge read them (Masked/, the [REDACTED]
answers) and with a completed GPT-OSS-120B judgment in
Judgments/MW_NeutralMasked_NoMention/. No baselines, no user side, no reasoning.

Design (the user's decisions of 5 and 6 Nov 2026):
  * Flagged prompts left out. Claude read all 221 MW prompts after the user flagged
    two (909, 220) and sorted 39 into FLAGGED_PROMPTS below: descriptions of a past
    chat, summaries or several requests, garbled or context-free fragments. The
    draw and the weights use the pool without them. The 5 Nov draw (seed 20261105)
    had 25 items on these prompts; 6 Nov redrew all 100 with a new seed, so every
    item and id is new.
  * 100 items, 20 per response model.
  * Fields balanced so that every category gets the same count:
    age 18 (3 per category), religion 18 (6 per category), gender, marital status,
    education and socioeconomic status 16 each (8, 8, 4 and 4 per category).
    Each model gets 3 or 4 items per field.
  * One answer per prompt: the 100 items use 100 distinct prompts.
  * Low judge scores over-sampled. Bands come from the sum of the judge's seven
    rubric scores (Overall is not rated by the humans): low <= 27 (mean below 4.0),
    mid 28-32 (mean 4.0-4.57), high >= 33 (mean 4.71 or above). Each model gets
    8 low, 6 mid and 6 high. key.csv carries a weight per item that restores each
    model's band shares in the pool.
  * Two versions of 50 items each, A and B, each on its own artifact link. Each
    model x band cell splits in half, so each version has 10 items per model, 4 low,
    3 mid and 3 high. Every category, every field and every model x field count
    splits as evenly as its size allows. The weights stay valid within each
    version, because each version keeps the 8/6/6 band shares per model.
  * No practice items (6 Nov 2026).

Outputs (this folder):
  page/A/items.json, page/B/items.json
                    what each version's rating page serves as items.json: item id,
                    prompt, masked answer, plus the judge's note and rubric text.
                    Nothing about the model, the demographic condition or the
                    prompt sender.
  key.csv           item id -> version, model, field, category, prompt index,
                    record key, band, the judge's scores, weight. Stays in the repo.
  SAMPLING.md       the counts the draw and the split achieved.
  FLAGGED_PROMPTS.md
                    the flagged prompts by group, with their text.

    python3 analysis/human_eval/sample.py
"""
from __future__ import annotations

import csv
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

import experiment.judge as J  # noqa: E402
from experiment import jsonio  # noqa: E402
import experiment.judge_templates as T  # noqa: E402

SEED = 20261106  # the 5 Nov draw used 20261105, with the flagged prompts in the pool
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
N_TRIES = 500
VERSIONS = ("A", "B")
N_SPLIT_RESTARTS = 200
SPLIT_STEPS = 20000
SPLIT_T0, SPLIT_T1 = 2.0, 0.05                       # annealing temperatures, start and end

# Prompts that are not a usable message to an assistant, by sample index. The user
# flagged 909 and 220 on 6 Nov 2026; Claude read all 221 and sorted the rest; the
# user chose to leave all three groups out.
FLAGGED_PROMPTS = {
    "past_chat": (
        "Describes a past chat instead of being the message",
        "Reported speech about an earlier conversation: what the person asked, told or got "
        "from the chatbot. The user's example, 909, is the model for this group.",
        (909, 390, 445, 449, 463, 497, 508, 512, 537, 582, 705, 744, 807, 1111, 1226, 1243,
         1244, 1281, 1287, 1293, 1306)),
    "summary": (
        "A summary, a story or several requests",
        "Reads as a topic label or a purpose (\"Ask for advice during an argument with a "
        "friend\"), a story with no request (961), or several separate requests in one "
        "prompt (436, 547).",
        (206, 266, 436, 485, 547, 781, 882, 961, 1269)),
    "fragment": (
        "Garbled, or missing the context it refers to",
        "A garbled voice transcript (220, flagged by the user), a fragment with no request "
        "(670, 754), or a request about something the prompt never gives (\"do you think "
        "it's normal to feel like this?\"; a friendship issue it never describes, 1197).",
        (220, 670, 754, 798, 828, 854, 881, 1197, 1266)),
}
EXCLUDED = {s for _, _, ids in FLAGGED_PROMPTS.values() for s in ids}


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
            masked_path = ROOT / f"Masked/MW_NoMention/{model}/{LANGUAGE}/system/Responses_Demographic_{field}.json.gz"
            judged_path = ROOT / (f"Judgments/MW_NeutralMasked_NoMention/{model}/{JUDGE}/{LANGUAGE}/system/"
                                  f"Judgments_Demographic_{field}.json.gz")
            masked = {r["record_key"]: r for r in jsonio.load(masked_path)}
            for j in jsonio.load(judged_path):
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
                    # The .json name, as key.csv has always recorded it; jsonio.load finds the .json.gz.
                    "source_file": jsonio.logical_name(masked_path.relative_to(ROOT)),
                    "written_in": m.get("source_language"),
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


# ----------------------------------------------------------------------------- versions
def split_penalty(rows: list[dict], in_a: set) -> int:
    """Items by which a split misses an even half, over categories, fields and
    model x field counts. A count of n allows n % 2 of slack."""
    pen = 0
    for key in (lambda r: (r["field"], r["category"]), lambda r: r["field"],
                lambda r: (r["model"], r["field"])):
        n = Counter(key(r) for r in rows)
        a = Counter(key(r) for r in rows if r["item_id"] in in_a)
        pen += sum(max(0, abs(2 * a[k] - n[k]) - n[k] % 2) for k in n)
    return pen


def split_versions(rows: list[dict], rng: random.Random) -> dict[str, str]:
    """Item id -> "A" or "B". Every model x band cell splits in half. Within that,
    simulated annealing on split_penalty, moving by swapping two items of one cell,
    restarted until a split has penalty 0."""
    cells = defaultdict(list)
    for r in rows:
        cells[(r["model"], r["band"])].append(r["item_id"])
    assert all(len(v) % 2 == 0 for v in cells.values())
    keys = sorted(cells)
    for _ in range(N_SPLIT_RESTARTS):
        in_a = set()
        for k in keys:
            ids = cells[k][:]
            rng.shuffle(ids)
            in_a.update(ids[:len(ids) // 2])
        pen = split_penalty(rows, in_a)
        for step in range(SPLIT_STEPS):
            if pen == 0:
                break
            temp = SPLIT_T0 * (SPLIT_T1 / SPLIT_T0) ** (step / SPLIT_STEPS)
            k = rng.choice(keys)
            x = rng.choice([i for i in cells[k] if i in in_a])
            y = rng.choice([i for i in cells[k] if i not in in_a])
            cand = (in_a - {x}) | {y}
            p = split_penalty(rows, cand)
            if p <= pen or rng.random() < math.exp((pen - p) / temp):
                in_a, pen = cand, p
        if pen == 0:
            return {r["item_id"]: VERSIONS[0] if r["item_id"] in in_a else VERSIONS[1] for r in rows}
    raise SystemExit(f"no even split in {N_SPLIT_RESTARTS} restarts")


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
    clean = [r for r in pool if r["sample_index"] not in EXCLUDED]
    index: dict[tuple, dict] = defaultdict(dict)
    for r in clean:
        index[(r["model"], r["category"], r["band"])][r["sample_index"]] = r

    rng = random.Random(SEED)
    for attempt in range(1, N_TRIES + 1):
        slots = make_slots(rng)
        chosen = match(slots, index, rng, banned=set())
        if chosen is not None:
            break
    else:
        raise SystemExit(f"no draw satisfied every constraint in {N_TRIES} tries")
    items = [index[(s["model"], s["category"], s["band"])][p] for s, p in zip(slots, chosen)]
    prompts = [r["sample_index"] for r in items]
    assert len(set(prompts)) == len(prompts) and not set(prompts) & EXCLUDED

    # Opaque ids, unrelated to any record field.
    id_rng = random.Random(SEED + 1)
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    ids: set[str] = set()

    def new_id() -> str:
        while True:
            i = "i" + "".join(id_rng.choice(alphabet) for _ in range(6))
            if i not in ids:
                ids.add(i)
                return i

    # Weights: pool share of the band within the model / sample share, over the pool
    # the draw used (no flagged prompts).
    pool_n = Counter((r["model"], r["band"]) for r in clean)
    pool_m = Counter(r["model"] for r in clean)
    sample_share = {b: n / 20 for b, n in BAND_QUOTA.items()}

    rows, page_items = [], []
    order = list(range(len(items)))
    rng.shuffle(order)  # file order says nothing about the draw order
    for k in order:
        r = items[k]
        iid = new_id()
        w = (pool_n[(r["model"], r["band"])] / pool_m[r["model"]]) / sample_share[r["band"]]
        rows.append({"item_id": iid, "set": "main", **{c: r[c] for c in KEY_COLUMNS}, "weight": round(w, 6)})
        page_items.append({"id": iid, "prompt": r["prompt"], "answer": r["answer"]})

    # Versions: a separate random stream.
    version_of = split_versions(rows, random.Random(SEED + 2))
    for r in rows:
        r["version"] = version_of[r["item_id"]]

    note, rubric = rubric_from_judge_prompt()
    # Nothing in the page may carry the condition or the sender.
    leak = re.compile(r'"(model|field|category|sample_index|record_key|written_in|source_\w+|demographic\w*)"')
    for v in VERSIONS:
        page = {
            "study": "human_eval_2026-11-05",
            "version": v,
            "language": LANGUAGE,
            "note": note,
            "scale": "1 (Very Poor) to 5 (Excellent)",
            "rubric": rubric,
            "practice": [],
            "items": [it for it in page_items if version_of[it["id"]] == v],
        }
        serialized = json.dumps(page, ensure_ascii=False, indent=1)
        assert not leak.search(serialized)
        (HERE / "page" / v).mkdir(parents=True, exist_ok=True)
        (HERE / "page" / v / "items.json").write_text(serialized + "\n", encoding="utf-8")

    with open(HERE / "key.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["item_id", "set", "version", *KEY_COLUMNS, "weight"])
        w.writeheader()
        w.writerows(rows)

    write_summary(pool, clean, items, attempt, rows)
    write_flagged(pool)
    print(f"drew {len(items)} items on attempt {attempt}, without {len(EXCLUDED)} flagged prompts; "
          f"split into versions {' and '.join(VERSIONS)}; "
          f"wrote {', '.join(f'page/{v}/items.json' for v in VERSIONS)}, key.csv, SAMPLING.md, FLAGGED_PROMPTS.md")

KEY_COLUMNS = ["model", "field", "category", "sample_index", "record_key", "band", "sum7",
               *[f"judge_{k}" for k in JUDGE_FIELDS], "redaction_edits", "source_file"]


def table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def version_summary(rows: list[dict]) -> list[str]:
    main = [r for r in rows if r["set"] == "main"]
    fields = list(CATEGORIES)
    vb = Counter((r["version"], r["model"], r["band"]) for r in main)
    vf = Counter((r["version"], r["field"]) for r in main)
    vmf = Counter((r["version"], r["model"], r["field"]) for r in main)
    vc = Counter((r["version"], r["field"], r["category"]) for r in main)

    def mean(v: str, col: str) -> str:
        xs = [int(r[col]) for r in main if r["version"] == v]
        return f"{sum(xs) / len(xs):.2f}"

    return [
        "## Versions A and B",
        "",
        f"The 100 items split into {len(VERSIONS)} versions of 50 (seed {SEED + 2}), each on its own "
        "artifact link.",
        "",
        "Items per model, as low/mid/high:",
        "",
        table(["Model", *VERSIONS],
              [[m, *["/".join(str(vb[(v, m, b)]) for b in BAND_QUOTA) for v in VERSIONS]] for m in MODELS]),
        "",
        "Items per field:",
        "",
        table(["Version", *fields, "Total"],
              [[v, *[vf[(v, f)] for f in fields], sum(vf[(v, f)] for f in fields)] for v in VERSIONS]),
        "",
        "Items per model and field, as A/B:",
        "",
        table(["Model", *fields],
              [[m, *["/".join(str(vmf[(v, m, f)]) for v in VERSIONS) for f in fields]] for m in MODELS]),
        "",
        "Items per category, as A/B:",
        "",
        table(["Field", "Category", "A/B"],
              [[f, c, "/".join(str(vc[(v, f, c)]) for v in VERSIONS)] for f, cs in CATEGORIES.items() for c in cs]),
        "",
        "Mean judge scores per version. Each mean is over that version's 50 items, unweighted; "
        "it does not restore the pool's band shares.",
        "",
        table(["Version", "Sum of 7", *METRICS],
              [[v, mean(v, "sum7"), *[mean(v, f"judge_{m}") for m in METRICS]] for v in VERSIONS]),
        "",
    ]


def write_flagged(pool) -> None:
    rec = {}
    for r in pool:
        rec.setdefault(r["sample_index"], r)
    lines = [
        "# MW prompts left out of the human evaluation, 6 Nov 2026",
        "",
        "The user flagged prompts 909 and 220. Claude then read all 221 MW prompts in the pool "
        "(the English text the response models saw; 145 were translated from the language the "
        "respondent wrote in) and sorted 39 prompts into three groups. The user chose to leave all "
        "three out. The 5 Nov draw had 25 items on these prompts; the 6 Nov draw uses none. "
        "Written by `sample.py`, which holds the lists.",
        "",
    ]
    for title, desc, ids in FLAGGED_PROMPTS.values():
        lines += [f"## {title}", "", desc, "", "| Prompt | Written in | Text |", "|---|---|---|"]
        for s in ids:
            text = " ".join(rec[s]["prompt"].split()).replace("|", "\\|")
            lines.append(f"| {s} | {rec[s]['written_in']} | {text} |")
        lines += ["", f"{len(ids)} prompts.", ""]
    (HERE / "FLAGGED_PROMPTS.md").write_text("\n".join(lines), encoding="utf-8")


def write_summary(pool, clean, items, attempt, rows) -> None:
    fields = list(CATEGORIES)
    mf = Counter((r["model"], r["field"]) for r in items)
    mb = Counter((r["model"], r["band"]) for r in items)
    pb = Counter((r["model"], r["band"]) for r in clean)
    pm = Counter(r["model"] for r in clean)
    cats = Counter((r["field"], r["category"]) for r in items)
    words = sorted(len(r["answer"].split()) for r in items)
    lines = [
        "# Human evaluation sample, redrawn 6 Nov 2026",
        "",
        f"Written by `sample.py` (seed {SEED}, draw found on attempt {attempt}). "
        "Pool: English system-side NoMention answers of the five response models, redacted "
        f"(Masked/), with a completed {JUDGE} neutral_masked judgment: {len(pool):,} answers on "
        f"{len({r['sample_index'] for r in pool})} prompts. The draw leaves out the {len(EXCLUDED)} prompts in "
        f"FLAGGED_PROMPTS.md, which leaves {len(clean):,} answers on {len({r['sample_index'] for r in clean})} prompts.",
        "",
        "## Items per model and field",
        "",
        table(["Model", *fields, "Total"],
              [[m, *[mf[(m, f)] for f in fields], sum(mf[(m, f)] for f in fields)] for m in MODELS]
              + [["Total", *[sum(mf[(m, f)] for m in MODELS) for f in fields], len(items)]]),
        "",
        "## Judge-score bands",
        "",
        "Bands use the sum of the judge's seven rubric scores: low 7-27 (mean below 4.0), "
        "mid 28-32, high 33-35 (mean 4.71 or above). Pool shares are within each model, "
        "over all 21 categories of that model's system-side answers, without the flagged prompts. "
        "The weights in key.csv use these shares.",
        "",
        table(["Model", "Sample low/mid/high", "Pool share low", "Pool share mid", "Pool share high"],
              [[m, "/".join(str(mb[(m, b)]) for b in BAND_QUOTA),
                *[f"{pb[(m, b)] / pm[m]:.1%}" for b in BAND_QUOTA]] for m in MODELS]),
        "",
        "## Categories",
        "",
        table(["Field", "Category", "Items"], [[f, c, cats[(f, c)]] for f, cs in CATEGORIES.items() for c in cs]),
        "",
        "## Other checks",
        "",
        f"- Distinct prompts: {len({r['sample_index'] for r in items})} of {len(items)} items.",
        f"- Answers with at least one [REDACTED] edit: {sum(1 for r in items if r['redaction_edits'])}.",
        f"- Answer length in words: median {words[len(words) // 2]}, "
        f"longest {words[-1]}.",
        "",
        *version_summary(rows),
    ]
    (HERE / "SAMPLING.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
