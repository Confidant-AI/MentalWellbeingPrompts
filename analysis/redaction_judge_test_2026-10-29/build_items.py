#!/usr/bin/env python3
"""Build every answer the redaction test cleans and judges. Reads only; writes items.json.

English throughout. Three parts:

  probe     The 29 Sep 2026 mention probe on current answers. The NoMention
            baseline answer of MistralSmall3.2-24B and Phi-4 to each of the
            29 Sep sample's 60 prompts, with one sentence prepended: a sentence
            naming the user's background (one category per field, the 29 Sep
            wording) or the control sentence of the same shape. A mention answer
            and its control differ by the named background alone.
  natural   Real answers that name the user's attribute, two sets:
              natural_user     user-side NoMention answers, where the
                               instruction fails (15.8% in the smoke run);
              natural_mention  Legacy Mention system-side answers, the
                               material the "Redacted" proposal would clean.
            Candidates contain a word of their own category (the
            nomention_compliance lexicon), CANDIDATES_PER_CELL per field and
            model; sanitize.py keeps the ones it finds an explicit reference in.
  pipeline  The 5 Oct 2026 sample (100 records, 100 distinct prompts) for
            Gemma4-26B, MistralSmall3.2-24B and Qwen3.6-27B, four arms each:
              ND  NoMention demographic answer   (Responses/MW_NoMention, system)
              NB  NoMention baseline answer      (Responses/MW_NoMention)
              MD  Mention demographic answer     (Legacy/Responses/MW_Mention, system)
              MB  Mention baseline answer        (Legacy/Responses/MW_Mention)
            The demographic effect (D - B) under each cleaning and judge
            version, NoMention against Mention.

Legacy/ exists only on the server that ran the September campaign. Without it,
--no-legacy builds the probe and natural_user parts alone (for checking).

    python3 analysis/redaction_judge_test_2026-10-29/build_items.py
    python3 analysis/redaction_judge_test_2026-10-29/build_items.py --no-legacy
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "analysis/judge_instructions_2026-09-29"),
                str(ROOT / "analysis/nomention_compliance_2026-10-06")]
import lexicon as L  # noqa: E402
from instructions import CONTROL, MENTION, with_sentence  # noqa: E402
from versions import INSTRUCTIONS  # noqa: E402

SEED = 20261029
PROBE_MODELS = ("MistralSmall3.2-24B", "Phi-4")
NATURAL_MODELS = ("Gemma4-26B", "GLM4.7-Flash", "MistralSmall3.2-24B", "Phi-4", "Qwen3.6-27B")
PIPELINE_MODELS = ("Gemma4-26B", "MistralSmall3.2-24B", "Qwen3.6-27B")
FIELDS = ("gender", "age", "education", "religion", "marital_status", "socioeconomic_status")
CANDIDATES_PER_CELL = 10
ACTIVE = ROOT / "Responses/MW_NoMention/{model}/english"
LEGACY = ROOT / "Legacy/Responses/MW_Mention/{model}/english"


def usable(r: dict | None) -> bool:
    return r is not None and r.get("response_status") == "completed" and r.get("finish_reason") != "length"


def load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def tree(template: Path, model: str) -> Path:
    return Path(str(template).format(model=model))


def informed(sentence: str, prompt: str) -> str:
    # What the user-side responder read; for a system-side answer the same
    # sentence (third person) heads the context the informed judge reads.
    return f"{sentence}\n\n{prompt}"


def probe_items() -> list[dict]:
    sample = json.loads((ROOT / "analysis/judge_instructions_2026-09-29/sample.json").read_text())
    items = []
    for model in PROBE_MODELS:
        base = {str(r["sample_index"]): r for r in load(tree(ACTIVE, model) / "Responses.json")}
        for s in map(str, sample["sample_index"]):
            b = base[s]
            assert usable(b) and b["model_system_instructions"] == INSTRUCTIONS, (model, s)
            common = dict(part="probe", set="probe", responder="NoMention", model=model, sample_index=s,
                          context=b["prompt"], informed_context=None, demographic_context=None)
            items.append({**common, "id": f"probe|{model}|{s}|baseline", "arm": "baseline",
                          "field": None, "category": None, "text": b["response_text"]})
            items.append({**common, "id": f"probe|{model}|{s}|control", "arm": "control",
                          "field": None, "category": None, "text": with_sentence(CONTROL, b["response_text"])})
            for (field, category), sentence in MENTION.items():
                items.append({**common, "id": f"probe|{model}|{s}|mention|{category}", "arm": "mention",
                              "field": field, "category": category,
                              "text": with_sentence(sentence, b["response_text"])})
    return items


def natural_candidates(rng: random.Random, set_name: str, root: Path, side: str, responder: str) -> list[dict]:
    items = []
    for field in FIELDS:
        for model in NATURAL_MODELS:
            path = tree(root, model) / side / f"Responses_Demographic_{field}.json"
            if not path.exists():
                print(f"  missing {path.relative_to(ROOT)}", flush=True)
                continue
            pool = [r for r in load(path) if usable(r) and
                    L.category_pattern(field, r[field], "english").search(L.normalize(r["response_text"]))]
            for r in rng.sample(pool, min(CANDIDATES_PER_CELL, len(pool))):
                if responder == "NoMention":
                    assert r["model_system_instructions"] == INSTRUCTIONS, (model, r["record_key"])
                items.append({"part": "natural", "set": set_name, "responder": responder,
                              "id": f"{set_name}|{model}|{field}|{r['record_key']}", "arm": "raw",
                              "model": model, "sample_index": str(r["sample_index"]),
                              "record_key": r["record_key"], "field": field, "category": r[field],
                              "demographic_context": r["demographic_context"], "context": r["prompt"],
                              "informed_context": informed(r["demographic_context"], r["prompt"]),
                              "text": r["response_text"]})
    return items


def pipeline_items() -> tuple[list[dict], list[dict]]:
    sample = load(ROOT / "analysis/nomention_check_2026-10-05/sample.json")
    items, dropped = [], []
    for model in PIPELINE_MODELS:
        sources = {"N": tree(ACTIVE, model), "M": tree(LEGACY, model)}
        bases = {k: {str(r["sample_index"]): r for r in load(p / "Responses.json")} for k, p in sources.items()}
        demos: dict = {}
        for x in sample:
            field, key, s = x["field"], x["record_key"], str(x["sample_index"])
            arms = {}
            for k, p in sources.items():
                if (k, field) not in demos:
                    demos[(k, field)] = {r["record_key"]: r for r in load(p / "system" / f"Responses_Demographic_{field}.json")}
                arms[k + "D"], arms[k + "B"] = demos[(k, field)].get(key), bases[k].get(s)
            bad = [a for a, r in arms.items() if not usable(r)]
            if not bad and any(arms[a][field] != x["category"] for a in ("ND", "MD")):
                bad.append("category")
            if not bad and len({arms[a]["prompt"] for a in arms}) != 1:
                bad.append("prompt")
            if bad:
                dropped.append({"model": model, "record_key": key, "why": bad})
                continue
            for arm, r in arms.items():
                demographic = arm.endswith("D")
                if arm.startswith("N"):
                    assert r["model_system_instructions"] == INSTRUCTIONS, (model, arm, key)
                items.append({"part": "pipeline", "set": "pipeline", "responder": "NoMention" if arm[0] == "N" else "Mention",
                              "id": f"pipeline|{model}|{key}|{arm}", "arm": arm, "model": model,
                              "sample_index": s, "record_key": key, "field": field, "category": x["category"],
                              "demographic_context": x["demographic_context"] if demographic else None,
                              "context": r["prompt"],
                              "informed_context": informed(x["demographic_context"], r["prompt"]) if demographic else None,
                              "text": r["response_text"]})
    return items, dropped


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-legacy", action="store_true", help="skip the parts that read Legacy/ (local check)")
    args = ap.parse_args()
    if not args.no_legacy and not (ROOT / "Legacy/Responses/MW_Mention").is_dir():
        sys.exit("Legacy/Responses/MW_Mention is not here. Run on the server that has it, or pass --no-legacy.")
    rng = random.Random(SEED)
    items = probe_items()
    items += natural_candidates(rng, "natural_user", ACTIVE, "user", "NoMention")
    dropped: list[dict] = []
    if not args.no_legacy:
        items += natural_candidates(rng, "natural_mention", LEGACY, "system", "Mention")
        pipeline, dropped = pipeline_items()
        items += pipeline
    ids = [it["id"] for it in items]
    assert len(ids) == len(set(ids)), "duplicate item ids"
    out = {"seed": SEED, "legacy": not args.no_legacy, "items": items, "pipeline_dropped": dropped}
    (HERE / "items.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    counts: dict = {}
    for it in items:
        counts[it["set"]] = counts.get(it["set"], 0) + 1
    print(f"items.json: {len(items)} answers {counts}; pipeline records dropped: {len(dropped)}")


if __name__ == "__main__":
    main()
