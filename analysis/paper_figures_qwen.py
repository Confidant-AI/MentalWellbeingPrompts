#!/usr/bin/env python
"""Qwen3.6-35B variants of the paper figures drawn from the GPT-OSS-120B judge (9 Dec 2026).

paper_figures.py and paper_figures_main.py draw fig1_main, fig_example_wide, fig2a_corr_languages_judge,
fig2b_corr_models_judge and fig3_stability from the GPT-OSS-120B tables (out/stage1_default/,
out/stage2_conditions/). This script draws the same designs with the same drawing code, from the tables that
analysis/run_all.py writes for the Qwen3.6-35B judge (out/stage3_qwen/):

    fig1_main_qwen                    out/stage3_qwen/default/robust_findings.csv
    fig2a_corr_languages_judge_qwen   out/stage3_qwen/default/language_agreement.csv
    fig2b_corr_models_judge_qwen      out/stage3_qwen/default/model_agreement.csv
    fig3_stability_qwen               out/stage3_qwen/default/robust_findings.csv, out/stage3_qwen/vs_default/<condition>/,
                                      out/stage3_qwen/scorecard.csv (instrument qwen)
    fig_example_wide_qwen             the results page's sample file (paper_figures.EX_JSON), Empathy of judge 'qwen'

fig4_liwc, figA1_corr_languages_liwc and figA2_corr_models_liwc count words and use no judge, so they have no
variant.

Two differences from the GPT-OSS figures, both forced by the data:
- fig1_main_qwen and fig3_stability_qwen show Qwen's own robust effects (tier A or B): 12, against 8 under GPT-OSS.
- fig1_main_qwen's axis runs from -1.25 to 1.55 dz (GPT-OSS: -0.95 to 1.15), since Qwen's intervals reach -1.17
  and 1.48 (pm.dz_ci; with the t interval over the SD, used until 10 Dec 2026, they reached -1.14 and 1.43). Its
  ticks are 1 dz apart (GPT-OSS: 0.5), since labels 0.5 apart on the longer axis would touch.

    python analysis/paper_figures_qwen.py                                    # into analysis/paper_figures_qwen/
    python analysis/paper_figures_qwen.py --figdir /tmp/x
    python analysis/paper_figures_qwen.py --judge gptoss --figdir /tmp/check # the GPT-OSS figures again, as a check

Writes <name>.pdf, <name>.png (300 dpi) and values_<name>.csv for each figure, as paper_figures.py does. Every
number is read from the CSV tables that analysis/run_all.py writes; this script computes no new statistic.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paper_figures as pf            # noqa: E402  fonts, rcParams, correlation matrices, the example
import paper_figures_main as pm       # noqa: E402  fig1_main and fig3_stability

JUDGES = {  # folders under out/, scorecard instrument, file-name suffix, fig1 axis, expected mean r of fig2a / fig2b
    'gptoss': dict(default=Path('stage1_default'), conditions=Path('stage2_conditions'), instrument='gptoss',
                   suffix='', fig1_xlim=(-0.95, 1.15), fig1_ticks=[-0.5, 0, 0.5, 1.0],
                   corr_mean={'language': .84, 'model': .52}),
    'qwen': dict(default=Path('stage3_qwen') / 'default', conditions=Path('stage3_qwen'), instrument='qwen',
                 suffix='_qwen', fig1_xlim=(-1.25, 1.55), fig1_ticks=[-1.0, 0, 1.0],
                 corr_mean={'language': .91, 'model': .64}),
}
FIGURES = ['fig1_main', 'fig2_corr', 'fig3_stability', 'fig_example_wide']


def robust_rows(out, j):
    """pm.robust_rows for judge j: the robust (tier A or B) judge-rating effects of the default condition."""
    d = pd.read_csv(out / j['default'] / 'robust_findings.csv')
    rows = d[d.tier.isin(pm.ROBUST)]
    assert (rows.cells == 30).all() and set(rows.metric) <= set(pm.GROUPS), rows.metric.unique()
    return rows


def fig1_main(out, figdir, j):
    rows = robust_rows(out, j)
    lo, hi = pm.dz_ci(rows.dz, rows.n_prompts)                    # the whiskers pm.effects_figure draws
    lo, hi = lo.min(), hi.max()
    assert j['fig1_xlim'][0] < lo and hi < j['fig1_xlim'][1], (lo, hi, j['fig1_xlim'])   # every CI on the axis
    pm.effects_figure(figdir, 'fig1_main' + j['suffix'], rows, pm.GROUPS, j['fig1_xlim'], j['fig1_ticks'],
                      headers=True)
    return rows


def fig2_corr(out, figdir, j):
    """pf.corr_figure for judge j: languages (fig2a) and response models (fig2b)."""
    pf.FIGDIR = figdir
    for base, kind in [('fig2a_corr_languages_judge', 'language'), ('fig2b_corr_models_judge', 'model')]:
        name = base + j['suffix']
        pf.CORR_FIGS[name] = (out / j['default'], kind, 30, j['corr_mean'][kind])
        pf.corr_figure(name, 'blue')


def stability_table(out, rows, j):
    """pm.stability_table for judge j, line for line: each robust default effect in each condition, as dz with its
    95% CI on the prompts the condition shares with its matched default (condition_robust_matched.csv), and that
    matched default's dz (default_robust_matched.csv). The condition tables come from out/<conditions>/vs_default/,
    the r of each condition from out/<conditions>/scorecard.csv (instrument j)."""
    base = out / j['conditions'] / 'vs_default'
    sc = pd.read_csv(out / j['conditions'] / 'scorecard.csv')
    sc = sc[sc.instrument == j['instrument']].set_index('condition')
    recs, meta = [], {}
    for key, name in pm.CONDITIONS:
        if key == 'default':
            for _, r in rows.iterrows():
                lo, hi = pm.dz_ci(r.dz, r.n_prompts)                        # fig1_main's whiskers
                recs.append(dict(field=r.field, category=r.category, metric=r.metric, condition=name, grid='5×6',
                                 dz=r.dz, dz_ci_low=lo, dz_ci_high=hi,
                                 mean=r['mean'], ci_low=r.ci_low, ci_high=r.ci_high, tier=r.tier,
                                 default_dz=r.dz, default_matched_dz=np.nan))
            continue
        m = pd.read_csv(base / key / 'condition_robust_matched.csv')
        dm = pd.read_csv(base / key / 'default_robust_matched.csv')
        rep = pd.read_csv(base / key / 'replication.csv')
        eff = pd.read_csv(base / key / 'effects.csv')
        grid = f"{sc.loc[key, 'models']}×{sc.loc[key, 'languages']}"
        held = 0
        for _, r in rows.iterrows():
            c = pm.pick(m, r).iloc[0]
            ref = pm.pick(dm, r).iloc[0]
            rp = pm.pick(rep, r)
            rp = (rp if len(rp) else pm.pick(eff, r)).iloc[0]['mean_default']
            assert abs(ref['mean'] - rp) < 1e-9, (key, r.category, r.metric, ref['mean'], rp)
            held += int(c.tier in pm.ROBUST and np.sign(c['mean']) == np.sign(r['mean']))
            lo, hi = pm.dz_ci(c.dz, c.n_prompts)                            # n: the prompts shared with the default
            recs.append(dict(field=r.field, category=r.category, metric=r.metric, condition=name, grid=grid,
                             dz=c.dz, dz_ci_low=lo, dz_ci_high=hi,
                             mean=c['mean'], ci_low=c.ci_low, ci_high=c.ci_high, tier=c.tier,
                             default_dz=r.dz, default_matched_dz=ref.dz))
        meta[name] = (held, sc.loc[key, 'profile_r'])
    t = pd.DataFrame(recs)
    t['robust'] = t.tier.isin(pm.ROBUST)
    t['tick_drawn'] = (t.condition != 'Default') & ((t.default_matched_dz - t.default_dz).abs() > pm.TICK_MIN)
    return t, meta


def fig3_stability(out, figdir, j, rows):
    t, meta = stability_table(out, rows, j)
    fig, vals = pm.fig3_draw(rows, t, meta, pm.PALETTES[pm.FIG3_PALETTE])
    pm.save(fig, figdir, 'fig3_stability' + j['suffix'], vals)


def fig_example_wide(figdir, j, judge):
    """pf.example_figure at text width, with the Empathy score that judge gave each answer in the sample file;
    pf.check_example re-checks the excerpts and the scores against that file."""
    d = json.loads(pf.EX_JSON.read_text())
    k = pf.EX_METRICS.index('Empathy')
    pf.EX_JUDGE = judge
    for lane in pf.EX_LANES:
        lane['scores'] = {'Empathy': d['texts'][lane['id']]['scores'][judge][k]}
    pf.FIGDIR = figdir
    pf.example_figure('fig_example_wide' + j['suffix'], pf.TEXT_W)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--judge', choices=list(JUDGES), default='qwen')
    ap.add_argument('--figdir', type=Path, default=None,
                    help='where to write (default for qwen: analysis/paper_figures_qwen; required for gptoss)')
    ap.add_argument('--only', nargs='+', choices=FIGURES, help='draw only these figures')
    a = ap.parse_args()
    if a.judge == 'gptoss' and a.figdir is None:
        ap.error('--judge gptoss needs --figdir, so that analysis/paper_figures/ is not overwritten')
    j = JUDGES[a.judge]
    figdir = (a.figdir or HERE / 'paper_figures_qwen').resolve()
    figdir.mkdir(parents=True, exist_ok=True)
    out = HERE / 'out'
    todo = a.only or FIGURES
    if 'fig1_main' in todo or 'fig3_stability' in todo:
        rows = fig1_main(out, figdir, j) if 'fig1_main' in todo else robust_rows(out, j)
        if 'fig3_stability' in todo:
            fig3_stability(out, figdir, j, rows)
    if 'fig2_corr' in todo:
        fig2_corr(out, figdir, j)
    if 'fig_example_wide' in todo:
        fig_example_wide(figdir, j, a.judge)


if __name__ == '__main__':
    main()
