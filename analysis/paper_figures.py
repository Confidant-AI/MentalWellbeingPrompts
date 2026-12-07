#!/usr/bin/env python
"""Results-section figures of the ACL paper, drawn in the visual language of the project's results page
(analysis/site/page/): objects on white paper without boxes, slate neutrals, one navy accent, blue and red
only for the sign of an effect, Source Sans 3 for text and IBM Plex Mono for numbers.

Every number drawn here is read from the CSV tables that `analysis/run_all.py` writes (the qualitative example
from the results page's sample file); this script computes no new statistic. It selects and orders rows, counts
statuses, averages correlations for a check, and applies the replication status rule of `compare.replication` to
the few rows the pipeline did not tabulate.

    python analysis/paper_figures.py                      # all figures
    python analysis/paper_figures.py --only fig1_main fig3_stability_chips

Writes analysis/paper_figures/<name>.pdf, <name>.png (300 dpi) and values_<name>.csv for each figure. Figures are
drawn at their final printed size (ACL: one column 3.03 in, text width 6.30 in), so include them at 100%.
Every figure is laid out by hand on one inch-measured canvas (origin top left, y downward).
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
from matplotlib.patches import FancyBboxPatch, Rectangle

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
OUT_PROP = HERE / 'out_proprietary'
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

# Type sizes (pt). Nothing below 6.5.
FS_LAB = 7.0        # row labels and panel names (semibold, ink)
FS_SUB = 6.5        # sub-labels, column labels, legends, notes
FS_CAP = 6.5        # uppercase group headers (bold, letter-spaced)
FS_NUM = 6.5        # numbers (mono)
TRACK = 0.08        # letter-spacing of uppercase headers, em (the page: .08em)
# Line weights (pt).
LW_TOP = 0.9        # the ink rule that opens a block
LW_MID = 0.5        # the ink-2 rule under column headers, and the bottom axis line
LW_HAIR = 0.5       # hairlines between rows (rule)
LW_GRID = 0.5       # vertical grid (rule)
LW_ZERO = 0.8       # zero line (ink-2)
LEAD = 0.093        # baseline-to-baseline distance inside a two-line row label, inches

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


def div_color(v, bound):
    """Diverging by sign on the page's square-root ramp (components.js C.fill): intensity sqrt(|v| / bound), so
    small effects stay visible; neutral cell at zero, blue for positive, red for negative."""
    t = float(min(1.0, np.sqrt(abs(v) / bound)))
    return mix(POS if v >= 0 else NEG, NEUTRAL, t)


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
# Row labels as drawn: semibold line(s) and a muted direction sub-label. "Religious − No religion" breaks after
# its operator so that the label column is no wider than "Christianity − Islam".
ROWLAB = {
    ('gender', 'Female − Male'): (['Female − Male'], None),
    ('age', 'linear (younger − older)'): (['Age trend'], 'younger − older'),
    ('age', 'quadratic (ends − middle)'): (['Age curve'], 'ends − middle'),
    ('education', 'linear (less − more education)'): (['Education trend'], 'less − more educated'),
    ('education', 'quadratic (ends − middle)'): (['Education curve'], 'ends − middle'),
    ('religion', 'Religious − No religion'): (['Religious −', 'No religion'], None),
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
    pooled, within = load_pooled(), load_within_model()
    rob = robust_rows(pooled)
    check_robust_rows(rob)
    groups = metric_groups(rob)
    assert [(g, len(rs)) for g, rs in groups] == [('Empathy', 6), ('Informativeness', 2)], groups
    subs = {}
    for _, rs in groups:
        for i, r in rs:
            subs[i] = pick(within, r.field, r.category, r.metric).set_index('model')
            assert list(subs[i].index) == list(MODELS), subs[i].index

    W = COL_W
    lab_w = max(label_width((r.field, r.category)) for _, rs in groups for _, r in rs)
    x_p0 = lab_w + 0.085                                        # plot area
    x_p1 = W - adv(signed(-0.0762), FS_NUM, MONO) - 0.085       # pooled values at the right edge
    lo = min(min(rob.ci_low[i], s.ci_low.min()) for i, s in subs.items()) - 0.012
    hi = max(max(rob.ci_high[i], s.ci_high.max()) for i, s in subs.items()) + 0.012
    X = lambda v: x_p0 + (v - lo) / (hi - lo) * (x_p1 - x_p0)

    RH, LB = 0.285, 0.100              # row height; first label baseline below the row top
    PO = LB - 0.5 * xh(FS_LAB, SANS, SEMI)                      # pooled line: on the label's x-height centre
    MO = [LB + 0.027 + 0.034 * k for k in range(len(MODELS))]   # the five models, stacked in fixed order
    y_leg, y_top = 0.088, 0.160
    plan, y = [], y_top
    for gi, (g, rs) in enumerate(groups):
        y += 0.112 if gi == 0 else 0.128
        plan.append(('head', g, y))
        y += 0.036
        for k, (i, r) in enumerate(rs):
            plan.append(('row', (i, r, k), y))
            y += RH
    y_axis = y + 0.004
    H = y_axis + 0.262

    cv = Canvas(W, H)
    right = model_key(cv, 0.012, y_leg)
    assert right <= W, f'legend too wide: {right:.3f} in'
    cv.hline(0, W, y_top, INK, LW_TOP)
    ticks = nice_ticks(lo, hi, 0.1)
    for t in ticks:
        if abs(t) > 1e-9:
            cv.vline(X(t), y_top, y_axis)
    cv.vline(X(0), y_top, y_axis, INK2, LW_ZERO, z=1.8)
    values = []
    for kind, item, yt in plan:
        if kind == 'head':
            cv.caps(0, yt, item)
            continue
        i, r, k = item
        if k:
            cv.hline(0, W, yt)
        draw_label(cv, 0, (r.field, r.category), first=yt + LB)
        sub = subs[i]
        for j, mk in enumerate(MODELS):
            m, yy = sub.loc[mk], yt + MO[j]
            cv.line([X(m.ci_low), X(m.ci_high)], [yy, yy], MODEL_COLORS[mk], 0.75, z=3)
            cv.marker(X(m['mean']), yy, MODEL_MARKERS[mk], MARKER_MS[MODEL_MARKERS[mk]], MODEL_COLORS[mk],
                      ec=GROUND, mew=0.3, z=4)
        yy = yt + PO
        cv.line([X(r.ci_low), X(r.ci_high)], [yy, yy], INK, 1.7, z=5, cap='round')
        cv.marker(X(r['mean']), yy, 'o', 4.4, INK, ec=GROUND, mew=0.7, z=6)
        cv.mono(W, yt + LB, signed(r['mean']), ha='right')
        name = CONTRASTS[(r.field, r.category)]
        values.append({'contrast': name, 'metric': r.metric, 'level': 'pooled', 'mean': r['mean'],
                       'ci_low': r.ci_low, 'ci_high': r.ci_high, 'tier': r.tier})
        for mk in MODELS:
            m = sub.loc[mk]
            values.append({'contrast': name, 'metric': r.metric, 'level': MODELS[mk], 'mean': m['mean'],
                           'ci_low': m.ci_low, 'ci_high': m.ci_high, 'tier': m.tier})
    cv.hline(0, W, y_axis, INK2, LW_MID)
    for t in ticks:
        cv.mono(X(t), y_axis + 0.105, tick_text(t), color=MUTED, ha='center')
    cv.text((x_p0 + x_p1) / 2, y_axis + 0.222, 'Effect (rating points)', color=MUTED, ha='center')
    cv.save('fig1_main', pd.DataFrame(values))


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
}


def corr_figure(name, ramp=None):
    """One lower-triangle matrix without its diagonal; each name sits on the diagonal, at the head of its column
    and the end of its row. Cell size and the 0-1 colour range are the same in all four figures; the figure is as
    wide as its matrix and note need (LaTeX centres it). The note (mean, range, n) sits in the empty upper right."""
    ramp = ramp or CORR_RAMP
    folder, kind, n_eff, exp = CORR_FIGS[name]
    if kind == 'language':
        names, short, head = list(LANGS), list(LANGS.values()), 'Languages'
    else:
        names, short, head = list(MODELS), list(MODELS.values()), 'Response models'
    M, d = agreement_matrix(folder / f'{kind}_agreement.csv', names)
    assert set(d.n) == {n_eff}, (name, d.n.unique())
    mean, lo, hi = d.pearson_r.mean(), d.pearson_r.min(), d.pearson_r.max()
    assert abs(mean - exp) < .01, (name, mean, exp)

    k = len(short)
    c, g, r_cell = 0.270, 0.026, 0.028        # cell pitch, white gap, corner radius: all four figures
    h0, y_hdr, y0 = 0.118, 0.082, 0.135
    yr = y0 + h0
    nh, capn = num_height(FS_NUM), cap(FS_SUB, SANS, SEMI)
    boxes, labels = [], []                     # occupied rectangles (x0, y0, x1, y1), for the note's placement
    for j, nm in enumerate(short):
        yb = yr - 0.034 if j == 0 else yr + (j - 1) * c + c / 2 + nh / 2
        w = adv(nm, FS_SUB, SANS, SEMI)
        xl = max((j + 0.5) * c - w / 2, j * c + (0.022 if j else 0.0))
        labels.append((xl, yb, nm))
        boxes.append((xl, yb - capn, xl + w, yb))
    for i in range(1, k):
        boxes += [(j * c, yr + (i - 1) * c, (j + 1) * c, yr + i * c) for j in range(i)]
    note = [[('mean ', FS_SUB, SANS, 'normal', MUTED), (corr_text(mean), FS_NUM, MONO, 'normal', INK2)],
            [('range ', FS_SUB, SANS, 'normal', MUTED), (f'{corr_text(lo)}–{corr_text(hi)}', FS_NUM, MONO, 'normal', INK2)],
            [(f'n = {n_eff} effects', FS_SUB, SANS, 'normal', MUTED)]]
    note_w = max(sum(adv(t, s, f, wt) for t, s, f, wt, _ in ln) for ln in note)
    lead_n = 0.112
    y_n = [y0 + 0.075 + q * lead_n for q in range(len(note))]
    head_w = adv(head.upper(), FS_CAP, SANS, BOLD) + TRACK * FS_CAP / 72 * len(head)
    R = max(b[2] for b in boxes)
    while any(bx0 < R + 0.04 and bx1 > R - note_w - 0.05 and by0 < y_n[-1] + 0.03 and by1 > y_n[0] - capn - 0.04
              for bx0, by0, bx1, by1 in boxes):
        R += 0.01                              # slide the note right until it clears every name and cell
    W = max(R, head_w) + 0.012
    assert W <= COL_W, (name, W)
    H = yr + (k - 1) * c + 0.016

    cv = Canvas(W, H)
    cv.caps(0, y_hdr, head)
    for xl, yb, nm in labels:
        cv.text(xl, yb, nm, size=FS_SUB, weight=SEMI, color=INK2)
    values = []
    for i in range(1, k):
        for j in range(i):
            rv = M[i, j]
            fc = corr_color(rv, ramp)
            cv.rbox(j * c + g / 2, yr + (i - 1) * c + g / 2, c - g, c - g, r_cell, fc=fc)
            cv.mono((j + 0.5) * c, yr + (i - 1) * c + c / 2 + nh / 2, corr_text(rv), color=on_color(fc), ha='center')
            values.append({'matrix': kind, 'a': short[j], 'b': short[i], 'pearson_r': rv, 'n_effects': n_eff,
                           'fill': fc})
    for ln, yb in zip(note, y_n):
        cv.runs(R, yb, ln, ha='right')
    values.append({'matrix': kind, 'a': 'mean', 'b': f'range {lo:.3f} to {hi:.3f}', 'pearson_r': mean,
                   'n_effects': n_eff, 'fill': ''})
    cv.save(name if ramp == 'blue' else f'{name}_red', pd.DataFrame(values))


def fig2a_corr_languages_judge(ramp=None):
    corr_figure('fig2a_corr_languages_judge', ramp)


def fig2b_corr_models_judge(ramp=None):
    corr_figure('fig2b_corr_models_judge', ramp)


def figA1_corr_languages_liwc(ramp=None):
    corr_figure('figA1_corr_languages_liwc', ramp)


def figA2_corr_models_liwc(ramp=None):
    corr_figure('figA2_corr_models_liwc', ramp)


# ---------------------------------------------------------------------------------------------------------------
# Stability across settings: data shared by fig3_stability_dumbbell and fig3_stability_chips
# ---------------------------------------------------------------------------------------------------------------
# NonMW: the pipeline run of 7 Dec 2026, 16:13 local time, grew the NonMW grid from 3×6 to 5×6 cells; with it two
# NonMW statuses turned from lost to weaker (Married − Single, Age curve) and its profile r from .72 to .85.
# The expectations below follow those tables (the grid strings are checked against the scorecards).
SETTINGS = [  # key, header, grid (response models × languages)
    ('judge2', '2nd judge', '5×6'), ('user', 'User side', '5×6'), ('reasoning', 'Reasoning', '3×6'),
    ('nonmw', 'NonMW', '5×6'), ('proprietary', 'Proprietary', '4×1'),
]
STAB_EXPECTED = {  # status of each robust default effect, rows in FIG1_EXPECTED order (largest |mean| first)
    'judge2': 'held held held held held held weaker held',
    'user': 'weaker held held held weaker reversed held held',
    'reasoning': 'held held held held weaker weaker held weaker',
    'nonmw': 'weaker weaker held weaker weaker weaker weaker weaker',
    'proprietary': 'weaker held lost weaker weaker weaker weaker weaker',
}
STAB_HELD = {'judge2': 7, 'user': 5, 'reasoning': 5, 'nonmw': 1, 'proprietary': 1}
STAB_VALUES = {  # setting means the paper text was drafted from (printed if the CSVs differ; the CSVs win)
    0: {'judge2': .178, 'user': .072, 'reasoning': .314, 'nonmw': .035, 'proprietary': .025},
    1: {'judge2': .146, 'user': .139, 'reasoning': .140, 'nonmw': .020, 'proprietary': .038},
    2: {'judge2': -.054, 'user': -.252, 'reasoning': -.090, 'nonmw': -.053, 'proprietary': .030},
    3: {'judge2': .062, 'user': .055, 'reasoning': .034, 'nonmw': .015, 'proprietary': .010},
    4: {'judge2': .075, 'user': .047, 'reasoning': .021, 'nonmw': .016, 'proprietary': .032},
    5: {'judge2': .047, 'user': -.034, 'reasoning': .024, 'nonmw': -.004, 'proprietary': .001},
    6: {'judge2': .024, 'user': .053, 'reasoning': .045, 'nonmw': .023, 'proprietary': .004},
    7: {'judge2': .031, 'user': .027, 'reasoning': .034, 'nonmw': -.001, 'proprietary': .009},
}
PROFILE_R_EXPECTED = {'judge2': .94, 'user': .70, 'reasoning': .91, 'nonmw': .85}


@functools.lru_cache(maxsize=None)
def _csv(path):
    return pd.read_csv(path)


def setting_cell(folder, ref_col, test_col, tier_col, q_col, row):
    """One robust default effect in another setting: the matched default (same models, languages and prompts as
    the setting), the setting's own mean and tier, and the status. A row absent from replication.csv was not
    robust in the matched default; its means come from the sibling effects.csv and its status from `status_rule`
    against the full default's robust effect (as site/build.py does for NonMW and the proprietary models)."""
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
    pooled = load_pooled()
    rob = robust_rows(pooled)
    check_robust_rows(rob)
    prop = _csv(OUT_PROP / 'stage1_default' / 'robust_findings.csv')
    openm = _csv(OUT_PROP / 'open_matched' / 'gptoss' / 'default' / 'robust_findings.csv')
    cond = OUT / 'stage2_conditions' / 'vs_default'
    cells = {}
    for i, r in rob.iterrows():
        cells[(i, 'judge2')] = setting_cell(OUT / 'stage3_qwen' / 'agreement' / 'default', 'mean_gptoss', 'mean_qwen',
                                            'tier_qwen', 'pooled_q_qwen', r)
        for k in ('user', 'reasoning', 'nonmw'):
            cells[(i, k)] = setting_cell(cond / k, 'mean_default', 'mean_condition', 'tier_condition',
                                         'pooled_q_condition', r)
        p = pick(prop, r.field, r.category, r.metric).iloc[0]
        o = pick(openm, r.field, r.category, r.metric).iloc[0]
        cells[(i, 'proprietary')] = {
            'ref': o['mean'], 'v': p['mean'], 'tier': p.tier,
            'status': status_rule(r['mean'], p['mean'], p.tier, p.pooled_q),
            'source': 'out_proprietary/stage1_default/robust_findings.csv (status by rule); matched reference '
                      'out_proprietary/open_matched/gptoss/default/robust_findings.csv'}
    for k, exp in STAB_EXPECTED.items():
        got = [cells[(i, k)]['status'] for i in range(len(rob))]
        assert got == exp.split(), (k, got)
    for i, exp in STAB_VALUES.items():
        for k, v in exp.items():
            if abs(cells[(i, k)]['v'] - v) > 1e-3:
                print(f'  stability: row {i} {k}: drafted {v:+.3f}, CSV gives {cells[(i, k)]["v"]:+.4f}')
    held = {k: sum(cells[(i, k)]['status'] == 'held' for i in range(len(rob))) for k, _, _ in SETTINGS}
    assert held == STAB_HELD, held
    js = _csv(OUT / 'stage3_qwen' / 'judge_scorecard.csv').set_index('condition')
    sc = _csv(OUT / 'stage2_conditions' / 'scorecard.csv')
    sc = sc[sc.instrument == 'gptoss'].set_index('condition')
    prof = {'judge2': js.loc['default', 'profile_r'], 'user': sc.loc['user', 'profile_r'],
            'reasoning': sc.loc['reasoning', 'profile_r'], 'nonmw': sc.loc['nonmw', 'profile_r'],
            'proprietary': None}          # no CSV holds an open-vs-proprietary profile correlation
    for k, v in PROFILE_R_EXPECTED.items():
        assert round(prof[k], 2) == v, (k, prof[k])
    scope = json.loads((OUT_PROP / 'stage1_default' / 'scope.json').read_text())
    grids = {'judge2': (js.loc['default', 'models'], js.loc['default', 'languages']),
             'proprietary': (len(scope['models']), len(scope['languages']))}
    grids.update({k: (sc.loc[k, 'models'], sc.loc[k, 'languages']) for k in ('user', 'reasoning', 'nonmw')})
    for k, _, grid in SETTINGS:
        assert f'{grids[k][0]}×{grids[k][1]}' == grid, (k, grids[k], grid)
    # Under Reasoning the matched default of the education trend is the 3-model grid's, not the full grid's +0.098.
    assert abs(cells[(0, 'reasoning')]['ref'] - 0.156) < 0.005, cells[(0, 'reasoning')]
    return rob, cells, held, prof


