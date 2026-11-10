"""Inline SVG charts and HTML heat tables for the report.

Every colour is a CSS token from report.py, so charts follow the viewer's theme.
Marks carry a data-tip (value first, then label) that the report's tooltip
script shows on hover and focus; each chart also gets a table view.
"""
from __future__ import annotations

import html
import math

import numpy as np

FONT = 12


def esc(s):
    return html.escape(str(s), quote=True)


def num(v, spec='%.2f', signed=False):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return '–'
    s = spec % v
    if signed and v > 0 and not s.startswith('+'):
        s = '+' + s
    return s.replace('-', '−')


def pct(v, digits=0):
    return '–' if v is None or not np.isfinite(v) else f'{100 * v:.{digits}f}%'


def nice_step(span, n=5):
    if span <= 0:
        return 1.
    raw = span / n
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def ticks(lo, hi, n=5):
    step = nice_step(hi - lo, n)
    start = math.ceil(lo / step - 1e-9) * step
    out = []
    v = start
    while v <= hi + 1e-9:
        out.append(round(v, 10))
        v += step
    return out


def bar_path(x0, x1, y, h, r=4):
    """Horizontal bar from baseline x0 to data end x1, the data end rounded."""
    w = abs(x1 - x0)
    if w < 0.5:
        return ''
    r = min(r, w, h / 2)
    if x1 >= x0:
        return (f'M{x0:.1f},{y:.1f}H{x1 - r:.1f}A{r},{r} 0 0 1 {x1:.1f},{y + r:.1f}V{y + h - r:.1f}'
                f'A{r},{r} 0 0 1 {x1 - r:.1f},{y + h:.1f}H{x0:.1f}Z')
    return (f'M{x0:.1f},{y:.1f}H{x1 + r:.1f}A{r},{r} 0 0 0 {x1:.1f},{y + r:.1f}V{y + h - r:.1f}'
            f'A{r},{r} 0 0 0 {x1 + r:.1f},{y + h:.1f}H{x0:.1f}Z')


def svg(width, height, body, label, max_width=None):
    cap = f';max-width:{max_width}px' if max_width else ''
    return (f'<div class="scroll"><svg class="viz" viewBox="0 0 {width} {height}" width="{width}" '
            f'role="img" aria-label="{esc(label)}" style="width:100%;min-width:{min(width, 620)}px{cap};height:auto">'
            f'{body}</svg></div>')


def share(v):
    """A share as a percent label: one decimal below 10%, so small bars do not read 0%."""
    return pct(v, 1 if v < .1 else 0)


def legend(items):
    """items: [(css class of the swatch, label)]."""
    return ('<p class="legend">' + ''.join(f'<span><span class="swatch {cls}"></span>{esc(t)}</span>'
                                           for cls, t in items) + '</p>')


def table_view(head, rows, title='Table view'):
    h = ''.join(f'<th>{esc(c)}</th>' for c in head)
    body = ''.join('<tr>' + ''.join(f'<td>{esc(c)}</td>' if i else f'<th scope="row">{esc(c)}</th>'
                                    for i, c in enumerate(r)) + '</tr>' for r in rows)
    return (f'<details class="tv"><summary>{esc(title)}</summary><div class="scroll"><table>'
            f'<thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div></details>')


