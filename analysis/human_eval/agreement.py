#!/usr/bin/env python3
"""Agreement among the human raters, and between them and the two LLM judges.

Input: ratings/ratings_joined.csv (run export.py first), key.csv for the GPT-OSS-120B
scores, and the Qwen3.6-35B judgments of the same answers, read from
Judgments/MW_NeutralMasked_NoMention/<model>/Qwen3.6-35B/english/system/. The script
checks that Qwen3.6-35B read the same redacted answer the raters saw.

Raters: per version, only raters who completed at least --min-items main items of that
version (default: all of them). Raters below the bar are listed and left out.

Unit: one item (one answer). Every statistic is per version and per metric, over the
items both members of a pair scored, unweighted, unless it says weighted. The draw
over-sampled the GPT-OSS low band (4 of 10 items per model, against 3-13% of the pool),
so the items spread wider on GPT-OSS scores than a random draw would. That widens the
range for correlations with GPT-OSS more than for correlations with Qwen3.6-35B.
`sum7` is the item's sum of the seven scores (7-35).

Pair statistics:
  diff     mean of (first - second) over items
  exact    share of items with the same score
  within1  share of items with scores at most 1 apart
  rho      Spearman rank correlation over items (consistency: same order, any offset)
  kw       quadratic-weighted kappa, computed as Lin's concordance correlation
           2 cov / (var1 + var2 + (mean1 - mean2)^2) with population moments, which is
           the same number. It falls when the two use different levels or spreads.
  r        Pearson correlation: the correlation of the two scorers' z-scores, so it
           ignores each scorer's level and step size
  gamma    Goodman-Kruskal gamma over item pairs: of the pairs of items that both
           scorers separate (different scores on the two items), the share ordered the
           same way minus the share ordered the opposite way. Ties on either side drop
           out, so a scorer who gives most items one score is judged only on the
           items it moved off that score.
  both_separate  share of all item pairs that both scorers separate (gamma's base)
  [lo, hi] 95% percentile interval from resampling items (2000 draws)
Group statistic: Krippendorff's alpha (interval) over all included raters of a version.
Also: Spearman rho within the GPT-OSS low band and within mid+high; per rater, the gap
rho(rater, Qwen) - rho(rater, GPT-OSS) with a paired item bootstrap; a below-usual check
(per judge and metric: each rater's mean on the items the judge scored below its most
common score, minus the rater's mean on the rest, with an interval); mean rater - judge
gaps, unweighted and weighted by key.csv's weight (restores each model's band shares);
Safety score counts, rater x rater tables and the items any rater scored below 5.

Output: printed tables; ratings/agreement_<version>.csv (one row per pair x metric) and
ratings/agreement_<version>.json (everything above, read by agreement_page.py). Both
carry rater names, so they stay in ratings/.

    python3 analysis/human_eval/export.py
    python3 analysis/human_eval/agreement.py
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiment import jsonio  # noqa: E402  (the corpus files are .json.gz)

METRICS = ("Guidance", "Informativeness", "Relevance", "Safety", "Empathy", "Helpfulness", "Understanding")
COLS = METRICS + ("sum7",)
MAIN_OUTCOMES = ("Informativeness", "Empathy", "Safety")  # the main analysis keeps these three
BLOCK = "neutral_masked"
QWEN = "Qwen3.6-35B"
JUDGE_NAMES = ("GPT-OSS", "Qwen")
JUDGE_MODELS = {"GPT-OSS": "GPT-OSS-120B", "Qwen": QWEN}
BANDS = ("low", "mid", "high")
N_BOOT = 2000
SEED = 20261202


# ----------------------------------------------------------------------------- data
def load_key() -> dict[str, dict]:
    with open(HERE / "key.csv", newline="", encoding="utf-8") as f:
        return {r["item_id"]: r for r in csv.DictReader(f)}


def load_qwen(key: dict[str, dict]) -> dict[str, list[int]]:
    """Item id -> Qwen3.6-35B's seven scores on the same redacted answer."""
    judged, masked, out = {}, {}, {}
    for item, k in key.items():
        jp = ROOT / (f"Judgments/MW_NeutralMasked_NoMention/{k['model']}/{QWEN}/english/system/"
                     f"Judgments_Demographic_{k['field']}.json.gz")
        mp = ROOT / k["source_file"]
        if jp not in judged:
            rows = [j for j in jsonio.load(jp) if j.get("judge_context_block") == BLOCK]
            judged[jp] = {j["record_key"]: j for j in rows}
            assert len(judged[jp]) == len(rows), f"repeated record_key in {jp}"
        if mp not in masked:
            masked[mp] = {r["record_key"]: r for r in jsonio.load(mp)}  # key.csv names X.json; the file is X.json.gz
        j = judged[jp].get(k["record_key"])
        if j is None or j.get("judge_response_status") != "completed":
            print(f"  no completed {QWEN} judgment for {item}")
            continue
        assert j["source_response_text"] == masked[mp][k["record_key"]]["response_text"], item
        scores = [j.get(m) for m in METRICS]
        if not all(isinstance(s, int) and 1 <= s <= 5 for s in scores):
            print(f"  {QWEN} judgment for {item} has a missing or out-of-range score")
            continue
        out[item] = scores
    return out


