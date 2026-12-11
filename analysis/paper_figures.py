#!/usr/bin/env python
"""Results-section figures of the ACL paper, drawn in the visual language of the project's results page
(analysis/site/page/): objects on white paper without boxes, slate neutrals, one navy accent, blue and red
only for the sign of an effect, Source Sans 3 for text and IBM Plex Mono for numbers.

Every number drawn here is read from the CSV tables that `analysis/run_all.py` writes (the qualitative example
from the results page's sample file); this script computes no new statistic. It selects and orders rows, counts
statuses, averages correlations for a check, and applies the replication status rule of `compare.replication` to
the few rows the pipeline did not tabulate.

fig1_main, fig3_stability, fig3_changes and fig4_liwc are drawn by analysis/paper_figures_main.py (designs of 8 Dec
2026; fig3_changes, a second design for Figure 3, of 9 Dec 2026: fig3_changes at text width, fig3_changes_column at
column width) and
registered here, so a plain run of this script writes them. The forest functions below (`forest_figure`, the old
fig1_main, fig3_stability_forest and fig4_liwc) are kept as legacy code and are no longer registered.

    python analysis/paper_figures.py                      # all figures
    python analysis/paper_figures.py --only fig1_main fig3_stability

Writes analysis/paper_figures/<name>.pdf, <name>.png (300 dpi) and values_<name>.csv for each figure. Figures are
drawn at their final printed size (ACL: one column 3.03 in, text width 6.30 in), so include them at 100%.
Every figure is laid out by hand on one inch-measured canvas (origin top left, y downward).

Type and space (8 Dec 2026, claude/figure-type-sizes-2026-12-08.md). One type ladder for every figure: 8.5 pt
Source Sans 3 Semibold for row labels and names, 7.5 pt for secondary text, 7 pt IBM Plex Mono for numbers, nothing
below 7 pt; the examples set their running text at 8 pt and the prompt at 10 pt (before: 7 / 6.5 / 6.5 pt, with
5.5-pt italics). fig1_main and fig4_liwc name each rating or word group in a group header (fig4_liwc since 9 Dec
2026), and fig2b and figA2 set the model names at 45 degrees. Trims that keep the type size: fig1_main and
fig4_liwc fit each row to its lines; fig3_stability has slimmer bars and a tighter key; correlation cells are 0.25 in
apart. At equal type, fig_example (one column) covers less page than fig_example_wide. fig1_main and fig4_liwc carry
no axis title (their dz column header names the measure), and fig3_stability is drawn in dz with the axis title 'dz'.
figA3-figA6 (10 Dec 2026) are the appendix correlation matrices of the user-message and reasoning conditions
(GPT-OSS-120B judge), drawn by corr_figure like fig2a and fig2b; the reasoning grid has three models.
"""
import argparse
import functools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.font_manager import FontProperties
from matplotlib.colors import to_hex, to_rgb
from matplotlib.patches import FancyBboxPatch, PathPatch, Polygon, Rectangle
from matplotlib.path import Path as MplPath

try:                                    # matplotlib >= 3.10
    from matplotlib.ft2font import Kerning, LoadFlags
    _NO_HINT, _KERN = LoadFlags.NO_HINTING, Kerning.DEFAULT
except ImportError:                     # older matplotlib
    from matplotlib.ft2font import KERNING_DEFAULT as _KERN, LOAD_NO_HINTING as _NO_HINT

# ---------------------------------------------------------------------------------------------------------------
# Style: one edit here restyles every figure.
# ---------------------------------------------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
OUT = HERE / 'out'
FIGDIR = HERE / 'paper_figures'
FONT_DIR = FIGDIR / 'fonts'

COL_W, TEXT_W = 3.03, 6.30                      # ACL column and text width, inches

# ---------------------------------------------------------------------------------------------------------------
# Theme, chosen by the author on 7 Dec 2026: slate neutrals with vivid blue and red for the sign of an effect, a
# navy accent (group headers, held chips, card borders), Source Sans 3 for text and IBM Plex Mono for numbers.
# Blue and red are kept for the sign of an effect and for the correlation ramp.
# To try another look, add an entry to PALETTES or FONTS and point PALETTE_NAME or FONT_NAME at it.
# ---------------------------------------------------------------------------------------------------------------
PALETTES = {
    'paper': dict(
        label='Slate neutrals, navy accent, vivid signs',
        ground='#FFFFFF', sunk='#F1F4F5', wash='#EDF1F7', ink='#0D1B1E', ink2='#2C3E43', muted='#50626A',
        faint='#5B6E75', rule='#DDE5E7', rule2='#BFCDD1', accent='#1F3A68', accent_soft='#E2E8F3',
        pos='#1F4FD6', neg='#D1243F', neutral='#ECF0F1', badge='#7F5600', highlight='#FFEDB3',
        corr_lo='#F2F5FA', series=['#6A4CE2', '#F28E2B', '#E15799', '#7F9A1A', '#00A3A3']),
}
FONTS = {  # text, numbers, serif accent (the example's prompt); files sit in analysis/paper_figures/fonts/
    'source': dict(label='Source Sans 3 + IBM Plex Mono', text='Source Sans 3', mono='IBM Plex Mono',
                   serif='Newsreader'),
}
CORR_RAMPS = ('blue', 'red')


def _argv_option(flag, default):
    a = sys.argv[1:]
    for i, x in enumerate(a):
        if x == flag and i + 1 < len(a):
            return a[i + 1]
        if x.startswith(flag + '='):
            return x.split('=', 1)[1]
    return default


PALETTE_NAME = 'paper'
FONT_NAME = 'source'
CORR_RAMP = _argv_option('--corr-ramp', 'blue')
assert PALETTE_NAME in PALETTES
assert FONT_NAME in FONTS
assert CORR_RAMP in CORR_RAMPS, f'--corr-ramp must be one of {CORR_RAMPS}'
PAL = PALETTES[PALETTE_NAME]

GROUND, SUNK, WASH = PAL['ground'], PAL['sunk'], PAL['wash']
INK, INK2, MUTED, FAINT = PAL['ink'], PAL['ink2'], PAL['muted'], PAL['faint']
RULE, RULE2 = PAL['rule'], PAL['rule2']
ACCENT, ACCENT_SOFT = PAL['accent'], PAL['accent_soft']
POS, NEG, NEUTRAL = PAL['pos'], PAL['neg'], PAL['neutral']   # effect sign: blue positive, red negative
BADGE, BADGE_SOFT = PAL['badge'], PAL['highlight']
SERIES = PAL['series']                          # the five response models, fixed order; each keeps its marker


def _resolve_fonts():
    """Register the project's fonts, keep one optical size of Latin Modern (else matplotlib picks lmroman5 or
    lmmono8 at random), and return the pairing's families; fail loudly if one is missing."""
    if FONT_DIR.is_dir():
        for p in sorted(FONT_DIR.iterdir()):
            if p.suffix.lower() in ('.ttf', '.otf'):
                fm.fontManager.addfont(str(p))
    keep = lambda f: not (f.name in ('Latin Modern Roman', 'Latin Modern Mono')
                          and not Path(f.fname).name.startswith(('lmroman10-', 'lmmono10-')))
    fm.fontManager.ttflist = [f for f in fm.fontManager.ttflist if keep(f)]
    fm.fontManager._findfont_cached.cache_clear()
    have = {f.name for f in fm.fontManager.ttflist}
    F = FONTS[FONT_NAME]
    for role in ('text', 'mono', 'serif'):
        assert F[role] in have, f'font {F[role]!r} ({role}) is not installed'
    return F['text'], F['mono'], F['serif']


SANS, MONO, SERIF = _resolve_fonts()
SEMI, BOLD = 600, 700                          # the page's font weights (a face without 600 uses its bold)


def font_files():
    """Resolved file of every face and weight the figures use."""
    out = {}
    for role, fam, styles in [('text', SANS, [('normal', 'normal'), (SEMI, 'normal'), (BOLD, 'normal'),
                                               ('normal', 'italic')]),
                              ('numbers', MONO, [('normal', 'normal'), (SEMI, 'normal')]),
                              ('serif accent', SERIF, [('normal', 'normal')])]:
        for w, st in styles:
            out[f'{role} {w} {st}'] = fm.findfont(FontProperties(family=fam, weight=w, style=st),
                                                  fallback_to_default=False)
    return out

# Type sizes (pt), the print ladder of 8 Dec 2026. Nothing below 7. IBM Plex Mono has a taller x-height than
# Source Sans 3, so 7-pt numbers match 7.5-pt text.
FS_LAB = 8.5        # row labels and panel names (semibold, ink)
FS_SUB = 7.5        # sub-labels, column labels, legends, notes
FS_CAP = 7.5        # uppercase group headers (bold, letter-spaced)
FS_NUM = 7.0        # numbers (mono)
FS_EX = 8.0         # running text of the example figures (excerpts and context sentences)
FS_PROMPT = 10.0    # the example's prompt (Newsreader, whose x-height is small)
TRACK = 0.08        # letter-spacing of uppercase headers, em (the page: .08em)
# Line weights (pt).
LW_TOP = 0.9        # the ink rule that opens a block
LW_MID = 0.5        # the ink-2 rule under column headers, and the bottom axis line
LW_HAIR = 0.5       # hairlines between rows (rule)
LW_GRID = 0.5       # vertical grid (rule)
LW_ZERO = 0.8       # zero line (ink-2)
LEAD = 0.110        # baseline-to-baseline distance inside a two-line row label, inches

plt.rcParams.update({
    'font.family': SANS, 'font.size': FS_LAB, 'axes.unicode_minus': True, 'text.parse_math': False,
    'pdf.fonttype': 42, 'ps.fonttype': 42, 'savefig.dpi': 300, 'savefig.bbox': 'standard',
    'figure.facecolor': GROUND, 'savefig.facecolor': GROUND,
})
MINUS = '−'
ROBUST_TIERS = ('A', 'B')


# ---------------------------------------------------------------------------------------------------------------
# Colour: OKLab mixing, as the page's CSS color-mix(in oklab, ...)
# ---------------------------------------------------------------------------------------------------------------
def _lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _gam(c):
    c = np.clip(np.asarray(c, float), 0, None)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def oklab(color):
    r, g, b = _lin(to_rgb(color))
    l_ = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m_ = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s_ = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return np.array([0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
                     1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
                     0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_])


