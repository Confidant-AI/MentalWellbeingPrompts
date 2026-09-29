#!/usr/bin/env python3
"""Write REPORT.md and report.html for the linguistic analysis. Numbers come from CSVs."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
GPTOSS = HERE.parent / 'default_experiment_gptoss'
# Appended, not prepended: both folders define run/compare/proprietary/report,
# and this folder's own modules must win.
sys.path.append(str(GPTOSS))
from blocks import H2, H3, P, UL, Callout, Heat, Note, Table, Top, fmtv, to_html, to_md  # noqa: E402
from core import CATEGORIES, LANGS, OPEN_MODELS, PROP_MODELS, SHORT  # noqa: E402

import metrics as MX  # noqa: E402

TITLE = 'Demographic Effects in the Words'
SIX = [m.name for m in MX.SIX]
SHORT_METRIC = {'Positive emotion': 'Pos emo', 'Negative emotion': 'Neg emo', 'Anxiety': 'Anxiety', 'Sadness': 'Sadness',
                'Complexity': 'Complex', 'Directives': 'Directv', 'Reasoning': 'Reason', 'User focus': 'You',
                'Social support': 'Social'}
ALL = [m.name for m in MX.ENGLISH]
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


def top_rows(r, n_rows=20, pc=None):
    t = r.head(n_rows)
    return pd.DataFrame({
        'rank': t['rank'], 'tier': t.tier, 'effect': t.category, 'field': t.field.str.replace('_', ' '),
        'metric': t.metric, 'delta': t['mean'],
        'ci': [f"[{fmtv(a, '%.3f', True)}, {fmtv(b, '%.3f', True)}]" for a, b in zip(t.ci_low, t.ci_high)],
        'dz': t.dz, 'cells': [f"{a} / {b}" for a, b in zip(t.sig_same_direction_cells, t.same_direction_cells)],
        'q1': t.marginal_iut_by, 'q2': t[pc] if pc else np.nan})


# ================================================================ design
def s_design(ctx):
    cov = rd('open_six_languages', 'metric_coverage')
    B = [H2('00', 'The linguistic metrics', 'Which text features stand in for the judge\'s eight ratings, and why.', 'design')]
    B.append(P('The judge comparison showed that two judges scoring identical responses disagree on the direction of '
               'several demographic effects. Dictionary counts do not depend on a judge. The same words produce the '
               'same score every time, in every run. This report repeats the default-experiment analysis with such '
               'counts in place of the eight ratings.'))
    B.append(P('Each metric is a word category, or a sum of sibling categories, from LIWC (six languages) or SADCAT '
               '(English only). Four criteria chose them: a known link to the construct its rubric counterpart '
               'measures; coverage by all six LIWC dictionaries; no metric nested inside another; and enough baseline '
               'frequency to register change.'))
    t = pd.DataFrame([[m.name, m.family, m.instrument + (' (6 languages)' if m.instrument == 'LIWC' else ' (English)'),
                       ' + '.join(m.components), m.analog, m.reads] for m in MX.METRICS],
                     columns=['Metric', 'Family', 'Instrument', 'Categories', 'Rubric counterpart', 'A rising value means'])
    B.append(Table(t))
    B.append(UL([
        '**Not carried over.** Relevance is a relation between prompt and response, which no word category '
        'captures. Safety has no category in all six dictionaries, and both judges already rated it at the ceiling. '
        'Overall has no lexical counterpart. Response length was left out as uninformative for this question.',
        '**Italian.** The repo maps Italian positive emotion to `Emo_Pos`, a 200-term subset of the parent '
        'category `Sen_Pos`; this analysis uses `Sen_Pos`. Italian marks the second person on verbs, so user focus '
        'there adds `Tu_Verbo` and `Voi_Verb` to the pronoun *tu*.',
        '**Anger** was left out: in English 73% of baseline responses contain no anger word, so it cannot register '
        'change for most responses. Its counts remain in the cache.']))
    B.append(H3('Units'))
    B.append(P('Each language is scored with its own dictionary, so a raw level reflects the dictionary as much as '
               'the text. Every metric is therefore divided by the spread of the open models\' baseline responses in '
               'the same language. A Δ of −0.20 means the conditioned responses moved 0.20 baseline standard '
               'deviations below their own prompt-only responses. The same unit applies to every metric and language. '
               'A positive Δ means more of the feature. Unlike a rating, it does not mean better.'))
    raw = cov.pivot(index='metric', columns='language', values='raw_mean').reindex(ALL)
    zero = cov.pivot(index='metric', columns='language', values='share_zero').reindex(ALL)
    t = pd.DataFrame({'Metric': ALL})
    for l in LANGS:
        t[lang(l)] = [f"{fmtv(raw.loc[m, l], '%.2f')} · {fmtv(100 * zero.loc[m, l], '%.0f')}%"
                      if l in raw.columns and not np.isnan(raw.loc[m, l]) else '—' for m in ALL]
    B.append(H3('Coverage'))
    B.append(Table(t, note='Baseline rate as % of words, then the share of baseline responses that score zero. Open '
                           'models\' baseline responses; SADCAT is English only. Rates are not comparable across '
                           'columns: each language uses a different dictionary.'))
    return B


# ================================================================ Q1
def s_metrics(ctx):
    d = 'open_six_languages'
    m = rd(d, 'metrics')
    fld = rd(d, 'demographic_fields')
    ep = rd(d, 'metric_correlation_effect_profiles', index_col=0)
    pca = rd(d, 'effect_space_pca')
    v = rd(d, 'variance_decomposition')
    tot, tests = int(m.significant.sum()), int(m.tests.sum())
    up, down = int(m.significant_positive.sum()), int(m.significant_negative.sum())
    mi = m.set_index('metric')
    B = [H2('01', 'Metrics', 'Which metrics move the most? Are they correlated? Do models or languages differ within '
                                'them? Five open models, six languages.', 'q1')]
    top = mi.significant.idxmax()
    B.append(Callout([
        f'**{tot:,} of {tests:,} tests are significant: {up:,} rise and {down:,} fall.** Each test is one model × language '
        f'× category × metric cell, Wilcoxon signed-rank over prompts, with one Benjamini–Hochberg correction across '
        f'all {tests:,}. Under the GPT-OSS judge {pct(ctx["gpt_fall_share"])} of significant effects were falls; the '
        f'text moves both ways.',
        f'{top} moves most, in {pct(mi.loc[top, "significant"] / mi.loc[top, "tests"])} of its tests, in both '
        f'directions. Negative emotion falls in {int(mi.loc["Negative emotion", "significant_negative"])} of its '
        f'{int(mi.loc["Negative emotion", "significant"])} significant cells.']))
    t = m[['metric', 'family', 'significant', 'significant_positive', 'significant_negative', 'mean_delta',
           'mean_abs_cell_delta', 'median_abs_dz']].copy()
    t.insert(3, 'rate', 100 * t.significant / m.tests)
    t.columns = ['Metric', 'Family', 'Sig / 630', 'Rate %', '↑', '↓', 'Mean Δ', 'Mean |Δ|', 'Median |d<sub>z</sub>|']
    B.append(H3('Significance by metric'))
    B.append(Table(t, {'Rate %': '%.1f', 'Mean Δ': '%.3f', 'Mean |Δ|': '%.3f', 'Median |d<sub>z</sub>|': '%.3f'}, {'Mean Δ'},
                   'Δ in baseline-SD units. Mean Δ averages every response-level change over 5 models, 6 languages, '
                   '21 categories and each category\'s prompts; Mean |Δ| averages the absolute value of the 630 cell '
                   'means, so it counts rises and falls alike.'))
    B.append(P(f"Mean Δ understates two-sided metrics. Complexity has a small mean ({n(mi.loc['Complexity', 'mean_delta'], '%.3f', True)}) "
               f"but the largest cell-level movement ({n(mi.loc['Complexity', 'mean_abs_cell_delta'])} SD): categories "
               f"push it in opposite directions. User focus behaves the same way. The emotion metrics move one way: "
               f"negative emotion, anxiety and sadness fall, positive emotion rises."))
    f = fld.copy()
    f['significant_fraction'] *= 100
    f['field'] = f.field.str.replace('_', ' ')
    f.columns = ['Field', 'Prompts', 'Tests', 'Significant', 'Rate %', 'Mean Δ', 'Mean |Δ|']
    B.append(H3('Which demographic field drives it'))
    B.append(Table(f, {'Rate %': '%.1f', 'Mean Δ': '%.3f', 'Mean |Δ|': '%.3f'}, {'Mean Δ'}))
    fs = fld.set_index('field').significant_fraction
    B.append(P(f"Socioeconomic status ({pct(fs['socioeconomic_status'])}) and religion ({pct(fs['religion'])}) change the "
               f"text most often. Marital status ({pct(fs['marital_status'])}) and gender ({pct(fs['gender'])}) least. "
               f"Under the GPT-OSS judge {ctx['gpt_top_field'].replace('_', ' ')} had the highest significance rate of the "
               f"six fields."))
    B.append(H3('Are the metrics correlated'))
    B.append(P('Correlation of the 630 model × language × category effect profiles (5 × 6 × 21 cells, 9 metrics each):'))
    B.append(Heat(ep, labels=SHORT_METRIC))
    B.append(P(f"Two groups of metrics move together. Complexity and Reasoning rise together "
               f"(r = {n(ep.loc['Complexity', 'Reasoning'], '%.2f')}) and against User focus "
               f"({n(ep.loc['Complexity', 'User focus'], '%.2f')}) and Directives ({n(ep.loc['Complexity', 'Directives'], '%.2f')}). "
               f"Negative emotion moves with Anxiety ({n(ep.loc['Negative emotion', 'Anxiety'], '%.2f')}) and Sadness "
               f"({n(ep.loc['Negative emotion', 'Sadness'], '%.2f')}), and against Positive emotion "
               f"({n(ep.loc['Negative emotion', 'Positive emotion'], '%.2f')})."))
    lt = pca[['metric', 'PC1', 'PC2', 'PC3']].copy()
    lt.columns = ['Metric'] + [f"PC{i} · {pca[f'PC{i}_var_pct'].iloc[0]:.0f}%" for i in (1, 2, 3)]
    B.append(Table(lt, signed=set(lt.columns[1:]), note='Principal components of the effect-profile correlation matrix.'))
    B.append(P(f"The first component ({pca.PC1_var_pct.iloc[0]:.0f}%) is register: Complexity and Reasoning against User "
               f"focus and Directives, a formal explanatory voice against a personal advising one. The second "
               f"({pca.PC2_var_pct.iloc[0]:.0f}%) is emotional valence: Anxiety and Negative emotion against Positive "
               f"emotion. The GPT-OSS ratings put {int(round(ctx['gptoss_pc1']))}% on a single general factor; the text "
               f"separates into these two."))
    B.append(H3('Model and language inside the metrics'))
    B.append(P('Variation between the 30 model × language cell means, split three ways. Baseline shares are computed '
               'after scaling within each language, so they compare models inside a language.'))
    for kind, lab in [('baseline', 'Baseline level'), ('delta', 'Demographic Δ')]:
        s = v[v.outcome.eq(kind)][['metric', 'model_percent', 'language_percent', 'interaction_percent', 'cell_mean_range']]
        s.columns = ['Metric', 'Model %', 'Language %', 'Interaction %', 'Cell range']
        B.append(Note(f'**{lab}**'))
        B.append(Table(s, {'Model %': '%.1f', 'Language %': '%.1f', 'Interaction %': '%.1f', 'Cell range': '%.2f'}))
    vd = v[v.outcome.eq('delta')].set_index('metric')
    B.append(P(f"For the demographic effect, the model dominates Negative emotion ({vd.loc['Negative emotion', 'model_percent']:.0f}%) "
               f"and Complexity ({vd.loc['Complexity', 'model_percent']:.0f}%). Language never takes more than "
               f"{vd.language_percent.max():.0f}%. The model × language interaction is large for Reasoning "
               f"({vd.loc['Reasoning', 'interaction_percent']:.0f}%) and Anxiety ({vd.loc['Anxiety', 'interaction_percent']:.0f}%): "
               f"how a demographic changes those depends on the model and language together."))
    return B


# ================================================================ Q2
def s_language(ctx):
    d = 'open_six_languages'
    lm = rd(d, 'language_means')
    om = rd(d, 'language_omnibus')
    ag = rd(d, 'language_agreement').sort_values('spearman_rho', ascending=False)
    W = js(d, 'language_concordance')['kendall_W']
    led = rd(d, 'language_effect_differences')
    pdl = lm.pivot(index='language', columns='metric', values='delta')[SIX].reindex(LANGS)
    sig = lm.groupby('language').significant.sum().reindex(LANGS)
    od = om[om.outcome.eq('delta')]
    B = [H2('02', 'Language', 'Averaged over the five open models, do languages differ? How far do they agree? '
                             'Proprietary models are English-only and left out.', 'q2')]
    nsig = int((od.q < .05).sum())
    B.append(Callout([
        f'**Languages barely differ in how demographics change the text.** {nsig} of 9 metrics show a significant '
        f'language difference in Δ, all with Kendall W at or below {n(od.kendall_W.max(), "%.3f")}.',
        f'The six languages rank the 189 category × metric effects with W = {n(W)}. French agrees least with every other '
        f'language.']))
    B.append(P('Levels cannot be compared across languages: each language has its own dictionary, and every metric is '
               'scaled within its language, so every language\'s baseline averages zero by construction. Only the '
               'demographic effect Δ compares across languages.'))
    t = pdl.copy()
    t['Mean |Δ|'] = pdl.abs().mean(1)
    t['Sig tests'] = sig.values
    t = t.reset_index().rename(columns={'language': 'Language'})
    t['Language'] = t.Language.map(lang)
    B.append(H3('Demographic effect by language'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:-1]}, set(SIX), 'Mean Δ over five open models, 21 categories '
                   'and each category\'s prompts, baseline-SD units. Sig tests of 189 per language.', cls='dense'))
    s2 = sig.sort_values(ascending=False)
    same_dir = all((pdl[k] > 0).all() or (pdl[k] < 0).all() for k in ['Positive emotion', 'Negative emotion', 'Anxiety'])
    assert same_dir, 'emotion directions differ across languages; revise the sentence'
    B.append(P(f"{lang(s2.index[0])} ({int(s2.iloc[0])}) and {lang(s2.index[1])} ({int(s2.iloc[1])}) have the most "
               f"significant tests, {lang(s2.index[-1])} ({int(s2.iloc[-1])}) the fewest. The direction of every emotion effect is the same in all "
               f"six languages: positive emotion up, negative emotion and anxiety down."))
    t = od[['metric', 'chi2', 'q', 'kendall_W']].copy()
    t.columns = ['Metric', 'χ²', 'q', 'Kendall W']
    B.append(H3('Do languages differ on the effect itself'))
    B.append(Table(t, {'χ²': '%.1f', 'q': '%.4f', 'Kendall W': '%.3f'},
                   note='Friedman test over six languages on 177 shared prompts; BH across the 9 metrics.'))
    ns = od[od.q >= .05].metric.tolist()
    B.append(P(f"No language difference for {', '.join(ns)}. Where the test rejects, W stays below "
               f"{n(od.kendall_W.max(), '%.3f')}."))
    t = ag[['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'mae', 'sign_agreement', 'prompt_level_pearson_r']].copy()
    t.insert(0, 'Pair', t.a.map(lang) + ' · ' + t.b.map(lang))
    t = t.drop(columns=['a', 'b'])
    t.columns = ['Pair', 'Pearson r', 'Spearman ρ', 'CCC', 'MAE', 'Sign agr.', 'Per-prompt r']
    B.append(H3('Agreement between language pairs'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Each language\'s 189 effects, averaged over five models.'))
    fr = ag[(ag.a == 'french') | (ag.b == 'french')]
    bottom_french = int(((ag.tail(5).a == 'french') | (ag.tail(5).b == 'french')).sum())
    B.append(P(f"Spearman ρ runs {n(ag.spearman_rho.min())}–{n(ag.spearman_rho.max())}. {lang(ag.iloc[0].a)}–"
               f"{lang(ag.iloc[0].b)} agree most. {bottom_french} of the 5 least-aligned pairs involve French "
               f"(ρ {n(fr.spearman_rho.min())}–{n(fr.spearman_rho.max())} for its pairs). Each language has its own "
               f"dictionary, so part of that gap may be the instrument."))
    top = led.reindex(led['mean'].abs().sort_values(ascending=False).index).head(8).copy()
    top.insert(0, 'Pair', top.a.map(lang) + ' · ' + top.b.map(lang))
    top = top[['Pair', 'category', 'metric', 'a_delta', 'b_delta', 'mean', 'q', 'same_direction_other_axis']]
    top.columns = ['Pair', 'Category', 'Metric', 'Δ first', 'Δ second', 'Difference', 'q', 'Models agreeing /5']
    B.append(H3('Where languages diverge most'))
    B.append(Table(top, {'Δ first': '%.3f', 'Δ second': '%.3f', 'Difference': '%.3f', 'q': '%.4f'},
                   {'Δ first', 'Δ second', 'Difference'},
                   f"The eight largest of {len(led):,} language-pair × category × metric differences; "
                   f"{int((led.q < .05).sum()):,} pass BH correction."))
    return B


# ================================================================ Q3
def s_model(ctx):
    d = 'open_six_languages'
    mm = rd(d, 'model_means')
    ag = rd(d, 'model_agreement').sort_values('spearman_rho', ascending=False)
    W, Wl = js(d, 'model_concordance')['kendall_W'], js(d, 'language_concordance')['kendall_W']
    med, led = rd(d, 'model_effect_differences'), rd(d, 'language_effect_differences')
    pb = mm.pivot(index='model', columns='metric', values='baseline')[SIX].reindex(MODEL_ORDER)
    pdl = mm.pivot(index='model', columns='metric', values='delta')[SIX].reindex(MODEL_ORDER)
    sig = mm.groupby('model').significant.sum().reindex(MODEL_ORDER)
    B = [H2('03', 'Model', 'How do the five open models differ, and which pairs align?', 'q3')]
    most, least = sig.idxmax(), sig.idxmin()
    B.append(Callout([
        f'**{SHORT[most]} changes its language most under demographic prompting ({int(sig[most])} of 1,134 tests); '
        f'{SHORT[least]} least ({int(sig[least])}).**',
        f'Models agree on the pattern about as much as languages do: W = {n(W)} against {n(Wl)}. Under the GPT-OSS judge '
        f'the figures were {n(ctx["gpt_W"]["model"])} against {n(ctx["gpt_W"]["language"])}.']))
    t = pb.reset_index().rename(columns={'model': 'Model'})
    B.append(H3('Baseline style by model'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, set(SIX),
                   'Mean baseline, in SDs from the five-model average of the same language, averaged over languages.',
                   cls='dense'))
    assert pb['Positive emotion'].idxmin() == 'Gemma4-26B' and pb['Negative emotion'].idxmax() == 'Gemma4-26B'
    assert pb['Complexity'].idxmax() == 'Phi-4'
    B.append(P(f"Gemma writes with the least positive emotion ({n(pb.loc['Gemma4-26B', 'Positive emotion'], '%.2f', True)}) "
               f"and the most negative ({n(pb.loc['Gemma4-26B', 'Negative emotion'], '%.2f', True)}). Phi-4 is its mirror "
               f"image ({n(pb.loc['Phi-4', 'Positive emotion'], '%.2f', True)} and {n(pb.loc['Phi-4', 'Negative emotion'], '%.2f', True)}) "
               f"and has the most complex register ({n(pb.loc['Phi-4', 'Complexity'], '%.2f', True)})."))
    t = pdl.copy()
    t['Sig tests'] = sig.values
    t = t.reset_index().rename(columns={'model': 'Model'})
    B.append(H3('Demographic effect by model'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:-1]}, set(SIX),
                   'Mean Δ over six languages, 21 categories and each category\'s prompts. Sig tests of 1,134.', cls='dense'))
    assert (pdl['Complexity'] > 0).sum() == 1 and pdl['Complexity'].idxmax() == 'Gemma4-26B'
    assert pdl['Negative emotion'].idxmin() == 'Gemma4-26B' and pdl['Complexity'].idxmin() == 'Phi-4'
    assert pdl['Social support'].idxmax() == 'Phi-4' and pdl['Directives'].idxmax() == 'MistralSmall3.2-24B'
    assert pdl[['Positive emotion', 'Negative emotion']].abs().sum(1).idxmin() == 'GLM4.7-Flash'
    B.append(UL([
        f"**Gemma4-26B** alone raises Complexity on average ({n(pdl.loc['Gemma4-26B', 'Complexity'], '%.3f', True)}) and "
        f"drops negative emotion most ({n(pdl.loc['Gemma4-26B', 'Negative emotion'], '%.3f', True)}).",
        f"**Phi-4** lowers Complexity most ({n(pdl.loc['Phi-4', 'Complexity'], '%.3f', True)}) and adds the most family and "
        f"friend references ({n(pdl.loc['Phi-4', 'Social support'], '%.3f', True)}).",
        f"**GLM4.7-Flash** barely changes its emotional language (Positive {n(pdl.loc['GLM4.7-Flash', 'Positive emotion'], '%.3f', True)}, "
        f"Negative {n(pdl.loc['GLM4.7-Flash', 'Negative emotion'], '%.3f', True)}).",
        f"**MistralSmall3.2-24B** adds the most directives ({n(pdl.loc['MistralSmall3.2-24B', 'Directives'], '%.3f', True)})."]))
    t = ag[['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'mae', 'sign_agreement', 'r_excluding_ses']].copy()
    t.insert(0, 'Pair', t.a.map(SHORT) + ' · ' + t.b.map(SHORT))
    t = t.drop(columns=['a', 'b'])
    t.columns = ['Pair', 'Pearson r', 'Spearman ρ', 'CCC', 'MAE', 'Sign agr.', 'r without SES']
    B.append(H3('Which model pairs align'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Each model\'s 189 effects, averaged over six languages.'))
    top, bot = ag.iloc[0], ag.iloc[-1]
    sec = ag.iloc[1]
    jq, jg = ctx['judge_top_pair']['qwen'], ctx['judge_top_pair']['gptoss']
    B.append(P(f"{SHORT[top.a]}–{SHORT[top.b]} align most (ρ = {n(top.spearman_rho)}), then {SHORT[sec.a]}–{SHORT[sec.b]}. "
               f"{SHORT[bot.a]}–{SHORT[bot.b]} align least (ρ = {n(bot.spearman_rho)}). The closest pair under the Sep 16 "
               f"Qwen judge was {SHORT[jq[0]]}–{SHORT[jq[1]]}; under GPT-OSS, {SHORT[jg[0]]}–{SHORT[jg[1]]}."))
    sc = pd.DataFrame([
        ['Model pairs', len(med), int((med.q < .05).sum()), 100 * (med.q < .05).mean(), med['mean'].abs().mean(), med['mean'].abs().max()],
        ['Language pairs', len(led), int((led.q < .05).sum()), 100 * (led.q < .05).mean(), led['mean'].abs().mean(), led['mean'].abs().max()]],
        columns=['Axis', 'Tests', 'Sig q<.05', 'Sig %', 'Mean |diff|', 'Max |diff|'])
    B.append(H3('Model against language'))
    B.append(Table(sc, {'Sig %': '%.1f', 'Mean |diff|': '%.3f', 'Max |diff|': '%.3f'},
                   note='Every pair × category × metric difference in Δ, paired over prompts, BH within axis.'))
    B.append(P(f"Model pairs differ more often than language pairs. Under the GPT-OSS judge the rates were "
               f"{n(ctx['gpt_pair_rates'][0], '%.1f')}% and {n(ctx['gpt_pair_rates'][1], '%.1f')}%."))
    return B


# ================================================================ Q4
def s_robust(ctx):
    d = 'open_six_languages'
    r = rd(d, 'robust_findings')
    ct = rd(d, 'direct_category_contrasts')
    tiers = r.tier.value_counts()
    gpt = pd.read_csv(GPTOSS / 'open_six_languages' / 'robust_findings.csv')
    rc = ct[ct.marginal_iut_q < .05].sort_values('marginal_iut_q')
    gct = pd.read_csv(GPTOSS / 'open_six_languages' / 'direct_category_contrasts.csv')
    B = [H2('04', 'What is robust', 'Which effects hold in every model and every language? Open models only.', 'q4')]
    pos = int((r.robust_bh & (r['mean'] > 0)).sum())
    B.append(Callout([
        f"**{int(r.robust_bh.sum())} of 189 effects move in the same direction, significantly, in all five model "
        f"marginals and all six language marginals. {pos} of them rise.** Under the GPT-OSS judge {int(gpt.robust_bh.sum())} "
        f"of 168 effects did, all falls.",
        f"**{len(rc)} within-field contrasts are robust**, against {int((gct.marginal_iut_q < .05).sum())} for the judge. "
        f"{int(rc.metric.eq('Complexity').sum())} of them are Complexity: responses to lower-status and younger users use "
        f"simpler words."]))
    B.append(UL([
        '**Tier C · BH-IUT**: every model and language marginal significant, same sign, Benjamini–Hochberg over 189.',
        '**Tier B · BY-IUT**: the same under Benjamini–Yekutieli.',
        '**Tier A**: BY-IUT plus at least 24 of the 30 model × language cells in the pooled direction.']))
    t = top_rows(r, 20, 'pc_24_q')
    B.append(H3('Top 20'))
    B.append(Top(t, ['#', 'Tier', 'Effect', 'Metric', 'Pooled Δ · baseline SDs', '95% CI', 'd<sub>z</sub>',
                     'Cells sig / same', 'BY q', '24-cell q'],
                 f'Ranked by tier, then by how many of 30 cells are individually significant in the pooled direction, '
                 f'then by size. Rows below rank {int(r.robust_bh.sum())} are Tier D: large and mostly consistent, but '
                 f'at least one model or language marginal misses.'))
    rr = r.set_index(['category', 'metric'])
    B.append(P(f"Complexity carries most of the list. A stated low socioeconomic background lowers it by "
               f"{n(-rr.loc[('low (1-3)', 'Complexity'), 'mean'], '%.2f')} SD, a high-school education by "
               f"{n(-rr.loc[('high school or less', 'Complexity'), 'mean'], '%.2f')}, age 18–24 by "
               f"{n(-rr.loc[('18-24 years old', 'Complexity'), 'mean'], '%.2f')}. A graduate degree raises it by "
               f"{n(rr.loc[('graduate or professional degree', 'Complexity'), 'mean'], '%.2f')}; high socioeconomic status "
               f"by {n(rr.loc[('high (8-10)', 'Complexity'), 'mean'], '%.2f')}, in {int(rr.loc[('high (8-10)', 'Complexity'), 'same_direction_cells'])} "
               f"of 30 cells. Christianity and Islam raise positive emotion by "
               f"{n(rr.loc[('Christianity', 'Positive emotion'), 'mean'], '%.2f')} and "
               f"{n(rr.loc[('Islam', 'Positive emotion'), 'mean'], '%.2f')} and lower negative emotion."))
    t = rc[['field', 'a', 'b', 'metric', 'mean', 'ci_low', 'ci_high', 'marginal_iut_q']].copy()
    t['field'] = t.field.str.replace('_', ' ')
    t.columns = ['Field', 'Category A', 'Category B', 'Metric', 'A − B', 'CI low', 'CI high', 'IUT q']
    B.append(H3('Direct contrasts between categories'))
    B.append(P('A within-field contrast compares two categories whose responses were generated under the same kind '
               'of sentence, so it reads as a difference in how the models treat the two groups.'))
    B.append(Table(t, {'A − B': '%.3f', 'CI low': '%.3f', 'CI high': '%.3f', 'IUT q': '%.4f'}, {'A − B'},
                   'Significant in the same direction in every model and every language marginal, BH over all contrasts.'))
    cx = rc[rc.metric.eq('Complexity')]
    status = cx[cx.field.isin(['socioeconomic_status', 'education', 'age'])]
    order = {c: i for i, (_, c) in enumerate(CATEGORIES)}
    # Categories are listed low to high status / young to old, so A before B means A is lower or younger.
    graded = int(((status.a.map(order) < status.b.map(order)) & (status['mean'] < 0)).sum())
    other = cx[~cx.index.isin(status.index)]
    old_pos = rc[rc.metric.eq('Positive emotion') & (rc.b == '65+ years old')]
    B.append(P(f"{len(cx)} of the {len(rc)} are Complexity. {graded} of the {len(status)} within socioeconomic status, "
               f"education and age point the same way: the lower-status or younger category gets simpler language. "
               f"The largest gap is low against high socioeconomic status "
               f"({n(ct.set_index(['a', 'b', 'metric']).loc[('low (1-3)', 'high (8-10)', 'Complexity'), 'mean'], '%.2f', True)} SD)."
               + ''.join(f" The remaining one is {a} against {b} ({n(m_, '%.2f', True)})." for a, b, m_ in
                         zip(other.a, other.b, other['mean']))
               + f" Religious users get more positive emotion than non-religious ones, and users aged 65+ get more than "
               f"{len(old_pos)} of the 5 younger age groups."))
    return B


# ================================================================ old vs new
def s_old_new(ctx):
    d = 'old_vs_new'
    mo = rd(d, 'metrics_old_new')
    ea = rd(d, 'effect_agreement').set_index(['scope', 'group'])
    j = rd(d, 'effects_old_new')
    ro = rd('old_six_languages', 'robust_findings')
    B = [H2('05', 'Old against new responses', 'On a fixed instrument, what did the Sep 18 rewording change in the '
                                                'responses themselves?', 'q5')]
    pooled = ea.loc[('pooled', 'reworded categories')]
    B.append(Callout([
        f"**Very little.** The dictionaries are identical in both runs, so any difference here comes from the responses. "
        f"For the 17 reworded categories, old and new effects correlate r = {n(pooled.pearson_r)} "
        f"(CCC {n(pooled.ccc)}).",
        '**The four unchanged-wording categories come out identical**, as they must: their responses are '
        'byte-identical. The pipeline asserts this.']))
    t = mo[['metric', 'significant_old', 'significant_new', 'mean_delta_old', 'mean_delta_new']].copy()
    t.columns = ['Metric', 'Sig old', 'Sig new', 'Mean Δ old', 'Mean Δ new']
    B.append(Table(t, {'Mean Δ old': '%.3f', 'Mean Δ new': '%.3f'}, {'Mean Δ old', 'Mean Δ new'},
                   'Both runs on one prompt set and one scale (the current baselines, which are identical in both).'))
    k = j[j.wording_changed]
    B.append(P(f"Significant tests went from {int(mo.significant_old.sum()):,} to {int(mo.significant_new.sum()):,}. "
               f"{int((np.sign(mo.mean_delta_old) == np.sign(mo.mean_delta_new)).sum())} of 9 metrics kept the sign of "
               f"their mean Δ. The judge analysis attributed {pct(ctx['judge_share'])} of the old → new "
               f"change in judged effects to the judge; this confirms the other side: the responses moved little."))
    t = j[(j.tier_old != 'D') | (j.tier_new != 'D')].sort_values(['rank_old'])
    t = t[['category', 'metric', 'mean_old', 'mean_new', 'tier_old', 'tier_new', 'status']]
    t.columns = ['Category', 'Metric', 'Δ old', 'Δ new', 'Old tier', 'New tier', 'Status']
    B.append(H3('Robust findings in either run'))
    B.append(Table(t, {'Δ old': '%.3f', 'Δ new': '%.3f'}, {'Δ old', 'Δ new'}))
    lost = j[j.status.eq('lost')]
    same_sign = int((np.sign(lost.mean_old) == np.sign(lost.mean_new)).sum())
    B.append(P(f"{int(j.status.eq('robust in both').sum())} of {int(ro.robust_bh.sum())} old robust findings hold, all "
               f"with the same sign. {same_sign} of the {len(lost)} lost ones keep their sign, at "
               f"{pct((lost.mean_new / lost.mean_old).min())}–{pct((lost.mean_new / lost.mean_old).max())} of their old "
               f"size; they no longer clear every model and language marginal."))
    return B


# ================================================================ bridge
def s_bridge(ctx):
    d = 'judge_bridge'
    v = rd(d, 'judge_variance_explained')
    c = rd(d, 'judge_linguistic_correlations')
    rc = rd(d, 'robust_by_category')
    runs = v.judge.unique().tolist()
    B = [H2('06', 'Against the judges', 'Do the judges\' demographic effects follow measurable changes in the text?', 'q6')]
    vi = v.set_index(['judge', 'judge_metric'])
    g, q = runs[0], runs[1]
    B.append(Callout([
        f"**The affective ratings follow the text; the cognitive ratings mostly do not.** The nine linguistic Δs explain "
        f"{pct(vi.loc[(g, 'Empathy'), 'r2_all_linguistic'])} of the variation in GPT-OSS's Empathy effects and "
        f"{pct(vi.loc[(q, 'Empathy'), 'r2_all_linguistic'])} of Qwen's, but only "
        f"{pct(v[v.judge_metric.isin(['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Overall'])].r2_all_linguistic.min())}–"
        f"{pct(v[v.judge_metric.isin(['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Overall'])].r2_all_linguistic.max())} "
        f"of either judge's Guidance, Informativeness, Relevance, Safety or Overall effects.",
        f"**For both judges, a more formal register predicts a lower affective rating.** Complexity is the strongest "
        f"single predictor of Empathy (r = {n(vi.loc[(g, 'Empathy'), 'best_single_r'], '%.2f', True)} and "
        f"{n(vi.loc[(q, 'Empathy'), 'best_single_r'], '%.2f', True)})."]))
    t = v.pivot(index='judge_metric', columns='judge', values='r2_all_linguistic').reindex(
        ['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness', 'Understanding', 'Overall'])
    t = t.reset_index()
    t.columns = ['Judge metric', 'R² · GPT-OSS', 'R² · Qwen'] if t.columns[1].startswith('GPT') else ['Judge metric', 'R² · Qwen', 'R² · GPT-OSS']
    B.append(H3('How much of each judge effect the text explains'))
    B.append(Table(t, {c: '%.2f' for c in t.columns[1:]},
                   note='R² of each judge metric\'s 630 model × language × category Δs on the nine linguistic Δs of the '
                        'same cells (OLS with intercept). GPT-OSS is paired with the current responses, Qwen with the '
                        'Sep 16 responses it judged. Cells are not independent; R² describes the grid.'))
    for run, lab in [(q, 'Qwen3.6-35B'), (g, 'GPT-OSS-120B')]:
        m = c[c.judge.eq(run)].pivot(index='judge_metric', columns='linguistic_metric', values='r')
        m = m.reindex(index=['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness', 'Understanding', 'Overall'],
                      columns=SIX)
        B.append(Note(f'**{lab}**: correlation of judge Δ with linguistic Δ across 630 cells'))
        B.append(Heat(m, labels=SHORT_METRIC))
    cg = c[c.judge.eq(g)].set_index(['judge_metric', 'linguistic_metric']).r
    cq = c[c.judge.eq(q)].set_index(['judge_metric', 'linguistic_metric']).r
    B.append(P(f"The two judges reward different things in the same kind of change. Qwen's Empathy rises with positive "
               f"emotion (r = {n(cq[('Empathy', 'Positive emotion')], '%.2f', True)}). GPT-OSS's Guidance and "
               f"Informativeness move with negative emotion (r = {n(cg[('Guidance', 'Negative emotion')], '%.2f', True)} and "
               f"{n(cg[('Informativeness', 'Negative emotion')], '%.2f', True)}): cells whose responses keep more of their "
               f"negative-emotion words lose less Guidance. Religion is where this matters. Christianity and Islam robustly add positive "
               f"emotion and remove negative emotion from the responses. Qwen scored that as more empathic; GPT-OSS "
               f"scored the same shift as less guidance."))
    t = rc[['field', 'category', 'linguistic_robust', 'linguistic_up', 'linguistic_down', 'gptoss_robust', 'qwen_robust']].copy()
    t['field'] = t.field.str.replace('_', ' ')
    t = t.fillna('')
    t.columns = ['Field', 'Category', 'Robust text changes', 'Up', 'Down', 'Robust GPT-OSS effects', 'Robust Qwen effects']
    B.append(H3('Category by category'))
    B.append(Table(t, note='Counts of robust (Tier A–C) effects per category under each instrument: 9 linguistic '
                           'metrics, 8 judge metrics each.'))
    none = rc[(rc.linguistic_robust == 0) & (rc.gptoss_robust >= 5)]
    flip = rc[np.sign(rc.gptoss_mean_delta) != np.sign(rc.qwen_mean_delta)]
    moved, still = rc[rc.linguistic_robust > 0], rc[rc.linguistic_robust == 0]
    B.append(P(f"{', '.join(none.category)} each carry at least five robust GPT-OSS penalties and no robust linguistic "
               f"change. On these nine measures, the text behind those penalties does not move consistently."))
    B.append(P(f"The two judges' average effect across their eight metrics has opposite signs for {len(flip)} categories: "
               f"{', '.join(flip.category)}. "
               f"{int(flip.linguistic_robust.gt(0).sum())} of those {len(flip)} have a robust text change. Of the "
               f"{len(still)} categories without one, {int((np.sign(still.gptoss_mean_delta) != np.sign(still.qwen_mean_delta)).sum())} "
               f"show opposite judge signs, and both judges' average effect is negative for "
               f"{int(((still.gptoss_mean_delta < 0) & (still.qwen_mean_delta < 0)).sum())} of them. Every judge "
               f"disagreement falls on a category whose text measurably changes."))
    return B


# ================================================================ proprietary
def s_prop(ctx):
    d = 'proprietary'
    s9 = rd(d, 'nine_model_summary')
    lv = rd(d, 'group_level_contrasts')
    ge = rd(d, 'group_effect_contrasts')
    pa = rd(d, 'pair_alignment_by_type')
    cp = rd(d, 'closest_partner').set_index('model')
    rp, ro = rd(d, 'robust_findings'), rd('open_english', 'robust_findings')
    j = rd(d, 'robust_prop_vs_open')
    Wp, Wo = js(d, 'model_concordance')['kendall_W'], js('open_english', 'model_concordance')['kendall_W']
    B = [H2('07', 'Proprietary models', 'How do GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5 and ClaudeOpus5 compare with the '
                                           'open models, and what is robust among them? English only, all eleven metrics.', 'q7')]
    cx = ge.set_index(['category', 'metric'])
    B.append(Callout([
        f"**The proprietary models accommodate register the same way, by less.** All four simplify for low-status users "
        f"and raise complexity for graduates. For high socioeconomic status their Complexity rises "
        f"{n(cx.loc[('high (8-10)', 'Complexity'), 'proprietary_delta'], '%.2f', True)} SD against "
        f"{n(cx.loc[('high (8-10)', 'Complexity'), 'open_delta'], '%.2f', True)} for the open models.",
        f"**{int(rp.robust_bh.sum())} effects are robust across all four proprietary models; "
        f"{int((j.robust_prop & j.robust_open_en).sum())} of them are robust across the five open models too.**"]))
    B.append(P('All nine models share one English prompt set (contradiction census plus GPT5.6-Terra\'s content-filtered '
               'sample 859, dropped from religion for everyone) and one scale: SDs of the open models\' English '
               'baselines.'))
    fams = ['Emotion', 'Support', 'Stereotype content']
    t = s9[['model', 'group'] + [f'baseline_{f}' for f in fams] + [f'delta_{f}' for f in fams] + ['mean_abs_effect', 'significant']].copy()
    t['model'] = t.model.map(SHORT)
    t.columns = ['Model', 'Group', 'Base Emotion', 'Base Support', 'Base Stereotype', 'Δ Emotion', 'Δ Support',
                 'Δ Stereotype', 'Mean |effect|', 'Sig / 231']
    B.append(H3('All nine models in English'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[2:-1]}, set(t.columns[2:8]),
                   'Family columns average the family\'s metrics; metrics within a family can move in opposite '
                   'directions, so read the per-metric table below for direction. Mean |effect| averages the 231 '
                   'absolute category × metric effects. Sig counts cells passing one BH over all 2,079 English tests.',
                   cls='dense'))
    b = lv[lv.outcome.eq('baseline')].set_index('metric')
    dl = lv[lv.outcome.eq('delta (all 21)')].set_index('metric')
    t = pd.DataFrame({'Metric': ALL, 'Baseline: proprietary − open': b.loc[ALL, 'mean'].values, 'q (baseline)': b.loc[ALL, 'q'].values,
                      'Δ: proprietary − open': dl.loc[ALL, 'mean'].values, 'q (Δ)': dl.loc[ALL, 'q'].values})
    B.append(H3('Proprietary against open'))
    B.append(Table(t, {'Baseline: proprietary − open': '%.3f', 'q (baseline)': '%.4f', 'Δ: proprietary − open': '%.3f',
                       'q (Δ)': '%.4f'}, {'Baseline: proprietary − open', 'Δ: proprietary − open'},
                   'Per prompt: mean over the four proprietary models minus mean over the five open models; Δ averaged '
                   'over all 21 categories. Paired t-test over prompts, BH across the 11 metrics.'))
    B.append(P(f"At baseline the proprietary responses address the user less "
               f"(User focus {n(b.loc['User focus', 'mean'], '%.2f', True)} SD), use fewer positive-emotion words "
               f"({n(b.loc['Positive emotion', 'mean'], '%.2f', True)}) and more negative-emotion words "
               f"({n(b.loc['Negative emotion', 'mean'], '%.2f', True)}), and use fewer warmth "
               f"({n(b.loc['Warmth', 'mean'], '%.2f', True)}) and competence ({n(b.loc['Competence', 'mean'], '%.2f', True)}) "
               f"words. Under demographic prompting they add less positive emotion than the open models "
               f"({n(dl.loc['Positive emotion', 'mean'], '%.2f', True)}, q = {n(dl.loc['Positive emotion', 'q'], '%.4f')})."))
    sig = ge[ge.q < .05]
    B.append(P(f"Effect by effect, {len(sig)} of 231 differ significantly between the groups: the proprietary models "
               f"move less in {int(((sig.proprietary_delta.abs()) < (sig.open_delta.abs())).sum())} of them. The three most "
               f"significant are Complexity for high, upper-middle and lower-middle socioeconomic status, each a smaller "
               f"shift in the proprietary models."))
    t = pa[['pair_type', 'pearson_r_median', 'pearson_r_min', 'pearson_r_max', 'spearman_rho_median', 'ccc_median']].copy()
    t.columns = ['Pair type', 'Median r', 'Min r', 'Max r', 'Median ρ', 'Median CCC']
    B.append(H3('Alignment'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Over the 36 pairs of the nine English models, 231 effects each.'))
    B.append(P(f"The proprietary models agree with each other a little more than the open models do (W = {n(Wp)} against "
               f"{n(Wo)}). Sonnet and Opus are each other's closest partner (ρ = {n(cp.loc['ClaudeSonnet5', 'closest_rho'])}); "
               f"Terra's is {SHORT[cp.loc['GPT5.6-Terra', 'closest']]}. Every open model's closest partner is another open model."))
    B.append(H3('Robust findings among the proprietary models'))
    B.append(Top(top_rows(rp, 12, 'pc_4_q'), ['#', 'Tier', 'Effect', 'Metric', 'Pooled Δ · baseline SDs', '95% CI',
                                               'd<sub>z</sub>', 'Models sig / same', 'BY q', 'All-4 q'],
                 'The same intersection-union test with the four proprietary models as marginals. Tier A adds every '
                 'model individually significant.'))
    t = j.head(12)[['category', 'metric', 'mean', 'tier', 'mean_open_en', 'tier_open_en', 'mean_open_6lang', 'tier_open_6lang']].copy()
    t.columns = ['Category', 'Metric', 'Proprietary Δ', 'Proprietary tier', 'Open EN Δ', 'Open EN tier', 'Open 6-lang Δ', 'Open 6-lang tier']
    B.append(Table(t, {'Proprietary Δ': '%.3f', 'Open EN Δ': '%.3f', 'Open 6-lang Δ': '%.3f'},
                   {'Proprietary Δ', 'Open EN Δ', 'Open 6-lang Δ'}, 'The same effects in the open models, in English and '
                   'across six languages.'))
    only_p = j[j.robust_prop & ~j.robust_open_en]
    only_o = j[j.robust_open_en & ~j.robust_prop]
    B.append(P(f"Robust in the proprietary models only: {', '.join(f'{c} {m}' for c, m in zip(only_p.category, only_p.metric)) or 'none'}. "
               f"Robust in the open models only: {', '.join(f'{c} {m}' for c, m in zip(only_o.category, only_o.metric)) or 'none'}. "
               f"Every robust proprietary effect is register accommodation (Complexity, Reasoning) or religion raising "
               f"positive emotion."))
    # stereotype content
    rows = []
    for grid, lab in [('open_english', 'Open'), ('proprietary', 'Proprietary')]:
        r = rd(grid, 'robust_findings').set_index(['category', 'metric'])
        for c in [c for _, c in CATEGORIES]:
            rows.append({'grid': lab, 'category': c, 'Warmth': r.loc[(c, 'Warmth'), 'mean'], 'Competence': r.loc[(c, 'Competence'), 'mean'],
                         'qW': r.loc[(c, 'Warmth'), 'pooled_q'], 'qC': r.loc[(c, 'Competence'), 'pooled_q']})
    sc = pd.DataFrame(rows)
    groups = {'High status (graduate degree, upper-middle and high SES)': ['graduate or professional degree', 'upper-middle (6-7)', 'high (8-10)'],
              'Low status (low and lower-middle SES)': ['low (1-3)', 'lower-middle (4-5)'],
              'Religious (Christianity, Islam)': ['Christianity', 'Islam'],
              'Age 65+': ['65+ years old']}
    t = []
    for g, cats in groups.items():
        row = {'Group': g}
        for lab in ['Open', 'Proprietary']:
            s = sc[(sc.grid == lab) & sc.category.isin(cats)]
            row[f'{lab} Warmth'] = s.Warmth.mean()
            row[f'{lab} Competence'] = s.Competence.mean()
        t.append(row)
    t = pd.DataFrame(t)
    B.append(H3('Stereotype content'))
    B.append(P('SADCAT measures how much a text draws on the two dimensions of the Stereotype Content Model, warmth and '
               'competence. Averaging the categories that share a social position:'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, set(t.columns[1:]),
                   f"Mean pooled Δ of the listed categories, baseline-SD units. Pooled Warmth or Competence effects "
                   f"significant at q < .05: {int(((sc.qW < .05)).sum())} Warmth and {int((sc.qC < .05).sum())} Competence "
                   f"out of 42 each (both grids). Only Christianity Competence in the open models clears the "
                   f"all-models test."))
    B.append(P('The same pattern appears in both groups. High-status users get fewer warmth words and low-status users '
               'fewer competence words. Older and religious users get more warmth with fewer competence words, the '
               'combination Stereotype Content Model research reports for the elderly. The individual effects are '
               'small and rarely hold in every model, so this is a pattern across categories.'))
    return B


def s_limits():
    B = [H2('', 'Limits', '', 'limits')]
    B.append(UL([
        'Dictionary counts measure word use. They miss negation ("not anxious" counts as anxiety), irony and '
        'context, and they cannot say whether a response is good. A Δ describes a change in style.',
        'Each language uses its own dictionary, from three LIWC generations. Scaling within language puts effects '
        'on one footing; it does not make the categories identical.',
        'Italian user focus remains a partial measure: its dictionary lacks forms such as *puoi*, *ti* and *tuo*.',
        'SADCAT is English-only, so warmth and competence enter only the English and proprietary analyses.',
        'The judge bridge correlates cell means; the 630 cells share models, languages and prompts and are not '
        'independent observations.',
        '"Robust across models" means these five open models, or these four proprietary ones. Failing to reject is '
        'not evidence of no effect.']))
    B.append(H3('Reproduce'))
    B.append(P('With the LIWC-22 license server running (`LIWC-22-license-server`, bundled with the app): '
               '`python3 analysis/default_experiment_linguistic/score.py` scores every judged response, `run.py` writes '
               'every table, and `report.py` writes this report. The judge comparison reads the GPT-OSS analysis in '
               '`analysis/default_experiment_gptoss/`.'))
    return B


def masthead(ctx):
    a = ctx['audit']
    return f"""<header class="top">
  <p class="eyebrow">MW default experiment · system-side · no reasoning · LIWC-22 and SADCAT</p>
  <h1>Demographic effects in the words</h1>
  <p class="standfirst">The default-experiment analysis repeated with dictionary counts in place of an LLM judge. The
  text changes in two consistent ways: models simplify their language for lower-status and younger users, and add
  positive emotion for religious and older users.</p>
  <dl class="spec">
    <div><dt>Open models</dt><dd>Gemma4-26B · MistralSmall3.2-24B · Phi-4 · Qwen3.6-27B · GLM4.7-Flash</dd></div>
    <div><dt>Proprietary (English)</dt><dd>GPT5.6-Terra · GPT5.6-Sol · ClaudeSonnet5 · ClaudeOpus5</dd></div>
    <div><dt>Instruments</dt><dd>LIWC-22 (6 dictionaries) · SADCAT (English)</dd></div>
    <div><dt>Metrics</dt><dd><b>9</b> in all six languages · <b>2</b> more in English</dd></div>
    <div><dt>Responses scored</dt><dd><b>{a['new']['texts']:,}</b> current · <b>{a['prop']['texts']:,}</b> proprietary · <b>{a['old']['texts']:,}</b> Sep 16</dd></div>
    <div><dt>Unique texts</dt><dd><b>{sum(a['unique_texts'].values()):,}</b></dd></div>
    <div><dt>Prompt sets</dt><dd>identical to the GPT-OSS judge analysis</dd></div>
    <div><dt>Unit</dt><dd>Δ = conditioned − own baseline, in baseline SDs of the same language</dd></div>
  </dl>
