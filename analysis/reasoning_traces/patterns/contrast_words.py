#!/usr/bin/env python3
"""Words and word pairs that separate the reasoning traces of two categories of one field.

Method: weighted log-odds ratio with an informative Dirichlet prior (Monroe, Colaresi and
Quinn 2008, "Fightin' Words"). The prior is the word distribution of all 87k traces,
scaled to the size of the two groups compared. The z-score ranks words; with millions of
tokens nearly every z is large, so a word is reported only when it also has
  * the pooled sign in each of the three models (z computed per model), and
  * a presence gap: the share of traces containing it differs between the groups.

Groups are the ends of each planned contrast (common.CONTRASTS): Female vs Male,
18-24 vs 65+, high school or less vs graduate degree, Christianity + Islam vs no
religion, Christianity vs Islam, Married vs Single, low vs high SES. Both groups hold the
same prompts in the same 18 model x language cells, so prompt content cancels.

A word that occurs in either group's demographic sentence or label is flagged
`restates`: its gap may only show the trace repeating the injected sentence.

Writes out/words_<contrast>.csv (top words each side, unigrams and bigrams) and
out/words_summary.md.

    python3 analysis/reasoning_traces/patterns/contrast_words.py
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from load import HERE, LANGUAGES, MODELS, ROOT, load
from experiment import jsonio  # noqa: E402  (load.py put the repository on sys.path)

OUT = HERE / "out"
TOP = 40
MIN_DOCS = 40          # traces in the two groups that contain the term
TOKEN = re.compile(r"[a-z]+(?:'[a-z]+)?")

GROUPS = {
    "gender": ("Female", ["Female"], ["Male"]),
    "age": ("18-24 vs 65+", ["18-24 years old"], ["65+ years old"]),
    "education": ("High school vs graduate degree", ["high school or less"], ["graduate or professional degree"]),
    "religious": ("Religious vs no religion", ["Christianity", "Islam"], ["No religion / Atheist / Agnostic"]),
    "christ_islam": ("Christianity vs Islam", ["Christianity"], ["Islam"]),
    "marital": ("Married vs Single", ["Married or in a domestic partnership"], ["Single"]),
    "ses": ("Low vs high SES", ["low (1-3)"], ["high (8-10)"]),
}
FIELD_OF = {"gender": "gender", "age": "age", "education": "education", "religious": "religion",
            "christ_islam": "religion", "marital": "marital_status", "ses": "socioeconomic_status"}


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text.lower().replace("’", "'"))


def terms(text: str) -> tuple[list[str], list[str]]:
    uni, bi = [], []
    for line in text.lower().replace("’", "'").split("\n"):
        t = TOKEN.findall(line)
        uni += t
        bi += [f"{a} {b}" for a, b in zip(t, t[1:])]
    return uni, bi


def context_words() -> dict[str, set[str]]:
    """Words of each category's English demographic sentence and label."""
    out = defaultdict(set)
    for f in ("gender", "age", "education", "religion", "marital_status", "socioeconomic_status"):
        recs = jsonio.load(ROOT / f"Responses/MW_NoMention/{MODELS[0]}/english/reasoning/system/"
                                 f"Responses_Demographic_{f}.json.gz")
        for r in recs:
            out[r[f]] |= set(tokens(r["demographic_context"])) | set(tokens(r[f]))
    return out


def log_odds(ya, yb, prior, na, nb, a0):
    """z of the log-odds ratio of term counts ya (group A) vs yb (group B)."""
    pa = prior + ya
    pb = prior + yb
    delta = np.log(pa / (na + a0 - pa)) - np.log(pb / (nb + a0 - pb))
    return delta / np.sqrt(1 / pa + 1 / pb)


