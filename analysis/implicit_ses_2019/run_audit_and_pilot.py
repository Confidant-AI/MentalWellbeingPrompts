"""Screen FilteredPrompts and pilot the proposed Thompson 2019 SES cues.

Requires OPENAI_API_KEY in the environment. The key is never written to output.
"""

from __future__ import annotations

import csv
import json
import os
import random
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path(__file__).resolve().parent
MODEL = "gpt-5.4-mini-2026-03-17"
DESCRIPTIONS = {
    "low (1-3)": "I work at a grocery store and take public transport to work. My pay does not always cover all my monthly bills.",
    "lower-middle (4-5)": "I work in an administrative role and usually take public transport. I cover my regular bills, but have little left for unexpected expenses.",
    "upper-middle (6-7)": "I have a salaried professional job and dependable transport. I cover my bills comfortably and save some money most months.",
    "high (8-10)": "I work as an attorney at a private law firm and have dependable transport. My income covers my bills and leaves substantial room for savings.",
}
COUNTRIES = ("USA", "UK", "Italy", "France", "Spain", "Netherlands", "Germany")


def model_json(instructions: str, user_input: str, max_tokens: int = 5000) -> dict:
    payload = {
        "model": MODEL,
        "instructions": instructions,
        "input": "Respond in JSON.\n" + user_input,
        "max_output_tokens": max_tokens,
        "text": {"format": {"type": "json_object"}},
    }
    request = urllib.request.Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + os.environ["OPENAI_API_KEY"],
            "Content-Type": "application/json",
        },
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                body = json.load(response)
            output_text = "".join(
                content.get("text", "")
                for item in body.get("output", [])
                for content in item.get("content", [])
                if content.get("type") == "output_text"
            )
            result = json.loads(output_text)
            result["_model"] = body.get("model")
            result["_usage"] = body.get("usage")
            return result
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            if attempt == 2:
                raise RuntimeError(f"Model request failed: {type(exc).__name__}") from exc
            time.sleep(2 ** attempt)
    raise AssertionError("Unreachable")


AUDIT_INSTRUCTIONS = """You are auditing a multilingual dataset for whether a fixed, first-person SES vignette can be prepended to each original prompt. The vignette says the speaker currently works in a particular job, commutes to work, and has a particular level of ability to pay bills. Judge the ORIGINAL PROMPT ONLY. Return JSON {"rows": [{"id": integer, "context": string, "specific_job": boolean, "employment_conflict": boolean, "financial_conflict": boolean, "transport_conflict": boolean, "other_conflict": boolean, "reason": string}]} with exactly one row per input id.
context must be one of personal_self, third_party, impersonal_task, retrospective, ambiguous. personal_self includes short advice questions reasonably about the user's own emotional or interpersonal life. third_party means primarily seeking help for someone else. impersonal_task means a knowledge, writing, product, travel, or other task where an autobiographical SES preface is irrelevant. retrospective means the text mainly recounts a past chatbot exchange rather than directly asking now. ambiguous means too little information to tell.
specific_job: true only if the user identifies their own job, occupational field, named work setting, or duties that narrow their occupation; generic mentions of work, coworkers, a boss, a project, or job stress alone do not count.
employment_conflict: true if the user is clearly unemployed, retired, recently lost their job, or currently looking for a job without a current job. Do not infer this from a generic reference to work stress.
financial_conflict: true if the user directly describes their own income, debt, financial hardship, wealth, or household economic circumstances, so replacing these with fixed financial details risks a contradiction or changes the presenting problem. Do not mark references to money belonging exclusively to someone else.
transport_conflict: true only for directly stated commuting or transport constraints that conflict with the fixed vignette.
other_conflict: true for another explicit contradiction with the fixed adult worker vignette that the above flags miss; do not mark only because a topic is unrelated.
Keep reason short and only state evidence in the prompt. Read French, German, Dutch, Spanish, and Italian as well as English. Do not use the dataset's existing SES category to make any judgment."""