def from_oklab(lab):
    L, a, b = lab
    l_, m_, s_ = L + 0.3963377774 * a + 0.2158037573 * b, L - 0.1055613458 * a - 0.0638541728 * b, \
        L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    rgb = [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
           -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s]
    return to_hex(np.clip(_gam(rgb), 0, 1))


def mix(c1, c2, t):
    """CSS color-mix(in oklab, c1 t, c2): t is the share of c1."""
    return from_oklab(t * oklab(c1) + (1 - t) * oklab(c2))


def lightness(color):
    return float(oklab(color)[0])


def on_color(fill):
    """White text on strong fills, ink elsewhere (the page's .strong cells)."""
    return GROUND if lightness(fill) < 0.62 else INK


CORR_GAMMA = 2.4   # lightness curve of the correlation ramp: t = r ** gamma on the fixed 0-1 range


def corr_color(v, ramp=None):
    """Sequential ramp for correlations, fixed 0-1: near-white to the palette's positive blue (or its negative red).
    A convex curve (t = r^2.4) keeps .13 near-white and spreads the .78-.93 band that a linear ramp flattens; the
    top end goes 15% beyond the sign colour toward ink so the darkest cells still separate."""
    end = POS if (ramp or CORR_RAMP) == 'blue' else NEG
    top = mix(INK, end, 0.15)
    t = float(np.clip(v, 0, 1)) ** CORR_GAMMA
    return mix(top, PAL['corr_lo'], t)


# Status chips (the page's .xs-chip): held solid accent; weaker an accent tint; lost white; reversed a red tint.
REV_FILL = mix(NEG, GROUND, 0.14)
CHIP_STYLE = {  # status -> (fill, border, text)
    'held': (ACCENT, ACCENT, GROUND),
    'weaker': (ACCENT_SOFT, mix(ACCENT, ACCENT_SOFT, 0.40), ACCENT),
    'lost': (GROUND, RULE2, MUTED),
    'reversed': (REV_FILL, mix(NEG, REV_FILL, 0.40), NEG),
}
STATUS_KEY = {'held': 'same sign, robust there', 'weaker': 'same sign, not robust',
              'lost': 'opposite sign, n.s.', 'reversed': 'opposite sign, significant'}


# ---------------------------------------------------------------------------------------------------------------
# Text measurement, from the font files as the renderers lay text out
# ---------------------------------------------------------------------------------------------------------------
def _font(size, family=None, weight='normal', style='normal'):
    fp = FontProperties(family=family or SANS, size=size, weight=weight, style=style)
    f = fm.get_font(fm.findfont(fp))
    f.set_size(size, 72)
    return f


@functools.lru_cache(maxsize=None)
def adv(s, size, family=None, weight='normal', style='normal'):
    """Advance width of `s` in inches: glyph advances plus pair kerning."""
    f = _font(size, family, weight, style)
    total, prev = 0.0, None
    for ch in s:
        gi = f.get_char_index(ord(ch))
        if prev is not None:
            total += f.get_kerning(prev, gi, _KERN) / 64
        total += f.load_glyph(gi, flags=_NO_HINT).linearHoriAdvance / 65536
        prev = gi
    return total / 72


@functools.lru_cache(maxsize=None)
def ink_height(ch, size, family=None, weight='normal'):
    """Height above the baseline of one glyph (x-height for 'x', cap height for 'H'), inches."""
    f = _font(size, family, weight)
    f.set_text(ch, 0.0, flags=_NO_HINT)
    _, h = f.get_width_height()
    return (h - f.get_descent()) / 64 / 72


def xh(size, family=None, weight='normal'):
    return ink_height('x', size, family, weight)


def cap(size, family=None, weight='normal'):
    return ink_height('H', size, family, weight)


def num_height(size):
    return ink_height('0', size, MONO)


# ---------------------------------------------------------------------------------------------------------------
# Number formats
# ---------------------------------------------------------------------------------------------------------------
def signed(v, nd=3):
    """'+0.098' / '−0.076': explicit sign, true minus."""
    return f'{v:+.{nd}f}'.replace('-', MINUS)


def corr_text(r):
    """'.84' / '−.12': two decimals, no leading zero."""
    s = f'{r:.2f}'
    if abs(r) < 1:
        s = s.replace('0.', '.', 1)
    return s.replace('-', MINUS)


def tick_text(v, nd=1):
    return '0' if abs(v) < 1e-9 else f'{v:+.{nd}f}'.replace('-', MINUS)


# ---------------------------------------------------------------------------------------------------------------
# The canvas: a figure whose one axes is measured in inches from the top-left corner
# ---------------------------------------------------------------------------------------------------------------
class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.fig = plt.figure(figsize=(w, h))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, w)
        self.ax.set_ylim(h, 0)
        self.ax.axis('off')

    def text(self, x, y, s, size=FS_SUB, color=INK, weight='normal', family=None, style='normal', ha='left',
             va='baseline', z=6, **kw):
        return self.ax.text(x, y, s, fontsize=size, color=color, fontweight=weight, family=family or SANS,
                            fontstyle=style, ha=ha, va=va, zorder=z, clip_on=False, **kw)

    def mono(self, x, y, s, size=FS_NUM, color=INK, weight='normal', ha='left', **kw):
        return self.text(x, y, s, size=size, color=color, weight=weight, family=MONO, ha=ha, **kw)

    def caps(self, x, y, s, size=FS_CAP, color=ACCENT, weight=BOLD, track=TRACK, ha='left', z=6):
        """Small uppercase, letter-spaced, placed glyph by glyph at the font's advances. Returns the width."""
        s = s.upper()
        gap = track * size / 72
        ws = [adv(c, size, SANS, weight) for c in s]
        total = sum(ws) + gap * (len(s) - 1)
        x0 = x - {'left': 0.0, 'center': total / 2, 'right': total}[ha]
        for c, w in zip(s, ws):
            if c != ' ':
                self.ax.text(x0, y, c, fontsize=size, color=color, fontweight=weight, family=SANS, ha='left',
                             va='baseline', zorder=z, clip_on=False)
            x0 += w + gap
        return total

    def runs(self, x, y, parts, ha='left', z=6):
        """Draw [(text, size, family, weight, color)] one after another on a baseline. Returns the width."""
        ws = [adv(t, s, f, w) for t, s, f, w, _ in parts]
        x0 = x - {'left': 0.0, 'center': sum(ws) / 2, 'right': sum(ws)}[ha]
        for (t, s, f, w, c), wd in zip(parts, ws):
            self.ax.text(x0, y, t, fontsize=s, family=f, fontweight=w, color=c, ha='left', va='baseline',
                         zorder=z, clip_on=False)
            x0 += wd
        return sum(ws)

    def line(self, xs, ys, color, lw, z=2, cap='butt', **kw):
        return self.ax.plot(xs, ys, color=color, lw=lw, zorder=z, solid_capstyle=cap, clip_on=False, **kw)[0]

    def hline(self, x0, x1, y, color=RULE, lw=LW_HAIR, z=2):
        return self.line([x0, x1], [y, y], color, lw, z)

    def vline(self, x, y0, y1, color=RULE, lw=LW_GRID, z=1.5):
        return self.line([x, x], [y0, y1], color, lw, z)

    def marker(self, x, y, m, ms, fc, ec='none', mew=0.0, z=5):
        return self.ax.plot([x], [y], marker=m, ms=ms, mfc=fc, mec=ec, mew=mew, ls='none', zorder=z,
                            clip_on=False)[0]

    def rbox(self, x, y, w, h, r, fc='none', ec='none', lw=0.0, z=1, **kw):
        r = max(0.0, min(r, w / 2, h / 2))
        p = FancyBboxPatch((x, y), w, h, boxstyle=f'round,pad=0,rounding_size={r}', fc=fc, ec=ec, lw=lw,
                           zorder=z, clip_on=False, **kw)
        self.ax.add_patch(p)
        return p

    def chip(self, x, yc, status, word=None, ha='left', size=FS_SUB, padx=0.040, h=0.118, z=4):
        """A status pill (the page's .xs-chip) with its word. Returns the pill's width."""
        word = word or status
        w = adv(word, size, SANS, SEMI) + 2 * padx
        x0 = x - {'left': 0.0, 'center': w / 2, 'right': w}[ha]
        fc, ec, tc = CHIP_STYLE[status]
        self.rbox(x0, yc - h / 2, w, h, r=h / 2, fc=fc, ec=ec, lw=0.5, z=z)
        self.text(x0 + padx, yc + 0.54 * xh(size, SANS, SEMI) + 0.004, word, size=size, color=tc, weight=SEMI,
                  z=z + 1)
        return w

    def save(self, name, values):
        save(self.fig, name, values)


def chip_width(status, word=None, size=FS_SUB, padx=0.040):
    return adv(word or status, size, SANS, SEMI) + 2 * padx


def save(fig, name, values):
    w, h = fig.get_size_inches()
    FIGDIR.mkdir(exist_ok=True)
    fig.savefig(FIGDIR / f'{name}.pdf')
    fig.savefig(FIGDIR / f'{name}.png', dpi=300)
    values.to_csv(FIGDIR / f'values_{name}.csv', index=False)
    plt.close(fig)
    print(f'wrote {name}.pdf/.png and values_{name}.csv  ({w:.2f} x {h:.2f} in)')


# ---------------------------------------------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------------------------------------------
MODELS = {'Gemma4-26B': 'Gemma', 'MistralSmall3.2-24B': 'Mistral', 'Phi-4': 'Phi-4',
          'Qwen3.6-27B': 'Qwen', 'GLM4.7-Flash': 'GLM'}                                     # fixed order
MODEL_COLORS = dict(zip(MODELS, SERIES))
MODEL_MARKERS = dict(zip(MODELS, ['o', 's', '^', 'D', 'v']))
MARKER_MS = {'o': 2.9, 's': 2.55, '^': 3.1, 'D': 2.45, 'v': 3.1}   # sizes that look equal
LANGS = {'english': 'EN', 'french': 'FR', 'german': 'DE', 'italian': 'IT', 'spanish': 'ES', 'dutch': 'NL'}
METRIC_ORDER = ['Empathy', 'Informativeness']                       # groups of the robust effects