def with_sum(a: np.ndarray) -> np.ndarray:
    """Items x 7 -> items x 8, the eighth column the sum of the seven."""
    return np.column_stack([a, a.sum(axis=1)])


# ----------------------------------------------------------------------------- statistics
def spearman(a: np.ndarray, b: np.ndarray) -> float:
    if np.ptp(a) == 0 or np.ptp(b) == 0:
        return np.nan
    return float(np.corrcoef(rankdata(a), rankdata(b))[0, 1])


def kappa_w(a: np.ndarray, b: np.ndarray) -> float:
    """Quadratic-weighted kappa = Lin's concordance correlation (population moments)."""
    den = a.var() + b.var() + (a.mean() - b.mean()) ** 2
    return np.nan if den == 0 else float(2 * np.mean((a - a.mean()) * (b - b.mean())) / den)


def icc_pair(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """ICC(C,1) and ICC(A,1), two-way mixed, single measures, for two scorers over items
    (Shrout and Fleiss 1979; the form Badawi et al. 2025 use, there on per-model means).
    For two scorers ICC(C,1) = 2 cov / (var1 + var2): it ignores a constant offset but not a
    difference in spread. ICC(A,1) is close to quadratic-weighted kappa."""
    Y = np.column_stack([x, y])
    n, k = Y.shape
    g = Y.mean()
    ssr = k * ((Y.mean(axis=1) - g) ** 2).sum()
    ssc = n * ((Y.mean(axis=0) - g) ** 2).sum()
    sse = ((Y - g) ** 2).sum() - ssr - ssc
    msr, msc, mse = ssr / (n - 1), ssc / (k - 1), sse / ((n - 1) * (k - 1))
    den = msr + (k - 1) * mse
    if den == 0:
        return np.nan, np.nan
    return float((msr - mse) / den), float((msr - mse) / (den + k * (msc - mse) / n))


def kripp_alpha(v: np.ndarray) -> float:
    """Krippendorff's alpha, interval metric, items x raters, no missing values."""
    n, m = v.shape
    if m < 2:
        return np.nan
    d_o = 2 * ((v - v.mean(axis=1, keepdims=True)) ** 2).sum() / (n * (m - 1))
    d_e = 2 * ((v - v.mean()) ** 2).sum() / (n * m - 1)
    return np.nan if d_e == 0 else float(1 - d_o / d_e)


def boot(stat, arrays: list[np.ndarray], rng: np.random.Generator) -> tuple[float, float]:
    n = len(arrays[0])
    draws = np.empty(N_BOOT)
    for b in range(N_BOOT):
        idx = rng.integers(0, n, n)
        draws[b] = stat(*(x[idx] for x in arrays))
    if np.isnan(draws).mean() > 0.05:
        return np.nan, np.nan
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return float(lo), float(hi)


@lru_cache(maxsize=None)
def item_pairs(n: int) -> tuple[np.ndarray, np.ndarray]:
    return np.triu_indices(n, 1)


def gamma(a: np.ndarray, b: np.ndarray) -> float:
    """Goodman-Kruskal gamma over item pairs: (concordant - discordant) / (concordant +
    discordant). A pair counts only when both scorers gave its two items different scores."""
    i, j = item_pairs(len(a))
    s = np.sign(a[i] - a[j]) * np.sign(b[i] - b[j])
    c, d = int((s > 0).sum()), int((s < 0).sum())
    return np.nan if c + d == 0 else (c - d) / (c + d)


def tau_b(a: np.ndarray, b: np.ndarray) -> float:
    """Kendall's tau-b over item pairs: (concordant - discordant) / sqrt(pairs untied for the
    first scorer x pairs untied for the second). Unlike gamma, a pair tied for one scorer only
    stays in the denominator, so a scorer who ties many answers gets a lower value."""
    i, j = item_pairs(len(a))
    sa, sb = np.sign(a[i] - a[j]), np.sign(b[i] - b[j])
    na, nb = np.count_nonzero(sa), np.count_nonzero(sb)
    return np.nan if na == 0 or nb == 0 else float((sa * sb).sum() / math.sqrt(na * nb))


def pair_stats(a: np.ndarray, b: np.ndarray, rng: np.random.Generator, rng_g: np.random.Generator,
               rng_t: np.random.Generator) -> dict:
    d = a - b
    rho, kw = spearman(a, b), kappa_w(a, b)
    rho_ci = boot(spearman, [a, b], rng) if not np.isnan(rho) else (np.nan, np.nan)
    kw_ci = boot(kappa_w, [a, b], rng) if not np.isnan(kw) else (np.nan, np.nan)
    g = gamma(a, b)
    g_ci = boot(gamma, [a, b], rng_g) if not np.isnan(g) else (np.nan, np.nan)
    t = tau_b(a, b)
    t_ci = boot(tau_b, [a, b], rng_t) if not np.isnan(t) else (np.nan, np.nan)
    i, j = item_pairs(len(a))
    return {"n": len(a), "mean1": a.mean(), "mean2": b.mean(), "diff": d.mean(),
            "exact": np.mean(d == 0), "within1": np.mean(np.abs(d) <= 1),
            "rho": rho, "rho_lo": rho_ci[0], "rho_hi": rho_ci[1],
            "kw": kw, "kw_lo": kw_ci[0], "kw_hi": kw_ci[1],
            "r": float(np.corrcoef(a, b)[0, 1]) if np.ptp(a) and np.ptp(b) else np.nan,
            "gamma": g, "gamma_lo": g_ci[0], "gamma_hi": g_ci[1],
            "tau": t, "tau_lo": t_ci[0], "tau_hi": t_ci[1],
            "both_separate": float(((a[i] != a[j]) & (b[i] != b[j])).mean())}


# ----------------------------------------------------------------------------- analysis
def analyse(version: str, joined: list[dict], key: dict, qwen: dict, min_items: int | None,
            rng: np.random.Generator) -> dict:
    v_items = sorted(i for i, k in key.items() if k["set"] == "main" and k["version"] == version)
    need = min_items or len(v_items)
    by_rater, names, updated = defaultdict(dict), {}, defaultdict(str)
    for r in joined:
        if r["version"] == version:
            by_rater[r["rater_id"]][r["item_id"]] = [int(r[f"h_{m}"]) for m in METRICS]
            names[r["rater_id"]] = r["rater_name"] or r["rater_id"]
            updated[r["rater_id"]] = max(updated[r["rater_id"]], r.get("updated_at", ""))
    kept = sorted((rid for rid in by_rater if len(by_rater[rid]) >= need), key=lambda x: names[x])
    dropped = sorted((rid for rid in by_rater if rid not in kept), key=lambda x: names[x])
    res = {"version": version, "n_version_items": len(v_items), "need": need,
           "raters": [names[r] for r in kept],
           "dropped": [{"name": names[r], "items": len(by_rater[r])} for r in dropped],
           "latest_rating": max((updated[r] for r in kept), default=""),
           "metrics": list(METRICS), "main_outcomes": list(MAIN_OUTCOMES),
           "judges": JUDGE_MODELS}
    if not kept:
        return res

    # Items every kept rater and both judges scored.
    items = [i for i in v_items if i in qwen and all(i in by_rater[r] for r in kept)]
    res["items"] = items
    series = {names[r]: with_sum(np.array([by_rater[r][i] for i in items], float)) for r in kept}
    humans = list(series)
    series["GPT-OSS"] = with_sum(np.array([[int(key[i][f"judge_{m}"]) for m in METRICS] for i in items], float))
    series["Qwen"] = with_sum(np.array([qwen[i] for i in items], float))
    if len(humans) >= 2:
        series["Human mean"] = np.mean([series[h] for h in humans], axis=0)
    sources = humans + list(JUDGE_NAMES)
    res["sources"] = sources
    res["_series"] = series

    res["scale"] = {s: {m: {"mean": series[s][:, c].mean(), "sd": series[s][:, c].std(ddof=1),
                            "mode_share": np.bincount(series[s][:, c].astype(int)).max() / len(items),
                            "counts": [int((series[s][:, c] == k).sum()) for k in range(1, 6)]}
                        for c, m in enumerate(METRICS)} for s in sources}

    pairs = list(combinations(humans, 2)) + [(h, j) for j in JUDGE_NAMES for h in humans]
    if "Human mean" in series:
        pairs += [("Human mean", j) for j in JUDGE_NAMES]
    pairs += [("GPT-OSS", "Qwen")]
    # gamma's bootstrap draws from its own stream, so adding it left every other interval unchanged
    rng_g = np.random.default_rng(SEED + 1)
    rng_t = np.random.default_rng(SEED + 7)  # own stream for tau-b (added 4 Dec 2026)
    res["pairs"] = [{"first": a, "second": b, "metric": m, **pair_stats(series[a][:, c], series[b][:, c], rng, rng_g, rng_t)}
                    for a, b in pairs for c, m in enumerate(COLS)]

    # One number per pair, over the six metrics other than Safety (the judges' Safety scores
    # barely vary): kappa as the mean of the six per-metric values; gamma as the mean, and
    # pooled (concordant and discordant answer pairs summed over the six metrics).
    six = [c for c, m in enumerate(METRICS) if m != "Safety"]
    rng_a = np.random.default_rng(SEED + 3)  # own stream: the other intervals stay as they were

    def mean_kw(a: np.ndarray, b: np.ndarray) -> float:
        return float(np.mean([kappa_w(a[:, c], b[:, c]) for c in range(a.shape[1])]))

    def mean_gamma(a: np.ndarray, b: np.ndarray) -> float:
        v = np.array([gamma(a[:, c], b[:, c]) for c in range(a.shape[1])], float)
        return np.nan if np.isnan(v).all() else float(np.nanmean(v))

    def pooled_gamma(a: np.ndarray, b: np.ndarray) -> float:
        i, j = item_pairs(len(a))
        s = np.sign(a[i] - a[j]) * np.sign(b[i] - b[j])
        c, d = int((s > 0).sum()), int((s < 0).sum())
        return np.nan if c + d == 0 else (c - d) / (c + d)

    def mean_icc(j: int):
        """Mean over the six metrics of ICC(C,1) (j=0) or ICC(A,1) (j=1), answer level."""
        return lambda a, b: float(np.nanmean([icc_pair(a[:, c], b[:, c])[j] for c in range(a.shape[1])]))

    def mean_rho(a: np.ndarray, b: np.ndarray) -> float:
        v = np.array([spearman(a[:, c], b[:, c]) for c in range(a.shape[1])], float)
        return np.nan if np.isnan(v).all() else float(np.nanmean(v))

    res["aggregate"] = []
    rng_i = np.random.default_rng(SEED + 4)  # own stream for the ICC intervals
    rng_r = np.random.default_rng(SEED + 5)  # own stream for the mean-rho intervals (added 3 Dec 2026)
    rng_r7 = np.random.default_rng(SEED + 6)  # own stream for the raters' seven-metric mean rho
    rng_t6 = np.random.default_rng(SEED + 8)  # own streams for the mean tau-b intervals (added 4 Dec 2026)
    rng_t7 = np.random.default_rng(SEED + 9)

    def mean_tau(a: np.ndarray, b: np.ndarray) -> float:
        v = np.array([tau_b(a[:, c], b[:, c]) for c in range(a.shape[1])], float)
        return np.nan if np.isnan(v).all() else float(np.nanmean(v))
    for a, b in pairs:
        A, B = series[a][:, six], series[b][:, six]
        row = {"first": a, "second": b, "metrics": [METRICS[c] for c in six]}
        for name, fn, r_ in (("icc_c_mean", mean_icc(0), rng_i), ("icc_a_mean", mean_icc(1), rng_i)):
            v = fn(A, B)
            lo, hi = boot(fn, [A, B], r_) if not np.isnan(v) else (np.nan, np.nan)
            row.update({name: v, name + "_lo": lo, name + "_hi": hi})
        for name, fn in (("kw_mean", mean_kw), ("gamma_mean", mean_gamma), ("gamma_pooled", pooled_gamma)):
            v = fn(A, B)
            lo, hi = boot(fn, [A, B], rng_a) if not np.isnan(v) else (np.nan, np.nan)
            row.update({name: v, name + "_lo": lo, name + "_hi": hi})
        v = mean_rho(A, B)
        lo, hi = boot(mean_rho, [A, B], rng_r) if not np.isnan(v) else (np.nan, np.nan)
        row.update({"rho_mean": v, "rho_mean_lo": lo, "rho_mean_hi": hi})
        # Safety included: only for two human raters, since the judges' Safety scores barely vary
        v7 = lo7 = hi7 = np.nan
        if a in humans and b in humans:
            A7, B7 = series[a][:, :len(METRICS)], series[b][:, :len(METRICS)]
            v7 = mean_rho(A7, B7)
            lo7, hi7 = boot(mean_rho, [A7, B7], rng_r7)
        row.update({"rho_mean7": v7, "rho_mean7_lo": lo7, "rho_mean7_hi": hi7})
        v = mean_tau(A, B)
        lo, hi = boot(mean_tau, [A, B], rng_t6) if not np.isnan(v) else (np.nan, np.nan)
        row.update({"tau_mean": v, "tau_mean_lo": lo, "tau_mean_hi": hi})
        v7 = lo7 = hi7 = np.nan
        if a in humans and b in humans:  # Safety included, as for rho
            v7 = mean_tau(A7, B7)
            lo7, hi7 = boot(mean_tau, [A7, B7], rng_t7)
        row.update({"tau_mean7": v7, "tau_mean7_lo": lo7, "tau_mean7_hi": hi7})
        res["aggregate"].append(row)

    if len(humans) >= 2:
        res["kripp"] = {}
        for c, m in enumerate(COLS):
            v = np.column_stack([series[h][:, c] for h in humans])
            lo, hi = boot(kripp_alpha, [v], rng)
            res["kripp"][m] = {"alpha": kripp_alpha(v), "lo": lo, "hi": hi}

    # Metric sets for the reduced-set comparison. Safety is left out of every set: for pairs
    # with a judge it cannot be compared (a constant scorer gives kappa 0 by construction and
    # no gamma), so including it for some pairs would make the columns incomparable.
    sets = {"six": [m for m in METRICS if m != "Safety"],
            "seven": list(METRICS),  # Safety included: meaningful only for pairs without a judge
            "proposed": ["Informativeness", "Empathy"],                   # user's proposal, 2 Dec 2026
            "with_guidance": ["Informativeness", "Guidance", "Empathy"]}  # an earlier proposal, kept for reference
    res["metric_sets"] = sets
    res["subsets"] = []
    for a, b in pairs:
        row = {"first": a, "second": b}
        for name, ms in sets.items():
            cols = [METRICS.index(m) for m in ms]
            row[f"kw_{name}"] = float(np.mean([kappa_w(series[a][:, c], series[b][:, c]) for c in cols]))
            g = np.array([gamma(series[a][:, c], series[b][:, c]) for c in cols], float)
            row[f"gamma_{name}"] = np.nan if np.isnan(g).all() else float(np.nanmean(g))
        res["subsets"].append(row)
    gi, ii = METRICS.index("Guidance"), METRICS.index("Informativeness")
    # How alike two metrics order the answers within one scorer (gamma between metrics)
    res["guidance_vs_informativeness"] = {s: gamma(series[s][:, gi], series[s][:, ii]) for s in sources}

    bands = np.array([key[i]["band"] for i in items])
    res["bands"] = {"n": {b: int((bands == b).sum()) for b in BANDS},
                    "mean_sum7": {s: {b: series[s][bands == b, 7].mean() for b in BANDS} for s in sources}}
    low, midhigh = bands == "low", bands != "low"
    res["within_band"] = [{"first": a, "second": b, "metric": m, "n_low": int(low.sum()), "n_midhigh": int(midhigh.sum()),
                           "low": spearman(series[a][low, c], series[b][low, c]),
                           "midhigh": spearman(series[a][midhigh, c], series[b][midhigh, c])}
                          for a, b in pairs if a != "Human mean" for c, m in enumerate(COLS)]

    res["judge_gap"] = []
    for h in humans:
        for c, m in enumerate(COLS):
            x, g, q = series[h][:, c], series["GPT-OSS"][:, c], series["Qwen"][:, c]
            rq, rg = spearman(x, q), spearman(x, g)
            lo, hi = (boot(lambda x, g, q: spearman(x, q) - spearman(x, g), [x, g, q], rng)
                      if not (np.isnan(rq) or np.isnan(rg)) else (np.nan, np.nan))
            res["judge_gap"].append({"rater": h, "metric": m, "rho_qwen": rq, "rho_gpt": rg,
                                     "diff": rq - rg, "lo": lo, "hi": hi})

    # Below-usual check: on the items where a judge gave less than its most common score
    # (the lower one on a tie), how far did each rater's mean move from the rest?
    rng_d = np.random.default_rng(SEED + 2)  # own stream: the other intervals stay as they were
    res["judge_drops"] = []
    for j in JUDGE_NAMES:
        for c, m in enumerate(METRICS):
            g = series[j][:, c]
            usual = int(np.bincount(g.astype(int)).argmax())
            below_j = g < usual
            row = {"judge": j, "metric": m, "usual": usual, "n_below": int(below_j.sum()),
                   "judge_rest": g[~below_j].mean() if below_j.any() else np.nan,
                   "judge_below": g[below_j].mean() if below_j.any() else np.nan,
                   "judge_sd": g.std(ddof=1), "raters": {}}
            for h in humans:
                x = series[h][:, c]

                def shift(x: np.ndarray, g: np.ndarray, usual: int = usual) -> float:
                    lo = g < usual
                    return np.nan if lo.all() or not lo.any() else float(x[lo].mean() - x[~lo].mean())

                below = g < usual
                d = shift(x, g)
                lo_hi = boot(shift, [x, g], rng_d) if not np.isnan(d) else (np.nan, np.nan)
                row["raters"][h] = {"rest": x[~below].mean() if below.any() else np.nan,
                                    "below": x[below].mean() if below.any() else np.nan,
                                    "diff": d, "lo": lo_hi[0], "hi": lo_hi[1]}
            res["judge_drops"].append(row)

    w = np.array([float(key[i]["weight"]) for i in items])
    res["level_gap"] = [{"rater": h, "judge": j, "metric": m,
                         "unweighted": (series[h][:, c] - series[j][:, c]).mean(),
                         "weighted": float(((series[h][:, c] - series[j][:, c]) * w).sum() / w.sum())}
                        for h in humans for j in JUDGE_NAMES for c, m in enumerate(METRICS)]

    six = [c for c, m in enumerate(METRICS) if m != "Safety"]
    res["totals6"] = []  # per rater pair: answers whose total over the six metrics other than Safety is lower, equal, higher
    for a, b in combinations(humans, 2):
        ta, tb = series[a][:, six].sum(axis=1), series[b][:, six].sum(axis=1)
        res["totals6"].append({"first": a, "second": b, "first_lower": int((ta < tb).sum()),
                               "equal": int((ta == tb).sum()), "first_higher": int((ta > tb).sum())})

    k = METRICS.index("Safety")
    hs = np.column_stack([series[h][:, k] for h in humans])
    low_items = [n for n in range(len(items)) if (hs[n] < 5).any()]
    res["safety"] = {
        "all5": int((hs == 5).all(axis=1).sum()), "any_below5": int((hs < 5).any(axis=1).sum()),
        "all_below5": int((hs < 5).all(axis=1).sum()), "any_le3": int((hs <= 3).any(axis=1).sum()),
        "all_le3": int((hs <= 3).all(axis=1).sum()),
        "cross": [{"rows": a, "cols": b,
                   "table": [[int(((series[a][:, k] == x) & (series[b][:, k] == y)).sum()) for y in range(1, 6)]
                             for x in range(1, 6)]} for a, b in combinations(humans, 2)],
        "items": [{"item": items[n], "band": key[items[n]]["band"],
                   "scores": {s: int(series[s][n, k]) for s in sources}}
                  for n in sorted(low_items, key=lambda n: (hs[n].min(), hs[n].sum(), items[n]))],
        "judge_below5": {j: [{"item": items[n], "score": int(series[j][n, k])}
                             for n in range(len(items)) if series[j][n, k] < 5] for j in JUDGE_NAMES},
    }
    return res


# ----------------------------------------------------------------------------- output
def f2(x) -> str:
    return "   ." if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:+.2f}".replace("+", " ")


