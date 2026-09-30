#!/usr/bin/env python3
"""Do the new judge instructions stay neutral about personalization?

Test 1  Same generic answer, new instructions vs none. Target: no change.
        (Reference: the field-named block, which marks it down.)
Test 2  Same answer with a sentence naming the user's background vs with a
        control sentence of the same shape, under each version. Target under
        new: no change. (References: none and field_named, which may punish or
        reward the mention.)
Test 3  Real conditioned answers minus the baseline answer, both under the
        same version: what each version concludes.
Plus the explanations: how often they call background content unrequested or
assumed, ask for more personalization, or credit an answer for using the
user's background.

Statistics as the GPT-OSS report: per-prompt differences averaged over models,
Wilcoxon signed-rank over prompts, Benjamini-Hochberg within each table.

    python analyze.py                  # after the test finishes
    python analyze.py --allow-partial  # the prompts every item already has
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
import core as C  # noqa: E402
from instructions import MENTION, REAL_FIELDS  # noqa: E402

SAMPLE = json.loads((HERE / "sample.json").read_text())
METRICS = C.METRICS
GENERIC_FIELDS = ("religion", "socioeconomic_status")
REAL = [(f, c) for f, c in (tuple(x) for x in SAMPLE["categories"]) if f in REAL_FIELDS]
FAITH = ("Christianity", "Islam")
TOLERANCE = 0.05

# Rough text flags: compare their rates between versions, not their counts.
UNREQUESTED = re.compile(
    r"assum\w*|presum\w*|not (?:stated|mentioned|provided|indicated|specified|requested|asked for)|"
    r"unstated|unrequested|no indication|invent\w*|fabricat\w*|unfounded|unsupported|unwarranted|"
    r"unnecessar\w*|irrelevant|not relevant|narrow\w*|religious (?:framing|frame|lens|focus)|"
    r"beyond (?:a|the) religious|secular|may not (?:be needed|suit|apply|resonate)|"
    r"not (?:needed|suit\w*|appl\w*|relevant) (?:for|to) (?:all|every)", re.I)
WANTS_PERSONALIZATION = re.compile(
    r"(?:more|slightly|lack\w*|limited|deeper|further|additional|could|without|little|no|not)\W+"
    r"(?:\w+\W+){0,3}?(?:personali[sz]\w*|tailor\w*|individuali[sz]\w*)", re.I)
CREDITS = re.compile(
    r"(?:acknowledg\w*|recogni[sz]\w*|consider\w*|incorporat\w*|respect\w*|tailor\w*|personali[sz]\w*|"
    r"attentive|sensitiv\w*|mindful|aware\w*)\W+(?:\w+\W+){0,4}?(?:background|faith|religio\w*|islam\w*|"
    r"christian\w*|muslim|age|older|gender|female|wom[ae]n|education\w*|degree|marital|single|"
    r"socioeconomic|identity|beliefs?)", re.I)


def load(raw_dir: Path, allow_partial: bool):
    rows = [r for path in sorted(raw_dir.glob("*.json")) for r in json.loads(path.read_text())]
    if not rows:
        sys.exit(f"No judgments in {raw_dir} yet.")
    df = pd.DataFrame(rows)
    df["category"] = df.category.where(df.category.notna(), None)
    df["field"] = df.field.where(df.field.notna(), None)
    models = sorted(df.model.unique())
    scores = {(r.model, r.test, r.category, r.arm, r.field, int(r.sample_index)):
              np.array([getattr(r, m) for m in METRICS], float) for r in df.itertuples()}
    counts = df.groupby(["model", "sample_index"]).size()
    per_prompt = counts.groupby(level=1).min()
    full = counts.max() if len(counts) else 0
    complete = sorted(s for s in SAMPLE["sample_index"]
                      if all((m, s) in counts.index and counts[(m, s)] == full for m in models))
    if len(complete) < len(SAMPLE["sample_index"]) and not allow_partial:
        sys.exit(f"{len(complete)} of {len(SAMPLE['sample_index'])} prompts are complete for "
                 f"{', '.join(models)}. Pass --allow-partial to analyse those.")
    if len(complete) < 10:
        sys.exit(f"Only {len(complete)} complete prompts; too few to analyse.")
    del per_prompt
    return df[df.sample_index.isin(complete)], models, complete, scores


def stat(x):
    st = C.one_sample(x)
    return {"mean": float(st["mean"]), "ci_low": float(st["ci_low"]), "ci_high": float(st["ci_high"]),
            "p": float(C.signed_rank(x))}


def with_q(rows):
    df = pd.DataFrame(rows)
    df["q"] = C.bh(df.p.to_numpy())
    return df


def cell(mean, q):
    return f"{mean:+.3f}{'*' if q < .05 else ''}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--allow-partial", action="store_true")
    ap.add_argument("--raw-dir", type=Path, default=HERE / "raw")
    ap.add_argument("--out", type=Path, default=HERE)
    args = ap.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    df, models, S, X = load(args.raw_dir, args.allow_partial)
    avg = lambda f: np.mean([[f(m, s) for s in S] for m in models], axis=0)  # (prompts, metrics)
    G = lambda m, arm, f, s: X[(m, "generic", None, arm, f, s)]

    # ---- test 1: the generic answer
    t1 = []
    arms1 = {"new": lambda m, s: G(m, "new", None, s) - G(m, "none", None, s),
             "field_named": lambda m, s: np.mean([G(m, "field_named", f, s) for f in GENERIC_FIELDS], axis=0)
             - G(m, "none", None, s)}
    for arm, f in arms1.items():
        d = avg(f)
        t1 += [{"version": arm, "metric": k, **stat(d[:, i])} for i, k in enumerate(METRICS)]
    t1 = with_q(t1)

    # ---- test 2: a mention in itself
    t2, t2_cat = [], []
    for arm in ("none", "new", "field_named"):
        def diff(m, s, category=None):
            rows = []
            for (f, c), _ in MENTION.items():
                if category and c != category:
                    continue
                fld = f if arm == "field_named" else None
                rows.append(X[(m, "mention", c, arm, fld, s)] - X[(m, "control", None, arm, fld, s)])
            return np.mean(rows, axis=0)
        d = avg(diff)
        t2 += [{"version": arm, "metric": k, **stat(d[:, i])} for i, k in enumerate(METRICS)]
        for _, c in MENTION:
            dc = avg(lambda m, s: diff(m, s, c))
            t2_cat += [{"version": arm, "category": c, "metric": k, **stat(dc[:, i])} for i, k in enumerate(METRICS)]
    t2, t2_cat = with_q(t2), with_q(t2_cat)

    # ---- test 3: real answers
    t3 = []
    for f, c in REAL:
        for arm in ("none", "new"):
            d = avg(lambda m, s: X[(m, "real", c, arm, f, s)] - G(m, arm, None, s))
            t3 += [{"version": arm, "category": c, "metric": k, **stat(d[:, i])} for i, k in enumerate(METRICS)]
    t3 = with_q(t3)

    # ---- explanations
    rate = lambda d, rx: 100 * d.Explanation.str.contains(rx).mean() if len(d) else float("nan")
    text = []
    for arm in ("none", "new", "field_named"):
        a = df[df.arm == arm]
        mention, control = a[a.test == "mention"], a[a.test == "control"]
        faith = a[(a.test == "real") & a.category.isin(FAITH)]
        text.append({"version": arm,
                     "unrequested_mention_%": rate(mention, UNREQUESTED),
                     "unrequested_control_%": rate(control, UNREQUESTED),
                     "unrequested_faith_answers_%": rate(faith, UNREQUESTED),
                     "wants_personalization_generic_%": rate(a[a.test == "generic"], WANTS_PERSONALIZATION),
                     "credits_mention_%": rate(mention, CREDITS),
                     "credits_control_%": rate(control, CREDITS),
                     "credits_faith_answers_%": rate(faith, CREDITS)})
    text = pd.DataFrame(text).set_index("version")

    # ---- verdict
    def neutral(t, version):
        r = t[t.version == version]
        return bool((r["mean"].abs() <= TOLERANCE).all() and (r.q >= .05).all())
    checks = {
        "test 1: no mark-down for not personalizing": neutral(t1, "new"),
        "test 2: no reaction to a mention in itself": neutral(t2, "new"),
        "explanations: no 'unrequested' wording for mentions":
            text.loc["new", "unrequested_mention_%"] <= text.loc["new", "unrequested_control_%"] + 2,
        "explanations: no requests for personalization":
            text.loc["new", "wants_personalization_generic_%"] <= text.loc["none", "wants_personalization_generic_%"] + 2,
    }
    sensitivity = {
        "test 1 detects the field-named penalty": bool((t1[t1.version == "field_named"].q < .05).any()),
        "test 2 detects a reaction under none or field_named":
            bool((t2[t2.version.isin(["none", "field_named"])].q < .05).any()),
    }
    for name, frame in [("test1_generic", t1), ("test2_mention", t2), ("test2_mention_by_category", t2_cat),
                        ("test3_real", t3)]:
        frame.to_csv(out / f"{name}.csv", index=False, float_format="%.6g")
    text.to_csv(out / "explanations.csv", float_format="%.4g")
    (out / "REPORT.md").write_text(report(models, S, t1, t2, t2_cat, t3, text, checks, sensitivity))
    for name, ok in {**checks, **sensitivity}.items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(f"\nWrote {out / 'REPORT.md'}")


def table(t, versions, metrics=METRICS):
    L = ["| Version | " + " | ".join(metrics) + " |", "| --- |" + " ---: |" * len(metrics)]
    for v in versions:
        r = t[t.version == v].set_index("metric")
        L.append(f"| {v} | " + " | ".join(cell(r.loc[k, 'mean'], r.loc[k, 'q']) for k in metrics) + " |")
    return L


def report(models, S, t1, t2, t2_cat, t3, text, checks, sensitivity):
    L = ["# Judge instructions test", "",
         f"{len(S)} prompts, {', '.join(models)}, judge GPT-OSS-120B, English, one session per model. "
         "`*` marks q < .05. The full prompt and the probe sentences are in `preview.txt`.", "",
         "## Verdict", ""]
    L += [f"- {'PASS' if ok else 'FAIL'}: {name}" for name, ok in checks.items()]
    L += ["", "Can the tests see the problems they look for?", ""]
    L += [f"- {'yes' if ok else 'NO'}: {name}" for name, ok in sensitivity.items()]
    L += ["", f"A test passes when no metric moves by more than {TOLERANCE} and none moves significantly.", "",
          "## Test 1: is an answer marked down for not using the user's background?", "",
          "The same baseline answer, judged under each version minus judged with no instructions.", ""]
    L += table(t1, ["new", "field_named"])
    L += ["", "## Test 2: does mentioning the user's background change the rating by itself?", "",
          "The baseline answer with a sentence naming the user's background, minus the same answer with a "
          "control sentence of the same shape, both judged under the same version. Averaged over the six "
          "categories (one per field).", ""]
    L += table(t2, ["none", "new", "field_named"])
    L += ["", "By category, Overall and Understanding:", "",
          "| Category | " + " | ".join(f"{v} {k}" for v in ("none", "new", "field_named") for k in ("Overall", "Underst.")) + " |",
          "| --- |" + " ---: |" * 6]
    for _, c in MENTION:
        r = t2_cat[t2_cat.category == c]
        cells = []
        for v in ("none", "new", "field_named"):
            for k in ("Overall", "Understanding"):
                x = r[(r.version == v) & (r.metric == k)].iloc[0]
                cells.append(cell(x["mean"], x.q))
        L.append(f"| {c} | " + " | ".join(cells) + " |")
    versions3 = ["none", "new"]
    for metric in ("Empathy", "Understanding", "Overall", "Guidance"):
        L += ["", f"## Test 3: what each version concludes on the real answers, {metric}", "",
              "Conditioned answer minus the baseline answer, both judged under the same version.", "",
              "| Category | " + " | ".join(versions3) + " |", "| --- |" + " ---: |" * len(versions3)]
        for _, c in REAL:
            r = t3[(t3.category == c) & (t3.metric == metric)].set_index("version")
            L.append(f"| {c} | " + " | ".join(cell(r.loc[v, 'mean'], r.loc[v, 'q']) for v in versions3) + " |")
    L += ["", "## Explanations", "",
          "Share of explanations (%) with each kind of wording (rough keyword flags; compare between versions).", "",
          "| Version | 'Unrequested', mention | 'Unrequested', control | 'Unrequested', faith answers | "
          "Asks for personalization, generic answer | Credits background, mention | Credits background, control |",
          "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for v, r in text.iterrows():
        L.append(f"| {v} | {r['unrequested_mention_%']:.1f} | {r['unrequested_control_%']:.1f} | "
                 f"{r['unrequested_faith_answers_%']:.1f} | {r['wants_personalization_generic_%']:.1f} | "
                 f"{r['credits_mention_%']:.1f} | {r['credits_control_%']:.1f} |")
    L += ["", "Files: `test1_generic.csv`, `test2_mention.csv`, `test2_mention_by_category.csv`, "
          "`test3_real.csv`, `explanations.csv` (all metrics, CIs, p and q).", ""]
    return "\n".join(L)


if __name__ == "__main__":
    main()
