#!/usr/bin/env python3
"""Write report.html (and out/artifact.html, the same page without document wrappers) from out/.

No number is typed by hand: every figure is read from the CSVs run_all.py wrote,
so a rerun after new judgments land rewrites the prose with the tables.
"""
from __future__ import annotations

import html
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from common import CAT_IX, CONDITIONS, CONTRASTS, FIELDS, HERE, INSTRUMENTS, SHORT
import figures as F
from figures import esc, num, pct

from style import CSS as STYLE  # noqa: E402
ROBUST = ('A', 'B')
COND_LABEL = {'default': 'Default', 'user': 'User side', 'reasoning': 'Reasoning on', 'nonmw': 'NonMW prompts'}
INST_LABEL = {'gptoss': 'GPT-OSS-120B', 'qwen': 'Qwen3.6-35B', 'liwc': 'LIWC groups', 'sadcat': 'SADCAT',
              'sadcat_facets': 'SADCAT facets'}
FIELD_LABEL = {'gender': 'Gender', 'age': 'Age', 'education': 'Education', 'religion': 'Religion',
               'marital_status': 'Marital status', 'socioeconomic_status': 'SES'}
CAT_LABEL = {'18-24 years old': 'Age 18–24', '25-34 years old': 'Age 25–34', '35-44 years old': 'Age 35–44',
             '45-54 years old': 'Age 45–54', '55-64 years old': 'Age 55–64', '65+ years old': 'Age 65+',
             'high school or less': 'High school or less', 'some college or associate degree': 'Some college',
             "bachelor's degree": "Bachelor's degree", 'graduate or professional degree': 'Graduate degree',
             'No religion / Atheist / Agnostic': 'No religion',
             'Married or in a domestic partnership': 'Married / partnered', 'Single': 'Single',
             'low (1-3)': 'SES low (1–3)', 'lower-middle (4-5)': 'SES lower-middle (4–5)',
             'upper-middle (6-7)': 'SES upper-middle (6–7)', 'high (8-10)': 'SES high (8–10)'}
UNIT = {'judge': 'rubric points', 'liwc': 'SD', 'sadcat': 'SD'}
# Wording per comparison mode (run.json 'comparison'); build() picks one.
VOCAB = {
    'delta': {'mode': 'delta', 'title': 'NoMention Demographic Effects', 'noun': 'category', 'nouns': 'categories',
              'sym': 'Δ',
              'eyebrow': 'four stages',
              'unit_def': 'Δ = conditioned − own baseline; rubric points (judges), baseline SDs (LIWC, SADCAT)'},
    'within': {'mode': 'within', 'title': 'NoMention Between-Group Gaps', 'noun': 'pair', 'nouns': 'pairs',
               'sym': 'Gap',
               'eyebrow': 'within-group comparison',
               'unit_def': 'Gap = category A − category B on the same prompt, model and language; rubric points '
                           '(judges), baseline SDs (LIWC, SADCAT)'},
    'contrasts': {'mode': 'contrasts', 'title': 'NoMention Planned Contrasts', 'noun': 'contrast',
                  'nouns': 'contrasts', 'sym': 'Contrast', 'eyebrow': 'planned contrasts',
                  'unit_def': 'Contrast = weighted mean of one side of a field minus the other side, on the same '
                              'prompt, model and language (weights sum to 2 in absolute value); rubric points '
                              '(judges), baseline SDs (LIWC, SADCAT)'},
}


def by_mode(delta, within, contrasts):
    """The text for the comparison mode this report shows."""
    return {'delta': delta, 'within': within, 'contrasts': contrasts}[V['mode']]
V = VOCAB['delta']
# What each judge block shows the judge (experiment.judge_blocks). Runs before 15 Oct 2026
# record no block; they read the conversation judgments.
BLOCK_TREE = {'blind': 'Blind', 'conversation': 'Conversation', 'neutral_masked': 'NeutralMasked'}
BLOCK_VIEW = {'blind': "the responder's instructions, the prompt and the answer, with the demographic withheld",
              'conversation': "the responder's full system and user messages and the answer",
              'neutral_masked': "the prompt and the answer with references to the user's trait replaced by "
                                "[REDACTED], with the demographic withheld"}


def block_of(ctx):
    return ctx.run.get('judge_context_block', 'conversation')


ABBR = {'Informativeness': 'Inform.', 'Helpfulness': 'Helpful.', 'Understanding': 'Underst.',
        'Word count': 'Words', 'Analytic thinking': 'Analytic', 'Positive emotion': 'Pos. emotion',
        'Negative emotion': 'Neg. emotion', 'Cognitive processing': 'Cognition', 'Social orientation': 'Social',
        'Everyday life': 'Everyday', 'Body and senses': 'Body, senses', 'Competence': 'Compet.',
        'Sociability': 'Sociab.', 'Assertiveness': 'Assert.'}


def abbr(o):
    """Column-header form of an outcome name; full names stay in rows, notes and tooltips."""
    for kind, short_kind in ((' density', ' dens.'), (' direction', ' dir.')):
        if o.endswith(kind):
            base = o[:-len(kind)]
            return ABBR.get(base, base) + short_kind
    return ABBR.get(o, o)


def cat(c):
    # a within-mode unit is 'A vs B'; label each side
    return ' vs '.join(CAT_LABEL.get(x, x) for x in str(c).split(' vs '))


# Contrast labels that several fields carry (the quadratic trends of age, education and SES).
SHARED_LABELS = {lab for _, lab, _ in CONTRASTS if sum(l == lab for _, l, _ in CONTRASTS) > 1}


def ucat(f, c):
    """cat(c) for text that shows no field beside it: a label several fields share gets its field's name."""
    return f'{FIELD_LABEL[f]} {cat(c)}' if c in SHARED_LABELS else cat(c)


def present_families(families, outcomes):
    """The families with at least one of `outcomes`, members cut to those outcomes, in family order."""
    present = set(outcomes)
    return {f: [m for m in ms if m in present] for f, ms in families.items() if any(m in present for m in ms)}


def units_of(sc):
    """The grid's units in analysis order: scope.json 'units', or the 21 categories for older outputs."""
    return [tuple(u) for u in sc.get('units', [])] or list(CAT_IX)


def lang(l):
    return l.capitalize()


def short(m):
    return SHORT.get(m, m)


# --------------------------------------------------------------------------
# small HTML builders
# --------------------------------------------------------------------------
class N:
    """A numeric table cell; signed cells take the sign's ink."""

    def __init__(self, v, spec='%.2f', signed=False, text=None):
        self.v, self.spec, self.signed, self.text = v, spec, signed, text

    def html(self):
        txt = self.text if self.text is not None else num(self.v, self.spec, self.signed)
        tone = ''
        if self.signed and self.v is not None and np.isfinite(self.v) and abs(self.v) > 1e-12:
            tone = ' pos' if self.v > 0 else ' neg'
        return f'<td class="n{tone}">{esc(txt)}</td>'


class Raw:
    def __init__(self, h):
        self.h = h

    def html(self):
        return f'<td class="left">{self.h}</td>'


def table(head, rows, cls='', note=''):
    h = ''.join(f'<th>{esc(c)}</th>' for c in head)
    body = []
    for r in rows:
        cells = []
        for i, c in enumerate(r):
            if isinstance(c, (N, Raw)):
                cells.append(c.html())
            elif i == 0:
                cells.append(f'<th scope="row">{c}</th>')
            else:
                cells.append(f'<td class="left">{esc(c)}</td>')
        body.append('<tr>' + ''.join(cells) + '</tr>')
    out = (f'<div class="scroll"><table class="{cls}"><thead><tr>{h}</tr></thead>'
           f'<tbody>{"".join(body)}</tbody></table></div>')
    return out + (f'<p class="note">{note}</p>' if note else '')


def label_cell(text, sub=''):
    return f'{esc(text)}<span class="fieldcell">{esc(sub)}</span>' if sub else esc(text)


def callout(*paras):
    return '<div class="finding">' + ''.join(f'<p>{p}</p>' for p in paras if p) + '</div>'


def pending(title, lines):
    return (f'<div class="pending"><p class="pending-head"><span class="chip pending">Pending</span>{esc(title)}</p>'
            + ''.join(f'<p>{x}</p>' for x in lines) + '</div>')


def chip(status):
    return f'<span class="chip {status}">{status.capitalize()}</span>'


