"""A tiny document model rendered to both Markdown and HTML.

Prose uses Markdown inline markup (**bold**, *italic*, `code`); tables are
DataFrames. One source feeds REPORT.md and report.html, so the two cannot
drift apart, and every number reaches them from a CSV via report.py.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from style import CSS


@dataclass
class H2:
    num: str
    title: str
    question: str = ''
    anchor: str = ''


@dataclass
class H3:
    title: str


@dataclass
class P:
    text: str


@dataclass
class Note:
    text: str


@dataclass
class Callout:
    paras: list


@dataclass
class UL:
    items: list


@dataclass
class Table:
    df: pd.DataFrame
    fmts: dict = field(default_factory=dict)
    signed: set = field(default_factory=set)
    note: str = ''
    cls: str = ''


@dataclass
class Heat:
    df: pd.DataFrame
    note: str = ''
    labels: dict = field(default_factory=dict)   # column header overrides; default cuts names to 5 characters
    vmax: float = 1.0                            # value at which the colour saturates
    legend: str = ''                             # replaces the correlation legend when set
    bold: object = None                          # optional boolean frame; default bolds .7 < |v| < .999


@dataclass
class Raw:
    """Pre-rendered HTML (a chart); Markdown gets `md` in its place."""
    html: str
    md: str = ''


@dataclass
class Top:
    """Robust-findings table with a zero-centred effect bar."""
    df: pd.DataFrame          # columns: rank, tier, effect, field, metric, delta, ci, dz, cells, q1, q2
    heads: list
    note: str = ''


def fmtv(v, spec='%.3f', signed=False):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ''
    if isinstance(v, (bool, np.bool_)):
        return 'yes' if v else 'no'
    if isinstance(v, (int, np.integer)):
        return f'{v:,}' if abs(v) >= 10000 else str(v)
    if isinstance(v, (float, np.floating)):
        s = spec % v
        if signed and v > 0 and not s.startswith('+'):
            s = '+' + s
        return s.replace('-', '−')
    return str(v)


# ------------------------------------------------------------------ markdown
def _md_inline(t):
    return t


def md_table(df, fmts, signed):
    cols = list(df.columns)
    esc = lambda x: str(x).replace('|', '\\|')
    head = '| ' + ' | '.join(esc(c) for c in cols) + ' |'
    rule = '| ' + ' | '.join('---' if i == 0 else '---:' if pd.api.types.is_numeric_dtype(df[c]) else '---'
                             for i, c in enumerate(cols)) + ' |'
    rows = ['| ' + ' | '.join(esc(fmtv(v, fmts.get(c, '%.3f'), c in signed)) for c, v in zip(cols, r)) + ' |'
            for r in df.itertuples(index=False)]
    return '\n'.join([head, rule, *rows])


def to_md(blocks, title):
    out = [f'# {title}', '']
    for b in blocks:
        if isinstance(b, H2):
            out += [f'## {b.num} {b.title}'.replace('  ', ' ').strip(), '']
            if b.question:
                out += [f'*{b.question}*', '']
        elif isinstance(b, H3):
            out += [f'### {b.title}', '']
        elif isinstance(b, P):
            out += [b.text, '']
        elif isinstance(b, Note):
            out += [f'<sub>{b.text}</sub>', '']
        elif isinstance(b, Callout):
            out += ['> ' + '\n>\n> '.join(b.paras), '']
        elif isinstance(b, UL):
            out += [f'- {i}' for i in b.items] + ['']
        elif isinstance(b, Table):
            out += [md_table(b.df, b.fmts, b.signed), '']
            if b.note:
                out += [f'<sub>{b.note}</sub>', '']
        elif isinstance(b, Raw):
            if b.md:
                out += [b.md, '']
        elif isinstance(b, Heat):
            d = b.df.round(2).reset_index().rename(columns={'index': ''})
            out += [md_table(d, {c: '%.2f' for c in d.columns}, set()), '']
            if b.note:
                out += [f'<sub>{b.note}</sub>', '']
        elif isinstance(b, Top):
            # HTML shows the field under the category; Markdown folds it into one cell.
            d = b.df.copy()
            d['effect'] = d.effect + ' (' + d.field + ')'
            d = d.drop(columns='field')
            d.columns = [h.replace('<sub>z</sub>', 'z') for h in b.heads]
            fm = {c: '%.3f' for c in d.columns}
            fm[d.columns[6]] = '%.2f'
            fm[d.columns[8]] = '%.4f'
            out += [md_table(d, fm, {d.columns[4]}), '']
            if b.note:
                out += [f'<sub>{b.note}</sub>', '']
    return '\n'.join(out)


# ---------------------------------------------------------------------- html
def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', r'<a href="\2">\1</a>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', t)
    return t


def html_table(df, fmts, signed, cls=''):
    narrow = ' narrow' if len(df.columns) <= 5 else ''
    head = ''.join(f'<th>{inline(str(c))}</th>' for c in df.columns)
    rows = []
    for r in df.itertuples(index=False):
        cells = []
        for i, (c, v) in enumerate(zip(df.columns, r)):
            if i == 0 and not isinstance(v, (int, float, np.integer, np.floating)):
                cells.append(f'<th scope="row">{inline(str(v))}</th>')
            elif isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, (bool, np.bool_)):
                txt = fmtv(v, fmts.get(c, '%.3f'), c in signed)
                tone = ''
                if c in signed and not (isinstance(v, float) and np.isnan(v)) and abs(v) > 1e-12:
                    tone = ' pos' if v > 0 else ' neg'
                cells.append(f'<td class="n{tone}">{txt}</td>')
            else:
                cells.append(f'<td class="left">{inline(fmtv(v))}</td>')
        rows.append('<tr>' + ''.join(cells) + '</tr>')
    return (f'<div class="scroll"><table class="{cls}{narrow}"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def html_heat(df, labels=None, vmax=1.0, legend='', bold_mask=None):
    def cell(v, strong=None):
        if np.isnan(v):
            return '<td class="n heat">–</td>'
        t = max(-1., min(1., v / vmax))
        tone = 'var(--pos)' if t >= 0 else 'var(--neg)'
        bold = ' style2' if (strong if strong is not None else .7 < abs(v) < .999) else ''
        return (f'<td class="n heat{bold}" style="background:color-mix(in oklab, {tone} {abs(t)*62:.0f}%, '
                f'var(--surface))">{fmtv(v, "%.2f")}</td>')
    labels = labels or {}
    head = '<th></th>' + ''.join(f'<th>{html.escape(labels.get(c, str(c)[:5]))}</th>' for c in df.columns)
    rows = ''.join(f'<tr><th scope="row">{html.escape(str(i))}</th>' +
                   ''.join(cell(v, None if bold_mask is None else bool(bold_mask.loc[i, c])) for c, v in df.loc[i].items())
                   + '</tr>' for i in df.index)
    # The default legend is the correlation one; `legend` replaces the text after the swatch.
    legend = legend or '−1 → 0 → +1</span><span>Bold = |r| &gt; 0.70'
    return (f'<div class="scroll"><table class="matrix"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'
            '<p class="legend"><span><span class="swatch" style="background:linear-gradient(90deg,var(--neg),'
            f'var(--surface),var(--pos))"></span>{legend}</span></p>')


def html_top(b):
    d = b.df
    scale = float(np.nanmax(np.abs(d['delta']))) or 1.
    rows = []
    for r in d.itertuples(index=False):
        w = min(abs(r.delta) / scale, 1.) * 50
        tone = 'pos' if r.delta > 0 else 'neg'
        side = 'left:50%' if r.delta > 0 else 'right:50%'
        bar = (f'<td class="bar"><span class="barrow"><span class="track"><span class="fill {tone}" '
               f'style="{side};width:{w:.1f}%"></span></span><span class="barval {tone}">{fmtv(r.delta, "%.2f", True)}'
               f'</span></span></td>')
        rows.append(f'<tr><td class="n rk">{r.rank}</td><td><span class="tier t{r.tier}">{r.tier}</span></td>'
                    f'<th scope="row">{html.escape(r.effect)}<span class="fieldcell">{html.escape(r.field)}</span></th>'
                    f'<td class="left">{html.escape(r.metric)}</td>{bar}'
                    f'<td class="n sub">{html.escape(r.ci)}</td>'
                    f'<td class="n{" neg" if r.dz < 0 else " pos"}">{fmtv(r.dz, "%.2f", True)}</td>'
                    f'<td class="n">{html.escape(str(r.cells))}</td>'
                    f'<td class="n">{fmtv(r.q1, "%.4f")}</td><td class="n">{fmtv(r.q2, "%.3f")}</td></tr>')
    heads = ''.join(f'<th>{h}</th>' for h in b.heads)
    return (f'<div class="scroll"><table class="top20"><thead><tr>{heads}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            '<p class="legend"><span><span class="swatch" style="background:var(--neg)"></span>score falls</span>'
            '<span><span class="swatch" style="background:var(--pos)"></span>score rises</span>'
            '<span>bars share one scale, zero centred</span></p>')


def to_html(blocks, title, masthead, rail):
    parts, open_section = [], False
    for b in blocks:
        if isinstance(b, H2):
            if open_section:
                parts.append('</section>')
            open_section = True
            parts.append(f'<section id="{b.anchor}"><div class="qhead"><span class="qnum">{b.num}</span>'
                         f'<h2>{inline(b.title)}</h2></div>')
            if b.question:
                parts.append(f'<p class="question">{inline(b.question)}</p>')
        elif isinstance(b, H3):
            parts.append(f'<h3>{inline(b.title)}</h3>')
        elif isinstance(b, P):
            parts.append(f'<p>{inline(b.text)}</p>')
        elif isinstance(b, Note):
            parts.append(f'<p class="note">{inline(b.text)}</p>')
        elif isinstance(b, Callout):
            parts.append('<div class="finding">' + ''.join(f'<p>{inline(t)}</p>' for t in b.paras) + '</div>')
        elif isinstance(b, UL):
            parts.append('<ul>' + ''.join(f'<li>{inline(i)}</li>' for i in b.items) + '</ul>')
        elif isinstance(b, Table):
            parts.append(html_table(b.df, b.fmts, b.signed, b.cls))
            if b.note:
                parts.append(f'<p class="note">{inline(b.note)}</p>')
        elif isinstance(b, Heat):
            parts.append(html_heat(b.df, b.labels, b.vmax, b.legend, b.bold))
            if b.note:
                parts.append(f'<p class="note">{inline(b.note)}</p>')
        elif isinstance(b, Raw):
            parts.append(b.html)
        elif isinstance(b, Top):
            parts.append(html_top(b))
            if b.note:
                parts.append(f'<p class="note">{inline(b.note)}</p>')
    if open_section:
        parts.append('</section>')
    nav = ''.join(f'<li><a href="#{a}"><span class="qn">{k}</span>{inline(t)}</a></li>' for a, k, t in rail)
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f'<title>{html.escape(title)}</title>\n{CSS}\n</head>\n<body>\n<div class="wrap">\n{masthead}\n'
            f'<div class="body"><nav class="rail" aria-label="Sections"><ol>{nav}</ol></nav><main>\n'
            + '\n'.join(parts) + '\n</main></div></div>\n</body>\n</html>\n')