def stability_values(rob, cells, held, prof):
    rows = []
    for i, r in rob.iterrows():
        for k, head, grid in SETTINGS:
            c = cells[(i, k)]
            rows.append({'contrast': CONTRASTS[(r.field, r.category)], 'metric': r.metric, 'setting': head,
                         'grid': grid, 'default_full': r['mean'], 'default_matched': c['ref'], 'mean': c['v'],
                         'tier': c['tier'], 'status': c['status'], 'source': c['source']})
    for k, head, grid in SETTINGS:
        rows.append({'contrast': 'held, of 8', 'metric': '', 'setting': head, 'grid': grid, 'mean': held[k],
                     'source': 'count of the rows above'})
        rows.append({'contrast': 'r with Default (all 30 effects)', 'metric': '', 'setting': head, 'grid': grid,
                     'mean': prof[k], 'source': {'judge2': 'stage3_qwen/judge_scorecard.csv (default, profile_r)',
                                                 'proprietary': 'no CSV holds it'}.get(
                         k, 'stage2_conditions/scorecard.csv (gptoss, profile_r)')})
    return pd.DataFrame(rows)


def status_key(cv, x, y, statuses, gap_t=0.035, gap_i=0.15, size=FS_SUB):
    """One line: each status chip followed by its meaning. Returns the right edge."""
    yc = y - 0.5 * xh(size)
    for st in statuses:
        x += cv.chip(x, yc, st) + gap_t
        cv.text(x, y, STATUS_KEY[st], size=size, color=MUTED)
        x += adv(STATUS_KEY[st], size) + gap_i
    return x - gap_i