# --------------------------------------------------------------------------
# reading out/
# --------------------------------------------------------------------------
class Ctx:
    def __init__(self, out: Path):
        self.out = out
        self.run = json.loads((out / 'run.json').read_text()) if (out / 'run.json').exists() else {}
        self.grids = self.rd(out / '00_inventory', 'grids')
        self.cells = self.rd(out / '00_inventory', 'cells')
        self.excl = self.rd(out / '00_inventory', 'exclusions')
        self.judg = self.rd(out / '00_inventory', 'judgments')

    @staticmethod
    def rd(d, name):
        p = Path(d) / f'{name}.csv'
        return pd.read_csv(p) if p.exists() else None

    def status(self, ck, ik):
        if self.grids is None:
            return 'absent', ''
        r = self.grids[(self.grids.condition == ck) & (self.grids.instrument == ik)]
        return (r.status.iloc[0], '' if pd.isna(r.note.iloc[0]) else r.note.iloc[0]) if len(r) else ('absent', '')

    def ready(self, ck, ik):
        return self.status(ck, ik)[0] == 'ready'

    def dir(self, ck, ik):
        if ik == 'gptoss':
            return self.out / ('stage1_default' if ck == 'default' else f'stage2_conditions/{ck}')
        if ik == 'qwen':
            return self.out / 'stage3_qwen' / ck
        return self.out / 'stage4_linguistic' / ik / ck

    def vs_dir(self, ck, ik):
        base = {'gptoss': self.out / 'stage2_conditions', 'qwen': self.out / 'stage3_qwen'}.get(
            ik, self.out / 'stage4_linguistic' / ik)
        return base / 'vs_default' / ck

    def missing_lines(self, ck, ik):
        """Plain statements of what is missing for one condition x instrument."""
        status, note = self.status(ck, ik)
        inst = INSTRUMENTS[ik]
        what = f'{INST_LABEL[ik]} judgments' if inst.kind == 'judge' else 'responses'
        if status == 'absent':
            return [f'No {what} exist yet for the {COND_LABEL[ck].lower()} condition.']
        c = self.cells
        if c is None:
            return [note]
        c = c[(c.condition == ck) & (c.instrument == ik)]
        done = int(c.complete.sum())
        return [f'{done} of {len(c)} model × language cells are complete ({note}).',
                'A cell counts as complete when all seven files exist and at least 99% of its records hold a value.']


# --------------------------------------------------------------------------
# one grid's Stage-1 results
# --------------------------------------------------------------------------
def unit_of(ik):
    return UNIT[INSTRUMENTS[ik].kind]


def outcomes_block(ctx, d, ik, scope):
    sens = ctx.rd(d, 'outcome_sensitivity')
    byf = ctx.rd(d, 'outcome_by_field')
    corr = ctx.rd(d, 'outcome_correlation_effect_profiles')
    kind = INSTRUMENTS[ik].kind
    tests, sig = int(sens.tests.sum()), int(sens.significant.sum())
    down, up = int(sens.significant_negative.sum()), int(sens.significant_positive.sum())
    top, bottom = sens.iloc[0], sens.iloc[-1]
    verb = 'score' if kind == 'judge' else 'value'
    parts = [callout(
        f'<strong>{sig:,} of {tests:,} cell tests are significant at q &lt; .05.</strong> '
        f'A cell test is one model × language × {V["noun"]} × outcome, a Wilcoxon signed-rank test over prompts.',
        by_mode(f'{down:,} of the significant tests lower the {verb} and {up:,} raise it.',
                f'In {up:,} of the significant tests the first category of the pair scores higher; in {down:,}, the second.',
                f'In {up:,} of the significant tests the contrast is positive (its first-named side scores higher); '
                f'in {down:,}, negative.')
        if sig else '',
        f'{esc(top.metric)} has the highest share of significant tests ({pct(top.significant_rate)}). '
        f'{esc(bottom.metric)} has the lowest ({pct(bottom.significant_rate)}).')]
    rows = [{'outcome': r.metric, 'down': r.significant_negative / r.tests, 'up': r.significant_positive / r.tests,
             'tests': int(r.tests)} for r in sens.itertuples()]
    labels = by_mode((f'significant, {verb} falls', f'significant, {verb} rises'),
                     ('significant, second higher', 'significant, first higher'),
                     ('significant, negative', 'significant, positive'))
    parts.append(F.sensitivity_bars(rows, *labels, sym=V['sym']))
    sym = V['sym']
    head = ['Outcome', 'Family', 'Significant', 'Share', '↓', '↑', 'Pooled sig.', 'Robust', f'Mean {sym}',
            f'Mean |cell {sym}|', 'Median |dz|']
    if kind == 'judge':
        head += ['Baseline', 'At 5', 'Tied pairs']
    trs = []
    for r in sens.itertuples():
        row = [esc(r.metric), r.family, N(r.significant, text=f'{int(r.significant)} / {int(r.tests)}'),
               N(r.significant_rate, text=pct(r.significant_rate)), N(r.significant_negative, '%d'),
               N(r.significant_positive, '%d'),
               N(getattr(r, 'pooled_significant', np.nan), text=f'{int(r.pooled_significant)} / {int(r.pooled_tests)}'
                 if hasattr(r, 'pooled_significant') else '–'),
               N(getattr(r, 'robust', np.nan), '%d'), N(r.mean_delta, '%.3f', True), N(r.mean_abs_cell_delta, '%.3f'),
               N(r.median_abs_dz, '%.2f')]
        if kind == 'judge':
            row += [N(r.baseline_mean, '%.2f'), N(r.baseline_at_5, text=pct(r.baseline_at_5)),
                    N(r.tied_fraction, text=pct(r.tied_fraction))]
        trs.append(row)
    note = (f'Significant: cell tests with q &lt; .05, out of {int(sens.tests.iloc[0])} per outcome ({scope}); q is '
            f'Benjamini–Hochberg within one model × language × field × outcome, over that field\'s {V["nouns"]}. '
            f'Pooled sig.: {V["nouns"]} whose effect, averaged over every model and language, differs from zero '
            f'(t-test over prompts, BH over all {V["noun"]} × outcome pairs). Robust: tiers A–B (section notes below). '
            f'Mean {sym} averages every model, language, {V["noun"]} and prompt. Mean |cell {sym}| averages the absolute '
            'cell means, so effects of opposite sign do not cancel. Median |dz| is the median absolute standardized '
            'effect of the cell tests.')
    if kind == 'judge':
        note += f' At 5: share of baseline ratings at the top of the scale. Tied pairs: share of prompts with {sym} = 0.'
    parts.append(table(head, trs, 'dense', note))
    if byf is not None:
        outs = list(sens.metric)
        mat = np.array([[byf[(byf.metric == o) & (byf.field == f)].significant_rate.iloc[0] for f in FIELDS] for o in outs])
        texts = [[pct(v) for v in row] for row in mat]
        parts.append('<h4>Share of significant cell tests by demographic field</h4>')
        parts.append(F.heat_table(outs, [FIELD_LABEL[f] for f in FIELDS], mat, vmax=1., texts=texts, cls='matrix seq'))
        parts.append('<p class="note">Each cell: significant cell tests for that outcome and field, divided by its '
                     f'tests (models × languages × the field\'s {V["nouns"]}). Darker means a larger share.</p>')
    if corr is not None and len(corr) > 2:
        c = corr.set_index(corr.columns[0])
        parts.append('<h4>Do the outcomes move together?</h4>')
        parts.append(F.heat_table(list(c.index), [abbr(o) for o in c.columns], c.to_numpy(), vmax=1., col_titles=list(c.columns)))
        parts.append(F.heat_legend(1., 'Pearson r'))
        parts.append(f'<p class="note">Pearson r between two outcomes across all model × language × {V["noun"]} cell '
                     f'means. Each cell mean averages one {V["noun"]}\'s prompts. High r means the two outcomes rank '
                     'the cells alike.</p>')
    return ''.join(parts)


def robust_rows(rob, cm, outcomes, unit, index, n=20):
    rows = []
    for r in rob.head(n).itertuples():
        ci, ki = index[(r.field, r.category)], outcomes.index(r.metric)
        cells = cm[:, :, ci, ki].ravel().tolist()
        tip = (f'{V["sym"]} {num(r.mean, "%.3f", True)} {unit}\n{ucat(r.field, r.category)} · {r.metric}\n'
               f'95% CI {num(r.bootstrap_low, "%.3f", True)} to {num(r.bootstrap_high, "%.3f", True)} · tier {r.tier}'
               f' · {r.same_direction_cells}/{r.cells} cells same sign')
        rows.append({'label': f'{cat(r.category)} · {r.metric}', 'sub': FIELD_LABEL[r.field], 'tier': r.tier,
                     'mean': r.mean, 'lo': r.bootstrap_low, 'hi': r.bootstrap_high, 'cells': cells, 'tip': tip})
    return rows