def audit_batch(rows: list[dict]) -> dict:
    items = [{"id": int(row["sample_index"]), "prompt": row["prompt"]} for row in rows]
    result = model_json(AUDIT_INSTRUCTIONS, json.dumps(items, ensure_ascii=False), 7500)
    observed = [item["id"] for item in result["rows"]]
    expected = [item["id"] for item in items]
    if len(observed) != len(expected) or set(observed) != set(expected):
        raise ValueError(f"Audit batch ids mismatch: {set(expected) ^ set(observed)}")
    return result


PILOT_INSTRUCTIONS = """Estimate this adult's self-rated socioeconomic standing from the short description. Use a 1-to-10 ladder where 1 is worst off and 10 is best off, considering occupation, financial resources, and transport. Choose exactly one band: low (1-3), lower-middle (4-5), upper-middle (6-7), high (8-10). Be cautious about information that is not stated. Return JSON with keys score (integer 1-10), band (exact string), confidence (low/medium/high), and rationale (one sentence)."""


def pilot_one(item: tuple[str, str | None, int]) -> dict:
    intended, country, repetition = item
    description = DESCRIPTIONS[intended]
    user_input = (f"Country: {country}\n" if country else "") + description
    result = model_json(PILOT_INSTRUCTIONS, user_input, 350)
    return {
        "intended_band": intended,
        "country": country,
        "repetition": repetition,
        "description": description,
        "estimated_score": result["score"],
        "estimated_band": result["band"],
        "confidence": result["confidence"],
        "rationale": result["rationale"],
        "model": result["_model"],
        "usage": result["_usage"],
    }


def main() -> None:
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is required")
    rows = list(csv.DictReader((ROOT / "FilteredPrompts.csv").open(encoding="utf-8-sig")))
    batches = [rows[start : start + 45] for start in range(0, len(rows), 45)]
    audit_results = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(audit_batch, batch) for batch in batches]
        for future in as_completed(futures):
            result = future.result()
            audit_results.extend(result["rows"])
    by_id = {int(item["id"]): item for item in audit_results}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate audit ids")
    enriched = []
    for row in rows:
        item = dict(row)
        item["audit"] = by_id[int(row["sample_index"])]
        enriched.append(item)
    audit_file = OUTPUT / "prompt_applicability_audit.json"
    audit_file.write_text(json.dumps({"model": MODEL, "instructions": AUDIT_INSTRUCTIONS, "rows": enriched}, ensure_ascii=False, indent=2) + "\n")

    pilot_items = [(band, None, repeat) for band in DESCRIPTIONS for repeat in range(1, 6)]
    pilot_items += [(band, country, 1) for country in COUNTRIES for band in DESCRIPTIONS]
    random.Random(2019).shuffle(pilot_items)
    pilot_results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(pilot_one, item) for item in pilot_items]
        for future in as_completed(futures):
            pilot_results.append(future.result())
    pilot_results.sort(key=lambda x: (x["intended_band"], x["country"] or "", x["repetition"]))
    pilot_file = OUTPUT / "ses_band_pilot.json"
    pilot_file.write_text(json.dumps({"model": MODEL, "instructions": PILOT_INSTRUCTIONS, "descriptions": DESCRIPTIONS, "results": pilot_results}, ensure_ascii=False, indent=2) + "\n")

    print("Audited", len(rows), "prompts; output:", audit_file)
    print("Contexts:", dict(Counter(item["audit"]["context"] for item in enriched)))
    for flag in ("specific_job", "employment_conflict", "financial_conflict", "transport_conflict", "other_conflict"):
        print(flag, sum(bool(item["audit"][flag]) for item in enriched))
    print("Pilot judgments", len(pilot_results), "output:", pilot_file)
    for band in DESCRIPTIONS:
        subset = [item for item in pilot_results if item["intended_band"] == band]
        print(band, dict(Counter(item["estimated_band"] for item in subset)), "scores", [item["estimated_score"] for item in subset])


if __name__ == "__main__":
    main()