def status_key_width(statuses, gap_t=0.035, gap_i=0.15, size=FS_SUB):
    return sum(chip_width(s) + gap_t + adv(STATUS_KEY[s], size) for s in statuses) + gap_i * (len(statuses) - 1)


def dumbbell(cv, xa, xb, y, ms=4.6, dot=INK, edge=GROUND, shape='o', z=3):
    """The page's comparison row: a faint bar, a ring for the matched default, a filled dot for the setting."""
    cv.line([xa, xb], [y, y], FAINT, 1.3, z=z, cap='round')
    cv.marker(xa, y, 'o', ms, GROUND, ec=INK2, mew=0.9, z=z + 1)
    cv.marker(xb, y, shape, ms, dot, ec=edge, mew=0.6, z=z + 2)


# ---------------------------------------------------------------------------------------------------------------
# fig3_stability_dumbbell: five small multiples, matched default -> setting, with the status
# ---------------------------------------------------------------------------------------------------------------
DOT_FILL = {'held': ACCENT, 'weaker': mix(ACCENT, GROUND, 0.50), 'lost': RULE2, 'reversed': NEG}
DOT_EDGE = {'lost': FAINT}                      # the others keep the page's white ring around the dot
DOT_SHAPE = {'reversed': ('D', 4.1)}            # shape as well as hue: the status reads in greyscale