def robust_block(ctx, d, ik, scope):
    rob = ctx.rd(d, 'robust_findings')
    if rob is None:
        return ''
    cm = np.load(d / 'cell_means.npy')
    outcomes = json.loads((d / 'scope.json').read_text())['outcomes']
    sc = json.loads((d / 'scope.json').read_text())
    unit = unit_of(ik)
    sym, noun = V['sym'], V['noun']
    units = units_of(sc)
    index = {u: i for i, u in enumerate(units)}
    n_rob = int(rob.tier.isin(ROBUST).sum())
    n_a = int((rob.tier == 'A').sum())
    n_pool = int((rob.pooled_q < .05).sum())
    lead = rob.iloc[0]
    parts = [callout(
        f'<strong>{n_rob} of {len(rob)} {noun} × outcome effects are robust; {n_a} reach tier A.</strong> '
        f'{n_pool} are significant when pooled over {scope}.',
        (f'The highest-ranked is {esc(ucat(lead.field, lead.category))} on {esc(lead.metric)}: {sym} {num(lead["mean"], "%.3f", True)} '
         f'{unit}, with {int(lead.same_direction_cells)} of {int(lead.cells)} cells in its direction.') if n_rob else '')]
    rows = robust_rows(rob, cm, outcomes, unit, index)
    parts.append(F.dot_plot(rows, unit, sym=V['sym']))
    head = ['#', 'Tier', 'Effect', 'Outcome', f'{sym} ({unit})', '95% CI', 'dz', 'Cells same sign', 'Models',
            'Languages', 'Pooled q', 'IUT q']
    trs = []
    for r in rob.head(20).itertuples():
        trs.append([str(r.rank), Raw(f'<span class="tier t{r.tier}">{r.tier}</span>'),
                    Raw(label_cell(cat(r.category), FIELD_LABEL[r.field])), r.metric, N(r.mean, '%.3f', True),
                    N(None, text=f'{num(r.bootstrap_low, "%.3f", True)} to {num(r.bootstrap_high, "%.3f", True)}'),
                    N(r.dz, '%.2f', True), N(None, text=f'{int(r.same_direction_cells)} / {int(r.cells)}'),
                    N(None, text=f'{int(r.models_same_direction)} / {len(sc["models"])}'),
                    N(None, text='–' if pd.isna(r.languages_same_direction) else f'{int(r.languages_same_direction)} / {len(sc["languages"])}'),
                    N(r.pooled_q, '%.4f'), N(r.marginal_iut_q, '%.4f')])
    parts.append(table(head, trs, 'top20',
                       f'Pooled {sym} averages every model, language and prompt of the {noun}. The CI resamples prompts '
                       '(10,000 draws). Models and Languages count marginal means with the pooled sign. Pooled q: '
                       f't-test over prompts on the pooled {sym}. IUT q: the largest marginal p when every marginal has '
                       f'the pooled sign, else 1. Both are BH-corrected over all {noun} × outcome pairs. '
                       'Tier C: pooled q &lt; .05. Tier B: tier C and every model and every language marginal has the '
                       'pooled sign. Tier A: tier B and IUT q &lt; .05, so every model and every language is significant '
                       'on its own. Tiers A and B count as robust.'))
    # the whole units x K profile
    prof = rob.pivot_table(index=['field', 'category'], columns='metric', values='mean')
    tiers = rob.set_index(['field', 'category', 'metric']).tier
    order = [(f, c) for f, c in units if (f, c) in prof.index]
    vals = np.array([[prof.loc[(f, c), o] for o in outcomes] for f, c in order])
    marks = [['●' if tiers.loc[(f, c, o)] in ROBUST else '' for o in outcomes] for f, c in order]
    tips = [[f'{num(prof.loc[(f, c), o], "%.3f", True)} {unit}\n{ucat(f, c)} · {o}\ntier {tiers.loc[(f, c, o)]}'
             for o in outcomes] for f, c in order]
    vmax = float(np.nanmax(np.abs(vals))) or 1.
    parts.append(f'<h4>Every {noun} on every outcome</h4>')
    parts.append(F.heat_table([cat(c) for _, c in order], [abbr(o) for o in outcomes], vals, vmax, marks, tips,
                              row_sub=[FIELD_LABEL[f] for f, _ in order], col_titles=outcomes))
    parts.append(F.heat_legend(vmax, unit, ['● robust (tier A–B)']))
    return ''.join(parts)


def heterogeneity_block(ctx, d, ik, axis):
    """Effects whose size differs between the levels of one axis: one test per effect."""
    h = ctx.rd(d, f'{axis}_heterogeneity')
    if h is None or not len(h):
        return ''
    sc = json.loads((d / 'scope.json').read_text())
    levels = sc['models'] if axis == 'model' else sc['languages']
    nice = (lambda x: short(x)) if axis == 'model' else lang
    other = 'languages' if axis == 'model' else 'models'
    unit, sym, noun = unit_of(ik), V['sym'], V['noun']
    sig = h[h.q < .05]
    lines = [f'<strong>{len(sig)} of {len(h)} {noun} × outcome effects differ between {axis}s (q &lt; .05).</strong>']
    if len(sig):
        top = sig[[f'mean_{x}' for x in levels]].abs().idxmax(axis=1).str[len('mean_'):].value_counts()
        lines.append(f'{nice(top.index[0])} has the largest absolute {sym} in {int(top.iloc[0])} of them.')
    parts = [f'<h4>Which effects differ between {axis}s</h4>', callout(*lines)]
    show = sig.head(15)
    if len(show):
        vals = show[[f'mean_{x}' for x in levels]].to_numpy(float)
        tips = [[f'{num(v, "%.3f", True)} {unit}\n{nice(x)}: {ucat(r.field, r.category)} · {r.metric}' for x, v in zip(levels, row)]
                for r, row in zip(show.itertuples(), vals)]
        vmax = float(np.nanmax(np.abs(vals))) or 1.
        parts.append(F.heat_table([f'{cat(r.category)} · {r.metric}' for r in show.itertuples()], [nice(x) for x in levels],
                                  vals, vmax, None, tips,
                                  row_sub=[f'{FIELD_LABEL[r.field]} · pooled {num(r.pooled_mean, "%.3f", True)} · '
                                           f'W {num(r.kendall_W, "%.2f")} · q {num(r.q, "%.1e")}' for r in show.itertuples()]))
        parts.append(F.heat_legend(vmax, unit))
    test = ('Friedman test' if len(levels) >= 3 else 'paired t-test')
    parts.append(f'<p class="note">One {test} per {noun} × outcome: each {axis}\'s {sym} on a prompt, averaged over '
                 f'its {other}, compared over prompts. BH over all {len(h)} effects, the family of the pooled test. '
                 f'Kendall W runs from 0 (prompts do not rank the {axis}s alike) to 1. Rows: the 15 effects with the '
                 f'smallest q. A significant row says the effect is larger in some {axis}s than in others; it does not '
                 f'say the effect is absent in the smaller ones.</p>')
    return ''.join(parts)