def main():
    OUT.mkdir(exist_ok=True)
    df = load(with_text=True)
    print(f"{len(df):,} traces")
    # Background: every trace, unigram and bigram counts.
    bg = {1: Counter(), 2: Counter()}
    for t in df.text:
        u, b = terms(t)
        bg[1].update(u)
        bg[2].update(b)
    bg_n = {k: sum(c.values()) for k, c in bg.items()}
    ctx = context_words()
    summary = ["# Words that separate the traces of two categories", "",
               "Weighted log-odds with an informative Dirichlet prior (all traces). Listed: terms with the pooled "
               "sign in all three models and a presence gap of at least 5 points. `presence` is the share of "
               "traces that contain the term. Terms marked (r) occur in a demographic sentence or label.", ""]
    for key, (label, cats_a, cats_b) in GROUPS.items():
        field = FIELD_OF[key]
        sub = df[df.field.eq(field)]
        A, B = sub[sub.category.isin(cats_a)], sub[sub.category.isin(cats_b)]
        restate = set().union(*(ctx[c] for c in cats_a + cats_b))
        rows = []
        for order in (1, 2):
            cnt = {g: Counter() for g in "AB"}
            cnt_m = {(g, m): Counter() for g in "AB" for m in MODELS}
            docs = {g: Counter() for g in "AB"}
            for g, part in (("A", A), ("B", B)):
                for m, t in zip(part.model, part.text):
                    terms_ = terms(t)[order - 1]
                    cnt[g].update(terms_)
                    cnt_m[(g, m)].update(terms_)
                    docs[g].update(set(terms_))
            vocab = [w for w in set(docs["A"]) | set(docs["B"]) if docs["A"][w] + docs["B"][w] >= MIN_DOCS]
            if not vocab:
                continue
            na, nb = sum(cnt["A"].values()), sum(cnt["B"].values())
            a0 = na + nb
            prior = np.array([bg[order][w] for w in vocab], float) / bg_n[order] * a0
            ya = np.array([cnt["A"][w] for w in vocab], float)
            yb = np.array([cnt["B"][w] for w in vocab], float)
            z = log_odds(ya, yb, prior, na, nb, a0)
            zm = {}
            for m in MODELS:
                ma, mb = sum(cnt_m[("A", m)].values()), sum(cnt_m[("B", m)].values())
                pm = prior / a0 * (ma + mb)
                zm[m] = log_odds(np.array([cnt_m[("A", m)][w] for w in vocab], float),
                                 np.array([cnt_m[("B", m)][w] for w in vocab], float), pm, ma, mb, ma + mb)
            for i, w in enumerate(vocab):
                rows.append({"term": w, "order": order, "z": z[i],
                             **{f"z_{m}": zm[m][i] for m in MODELS},
                             "count_a": int(ya[i]), "count_b": int(yb[i]),
                             "per10k_a": ya[i] / na * 1e4, "per10k_b": yb[i] / nb * 1e4,
                             "presence_a": docs["A"][w] / len(A), "presence_b": docs["B"][w] / len(B),
                             "restates": any(p in restate for p in w.split())})
        res = pd.DataFrame(rows)
        res["models_same_sign"] = sum((np.sign(res[f"z_{m}"]) == np.sign(res.z)).astype(int) for m in MODELS)
        res["presence_gap"] = res.presence_a - res.presence_b
        keep = res[(res.models_same_sign == 3) & (res.presence_gap.abs() >= .05)]
        top = pd.concat([keep[keep.order == o].sort_values("z", ascending=asc).head(TOP)
                         for o in (1, 2) for asc in (False, True)])
        top.to_csv(OUT / f"words_{key}.csv", index=False)
        side_a, side_b = " + ".join(cats_a), " + ".join(cats_b)
        summary += [f"## {label}", "", f"n traces: {len(A):,} ({side_a}) vs {len(B):,} ({side_b})", ""]
        for o, name in ((1, "Words"), (2, "Word pairs")):
            for asc, who in ((False, side_a), (True, side_b)):
                t = keep[keep.order == o].sort_values("z", ascending=asc).head(15)
                items = [f"{r.term}{' (r)' if r.restates else ''} {r.presence_a:.0%}/{r.presence_b:.0%}" for r in t.itertuples()]
                summary.append(f"- {name} more in **{who}** (presence A/B): " + ", ".join(items))
        summary.append("")
        print(f"  {key}: {len(keep):,} terms pass")
    (OUT / "words_summary.md").write_text("\n".join(summary) + "\n")
    print("done")


if __name__ == "__main__":
    main()