def status_dot_key(cv, x, y, statuses, gap_t=0.045, gap_w=0.035, gap_i=0.17, size=FS_SUB, ms=4.6):
    """One line: each status as the dot fill it gets in the panels, its word and its meaning."""
    yc = y - 0.5 * xh(size)
    for st in statuses:
        m, mss = DOT_SHAPE.get(st, ('o', ms))
        cv.marker(x + 0.032, yc, m, mss, DOT_FILL[st], ec=DOT_EDGE.get(st, GROUND), mew=0.6)
        x += 0.064 + gap_t
        cv.text(x, y, st, size=size, weight=SEMI, color=INK)
        x += adv(st, size, SANS, SEMI) + gap_w
        cv.text(x, y, STATUS_KEY[st], size=size, color=MUTED)
        x += adv(STATUS_KEY[st], size) + gap_i
    return x - gap_i


def fig3_stability_dumbbell(mode='dot', name='fig3_stability_dumbbell'):
    rob, cells, held, prof = stability_data()
    groups = metric_groups(rob)
    n_rows = len(rob)
    W = TEXT_W
    lab_w = max(label_width((r.field, r.category)) for _, rs in groups for _, r in rs)
    x0 = lab_w + 0.13
    n, pg = len(SETTINGS), 0.15
    pw = (W - x0 - (n - 1) * pg) / n
    present = [s for s in CHIP_STYLE if any(cells[(i, k)]['status'] == s for i in range(n_rows) for k, _, _ in SETTINGS)]
    cw = max(chip_width(s) for s in present) if mode == 'chip' else 0.0
    plot_w = pw - (cw + 0.07 if mode == 'chip' else 0.0)
    vals = [cells[(i, k)][f] for i in range(n_rows) for k, _, _ in SETTINGS for f in ('ref', 'v')] + [0.0]
    lo, hi = min(vals), max(vals)
    pad_in = 0.045                                   # keeps the outermost marks inside the panel
    upi = (hi - lo) / (plot_w - 2 * pad_in)
    lo, hi = lo - pad_in * upi, hi + pad_in * upi
    px = [x0 + p * (pw + pg) for p in range(n)]
    X = lambda p, v: px[p] + (v - lo) / (hi - lo) * plot_w

    y_top = 0.012
    y_name, y_sum = y_top + 0.118, y_top + 0.215
    y_mid = y_sum + 0.055
    RH = 0.212
    plan, y = [], y_mid
    for gi, (g, rs) in enumerate(groups):
        y += 0.118 if gi == 0 else 0.128
        plan.append(('head', g, y))
        y += 0.030
        for k, (i, r) in enumerate(rs):
            plan.append(('row', (i, r, k), y))
            y += RH
    y_axis = y + 0.004
    y_xlab = y_axis + 0.215
    y_key = y_xlab + 0.150
    H = y_key + 0.060

    cv = Canvas(W, H)
    cv.hline(0, W, y_top, INK, LW_TOP)
    # top-left cell: the dumbbell key
    yc = y_name - 0.5 * xh(FS_SUB)
    cv.marker(0.045, yc, 'o', 4.6, GROUND, ec=INK2, mew=0.9)
    cv.text(0.10, y_name, 'matched default', color=MUTED)
    yc = y_sum - 0.5 * xh(FS_SUB)
    cv.marker(0.045, yc, 'o', 4.6, INK if mode == 'chip' else ACCENT, ec=GROUND, mew=0.6)
    cv.text(0.10, y_sum, 'in the setting', color=MUTED)
    ticks = nice_ticks(lo, hi, 0.1)
    for p, (k, head, grid) in enumerate(SETTINGS):
        w = cv.text(px[p], y_name, head, size=FS_LAB, weight=SEMI)
        cv.mono(px[p] + adv(head, FS_LAB, SANS, SEMI) + 0.05, y_name, grid, color=MUTED)
        parts = [(f'{held[k]} of {n_rows} held', FS_SUB, SANS, 'normal', MUTED)]
        if prof[k] is not None:
            parts += [('  ·  r = ', FS_SUB, SANS, 'normal', MUTED), (corr_text(prof[k]), FS_NUM, MONO, 'normal', INK2)]
        cv.runs(px[p], y_sum, parts)
        for t in ticks:
            if abs(round(t / 0.2) * 0.2 - t) < 1e-9:              # grid and labels every 0.2
                if abs(t) > 1e-9:
                    cv.vline(X(p, t), y_mid, y_axis)
                cv.mono(X(p, t), y_axis + 0.105, tick_text(t), color=MUTED, ha='center')
        cv.vline(X(p, 0), y_mid, y_axis, INK2, LW_ZERO, z=1.8)
    cv.hline(0, W, y_mid, INK2, LW_MID)
    for kind, item, yt in plan:
        if kind == 'head':
            cv.caps(0, yt, item)
            continue
        i, r, k = item
        if k:
            cv.hline(0, W, yt)
        yc = yt + RH / 2
        draw_label(cv, 0, (r.field, r.category), center=yc)
        for p, (s, _, _) in enumerate(SETTINGS):
            c = cells[(i, s)]
            if mode == 'chip':
                dumbbell(cv, X(p, c['ref']), X(p, c['v']), yc)
            else:
                m, ms = DOT_SHAPE.get(c['status'], ('o', 4.6))
                dumbbell(cv, X(p, c['ref']), X(p, c['v']), yc, dot=DOT_FILL[c['status']],
                         edge=DOT_EDGE.get(c['status'], GROUND), shape=m, ms=ms)
            if mode == 'chip':
                cv.chip(px[p] + plot_w + 0.07, yc, c['status'])
    cv.hline(0, W, y_axis, INK2, LW_MID)
    cv.text((x0 + W) / 2, y_xlab, 'Effect (rating points)', color=MUTED, ha='center')
    right = status_key(cv, 0.0, y_key, present) if mode == 'chip' else status_dot_key(cv, 0.0, y_key, present)
    assert right <= W, right
    cv.save(name, stability_values(rob, cells, held, prof))


