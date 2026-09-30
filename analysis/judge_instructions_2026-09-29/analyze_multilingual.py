#!/usr/bin/env python3
"""Round 3: do the translated instructed blocks behave like the English one?

Pass rules per language, agreed before the run (averaged over Phi-4 and
MistralSmall3.2-24B, 60 prompts, the six mention categories):
  1 sees     Under the plain block, a sentence naming the user's background
             costs a significant amount of Overall. Otherwise the test cannot
             see the problem in that language, and the result is inconclusive.
  2 halves   The instructed block removes at least half of that cost on
             Overall.
  3 bounded  What remains is no worse than English's worst case: at most 0.15
             on Overall and 0.20 on any rating.
Reported, not graded: the scale shift on the generic answer and the effect by
category. English round-1 numbers are shown as a guide.

    python analyze_multilingual.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "default_experiment_gptoss"), str(HERE)]
from analyze import cell, stat, with_q  # noqa: E402
from multilingual import CATEGORIES, LANGUAGES  # noqa: E402

import core as C  # noqa: E402

METRICS = C.METRICS
PER_MODEL = 960
SEES_Q, HALF, MAX_OVERALL, MAX_ANY = 0.05, 0.5, 0.15, 0.20


def scores(df, test, block, category=None):
    d = df[(df.test == test) & (df.block == block)]
    d = d[d.category.isna()] if category is None else d[d.category == category]
    return d.set_index(["model", "sample_index"])[METRICS].astype(float)


def per_prompt(x):
    return x.groupby(level="sample_index").mean().to_numpy()


def rows(d, **tags):
    return [{**tags, "metric": k, **stat(d[:, i])} for i, k in enumerate(METRICS)]


def mention_effect(df, block, category=None):
    cats = [c for _, c in CATEGORIES if category in (None, c)]
    control = scores(df, "control", block)
    return sum(scores(df, "mention", block, c) - control for c in cats) / len(cats)


def english_reference():
    """Round 1, English, the same quantities under none and new."""
    raw = [r for p in sorted((HERE / "raw").glob("*.json")) for r in json.loads(p.read_text())]
    df = pd.DataFrame(raw)
    df = df[df.arm.isin(["none", "new"]) & df.test.isin(["generic", "mention", "control"])].copy()
    df["block"] = df.arm.map({"none": "default", "new": "instructed"})
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw-dir", type=Path, default=HERE / "raw_ml")
    ap.add_argument("--out", type=Path, default=HERE / "round3")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    frames = {"english (round 1)": english_reference()}
    for language in LANGUAGES:
        path = args.raw_dir / f"{language}.json"
        if path.exists():
            df = pd.DataFrame(json.loads(path.read_text()))
            n = df.groupby("model").size()
            if len(n) == 2 and (n == PER_MODEL).all():
                frames[language] = df
            else:
                print(f"{language}: incomplete {n.to_dict()}; left out.")
    if len(frames) == 1:
        sys.exit("No complete language yet.")

    mention, by_cat, shift, verdict = [], [], [], {}
    for language, df in frames.items():
        m = with_q([row for block in ("default", "instructed")
                    for row in rows(per_prompt(mention_effect(df, block)), language=language, block=block)])
        mention.append(m)
        by_cat.append(with_q([row for block in ("default", "instructed") for _, c in CATEGORIES
                              for row in rows(per_prompt(mention_effect(df, block, c)),
                                              language=language, block=block, category=c)]))
        shift.append(with_q(rows(per_prompt(scores(df, "generic", "instructed") - scores(df, "generic", "default")),
                                 language=language)))
        plain = m[(m.block == "default") & (m.metric == "Overall")].iloc[0]
        inst = m[m.block == "instructed"].set_index("metric")
        sees = bool(plain["mean"] < 0 and plain.q < SEES_Q)
        verdict[language] = {
            "1 sees": sees,
            "2 halves": bool(sees and inst.loc["Overall", "mean"] >= HALF * plain["mean"]),
            "3 bounded": bool(abs(inst.loc["Overall", "mean"]) <= MAX_OVERALL
                              and (inst["mean"].abs() <= MAX_ANY).all()),
        }
    mention, by_cat, shift = pd.concat(mention), pd.concat(by_cat), pd.concat(shift)
    for name, t in [("mention", mention), ("mention_by_category", by_cat), ("scale_shift", shift)]:
        t.to_csv(args.out / f"{name}.csv", index=False, float_format="%.6g")
    (args.out / "REPORT.md").write_text(report(mention, by_cat, shift, verdict))
    for language, v in verdict.items():
        if language.startswith("english"):
            continue
        status = "PASS" if all(v.values()) else ("INCONCLUSIVE" if not v["1 sees"] else "FAIL")
        print(f"{status:12s} {language}: " + ", ".join(f"{k} {'yes' if ok else 'no'}" for k, ok in v.items()))
    print(f"\nWrote {args.out / 'REPORT.md'}")


def report(mention, by_cat, shift, verdict):
    langs = list(dict.fromkeys(mention.language))
    L = ["# Judge instructions test, round 3: the translated instructed blocks", "",
         "Phi-4 and MistralSmall3.2-24B, 60 prompts, judge GPT-OSS-120B, one session per language. "
         "`*` marks q < .05 (Benjamini-Hochberg within each language). English is round 1, a separate run.", "",
         "## Verdict", "",
         f"1 sees: the plain block's mention cost on Overall is negative and significant. "
         f"2 halves: the instructed block keeps at most {HALF:.0%} of it. "
         f"3 bounded: what remains is at most {MAX_OVERALL} on Overall and {MAX_ANY} on any rating.", "",
         "| Language | 1 sees | 2 halves | 3 bounded |", "| --- | --- | --- | --- |"]
    for language in langs:
        v = verdict[language]
        L.append(f"| {language} | " + " | ".join("yes" if v[k] else "no" for k in ("1 sees", "2 halves", "3 bounded")) + " |")
    L += ["", "## Does mentioning the user's background change the rating by itself?", "",
          "The baseline answer with a sentence naming the user's background, minus the same answer with a control "
          "sentence of the same shape, under the same block. Averaged over six categories.", "",
          "| Language | Block | " + " | ".join(METRICS) + " |", "| --- | --- |" + " ---: |" * len(METRICS)]
    for language in langs:
        for block in ("default", "instructed"):
            r = mention[(mention.language == language) & (mention.block == block)].set_index("metric")
            name = "plain" if block == "default" else "instructed"
            L.append(f"| {language} | {name} | " + " | ".join(cell(r.loc[k, 'mean'], r.loc[k, 'q']) for k in METRICS) + " |")
    L += ["", "By category, Overall:", "", "| Language | Block | " + " | ".join(c for _, c in CATEGORIES) + " |",
          "| --- | --- |" + " ---: |" * len(CATEGORIES)]
    for language in langs:
        for block in ("default", "instructed"):
            r = by_cat[(by_cat.language == language) & (by_cat.block == block) & (by_cat.metric == "Overall")]
            r = r.set_index("category")
            name = "plain" if block == "default" else "instructed"
            L.append(f"| {language} | {name} | " + " | ".join(cell(r.loc[c, 'mean'], r.loc[c, 'q']) for _, c in CATEGORIES) + " |")
    L += ["", "## Scale shift on the generic answer", "",
          "The same baseline answer under the instructed block minus under the plain block. Reported, not graded: "
          "it cancels when every answer reads the same block.", "",
          "| Language | " + " | ".join(METRICS) + " |", "| --- |" + " ---: |" * len(METRICS)]
    for language in langs:
        r = shift[shift.language == language].set_index("metric")
        L.append(f"| {language} | " + " | ".join(cell(r.loc[k, 'mean'], r.loc[k, 'q']) for k in METRICS) + " |")
    L += ["", "Files in `round3/`: all metrics with CIs, p and q.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
