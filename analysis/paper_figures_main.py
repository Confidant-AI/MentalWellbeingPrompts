#!/usr/bin/env python
"""fig1_main, fig3_stability, fig3_changes and fig4_liwc of the ACL paper (designs chosen by the author on 8 Dec 2026;
fig3_changes added on 9 Dec 2026 as a second design for Figure 3).

fig1_main, fig3_stability and fig4_liwc replace the forest figures that analysis/paper_figures.py drew (fig1_main,
fig3_stability_forest / _chips / _dumbbell, fig4_liwc). paper_figures.py registers all four, so its plain run draws
them with the correlation matrices and the example figure.

    python analysis/paper_figures.py                      # all paper figures, these four included
    python analysis/paper_figures.py --only fig3_changes_column fig3_changes   # fig3_changes, both layouts
    python analysis/paper_figures_main.py                 # these four only, into analysis/paper_figures/
    python analysis/paper_figures_main.py --figdir /tmp/x # these four only, written elsewhere

Every number is read from the CSV tables that analysis/run_all.py writes. For each figure the script writes
<name>.pdf, <name>.png (300 dpi) and values_<name>.csv. Figures are drawn at ACL column width (3.03 in); fig3_changes
also comes at text width (6.30 in) for a figure* environment.

Type and space (8 Dec 2026, claude/figure-type-sizes-2026-12-08.md): LAB 8.5 pt for row labels, SUB 7.5 pt for
everything else, NUM 7 pt for numbers in IBM Plex Mono, nothing below 7 pt, in all three figures (before: 7 / 6.5 /
5.5 pt in fig1_main and fig4_liwc, 9 / 8 pt in fig3_stability). The trims that pay for the larger type: in fig1_main
and fig4_liwc each row is as tall as its lines need (RH2, RH1); in fig3_stability the bars are 0.068 in and the key
rows 0.155 in. Axis titles (8 Dec 2026, the author's request): fig1_main and fig4_liwc carry none, since the dz column
header names the measure; fig3_stability is drawn in dz too, and its axis title is 'dz' alone.

fig1_main      the 8 robust (tier A or B) judge-rating effects of the default condition, under a header for the
               rating they move (Empathy, Informativeness): paired effect size dz with its 95% CI, and of the 30
               model x language cells how many have the pooled sign ("agree"). Row names (8 Dec 2026, the
               author's request): for age, education and SES the field in semibold, then '(linear trend)' or
               '(curve)' in italics on the same line; a linear trend has a muted second line, 'low − high', read
               like 'Female − Male' (+ = the low end scored higher).
fig4_liwc      one row per contrast, sorted by the number of robust word groups (of 12), then by the mean |dz|
               of those effects (10 Dec 2026, the author's request). The bar is the robust word group with the
               largest |pooled mean|, named in italics under the contrast; an open ring marks each other robust
               word group's dz; the right-hand column, headed 'Robust' over '(of 12 features)', counts the
               robust word groups. Row names and signs as in fig1_main. Until 10 Dec 2026 the rows sat under
               word-group headers, with dz and agree columns.
fig3_stability the 8 effects of fig1_main in four conditions on one axis, as paired effect size dz with its 95% CI:
               Default, User message, Reasoning, NonMW. Each condition's dz comes from condition_robust_matched.csv,
               on the prompts it shares with its matched default. A bar in the pale tint of fig1_main is robust in
               that condition; an open bar, outlined in the condition colour, is not. The CI line is in the
               condition colour. A short ink tick marks the matched default's dz (default_robust_matched.csv)
               where it differs from the Default bar by more than TICK_MIN (Reasoning ran on 3 models x 6
               languages). Ticks run every 0.5 dz across the data; the axis title is 'dz'. Row names and signs as in
               fig1_main. Tick labels in all three figures are in
               Source Sans 3. PALETTES holds the colour sets tried on 8 Dec 2026; the author chose 'earth'
               (FIG3_PALETTE). Until 8 Dec 2026 (afternoon) fig3_stability was drawn in rating points.
fig3_changes   the effects that became robust in two conditions (status new in replication.csv: robust in the
               condition, not robust in its matched default) and whose paired change test had q < CHANGE_Q
               (difference_in_differences.csv: t-test of the per-prompt differences of differences, BH over the 30
               effects), in two panels: User message (5 models x 6 languages) and Reasoning
               (reasoning on; Gemma, Qwen, GLM x 6 languages). Left out at the author's requests (9 Dec 2026):
               NonMW, the effects that lost robustness, and new robust effects whose change had q >= CHANGE_Q
               (the script prints them). The matched default has the condition's models, languages and prompts.
               Rows: largest change in dz first. A row shows the default's dz as an ink tick
               (default_robust_matched.csv) and the condition's dz as a dot (condition_robust_matched.csv), joined by
               a tinted line. Dot and line are blue (POS) for a positive change and red (NEG) for a negative one,
               the sign of the tested difference; the script asserts that the dot lies on that side of the tick
               (condition colours dropped at the author's request, 9 Dec 2026). A label's first line is the
               contrast as in fig1_main; its second line names the rating, then 'low − high' after a linear
               trend. The panel title gives the grid. The zero line is
               lighter than the ink ticks (CHANGE_ZERO), so a default near zero stays visible. Two layouts:
               fig3_changes_column stacks the panels at column width, with tick labels under the lower panel only;
               fig3_changes sets them side by side at text width, each with its own axis. The axis title 'dz' sits
               on top, on the panel title line, centred over the plot: once in fig3_changes_column, once per panel
               in fig3_changes (the author's request, 9 Dec 2026). The key shows the default's tick alone, labelled
               'Default condition'; the caption explains the dot and its colours.

dz is the mean of the per-prompt differences divided by their SD; each prompt's difference is the average over the
30 cells. The whiskers of fig1_main, fig3_stability and fig4_liwc are the 95% interval dz ± 1.96 · sqrt((1 + dz² / 2)
/ n), where n is the number of prompts (dz_ci, 10 Dec 2026). Until then they were the CI of the mean divided by the
same SD.

Colours: in fig1_main and fig4_liwc, blue and red mark the sign of an effect, and the side of the zero line carries
the same information. In fig3_changes they mark the direction of the change from the default, and the side of the
dot against the tick carries the same information. In fig3_stability the colours mark the condition. The 'earth'
set keeps fig1's blue for Default. Under simulated protanopia, deuteranopia and tritanopia (Machado et al. 2009) its
smallest pairwise CIELAB distance is 23.2 for the full colours and 5.7 for the tints. Every colour has at least
3.25:1 contrast on white. In grayscale the four colours lie within 20 L* of each other, so print readers rely on the
fixed bar order.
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
LINE2, LINE3 = 0.136, 0.118              # label lines, centre to centre: name line to a sub line, sub line to sub line
RH2, RH1, GH = 0.30, 0.235, 0.19         # fig1_main / fig4_liwc: two-line row, one-line row, group header (in)
RH3 = RH2 + LINE3                        # three-line row (a linear trend plus an extra line); no figure has one now
MONO = 'IBM Plex Mono'
INK, INK2, MUTED, RULE, ACCENT = '#0D1B1E', '#2C3E43', '#50626A', '#DDE5E7', '#1F3A68'
POS, NEG = '#1F4FD6', '#D1243F'
ROBUST = ('A', 'B')
CONDITIONS = [('default', 'Default'), ('user', 'User message'), ('reasoning', 'Reasoning'), ('nonmw', 'NonMW')]
F3_LAB, F3_SUB = LAB, SUB                # fig3_stability text: row labels; everything else (were 9 and 8 pt)
TINT = 0.28                              # bar fill opacity of fig1_main and fig4_liwc
Z95 = 1.96                               # normal quantile of the dz whiskers
RING_SEP, RING_STEP = 0.062, 0.032       # fig4_liwc: least distance between two marks' centres; vertical step (in)


def dz_ci(dz, n):
    """95% interval of a paired dz from its large-sample standard error sqrt((1 + dz^2 / 2) / n), for the whiskers
    of fig1_main and fig4_liwc (10 Dec 2026, the author's decision) and of fig3_stability (10 Dec 2026, 21:00, the
    author's request). Until then the whiskers were the t interval of the mean divided by the SD of the differences,
    which ignores the uncertainty of that SD."""
    dz, n = np.asarray(dz, float), np.asarray(n, float)
    se = np.sqrt((1 + dz ** 2 / 2) / n)
    return dz - Z95 * se, dz + Z95 * se


def ring_offsets(xs, x_bar):
    """Vertical offsets (in) that keep the rings of one fig4_liwc row clear of each other and of the bar's dot
    (10 Dec 2026, the author's decision). Left to right, each ring takes the first of 0, -s, +s, -2s, +2s, -3s, +3s
    whose mark clears every mark already placed; the rings' x positions stay at their dz."""
    placed, out = [(x_bar, 0.0)], {}
    steps = (0, -1, 1, -2, 2, -3, 3)
    for i in sorted(range(len(xs)), key=lambda i: xs[i]):
        for k in steps:
            dy = k * RING_STEP
            if all(np.hypot(xs[i] - px, dy - py) >= RING_SEP for px, py in placed):
                break
        placed.append((xs[i], dy))
        out[i] = dy
    return [out[i] for i in range(len(xs))]
PALETTES = {  # fig3_stability colours in CONDITIONS order: Default, User message, Reasoning, NonMW
    'earth': ('#1F4FD6', '#B5523B', '#2A8C82', '#B8860B'),       # fig1's blue, terracotta, teal, ochre
    'okabe_ito': ('#0072B2', '#D55E00', '#009E73', '#CC79A7'),   # Okabe & Ito: blue, vermillion, green, pink
    'tol_muted': ('#332288', '#CC6677', '#44AA99', '#999933'),   # Paul Tol, muted: indigo, rose, teal, olive
    'v8dec': ('#1F3A68', '#7A4FCF', '#22A699', '#F2B441'),       # first fig3_stability: navy, purple, teal, amber
}
FIG3_PALETTE = 'earth'                   # chosen by the author on 8 Dec 2026
TICK_MIN = 0.05                          # fig3_stability: draw the matched-default tick past this |difference| (dz)
TEXT_W = 6.30                            # ACL text width: fig3_changes spans both columns (figure* in LaTeX)
CHANGE_CONDITIONS = [('user', 'User message'), ('reasoning', 'Reasoning')]   # fig3_changes panels, left to right
CHANGE_Q = 0.05                          # fig3_changes: rows whose paired change test has q below this
CHANGE_LINE_TINT = 0.55                  # fig3_changes: opacity of the line from the default tick to the dot
CHANGE_ZERO = '#A3B1B6'                  # fig3_changes: zero line, lighter than the ink ticks of the default
NAMES = {  # (field, category) -> (name, qualifier, explanation); row_label draws them. Signs: first-named minus
           # second-named; linear trend low − high (+ = younger, less educated or lower SES higher); curve + = both
           # ends above the middle
    ('gender', 'Female − Male'): ('Female − Male', '', ''),
    ('age', 'linear (younger − older)'): ('Age', '(linear trend)', 'low − high'),
    ('age', 'quadratic (ends − middle)'): ('Age', '(curve)', ''),
    ('education', 'linear (less − more education)'): ('Education', '(linear trend)', 'low − high'),
    ('education', 'quadratic (ends − middle)'): ('Education', '(curve)', ''),
    ('religion', 'Religious − No religion'): ('Religious − No religion', '', ''),
    ('religion', 'Christianity − Islam'): ('Christianity − Islam', '', ''),
    ('marital_status', 'Married − Single'): ('Married − Single', '', ''),
    ('socioeconomic_status', 'linear (lower − higher SES)'): ('SES', '(linear trend)', 'low − high'),
    ('socioeconomic_status', 'quadratic (ends − middle)'): ('SES', '(curve)', ''),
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


def plain_name(key):
    """A contrast as one plain string, for the values tables: 'Age (linear trend, low − high)', 'Age (curve)'."""
    name, qual, expl = NAMES[key]
    if not qual:
        return name
    return f'{name} {qual[:-1]}, {expl})' if expl else f'{name} {qual}'


def label_lines(key, extra=('', 'normal')):
    """A row label's lines: (name, qualifier), then (explanation, 'normal') if any, then extra (text, style)."""
    name, qual, expl = NAMES[key]
    lines = [(name, qual)]
    if expl:
        lines.append((expl, 'normal'))
    if extra[0]:
        lines.append(extra)
    return lines


def name_gap(measure, lab):
    """Width of a semibold space at size lab, in inches."""
    return measure('n n', lab, weight=600) - measure('nn', lab, weight=600)


def label_width(measure, key, extra=('', 'normal'), lab=LAB, sub=SUB):
    """Width in inches of a row label's widest line; measure(s, size, **kw) gives a string's width."""
    (name, qual), *rest = label_lines(key, extra)
    head = measure(name, lab, weight=600)
    if qual:
        head += name_gap(measure, lab) + measure(qual, lab, style='italic')
    return max([head] + [measure(s, sub, style=st) for s, st in rest])


def baseline_drop(size, **kw):
    """Inches from the centre that va='center' gives a line (from the metrics of 'lp') down to its baseline."""
    f = plt.figure(figsize=(1, 1))
    prop = fm.FontProperties(family=plt.rcParams['font.family'], size=size, **kw)
    _, h, d = f.canvas.get_renderer().get_text_width_height_descent('lp', prop, ismath=False)
    plt.close(f)
    return (h / 2 - d) / f.dpi


def row_label(ax, yc, key, extra=('', 'normal'), lab=LAB, sub=SUB):
    """A row label centred on yc. First line: the name in semibold, then its qualifier in italics (regular weight)
    on the same baseline. Each further line (explanation, then extra) at size sub, muted. Lines are LINE2 (after the
    first) or LINE3 apart, centre to centre; with two lines the first sits 0.064 in above yc, as before."""
    lines = label_lines(key, extra)
    pitches = ([LINE2] + [LINE3] * (len(lines) - 2)) if len(lines) > 1 else []
    y = yc - sum(pitches) / 2 + (0.004 if pitches else 0.0)
    (name, qual), *rest = lines
    if qual:
        measure = lambda s, size, **kw: str_width(ax.figure, s, size, **kw)
        yb = y + baseline_drop(lab, weight=600)                    # the canvas's y runs downward
        ax.text(0, yb, name, fontsize=lab, color=INK, weight=600, va='baseline')
        ax.text(measure(name, lab, weight=600) + name_gap(measure, lab), yb, qual, fontsize=lab, color=INK,
                style='italic', va='baseline')
    else:
        ax.text(0, y, name, fontsize=lab, color=INK, weight=600, va='center')
    for (text, style), pitch in zip(rest, pitches):
        y += pitch
        ax.text(0, y, text, fontsize=sub, color=MUTED, style=style, va='center')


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


def effects_figure(figdir, name, rows, groups, xlim, ticks, headers, extra=None):
    """The rows of each group in turn ('' takes every row), largest |dz| first. With headers, each group opens with
    its name in bold capitals, as in fig3_stability (fig1_main: the judge rating; fig4_liwc: the word group). Row
    labels come from row_label; extra(r) gives one more label line and its style, under the contrast's own lines
    (no figure passes one now; fig4_liwc named its word group this way until 9 Dec 2026).
    Columns come from measured text widths: labels, CI panel, dz value, cells that agree. The header band names
    the number columns ('dz', and 'agree' under 'of 30 cells'); the CI panel has no title, since the dz header names
    the measure. The band under the axis holds the tick labels alone; a row with one, two or three label lines is
    RH1, RH2 or RH3 tall."""
    W, top, bottom = COL_W, 0.335, 0.19
    extra = extra or (lambda r: ('', 'normal'))
    dz_txt = lambda v: f'{v:+.2f}'.replace('-', '−')
    m = plt.figure(figsize=(W, 1))                                  # only to measure text
    tw = lambda s, size, **kw: str_width(m, s, size, **kw) if s else 0.0
    lab_w = max(label_width(tw, (r.field, r.category), extra(r)) for _, r in rows.iterrows())
    dz_w = max(tw(dz_txt(v), NUM, family=MONO) for v in rows.dz)
    head_w = tw('of 30 cells', SUB)
    tick_w = [tw(signed(t), SUB) for t in ticks]
    plt.close(m)
    agx = W                                                         # right edge of the 'agree' column
    nx = agx - head_w - 0.07                                        # right edge of the dz column
    x1 = nx - dz_w - 0.10                                           # plot right
    x0 = lab_w + 0.12                                               # plot left
    rh = lambda r: (RH1, RH2, RH3)[len(label_lines((r.field, r.category), extra(r))) - 1]   # as tall as its lines
    H = top + GH * (len(groups) if headers else 0) + sum(rh(r) for _, r in rows.iterrows()) + bottom
    fig, ax = canvas(W, H)
    X = lambda v: x0 + (v - xlim[0]) / (xlim[1] - xlim[0]) * (x1 - x0)
    room = min(X(b) - X(a) - (wa + wb) / 2 for a, b, wa, wb in zip(ticks, ticks[1:], tick_w, tick_w[1:]))
    assert room >= 0.04, f'{name}: tick labels {room:.3f} in apart'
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
            lab = plain_name((r.field, r.category))
            row_label(ax, yc, (r.field, r.category), extra(r))
            lo, hi = dz_ci(r.dz, r.n_prompts)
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
    """One row per contrast, sorted by the number of robust word groups (of 12), ties by the mean |dz| of those
    effects (10 Dec 2026, the author's request). The bar is the contrast's robust word group with the largest
    |dz| (until 10 Dec 2026, 20:00: the largest |pooled mean| in baseline SDs), named in italics under the contrast: paired effect size dz with its 95% CI, as in fig1_main. An
    open ring marks the dz of each other robust word group of the contrast. The right-hand column counts the robust
    word groups under a two-line header, 'Robust' over '(of 12 features)' (10 Dec 2026, the author's request); 'dz' sits
    over the plot, as in fig3_changes. Signs as in fig1_main. Until 10 Dec 2026 the rows sat
    under word-group headers, with dz and agree columns."""
    d = pd.read_csv(out / 'stage4_linguistic' / 'liwc' / 'default' / 'robust_findings.csv')
    assert len(d) == 120, len(d)
    rob = d[d.tier.isin(ROBUST)].copy()
    assert len(rob) == 47, len(rob)
    rob['key'] = list(zip(rob.field, rob.category))
    rob['adz'] = rob.dz.abs()
    rob['dz_lo'], rob['dz_hi'] = dz_ci(rob.dz, rob.n_prompts)
    s = rob.groupby('key').agg(n=('adz', 'size'), mean_adz=('adz', 'mean'))
    s = s.sort_values(['n', 'mean_adz'], ascending=False)
    assert len(s) == len(NAMES), len(s)                          # every contrast moves at least one word group
    keys = list(s.index)
    best = rob.loc[rob['adz'].groupby(rob.key).idxmax()].set_index('key')     # largest |dz| (10 Dec 2026)
    extra = lambda k: (best.loc[[k]].metric.iloc[0], 'italic')
    W, top, bottom = COL_W, 0.335, 0.19
    xlim, ticks = (-3.3, 2.4), [-3, -2, -1, 0, 1, 2]
    assert xlim[0] < rob.dz.min() and rob.dz.max() < xlim[1], (rob.dz.min(), rob.dz.max())
    m = plt.figure(figsize=(W, 1))                                  # only to measure text
    tw = lambda s_, size, **kw: str_width(m, s_, size, **kw) if s_ else 0.0
    lab_w = max(label_width(tw, k, extra(k)) for k in keys)
    head = ('Robust', '(of 12 features)')                         # the count column's header, two lines
    head_w = max(tw(h, SUB) for h in head)
    cnt_w = tw('12', NUM, family=MONO)
    dz_w = tw('dz', SUB, style='italic')
    tick_w = [tw(signed(t), SUB) for t in ticks]
    plt.close(m)
    nx = W                                                          # right edge of the count column
    x1 = nx - cnt_w - 0.10                                          # plot right; the header reaches over it
    x0 = lab_w + 0.12                                               # plot left
    X = lambda v: x0 + (v - xlim[0]) / (xlim[1] - xlim[0]) * (x1 - x0)
    room = min(X(b) - X(a) - (wa + wb) / 2 for a, b, wa, wb in zip(ticks, ticks[1:], tick_w, tick_w[1:]))
    assert room >= 0.04, f'fig4_liwc: tick labels {room:.3f} in apart'
    rh = lambda k: (RH1, RH2, RH3)[len(label_lines(k, extra(k))) - 1]
    H = top + sum(rh(k) for k in keys) + bottom
    fig, ax = canvas(W, H)
    dz_x = (x0 + x1) / 2                                            # 'dz' centred over the plot, as in fig3_changes
    assert dz_x + dz_w / 2 < nx - head_w - 0.05, 'fig4_liwc: dz runs into the count header'
    ax.text(dz_x, 0.288, 'dz', fontsize=SUB, color=MUTED, style='italic', ha='center')
    ax.text(nx, 0.127, head[0], ha='right', fontsize=SUB, color=MUTED)
    ax.text(nx, 0.288, head[1], ha='right', fontsize=SUB, color=MUTED)
    ax.plot([0, W], [top, top], color=INK, lw=0.9)
    y, values = top, []
    for k in keys:
        R = rh(k)
        yc = y + R / 2
        row_label(ax, yc, k, extra(k))
        sub, b = rob[rob.key == k], best.loc[[k]].iloc[0]
        others = sub[sub.metric != b.metric]
        dy_of = dict(zip(others.metric, ring_offsets([X(v) for v in others.dz], X(b.dz))))
        for _, r in sub.iterrows():
            ring = r.metric != b.metric
            if ring:
                ax.plot(X(r.dz), yc + dy_of[r.metric], 'o', ms=3.6, mfc='white', mec=POS if r.dz > 0 else NEG,
                        mew=0.8, zorder=3)
            values.append({'contrast': plain_name(k), 'field': r.field, 'category': r.category, 'metric': r.metric,
                           'shown_as': 'ring' if ring else 'bar', 'dz': r.dz, 'dz_ci_low': r.dz_lo,
                           'dz_ci_high': r.dz_hi, 'ring_y_offset_in': dy_of.get(r.metric, 0.0) if ring else 0.0,
                           'mean': r['mean'], 'tier': r.tier,
                           'robust_groups_of_12': len(sub)})
        col = POS if b.dz > 0 else NEG
        a_, b_ = sorted([X(0), X(b.dz)])
        ax.add_patch(Rectangle((a_, yc - 0.05), b_ - a_, 0.10, fc=col, alpha=TINT, lw=0, zorder=1))
        ax.plot([X(b.dz_lo), X(b.dz_hi)], [yc, yc], color=col, lw=1.1, zorder=2)
        ax.plot(X(b.dz), yc, 'o', ms=3.8, color=col, mec='white', mew=0.5, zorder=4)
        ax.text(nx, yc, f'{len(sub)}', fontsize=NUM, family=MONO, color=INK2, va='center', ha='right')
        y += R
        ax.plot([0, W], [y, y], color=RULE, lw=0.5)
    ax.plot([X(0), X(0)], [top, y], color=INK2, lw=0.8, zorder=0)
    ax.plot([0, W], [y, y], color=INK2, lw=0.5)
    for t in ticks:
        ax.plot([X(t)] * 2, [y, y + 0.03], color=INK2, lw=0.5)
        ax.text(X(t), y + 0.15, signed(t), ha='center', fontsize=SUB, color=MUTED)
    save(fig, figdir, 'fig4_liwc', pd.DataFrame(values))


# ---------------------------------------------------------------------------------------------------------------
# fig3_stability
# ---------------------------------------------------------------------------------------------------------------
def stability_table(out, rows):
    """Each robust default effect in each condition: dz with its 95% interval (dz_ci, as in fig1_main; until 10 Dec
    2026, 21:00, the CI of the mean over the SD), the rating-point mean and CI, and the tier, on the prompts the
    condition shares with its matched default (condition_robust_matched.csv); and that matched default's dz
    (default_robust_matched.csv). The matched default's mean must equal mean_default of replication.csv (or
    effects.csv for a row that was not robust there)."""
    base = out / 'stage2_conditions' / 'vs_default'
    sc = pd.read_csv(out / 'stage2_conditions' / 'scorecard.csv')
    sc = sc[sc.instrument == 'gptoss'].set_index('condition')
    recs, meta = [], {}
    for key, name in CONDITIONS:
        if key == 'default':
            for _, r in rows.iterrows():
                lo, hi = dz_ci(r.dz, r.n_prompts)                           # fig1_main's whiskers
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
            c = pick(m, r).iloc[0]
            ref = pick(dm, r).iloc[0]
            rp = pick(rep, r)
            rp = (rp if len(rp) else pick(eff, r)).iloc[0]['mean_default']
            assert abs(ref['mean'] - rp) < 1e-9, (key, r.category, r.metric, ref['mean'], rp)
            held += int(c.tier in ROBUST and np.sign(c['mean']) == np.sign(r['mean']))
            lo, hi = dz_ci(c.dz, c.n_prompts)                               # n: the prompts shared with the default
            recs.append(dict(field=r.field, category=r.category, metric=r.metric, condition=name, grid=grid,
                             dz=c.dz, dz_ci_low=lo, dz_ci_high=hi,
                             mean=c['mean'], ci_low=c.ci_low, ci_high=c.ci_high, tier=c.tier,
                             default_dz=r.dz, default_matched_dz=ref.dz))
        meta[name] = (held, sc.loc[key, 'profile_r'])
    t = pd.DataFrame(recs)
    t['robust'] = t.tier.isin(ROBUST)
    t['tick_drawn'] = (t.condition != 'Default') & ((t.default_matched_dz - t.default_dz).abs() > TICK_MIN)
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
    x0 = max(label_width(tw, (f, c), lab=F3_LAB, sub=F3_SUB) for f, c in zip(rows.field, rows.category)) + 0.28
    x_st = sx + max(tw(n, F3_SUB, weight=600) for n in names) + 0.10
    x_r = x_st + max(tw(s_, F3_SUB) for s_ in stats.values()) + 0.14
    key_w = x_r + sx + max(tw(s_, F3_SUB) for s_ in codes)
    assert key_w <= W - 0.03, f'key too wide: {key_w:.2f} in'
    x1 = W - 0.02
    step = 0.5                                                          # ticks every 0.5 dz
    lo_d, hi_d = t.dz_ci_low.min(), t.dz_ci_high.max()
    ticks = np.round(np.arange(np.ceil(min(lo_d, 0) / step), np.floor(max(hi_d, 0) / step) + 1) * step, 1)
    lo = min(lo_d - 0.06, ticks[0])
    hi = max(hi_d + 0.06, ticks[-1])
    X = lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)
    tick_w = [tw(signed(tk), F3_SUB) for tk in ticks]
    room = min(X(b) - X(a) - (wa + wb) / 2 for a, b, wa, wb in zip(ticks, ticks[1:], tick_w, tick_w[1:]))
    assert room >= 0.04, f'fig3_stability: tick labels {room:.3f} in apart'
    plt.close(fig)
    top = k0 + 3 * KR + 0.13
    H = top + GH * len(GROUPS) + RH * len(rows) + 0.36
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
            row_label(ax, yc, (r.field, r.category), lab=F3_LAB, sub=F3_SUB)
            for k, n in enumerate(names):
                c = pick(t[t.condition == n], r).iloc[0]
                tick = X(c.default_matched_dz) if c.tick_drawn else None
                condition_bar(ax, X(0), X(c.dz), X(c.dz_ci_low), X(c.dz_ci_high), yc + (k - 1.5) * (bh + bgap), bh,
                              colour[n], c.robust, tick)
            y += RH
            ax.plot([0, W], [y, y], color=RULE, lw=0.5)
    ax.plot([X(0), X(0)], [top, y], color=INK2, lw=0.8, zorder=6)
    ax.plot([0, W], [y, y], color=INK2, lw=0.5)
    for tk in ticks:
        ax.plot([X(tk)] * 2, [y, y + 0.03], color=INK2, lw=0.5)
        ax.text(X(tk), y + 0.15, signed(tk), ha='center', fontsize=F3_SUB, color=MUTED)
    ax.text((x0 + x1) / 2, y + 0.31, 'dz', ha='center', fontsize=F3_SUB, color=MUTED, style='italic')
    vals = t.assign(contrast=[plain_name((f, c)) for f, c in zip(t.field, t.category)])
    for n, (h, r_) in meta.items():
        vals = pd.concat([vals, pd.DataFrame([{'contrast': f'held, of {len(rows)}', 'condition': n, 'value': h},
                                              {'contrast': 'r with matched Default (all 30 effects)',
                                               'condition': n, 'value': r_}])], ignore_index=True)
    return fig, vals


def fig3_stability(out, figdir, rows=None, palette=None, name='fig3_stability'):
    rows = robust_rows(out) if rows is None else rows
    t, meta = stability_table(out, rows)
    fig, vals = fig3_draw(rows, t, meta, PALETTES[palette or FIG3_PALETTE])
    save(fig, figdir, name, vals)


# ---------------------------------------------------------------------------------------------------------------
# fig3_changes
# ---------------------------------------------------------------------------------------------------------------
def change_table(out):
    """The effects that became robust in the user-message or the reasoning condition (status new in that condition's
    replication.csv: robust in the condition, not robust in its matched default) and whose paired change test had
    q < CHANGE_Q (difference_in_differences.csv: t-test of the per-prompt differences of differences, BH over the 30
    effects). Each side's dz comes from default_robust_matched.csv and condition_robust_matched.csv (same models,
    languages and prompts). The new effects with q >= CHANGE_Q are printed, not drawn."""
    base = out / 'stage2_conditions' / 'vs_default'
    sc = pd.read_csv(out / 'stage2_conditions' / 'scorecard.csv')
    sc = sc[sc.instrument == 'gptoss'].set_index('condition')
    recs, meta = [], {}
    for key, name in CHANGE_CONDITIONS:
        rep = pd.read_csv(base / key / 'replication.csv')
        cm = pd.read_csv(base / key / 'condition_robust_matched.csv')
        dm = pd.read_csv(base / key / 'default_robust_matched.csv')
        did = pd.read_csv(base / key / 'difference_in_differences.csv')
        new = rep[rep.status == 'new']
        assert len(new) == sc.loc[key, 'new'], (key, len(new))
        for _, r in new.iterrows():
            c, d, x = pick(cm, r).iloc[0], pick(dm, r).iloc[0], pick(did, r).iloc[0]
            if not x.q < CHANGE_Q:
                print(f'fig3_changes: {name}, {plain_name((r.field, r.category))} on {r.metric} became robust; '
                      f'change q = {x.q:.2f}, left out')
                continue
            assert abs(c['mean'] - r.mean_condition) < 1e-9, (key, r.category)
            assert abs(d['mean'] - r.mean_default) < 1e-9, (key, r.category)
            assert abs(x.difference - (c['mean'] - d['mean'])) < 1e-9 and c.n_prompts == d.n_prompts == x.n_prompts
            assert c.tier in ROBUST and d.tier not in ROBUST, (key, r.category, r.metric)
            assert np.sign(c.dz - d.dz) == np.sign(x.difference), (key, r.category, r.metric)   # dot side = colour
            recs.append(dict(condition=name, field=r.field, category=r.category, metric=r.metric,
                             direction='positive' if x.difference > 0 else 'negative',
                             default_dz=d.dz, default_tier=d.tier, condition_dz=c.dz, condition_tier=c.tier,
                             default_mean=d['mean'], condition_mean=c['mean'], change=x.difference,
                             change_ci_low=x.ci_low, change_ci_high=x.ci_high, change_dz=x.dz, change_q=x.q,
                             n_prompts=int(c.n_prompts), models=int(sc.loc[key, 'models']),
                             languages=int(sc.loc[key, 'languages'])))
        meta[name] = dict(models=int(sc.loc[key, 'models']), languages=int(sc.loc[key, 'languages']))
    t = pd.DataFrame(recs)
    t['move'] = (t.condition_dz - t.default_dz).abs()
    return t, meta


def change_sub(key, metric):
    """A row label's second line: the rating, then 'low − high' after a linear trend."""
    expl = NAMES[key][2]
    return f'{metric} · {expl}' if expl else metric


def change_label(ax, x, yc, key, metric):
    """Two label lines centred on yc, starting at x: the contrast as row_label draws it (name in semibold, qualifier in
    italics on the same baseline), then change_sub in muted type."""
    name, qual, _ = NAMES[key]
    measure = lambda s, size, **kw: str_width(ax.figure, s, size, **kw)
    y1 = yc - LINE2 / 2 - 0.003                                         # cap tops and descenders equally far from
    yb = y1 + baseline_drop(LAB, weight=600)                            # the rules; the canvas's y runs downward
    ax.text(x, yb, name, fontsize=LAB, color=INK, weight=600, va='baseline')
    if qual:
        ax.text(x + measure(name, LAB, weight=600) + name_gap(measure, LAB), yb, qual, fontsize=LAB, color=INK,
                style='italic', va='baseline')
    ax.text(x, y1 + LINE2, change_sub(key, metric), fontsize=SUB, color=MUTED, va='center')


def change_mark(ax, xd, xc, yc, col):
    """The default's dz as an ink tick, the condition's dz as a dot in col (POS for a positive change, NEG for a
    negative one), and a tinted line between them."""
    ax.plot([xd, xc], [yc, yc], color=tint(col, CHANGE_LINE_TINT), lw=2.0, solid_capstyle='butt', zorder=2)
    ax.plot([xd, xd], [yc - 0.055, yc + 0.055], color=INK, lw=1.4, solid_capstyle='butt', zorder=3)
    ax.plot(xc, yc, 'o', ms=5.4, mfc=col, mec='white', mew=0.6, zorder=4)


def fig3_changes_draw(t, meta, layout='column'):
    """fig3_changes on a new figure; returns the figure and its values table. layout 'column': the two panels stacked
    at column width, tick labels under the lower panel only; 'wide': side by side at text width (figure*), each panel
    with its own axis directly under its rows."""
    wide = layout == 'wide'
    assert layout in ('column', 'wide'), layout
    W = TEXT_W if wide else COL_W
    gap = 0.30                                                          # wide: room between the panels
    PW = (W - gap) / 2 if wide else W                                   # panel width
    RH, TB = 0.285, 0.24                                                # row (two label lines); title band (title,
    names = [n for _, n in CHANGE_CONDITIONS]                           # then the ink rule)
    m = plt.figure(figsize=(W, 1))                                      # only to measure text
    tw = lambda s, size, **kw: str_width(m, s, size, **kw)

    def label_w(r):
        name, qual, _ = NAMES[(r.field, r.category)]
        head = tw(name, LAB, weight=600) + (name_gap(tw, LAB) + tw(qual, LAB, style='italic') if qual else 0.0)
        return max(head, tw(change_sub((r.field, r.category), r.metric), SUB))

    lab_w = max(label_w(r) for _, r in t.iterrows())
    step = 0.5                                                          # ticks every 0.5 dz
    v = np.r_[t.default_dz, t.condition_dz]
    ticks = np.round(np.arange(np.ceil(min(v.min(), 0) / step), np.floor(max(v.max(), 0) / step) + 1) * step, 1)
    lo, hi = min(v.min() - 0.08, ticks[0]), max(v.max() + 0.08, ticks[-1])
    tick_w = [tw(signed(tk), SUB) for tk in ticks]
    plt.close(m)
    panels = {n: t[t.condition == n].sort_values('move', ascending=False) for n in names}
    k0 = 0.10                                                           # centre of the key line
    y0 = k0 + 0.13                                                      # top of the first title band
    tops, axis_y = {}, {}                                               # per panel: (left, top); axis line
    for k, n in enumerate(names):
        px, ty = (k * (PW + gap), y0) if wide else (0.0, (axis_y[names[k - 1]] + 0.14) if k else y0)
        tops[n] = (px, ty)
        axis_y[n] = ty + TB + RH * len(panels[n])
    H = max(axis_y.values()) + 0.19                                    # the band under an axis holds tick labels only
    fig, ax = canvas(W, H)
    ax.plot([0.05] * 2, [k0 - 0.055, k0 + 0.055], color=INK, lw=1.4, solid_capstyle='butt')   # key: the tick alone;
    ax.text(0.13, k0, 'Default condition', fontsize=SUB, color=MUTED, va='center')           # the caption has the rest
    values = []
    for k, n in enumerate(names):
        px, ty = tops[n]
        x0, x1 = px + lab_w + 0.14, px + PW - 0.10
        X = lambda v_, x0=x0, x1=x1: x0 + (v_ - lo) / (hi - lo) * (x1 - x0)
        room = min(X(b) - X(a) - (wa + wb) / 2 for a, b, wa, wb in zip(ticks, ticks[1:], tick_w, tick_w[1:]))
        assert room >= 0.04, f'fig3_changes: tick labels {room:.3f} in apart'
        yb = ty + 0.12 + baseline_drop(LAB, weight=600)
        ax.text(px, yb, n, fontsize=LAB, color=INK, weight=600, va='baseline')
        note = f"{meta[n]['models']} models × {meta[n]['languages']} languages"
        note_x = px + str_width(fig, n, LAB, weight=600) + 0.10
        ax.text(note_x, yb, note, fontsize=SUB, color=MUTED, va='baseline')
        if wide or k == 0:                                              # axis title on top, once per column of plots
            dz_w = str_width(fig, 'dz', SUB, style='italic')
            assert note_x + str_width(fig, note, SUB) + 0.15 <= (x0 + x1 - dz_w) / 2, 'fig3_changes: dz hits title'
            ax.text((x0 + x1) / 2, yb, 'dz', ha='center', fontsize=SUB, color=MUTED, style='italic', va='baseline')
        y_rule = y = ty + TB
        ax.plot([px, px + PW], [y, y], color=INK, lw=0.9)
        for _, r in panels[n].iterrows():
            yc = y + RH / 2
            change_label(ax, px, yc, (r.field, r.category), r.metric)
            change_mark(ax, X(r.default_dz), X(r.condition_dz), yc, POS if r.direction == 'positive' else NEG)
            values.append({'contrast': plain_name((r.field, r.category)), **r.to_dict()})
            y += RH
            ax.plot([px, px + PW], [y, y], color=RULE, lw=0.5)
        ya = axis_y[n]
        ax.plot([X(0)] * 2, [y_rule, ya], color=CHANGE_ZERO, lw=0.8, zorder=1)   # lighter than the ink ticks
        ax.plot([px, px + PW], [ya, ya], color=INK2, lw=0.5)
        labelled = wide or n == names[-1]                               # column: tick labels once, at the bottom
        for tk in ticks:
            ax.plot([X(tk)] * 2, [ya, ya + 0.03], color=INK2, lw=0.5)
            if labelled:
                ax.text(X(tk), ya + 0.15, signed(tk), ha='center', fontsize=SUB, color=MUTED)
    return fig, pd.DataFrame(values)


def fig3_changes(out, figdir, layout='column', name=None):
    """layout 'column' writes fig3_changes_column, 'wide' writes fig3_changes (unless name is given)."""
    t, meta = change_table(out)
    fig, vals = fig3_changes_draw(t, meta, layout)
    save(fig, figdir, name or ('fig3_changes' if layout == 'wide' else 'fig3_changes_column'), vals)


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
    fig3_changes(out, figdir, layout='column')
    fig3_changes(out, figdir, layout='wide')
    fig4_liwc(out, figdir)


if __name__ == '__main__':
    main()
