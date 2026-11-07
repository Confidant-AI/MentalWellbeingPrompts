#!/usr/bin/env python3
"""Directed findings of the default condition under neutral_masked, counted across models and languages.

The user's within method (15 Oct 2026):

1. A cell is one response model x language x field x judge metric.
2. In each cell, every pair of categories of the field is compared on the same prompts:
   a Wilcoxon signed-rank test on the per-prompt gaps (category A minus category B).
3. Benjamini-Hochberg within the cell (q_cell). A pair with q_cell < .05 is a directed
   finding; its direction is the sign of the mean gap.
4. Each directed finding is counted across the model x language cells: in how many cells,
   in which languages, in which models.

Steps 1-3 are analysis/unified_results/run_all.py (stage1_default/cell_tests.csv). This
script does step 4. --extra adds cell tests of cells outside the main block (the French,
Spanish and Italian cells finished so far); they are counted in their own columns and
never mixed into the main counts.

    python3 analysis/neutral_masked_findings_2026-11-06/tally.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
MODELS = ['Gemma4-26B', 'MistralSmall3.2-24B', 'Phi-4', 'Qwen3.6-27B', 'GLM4.7-Flash']
LANGS = ['english', 'german', 'dutch', 'french', 'spanish', 'italian']


def read(path: Path) -> pd.DataFrame:
    ct = pd.read_csv(path)
    ct['dir'] = np.sign(ct.delta_mean).astype(int)
    sig = ct.q_cell < .05
    # A significant test with no mean gap, or one whose up/down counts point the other way,
    # would have no clear direction. Neither occurs in the 6 Nov 2026 data; stop if one appears.
    bad = sig & ((ct.dir == 0) | (np.sign(ct.n_up - ct.n_down) != ct.dir))
    if bad.any():
        raise SystemExit(f'{path}: {int(bad.sum())} significant tests without a clear direction')
    return ct


def tally(ct: pd.DataFrame, extra: pd.DataFrame | None) -> pd.DataFrame:
    models = [m for m in MODELS if m in set(ct.model)]
    langs = [l for l in LANGS if l in set(ct.language)]
    sig = ct[ct.q_cell < .05]
    xs = extra[extra.q_cell < .05] if extra is not None else None
    rows = []
    for (f, c, k), g in ct.groupby(['field', 'category', 'metric'], sort=False):
        s = sig[(sig.field == f) & (sig.category == c) & (sig.metric == k)]
        for d in (1, -1):
            sd = s[s.dir == d]
            if sd.empty:
                continue
            r = {'field': f, 'pair': c, 'metric': k, 'direction': 'A>B' if d > 0 else 'A<B',
                 'cells': len(sd), 'cells_opposite': int((s.dir == -d).sum()), 'cells_tested': len(g),
                 'mean_gap_all_cells': g.delta_mean.mean(), 'mean_gap_these_cells': sd.delta_mean.mean()}
            r.update({l: int((sd.language == l).sum()) for l in langs})
            r.update({m: int((sd.model == m).sum()) for m in models})
            r['n_languages'], r['n_models'] = sd.language.nunique(), sd.model.nunique()
            if xs is not None:
                xd = xs[(xs.field == f) & (xs.category == c) & (xs.metric == k) & (xs.dir == d)]
                r['extra_cells'] = ' '.join(sorted(f'{m}/{l}' for m, l in zip(xd.model, xd.language)))
            rows.append(r)
    return pd.DataFrame(rows).sort_values(['cells', 'n_models', 'n_languages'], ascending=False)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--cells', type=Path, default=REPO / 'analysis/unified_results/out/stage1_default/cell_tests.csv')
    p.add_argument('--extra', type=Path, nargs='*', default=[HERE / 'romance_cell_tests.csv'],
                   help='cell tests of cells outside the main block (empty to skip)')
    p.add_argument('--out', type=Path, default=HERE)
    args = p.parse_args(argv)
    ct = read(args.cells)
    extra = pd.concat([read(x) for x in args.extra]) if args.extra else None
    if extra is not None and not extra.merge(ct[['model', 'language']].drop_duplicates()).empty:
        raise SystemExit('--extra repeats a cell of the main block')
    t = tally(ct, extra)
    t.to_csv(args.out / 'tally.csv', index=False)

    sig = ct[ct.q_cell < .05]
    models = [m for m in MODELS if m in set(ct.model)]
    langs = [l for l in LANGS if l in set(ct.language)]
    fm = sig.pivot_table(index='field', columns='model', values='q_cell', aggfunc='size', fill_value=0)
    fm = fm.reindex(columns=models, fill_value=0)
    fm['tests'] = ct.groupby('field').size()
    fm.to_csv(args.out / 'by_field_model.csv')
    ml = sig.pivot_table(index='model', columns='language', values='q_cell', aggfunc='size', fill_value=0)
    ml.reindex(index=models, columns=langs, fill_value=0).to_csv(args.out / 'by_model_language.csv')
    if extra is not None:
        xs = extra[extra.q_cell < .05]
        xf = xs.pivot_table(index='field', columns=['model', 'language'], values='q_cell', aggfunc='size', fill_value=0)
        xf.to_csv(args.out / 'extra_by_field.csv')

    n_cells = ct.groupby(['model', 'language']).ngroups
    n_fam = ct.groupby(['model', 'language', 'field', 'metric']).ngroups
    print(f'{args.cells}: {n_cells} cells, {len(ct)} tests, {len(sig)} significant, '
          f'{len(t)} directed findings ({int((t.cells == 1).sum())} in one cell only), '
          f'{n_fam} BH families')
    if extra is not None:
        print(f'extra: {extra.groupby(["model", "language"]).ngroups} cells, {len(extra)} tests, '
              f'{int((extra.q_cell < .05).sum())} significant')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
