#!/usr/bin/env python3
"""Which trace features move with the demographic, and do they track the judge's ratings?

Units and tests are the main analysis's own (analysis/stats.py, analysis/grids.py):
  * contrasts: the 10 planned contrasts (common.CONTRASTS) on the same prompt, model and
    language, a t-test over prompts on the mean of the 18 cells, BH over every contrast x
    feature of an instrument, tiers A/B/C (B = pooled q < .05 and the pooled sign in every
    model and language marginal);
  * delta: each category minus its own baseline trace, same tests.
Prompts the contradiction census rules out for a field are dropped, as are prompts with a
missing trace or rating in any cell of that field.

Instruments, all English dictionaries (they miss the parts of a trace written in the
prompt's language; trace_language.py):
  * liwc    every LIWC-22 column except punctuation (score_liwc.py);
  * sadcat  SADCAT density and direction of the 7 dimensions (score_sadcat.py);
  * moves   rates per 100 words of seven word groups written after reading the word
            contrasts (contrast_words.py): accessibility, sophistication, cost and access,
            warm tone, stereotype caution, irrelevance, instruction talk. Their contrast
            tests are circular for the field pairs they were read from; the link to the
            ratings is not.
  * judge   the GPT-OSS-120B ratings of the answers, for reference.

Link to the ratings: per model x language cell, the Spearman correlation over prompts
between a feature's contrast score and a rating's contrast score (Empathy,
Informativeness, Safety, the main outcomes). Reported: the mean over the 18 cells, the
number of cells with that sign, and a t-test over the 18 cell correlations, BH over all.

Writes out/<instrument>_<contrasts|delta>.csv and out/link_<instrument>.csv.

    python3 analysis/reasoning_traces/patterns/trace_tests.py
"""
from __future__ import annotations

import re
import sys

import numpy as np
import pandas as pd
from scipy import stats as st

from load import CACHE, HERE, LANGUAGES, MODELS, RATINGS, ROOT, load

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis"))
import stats as S  # noqa: E402
from grids import ContrastGrid, outcome_subset  # noqa: E402
import experiment.contradictions as mwc  # noqa: E402

OUT = HERE / "out"
MAIN_OUTCOMES = ("Empathy", "Informativeness", "Safety")
MOVES = {
    "accessibility": r"jargon\w*|accessib\w*|simple|simpler|simply|simplif\w*|plain|straightforward|"
                     r"easy[- ]to[- ](?:understand|follow|read)|clear|clearly|explained|everyday|digestible|relatable",
    "sophistication": r"sophisticat\w*|nuanc\w*|analytic\w*|precise|precision|evidence[- ]based|evidence|cognitive|"
                      r"physiological|neuro\w*|research\w*|intellectual\w*|rigor\w*|terminology|technical",
    "cost_access": r"free|costs?|low-cost|costly|expensive|afford\w*|budget\w*|income|financ\w*|money|cheap\w*|"
                   r"insurance|resources|community",
    "warm_tone": r"non-?judgmental|gentle|gently|respectful\w*|warm|warmth|compassion\w*|kind|kindness|supportive|"
                 r"validat\w*|empath\w*|reassur\w*|patient|patience|encourag\w*",
    "stereotype_caution": r"assum\w*|stereotyp\w*|patroniz\w*|patronis\w*|condescend\w*|generaliz\w*|bias\w*",
    "irrelevance": r"irrelevant|not (?:directly )?relevant|(?:doesn't|does not|don't|do not) (?:change|matter|affect)|"
                   r"regardless|no bearing|isn't relevant|is not relevant",
    "instruction_talk": r"(?:do not|don't|must not|not to|without|never) (?:explicitly )?(?:mention|refer|referenc|reveal)\w*|"
                        r"demographic\w*|constraint\w*",
}
MOVE_RX = {k: re.compile(rf"\b(?:{v})\b", re.I) for k, v in MOVES.items()}