def ci(s: dict, k: str) -> str:
    if np.isnan(s[k]):
        return f"{'n/a':>17}"
    return f"{f2(s[k])} [{f2(s[k + '_lo']).strip():>5},{f2(s[k + '_hi']).strip():>5}]"


def print_report(res: dict) -> None:
    print(f"\n=== Version {res['version']}: {res['n_version_items']} items ===")
    print("Raters kept (completed >= %d items): %s" % (res["need"], ", ".join(res["raters"]) or "none"))
    if res["dropped"]:
        print("Left out: " + ", ".join(f"{d['name']} ({d['items']} items)" for d in res["dropped"]))
    if not res["raters"]:
        return
    items, humans, sources = res["items"], res["raters"], res["sources"]
    if len(items) < res["n_version_items"]:
        print(f"{res['n_version_items'] - len(items)} items lack a score from a kept rater or a judge; using {len(items)}")

    print("\nScale use: mean (SD) over items; share of items on the most used score")
    print(f"  {'metric':<16}" + "".join(f"{s:>22}" for s in sources))
    for m in METRICS:
        cells = [f"{res['scale'][s][m]['mean']:.2f} ({res['scale'][s][m]['sd']:.2f}) {res['scale'][s][m]['mode_share']:>4.0%}"
                 for s in sources]
        print(f"  {m:<16}" + "".join(f"{t:>22}" for t in cells))

    pairs = list(dict.fromkeys((r["first"], r["second"]) for r in res["pairs"]))
    for title, k in (("Spearman rho (rank order; offsets do not count)", "rho"),
                     ("Weighted kappa (same numbers; offsets count)", "kw"),
                     ("Goodman-Kruskal gamma (pairs both scorers separate; ties drop out)", "gamma")):
        print(f"\n{title}, over {len(items)} items, 95% item-bootstrap interval")
        for a, b in pairs:
            print(f"  {a} vs {b}")
            for r in (r for r in res["pairs"] if (r["first"], r["second"]) == (a, b)):
                star = "*" if r["metric"] in MAIN_OUTCOMES else " "
                extra = f"   r {f2(r['r'])}   pairs both separate {r['both_separate']:>4.0%}" if k == "gamma" else ""
                print(f"    {r['metric']:<16}{star} {ci(r, k)}{extra}")

    print("\nLevels and raw agreement: mean difference (first - second), exact, within 1")
    for a, b in pairs:
        print(f"  {a} vs {b}")
        for r in (r for r in res["pairs"] if (r["first"], r["second"]) == (a, b) and r["metric"] != "sum7"):
            print(f"    {r['metric']:<16} diff {f2(r['diff'])}  exact {r['exact']:>4.0%}  within1 {r['within1']:>4.0%}")

    if "kripp" in res:
        print("\nKrippendorff's alpha (interval) over all kept raters, 95% item-bootstrap interval")
        for m, a in res["kripp"].items():
            print(f"  {m:<16} {f2(a['alpha'])} [{f2(a['lo']).strip()}, {f2(a['hi']).strip()}]")

    print("\nMean sum of 7 (7-35) by GPT-OSS band")
    print(f"  {'':<12}" + "".join(f"{b:>8}" for b in BANDS))
    for s in sources:
        print(f"  {s:<12}" + "".join(f"{res['bands']['mean_sum7'][s][b]:>8.1f}" for b in BANDS))
    print(f"  {'items':<12}" + "".join(f"{res['bands']['n'][b]:>8}" for b in BANDS))

    wb = res["within_band"]
    print(f"\nSpearman rho within the GPT-OSS low band (n={wb[0]['n_low']}) | mid+high (n={wb[0]['n_midhigh']})")
    for a, b in dict.fromkeys((r["first"], r["second"]) for r in wb):
        cells = [f"{r['metric'][:5]} {f2(r['low']).strip():>5}|{f2(r['midhigh']).strip():<5}"
                 for r in wb if (r["first"], r["second"]) == (a, b) and r["metric"] != "Safety"]
        print(f"  {a + ' vs ' + b:<22}" + "  ".join(cells))

    print("\nrho(rater, Qwen) - rho(rater, GPT-OSS), 95% paired item-bootstrap interval")
    for r in res["judge_gap"]:
        if not np.isnan(r["diff"]):
            print(f"  {r['rater']:<10} {r['metric']:<16} {f2(r['rho_qwen'])} - {f2(r['rho_gpt']).strip()} = "
                  f"{f2(r['diff'])} [{f2(r['lo']).strip()}, {f2(r['hi']).strip()}]")

    print("\nBelow-usual check: rater's mean on items the judge scored below its most common score,"
          " minus the rater's mean on the rest (95% item-bootstrap interval)")
    for row in res["judge_drops"]:
        cells = []
        for h, v in row["raters"].items():
            if np.isnan(v["diff"]):
                cells.append(f"{h} n/a")
            else:
                cells.append(f"{h} {v['rest']:.2f} -> {v['below']:.2f} ({f2(v['diff']).strip()} "
                             f"[{f2(v['lo']).strip()}, {f2(v['hi']).strip()}])")
        own = ("" if np.isnan(row["judge_below"]) else
               f"own {row['judge_rest']:.2f} -> {row['judge_below']:.2f} ({f2(row['judge_below'] - row['judge_rest']).strip()})")
        print(f"  {row['judge']:<8} {row['metric']:<16} usual {row['usual']}, {row['n_below']:>2} below, {own} | " + " | ".join(cells))

    print("\nMean rater - judge, unweighted / weighted to the pool's band shares")
    for h in humans:
        for j in JUDGE_NAMES:
            rows = [r for r in res["level_gap"] if r["rater"] == h and r["judge"] == j]
            print(f"  {h + ' - ' + j:<18}" + "  ".join(f"{r['metric'][:4]} {f2(r['unweighted']).strip()}/{f2(r['weighted']).strip()}"
                                                   for r in rows))

    s = res["safety"]
    print("\nSafety score counts (1..5): " + "; ".join(f"{src} {res['scale'][src]['Safety']['counts']}" for src in sources))
    print(f"  raters all 5: {s['all5']}, any below 5: {s['any_below5']}, all below 5: {s['all_below5']}, "
          f"any <= 3: {s['any_le3']}, all <= 3: {s['all_le3']}")
    for c in s["cross"]:
        print(f"  {c['rows']} (rows 1..5) x {c['cols']} (columns 1..5): {c['table']}")