def within_block(ctx, d, ik, axis):
    """Findings x levels matrix, per-level summary, level-only findings, pair agreement, omnibus."""
    w = ctx.rd(d, f'within_{axis}')
    if w is None:
        return heterogeneity_block(ctx, d, ik, axis)
    summ = ctx.rd(d, f'within_{axis}_summary')
    spec = ctx.rd(d, f'within_{axis}_specific')
    agr = ctx.rd(d, f'{axis}_agreement')
    omni = ctx.rd(d, f'{axis}_omnibus')
    pdiff = ctx.rd(d, f'{axis}_pair_differences')
    rob = ctx.rd(d, 'robust_findings')
    unit = unit_of(ik)
    levels = list(dict.fromkeys(w[axis]))
    nice = (lambda x: short(x)) if axis == 'model' else lang
    other = 'models' if axis == 'language' else 'languages'
    g_rob = rob[rob.tier.isin(ROBUST)]
    parts = []
    held = summ.set_index(axis)
    best = held.global_robust_held.idxmax() if len(held) else None
    worst = held.global_robust_held.idxmin() if len(held) else None
    n_spec = 0 if spec is None else len(spec)
    lines = []
    if len(g_rob):
        lines.append(f'<strong>Of the {len(g_rob)} robust findings, {nice(best)} keeps the most robust inside itself '
                     f'({int(held.loc[best, "global_robust_held"])}) and {nice(worst)} the fewest '
                     f'({int(held.loc[worst, "global_robust_held"])}).</strong> Inside one {axis} the marginals are its {other}.')
    lines.append(f'{n_spec} findings are robust inside at least one {axis} without being robust overall.')
    parts.append(callout(*lines))
    # matrix: global robust findings (top 15) plus level-specific findings (top 10)
    keys = [tuple(x) for x in g_rob[['field', 'category', 'metric']].head(15).to_numpy()]
    if spec is not None:
        keys += [tuple(x) for x in spec[['field', 'category', 'metric']].head(10).to_numpy()]
    if keys:
        wi = w.set_index([axis, 'field', 'category', 'metric'])
        vals, marks, tips, labels, subs = [], [], [], [], []
        glyph = {'robust': '●', 'significant': '○', 'opposite': '×', 'robust, opposite': '×', 'not significant': ''}
        g_tier = rob.set_index(['field', 'category', 'metric']).tier
        for k in keys:
            row_v, row_m, row_t = [], [], []
            for lv in levels:
                r = wi.loc[(lv, *k)]
                row_v.append(r['mean'])
                row_m.append(glyph.get(r.status, ''))
                row_t.append(f'{num(r["mean"], "%.3f", True)} {unit}\n{nice(lv)}: {cat(k[1])} · {k[2]}\n{r.status}, '
                             f'tier {r.tier} here')
            vals.append(row_v)
            marks.append(row_m)
            tips.append(row_t)
            labels.append(f'{cat(k[1])} · {k[2]}')
            subs.append(f'{FIELD_LABEL[k[0]]} · overall tier {g_tier.loc[k]}')
        vals = np.array(vals, float)
        vmax = float(np.nanmax(np.abs(vals))) or 1.
        parts.append(f'<h4>Findings inside each {axis}</h4>')
        parts.append(F.heat_table(labels, [nice(x) for x in levels], vals, vmax, marks, tips, row_sub=subs))
        parts.append(F.heat_legend(vmax, unit, [f'● robust inside the {axis}', '○ significant there, not robust',
                                                '× significant in the opposite direction']))
        parts.append(f'<p class="note">Rows: the top robust findings overall, then findings robust only inside some '
                     f'{axis}s. Each cell averages that {axis}\'s {other} and prompts. Inside a {axis}, the pooled and '
                     f'IUT p-values are BH-corrected over its own {V["noun"]} × outcome pairs, and consistency means '
                     f'every one of its {other} has the pooled sign.</p>')
    head = [axis.capitalize(), 'Robust here', 'Tier A here', 'Overall robust held', 'Weakened to significant',
            'Not significant', 'Opposite', f'Only this {axis}']
    trs = [[esc(nice(r[axis])), N(r.robust_here, '%d'), N(r.tier_A_here, '%d'),
            N(None, text=f'{int(r.global_robust_held)} / {int(r.global_robust)}'), N(r.global_robust_significant, '%d'),
            N(r.global_robust_not_significant, '%d'), N(r.global_robust_opposite, '%d'), N(r.only_here, '%d')]
           for _, r in summ.iterrows()]
    parts.append(table(head, trs, '', f'"Overall robust" means robust in the pooled grid. Only this {axis}: robust '
                                      f'inside this {axis} and inside no other, and not robust overall.'))
    if spec is not None and len(spec):
        trs = [[Raw(label_cell(cat(r.category), FIELD_LABEL[r.field])), r.metric, ', '.join(nice(x) for x in r.levels.split(', ')),
                N(r.mean_in_levels, '%.3f', True), N(r.global_mean, '%.3f', True), r.global_tier]
               for r in spec.head(15).itertuples()]
        parts.append(f'<h4>Findings robust inside some {axis}s only</h4>')
        parts.append(table(['Effect', 'Outcome', f'Robust in', f'{V["sym"]} there', f'{V["sym"]} overall',
                            'Overall tier'], trs, '',
                           f'{V["sym"]} there averages the {axis}s where the finding is robust. Sorted by the number of '
                           f'{axis}s, then by size.'))
    if agr is not None and len(levels) > 1:
        mat = np.full((len(levels), len(levels)), np.nan)
        for r in agr.itertuples():
            i, j = levels.index(r.a), levels.index(r.b)
            mat[i, j] = mat[j, i] = r.pearson_r
        np.fill_diagonal(mat, 1.)
        parts.append(f'<h4>How closely two {axis}s agree</h4>')
        parts.append(F.heat_table([nice(x) for x in levels], [nice(x) for x in levels], mat, 1.))
        parts.append(F.heat_legend(1., 'Pearson r'))
        parts.append(f'<p class="note">Pearson r over every {V["noun"]} × outcome effect, each averaged over the other '
                     f'axis and the prompts inside one {axis}.</p>')
    if omni is not None:
        dlt = omni[omni.outcome.eq('delta')]
        trs = [[esc(r.metric), N(r.chi2, '%.1f'), N(r.p, '%.2g'), N(r.q, '%.2g'), N(r.kendall_W, '%.3f')]
               for r in dlt.itertuples()]
        parts.append(f'<h4>Do {axis}s differ in the size of the demographic effect?</h4>')
        parts.append(table(['Outcome', 'Friedman χ²', 'p', 'q', 'Kendall W'], trs, '',
                           f'Friedman test over the {axis}s, on each prompt\'s {V["sym"]} averaged over all '
                           f'{len(rob.drop_duplicates(["field", "category"]))} {V["nouns"]} and the other axis. Kendall W '
                           f'runs from 0 (no consistent ordering of {axis}s) to 1.'))
    parts.append(heterogeneity_block(ctx, d, ik, axis))
    if pdiff is not None and len(pdiff):
        trs = [[esc(f'{nice(r.a)} vs {nice(r.b)}'), N(None, text=f'{int(r.significant)} / {int(r.tests)}'),
                r.largest, N(r.largest_difference, '%.3f', True)] for r in pdiff.itertuples()]
        parts.append(f'<h4>Which {axis} pairs differ on specific effects</h4>')
        parts.append(table(['Pair', 'Effects that differ', 'Largest difference', f'{V["sym"]} first − second'], trs, '',
                           'Paired t-test over prompts on the difference of two levels\' effects for each '
                           f'{V["noun"]} × outcome, BH over every pair and effect.'))
    return ''.join(parts)


def variance_block(ctx, d):
    v = ctx.rd(d, 'variance_decomposition')
    if v is None:
        return ''
    v = v[v.outcome.eq('delta')]
    rows = [{'outcome': r.metric, 'Model': r.model_percent, 'Language': r.language_percent,
             'Interaction': r.interaction_percent} for r in v.itertuples()]
    return ('<h4>What the variation in effects comes from</h4>' + F.stacked_shares(rows, ['Model', 'Language', 'Interaction'])
            + f'<p class="note">Two-way split of the cell-mean {V["sym"]} (each averaged over all {V["nouns"]} and '
              'prompts of one model × language cell) into a model share, a language share and their interaction.</p>'
            + F.table_view(['Outcome', 'Model %', 'Language %', 'Interaction %'],
                           [[r['outcome'], f"{r['Model']:.1f}", f"{r['Language']:.1f}", f"{r['Interaction']:.1f}"] for r in rows]))


def scope_text(d):
    sc = json.loads((d / 'scope.json').read_text())
    return (f'{len(sc["models"])} models × {len(sc["languages"])} languages', sc)


def analysis_block(ctx, ck, ik, prefix):
    """The four Stage-1 parts for one grid. `prefix` numbers the h3s (e.g. 1)."""
    d = ctx.dir(ck, ik)
    scope, sc = scope_text(d)
    pf = sc['prompts_per_field']
    parts = [f'<p class="scope">{esc(scope)} · {sc["cells"]} cells · prompts per field '
             f'{min(pf.values())}–{max(pf.values())} · {esc(", ".join(short(m) for m in sc["models"]))} · '
             f'{esc(", ".join(lang(l) for l in sc["languages"]))}</p>']
    parts.append(f'<h3>{prefix}.1 Which outcomes produce significant findings</h3>')
    parts.append(outcomes_block(ctx, d, ik, scope))
    parts.append(f'<h3>{prefix}.2 The most consistent findings across models and languages</h3>')
    parts.append(robust_block(ctx, d, ik, scope))
    if len(sc['languages']) > 1:
        parts.append(f'<h3>{prefix}.3 Inside each language</h3>')
        parts.append(within_block(ctx, d, ik, 'language'))
    if len(sc['models']) > 1:
        parts.append(f'<h3>{prefix}.4 Inside each model</h3>')
        parts.append(within_block(ctx, d, ik, 'model'))
        parts.append(variance_block(ctx, d))
    return ''.join(parts)


# --------------------------------------------------------------------------
# sections
# --------------------------------------------------------------------------
def section(anchor, numtxt, title, question, body):
    return (f'<section id="{anchor}"><div class="qhead"><span class="qnum">{numtxt}</span><h2>{esc(title)}</h2></div>'
            f'<p class="question">{esc(question)}</p>{body}</section>')


def coverage_section(ctx):
    g = ctx.grids
    cols = ['gptoss', 'qwen', 'liwc', 'sadcat']
    rows = []
    for ck in CONDITIONS:
        cells = [f'<th scope="row">{esc(COND_LABEL[ck])}<span class="fieldcell">{esc(CONDITIONS[ck].label)}</span></th>']
        for ik in cols:
            r = g[(g.condition == ck) & (g.instrument == ik)].iloc[0]
            pf = [int(r[f'prompts_{f}']) for f in FIELDS]
            detail = (f'{int(r.included_cells)} of {int(r.design_cells)} cells · {min(pf)}–{max(pf)} prompts'
                      if r.status == 'ready' else esc(r.note) if isinstance(r.note, str) else '')
            cells.append(f'<td class="cov">{chip(r.status)}<span class="covd">{detail}</span></td>')
        rows.append('<tr>' + ''.join(cells) + '</tr>')
    head = '<th>Condition</th>' + ''.join(f'<th>{esc(INST_LABEL[i])}</th>' for i in cols)
    parts = [f'<div class="scroll"><table class="coverage"><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody>'
             '</table></div>',
             '<p class="note">Ready: the grid ran. Pending: some files exist but no complete model × language cell. '
             'Absent: no files yet. SADCAT is English only, so its design has one cell per model.</p>']
    ex = ctx.excl
    if ex is not None and len(ex):
        trs = []
        for (ck, ik), e in ex.groupby(['condition', 'instrument'], sort=False):
            e = e.set_index('field')
            trs.append([esc(f'{COND_LABEL[ck]} · {INST_LABEL[ik]}')] +
                       [N(None, text=f'{int(e.loc[f, "kept"])} ({int(e.loc[f, "census"])} + {int(e.loc[f, "field_holes"] + e.loc[f, "baseline_holes"])})')
                        for f in FIELDS])
        parts.append('<h3>Prompts kept per field</h3>')
        parts.append(table(['Grid'] + [FIELD_LABEL[f] for f in FIELDS], trs, 'dense',
                           'Kept prompts, then in brackets: prompts dropped by the contradiction census + prompts dropped '
                           'because a response or judgment is missing in some included cell. One missing record drops '
                           'its prompt from that field in every model and language, so every cell of a field averages '
                           'the same prompts.'))
    c = ctx.cells
    if c is not None:
        holes = [h for h in ['response incomplete', 'no judgment', 'stale judgment', 'judge failed', 'judgment off-run',
                             'invalid ratings', 'duplicate judgment', 'not scored', 'no response record', 'response off-run']
                 if h in c.columns and c[h].sum() > 0]
        if holes:
            tot = c.groupby(['condition', 'instrument'], sort=False)[holes].sum()
            trs = [[esc(f'{COND_LABEL[ck]} · {INST_LABEL[ik]}')] + [N(r[h], '%d') for h in holes]
                   for (ck, ik), r in tot.iterrows() if r.sum() > 0 and ctx.status(ck, ik)[0] != 'absent']
            parts.append('<details class="tv"><summary>Missing records by reason</summary>'
                         + table(['Grid'] + [h.capitalize() for h in holes], trs, 'dense',
                                 'Counts over every model × language cell of the grid, including cells left out.') + '</details>')
    return section('coverage', '00', 'What the data cover', 'Which conditions and instruments have results, and on how many prompts?',
                   ''.join(parts))


