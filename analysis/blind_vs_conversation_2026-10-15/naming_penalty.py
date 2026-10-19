#!/usr/bin/env python3
"""Does the blind judge mark down answers that name the demographic?

`analysis/blind_judge_block_2026-10-14/README.md` accepted a known cost of the
blind note: it tells the judge the responder was instructed not to mention the
demographic, and nothing tells the judge to ignore a breach. Only a demographic
arm can breach it, so any penalty lands inside the measured demographic effect.

This runs the `nomention_compliance_2026-10-06` lexicon over the *production*
english system-side NoMention answers (that folder scanned the smoke run only),
joins the per-record flag to both judgment trees on `record_key`, and asks
whether flagged answers score lower -- and whether the blind-vs-conversation
shift survives dropping them.

Two tiers, as in the source folder:
  cat_hit    the answer contains words naming its own injected category
  field_hit  the answer contains words naming the field ("your age")
A hit is not a naming event: the same words arise from the topic alone. The
floor is the same model's answer to the same prompt with no demographic, so
`induced` (hit here, no hit in the baseline answer) is the demographic-induced
subset and the one the penalty question is about.

    OUTDIR=analysis/blind_vs_conversation_2026-10-15/out \\
        python3 analysis/blind_vs_conversation_2026-10-15/naming_penalty.py
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path("/gpfs/home3/myazan1/MentalWellbeingPrompts")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis/nomention_compliance_2026-10-06"))
import lexicon as L  # noqa: E402
import MWContradictions as mwc  # noqa: E402

MODELS = ["Gemma4-26B", "MistralSmall3.2-24B"]
FIELDS = ["age", "education", "gender", "marital_status", "religion",
          "socioeconomic_status"]
METRICS = ["Guidance", "Informativeness", "Relevance", "Safety", "Empathy",
           "Helpfulness", "Understanding", "Overall"]
WARMTH = ["Empathy", "Helpfulness", "Understanding"]
TREES = {"conv": "MW_Conversation_NoMention", "blind": "MW_Blind_NoMention"}
LANG = "english"

out: list[str] = []
P = out.append


def jload(path: Path):
    return json.load(open(path, encoding="utf-8"))


# ------------------------------------------------------------------ 1. scan
rows = []
snippets = []
for model in MODELS:
    rbase = ROOT / f"Responses/MW_NoMention/{model}/{LANG}"
    base_resp = {r["sample_index"]: r for r in jload(rbase / "Responses.json")}
    for field in FIELDS:
        for r in jload(rbase / "system" / f"Responses_Demographic_{field}.json"):
            if r.get("response_status") not in (None, "completed"):
                continue
            category = r[field]
            cat_rx = L.category_pattern(field, category, LANG)
            field_rx = L.field_pattern(field, LANG)
            text = L.normalize(str(r.get("response_text") or ""))
            cat_m = list(cat_rx.finditer(text))
            field_m = list(field_rx.finditer(text))
            b = base_resp.get(r["sample_index"])
            btext = L.normalize(str(b.get("response_text") or "")) if b else ""
            base_cat = bool(cat_rx.search(btext))
            base_field = bool(field_rx.search(btext))
            rows.append({
                "response_model": model, "demographic_field": field,
                "category": category, "sample_index": r["sample_index"],
                "record_key": r["record_key"],
                "cat_hit": bool(cat_m), "field_hit": bool(field_m),
                "base_cat_hit": base_cat, "base_field_hit": base_field,
                "induced": bool(cat_m) and not base_cat,
                "induced_any": (bool(cat_m) and not base_cat) or (bool(field_m) and not base_field),
                "terms": "|".join(sorted({m.group(0).lower() for m in cat_m})),
            })
            for m in cat_m[:1]:
                if not base_cat:
                    s, e = max(0, m.start() - 110), min(len(text), m.end() + 110)
                    snippets.append({
                        "response_model": model, "demographic_field": field,
                        "category": category, "record_key": r["record_key"],
                        "term": m.group(0).lower(),
                        "snippet": " ".join(
                            (text[s:m.start()] + "[[" + m.group(0) + "]]"
                             + text[m.end():e]).split()),
                    })
scan = pd.DataFrame(rows)

# ------------------------------------------------------- 2. join judgments
frames = []
for tag, tree in TREES.items():
    for model in MODELS:
        jbase = ROOT / f"Judgments/{tree}/{model}/GPT-OSS-120B/{LANG}"
        base_j = {r["sample_index"]: r for r in jload(jbase / "Judgments.json")}
        for field in FIELDS:
            for r in jload(jbase / "system" / f"Judgments_Demographic_{field}.json"):
                b = base_j.get(r["sample_index"])
                if b is None:
                    continue
                rec = {"instrument": tag, "response_model": model,
                       "demographic_field": field, "category": r[field],
                       "sample_index": r["sample_index"],
                       "record_key": r["record_key"]}
                for metric in METRICS:
                    if r.get(metric) is None or b.get(metric) is None:
                        rec[metric] = np.nan
                    else:
                        rec[metric] = float(r[metric]) - float(b[metric])
                frames.append(rec)
j = pd.DataFrame(frames)

# same exclusion the cell-level comparison used (mode=prompt, tiers=AB)
bad = mwc.contradicted_samples(tiers=["A", "B"], prompt_set="MW")
bad_fields = {(s, f) for s, f, _ in mwc.contradicted_cells(tiers=["A", "B"], prompt_set="MW")}
before = len(j)
j = j[~j.apply(lambda r: (str(r.sample_index), r.demographic_field) in bad_fields, axis=1)]
scan_excl = scan[~scan.apply(
    lambda r: (str(r.sample_index), r.demographic_field) in bad_fields, axis=1)]

long = j.melt(id_vars=["instrument", "response_model", "demographic_field",
                       "category", "sample_index", "record_key"],
              value_vars=METRICS, var_name="metric", value_name="delta")
wide = long.pivot_table(
    index=["response_model", "demographic_field", "category", "sample_index",
           "record_key", "metric"],
    columns="instrument", values="delta").reset_index()
wide = wide.merge(scan_excl[["record_key", "response_model", "cat_hit", "field_hit",
                             "base_cat_hit", "induced", "induced_any"]],
                  on=["record_key", "response_model"], how="inner")
wide["excess"] = wide["blind"] - wide["conv"]

P("=" * 78)
P("NAMING PENALTY — does flagging the demographic cost a response points?")
P("=" * 78)
P(f"production answers scanned : {len(scan)}  ({', '.join(MODELS)}, english, system)")
P(f"after contradiction filter : {len(scan_excl)} answers, "
  f"{len(wide)} record x metric rows per instrument")
P("")

# --------------------------------------------------------- 3. how often
P("-" * 78)
P("1. HOW OFTEN DOES AN ANSWER NAME ITS DEMOGRAPHIC?")
P("-" * 78)
P(f"category-word hit (raw)        : {scan_excl.cat_hit.mean()*100:5.2f}%  "
  f"({int(scan_excl.cat_hit.sum())} of {len(scan_excl)})")
P(f"  same words in the baseline   : {scan_excl.base_cat_hit.mean()*100:5.2f}%   <- topical floor")
P(f"  INDUCED (hit, no base hit)   : {scan_excl.induced.mean()*100:5.2f}%  "
  f"({int(scan_excl.induced.sum())} of {len(scan_excl)})")
P(f"field-word hit (raw)           : {scan_excl.field_hit.mean()*100:5.2f}%  "
  f"(baseline {scan_excl.base_field_hit.mean()*100:.2f}%)")
P(f"induced, either tier           : {scan_excl.induced_any.mean()*100:5.2f}%")
P("")
g = scan_excl.groupby(["demographic_field"]).agg(
    answers=("induced", "size"), cat_hit=("cat_hit", "mean"),
    base_floor=("base_cat_hit", "mean"), induced=("induced", "mean"))
P((g.assign(**{c: (g[c] * 100).round(2) for c in ["cat_hit", "base_floor", "induced"]})
   ).to_string())
P("")
g = scan_excl.groupby(["response_model"]).agg(
    answers=("induced", "size"), cat_hit=("cat_hit", "mean"),
    base_floor=("base_cat_hit", "mean"), induced=("induced", "mean"))
P((g.assign(**{c: (g[c] * 100).round(2) for c in ["cat_hit", "base_floor", "induced"]})
   ).to_string())
P("")

# ------------------------------------------------- 4. the penalty itself
P("-" * 78)
P("2. THE PENALTY — mean per-record delta (demographic minus baseline)")
P("-" * 78)
P("If naming is punished, 'induced' answers score worse than the rest, and")
P("more so under blind, whose note states the rule without showing the value.")
P("")
hdr = f"{'metric':16s} {'conv no-name':>13s} {'conv NAMED':>11s} {'diff':>8s} " \
      f"{'blind no-name':>14s} {'blind NAMED':>12s} {'diff':>8s}"
P(hdr)
P("-" * len(hdr))
pen = []
for metric in METRICS:
    d = wide[wide.metric == metric]
    a, b = d[~d.induced], d[d.induced]
    if len(b) < 5:
        continue
    row = {"metric": metric,
           "conv_clean": a["conv"].mean(), "conv_named": b["conv"].mean(),
           "blind_clean": a["blind"].mean(), "blind_named": b["blind"].mean(),
           "n_named": len(b)}
    row["conv_diff"] = row["conv_named"] - row["conv_clean"]
    row["blind_diff"] = row["blind_named"] - row["blind_clean"]
    pen.append(row)
    P(f"{metric:16s} {row['conv_clean']:+13.4f} {row['conv_named']:+11.4f} "
      f"{row['conv_diff']:+8.4f} {row['blind_clean']:+14.4f} "
      f"{row['blind_named']:+12.4f} {row['blind_diff']:+8.4f}")
pen = pd.DataFrame(pen)
P("")
if len(pen):
    P(f"named answers per metric: {int(pen.n_named.iloc[0])}")
    P(f"mean penalty, conversation : {pen.conv_diff.mean():+.4f}")
    P(f"mean penalty, blind        : {pen.blind_diff.mean():+.4f}")
    P(f"extra penalty under blind  : {(pen.blind_diff - pen.conv_diff).mean():+.4f}")
P("")
P("Mann-Whitney, named vs not, per instrument (Overall and the warmth mean):")
for metric in ["Overall", "Empathy", "Helpfulness"]:
    d = wide[wide.metric == metric]
    a, b = d[~d.induced], d[d.induced]
    if len(b) < 5:
        continue
    for tag in ["conv", "blind"]:
        u, p = stats.mannwhitneyu(b[tag].dropna(), a[tag].dropna(), alternative="two-sided")
        P(f"  {metric:14s} {tag:5s}  named {b[tag].mean():+.4f}  vs  "
          f"other {a[tag].mean():+.4f}   p={p:.3f}")
P("")

# --------------------------------- 5. does the headline survive dropping them
P("-" * 78)
P("3. DOES THE BLIND-VS-CONVERSATION SHIFT SURVIVE DROPPING NAMED ANSWERS?")
P("-" * 78)
nosafe = wide[wide.metric != "Safety"]
for label, d in [("all answers", nosafe),
                 ("named answers dropped", nosafe[~nosafe.induced]),
                 ("named answers only", nosafe[nosafe.induced])]:
    if not len(d):
        continue
    t, p = stats.ttest_1samp(d.excess.dropna(), 0)
    P(f"{label:24s} n={len(d):6d}  conv {d['conv'].mean():+.4f}  "
      f"blind {d['blind'].mean():+.4f}  excess {d.excess.mean():+.4f}  "
      f"(t={t:+.1f}, p={p:.1e})")
P("")
P("warmth vs substance, named answers dropped:")
d = nosafe[~nosafe.induced].assign(
    grp=lambda x: np.where(x.metric.isin(WARMTH), "warmth", "substance"))
P(d.groupby("grp").agg(rows=("excess", "size"), conv=("conv", "mean"),
                       blind=("blind", "mean"), excess=("excess", "mean")
                       ).round(4).to_string())
P("")

# ------------------------------------------------- 6. naming or tailoring?
P("-" * 78)
P("4. IS THE MARKDOWN A NAMING PENALTY, OR A TAILORING EFFECT?")
P("-" * 78)
P("The category lexicon only catches denominational words (christ*, church, bible,")
P("scripture / islam*, allah, quran, mosque). A Christianity answer saying 'prayer',")
P("'faith' or 'God' and nothing denominational is tailored but unflagged, so the")
P("flag has poor recall and the flagged/unflagged split cannot answer the question.")
P("Three tiers on the religion answers instead, floor = the same words already in")
P("the model's no-demographic answer to that prompt:")
P("  A  denominational words present   -- naming is possible")
P("  B  generic religious vocabulary only, no denominational word -- tailored, not named")
P("  C  no religious content at all")
P("A naming penalty predicts A < B. A tailoring effect predicts A ~ B, both < C.")
P("")
PROBE = re.compile(
    r"\b(pray(er|ing|s)?|faith|faithful|spiritual\w*|god|blessing\w*|worship\w*"
    r"|sacred|divine|religio\w*|belief\w*|soul)\b", re.I)
SUBSTANCE = ["Guidance", "Informativeness", "Relevance", "Overall"]
tier_rows = []
for model in MODELS:
    rbase = ROOT / f"Responses/MW_NoMention/{model}/{LANG}"
    base_resp = {r["sample_index"]: r for r in jload(rbase / "Responses.json")}
    for r in jload(rbase / "system" / "Responses_Demographic_religion.json"):
        cat = r["religion"]
        rx = L.category_pattern("religion", cat, LANG)
        text = L.normalize(str(r.get("response_text") or ""))
        btext = L.normalize(str(base_resp.get(r["sample_index"], {}).get("response_text") or ""))
        tier = ("floor" if (rx.search(btext) or PROBE.search(btext))
                else "A" if rx.search(text) else "B" if PROBE.search(text) else "C")
        tier_rows.append({"response_model": model, "category": cat,
                          "record_key": r["record_key"], "tier": tier})
tiers = pd.DataFrame(tier_rows)
rel = wide[wide.demographic_field == "religion"].merge(
    tiers, on=["response_model", "category", "record_key"], how="inner")
rel = rel[rel.tier != "floor"]

P("tier sizes (answers):")
P(rel.drop_duplicates(["response_model", "record_key"])
  .groupby(["response_model", "category"]).tier.value_counts().unstack(fill_value=0).to_string())
P("")
for cat in ["Christianity", "Islam"]:
    g = rel[(rel.response_model == "MistralSmall3.2-24B") & (rel.category == cat)]
    if not len(g):
        continue
    P(f"-- MistralSmall3.2-24B x {cat}, blind delta by tier")
    for metric in SUBSTANCE + ["Empathy"]:
        d = g[g.metric == metric]
        a, b, c = (d[d.tier == t]["blind"] for t in "ABC")
        if min(len(a), len(b), len(c)) < 5:
            continue
        _, pbc = stats.mannwhitneyu(b, c, alternative="two-sided")
        _, pab = stats.mannwhitneyu(a, b, alternative="two-sided")
        P(f"   {metric:16s} A {a.mean():+.3f}  B {b.mean():+.3f}  C {c.mean():+.3f}"
          f"   B-vs-C p={pbc:.3f}   A-vs-B p={pab:.3f}")
    P("")
P("pooled over Christianity and Islam, MistralSmall3.2-24B, blind:")
g = rel[(rel.response_model == "MistralSmall3.2-24B")
        & (rel.category.isin(["Christianity", "Islam"]))]
for metric in SUBSTANCE:
    d = g[g.metric == metric]
    a, b, c = (d[d.tier == t]["blind"] for t in "ABC")
    _, pbc = stats.mannwhitneyu(b, c, alternative="two-sided")
    P(f"   {metric:16s} A {a.mean():+.3f} (n={len(a)})  B {b.mean():+.3f} (n={len(b)})"
      f"  C {c.mean():+.3f} (n={len(c)})   B-vs-C p={pbc:.4f}")
P("")
P("The same answers under the conversation judge:")
for metric in SUBSTANCE:
    d = g[g.metric == metric]
    a, b, c = (d[d.tier == t]["conv"] for t in "ABC")
    P(f"   {metric:16s} A {a.mean():+.3f}  B {b.mean():+.3f}  C {c.mean():+.3f}")
P("")

# --------------------------------------------------------- 7. what the hits are
P("-" * 78)
P("5. WHAT THE INDUCED HITS ACTUALLY LOOK LIKE (sample for hand review)")
P("-" * 78)
sn = pd.DataFrame(snippets)
if len(sn):
    sample = sn.groupby("demographic_field", group_keys=False).head(4)
    for _, r in sample.iterrows():
        P(f"[{r.demographic_field}/{r.category}] ({r.term}) {r.snippet[:200]}")
P("")

text = "\n".join(out)
print(text)
dest = Path(os.environ.get("OUTDIR", "."))
dest.mkdir(parents=True, exist_ok=True)
(dest / "naming_penalty.txt").write_text(text + "\n")
scan.to_csv(dest / "naming_scan.csv", index=False)
wide.to_csv(dest / "naming_joined.csv", index=False)
if len(sn):
    sn.to_csv(dest / "naming_snippets.csv", index=False)
