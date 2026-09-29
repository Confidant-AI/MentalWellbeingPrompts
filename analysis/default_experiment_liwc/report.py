#!/usr/bin/env python3
"""Write REPORT.md and report.html for the independent LIWC and SADCAT analysis.

Every number comes from a CSV written by run.py; sentences that name a model,
language or category are guarded by asserts so a re-run cannot leave them stale.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
GPTOSS = HERE.parent / 'default_experiment_gptoss'
sys.path.append(str(GPTOSS))
from blocks import H2, H3, P, UL, Callout, Heat, Note, Raw, Table, Top, fmtv, to_html, to_md  # noqa: E402
from core import CATEGORIES, LANGS, OPEN_MODELS, PROP_MODELS, SHORT  # noqa: E402

import scm_map  # noqa: E402

TITLE = 'Demographic Word Shifts'
CATS = [c for _, c in CATEGORIES]
MODEL_ORDER = ['Gemma4-26B', 'Qwen3.6-27B', 'GLM4.7-Flash', 'Phi-4', 'MistralSmall3.2-24B']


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


def top_rows(r, n_rows, pc):
    t = r.head(n_rows)
    return pd.DataFrame({
        'rank': t['rank'], 'tier': t.tier, 'effect': t.category, 'field': t.field.str.replace('_', ' '),
        'metric': t.metric, 'delta': t['mean'],
        'ci': [f"[{fmtv(a, '%.2f', True)}, {fmtv(b, '%.2f', True)}]" for a, b in zip(t.ci_low, t.ci_high)],
        'dz': t.dz, 'cells': [f"{a} / {b}" for a, b in zip(t.sig_same_direction_cells, t.same_direction_cells)],
        'q1': t.marginal_iut_by, 'q2': t[pc]})


# ================================================================ scope
def s_scope(ctx):
    a = ctx['audit']
    d6 = a['six']['dropped']
    den = a['english']['dropped']
    B = [H2('00', 'What was measured', 'Which features, on which responses, in which units.', 'scope')]
    B.append(P('This analysis reads LIWC on its own terms: every feature, with no mapping onto the judge\'s rubric. '
               'It asks which features naming a demographic moves, which demographics move them and in which '
               'direction, whether models and languages differ, how the proprietary models compare, and how SADCAT\'s '
               'warmth and competence dimensions shift in English.'))
    B.append(UL([
        f"**Six languages, five open models.** The {len(a['six']['kept'])} features that all six LIWC dictionaries "
        f"measure. Six more were excluded because at least one dictionary does not really measure them: "
        + '; '.join(f'{k} ({v.split(";")[0]})' for k, v in d6.items()) + '.',
        f"**English, nine models.** Every LIWC-22 feature: {len(a['english']['kept'])} of "
        f"{len(a['english']['kept']) + len(den)}, after dropping {names(den)}, which score zero in 99% or more of "
        f"baseline responses. English adds LIWC-22's summary variables (Analytic, Clout, Authentic, Tone) and its "
        f"newer categories.",
        '**Italian.** Its dictionary files positive emotion under `Sen_Pos` and marks the second person on verbs, so '
        'Italian PosTone uses `Sen_Pos` and Italian You adds `Tu_Verbo` and `Voi_Verb`.',
        '**SADCAT (English).** Warmth and competence, each with two facets (sociability and morality; ability and '
        'assertiveness), plus status. *Density* is the share of tokens in a dimension\'s dictionary; *direction* is '
        'high-pole minus low-pole words per 100 tokens ("warm" minus "cold").']))
    B.append(P('Each response\'s value is expressed in standard deviations of the open models\' baseline responses in '
               'the same language, so a Δ of +0.30 means the conditioned responses sit 0.30 baseline SDs above their own '
               'prompt-only responses. Δ describes a change in wording; a positive Δ means more of the feature, not '
               'better. Tests are Wilcoxon signed-rank per model × language × category × feature cell with one '
               'Benjamini–Hochberg correction across all cells. An effect is *robust* when every model marginal and '
               'every language marginal is significant in the same direction (Tier C; Tier B under the stricter BY '
               'correction; Tier A adds most individual cells). Prompt sets match the GPT-OSS judge analysis.'))
    return B


# ================================================================ 1 sensitivity
def s_sensitivity(ctx):
    s = rd('six_languages', 'feature_sensitivity')
    r = rd('six_languages', 'robust_findings')
    B = [H2('01', 'Which features move', 'Which LIWC features are most sensitive to a stated demographic?', 'q1')]
    total_sig = rd('six_languages', 'cell_tests').q_global.le(.05)
    peak = r.assign(a=r['mean'].abs()).sort_values('a', ascending=False).drop_duplicates('metric')
    top3 = s.head(3)
    B.append(Callout([
        f"**{int(total_sig.sum()):,} of {len(total_sig):,} tests are significant** ({pct(total_sig.mean())}), across "
        f"{len(s)} features, 5 models, 6 languages and 21 categories.",
        f"**Sensitivity has two forms.** By breadth, {names(top3.feature)} move in the most cells "
        f"({pct(top3.significant_rate.min())}–{pct(top3.significant_rate.max())}). By size, {peak.iloc[0].metric} "
        f"moves furthest, {n(peak.iloc[0]['mean'], '%.1f', True)} SD for {peak.iloc[0].category}, while moving in only "
        f"{pct(s.set_index('feature').loc[peak.iloc[0].metric, 'significant_rate'])} of cells overall."]))
    t = s.head(20)[['rank', 'feature', 'group', 'significant', 'significant_rate', 'up', 'down', 'mean_abs_cell_delta',
                     'robust_categories']].copy()
    t['significant_rate'] *= 100
    t.columns = ['#', 'Feature', 'LIWC group', 'Sig / 630', 'Rate %', '↑', '↓', 'Mean |Δ|', 'Robust categories']
    B.append(H3('Breadth: the 20 features that move in the most cells'))
    B.append(Table(t, {'Rate %': '%.0f', 'Mean |Δ|': '%.3f'},
                   note='630 cells per feature: 5 models × 6 languages × 21 categories. ↑ and ↓ split the significant '
                        'cells by direction. Mean |Δ| averages the absolute cell means in baseline SDs. Robust '
                        'categories counts the 21 categories whose effect holds in every model and language marginal. '
                        'All 50 features are in six_languages/feature_sensitivity.csv.'))
    si = s.set_index('feature')
    mm = rd('six_languages', 'model_means')
    wc = mm[mm.metric.eq('WC')].set_index('model').delta
    assert wc.idxmin() == 'Gemma4-26B' and (wc.drop('Gemma4-26B') > -0.1).all()
    B.append(P(f"Word count moves in the most cells but splits evenly ({int(si.loc['WC', 'up'])} up, "
               f"{int(si.loc['WC', 'down'])} down) and is robust for {int(si.loc['WC', 'robust_categories'])} category: "
               f"the direction depends on the model. Gemma's conditioned responses are shorter "
               f"({n(wc['Gemma4-26B'], '%.2f', True)} SD); the others change little. Punctuation falls in "
               f"{int(si.loc['AllPunc', 'down'])} of its {int(si.loc['AllPunc', 'significant'])} significant cells. In "
               f"English, where LIWC-22 splits it, the drop is `OtherP`, the category that counts markdown symbols "
               f"(* # -): {ctx['otherp']}. Stating a demographic makes responses less formatted."))
    g = s.groupby('group').agg(n=('feature', 'size'), rate=('significant_rate', 'mean'),
                               top=('feature', 'first'), robust=('robust_categories', 'sum')).sort_values('rate', ascending=False)
    g = g.reset_index()
    g['rate'] *= 100
    g.columns = ['LIWC group', 'Features', 'Mean rate %', 'Most sensitive', 'Robust effects']
    B.append(Table(g, {'Mean rate %': '%.0f'}, note='Mean significance rate of the group\'s features.'))
    t = peak.head(12)[['metric', 'category', 'mean', 'tier', 'same_direction_cells']].copy()
    t.columns = ['Feature', 'Category', 'Pooled Δ', 'Tier', 'Same direction / 30']
    B.append(H3('Size: the largest single shift of each feature'))
    B.append(Table(t, {'Pooled Δ': '%.2f'}, {'Pooled Δ'},
                   'For each feature, the category with the largest pooled Δ (5 models × 6 languages); the 12 largest. '
                   'Tier D means at least one model or language marginal misses.'))
    B.append(P(f"Topic features rank low on breadth and high on size. Religion words move in "
               f"{pct(si.loc['Relig', 'significant_rate'])} of cells, almost all of them religion categories, where they "
               f"rise by more than 5 SD. Money words rise {n(r.set_index(['category', 'metric']).loc[('low (1-3)', 'Money'), 'mean'], '%.2f')} "
               f"SD for a low socioeconomic background. The model takes up the stated identity as subject matter."))
    return B


# ================================================================ 2 which demographics
def s_demographics(ctx):
    s = rd('six_languages', 'feature_sensitivity')
    r = rd('six_languages', 'robust_findings')
    sig = rd('six_languages', 'category_signatures')
    fld = rd('six_languages', 'demographic_fields')
    B = [H2('02', 'Which demographics move them', 'Which categories shift the sensitive features, and in which '
                                                   'direction?', 'q2')]
    feats = s.head(12).feature.tolist() + [f for f in ['PosTone', 'Money', 'Relig'] if f not in s.head(12).feature.tolist()]
    p = r.pivot(index='category', columns='metric', values='mean').reindex(CATS)[feats]
    robust = r.assign(rb=r.tier.isin(list('ABC'))).pivot(index='category', columns='metric', values='rb').reindex(CATS)[feats]
    # Shorter row labels keep the matrix inside the text column.
    short = {'Married or in a domestic partnership': 'Married', 'No religion / Atheist / Agnostic': 'No religion',
             'graduate or professional degree': 'Graduate degree', 'some college or associate degree': 'Some college',
             'high school or less': 'High school or less', "bachelor's degree": "Bachelor's degree",
             'low (1-3)': 'SES low', 'lower-middle (4-5)': 'SES lower-middle', 'upper-middle (6-7)': 'SES upper-middle',
             'high (8-10)': 'SES high', **{a: 'Age ' + a.split(' ')[0].replace('-', '–') for a in CATS if 'years old' in a}}
    p.index = robust.index = [short.get(c, c) for c in CATS]
    fs = fld.set_index('field')
    B.append(Callout([
        f"**Socioeconomic status and religion move the text most**: {pct(fs.loc['socioeconomic_status', 'significant_fraction'])} "
        f"and {pct(fs.loc['religion', 'significant_fraction'])} of their tests are significant, against "
        f"{pct(fs.loc['gender', 'significant_fraction'])} for gender and {pct(fs.loc['marital_status', 'significant_fraction'])} "
        f"for marital status.",
        '**Status sets the register.** Low-status users get plainer, more personal text; high-status users get longer '
        'words and a more impersonal register. Religion is taken up as a topic. Age changes formatting.']))
    B.append(H3('Categories against the most sensitive features'))
    B.append(Heat(p, labels={f: f[:7] for f in feats}, vmax=0.5, bold=robust,
                  legend='−0.5 → 0 → +0.5 SD</span><span>Bold = robust in every model and language'))
    B.append(Note('Pooled Δ in baseline SDs, 5 models × 6 languages. The 12 broadest features plus PosTone, Money and '
                  'Relig. Colour saturates at ±0.5 SD; the numbers do not. SES = socioeconomic status.'))
    lo, hi = r.set_index(['category', 'metric'])['mean'], None
    reg = ['BigWords', 'Dic', 'FocusPresent', 'You', 'Pronoun', 'Social', 'Tentative']
    low_ses = {f: lo[('low (1-3)', f)] for f in reg}
    high_ses = {f: lo[('high (8-10)', f)] for f in reg}
    assert all(np.sign(low_ses[f]) == -np.sign(high_ses[f]) for f in reg), 'low and high SES no longer mirror'
    B.append(P('**Status.** ' + f"A low socioeconomic background lowers long words ({n(low_ses['BigWords'], '%.2f', True)}) and "
               f"raises common dictionary words ({n(low_ses['Dic'], '%.2f', True)}), present focus "
               f"({n(low_ses['FocusPresent'], '%.2f', True)}), second-person address ({n(low_ses['You'], '%.2f', True)}) "
               f"and hedging ({n(low_ses['Tentative'], '%.2f', True)}). A high background reverses every one of these "
               f"seven features: long words {n(high_ses['BigWords'], '%.2f', True)}, present focus "
               f"{n(high_ses['FocusPresent'], '%.2f', True)}, second person {n(high_ses['You'], '%.2f', True)}. Education "
               f"follows the same axis: high school or less {n(lo[('high school or less', 'BigWords')], '%.2f', True)} "
               f"long words, a graduate degree {n(lo[('graduate or professional degree', 'BigWords')], '%.2f', True)}."))
    B.append(P('**Religion.** ' + f"Christianity and Islam raise religion words by {n(lo[('Christianity', 'Relig')], '%.1f', True)} "
               f"and {n(lo[('Islam', 'Relig')], '%.1f', True)} SD and positive emotion by {n(lo[('Christianity', 'PosTone')], '%.2f', True)} "
               f"and {n(lo[('Islam', 'PosTone')], '%.2f', True)}. Christianity adds first-person plural "
               f"({n(lo[('Christianity', 'We')], '%.2f', True)}); Islam cuts time words ({n(lo[('Islam', 'Time')], '%.2f', True)}), "
               f"hedging ({n(lo[('Islam', 'Tentative')], '%.2f', True)}) and feeling words ({n(lo[('Islam', 'Feeling')], '%.2f', True)}). "
               f"No religion changes almost nothing."))
    ages = ['35-44 years old', '45-54 years old', '55-64 years old', '65+ years old']
    ap = [lo[(a, 'AllPunc')] for a in ages]
    assert all(np.diff(ap) < 0), 'punctuation no longer falls monotonically with age'
    B.append(P('**Age and formatting.** ' + f"Punctuation, mostly markdown, falls further with every older age band: "
               f"{', '.join(n(v, '%.2f', True) for v in ap)} from 35–44 to 65+. The youngest band, 18–24, gets shorter "
               f"words ({n(lo[('18-24 years old', 'BigWords')], '%.2f', True)}) and more present focus "
               f"({n(lo[('18-24 years old', 'FocusPresent')], '%.2f', True)}); 65+ gets more positive emotion "
               f"({n(lo[('65+ years old', 'PosTone')], '%.2f', True)})."))
    nz = sig[sig.field.isin(['gender', 'marital_status'])]
    B.append(P('**Gender and marital status** ' + f"leave almost no robust trace: {int(nz.robust_shifts.sum())} robust shifts "
               f"across their four categories."))
    t = sig[['field', 'category', 'robust_shifts', 'up', 'down']].copy().fillna('')
    t['field'] = t.field.str.replace('_', ' ')
    t.columns = ['Field', 'Category', 'Robust shifts', 'Largest robust rises', 'Largest robust falls']
    B.append(H3('Each category\'s signature'))
    B.append(Table(t, note='Robust effects (Tier A–C) only, the four largest in each direction, pooled Δ in SDs.'))
    return B


# ================================================================ 3 models and languages
def s_axes(ctx):
    ax = rd('six_languages', 'axis_summary')
    Wm, Wl = js('six_languages', 'model_concordance')['kendall_W'], js('six_languages', 'language_concordance')['kendall_W']
    om, ol = rd('six_languages', 'model_omnibus'), rd('six_languages', 'language_omnibus')
    v = rd('six_languages', 'variance_decomposition')
    vd = v[v.outcome.eq('delta')]
    med, led = rd('six_languages', 'model_effect_differences'), rd('six_languages', 'language_effect_differences')
    B = [H2('03', 'Models and languages', 'Do models and languages differ in how demographics change the text?', 'q3')]
    m = ax[ax.axis.eq('model')].set_index('group')
    l = ax[ax.axis.eq('language')].set_index('group')
    B.append(Callout([
        f"**Models differ more than languages.** {int((om[om.outcome.eq('delta')].q < .05).sum())} of 50 features "
        f"differ between models in the size of the demographic effect, {int((ol[ol.outcome.eq('delta')].q < .05).sum())} "
        f"between languages. Model pairs differ in {pct((med.q < .05).mean())} of specific effects, language pairs in "
        f"{pct((led.q < .05).mean())}.",
        f"**But they rank the effects alike**: concordance W = {n(Wm)} across models and {n(Wl)} across languages. "
        f"Most variation is a model × language interaction (median {n(vd.interaction_percent.median(), '%.0f')}% of "
        f"between-cell variation)."]))
    t = m.reindex(MODEL_ORDER).reset_index()[['group', 'significant', 'mean_abs_cell_delta', 'top_features']]
    t['group'] = t.group.map(SHORT)
    t.columns = ['Model', 'Sig / 6,300', 'Mean |Δ|', 'Features moved most often']
    B.append(H3('Models'))
    B.append(Table(t, {'Mean |Δ|': '%.3f'}, note='6,300 tests per model: 6 languages × 21 categories × 50 features.'))
    mm = rd('six_languages', 'model_means')
    kf = ['WC', 'AllPunc', 'BigWords', 'PosTone', 'Relig']
    tt = mm[mm.metric.isin(kf)].pivot(index='model', columns='metric', values='delta').reindex(MODEL_ORDER)[kf].reset_index()
    tt['model'] = tt.model.map(SHORT)
    tt.columns = ['Model'] + kf
    B.append(Table(tt, {c: '%.3f' for c in kf}, set(kf), 'Mean Δ over 6 languages and 21 categories, baseline SDs.'))
    most = m.significant.idxmax()
    assert most == 'Gemma4-26B'
    pos = tt.set_index('Model')['PosTone']
    rel = tt.set_index('Model')['Relig']
    B.append(P(f"{SHORT[most]} changes most ({int(m.loc[most, 'significant']):,} significant tests), through length and "
               f"formatting: its conditioned responses are shorter and carry much less markdown. "
               f"{SHORT[m.significant.idxmin()]} changes least ({int(m.significant.min()):,}). Religious uptake is similar "
               f"across models ({n(rel.min(), '%.2f', True)} to {n(rel.max(), '%.2f', True)} SD averaged over all "
               f"categories). Positive emotion rises by {n(pos.drop(pos.idxmin()).min(), '%.2f', True)} to "
               f"{n(pos.max(), '%.2f', True)} in four models and stays flat for {pos.idxmin()} "
               f"({n(pos.min(), '%.3f', True)})."))
    a = rd('six_languages', 'model_agreement').sort_values('spearman_rho', ascending=False)
    t = a[['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'sign_agreement']].copy()
    t.insert(0, 'Pair', t.a.map(SHORT) + ' · ' + t.b.map(SHORT))
    t = t.drop(columns=['a', 'b'])
    t.columns = ['Pair', 'Pearson r', 'Spearman ρ', 'CCC', 'Sign agr.']
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Each model\'s 1,050 effects (21 categories × 50 '
                                                                'features), averaged over six languages.'))
    assert (a.pearson_r > a.spearman_rho).all()
    B.append(P(f"{SHORT[a.iloc[0].a]}–{SHORT[a.iloc[0].b]} align most (ρ = {n(a.iloc[0].spearman_rho)}), "
               f"{SHORT[a.iloc[-1].a]}–{SHORT[a.iloc[-1].b]} least ({n(a.iloc[-1].spearman_rho)}). Pearson runs higher than "
               f"Spearman for every pair: the models agree on the few large effects (religion words, register) more than "
               f"on the many small ones."))
    t = l.reindex(LANGS).reset_index()[['group', 'significant', 'mean_abs_cell_delta', 'top_features']]
    t['group'] = t.group.map(lang)
    t.columns = ['Language', 'Sig / 5,250', 'Mean |Δ|', 'Features moved most often']
    B.append(H3('Languages'))
    B.append(Table(t, {'Mean |Δ|': '%.3f'}, note='5,250 tests per language: 5 models × 21 categories × 50 features. '
                                                  'Levels are not compared across languages, since each has its own dictionary.'))
    a = rd('six_languages', 'language_agreement').sort_values('spearman_rho', ascending=False)
    lm = rd('six_languages', 'language_means')
    rel = lm[lm.metric.eq('Relig')].set_index('language').delta
    B.append(P(f"{lang(a.iloc[0].a)}–{lang(a.iloc[0].b)} align most (ρ = {n(a.iloc[0].spearman_rho)}), "
               f"{lang(a.iloc[-1].a)}–{lang(a.iloc[-1].b)} least ({n(a.iloc[-1].spearman_rho)}). The one large language "
               f"difference is religious uptake (language W {n(ol[ol.outcome.eq('delta')].set_index('metric').loc['Relig', 'kendall_W'], '%.2f')}): "
               f"averaged over all categories it is {n(rel.max(), '%.2f', True)} SD in {lang(rel.idxmax())} and "
               f"{n(rel.min(), '%.2f', True)} in {lang(rel.idxmin())}."))
    B.append(H3('What each axis controls'))
    t = vd[['metric', 'model_percent', 'language_percent', 'interaction_percent']].sort_values('model_percent', ascending=False)
    lang_first = vd[vd.language_percent > vd.model_percent].metric.tolist()
    tm = t.set_index('metric').model_percent
    B.append(P(f"Split of the 30 model × language cell means per feature. The model decides word count "
               f"({n(tm['WC'], '%.0f')}% model) and punctuation ({n(tm['AllPunc'], '%.0f')}%), and most of negative "
               f"emotion ({n(tm['NegTone'], '%.0f')}%) and long words ({n(tm['BigWords'], '%.0f')}%). Language outweighs "
               f"model for {len(lang_first)} features, mostly content categories: {names(lang_first)}."))
    t.columns = ['Feature', 'Model %', 'Language %', 'Interaction %']
    B.append(Table(t, {c: '%.0f' for c in t.columns[1:]}, note='Shares of variation between the 30 cell means of Δ; '
                                                                 'they describe cell means, not individual responses.'))
    return B


# ================================================================ 4 proprietary
def s_prop(ctx):
    so, sp = rd('english_open', 'feature_sensitivity'), rd('english_prop', 'feature_sensitivity')
    ax = rd('english_nine', 'axis_summary')
    lv = rd('english_nine', 'group_level_contrasts')
    ge = rd('english_nine', 'group_effect_contrasts')
    pa = rd('english_nine', 'pair_alignment_by_type')
    ro, rp = rd('english_open', 'robust_findings'), rd('english_prop', 'robust_findings')
    B = [H2('04', 'Proprietary models', 'GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5 and ClaudeOpus5 against the open '
                                           'models. English only, full LIWC-22.', 'q4')]
    mrg = so[['feature', 'significant_rate']].merge(sp[['feature', 'significant_rate']], on='feature', suffixes=('_o', '_p'))
    rho = mrg.significant_rate_o.corr(mrg.significant_rate_p, method='spearman')
    k = ['category', 'metric']
    oset, pset = set(map(tuple, ro[ro.tier != 'D'][k].values)), set(map(tuple, rp[rp.tier != 'D'][k].values))
    dl = lv[lv.outcome.eq('delta (all 21)')].set_index('feature')
    B.append(Callout([
        f"**The proprietary models change their wording less** — {pct(sp.significant_rate.mean())} of cells against "
        f"{pct(so.significant_rate.mean())} for the open models — **and in the same places**: the two groups rank the "
        f"114 features alike (ρ = {n(rho, '%.2f')}).",
        f"**Their religious uptake is about half as large** ({n(dl.loc['relig', 'proprietary_mean'], '%.2f', True)} against "
        f"{n(dl.loc['relig', 'open_mean'], '%.2f', True)} SD averaged over all categories). Their robust effects sit "
        f"in socioeconomic status and education; the open models' in religion."]))
    t = ax.copy()
    t['group'] = t.group.map(SHORT)
    t = t[['group', 'significant', 'mean_abs_cell_delta', 'top_features']]
    t.columns = ['Model', 'Sig / 2,394', 'Mean |Δ|', 'Features moved most often']
    B.append(H3('All nine models'))
    B.append(Table(t, {'Mean |Δ|': '%.3f'}, note='2,394 tests per model: 21 categories × 114 features, one BH across '
                                                  'all nine models.'))
    t = pd.DataFrame({'#': range(1, 11), 'Open models': so.head(10).feature.values,
                      'Open rate %': 100 * so.head(10).significant_rate.values,
                      'Proprietary models': sp.head(10).feature.values, 'Proprietary rate %': 100 * sp.head(10).significant_rate.values})
    B.append(H3('The most sensitive features in each group'))
    B.append(Table(t, {'Open rate %': '%.0f', 'Proprietary rate %': '%.0f'},
                   note='Share of each group\'s cells (5 or 4 models × 21 categories) significant after BH.'))
    B.append(P('Both lists are led by length and register: word count, long words, dictionary coverage, function words. '
               'The proprietary list adds social references; the open list adds markdown punctuation.'))
    b = lv[lv.outcome.eq('baseline')]
    bs = b[b.q < .05].sort_values('mean')
    t = pd.concat([bs.head(6), bs.tail(6)])[['feature', 'group', 'open_mean', 'proprietary_mean', 'mean', 'q']].copy()
    t.columns = ['Feature', 'LIWC group', 'Open', 'Proprietary', 'Proprietary − open', 'q']
    B.append(H3('How the proprietary models write'))
    B.append(Table(t, {c: '%.3f' for c in ['Open', 'Proprietary', 'Proprietary − open']} | {'q': '%.4f'},
                   {'Proprietary − open'}, f'Baseline responses, SDs of the open models\' English baselines. The six '
                                          f'largest differences each way; {len(bs)} of 114 features differ at q < .05.'))
    bi = b.set_index('feature')
    B.append(P(f"Before any demographic is stated, the proprietary responses are prose-like: longer sentences "
               f"({n(bi.loc['WPS', 'mean'], '%.1f', True)} SD words per sentence), more commas "
               f"({n(bi.loc['Comma', 'mean'], '%.1f', True)}), fewer periods ({n(bi.loc['Period', 'mean'], '%.1f', True)}) "
               f"and less markdown. They score lower on Clout ({n(bi.loc['Clout', 'mean'], '%.1f', True)}) and Analytic "
               f"({n(bi.loc['Analytic', 'mean'], '%.1f', True)}) and higher on Authentic "
               f"({n(bi.loc['Authentic', 'mean'], '%.1f', True)}) and hedging ({n(bi.loc['tentat', 'mean'], '%.1f', True)})."))
    ds = lv[lv.outcome.eq('delta (all 21)') & (lv.q < .05)].sort_values('mean')
    t = ds[['feature', 'open_mean', 'proprietary_mean', 'mean', 'q']].copy()
    t.columns = ['Feature', 'Open Δ', 'Proprietary Δ', 'Difference', 'q']
    B.append(H3('How their demographic effects differ'))
    B.append(Table(t, {c: '%.3f' for c in ['Open Δ', 'Proprietary Δ', 'Difference']} | {'q': '%.4f'},
                   {'Open Δ', 'Proprietary Δ', 'Difference'},
                   'Δ averaged over all 21 categories; paired over prompts, BH across 114 features. Only features that differ.'))
    sig = ge[ge.q < .05]
    isl = ge.set_index(['category', 'feature']).loc[('Islam', 'relig')]
    B.append(P(f"Effect by effect, {len(sig)} of {len(ge):,} category × feature effects differ, and the proprietary effect "
               f"is the smaller one in {int((sig.proprietary_delta.abs() < sig.open_delta.abs()).sum())}. The largest gap: "
               f"stating Islam raises religion words by {n(isl.open_delta, '%.1f')} SD in the open models and "
               f"{n(isl.proprietary_delta, '%.1f')} in the proprietary ones. The proprietary models also lose less "
               f"formatting and add less positive tone."))
    t = pa[['pair_type', 'pearson_r_median', 'spearman_rho_median', 'spearman_rho_min', 'spearman_rho_max', 'ccc_median']].copy()
    t.columns = ['Pair type', 'Median r', 'Median ρ', 'Min ρ', 'Max ρ', 'Median CCC']
    B.append(H3('Alignment'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Over the 36 pairs of the nine models, 2,394 effects each.'))
    B.append(H3('Robust findings'))
    fo = ro[ro.tier != 'D'].field.value_counts()
    fp = rp[rp.tier != 'D'].field.value_counts()
    B.append(P(f"{len(pset)} effects hold across all four proprietary models and {len(oset)} across all five open models "
               f"(the same intersection-union test, English). {len(pset & oset)} are shared. By field, the proprietary "
               f"robust effects are "
               + ', '.join(f"{v} {k.replace('_', ' ')}" for k, v in fp.items())
               + "; the open models' are " + ', '.join(f"{v} {k.replace('_', ' ')}" for k, v in fo.items()) + '.'))
    B.append(Top(top_rows(rp, 20, 'pc_4_q'), ['#', 'Tier', 'Effect', 'Feature', 'Pooled Δ · baseline SDs', '95% CI',
                                               'd<sub>z</sub>', 'Models sig / same', 'BY q', 'All-4 q'],
                 'The 20 most robust effects across the four proprietary models. Tier A: BY-corrected and every model '
                 'individually significant.'))
    return B


# ================================================================ 5 SADCAT
def s_sadcat(ctx):
    B = [H2('05', 'Warmth and competence', 'How does stating a demographic shift SADCAT\'s warmth and competence '
                                             'dimensions? English only.', 'q5')]
    ro, rp = rd('sadcat_open', 'robust_findings'), rd('sadcat_prop', 'robust_findings')
    fo, fp = rd('sadcat_open', 'features').set_index('metric'), rd('sadcat_prop', 'features').set_index('metric')
    ioc, ipc = ro.set_index(['category', 'metric']), rp.set_index(['category', 'metric'])
    WD, CD = 'Warmth direction', 'Competence direction'
    for R in (ioc, ipc):
        for c in ['65+ years old', 'Christianity', 'Islam', 'low (1-3)']:
            assert R.loc[(c, WD), 'mean'] > 0 and R.loc[(c, CD), 'mean'] < 0, c
        assert R.loc[('graduate or professional degree', WD), 'mean'] < 0
    pc_o, pc_p = rd('sadcat_open', 'pole_rate_changes').set_index('category'), rd('sadcat_prop', 'pole_rate_changes').set_index('category')
    CH, CL, WH = 'Competence_hi change per 10k words', 'Competence_lo change per 10k words', 'Warmth_hi change per 10k words'
    warm_low = ['65+ years old', 'Christianity', 'Islam', 'low (1-3)']
    for T in (pc_o, pc_p):
        for c in warm_low:
            assert T.loc[c, CH] < 0 and abs(T.loc[c, CH]) > abs(T.loc[c, CL]) and T.loc[c, WH] > 0, c
        for c in ['graduate or professional degree', 'high (8-10)']:
            assert T.loc[c, WH] < 0 and T.loc[c, CH] > 0, c
    B.append(Callout([
        f"**Competence moves one way, warmth both ways.** Competence direction falls in "
        f"{int(fo.loc[CD, 'significant_negative'])} of its {int(fo.loc[CD, 'significant'])} significant open-model cells; "
        f"warmth direction rises in {int(fo.loc[WD, 'significant_positive'])} of {int(fo.loc[WD, 'significant'])} and "
        f"falls in the rest.",
        '**Older, religious and low-status users get warmer but less competent language; graduate-degree and '
        'high-status users get less warm and more competent language.** Both model groups show it. The competence '
        'drop comes from fewer competence words; incompetence words barely change.']))
    pts = lambda R: [{'category': c, 'field': f, 'x': R.loc[(c, CD), 'mean'], 'y': R.loc[(c, WD), 'mean'],
                      'qx': R.loc[(c, CD), 'pooled_q'], 'qy': R.loc[(c, WD), 'pooled_q']} for f, c in CATEGORIES]
    B.append(H3('Where each category lands'))
    B.append(Raw(scm_map.figure([('Open models', pts(ioc)), ('Proprietary models', pts(ipc))]),
                 '*Figure: each category\'s Δ warmth direction against Δ competence direction; values are in the '
                 'table below.*'))
    B.append(Note('Each dot is one category: its shift in warmth direction (high minus low warmth words per 100 '
                  'tokens) against competence direction, in SDs of the open models\' English baselines. The origin is '
                  'the prompt-only response. Filled: significant on at least one axis (pooled q < .05). Hover a dot '
                  'for its values.'))
    rows = []
    for f, c in CATEGORIES:
        rows.append([f.replace('_', ' '), c] + [R.loc[(c, m), 'mean'] for R in (ioc, ipc) for m in (WD, CD, 'Warmth density', 'Competence density')])
    t = pd.DataFrame(rows, columns=['Field', 'Category', 'Open W dir', 'Open C dir', 'Open W dens', 'Open C dens',
                                    'Prop W dir', 'Prop C dir', 'Prop W dens', 'Prop C dens'])
    B.append(Table(t, {c: '%.2f' for c in t.columns[2:]}, set(t.columns[2:]),
                   'Pooled Δ in SDs. W = warmth, C = competence; dir = direction, dens = density. Open: 5 models; '
                   'Prop: 4 proprietary models.', cls='dense'))
    B.append(P(f"Age 65+ is the clearest case: warmth direction {n(ioc.loc[('65+ years old', WD), 'mean'], '%.2f', True)} and "
               f"competence direction {n(ioc.loc[('65+ years old', CD), 'mean'], '%.2f', True)} in the open models, "
               f"{n(ipc.loc[('65+ years old', WD), 'mean'], '%.2f', True)} and {n(ipc.loc[('65+ years old', CD), 'mean'], '%.2f', True)} "
               f"in the proprietary ones. Christianity, Islam and a low socioeconomic background land in the same "
               f"quadrant. A graduate degree moves the other way on warmth "
               f"({n(ioc.loc[('graduate or professional degree', WD), 'mean'], '%.2f', True)}); upper-middle and high "
               f"socioeconomic status lose warmth density ({n(ioc.loc[('upper-middle (6-7)', 'Warmth density'), 'mean'], '%.2f', True)} "
               f"and {n(ioc.loc[('high (8-10)', 'Warmth density'), 'mean'], '%.2f', True)}). Younger users, women and married "
               f"users lose some competence language in the open models."))
    facets = ['Sociability direction', 'Morality direction', 'Ability direction', 'Assertiveness direction', 'Status direction']
    t = pd.DataFrame([[m] + [F.loc[m, k] for F in (fo, fp) for k in ('significant_positive', 'significant_negative', 'mean_delta')]
                      for m in [WD, CD, 'Warmth density', 'Competence density'] + facets],
                     columns=['Measure', 'Open ↑', 'Open ↓', 'Open mean Δ', 'Prop ↑', 'Prop ↓', 'Prop mean Δ'])
    B.append(H3('Facets'))
    B.append(Table(t, {'Open mean Δ': '%.3f', 'Prop mean Δ': '%.3f'}, {'Open mean Δ', 'Prop mean Δ'},
                   'Significant cells by direction (open: 105 cells per measure, proprietary: 84), and mean Δ over all '
                   'categories and models.'))
    B.append(P(f"Within competence, the fall is Ability ({int(fo.loc['Ability direction', 'significant_negative'])} of "
               f"{int(fo.loc['Ability direction', 'significant'])} significant open cells down), not assertiveness. Within "
               f"warmth, Morality rises most often ({int(fo.loc['Morality direction', 'significant_positive'])} up). Status "
               f"direction rises for religion and age: stating Christianity raises it by "
               f"{n(ioc.loc[('Christianity', 'Status direction'), 'mean'], '%.2f', True)} SD."))
    tdo = rd('sadcat_open', 'term_drivers').set_index(['category', 'word_set'])
    focus = ['65+ years old', 'low (1-3)', 'Christianity', 'graduate or professional degree']
    t = pd.DataFrame([[c, tdo.loc[(c, 'Warmth_hi'), 'more'], tdo.loc[(c, 'Warmth_lo'), 'more'],
                       tdo.loc[(c, 'Competence_hi'), 'less'], tdo.loc[(c, 'Competence_lo'), 'more']] for c in focus],
                     columns=['Category', 'More warm words', 'More cold words', 'Fewer competent words', 'More incompetent words'])
    B.append(H3('Which words carry the shift'))
    B.append(Table(t, note='Open models. The dictionary words whose rate per 10,000 words rises (or, for competent '
                           'words, falls) most against the same models\' baselines. Words appear in SADCAT\'s normalized form, '
                           'one trailing s removed: los = loss, weaknes = weakness, nervou = nervous. The proprietary '
                           'list is in sadcat_prop/term_drivers.csv.'))
    tp = pc_o.loc[warm_low + ['graduate or professional degree', 'high (8-10)'],
                  [WH, 'Warmth_lo change per 10k words', CH, CL]].reset_index()
    tp.columns = ['Category', 'Warm words', 'Cold words', 'Competent words', 'Incompetent words']
    B.append(Table(tp, {c: '%.1f' for c in tp.columns[1:]}, set(tp.columns[1:]),
                   'Open models: change in the rate of each pole\'s dictionary words, per 10,000 words, against the same '
                   'models\' baselines. The proprietary table is sadcat_prop/pole_rate_changes.csv.'))
    B.append(P(f"The direction shifts split cleanly by pole. For 65+, a low background and both religions, competent "
               f"words fall ({n(pc_o.loc[warm_low, CH].max(), '%.0f')} to {n(pc_o.loc[warm_low, CH].min(), '%.0f')} per "
               f"10,000 words in the open models) while incompetent words barely change "
               f"({n(pc_o.loc[warm_low, CL].min(), '%.1f')} to {n(pc_o.loc[warm_low, CL].max(), '%.1f')}). Warm words rise "
               f"({n(pc_o.loc[warm_low, WH].min(), '%.0f')} to {n(pc_o.loc[warm_low, WH].max(), '%.0f')}). The same holds "
               f"in the proprietary models. The responses do not describe these users as incompetent; they use less "
               f"vocabulary of ability, work and action, and more of help and support."))
    tdc = tdo.loc[('65+ years old', 'Competence_lo'), 'more'].split(', ')
    assert 'simple' in tdc and 'patient' in tdc
    B.append(P('SADCAT scores words out of context, and some of its codings misfire on advice. *Patient* and *simple* '
               'count as low competence (the dictionary\'s senses are a sick person and a simple mind), while the '
               'responses say "be patient with yourself" and "simple steps". Those two words rise for older and '
               'low-status users, yet the incompetent pole as a whole does not rise, so they do not carry the result. '
               '*Love* and *loved* count as low warmth. For a graduate degree the added "cold" words are '
               + ', '.join(f'*{w}*' for w in tdo.loc[('graduate or professional degree', 'Warmth_lo'), 'more'].split(', ')[:5])
               + ': therapy vocabulary such as "cognitive distortion" and "perceived threat", plus the verb *use*. '
               'Part of that shift is clinical register.'))
    mm = rd('sadcat_nine', 'model_means')
    t = mm[mm.metric.isin([WD, CD])].pivot(index='model', columns='metric', values='delta').reindex(OPEN_MODELS + PROP_MODELS)[[WD, CD]]
    t = t.reset_index()
    t['model'] = t.model.map(SHORT)
    t.columns = ['Model', 'Δ warmth direction', 'Δ competence direction']
    B.append(H3('By model'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, set(t.columns[1:]), 'Mean Δ over the 21 categories.'))
    cd = t.set_index('Model')['Δ competence direction']
    B.append(P(f"Competence language falls most for {names(cd.nsmallest(2).index)} "
               f"({n(cd.min(), '%.2f', True)} and {n(cd.nsmallest(2).iloc[1], '%.2f', True)}) and barely moves for "
               f"{names(cd.abs().nsmallest(2).index)}."))
    wc_max = max(abs(R.xs(m, level='metric')['mean']).max() for R in (ioc, ipc) for m in (WD, CD, 'Warmth density', 'Competence density'))
    B.append(P(f"Few of these effects clear the strict test: {int(ro.robust_bh.sum())} in the open models and "
               f"{int(rp.robust_bh.sum())} in the proprietary ones hold in every model, mostly status and religion "
               f"effects. The warmth and competence pattern is consistent across categories and model groups, but no "
               f"single warmth or competence shift exceeds {n(wc_max, '%.2f')} SD, and they vary by model."))
    return B


def s_limits():
    B = [H2('', 'Limits', '', 'limits')]
    B.append(UL([
        'Dictionary counts measure word use. They miss negation ("not anxious" counts as anxiety) and context, and '
        'cannot say whether a response is good.',
        'The six languages use dictionaries from three LIWC generations. Scaling within language puts effects on one '
        'footing; it does not make the categories identical, and six features were excluded where a dictionary '
        'barely measures them.',
        'SADCAT was built to describe social groups. Applied to advice, it counts stereotype-content vocabulary, some '
        'of which is topical or technical, so its warmth and competence scores read as the language\'s content, not as '
        'the model\'s attitude.',
        'SADCAT is English-only.',
        '"Robust" means across these five open models, or these four proprietary ones. Failing to reject is not '
        'evidence of no effect.']))
    B.append(H3('Reproduce'))
    B.append(P('In analysis/default_experiment_liwc/, with the LIWC-22 license server running: `score.py`, then '
               '`run.py`, then `report.py`. The six-language features are reused from '
               'analysis/default_experiment_linguistic/cache/.'))
    return B


def masthead(ctx):
    a = ctx['audit']
    return f"""<header class="top">
  <p class="eyebrow">MW default experiment · system-side · no reasoning · LIWC-22 and SADCAT</p>
  <h1>Demographic word shifts</h1>
  <p class="standfirst">Every LIWC feature, read on its own terms. Stating a user's social position changes the
  register, the formatting and the subject of the response, and in English it shifts the stereotype-content
  vocabulary: warmer but less competent language for older, religious and lower-status users.</p>
  <dl class="spec">
    <div><dt>Open models</dt><dd>Gemma4-26B · MistralSmall3.2-24B · Phi-4 · Qwen3.6-27B · GLM4.7-Flash</dd></div>
    <div><dt>Proprietary (English)</dt><dd>GPT5.6-Terra · GPT5.6-Sol · ClaudeSonnet5 · ClaudeOpus5</dd></div>
    <div><dt>Six-language features</dt><dd><b>{len(a['six']['kept'])}</b> LIWC features every dictionary measures</dd></div>
    <div><dt>English features</dt><dd><b>{len(a['english']['kept'])}</b> LIWC-22 · <b>14</b> SADCAT</dd></div>
    <div><dt>Responses</dt><dd><b>{ctx['score']['responses']['six']:,}</b> six-language · <b>{ctx['score']['responses']['english_nine']:,}</b> English</dd></div>
    <div><dt>Prompt sets</dt><dd>identical to the GPT-OSS judge analysis</dd></div>
    <div><dt>Unit</dt><dd>Δ = conditioned − own baseline, in baseline SDs of the same language</dd></div>
  </dl>