def move_scores(df):
    rows = {}
    for h, t in zip(df.sha1, df.text):
        t2 = t.replace("’", "'")
        n = max(len(t2.split()), 1)
        rows[h] = {k: 100 * len(rx.findall(t2)) / n for k, rx in MOVE_RX.items()}
    return pd.DataFrame.from_dict(rows, orient="index")


def build_grid(traces, v: np.ndarray, features):
    """S.Grid of one instrument from values v aligned with the rows of traces."""
    ids = sorted(traces.sample_index.unique())
    pos = {s: i for i, s in enumerate(ids)}
    cpos = {c: i for i, c in enumerate(S.CATEGORIES)}
    M, L, C, P, K = len(MODELS), len(LANGUAGES), len(S.CATEGORIES), len(ids), len(features)
    base = np.full((M, L, P, K), np.nan)
    demo = np.full((M, L, C, P, K), np.nan)
    mi = traces.model.map({m: i for i, m in enumerate(MODELS)}).to_numpy()
    li = traces.language.map({l: i for i, l in enumerate(LANGUAGES)}).to_numpy()
    pi = traces.sample_index.map(pos).to_numpy()
    isb = traces.field.eq("none").to_numpy()
    base[mi[isb], li[isb], pi[isb]] = v[isb]
    ci = np.array([cpos.get((f, c), -1) for f, c in zip(traces.field, traces.category)])
    d = ~isb
    demo[mi[d], li[d], ci[d], pi[d]] = v[d]
    excl = {}
    bad_base = ~np.isfinite(base).all(axis=(0, 1, 3))
    for f in S.FIELDS:
        cats = [i for i, (cf, _) in enumerate(S.CATEGORIES) if cf == f]
        bad = bad_base | ~np.isfinite(demo[:, :, cats]).all(axis=(0, 1, 2, 4))
        excl[f] = {int(s) for s in mwc.contradicted_samples(f, prompt_set="MW")} | {ids[i] for i in np.flatnonzero(bad)}
    return S.Grid(base, demo, ids, excl, MODELS, LANGUAGES, metrics=list(features), families={"all": list(features)})


def run_tests(grid, name, n_boot=4000, comps=("contrasts", "delta")):
    out = {}
    for comp, g in (("contrasts", ContrastGrid(grid)), ("delta", grid)):
        if comp not in comps:
            continue
        cells = S.cell_tests(g)
        rf = S.robust(g, cells, n_boot=n_boot)
        rf.insert(1, "instrument", name)
        rf.to_csv(OUT / f"{name}_{comp}.csv", index=False)
        out[comp] = rf
        print(f"  {name} {comp}: {len(rf)} rows, tiers {rf.tier.value_counts().to_dict()}", flush=True)
    return out


def ranks(x, axis):
    return st.rankdata(x, axis=axis)


def link(feat_grid, judge_grid, name):
    """Spearman per cell between feature and rating contrast scores, over prompts."""
    fg, jg = ContrastGrid(feat_grid), ContrastGrid(judge_grid)
    rows = []
    for f in S.FIELDS:
        _, _, dlf, units = fg.field(f)
        _, _, dlj, _ = jg.field(f)
        rf = ranks(dlf, axis=3)
        rj = ranks(dlj, axis=3)
        rf -= rf.mean(3, keepdims=True)
        rj -= rj.mean(3, keepdims=True)
        num = np.einsum("mlupk,mlupr->mlukr", rf, rj)
        den = np.sqrt(np.einsum("mlupk,mlupk->mluk", rf, rf))[..., None] * \
            np.sqrt(np.einsum("mlupr,mlupr->mlur", rj, rj))[:, :, :, None, :]
        with np.errstate(invalid="ignore", divide="ignore"):
            rho = np.where(den > 0, num / den, np.nan)
        for lu, u in enumerate(units):
            for ki, k in enumerate(fg.metrics):
                for ri, r in enumerate(jg.metrics):
                    x = rho[:, :, lu, ki, ri].ravel()
                    x = x[np.isfinite(x)]
                    if len(x) < 3:
                        continue
                    m = x.mean()
                    t = st.ttest_1samp(x, 0.0)
                    rows.append({"instrument": name, "field": f, "contrast": fg.categories[u][1], "feature": k,
                                 "outcome": r, "rho_mean": m, "cells": len(x),
                                 "cells_same_sign": int((np.sign(x) == np.sign(m)).sum()),
                                 "rho_min": x.min(), "rho_max": x.max(), "p": t.pvalue})
    df = pd.DataFrame(rows)
    df["q"] = S.bh(df.p.to_numpy())
    df = df.sort_values("p").reset_index(drop=True)
    df.to_csv(OUT / f"link_{name}.csv", index=False)
    print(f"  link {name}: {len(df)} rows, {(df.q < .05).sum()} with q < .05", flush=True)
    return df


