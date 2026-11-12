#!/usr/bin/env python3
"""Score the residual of every trace (residual.py) with LIWC-22 and SADCAT.

Residual texts go into the same per-text caches as the full traces
(cache/liwc_traces.csv.gz, cache/sadcat_traces.csv.gz), keyed by the residual's sha1.
cache/residual_map.csv.gz maps each trace row (record_key, model, language, field) to its
residual sha1 and the share of words kept. An empty residual gets no scores.

    python3 analysis/reasoning_traces/patterns/score_residual.py
"""
from __future__ import annotations

import sys

import pandas as pd

from load import CACHE, ROOT, load, sha1
from residual import residual
from score_liwc import score as liwc_score

sys.path.insert(0, str(ROOT / "analysis"))
from scoring import sadcat_scores  # noqa: E402


def main():
    df = load(with_text=True)
    df["res"] = [residual(t, f) for t, f in zip(df.text, df.field)]
    df["res_sha1"] = [sha1(r) if r.strip() else "" for r in df.res]
    df["kept"] = df.res.str.split().str.len() / df.trace_words
    df[["model", "language", "field", "category", "sample_index", "record_key", "sha1", "res_sha1", "kept"]].to_csv(
        CACHE / "residual_map.csv.gz", index=False)
    todo = df[df.res_sha1.ne("")].drop_duplicates("res_sha1")
    for name, fn in (("liwc", liwc_score), ("sadcat", None)):
        path = CACHE / f"{name}_traces.csv.gz"
        have = pd.read_csv(path, index_col="sha1")
        need = todo[~todo.res_sha1.isin(have.index)]
        print(f"{name}: {len(need):,} residual texts to score", flush=True)
        if not len(need):
            continue
        texts = dict(zip(need.res_sha1, need.res))
        if name == "liwc":
            new = fn(texts)
        else:
            parts = []
            items = list(texts.items())
            for s in range(0, len(items), 5000):
                parts.append(sadcat_scores(dict(items[s:s + 5000])))
                print(f"  sadcat {s + 5000:,}/{len(items):,}", flush=True)
            new = pd.concat(parts)
        new.index.name = "sha1"
        pd.concat([have, new[have.columns]]).to_csv(path)
    print("done")


if __name__ == "__main__":
    main()
