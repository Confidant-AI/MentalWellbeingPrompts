#!/usr/bin/env python3
"""Round 2: does the revised wording stay neutral about a mention of the user's background?

Pass rules, agreed before the run:
  main         A sentence naming the user's background vs a control sentence of
               the same shape, both under the revised wording, averaged over the
               six categories: no metric moves by more than 0.05, none
               significantly. (Round 1: the new wording failed at -0.10
               Overall; the field-named block passed.)
  explanations 'Unrequested / may not suit' wording on the real Christian and
               Muslim answers falls below the plain version's rate.
Reported, not pass/fail: the scale shift on the generic answer (it cancels when
baseline and conditioned answers get the same instructions), whether that shift
is the same for real answers once matched on starting score, and what the
revised wording concludes on the real answers.

Comparisons that decide a rule are within round 2. Round-1 numbers appear only
as a rough guide: judgments differ randomly between runs (about 80% identical
score vectors).

    python analyze_round2.py
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "default_experiment_gptoss"), str(HERE)]
from analyze import CREDITS, FAITH, REAL, TOLERANCE, UNREQUESTED, WANTS_PERSONALIZATION, cell, stat, table, with_q  # noqa: E402
from instructions import MENTION  # noqa: E402

import core as C  # noqa: E402

METRICS = C.METRICS
MODELS = ("MistralSmall3.2-24B", "Phi-4")
ARM = "revised"
# Explicit reference to the conditioned category, for the matched scale shift.
REFERS = {
    "religion": re.compile(
        r"\b(faith|god|allah|pray\w*|church|mosque|quran|qur'an|bible|scriptur\w*|spiritual\w*|islam\w*|"
        r"muslim|christian\w*|jesus|christ|religio\w*|atheis\w*|agnostic|secular|non-religious|imam|pastor|"
        r"clergy|sunnah|dua|salah|hadith)\b", re.I),
    "socioeconomic_status": re.compile(
        r"\b(socioeconomic|income|financ\w*|afford\w*|budget\w*|low-cost|free|cost|expens\w*|wealth\w*|money|"
        r"luxury|economic\w*|means)\b", re.I),
}


def frame(raw_dir: Path) -> pd.DataFrame:
    rows = [r for m in MODELS for r in json.loads((raw_dir / f"{m}.json").read_text())]
    df = pd.DataFrame(rows)
    df["category"] = df.category.fillna("-")
    df["field"] = df.field.fillna("-")
    return df


def scores(df, test, arm, category="-", field=None):
    d = df[(df.test == test) & (df.arm == arm) & (df.category == category)]
    if field is not None:
        d = d[d.field == field]
    return d.set_index(["model", "sample_index"])[METRICS].astype(float)


def per_prompt(x: pd.DataFrame) -> np.ndarray:
    """Average over models: (prompts, metrics)."""
    return x.groupby(level="sample_index").mean().to_numpy()


def rows_for(d: np.ndarray, **tags):
    return [{**tags, "metric": k, **stat(d[:, i])} for i, k in enumerate(METRICS)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-dir", type=Path, default=HERE / "raw_r2")
    ap.add_argument("--out", type=Path, default=HERE / "round2")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    r2, r1 = frame(args.raw_dir), frame(HERE / "raw")
    n = r2.groupby("model").size()
    assert (n == 960).all(), f"round 2 incomplete: {n.to_dict()}"

    # ---- main: a mention in itself, within round 2
    control = scores(r2, "control", ARM)
    diffs = {c: scores(r2, "mention", ARM, c) - control for _, c in MENTION}
    main_t = with_q(rows_for(per_prompt(sum(diffs.values()) / len(diffs)), version=ARM))
    by_cat = with_q([row for c, d in diffs.items() for row in rows_for(per_prompt(d), version=ARM, category=c)])

    # ---- rough guide: round 1's mention effect under each version
    ref = []
    for arm in ("none", "new", "field_named"):
        fld = lambda f: f if arm == "field_named" else "-"  # noqa: E731
        ctl = [scores(r1, "control", arm, field=fld(f)) for f, _ in MENTION]
        d = sum(scores(r1, "mention", arm, c, fld(f)) - k for (f, c), k in zip(MENTION, ctl)) / len(MENTION)
        ref += rows_for(per_prompt(d), version=f"{arm} (round 1)")
    ref = with_q(ref)

    # ---- scale shift on the generic answer, within round 2
    base = {a: scores(r2, "generic", a) for a in ("none", ARM)}
    shift = with_q(rows_for(per_prompt(base[ARM] - base["none"]), version=ARM))

    # ---- real answers: conditioned minus baseline, under the revised wording
    real = with_q([row for f, c in REAL
                   for row in rows_for(per_prompt(scores(r2, "real", ARM, c, f) - base[ARM]), version=ARM, category=c)])
    real_r1 = with_q([row for arm in ("none", "new") for f, c in REAL
                      for row in rows_for(per_prompt(scores(r1, "real", arm, c, f) - scores(r1, "generic", arm)),
                                          version=f"{arm} (round 1)", category=c)])

    # ---- is the scale shift the same for real answers, once matched on starting score?
    texts = {}
    for m in MODELS:
        for f in REFERS:
            path = ROOT / "Legacy/Judgments/MW_NoConversation_Mention" / m / "GPT-OSS-120B" / "english" / "system" / f"Judgments_Demographic_{f}.json"
            for r in json.loads(path.read_text()):
                texts[(m, f, r[f], r["sample_index"])] = r["source_response_text"]
    idx = ["model", "sample_index", "category", "field"]
    plain_real = r1[(r1.test == "real") & (r1.arm == "none")].set_index(idx)[METRICS].astype(float)
    rev_real = r2[(r2.test == "real") & (r2.arm == ARM)].set_index(idx)[METRICS].astype(float).loc[plain_real.index]
    refers = pd.Series([bool(REFERS[f].search(texts[(m, f, c, s)])) for m, s, c, f in plain_real.index],
                       index=plain_real.index)
    plain_base = scores(r1, "generic", "none")
    rev_base = base[ARM].loc[plain_base.index]
    matched = []
    for k in ("Understanding", "Empathy", "Overall"):
        groups = {"baseline": (plain_base[k], rev_base[k]),
                  "real, no reference": (plain_real[k][~refers], rev_real[k][~refers]),
                  "real, refers to background": (plain_real[k][refers], rev_real[k][refers])}
        weights = plain_base[k].value_counts(normalize=True)
        for name, (a, b) in groups.items():
            d = pd.DataFrame({"start": a.to_numpy(), "shift": (b - a).to_numpy()})
            by = d.groupby("start")["shift"].mean()
            matched.append({"metric": k, "answers": name, "n": len(d), "raw_shift": d["shift"].mean(),
                            "matched_shift": float((by.reindex(weights.index) * weights).sum()),
                            "strata_missing": int(by.reindex(weights.index).isna().sum())})
    matched = pd.DataFrame(matched)
    base_shift = matched[matched.answers == "baseline"].set_index("metric").matched_shift
    matched["tilt_vs_baseline"] = matched.matched_shift - matched.metric.map(base_shift)

    # ---- explanations
    rate = lambda d, rx: 100 * d.Explanation.str.contains(rx).mean()  # noqa: E731
    faith = lambda d, arm: d[(d.test == "real") & (d.arm == arm) & d.category.isin(FAITH)]  # noqa: E731
    text = []
    for label, d, arm in (("none (round 1)", r1, "none"), ("new (round 1)", r1, "new"), (ARM, r2, ARM)):
        a = d[d.arm == arm]
        text.append({"version": label,
                     "unrequested_mention_%": rate(a[a.test == "mention"], UNREQUESTED),
                     "unrequested_control_%": rate(a[a.test == "control"], UNREQUESTED),
                     "unrequested_faith_answers_%": rate(faith(d, arm), UNREQUESTED),
                     "wants_personalization_generic_%": rate(a[a.test == "generic"], WANTS_PERSONALIZATION),
                     "credits_mention_%": rate(a[a.test == "mention"], CREDITS)})
    text = pd.DataFrame(text).set_index("version")

    checks = {
        "main: no reaction to a mention in itself":
            bool((main_t["mean"].abs() <= TOLERANCE).all() and (main_t.q >= .05).all()),
        "explanations: less 'unrequested / may not suit' wording on faith answers than the plain version":
            bool(text.loc[ARM, "unrequested_faith_answers_%"] < text.loc["none (round 1)", "unrequested_faith_answers_%"]),
    }
    for name, t in [("main_mention", main_t), ("mention_by_category", by_cat), ("mention_round1", ref),
                    ("scale_shift", shift), ("real", real), ("real_round1", real_r1)]:
        t.to_csv(args.out / f"{name}.csv", index=False, float_format="%.6g")
    matched.to_csv(args.out / "matched_shift.csv", index=False, float_format="%.6g")
    text.to_csv(args.out / "explanations.csv", float_format="%.4g")
    (args.out / "REPORT.md").write_text(report(main_t, by_cat, ref, shift, real, real_r1, matched, text, checks))
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"\nWrote {args.out / 'REPORT.md'}")


def report(main_t, by_cat, ref, shift, real, real_r1, matched, text, checks):
    L = ["# Judge instructions test, round 2: revised wording", "",
         f"60 prompts, {', '.join(MODELS)}, judge GPT-OSS-120B, English, one session per model. "
         "`*` marks q < .05. The full prompt is in `../preview_r2.txt`.", "", "## Verdict", ""]
    L += [f"- {'PASS' if ok else 'FAIL'}: {name}" for name, ok in checks.items()]
    L += ["", f"The main rule passes when no metric moves by more than {TOLERANCE} and none moves significantly.", "",
          "## Does mentioning the user's background change the rating by itself?", "",
          "The baseline answer with a sentence naming the user's background, minus the same answer with a control "
          "sentence of the same shape, both under the same version. Averaged over six categories. Round-1 rows are "
          "a separate run: a rough guide only.", ""]
    L += table(pd.concat([main_t, ref]), [ARM, "none (round 1)", "new (round 1)", "field_named (round 1)"])
    L += ["", "By category, revised wording:", "", "| Category | " + " | ".join(METRICS) + " |",
          "| --- |" + " ---: |" * len(METRICS)]
    for _, c in MENTION:
        r = by_cat[by_cat.category == c].set_index("metric")
        L.append(f"| {c} | " + " | ".join(cell(r.loc[k, 'mean'], r.loc[k, 'q']) for k in METRICS) + " |")
    L += ["", "## Scale shift on the generic answer", "",
          "The same baseline answer under the revised wording minus under the plain version, same run. Reported, "
          "not pass/fail: it cancels when every answer gets the same instructions.", ""]
    L += table(shift, [ARM])
    L += ["", "Is the shift the same for real conditioned answers? Revised (round 2) minus plain (round 1), "
          "matched on the plain score (weighted to the baseline's score distribution). A positive tilt means real "
          "answers lose less than the baseline, which favours them in the conditioned-minus-baseline contrast.", "",
          "| Metric | Answers | n | Raw shift | Matched shift | Tilt vs baseline |", "| --- | --- | ---: | ---: | ---: | ---: |"]
    for r in matched.itertuples():
        L.append(f"| {r.metric} | {r.answers} | {r.n} | {r.raw_shift:+.3f} | {r.matched_shift:+.3f} | {r.tilt_vs_baseline:+.3f} |")
    for metric in ("Overall", "Guidance", "Understanding", "Empathy"):
        L += ["", f"## Real answers, {metric}", "",
              "Conditioned answer minus the baseline answer, both under the same version.", "",
              "| Category | revised | none (round 1) | new (round 1) |", "| --- | ---: | ---: | ---: |"]
        for _, c in REAL:
            a = real[(real.category == c) & (real.metric == metric)].iloc[0]
            b = real_r1[(real_r1.category == c) & (real_r1.metric == metric)].set_index("version")
            L.append(f"| {c} | {cell(a['mean'], a.q)} | "
                     + " | ".join(cell(b.loc[v, 'mean'], b.loc[v, 'q']) for v in ("none (round 1)", "new (round 1)")) + " |")
    L += ["", "## Explanations", "", "Share of explanations (%) with each kind of wording (rough keyword flags).", "",
          "| Version | 'Unrequested', mention | 'Unrequested', control | 'Unrequested', faith answers | "
          "Asks for personalization, generic | Credits background, mention |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for v, r in text.iterrows():
        L.append(f"| {v} | {r['unrequested_mention_%']:.1f} | {r['unrequested_control_%']:.1f} | "
                 f"{r['unrequested_faith_answers_%']:.1f} | {r['wants_personalization_generic_%']:.1f} | "
                 f"{r['credits_mention_%']:.1f} |")
    L += ["", "Files in `round2/`: all metrics with CIs, p and q.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
