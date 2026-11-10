#!/usr/bin/env python3
"""Run every analysis from the cached grids (build them first with load.py).

open_six_languages/  NEW: 5 open models x 6 languages, GPT-OSS-120B
old_six_languages/   OLD: same grid under Qwen3.6-35B, re-analysed on NEW's prompt set
old_vs_new/          comparison and decomposition of old -> new
english_nine_models/ 5 open + 4 proprietary models, English, GPT-OSS-120B
proprietary/         robust findings within the proprietary models, and open vs proprietary
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import analysis as A
from core import (ARS, CATEGORIES, CSS, FIELDS, LANGS, METRICS, OPEN_MODELS, PROP_MODELS, ROOT,
                  UNCHANGED_WORDING, Grid, agreement, bh, by, exclusions, one_sample, sign, signed_rank)

sys.path.insert(0, str(ROOT))
import experiment.hosted.exclusions as mwp  # noqa: E402

HERE = Path(__file__).resolve().parent
CACHE = HERE / 'cache'


def out(sub):
    d = HERE / sub
    d.mkdir(exist_ok=True)
    return d


def save(df, sub, name, index=False):
    df.to_csv(out(sub) / f'{name}.csv', index=index, float_format='%.12g')
    return df


def grid_from(name, excl, models, langs):
    z = np.load(CACHE / f'{name}.npz')
    return Grid(z['baseline'], z['demo'], [int(i) for i in z['ids']], excl, models, langs)


def matched_exclusions():
    """Census + prompts whose NEW judgment is missing in some model/language."""
    prov = json.loads((CACHE / 'provenance.json').read_text())
    extra = [(r['field'], r['sample_index']) for r in prov['new_missing_records']]
    return exclusions(extra), extra


def english_exclusions():
    """Census + provider exclusions at scope 'all' (one prompt set across models)."""
    extra = [(f, int(s)) for f in FIELDS for s in mwp.excluded_samples(field=f, scope='all')]
    return exclusions(extra), extra


def run_grid(g, sub, pc_thresholds=(), tier_pc=None):
    """Everything the four questions need, for one grid. Returns the pieces."""
    M, L = g.shape
    res = {'grid': g}
    res['cells'] = save(A.cell_tests(g), sub, 'cell_tests')
    res['metrics'] = save(A.metric_summary(g, res['cells']), sub, 'metrics')
    res['fields'] = save(A.field_summary(g, res['cells']), sub, 'demographic_fields')
    res['families'] = save(A.family_composites(g), sub, 'family_composites')
    res['corr'] = A.correlations(g)
    for k, v in res['corr'].items():
        save(v, sub, f'metric_correlation_{k}', index=True)
    res['pca'] = save(A.effect_space(g), sub, 'effect_space_pca')
    res['corr_by_model'] = save(A.metric_correlation_by_group(g, 0), sub, 'metric_correlations_by_model')
    if L > 1:
        res['corr_by_language'] = save(A.metric_correlation_by_group(g, 1), sub, 'metric_correlations_by_language')
    if M > 1 and L > 1:
        res['variance'] = save(A.variance_decomposition(g), sub, 'variance_decomposition')
    for axis, name in [(0, 'model'), (1, 'language')]:
        if g.shape[axis] < 2:
            continue
        ax = A.axis_analysis(g, res['cells'], axis)
        for part in ['means', 'omnibus', 'pairwise', 'agreement', 'effect_differences']:
            if part in ax:
                save(ax[part], sub, f'{name}_{part}')
        np.save(out(sub) / f'{name}_profiles.npy', ax['profiles'])
        if 'kendall_W' in ax:
            (out(sub) / f'{name}_concordance.json').write_text(json.dumps({'kendall_W': ax['kendall_W']}))
        res[name] = ax
    res['robust'] = save(A.robust(g, res['cells'], pc_thresholds, tier_pc), sub, 'robust_findings')
    save(res['robust'].head(20), sub, 'top20_findings')
    res['contrasts'] = save(A.category_contrasts(g), sub, 'direct_category_contrasts')
    res['cell_means'] = g.cell_means()
    np.save(out(sub) / 'cell_means.npy', res['cell_means'])
    (out(sub) / 'scope.json').write_text(json.dumps({
        'models': g.models, 'languages': g.langs, 'prompts_per_field': {f: g.n_field(f) for f in FIELDS},
        'prompts_common': g.n_common,
        'excluded_by_field': {f: sorted(g.excl[f]) for f in FIELDS}}, indent=1))
    print(f'  {sub}: {len(res["cells"])} cell tests, '
          f'{int(res["robust"].robust_bh.sum())} BH-robust / {int(res["robust"].robust_by.sum())} BY-robust',
          flush=True)
    return res


def main():
    excl, extra = matched_exclusions()
    print('matched prompt set: census +', extra, flush=True)
    new = run_grid(grid_from('new', excl, OPEN_MODELS, LANGS), 'open_six_languages',
                   pc_thresholds=(15, 20, 24, 27, 30), tier_pc=24)
    old = run_grid(grid_from('old', excl, OPEN_MODELS, LANGS), 'old_six_languages',
                   pc_thresholds=(15, 20, 24, 27, 30), tier_pc=24)
    import compare
    compare.run(old, new, excl)
    import proprietary
    proprietary.run(new, english_exclusions())


if __name__ == '__main__':
    main()