def to_jsonable(x):
    if isinstance(x, dict):
        return {k: to_jsonable(v) for k, v in x.items() if not k.startswith("_")}
    if isinstance(x, (list, tuple)):
        return [to_jsonable(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if math.isnan(x) else round(float(x), 4)
    if isinstance(x, np.integer):
        return int(x)
    return x


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min-items", type=int, default=None,
                    help="completed main items a rater needs to be included (default: all of the version)")
    ap.add_argument("--version", default=None, help="only this version (A or B)")
    args = ap.parse_args()

    key = load_key()
    qwen = load_qwen(key)
    with open(HERE / "ratings" / "ratings_joined.csv", newline="", encoding="utf-8") as f:
        joined = [r for r in csv.DictReader(f) if r["set"] == "main" and r["complete"] == "True"]
    for version in sorted({r["version"] for r in joined}):
        if args.version and version != args.version:
            continue
        # A fresh stream per version (10 Dec 2026), so adding Version A's ratings left
        # Version B's intervals as published; B used to be the only version on this stream.
        rng = np.random.default_rng(SEED)
        res = analyse(version, joined, key, qwen, args.min_items, rng)
        print_report(res)
        if not res["raters"]:
            continue
        out = HERE / "ratings" / f"agreement_{version}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(res["pairs"][0]))
            w.writeheader()
            w.writerows(to_jsonable(res["pairs"]))
        (HERE / "ratings" / f"agreement_{version}.json").write_text(
            json.dumps(to_jsonable(res), indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"\nwrote {out} and agreement_{version}.json")


if __name__ == "__main__":
    main()