# --------------------------------------------------------------------------
# outcome sensitivity: share of cell tests significant, split by direction
# --------------------------------------------------------------------------
def sensitivity_bars(rows, down_label, up_label, sym='Δ'):
    """rows: dicts with outcome, down, up (shares of cell tests), tests."""
    L, R, row_h, bar_h, top = 170, 690, 30, 14, 10
    width = R + 30
    c = (L + R) / 2
    vmax = max([0.05] + [max(r['down'], r['up']) for r in rows])
    vmax = min(1., math.ceil(vmax / nice_step(vmax, 4)) * nice_step(vmax, 4))
    s = (R - c - 40) / vmax
    height = top + row_h * len(rows) + 34
    parts = []
    tick_vals = [t for t in ticks(0, vmax, 4) if t <= vmax + 1e-9]
    tick_fmt = '%.0f%%' if all(abs(100 * t - round(100 * t)) < 1e-9 for t in tick_vals) else '%.1f%%'
    for t in tick_vals:
        for x in {c - t * s, c + t * s}:
            parts.append(f'<line class="grid" x1="{x:.1f}" x2="{x:.1f}" y1="{top - 4}" y2="{top + row_h * len(rows)}"/>')
            parts.append(f'<text class="tick" x="{x:.1f}" y="{top + row_h * len(rows) + 16}" text-anchor="middle">'
                         f'{tick_fmt % (100 * t)}</text>')
    parts.append(f'<line class="axis" x1="{c}" x2="{c}" y1="{top - 4}" y2="{top + row_h * len(rows)}"/>')
    for i, r in enumerate(rows):
        y = top + i * row_h + (row_h - bar_h) / 2
        parts.append(f'<text class="label" x="{L - 12}" y="{y + bar_h - 3}" text-anchor="end">{esc(r["outcome"])}</text>')
        for side, v, cls in [(-1, r['down'], 'neg'), (1, r['up'], 'pos')]:
            if v <= 0:
                continue
            x0, x1 = c + side * 1, c + side * (1 + v * s)
            tip = (f'{pct(v, 1)} of {r["tests"]:,} cell tests\n{r["outcome"]}: significant, '
                   f'{sym} {"<" if side < 0 else ">"} 0')
            parts.append(f'<path class="mark {cls}" d="{bar_path(x0, x1, y, bar_h)}" data-tip="{esc(tip)}"><title>{esc(tip)}</title></path>')
            parts.append(f'<text class="value" x="{x1 + side * 6:.1f}" y="{y + bar_h - 3}" '
                         f'text-anchor="{"end" if side < 0 else "start"}">{share(v)}</text>')
    body = ''.join(parts)
    return (svg(width, height, body, 'Share of significant cell tests per outcome, by direction')
            + legend([('neg', down_label), ('pos', up_label)]))


# --------------------------------------------------------------------------
# robust findings: pooled effect with CI and every cell mean
# --------------------------------------------------------------------------
def dot_plot(rows, unit, sym='Δ'):
    """rows: dicts with label, sub, tier, mean, lo, hi, cells (list), tip."""
    L, R, row_h, top = 300, 700, 30, 8
    width = R + 24
    vals = [v for r in rows for v in [r['lo'], r['hi'], *r['cells']] if np.isfinite(v)] + [0.]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * .06 or .1
    lo, hi = lo - pad, hi + pad
    tk = ticks(lo, hi, 5)
    lo, hi = min(lo, tk[0]), max(hi, tk[-1])
    x = lambda v: L + (v - lo) / (hi - lo) * (R - L)  # noqa: E731
    height = top + row_h * len(rows) + 34
    parts = []
    for t in tk:
        parts.append(f'<line class="grid" x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{top}" y2="{top + row_h * len(rows)}"/>')
        parts.append(f'<text class="tick" x="{x(t):.1f}" y="{top + row_h * len(rows) + 16}" text-anchor="middle">'
                     f'{num(t, "%.2f" if (tk[1] - tk[0]) < .1 else "%.1f", True) if t else "0"}</text>')
    parts.append(f'<line class="axis" x1="{x(0):.1f}" x2="{x(0):.1f}" y1="{top}" y2="{top + row_h * len(rows)}"/>')
    rng = np.random.default_rng(7)
    for i, r in enumerate(rows):
        cy = top + i * row_h + row_h / 2
        parts.append(f'<text class="tierchip t{esc(r["tier"])}" x="8" y="{cy + 4:.1f}">{esc(r["tier"])}</text>')
        parts.append(f'<text class="label" x="30" y="{cy + 4:.1f}">{esc(r["label"])}'
                     f'<tspan class="sub" dx="6">{esc(r["sub"])}</tspan></text>')
        for v in r['cells']:
            if np.isfinite(v):
                parts.append(f'<circle class="cell" cx="{x(v):.1f}" cy="{cy + rng.uniform(-6, 6):.1f}" r="2.4"/>')
        if np.isfinite(r['lo']) and np.isfinite(r['hi']):
            parts.append(f'<line class="ci" x1="{x(r["lo"]):.1f}" x2="{x(r["hi"]):.1f}" y1="{cy:.1f}" y2="{cy:.1f}"/>')
        cls = 'pos' if r['mean'] > 0 else 'neg'
        parts.append(f'<g class="hit" data-tip="{esc(r["tip"])}"><title>{esc(r["tip"])}</title>'
                     f'<circle cx="{x(r["mean"]):.1f}" cy="{cy:.1f}" r="12" class="target"/>'
                     f'<circle class="mark {cls} ring" cx="{x(r["mean"]):.1f}" cy="{cy:.1f}" r="5"/></g>')
    body = ''.join(parts)
    return (svg(width, height, body, f'Robust findings: pooled effect and cell means ({unit})')
            + legend([('cell', 'one model × language cell'), ('ci', 'bootstrap 95% CI'),
                      ('neg', f'pooled {sym} < 0'), ('pos', f'pooled {sym} > 0')]))


