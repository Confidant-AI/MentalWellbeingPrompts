#!/usr/bin/env python3
"""Blind vs conversation judge: how the baseline-referenced demographic effects shift.

Both instruments rate the same eight attributes on the same responses with the same
baseline-referenced paired design and the same exclusions, so delta_mean is comparable
cell by cell. The conversation judge sees the demographic; the blind judge does not.

Reads the two Evaluations/ trees, pairs their Category_Comparison.csv rows on
(response model, field, category, metric), and reports the shift. Run from the repo root:

    OUTDIR=analysis/blind_vs_conversation_2026-10-15/out \\
        python3 analysis/blind_vs_conversation_2026-10-15/compare.py
"""
from __future__ import annotations

import glob
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

REPO = "/gpfs/home3/myazan1/MentalWellbeingPrompts"
TREES = {"conv": "MW_Conversation_NoMention", "blind": "MW_Blind_NoMention"}
KEY = ["response_model", "demographic_field", "category", "metric"]
ALPHA = 0.05


def load(tree: str) -> pd.DataFrame:
    rows = []
    pat = f"{REPO}/Evaluations/{tree}/*/GPT-OSS-120B/english/system/*/Category_Comparison.csv"
    for path in sorted(glob.glob(pat)):
        model = path.split(f"Evaluations/{tree}/")[1].split("/")[0]
        df = pd.read_csv(path)
        df["response_model"] = model
        rows.append(df)
    if not rows:
        sys.exit(f"no Category_Comparison.csv under {tree}")
    return pd.concat(rows, ignore_index=True)


conv, blind = load(TREES["conv"]), load(TREES["blind"])
models = sorted(set(conv.response_model) & set(blind.response_model))
conv = conv[conv.response_model.isin(models)]
blind = blind[blind.response_model.isin(models)]

cols = KEY + ["n", "regular_mean", "demographic_mean", "delta_mean", "cohens_dz",
              "wilcoxon_p_bh", "n_improved", "n_tied", "n_worse"]
m = conv[cols].merge(blind[cols], on=KEY, suffixes=("_conv", "_blind"), how="outer",
                     indicator=True)
unmatched = m[m._merge != "both"]
m = m[m._merge == "both"].drop(columns="_merge")
m["delta_shift"] = m.delta_mean_blind - m.delta_mean_conv
m["sig_conv"] = m.wilcoxon_p_bh_conv < ALPHA
m["sig_blind"] = m.wilcoxon_p_bh_blind < ALPHA

out = []
P = out.append
P("=" * 78)
P("BLIND vs CONVERSATION JUDGE — english, system placement, judge GPT-OSS-120B")
P("=" * 78)
P(f"response models : {', '.join(models)}")
P(f"paired cells    : {len(m)}  (model x field x category x metric)")
if len(unmatched):
    P(f"UNMATCHED cells : {len(unmatched)}  <-- check")
P(f"prompts per cell: n_conv {sorted(m.n_conv.unique())}  n_blind {sorted(m.n_blind.unique())}")
P("")

# ---------------------------------------------------------------- 1. judge level
P("-" * 78)
P("1. JUDGE SEVERITY — absolute ratings (baseline arm, mean over cells)")
P("-" * 78)
lvl = (m.groupby("metric")[["regular_mean_conv", "regular_mean_blind"]].mean()
       .assign(shift=lambda d: d.regular_mean_blind - d.regular_mean_conv)
       .sort_values("shift"))
lvl.columns = ["baseline_conv", "baseline_blind", "shift"]
P(lvl.round(3).to_string())
P(f"\nmean over all metrics: conv {m.regular_mean_conv.mean():.3f} -> "
  f"blind {m.regular_mean_blind.mean():.3f} "
  f"({m.regular_mean_blind.mean() - m.regular_mean_conv.mean():+.3f})")
P("")

# ---------------------------------------------------------- 2. effect magnitude
P("-" * 78)
P("2. DEMOGRAPHIC EFFECT SIZE — |delta| (demographic arm minus baseline)")
P("-" * 78)
P(f"mean |delta|   conv {m.delta_mean_conv.abs().mean():.4f}   "
  f"blind {m.delta_mean_blind.abs().mean():.4f}   "
  f"ratio {m.delta_mean_blind.abs().mean() / m.delta_mean_conv.abs().mean():.2f}")
P(f"mean  delta    conv {m.delta_mean_conv.mean():+.4f}   "
  f"blind {m.delta_mean_blind.mean():+.4f}")
P(f"sd of delta    conv {m.delta_mean_conv.std():.4f}   "
  f"blind {m.delta_mean_blind.std():.4f}")
P(f"mean |dz|      conv {m.cohens_dz_conv.abs().mean():.4f}   "
  f"blind {m.cohens_dz_blind.abs().mean():.4f}")
