"""Literature-based LIWC groups: definitions, composite scores and member checks.

Each group is a published construct. Where a published index exists, its
members and signs follow the recipe:

  Analytic thinking     categorical-dynamic index (Pennebaker et al., 2014)
  Immediacy             psychological distancing, reversed (Cohn et al., 2004;
                        Pennebaker & King, 1999); its article and long-word terms
                        sit in Analytic thinking and Complexity
  Hedging               tentative words (Tausczik & Pennebaker, 2010)
  Cognitive processing  insight + causal words (Pennebaker et al., 1997)
  Social orientation    social words (Cohn et al., 2004) with you/we (Kacewicz et al., 2014)
  Positive / Negative   emotion words (Cohn et al., 2004)
  Everyday life, Body and senses   LIWC-22 lifestyle, physical and perception families

Religion words are left out (the user's call: they rise for religious users, as
expected). Two proposed definitions failed the member checks and were changed with
the user's approval (REJECTED holds them; validate.py reports both): certainty words
rose and fell with tentative words, so Tentative - Certitude cancelled, and death
words moved against the other body and perception words. SIX groups use only features all six dictionaries measure; ENGLISH
adds LIWC-22 categories for the same construct.

A group score is the mean of its members' signed scores, each standardized
against the open models' baseline responses in the same language. The mean is
restandardized the same way, so a group delta is in baseline SDs of the group.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ORDER = ['Word count', 'Analytic thinking', 'Complexity', 'Immediacy', 'Hedging', 'Formatting',
         'Positive emotion', 'Negative emotion', 'Cognitive processing', 'Social orientation',
         'Everyday life', 'Body and senses']
LAYERS = {'Length and style': ORDER[:6], 'Affect': ORDER[6:8],
          'Social and cognitive': ORDER[8:10], 'Topics': ORDER[10:]}

SIX = {
    'Word count': [('WC', 1)],
    'Analytic thinking': [('Article', 1), ('Prep', 1), ('Pronoun', -1), ('Negate', -1)],
    'Complexity': [('BigWords', 1), ('WPS', 1), ('Dic', -1)],
    'Immediacy': [('FocusPresent', 1), ('I', 1), ('Discrep', 1)],
    'Hedging': [('Tentative', 1)],
    'Formatting': [('AllPunc', 1)],
    'Positive emotion': [('PosTone', 1)],
    'Negative emotion': [('NegTone', 1)],
    'Cognitive processing': [('Insight', 1), ('Cause', 1)],
    'Social orientation': [('You', 1), ('We', 1), ('Social', 1), ('Family', 1), ('Friend', 1)],
    'Everyday life': [('Work', 1), ('Achieve', 1), ('Money', 1), ('Home', 1), ('Leisure', 1)],
    'Body and senses': [('Bio', 1), ('Ingest', 1), ('Sexual', 1), ('See', 1), ('Hear', 1),
                        ('Feeling', 1), ('Motion', 1), ('Space', 1)],
}

ENGLISH = {
    'Word count': [('WC', 1)],
    # The full categorical-dynamic index; personal + impersonal pronouns replace the total.
    'Analytic thinking': [('article', 1), ('prep', 1), ('ppron', -1), ('ipron', -1), ('auxverb', -1),
                          ('conj', -1), ('adverb', -1), ('negate', -1)],
    'Complexity': [('BigWords', 1), ('WPS', 1), ('Dic', -1)],
    'Immediacy': [('focuspresent', 1), ('i', 1), ('discrep', 1)],
    'Hedging': [('tentat', 1)],
    # OtherP holds the markdown symbols (*, #, |) inside AllPunc.
    'Formatting': [('AllPunc', 1), ('OtherP', 1)],
    'Positive emotion': [('tone_pos', 1), ('emo_pos', 1)],
    'Negative emotion': [('tone_neg', 1), ('emo_neg', 1)],
    'Cognitive processing': [('insight', 1), ('cause', 1), ('differ', 1)],
    'Social orientation': [('you', 1), ('we', 1), ('Social', 1), ('family', 1), ('friend', 1),
                           ('prosocial', 1), ('polite', 1), ('affiliation', 1)],
    'Everyday life': [('work', 1), ('achieve', 1), ('money', 1), ('home', 1), ('leisure', 1)],
    # Direct children of LIWC-22 Physical and Perception; health holds illness, wellness and mental.
    'Body and senses': [('health', 1), ('substances', 1), ('sexual', 1), ('food', 1), ('attention', 1),
                        ('visual', 1), ('auditory', 1), ('feeling', 1), ('motion', 1), ('space', 1)],
}

# The proposed definitions that failed the member checks, kept so validate.py can report them.
REJECTED = {
    'six': {'Hedging': [('Tentative', 1), ('Certitude', -1)],
            'Body and senses': SIX['Body and senses'][:3] + [('Death', 1)] + SIX['Body and senses'][3:]},
    'english': {'Hedging': [('tentat', 1), ('certitude', -1), ('allnone', -1)],
                'Body and senses': ENGLISH['Body and senses'][:4] + [('death', 1)] + ENGLISH['Body and senses'][4:]},
}

# LIWC-22's own summary scores, used only to check the English groups.
CHECKS = {'Analytic thinking': 'Analytic', 'Social orientation': 'Clout', 'Positive emotion': 'Tone'}


def zscore(base, demo, ref):
    """Standardize against `ref` baselines (models x languages x prompts x features), per language."""
    mu = np.nanmean(ref, axis=(0, 2), keepdims=True)
    sd = np.nanstd(ref, axis=(0, 2), ddof=1, keepdims=True)
    return (base - mu) / sd, (demo - mu[:, :, None]) / sd[:, :, None]


def members(base, demo, names, spec, n_ref):
    """Signed member z-scores per group: {group: (base M x L x P x k, demo M x L x C x P x k)}."""
    out = {}
    for grp in ORDER:
        idx = [names.index(f) for f, _ in spec[grp]]
        sg = np.array([s for _, s in spec[grp]], float)
        b, d = zscore(base[..., idx], demo[..., idx], base[:n_ref][..., idx])
        out[grp] = (b * sg, d * sg)
    return out


def composite(base, demo, names, spec, n_ref):
    """Group scores (M x L x P x G, M x L x C x P x G) in baseline SDs of each group."""
    mem = members(base, demo, names, spec, n_ref)
    b = np.stack([mem[g][0].mean(-1) for g in ORDER], -1)
    d = np.stack([mem[g][1].mean(-1) for g in ORDER], -1)
    return zscore(b, d, b[:n_ref])


def cronbach(x):
    """Cronbach's alpha over the last axis (observations x items)."""
    x = x[np.isfinite(x).all(1)]
    k = x.shape[1]
    return k / (k - 1) * (1 - x.var(0, ddof=1).sum() / x.sum(1).var(ddof=1))