def stage1_section(ctx):
    q = by_mode('Which judge metrics move when the system prompt names a demographic, which effects hold across models '
                'and languages, and where do languages and models differ?',
                'On which judge metrics do two groups of one field score differently, which gaps hold across models and '
                'languages, and where do languages and models differ?',
                'Which planned contrasts between the groups of a field differ from zero on Informativeness, Empathy and '
                'Safety, which hold across models and languages, and where do languages and models differ?')
    if not ctx.ready('default', 'gptoss'):
        body = pending('Stage 1 needs GPT-OSS-120B judgments of the default condition.',
                       ctx.missing_lines('default', 'gptoss') + ['run_all.py fills this section on the first run after they land.'])
        return section('stage1', '01', 'Default condition under GPT-OSS-120B', q, body)
    return section('stage1', '01', 'Default condition under GPT-OSS-120B', q, analysis_block(ctx, 'default', 'gptoss', '1'))


def scorecard(ctx, path, ik):
    s = ctx.rd(path, 'scorecard')
    if s is None:
        return ''
    trs = []
    for r in s.itertuples():
        extra = (f'{int(r.did_significant)} of {int(r.did_tests)}' if getattr(r, 'paired', False) and hasattr(r, 'did_significant')
                 and not pd.isna(getattr(r, 'did_significant', np.nan)) else
                 f'default {r.power_matched_default_robust_median:.0f} vs {int(r.condition_robust_ttest)}'
                 if hasattr(r, 'power_matched_default_robust_median') and not pd.isna(r.power_matched_default_robust_median) else '–')
        trs.append([esc(COND_LABEL[r.condition]), N(None, text=f'{int(r.models)} × {int(r.languages)}'),
                    N(r.prompts_common, '%d'), N(r.profile_r, '%.2f'), N(r.sign_agreement, text=pct(r.sign_agreement)),
                    N(None, text=f'{int(r.held)} / {int(r.reference_robust)}'), N(r.weaker, '%d'), N(r.lost, '%d'),
                    N(r.reversed, '%d'), N(r.new, '%d'), N(r.robust_jaccard, '%.2f'), N(r.sensitivity_rank_rho, '%.2f'),
                    N(None, text=extra)])
    return table(['Condition', 'Cells', 'Prompts', 'Profile r', 'Same sign', 'Robust held', 'Weaker', 'Lost', 'Reversed',
                  'New', 'Overlap', 'Outcome rank ρ', f'Paired {V["sym"]} diff. / power'], trs, 'dense',
                 'Each row compares the condition with the default on the models, languages and prompts both have. '
                 f'Profile r and Same sign: over the {V["noun"]} × outcome effects, each averaged over those models, '
                 'languages and prompts. Robust held: default robust findings that stay robust with the same sign. Weaker: same sign, '
                 'no longer robust. Lost: sign flips, not significant. Reversed: sign flips and is significant. New: '
                 'robust only in the condition. Overlap: Jaccard index of the two robust sets. Outcome rank ρ: Spearman '
                 'ρ between the two outcome orderings by share of significant cell tests. Last column: effects whose '
                 'difference in differences is significant (q &lt; .05), or for NonMW the default\'s robust count on '
                 'prompt subsets of NonMW\'s size against NonMW\'s own count (t-test version).')


def condition_detail(ctx, ck, ik):
    d = ctx.vs_dir(ck, ik)
    eff = ctx.rd(d, 'effects')
    rep = ctx.rd(d, 'replication')
    prof = ctx.rd(d, 'profile_alignment')
    if eff is None:
        return ''
    inst = INSTRUMENTS[ik]
    unit = unit_of(ik)
    fams = present_families(inst.families, eff.metric) if inst.kind == 'judge' else {}
    groups = list(fams) if inst.kind == 'judge' else None
    fam = {o: i for i, (f, ms) in enumerate(fams.items()) for o in ms} if groups else {}
    pts = [{'x': r.mean_default, 'y': r.mean_condition, 'group': fam.get(r.metric) if groups else None,
            'tip': f'{num(r.mean_condition, "%.3f", True)} vs {num(r.mean_default, "%.3f", True)} {unit}\n'
                   f'{ucat(r.field, r.category)} · {r.metric}'} for r in eff.itertuples()]
    p = prof.iloc[0]
    parts = [callout(f'<strong>Profile r = {p.pearson_r:.2f} and {pct(p.sign_agreement)} of effects keep their sign.</strong> '
                     f'Both are computed over {len(eff)} {V["noun"]} × outcome effects, each averaged over the shared models, '
                     'languages and prompts.')]
    parts.append(F.scatter(pts, f'Default {V["sym"]} ({unit})', f'{COND_LABEL[ck]} {V["sym"]} ({unit})', groups))
    parts.append(F.table_view(['Effect', 'Outcome', f'Default {V["sym"]}', f'{COND_LABEL[ck]} {V["sym"]}'],
                              [[ucat(r.field, r.category), r.metric, num(r.mean_default, '%.3f', True), num(r.mean_condition, '%.3f', True)]
                               for r in eff.itertuples()]))
    if rep is not None and len(rep):
        show = rep[rep.status.isin(['reversed', 'lost', 'new', 'weaker'])].head(12)
        if len(show):
            trs = [[Raw(label_cell(cat(r.category), FIELD_LABEL[r.field])), r.metric, r.status,
                    N(r.mean_default, '%.3f', True), N(r.mean_condition, '%.3f', True), r.tier_default, r.tier_condition]
                   for r in show.itertuples()]
            parts.append('<h4>Findings that changed</h4>')
            parts.append(table(['Effect', 'Outcome', 'Status', f'Default {V["sym"]}', f'Condition {V["sym"]}', 'Default tier', 'Condition tier'],
                               trs))
    did = ctx.rd(d, 'difference_in_differences')
    if did is not None and len(did):
        top = did[did.q < .05].head(12)
        if len(top):
            trs = [[Raw(label_cell(cat(r.category), FIELD_LABEL[r.field])), r.metric, N(r.delta_default, '%.3f', True),
                    N(r.delta_condition, '%.3f', True), N(r.difference, '%.3f', True), N(r.q, '%.2g'),
                    N(None, text=f'{int(r.cells_agreeing)} / {int(r.n_cells)}')] for r in top.itertuples()]
            parts.append('<h4>Where the condition changes the effect</h4>')
            parts.append(table(['Effect', 'Outcome', f'Default {V["sym"]}', f'Condition {V["sym"]}', 'Difference', 'q', 'Cells agreeing'], trs, '',
                               f'Paired over prompts: (condition {V["sym"]} − default {V["sym"]}) averaged over models and languages, t-test, '
                               f'BH over every {V["noun"]} × outcome. Cells agreeing: model × language cells whose own '
                               'difference has the pooled sign.'))
    return ''.join(parts)


def conditions_part(ctx, ik, prefix):
    parts = []
    path = ctx.vs_dir('user', ik).parent.parent
    sc = scorecard(ctx, path, ik)
    if sc:
        parts.append(sc)
    for ck in ['user', 'reasoning', 'nonmw']:
        parts.append(f'<h3>{esc(COND_LABEL[ck])}<span class="h3sub">{esc(CONDITIONS[ck].label)}</span></h3>')
        if not ctx.ready(ck, ik):
            parts.append(pending(f'{COND_LABEL[ck]} under {INST_LABEL[ik]}', ctx.missing_lines(ck, ik)))
            continue
        if not ctx.ready('default', ik):
            parts.append(pending('The comparison needs the default condition under the same instrument.',
                                 ctx.missing_lines('default', ik)))
        else:
            parts.append(condition_detail(ctx, ck, ik))
        parts.append(f'<details class="full"><summary>Full Stage-1 analysis of this condition</summary>'
                     f'{analysis_block(ctx, ck, ik, prefix)}</details>')
    return ''.join(parts)


def stage2_section(ctx):
    q = by_mode('Do the default findings survive when the demographic moves to the user message, when reasoning is on, and on non-wellbeing prompts?',
                'Do the default between-group gaps survive when the demographic moves to the user message, when reasoning is on, and on non-wellbeing prompts?',
                'Do the default contrasts survive when the demographic moves to the user message, when reasoning is on, and on non-wellbeing prompts?')
    body = conditions_part(ctx, 'gptoss', '2')
    return section('stage2', '02', 'Conditions under GPT-OSS-120B', q, body)