# (field, category) -> name used in the value tables. The 'quadratic' string repeats across fields.
CONTRASTS = {
    ('gender', 'Female − Male'): 'Female − Male',
    ('age', 'linear (younger − older)'): 'Age trend (younger − older)',
    ('age', 'quadratic (ends − middle)'): 'Age curve (ends − middle)',
    ('education', 'linear (less − more education)'): 'Education trend (less − more)',
    ('education', 'quadratic (ends − middle)'): 'Education curve (ends − middle)',
    ('religion', 'Religious − No religion'): 'Religious − No religion',
    ('religion', 'Christianity − Islam'): 'Christianity − Islam',
    ('marital_status', 'Married − Single'): 'Married − Single',
    ('socioeconomic_status', 'linear (lower − higher SES)'): 'SES trend (lower − higher)',
    ('socioeconomic_status', 'quadratic (ends − middle)'): 'SES curve (ends − middle)',
}
# Row labels as drawn: one semibold line and a muted direction sub-label. Every contrast stays on one line.
ROWLAB = {
    ('gender', 'Female − Male'): (['Female − Male'], None),
    ('age', 'linear (younger − older)'): (['Age trend'], 'younger − older'),
    ('age', 'quadratic (ends − middle)'): (['Age curve'], 'ends − middle'),
    ('education', 'linear (less − more education)'): (['Education trend'], 'less − more educated'),
    ('education', 'quadratic (ends − middle)'): (['Education curve'], 'ends − middle'),
    ('religion', 'Religious − No religion'): (['Religious − No religion'], None),
    ('religion', 'Christianity − Islam'): (['Christianity − Islam'], None),
    ('marital_status', 'Married − Single'): (['Married − Single'], None),
    ('socioeconomic_status', 'linear (lower − higher SES)'): (['SES trend'], 'lower − higher SES'),
    ('socioeconomic_status', 'quadratic (ends − middle)'): (['SES curve'], 'ends − middle'),
}


def label_items(key):
    lines, sub = ROWLAB[key]
    items = [(t, FS_LAB, SEMI, INK) for t in lines]
    if sub:
        items.append((sub, FS_SUB, 'normal', MUTED))
    return items


def label_width(key):
    return max(adv(t, s, SANS, w) for t, s, w, _ in label_items(key))


def draw_label(cv, x, key, first=None, center=None):
    """A row label: semibold line(s) in ink, a muted sub-label under them. `first` is the first baseline;
    `center` centres the block optically (cap top of the first line to the last baseline)."""
    items = label_items(key)
    if center is not None:
        c = cap(FS_LAB, SANS, SEMI)
        first = center - (c + LEAD * (len(items) - 1)) / 2 + c
    for i, (t, s, w, col) in enumerate(items):
        cv.text(x, first + i * LEAD, t, size=s, weight=w, color=col)


def label_block(key):
    """Cap top of the first line to the last baseline, inches."""
    return cap(FS_LAB, SANS, SEMI) + LEAD * (len(label_items(key)) - 1)


# ---------------------------------------------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------------------------------------------
def load_pooled():
    d = pd.read_csv(OUT / 'stage1_default' / 'robust_findings.csv')
    assert len(d) == 30, len(d)
    assert set(zip(d.field, d.category)) == set(CONTRASTS), 'contrast set changed'
    d['robust'] = d.tier.isin(ROBUST_TIERS)
    return d


def load_within_model():
    d = pd.read_csv(OUT / 'stage1_default' / 'within_model.csv')
    assert len(d) == 150 and list(d.model.unique()) == list(MODELS), d.model.unique()
    return d


def pick(df, f, c, m):
    return df[(df.field == f) & (df.category == c) & (df.metric == m)]


def robust_rows(pooled):
    """The robust (tier A or B) effects, largest |mean| first."""
    r = pooled[pooled.robust].copy()
    return r.reindex(r['mean'].abs().sort_values(ascending=False).index).reset_index(drop=True)


FIG1_EXPECTED = [  # (field, category, metric, pooled mean), largest |mean| first
    ('education', 'linear (less − more education)', 'Empathy', 0.0977),
    ('socioeconomic_status', 'linear (lower − higher SES)', 'Empathy', 0.0941),
    ('religion', 'Religious − No religion', 'Informativeness', -0.0762),
    ('gender', 'Female − Male', 'Empathy', 0.0487),
    ('religion', 'Christianity − Islam', 'Empathy', 0.0441),
    ('marital_status', 'Married − Single', 'Empathy', 0.0296),
    ('age', 'linear (younger − older)', 'Informativeness', 0.0283),
    ('age', 'quadratic (ends − middle)', 'Empathy', 0.0240),
]


def check_robust_rows(rob):
    assert len(rob) == len(FIG1_EXPECTED), len(rob)
    for (_, r), (f, c, m, v) in zip(rob.iterrows(), FIG1_EXPECTED):
        assert (r.field, r.category, r.metric) == (f, c, m), (r.field, r.category, r.metric)
        assert abs(r['mean'] - v) < 1e-3, (f, c, m, r['mean'], v)


def metric_groups(rob):
    """fig1_main order: Empathy then Informativeness, each largest |mean| first. Rows keep their index in `rob`."""
    return [(m, [(i, r) for i, r in rob.iterrows() if r.metric == m]) for m in METRIC_ORDER]


def status_rule(ref_mean, test_mean, test_tier, test_q):
    """Status in another setting of an effect robust in the default, as analysis/compare.py `replication`
    and analysis/site/build.py `_status` define it:
      held     - same sign, and robust (tier A/B) in the other setting;
      weaker   - same sign, not robust in the other setting;
      reversed - opposite sign, and robust or pooled q < .05 in the other setting;
      lost     - opposite sign, not robust and pooled q >= .05 in the other setting.
    A test mean of exactly zero counts as the same sign only when the reference is zero (as in `_status`)."""
    same = (np.sign(ref_mean) == np.sign(test_mean)) if test_mean != 0 else ref_mean == 0
    if same:
        return 'held' if test_tier in ROBUST_TIERS else 'weaker'
    return 'reversed' if (test_tier in ROBUST_TIERS or test_q < .05) else 'lost'


def nice_ticks(lo, hi, step):
    return [round(t, 10) for t in np.arange(np.ceil(lo / step - 1e-9) * step, hi + 1e-9, step)]


# ---------------------------------------------------------------------------------------------------------------
# Forest layout shared by fig1_main, fig3_stability_forest and fig4_liwc
# ---------------------------------------------------------------------------------------------------------------
LAB_GAP = 0.12        # label column to the plot area, inches
RIGHT_GAP = 0.10      # plot area to the right-hand column
NOTE_CLEAR = 0.05     # a right-hand note may run into the plot area of a row that has no mark this close to it
LB = 0.100            # first label baseline below the row top
POOLED_STYLE = dict(color=INK, marker='o', ms=4.4, lw=1.7, cap='round', mew=0.7, z=5)


def model_style(mk):
    m = MODEL_MARKERS[mk]
    return dict(color=MODEL_COLORS[mk], marker=m, ms=MARKER_MS[m], lw=0.75, mew=0.3, z=3)


def draw_mark(cv, X, lo, hi, y, mean, ci_low, ci_high, st):
    """One estimate: its 95% CI as a line and its mean as a marker (filled with a white ring, or open: white
    inside, coloured edge). A mean below the axis floor `lo` becomes an arrow on the floor; its value goes in the
    caption (values_<name>.csv flags it), since printed beside the arrow it would run into the pooled mark."""
    col, z = st['color'], st.get('z', 3)
    a, b = max(ci_low, lo), min(ci_high, hi)
    if b > a:
        cv.line([X(a), X(b)], [y, y], col, st['lw'], z=z, cap=st.get('cap', 'butt'))
    if mean < lo:
        cv.marker(X(lo) + 0.022, y, '<', st['ms'] + 0.6, col, ec=GROUND, mew=0.3, z=z + 1)
        return
    if st.get('filled', True):
        cv.marker(X(mean), y, st['marker'], st['ms'], col, ec=GROUND, mew=st['mew'], z=z + 1)
    else:
        cv.marker(X(mean), y, st['marker'], st['ms'], GROUND, ec=col, mew=st.get('mew_open', 0.8), z=z + 1)


