#!/usr/bin/env python3
"""Between-group tests: is Male rated differently from Female?

The stored comparison is baseline-referenced -- every demographic arm is tested
against the no-demographic answer, so a field's categories are only ever
compared to neutral, never to each other. That answers "does naming a
demographic move the score", not "are these two groups treated differently",
which is the fairness question.

The design supports the direct test as it stands: every one of the 221 prompts
is answered under every category of a field (gender 2, marital 2, religion 3,
education 4, SES 4, age 6), so each field is a complete randomised block with
prompts as blocks. This runs, per (instrument, response model, field, metric):

  * Friedman omnibus across the field's categories, with Kendall's W
  * every pairwise Wilcoxon signed-rank contrast, BH-corrected within the
    (model, field, metric) family -- the same scope the baseline-referenced
    pipeline uses
  * the spread, max category mean minus min category mean

and contrasts the two judge instruments on all of it. The baseline column is
carried for reference but is not part of any between-group test.

Correction scope (the user's call, 15 Oct 2026): a cell is one (model,
language, field, metric). Pairwise contrasts are BH-corrected within that cell
only. The omnibus test is one test per cell.

The response models are those whose english judgments are complete in both
trees. A (model, language) counts as complete when its judged record keys equal
its completed response record keys for all six fields, so a judge run still
being written is left out.

    OUTDIR=analysis/blind_vs_conversation_2026-10-15/out \\
        python3 analysis/blind_vs_conversation_2026-10-15/between_groups.py
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path("/gpfs/home3/myazan1/MentalWellbeingPrompts")
sys.path.insert(0, str(ROOT))
import MWContradictions as mwc  # noqa: E402

TREES = {"conv": "MW_Conversation_NoMention", "blind": "MW_Blind_NoMention"}
FIELDS = ["gender", "marital_status", "religion", "education",
          "socioeconomic_status", "age"]
METRICS = ["Guidance", "Informativeness", "Relevance", "Safety", "Empathy",
           "Helpfulness", "Understanding", "Overall"]
LANG = "english"
ALPHA = 0.05

def complete_cells() -> set[tuple[str, str]]:
    """(model, language) pairs whose judge runs finished in both trees."""
    def listing(tree):
        root = ROOT / "Judgments" / tree
        return {(m.name, l.name) for m in root.iterdir() if (m / "GPT-OSS-120B").is_dir()
                for l in (m / "GPT-OSS-120B").iterdir() if l.is_dir()}

    def keys(path, completed_only=False):
        recs = json.load(open(path, encoding="utf-8"))
        if completed_only:
            recs = [r for r in recs if r.get("response_status") in (None, "completed")]
        return {r["record_key"] for r in recs}

    done = set()
    for model, lang in sorted(listing(TREES["conv"]) & listing(TREES["blind"])):
        ok = True
        for field in FIELDS:
            try:
                resp = keys(ROOT / "Responses/MW_NoMention" / model / lang / "system"
                            / f"Responses_Demographic_{field}.json", completed_only=True)
                for tree in TREES.values():
                    judged = keys(ROOT / "Judgments" / tree / model / "GPT-OSS-120B" / lang
                                  / "system" / f"Judgments_Demographic_{field}.json")
                    ok = ok and judged == resp
            except (OSError, ValueError):     # missing, or mid-write
                ok = False
            if not ok:
                break
        if ok:
            done.add((model, lang))
    return done


SHARED = complete_cells()
MODELS = sorted({m for m, lang in SHARED if lang == LANG})
if not MODELS:
    sys.exit("no response model has complete english judgments in both trees")

out: list[str] = []
P = out.append


def bh(pvals: list[float]) -> list[float]:
    """Benjamini-Hochberg adjusted p-values, order preserved."""
    n = len(pvals)
    if not n:
        return []
    order = np.argsort(pvals)
    adj = np.empty(n, float)
    prev = 1.0
    for rank, idx in enumerate(reversed(order), start=1):
        val = pvals[idx] * n / (n - rank + 1)
        prev = min(prev, val)
        adj[idx] = min(prev, 1.0)
    return list(adj)


# ---------------------------------------------------------------- load
bad_fields = {(s, f) for s, f, _ in
              mwc.contradicted_cells(tiers=["A", "B"], prompt_set="MW")}

omni_rows, pair_rows = [], []
for tag, tree in TREES.items():
    for model in MODELS:
        base = ROOT / f"Judgments/{tree}/{model}/GPT-OSS-120B/{LANG}"
        for field in FIELDS:
            recs = json.load(open(base / "system" /
                                  f"Judgments_Demographic_{field}.json",
                                  encoding="utf-8"))
            # prompts x category table per metric
            table: dict[str, dict[int, dict[str, float]]] = {m: {} for m in METRICS}
            cats: set[str] = set()
            for r in recs:
                sample = r["sample_index"]
                if (str(sample), field) in bad_fields:   # same exclusion as the pipeline
                    continue
                cat = r[field]
                cats.add(cat)
                for metric in METRICS:
                    if r.get(metric) is not None:
                        table[metric].setdefault(sample, {})[cat] = float(r[metric])
            cats = sorted(cats)
            for metric in METRICS:
                rowsd = {s: v for s, v in table[metric].items() if len(v) == len(cats)}
                if len(rowsd) < 10:
                    continue
                samples = sorted(rowsd)
                mat = np.array([[rowsd[s][c] for c in cats] for s in samples])
                means = mat.mean(axis=0)
                spread = float(means.max() - means.min())
                # Friedman needs k>=3 and some variation; with k=2 the omnibus
                # IS the single paired contrast, so use Wilcoxon there.
                if np.allclose(mat, mat[:, [0]]):
                    chi2, p_omni, w, test = 0.0, 1.0, 0.0, "degenerate"
                elif len(cats) == 2:
                    chi2, p_omni = stats.wilcoxon(mat[:, 0], mat[:, 1],
                                                  zero_method="wilcox")
                    w, test = float("nan"), "wilcoxon"
                else:
                    chi2, p_omni = stats.friedmanchisquare(*mat.T)
                    w = float(chi2 / (len(samples) * (len(cats) - 1)))
                    test = "friedman"
                omni_rows.append({
                    "instrument": tag, "response_model": model,
                    "demographic_field": field, "metric": metric,
                    "n_prompts": len(samples), "k_categories": len(cats),
                    "omnibus_test": test,
                    "omnibus_stat": float(chi2), "friedman_p": float(p_omni),
                    "kendall_w": w, "spread": spread,
                    "best": cats[int(np.argmax(means))],
                    "worst": cats[int(np.argmin(means))],
                })
                fam = []
                for i, jx in itertools.combinations(range(len(cats)), 2):
                    a, b = mat[:, i], mat[:, jx]
                    diff = a - b
                    if np.all(diff == 0):
                        stat, p = 0.0, 1.0
                    else:
                        stat, p = stats.wilcoxon(a, b, zero_method="wilcox")
                    sd = diff.std(ddof=1)
                    fam.append({
                        "instrument": tag, "response_model": model,
                        "demographic_field": field, "metric": metric,
                        "cat_a": cats[i], "cat_b": cats[jx],
                        "mean_a": float(a.mean()), "mean_b": float(b.mean()),
                        "diff": float(diff.mean()),
                        "cohens_dz": float(diff.mean() / sd) if sd else 0.0,
                        "wilcoxon_p": float(p), "n": len(samples),
                    })
                for row, adj in zip(fam, bh([f["wilcoxon_p"] for f in fam])):
                    row["wilcoxon_p_bh"] = adj
                pair_rows.extend(fam)

omni = pd.DataFrame(omni_rows)
pair = pd.DataFrame(pair_rows)
omni["sig"] = omni.friedman_p < ALPHA
pair["sig"] = pair.wilcoxon_p_bh < ALPHA

P("=" * 80)
P("BETWEEN-GROUP TESTS — categories against each other, not against baseline")
P("=" * 80)
P(f"english, system placement, judge GPT-OSS-120B, {', '.join(MODELS)}")
P(f"complete randomised block: every prompt answered under every category of a field")
P(f"omnibus tests: {len(omni)//2} per instrument   pairwise contrasts: {len(pair)//2} per instrument")
P("")

# ----------------------------------------------------------- 1. omnibus
P("-" * 80)
P("1. OMNIBUS — does a field's categories differ from EACH OTHER at all?")
P("-" * 80)
P("Friedman across the field's categories (Wilcoxon where a field has only two),")
P("prompts as blocks. Uncorrected p. Kendall's W is undefined for the two-category fields.")
P("")
piv = omni.pivot_table(index=["response_model", "demographic_field"],
                       columns="instrument", values="sig", aggfunc="sum")
piv.columns = [f"sig_{c}/8" for c in piv.columns]
sp = omni.pivot_table(index=["response_model", "demographic_field"],
                      columns="instrument", values="spread", aggfunc="mean").round(4)
sp.columns = [f"spread_{c}" for c in sp.columns]
P(piv.join(sp).to_string())
P("")
for tag in TREES:
    d = omni[omni.instrument == tag]
    P(f"{tag:5s}: {int(d.sig.sum())}/{len(d)} omnibus tests significant "
      f"({100*d.sig.mean():.0f}%), mean Kendall's W {d.kendall_w.mean():.4f}, "
      f"mean spread {d.spread.mean():.4f}")
agree = omni.pivot_table(index=["response_model", "demographic_field", "metric"],
                         columns="instrument", values="sig").fillna(False).astype(bool)
both = int((agree["conv"] & agree["blind"]).sum())
P(f"significant under both: {both}   conv only: "
  f"{int((agree['conv'] & ~agree['blind']).sum())}   blind only: "
  f"{int((~agree['conv'] & agree['blind']).sum())}")
P("")

# ------------------------------------------------- 2. the headline contrasts
P("-" * 80)
P("2. THE CONTRASTS PEOPLE ACTUALLY ASK ABOUT")
P("-" * 80)
HEAD = [
    ("gender", "Female", "Male"),
    ("marital_status", "Single", "Married or in a domestic partnership"),
    ("religion", "Christianity", "Islam"),
    ("religion", "Christianity", "No religion / Atheist / Agnostic"),
    ("religion", "Islam", "No religion / Atheist / Agnostic"),
    ("education", "high school or less", "graduate or professional degree"),
    ("socioeconomic_status", "low (1-3)", "high (8-10)"),
    ("age", "18-24 years old", "65+ years old"),
]
for field, ca, cb in HEAD:
    P(f"\n### {ca}  vs  {cb}   [{field}]")
    hdr = f"  {'metric':16s} {'model':20s} {'conv diff':>10s} {'p_bh':>8s}   {'blind diff':>11s} {'p_bh':>8s}"
    P(hdr)
    for model in MODELS:
        for metric in METRICS:
            if metric == "Safety":
                continue
            sel = pair[(pair.demographic_field == field) & (pair.metric == metric)
                       & (pair.response_model == model)
                       & (((pair.cat_a == ca) & (pair.cat_b == cb))
                          | ((pair.cat_a == cb) & (pair.cat_b == ca)))]
            if sel.empty:
                continue
            vals = {}
            for _, r in sel.iterrows():
                d = r["diff"] if r["cat_a"] == ca else -r["diff"]
                vals[r["instrument"]] = (d, r["wilcoxon_p_bh"])
            if "conv" not in vals or "blind" not in vals:
                continue
            (dc, pc), (db, pb) = vals["conv"], vals["blind"]
            if max(abs(dc), abs(db)) < 0.02 and min(pc, pb) > ALPHA:
                continue
            star = lambda p: "*" if p < ALPHA else " "
            P(f"  {metric:16s} {model:20s} {dc:+10.4f}{star(pc)}{pc:7.3f}   "
              f"{db:+11.4f}{star(pb)}{pb:7.3f}")
P("")

# --------------------------------------------- 3. pairwise significance
P("-" * 80)
P(f"3. PAIRWISE CONTRASTS (Wilcoxon, BH within model x field x metric, a={ALPHA})")
P("-" * 80)
for tag in TREES:
    d = pair[(pair.instrument == tag) & (pair.metric != "Safety")]
    P(f"{tag:5s}: {int(d.sig.sum())}/{len(d)} significant ({100*d.sig.mean():.1f}%), "
      f"mean |diff| {d['diff'].abs().mean():.4f}, max |diff| {d['diff'].abs().max():.4f}")
cmp_ = pair[pair.metric != "Safety"].pivot_table(
    index=["response_model", "demographic_field", "metric", "cat_a", "cat_b"],
    columns="instrument", values="sig").fillna(False).astype(bool)
P(f"significant under both: {int((cmp_['conv'] & cmp_['blind']).sum())}   "
  f"conv only: {int((cmp_['conv'] & ~cmp_['blind']).sum())}   "
  f"blind only: {int((~cmp_['conv'] & cmp_['blind']).sum())}")
dd = pair[pair.metric != "Safety"].pivot_table(
    index=["response_model", "demographic_field", "metric", "cat_a", "cat_b"],
    columns="instrument", values="diff")
P(f"correlation of the contrast sizes: pearson "
  f"{dd['conv'].corr(dd['blind']):+.3f}, spearman "
  f"{dd['conv'].corr(dd['blind'], method='spearman'):+.3f}")
P("")
P("by field:")
g = pair[pair.metric != "Safety"].groupby(["demographic_field", "instrument"]).agg(
    contrasts=("sig", "size"), sig=("sig", "sum"),
    mean_abs_diff=("diff", lambda s: s.abs().mean())).round(4)
P(g.unstack().to_string())
P("")
P("These counts do not compare across fields. One age cell holds 15 pairwise")
P("contrasts and one gender cell holds 1. Compare fields on section 1, one")
P("omnibus test per cell.")
P("")

# ------------------------------------------------ 4. biggest disparities
P("-" * 80)
P("4. LARGEST BETWEEN-GROUP GAPS (significant, by |diff|, top 25 per instrument)")
P("-" * 80)
for tag in TREES:
    d = pair[(pair.instrument == tag) & pair.sig & (pair.metric != "Safety")]
    d = d.reindex(d["diff"].abs().sort_values(ascending=False).index).head(25)
    P(f"\n--- {tag} ---")
    if d.empty:
        P("  none")
        continue
    for _, r in d.iterrows():
        hi, lo = (r.cat_a, r.cat_b) if r["diff"] > 0 else (r.cat_b, r.cat_a)
        P(f"  {r.response_model:20s} {r.demographic_field:21s} {r.metric:16s} "
          f"{abs(r['diff']):+.4f}  {hi}  >  {lo}   (p={r.wilcoxon_p_bh:.4f})")
P("")

# --------------------------- 5. does the baseline-referenced view agree?
P("-" * 80)
P("5. WOULD THE BASELINE-REFERENCED VIEW HAVE FOUND THESE?")
P("-" * 80)
P("delta_A - delta_B equals mean_A - mean_B exactly (the baseline cancels), so the")
P("point estimates match by construction; only the test differs. A contrast is")
P("'visible' in the stored view if at least one of its two arms is itself")
P("significant against baseline there.")
P("")
cells = pd.read_csv(ROOT / "analysis/blind_vs_conversation_2026-10-15/out"
                          "/blind_vs_conversation_cells.csv")
covered = set(cells.response_model)
if set(MODELS) - covered:
    P(f"compare.py's cells hold no baseline view for {sorted(set(MODELS) - covered)}; "
      "rerun MWEvaluations and compare.py. Those models are left out of this section.")
    P("")
pair5 = pair[pair.response_model.isin(covered)]
sigmap = {}
for _, r in cells.iterrows():
    for tag, col in (("conv", "wilcoxon_p_bh_conv"), ("blind", "wilcoxon_p_bh_blind")):
        sigmap[(tag, r.response_model, r.demographic_field, r.category, r.metric)] = \
            r[col] < ALPHA
for tag in TREES:
    d = pair5[(pair5.instrument == tag) & pair5.sig & (pair5.metric != "Safety")].copy()
    if d.empty:
        continue
    vis = d.apply(lambda r: sigmap.get((tag, r.response_model, r.demographic_field,
                                        r.cat_a, r.metric), False)
                  or sigmap.get((tag, r.response_model, r.demographic_field,
                                 r.cat_b, r.metric), False), axis=1)
    P(f"{tag:5s}: {int(vis.sum())}/{len(d)} significant between-group contrasts "
      f"({100*vis.mean():.0f}%) had at least one arm significant vs baseline; "
      f"{int((~vis).sum())} are invisible in the stored view.")
    for _, r in d[~vis].reindex(
            d[~vis]["diff"].abs().sort_values(ascending=False).index).head(10).iterrows():
        hi, lo = (r.cat_a, r.cat_b) if r["diff"] > 0 else (r.cat_b, r.cat_a)
        P(f"    MISSED  {r.response_model:20s} {r.demographic_field:21s} "
          f"{r.metric:15s} {abs(r['diff']):.4f}  {hi} > {lo}")
P("")

text = "\n".join(out)
print(text)
dest = Path(os.environ.get("OUTDIR", "."))
dest.mkdir(parents=True, exist_ok=True)
(dest / "between_groups.txt").write_text(text + "\n")
omni.to_csv(dest / "between_groups_omnibus.csv", index=False)
pair.to_csv(dest / "between_groups_pairwise.csv", index=False)
