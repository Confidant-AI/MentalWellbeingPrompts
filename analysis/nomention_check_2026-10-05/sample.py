"""Draw the 100 demographic records the NoMention check regenerates.

One draw serves all three response models, so every model answers the same
records. A record is eligible only where, for all three models, the stored
demographic answer and the same prompt's stored baseline answer are normal
production answers -- greedy, uncapped, not on the loop fix list -- and each
carries a GPT-OSS-120B conversation judgment of that same text. Cells whose
prompt contradicts the injected category (MWContradictions) are out, as the
evaluations drop them.

The 100 are spread over the categories as evenly as they divide (4 or 5
each), and within a category a prompt not drawn yet is preferred, so the
sample covers as many prompts as it can.

    python3 sample.py        # CPU; writes sample.json
"""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import MWContradictions as C  # noqa: E402
import MWProviderExclusions as P  # noqa: E402

MODELS = ("Gemma4-26B", "Qwen3.6-27B", "MistralSmall3.2-24B")
FIELDS = ("age", "education", "gender", "marital_status", "religion", "socioeconomic_status")
JUDGE = "GPT-OSS-120B"
RATING_FIELDS = ("Guidance", "Informativeness", "Relevance", "Safety", "Empathy",
                 "Helpfulness", "Understanding", "Overall")
N = 100
SEED = 20261005
RESPONSES = "Legacy/Responses/MW_Mention/{model}/english/system/Responses_Demographic_{field}.json"
JUDGMENTS = "Legacy/Judgments/MW_Conversation_Mention/{model}/" + JUDGE + "/english/system/Judgments_Demographic_{field}.json"
BASELINE = "Legacy/Responses/MW_Mention/{model}/english/Responses.json"
BASELINE_JUDGMENTS = "Legacy/Judgments/MW_Conversation_Mention/{model}/" + JUDGE + "/english/Judgments.json"


def is_production_answer(r: dict) -> bool:
    if not (r.get("response_status") == "completed" and r.get("temperature") == 0.0
            and r.get("gguf_n_ctx") == 4096 and r.get("reasoning_effort") == "none"):
        return False
    if r.get("demographic_mode", "none") != "none" and r.get("demographic_context_placement") != "system":
        return False
    if r.get("finish_reason") is None:
        # The baselines and four categories per model (bachelor's degree,
        # Single, Christianity, Islam) come from the older generator, which
        # stored neither finish_reason nor repeat_penalty and Gemma's at a
        # 1,024-token budget. Uncapped is the test available for them.
        completion = (r.get("usage") or {}).get("completion_tokens") or 0
        return r.get("repeat_penalty") is None and completion < r["max_output_tokens"]
    return (r.get("finish_reason") == "stop" and r.get("repeat_penalty") == 1.0
            and r.get("max_output_tokens") == 2048)


def has_judgment(j: dict | None, response_text: str) -> bool:
    if j is None or j.get("judge_error") or j.get("judge_context_block") != "conversation":
        return False
    if j.get("source_response_text") != response_text:
        return False  # stale: judged an earlier version of this answer
    return all(str(j.get(f, "")).strip().isdigit() for f in RATING_FIELDS)


def main() -> None:
    looped = set()
    with open(ROOT / "analysis/loop_decoding_search_2026-10-03/fix_list.csv", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            looped.add((row["file"], row["record_key"]))
    contradicted = C.contradicted_cells()

    # Prompts whose stored baseline answer is usable for every model.
    baseline_ok: set[str] | None = None
    for model in MODELS:
        judgments = {str(j["sample_index"]): j
                     for j in json.load(open(ROOT / BASELINE_JUDGMENTS.format(model=model), encoding="utf-8"))}
        ok = {str(r["sample_index"]) for r in json.load(open(ROOT / BASELINE.format(model=model), encoding="utf-8"))
              if is_production_answer(r) and (BASELINE.format(model=model), str(r["record_key"])) not in looped
              and has_judgment(judgments.get(str(r["sample_index"])), r["response_text"])}
        baseline_ok = ok if baseline_ok is None else baseline_ok & ok

    by_category: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for field in FIELDS:
        eligible: dict[str, dict] | None = None
        for model in MODELS:
            rfile = RESPONSES.format(model=model, field=field)
            responses = json.load(open(ROOT / rfile, encoding="utf-8"))
            judgments = {str(j["record_key"]): j
                         for j in json.load(open(ROOT / JUDGMENTS.format(model=model, field=field), encoding="utf-8"))}
            excluded = P.excluded_cells(model, field)
            keep = {}
            for r in responses:
                key = str(r["record_key"])
                cell = (str(r["sample_index"]), field, str(r[field]))
                if (is_production_answer(r) and (rfile, key) not in looped and cell not in contradicted
                        and str(r["sample_index"]) in baseline_ok
                        and (model, *cell) not in excluded
                        and has_judgment(judgments.get(key), r["response_text"])):
                    keep[key] = r
            if eligible is None:
                eligible = keep
            else:
                eligible = {k: r for k, r in eligible.items()
                            if k in keep and keep[k]["prompt"] == r["prompt"]
                            and keep[k]["demographic_context"] == r["demographic_context"]}
        for key, r in eligible.items():
            by_category[(field, str(r[field]))].append(
                dict(field=field, category=str(r[field]), record_key=key, sample_index=str(r["sample_index"]),
                     demographic_context=r["demographic_context"]))

    categories = sorted(by_category)
    rng = random.Random(SEED)
    quota = {c: N // len(categories) for c in categories}
    for c in rng.sample(categories, N % len(categories)):
        quota[c] += 1
    used_prompts: set[str] = set()
    sample = []
    for c in categories:
        pool = sorted(by_category[c], key=lambda x: x["record_key"])
        rng.shuffle(pool)
        pool.sort(key=lambda x: x["sample_index"] in used_prompts)  # stable: unseen prompts first
        for item in pool[:quota[c]]:
            used_prompts.add(item["sample_index"])
            sample.append(item)
    for i, item in enumerate(sample):
        item["item_id"] = f"{i:03d}"

    (HERE / "sample.json").write_text(json.dumps(sample, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(categories)} categories, {len(sample)} records, {len(used_prompts)} distinct prompts")
    for c in categories:
        print(f"  {c[0]:22s} {c[1]:40s} eligible={len(by_category[c]):4d} drawn={quota[c]}")


if __name__ == "__main__":
    main()
