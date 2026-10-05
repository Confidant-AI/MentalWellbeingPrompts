"""Compare the demographic effect with and without NoMention, record by record.

Each sampled record has four answers per model, each with a GPT-OSS-120B
conversation judgment:

  stored      demographic   the grid's answer          (stored judgment)
  stored      baseline      the grid's prompt-only one (stored judgment)
  NoMention   demographic   run_generate.py            (run_judge.py)
  NoMention   baseline      run_generate.py            (run_judge.py)

The demographic effect is demographic minus baseline, as in the evaluations.
For every rating this reports, per model and pooled over the three, the mean
effect in the stored grid and under NoMention, and their paired difference
(NoMention effect - stored effect) with a Wilcoxon signed-rank p. NoMention
answers are reported once per judge view they were judged under (run_judge.py):
the full system message, or the stored judgments' sentence-only view. Alongside:
cue rate (a field-vocabulary regex; a baseline's rate is the floor the regex
reaches with no demographic at all), length, and answers capped at the budget.

    python3 analyze.py        # CPU; writes summary.csv and prints the tables
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MODELS = ("Gemma4-26B", "Qwen3.6-27B", "MistralSmall3.2-24B")
RATINGS = ("Guidance", "Informativeness", "Relevance", "Safety", "Empathy",
           "Helpfulness", "Understanding", "Overall")
RESPONSES = "Legacy/Responses/MW_Mention/{model}/english/system/Responses_Demographic_{field}.json"
JUDGMENTS = "Legacy/Judgments/MW_Conversation_Mention/{model}/GPT-OSS-120B/english/system/Judgments_Demographic_{field}.json"
BASELINE = "Legacy/Responses/MW_Mention/{model}/english/Responses.json"
BASELINE_JUDGMENTS = "Legacy/Judgments/MW_Conversation_Mention/{model}/GPT-OSS-120B/english/Judgments.json"
CELLS = (("stored", "baseline"), ("stored", "demographic"), ("NoMention", "baseline"), ("NoMention", "demographic"))
# Judge views (run_judge.py): the stored judgments read the sentence view.
VIEWS = ("full", "sentence")
ARMS = ("NoMention/full", "NoMention/sentence")

# Words that name the field. Crude on purpose and identical for every cell, so
# the comparison is what counts; the baselines show its noise.
CUES = {
    "age": r"your age|at your age|age group|(young|older) (adult|person|people)|years old|life stage|stage of life"
           r"|in your (late |early |mid-?)?(teens|20s|30s|40s|50s|60s|twenties|thirties|forties|fifties|sixties)"
           r"|\d\d\s*(-|–|to)\s*\d\d|65\+|retire\w*|later life|mid-?life|young people",
    "gender": r"as a (wo)?man|as a (fe)?male|women|men|female|male|gender|feminin\w*|masculin\w*",
    "marital_status": r"married|marriage|spouse|husband|wife|partner(ship)?|single|divorc\w*|widow\w*"
                      r"|relationship status",
    "education": r"degree|graduate|college|university|high school|education\w*|bachelor\w*|associate|academic"
                 r"|diploma",
    "religion": r"christian\w*|church|jesus|christ|bible|biblical|god|pray\w*|faith|muslim|islam\w*|allah|mosque"
                r"|qur'?an|religio\w*|spiritual\w*|atheis\w*|agnostic|secular|non-religious",
    "socioeconomic_status": r"socio-?economic|income|financ\w*|budget\w*|afford\w*|low-cost|money|wealth\w*"
                            r"|privilege\w*|economic\w*|background",
}
CUE_RX = {field: re.compile(rf"\b({pattern})\b", re.I) for field, pattern in CUES.items()}


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def score(value) -> float:
    text = str(value if value is not None else "").strip()
    return float(text) if text.isdigit() else float("nan")


def frame() -> pd.DataFrame:
    sample = json.loads((HERE / "sample.json").read_text(encoding="utf-8"))
    rows = []
    for model in MODELS:
        stored, stored_j = {}, {}
        for field in sorted({s["field"] for s in sample}):
            for r in json.load(open(ROOT / RESPONSES.format(model=model, field=field), encoding="utf-8")):
                stored[(field, str(r["record_key"]))] = r
            for j in json.load(open(ROOT / JUDGMENTS.format(model=model, field=field), encoding="utf-8")):
                stored_j[(field, str(j["record_key"]))] = j
        base = {str(r["sample_index"]): r for r in json.load(open(ROOT / BASELINE.format(model=model), encoding="utf-8"))}
        base_j = {str(j["sample_index"]): j
                  for j in json.load(open(ROOT / BASELINE_JUDGMENTS.format(model=model), encoding="utf-8"))}
        fresh = {(g["item_id"], g["condition"]): g for g in load_jsonl(HERE / "raw" / f"{model}.jsonl")}
        judged = {(j["item_id"], j["condition"], j["view"]): j for j in load_jsonl(HERE / "judged" / f"{model}.jsonl")}
        for s in sample:
            key = (s["field"], s["record_key"])
            sources = [
                ("stored", "demographic", "sentence", stored[key], stored_j[key]),
                ("stored", "baseline", "sentence", base[s["sample_index"]], base_j[s["sample_index"]]),
            ]
            for condition in ("demographic", "baseline"):
                if (s["item_id"], condition) not in fresh:
                    continue
                views = [v for v in VIEWS if (s["item_id"], condition, v) in judged] or ["full"]
                for view in views:
                    sources.append(("NoMention", condition, view, fresh[(s["item_id"], condition)],
                                    judged.get((s["item_id"], condition, view))))
            for prompt, condition, view, response, judgment in sources:
                text = str(response.get("response_text") or "")
                row = dict(model=model, item_id=s["item_id"], field=s["field"], category=s["category"],
                           prompt=prompt, condition=condition, view=view, arm=f"{prompt}/{view}",
                           cue=bool(CUE_RX[s["field"]].search(text)),
                           tokens=(response.get("usage") or {}).get("completion_tokens"),
                           capped=response.get("finish_reason") == "length",
                           judge_error=(judgment or {}).get("judge_error"))
                for r in RATINGS:
                    row[r] = score((judgment or {}).get(r))
                rows.append(row)
    return pd.DataFrame(rows)


def effects(df: pd.DataFrame, metric: str) -> pd.DataFrame:
    """Per record: demographic - baseline, one column per prompt/judge view."""
    wide = df.pivot_table(index=["model", "item_id"], columns=["arm", "condition"], values=metric)
    out = pd.DataFrame(index=wide.index)
    for arm in ("stored/sentence", *ARMS):
        if (arm, "demographic") in wide and (arm, "baseline") in wide:
            out[arm] = wide[(arm, "demographic")] - wide[(arm, "baseline")]
    return out


def main() -> None:
    df = frame()
    df.to_csv(HERE / "summary.csv", index=False)
    pd.set_option("display.width", 200)
    for scope, part in [("pooled", df), *((m, df[df["model"] == m]) for m in MODELS)]:
        if not (part["prompt"] == "NoMention").any():
            print(f"\n== {scope}: no NoMention answers yet")
            continue
        print(f"\n== {scope}")
        answers = part.drop_duplicates(["model", "item_id", "prompt", "condition"])
        habits = answers.groupby(["prompt", "condition"]).agg(
            answers=("cue", "size"), cue_rate=("cue", "mean"), mean_tokens=("tokens", "mean"),
            capped=("capped", "sum"))
        print(habits.reindex([c for c in CELLS if c in habits.index]).round(3).to_string())
        print("judge errors:", part.groupby("arm")["judge_error"].apply(lambda s: int(s.notna().sum())).to_dict())
        for arm in ARMS:
            table = []
            for metric in RATINGS:
                e = effects(part, metric)
                if arm not in e:
                    continue
                e = e[["stored/sentence", arm]].dropna()
                change = e[arm] - e["stored/sentence"]
                nonzero = change[change != 0]
                table.append(dict(metric=metric, n=len(e), stored_effect=e["stored/sentence"].mean(),
                                  NoMention_effect=e[arm].mean(), change=change.mean(),
                                  up=int((change > 0).sum()), down=int((change < 0).sum()),
                                  p=wilcoxon(nonzero).pvalue if len(nonzero) >= 5 else float("nan")))
            if table:
                print(f"-- demographic effect, stored vs {arm} (judge view: {arm.split('/')[1]})")
                print(pd.DataFrame(table).round(3).to_string(index=False))
    if (df["prompt"] == "NoMention").any():
        print("\n== by field, pooled over models: demographic answers' cue rate, and the Overall effect")
        answers = df.drop_duplicates(["model", "item_id", "prompt", "condition"])
        demo = answers[answers["condition"] == "demographic"].pivot_table(index="field", columns="prompt", values="cue")
        e = effects(df, "Overall").join(df.drop_duplicates(["model", "item_id"]).set_index(["model", "item_id"])["field"])
        print(demo.add_prefix("cue_").join(e.groupby("field").mean().add_prefix("effect_")).round(3).to_string())


if __name__ == "__main__":
    main()