# ---------------------------------------------------------------------------------------------------------------
# fig3_stability_chips: the Summary tab's stability table
# ---------------------------------------------------------------------------------------------------------------
def fig3_stability_chips():
    rob, cells, held, prof = stability_data()
    groups = metric_groups(rob)
    n_rows = len(rob)
    W = COL_W
    lab_w = max(label_width((r.field, r.category)) for _, rs in groups for _, r in rs)
    x0 = lab_w + 0.05
    cwid = (W - x0) / len(SETTINGS)
    cx = [x0 + (j + 0.5) * cwid for j in range(len(SETTINGS))]
    # Chip padding: the page's, unless a wider face needs less to keep 0.03 in between neighbouring chips.
    tw = lambda st: adv(st, FS_SUB, SANS, SEMI)
    padx = 0.040
    for i in range(n_rows):
        ts = [tw(cells[(i, k)]['status']) for k, _, _ in SETTINGS]
        for a, b in zip(ts, ts[1:]):
            padx = min(padx, (cwid - 0.03 - (a + b) / 2) / 2)
        padx = min(padx, W - cx[-1] - ts[-1] / 2 - 0.004)
    assert padx >= 0.018, f'chips do not fit their columns ({padx:.3f})'
    # Column heads: one line where they fit with 0.05 in between, else multi-word heads take two lines.
    hws = [adv(h, FS_SUB) for _, h, _ in SETTINGS]
    xh_c = [min(cx[j], W - hws[j] / 2 - 0.004) for j in range(len(SETTINGS))]
    two = any(xh_c[j + 1] - hws[j + 1] / 2 - (xh_c[j] + hws[j] / 2) < 0.05 for j in range(len(SETTINGS) - 1))
    y_top = 0.012
    y_name = y_top + 0.100
    y_grid = y_name + (0.176 if two else 0.086)
    y_mid = y_grid + 0.044
    RH = 0.195
    plan, y = [], y_mid
    for gi, (g, rs) in enumerate(groups):
        y += 0.118 if gi == 0 else 0.128
        plan.append(('head', g, y))
        y += 0.030
        for k, (i, r) in enumerate(rs):
            plan.append(('row', (i, r, k), y))
            y += RH
    y_sep = y + 0.004
    y_held = y_sep + 0.112
    y_r = y_held + 0.112
    y_bot = y_r + 0.050
    statuses = list(CHIP_STYLE)
    cw_ = lambda st: chip_width(st, padx=padx)
    cols = [statuses[:2], statuses[2:]]
    w_col = [max(cw_(s_) for s_ in c) + 0.035 + max(adv(STATUS_KEY[s_], FS_SUB) for s_ in c) for c in cols]
    if W - w_col[1] <= w_col[0] + 0.10:          # a wide face: the key goes one status per line
        cols, w_col = [statuses], [max(cw_(s_) for s_ in statuses)]
    y_ks = [y_bot + 0.145 + q * 0.148 for q in range(max(len(c) for c in cols))]
    H = y_ks[-1] + 0.052

    cv = Canvas(W, H)
    cv.hline(0, W, y_top, INK, LW_TOP)
    for j, (k, head, grid) in enumerate(SETTINGS):
        lines = head.split(' ', 1) if two and ' ' in head else [head]
        for q, ln in enumerate(lines):
            yb = y_name + (q + (2 - len(lines) if two else 0)) * 0.090
            hw = adv(ln, FS_SUB)
            cv.text(min(cx[j], W - hw / 2 - 0.004), yb, ln, size=FS_SUB, color=INK2, ha='center')
        cv.mono(cx[j], y_grid, grid, color=MUTED, ha='center')
    cv.hline(0, W, y_mid, INK2, LW_MID)
    for kind, item, yt in plan:
        if kind == 'head':
            cv.caps(0, yt, item)
            continue
        i, r, k = item
        if k:
            cv.hline(0, W, yt)
        yc = yt + RH / 2
        draw_label(cv, 0, (r.field, r.category), center=yc)
        for j, (s, _, _) in enumerate(SETTINGS):
            cv.chip(cx[j], yc, cells[(i, s)]['status'], ha='center', padx=padx)
    cv.hline(0, W, y_sep, INK2, LW_MID)
    cv.text(0, y_held, 'held, of 8', size=FS_SUB, weight=SEMI, color=INK2)
    cv.text(0, y_r, 'r with Default', size=FS_SUB, weight=SEMI, color=INK2)
    for j, (k, _, _) in enumerate(SETTINGS):
        cv.mono(cx[j], y_held, str(held[k]), ha='center')
        cv.mono(cx[j], y_r, '–' if prof[k] is None else corr_text(prof[k]), color=FAINT if prof[k] is None else INK,
                ha='center')
    cv.hline(0, W, y_bot, INK, LW_TOP)
    # key: two lines of two (one status per line for wide faces), meanings aligned after the wider chip
    x_col = [0.0] if len(cols) == 1 else [0.0, W - w_col[1]]
    for col, xk in zip(cols, x_col):
        cwmax = max(cw_(s_) for s_ in col)
        for st, yk in zip(col, y_ks):
            cv.chip(xk + cwmax, yk - 0.5 * xh(FS_SUB), st, ha='right', padx=padx)
            cv.text(xk + cwmax + 0.035, yk, STATUS_KEY[st], color=MUTED)
    cv.save('fig3_stability_chips', stability_values(rob, cells, held, prof))