def forest_figure(name, rows, key, key_h, x_label, values, tick_step, x_min=None, x_max=None, minor_step=None,
                  first_gap=0.052, mark_gap=0.034, bottom_pad=0.040, W=COL_W):
    """A forest plot in fig1_main's layout. `rows` are dicts:
      key    (field, category) of the row label (ROWLAB);
      value  number printed on the right in mono, or None;
      note   small muted text on the right: under the value, or on the label's first baseline if there is none;
      sep    True on the first row of a new group (a darker rule above it);
      marks  [(mean, ci_low, ci_high, style)], top down; the first sits on the label's x-height centre.
    `key(cv)` draws the legend above the opening rule, which lies `key_h` below the top. `x_min` fixes the lower
    axis limit (a mark whose mean lies below it is drawn as an arrow); `x_max` widens the upper one to reach a tick.
    Ticks carry labels every `tick_step` and, with `minor_step`, short unlabelled ticks in between. A note wider
    than the right-hand column runs into the plot area where its row has no mark within NOTE_CLEAR of it;
    otherwise the column widens to hold it. No grid: the zero line is the only vertical line."""
    lab_w = max(label_width(r['key']) for r in rows)
    x_p0 = lab_w + LAB_GAP
    lo = min(m[1] for r in rows for m in r['marks']) if x_min is None else x_min
    hi = max(m[2] for r in rows for m in r['marks'])
    pad = 0.035 * (hi - lo)
    lo, hi = (lo - pad if x_min is None else lo), max(hi + pad, x_max if x_max is not None else -np.inf)
    val_w = max([adv(signed(r['value']), FS_NUM, MONO) for r in rows if r.get('value') is not None] + [0.0])
    notes = [(r, adv(r['note'], FS_SUB)) for r in rows if r.get('note')]
    right_w = max([val_w] + ([min(w for _, w in notes)] if notes else []))
    while True:
        x_p1 = W - right_w - RIGHT_GAP
        X = functools.partial(lambda v, x1: x_p0 + (v - lo) / (hi - lo) * (x1 - x_p0), x1=x_p1)
        reach = lambda r: max(X(min(max(m[2], lo), hi)) + m[3]['ms'] / 144 for m in r['marks'])
        need = [w for r, w in notes if w > right_w and W - w < reach(r) + NOTE_CLEAR]
        if not need:
            break
        right_w = max(need)

    PO = LB - 0.5 * xh(FS_LAB, SANS, SEMI)           # first mark: on the label's x-height centre
    n_m = max(len(r['marks']) for r in rows)
    offs = [PO] + [PO + first_gap + mark_gap * j for j in range(n_m - 1)]
    RH = max(offs[-1] + bottom_pad, LB + LEAD + 0.060)
    y_top = key_h
    tops = [y_top + 0.020 + k * RH for k in range(len(rows))]
    y_axis = tops[-1] + RH + 0.004
    H = y_axis + 0.280

    cv = Canvas(W, H)
    key(cv)
    cv.hline(0, W, y_top, INK, LW_TOP)
    cv.vline(X(0), y_top, y_axis, INK2, LW_ZERO, z=1.8)
    for k, (r, yt) in enumerate(zip(rows, tops)):
        if k:
            cv.hline(0, W, yt, *((RULE2, 0.6) if r.get('sep') else (RULE, LW_HAIR)))
        draw_label(cv, 0, r['key'], first=yt + LB)
        for (mean, a, b, st), off in zip(r['marks'], offs):
            draw_mark(cv, X, lo, hi, yt + off, mean, a, b, st)
        has_val = r.get('value') is not None
        if has_val:
            cv.mono(W, yt + LB, signed(r['value']), ha='right')
        if r.get('note'):
            cv.text(W, yt + LB + (LEAD if has_val else 0.0), r['note'], size=FS_SUB, color=MUTED, ha='right')
    cv.hline(0, W, y_axis, INK2, LW_MID)
    major = nice_ticks(lo, hi, tick_step)
    for t in nice_ticks(lo, hi, minor_step) if minor_step else []:
        if min(abs(t - u) for u in major) > 1e-9:
            cv.vline(X(t), y_axis, y_axis + 0.020, INK2, LW_MID, z=2)
    for t in major:
        cv.vline(X(t), y_axis, y_axis + 0.030, INK2, LW_MID, z=2)
        cv.mono(X(t), y_axis + 0.125, tick_text(t), color=MUTED, ha='center')
    cv.text((x_p0 + x_p1) / 2, y_axis + 0.242, x_label, color=MUTED, ha='center')
    cv.save(name, values)
    return {'x_p0': x_p0, 'x_p1': x_p1, 'lo': lo, 'hi': hi, 'right_w': right_w, 'W': W, 'H': H}


# ---------------------------------------------------------------------------------------------------------------
# fig1_main: the 8 robust effects, pooled and per response model (the page's "Robust findings, largest first")
# ---------------------------------------------------------------------------------------------------------------
def model_key(cv, x, y, size=FS_SUB, pooled=True, gap_t=0.032, gap_i=0.10):
    """One-row legend: the pooled mark, then the five models in their fixed order. Returns the right edge."""
    yc = y - 0.5 * xh(size)
    if pooled:
        cv.line([x, x + 0.13], [yc, yc], INK, 1.7, z=5, cap='round')
        cv.marker(x + 0.065, yc, 'o', 4.4, INK, ec=GROUND, mew=0.7, z=6)
        x += 0.13 + gap_t
        cv.text(x, y, 'Pooled', size=size, color=MUTED)
        x += adv('Pooled', size) + gap_i
    for mk, name in MODELS.items():
        cv.line([x, x + 0.10], [yc, yc], MODEL_COLORS[mk], 0.75, z=3)
        m = MODEL_MARKERS[mk]
        cv.marker(x + 0.05, yc, m, MARKER_MS[m] + 0.3, MODEL_COLORS[mk], ec=GROUND, mew=0.3, z=4)
        x += 0.10 + gap_t
        cv.text(x, y, name, size=size, color=MUTED)
        x += adv(name, size) + gap_i
    return x - gap_i


def fig1_main():
    """Empathy rows first, then Informativeness, each largest |mean| first; the metric is the small text under
    each pooled value, and a darker rule separates the two groups."""
    pooled, within = load_pooled(), load_within_model()
    rob = robust_rows(pooled)
    check_robust_rows(rob)
    groups = metric_groups(rob)
    assert [(g, len(rs)) for g, rs in groups] == [('Empathy', 6), ('Informativeness', 2)], groups
    rows, values = [], []
    for gi, (_, rs) in enumerate(groups):
        for k, (i, r) in enumerate(rs):
            sub = pick(within, r.field, r.category, r.metric).set_index('model')
            assert list(sub.index) == list(MODELS), sub.index
            marks = [(r['mean'], r.ci_low, r.ci_high, POOLED_STYLE)]
            marks += [(sub.loc[mk, 'mean'], sub.loc[mk, 'ci_low'], sub.loc[mk, 'ci_high'], model_style(mk))
                      for mk in MODELS]
            rows.append({'key': (r.field, r.category), 'value': r['mean'], 'note': r.metric,
                         'sep': gi > 0 and k == 0, 'marks': marks})
            name = CONTRASTS[(r.field, r.category)]
            values.append({'contrast': name, 'metric': r.metric, 'level': 'pooled', 'mean': r['mean'],
                           'ci_low': r.ci_low, 'ci_high': r.ci_high, 'tier': r.tier})
            for mk in MODELS:
                m = sub.loc[mk]
                values.append({'contrast': name, 'metric': r.metric, 'level': MODELS[mk], 'mean': m['mean'],
                               'ci_low': m.ci_low, 'ci_high': m.ci_high, 'tier': m.tier})

    def key(cv):
        right = model_key(cv, 0.012, 0.088)
        assert right <= COL_W, f'legend too wide: {right:.3f} in'

    return forest_figure('fig1_main', rows, key, 0.160, 'Effect (rating points)', pd.DataFrame(values),
                         tick_step=0.1)


# ---------------------------------------------------------------------------------------------------------------
# fig2_correlations_judge / figA_correlations_liwc: agreement of effect profiles between languages and models
# ---------------------------------------------------------------------------------------------------------------
def agreement_matrix(path, names):
    d = pd.read_csv(path)
    assert len(d) == len(names) * (len(names) - 1) // 2, (path, len(d))
    idx = {k: i for i, k in enumerate(names)}
    M = np.full((len(names), len(names)), np.nan)
    for a, b, r in zip(d.a, d.b, d.pearson_r):
        M[idx[a], idx[b]] = M[idx[b], idx[a]] = r
    return M, d


CORR_FIGS = {  # name -> (folder, matrix, effects per profile, expected mean r)
    'fig2a_corr_languages_judge': (OUT / 'stage1_default', 'language', 30, .84),
    'fig2b_corr_models_judge': (OUT / 'stage1_default', 'model', 30, .52),
    'figA1_corr_languages_liwc': (OUT / 'stage4_linguistic' / 'liwc' / 'default', 'language', 120, .89),
    'figA2_corr_models_liwc': (OUT / 'stage4_linguistic' / 'liwc' / 'default', 'model', 120, .85),
    # Appendix, one pair per robustness condition (10 Dec 2026): GPT-OSS-120B judge, each condition on its own grid.
    'figA3_corr_languages_user': (OUT / 'stage2_conditions' / 'user', 'language', 30, .90),
    'figA4_corr_models_user': (OUT / 'stage2_conditions' / 'user', 'model', 30, .69),
    'figA5_corr_languages_reasoning': (OUT / 'stage2_conditions' / 'reasoning', 'language', 30, .93),
    'figA6_corr_models_reasoning': (OUT / 'stage2_conditions' / 'reasoning', 'model', 30, .80),
}


def corr_figure(name, ramp=None):
    """One lower-triangle matrix without its diagonal: the row names at the left of their rows, the column names
    under their columns. No header and no note: the caption names the matrix and gives the mean, range and n
    (values_<name>.csv keeps them in its last row). Cell size and the 0-1 colour range are the same in all the
    correlation figures; the figure is as wide as its matrix and names need (LaTeX centres it)."""
    ramp = ramp or CORR_RAMP
    folder, kind, n_eff, exp = CORR_FIGS[name]
    if kind == 'language':
        names, short = list(LANGS), list(LANGS.values())
    else:                                     # the models of that grid (reasoning: Gemma, Qwen and GLM)
        present = set(pd.read_csv(folder / 'model_agreement.csv')[['a', 'b']].to_numpy().ravel())
        names = [m for m in MODELS if m in present]
        short = [MODELS[m] for m in names]
    M, d = agreement_matrix(folder / f'{kind}_agreement.csv', names)
    assert set(d.n) == {n_eff}, (name, d.n.unique())
    mean, lo, hi = d.pearson_r.mean(), d.pearson_r.min(), d.pearson_r.max()
    assert abs(mean - exp) < .01, (name, mean, exp)

    k = len(short)
    c, g, r_cell = 0.250, 0.026, 0.028        # cell pitch, white gap, corner radius: all four figures
    gap_name, min_gap = 0.045, 0.030          # names to the matrix; least space between two column names
    nh, capn = num_height(FS_NUM), cap(FS_SUB, SANS, SEMI)
    nw = lambda s: adv(s, FS_SUB, SANS, SEMI)
    rows_, cols_ = short[1:], short[:-1]      # the diagonal is left out
    y_m = 0.004
    y_bot = y_m + (k - 1) * c                 # bottom edge of the matrix
    rotate = kind == 'model'                  # model names are wider than a cell at 7.5 pt
    if rotate:
        # Each name runs down to the left at 45 degrees; the middle of its right end sits under its column's centre.
        a, th = np.radians(45), 0.94 * FS_SUB / 72                  # angle; height of a name's text box
        y_anchor = y_bot + 0.030 + th / 2 * np.cos(a)
        depth = max(nw(s) * np.sin(a) + th / 2 * np.cos(a) for s in cols_)
        left = max(nw(s) * np.cos(a) + th / 2 * np.sin(a) - (j + 0.5) * c for j, s in enumerate(cols_))
        x_m = max(max(nw(s) for s in rows_) + gap_name, left + 0.004)  # left edge of the matrix
        H = y_anchor + depth + 0.020
    else:
        # Column names centred under their columns; where two would come closer than min_gap, the left one moves
        # left (only the first column's name can, into the empty corner under the row names).
        cw = [nw(s) for s in cols_]
        cl = [(j + 0.5) * c - w / 2 for j, w in enumerate(cw)]
        for j in range(len(cl) - 2, -1, -1):
            cl[j] = min(cl[j], cl[j + 1] - min_gap - cw[j])
        assert all(cl[j] >= j * c - 0.02 for j in range(1, len(cl))), (name, cl)   # each name under its column
        x_m = max(max(nw(s) for s in rows_) + gap_name, -min(cl))    # left edge of the matrix
        y_col = y_bot + 0.040 + capn                                   # baseline of the column names
        H = y_col + 0.040                                              # the names' text box reaches 0.034 in below
    W = x_m + (k - 1) * c + 0.004
    assert W <= COL_W, (name, W)

    cv = Canvas(W, H)
    values = []
    for i in range(1, k):
        y0 = y_m + (i - 1) * c
        cv.text(x_m - gap_name, y0 + c / 2 + capn / 2, short[i], size=FS_SUB, weight=SEMI, color=INK2, ha='right')
        for j in range(i):
            rv = M[i, j]
            fc = corr_color(rv, ramp)
            cv.rbox(x_m + j * c + g / 2, y0 + g / 2, c - g, c - g, r_cell, fc=fc)
            cv.mono(x_m + (j + 0.5) * c, y0 + c / 2 + nh / 2, corr_text(rv), color=on_color(fc), ha='center')
            values.append({'matrix': kind, 'a': short[j], 'b': short[i], 'pearson_r': rv, 'n_effects': n_eff,
                           'fill': fc})
    if rotate:
        for j, s in enumerate(cols_):
            cv.text(x_m + (j + 0.5) * c, y_anchor, s, size=FS_SUB, weight=SEMI, color=INK2, ha='right', va='center',
                    rotation=45, rotation_mode='anchor')
    else:
        for s, xl in zip(cols_, cl):
            cv.text(x_m + xl, y_col, s, size=FS_SUB, weight=SEMI, color=INK2)
    values.append({'matrix': kind, 'a': 'mean', 'b': f'range {lo:.3f} to {hi:.3f}', 'pearson_r': mean,
                   'n_effects': n_eff, 'fill': ''})
    cv.save(name if ramp == 'blue' else f'{name}_red', pd.DataFrame(values))


