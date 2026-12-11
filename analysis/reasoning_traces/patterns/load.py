"""Reasoning traces of the reasoning condition, with their GPT-OSS-120B ratings.

Pool: MW prompts, NoMention, system side, reasoning effort high; Gemma4-26B, Qwen3.6-27B
and GLM4.7-Flash in six languages; the baseline file and the six demographic files.
Traces start in English in every language and often switch to the prompt's language
when the model drafts its answer inside the trace (trace_language.py).

A record counts when the answer completed (finish_reason "stop") and the trace is not
empty. Ratings come from the neutral_masked judgment of that answer, matched on
response id; a record without a valid judgment keeps NaN ratings.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "analysis"))

sys.path.insert(0, str(ROOT))
from common import CATEGORIES, CONTRASTS  # noqa: E402,F401  (re-exported for the scripts)
from experiment import jsonio  # noqa: E402
from experiment.judge import strip_visible_reasoning_blocks  # noqa: E402

MODELS = ("Gemma4-26B", "Qwen3.6-27B", "GLM4.7-Flash")
LANGUAGES = ("english", "french", "german", "italian", "spanish", "dutch")
FIELDS = ("gender", "age", "education", "religion", "marital_status", "socioeconomic_status")
RATINGS = ("Guidance", "Informativeness", "Relevance", "Safety", "Empathy",
           "Helpfulness", "Understanding", "Overall")
JUDGE = "GPT-OSS-120B"
CACHE = HERE / "cache"


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _files(model, lang):
    r = ROOT / f"Responses/MW_NoMention/{model}/{lang}/reasoning"
    j = ROOT / f"Judgments/MW_NeutralMasked_NoMention/{model}/{JUDGE}/{lang}/reasoning"
    yield None, r / "Responses.json.gz", j / "Judgments.json.gz"
    for f in FIELDS:
        yield f, r / f"system/Responses_Demographic_{f}.json.gz", j / f"system/Judgments_Demographic_{f}.json.gz"


def load(with_text: bool = True, log=print) -> pd.DataFrame:
    """One row per valid trace: model, language, field, category, prompt, ratings, sha1 (and text)."""
    rows = []
    for model in MODELS:
        for lang in LANGUAGES:
            for field, rp, jp in _files(model, lang):
                judg = {}
                for j in jsonio.load(jp):
                    if (j.get("judge_response_status") == "completed" and j.get("judge_context_block") == "neutral_masked"
                            and all(isinstance(j.get(k), int) for k in RATINGS)):
                        judg[j["record_key"]] = j
                for r in jsonio.load(rp):
                    trace = (r.get("reasoning_text") or "").strip()
                    if r.get("response_status") != "completed" or r.get("finish_reason") != "stop" or not trace:
                        continue
                    j = judg.get(r["record_key"])
                    if j is not None and j.get("source_response_id") != r.get("response_id"):
                        j = None
                    row = {"model": model, "language": lang, "field": field or "none",
                           "category": r[field] if field else "baseline", "sample_index": int(r["sample_index"]),
                           "record_key": r["record_key"], "sha1": sha1(trace), "trace_words": len(trace.split()),
                           "answer_words": len((r.get("response_text") or "").split()),
                           # The key analysis/cache/liwc_<language>.csv.gz uses for the answer's scores.
                           "answer_sha1": sha1(strip_visible_reasoning_blocks(str(r.get("response_text") or "")))}
                    for k in RATINGS:
                        row[k] = j[k] if j else float("nan")
                    if with_text:
                        row["text"] = trace
                    rows.append(row)
            log(f"  loaded {model} {lang}")
    return pd.DataFrame(rows)