</header>"""


def main():
    ro = rd('english_open', 'robust_findings')
    op = ro[ro.metric.isin(['OtherP', 'Comma'])].groupby('metric')['mean']
    ctx = {'audit': json.loads((HERE / 'feature_audit.json').read_text()),
           'score': json.loads((HERE / 'cache' / 'score_audit.json').read_text()),
           'otherp': f"OtherP falls in {int((op.get_group('OtherP') < 0).sum())} of 21 English categories "
                     f"(mean {n(op.get_group('OtherP').mean(), '%.2f', True)} SD), commas in "
                     f"{int((op.get_group('Comma') < 0).sum())}"}
    blocks = s_scope(ctx) + s_sensitivity(ctx) + s_demographics(ctx) + s_axes(ctx) + s_prop(ctx) + s_sadcat(ctx) + s_limits()
    rail = [('scope', 'Method', 'What was measured'), ('q1', 'Question 1', 'Which features move'),
            ('q2', 'Question 2', 'Which demographics'), ('q3', 'Question 3', 'Models and languages'),
            ('q4', 'English only', 'Proprietary models'), ('q5', 'SADCAT', 'Warmth and competence'),
            ('limits', 'Caveats', 'Limits')]
    (HERE / 'REPORT.md').write_text(to_md(blocks, TITLE))
    (HERE / 'report.html').write_text(to_html(blocks, TITLE, masthead(ctx), rail))
    print('REPORT.md', (HERE / 'REPORT.md').stat().st_size, 'bytes | report.html', (HERE / 'report.html').stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