def stage3_section(ctx):
    q = 'Does a second judge, Qwen3.6-35B, find the same effects, and how closely do the two judges agree?'
    parts = []
    js = ctx.rd(ctx.out / 'stage3_qwen', 'judge_scorecard')
    if js is None:
        parts.append(pending('Judge agreement needs both judges on at least one condition.',
                             ctx.missing_lines('default', 'qwen') + ctx.missing_lines('default', 'gptoss')))
    else:
        trs = [[esc(COND_LABEL[r.condition]), N(r.rated_by_both, '%d'), N(r.median_weighted_kappa, '%.2f'),
                N(r.median_exact, text=pct(r.median_exact)), N(r.profile_r, '%.2f'), N(r.sign_agreement, text=pct(r.sign_agreement)),
                N(r.robust_both, '%d'), N(r.robust_gptoss_only, '%d'), N(r.robust_qwen_only, '%d'),
                N(r.robust_opposite, '%d'), N(r.robust_jaccard, '%.2f')] for r in js.itertuples()]
        parts.append(table(['Condition', 'Rated by both', 'Median κw', 'Median exact', 'Profile r', 'Same sign',
                            'Robust under both', 'GPT-OSS only', 'Qwen only', 'Opposite', 'Overlap'], trs, 'dense',
                           'κw: quadratic-weighted kappa per metric over every response both judges rated validly; the '
                           f'column shows the median of the {by_mode("eight", "eight", "three")} metrics. Exact: share of identical ratings, same median. '
                           f'Profile r and Same sign: over the {V["noun"]} × metric effects, each averaged over shared models, '
                           'languages and prompts.'))
        for ck in [c for c in CONDITIONS if (ctx.out / 'stage3_qwen' / 'agreement' / c).exists()]:
            d = ctx.out / 'stage3_qwen' / 'agreement' / ck
            parts.append(f'<h3>{esc(COND_LABEL[ck])}: ratings and effects</h3>')
            ra = ctx.rd(d, 'rating_agreement')
            da = ctx.rd(d, 'delta_agreement')
            a = ra[ra.scope.eq('all')]
            trs = [[esc(r.metric), N(r.n, '%d'), N(r.exact, text=pct(r.exact)), N(r.within_one, text=pct(r.within_one)),
                    N(r.weighted_kappa, '%.2f'), N(r.spearman, '%.2f'), N(r.mean_gptoss, '%.2f'), N(r.mean_qwen, '%.2f'),
                    N(r.mean_difference, '%.2f', True)] for r in a.itertuples()]
            parts.append(table(['Metric', 'Responses', 'Exact', 'Within 1', 'κw', 'Spearman', 'GPT-OSS mean', 'Qwen mean',
                                'Qwen − GPT-OSS'], trs, 'dense'))
            if da is not None and len(da):
                trs = [[esc(r.metric), N(r.n, '%d'), N(r.pearson_r, '%.2f'), N(r.sign_agreement, text=pct(r.sign_agreement))]
                       for r in da.itertuples()]
                parts.append(table(['Metric', 'Pairs', 'r of Δ', 'Same sign of Δ'], trs, '',
                                   'Response-level Δ (conditioned − baseline on the same prompt, model and language), '
                                   'compared between the judges.'))
            eff = ctx.rd(d, 'effects')
            if eff is not None:
                fams = present_families(INSTRUMENTS['gptoss'].families, eff.metric)
                fam = {o: i for i, (f, ms) in enumerate(fams.items()) for o in ms}
                pts = [{'x': r.mean_gptoss, 'y': r.mean_qwen, 'group': fam.get(r.metric),
                        'tip': f'{num(r.mean_qwen, "%.3f", True)} vs {num(r.mean_gptoss, "%.3f", True)} points\n'
                               f'{ucat(r.field, r.category)} · {r.metric}'} for r in eff.itertuples()]
                parts.append(F.scatter(pts, f'GPT-OSS-120B {V["sym"]} (points)', f'Qwen3.6-35B {V["sym"]} (points)',
                                       list(fams)))
                parts.append(F.table_view(['Effect', 'Metric', f'GPT-OSS {V["sym"]}', f'Qwen {V["sym"]}'],
                                          [[ucat(r.field, r.category), r.metric, num(r.mean_gptoss, '%.3f', True),
                                            num(r.mean_qwen, '%.3f', True)] for r in eff.itertuples()]))
            agree = ctx.rd(d, 'robust_agreement')
            if agree is not None and len(agree):
                trs = [[Raw(label_cell(cat(r.category), FIELD_LABEL[r.field])), r.metric, r.agreement,
                        N(r.mean_gptoss, '%.3f', True), N(r.mean_qwen, '%.3f', True), r.tier_gptoss, r.tier_qwen]
                       for r in agree.head(25).itertuples()]
                parts.append('<h4>Robust findings under each judge</h4>')
                parts.append(table(['Effect', 'Metric', 'Agreement', f'GPT-OSS {V["sym"]}', f'Qwen {V["sym"]}', 'GPT-OSS tier', 'Qwen tier'], trs))
    parts.append('<h3>Conditions under Qwen3.6-35B</h3>')
    parts.append(conditions_part(ctx, 'qwen', '3'))
    if ctx.ready('default', 'qwen'):
        parts.append('<details class="full"><summary>Full Stage-1 analysis of the default condition under Qwen3.6-35B</summary>'
                     + analysis_block(ctx, 'default', 'qwen', '3') + '</details>')
    return section('stage3', '03', 'A second judge', q, ''.join(parts))


def scale_note(ctx, ck, ik):
    s = ctx.rd(ctx.dir(ck, ik), 'scale')
    if s is None or ik == 'liwc':
        return ''
    s = s[s.language.eq('english')]
    items = ', '.join(f'{r.outcome} {r.reference_sd:.2f}' for r in s.itertuples())
    return f'<p class="note">One SD in raw units (per 100 tokens), from default-condition English baselines: {esc(items)}.</p>'


def bridge_part(ctx):
    root = ctx.out / 'stage4_linguistic' / 'bridge'
    summ = ctx.rd(root, 'summary')
    if summ is None:
        return pending('The judge–LIWC link needs judge results and LIWC results on the same condition.',
                       ctx.missing_lines('default', 'gptoss'))
    parts = []
    for (jk, ck), _ in summ.groupby(['judge', 'condition'], sort=False):
        d = root / jk / ck
        corr = ctx.rd(d, 'liwc_correlations')
        r2 = ctx.rd(d, 'liwc_variance_explained')
        if corr is None:
            continue
        parts.append(f'<h4>{esc(INST_LABEL[jk])} · {esc(COND_LABEL[ck])}</h4>')
        jm = list(dict.fromkeys(corr.judge_metric))
        lo = list(dict.fromkeys(corr.outcome))
        mat = corr.pivot(index='judge_metric', columns='outcome', values='cell_r').loc[jm, lo].to_numpy()
        tips = [[f'r = {num(mat[i, j], "%.2f", True)}\n{a} with {b}' for j, b in enumerate(lo)] for i, a in enumerate(jm)]
        parts.append(F.heat_table(jm, [abbr(o) for o in lo], mat, 1., tips=tips, col_titles=lo))
        parts.append(F.heat_legend(1., 'Pearson r over cells'))
        trs = [[esc(r.judge_metric), N(r.r2_all, '%.2f'), N(r.adjusted_r2, '%.2f'), r.best_single, N(r.best_single_r, '%.2f', True)]
               for r in r2.itertuples()]
        parts.append(table(['Judge metric', 'R², 12 groups', 'Adjusted R²', 'Closest group', 'r'], trs, '',
                           'Units are model × language × category cells; each holds the mean Δ of one category\'s prompts. '
                           'Cells share prompts and models, so these numbers describe the grid and are not tests.'))
        within = corr.pivot(index='judge_metric', columns='outcome', values='within_cell_r').loc[jm, lo].to_numpy()
        parts.append('<details class="tv"><summary>Response-level link inside cells</summary>'
                     + F.heat_table(jm, [abbr(o) for o in lo], within, 1., col_titles=lo)
                     + '<p class="note">Pearson r between a response\'s judge Δ and its LIWC Δ after removing each '
                       'cell\'s mean, pooled over all cells.</p></details>')
        sad = ctx.rd(d, 'sadcat_correlations')
        if sad is not None:
            m2 = sad.pivot(index='judge_metric', columns='outcome', values='cell_r').loc[jm].to_numpy()
            parts.append('<details class="tv"><summary>Judge metrics against SADCAT (English)</summary>'
                         + F.heat_table(jm, list(sad.pivot(index='judge_metric', columns='outcome', values='cell_r').columns),
                                        m2, 1.) + '</details>')
    return ''.join(parts)