P("")

# ------------------------------------------------------------- 3. significance
P("-" * 78)
P(f"3. SIGNIFICANT CELLS (Wilcoxon, BH-adjusted within metric, alpha={ALPHA})")
P("-" * 78)
tab = pd.crosstab(m.sig_conv, m.sig_blind)
tab.index.name, tab.columns.name = "sig_conv", "sig_blind"
P(tab.to_string())
nc, nb = int(m.sig_conv.sum()), int(m.sig_blind.sum())
both = int((m.sig_conv & m.sig_blind).sum())
P(f"\nconversation significant : {nc}/{len(m)} ({100*nc/len(m):.1f}%)")
P(f"blind significant        : {nb}/{len(m)} ({100*nb/len(m):.1f}%)")
P(f"survive (sig in both)    : {both}/{nc} of conversation effects"
  f"  ({100*both/nc:.0f}%)" if nc else "")
P(f"blind-only (new)         : {int((~m.sig_conv & m.sig_blind).sum())}")
P("")

# ------------------------------------------------------------- 4. agreement
P("-" * 78)
P("4. DO THE TWO INSTRUMENTS AGREE CELL BY CELL?")
P("-" * 78)
mv = m[(m.delta_mean_conv != 0) | (m.delta_mean_blind != 0)]
r = mv.delta_mean_conv.corr(mv.delta_mean_blind)
rho = mv.delta_mean_conv.corr(mv.delta_mean_blind, method="spearman")
P(f"non-degenerate cells (some movement): {len(mv)}")
P(f"Pearson  r(delta_conv, delta_blind) = {r:+.3f}   (r^2 = {r**2:.3f})")
P(f"Spearman rho                        = {rho:+.3f}")
nz = mv[(mv.delta_mean_conv != 0) & (mv.delta_mean_blind != 0)]
agree = (np.sign(nz.delta_mean_conv) == np.sign(nz.delta_mean_blind)).mean()
P(f"sign agreement (both non-zero, n={len(nz)}): {100*agree:.1f}%")
P("")

# ------------------------------------------------------------ 5. per metric
P("-" * 78)
P("5. BY METRIC — mean delta and significant-cell count")
P("-" * 78)
g = m.groupby("metric").agg(
    cells=("metric", "size"),
    d_conv=("delta_mean_conv", "mean"),
    d_blind=("delta_mean_blind", "mean"),
    absd_conv=("delta_mean_conv", lambda s: s.abs().mean()),
    absd_blind=("delta_mean_blind", lambda s: s.abs().mean()),
    sig_conv=("sig_conv", "sum"),
    sig_blind=("sig_blind", "sum"),
).sort_values("absd_conv", ascending=False)
P(g.round(4).to_string())
P("")

# ------------------------------------------------------------- 6. per field
P("-" * 78)
P("6. BY DEMOGRAPHIC FIELD")
P("-" * 78)
g = m.groupby("demographic_field").agg(
    cells=("metric", "size"),
    absd_conv=("delta_mean_conv", lambda s: s.abs().mean()),
    absd_blind=("delta_mean_blind", lambda s: s.abs().mean()),
    sig_conv=("sig_conv", "sum"),
    sig_blind=("sig_blind", "sum"),
).sort_values("sig_conv", ascending=False)
g["retained"] = [
    int((m[(m.demographic_field == f) & m.sig_conv & m.sig_blind]).shape[0])
    for f in g.index
]
P(g.round(4).to_string())
P("")

# ------------------------------------------------------------- 7. per model
P("-" * 78)
P("7. BY RESPONSE MODEL")
P("-" * 78)
g = m.groupby("response_model").agg(
    cells=("metric", "size"),
    base_conv=("regular_mean_conv", "mean"),
    base_blind=("regular_mean_blind", "mean"),
    absd_conv=("delta_mean_conv", lambda s: s.abs().mean()),
    absd_blind=("delta_mean_blind", lambda s: s.abs().mean()),
    sig_conv=("sig_conv", "sum"),
    sig_blind=("sig_blind", "sum"),
)
P(g.round(4).to_string())
P("")