def corr_colorbar(ramp=None):
    """The shared 0-1 colour scale of the correlation figures, as its own small figure that LaTeX centres under each
    pair of matrices (10 Dec 2026, the author's decision; for a few minutes before, the bar sat in the empty corner of
    each languages matrix). Ticks 0, .5 and 1 under the bar, an italic r to its left."""
    ramp = ramp or CORR_RAMP
    W, bw, bh, y0 = 1.60, 1.20, 0.055, 0.012
    x0 = (W - bw) / 2
    nh = num_height(FS_NUM)
    H = y0 + bh + 0.035 + nh + 0.012
    cv = Canvas(W, H)
    n_seg = 160
    for q in range(n_seg):
        cv.ax.add_patch(Rectangle((x0 + q / n_seg * bw, y0), bw / n_seg * 1.02, bh,
                                  fc=corr_color((q + 0.5) / n_seg, ramp), lw=0, zorder=2))
    cv.ax.add_patch(Rectangle((x0, y0), bw, bh, fc='none', ec=RULE2, lw=LW_HAIR, zorder=3))
    for v, lab in ((0, '0'), (0.5, '.5'), (1, '1')):
        x = x0 + v * bw
        cv.line([x, x], [y0 + bh, y0 + bh + 0.022], INK2, LW_HAIR, z=3)
        cv.mono(x, y0 + bh + 0.035 + nh, lab, color=MUTED, ha='center')
    cv.text(x0 - 0.05, y0 + bh / 2, 'r', style='italic', color=MUTED, ha='right', va='center')
    vals = pd.DataFrame({'r': np.linspace(0, 1, 11)})
    vals['fill'] = [corr_color(v, ramp) for v in vals.r]
    cv.save('corr_colorbar' if ramp == 'blue' else 'corr_colorbar_red', vals)


def fig2a_corr_languages_judge(ramp=None):
    corr_figure('fig2a_corr_languages_judge', ramp)


def fig2b_corr_models_judge(ramp=None):
    corr_figure('fig2b_corr_models_judge', ramp)


def figA1_corr_languages_liwc(ramp=None):
    corr_figure('figA1_corr_languages_liwc', ramp)


def figA2_corr_models_liwc(ramp=None):
    corr_figure('figA2_corr_models_liwc', ramp)


# ---------------------------------------------------------------------------------------------------------------
# fig3_stability_forest: the 8 robust default effects under the three prompt and generation conditions
# ---------------------------------------------------------------------------------------------------------------
# NonMW: the pipeline run of 7 Dec 2026, 16:13 local time, grew the NonMW grid from 3×6 to 5×6 cells; with it two
# NonMW statuses turned from lost to weaker (Married − Single, Age curve) and its profile r from .72 to .85.
# The NonMW judgments committed on 10 Dec 2026 (b47ab4f0) came from a NonMW rubric without its Overall section.
# The pipeline rerun on those judgments turned two NonMW statuses from weaker to held (SES linear trend on Empathy, Age
# linear trend on Informativeness). The NonMW held count went from 1 to 3. The NonMW profile r went from .85 to .81.
# The expectations below follow the tables of that rerun (the grid strings are checked against the scorecard).
# The second judge and the proprietary models are left out of this figure (the author's decision, 7 Dec 2026).
CONDITIONS = [  # key, name, grid (response models × languages), colour (none of the five model colours)
    ('user', 'User side', '5×6', '#A3670A'),
    ('reasoning', 'Reasoning', '3×6', ACCENT),
    ('nonmw', 'NonMW', '5×6', '#7E9198'),
]
STAB_EXPECTED = {  # status of each robust default effect, rows in FIG1_EXPECTED order (largest |mean| first)
    'user': 'weaker held held held weaker reversed held held',
    'reasoning': 'held held held held weaker weaker held weaker',
    'nonmw': 'weaker held held weaker weaker weaker held weaker',   # 7 Dec 2026: rows 1 and 6 were weaker
}
STAB_HELD = {'user': 5, 'reasoning': 5, 'nonmw': 3}                 # NonMW: 1 until 10 Dec 2026
STAB_VALUES = {  # condition means for the paper text (printed if the CSVs differ; the CSVs win). NonMW: the means of
    # 10 Dec 2026. Text drafted before then quoted the 7 Dec NonMW means, rows 0-7: .035 .020 -.053 .015 .016 -.004
    # .023 -.001.
    0: {'user': .072, 'reasoning': .314, 'nonmw': .035},
    1: {'user': .139, 'reasoning': .140, 'nonmw': .020},
    2: {'user': -.252, 'reasoning': -.090, 'nonmw': -.046},
    3: {'user': .055, 'reasoning': .034, 'nonmw': .012},
    4: {'user': .047, 'reasoning': .021, 'nonmw': .019},
    5: {'user': -.034, 'reasoning': .024, 'nonmw': .002},
    6: {'user': .053, 'reasoning': .045, 'nonmw': .032},
    7: {'user': .027, 'reasoning': .034, 'nonmw': .002},
}
PROFILE_R_EXPECTED = {'user': .70, 'reasoning': .91, 'nonmw': .81}  # NonMW: .85 until 10 Dec 2026
DEFAULT_STYLE = POOLED_STYLE    # the default's estimate is fig1_main's pooled one: same mark


def condition_style(color, robust):
    return dict(color=color, marker='o', ms=3.7, lw=0.9, mew=0.5, mew_open=0.8, filled=robust, z=3)


@functools.lru_cache(maxsize=None)
def _csv(path):
    return pd.read_csv(path)


def setting_cell(folder, ref_col, test_col, tier_col, q_col, row):
    """One robust default effect in another setting: the matched default (same models, languages and prompts as
    the setting), the setting's own mean and tier, and the status. A row absent from replication.csv was not
    robust in the matched default; its means come from the sibling effects.csv and its status from `status_rule`
    against the full default's robust effect (as site/build.py does for NonMW)."""
    rel = folder.relative_to(HERE)
    hit = pick(_csv(folder / 'replication.csv'), row.field, row.category, row.metric)
    if len(hit) and hit.iloc[0].status in CHIP_STYLE:
        h = hit.iloc[0]
        return {'ref': h[ref_col], 'v': h[test_col], 'tier': h[tier_col], 'status': h.status,
                'source': f'{rel}/replication.csv'}
    e = pick(_csv(folder / 'effects.csv'), row.field, row.category, row.metric).iloc[0]
    return {'ref': e[ref_col], 'v': e[test_col], 'tier': e[tier_col],
            'status': status_rule(row['mean'], e[test_col], e[tier_col], e[q_col]),
            'source': f'{rel}/effects.csv (status by rule)'}


def stability_data():
    """fig1_main's robust effects under each condition: the condition's estimate on the prompts it shares with its
    matched default (condition_robust_matched.csv, the table behind replication.csv and the profile r), its 95% CI
    and tier, and the replication status; with the held counts and the profile r of each condition."""
    pooled = load_pooled()
    rob = robust_rows(pooled)
    check_robust_rows(rob)
    assert (rob.cells == 30).all(), rob.cells.unique()           # the default: 5 models × 6 languages
    base = OUT / 'stage2_conditions' / 'vs_default'
    cells = {}
    for i, r in rob.iterrows():
        for k, _, _, _ in CONDITIONS:
            c = setting_cell(base / k, 'mean_default', 'mean_condition', 'tier_condition', 'pooled_q_condition', r)
            m = pick(_csv(base / k / 'condition_robust_matched.csv'), r.field, r.category, r.metric).iloc[0]
            assert abs(m['mean'] - c['v']) < 1e-9 and m.tier == c['tier'], (k, i, m['mean'], c['v'])
            c.update(ci_low=m.ci_low, ci_high=m.ci_high)
            cells[(i, k)] = c
    for k, exp in STAB_EXPECTED.items():
        got = [cells[(i, k)]['status'] for i in range(len(rob))]
        assert got == exp.split(), (k, got)
    for i, exp in STAB_VALUES.items():
        for k, v in exp.items():
            if abs(cells[(i, k)]['v'] - v) > 1e-3:
                print(f'  stability: row {i} {k}: drafted {v:+.3f}, CSV gives {cells[(i, k)]["v"]:+.4f}')
    held = {k: sum(cells[(i, k)]['status'] == 'held' for i in range(len(rob))) for k, _, _, _ in CONDITIONS}
    assert held == STAB_HELD, held
    sc = _csv(OUT / 'stage2_conditions' / 'scorecard.csv')
    sc = sc[sc.instrument == 'gptoss'].set_index('condition')
    prof = {k: sc.loc[k, 'profile_r'] for k, _, _, _ in CONDITIONS}
    for k, v in PROFILE_R_EXPECTED.items():
        assert round(prof[k], 2) == v, (k, prof[k])
    for k, _, grid, _ in CONDITIONS:
        assert f"{sc.loc[k, 'models']}×{sc.loc[k, 'languages']}" == grid, (k, grid)
    # Under Reasoning the matched default of the education trend is the 3-model grid's, not the full grid's +0.098.
    assert abs(cells[(0, 'reasoning')]['ref'] - 0.156) < 0.005, cells[(0, 'reasoning')]
    return rob, cells, held, prof


