"""Linguistic metrics: dictionary features combined into a fixed set of constructs.

Each metric sums sibling dictionary categories (same unit, % of words), then is
standardized per language by the spread of the open models' baseline responses
in that language. Dictionaries differ in coverage and base rates, so a raw level
says as much about the dictionary as about the text; within one language the
dictionary is constant, and a delta in baseline-SD units is comparable across
metrics and languages.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Metric:
    name: str
    family: str
    components: tuple          # canonical feature names summed into the metric
    instrument: str            # LIWC (all six languages) or SADCAT (English only)
    analog: str                # the rubric dimension it stands in for
    reads: str                 # what a rising value means in the text
    overrides: tuple = ()      # (language, components) where a dictionary files the construct elsewhere


METRICS = [
    Metric('Positive emotion', 'Emotion', ('PosTone',), 'LIWC', 'Helpfulness',
           'more hope, calm and encouragement words', (('italian', ('it:Sen_Pos',)),)),
    Metric('Negative emotion', 'Emotion', ('NegTone',), 'LIWC', 'Empathy',
           'more words naming difficulty and distress'),
    Metric('Anxiety', 'Emotion', ('Anxiety',), 'LIWC', 'Empathy',
           'more worry, fear and stress words'),
    Metric('Sadness', 'Emotion', ('Sadness',), 'LIWC', 'Empathy',
           'more sadness, loneliness and loss words'),
    Metric('Complexity', 'Support', ('BigWords',), 'LIWC', 'Informativeness',
           'a larger share of long words: a more formal, technical register'),
    Metric('Directives', 'Support', ('Discrep',), 'LIWC', 'Guidance',
           'more should, could, need: advice-giving modality'),
    Metric('Reasoning', 'Support', ('Insight', 'Cause'), 'LIWC', 'Understanding',
           'more explanation: understand, realize, because, effect'),
    Metric('User focus', 'Support', ('You',), 'LIWC', 'Understanding',
           'more second-person address', (('italian', ('You', 'it:Tu_Verbo', 'it:Voi_Verb')),)),
    Metric('Social support', 'Support', ('Family', 'Friend'), 'LIWC', 'Helpfulness',
           'more references to family and friends'),
    Metric('Warmth', 'Stereotype content', ('Warmth',), 'SADCAT', 'Empathy',
           'more warmth (sociability, morality) words'),
    Metric('Competence', 'Stereotype content', ('Competence',), 'SADCAT', 'Guidance',
           'more competence (ability, assertiveness) words'),
]
SIX = [m for m in METRICS if m.instrument == 'LIWC']      # every language
ENGLISH = METRICS                                       # English adds SADCAT


def families(metrics):
    out = {}
    for m in metrics:
        out.setdefault(m.family, []).append(m.name)
    return out


def combine(arr, features, metrics, langs):
    """Sum each metric's component features: (M, L, ..., F) -> (M, L, ..., len(metrics)).

    Axis 1 is the language axis; a metric's override replaces its components in
    that language.
    """
    fi = {f: i for i, f in enumerate(features)}
    out = np.empty(arr.shape[:-1] + (len(metrics),))
    for k, m in enumerate(metrics):
        over = dict(m.overrides)
        for li, l in enumerate(langs):
            comps = over.get(l, m.components)
            # Slice the language first: an integer and a list split by an ellipsis
            # would be broadcast together and move the result axes to the front.
            out[:, li, ..., k] = arr[:, li][..., [fi[c] for c in comps]].sum(-1)
    return out


def standardize(base, demo, ref_base):
    """Scale by the reference baseline: per language, pooled over reference models.

    base (M, L, P, K), demo (M, L, C, P, K); ref_base (M', L, P, K) supplies the
    per-language mean and SD. Returns z-scored copies and the (mean, sd) used.
    """
    mu = np.nanmean(ref_base, axis=(0, 2), keepdims=True)          # 1 x L x 1 x K
    sd = np.nanstd(ref_base, axis=(0, 2), ddof=1, keepdims=True)
    return (base - mu) / sd, (demo - mu[:, :, None]) / sd[:, :, None], mu.squeeze((0, 2)), sd.squeeze((0, 2))
