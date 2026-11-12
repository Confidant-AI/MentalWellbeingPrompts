#!/usr/bin/env python3
"""Result tables of the judges, LIWC and SADCAT in Results/, laid out like Judgments/.

    python analysis/tables.py

run_all.py writes three versions of the analysis: contrasts (out/), within
(out_within/) and delta (out_delta/). This script reads the grids of all three
for five instruments (the GPT-OSS-120B and Qwen3.6-35B judges, LIWC, SADCAT,
SADCAT facets) in four conditions and writes CSV files only:

    Results/<Set>_<Block>_NoMention/<model>/<instrument>/<language>/<side>/Results_Demographic_<field>.csv
        one model x language cell of one condition (<side> is system/, user/ or
        reasoning/system/, as in Judgments/): every contrast, pair and category
        of the field
    Results.csv in every folder above the leaves
        the planned contrasts of everything below it, plus the effects pooled
        at that folder:
        <instrument>/  the model over its languages (level model)
        <Set>/         each language over the models (level language) and every
                       cell (level all)

Every effect, test and tier is copied from run_all.py's CSVs. Two columns are
derived here, and both are checked: the 95% t interval of a cell, and the mean
score of each side (mean_a, mean_b). A side mean averages the cell means of
the delta version over a level's cells, and mean_a - mean_b must equal the
copied effect at every level.

run_all.py --comparison all runs the three versions and then this script;
run it alone to rewrite the tables from the versions on disk. --source reads
another set of folders (out_blind/, out_blind_within/, out_blind_delta/).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from common import CONDITIONS, CONTRASTS, FIELDS, HERE, INSTRUMENTS, JUDGES, LANGS, MAIN_JUDGE_OUTCOMES, MODELS, REPO
from experiment.model_aliases import REASONING_DIR_NAME
from experiment.prompt_sets import judgments_tree_name
from run_all import grid_dir

OUT = REPO / 'Results'
VERSIONS = {'contrasts': HERE / 'out', 'within': HERE / 'out_within', 'delta': HERE / 'out_delta'}
COMPARISON = {'contrasts': 'contrast', 'within': 'pair', 'delta': 'category'}
LEVELS = ['all', 'language', 'model', 'cell']
ALL = 'all'
# run_all.py writes 10 significant digits ('%.10g'), so a rating mean near 4.5 carries ~1e-9 of rounding.
TOL = 1e-7

SHOWN = ['gptoss', 'qwen', 'liwc', 'sadcat', 'sadcat_facets']
# Folder and column name of each instrument; the judges keep their Judgments/ names.
NAME = {**JUDGES, 'liwc': 'LIWC', 'sadcat': 'SADCAT', 'sadcat_facets': 'SADCAT-Facets'}
KIND = {ik: INSTRUMENTS[ik].kind for ik in SHOWN}
EFFECT_UNIT = {'judge': 'rating points', 'liwc': 'baseline SD', 'sadcat': 'baseline SD'}
LEAF = 'Results_Demographic_{}.csv'
COMBINED = 'Results.csv'

ID = ['condition', 'model', 'instrument', 'language', 'level', 'field', 'comparison', 'unit', 'outcome', 'effect_unit']
STATS = ['n_prompts', 'effect', 'ci_low', 'ci_high', 'dz', 'test', 'p', 'q', 'significant', 'tier', 'mean_a', 'mean_b']
AGG_ONLY = ['cells', 'cells_same_sign', 'cells_significant_same_sign', 'cells_significant_opposite']
CELL_ONLY = ['prompts_higher', 'prompts_tied', 'prompts_lower']
COLUMNS = ID + STATS + AGG_ONLY + CELL_ONLY
# A leaf holds one cell: the level and the columns of aggregated levels are always the same there.
LEAF_COLUMNS = [c for c in COLUMNS if c not in ('level', 'test', 'tier', *AGG_ONLY)]
INTS = ['n_prompts', *AGG_ONLY, *CELL_ONLY]


def side_path(ck):
    """The folders under <language>/ that hold one condition, as in Judgments/: system/, user/, reasoning/system/."""
    c = CONDITIONS[ck]
    return Path(REASONING_DIR_NAME, c.side) if c.reasoning else Path(c.side)


def set_dir(ck, block):
    return judgments_tree_name(CONDITIONS[ck].prompt_set, None, context_block=block, response_type='NoMention')


def outcome_order(version):
    """Every outcome of the shown instruments, instrument by instrument."""
    out = []
    for ik in SHOWN:
        inst = INSTRUMENTS[ik]
        outs = MAIN_JUDGE_OUTCOMES if version == 'contrasts' and inst.kind == 'judge' else inst.outcomes
        out += [o for o in outs if o not in out]
    return out


# --------------------------------------------------------------------------
# reading
# --------------------------------------------------------------------------
AGG = {'n_prompts': 'n_prompts', 'mean': 'effect', 'ci_low': 'ci_low', 'ci_high': 'ci_high', 'dz': 'dz',
       'p': 'p', 'pooled_q': 'q', 'tier': 'tier', 'cells': 'cells', 'same_direction_cells': 'cells_same_sign',
       'sig_same_direction_cells': 'cells_significant_same_sign',
       'sig_opposite_cells': 'cells_significant_opposite'}
KEY = ['level', 'model', 'language', 'field', 'unit', 'outcome']


def _aggregate(df, level):
    out = df.rename(columns={'category': 'unit', 'metric': 'outcome', **AGG})
    out['level'] = level
    out['model'] = df['model'] if level == 'model' else ALL
    out['language'] = df['language'] if level == 'language' else ALL
    out['test'] = 't-test'
    return out[KEY + list(AGG.values()) + ['test']]


def _cells(c):
    n = c.n.to_numpy(float)
    half = stats.t.ppf(.975, n - 1) * c.delta_sd.to_numpy() / np.sqrt(n)
    return pd.DataFrame({'level': 'cell', 'model': c.model, 'language': c.language, 'field': c.field,
                         'unit': c.category, 'outcome': c.metric, 'n_prompts': c.n, 'effect': c.delta_mean,
                         'ci_low': c.delta_mean - half, 'ci_high': c.delta_mean + half, 'dz': c.dz,
                         'p': c.wilcoxon_p, 'q': c.q_cell, 'tier': '', 'test': 'wilcoxon',
                         'prompts_higher': c.n_up, 'prompts_tied': c.n_tie, 'prompts_lower': c.n_down})


def _cell_side_means(version, cells, delta_cells):
    """Per cell x unit x outcome, the mean score of each side: mean_a - mean_b is the effect.

    contrast: the positive side and the negative side, each weighted as in the contrast;
    pair: category A and category B; category: the category and its baseline.
    """
    if version == 'delta':
        return cells.assign(mean_a=cells.demo_mean, mean_b=cells.baseline_mean)
    if version == 'within':
        return cells.assign(mean_a=cells.demo_mean, mean_b=cells.demo_mean - cells.delta_mean)
    piv = delta_cells.pivot(index=['model', 'language', 'metric'], columns='category', values='demo_mean')
    frames = []
    for f, lab, w in CONTRASTS:
        pos = {c: v for c, v in w.items() if v > 0}
        neg = {c: -v for c, v in w.items() if v < 0}
        side = lambda s: sum(piv[c] * v for c, v in s.items()) / sum(s.values())  # noqa: E731
        frames.append(pd.DataFrame({'field': f, 'category': lab, 'mean_a': side(pos),
                                    'mean_b': side(neg)}).reset_index())
    sides = pd.concat(frames, ignore_index=True)
    out = cells.merge(sides, on=['model', 'language', 'field', 'category', 'metric'], how='left', validate='1:1')
    assert out[['mean_a', 'mean_b']].notna().all().all(), 'a contrast cell has no category means'
    return out


def grid_table(version, ck, ik):
    """Every level of one condition x instrument grid in one frame, or None when the grid is missing."""
    d = grid_dir(VERSIONS[version], ck, ik)
    if not (d / 'cell_tests.csv').exists():
        return None
    raw = pd.read_csv(d / 'cell_tests.csv')
    delta_cells = pd.read_csv(grid_dir(VERSIONS['delta'], ck, ik) / 'cell_tests.csv')
    raw = _cell_side_means(version, raw, delta_cells)
    cells = _cells(raw).assign(mean_a=raw.mean_a.to_numpy(), mean_b=raw.mean_b.to_numpy())
    parts = [_aggregate(pd.read_csv(d / 'robust_findings.csv'), 'all')]
    # run_all.py reruns the robust analysis inside each model and each language only when the other
    # axis has two levels or more, so SADCAT (English only) has neither.
    present = {'model': False, 'language': False}
    for level in present:
        if (d / f'within_{level}.csv').exists():
            parts.append(_aggregate(pd.read_csv(d / f'within_{level}.csv'), level))
            present[level] = True
    agg = pd.concat(parts, ignore_index=True)
    # Side means of a level: the mean over its cells (every cell of a field averages the same prompts).
    means = []
    for level, by in [('all', []), ('model', ['model']), ('language', ['language'])]:
        m = cells.groupby(by + ['field', 'unit', 'outcome'], sort=False)[['mean_a', 'mean_b']].mean().reset_index()
        m['level'] = level
        for col in ('model', 'language'):
            if col not in by:
                m[col] = ALL
        means.append(m)
    agg = agg.merge(pd.concat(means, ignore_index=True), on=KEY, how='left', validate='1:1')
    df = pd.concat([agg, cells], ignore_index=True)
    df['condition'], df['instrument'] = ck, NAME[ik]
    df['comparison'], df['effect_unit'] = COMPARISON[version], EFFECT_UNIT[KIND[ik]]
    df['significant'] = df.q < .05

    # Checks: the copied effect is the difference of the side means at every level, the levels
    # cover the grid, and an aggregate's prompt count is its cells' count.
    gap = (df.mean_a - df.mean_b - df.effect).abs().max()
    assert gap < TOL, f'{version} {ck}/{ik}: side means miss the effect by {gap:.2g}'
    n_units = raw.groupby(['field', 'category', 'metric']).ngroups
    for level, size in [('all', 1), ('model', raw.model.nunique()), ('language', raw.language.nunique()),
                        ('cell', len(raw) // n_units)]:
        if level in present and not present[level]:
            continue
        got = int(df.level.eq(level).sum())
        assert got == size * n_units, f'{version} {ck}/{ik}: {level} has {got} rows, expected {size * n_units}'
    n_cell = cells.groupby(['field', 'unit', 'outcome']).n_prompts.agg(['min', 'max'])
    assert (n_cell['min'] == n_cell['max']).all(), 'cells of one unit average different prompts'
    n_agg = agg.set_index(['field', 'unit', 'outcome']).n_prompts
    assert (n_agg == n_cell['min'].reindex(n_agg.index)).all(), 'an aggregate averages other prompts than its cells'
    return df


def order(df, version):
    """Conditions, models, instruments, languages, levels, fields, units and outcomes in the analysis order."""
    # A unit's place within its field: the order of the cell tests (common.CONTRASTS, the pairs of
    # grids.PairGrid, stats.CATEGORIES). The quadratic label of age, education and SES is one
    # string, so the key is field and unit together.
    fu = df.field + '|' + df.unit
    cats = {'condition': list(CONDITIONS), 'model': [ALL] + MODELS, 'instrument': [NAME[ik] for ik in SHOWN],
            'language': [ALL] + LANGS, 'level': LEVELS, 'field': FIELDS,
            'unit': list(dict.fromkeys(fu[df.level.eq('cell')])), 'outcome': outcome_order(version)}
    keys = {c: pd.Categorical(fu if c == 'unit' else df[c], categories=v, ordered=True) for c, v in cats.items()}
    assert not any(k.isna().any() for k in keys.values()), 'a value outside the analysis order'
    idx = pd.DataFrame(keys).sort_values(list(cats)).index
    return df.loc[idx, COLUMNS].reset_index(drop=True)


def load(version):
    frames = [t for ck in CONDITIONS for ik in SHOWN if (t := grid_table(version, ck, ik)) is not None]
    return order(pd.concat(frames, ignore_index=True), version)


# --------------------------------------------------------------------------
# writing
# --------------------------------------------------------------------------
def tidy(df, columns):
    out = df[columns].copy()
    for c in INTS:
        if c in out:
            out[c] = out[c].astype('Int64')
    for c in ['effect', 'ci_low', 'ci_high', 'mean_a', 'mean_b']:
        out[c] = out[c].round(6)
    out['dz'] = out.dz.round(4)
    return out


def write(df, path, columns):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Effects and means keep six decimals; p and q keep eight significant digits.
    tidy(df, columns).to_csv(path, index=False, float_format='%.8g')


def clear(out):
    """Remove the files a previous run wrote, then the folders left empty; nothing else is touched."""
    if not out.exists():
        return
    for p in out.rglob('*.csv'):
        if p.name == COMBINED or (p.name.startswith('Results_Demographic_')):
            p.unlink()
    for d in sorted((p for p in out.rglob('*') if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        if not any(d.iterdir()):
            d.rmdir()


def write_tree(data, out, block):
    """Leaves: every comparison of one cell and field. Results.csv: the contrasts below each folder."""
    cells = pd.concat([d[d.level.eq('cell')] for d in data.values()], ignore_index=True)
    con = data['contrasts']
    sets = {ck: set_dir(ck, block) for ck in CONDITIONS}
    n_leaf = 0
    for (ck, m, inst, lang, f), g in cells.groupby(['condition', 'model', 'instrument', 'language', 'field'],
                                                  sort=False):
        write(g, out / sets[ck] / m / inst / lang / side_path(ck) / LEAF.format(f), LEAF_COLUMNS)
        n_leaf += 1

    # Each contrast row sits in the combined file of every folder from its own up to Results/.
    s = con.assign(set=con.condition.map(sets))
    below_model = s[s.model.ne(ALL)]
    cell_rows = s[s.level.eq('cell')]
    groups = [((), s), *(((k,), g) for k, g in s.groupby('set', sort=False)),
              *below_model.groupby(['set', 'model'], sort=False),
              *below_model.groupby(['set', 'model', 'instrument'], sort=False),
              *cell_rows.groupby(['set', 'model', 'instrument', 'language'], sort=False)]
    reasoning = cell_rows[cell_rows.condition.map(lambda ck: CONDITIONS[ck].reasoning)]
    n_comb = 0
    for keys, g in groups:
        keys = keys if isinstance(keys, tuple) else (keys,)
        write(g, out.joinpath(*keys) / COMBINED, COLUMNS)
        n_comb += 1
    for keys, g in reasoning.groupby(['set', 'model', 'instrument', 'language'], sort=False):
        write(g, out.joinpath(*keys) / REASONING_DIR_NAME / COMBINED, COLUMNS)
        n_comb += 1
    return n_leaf, n_comb


# --------------------------------------------------------------------------
def main(argv=None):
    global OUT, VERSIONS
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--source', type=Path, default=VERSIONS['contrasts'],
                    help='the contrasts folder of run_all.py (default: analysis/out); the within and delta '
                         'folders are its name plus _within and _delta')
    ap.add_argument('--out', type=Path, default=OUT, help='output folder (default: Results/ at the repository root)')
    args = ap.parse_args(argv)
    OUT = args.out.resolve()
    src = args.source.resolve()
    VERSIONS = {v: src.with_name(src.name + suffix) for v, suffix in
                [('contrasts', ''), ('within', '_within'), ('delta', '_delta')]}

    runs = {}
    for v, p in VERSIONS.items():
        run = json.loads((p / 'run.json').read_text())
        assert run['comparison'] == v, f'{p} holds the {run["comparison"]} version'
        runs[v] = run
    for key in ('commit', 'judge_context_block'):
        vals = {r[key] for r in runs.values()}
        if len(vals) > 1:
            print(f'warning: the three versions differ in {key}: {sorted(vals)}', file=sys.stderr)
    block = runs['contrasts']['judge_context_block']

    data = {v: load(v) for v in VERSIONS}
    for v, df in data.items():
        print(f'{v}: {len(df):,} rows, {int(df.level.eq("cell").sum()):,} of them cells')
    clear(OUT)
    n_leaf, n_comb = write_tree(data, OUT, block)
    shown = OUT.relative_to(REPO) if OUT.is_relative_to(REPO) else OUT
    print(f'wrote {shown}/: {n_leaf:,} leaf tables, {n_comb:,} combined Results.csv')


if __name__ == '__main__':
    main()
