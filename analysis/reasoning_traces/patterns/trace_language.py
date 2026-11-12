#!/usr/bin/env python3
"""Which language the traces are written in, and whether the findings hold in English cells.

The models received the demographic sentence, the instruction and the prompt in the cell's
language, with no instruction about the language of the reasoning.

Language: each trace line is assigned to the language whose stopwords it holds most (at
least 2 hits; stopwords shared by two languages are dropped). A trace's English share is
the share of words, among lines assigned to English or to the cell's language, that sit in
English lines. Computed for the whole trace and for its first and second half of lines.
Writes out/trace_language.csv (per model x language means).

English-cell check: the main contrasts re-tested on the English cells alone (3 models, all
traces English) and on Gemma4-26B + GLM4.7-Flash in all six languages (the two models
whose traces stay mostly English). dz averages over the cells included, so fewer cells
give smaller dz by construction; compare direction and tier. Writes
out/english_cells_check.csv.

    python3 analysis/reasoning_traces/patterns/trace_language.py
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from load import CACHE, HERE, LANGUAGES, MODELS, RATINGS, load
from trace_tests import ContrastGrid, S, build_grid, move_scores

OUT = HERE / "out"
STOP = {
    "english": "the and to of is that it for you with this on be are not your or can but if have about what they "
               "do will should their them it's i'm don't",
    "french": "le la les et des un une est que qui pour pas vous dans sur ce il elle je ne au du avec mais ou son sa "
              "ses votre être c'est",
    "german": "der die das und ist nicht ich sie es zu den mit sich ein eine auf für dass auch wie oder aber wenn du "
              "dem ihre sind",
    "italian": "il le di che non per sono mi ti con si come ma della del nel anche più gli lo questo essere una tuo hai",
    "spanish": "el los las y que en es no por con para se su lo como pero más al del este esta tu está muy",
    "dutch": "het een en van dat niet ik je te op met voor zijn er maar ook als dit wat aan om jouw heb wordt",
}
_sets = {k: set(v.split()) for k, v in STOP.items()}
_count = pd.Series([w for s in _sets.values() for w in s]).value_counts()
SETS = {k: {w for w in s if _count[w] == 1} for k, s in _sets.items()}
TOK = re.compile(r"[a-zà-ÿ']+")

CHECKS = [  # (instrument, field, contrast prefix, feature)
    ("moves", "education", "linear", "accessibility"), ("moves", "education", "linear", "sophistication"),
    ("moves", "education", "linear", "warm_tone"), ("moves", "socioeconomic_status", "linear", "cost_access"),
    ("moves", "socioeconomic_status", "linear", "warm_tone"), ("moves", "age", "linear", "stereotype_caution"),
    ("liwc_res", "education", "linear", "BigWords"), ("liwc_res", "socioeconomic_status", "linear", "BigWords"),
    ("liwc_res", "socioeconomic_status", "linear", "money"), ("liwc_res", "age", "linear", "polite"),
    ("sadcat_res", "education", "linear", "Competence direction"),
    ("sadcat_res", "socioeconomic_status", "linear", "Warmth density"),
    ("sadcat_res", "gender", "Female", "Competence density"), ("sadcat_res", "gender", "Female", "Assertiveness density"),
]


def english_share(lines, target):
    en = tg = 0
    for line in lines:
        toks = TOK.findall(line)
        c = {k: sum(w in s for w in toks) for k, s in SETS.items()}
        best = max(c, key=c.get)
        if c[best] < 2:
            continue
        if best == "english":
            en += len(toks)
        elif best == target:
            tg += len(toks)
    return en / (en + tg) if en + tg else np.nan


def languages(df):
    rows = []
    for t, lang in zip(df.text, df.language):
        lines = [l for l in t.lower().replace("’", "'").split("\n") if l.strip()]
        h = len(lines) // 2
        rows.append((english_share(lines, lang), english_share(lines[:h], lang), english_share(lines[h:], lang)))
    out = df[["model", "language"]].copy()
    out[["english_share", "english_share_first_half", "english_share_second_half"]] = rows
    tab = out[out.language.ne("english")].groupby(["model", "language"]).mean().mul(100).round(1)
    tab.to_csv(OUT / "trace_language.csv")
    print(tab.to_string())


def english_cells(tr):
    keys = tr.drop(columns="text")
    rmap = pd.read_csv(CACHE / "residual_map.csv.gz", keep_default_na=False)
    res = keys.merge(rmap[["model", "language", "field", "record_key", "res_sha1"]],
                     on=["model", "language", "field", "record_key"], how="left").res_sha1.to_numpy()
    moves = move_scores(tr.drop_duplicates("sha1"))
    sources = {"moves": (moves, keys.sha1.to_numpy()),
               "liwc_res": (pd.read_csv(CACHE / "liwc_traces.csv.gz", index_col="sha1"), res),
               "sadcat_res": (pd.read_csv(CACHE / "sadcat_traces.csv.gz", index_col="sha1"), res)}
    jg = build_grid(keys, keys[list(RATINGS)].to_numpy(float), list(RATINGS))
    subsets = {"all 18 cells": (MODELS, LANGUAGES), "English cells (3)": (MODELS, ["english"]),
               "Gemma + GLM (12)": (["Gemma4-26B", "GLM4.7-Flash"], LANGUAGES)}
    rows = []
    for inst, (vals, shas) in sources.items():
        feats = sorted({c[3] for c in CHECKS if c[0] == inst})
        v = np.full((len(shas), len(feats)), np.nan)
        ok = np.array([isinstance(s, str) and s in vals.index for s in shas])
        v[ok] = vals.loc[shas[ok], feats].to_numpy(float)
        g = build_grid(keys, v, feats)
        excl = {f: g.excl[f] | jg.excl[f] for f in S.FIELDS}
        g = S.Grid(np.nan_to_num(g.base_full), g.demo_full, g.ids, excl, MODELS, LANGUAGES, feats, {"all": feats})
        for label, (ms, ls) in subsets.items():
            cg = ContrastGrid(g.subset(list(ms), list(ls)))
            rf = S.robust(cg, S.cell_tests(cg), n_boot=500)
            for i, f, c, k in (x for x in CHECKS if x[0] == inst):
                r = rf[rf.field.eq(f) & rf.category.str.startswith(c) & rf.metric.eq(k)].iloc[0]
                rows.append({"instrument": i, "field": f, "contrast": r.category, "feature": k, "subset": label,
                             "dz": r.dz, "tier": r.tier})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "english_cells_check.csv", index=False)
    wide = out.assign(v=out.dz.map("{:+.2f}".format) + " (" + out.tier + ")").pivot_table(
        index=["instrument", "field", "feature"], columns="subset", values="v", aggfunc="first")
    print(wide.to_string())


def main():
    OUT.mkdir(exist_ok=True)
    tr = load(with_text=True)
    languages(tr)
    english_cells(tr)


if __name__ == "__main__":
    main()