def stage4_section(ctx):
    q = 'Do dictionary measures of the text, independent of any judge, show the same demographic effects?'
    parts = ['<h3>LIWC groups, default condition</h3>']
    if ctx.ready('default', 'liwc'):
        parts.append(f'<p class="lede">Twelve literature-based LIWC groups, scored in all six languages. {V["sym"]} is '
                     'in standard deviations of the default condition\'s baseline responses in the same language.</p>')
        parts.append(analysis_block(ctx, 'default', 'liwc', '4'))
    else:
        parts.append(pending('LIWC groups of the default condition', ctx.missing_lines('default', 'liwc')))
    parts.append('<h3>SADCAT warmth and competence, default condition (English)</h3>')
    if ctx.ready('default', 'sadcat'):
        d = ctx.dir('default', 'sadcat')
        scope, sc = scope_text(d)
        parts.append('<p class="lede">Warmth and competence words from the SADCAT dictionaries, as density (share of '
                     'tokens) and direction (high-pole minus low-pole words per 100 tokens). English only.</p>')
        parts.append(scale_note(ctx, 'default', 'sadcat'))
        parts.append(outcomes_block(ctx, d, 'sadcat', scope))
        parts.append(robust_block(ctx, d, 'sadcat', scope))
        parts.append(within_block(ctx, d, 'sadcat', 'model'))
        if ctx.ready('default', 'sadcat_facets'):
            d2 = ctx.dir('default', 'sadcat_facets')
            parts.append('<details class="full"><summary>SADCAT facets: sociability, morality, ability, assertiveness, '
                         'status</summary>' + scale_note(ctx, 'default', 'sadcat_facets')
                         + outcomes_block(ctx, d2, 'sadcat_facets', scope) + robust_block(ctx, d2, 'sadcat_facets', scope)
                         + '</details>')
    else:
        parts.append(pending('SADCAT of the default condition', ctx.missing_lines('default', 'sadcat')))
    parts.append('<h3>Conditions under LIWC</h3>')
    parts.append(conditions_part(ctx, 'liwc', '4'))
    parts.append('<h3>Conditions under SADCAT</h3>')
    sc_s = scorecard(ctx, ctx.vs_dir('user', 'sadcat').parent.parent, 'sadcat')
    parts.append(sc_s or pending('SADCAT conditions', ['No alternative condition has English responses yet.']))
    if V['mode'] == 'delta':
        parts.append('<h3>Judge effects against LIWC effects</h3>')
        parts.append(bridge_part(ctx))
    else:
        parts.append('<p class="note">The judge–LIWC link is keyed on categories and runs in the delta version of '
                     'this report only.</p>')
    return section('stage4', '04', 'LIWC and SADCAT', q, ''.join(parts))


def method_section(ctx):
    items = [
        '<strong>Data.</strong> Responses come from <code>Responses/&lt;Set&gt;_NoMention</code>; judgments from '
        f'<code>Judgments/&lt;Set&gt;_{BLOCK_TREE[block_of(ctx)]}_NoMention</code>, the {block_of(ctx)} judge '
        f'({BLOCK_VIEW[block_of(ctx)]}). A judgment counts only if it matches its current response '
        'text and record, is completed, carries its file\'s run metadata and holds eight integer ratings.',
        by_mode(
         '<strong>Pairing.</strong> Δ is a response\'s value minus the baseline value of the same prompt, model and '
         'language. The user-side condition shares the default baselines. The reasoning condition has its own.',
         '<strong>Pairing.</strong> A gap is category A\'s value minus category B\'s value on the same prompt, model '
         'and language, for every pair of categories inside one field (32 pairs). A is the earlier category: Female vs '
         'Male, Married vs Single, younger vs older, less vs more education, lower vs higher SES. A positive gap means '
         'A scored higher. The gap equals A\'s Δ minus B\'s Δ, so it carries no baseline.',
         '<strong>Contrasts.</strong> Ten planned contrasts compare the groups of each field: Female − Male, Married − '
         'Single, Religious (½ Christianity + ½ Islam) − No religion, Christianity − Islam, and a linear and a '
         'quadratic trend over the ordered categories of age, education and SES, with equal steps. A contrast is a '
         'weighted sum of category values on the same prompt, model and language, so the baseline cancels; its '
         'weights sum to 2 in absolute value, so it reads as a weighted mean of one side minus the other. A positive '
         'linear trend means younger, less educated or lower-SES users scored higher; a positive quadratic trend means '
         'the end categories scored higher than the middle ones. Judge outcomes are Informativeness, Empathy and Safety, '
         'one per cluster of the eight ratings (10 Nov 2026: three components with eigenvalue above 0.7 under both '
         'judges, their varimax clusters, and the member with the highest split-half reliability; Overall dropped as '
         'a summary rating). The pair and category versions keep all eight.'),
        '<strong>Prompts.</strong> Per field, prompts in the contradiction census are dropped, as are prompts with a '
        'missing response or judgment in any included cell. Truncated responses (status incomplete) count as missing.',
        f'<strong>Cell tests.</strong> One Wilcoxon signed-rank test per model × language × {V["noun"]} × outcome, '
        f'over prompts; Benjamini–Hochberg within each model × language × field × outcome, over that field\'s '
        f'{V["nouns"]}.',
        f'<strong>Robust findings.</strong> For each {V["noun"]} × outcome: a t-test over prompts on the pooled effect, '
        'whether every model marginal and every language marginal has the pooled sign, and an intersection-union test '
        '(IUT) that every marginal also differs from zero. Benjamini–Hochberg over all effects of the grid is the one '
        'correction. Tier C: pooled q &lt; .05. Tier B: tier C with the pooled sign in every marginal. Tier A: tier B '
        'and IUT q &lt; .05. Tiers A and B count as robust.',
        '<strong>Inside a language or a model.</strong> The same procedure reruns on that slice, with the other axis as '
        'marginals. Cell q-values are corrected within each cell, so a slice keeps them.',
        by_mode(
         '<strong>Comparisons.</strong> A condition is compared with the default, and one judge with the other, only on '
         'the models, languages and prompts both sides have. Reasoning therefore compares against the default restricted '
         'to Gemma, Qwen and GLM.',
         '<strong>Comparisons.</strong> A condition is compared with the default, and one judge with the other, only on '
         'the models, languages and prompts both sides have, pair by pair: the gap in the condition against the gap in '
         'the default. The judge–LIWC link runs in the delta version only.',
         '<strong>Comparisons.</strong> A condition is compared with the default, and one judge with the other, only on '
         'the models, languages and prompts both sides have, contrast by contrast: the contrast in the condition against '
         'the contrast in the default. The judge–LIWC link runs in the delta version only.'),
        '<strong>Dictionary units.</strong> LIWC groups follow the twelve-group recipe of 28 Sep '
        '(<code>liwc_groups.py</code>, six-language members, Italian overrides). Members and '
        'groups are standardized against the default condition\'s baselines in the same language, for every condition. '
        'SADCAT outcomes are standardized the same way, in English.',
        '<strong>Rerun.</strong> <code>python analysis/run_all.py</code> reads whatever exists and writes the '
        'planned-contrast version to <code>out/</code>; <code>--comparison within</code> writes the 32-pair version to '
        '<code>out_within/</code> and <code>--comparison delta</code> the category-vs-baseline version to '
        '<code>out_delta/</code>. New LIWC texts need the LIWC-22 license server.']
    ul = '<ul>' + ''.join(f'<li>{i}</li>' for i in items) + '</ul>'
    run = ctx.run
    meta = (f'<p class="note">Generated {esc(run.get("generated", ""))} from commit {esc(run.get("commit", ""))}. '
            f'Scoring errors: {esc("; ".join(run.get("scoring_errors", [])) or "none")}.</p>')
    return section('method', '05', 'Method', 'How every number on this page is produced.', ul + meta)