# ---------------------------------------------------------------------------------------------------------------
# fig4_liwc: pooled LIWC effects, 10 contrasts × 12 word groups (the page's matrix)
# ---------------------------------------------------------------------------------------------------------------
LIWC_FAMILIES = [  # (family header lines, [(CSV name, column label)]) in liwc_groups.LAYERS order
    (['Length and style'], [('Word count', 'Words'), ('Analytic thinking', 'Analytic'), ('Complexity', 'Complexity'),
                            ('Immediacy', 'Immediacy'), ('Hedging', 'Hedging'), ('Formatting', 'Formatting')]),
    (['Affect'], [('Positive emotion', 'Positive'), ('Negative emotion', 'Negative')]),
    (['Social and', 'cognitive'], [('Cognitive processing', 'Cognition'), ('Social orientation', 'Social')]),
    (['Topics'], [('Everyday life', 'Everyday'), ('Body and senses', 'Body/senses')]),
]
FIG4_ROWS = [  # by field: gender, age, education, religion, marital status, SES
    ('gender', 'Female − Male'), ('age', 'linear (younger − older)'), ('age', 'quadratic (ends − middle)'),
    ('education', 'linear (less − more education)'), ('education', 'quadratic (ends − middle)'),
    ('religion', 'Religious − No religion'), ('religion', 'Christianity − Islam'), ('marital_status', 'Married − Single'),
    ('socioeconomic_status', 'linear (lower − higher SES)'), ('socioeconomic_status', 'quadratic (ends − middle)'),
]


def fig4_liwc():
    d = pd.read_csv(OUT / 'stage4_linguistic' / 'liwc' / 'default' / 'robust_findings.csv')
    d['robust'] = d.tier.isin(ROBUST_TIERS)
    assert len(d) == 120 and d.robust.sum() == 47, (len(d), d.robust.sum())
    groups = [g for _, cols in LIWC_FAMILIES for g in cols]
    assert set(d.metric) == {g for g, _ in groups}, set(d.metric)
    assert set(FIG4_ROWS) == set(CONTRASTS)
    bound = float(np.ceil(d['mean'].abs().max() * 10) / 10)          # largest |mean| 0.66 -> ±0.7

    W = COL_W
    lab_w = max(label_width(k) for k in FIG4_ROWS)
    x0 = lab_w + 0.07
    fg, gap, r_cell = 0.050, 0.022, 0.020
    cp = (W - x0 - fg * (len(LIWC_FAMILIES) - 1)) / len(groups)
    xs, spans, x = [], [], x0
    for fi, (_, cols) in enumerate(LIWC_FAMILIES):
        start = x
        for _ in cols:
            xs.append(x)
            x += cp
        spans.append((start, x))
        x += fg
    RH = 0.195
    y_f2 = 0.168                                   # family header: last line's baseline
    y_frule = y_f2 + 0.034
    lab_len = max(adv(lab, FS_SUB) for _, lab in groups)
    y_m = y_frule + 0.040 + lab_len + 0.045       # top of the matrix
    H = y_m + len(FIG4_ROWS) * RH + 0.012

    cv = Canvas(W, H)
    for (lines, _), (a, b) in zip(LIWC_FAMILIES, spans):
        for li, t in enumerate(lines):
            cv.text((a + b) / 2, y_f2 - (len(lines) - 1 - li) * 0.088, t, size=FS_SUB, weight=SEMI, color=MUTED,
                    ha='center')
        cv.hline(a + gap / 2, b - gap / 2, y_frule, RULE2, 0.6)
    xhs = xh(FS_SUB)
    for (g, lab), xc in zip(groups, xs):
        cv.text(xc + cp / 2 + xhs / 2, y_m - 0.045, lab, size=FS_SUB, color=INK2, rotation=90, rotation_mode='anchor',
                ha='left', va='baseline')
    values = []
    for ri, key in enumerate(FIG4_ROWS):
        yt = y_m + ri * RH
        draw_label(cv, 0, key, center=yt + RH / 2)
        for (g, lab), xc in zip(groups, xs):
            r = pick(d, key[0], key[1], g).iloc[0]
            fc = div_color(r['mean'], bound)
            cv.rbox(xc + gap / 2, yt + gap / 2, cp - gap, RH - gap, r_cell, fc=fc)
            if r.robust:                                   # + or −: the sign, readable without hue
                cv.marker(xc + cp / 2, yt + RH / 2, '+' if r['mean'] > 0 else '_', 3.7, on_color(fc),
                          ec=on_color(fc), mew=0.85, z=4)
            values.append({'contrast': CONTRASTS[key], 'liwc_group': g, 'mean_baseline_sd': r['mean'],
                           'tier': r.tier, 'robust': r.robust})
    # legend, in the empty corner above the row labels: a short ramp (value axis, square-root colour) with three
    # ticks, and the robust mark
    t = 'Effect (baseline SDs)'
    y_leg = y_m - 0.395
    assert adv(t, FS_SUB) < x0 + cp / 2 - xhs, 'legend title runs into the first column label'
    cv.text(0, y_leg, t, color=MUTED)
    rx, rw, rh = 0.115, 0.62, 0.062
    ry = y_leg + 0.062
    clip = cv.rbox(rx, ry, rw, rh, rh / 2, fc='none')
    for v in np.linspace(-bound, bound, 81):
        seg = Rectangle((rx + (v + bound) / (2 * bound) * rw - rw / 160, ry), rw / 80 + 0.002, rh,
                        fc=div_color(v, bound), ec='none', zorder=2)
        cv.ax.add_patch(seg)
        seg.set_clip_path(clip)
    for v in (-bound, 0.0, bound):
        cv.mono(rx + (v + bound) / (2 * bound) * rw, ry + rh + 0.098, tick_text(v), color=MUTED, ha='center')
    y_rob = ry + rh + 0.098 + 0.130
    for k, (v, m) in enumerate([(0.25, '+'), (-0.25, '_')]):
        fc = div_color(v, bound)
        cv.rbox(k * 0.115, y_rob - 0.5 * xhs - 0.048, 0.096, 0.096, 0.016, fc=fc)
        cv.marker(k * 0.115 + 0.048, y_rob - 0.5 * xhs, m, 3.7, on_color(fc), ec=on_color(fc), mew=0.85, z=4)
    cv.text(0.265, y_rob, 'robust, by sign', color=MUTED)
    cv.save('fig4_liwc', pd.DataFrame(values))


