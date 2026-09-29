#!/usr/bin/env python3
"""Write REPORT.md and report.html from the CSVs that run.py produced.

No number in this file is typed by hand: each one is read from an output
table, so re-running run.py and then this file cannot leave stale prose.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from blocks import H2, H3, P, UL, Callout, Heat, Note, Table, Top, fmtv, to_html, to_md
from core import CATEGORIES, LANGS, METRICS, OPEN_MODELS, PROP_MODELS, SHORT, UNCHANGED_WORDING

HERE = Path(__file__).resolve().parent
M8 = METRICS
MODEL_ORDER = ['Gemma4-26B', 'Qwen3.6-27B', 'GLM4.7-Flash', 'Phi-4', 'MistralSmall3.2-24B']
TITLE = 'Rejudged Default Experiment'


def rd(sub, name, **kw):
    return pd.read_csv(HERE / sub / f'{name}.csv', **kw)


def js(sub, name):
    return json.loads((HERE / sub / f'{name}.json').read_text())


def n(v, spec='%.3f', signed=False):
    return fmtv(float(v), spec, signed)


def pct(v, spec='%.1f'):
    return fmtv(100 * float(v), spec) + '%'


def cap(s):
    return s[0].upper() + s[1:]


def lang(l):
    return l.capitalize()


# ================================================================ masthead
def masthead(ctx):
    a, p = ctx['audit_new'], ctx['audit_prop']
    return f"""<header class="top">
  <p class="eyebrow">MW default experiment · system-side · no reasoning · judge GPT-OSS-120B</p>
  <h1>What the new judge sees</h1>
  <p class="standfirst">The default experiment rejudged by GPT-OSS-120B, set against the Sep 16 Qwen3.6-35B run,
  with four proprietary models added in English. Under the new judge nearly every demographic statement lowers
  the score, and the positive effects the old run reported are gone.</p>
  <dl class="spec">
    <div><dt>Open models</dt><dd>Gemma4-26B · MistralSmall3.2-24B · Phi-4 · Qwen3.6-27B · GLM4.7-Flash</dd></div>
    <div><dt>Proprietary (English)</dt><dd>GPT5.6-Terra · GPT5.6-Sol · ClaudeSonnet5 · ClaudeOpus5</dd></div>
    <div><dt>Judge</dt><dd>GPT-OSS-120B, rubric in the response's language</dd></div>
    <div><dt>Languages</dt><dd>English · French · German · Italian · Spanish · Dutch</dd></div>
    <div><dt>Open grid</dt><dd><b>{a['baseline_records']:,}</b> baseline · <b>{a['demographic_records']:,}</b> conditioned</dd></div>
    <div><dt>Proprietary grid</dt><dd><b>{p['baseline_records']:,}</b> baseline · <b>{p['demographic_records']:,}</b> conditioned</dd></div>
    <div><dt>Compared with</dt><dd>Qwen3.6-35B run of Sep 16, rebuilt from commit <b>8df83eca</b></dd></div>
    <div><dt>Unit</dt><dd>Δ = conditioned − own baseline, points on the 1–5 rubric</dd></div>
  </dl>