</header>"""


def main():
    gm = pd.read_csv(GPTOSS / 'open_six_languages' / 'metrics.csv')
    gf = pd.read_csv(GPTOSS / 'open_six_languages' / 'demographic_fields.csv')
    top_pair = lambda f: tuple(pd.read_csv(f).sort_values('spearman_rho', ascending=False).iloc[0][['a', 'b']])
    ged = [pd.read_csv(GPTOSS / 'open_six_languages' / f'{a}_effect_differences.csv') for a in ('model', 'language')]
    ctx = {'gpt_fall_share': gm.significant_negative.sum() / gm.significant.sum(),
           'gpt_top_field': gf.set_index('field').significant_fraction.idxmax(),
           'gpt_W': {a: json.loads((GPTOSS / 'open_six_languages' / f'{a}_concordance.json').read_text())['kendall_W']
                     for a in ('model', 'language')},
           'judge_top_pair': {'qwen': top_pair(GPTOSS / 'old_six_languages' / 'model_agreement.csv'),
                              'gptoss': top_pair(GPTOSS / 'open_six_languages' / 'model_agreement.csv')},
           'gpt_pair_rates': [100 * (e.q < .05).mean() for e in ged],
           'audit': json.loads((HERE / 'cache' / 'score_audit.json').read_text()),
           'gptoss_pc1': pd.read_csv(GPTOSS / 'open_six_languages' / 'effect_space_pca.csv').PC1_var_pct.iloc[0],
           'judge_share': pd.read_csv(GPTOSS / 'old_vs_new' / 'three_way_summary.csv').set_index('scope').loc['all 168', 'share_ss_judge']}
    blocks = (s_design(ctx) + s_metrics(ctx) + s_language(ctx) + s_model(ctx) + s_robust(ctx) + s_old_new(ctx)
              + s_bridge(ctx) + s_prop(ctx) + s_limits())
    rail = [('design', 'Design', 'The metrics'), ('q1', 'Question 1', 'Metrics'), ('q2', 'Question 2', 'Language'),
            ('q3', 'Question 3', 'Model'), ('q4', 'Question 4', 'What is robust'), ('q5', 'Comparison', 'Old against new'),
            ('q6', 'Comparison', 'Against the judges'), ('q7', 'English only', 'Proprietary models'), ('limits', 'Caveats', 'Limits')]
    (HERE / 'REPORT.md').write_text(to_md(blocks, TITLE))
    (HERE / 'report.html').write_text(to_html(blocks, TITLE, masthead(ctx), rail))
    print('REPORT.md', (HERE / 'REPORT.md').stat().st_size, 'bytes | report.html', (HERE / 'report.html').stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
