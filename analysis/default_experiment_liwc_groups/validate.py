#!/usr/bin/env python3
"""Member checks for the LIWC groups, run before any group result is used.

validation/consistency_six.csv      alpha and item-rest r per group (open models): baselines and
                                    prompt deltas per language, cell-mean deltas pooled
validation/consistency_english.csv  the same for the English LIWC-22 groups (open models)
validation/consistency_rejected.csv the same for the two proposed definitions that failed
validation/delta_correlations_*.csv group x group correlations of prompt-level deltas
validation/english_checks.csv       six-language vs LIWC-22 version of each group in English,
                                    and the groups against LIWC-22 Analytic, Clout and Tone
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LIWC = HERE.parent / 'default_experiment_liwc'
sys.path.append(str(HERE.parent / 'default_experiment_gptoss'))
from core import LANGS, OPEN_MODELS, PROP_MODELS, ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))
import MWLIWCDictionaries as liwcdict  # noqa: E402

import groups as G  # noqa: E402

OUT = HERE / 'validation'
N_OPEN = len(OPEN_MODELS)


def load(name):
    z = np.load(LIWC / 'cache' / f'{name}.npz')
    return z['baseline'], z['demo'], [str(f) for f in z['features']]


def english_as_six(base, demo, names):
    """The nine English models on the six-language feature names (LIWC-22 columns renamed)."""
    cmap = liwcdict.column_map_for_family('liwc22')
    folded = [liwcdict.fold_column(n) for n in names]
    six_names = sorted({f for g in G.ORDER for f, _ in G.SIX[g]})
    idx = [folded.index(cmap[f]) for f in six_names]
    return base[..., idx], demo[..., idx], six_names


def pooled_r(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    return np.corrcoef(a[ok], b[ok])[0, 1]


def main():
    OUT.mkdir(exist_ok=True)
    b6, d6, n6 = load('six')
    be, de, ne = load('en_full')
    G.consistency(b6, d6, n6, G.SIX, LANGS, N_OPEN).to_csv(OUT / 'consistency_six.csv', index=False)
    G.consistency(be, de, ne, G.ENGLISH, ['english'], N_OPEN).to_csv(OUT / 'consistency_english.csv', index=False)
    rej = [G.consistency(b6, d6, n6, {**G.SIX, **G.REJECTED['six']}, LANGS, N_OPEN, list(G.REJECTED['six'])).assign(scope='six'),
           G.consistency(be, de, ne, {**G.ENGLISH, **G.REJECTED['english']}, ['english'], N_OPEN,
                         list(G.REJECTED['english'])).assign(scope='english')]
    pd.concat(rej).to_csv(OUT / 'consistency_rejected.csv', index=False)
    cb6, cd6 = G.composite(b6, d6, n6, G.SIX, N_OPEN)
    cbe, cde = G.composite(be, de, ne, G.ENGLISH, N_OPEN)
    G.delta_correlations(cb6, cd6, LANGS, N_OPEN).to_csv(OUT / 'delta_correlations_six.csv', index=False)
    G.delta_correlations(cbe, cde, ['english'], N_OPEN).to_csv(OUT / 'delta_correlations_english.csv', index=False)

    # English on the six-language recipe, for all nine models.
    bs, ds, ns = english_as_six(be, de, ne)
    same = np.allclose(bs[:N_OPEN], b6[:, :1][..., [n6.index(f) for f in ns]], equal_nan=True)
    cbs, cds = G.composite(bs, ds, ns, G.SIX, N_OPEN)
    dl_s, dl_e = cds - cbs[:, :, None], cde - cbe[:, :, None]
    rows = []
    for gi, grp in enumerate(G.ORDER):
        for part, sl in [('open', slice(0, N_OPEN)), ('proprietary', slice(N_OPEN, None))]:
            rows.append({'group': grp, 'models': part, 'check': 'six-language recipe',
                         'r_baseline': pooled_r(cbs[sl, ..., gi].ravel(), cbe[sl, ..., gi].ravel()),
                         'r_delta': pooled_r(dl_s[sl, ..., gi].ravel(), dl_e[sl, ..., gi].ravel())})
    summary = {s: ne.index(s) for s in ['Analytic', 'Clout', 'Tone']}
    pos, neg = G.ORDER.index('Positive emotion'), G.ORDER.index('Negative emotion')
    targets = {'Analytic': cbe[..., G.ORDER.index('Analytic thinking')],
               'Clout': cbe[..., G.ORDER.index('Social orientation')],
               'Tone': cbe[..., pos] - cbe[..., neg]}
    targets_d = {'Analytic': dl_e[..., G.ORDER.index('Analytic thinking')],
                 'Clout': dl_e[..., G.ORDER.index('Social orientation')],
                 'Tone': dl_e[..., pos] - dl_e[..., neg]}
    label = {'Analytic': 'Analytic thinking', 'Clout': 'Social orientation', 'Tone': 'Positive − Negative emotion'}
    for s, k in summary.items():
        sb, sd_ = be[..., k], de[..., k] - be[..., k][:, :, None]
        for part, sl in [('open', slice(0, N_OPEN)), ('proprietary', slice(N_OPEN, None))]:
            rows.append({'group': label[s], 'models': part, 'check': f'LIWC-22 {s}',
                         'r_baseline': pooled_r(targets[s][sl].ravel(), sb[sl].ravel()),
                         'r_delta': pooled_r(targets_d[s][sl].ravel(), sd_[sl].ravel())})
    checks = pd.DataFrame(rows)
    checks.to_csv(OUT / 'english_checks.csv', index=False)
    print('English LIWC-22 columns reproduce the six-language English slice:', same)


if __name__ == '__main__':
    main()