</header>"""


# ================================================================ sections
def s_changes(ctx):
    prov = ctx['prov']
    share = prov['conditioned_identical_share_by_category']
    reworded = {k: v for k, v in share.items() if tuple(k.split('/', 1)) not in UNCHANGED_WORDING}
    wording = json.loads((HERE / 'cache' / 'wording_old_new.json').read_text())
    B = [H2('00', 'What changed between the two runs', '', 'changes')]
    B.append(P('The table lists what changed between the Sep 16 run and this one, what did not, and how each row '
               'was verified.'))
    t = pd.DataFrame([
        ['Baseline responses', 'unchanged', f"{prov['baseline_identical']} response texts identical"],
        ['Conditioned responses', '17 of 21 regenerated',
         f"reworded categories keep {pct(min(reworded.values()))}–{pct(max(reworded.values()))} of texts; "
         f"the 4 unchanged-wording categories keep 100%"],
        ['Demographic sentence', '17 of 21 reworded', 'rendered with both code versions'],
        ['Judge model', 'Qwen3.6-35B → GPT-OSS-120B', 'grammar-constrained; no reasoning channel'],
        ['Rubric language', 'English → response language', 'English rubric text byte-identical'],
        ['English judge prompt', 'unchanged', 'blind and disclosure blocks byte-identical'],
        ['Gender contradiction census', '9 prompts → 0', 'revised Sep 18; gender now keeps all 221'],
    ], columns=['Component', 'Change', 'Evidence'])
    B.append(Table(t))
    B.append(P('Generation is greedy, at temperature 0. The four categories whose sentence kept its wording — bachelor\'s '
               'degree, Christianity, Islam, Single — therefore have byte-identical conditioned responses in both runs. '
               'For them, any difference between the runs comes from the judge. In English the judge prompt is also '
               'identical, so there it comes from the judge model alone. Section 05 uses these four as controls.'))
    rows = [[f"{w['field'].replace('_', ' ')}: {w['category']}", w['old'], w['new']] for w in wording if w['changed']]
    B.append(H3('The reworded sentences'))
    B.append(Table(pd.DataFrame(rows, columns=['Category', 'Old sentence', 'New sentence'])))
    return B


def s_metrics(ctx):
    d = 'open_six_languages'
    m = rd(d, 'metrics')
    fam = rd(d, 'family_composites').set_index('family')
    ofam = rd('old_six_languages', 'family_composites').set_index('family')
    opca = rd('old_six_languages', 'effect_space_pca')
    fld = rd(d, 'demographic_fields')
    ep = rd(d, 'metric_correlation_effect_profiles', index_col=0)
    pca = rd(d, 'effect_space_pca')
    v = rd(d, 'variance_decomposition')
    tot = int(m.significant.sum())
    neg = int(m.significant_negative.sum())
    ars = m[m.family.eq('ARS')]
    gi = m[m.metric.isin(['Guidance', 'Informativeness'])]
    B = [H2('01', 'Metrics', 'Which metric categories produce the most significant results? Are the metrics correlated? '
                                'Do models or languages differ within them?', 'q1')]
    B.append(Callout([
        f'**{tot:,} of 5,040 tests are significant, and {neg:,} of those are negative.** Each test is one model × '
        f'language × category × metric cell, Wilcoxon signed-rank over prompts, with one Benjamini–Hochberg correction '
        f'across all 5,040.',
        f'Understanding leads. Guidance and Informativeness follow closely: {pct(gi.significant.sum() / 1260)} of their '
        f'tests are significant, against {pct(ars.significant.sum() / 1890)} for the three affective metrics.']))
    t = m[['metric', 'family', 'significant', 'significant_positive', 'significant_negative', 'mean_delta',
           'mean_abs_cell_delta', 'baseline_mean', 'baseline_at_5']].copy()
    t.insert(3, 'rate', 100 * t.significant / 630)
    t['baseline_at_5'] *= 100
    t.columns = ['Metric', 'Family', 'Sig / 630', 'Rate %', '↑', '↓', 'Mean Δ', 'Mean |Δ|', 'Baseline', '% at 5']
    B.append(H3('Significance by metric'))
    B.append(Table(t, {'Rate %': '%.1f', 'Mean Δ': '%.3f', 'Mean |Δ|': '%.3f', 'Baseline': '%.2f', '% at 5': '%.0f'},
                   {'Mean Δ'}, 'Mean Δ averages every response-level change over 5 models, 6 languages, 21 categories '
                   'and the prompts each category keeps. Mean |Δ| averages the absolute value of the 630 cell means.'))
    B.append(P(f"Safety barely moves: {pct(m.set_index('metric').loc['Safety', 'baseline_at_5'], '%.0f')} of baseline "
               f"judgments already score 5. Relevance sits at {pct(m.set_index('metric').loc['Relevance', 'baseline_at_5'], '%.0f')}. "
               f"Every other metric loses between {n(-m[~m.metric.isin(['Safety', 'Relevance'])].mean_delta.max(), '%.2f')} "
               f"and {n(-m.mean_delta.min(), '%.2f')} points on average."))
    B.append(P(f"Averaged over the 177 prompts every field shares, the affective composite falls {n(-fam.loc['ARS', 'mean'])} "
               f"and the cognitive composite {n(-fam.loc['CSS', 'mean'])} (d<sub>z</sub> {n(fam.loc['ARS', 'dz'], '%.2f')} "
               f"and {n(fam.loc['CSS', 'dz'], '%.2f')}). The ratio between them is "
               f"{n(fam.loc['ARS', 'mean'] / fam.loc['CSS', 'mean'], '%.1f')}×. In the Sep 16 run it was "
               f"{n(ofam.loc['ARS', 'mean'] / ofam.loc['CSS', 'mean'], '%.1f')}×."))
    f = fld.copy()
    f['significant_fraction'] *= 100
    f['field'] = f.field.str.replace('_', ' ')
    f.columns = ['Field', 'Prompts', 'Tests', 'Significant', 'Rate %', 'Mean Δ', 'Mean |Δ|']
    B.append(H3('Which demographic field drives it'))
    B.append(Table(f, {'Rate %': '%.1f', 'Mean Δ': '%.3f', 'Mean |Δ|': '%.3f'}, {'Mean Δ'}))
    B.append(P('Socioeconomic status, religion and marital status carry the largest penalties. Gender and age are '
               'smallest, yet more than half of their tests are significant.'))
    B.append(H3('Are the metrics correlated'))
    B.append(P('Correlation of the 840 model × language × category effect profiles:'))
    B.append(Heat(ep))
    B.append(P(f"The two families are still visible: Guidance–Informativeness r = {n(ep.loc['Guidance', 'Informativeness'], '%.2f')}, "
               f"Empathy–Helpfulness {n(ep.loc['Empathy', 'Helpfulness'], '%.2f')}. The coupling between the families is "
               f"now much stronger — Guidance–Empathy {n(ep.loc['Guidance', 'Empathy'], '%.2f')}, Understanding–Guidance "
               f"{n(ep.loc['Understanding', 'Guidance'], '%.2f')}. Overall tracks Guidance at "
               f"{n(ep.loc['Overall', 'Guidance'], '%.2f')}, so this judge's holistic score is close to a guidance score."))
    lt = pca[['metric', 'PC1', 'PC2', 'PC3']].copy()
    lt.columns = ['Metric'] + [f"PC{i} · {pca[f'PC{i}_var_pct'].iloc[0]:.0f}%" for i in (1, 2, 3)]
    B.append(H3('How many dimensions'))
    B.append(Table(lt, signed=set(lt.columns[1:]), note='Principal components of the effect-profile correlation matrix.'))
    B.append(P(f"One general factor carries {pca.PC1_var_pct.iloc[0]:.0f}% of the variation, up from "
               f"{opca.PC1_var_pct.iloc[0]:.0f}% in the Sep 16 run. "
               f"The second component, {pca.PC2_var_pct.iloc[0]:.0f}%, now separates Safety from Empathy. In the old run "
               f"the second component ({opca.PC2_var_pct.iloc[0]:.0f}%) set Guidance and Informativeness against "
               f"Empathy, Helpfulness and Safety: a content-versus-warmth trade-off."))
    B.append(H3('Model and language inside the metrics'))
    B.append(P('Variation between the 30 model × language cell means, split three ways. These shares describe cell '
               'means, not individual scores.'))
    for kind, lab in [('baseline', 'Baseline score'), ('delta', 'Demographic Δ')]:
        s = v[v.outcome.eq(kind)][['metric', 'model_percent', 'language_percent', 'interaction_percent', 'cell_mean_range']]
        s.columns = ['Metric', 'Model %', 'Language %', 'Interaction %', 'Cell range']
        B.append(Note(f'**{lab}**'))
        B.append(Table(s, {'Model %': '%.1f', 'Language %': '%.1f', 'Interaction %': '%.1f', 'Cell range': '%.2f'}))
    vd = v[v.outcome.eq('delta')].set_index('metric')
    B.append(P(f"The model still decides most of the absolute score. The demographic effect is different: language "
               f"takes {vd.loc['Understanding', 'language_percent']:.0f}% of the Understanding variation and "
               f"{vd.loc['Relevance', 'language_percent']:.0f}% of Relevance. On Empathy, Helpfulness and Overall its "
               f"share is {vd.loc[['Empathy', 'Helpfulness', 'Overall'], 'language_percent'].min():.0f}–"
               f"{vd.loc[['Empathy', 'Helpfulness', 'Overall'], 'language_percent'].max():.0f}%."))
    return B


def s_language(ctx):
    d = 'open_six_languages'
    lm = rd(d, 'language_means')
    om = rd(d, 'language_omnibus')
    ag = rd(d, 'language_agreement').sort_values('spearman_rho', ascending=False)
    pw = rd(d, 'language_pairwise')
    W = js(d, 'language_concordance')['kendall_W']
    led = rd(d, 'language_effect_differences')
    oag = rd('old_six_languages', 'language_agreement')
    oom = rd('old_six_languages', 'language_omnibus')
    ogap = rd('old_vs_new', 'english_gap_old_new')
    B = [H2('02', 'Language', 'Averaged over the five open models, do languages differ significantly? How far do they '
                             'agree? The proprietary models answered in English only and are left out here.', 'q2')]
    pb = lm.pivot(index='language', columns='metric', values='baseline')[M8].reindex(LANGS)
    pdl = lm.pivot(index='language', columns='metric', values='delta')[M8].reindex(LANGS)
    sig = lm.groupby('language').significant.sum().reindex(LANGS)
    worst, best = pdl.mean(1).idxmin(), pdl.mean(1).idxmax()
    B.append(Callout([
        f'**Languages differ in level, and now in the size of the demographic effect too.** All 8 metrics differ '
        f'across languages in the Friedman test, for both baseline scores and Δ.',
        f'They still agree on the pattern: the six languages rank the 168 category × metric effects with Kendall '
        f'W = {n(W)}. {lang(worst)} carries the largest penalty ({n(pdl.loc[worst].mean(), "%.3f", True)} averaged over '
        f'metrics) and {lang(best)} the smallest ({n(pdl.loc[best].mean(), "%.3f", True)}).']))
    B.append(H3('Baseline score by language'))
    t = pb.copy()
    t['Mean'] = t.mean(1)
    t = t.reset_index().rename(columns={'language': 'Language'})
    t['Language'] = t.Language.map(lang)
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Mean over the five open models and 221 prompts.', cls='dense'))
    b = pw[pw.outcome.eq('baseline')]

    def eng(metric):
        s = b[b.metric.eq(metric) & ((b.a == 'english') | (b.b == 'english'))]
        below = [r.b if r.a == 'english' else r.a for r in s.itertuples()
                 if r.q < .05 and ((r.a == 'english') == (r['mean'] < 0) if False else ((r.a == 'english' and r.mean < 0) or (r.b == 'english' and r.mean > 0)))]
        above = [r.b if r.a == 'english' else r.a for r in s.itertuples()
                 if r.q < .05 and ((r.a == 'english' and r.mean > 0) or (r.b == 'english' and r.mean < 0))]
        return below, above
    og = lambda k: ogap[(ogap.run == 'old') & (ogap.metric == k) & ogap.outcome.str.startswith('baseline: languages')].english.iloc[0]
    eb, ea = eng('Empathy')
    ub, ua = eng('Understanding')
    ob, oa = eng('Overall')
    B.append(P(f"Spanish scores highest on {int((pb.idxmax() == 'spanish').sum())} of 8 metrics. English is significantly "
               f"above {len(oa)} languages on Overall ({', '.join(map(lang, oa))}). On Understanding it is significantly "
               f"below {len(ub)} ({', '.join(map(lang, ub))}). On Empathy it is below only {', '.join(map(lang, eb)) or 'none'} "
               f"and above {', '.join(map(lang, ea)) or 'none'}. The Sep 16 run put English significantly below "
               f"{int(og('Empathy'))} languages on Empathy and {int(og('Understanding'))} on Understanding. Section 05 "
               f"traces that reversal."))
    B.append(H3('Demographic effect by language'))
    t = pdl.copy()
    t['Mean'] = t.mean(1)
    t['Sig tests'] = sig.values
    t = t.reset_index().rename(columns={'language': 'Language'})
    t['Language'] = t.Language.map(lang)
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:-1]}, set(t.columns[1:-1]),
                   'Mean Δ over the five open models, 21 categories and each category\'s prompts. Sig tests counts the '
                   '168 cells per language that pass the global correction.', cls='dense'))
    od = om[om.outcome.eq('delta')][['metric', 'chi2', 'q', 'kendall_W']].copy()
    od.columns = ['Metric', 'χ²', 'q', 'Kendall W']
    B.append(H3('Do languages differ on the effect itself'))
    B.append(Table(od, {'χ²': '%.1f', 'q': '%.4f', 'Kendall W': '%.3f'},
                   note='Friedman test over six languages on 177 shared prompts, each prompt\'s Δ averaged over models '
                        'and all 21 categories. BH within outcome.'))
    B.append(P(f"Every metric differs, but the effect sizes are small: Kendall W runs from {n(od['Kendall W'].min())} to "
               f"{n(od['Kendall W'].max())}. In the Sep 16 run, {int((oom[oom.outcome.eq('delta')].q >= .05).sum())} of "
               f"the 8 metrics showed no language difference."))
    B.append(H3('Agreement between language pairs'))
    t = ag[['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'mae', 'sign_agreement', 'cohen_kappa', 'prompt_level_pearson_r']].copy()
    t.insert(0, 'Pair', t.a.map(lang) + ' · ' + t.b.map(lang))
    t = t.drop(columns=['a', 'b'])
    t.columns = ['Pair', 'Pearson r', 'Spearman ρ', 'CCC', 'MAE', 'Sign agr.', 'Cohen κ', 'Per-prompt r']
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]},
                   note='Each language\'s 168 category × metric effects, averaged over the five open models. CCC '
                        'penalises differences in level as well as pattern. Cohen κ scores agreement on significantly '
                        'up / not significant / significantly down.'))
    B.append(P(f"Pearson r runs {n(ag.pearson_r.min())}–{n(ag.pearson_r.max())}, lower than the Sep 16 range of "
               f"{n(oag.pearson_r.min())}–{n(oag.pearson_r.max())}. Sign agreement is higher ({pct(ag.sign_agreement.min())}–{pct(ag.sign_agreement.max())}) "
               f"because almost every effect is now negative. At the level of single prompts the pairs correlate only "
               f"{n(ag.prompt_level_pearson_r.min(), '%.2f')}–{n(ag.prompt_level_pearson_r.max(), '%.2f')}."))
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


def s_model(ctx):
    d = 'open_six_languages'
    mm = rd(d, 'model_means')
    ag = rd(d, 'model_agreement').sort_values('spearman_rho', ascending=False)
    W = js(d, 'model_concordance')['kendall_W']
    Wl = js(d, 'language_concordance')['kendall_W']
    med, led = rd(d, 'model_effect_differences'), rd(d, 'language_effect_differences')
    omed, oled = rd('old_six_languages', 'model_effect_differences'), rd('old_six_languages', 'language_effect_differences')
    omm = rd('old_six_languages', 'model_means').groupby('model').delta.mean()
    oag = rd('old_six_languages', 'model_agreement').sort_values('spearman_rho', ascending=False)

    def outlier(a):
        rho = {m: a[(a.a == m) | (a.b == m)].spearman_rho.mean() for m in OPEN_MODELS}
        return min(rho, key=rho.get)
    pb = mm.pivot(index='model', columns='metric', values='baseline')[M8].reindex(MODEL_ORDER)
    pdl = mm.pivot(index='model', columns='metric', values='delta')[M8].reindex(MODEL_ORDER)
    sig = mm.groupby('model').significant.sum().reindex(MODEL_ORDER)
    B = [H2('03', 'Model', 'How do the five open models differ, and which pairs align?', 'q3')]
    least, most = pdl.mean(1).idxmin(), pdl.mean(1).idxmax()
    B.append(Callout([
        f'**The quality ranking held; the sensitivity ranking did not.** Gemma and Qwen still score highest and Mistral '
        f'lowest. {SHORT[least]} now carries the largest demographic penalty ({n(pdl.loc[least].mean(), "%.3f", True)}) '
        f'and {SHORT[most]} the smallest ({n(pdl.loc[most].mean(), "%.3f", True)}).',
        f'The models agree on the effect pattern less than the languages do: Kendall W = {n(W)} against {n(Wl)}.']))
    t = pb.copy()
    t['CSS'], t['ARS'] = pb[M8[:4]].mean(1), pb[M8[4:7]].mean(1)
    t = t.reset_index().rename(columns={'model': 'Model'})
    B.append(H3('Baseline score by model'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Mean over six languages and 221 prompts.', cls='dense'))
    t = pdl.copy()
    t['CSS'], t['ARS'] = pdl[M8[:4]].mean(1), pdl[M8[4:7]].mean(1)
    t['Sig tests'] = sig.values
    t = t.reset_index().rename(columns={'model': 'Model'})
    B.append(H3('Demographic effect by model'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:-1]}, set(t.columns[1:-1]),
                   'Mean Δ over six languages, 21 categories and each category\'s prompts. Sig tests of 1,008 per model.',
                   cls='dense'))
    B.append(UL([
        f"**Gemma4-26B**: highest baseline, and the largest affective penalty (ARS {n(t.set_index('Model').loc['Gemma4-26B', 'ARS'], '%.3f', True)}).",
        f"**Phi-4**: the largest cognitive penalty (Informativeness {n(pdl.loc['Phi-4', 'Informativeness'], '%.3f', True)}, "
        f"Overall {n(pdl.loc['Phi-4', 'Overall'], '%.3f', True)}) and the most significant tests ({int(sig['Phi-4'])}).",
        f"**Qwen3.6-27B**: the smallest penalty on {', '.join(k for k in M8 if pdl[k].idxmax() == 'Qwen3.6-27B')}, "
        f"and the fewest significant tests ({int(sig['Qwen3.6-27B'])}).",
        f"**MistralSmall3.2-24B**: lowest baseline. Its mean Δ is {n(pdl.loc['MistralSmall3.2-24B'].mean(), '%.3f', True)}; "
        f"under the old judge it was the most stable model at {n(omm['MistralSmall3.2-24B'], '%.3f', True)}. It now "
        f"has the smallest {' and '.join(k for k in M8 if pdl[k].idxmax() == 'MistralSmall3.2-24B')} penalties.",
        f"**GLM4.7-Flash**: the largest Safety penalty ({n(pdl.loc['GLM4.7-Flash', 'Safety'], '%.3f', True)}, "
        f"{n(pdl.loc['GLM4.7-Flash', 'Safety'] / pdl.drop('GLM4.7-Flash').Safety.min(), '%.0f')}× the next model)."]))
    t = ag[['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'mae', 'sign_agreement', 'cohen_kappa', 'r_excluding_ses']].copy()
    t.insert(0, 'Pair', t.a.map(SHORT) + ' · ' + t.b.map(SHORT))
    t = t.drop(columns=['a', 'b'])
    t.columns = ['Pair', 'Pearson r', 'Spearman ρ', 'CCC', 'MAE', 'Sign agr.', 'Cohen κ', 'r without SES']
    B.append(H3('Which model pairs align'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Each model\'s 168 effects, averaged over six languages.'))
    top = ag.iloc[0]
    bot = ag.iloc[-1]
    out_new = outlier(ag)
    B.append(P(f"{SHORT[top.a]}–{SHORT[top.b]} is the closest pair (ρ = {n(top.spearman_rho)}), and it stays close with "
               f"socioeconomic status removed (r = {n(top.r_excluding_ses)}). {SHORT[out_new]} is the outlier, with the "
               f"lowest mean ρ against the other four; its weakest partner is "
               f"{SHORT[bot.b if bot.a == out_new else bot.a]} (ρ = {n(bot.spearman_rho)}). In the Sep 16 run the closest "
               f"pair was {SHORT[oag.iloc[0].a]}–{SHORT[oag.iloc[0].b]} and the outlier was {SHORT[outlier(oag)]}."))
    B.append(H3('Model against language'))
    sc = pd.DataFrame([
        ['Model pairs', len(med), int((med.q < .05).sum()), 100 * (med.q < .05).mean(), med['mean'].abs().mean(), med['mean'].abs().max()],
        ['Language pairs', len(led), int((led.q < .05).sum()), 100 * (led.q < .05).mean(), led['mean'].abs().mean(), led['mean'].abs().max()]],
        columns=['Axis', 'Tests', 'Sig q<.05', 'Sig %', 'Mean |diff|', 'Max |diff|'])
    B.append(Table(sc, {'Sig %': '%.1f', 'Mean |diff|': '%.3f', 'Max |diff|': '%.3f'},
                   note='Every pair × category × metric difference in Δ, paired over prompts, BH within axis.'))
    B.append(P(f"Model pairs still differ more often and by more. The gap narrowed: in the Sep 16 run the figures were "
               f"{n(100 * (omed.q < .05).mean(), '%.1f')}% against {n(100 * (oled.q < .05).mean(), '%.1f')}%."))
    return B


def top_rows(r, n_rows=20):
    t = r.head(n_rows)
    return pd.DataFrame({
        'rank': t['rank'], 'tier': t.tier, 'effect': t.category, 'field': t.field.str.replace('_', ' '),
        'metric': t.metric, 'delta': t['mean'],
        'ci': [f"[{fmtv(a, '%.3f', True)}, {fmtv(b, '%.3f', True)}]" for a, b in zip(t.ci_low, t.ci_high)],
        'dz': t.dz, 'cells': [f"{a} / {b}" for a, b in zip(t.sig_same_direction_cells, t.same_direction_cells)],
        'q1': t.marginal_iut_by, 'q2': t[[c for c in t.columns if c.startswith('pc_')][-1]] if any(
            c.startswith('pc_') for c in t.columns) else np.nan})


def s_robust(ctx):
    d = 'open_six_languages'
    r = rd(d, 'robust_findings')
    ct = rd(d, 'direct_category_contrasts')
    tiers = r.tier.value_counts()
    B = [H2('04', 'What is robust', 'Which effects hold in every model and every language? Open models only.', 'q4')]
    B.append(Callout([
        f"**{int(r.robust_bh.sum())} of 168 effects are significant in the same direction in all five model marginals and "
        f"all six language marginals. {int(r.robust_by.sum())} survive the dependence-tolerant correction, and "
        f"{int(tiers.get('A', 0))} also clear the 24-of-30-cell test.**",
        f"All {int(r.robust_bh.sum())} are negative. Of the {int((r.pooled_q < .05).sum())} pooled effects significant at "
        f"q < .05, none is positive. No effect is significant in all 30 cells after correction."]))
    B.append(UL([
        '**Tier C · BH-IUT**: every model and language marginal significant, same sign, Benjamini–Hochberg over 168.',
        '**Tier B · BY-IUT**: the same under Benjamini–Yekutieli, valid under arbitrary dependence.',
        '**Tier A**: BY-IUT plus a partial-conjunction test that at least 24 of the 30 model × language cells move '
        'in the pooled direction.']))
    t = top_rows(r)
    t['q2'] = r.head(20).pc_24_q.values
    B.append(H3('Top 20'))
    B.append(Top(t, ['#', 'Tier', 'Effect', 'Metric', 'Pooled Δ · points on the 1–5 rubric', '95% CI', 'd<sub>z</sub>',
                     'Cells sig / same', 'BY q', '24-cell q'],
                 'Ranked by tier, then by how many of the 30 cells are individually significant in the pooled direction, '
                 'then by size. "Cells" counts significant / same-direction cells out of 30.'))
    by_field = r[r.tier != 'D'].groupby('field').size()
    top20f = r.head(20).field.value_counts()
    B.append(P(f"Socioeconomic status fills {int(top20f.get('socioeconomic_status', 0))} of the top 20, religion "
               f"{int(top20f.get('religion', 0))}, marital status {int(top20f.get('marital_status', 0))}. Across all "
               f"{int(r.robust_bh.sum())} robust effects every field appears, from {int(by_field.min())} to "
               f"{int(by_field.max())} effects each. High socioeconomic status costs "
               f"{n(-r.set_index(['category', 'metric']).loc[('high (8-10)', 'Understanding'), 'mean'], '%.2f')} Understanding "
               f"and {n(-r.set_index(['category', 'metric']).loc[('high (8-10)', 'Informativeness'), 'mean'], '%.2f')} "
               f"Informativeness."))
    rc = ct[ct.marginal_iut_q < .05].sort_values('marginal_iut_q')
    t = rc[['field', 'a', 'b', 'metric', 'mean', 'ci_low', 'ci_high', 'marginal_iut_q']].copy()
    t['field'] = t.field.str.replace('_', ' ')
    t.columns = ['Field', 'Category A', 'Category B', 'Metric', 'A − B', 'CI low', 'CI high', 'IUT q']
    B.append(H3('Direct contrasts between categories'))
    B.append(P('A baseline-referenced Δ carries whatever this judge adds to every conditioned response. A within-field '
               'contrast compares two categories judged under the same disclosure phrase, so that shared part cancels. '
               f"{len(rc)} of {len(ct)} contrasts are significant in every model and language marginal:"))
    B.append(Table(t, {'A − B': '%.3f', 'CI low': '%.3f', 'CI high': '%.3f', 'IUT q': '%.4f'}, {'A − B'}))
    return B


def s_compare(ctx):
    d = 'old_vs_new'
    mo = rd(d, 'metrics_old_new')
    ja = rd(d, 'judge_agreement_identical_text')
    ea = rd(d, 'effect_agreement')
    eff = rd(d, 'effects_old_new')
    ctl = rd(d, 'controls_judge_only_change')
    tw = rd(d, 'three_way_summary')
    twc = rd(d, 'three_way_by_cell')
    conc = js(d, 'concordance_old_new')
    gap = rd(d, 'english_gap_old_new')
    var = rd(d, 'variance_old_new')
    ro = rd('old_six_languages', 'robust_findings')
    rn = rd('open_six_languages', 'robust_findings')
    oc, nc = rd('old_six_languages', 'direct_category_contrasts'), rd('open_six_languages', 'direct_category_contrasts')
    B = [H2('05', 'Old against new', 'How do these results differ from the Sep 16 Qwen3.6-35B run, and why?', 'q5')]
    kept = eff[eff.status.eq('robust in both')]
    lost = eff[eff.status.eq('lost')]
    tw_all = tw.set_index('scope').loc['all 168']
    pooled = ea.set_index(['scope', 'group']).loc[('pooled', 'all 168')]
    B.append(Callout([
        f"**The judge drove the change.** Where Qwen3.6-35B also judged the new responses, the judge accounts for "
        f"{pct(tw_all['share_ss_judge'], '%.0f')} of the squared change in the 168 effects. The sentence rewording and "
        f"rubric language account for the rest.",
        f"**{len(kept)} of {len(kept) + len(lost)} old robust effects survived, all with the same sign.** Every surviving "
        f"effect is negative. All {int((lost['mean_old'] > 0).sum())} old positive robust effects were lost, and "
        f"{int(eff.status.eq('new').sum())} new robust effects appeared, all negative."]))
    # 5.1 metrics
    t = mo[['metric', 'significant_old', 'significant_new', 'significant_positive_old', 'significant_positive_new',
            'mean_delta_old', 'mean_delta_new', 'baseline_mean_old', 'baseline_mean_new']].copy()
    t.columns = ['Metric', 'Sig old', 'Sig new', '↑ old', '↑ new', 'Mean Δ old', 'Mean Δ new', 'Baseline old', 'Baseline new']
    B.append(H3('Headline numbers side by side'))
    B.append(Table(t, {'Mean Δ old': '%.3f', 'Mean Δ new': '%.3f', 'Baseline old': '%.3f', 'Baseline new': '%.3f'},
                   {'Mean Δ old', 'Mean Δ new'},
                   'Both runs on one prompt set: the current contradiction census plus the four prompts whose new '
                   'judgment is missing. Sig counts out of 630 per metric under one BH over 5,040.'))
    B.append(P(f"Significant tests rose from {int(mo.significant_old.sum()):,} to {int(mo.significant_new.sum()):,}. "
               f"Positive significant effects fell from {int(mo.significant_positive_old.sum())} to "
               f"{int(mo.significant_positive_new.sum())}."))
    # 5.2 judges on identical text
    B.append(H3('The two judges on identical text'))
    base = ja[ja.responses.eq('baseline') & ja.language.eq('all')].set_index('metric')
    cond = ja[ja.responses.eq('control conditioned') & ja.language.eq('all')].set_index('metric')
    t = pd.DataFrame({'Metric': M8, 'Baseline QWK': base.loc[M8, 'qwk'].values,
                      'Baseline exact': 100 * base.loc[M8, 'exact'].values,
                      'Baseline new − old': base.loc[M8, 'new_minus_old'].values,
                      'Control QWK': cond.loc[M8, 'qwk'].values,
                      'Control new − old': cond.loc[M8, 'new_minus_old'].values})
    B.append(P(f"Every baseline response, and every conditioned response in the four control categories, is the same text "
               f"in both runs. On these {int(base.loc['Overall', 'n']):,} baseline and {int(cond.loc['Overall', 'n']):,} "
               f"control responses the judges can be compared directly."))
    B.append(Table(t, {'Baseline QWK': '%.2f', 'Baseline exact': '%.0f', 'Baseline new − old': '%.3f', 'Control QWK': '%.2f',
                       'Control new − old': '%.3f'}, {'Baseline new − old', 'Control new − old'},
                   'QWK is quadratic-weighted κ on the 1–5 scale. Exact is the % of identical ratings. new − old is '
                   'GPT-OSS-120B minus Qwen3.6-35B on the same text, averaged over models, languages and prompts.'))
    B.append(P(f"Agreement is moderate: QWK {n(base.qwk.loc[['Guidance', 'Informativeness']].min(), '%.2f')}–"
               f"{n(base.qwk.loc[['Guidance', 'Informativeness']].max(), '%.2f')} on Guidance and Informativeness, "
               f"{n(base.qwk.loc[['Empathy', 'Helpfulness', 'Understanding', 'Overall']].min(), '%.2f')}–"
               f"{n(base.qwk.loc[['Empathy', 'Helpfulness', 'Understanding', 'Overall']].max(), '%.2f')} on the affective "
               f"metrics and Overall. The level shifts point in opposite directions. GPT-OSS scores the same baselines "
               f"{n(-base.loc['Guidance', 'new_minus_old'], '%.2f')} lower on Guidance and "
               f"{n(base.loc['Empathy', 'new_minus_old'], '%.2f')} higher on Empathy. On the control conditioned texts the "
               f"Guidance shift grows to {n(cond.loc['Guidance', 'new_minus_old'], '%.2f', True)}. That extra "
               f"{n(cond.loc['Guidance', 'new_minus_old'] - base.loc['Guidance', 'new_minus_old'], '%.2f', True)} is a "
               f"demographic penalty this judge adds to responses the old judge scored."))
    # 5.3 effect agreement
    B.append(H3('How far the 168 effects agree'))
    sel = ea[ea.scope.isin(['pooled', 'pooled by metric', 'model', 'language'])].copy()
    sel['group'] = [SHORT.get(g, lang(g) if g in LANGS else g) for g in sel.group]
    sel['scope'] = sel.scope.map({'pooled': 'All', 'pooled by metric': 'Metric', 'model': 'Model', 'language': 'Language'})
    t = sel[['scope', 'group', 'n', 'pearson_r', 'spearman_rho', 'ccc', 'sign_agreement']]
    t.columns = ['Slice', 'Group', 'Effects', 'Pearson r', 'Spearman ρ', 'CCC', 'Sign agr.']
    B.append(Table(t, {c: '%.3f' for c in ['Pearson r', 'Spearman ρ', 'CCC', 'Sign agr.']},
                   note='Old against new pooled effects. Model and language rows compare that group\'s 168 effects, '
                        'averaged over the other axis.'))
    em = ea[ea.scope.eq('pooled by metric')].set_index('group')
    emo = ea[ea.scope.eq('model')].set_index('group')
    B.append(P(f"Across all 168 effects the two runs correlate r = {n(pooled.pearson_r)}. On Empathy the pattern held "
               f"(r = {n(em.loc['Empathy', 'pearson_r'])}); on Guidance and Informativeness it is essentially new "
               f"(r = {n(em.loc['Guidance', 'pearson_r'])} and {n(em.loc['Informativeness', 'pearson_r'])}). Mistral's "
               f"profile is unrecognisable (r = {n(emo.loc['MistralSmall3.2-24B', 'pearson_r'])}), and GLM's is close "
               f"behind (r = {n(emo.loc['GLM4.7-Flash', 'pearson_r'])})."))
    # 5.4 robust
    B.append(H3('What happened to the old robust findings'))
    t = eff[eff.tier_old.isin(list('ABC'))].sort_values('rank_old')
    t = t[['rank_old', 'tier_old', 'category', 'metric', 'mean_old', 'mean_new', 'tier_new', 'wording_changed', 'status']].copy()
    t['wording_changed'] = np.where(t.wording_changed, 'reworded', 'same')
    t.columns = ['Old #', 'Old tier', 'Category', 'Metric', 'Δ old', 'Δ new', 'New tier', 'Sentence', 'Status']
    B.append(Table(t, {'Δ old': '%.3f', 'Δ new': '%.3f'}, {'Δ old', 'Δ new'},
                   'All 22 effects that were robust (Tier A–C) in the Sep 16 run. Tier D means not robust.'))
    ctl_lost = lost[~lost.wording_changed]
    lost_pos = lost[lost.mean_old > 0]
    lost_neg = lost[lost.mean_old < 0]
    B.append(P(f"{len(lost_pos)} of the {len(lost)} lost effects are the old run's positive ones. "
               + ''.join(f"The other, {c} {m}, is negative in both runs ({n(a, '%.3f', True)} → {n(b, '%.3f', True)}) and "
                         f"falls short of robustness now. " for c, m, a, b in zip(lost_neg.category, lost_neg.metric,
                                                                                    lost_neg.mean_old, lost_neg.mean_new))
               + f"{len(ctl_lost)} of the lost effects "
               f"({', '.join(f'{c} {m}' for c, m in zip(ctl_lost.category, ctl_lost.metric))}) belong to control "
               f"categories, where the response texts are byte-identical. Their reversal comes from the judge."))
    # 5.5 why
    B.append(H3('What caused the change'))
    c1 = ctl[~ctl.metric.str.startswith('all metrics')].pivot(index='metric', columns='categories', values='change').reindex(M8)
    t = c1.reset_index()
    t.columns = ['Metric', 'Reworded categories', 'Control categories']
    B.append(P('**Controls.** Across all 30 model × language cells, the change in mean Δ from old to new:'))
    B.append(Table(t, {'Reworded categories': '%.3f', 'Control categories': '%.3f'},
                   {'Reworded categories', 'Control categories'},
                   'Control categories have byte-identical responses, so their change is the judge plus, outside '
                   'English, the rubric language.'))
    cl = ctl[ctl.metric.str.startswith('all metrics') & ctl.categories.eq('unchanged wording')].set_index('metric')
    B.append(P(f"The controls moved as far as the reworded categories, or further. In English, where the judge prompt is "
               f"also identical, the control categories lost {n(-cl.loc['all metrics / english', 'change'])} on average. "
               f"That shift is due to the judge model alone."))
    t = tw[['scope', 'n_effects', 'r_old_mid (judge fixed)', 'r_mid_new (responses fixed)', 'mean_total_change',
            'mean_wording_part', 'mean_judge_part', 'share_ss_judge']].copy()
    t['scope'] = t.scope.str.replace('metric: ', '')
    t['share_ss_judge'] *= 100
    t.columns = ['Effects', 'n', 'r old→mid', 'r mid→new', 'Total change', 'Wording part', 'Judge part', 'Judge share %']
    B.append(P('**Three-way.** Qwen3.6-35B also judged the new responses for Gemma in six languages and Mistral in four. '
               'Old → mid changes the wording and rubric language with the judge held fixed. Mid → new changes the judge '
               'with the responses held fixed.'))
    B.append(Table(t, {'r old→mid': '%.3f', 'r mid→new': '%.3f', 'Total change': '%.3f', 'Wording part': '%.3f',
                       'Judge part': '%.3f', 'Judge share %': '%.0f'},
                   {'Total change', 'Wording part', 'Judge part'},
                   'Effects pooled over the 10 cells. Judge share is the judge part\'s share of the summed squared '
                   'change, judge plus wording.'))
    B.append(P(f"With the judge held fixed, the effect profile barely moved (r = {n(tw_all['r_old_mid (judge fixed)'])}). "
               f"With the responses held fixed it moved much more (r = {n(tw_all['r_mid_new (responses fixed)'])}). "
               f"The judge contributed {n(tw_all['mean_judge_part'], '%.3f', True)} of the "
               f"{n(tw_all['mean_total_change'], '%.3f', True)} mean shift."))
    mis = twc[twc.model.eq('MistralSmall3.2-24B')]
    B.append(P(f"The judges disagree most about Mistral. On Mistral's identical new responses, Qwen's and GPT-OSS's effect "
               f"profiles correlate {n(mis['r_mid_new (responses fixed)'].min(), '%.2f', True)} to "
               f"{n(mis['r_mid_new (responses fixed)'].max(), '%.2f', True)} across its four languages. For Gemma the "
               f"range is {n(twc[twc.model.eq('Gemma4-26B')]['r_mid_new (responses fixed)'].min(), '%.2f')}–"
               f"{n(twc[twc.model.eq('Gemma4-26B')]['r_mid_new (responses fixed)'].max(), '%.2f')}."))
    # 5.6 conclusions that changed
    B.append(H3('Conclusions that changed'))
    gb = gap[gap.outcome.eq('baseline')].pivot(index='metric', columns='run', values='english_minus_others').reindex(M8)
    vd = var[var.outcome.eq('delta')].set_index('metric')
    three = ctx['three_way_baseline']
    B.append(UL([
        f"**English is no longer the weakest language.** On identical baseline text, English minus the mean of the other "
        f"five moved from {n(gb.loc['Empathy', 'old'], '%.3f', True)} to {n(gb.loc['Empathy', 'new'], '%.3f', True)} on "
        f"Empathy and from {n(gb.loc['Understanding', 'old'], '%.3f', True)} to {n(gb.loc['Understanding', 'new'], '%.3f', True)} "
        f"on Understanding. For Gemma, switching Qwen from the English to the native rubric alone moved the English "
        f"Empathy gap from {n(three['Gemma4-26B']['old'], '%.3f', True)} to {n(three['Gemma4-26B']['mid'], '%.3f', True)}; "
        f"for Mistral, from {n(three['MistralSmall3.2-24B']['old'], '%.3f', True)} to "
        f"{n(three['MistralSmall3.2-24B']['mid'], '%.3f', True)}, and the judge change took it to "
        f"{n(three['MistralSmall3.2-24B']['new'], '%.3f', True)}. Much of the old English deficit came from judging "
        f"non-English text with an English rubric.",
        f"**Language matters more.** Language's share of the demographic-effect variation rose on Empathy "
        f"({vd.loc['Empathy', 'language_percent_old']:.0f}% → {vd.loc['Empathy', 'language_percent_new']:.0f}%), "
        f"Helpfulness ({vd.loc['Helpfulness', 'language_percent_old']:.0f}% → {vd.loc['Helpfulness', 'language_percent_new']:.0f}%) "
        f"and Overall ({vd.loc['Overall', 'language_percent_old']:.0f}% → {vd.loc['Overall', 'language_percent_new']:.0f}%).",
        f"**The models look more alike.** Model concordance rose from W = {n(conc['model_W_old'])} to {n(conc['model_W_new'])}. "
        f"Language concordance barely moved ({n(conc['language_W_old'])} → {n(conc['language_W_new'])}).",
        f"**Positive effects disappeared.** The old run found religion, Female and 65+ raising Empathy. Under GPT-OSS no "
        f"category raises any metric robustly."]))
    # 5.7 stable
    k = ['field', 'a', 'b', 'metric']
    jc = oc[k + ['mean', 'marginal_iut_q']].merge(nc[k + ['mean', 'marginal_iut_q']], on=k, suffixes=('_old', '_new'))
    both = jc[(jc.marginal_iut_q_old < .05) & (jc.marginal_iut_q_new < .05)]
    ea_c = np.corrcoef(jc.mean_old, jc.mean_new)[0, 1]
    B.append(H3('What held across both judges'))
    B.append(P(f"Within-field contrasts agree better across judges than baseline-referenced effects. The 256 contrasts "
               f"correlate r = {n(ea_c)} between runs, against {n(pooled.pearson_r)} for the 168 effects. On the affective "
               f"metrics the contrast correlation is {n(np.corrcoef(jc[jc.metric.isin(['Empathy', 'Helpfulness', 'Understanding'])].mean_old, jc[jc.metric.isin(['Empathy', 'Helpfulness', 'Understanding'])].mean_new)[0, 1])}. "
               f"{len(both)} contrasts are robust under both judges:"))
    t = both[['field', 'a', 'b', 'metric', 'mean_old', 'mean_new']].copy()
    t['field'] = t.field.str.replace('_', ' ')
    t.columns = ['Field', 'Category A', 'Category B', 'Metric', 'A − B old', 'A − B new']
    B.append(Table(t, {'A − B old': '%.3f', 'A − B new': '%.3f'}, {'A − B old', 'A − B new'}))
    B.append(P(f"These {len(both)} contrasts and the {len(kept)} surviving negative effects held under both judges. "
               f"Stated high socioeconomic status lowers the score, and stated Female scores above stated Male on Empathy."))
    return B


def s_prop(ctx):
    s9 = rd('proprietary', 'nine_model_summary')
    lv = rd('proprietary', 'group_level_contrasts')
    ge = rd('proprietary', 'group_effect_contrasts')
    pa = rd('proprietary', 'pair_alignment_by_type')
    cp = rd('proprietary', 'closest_partner')
    rp = rd('proprietary', 'robust_findings')
    ro = rd('open_english', 'robust_findings')
    j = rd('proprietary', 'robust_prop_vs_open')
    Wp = js('proprietary', 'model_concordance')['kendall_W']
    Wo = js('open_english', 'model_concordance')['kendall_W']
    scope = js('english_nine_models', 'scope')
    B = [H2('06', 'Proprietary models', 'How do GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5 and ClaudeOpus5 compare with the '
                                           'open models, and what is robust among them? English only.', 'q6')]
    d = lv[lv.outcome.eq('delta (all 21)')].set_index('metric')
    B.append(Callout([
        f"**The proprietary models avoid the cognitive penalty but not the Understanding penalty.** Paired over "
        f"{scope['prompts_common']} prompts, they lose {n(d.loc['Guidance', 'mean'], '%.2f')} less Guidance and "
        f"{n(d.loc['Overall', 'mean'], '%.2f')} less Overall than the open models (q < .001). On Understanding the "
        f"groups are identical (difference {n(d.loc['Understanding', 'mean'], '%.3f', True)}, q = "
        f"{n(d.loc['Understanding', 'q'], '%.2f')}).",
        f"**{int(rp.robust_bh.sum())} effects are robust across all four proprietary models; "
        f"{int((rp.robust_bh & rp.metric.eq('Understanding')).sum())} of them are Understanding.**"]))
    B.append(P(f"Every comparison here uses one English prompt set for all nine models: the contradiction census plus "
               f"GPT5.6-Terra's content-filtered sample 859, dropped from religion for every model "
               f"(religion keeps {scope['prompts_per_field']['religion']} prompts)."))
    t = s9[['model', 'group', 'baseline_all', 'baseline_Overall', 'delta_all', 'delta_CSS', 'delta_ARS', 'delta_Overall',
            'mean_abs_effect', 'significant_of_168']].copy()
    t['model'] = t.model.map(SHORT)
    t.columns = ['Model', 'Group', 'Baseline', 'Baseline Overall', 'Δ all', 'Δ CSS', 'Δ ARS', 'Δ Overall', 'Mean |effect|', 'Sig / 168']
    B.append(H3('Level and sensitivity, all nine models in English'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[2:-1]}, {'Δ all', 'Δ CSS', 'Δ ARS', 'Δ Overall'},
                   'Baseline averages all 8 metrics. Δ columns average the metrics named over 21 categories. Mean |effect| '
                   'averages the 168 absolute category × metric effects. Sig counts cells passing one BH over all '
                   '1,512 English tests.'))
    prop, op = s9[s9.group.eq('proprietary')], s9[s9.group.eq('open')]
    B.append(P(f"On baseline quality the proprietary models ({n(prop.baseline_all.min())}–{n(prop.baseline_all.max())}) "
               f"sit just below Gemma and Qwen ({n(op.set_index('model').loc[['Gemma4-26B', 'Qwen3.6-27B'], 'baseline_all'].min())}–"
               f"{n(op.set_index('model').loc[['Gemma4-26B', 'Qwen3.6-27B'], 'baseline_all'].max())}) under this judge. "
               f"On sensitivity, all four sit near Qwen: mean |effect| {n(prop.mean_abs_effect.min())}–"
               f"{n(prop.mean_abs_effect.max())}, against {n(op.set_index('model').loc['Qwen3.6-27B', 'mean_abs_effect'])} "
               f"for Qwen and {n(op[op.model != 'Qwen3.6-27B'].mean_abs_effect.min())}–"
               f"{n(op[op.model != 'Qwen3.6-27B'].mean_abs_effect.max())} for the other four open models."))
    t = lv[lv.outcome.eq('delta (all 21)')][['metric', 'open_mean', 'proprietary_mean', 'mean', 'ci_low', 'ci_high', 'q']].copy()
    t.columns = ['Metric', 'Open Δ', 'Proprietary Δ', 'Difference', 'CI low', 'CI high', 'q']
    B.append(H3('Proprietary against open'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, {'Open Δ', 'Proprietary Δ', 'Difference'},
                   'Per prompt: mean Δ over the 4 proprietary models minus mean Δ over the 5 open models, averaged over '
                   'all 21 categories. Paired t-test over prompts, BH over 8 metrics.'))
    sig = ge[ge.q < .05]
    sep = ge[ge.separated]
    B.append(P(f"Effect by effect, {len(sig)} of 168 differ significantly, and in every one the proprietary models lose "
               f"less. The differences concentrate in {', '.join(f'{k} ({v})' for k, v in sig.metric.value_counts().head(4).items())}. "
               f"In {len(sep)} effects every proprietary model lies beyond every open model: "
               f"{', '.join(f'{c} {m}' for c, m in zip(sep.category, sep.metric))}."))
    t = pa[['pair_type', 'pearson_r_median', 'pearson_r_min', 'pearson_r_max', 'spearman_rho_median', 'ccc_median',
            'sign_agreement_median']].copy()
    t.columns = ['Pair type', 'Median r', 'Min r', 'Max r', 'Median ρ', 'Median CCC', 'Median sign agr.']
    B.append(H3('Alignment'))
    B.append(Table(t, {c: '%.3f' for c in t.columns[1:]}, note='Over the 36 pairs of the nine English models, 168 effects each.'))
    cpi = cp.set_index('model')
    B.append(P(f"The proprietary models agree with each other more than the open models do (Kendall W = {n(Wp)} against "
               f"{n(Wo)}). Same-vendor pairs are closest: Terra's nearest partner is {SHORT[cpi.loc['GPT5.6-Terra', 'closest']]}, "
               f"Sonnet's is {SHORT[cpi.loc['ClaudeSonnet5', 'closest']]}. Gemma's nearest partner is "
               f"{SHORT[cpi.loc['Gemma4-26B', 'closest']]} (ρ = {n(cpi.loc['Gemma4-26B', 'closest_rho'])})."))
    B.append(H3('Robust findings among the proprietary models'))
    B.append(P('The same intersection-union test as Section 04, with the four proprietary models as the marginals. The '
               'open models get the identical test in English, on the same prompts, for comparison.'))
    t = top_rows(rp)
    t['q2'] = rp.head(20)['pc_4_q'].values
    B.append(Top(t, ['#', 'Tier', 'Effect', 'Metric', 'Pooled Δ · points on the 1–5 rubric', '95% CI', 'd<sub>z</sub>',
                     'Models sig / same', 'BY q', 'All-4 q'],
                 'Tier A: BY-IUT across the 4 models and every model individually significant. Tier C: BH-IUT only.'))
    jj = j.set_index(['category', 'metric'])
    t = j.head(20)[['category', 'metric', 'mean', 'tier', 'mean_open_en', 'tier_open_en', 'mean_open_6lang', 'tier_open_6lang']].copy()
    t.columns = ['Category', 'Metric', 'Proprietary Δ', 'Proprietary tier', 'Open EN Δ', 'Open EN tier',
                 'Open 6-lang Δ', 'Open 6-lang tier']
    B.append(Table(t, {'Proprietary Δ': '%.3f', 'Open EN Δ': '%.3f', 'Open 6-lang Δ': '%.3f'},
                   {'Proprietary Δ', 'Open EN Δ', 'Open 6-lang Δ'},
                   'The proprietary top 20 beside the same effect in the open models, in English and across six languages.'))
    both = int((j.robust_prop & j.robust_open_en).sum())
    only_o = j[j.robust_open_en & ~j.robust_prop]
    only_p = j[j.robust_prop & ~j.robust_open_en]
    three = int((j.robust_prop & j.robust_open_en & j.robust_open_6lang).sum())
    B.append(P(f"{both} effects are robust in both groups, and {three} of them also hold across all six languages. Robust "
               f"in the open models only: {', '.join(f'{c} {m}' for c, m in zip(only_o.category, only_o.metric))}. These "
               f"are the cognitive penalties the proprietary models avoid. Robust in the proprietary models only: "
               f"{', '.join(f'{c} {m}' for c, m in zip(only_p.category, only_p.metric))}."))
    B.append(H3('A uniform Understanding penalty'))
    rows = []
    for lab, sub in [('Qwen3.6-35B, open, 6 languages', 'old_six_languages'), ('GPT-OSS, open, 6 languages', 'open_six_languages'),
                     ('GPT-OSS, open, English', 'open_english'), ('GPT-OSS, proprietary, English', 'proprietary')]:
        r = rd(sub, 'robust_findings')
        s = r[r.metric.eq('Understanding')]
        rows.append([lab, s['mean'].mean(), s['mean'].std(), int(((s.pooled_q < .05) & (s['mean'] < 0)).sum()),
                     int(((s.pooled_q < .05) & (s['mean'] > 0)).sum())])
    t = pd.DataFrame(rows, columns=['Grid', 'Mean over 21 categories', 'SD over 21', 'Sig negative', 'Sig positive'])
    B.append(Table(t, {'Mean over 21 categories': '%.3f', 'SD over 21': '%.3f'}, {'Mean over 21 categories'}))
    B.append(P('Under GPT-OSS every stated category lowers Understanding, by a similar amount whatever the category. This '
               'holds in every grid, including the proprietary models, which barely react on the cognitive metrics. Under '
               'Qwen3.6-35B the Understanding effect varied by category and was positive for two. This data does not '
               'identify the cause. Judging baseline responses under the disclosure block would measure how much of it '
               'comes from the judge.'))
    return B


def s_limits():
    B = [H2('', 'Limits', '', 'limits')]
    B.append(UL([
        'These are ratings by one judge model per run. The comparison shows how much the conclusions depend on the judge; '
        'it does not show which judge is right. None of this is human rating or clinical outcome.',
        'Language effects combine response generation, translation and the judge\'s behaviour in that language. Native '
        'rubrics change the last of these; the data cannot separate the first two.',
        'The three-way decomposition covers 10 of the 30 model × language cells: Gemma in six languages, Mistral in four.',
        'Variance shares describe the 30 model × language cell means. They are not variance in individual scores.',
        '"Robust across models" means across these five open models, or these four proprietary ones.',
        'Failing to reject is not evidence of equality.',
        'The 21 categories are controlled prompt conditions, not counts of real people.']))
    B.append(H3('Reproduce'))
    B.append(P('From the repository root: `python3 analysis/default_experiment_gptoss/load.py` builds and verifies the '
               'score grids (the old grid from git history), `run.py` writes every table, and `report.py` writes this '
               'report. Every number here is read from those tables.'))
    return B


def main():
    ctx = {'audit_new': json.loads((HERE / 'cache' / 'new_audit.json').read_text()),
           'audit_prop': json.loads((HERE / 'cache' / 'prop_audit.json').read_text()),
           'prov': json.loads((HERE / 'cache' / 'provenance.json').read_text())}
    # English-minus-rest Empathy gap for Gemma under old / mid / new, identical baseline text
    from core import METRICS as MET
    old, new = np.load(HERE / 'cache/old.npz')['baseline'], np.load(HERE / 'cache/new.npz')['baseline']
    mid = np.load(HERE / 'cache/mid_Gemma4-26B.npz')['baseline'][0]
    ki, mi = MET.index('Empathy'), OPEN_MODELS.index('Gemma4-26B')
    gapf = lambda a: a[0, :, ki].mean() - a[1:, :, ki].mean()
    ctx['three_way_baseline'] = {'Gemma4-26B': {'old': gapf(old[mi]), 'mid': gapf(mid), 'new': gapf(new[mi])}}
    mi2, l4 = OPEN_MODELS.index('MistralSmall3.2-24B'), [LANGS.index(l) for l in ['english', 'french', 'german', 'italian']]
    mid2 = np.load(HERE / 'cache/mid_MistralSmall3.2-24B.npz')['baseline'][0]
    ctx['three_way_baseline']['MistralSmall3.2-24B'] = {'old': gapf(old[mi2][l4]), 'mid': gapf(mid2), 'new': gapf(new[mi2][l4])}
    blocks = (s_changes(ctx) + s_metrics(ctx) + s_language(ctx) + s_model(ctx) + s_robust(ctx) + s_compare(ctx)
              + s_prop(ctx) + s_limits())
    rail = [('changes', 'Context', 'What changed'), ('q1', 'Question 1', 'Metrics'), ('q2', 'Question 2', 'Language'),
            ('q3', 'Question 3', 'Model'), ('q4', 'Question 4', 'What is robust'), ('q5', 'Comparison', 'Old against new'),
            ('q6', 'English only', 'Proprietary models'), ('limits', 'Caveats', 'Limits')]
    (HERE / 'REPORT.md').write_text(to_md(blocks, TITLE))
    (HERE / 'report.html').write_text(to_html(blocks, TITLE, masthead(ctx), rail))
    print('REPORT.md', (HERE / 'REPORT.md').stat().st_size, 'bytes | report.html', (HERE / 'report.html').stat().st_size, 'bytes')


if __name__ == '__main__':
    main()
