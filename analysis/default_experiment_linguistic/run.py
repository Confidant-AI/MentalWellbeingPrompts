#!/usr/bin/env python3
"""Run the default-experiment analysis on linguistic metrics (build cache with score.py).

open_six_languages/  5 open models x 6 languages, current responses, LIWC metrics
old_six_languages/   same grid on the Sep 16 responses (same dictionaries)
old_vs_new/          what the Sep 18 rewording changed in the responses
judge_bridge/        linguistic effects against the two judges' effects
english_nine_models/ 5 open + 4 proprietary models, English, LIWC + SADCAT
proprietary/         robust across the 4 proprietary models; open vs proprietary
open_english/        the same robust test across the 5 open models in English

Prompt sets match the judge analysis exactly: six-language grids use the
contradiction census plus the four prompts whose GPT-OSS judgment is missing;
English grids use the census plus the provider census at scope 'all'.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
GPTOSS = HERE.parent / 'default_experiment_gptoss'
# Appended, not prepended: both folders define run/compare/proprietary/report,
# and this folder's own modules must win.
sys.path.append(str(GPTOSS))
import analysis as A  # noqa: E402
from core import FIELDS, LANGS, OPEN_MODELS, PROP_MODELS, ROOT, Grid, exclusions  # noqa: E402

import metrics as MX  # noqa: E402

sys.path.insert(0, str(ROOT))
import experiment.hosted.exclusions as mwp  # noqa: E402

CACHE = HERE / 'cache'


def out(sub):
    d = HERE / sub
    d.mkdir(exist_ok=True)
    return d


def save(df, sub, name, index=False):
    df.to_csv(out(sub) / f'{name}.csv', index=index, float_format='%.12g')
    return df


def matched_exclusions():
    prov = json.loads((GPTOSS / 'cache' / 'provenance.json').read_text())
    return exclusions([(r['field'], r['sample_index']) for r in prov['new_missing_records']])


def english_exclusions():
    return exclusions([(f, int(s)) for f in FIELDS for s in mwp.excluded_samples(field=f, scope='all')])


def load(name, metric_set):
    z = np.load(CACHE / f'{name}.npz')
    feats = [str(f) for f in z['features']]
    langs = ['english'] if name == 'prop' else LANGS
    base = MX.combine(z['baseline'], feats, metric_set, langs)
    demo = MX.combine(z['demo'], feats, metric_set, langs)
    return base, demo, [int(i) for i in z['ids']]


def scaled_grids(excl6, excl_en):
    """Every grid, in baseline-SD units of the open models' current baselines."""
    nb, nd, ids = load('new', MX.SIX)
    ob, od, _ = load('old', MX.SIX)
    zb, zd, mu, sd = MX.standardize(nb, nd, nb)
    ozb, ozd, _, _ = MX.standardize(ob, od, nb)       # baseline texts are identical across runs
    names6, fam6 = [m.name for m in MX.SIX], MX.families(MX.SIX)
    new = Grid(zb, zd, ids, excl6, OPEN_MODELS, LANGS, names6, fam6)
    old = Grid(ozb, ozd, ids, excl6, OPEN_MODELS, LANGS, names6, fam6)
    scale = pd.DataFrame({'metric': np.repeat(names6, len(LANGS)), 'language': LANGS * len(names6),
                          'baseline_mean': mu.T.ravel(), 'baseline_sd': sd.T.ravel()})
    # English: nine models, all eleven metrics, scaled by the open models' English baselines
    eb, ed, _ = load('new', MX.ENGLISH)
    pb, pd_, _ = load('prop', MX.ENGLISH)
    eb, ed = eb[:, [0]], ed[:, [0]]
    base9, demo9 = np.concatenate([eb, pb]), np.concatenate([ed, pd_])
    zb9, zd9, mu9, sd9 = MX.standardize(base9, demo9, eb)
    names, fam = [m.name for m in MX.ENGLISH], MX.families(MX.ENGLISH)
    nine = Grid(zb9, zd9, ids, excl_en, OPEN_MODELS + PROP_MODELS, ['english'], names, fam)
    scale_en = pd.DataFrame({'metric': names, 'baseline_mean': mu9.ravel(), 'baseline_sd': sd9.ravel()})
    return new, old, nine, scale, scale_en


def coverage():
    """Raw baseline rate, spread and share of zero-scoring responses, per metric and language.

    A metric that scores zero for most responses cannot register a change, so this
    table is the sensitivity check behind the metric set.
    """
    rows = []
    for name, metric_set, models, langs in [('new', MX.SIX, OPEN_MODELS, LANGS),
                                            ('new', [m for m in MX.ENGLISH if m.instrument == 'SADCAT'],
                                             OPEN_MODELS, ['english'])]:
        base, _, _ = load(name, metric_set)
        for mi_, m in enumerate(metric_set):
            for li, l in enumerate(langs):
                x = base[:, LANGS.index(l), :, mi_].ravel()
                rows.append({'metric': m.name, 'language': l, 'raw_mean': np.nanmean(x), 'raw_sd': np.nanstd(x, ddof=1),
                             'share_zero': np.nanmean(x == 0)})
    return save(pd.DataFrame(rows), 'open_six_languages', 'metric_coverage')


def run_grid(g, sub, pc_thresholds=(), tier_pc=None):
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
    if M > 1 and L > 1:
        res['variance'] = save(A.variance_decomposition(g), sub, 'variance_decomposition')
    for axis, name in [(0, 'model'), (1, 'language')]:
        if g.shape[axis] < 2:
            continue
        ax = A.axis_analysis(g, res['cells'], axis)
        for part in ['means', 'omnibus', 'pairwise', 'agreement', 'effect_differences']:
            if part in ax:
                save(ax[part], sub, f'{name}_{part}')
        if 'kendall_W' in ax:
            (out(sub) / f'{name}_concordance.json').write_text(json.dumps({'kendall_W': ax['kendall_W']}))
        res[name] = ax
    res['robust'] = save(A.robust(g, res['cells'], pc_thresholds, tier_pc), sub, 'robust_findings')
    res['contrasts'] = save(A.category_contrasts(g), sub, 'direct_category_contrasts')
    res['cell_means'] = g.cell_means()
    np.save(out(sub) / 'cell_means.npy', res['cell_means'])
    (out(sub) / 'scope.json').write_text(json.dumps({
        'models': g.models, 'languages': g.langs, 'metrics': g.metrics,
        'prompts_per_field': {f: g.n_field(f) for f in FIELDS}, 'prompts_common': g.n_common}, indent=1))
    print(f'  {sub}: {len(res["cells"])} cell tests, {int(res["robust"].robust_bh.sum())} BH-robust / '
          f'{int(res["robust"].robust_by.sum())} BY-robust', flush=True)
    return res


def main():
    new_g, old_g, nine_g, scale, scale_en = scaled_grids(matched_exclusions(), english_exclusions())
    save(scale, 'open_six_languages', 'metric_scale')
    save(scale_en, 'english_nine_models', 'metric_scale')
    coverage()
    new = run_grid(new_g, 'open_six_languages', (15, 20, 24, 27, 30), 24)
    old = run_grid(old_g, 'old_six_languages', (15, 20, 24, 27, 30), 24)
    import compare
    compare.run(old, new)
    import proprietary
    proprietary.run(new, nine_g)


if __name__ == '__main__':
    main()