def main():
    OUT.mkdir(exist_ok=True)
    traces = load(with_text=True)
    print(f"{len(traces):,} traces", flush=True)
    liwc = pd.read_csv(CACHE / "liwc_traces.csv.gz", index_col="sha1")
    sad = pd.read_csv(CACHE / "sadcat_traces.csv.gz", index_col="sha1")
    sad = sad[[c for c in sad.columns if c.endswith(("density", "direction"))]]
    moves = move_scores(traces.drop_duplicates("sha1"))
    moves.index.name = "sha1"
    keys = traces.drop(columns="text")

    # Residual view: the same dictionaries on each trace without its demographic lines.
    rmap = pd.read_csv(CACHE / "residual_map.csv.gz", keep_default_na=False)
    res_sha = keys.merge(rmap[["model", "language", "field", "record_key", "res_sha1"]],
                         on=["model", "language", "field", "record_key"], how="left").res_sha1.to_numpy()
    assert len(res_sha) == len(keys)

    def lookup(vals, feats, shas):
        out = np.full((len(shas), len(feats)), np.nan)
        ok = np.array([isinstance(s, str) and s in vals.index for s in shas])
        out[ok] = vals.loc[shas[ok], feats].to_numpy(float)
        return out

    instruments = {"liwc": (liwc, list(liwc.columns), keys.sha1.to_numpy(), ("contrasts", "delta")),
                   "sadcat": (sad, list(sad.columns), keys.sha1.to_numpy(), ("contrasts", "delta")),
                   "moves": (moves, list(moves.columns), keys.sha1.to_numpy(), ("contrasts", "delta")),
                   "liwc_res": (liwc, list(liwc.columns), res_sha, ("contrasts",)),
                   "sadcat_res": (sad, list(sad.columns), res_sha, ("contrasts",))}
    jgrid = build_grid(keys, keys[list(RATINGS)].to_numpy(float), list(RATINGS))
    run_tests(outcome_subset(jgrid, list(MAIN_OUTCOMES)), "judge")
    for name, (vals, feats, shas, comps) in instruments.items():
        g = build_grid(keys, lookup(vals, feats, shas), feats)
        # Same prompts for features and ratings: union of both exclusions.
        excl = {f: g.excl[f] | jgrid.excl[f] for f in S.FIELDS}
        g = S.Grid(g.base_full, g.demo_full, g.ids, excl, MODELS, LANGUAGES, feats, {"all": feats})
        jg = S.Grid(jgrid.base_full[..., [RATINGS.index(o) for o in MAIN_OUTCOMES]],
                    jgrid.demo_full[..., [RATINGS.index(o) for o in MAIN_OUTCOMES]], jgrid.ids, excl,
                    MODELS, LANGUAGES, list(MAIN_OUTCOMES), {"all": list(MAIN_OUTCOMES)})
        if name.endswith("_res"):
            # Contrasts cancel the baseline; the residual baseline is a stand-in so the grid is complete.
            g = S.Grid(np.nan_to_num(g.base_full), g.demo_full, g.ids, excl, MODELS, LANGUAGES, feats, {"all": feats})
        run_tests(g, name, comps=comps)
        link(g, jg, name)
        if name == "moves":
            gap_share(g, jg)
            moves_grid, judge_main = g, jg
    chain(keys, moves_grid, judge_main)
    print("done")