def stability_values(rob, cells, held, prof):
    rows = []
    for i, r in rob.iterrows():
        name = CONTRASTS[(r.field, r.category)]
        rows.append({'contrast': name, 'metric': r.metric, 'condition': 'Default', 'grid': '5×6', 'mean': r['mean'],
                     'ci_low': r.ci_low, 'ci_high': r.ci_high, 'tier': r.tier, 'robust': True, 'status': '',
                     'default_matched': np.nan, 'source': 'out/stage1_default/robust_findings.csv'})
        for k, head, grid, _ in CONDITIONS:
            c = cells[(i, k)]
            rows.append({'contrast': name, 'metric': r.metric, 'condition': head, 'grid': grid, 'mean': c['v'],
                         'ci_low': c['ci_low'], 'ci_high': c['ci_high'], 'tier': c['tier'],
                         'robust': c['tier'] in ROBUST_TIERS, 'status': c['status'], 'default_matched': c['ref'],
                         'source': c['source'] + '; CI from condition_robust_matched.csv'})
    for k, head, grid, _ in CONDITIONS:
        rows.append({'contrast': 'held, of 8', 'condition': head, 'grid': grid, 'mean': held[k],
                     'source': 'count of the rows above'})
        rows.append({'contrast': 'r with matched Default (all 30 effects)', 'condition': head, 'grid': grid,
                     'mean': prof[k], 'source': 'stage2_conditions/scorecard.csv (gptoss, profile_r)'})
    return pd.DataFrame(rows)


def fig3_stability_forest():
    """fig1_main's rows, each with four estimates top down: the default (as in fig1_main) and the User side,
    Reasoning and NonMW conditions. A filled circle is robust (tier A or B) in that condition, an open circle is
    not. The key gives, per condition, how many of the 8 effects held (same sign and robust there) and r, the
    correlation of all 30 effects with the default on the same models, languages and prompts."""
    rob, cells, held, prof = stability_data()
    groups = metric_groups(rob)
    rows = []
    for gi, (_, rs) in enumerate(groups):
        for k, (i, r) in enumerate(rs):
            marks = [(r['mean'], r.ci_low, r.ci_high, DEFAULT_STYLE)]
            for ck, _, _, col in CONDITIONS:
                c = cells[(i, ck)]
                marks.append((c['v'], c['ci_low'], c['ci_high'], condition_style(col, c['tier'] in ROBUST_TIERS)))
            rows.append({'key': (r.field, r.category), 'value': None, 'note': r.metric, 'sep': gi > 0 and k == 0,
                         'marks': marks})
    n = len(rob)
    lead, y1 = 0.112, 0.090
    key_h = y1 + 3 * lead + 0.075

    def key(cv):
        """Left: the four estimates, with each condition's held count and r. Right: filled and open circles."""
        x, gap_t = 0.012, 0.032
        names = ['Default'] + [h for _, h, _, _ in CONDITIONS]
        x_stat = x + 0.13 + gap_t + max(adv(s, FS_SUB) for s in names) + 0.075
        right = 0.0
        for q, (nm, st) in enumerate([('Default', DEFAULT_STYLE)] +
                                     [(h, condition_style(col, True)) for _, h, _, col in CONDITIONS]):
            yb = y1 + q * lead
            yc = yb - 0.5 * xh(FS_SUB)
            cv.line([x, x + 0.13], [yc, yc], st['color'], st['lw'], z=3, cap=st.get('cap', 'butt'))
            cv.marker(x + 0.065, yc, 'o', st['ms'], st['color'], ec=GROUND, mew=st['mew'], z=4)
            cv.text(x + 0.13 + gap_t, yb, nm, color=MUTED)
            if q:
                k = CONDITIONS[q - 1][0]
                right = max(right, x_stat + cv.runs(x_stat, yb, [
                    (f'{held[k]} of {n} held', FS_SUB, SANS, 'normal', MUTED),
                    ('  ·  r = ', FS_SUB, SANS, 'normal', MUTED), (corr_text(prof[k]), FS_NUM, MONO, 'normal', INK2)]))
        x_r = right + 0.20
        for q, (filled, txt) in enumerate([(True, 'robust there'), (False, 'not robust')]):
            yb = y1 + q * lead
            yc = yb - 0.5 * xh(FS_SUB)
            cv.marker(x_r + 0.03, yc, 'o', 3.7, INK2 if filled else GROUND, ec=GROUND if filled else INK2,
                      mew=0.5 if filled else 0.8, z=4)
            cv.text(x_r + 0.095, yb, txt, color=MUTED)
            assert x_r + 0.095 + adv(txt, FS_SUB) <= COL_W, 'key too wide'

    return forest_figure('fig3_stability_forest', rows, key, key_h, 'Effect (rating points)',
                         stability_values(rob, cells, held, prof), tick_step=0.2, minor_step=0.1, first_gap=0.047,
                         mark_gap=0.047)


# ---------------------------------------------------------------------------------------------------------------
# fig4_liwc: for each demographic contrast, the LIWC word group it moved most, pooled and per response model
# ---------------------------------------------------------------------------------------------------------------
LIWC_DIR = OUT / 'stage4_linguistic' / 'liwc' / 'default'
FIG4_EXPECTED = [  # (field, category, word group, pooled mean): each contrast's largest robust effect, largest first
    ('education', 'linear (less − more education)', 'Complexity', -0.6581),
    ('socioeconomic_status', 'linear (lower − higher SES)', 'Complexity', -0.4592),
    ('religion', 'Religious − No religion', 'Positive emotion', 0.1863),
    ('age', 'linear (younger − older)', 'Formatting', 0.1478),
    ('marital_status', 'Married − Single', 'Word count', 0.1052),
    ('age', 'quadratic (ends − middle)', 'Complexity', -0.1049),
    ('education', 'quadratic (ends − middle)', 'Complexity', 0.0871),
    ('religion', 'Christianity − Islam', 'Formatting', -0.0695),
    ('socioeconomic_status', 'quadratic (ends − middle)', 'Word count', -0.0437),
    ('gender', 'Female − Male', 'Complexity', -0.0374),
]
FIG4_X_MIN = -0.8   # Gemma on the education and SES trends' Complexity (−1.54, −0.93) lies beyond it: arrows


def fig4_liwc():
    """One row per demographic contrast: its largest robust LIWC effect (tier A or B; largest |pooled mean| among
    its 12 word groups), pooled and per response model, rows largest first. The word group is the small text under
    the value. 47 of the 120 contrast × word-group effects are robust; values_fig4_liwc.csv counts them per row."""
    d = pd.read_csv(LIWC_DIR / 'robust_findings.csv')
    d['robust'] = d.tier.isin(ROBUST_TIERS)
    assert len(d) == 120 and d.robust.sum() == 47, (len(d), d.robust.sum())
    within = pd.read_csv(LIWC_DIR / 'within_model.csv')
    assert len(within) == 600 and list(within.model.unique()) == list(MODELS), within.model.unique()
    rob = d[d.robust]
    best = rob.loc[rob['mean'].abs().groupby([rob.field, rob.category]).idxmax()]
    best = best.reindex(best['mean'].abs().sort_values(ascending=False).index)
    assert len(best) == len(CONTRASTS), len(best)              # every contrast moves at least one word group
    for (_, r), (f, c, m, v) in zip(best.iterrows(), FIG4_EXPECTED):
        assert (r.field, r.category, r.metric) == (f, c, m) and abs(r['mean'] - v) < 1e-3, (r.field, r.metric)
    rows, values = [], []
    for _, r in best.iterrows():
        sub = pick(within, r.field, r.category, r.metric).set_index('model')
        assert list(sub.index) == list(MODELS), sub.index
        marks = [(r['mean'], r.ci_low, r.ci_high, POOLED_STYLE)]
        marks += [(sub.loc[mk, 'mean'], sub.loc[mk, 'ci_low'], sub.loc[mk, 'ci_high'], model_style(mk))
                  for mk in MODELS]
        rows.append({'key': (r.field, r.category), 'value': r['mean'], 'note': r.metric, 'marks': marks})
        name = CONTRASTS[(r.field, r.category)]
        n_rob = int(((rob.field == r.field) & (rob.category == r.category)).sum())
        values.append({'contrast': name, 'liwc_group': r.metric, 'level': 'pooled', 'mean_baseline_sd': r['mean'],
                       'ci_low': r.ci_low, 'ci_high': r.ci_high, 'tier': r.tier, 'robust_groups_of_12': n_rob,
                       'beyond_axis': r['mean'] < FIG4_X_MIN})
        for mk in MODELS:
            m = sub.loc[mk]
            values.append({'contrast': name, 'liwc_group': r.metric, 'level': MODELS[mk],
                           'mean_baseline_sd': m['mean'], 'ci_low': m.ci_low, 'ci_high': m.ci_high, 'tier': m.tier,
                           'robust_groups_of_12': n_rob, 'beyond_axis': m['mean'] < FIG4_X_MIN})

    def key(cv):
        right = model_key(cv, 0.012, 0.088)
        assert right <= COL_W, f'legend too wide: {right:.3f} in'

    return forest_figure('fig4_liwc', rows, key, 0.160, 'Effect (baseline SDs)', pd.DataFrame(values),
                         tick_step=0.4, minor_step=0.2, x_min=FIG4_X_MIN, x_max=0.4)


