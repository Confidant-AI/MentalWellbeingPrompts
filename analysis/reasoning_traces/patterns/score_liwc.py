#!/usr/bin/env python3
"""Score every reasoning trace with LIWC-22 (English LIWC22 dictionary, all columns).

The English dictionary scores all 18 model x language cells. Traces start in English but
often switch to the prompt's language for the drafted answer; the dictionary misses those
parts (trace_language.py measures how much). Scores are cached per trace text (sha1) in cache/liwc_traces.csv.gz; a rerun
scores only texts the cache lacks. Needs the LIWC-22 license server:
/Applications/LIWC-22.app/Contents/MacOS/LIWC-22-license-server

Also writes cache/traces.csv.gz: one row per trace with its keys, word counts and
GPT-OSS-120B ratings (no text).

    python3 analysis/reasoning_traces/patterns/score_liwc.py
"""
from __future__ import annotations

import csv
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from load import CACHE, load

CLI = "/Applications/LIWC-22.app/Contents/MacOS/LIWC-22-cli"
CHUNK = 10000
DROP = {"Row ID", "Segment", "AllPunc", "Period", "Comma", "QMark", "Exclam", "Apostro", "OtherP", "Emoji"}


def score(texts: dict[str, str]) -> pd.DataFrame:
    out = []
    items = list(texts.items())
    with tempfile.TemporaryDirectory() as tmp:
        for start in range(0, len(items), CHUNK):
            chunk = items[start:start + CHUNK]
            src, dst = Path(tmp) / "in.csv", Path(tmp) / "out.csv"
            pd.DataFrame(chunk, columns=["id", "text"]).to_csv(src, index=False, quoting=csv.QUOTE_ALL)
            res = subprocess.run([CLI, "--mode", "wc", "--input", str(src), "--column-indices", "2",
                                  "--row-id-indices", "1", "--dictionary", "LIWC22", "--output", str(dst)],
                                 capture_output=True, text=True)
            if not dst.exists():
                raise RuntimeError(f"LIWC failed: {res.stdout[-400:]} {res.stderr[-400:]}")
            raw = pd.read_csv(dst, low_memory=False)
            raw.index = raw["Row ID"].astype(str)
            missing = {k for k, _ in chunk} - set(raw.index)
            assert not missing, f"LIWC dropped {len(missing)} texts"
            out.append(raw[[c for c in raw.columns if c not in DROP and c != "text"]].apply(pd.to_numeric, errors="coerce"))
            dst.unlink()
            print(f"  scored {start + len(chunk):,}/{len(items):,}", flush=True)
    df = pd.concat(out)
    df.index.name = "sha1"
    return df


def main():
    CACHE.mkdir(exist_ok=True)
    df = load(with_text=True)
    df.drop(columns="text").to_csv(CACHE / "traces.csv.gz", index=False)
    print(f"{len(df):,} traces, {df.sha1.nunique():,} distinct texts")
    path = CACHE / "liwc_traces.csv.gz"
    have = pd.read_csv(path, index_col="sha1") if path.exists() else None
    todo = df.drop_duplicates("sha1")
    if have is not None:
        todo = todo[~todo.sha1.isin(have.index)]
    print(f"{len(todo):,} texts to score")
    if len(todo):
        new = score(dict(zip(todo.sha1, todo.text)))
        allsc = new if have is None else pd.concat([have, new])
        allsc.to_csv(path)
    print("done")


if __name__ == "__main__":
    main()
