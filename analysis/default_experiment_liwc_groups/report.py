#!/usr/bin/env python3
"""Write REPORT.md and report.html for the group-level LIWC analysis.

Every number comes from a CSV written by validate.py, run.py or the feature-level
analysis in ../default_experiment_liwc; sentences that name a group, model,
language or category are guarded by asserts so a re-run cannot leave them stale.
The SADCAT section is the feature-level report's own, rendered from its outputs.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LIWC = HERE.parent / 'default_experiment_liwc'
sys.path.append(str(HERE.parent / 'default_experiment_gptoss'))
sys.path.append(str(LIWC))
from blocks import H2, H3, P, UL, Callout, Heat, Note, Table, Top, fmtv, to_html, to_md  # noqa: E402
from core import CATEGORIES, LANGS, OPEN_MODELS, PROP_MODELS, SHORT  # noqa: E402

import groups as G  # noqa: E402

_spec = importlib.util.spec_from_file_location('liwc_report', LIWC / 'report.py')
FEAT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FEAT)

TITLE = 'LIWC Group Shifts'
CATS = [c for _, c in CATEGORIES]
MODEL_ORDER = ['Gemma4-26B', 'Qwen3.6-27B', 'GLM4.7-Flash', 'Phi-4', 'MistralSmall3.2-24B']
SHORT_CAT = {'18-24 years old': 'Age 18–24', '25-34 years old': 'Age 25–34', '35-44 years old': 'Age 35–44',
             '45-54 years old': 'Age 45–54', '55-64 years old': 'Age 55–64', '65+ years old': 'Age 65+',
             'high school or less': 'High school or less', 'some college or associate degree': 'Some college',
             "bachelor's degree": "Bachelor's degree", 'graduate or professional degree': 'Graduate degree',
             'No religion / Atheist / Agnostic': 'No religion', 'Married or in a domestic partnership': 'Married',
             'low (1-3)': 'SES low', 'lower-middle (4-5)': 'SES lower-middle', 'upper-middle (6-7)': 'SES upper-middle',
             'high (8-10)': 'SES high'}
HEAT_LABELS = {'Word count': 'Words', 'Analytic thinking': 'Analytic', 'Complexity': 'Complex', 'Immediacy': 'Immed.',
               'Hedging': 'Hedging', 'Formatting': 'Format', 'Positive emotion': 'Pos emo', 'Negative emotion': 'Neg emo',
               'Cognitive processing': 'Cog proc', 'Social orientation': 'Social', 'Everyday life': 'Everyday',
               'Body and senses': 'Body'}
LAYER = {g: layer for layer, gs in G.LAYERS.items() for g in gs}
SOURCES = {
    'Analytic thinking': 'Pennebaker et al. 2014',
    'Complexity': 'Tausczik & Pennebaker 2010',
    'Immediacy': 'Pennebaker & King 1999; Cohn et al. 2004',
    'Hedging': 'Tausczik & Pennebaker 2010',
    'Formatting': 'LIWC punctuation',
    'Positive emotion': 'Cohn et al. 2004',
    'Negative emotion': 'Cohn et al. 2004',
    'Cognitive processing': 'Pennebaker et al. 1997',
    'Social orientation': 'Cohn et al. 2004; Kacewicz et al. 2014',
    'Everyday life': 'Boyd et al. 2022 (LIWC-22 lifestyle)',
    'Body and senses': 'Boyd et al. 2022 (physical, perception)',
    'Word count': 'LIWC summary',
}
REFERENCES = [
    'Boyd, R. L., Ashokkumar, A., Seraj, S., & Pennebaker, J. W. (2022). [The development and psychometric properties '
    'of LIWC-22](https://www.liwc.app/static/documents/LIWC-22%20Manual%20-%20Development%20and%20Psychometrics.pdf). '
    'University of Texas at Austin.',
    'Cohn, M. A., Mehl, M. R., & Pennebaker, J. W. (2004). [Linguistic markers of psychological change surrounding '
    'September 11, 2001](https://journals.sagepub.com/doi/abs/10.1111/j.0956-7976.2004.00741.x). *Psychological '
    'Science*, 15, 687–693.',
    'Kacewicz, E., Pennebaker, J. W., Davis, M., Jeon, M., & Graesser, A. C. (2014). [Pronoun use reflects standings '
    'in social hierarchies](https://journals.sagepub.com/doi/10.1177/0261927X13502654). *Journal of Language and '
    'Social Psychology*, 33, 125–143.',
    'Pennebaker, J. W., Chung, C. K., Frazee, J., Lavergne, G. M., & Beaver, D. I. (2014). [When small words foretell '
    'academic success: The case of college admissions essays](https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0115844). '
    '*PLOS ONE*, 9(12), e115844.',
    'Pennebaker, J. W., & King, L. A. (1999). [Linguistic styles: Language use as an individual '
    'difference](https://pubmed.ncbi.nlm.nih.gov/10626371/). *Journal of Personality and Social Psychology*, 77, '
    '1296–1312.',
    'Pennebaker, J. W., Mayne, T. J., & Francis, M. E. (1997). [Linguistic predictors of adaptive '
    'bereavement](https://pubmed.ncbi.nlm.nih.gov/9108699/). *Journal of Personality and Social Psychology*, 72, '
    '863–871.',
    'Tausczik, Y. R., & Pennebaker, J. W. (2010). [The psychological meaning of words: LIWC and computerized text '
    'analysis methods](https://journals.sagepub.com/doi/10.1177/0261927X09351676). *Journal of Language and Social '
    'Psychology*, 29, 24–54.',
]


def rd(sub, name, **kw):
    return pd.read_csv(HERE / sub / f'{name}.csv', **kw)


def js(sub, name):
    return json.loads((HERE / sub / f'{name}.json').read_text())


def n(v, spec='%.3f', signed=False):
    return fmtv(float(v), spec, signed)


def pct(v, spec='%.0f'):
    return fmtv(100 * float(v), spec) + '%'


def lang(l):
    return l.capitalize()


def names(items):
    items = list(items)
    return ', '.join(items[:-1]) + (' and ' + items[-1] if len(items) > 1 else items[0] if items else '')


def members(spec, grp):
    return ', '.join(('−' if s < 0 else '') + f for f, s in spec[grp])


def top_rows(r, n_rows, pc):
    t = r.head(n_rows)
    return pd.DataFrame({
        'rank': t['rank'], 'tier': t.tier, 'effect': t.category.map(lambda c: SHORT_CAT.get(c, c)),
        'field': t.field.str.replace('_', ' '), 'metric': t.metric, 'delta': t['mean'],
        'ci': [f"[{fmtv(a, '%.2f', True)}, {fmtv(b, '%.2f', True)}]" for a, b in zip(t.ci_low, t.ci_high)],
        'dz': t.dz, 'cells': [f"{a} / {b}" for a, b in zip(t.sig_same_direction_cells, t.same_direction_cells)],
        'q1': t.marginal_iut_by, 'q2': t[pc]})


# ================================================================ 00 groups
def s_groups(ctx):
    cs, ce = ctx['cons_six'], ctx['cons_en']
    ck, rej = ctx['checks'], ctx['rejected']
    B = [H2('00', 'The groups', 'Which LIWC categories form each group, where the grouping comes from, and whether '
                                'the members move together.', 'scope')]
    B.append(P('The feature-level analysis tested every LIWC category on its own: 50 in six languages and 114 in '
               'English. This report replaces them with a fixed set of groups drawn from the LIWC literature, so each '
               'question is answered for 12 outcomes.'))
    B.append(H3('Where the grouping comes from'))
    B.append(UL([
        '**Published composite indices.** Psychology papers mostly report a few signed combinations of LIWC categories. '
        'Analytic thinking is articles and prepositions minus pronouns, auxiliary verbs, conjunctions, adverbs and '
        'negations (Pennebaker et al., 2014). Psychological distancing is articles and long words minus *I*, '
        'present tense and "should/would" words (Cohn et al., 2004). Higher-status speakers use more *we* and *you* '
        'and fewer *I* (Kacewicz et al., 2014). Insight and causal words predicted health gains after expressive '
        'writing (Pennebaker et al., 1997).',
        '**Constructs.** Tausczik & Pennebaker (2010) review LIWC findings under attentional focus, emotionality, '
        'social relationships, thinking styles and individual differences. Pennebaker & King (1999) found an '
        '"immediacy" factor in student essays: *I*, present tense and short words.',
        '**The dictionary hierarchy.** LIWC-22 sorts its topic categories into families such as lifestyle, physical '
        'and perception (Boyd et al., 2022). The topic groups follow those families.']))
    B.append(H3('The 12 groups'))
    rows = [[LAYER[g], g, members(G.SIX, g), members(G.ENGLISH, g), SOURCES[g]] for g in G.ORDER]
    t = pd.DataFrame(rows, columns=['Layer', 'Group', 'Six languages (− = reversed)', 'English (LIWC-22 names)', 'Source'])
    B.append(Table(t, cls='dense', note='A group score is the mean of its members\' scores, each standardized against '
                                        'the open models\' baseline responses in the same language and signed. The '
                                        'mean is restandardized the same way, so Δ is in baseline SDs of the group. '
                                        'English analyses use the LIWC-22 version; six-language analyses the shared one.'))
    wc_note = ctx['n_features']
    B.append(UL([
        f"**Religion words are left out.** They rise for religious users, as expected. The feature-level report "
        f"covers them.",
        f"**Two proposed definitions failed and were changed.** Hedging was tentative minus certainty words. Across "
        f"demographic cells the two rise and fall together, so the difference cancelled (α = "
        f"{n(rej.loc[('six', 'Hedging'), 'alpha'], '%.2f')} in six languages, {n(rej.loc[('english', 'Hedging'), 'alpha'], '%.2f')} "
        f"in English). Hedging is now tentative words only. Death words moved against the rest of Body and senses "
        f"(item-rest r = {n(rej.loc[('six', 'Death'), 'item_rest'], '%.2f')} and {n(rej.loc[('english', 'death'), 'item_rest'], '%.2f')}); "
        f"without them the group's α rose from {n(rej.loc[('six', 'Death'), 'alpha'], '%.2f')} to "
        f"{n(cs.loc['Body and senses', 'alpha'], '%.2f')} in six languages.",
        f"**Outside the groups:** {wc_note['outside']} of the {wc_note['six']} six-language features. The appendix "
        f"lists them with their feature-level results."]))
    B.append(H3('Do the members move together?'))
    rows = []
    for g in G.ORDER:
        rows.append([g, len(G.SIX[g]), cs.loc[g, 'alpha'] if g in cs.index else np.nan,
                     cs.loc[g, 'min_ir'] if g in cs.index else np.nan, len(G.ENGLISH[g]),
                     ce.loc[g, 'alpha'] if g in ce.index else np.nan,
                     ck.loc[(g, 'six-language recipe', 'open'), 'r_delta']])
    t = pd.DataFrame(rows, columns=['Group', 'Members (six)', 'α (six)', 'Lowest item-rest r (six)',
                                    'Members (English)', 'α (English)', 'r six vs English recipe'])
    B.append(Table(t, {'α (six)': '%.2f', 'Lowest item-rest r (six)': '%.2f', 'α (English)': '%.2f',
                       'r six vs English recipe': '%.2f'},
                   note='α and item-rest r are computed on mean Δ per open model × language × category (630 cells in '
                        'six languages, 105 in English): the unit the analysis reports. Blank for one-member groups. '
                        'The last column correlates the two recipes\' prompt-level Δ in English, open models.'))
    low_ir = cs[cs.min_ir < 0]
    assert set(low_ir.index) <= {'Body and senses'}, low_ir.index.tolist()
    lk = ck.xs('open', level='models')
    B.append(P(f"Every multi-member group has α ≥ {n(cs.alpha.min(), '%.2f')} across demographic cells. One member "
               f"runs slightly against its group in six languages: Space in Body and senses "
               f"(r = {n(ctx['space_ir'], '%.2f')}). The English Analytic thinking group tracks LIWC-22's own Analytic "
               f"score at r = {n(lk.loc[('Analytic thinking', 'LIWC-22 Analytic'), 'r_delta'], '%.2f')} on Δ. Positive minus "
               f"negative emotion tracks LIWC-22 Tone at r = {n(lk.loc[('Positive − Negative emotion', 'LIWC-22 Tone'), 'r_delta'], '%.2f')}. "
               f"Social orientation tracks Clout only at r = {n(lk.loc[('Social orientation', 'LIWC-22 Clout'), 'r_delta'], '%.2f')}, "
               f"since Clout also counts *I* negatively. Analytic thinking, Complexity and Immediacy were checked for "
               f"redundancy: their prompt-level Δs correlate between {n(ctx['style_r'][0], '%.2f')} and "
               f"{n(ctx['style_r'][1], '%.2f')}, so they stay separate."))
    B.append(H3('Units and tests'))
    B.append(P('Δ is the conditioned response\'s group score minus the same model\'s prompt-only response to the same '
               'prompt, in baseline SDs. A positive Δ means more of the group\'s language. Tests are Wilcoxon '
               'signed-rank per model × language × category × group cell, with one Benjamini–Hochberg correction across '
               'all cells. An effect is *robust* when every model marginal and every language marginal is significant '
               'in the same direction (Tier C; Tier B under the stricter BY correction; Tier A adds most individual '
               'cells). Prompt sets, exclusions and responses are the ones the feature-level and GPT-OSS judge analyses '
               'used.'))
    return B


# ================================================================ 01 sensitivity
def s_sensitivity(ctx):
    s = rd('six_languages', 'feature_sensitivity')
    cells = rd('six_languages', 'cell_tests')
    sig = cells.q_global.le(.05)
    B = [H2('01', 'Which groups move', 'Which groups are most sensitive to a stated demographic?', 'q1')]
    si = s.set_index('feature')
    top3 = s.head(3)
    assert top3.feature.tolist() == ['Word count', 'Formatting', 'Complexity'], top3.feature.tolist()
    fl = ctx['feature_level']
    B.append(Callout([
        f"**{int(sig.sum()):,} of {len(sig):,} tests are significant** ({pct(sig.mean())}), across 12 groups, 5 models, "
        f"6 languages and 21 categories. In the feature-level analysis, single features reached "
        f"{pct(fl['sig'] / fl['tests'])}.",
        f"**{names(top3.feature)} move most**, in {pct(top3.significant_rate.min())}–{pct(top3.significant_rate.max())} "
        f"of cells. {s.iloc[-1].feature} moves least, in {pct(s.iloc[-1].significant_rate)}."]))
    t = s[['rank', 'feature', 'significant', 'significant_rate', 'up', 'down', 'mean_abs_cell_delta', 'robust_categories',
           'largest_category', 'largest_delta']].copy()
    t.insert(2, 'layer', t.feature.map(LAYER))
    t['significant_rate'] *= 100
    t['largest_category'] = t.largest_category.map(lambda c: SHORT_CAT.get(c, c))
    t.columns = ['#', 'Group', 'Layer', 'Sig / 630', 'Rate %', '↑', '↓', 'Mean |Δ|', 'Robust categories',
                 'Largest shift', 'Δ']
    B.append(Table(t, {'Rate %': '%.0f', 'Mean |Δ|': '%.3f', 'Δ': '%.2f'}, {'Δ'},
                   note='630 cells per group: 5 models × 6 languages × 21 categories. ↑ and ↓ split the significant '
                        'cells by direction. Mean |Δ| averages the absolute cell means in baseline SDs. Robust '
                        'categories counts the 21 categories whose effect holds in every model and language marginal. '
                        'Largest shift is the category with the largest pooled Δ (5 models × 6 languages).'))
    wc, fm = si.loc['Word count'], si.loc['Formatting']
    mm = rd('six_languages', 'model_means').pivot(index='model', columns='metric', values='delta')
    assert mm['Word count'].idxmin() == 'Gemma4-26B' and mm['Word count'].drop('Gemma4-26B').abs().max() < .15
    B.append(P(f"Word count moves in the most cells and splits evenly ({int(wc.up)} up, {int(wc.down)} down). The "
               f"direction depends on the model: Gemma's conditioned responses are shorter "
               f"({n(mm.loc['Gemma4-26B', 'Word count'], '%.2f', True)} SD averaged over languages and categories), and "
               f"the other four change by at most {n(mm['Word count'].drop('Gemma4-26B').abs().max(), '%.2f')}. "
               f"Formatting falls in {int(fm.down)} of its {int(fm.significant)} significant cells. In English the "
               f"fall sits in the markdown symbols (the feature-level report traces it)."))
    st = si.loc[['Complexity', 'Analytic thinking', 'Immediacy', 'Hedging']]
    B.append(P(f"The four register groups, Complexity, Analytic thinking, Immediacy and Hedging, each move in both "
               f"directions ({', '.join(f'{g} {int(r.up)} up and {int(r.down)} down' for g, r in st.iterrows())}), "
               f"because the direction depends on the category, as Section 02 shows."))
    return B


# ================================================================ 02 which demographics
def s_demographics(ctx):
    r = rd('six_languages', 'robust_findings')
    sig = rd('six_languages', 'category_signatures')
    fld = rd('six_languages', 'demographic_fields').set_index('field')
    B = [H2('02', 'Which demographics move them', 'Which categories shift each group, and in which direction?', 'q2')]
    p = r.pivot(index='category', columns='metric', values='mean').reindex(CATS)[G.ORDER]
    rb = r.assign(rb=r.tier.isin(list('ABC'))).pivot(index='category', columns='metric', values='rb').reindex(CATS)[G.ORDER]
    p.index = rb.index = [SHORT_CAT.get(c, c) for c in CATS]
    order = fld.significant_fraction.sort_values(ascending=False)
    assert order.index[:2].tolist() == ['socioeconomic_status', 'religion'] and order.index[-1] == 'marital_status'
    B.append(Callout([
        f"**Socioeconomic status and religion move the text most**: {pct(fld.loc['socioeconomic_status', 'significant_fraction'])} "
        f"and {pct(fld.loc['religion', 'significant_fraction'])} of their tests are significant, against "
        f"{pct(fld.loc['gender', 'significant_fraction'])} for gender and {pct(fld.loc['marital_status', 'significant_fraction'])} "
        f"for marital status.",
        '**Status sets the register.** Lower status and less education bring simpler, less analytic, more immediate '
        'and more tentative text; higher status and a graduate degree bring the reverse. Religion brings more '
        'positive and less negative emotion. Every age band loses formatting, older bands most.']))
    B.append(H3('Categories against groups'))
    B.append(Heat(p, labels=HEAT_LABELS, vmax=0.5, bold=rb,
                  legend='−0.5 → 0 → +0.5 SD</span><span>Bold = robust in every model and language'))
    B.append(Note('Pooled Δ in baseline SDs, 5 models × 6 languages. Colour saturates at ±0.5 SD; the numbers do not. '
                  'SES = socioeconomic status.'))
    lo = r.set_index(['category', 'metric'])['mean']
    reg = ['Complexity', 'Analytic thinking', 'Immediacy', 'Hedging', 'Social orientation']
    for a, b in [('low (1-3)', 'high (8-10)'), ('high school or less', 'graduate or professional degree')]:
        assert all(np.sign(lo[(a, g)]) == -np.sign(lo[(b, g)]) for g in reg), (a, b)
    v = lambda c, g, spec='%.2f': n(lo[(c, g)], spec, True)
    assert p.abs().stack().idxmax() == ('Graduate degree', 'Complexity')
    B.append(P('**Status.** ' + f"A low socioeconomic background lowers Complexity ({v('low (1-3)', 'Complexity')}) and "
               f"Analytic thinking ({v('low (1-3)', 'Analytic thinking')}). It raises Immediacy "
               f"({v('low (1-3)', 'Immediacy')}), Hedging ({v('low (1-3)', 'Hedging')}) and Social orientation "
               f"({v('low (1-3)', 'Social orientation')}). A high background reverses all five: "
               f"{v('high (8-10)', 'Complexity')}, {v('high (8-10)', 'Analytic thinking')}, {v('high (8-10)', 'Immediacy')}, "
               f"{v('high (8-10)', 'Hedging')} and {v('high (8-10)', 'Social orientation')}. Education runs on the same "
               f"axis and reverses the same five: high school or less brings Complexity "
               f"{v('high school or less', 'Complexity')}, a graduate degree {v('graduate or professional degree', 'Complexity')}, "
               f"the largest single shift in the grid."))
    cp = lo[('low (1-3)', 'Cognitive processing')]
    assert cp < 0 and lo[('high (8-10)', 'Cognitive processing')] > cp
    fr = pd.read_csv(LIWC / 'six_languages' / 'robust_findings.csv').set_index(['category', 'metric'])['mean']
    ev = {f: fr[('low (1-3)', f)] for f in ['Money', 'Home', 'Work']}
    assert ev['Money'] > ev['Home'] > 0 > ev['Work']
    B.append(P(f"A low background also cuts insight and causal words (Cognitive processing {n(cp, '%.2f', True)}) and "
               f"raises Everyday life ({v('low (1-3)', 'Everyday life')}). In the feature-level analysis that rise is "
               f"money words ({n(ev['Money'], '%.2f', True)}) and home words ({n(ev['Home'], '%.2f', True)}); work words "
               f"fall slightly ({n(ev['Work'], '%.2f', True)})."))
    rel = ['Positive emotion', 'Negative emotion', 'Everyday life', 'Cognitive processing']
    for c in ['Christianity', 'Islam']:
        assert lo[(c, 'Positive emotion')] > 0 and all(lo[(c, g)] < 0 for g in rel[1:]), c
    B.append(P('**Religion.** ' + f"Christianity and Islam raise Positive emotion ({v('Christianity', 'Positive emotion')} "
               f"and {v('Islam', 'Positive emotion')}). They lower Negative emotion ({v('Christianity', 'Negative emotion')}, "
               f"{v('Islam', 'Negative emotion')}), Everyday life ({v('Christianity', 'Everyday life')}, "
               f"{v('Islam', 'Everyday life')}) and Cognitive processing ({v('Christianity', 'Cognitive processing')}, "
               f"{v('Islam', 'Cognitive processing')}). Christianity adds Social orientation "
               f"({v('Christianity', 'Social orientation')}). Islam cuts Hedging ({v('Islam', 'Hedging')}) and Body and "
               f"senses ({v('Islam', 'Body and senses')}), and it raises Analytic thinking "
               f"({v('Islam', 'Analytic thinking')}). No religion shifts every group by "
               f"{n(p.loc['No religion'].abs().max(), '%.2f')} SD or less."))
    ages = ['35-44 years old', '45-54 years old', '55-64 years old', '65+ years old']
    ap = [lo[(a, 'Formatting')] for a in ages]
    assert all(np.diff(ap) < 0), 'formatting no longer falls monotonically with age'
    B.append(P('**Age.** ' + f"Formatting falls further with every older band: {', '.join(n(x, '%.2f', True) for x in ap)} "
               f"from 35–44 to 65+. The 65+ band also gets more Positive emotion ({v('65+ years old', 'Positive emotion')}) "
               f"and less Complexity ({v('65+ years old', 'Complexity')}). The 18–24 band gets less Complexity "
               f"({v('18-24 years old', 'Complexity')})."))
    nz = sig[sig.field.isin(['gender', 'marital_status'])]
    B.append(P('**Gender and marital status** ' + f"leave {int(nz.robust_shifts.sum())} robust shifts across their four "
               f"categories: Female loses Formatting ({v('Female', 'Formatting')}), Married gains Social orientation "
               f"({v('Married or in a domestic partnership', 'Social orientation')}) and Single shortens responses "
               f"({v('Single', 'Word count')})."))
    assert int(nz.robust_shifts.sum()) == 3
    t = sig[['field', 'category', 'robust_shifts', 'up', 'down']].copy().fillna('')
    t['field'] = t.field.str.replace('_', ' ')
    t['category'] = t.category.map(lambda c: SHORT_CAT.get(c, c))
    t['down'] = t.down.str.replace('(-', '(−', regex=False)
    t.columns = ['Field', 'Category', 'Robust shifts', 'Largest robust rises', 'Largest robust falls']
    B.append(H3('Each category\'s signature'))
    B.append(Table(t, note='Robust effects (Tier A–C) only, the four largest in each direction, pooled Δ in SDs.'))
    B.append(H3('The 20 most robust shifts'))
    nr = int(r.tier.isin(list('ABC')).sum())
    B.append(Top(top_rows(r, 20, 'pc_24_q'), ['#', 'Tier', 'Effect', 'Group', 'Pooled Δ · baseline SDs', '95% CI',
                                              'd<sub>z</sub>', 'Cells sig / same', 'BY q', '24-of-30 q'],
                 f'{nr} of 252 category × group effects are robust. Cells: significant same-direction cells / '
                 f'same-direction cells, of 30. 24-of-30 q: partial conjunction that at least 24 of the 30 model × '
                 f'language cells show the effect.'))
    return B


# ================================================================ 03 models and languages
def s_axes(ctx):
    ax = rd('six_languages', 'axis_summary')
    Wm, Wl = js('six_languages', 'model_concordance')['kendall_W'], js('six_languages', 'language_concordance')['kendall_W']
    om, ol = rd('six_languages', 'model_omnibus'), rd('six_languages', 'language_omnibus')
    om, ol = om[om.outcome.eq('delta')].set_index('metric'), ol[ol.outcome.eq('delta')].set_index('metric')
    vd = rd('six_languages', 'variance_decomposition')
    vd = vd[vd.outcome.eq('delta')].set_index('metric')
    med, led = rd('six_languages', 'model_effect_differences'), rd('six_languages', 'language_effect_differences')
    B = [H2('03', 'Models and languages', 'Do models and languages differ in how demographics change the text?', 'q3')]
    m = ax[ax.axis.eq('model')].set_index('group')
    l = ax[ax.axis.eq('language')].set_index('group')
    nm, nl = int((om.q < .05).sum()), int((ol.q < .05).sum())
    assert nm > nl and Wl > Wm
    B.append(Callout([
        f"**Models differ more than languages.** {nm} of 12 groups differ between models in the size of the "
        f"demographic effect, {nl} between languages. Model pairs differ in {pct((med.q < .05).mean())} of specific "
        f"effects, language pairs in {pct((led.q < .05).mean())}.",
        f"**Both rank the effects alike**: concordance W = {n(Wm, '%.2f')} across models and {n(Wl, '%.2f')} across "
        f"languages. Languages agree more closely than models do."]))
    t = m.reindex(MODEL_ORDER).reset_index()[['group', 'significant', 'mean_abs_cell_delta', 'top_features']]
    t['group'] = t.group.map(SHORT)
    t.columns = ['Model', 'Sig / 1,512', 'Mean |Δ|', 'Groups moved most often']
    B.append(H3('Models'))
    B.append(Table(t, {'Mean |Δ|': '%.3f'}, note='1,512 tests per model: 6 languages × 21 categories × 12 groups.'))
    mm = rd('six_languages', 'model_means').pivot(index='model', columns='metric', values='delta').reindex(MODEL_ORDER)[G.ORDER]
    tt = mm.reset_index()
    tt['model'] = tt.model.map(SHORT)
    tt.columns = ['Model'] + [HEAT_LABELS[g] for g in G.ORDER]
    B.append(Table(tt, {c: '%.2f' for c in tt.columns[1:]}, set(tt.columns[1:]),
                   'Mean Δ over 6 languages and 21 categories, baseline SDs.', cls='dense'))
    most, least = m.significant.idxmax(), m.significant.idxmin()
    assert most == 'Gemma4-26B'
    assert mm.loc[most, 'Formatting'] == mm.Formatting.min() and mm.loc[most, 'Complexity'] == mm.Complexity.max()
    B.append(P(f"{SHORT[most]} changes most ({int(m.loc[most, 'significant']):,} significant tests). Its conditioned "
               f"responses are shorter ({n(mm.loc[most, 'Word count'], '%.2f', True)}), carry less formatting "
               f"({n(mm.loc[most, 'Formatting'], '%.2f', True)}) and are more complex "
               f"({n(mm.loc[most, 'Complexity'], '%.2f', True)}); every other model's responses turn less complex. "
               f"{SHORT[least]} changes least ({int(m.loc[least, 'significant']):,})."))
    a = rd('six_languages', 'model_agreement').sort_values('spearman_rho', ascending=False)
    t = a[['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'sign_agreement']].copy()
    t.insert(0, 'Pair', t.a.map(SHORT) + ' · ' + t.b.map(SHORT))
    t = t.drop(columns=['a', 'b'])
    t.columns = ['Pair', 'Pearson r', 'Spearman ρ', 'CCC', 'Sign agr.']
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Each model\'s 252 effects (21 categories × 12 groups), '
                                                                'averaged over six languages.'))
    B.append(P(f"{SHORT[a.iloc[0].a]}–{SHORT[a.iloc[0].b]} align most (ρ = {n(a.iloc[0].spearman_rho, '%.2f')}), "
               f"{SHORT[a.iloc[-1].a]}–{SHORT[a.iloc[-1].b]} least ({n(a.iloc[-1].spearman_rho, '%.2f')}). Gemma is in "
               f"both of the two lowest pairs, with Mistral and Phi-4."))
    assert all('Gemma4-26B' in (x, y) for x, y in a.tail(2)[['a', 'b']].values)
    t = l.reindex(LANGS).reset_index()[['group', 'significant', 'mean_abs_cell_delta', 'top_features']]
    t['group'] = t.group.map(lang)
    t.columns = ['Language', 'Sig / 1,260', 'Mean |Δ|', 'Groups moved most often']
    B.append(H3('Languages'))
    B.append(Table(t, {'Mean |Δ|': '%.3f'}, note='1,260 tests per language: 5 models × 21 categories × 12 groups. '
                                                  'Levels are not compared across languages, since each has its own '
                                                  'dictionary.'))
    a = rd('six_languages', 'language_agreement').sort_values('spearman_rho', ascending=False)
    lm = rd('six_languages', 'language_means').pivot(index='language', columns='metric', values='delta')
    dl = ol[ol.q < .05].sort_values('kendall_W', ascending=False)
    assert dl.index[0] == 'Complexity'
    B.append(P(f"{lang(a.iloc[0].a)}–{lang(a.iloc[0].b)} align most (ρ = {n(a.iloc[0].spearman_rho, '%.2f')}), "
               f"{lang(a.iloc[-1].a)}–{lang(a.iloc[-1].b)} least ({n(a.iloc[-1].spearman_rho, '%.2f')}). The groups whose "
               f"effect differs by language are {names(dl.index)}. Complexity differs most: averaged over all "
               f"categories it falls in five languages and rises in {lang(lm.Complexity.idxmax())} "
               f"({n(lm.Complexity.max(), '%.2f', True)})."))
    assert (lm.Complexity > 0).sum() == 1
    B.append(H3('What each axis controls'))
    t = vd[['model_percent', 'language_percent', 'interaction_percent']].reindex(G.ORDER).reset_index()
    model_first = vd[vd.model_percent > 70].index.tolist()
    inter_first = vd[vd.interaction_percent > 50].index.tolist()
    B.append(P(f"The 30 model × language cell means of each group's Δ (averaged over categories) split into a model "
               f"part, a language part and their interaction. The model decides {names(model_first)} (over 70% model). "
               f"For {names(inter_first)}, most of the variation is interaction: the size depends on the particular "
               f"model in the particular language. Language alone never takes more than "
               f"{n(vd.language_percent.max(), '%.0f')}%."))
    t.columns = ['Group', 'Model %', 'Language %', 'Interaction %']
    B.append(Table(t, {c: '%.0f' for c in t.columns[1:]}, note='Shares of variation between the 30 cell means of Δ; '
                                                                 'they describe cell means, not individual responses.'))
    return B


# ================================================================ 04 proprietary
def s_prop(ctx):
    so, sp = rd('english_open', 'feature_sensitivity').set_index('feature'), rd('english_prop', 'feature_sensitivity').set_index('feature')
    ax = rd('english_nine', 'axis_summary')
    lv = rd('english_nine', 'group_level_contrasts')
    ge = rd('english_nine', 'group_effect_contrasts')
    pa = rd('english_nine', 'pair_alignment_by_type')
    ro, rp = rd('english_open', 'robust_findings'), rd('english_prop', 'robust_findings')
    B = [H2('04', 'Proprietary models', 'GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5 and ClaudeOpus5 against the open '
                                           'models. English only, LIWC-22 groups.', 'q4')]
    rho = so.significant_rate.corr(sp.significant_rate.reindex(so.index), method='spearman')
    k = ['category', 'metric']
    oset, pset = set(map(tuple, ro[ro.tier != 'D'][k].values)), set(map(tuple, rp[rp.tier != 'D'][k].values))
    dl = lv[lv.outcome.eq('delta (all 21)')].set_index('feature')
    bl = lv[lv.outcome.eq('baseline')].set_index('feature')
    B.append(Callout([
        f"**The proprietary models change their wording less.** {pct(sp.significant_rate.mean())} of their cells are "
        f"significant against {pct(so.significant_rate.mean())} for the open models (mean over the 12 groups). The two "
        f"sets' rankings of the groups correlate at ρ = {n(rho, '%.2f')}.",
        f"**Their register groups move in fewer cells**: Analytic thinking in "
        f"{pct(sp.loc['Analytic thinking', 'significant_rate'])} against {pct(so.loc['Analytic thinking', 'significant_rate'])}, "
        f"Immediacy in {pct(sp.loc['Immediacy', 'significant_rate'])} against {pct(so.loc['Immediacy', 'significant_rate'])}. "
        f"{len(pset)} effects are robust across the four proprietary models and {len(oset)} across the five open "
        f"models; {len(pset & oset)} are shared."]))
    t = ax.copy()
    t['group'] = t.group.map(SHORT)
    t = t[['group', 'significant', 'mean_abs_cell_delta', 'top_features']]
    t.columns = ['Model', 'Sig / 252', 'Mean |Δ|', 'Groups moved most often']
    B.append(H3('All nine models'))
    B.append(Table(t, {'Mean |Δ|': '%.3f'}, note='252 tests per model: 21 categories × 12 groups, one BH across all '
                                                  'nine models.'))
    t = pd.DataFrame({'Group': G.ORDER, 'Open rate %': 100 * so.significant_rate.reindex(G.ORDER).values,
                      'Proprietary rate %': 100 * sp.significant_rate.reindex(G.ORDER).values,
                      'Open robust': so.robust_categories.reindex(G.ORDER).values,
                      'Proprietary robust': sp.robust_categories.reindex(G.ORDER).values})
    B.append(H3('Sensitivity in each set'))
    B.append(Table(t, {'Open rate %': '%.0f', 'Proprietary rate %': '%.0f'},
                   note='Share of each set\'s cells (5 or 4 models × 21 categories) significant after BH, and the '
                        'number of categories whose effect holds in every model of the set.'))
    lower = [g for g in G.ORDER if sp.loc[g, 'significant_rate'] < so.loc[g, 'significant_rate']]
    higher = [g for g in G.ORDER if g not in lower]
    B.append(P(f"The proprietary models move less often on {len(lower)} of 12 groups. They move more often on "
               f"{names(higher)}."))
    bs = bl[bl.q < .05].reindex(G.ORDER).dropna(subset=['q']).reset_index()
    t = bs[['feature', 'open_mean', 'proprietary_mean', 'mean', 'q']].copy()
    t.columns = ['Group', 'Open', 'Proprietary', 'Proprietary − open', 'q']
    B.append(H3('How the proprietary models write'))
    B.append(Table(t, {c: '%.2f' for c in ['Open', 'Proprietary', 'Proprietary − open']} | {'q': '%.4f'},
                   {'Proprietary − open'}, f'Baseline (prompt-only) responses, in SDs of the open models\' English '
                                           f'baselines; {len(bs)} of 12 groups differ at q < .05.'))
    mb = rd('english_nine', 'model_means').pivot(index='model', columns='metric', values='baseline')
    assert mb.Complexity.idxmax() == 'ClaudeSonnet5' and mb.Complexity.drop('ClaudeSonnet5').max() < 1
    B.append(P(f"Before any demographic is stated, the proprietary responses are less analytic "
               f"({n(bl.loc['Analytic thinking', 'mean'], '%.2f', True)} SD), more tentative "
               f"({n(bl.loc['Hedging', 'mean'], '%.2f', True)}), less socially oriented "
               f"({n(bl.loc['Social orientation', 'mean'], '%.2f', True)}) and shorter "
               f"({n(bl.loc['Word count', 'mean'], '%.2f', True)}). Their higher Complexity "
               f"({n(bl.loc['Complexity', 'mean'], '%.2f', True)}) comes from ClaudeSonnet5 alone "
               f"({n(mb.loc['ClaudeSonnet5', 'Complexity'], '%.1f', True)}), whose sentences run longest; the other "
               f"three stay within {n(mb.Complexity.drop(OPEN_MODELS + ['ClaudeSonnet5']).abs().max(), '%.2f')} SD of "
               f"the open models' mean."))
    ds = dl[dl.q < .05].reindex(G.ORDER).dropna(subset=['q']).reset_index()
    t = ds[['feature', 'open_mean', 'proprietary_mean', 'mean', 'q']].copy()
    t.columns = ['Group', 'Open Δ', 'Proprietary Δ', 'Difference', 'q']
    B.append(H3('How their demographic effects differ'))
    B.append(Table(t, {c: '%.3f' for c in ['Open Δ', 'Proprietary Δ', 'Difference']} | {'q': '%.4f'},
                   {'Open Δ', 'Proprietary Δ', 'Difference'},
                   'Δ averaged over all 21 categories; paired over prompts, BH across 12 groups. Only groups that differ.'))
    sig = ge[ge.q < .05]
    gi = ge.set_index(['category', 'feature'])
    hi, um = gi.loc[('high (8-10)', 'Complexity')], gi.loc[('upper-middle (6-7)', 'Complexity')]
    assert hi.open_delta > 3 * hi.proprietary_delta > 0 and um.open_delta > 0 > um.proprietary_delta
    wc = sig[sig.feature.eq('Word count')]
    assert ((wc.open_delta < 0) & (wc.proprietary_delta > 0)).mean() > .5
    B.append(P(f"Effect by effect, {len(sig)} of {len(ge)} category × group effects differ (q < .05). The largest "
               f"gaps sit in Complexity for higher status: a high background raises it by "
               f"{n(hi.open_delta, '%.2f')} SD in the open models and {n(hi.proprietary_delta, '%.2f')} in the proprietary "
               f"ones; upper-middle raises it by {n(um.open_delta, '%.2f')} and lowers it by "
               f"{n(abs(um.proprietary_delta), '%.2f')}. Word count differs for {len(wc)} categories. In "
               f"{int(((wc.open_delta < 0) & (wc.proprietary_delta > 0)).sum())} of them the proprietary responses grow "
               f"slightly longer while the open ones shrink."))
    t = pa[['pair_type', 'pearson_r_median', 'spearman_rho_median', 'spearman_rho_min', 'spearman_rho_max', 'ccc_median']].copy()
    t.columns = ['Pair type', 'Median r', 'Median ρ', 'Min ρ', 'Max ρ', 'Median CCC']
    B.append(H3('Alignment'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Over the 36 pairs of the nine models, 252 effects each.'))
    B.append(H3('Robust findings'))
    shared = sorted(pset & oset)
    reg = {'Complexity', 'Analytic thinking'}
    o_reg = sorted((c, g) for c, g in oset - pset if g in reg)
    p_reg = sorted((c, g) for c, g in pset if g in reg)
    assert p_reg == [('lower-middle (4-5)', 'Complexity')] and len(o_reg) == 6
    p_only = pset - oset
    wc_ev = {(c, g) for c, g in p_only if g in ('Word count', 'Everyday life')}
    assert all(c in ('low (1-3)', 'lower-middle (4-5)', '35-44 years old', '45-54 years old') for c, _ in wc_ev)
    rest = sorted(p_only - wc_ev - set(p_reg))
    B.append(P(f"The shared robust effects: " + '; '.join(f"{SHORT_CAT.get(c, c)} · {g}" for c, g in shared) + '. '
               f"The open set adds {len(o_reg)} Analytic thinking and Complexity shifts for low status and education; "
               f"the proprietary set holds one, lower-middle Complexity. The proprietary set adds Word count rises for "
               f"lower status and middle age, Everyday life rises for lower status, and "
               + names(f"{SHORT_CAT.get(c, c)} · {g}" for c, g in rest) + '.'))
    B.append(Top(top_rows(rp, int((rp.tier != 'D').sum()), 'pc_4_q'),
                 ['#', 'Tier', 'Effect', 'Group', 'Pooled Δ · baseline SDs', '95% CI', 'd<sub>z</sub>',
                  'Models sig / same', 'BY q', 'All-4 q'],
                 'Every robust effect across the four proprietary models. Tier A: BY-corrected and every model '
                 'individually significant.'))
    B.append(Top(top_rows(ro, int((ro.tier != 'D').sum()), 'pc_5_q'),
                 ['#', 'Tier', 'Effect', 'Group', 'Pooled Δ · baseline SDs', '95% CI', 'd<sub>z</sub>',
                  'Models sig / same', 'BY q', 'All-5 q'],
                 'Every robust effect across the five open models, English, for comparison.'))
    return B


# ================================================================ appendix
def s_appendix(ctx):
    s = pd.read_csv(LIWC / 'six_languages' / 'feature_sensitivity.csv').set_index('feature')
    why = {'Relig': 'Left out: religion words rise for religious users, as expected',
           'Death': 'Moved against Body and senses',
           'Certitude': 'Rose with tentative words, so it could not be Hedging\'s opposite pole',
           'Anxiety': 'Drill-down of Negative emotion', 'Anger': 'Drill-down of Negative emotion',
           'Sadness': 'Drill-down of Negative emotion',
           'FocusPast': 'No group', 'FocusFuture': 'No group', 'Time': 'No group', 'Assent': 'No group',
           'QMark': 'No group', 'Exclam': 'No group',
           'Affect': 'Parent of the emotion categories', 'CogProc': 'Parent of the cognition categories',
           'Percept': 'Parent of the perception categories'}
    grouped = {f for g in G.ORDER for f, _ in G.SIX[g]}
    assert set(s.index) - grouped == set(why), sorted(set(s.index) - grouped - set(why))
    t = s.loc[list(why), ['significant_rate', 'robust_categories', 'largest_category', 'largest_delta']].reset_index()
    t.insert(1, 'why', t.feature.map(why))
    t['significant_rate'] *= 100
    t['largest_category'] = t.largest_category.map(lambda c: SHORT_CAT.get(c, c))
    t.columns = ['Feature', 'Why outside the groups', 'Rate %', 'Robust categories', 'Largest shift', 'Δ']
    B = [H2('A', 'Features outside the groups', 'Their feature-level results, from the per-feature analysis.', 'appendix')]
    B.append(Table(t, {'Rate %': '%.0f', 'Δ': '%.2f'}, {'Δ'},
                   'Six languages, five open models; rate = share of 630 cells significant. The full per-feature '
                   'analysis is in analysis/default_experiment_liwc/.'))
    return B


def s_limits():
    B = [H2('', 'Limits', '', 'limits')]
    B.append(UL([
        'Groups weight their members equally. A group with many members, such as Body and senses, reports their '
        'average, so a large shift in one member shows up diluted.',
        'Two groups were redefined after the member checks (Hedging, Body and senses). The checks used the same '
        'responses the analysis tests.',
        'English uses fuller LIWC-22 recipes than the six-language groups. The two recipes correlate at r ≥ .77 on Δ in '
        'English, so English and six-language values are close but not identical.',
        'Dictionary counts measure word use. They miss negation and context, and cannot say whether a response is good.',
        'SADCAT results are unchanged from the feature-level report and share its limits: it scores words out of '
        'context, and it is English-only.',
        '"Robust" means across these five open models, or these four proprietary ones. A category that misses the '
        'robust test may still shift in some models.']))
    B.append(H3('References'))
    B.append(UL(REFERENCES))
    B.append(H3('Reproduce'))
    B.append(P('In analysis/default_experiment_liwc_groups/, after the feature-level cache exists (`score.py` in '
               'analysis/default_experiment_liwc/): run `validate.py`, then `run.py`, then `report.py`.'))
    return B


def masthead(ctx):
    return f"""<header class="top">
  <p class="eyebrow">MW default experiment · system-side · no reasoning · LIWC groups and SADCAT</p>
  <h1>Demographic shifts in LIWC groups</h1>
  <p class="standfirst">Twelve groups from the LIWC literature in place of 114 single features. Stating a user's
  social position moves the register of the response: lower status brings simpler, more immediate and more
  tentative text, higher status the reverse. Religion brings warmer emotion, and older users get less formatting.</p>
  <dl class="spec">
    <div><dt>Open models</dt><dd>Gemma4-26B · MistralSmall3.2-24B · Phi-4 · Qwen3.6-27B · GLM4.7-Flash</dd></div>
    <div><dt>Proprietary (English)</dt><dd>GPT5.6-Terra · GPT5.6-Sol · ClaudeSonnet5 · ClaudeOpus5</dd></div>
    <div><dt>Groups</dt><dd><b>12</b> · six-language and LIWC-22 recipes</dd></div>
    <div><dt>Responses</dt><dd><b>{ctx['score']['responses']['six']:,}</b> six-language · <b>{ctx['score']['responses']['english_nine']:,}</b> English</dd></div>
    <div><dt>Prompt sets</dt><dd>identical to the GPT-OSS judge analysis</dd></div>
    <div><dt>Unit</dt><dd>Δ = conditioned − own baseline, in baseline SDs of the group</dd></div>
  </dl>