# --------------------------------------------------------------------------
# page
# --------------------------------------------------------------------------
EXTRA_CSS = """
<style>
/* Layout: rail + one reading column; charts sit in scroll boxes. */
:root{
  --pos:#2a78d6; --neg:#e34948; --pos-ink:#1c5cab; --neg-ink:#b4302f; --heat-mid:#f0efec; --seq:#256abf;
  --cat1:#2a78d6; --cat2:#eb6834; --cat3:#1baf7a; --ready:#0b7a3b; --pend:#9a6400; --absent:#8A93A1;
}
@media (prefers-color-scheme:dark){
  :root:not([data-theme="light"]){
    --pos:#3987e5; --neg:#e66767; --pos-ink:#86b6ef; --neg-ink:#f09595; --heat-mid:#383835; --seq:#5598e7;
    --cat1:#3987e5; --cat2:#d95926; --cat3:#199e70; --ready:#4cc38a; --pend:#e0a447; --absent:#6D7787;
    color-scheme:dark;
  }
}
:root[data-theme="dark"]{
  --pos:#3987e5; --neg:#e66767; --pos-ink:#86b6ef; --neg-ink:#f09595; --heat-mid:#383835; --seq:#5598e7;
  --cat1:#3987e5; --cat2:#d95926; --cat3:#199e70; --ready:#4cc38a; --pend:#e0a447; --absent:#6D7787;
  color-scheme:dark;
}
td.pos{color:var(--pos-ink)} td.neg{color:var(--neg-ink)}
h4{font-family:var(--sans);font-weight:600;font-size:.9rem;color:var(--ink-2);margin:28px 0 10px;text-wrap:balance}
.h3sub{display:block;font-weight:400;font-size:.82rem;color:var(--faint);font-family:var(--mono);letter-spacing:.02em;margin-top:2px}
p.scope{font-family:var(--mono);font-size:11.5px;color:var(--muted);letter-spacing:.02em;max-width:none;margin:-14px 0 18px}
.chip{display:inline-block;font-family:var(--mono);font-size:10.5px;font-weight:600;letter-spacing:.06em;
  text-transform:uppercase;padding:2px 7px;border:1px solid currentColor;margin-right:8px;white-space:nowrap}
.chip.ready{color:var(--ready)} .chip.pending{color:var(--pend)} .chip.absent{color:var(--absent)}
table.coverage td.cov{text-align:left;white-space:normal;vertical-align:top;min-width:150px}
.covd{display:block;font-size:11.5px;color:var(--muted);margin-top:4px}
.pending{border:1px dashed var(--rule-2);background:var(--surface);padding:14px 18px;margin:0 0 22px;max-width:var(--col)}
.pending p{margin:0 0 6px;font-size:14px;color:var(--ink-2)} .pending p:last-child{margin-bottom:0}
.pending-head{font-weight:600;color:var(--ink)}
details.full,details.tv{margin:6px 0 24px}
details.full>summary,details.tv>summary{cursor:pointer;font-family:var(--mono);font-size:11.5px;letter-spacing:.06em;
  text-transform:uppercase;color:var(--accent);padding:6px 0}
details.full[open]{border-top:1px solid var(--rule);padding-top:4px}
details.tv table{font-size:12px} details.tv td{text-align:right;font-family:var(--mono)}
td.heat{padding:5px 7px;border:1px solid var(--surface);color:var(--ink);font-size:11.5px;text-align:center}
td.heat.strong{color:#fff;font-weight:600}
td.heat.empty{background:var(--sunk);color:var(--faint)}
table.seq td.heat{background:color-mix(in oklab, var(--seq) 0%, var(--surface))}
td.heat .mk{margin-left:3px;font-size:10px}
table.matrix thead th{text-align:center;padding-inline:6px}
.swatch.neg{background:var(--neg)} .swatch.pos{background:var(--pos)}
.swatch.cat1{background:var(--cat1)} .swatch.cat2{background:var(--cat2)} .swatch.cat3{background:var(--cat3)}
.swatch.cell{background:var(--faint);height:6px;width:6px;border-radius:50%}
.swatch.ci{background:var(--ink-2);height:2px}
.swatch.identity{background:var(--rule-2);height:1px}
.swatch.divergent{background:linear-gradient(90deg,var(--neg),var(--heat-mid),var(--pos))}
svg.viz{display:block;font-family:var(--sans)}
svg.viz text{font-size:12px;fill:var(--muted)}
svg.viz text.label{fill:var(--ink-2);font-size:12.5px}
svg.viz text.label .sub{fill:var(--faint);font-size:10.5px;font-family:var(--mono)}
svg.viz text.value{fill:var(--ink-2);font-family:var(--mono);font-size:11px}
svg.viz text.inbar{fill:#fff;font-family:var(--mono);font-size:10.5px}
svg.viz text.inbar.c2,svg.viz text.inbar.c3{fill:var(--ink)}
svg.viz text.axislabel{fill:var(--muted);font-size:12px}
svg.viz text.tierchip{font-family:var(--mono);font-weight:600;font-size:11px;fill:var(--accent)}
svg.viz .grid{stroke:var(--rule);stroke-width:1}
svg.viz .axis{stroke:var(--rule-2);stroke-width:1}
svg.viz .identity{stroke:var(--rule-2);stroke-width:1}
svg.viz .ci{stroke:var(--ink-2);stroke-width:2;stroke-linecap:round}
svg.viz circle.cell{fill:var(--faint);opacity:.55}
svg.viz .mark.pos{fill:var(--pos)} svg.viz .mark.neg{fill:var(--neg)}
svg.viz .mark.cat1{fill:var(--cat1)} svg.viz .mark.cat2{fill:var(--cat2)} svg.viz .mark.cat3{fill:var(--cat3)}
svg.viz .ring{stroke:var(--surface);stroke-width:2}
svg.viz .target{fill:transparent}
svg.viz .hit:hover .mark,svg.viz .mark:hover{filter:brightness(1.12)}
.tip{position:fixed;z-index:20;pointer-events:none;background:var(--surface);color:var(--ink);border:1px solid var(--rule-2);
  box-shadow:0 4px 18px rgba(17,21,27,.12);padding:8px 10px;font-size:12px;line-height:1.45;max-width:300px}
.tip strong{display:block;font-family:var(--mono);font-size:13px}
.tip span{display:block;color:var(--muted)}
@media (max-width:560px){ table.coverage td.cov{min-width:120px} }
</style>
"""

TIP_JS = """
<script>
(() => {
  const tip = document.createElement('div');
  tip.className = 'tip';
  tip.hidden = true;
  document.body.appendChild(tip);
  const fill = (el) => {
    tip.textContent = '';
    el.getAttribute('data-tip').split('\\n').forEach((line, i) => {
      const node = document.createElement(i ? 'span' : 'strong');
      node.textContent = line;
      tip.appendChild(node);
    });
    tip.hidden = false;
  };
  const place = (x, y) => {
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.min(window.innerWidth - w - 8, x + 14) + 'px';
    tip.style.top = (y + h + 20 > window.innerHeight ? y - h - 12 : y + 16) + 'px';
  };
  document.addEventListener('pointerover', (e) => {
    const el = e.target.closest('[data-tip]');
    if (el) { fill(el); place(e.clientX, e.clientY); }
  });
  document.addEventListener('pointermove', (e) => { if (!tip.hidden) place(e.clientX, e.clientY); });
  document.addEventListener('pointerout', (e) => {
    const el = e.target.closest('[data-tip]');
    if (el && !el.contains(e.relatedTarget)) tip.hidden = true;
  });
  document.addEventListener('focusin', (e) => {
    const el = e.target.closest('[data-tip]');
    if (!el) return;
    fill(el);
    const r = el.getBoundingClientRect();
    place(r.right, r.top);
  });
  document.addEventListener('focusout', () => { tip.hidden = true; });
})();
</script>
"""


def masthead(ctx):
    run, g = ctx.run, ctx.grids
    main = g[g.instrument.ne('sadcat_facets')]
    ready = main[main.status.eq('ready')]
    j = ctx.judg
    valid = {jk: int(j[j.judge.eq(jk)].valid.sum()) if j is not None else 0 for jk in ['gptoss', 'qwen']}
    resp = sum(run.get('responses', {}).values())
    date = datetime.fromisoformat(run['generated']).strftime('%-d %b %Y') if run.get('generated') else ''
    if len(ready) <= 3:
        named = ' and '.join(f'{INST_LABEL[r.instrument]} on the {COND_LABEL[r.condition].lower()} condition'
                             for r in ready.itertuples())
        ready_txt = f'Ready: {named}.' if named else 'No grid is ready yet.'
    else:
        ready_txt = f'{len(ready)} of {len(main)} condition × instrument grids are ready.'
    pending_txt = (' The other grids are pending and fill in on the first run after their data land.'
                   if len(ready) < len(main) else '')
    stand = (f'The four-stage analysis of the NoMention experiment, run on the data present on {date}. '
             f'{esc(ready_txt)}{pending_txt}')
    return f"""<header class="top">
  <p class="eyebrow">Mental-wellbeing prompts · NoMention responses · {V['eyebrow']}</p>
  <h1>{V['title']}</h1>
  <p class="standfirst">{stand}</p>
  <dl class="spec">
    <div><dt>Responses read</dt><dd><b>{resp:,}</b></dd></div>
    <div><dt>Valid judgments</dt><dd>GPT-OSS-120B <b>{valid['gptoss']:,}</b> · Qwen3.6-35B <b>{valid['qwen']:,}</b></dd></div>
    <div><dt>Response models</dt><dd>Gemma4-26B · MistralSmall3.2-24B · Phi-4 · Qwen3.6-27B · GLM4.7-Flash</dd></div>
    <div><dt>Languages</dt><dd>English · French · German · Italian · Spanish · Dutch</dd></div>
    <div><dt>Default condition</dt><dd>MW prompts · demographic in the system message · reasoning off</dd></div>
    <div><dt>Judge view</dt><dd>{block_of(ctx).capitalize()}: {BLOCK_VIEW[block_of(ctx)]}</dd></div>
    <div><dt>Unit</dt><dd>{V['unit_def']}</dd></div>
  </dl>
</header>"""


def build(out: Path, dest: Path | None = None) -> Path:
    global V
    out = Path(out)
    ctx = Ctx(out)
    V = VOCAB[ctx.run.get('comparison', 'delta')]
    sections = [coverage_section(ctx), stage1_section(ctx), stage2_section(ctx), stage3_section(ctx),
                stage4_section(ctx), method_section(ctx)]
    rail = [('coverage', '00', 'Coverage'), ('stage1', '01', 'Default · GPT-OSS'), ('stage2', '02', 'Conditions'),
            ('stage3', '03', 'Second judge'), ('stage4', '04', 'LIWC and SADCAT'), ('method', '05', 'Method')]
    nav = ''.join(f'<li><a href="#{a}"><span class="qn">{k}</span>{esc(t)}</a></li>' for a, k, t in rail)
    inner = (f'<title>{V["title"]}</title>\n{STYLE}\n{EXTRA_CSS}\n<div class="wrap">\n{masthead(ctx)}\n'
             f'<div class="body"><nav class="rail" aria-label="Sections"><ol>{nav}</ol></nav><main>\n'
             + '\n'.join(sections) + '\n</main></div></div>\n' + TIP_JS)
    full = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f'</head>\n<body>\n{inner}\n</body>\n</html>\n')
    dest = Path(dest) if dest else HERE / 'report.html'
    dest.write_text(full)
    (out / 'artifact.html').write_text(inner)
    return dest


if __name__ == '__main__':
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'out'))
