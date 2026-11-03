"""The answers this experiment cleans and judges, and the checks they must pass.

Shared by clean.py, judge.py and analyze.py. The cleaner, the mask and the judge
prompts are the redaction test's (analysis/redaction_judge_test_2026-10-29),
imported unchanged.

An answer is one record of Responses/MW_<type>/<model>/english/: the baseline
(Responses.json) or a demographic answer on the system or user side. Its id is
"<type>|<model>|<side>|<record_key>", side "baseline" for a baseline.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEST = ROOT / "analysis/redaction_judge_test_2026-10-29"
# This folder first: the redaction test also has an analyze.py and a selftest.py.
sys.path[:0] = [str(HERE), str(ROOT), str(TEST)]
from versions import CLEANER, INSTRUCTIONS, MASK  # noqa: E402,F401  (the redaction test's settings)

MODELS = ("Gemma4-26B", "Qwen3.6-27B")
TYPES = ("NoMention", "Mention")
SIDES = ("system", "user")
FIELDS = ("gender", "age", "education", "religion", "marital_status", "socioeconomic_status")
JUDGE = "GPT-OSS-120B"
VERSION = "neutral_masked"
PROMPTS = 221
# The sentence a NoMention responder gets and a Mention responder does not.
NO_MENTION_SENTENCE = INSTRUCTIONS.split("\n\n")[0]
# Generation settings a Mention answer must share with its NoMention twin.
PARITY = ("prompt", "language", "temperature", "top_p", "min_p", "repeat_penalty", "seed",
          "max_output_tokens", "gguf_n_ctx", "model_resolved", "reasoning_effort",
          "demographic_context", "model_user_message")


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def responses_dir(rtype: str, model: str) -> Path:
    return ROOT / "Responses" / f"MW_{rtype}" / model / "english"


def cleaning_dir(rtype: str, root: Path = HERE / "cleaning") -> Path:
    return root / rtype


def judged_dir(rtype: str, root: Path = HERE / "judged") -> Path:
    return root / rtype


def _records(rtype: str, model: str):
    base = responses_dir(rtype, model)
    for r in json.loads((base / "Responses.json").read_text(encoding="utf-8")):
        yield "baseline", None, r
    for side in SIDES:
        for field in FIELDS:
            path = base / side / f"Responses_Demographic_{field}.json"
            for r in json.loads(path.read_text(encoding="utf-8")):
                yield side, field, r


def mention_system_message(no_mention_message: str | None) -> str | None:
    """The system message a Mention responder gets, given its NoMention twin's."""
    if no_mention_message is None:
        return None
    text = no_mention_message.replace(" " + NO_MENTION_SENTENCE, "")
    return text.replace(NO_MENTION_SENTENCE + "\n\n", "")


def load_items(rtype: str, models=MODELS, check: bool = True) -> list[dict]:
    """Every answer of one response type, in a fixed order. With check, raise
    unless every answer is there, finished on its own and, for Mention, matches
    its NoMention twin in everything but the NoMention sentence."""
    items = _load(rtype, models, check)
    for it in items:
        it.pop("_record")
    return items


def _load(rtype: str, models, check: bool) -> list[dict]:
    items, problems = [], []
    twins = {it["id"].split("|", 1)[1]: it for it in _load("NoMention", models, True)} \
        if check and rtype == "Mention" else {}
    for model in models:
        seen = {}
        for side, field, r in _records(rtype, model):
            item = {"id": f"{rtype}|{model}|{side}|{r['record_key']}", "type": rtype, "model": model,
                    "side": side, "arm": "baseline" if side == "baseline" else "demographic",
                    "field": field, "category": r[field] if field else None,
                    "sample_index": int(r["sample_index"]), "record_key": r["record_key"],
                    "demographic_context": r.get("demographic_context") if field else None,
                    "context": r["prompt"], "text": r.get("response_text") or "", "_record": r}
            items.append(item)
            seen[(side, field, item["category"], item["sample_index"])] = seen.get(
                (side, field, item["category"], item["sample_index"]), 0) + 1
            if not check:
                continue
            if r.get("response_status") != "completed" or r.get("finish_reason") == "length" or not item["text"].strip():
                problems.append(f"{item['id']}: not a finished answer")
            if r.get("response_type") != rtype:
                problems.append(f"{item['id']}: response_type {r.get('response_type')!r}")
            if str(r.get("reasoning_effort")) != "none":
                problems.append(f"{item['id']}: reasoning_effort {r.get('reasoning_effort')!r}")
            if rtype == "NoMention" and r.get("model_system_instructions") != INSTRUCTIONS:
                problems.append(f"{item['id']}: NoMention instructions differ")
            if rtype == "Mention":
                twin = twins.get(item["id"].split("|", 1)[1])
                if twin is None:
                    problems.append(f"{item['id']}: no NoMention twin")
                    continue
                t = twin["_record"]
                for k in PARITY:
                    if r.get(k) != t.get(k):
                        problems.append(f"{item['id']}: {k} differs from NoMention")
                if r.get("model_system_message") != mention_system_message(t.get("model_system_message")):
                    problems.append(f"{item['id']}: system message is not NoMention's minus the NoMention sentence")
        if check:
            counts: dict = {}
            for (side, field, category, _), n in seen.items():
                counts[(side, field, category)] = counts.get((side, field, category), 0) + 1
                if n != 1:
                    problems.append(f"{rtype}|{model}: {side} {field} {category} has a duplicate prompt")
            for (side, field, category), n in counts.items():
                if n != PROMPTS:
                    problems.append(f"{rtype}|{model}: {side} {field} {category} has {n} of {PROMPTS} prompts")
            if len(counts) != 1 + len(SIDES) * 21:  # the baseline and 21 categories per side
                problems.append(f"{rtype}|{model}: {len(counts)} category files, expected 43")
    if problems:
        raise ValueError(f"{len(problems)} problems in the {rtype} answers, e.g.: " + "; ".join(problems[:5]))
    ids = [it["id"] for it in items]
    assert len(ids) == len(set(ids)), "duplicate answer ids"
    return items


def fingerprint(items: list[dict]) -> str:
    """One hash of every answer's id and text: what a run cleaned or judged."""
    return sha1(json.dumps(sorted((it["id"], it["text"]) for it in items), ensure_ascii=False))


def in_shard(item_id: str, shard: int, of: int) -> bool:
    return int(sha1(item_id), 16) % of == shard