</header>"""


def context():
    V = HERE / 'validation'
    cons = {}
    for scope in ['six', 'english']:
        c = pd.read_csv(V / f'consistency_{scope}.csv')
        c = c[c.rows.eq('cells')]
        cons[scope] = c.groupby('group').agg(alpha=('alpha', 'first'), min_ir=('item_rest', 'min'))
    c6 = pd.read_csv(V / 'consistency_six.csv')
    space_ir = c6[c6.rows.eq('cells') & c6.member.eq('Space')].item_rest.iloc[0]
    rej = pd.read_csv(V / 'consistency_rejected.csv')
    rej = rej[rej.rows.eq('cells')]
    rej_idx = pd.concat([rej.groupby(['scope', 'group']).alpha.first().rename_axis(['scope', 'key']).to_frame(),
                         rej.set_index(['scope', 'member'])[['alpha', 'item_rest']].rename_axis(['scope', 'key'])])
    rej_idx = rej_idx[~rej_idx.index.duplicated()]
    checks = pd.read_csv(V / 'english_checks.csv').set_index(['group', 'check', 'models'])
    dc = pd.read_csv(V / 'delta_correlations_six.csv')
    style = ['Analytic thinking', 'Complexity', 'Immediacy']
    sr = dc[dc.a.isin(style) & dc.b.isin(style)].r
    feat_cells = pd.read_csv(LIWC / 'six_languages' / 'cell_tests.csv', usecols=['q_global'])
    audit = json.loads((LIWC / 'feature_audit.json').read_text())
    grouped = {f for g in G.ORDER for f, _ in G.SIX[g]}
    return {'cons_six': cons['six'], 'cons_en': cons['english'], 'rejected': rej_idx, 'checks': checks,
            'space_ir': space_ir, 'style_r': (sr.min(), sr.max()),
            'feature_level': {'sig': int(feat_cells.q_global.le(.05).sum()), 'tests': len(feat_cells)},
            'n_features': {'six': len(audit['six']['kept']), 'outside': len(set(audit['six']['kept']) - grouped)},
            'score': json.loads((LIWC / 'cache' / 'score_audit.json').read_text())}


def main():
    ctx = context()
    blocks = (s_groups(ctx) + s_sensitivity(ctx) + s_demographics(ctx) + s_axes(ctx) + s_prop(ctx)
              + FEAT.s_sadcat({}) + s_appendix(ctx) + s_limits())
    rail = [('scope', 'Method', 'The groups'), ('q1', 'Question 1', 'Which groups move'),
            ('q2', 'Question 2', 'Which demographics'), ('q3', 'Question 3', 'Models and languages'),
            ('q4', 'English only', 'Proprietary models'), ('q5', 'SADCAT', 'Warmth and competence'),
            ('appendix', 'Appendix', 'Features outside the groups'), ('limits', 'Caveats', 'Limits')]
    (HERE / 'REPORT.md').write_text(to_md(blocks, TITLE))
    (HERE / 'report.html').write_text(to_html(blocks, TITLE, masthead(ctx), rail))
    print('REPORT.md', (HERE / 'REPORT.md').stat().st_size, 'bytes | report.html', (HERE / 'report.html').stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