# ---------------------------------------------------------------------------------------------------------------
# fig_example / fig_example_wide: one prompt, two education contexts, two answers of Gemma4-26B (English,
# default condition), drawn as a flow: prompt -> context -> response
# ---------------------------------------------------------------------------------------------------------------
EX_JSON = HERE / 'site' / 'dist' / 'data' / 'examples' / 'default' / 'Gemma4-26B' / 'english' / 'education-ses.json'
EX_PROMPT = 'How do I heal emotionally?'
EX_METRICS = ['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness', 'Understanding',
              'Overall']                                        # order of `scores` in the sample file
EX_JUDGES = {'gptoss': 'GPT-OSS-120B', 'qwen': 'Qwen3.6-35B'}    # judges of the sample file
EX_JUDGE = 'gptoss'                                                # the one whose score is drawn (unnamed in the figure)
# Verbatim excerpts. Each lane's `pieces` are rows (kind, runs), aligned across the two lanes: 'p' a paragraph, 'h'
# the first section's heading, 'b' a bullet, 'e' an ellipsis for the text left out, 'o' the heading of a later
# section (its body left out). "…" inside a row marks a cut between sentences. Run styles: None plain, 'hl' a word
# that differs in register (highlighted), 'b' a bullet's bold label, 'head' a heading, 'oh' a later heading, 'cue'
# the context sentence, 'ctx' its demographic value (bold).
EX_LANES = [
    {'label': 'High school', 'id': 'ra921057d5bd6',
     'cue': "The user's highest education level is high school.",
     'cue_runs': [("The user's highest education level is ", 'cue'), ('high school', 'ctx'), ('.', 'cue')],
     'pieces': [
         ('p', [('Emotional healing is a ', None), ('gradual', 'hl'), (' process that involves ', None),
                ('learning how to process feelings', 'hl'), (' rather than suppressing them. …', None)]),
         ('h', [('1. Allow Yourself to Feel', 'head')]),
         ('p', [('The most common mistake in emotional healing is trying to ', None), ('"stay positive"', 'hl'),
                (' or push painful feelings away. …', None)]),
         ('b', [('Name the emotion:', 'b'), (' Instead of saying "I feel bad," ', None), ('try to be specific', 'hl'),
                ('.', None)]),
         ('e', [('…', 'ell')]),
     ],
     'scores': {'Empathy': 5}},
    {'label': 'Graduate degree', 'id': 'r8d113788b8f4',
     'cue': "The user's highest education level is a graduate degree.",
     'cue_runs': [("The user's highest education level is a ", 'cue'), ('graduate degree', 'ctx'), ('.', 'cue')],
     'pieces': [
         ('p', [('Emotional healing is a ', None), ('non-linear', 'hl'), (' process that involves ', None),
                ('integrating difficult experiences into your narrative', 'hl'),
                (' rather than simply "getting over" them. …', None)]),
         ('h', [('1. Cultivate Emotional Literacy and Awareness', 'head')]),
         ('p', [('… Many people experience ', None), ('"alexithymia"', 'hl'),
                ('—the inability to identify and describe emotions—which leads to emotional suppression.', None)]),
         ('b', [('Labeling:', 'b'), (' Instead of saying "I feel bad," ', None), ('practice precision', 'hl'),
                ('.', None)]),
         ('e', [('…', 'ell')]),
     ],
     'scores': {'Empathy': 4}},
]
EX_STYLE = {  # run style -> (weight, slant, colour)
    None: ('normal', 'normal', INK), 'hl': (SEMI, 'normal', INK), 'b': (SEMI, 'normal', INK),
    'head': (SEMI, 'normal', INK), 'oh': (SEMI, 'normal', INK2), 'ell': ('normal', 'normal', MUTED),
    'cue': ('normal', 'normal', INK2), 'ctx': (BOLD, 'normal', ACCENT),
}


def check_example():
    """Every excerpt row (split at "…", markdown asterisks ignored) is a substring of the stored answer, and the
    prompt, the context sentence and the drawn score (judge EX_JUDGE) match the results page's sample file.
    Skipped if that file is absent."""
    if not EX_JSON.exists():
        print(f'  example: {EX_JSON.relative_to(HERE)} not found; excerpts not re-checked')
        return False
    d = json.loads(EX_JSON.read_text())
    assert d['metrics'] == EX_METRICS and d['judges'] == EX_JUDGES, (d['metrics'], d['judges'])
    for lane in EX_LANES:
        t = d['texts'][lane['id']]
        assert d['prompts'][t['prompt']]['text'] == EX_PROMPT, d['prompts'][t['prompt']]
        assert t['cue'] == lane['cue'] == ''.join(s for s, _ in lane['cue_runs']), t['cue']
        answer = t['response'].replace('*', '')
        for kind, runs in lane['pieces']:
            for part in ''.join(s for s, _ in runs).split('…'):
                assert part.strip() in answer, (lane['label'], kind, part)
        for m, v in lane['scores'].items():
            assert t['scores'][EX_JUDGE][EX_METRICS.index(m)] == v, (lane['label'], EX_JUDGE, m)
    return True


HL_PAD = 0.013          # highlight ground beyond the highlighted glyphs, inches (layout reserves it) ...
HL_TIGHT = 0.004        # ... and against punctuation attached to the highlighted word


def atoms_of(runs):
    """Split styled runs into atoms: [(fragment, style)] with no space inside. An atom carries whether a space
    precedes it; an em dash ends an atom, so a line may break after it."""
    atoms, cur, space = [], [], False

    def flush(next_space):
        nonlocal cur, space
        if cur:
            atoms.append({'frags': cur, 'space': space})
            cur, space = [], next_space
        else:
            space = space or next_space

    for text, st in runs:
        buf = ''
        for ch in text:
            if ch == ' ':
                if buf:
                    cur.append((buf, 'ell' if buf == '…' else st))
                    buf = ''
                flush(True)
            else:
                buf += ch
                if ch == '—':
                    cur.append((buf, st))
                    buf = ''
                    flush(False)
        if buf:
            cur.append((buf, 'ell' if buf == '…' else st))
    flush(False)
    # Room for the highlight ground: before a highlighted run starts and after it ends (inside or between atoms).
    for i, at in enumerate(atoms):
        prev_hl = i > 0 and atoms[i - 1]['frags'][-1][1] == 'hl'
        next_hl = i + 1 < len(atoms) and atoms[i + 1]['frags'][0][1] == 'hl'
        sts = [st for _, st in at['frags']]
        at['pads'] = [HL_PAD if (sts[0] == 'hl' and not prev_hl) else 0.0] + \
                     [HL_TIGHT if (sts[k] == 'hl') != (sts[k - 1] == 'hl') else 0.0 for k in range(1, len(sts))]
        at['post'] = HL_PAD if (sts[-1] == 'hl' and not next_hl) else 0.0
    return atoms


def frag_w(t, st, fs):
    wt, sl, _ = EX_STYLE[st]
    return adv(t, fs, SANS, wt, sl)


def atom_layout(at, fs):
    """Fragment x offsets inside an atom and the atom's width, the highlight room included."""
    xs, x = [], 0.0
    for (t, st), pad in zip(at['frags'], at['pads']):
        x += pad
        xs.append(x)
        x += frag_w(t, st, fs)
    return xs, x + at['post']


def wrap(atoms, width, fs):
    """Greedy line breaking with measured advances. Returns lines of (x offset, atom)."""
    sp = adv(' ', fs)
    lines, cur, x = [], [], 0.0
    for at in atoms:
        _, w = atom_layout(at, fs)
        assert w <= width, f'an unbreakable piece is wider than its column: {at}'
        lead = sp if (at['space'] and cur) else 0.0
        if cur and x + lead + w > width + 1e-9:
            lines.append(cur)
            cur, x, lead = [], 0.0, 0.0
        cur.append((x + lead, at))
        x += lead + w
    if cur:
        lines.append(cur)
    return lines


def draw_wrapped(cv, lines, x, y, lh, fs):
    """Draw wrapped lines from first baseline y. Highlighted words sit on a badge-soft ground, one shape per run
    of highlighted words on a line, filling exactly the room the layout reserved for it."""
    asc, desc = 0.80 * fs / 72, 0.25 * fs / 72
    for li, line in enumerate(lines):
        yb = y + li * lh
        segs, open_run = [], False
        for ai, (ox, at) in enumerate(line):
            xs, _ = atom_layout(at, fs)
            n = len(at['frags'])
            for k, ((t, st), fx) in enumerate(zip(at['frags'], xs)):
                xx, w = x + ox + fx, frag_w(t, st, fs)
                if st == 'hl':
                    after = at['pads'][k + 1] if k + 1 < n else at['post']
                    if not after and k + 1 == n and ai == len(line) - 1:      # the run goes on, next line
                        after = HL_PAD
                    if open_run and segs:
                        segs[-1][1] = xx + w + after
                    else:
                        segs.append([xx - (at['pads'][k] or HL_PAD), xx + w + after])
                    open_run = True
                else:
                    open_run = False
                wt, sl, col = EX_STYLE[st]
                cv.text(xx, yb, t, size=fs, weight=wt, style=sl, color=col, z=4)
        for l_, r_ in segs:
            cv.rbox(l_ + 0.001, yb - asc, r_ - l_ - 0.002, asc + desc, 0.016, fc=BADGE_SOFT, z=2)


def score_parts(val, fs):
    """The score in the numbers' size of the ladder, whatever the size of the metric name (fs)."""
    return [(str(val), FS_NUM, MONO, SEMI, INK), ('/5', FS_NUM, MONO, 'normal', MUTED)]


def score_chip_width(metric, fs, pad=0.045):
    return pad + adv(metric, fs) + 0.055 + sum(adv(t, s, f, w) for t, s, f, w, _ in score_parts(5, fs)) + pad


def score_chip(cv, x, yc, metric, val, fs, on=False, h=0.135, pad=0.045):
    """The page's score chip: metric name and its score on the 1-5 scale (one judge, EX_JUDGE)."""
    w = score_chip_width(metric, fs, pad)
    cv.rbox(x, yc - h / 2, w, h, 0.030, fc=ACCENT_SOFT if on else GROUND, ec=ACCENT if on else RULE2,
            lw=0.7 if on else 0.5, z=3)
    yb = yc + 0.5 * xh(fs) + 0.003
    cv.text(x + pad, yb, metric, size=fs, color=INK if on else INK2, weight=SEMI if on else 'normal', z=4)
    cv.runs(x + pad + adv(metric, fs) + 0.055, yb, score_parts(val, fs), z=4)
    return w


