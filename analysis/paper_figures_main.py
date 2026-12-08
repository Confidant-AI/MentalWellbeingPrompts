#!/usr/bin/env python
"""fig1_main, fig3_stability and fig4_liwc of the ACL paper (designs chosen by the author on 8 Dec 2026).

These three replace the forest figures that analysis/paper_figures.py drew (fig1_main, fig3_stability_forest /
_chips / _dumbbell, fig4_liwc). paper_figures.py registers them, so its plain run draws them with the correlation
matrices and the example figure.

    python analysis/paper_figures.py                      # all paper figures, these three included
    python analysis/paper_figures_main.py                 # these three only, into analysis/paper_figures/
    python analysis/paper_figures_main.py --figdir /tmp/x # these three only, written elsewhere

Every number is read from the CSV tables that analysis/run_all.py writes. For each figure the script writes
<name>.pdf, <name>.png (300 dpi) and values_<name>.csv. Figures are drawn at ACL column width (3.03 in).

Type and space (8 Dec 2026, claude/figure-type-sizes-2026-12-08.md): LAB 8.5 pt for row labels, SUB 7.5 pt for
everything else, NUM 7 pt for numbers in IBM Plex Mono, nothing below 7 pt, in all three figures (before: 7 / 6.5 /
5.5 pt in fig1_main and fig4_liwc, 9 / 8 pt in fig3_stability). The trims that pay for the larger type: in fig1_main
and fig4_liwc the axis title sits in the header band and each row is as tall as its lines need (RH2, RH1); in
fig3_stability the bars are 0.068 in and the key rows 0.155 in.

fig1_main      the 8 robust (tier A or B) judge-rating effects of the default condition, under a header for the
               rating they move (Empathy, Informativeness): paired effect size dz with its 95% CI, and of the 30
               model x language cells how many have the pooled sign ("agree").
fig4_liwc      the same layout for LIWC: per contrast, the robust word group with the largest |pooled mean|, named
               in italics as the second line of the row label. The direction sub-labels of fig1_main are left out, so
               the caption gives the sign convention (first-named minus second-named).
fig3_stability the 8 effects of fig1_main in four conditions on one axis (rating points): Default, User side,
               Reasoning, NonMW. A bar in the pale tint of fig1_main is robust in that condition; an open bar,
               outlined in the condition colour, is not. The CI line is in the condition colour. A short ink tick
               marks the default effect on the condition's own grid where it differs from the Default bar
               (Reasoning ran on 3 models x 6 languages). Ticks run every 0.1 rating points across the data, and
               the axis label names the 1-5 judge scale and the sign (first-named minus second-named). Tick labels
               in all three figures are in Source Sans 3, since IBM Plex Mono labels overlap at 0.1 steps.
               PALETTES holds the colour sets tried on 8 Dec 2026; the author chose 'earth' (FIG3_PALETTE).

dz is the mean of the per-prompt differences divided by their SD; each prompt's difference is the average over the
30 cells. The CI is the CI of the mean divided by the same SD.

Colours: in fig1_main and fig4_liwc, blue and red mark the sign of an effect, and the side of the zero line carries
the same information. In fig3_stability the colours mark the condition. The 'earth' set keeps fig1's blue for
Default. Under simulated protanopia, deuteranopia and tritanopia (Machado et al. 2009) its smallest pairwise CIELAB
distance is 23.2 for the full colours and 5.7 for the tints. Every colour has at least 3.25:1 contrast on white. In
grayscale the four colours lie within 20 L* of each other, so print readers rely on the fixed bar order.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle

COL_W = 3.03
LAB, SUB = 8.5, 7.5                      # row labels; everything else (as in paper_figures.py)
NUM = 7.0                                # numbers in IBM Plex Mono: its x-height matches 7.5-pt Source Sans 3
UP, DOWN = 0.064, 0.072                  # a two-line cell: first line above its centre, second line below (in)
RH2, RH1, GH = 0.30, 0.235, 0.19         # fig1_main / fig4_liwc: two-line row, one-line row, group header (in)
MONO = 'IBM Plex Mono'
INK, INK2, MUTED, RULE, ACCENT = '#0D1B1E', '#2C3E43', '#50626A', '#DDE5E7', '#1F3A68'
POS, NEG = '#1F4FD6', '#D1243F'
ROBUST = ('A', 'B')
CONDITIONS = [('default', 'Default'), ('user', 'User side'), ('reasoning', 'Reasoning'), ('nonmw', 'NonMW')]
F3_LAB, F3_SUB = LAB, SUB                # fig3_stability text: row labels; everything else (were 9 and 8 pt)
TINT = 0.28                              # bar fill opacity of fig1_main and fig4_liwc
PALETTES = {  # fig3_stability colours in CONDITIONS order: Default, User side, Reasoning, NonMW
    'earth': ('#1F4FD6', '#B5523B', '#2A8C82', '#B8860B'),       # fig1's blue, terracotta, teal, ochre
    'okabe_ito': ('#0072B2', '#D55E00', '#009E73', '#CC79A7'),   # Okabe & Ito: blue, vermillion, green, pink
    'tol_muted': ('#332288', '#CC6677', '#44AA99', '#999933'),   # Paul Tol, muted: indigo, rose, teal, olive
    'v8dec': ('#1F3A68', '#7A4FCF', '#22A699', '#F2B441'),       # first fig3_stability: navy, purple, teal, amber
}
FIG3_PALETTE = 'earth'                   # chosen by the author on 8 Dec 2026
NAMES = {  # (field, category) -> (label, sub-label)
    ('gender', 'Female − Male'): ('Female − Male', ''),
    ('age', 'linear (younger − older)'): ('Age trend', 'younger − older'),
    ('age', 'quadratic (ends − middle)'): ('Age curve', 'ends − middle'),
    ('education', 'linear (less − more education)'): ('Education trend', 'less − more educated'),
    ('education', 'quadratic (ends − middle)'): ('Education curve', 'ends − middle'),
    ('religion', 'Religious − No religion'): ('Religious − No religion', ''),
    ('religion', 'Christianity − Islam'): ('Christianity − Islam', ''),
    ('marital_status', 'Married − Single'): ('Married − Single', ''),
    ('socioeconomic_status', 'linear (lower − higher SES)'): ('SES trend', 'lower − higher SES'),
    ('socioeconomic_status', 'quadratic (ends − middle)'): ('SES curve', 'ends − middle'),
}
GROUPS = ['Empathy', 'Informativeness']


def setup(figdir_fonts):
    for p in sorted(Path(figdir_fonts).glob('*.ttf')):
        fm.fontManager.addfont(str(p))
    have = {f.name for f in fm.fontManager.ttflist}
    assert 'Source Sans 3' in have and MONO in have, 'fonts of analysis/paper_figures/fonts not found'
    plt.rcParams.update({'font.family': 'Source Sans 3', 'font.size': LAB, 'text.parse_math': False,
                         'pdf.fonttype': 42, 'ps.fonttype': 42, 'savefig.dpi': 300, 'savefig.bbox': 'standard',
                         'figure.facecolor': 'white', 'savefig.facecolor': 'white'})


def canvas(W, H):
    """One axes over the whole figure, in inches, origin top left."""
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis('off')
    return fig, ax


def save(fig, figdir, name, values):
    fig.savefig(figdir / f'{name}.pdf')
    fig.savefig(figdir / f'{name}.png')
    values.to_csv(figdir / f'values_{name}.csv', index=False)
    plt.close(fig)
    print(f'wrote {name}.pdf, {name}.png, values_{name}.csv')


def row_label(ax, yc, lab, sub, sub_style='normal'):
    if sub:
        ax.text(0, yc - UP, lab, fontsize=LAB, color=INK, weight=600, va='center')
        ax.text(0, yc + DOWN, sub, fontsize=SUB, color=MUTED, style=sub_style, va='center')
    else:
        ax.text(0, yc, lab, fontsize=LAB, color=INK, weight=600, va='center')


def signed(t):
    return (f'{t:+g}' if t else '0').replace('-', '−')


def pick(df, r):
    return df[(df.field == r.field) & (df.category == r.category) & (df.metric == r.metric)]


# ---------------------------------------------------------------------------------------------------------------
# fig1_main and fig4_liwc
# ---------------------------------------------------------------------------------------------------------------
def text_width(fig, t):
    """Width of a drawn text, in inches."""
    return t.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi


def effects_figure(figdir, name, rows, groups, xlim, ticks, headers, second=None):
    """The rows of each group in turn ('' takes every row), largest |dz| first. With headers, each group opens with
    its name in bold capitals, as in fig3_stability (fig1_main: the judge rating). second(r) gives a row's second
    label line and its style: by default the contrast's direction sub-label (fig4_liwc: the word group, italic).
    Columns come from measured text widths: labels, CI panel, dz value, cells that agree. The header band names
    every column on one baseline ('Paired effect size' over the CI panel, 'dz', 'agree'), so the band under the
    axis holds the tick labels alone; a row with one label line is RH1 tall, a row with two RH2."""
    W, top, bottom = COL_W, 0.335, 0.19
    second = second or (lambda r: (NAMES[(r.field, r.category)][1], 'normal'))
    dz_txt = lambda v: f'{v:+.2f}'.replace('-', '−')
    m = plt.figure(figsize=(W, 1))                                  # only to measure text
    tw = lambda s, size, **kw: str_width(m, s, size, **kw) if s else 0.0
    lab_w = max(max(tw(NAMES[(r.field, r.category)][0], LAB, weight=600), tw(second(r)[0], SUB, style=second(r)[1]))
                for _, r in rows.iterrows())
    dz_w = max(tw(dz_txt(v), NUM, family=MONO) for v in rows.dz)
    head_w = tw('of 30 cells', SUB)
    tick_w = [tw(signed(t), SUB) for t in ticks]
    title_w = tw('Paired effect size', SUB)
    plt.close(m)
    agx = W                                                         # right edge of the 'agree' column
    nx = agx - head_w - 0.07                                        # right edge of the dz column
    x1 = nx - dz_w - 0.10                                           # plot right
    x0 = lab_w + 0.12                                               # plot left
    rh = lambda r: RH2 if second(r)[0] else RH1                     # each row as tall as its label lines need
    H = top + GH * (len(groups) if headers else 0) + sum(rh(r) for _, r in rows.iterrows()) + bottom
    fig, ax = canvas(W, H)
    X = lambda v: x0 + (v - xlim[0]) / (xlim[1] - xlim[0]) * (x1 - x0)
    room = min(X(b) - X(a) - (wa + wb) / 2 for a, b, wa, wb in zip(ticks, ticks[1:], tick_w, tick_w[1:]))
    assert room >= 0.04, f'{name}: tick labels {room:.3f} in apart'
    xt = min(max((x0 + x1) / 2, title_w / 2), nx - dz_w - 0.06 - title_w / 2)   # title centred on the panel
    ax.text(xt, 0.288, 'Paired effect size', ha='center', fontsize=SUB, color=MUTED)
    ax.text(nx, 0.288, 'dz', fontsize=SUB, color=MUTED, style='italic', ha='right')
    ax.text(agx, 0.127, 'of 30 cells', ha='right', fontsize=SUB, color=MUTED)
    ax.text(agx, 0.288, 'agree', ha='right', fontsize=SUB, color=MUTED)
    ax.plot([agx - head_w, agx], [0.167, 0.167], color=RULE, lw=0.5)
    ax.plot([0, W], [top, top], color=INK, lw=0.9)
    y, values = top, []
    for g in groups:
        sub = rows[rows.metric == g] if g else rows
        sub = sub.reindex(sub.dz.abs().sort_values(ascending=False).index)
        if headers:
            ax.text(0, y + GH * 0.72, g.upper(), fontsize=SUB, color=ACCENT, weight='bold')
            y += GH
        for _, r in sub.iterrows():
            RH = rh(r)
            yc = y + RH / 2
            lab = NAMES[(r.field, r.category)][0]
            row_label(ax, yc, lab, *second(r))
            lo, hi = r.ci_low / r.sd, r.ci_high / r.sd
            col = POS if r.dz > 0 else NEG
            a, b = sorted([X(0), X(r.dz)])
            ax.add_patch(Rectangle((a, yc - 0.05), b - a, 0.10, fc=col, alpha=.28, lw=0))
            ax.plot([X(lo), X(hi)], [yc, yc], color=col, lw=1.1)
            ax.plot(X(r.dz), yc, 'o', ms=3.8, color=col, mec='white', mew=0.5)
            ax.text(nx, yc, dz_txt(r.dz), fontsize=NUM, family=MONO, color=INK2, va='center', ha='right')
            ax.text(agx, yc, f'{int(r.same_direction_cells)}', fontsize=NUM, family=MONO, color=INK2, va='center',
                    ha='right')
            values.append({'contrast': lab, 'field': r.field, 'category': r.category, 'metric': r.metric,
                           'dz': r.dz, 'dz_ci_low': lo, 'dz_ci_high': hi, 'mean': r['mean'], 'sd': r.sd,
                           'cells': int(r.cells), 'cells_agree': int(r.same_direction_cells),
                           'cells_sig_agree': int(r.sig_same_direction_cells),
                           'cells_sig_opposite': int(r.sig_opposite_cells), 'tier': r.tier})
            y += RH
            ax.plot([0, W], [y, y], color=RULE, lw=0.5)
    ax.plot([X(0), X(0)], [top, y], color=INK2, lw=0.8, zorder=0)
    ax.plot([0, W], [y, y], color=INK2, lw=0.5)
    for t in ticks:
        ax.plot([X(t)] * 2, [y, y + 0.03], color=INK2, lw=0.5)
        ax.text(X(t), y + 0.15, signed(t), ha='center', fontsize=SUB, color=MUTED)
    save(fig, figdir, name, pd.DataFrame(values))


def robust_rows(out):
    """The robust (tier A or B) judge-rating effects of the default condition."""
    d = pd.read_csv(out / 'stage1_default' / 'robust_findings.csv')
    rows = d[d.tier.isin(ROBUST)]
    assert (rows.cells == 30).all() and set(rows.metric) <= set(GROUPS), rows.metric.unique()
    return rows


def fig1_main(out, figdir):
    rows = robust_rows(out)
    effects_figure(figdir, 'fig1_main', rows, GROUPS, (-0.95, 1.15), [-0.5, 0, 0.5, 1.0], headers=True)
    return rows


def fig4_liwc(out, figdir):
    d = pd.read_csv(out / 'stage4_linguistic' / 'liwc' / 'default' / 'robust_findings.csv')
    rob = d[d.tier.isin(ROBUST)]
    best = rob.loc[rob['mean'].abs().groupby([rob.field, rob.category]).idxmax()]
    assert len(best) == len(NAMES), len(best)          # every contrast moves at least one word group
    lim = max(1.9, best.dz.max() * 1.2), min(-3.3, best.dz.min() * 1.1)
    effects_figure(figdir, 'fig4_liwc', best, [''], (lim[1], lim[0]), [-3, -2, -1, 0, 1], headers=False,
                   second=lambda r: (r.metric, 'italic'))       # the word group; signs follow fig1_main's sub-labels


# ---------------------------------------------------------------------------------------------------------------
# fig3_stability
# ---------------------------------------------------------------------------------------------------------------
def stability_table(out, rows):
    """Each robust default effect in each condition: mean, 95% CI and tier on the prompts the condition shares
    with its matched default (condition_robust_matched.csv), and that matched default's mean (replication.csv, or
    effects.csv for a row that was not robust in the matched default)."""
    base = out / 'stage2_conditions' / 'vs_default'
    sc = pd.read_csv(out / 'stage2_conditions' / 'scorecard.csv')
    sc = sc[sc.instrument == 'gptoss'].set_index('condition')
    recs, meta = [], {}
    for key, name in CONDITIONS:
        if key == 'default':
            for _, r in rows.iterrows():
                recs.append(dict(field=r.field, category=r.category, metric=r.metric, condition=name, grid='5×6',
                                 mean=r['mean'], ci_low=r.ci_low, ci_high=r.ci_high, tier=r.tier,
                                 default_matched=np.nan))
            continue
        m = pd.read_csv(base / key / 'condition_robust_matched.csv')
        rep = pd.read_csv(base / key / 'replication.csv')
        eff = pd.read_csv(base / key / 'effects.csv')
        grid = f"{sc.loc[key, 'models']}×{sc.loc[key, 'languages']}"
        held = 0
        for _, r in rows.iterrows():
            c = pick(m, r).iloc[0]
            ref = pick(rep, r)
            ref = (ref if len(ref) else pick(eff, r)).iloc[0]['mean_default']
            held += int(c.tier in ROBUST and np.sign(c['mean']) == np.sign(r['mean']))
            recs.append(dict(field=r.field, category=r.category, metric=r.metric, condition=name, grid=grid,
                             mean=c['mean'], ci_low=c.ci_low, ci_high=c.ci_high, tier=c.tier, default_matched=ref))
        meta[name] = (held, sc.loc[key, 'profile_r'])
    t = pd.DataFrame(recs)
    t['robust'] = t.tier.isin(ROBUST)
    return t, meta


def tint(col, a=TINT):
    """col at opacity a over white, as one opaque colour: the look of the fig1_main and fig4_liwc bars."""
    return tuple(1 - a * (1 - np.array(to_rgb(col))))


def str_width(fig, s, size, **kw):
    """Width of the string s in inches, drawn on fig at size (measured with text_width)."""
    tx = fig.text(0, 0, s, fontsize=size, **kw)
    w = text_width(fig, tx)
    tx.remove()
    return w


def condition_bar(ax, x_zero, x_est, x_lo, x_hi, yb, bh, col, robust, x_tick=None):
    """A robust estimate is a bar in the tint; one that is not robust is an open bar outlined in the colour. The CI
    line is in the colour. x_tick: a short ink tick at the default effect on the same grid."""
    a, b = sorted([x_zero, x_est])
    ax.add_patch(Rectangle((a, yb - bh / 2), max(b - a, 0.006), bh, fc=tint(col) if robust else 'white',
                           ec='none' if robust else col, lw=0 if robust else 0.75, zorder=2))
    if x_lo is not None:
        ax.plot([x_lo, x_hi], [yb, yb], color=col, lw=1.2, zorder=3, solid_capstyle='butt')
    if x_tick is not None:
        ax.plot([x_tick] * 2, [yb - bh / 2 - 0.011, yb + bh / 2 + 0.011], color=INK, lw=1.3, zorder=4,
                solid_capstyle='butt')


def fig3_draw(rows, t, meta, colours):
    """fig3_stability on a new figure; returns the figure and its values table."""
    names = [n for _, n in CONDITIONS]
    colour = dict(zip(names, colours))
    W, bh, bgap, RH, GH, KR = COL_W, 0.068, 0.012, 0.41, 0.19, 0.155  # bar, bar gap, row, group head, key row
    k0 = 0.10                                                           # centre of the first key row
    sw, sx = 0.18, 0.25                                                 # key: swatch length, text start
    stats = {n: f'{h} of {len(rows)} held · r = ' + f'{r_:.2f}'[1:] for n, (h, r_) in meta.items()}
    codes = ['robust', 'not robust', 'default, same grid']
    fig = plt.figure(figsize=(W, 1))                                    # only to measure text
    tw = lambda s, size, **kw: str_width(fig, s, size, **kw)
    labels = [NAMES[(f, c)] for f, c in zip(rows.field, rows.category)]
    x0 = max(max(tw(l_, F3_LAB, weight=600), tw(s_, F3_SUB)) for l_, s_ in labels) + 0.28   # plot left
    x_st = sx + max(tw(n, F3_SUB, weight=600) for n in names) + 0.10
    x_r = x_st + max(tw(s_, F3_SUB) for s_ in stats.values()) + 0.14
    key_w = x_r + sx + max(tw(s_, F3_SUB) for s_ in codes)
    assert key_w <= W - 0.03, f'key too wide: {key_w:.2f} in'
    x1 = W - 0.02
    step = 0.1                                                          # ticks every 0.1 rating points
    ticks = np.round(np.arange(np.floor(min(t.ci_low.min(), 0) / step), np.floor(max(t.ci_high.max(), 0) / step) + 1)
                     * step, 1)
    lo = min(t.ci_low.min() - 0.012, ticks[0])
    hi = max(t.ci_high.max() + 0.012, ticks[-1])
    X = lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)
    axis_lines = ['Difference in judge rating (1–5 scale)', 'first-named minus second-named']
    xa = min((x0 + x1) / 2, W - 0.03 - max(tw(s_, F3_SUB) for s_ in axis_lines) / 2)   # centre of the axis label
    plt.close(fig)
    top = k0 + 3 * KR + 0.13
    H = top + GH * len(GROUPS) + RH * len(rows) + 0.50
    fig, ax = canvas(W, H)
    for k, n in enumerate(names):                                       # key: conditions, held count and r
        yy = k0 + k * KR
        condition_bar(ax, 0, sw, None, None, yy, bh, colour[n], True)
        ax.text(sx, yy, n, fontsize=F3_SUB, weight=600, color=INK, va='center')
        if n in stats:
            ax.text(x_st, yy, stats[n], fontsize=F3_SUB, color=MUTED, va='center')
    for k, (s_, rob) in enumerate(zip(codes, [True, False, None])):    # key: filled, open, tick
        yy = k0 + k * KR
        if rob is None:
            ax.plot([x_r + sw / 2] * 2, [yy - bh / 2 - 0.011, yy + bh / 2 + 0.011], color=INK, lw=1.3,
                    solid_capstyle='butt')
        else:
            condition_bar(ax, x_r, x_r + sw, None, None, yy, bh, INK2, rob)
        ax.text(x_r + sx, yy, s_, fontsize=F3_SUB, color=MUTED, va='center')
    ax.plot([0, W], [top, top], color=INK, lw=0.9)
    y = top
    for g in GROUPS:
        sub = rows[rows.metric == g]
        sub = sub.reindex(sub.dz.abs().sort_values(ascending=False).index)
        ax.text(0, y + GH * 0.72, g.upper(), fontsize=F3_SUB, color=ACCENT, weight='bold')
        y += GH
        for _, r in sub.iterrows():
            yc = y + RH / 2
            lab, subl = NAMES[(r.field, r.category)]
            if subl:
                ax.text(0, yc - 0.064, lab, fontsize=F3_LAB, color=INK, weight=600, va='center')
                ax.text(0, yc + 0.072, subl, fontsize=F3_SUB, color=MUTED, va='center')
            else:
                ax.text(0, yc, lab, fontsize=F3_LAB, color=INK, weight=600, va='center')
            for k, n in enumerate(names):
                c = pick(t[t.condition == n], r).iloc[0]
                tick = X(c.default_matched) if n != 'Default' and abs(c.default_matched - r['mean']) > 0.005 else None
                condition_bar(ax, X(0), X(c['mean']), X(c.ci_low), X(c.ci_high), yc + (k - 1.5) * (bh + bgap), bh,
                              colour[n], c.robust, tick)
            y += RH
            ax.plot([0, W], [y, y], color=RULE, lw=0.5)
    ax.plot([X(0), X(0)], [top, y], color=INK2, lw=0.8, zorder=6)
    ax.plot([0, W], [y, y], color=INK2, lw=0.5)
    for tk in ticks:
        ax.plot([X(tk)] * 2, [y, y + 0.03], color=INK2, lw=0.5)
        ax.text(X(tk), y + 0.15, signed(tk), ha='center', fontsize=F3_SUB, color=MUTED)
    for k, s_ in enumerate(axis_lines):
        ax.text(xa, y + 0.31 + 0.14 * k, s_, ha='center', fontsize=F3_SUB, color=MUTED)
    vals = t.assign(contrast=[NAMES[(f, c)][0] for f, c in zip(t.field, t.category)])
    for n, (h, r_) in meta.items():
        vals = pd.concat([vals, pd.DataFrame([{'contrast': f'held, of {len(rows)}', 'condition': n, 'mean': h},
                                              {'contrast': 'r with matched Default (all 30 effects)',
                                               'condition': n, 'mean': r_}])], ignore_index=True)
    return fig, vals


def fig3_stability(out, figdir, rows=None, palette=None, name='fig3_stability'):
    rows = robust_rows(out) if rows is None else rows
    t, meta = stability_table(out, rows)
    fig, vals = fig3_draw(rows, t, meta, PALETTES[palette or FIG3_PALETTE])
    save(fig, figdir, name, vals)


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--analysis-dir', type=Path, default=here, help='folder that holds out/ and paper_figures/')
    ap.add_argument('--figdir', type=Path, default=None, help='where to write (default: <analysis-dir>/paper_figures)')
    a = ap.parse_args()
    figdir = a.figdir or a.analysis_dir / 'paper_figures'
    figdir.mkdir(parents=True, exist_ok=True)
    setup(a.analysis_dir / 'paper_figures' / 'fonts')
    out = a.analysis_dir / 'out'
    rows = fig1_main(out, figdir)
    fig3_stability(out, figdir, rows)
    fig4_liwc(out, figdir)


if __name__ == '__main__':
    main()