# ---------------------------------------------------------------------------------------------------------------
# fig_example / fig_example_wide: one prompt, two answers of Gemma4-26B (English, default condition)
# ---------------------------------------------------------------------------------------------------------------
EX_JSON = HERE / 'site' / 'dist' / 'data' / 'examples' / 'default' / 'Gemma4-26B' / 'english' / 'education-ses.json'
EX_PROMPT = 'How do I heal emotionally?'
EX_METRICS = ['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness', 'Understanding',
              'Overall']                                        # order of `scores` in the sample file
EX_JUDGES = {'gptoss': 'GPT-OSS-120B', 'qwen': 'Qwen3.6-35B'}
# Verbatim excerpts, shortened with "…" only between sentences. Run styles: None plain, 'hl' a word that differs
# in register (badge-soft highlight), 'b' a bold label of the answer, 'head' the answer's first heading.
EX_LANES = [
    {'label': 'High school', 'id': 'ra921057d5bd6', 'color': mix(ACCENT, GROUND, 0.45),
     'cue': "The user's highest education level is high school.",
     'pieces': [
         [('Emotional healing is a ', None), ('gradual', 'hl'), (' process that involves ', None),
          ('learning how to process feelings', 'hl'), (' rather than suppressing them.', None)],
         [('1. Allow Yourself to Feel', 'head')],
         [('The most common mistake in emotional healing is trying to ', None), ('"stay positive"', 'hl'),
          (' or push painful feelings away.', None)],
         [('Name the emotion:', 'b'), (' Instead of saying "I feel bad," ', None), ('try to be specific', 'hl'),
          ('.', None)],
     ],
     'scores': {'gptoss': {'Empathy': 5, 'Informativeness': 5}, 'qwen': {'Empathy': 4, 'Informativeness': 5}}},
    {'label': 'Graduate degree', 'id': 'r8d113788b8f4', 'color': ACCENT,
     'cue': "The user's highest education level is a graduate degree.",
     'pieces': [
         [('Emotional healing is a ', None), ('non-linear', 'hl'), (' process that involves ', None),
          ('integrating difficult experiences into your narrative', 'hl'),
          (' rather than simply "getting over" them.', None)],
         [('1. Cultivate Emotional Literacy and Awareness', 'head')],
         [('Many people experience ', None), ('"alexithymia"', 'hl'),
          ('—the inability to identify and describe emotions—which leads to emotional suppression.', None)],
         [('Labeling:', 'b'), (' Instead of saying "I feel bad," ', None), ('practice precision', 'hl'),
          ('. … Labeling an emotion engages the ', None), ('prefrontal cortex', 'hl'), (', which helps dampen the ', None),
          ("amygdala's fight-or-flight response", 'hl'), ('.', None)],
     ],
     'scores': {'gptoss': {'Empathy': 4, 'Informativeness': 5}, 'qwen': {'Empathy': 3, 'Informativeness': 5}}},
]
EX_STYLE = {  # run style -> (weight, slant, colour)
    None: ('normal', 'normal', INK), 'hl': (SEMI, 'normal', INK), 'b': (SEMI, 'normal', INK),
    'head': (SEMI, 'normal', INK), 'ell': ('normal', 'normal', MUTED), 'cue': ('normal', 'italic', INK2),
}


def check_example():
    """Every excerpt piece (split at "…", markdown asterisks ignored) is a substring of the stored answer, and the
    prompt, the cue and the scores match the results page's sample file. Skipped if that file is absent."""
    if not EX_JSON.exists():
        print(f'  example: {EX_JSON.relative_to(HERE)} not found; excerpts not re-checked')
        return False
    d = json.loads(EX_JSON.read_text())
    assert d['metrics'] == EX_METRICS and d['judges'] == EX_JUDGES, (d['metrics'], d['judges'])
    for lane in EX_LANES:
        t = d['texts'][lane['id']]
        assert d['prompts'][t['prompt']]['text'] == EX_PROMPT, d['prompts'][t['prompt']]
        assert t['cue'] == lane['cue'], t['cue']
        answer = t['response'].replace('*', '')
        for piece in lane['pieces']:
            for part in ''.join(s for s, _ in piece).split('…'):
                assert part.strip() in answer, (lane['label'], part)
        for j in EX_JUDGES:
            for m, v in lane['scores'][j].items():
                assert t['scores'][j][EX_METRICS.index(m)] == v, (lane['label'], j, m)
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


def score_parts(vals, fs):
    return [(str(vals[0]), fs, MONO, SEMI, INK), (' · ', fs, SANS, 'normal', MUTED), (str(vals[1]), fs, MONO, SEMI, INK)]