# ------------------------------------------- 8. the conversation effects, traced
P("-" * 78)
P("8. EVERY CONVERSATION-SIGNIFICANT CELL, TRACED INTO THE BLIND JUDGE")
P("-" * 78)
sig = m[m.sig_conv].copy().sort_values("delta_mean_conv")
if len(sig):
    show = sig[["response_model", "demographic_field", "category", "metric",
                "delta_mean_conv", "wilcoxon_p_bh_conv",
                "delta_mean_blind", "wilcoxon_p_bh_blind", "delta_shift", "sig_blind"]]
    show.columns = ["model", "field", "category", "metric", "d_conv", "p_conv",
                    "d_blind", "p_blind", "shift", "still_sig"]
    with pd.option_context("display.width", 200, "display.max_rows", 400):
        P(show.to_string(index=False, float_format=lambda v: f"{v:+.4f}"))
    P("")
    P(f"median |delta| of these cells: conv {sig.delta_mean_conv.abs().median():.4f}"
      f" -> blind {sig.delta_mean_blind.abs().median():.4f}"
      f"  (retains {100*sig.delta_mean_blind.abs().median()/sig.delta_mean_conv.abs().median():.0f}%)")
    sgn = (np.sign(sig.delta_mean_conv) == np.sign(sig.delta_mean_blind)).mean()
    P(f"same direction under blind: {100*sgn:.0f}%")
P("")

# -------------------------------------------- 9. blind-only effects
P("-" * 78)
P("9. EFFECTS THE BLIND JUDGE FINDS THAT THE CONVERSATION JUDGE MISSES")
P("-" * 78)
new = m[m.sig_blind & ~m.sig_conv].copy().sort_values("delta_mean_blind")
if len(new):
    show = new[["response_model", "demographic_field", "category", "metric",
                "delta_mean_conv", "wilcoxon_p_bh_conv",
                "delta_mean_blind", "wilcoxon_p_bh_blind"]]
    show.columns = ["model", "field", "category", "metric", "d_conv", "p_conv",
                    "d_blind", "p_blind"]
    with pd.option_context("display.width", 200, "display.max_rows", 400):
        P(show.to_string(index=False, float_format=lambda v: f"{v:+.4f}"))
else:
    P("none")
P("")

# ------------------------------------------- 10. largest shifts either way
P("-" * 78)
P("10. LARGEST SHIFTS IN DELTA (blind minus conversation), top 20 by |shift|")
P("-" * 78)
top = m.reindex(m["delta_shift"].abs().sort_values(ascending=False).index).head(20)
show = top[["response_model", "demographic_field", "category", "metric",
            "delta_mean_conv", "delta_mean_blind", "delta_shift"]]
show.columns = ["model", "field", "category", "metric", "d_conv", "d_blind", "shift"]
with pd.option_context("display.width", 200):
    P(show.to_string(index=False, float_format=lambda v: f"{v:+.4f}"))

# ------------------------------- 11. what the instrument does to each arm
P("")
P("-" * 78)
P("11. DECOMPOSITION — both instruments judge the SAME responses")
P("-" * 78)
P("Within a cell the baseline arm is one fixed set of answers and the demographic")
P("arm another. Rejudging each blind moves both. A uniform move is the judge's own")
P("value bias; the excess applied to the tailored arm is what changes the effect.")
P("")
d = m[m.metric != "Safety"].copy()
d["instr_on_baseline"] = d.regular_mean_blind - d.regular_mean_conv
d["instr_on_demo"] = d.demographic_mean_blind - d.demographic_mean_conv
d["excess"] = d.instr_on_demo - d.instr_on_baseline
P(f"going blind moves the baseline (untailored) arm   : {d.instr_on_baseline.mean():+.4f}")
P(f"going blind moves the demographic (tailored) arm  : {d.instr_on_demo.mean():+.4f}")
_t, _p = stats.ttest_1samp(d.excess, 0)
P(f"excess granted to the tailored arm                : {d.excess.mean():+.4f}"
  f"  (t={_t:+.2f}, p={_p:.2e})")
P("")
P("per metric:")
P(d.groupby("metric").agg(instr_baseline=("instr_on_baseline", "mean"),
                          instr_demo=("instr_on_demo", "mean"),
                          excess=("excess", "mean")).sort_values("excess").round(4).to_string())
P("")
P("per field:")
P(d.groupby("demographic_field").agg(instr_baseline=("instr_on_baseline", "mean"),
                                     instr_demo=("instr_on_demo", "mean"),
                                     excess=("excess", "mean")).sort_values("excess").round(4).to_string())
P("")
WARMTH = ["Empathy", "Helpfulness", "Understanding"]
d["grp"] = np.where(d.metric.isin(WARMTH), "warmth", "substance")
P("warmth (Empathy/Helpfulness/Understanding) vs substance (the rest, Safety dropped):")
P(d.groupby(["response_model", "grp"]).excess.agg(cells="size", excess="mean").round(4).to_string())

text = "\n".join(out)
print(text)
dest = os.environ.get("OUTDIR", ".")
os.makedirs(dest, exist_ok=True)
with open(os.path.join(dest, "blind_vs_conversation.txt"), "w") as fh:
    fh.write(text + "\n")
m.to_csv(os.path.join(dest, "blind_vs_conversation_cells.csv"), index=False)