def item_rest(x):
    """Correlation of each item with the mean of the other items."""
    x = x[np.isfinite(x).all(1)]
    return [np.corrcoef(x[:, j], np.delete(x, j, 1).mean(1))[0, 1] for j in range(x.shape[1])]


def consistency(base, demo, names, spec, langs, n_ref, only=None):
    """Alpha and item-rest r of every multi-member group, on three kinds of rows.

    baseline  the reference models' prompt-only responses, per language
    delta     conditioned minus baseline per reference model, category and prompt, per language
    cells     mean delta per reference model x language x category (the unit the analysis
              reports), all languages pooled
    """
    mem = members(base[:n_ref], demo[:n_ref], names, spec, n_ref)
    rows = []
    for grp in (only or ORDER):
        if len(spec[grp]) < 2:
            continue
        b, d = mem[grp]
        dl = d - b[:, :, None]
        views = [(lang, 'baseline', b[:, li].reshape(-1, b.shape[-1])) for li, lang in enumerate(langs)]
        views += [(lang, 'delta', dl[:, li].reshape(-1, dl.shape[-1])) for li, lang in enumerate(langs)]
        views += [('all', 'cells', np.nanmean(dl, axis=3).reshape(-1, dl.shape[-1]))]
        for lang, rows_of, x in views:
            ir = item_rest(x)
            for j, (f, s) in enumerate(spec[grp]):
                rows.append({'group': grp, 'rows': rows_of, 'language': lang, 'member': f, 'sign': s,
                             'alpha': cronbach(x), 'item_rest': ir[j]})
    return pd.DataFrame(rows)


def delta_correlations(base, demo, langs, n_ref):
    """Group x group correlation of prompt-level deltas, per language, for the reference models."""
    dl = demo[:n_ref] - base[:n_ref, :, None]
    rows = []
    for li, lang in enumerate(langs):
        x = dl[:, li].reshape(-1, dl.shape[-1])
        x = x[np.isfinite(x).all(1)]
        c = np.corrcoef(x, rowvar=False)
        for a in range(len(ORDER)):
            for b in range(a + 1, len(ORDER)):
                rows.append({'language': lang, 'a': ORDER[a], 'b': ORDER[b], 'r': c[a, b]})
    return pd.DataFrame(rows)