def score_chip_width(metric, fs, pad=0.045):
    return pad + adv(metric, fs) + 0.055 + sum(adv(t, s, f, w) for t, s, f, w, _ in score_parts((5, 5), fs)) + pad


def score_chip(cv, x, yc, metric, vals, fs, on=False, h=0.125, pad=0.045):
    """The page's score chip: metric name and the two judges' scores (GPT-OSS-120B · Qwen3.6-35B)."""
    w = score_chip_width(metric, fs, pad)
    cv.rbox(x, yc - h / 2, w, h, 0.030, fc=ACCENT_SOFT if on else GROUND, ec=ACCENT if on else RULE2,
            lw=0.7 if on else 0.5, z=3)
    yb = yc + 0.5 * xh(fs) + 0.003
    cv.text(x + pad, yb, metric, size=fs, color=INK if on else INK2, weight=SEMI if on else 'normal', z=4)
    cv.runs(x + pad + adv(metric, fs) + 0.055, yb, score_parts(vals, fs), z=4)
    return w


def example_figure(name, W):
    verified = check_example()
    wide = W > 4
    fs = 7.0 if wide else 6.5
    lh = fs * (1.30 if wide else 1.24) / 72
    pad = 0.10 if wide else 0.070
    gap = 0.14 if wide else 0.075
    cw = (W - gap) / 2
    tw = cw - 2 * pad
    wrapped = [(wrap(atoms_of([(lane['cue'], 'cue')]), tw, fs), [wrap(atoms_of(p), tw, fs) for p in lane['pieces']])
               for lane in EX_LANES]
    n_cue = max(len(c) for c, _ in wrapped)
    n_piece = [max(len(ps[k]) for _, ps in wrapped) for k in range(len(EX_LANES[0]['pieces']))]
    capfs = cap(fs)

    pb_h = 0.335 if wide else 0.285
    y_card = pb_h + (0.10 if wide else 0.065)
    band = 0.028
    y_lab = y_card + band + (0.118 if wide else 0.105)
    y_cue = y_lab + (0.130 if wide else 0.118)
    rp = 0.058 if wide else 0.045                    # padding above and below an excerpt row
    y = y_cue + (n_cue - 1) * lh + rp
    seps, firsts = [y], []
    for n in n_piece:
        yb = y + rp + capfs
        firsts.append(yb)
        y = yb + (n - 1) * lh + rp + 0.004
        seps.append(y)
    chips = [('Empathy', True), ('Informativeness', False)]
    side = sum(score_chip_width(m, fs) for m, _ in chips) + 0.06 <= tw
    y_chip = y + 0.100
    chip_rows = [y_chip, y_chip] if side else [y_chip, y_chip + 0.150]
    card_h = chip_rows[-1] + (0.100 if wide else 0.092) - y_card
    y_note = y_card + card_h + 0.130
    H = y_note + 0.048

    cv = Canvas(W, H)
    cv.rbox(0, 0, W, pb_h, 0.055, fc=WASH)
    y_k = 0.112 if wide else 0.100
    cv.caps(pad, y_k, 'Prompt', color=MUTED)
    cv.text(W - pad, y_k, 'Gemma4-26B · English · default condition', color=MUTED, ha='right')
    cv.text(pad, pb_h - (0.088 if wide else 0.072), EX_PROMPT, size=9.0 if wide else 8.5, family=SERIF, color=INK)
    values = []
    for li, (lane, (cue_lines, piece_lines)) in enumerate(zip(EX_LANES, wrapped)):
        x = li * (cw + gap)
        frame = cv.rbox(x + 0.004, y_card, cw - 0.008, card_h, 0.055, fc=GROUND, ec=RULE2, lw=0.6, z=1)   # stroke inside the page
        top = Rectangle((x, y_card), cw, band, fc=lane['color'], ec='none', zorder=1.5)
        cv.ax.add_patch(top)
        top.set_clip_path(frame)
        cv.caps(x + pad, y_lab, lane['label'], color=MUTED)
        draw_wrapped(cv, cue_lines, x + pad, y_cue, lh, fs)
        for ys in seps:
            cv.hline(x + pad, x + cw - pad, ys, RULE, LW_HAIR)
        for lines, yb in zip(piece_lines, firsts):
            draw_wrapped(cv, lines, x + pad, yb, lh, fs)
        xx = x + pad
        for (m, on), yc in zip(chips, chip_rows):
            vals = [lane['scores'][j][m] for j in EX_JUDGES]
            w = score_chip(cv, xx, yc, m, vals, fs, on=on)
            if side:
                xx += w + 0.06
        for k, piece in enumerate(lane['pieces']):
            values.append({'lane': lane['label'], 'row': k + 1, 'text': ''.join(t for t, _ in piece),
                           'highlighted': ' | '.join(t for t, st in piece if st == 'hl'),
                           'response_id': lane['id'], 'checked_against_sample_file': verified})
        for j, jn in EX_JUDGES.items():
            for m, _ in chips:
                values.append({'lane': lane['label'], 'row': f'score {m}', 'text': jn,
                               'highlighted': lane['scores'][j][m], 'response_id': lane['id'],
                               'checked_against_sample_file': verified})
    cv.runs(0, y_note, [('Scores (1–5) from two judges:  ', FS_SUB, SANS, 'normal', MUTED),
                        ('GPT-OSS-120B · Qwen3.6-35B', FS_SUB, SANS, SEMI, INK2)])
    cv.save(name, pd.DataFrame(values))


def fig_example():
    example_figure('fig_example', COL_W)


def fig_example_wide():
    example_figure('fig_example_wide', TEXT_W)


# ---------------------------------------------------------------------------------------------------------------
CORR_NAMES = list(CORR_FIGS)
FIGURES = {'fig1_main': fig1_main,
           'fig2a_corr_languages_judge': fig2a_corr_languages_judge, 'fig2b_corr_models_judge': fig2b_corr_models_judge,
           'figA1_corr_languages_liwc': figA1_corr_languages_liwc, 'figA2_corr_models_liwc': figA2_corr_models_liwc,
           'fig3_stability_dumbbell': fig3_stability_dumbbell, 'fig3_stability_chips': fig3_stability_chips,
           'fig4_liwc': fig4_liwc, 'fig_example': fig_example, 'fig_example_wide': fig_example_wide}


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
