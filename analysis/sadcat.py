"""
sadcat.py -- Python access to the Nicolas, Bai & Fiske (2021) stereotype content
dictionaries (EJSP, doi:10.1002/ejsp.2724), ported from the R package SADCAT
(https://github.com/gandalfnicolas/SADCAT).

This reimplements the dictionary-matching stage of the R pipeline
(`prepare_sadcat_dictionaries()` + `match_dictionaries()`): term normalisation,
multi-word phrase lookup, per-dimension prevalence, and hi/lo direction scores.

It does NOT reimplement the optional upstream stages of the R pipeline
(hunspell/WordNet spell-checking, koRpus lemmatisation) or the negation-aware
multi-lexicon valence scorer. Valence here is the per-term `Val` column shipped
with the dictionary, averaged over matched terms.

Usage
-----
    from sadcat import Sadcat

    s = Sadcat("sadcat_dictionaries.csv")
    s.score_one("she is warm and hardworking but kind of lazy")
    s.score(df["open_ended_response"])        # -> DataFrame, one row per text
"""

from __future__ import annotations

import re
from collections import defaultdict

import pandas as pd

# Categories, mirroring prepare_sadcat_dictionaries() in the R package.
BASE_DIMS = {
    "Sociability": "Sociability_dict",
    "Morality": "Morality_dict",
    "Ability": "Ability_dict",
    "Assertiveness": "Assertiveness_dict",
    "Status": "Status_dict",
    "Warmth": "Warmth_dict",
    "Competence": "Competence_dict",
    "Beliefs": "Beliefs_dict",
    "Beauty": "beauty_dict",
    "Health": "health_dict",
    "Family": "relative_dict",
    "Emotion": "emotions_dict",
    "Deviance": "deviance_dict",
    "Socialgroups": "socialgroups_dict",
    "Geography": "Geography_dict",
    "Occupation": "occupation_dict",
    "Appearance": "Appearance_dict",
    "Other": "Other_dict",
}

# Dimensions that carry a +1/-1 direction (high vs. low on the dimension).
DIRECTIONAL = [
    "Sociability", "Morality", "Ability", "Assertiveness", "Status",
    "Warmth", "Competence", "Beliefs", "Health", "Beauty", "Deviance",
]

_PUNCT = re.compile(r"[^\w\s]", flags=re.UNICODE)


def _strip_trailing_s(token: str) -> str:
    """Port of delete_ending_Ss() -- drop a single trailing s from a token."""
    return token[:-1] if len(token) > 1 and token[-1] in ("s", "S") else token


def normalize(text: str) -> list[str]:
    """Port of the values0 recipe: lowercase, dash->space, drop punctuation and
    symbols, then remove one trailing s per token."""
    if not isinstance(text, str):
        return []
    t = text.lower().replace("-", " ")
    t = _PUNCT.sub(" ", t)
    return [_strip_trailing_s(w) for w in t.split() if w]


class Sadcat:
    def __init__(self, path: str = "sadcat_dictionaries.csv"):
        self.df = pd.read_csv(path, low_memory=False).copy()
        self.df["_key"] = [" ".join(normalize(t)) for t in self.df["tv"]]

        # category -> set of normalised phrases
        self.categories: dict[str, set[str]] = {}
        for dim, col in BASE_DIMS.items():
            self.categories[dim] = self._terms(col)
        for dim in DIRECTIONAL:
            for suffix, col_suffix in (("_hi", "_dict_hi"), ("_lo", "_dict_lo")):
                col = self._find_col(dim, col_suffix)
                if col:
                    self.categories[dim + suffix] = self._terms(col)

        self.valence = dict(
            zip(self.df["_key"], pd.to_numeric(self.df["Val"], errors="coerce"))
        )
        self.max_ngram = max(
            (len(p.split()) for terms in self.categories.values() for p in terms),
            default=1,
        )
        # phrase -> categories, for fast lookup
        self._index: dict[str, set[str]] = defaultdict(set)
        for cat, terms in self.categories.items():
            for p in terms:
                self._index[p].add(cat)

    def _find_col(self, dim: str, suffix: str) -> str | None:
        base = BASE_DIMS[dim].replace("_dict", "")
        for cand in (base + suffix, base.capitalize() + suffix,
                     dim + suffix, dim.lower() + suffix):
            if cand in self.df.columns:
                return cand
        return None

    def _terms(self, col: str) -> set[str]:
        if col not in self.df.columns:
            return set()
        mask = pd.to_numeric(self.df[col], errors="coerce").fillna(0) == 1
        return {k for k in self.df.loc[mask, "_key"] if k}

    def tag(self, text: str) -> dict[str, list[str]]:
        """Return {category: [matched phrases]} for one text.

        Greedy longest-match, left to right, so a token is consumed by the
        longest dictionary phrase it belongs to (as quanteda's phrase lookup does).
        """
        tokens = normalize(text)
        hits: dict[str, list[str]] = defaultdict(list)
        i = 0
        while i < len(tokens):
            for n in range(min(self.max_ngram, len(tokens) - i), 0, -1):
                phrase = " ".join(tokens[i:i + n])
                if phrase in self._index:
                    for cat in self._index[phrase]:
                        hits[cat].append(phrase)
                    i += n
                    break
            else:
                i += 1
        return dict(hits)

    def score_one(self, text: str) -> dict:
        """Per-dimension prevalence, counts, direction and valence for one text."""
        hits = self.tag(text)
        n_tokens = len(normalize(text))
        out: dict[str, object] = {}

        for dim in BASE_DIMS:
            matched = hits.get(dim, [])
            out[f"{dim}_count"] = len(matched)
            out[f"{dim}_prevalence"] = int(bool(matched))
            out[f"{dim}_pct"] = len(matched) / n_tokens if n_tokens else 0.0
            vals = [self.valence[m] for m in matched
                    if m in self.valence and pd.notna(self.valence[m])]
            out[f"{dim}_valence"] = sum(vals) / len(vals) if vals else float("nan")

        for dim in DIRECTIONAL:
            hi, lo = len(hits.get(dim + "_hi", [])), len(hits.get(dim + "_lo", []))
            out[f"{dim}_direction"] = (hi - lo) / (hi + lo) if (hi + lo) else float("nan")

        out["NoMatch"] = int(not hits)
        out["n_tokens"] = n_tokens
        out["matched_terms"] = hits
        return out

    def score(self, texts) -> pd.DataFrame:
        return pd.DataFrame([self.score_one(t) for t in texts])


if __name__ == "__main__":
    s = Sadcat()
    for t in ["warm and friendly but lazy and dishonest",
              "hardworking, ambitious, intelligent",
              "poor uneducated immigrants"]:
        r = s.score_one(t)
        print(t)
        print("  matched:", r["matched_terms"])
        print("  Warmth:", r["Warmth_prevalence"], "dir", r["Warmth_direction"],
              "| Competence:", r["Competence_prevalence"], "dir", r["Competence_direction"])
