#!/usr/bin/env python3
"""Score every reasoning trace with SADCAT (warmth and competence dictionaries).

Same scorer as the main analysis (analysis/scoring.sadcat_scores): per dimension, density
(% of tokens) and net direction ((high - low) words per 100 tokens). All 18 cells are
scored with the English dictionary; it misses the parts of a trace written in the prompt's
language (trace_language.py). Cached per text in cache/sadcat_traces.csv.gz.

    python3 analysis/reasoning_traces/patterns/score_sadcat.py
"""
from __future__ import annotations

import sys

import pandas as pd

from load import CACHE, ROOT, load

sys.path.insert(0, str(ROOT / "analysis"))
from scoring import sadcat_scores  # noqa: E402


def main():
    CACHE.mkdir(exist_ok=True)
    df = load(with_text=True).drop_duplicates("sha1")
    path = CACHE / "sadcat_traces.csv.gz"
    have = pd.read_csv(path, index_col="sha1") if path.exists() else None
    if have is not None:
        df = df[~df.sha1.isin(have.index)]
    print(f"{len(df):,} texts to score", flush=True)
    parts = []
    for start in range(0, len(df), 5000):
        chunk = df.iloc[start:start + 5000]
        parts.append(sadcat_scores(dict(zip(chunk.sha1, chunk.text))))
        print(f"  scored {start + len(chunk):,}/{len(df):,}", flush=True)
    if parts:
        new = pd.concat(parts)
        new.index.name = "sha1"
        (new if have is None else pd.concat([have, new])).to_csv(path)
    print("done")


if __name__ == "__main__":
    main()