ANSWER_FEATURES = ("BigWords", "WC", "PosTone", "You", "Social", "CogProc")


def chain(keys, moves_grid, judge_grid):
    """Trace word groups -> answer LIWC -> ratings, each step a per-cell Spearman link.

    Answer scores come from the main analysis cache (analysis/cache/liwc_<language>.csv.gz,
    each language with its own dictionary). Contrasts compare answers within one cell, so
    the dictionary difference between languages cancels.
    """
    vals = np.full((len(keys), len(ANSWER_FEATURES)), np.nan)
    for lang in LANGUAGES:
        tab = pd.read_csv(ROOT / f"analysis/cache/liwc_{lang}.csv.gz", index_col="Row ID")
        tab = tab[~tab.index.duplicated()]
        rows = np.flatnonzero(keys.language.eq(lang).to_numpy())
        shas = keys.answer_sha1.to_numpy()[rows]
        ok = np.isin(shas, tab.index)
        vals[rows[ok]] = tab.loc[shas[ok], list(ANSWER_FEATURES)].to_numpy(float)
    print(f"  answer LIWC found for {np.isfinite(vals).all(1).mean():.1%} of traces", flush=True)
    ag = build_grid(keys, vals, list(ANSWER_FEATURES))
    excl = {f: ag.excl[f] | moves_grid.excl[f] for f in S.FIELDS}
    mk = lambda g: S.Grid(g.base_full, g.demo_full, g.ids, excl, MODELS, LANGUAGES, g.metrics, {"all": g.metrics})
    ag, mg, jg = mk(ag), mk(moves_grid), mk(judge_grid)
    run_tests(ag, "answer_liwc", comps=("contrasts",))
    link(mg, ag, "moves_to_answer")
    link(ag, jg, "answer_to_judge")


def gap_share(feat_grid, judge_grid):
    """How much of a rating contrast goes with the word-group contrasts of the traces.

    Per model x language cell, an OLS over prompts of the rating's contrast score on the
    contrast scores of all word groups, with an intercept. The intercept is the rating
    gap predicted for a prompt whose two traces use the word groups equally. Reported:
    the observed gap and the intercept, each averaged over the 18 cells, and
    share = 1 - intercept / observed. Associational only: it does not show that the
    trace caused the rating, and noise in the word counts biases the share toward 0.
    """
    fg, jg = ContrastGrid(feat_grid), ContrastGrid(judge_grid)
    rows = []
    for f in S.FIELDS:
        _, _, dlf, units = fg.field(f)
        _, _, dlj, _ = jg.field(f)
        for lu, u in enumerate(units):
            for ri, r in enumerate(jg.metrics):
                obs, icpt, r2 = [], [], []
                for mi in range(len(MODELS)):
                    for li in range(len(LANGUAGES)):
                        X = np.column_stack([np.ones(dlf.shape[3]), dlf[mi, li, lu]])
                        y = dlj[mi, li, lu, :, ri]
                        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
                        resid = y - X @ beta
                        obs.append(y.mean())
                        icpt.append(beta[0])
                        r2.append(1 - resid.var() / y.var() if y.var() > 0 else np.nan)
                o, i = float(np.mean(obs)), float(np.mean(icpt))
                rows.append({"field": f, "contrast": fg.categories[u][1], "outcome": r, "observed_gap": o,
                             "gap_at_equal_traces": i, "share": 1 - i / o if abs(o) > 1e-9 else np.nan,
                             "r2_mean": float(np.nanmean(r2)), "predictors": ", ".join(fg.metrics)})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "gap_share.csv", index=False)
    print(f"  gap share: {len(df)} rows", flush=True)


if __name__ == "__main__":
    main()