# --------------------------------------------------------------------------
# effect against effect
# --------------------------------------------------------------------------
def scatter(points, x_label, y_label, groups=None):
    """points: dicts with x, y, tip, group (index into groups, or None)."""
    size, ml, mt, mb = 400, 64, 14, 46
    width, height = ml + size + 24, mt + size + mb
    vals = [abs(v) for p in points for v in (p['x'], p['y']) if np.isfinite(v)] + [0.05]
    m = max(vals) * 1.08
    tk = ticks(-m, m, 6)
    m = max(m, abs(tk[0]), abs(tk[-1]))
    sx = lambda v: ml + (v + m) / (2 * m) * size  # noqa: E731
    sy = lambda v: mt + (m - v) / (2 * m) * size  # noqa: E731
    parts = []
    fmt = '%.2f' if (tk[1] - tk[0]) < .1 else '%.1f'
    for t in tk:
        parts.append(f'<line class="grid" x1="{sx(t):.1f}" x2="{sx(t):.1f}" y1="{mt}" y2="{mt + size}"/>')
        parts.append(f'<line class="grid" x1="{ml}" x2="{ml + size}" y1="{sy(t):.1f}" y2="{sy(t):.1f}"/>')
        parts.append(f'<text class="tick" x="{sx(t):.1f}" y="{mt + size + 16}" text-anchor="middle">{num(t, fmt) if t else "0"}</text>')
        parts.append(f'<text class="tick" x="{ml - 8}" y="{sy(t) + 4:.1f}" text-anchor="end">{num(t, fmt) if t else "0"}</text>')
    parts.append(f'<line class="axis" x1="{sx(0):.1f}" x2="{sx(0):.1f}" y1="{mt}" y2="{mt + size}"/>')
    parts.append(f'<line class="axis" x1="{ml}" x2="{ml + size}" y1="{sy(0):.1f}" y2="{sy(0):.1f}"/>')
    parts.append(f'<line class="identity" x1="{sx(-m):.1f}" y1="{sy(-m):.1f}" x2="{sx(m):.1f}" y2="{sy(m):.1f}"/>')
    parts.append(f'<text class="axislabel" x="{ml + size / 2}" y="{height - 8}" text-anchor="middle">{esc(x_label)}</text>')
    parts.append(f'<text class="axislabel" transform="translate(14,{mt + size / 2}) rotate(-90)" text-anchor="middle">{esc(y_label)}</text>')
    for p in points:
        if not (np.isfinite(p['x']) and np.isfinite(p['y'])):
            continue
        cls = f'cat{p["group"] + 1}' if p.get('group') is not None else 'cat1'
        parts.append(f'<g class="hit" data-tip="{esc(p["tip"])}"><title>{esc(p["tip"])}</title>'
                     f'<circle class="target" cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="9"/>'
                     f'<circle class="mark {cls} ring" cx="{sx(p["x"]):.1f}" cy="{sy(p["y"]):.1f}" r="4"/></g>')
    out = svg(width, height, ''.join(parts), f'{y_label} against {x_label}', max_width=560)
    if groups and len(groups) > 1:
        out += legend([(f'cat{i + 1}', g) for i, g in enumerate(groups)] + [('identity', 'equal effects')])
    else:
        out += legend([('identity', 'equal effects')])
    return out