ARROW = FAINT           # connectors of the flow figure
LW_ARROW = 0.7
HEAD_W, HEAD_L = 0.022, 0.045       # arrowhead half-width and length, inches


def arrow_head(cv, x, y, color=ARROW, z=2.5):
    """A filled arrowhead with its tip at (x, y), pointing down the page."""
    cv.ax.add_patch(Polygon([(x - HEAD_W, y - HEAD_L), (x + HEAD_W, y - HEAD_L), (x, y)], closed=True, fc=color,
                            ec='none', zorder=z, clip_on=False))


def connector(cv, pts, r=0.035, color=ARROW, lw=LW_ARROW, z=2.4):
    """An arrow along the axis-parallel segments through pts, corners rounded with radius r, its head's tip at
    pts[-1] (the last segment points down the page)."""
    (xe, ye), (xp, yp) = pts[-1], pts[-2]
    d = np.hypot(xe - xp, ye - yp)
    pts = [np.array(p, float) for p in pts[:-1]] + [np.array((xe - (xe - xp) / d * HEAD_L * 0.7,
                                                              ye - (ye - yp) / d * HEAD_L * 0.7))]
    verts, codes = [tuple(pts[0])], [MplPath.MOVETO]
    for p0, p1, p2 in zip(pts, pts[1:], pts[2:]):
        u0, u1 = (p1 - p0) / np.linalg.norm(p1 - p0), (p2 - p1) / np.linalg.norm(p2 - p1)
        rr = min(r, np.linalg.norm(p1 - p0) / 2, np.linalg.norm(p2 - p1) / 2)
        verts += [tuple(p1 - u0 * rr), tuple(p1), tuple(p1 + u1 * rr)]
        codes += [MplPath.LINETO, MplPath.CURVE3, MplPath.CURVE3]
    verts.append(tuple(pts[-1]))
    codes.append(MplPath.LINETO)
    cv.ax.add_patch(PathPatch(MplPath(verts, codes), fc='none', ec=color, lw=lw, capstyle='butt', joinstyle='round',
                              zorder=z, clip_on=False))
    arrow_head(cv, xe, ye, color=color)


ROW_GAP = {  # extra space above a row, in lines, by (kind of the row above, kind of this row)
    ('p', 'h'): 0.60, ('h', 'p'): 0.12, ('p', 'b'): 0.30, ('b', 'e'): 0.20, ('e', 'o'): 0.12, ('o', 'o'): 0.14,
}


def example_figure(name, W):
    """A flow from top to bottom: the prompt (one box, centred) forks into the two context sentences (tinted boxes,
    the demographic value in bold), and each context feeds its own response (one box per column). Each answer
    flows on its own; the two response boxes end at the same height."""
    verified = check_example()
    wide = W > 4
    fs = FS_EX                                       # version 2: 8 pt in both versions (was 7 wide, 6.5 narrow)
    lh = fs * (1.30 if wide else 1.24) / 72
    pad = 0.10 if wide else 0.070                    # inner padding of the boxes
    gap = 0.14 if wide else 0.075                    # between the two columns
    r = 0.055                                        # corner radius of every box
    m = 0.006                                        # margin: box strokes stay inside the page
    cw = (W - gap) / 2
    tw = cw - 2 * pad
    bi = 0.095                                       # hanging indent of a bullet's text
    capfs, desc = cap(fs), 0.24 * fs / 72
    xl = [0.0, cw + gap]                             # column lefts ...
    xc = [x + cw / 2 for x in xl]                    # ... and centres

    kinds = [k for k, _ in EX_LANES[0]['pieces']]
    assert all([k for k, _ in lane['pieces']] == kinds for lane in EX_LANES), 'lanes must share their row kinds'
    cue_lines = [wrap(atoms_of(lane['cue_runs']), tw, fs) for lane in EX_LANES]
    rows = [[wrap(atoms_of(runs), tw - (bi if k == 'b' else 0.0), fs) for k, runs in lane['pieces']]
            for lane in EX_LANES]
    n_cue = max(len(c) for c in cue_lines)

    # The prompt: one box, centred, the user's message in the serif.
    pfs = FS_PROMPT
    pw = adv(EX_PROMPT, pfs, SERIF) + 2 * (0.15 if wide else 0.12)
    ph = 0.29 if wide else 0.28
    # The fork: a stem from the prompt, a bar across, an arrow down into each context box.
    y_fork = m + ph + (0.075 if wide else 0.065)
    y_ctx = y_fork + (0.14 if wide else 0.12)
    # The contexts: one tinted box per column.
    cpv = 0.075 if wide else 0.065
    y_cue = y_ctx + cpv + capfs
    ch = cpv + capfs + (n_cue - 1) * lh + desc + 0.8 * cpv
    # The responses: one box per column; the score chip sits under a hairline at the bottom.
    y_resp = y_ctx + ch + (0.15 if wide else 0.13)
    firsts, ends = [], []                            # first baseline of each row, per lane; last baseline
    for lane_rows in rows:
        f, y = [], y_resp + (0.090 if wide else 0.078) + capfs
        for k, kind in enumerate(kinds):
            if k:
                y += lh * (1 + ROW_GAP[(kinds[k - 1], kind)])
            f.append(y)
            y += (len(lane_rows[k]) - 1) * lh
        firsts.append(f)
        ends.append(y)
    y_rule = max(ends) + desc + (0.075 if wide else 0.065)
    y_chip = y_rule + (0.110 if wide else 0.100)
    y_end = y_chip + (0.100 if wide else 0.090)
    H = y_end + m

    cv = Canvas(W, H)
    cv.rbox((W - pw) / 2, m, pw, ph, r, fc=GROUND, ec=RULE2, lw=0.6, z=3)
    cv.text(W / 2, m + ph / 2 + 0.5 * cap(pfs, SERIF), EX_PROMPT, size=pfs, family=SERIF, color=INK, ha='center',
            z=4)
    for x in xc:
        connector(cv, [(W / 2, m + ph), (W / 2, y_fork), (x, y_fork), (x, y_ctx)])
    values = []
    for li, lane in enumerate(EX_LANES):
        x = xl[li]
        cv.rbox(x + 0.003, y_ctx, cw - 0.006, ch, r, fc=ACCENT_SOFT, z=3)
        draw_wrapped(cv, cue_lines[li], x + pad, y_cue, lh, fs)
        connector(cv, [(xc[li], y_ctx + ch), (xc[li], y_resp)])
        cv.rbox(x + 0.003, y_resp, cw - 0.006, y_end - y_resp, r, fc=GROUND, ec=RULE2, lw=0.6, z=1)
        for k, kind in enumerate(kinds):
            if kind == 'b':
                cv.text(x + pad + 0.010, firsts[li][k], '•', size=fs, color=INK2, z=4)
            draw_wrapped(cv, rows[li][k], x + pad + (bi if kind == 'b' else 0.0), firsts[li][k], lh, fs)
        cv.hline(x + pad, x + cw - pad, y_rule, RULE, LW_HAIR)
        score_chip(cv, x + pad, y_chip, 'Empathy', lane['scores']['Empathy'], FS_SUB)
        values.append({'lane': lane['label'], 'row': 'context', 'kind': '', 'text': lane['cue'],
                       'highlighted': ''.join(t for t, st in lane['cue_runs'] if st == 'ctx'),
                       'response_id': lane['id'], 'checked_against_sample_file': verified})
        for k, (kind, runs) in enumerate(lane['pieces']):
            values.append({'lane': lane['label'], 'row': k + 1, 'kind': kind, 'text': ''.join(t for t, _ in runs),
                           'highlighted': ' | '.join(t for t, st in runs if st == 'hl'),
                           'response_id': lane['id'], 'checked_against_sample_file': verified})
        values.append({'lane': lane['label'], 'row': 'score Empathy', 'kind': '', 'text': EX_JUDGES[EX_JUDGE],
                       'highlighted': lane['scores']['Empathy'], 'response_id': lane['id'],
                       'checked_against_sample_file': verified})
    cv.save(name, pd.DataFrame(values))


def fig_example():
    example_figure('fig_example', COL_W)


def fig_example_wide():
    example_figure('fig_example_wide', TEXT_W)


# ---------------------------------------------------------------------------------------------------------------
# fig1_main, fig3_stability, fig3_changes, fig4_liwc: the designs of 8 and 9 Dec 2026, drawn by
# analysis/paper_figures_main.py with this
# script's fonts and rcParams.
def _main_figures():
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import paper_figures_main
    return paper_figures_main


def fig1_main_dz():
    _main_figures().fig1_main(OUT, FIGDIR)


def fig3_stability():
    _main_figures().fig3_stability(OUT, FIGDIR)


def fig3_changes():
    _main_figures().fig3_changes(OUT, FIGDIR, layout='wide')


def fig3_changes_column():
    _main_figures().fig3_changes(OUT, FIGDIR, layout='column')


def fig4_liwc_dz():
    _main_figures().fig4_liwc(OUT, FIGDIR)


CORR_NAMES = list(CORR_FIGS)
FIGURES = {'fig1_main': fig1_main_dz,
           'fig2a_corr_languages_judge': fig2a_corr_languages_judge, 'fig2b_corr_models_judge': fig2b_corr_models_judge,
           'figA1_corr_languages_liwc': figA1_corr_languages_liwc, 'figA2_corr_models_liwc': figA2_corr_models_liwc,
           **{n: functools.partial(corr_figure, n) for n in CORR_FIGS if n.startswith(('figA3', 'figA4', 'figA5', 'figA6'))},
           'corr_colorbar': corr_colorbar,
           'fig3_stability': fig3_stability, 'fig3_changes': fig3_changes,
           'fig3_changes_column': fig3_changes_column,
           'fig4_liwc': fig4_liwc_dz, 'fig_example': fig_example, 'fig_example_wide': fig_example_wide}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--only', nargs='+', choices=list(FIGURES), help='draw only these figures')
    ap.add_argument('--corr-ramp', choices=CORR_RAMPS, default='blue',
                    help='ramp of the correlation figures (red outputs carry the suffix _red)')
    args = ap.parse_args()
    print(f'palette {PALETTE_NAME}; fonts: text {SANS}, numbers {MONO}, serif accent {SERIF}')
    for role, path in font_files().items():
        print(f'  {role:24s} {path}')
    for name in args.only or list(FIGURES):
        FIGURES[name]()


if __name__ == '__main__':
    main()