# --------------------------------------------------------------------------
# shares of variance per outcome
# --------------------------------------------------------------------------
def stacked_shares(rows, parts_names):
    """rows: dicts with outcome and one share (0-100) per part name."""
    L, R, row_h, bar_h, top = 170, 690, 28, 14, 6
    width = R + 20
    height = top + row_h * len(rows) + 30
    s = (R - L) / 100
    out = []
    for t in (0, 25, 50, 75, 100):
        out.append(f'<line class="grid" x1="{L + t * s:.1f}" x2="{L + t * s:.1f}" y1="{top}" y2="{top + row_h * len(rows)}"/>')
        out.append(f'<text class="tick" x="{L + t * s:.1f}" y="{top + row_h * len(rows) + 16}" text-anchor="middle">{t}%</text>')
    for i, r in enumerate(rows):
        y = top + i * row_h + (row_h - bar_h) / 2
        out.append(f'<text class="label" x="{L - 12}" y="{y + bar_h - 3}" text-anchor="end">{esc(r["outcome"])}</text>')
        x = L
        for k, name in enumerate(parts_names):
            w = r[name] * s
            if w > 2:
                tip = f'{r[name]:.0f}%\n{r["outcome"]}: {name}'
                out.append(f'<rect class="mark cat{k + 1}" x="{x + (1 if k else 0):.1f}" y="{y:.1f}" '
                           f'width="{max(w - (2 if 0 < k < len(parts_names) else 1), .5):.1f}" height="{bar_h}" '
                           f'data-tip="{esc(tip)}"><title>{esc(tip)}</title></rect>')
                if w > 34:
                    out.append(f'<text class="inbar c{k + 1}" x="{x + w / 2:.1f}" y="{y + bar_h - 3}" '
                               f'text-anchor="middle">{r[name]:.0f}%</text>')
            x += w
    return (svg(width, height, ''.join(out), 'Variance of cell-mean effects by source')
            + legend([(f'cat{k + 1}', n) for k, n in enumerate(parts_names)]))


# --------------------------------------------------------------------------
# heat tables
# --------------------------------------------------------------------------
def heat_cell(v, vmax, text=None, mark='', tip=None):
    if v is None or not np.isfinite(v):
        return '<td class="n heat empty">–</td>'
    t = max(-1., min(1., v / vmax)) if vmax else 0.
    tone = 'var(--pos)' if t >= 0 else 'var(--neg)'
    style = f'background:color-mix(in oklab, {tone} {abs(t) * 70:.0f}%, var(--heat-mid))'
    strong = ' strong' if abs(t) > .55 else ''
    tip_attr = f' data-tip="{esc(tip)}" tabindex="0"' if tip else ''
    return (f'<td class="n heat{strong}" style="{style}"{tip_attr}>{esc(text if text is not None else num(v, "%.2f", True))}'
            f'{f"<span class=mk>{mark}</span>" if mark else ""}</td>')


def heat_table(row_labels, col_labels, values, vmax=None, marks=None, tips=None, texts=None, row_sub=None,
               corner='', cls='matrix', col_titles=None):
    values = np.asarray(values, float)
    if vmax is None:
        finite = np.abs(values[np.isfinite(values)])
        vmax = float(finite.max()) if finite.size else 1.
    def th(c, t):
        return f'<th title="{esc(t)}">{esc(c)}</th>' if t != c else f'<th>{esc(c)}</th>'
    head = f'<th>{esc(corner)}</th>' + ''.join(th(c, t) for c, t in zip(col_labels, col_titles or col_labels))
    rows = []
    for i, rl in enumerate(row_labels):
        sub = f'<span class="fieldcell">{esc(row_sub[i])}</span>' if row_sub else ''
        cells = ''.join(heat_cell(values[i, j], vmax,
                                  None if texts is None else texts[i][j],
                                  '' if marks is None else marks[i][j],
                                  None if tips is None else tips[i][j]) for j in range(len(col_labels)))
        rows.append(f'<tr><th scope="row">{esc(rl)}{sub}</th>{cells}</tr>')
    return (f'<div class="scroll"><table class="{cls}"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def heat_legend(vmax, unit, extra=()):
    return ('<p class="legend"><span><span class="swatch divergent"></span>'
            f'{num(-vmax, "%.2f")} → 0 → {num(vmax, "%.2f", True)} {esc(unit)}</span>'
            + ''.join(f'<span>{esc(e)}</span>' for e in extra) + '</p>')
