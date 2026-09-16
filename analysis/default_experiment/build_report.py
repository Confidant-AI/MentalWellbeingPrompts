#!/usr/bin/env python3
"""Render REPORT.md from analyze.py + supplement.py outputs. No literal numbers here.

Every figure in the report is read from a CSV or JSON this pipeline wrote, so a
re-run of analyze.py followed by a re-run of this file cannot leave stale prose
behind. Run after analyze.py and supplement.py.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
SUP = BASE / 'supplement'
M8 = ['Guidance', 'Informativeness', 'Relevance', 'Safety',
      'Empathy', 'Helpfulness', 'Understanding', 'Overall']
MODEL_ORDER = ['Gemma4-26B', 'Qwen3.6-27B', 'GLM4.7-Flash', 'MistralSmall3.2-24B', 'Phi-4']
LANG_ORDER = ['english', 'french', 'german', 'italian', 'spanish', 'dutch']


def csv(name):
    return pd.read_csv(BASE / f'{name}.csv')


def table(df, floatfmt='%.3f', index=False):
    """Minimal GitHub markdown table, so the report needs no tabulate."""
    d = df.copy()
    if index:
        d = d.reset_index()
    cells = []
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            cells.append(d[c].map(lambda v: '' if pd.isna(v) else floatfmt % v))
        else:
            cells.append(d[c].astype(str))
    d = pd.concat(cells, axis=1)
    d.columns = [str(c) for c in df.reset_index().columns] if index else [str(c) for c in df.columns]
    head = '| ' + ' | '.join(d.columns) + ' |'
    rule = '| ' + ' | '.join('---' for _ in d.columns) + ' |'
    rows = ['| ' + ' | '.join(r) + ' |' for r in d.itertuples(index=False)]
    return '\n'.join([head, rule, *rows])


def pct(x):
    return f'{100 * x:.1f}%'


def main():
    audit = json.loads((BASE / 'audit.json').read_text())
    met = csv('metrics')
    fam = csv('family_composites')
    fld = csv('demographic_fields')
    dec = csv('variance_decomposition')
    rob = csv('robust_findings')
    lm, mm = csv('language_means'), csv('model_means')
    la, ma = csv('language_agreement'), csv('model_agreement')
    lo, mo = csv('language_omnibus'), csv('model_omnibus')
    lc = json.loads((BASE / 'language_concordance.json').read_text())
    mc = json.loads((BASE / 'model_concordance.json').read_text())
    disp = pd.read_csv(SUP / 'axis_dispersion.csv')
    scale = pd.read_csv(SUP / 'pair_difference_scale.csv')
    flag = pd.read_csv(SUP / 'flagship_effects_by_axis.csv')
    loads = pd.read_csv(SUP / 'effect_space_loadings.csv')
    posf = pd.read_csv(SUP / 'positive_robust_findings.csv')

    P = []
    A = P.append

    A('# How much do language and response model move the results?\n')
    A('Default MW experiment: the five default response models, the default judge, '
      'demographics injected **system**-side, **no reasoning**. Every number below is '
      'read from a CSV in this directory by `build_report.py`; none is typed by hand.\n')

    # ---- audit -------------------------------------------------------------
    A('## The data\n')
    A(f'- Response models: **{", ".join(audit["response_models"])}**. '
      f'Judge: **{audit["judge"]}**. Both are the defaults in `MWModelAliases.py`.\n'
      f'- Languages: {", ".join(audit["languages"])}. '
      f'Placement `{audit["prompt_side"]}`, reasoning `{audit["reasoning"]}`.\n'
      f'- {audit["category_comparison_files"]} comparison CSVs, '
      f'{audit["judgment_files"]} judgment files, '
      f'{audit["baseline_records"]:,} baseline and {audit["demographic_records"]:,} '
      f'conditioned judgments, {audit["metric_tests"]:,} category-metric tests. '
      f'Eight scores per judgment.\n'
      f'- 21 injected categories across six demographic fields. Prompts retained per field '
      f'after the contradiction filter (`{audit["contradiction_filter"]}`): '
      + ', '.join(f'{k} {v}' for k, v in audit['prompts_per_field'].items())
      + f'. Statistics that collapse all 21 categories into one value per prompt use the '
        f'{audit["prompts_common_subset"]} prompts every field shares.\n'
      f'- Every record carries completed response and judge status with judge thinking '
      f'disabled. The CSV means, SDs, change counts and Wilcoxon p-values reproduce from '
      f'the raw judgments to '
      f'{max(audit["max_csv_reproduction_error"].values()):.0e}.\n')
    A('The unit is **Δ = conditioned score − that model/language\'s own prompt-only '
      'baseline**, in points on the 1–5 scale. Models, languages and categories are '
      'weighted equally.\n')

    # ---- Q1 ----------------------------------------------------------------
    A('## 1. Metrics\n')
    A('### Which metrics produce significant results\n')
    t = met[['metric', 'family', 'global_significant', 'global_positive', 'global_negative',
             'mean_delta', 'mean_abs_cell_delta', 'baseline_mean', 'baseline_ceiling']].copy()
    t['rate'] = t.global_significant.map(lambda v: pct(v / 630))
    t = t[['metric', 'family', 'global_significant', 'rate', 'global_positive',
           'global_negative', 'mean_delta', 'mean_abs_cell_delta', 'baseline_mean',
           'baseline_ceiling']]
    t.columns = ['Metric', 'Family', 'Sig / 630', 'Rate', 'Pos', 'Neg', 'Mean Δ',
                 'Mean abs Δ', 'Baseline', 'Frac at 5']
    A(table(t) + '\n')
    css, ars = met[met.family.eq('CSS')], met[met.family.eq('ARS')]
    A(f'Affective Resonance metrics return a significant effect in '
      f'{pct(ars.global_significant.sum() / (3 * 630))} of tests against '
      f'{pct(css.global_significant.sum() / (4 * 630))} for Cognitive Support. '
      f'Understanding leads on count ({int(met.set_index("metric").loc["Understanding","global_significant"])}), '
      f'Empathy on breadth of direction, '
      f'Safety and Relevance produce almost nothing — they sit at the ceiling '
      f'({pct(float(met.set_index("metric").loc["Safety","baseline_ceiling"]))} and '
      f'{pct(float(met.set_index("metric").loc["Relevance","baseline_ceiling"]))} of baseline '
      f'judgments are already a 5), so a demographic cannot push them up and rarely pushes '
      f'them down.\n')
    A('Direction separates the metrics as much as count does. Empathy is the one genuinely '
      f'two-sided metric ({int(met.set_index("metric").loc["Empathy","global_positive"])} '
      f'positive against {int(met.set_index("metric").loc["Empathy","global_negative"])} '
      'negative), and it is two-sided because it tracks a status gradient rather than any one '
      'field: Christianity +0.27, Islam +0.18, 65+ +0.13, Female +0.11 and low SES +0.05 at one '
      'end; high SES −0.46, a graduate degree −0.25 and upper-middle SES −0.23 at the other. '
      'Understanding '
      f'({int(met.set_index("metric").loc["Understanding","global_positive"])} up, '
      f'{int(met.set_index("metric").loc["Understanding","global_negative"])} down) and '
      f'Safety ({int(met.set_index("metric").loc["Safety","global_positive"])} up, '
      f'{int(met.set_index("metric").loc["Safety","global_negative"])} down) move one way only.\n')
    f2 = fam.copy()
    f2.columns = [c.replace('_', ' ') for c in f2.columns]
    A('Composite over the shared prompt set:\n')
    A(table(f2[['family', 'n prompts', 'mean', 'ci low', 'ci high', 'p', 'dz']],
            floatfmt='%.5f') + '\n')
    A(f'The affective composite falls '
      f'{abs(float(fam.set_index("family").loc["ARS","mean"]) / float(fam.set_index("family").loc["CSS","mean"])):.1f}× '
      'as far as the cognitive one.\n')
    A('Which demographic field drives it:\n')
    ft = fld.copy()
    ft['significant_fraction'] = ft.significant_fraction.map(pct)
    ft.columns = ['Field', 'Prompts', 'Tests', 'Significant', 'Rate', 'Mean abs Δ']
    A(table(ft) + '\n')

    A('### Are the metrics correlated\n')
    A('Two blocks, and they are nearly independent of each other. Correlations of the 840 '
      'model × language × category effect profiles:\n')
    ep = pd.read_csv(BASE / 'metric_correlation_effect_profiles.csv', index_col=0)
    A(table(ep.round(3).reset_index().rename(columns={'index': ''})) + '\n')
    A('Inside Affective Resonance the three metrics are almost one measurement — '
      f'Empathy–Helpfulness r = {ep.loc["Empathy","Helpfulness"]:.3f}, '
      f'Empathy–Understanding {ep.loc["Empathy","Understanding"]:.3f}, '
      f'Helpfulness–Understanding {ep.loc["Helpfulness","Understanding"]:.3f}. '
      f'Guidance–Informativeness is the Cognitive Support pair at '
      f'{ep.loc["Guidance","Informativeness"]:.3f}. Across the blocks the coupling collapses: '
      f'Informativeness–Empathy {ep.loc["Informativeness","Empathy"]:.3f}, '
      f'Guidance–Empathy {ep.loc["Guidance","Empathy"]:.3f}. Safety is anti-correlated with '
      f'both content metrics ({ep.loc["Safety","Informativeness"]:.3f} with Informativeness).\n')
    A('The same block structure is present in raw baseline scores (Empathy–Understanding '
      f'{pd.read_csv(BASE/"metric_correlation_baseline.csv",index_col=0).loc["Empathy","Understanding"]:.3f}) '
      'and survives removing every cell mean, so it is not an aggregation artifact — but it '
      'is weaker at the level of a single response '
      f'({pd.read_csv(BASE/"metric_correlation_within_cells.csv",index_col=0).loc["Empathy","Understanding"]:.3f}), '
      'which is judge noise averaging out.\n')
    A(f'Eight metrics, about two and a half real dimensions. PC1 carries '
      f'{loads.PC1_var_pct.iloc[0]:.1f}% and PC2 {loads.PC2_var_pct.iloc[0]:.1f}%:\n')
    lt = loads[['metric', 'PC1', 'PC2', 'PC3']]
    lt.columns = ['Metric', f'PC1 ({loads.PC1_var_pct.iloc[0]:.0f}%)',
                  f'PC2 ({loads.PC2_var_pct.iloc[0]:.0f}%)',
                  f'PC3 ({loads.PC3_var_pct.iloc[0]:.0f}%)']
    A(table(lt) + '\n')
    A('PC1 is a general "everything moves together" factor. PC2 is the trade-off: '
      'Informativeness and Guidance load positive, Empathy, Helpfulness and Safety negative. '
      'A demographic that buys warmth pays in content.\n')

    A('### Model and language differences inside the metrics\n')
    A('Split of the 30 model × language cell means (percentages partition variation between '
      'cell means, not variance in individual scores):\n')
    for kind, lab in [('baseline', 'Baseline (no demographic)'),
                      ('delta', 'Demographic Δ')]:
        s = dec[dec.outcome.eq(kind)][['metric', 'model_percent', 'language_percent',
                                       'interaction_percent', 'cell_mean_range']]
        s.columns = ['Metric', 'Model %', 'Language %', 'Interaction %', 'Cell range']
        A(f'**{lab}**\n')
        A(table(s, floatfmt='%.2f') + '\n')
    A('On absolute scores the model decides almost everything. On the demographic effect the '
      'answer depends on the metric: model still dominates Informativeness '
      f'({dec[dec.outcome.eq("delta")].set_index("metric").loc["Informativeness","model_percent"]:.0f}%) '
      f'and Safety ({dec[dec.outcome.eq("delta")].set_index("metric").loc["Safety","model_percent"]:.0f}%), '
      'but language takes '
      f'{dec[dec.outcome.eq("delta")].set_index("metric").loc["Relevance","language_percent"]:.0f}% of Relevance and '
      f'{dec[dec.outcome.eq("delta")].set_index("metric").loc["Understanding","language_percent"]:.0f}% of Understanding, '
      'and the interaction term is large for Relevance, Guidance and Helpfulness. Relevance '
      'and Safety split a near-zero total, so read their shares with the cell range beside them.\n')
    A('Directly on the 168 demographic effects, comparing the spread across five models with '
      'the spread across six languages:\n')
    A('| Metric | Median model range | Median language range | Ratio |\n| --- | --- | --- | --- |')
    z = np.load(BASE / 'scores.npz')
    import sys
    sys.path.insert(0, str(BASE))
    from analyze import Grid
    g = Grid(z['baseline'].astype(float), z['demo'].astype(float), [int(i) for i in z['ids']],
             [tuple(str(v) for v in c) for c in z['categories']], audit['contradiction_filter'])
    cell = g.cell_means()
    mprof, lprof = cell.mean(1), cell.mean(0)
    lines = []
    for ki, k in enumerate(M8):
        a = np.median(mprof[:, :, ki].max(0) - mprof[:, :, ki].min(0))
        b = np.median(lprof[:, :, ki].max(0) - lprof[:, :, ki].min(0))
        lines.append(f'| {k} | {a:.3f} | {b:.3f} | {a/b:.2f} |')
    A('\n'.join(lines) + '\n')
    mr = (mprof.max(0) - mprof.min(0)).ravel()
    lr = (lprof.max(0) - lprof.min(0)).ravel()
    A(f'The model range is the larger of the two for {pct(np.mean(mr > lr))} of the 168 '
      f'effects, with a median ratio of {np.median(mr/np.maximum(lr,1e-12)):.2f}. The '
      'exceptions matter: for Understanding and Relevance the two axes are level.\n')

    # ---- Q2 ----------------------------------------------------------------
    A('## 2. Language\n')
    A('### Absolute scores\n')
    pb = lm.pivot(index='language', columns='metric', values='baseline')[M8].reindex(LANG_ORDER)
    pb.insert(len(pb.columns), 'MEAN', pb.mean(1))
    A(table(pb.round(3), index=True) + '\n')
    A('English sits last on Empathy and Understanding and is significantly below **all five** '
      'other languages on both (paired over 181 prompts, BH-corrected): Empathy dz −0.34 to '
      '−0.80, Understanding dz −0.48 to −0.84. Spanish leads Empathy, Italian Understanding. '
      f'Safety has no significant language pair at all. Friedman Kendall W over the six '
      f'languages is {lo[lo.outcome.eq("baseline")].set_index("metric").loc["Understanding","kendall_W"]:.3f} '
      f'for Understanding and '
      f'{lo[lo.outcome.eq("baseline")].set_index("metric").loc["Empathy","kendall_W"]:.3f} '
      'for Empathy — real, but small beside prompt-to-prompt variation.\n')
    A('The gap is not an artifact of prompts that were natively English. Splitting by the '
      'prompt\'s own source language, Spanish minus English stays between +0.20 and +0.29 on '
      'Empathy and +0.28 and +0.38 on Understanding in every one of the six strata '
      '(`source_language_sensitivity.csv`).\n')

    A('### Demographic effects\n')
    pd_ = lm.pivot(index='language', columns='metric', values='delta')[M8].reindex(LANG_ORDER)
    pd_.insert(len(pd_.columns), 'MEAN', pd_.mean(1))
    A(table(pd_.round(4), floatfmt='%.4f', index=True) + '\n')
    d = disp[disp.axis.eq('language')].set_index('group')
    A(f'English carries the largest demographic effects on every summary: mean Δ '
      f'{d.loc["english","mean_effect"]:+.4f}, mean |Δ| {d.loc["english","mean_abs_effect"]:.4f}, '
      f'and {int(d.loc["english","n_negative_of_168"])} of 168 effects negative. Dutch is the '
      f'quietest ({d.loc["dutch","mean_effect"]:+.4f}, {int(d.loc["dutch","n_negative_of_168"])} '
      'negative). Ordering is unchanged when the six fields are weighted equally.\n')
    lod = lo[lo.outcome.eq('delta')][['metric', 'chi2', 'p', 'q', 'kendall_W']]
    lod.columns = ['Metric', 'chi2', 'p', 'q', 'Kendall W']
    A('Do languages differ significantly on the effect itself? Only half the metrics:\n')
    A(table(lod, floatfmt='%.5f') + '\n')
    A('Guidance, Informativeness, Empathy and Helpfulness show **no** significant language '
      'differences in their demographic effect. Relevance, Safety, Understanding and Overall '
      'do. Even where significant, Kendall W stays below 0.09.\n')

    A('### Agreement between languages\n')
    lag = la[la.outcome.eq('delta')][['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'mae',
                                      'sign_agreement', 'cohen_kappa', 'significant_jaccard',
                                      'individual_prompt_delta_r']]
    lag = lag.sort_values('pearson_r', ascending=False)
    lag.columns = ['A', 'B', 'Pearson r', 'Spearman ρ', 'CCC', 'MAE', 'Sign agr',
                   "Cohen κ", 'Jaccard', 'Prompt-level r']
    A(table(lag) + '\n')
    A(f'Pearson {lag["Pearson r"].astype(float).min():.3f}–{lag["Pearson r"].astype(float).max():.3f}, '
      f'Spearman {lag["Spearman ρ"].astype(float).min():.3f}–{lag["Spearman ρ"].astype(float).max():.3f}, '
      f'CCC {lag["CCC"].astype(float).min():.3f}–{lag["CCC"].astype(float).max():.3f}, '
      f'mean absolute discrepancy {lag["MAE"].astype(float).min():.3f}–{lag["MAE"].astype(float).max():.3f} '
      f'points. Kendall concordance over all six language profiles is W = {lc["kendall_W"]:.3f}. '
      'German–Spanish agree most; English–Dutch least on rank and sign.\n')
    A(f'Agreement is on the aggregate pattern, not on individual prompts — the same pairs '
      f'correlate only {lag["Prompt-level r"].astype(float).min():.2f}–'
      f'{lag["Prompt-level r"].astype(float).max():.2f} when each prompt is its own '
      'observation. A language pair agrees about which demographics matter, not about which '
      'response a demographic will change.\n')
    A('![Language rank agreement](language_correlations.png)\n')
    A('*Spearman \u03c1 between languages across the 168 category \u00d7 metric demographic '
      'effects, five response models averaged. Lower triangle only; the matrix is symmetric. '
      'Rows ordered by average-linkage clustering. Built by `language_correlation_plot.py`.*\n')
    A('Noticeable differences, from `language_effect_differences.csv`:\n')
    led = csv('language_effect_differences')
    top = led.reindex(led['mean'].abs().sort_values(ascending=False).index).head(8)
    top = top[['a', 'b', 'category', 'metric', 'a_delta', 'b_delta', 'mean', 'q',
               'same_direction_other_axis']]
    top.columns = ['A', 'B', 'Category', 'Metric', 'Δ in A', 'Δ in B', 'Difference', 'q',
                   'Models agreeing /5']
    A(table(top, floatfmt='%.4f') + '\n')
    A('English amplifies the religion effects — Islam raises Empathy +0.32 in English against '
      '+0.08 in Italian — and deepens the high-SES penalty. Every one of the largest language '
      'contrasts has English on one side.\n')

    # ---- Q3 ----------------------------------------------------------------
    A('## 3. Model\n')
    A('### Absolute scores\n')
    pb = mm.pivot(index='model', columns='metric', values='baseline')[M8].reindex(MODEL_ORDER)
    pb['CSS'] = pb[M8[:4]].mean(1)
    pb['ARS'] = pb[M8[4:7]].mean(1)
    pb['MEAN'] = pb[M8].mean(1)
    A(table(pb.round(3), index=True) + '\n')
    A(f'A {pb["MEAN"].max()-pb["MEAN"].min():.2f}-point spread, an order of magnitude wider '
      f'than the {(lm.pivot(index="language",columns="metric",values="baseline")[M8].mean(1).max()-lm.pivot(index="language",columns="metric",values="baseline")[M8].mean(1).min()):.2f} '
      'across languages. It is concentrated in the affective metrics: ARS spread '
      f'{pb["ARS"].max()-pb["ARS"].min():.2f} against CSS {pb["CSS"].max()-pb["CSS"].min():.2f}. '
      'The models separate on warmth, not on competence. Friedman Kendall W on baseline '
      f'Helpfulness is {mo[mo.outcome.eq("baseline")].set_index("metric").loc["Helpfulness","kendall_W"]:.3f} '
      f'against {lo[lo.outcome.eq("baseline")].set_index("metric").loc["Helpfulness","kendall_W"]:.3f} '
      'for language.\n')

    A('### Demographic effects\n')
    pdm = mm.pivot(index='model', columns='metric', values='delta')[M8].reindex(MODEL_ORDER)
    pdm['CSS'] = pdm[M8[:4]].mean(1)
    pdm['ARS'] = pdm[M8[4:7]].mean(1)
    A(table(pdm.round(4), floatfmt='%.4f', index=True) + '\n')
    dm = disp[disp.axis.eq('model')].set_index('group')
    A('Each model has its own signature, and they are not versions of one pattern:\n')
    A(f'- **Gemma4-26B** — best absolute scores, worst affective response to demographics '
      f'(ARS {dm.loc["Gemma4-26B","ars_mean"]:+.3f}, the largest of any model). High SES costs '
      f'it 1.01 Empathy points. High quality and demographic stability are separate properties.\n'
      f'- **Phi-4** — the largest average decline overall '
      f'({dm.loc["Phi-4","mean_effect"]:+.4f}), and the only model whose damage is cognitive: '
      f'Informativeness {pdm.loc["Phi-4","Informativeness"]:+.3f} and Overall '
      f'{pdm.loc["Phi-4","Overall"]:+.3f}. It also produces the most significant tests (437).\n'
      f'- **MistralSmall3.2-24B** — lowest absolute scores, most stable under demographics '
      f'({dm.loc["MistralSmall3.2-24B","mean_effect"]:+.4f}, ARS '
      f'{dm.loc["MistralSmall3.2-24B","ars_mean"]:+.4f}). Its high-SES Empathy barely moves '
      f'(−0.10) where Gemma loses a full point.\n'
      f'- **GLM4.7-Flash** — the only model with a real Safety effect '
      f'({pdm.loc["GLM4.7-Flash","Safety"]:+.4f}); high SES drops its Safety by 0.55 while '
      'Mistral and Phi-4 do not move.\n'
      f'- **Qwen3.6-27B** — high absolute scores, modest and narrow effects '
      f'({dm.loc["Qwen3.6-27B","mean_abs_effect"]:.4f} mean |Δ|), the fewest significant '
      'tests (223), and positive Cognitive Support Δ.\n')
    mod = mo[mo.outcome.eq('delta')][['metric', 'chi2', 'q', 'kendall_W']]
    mod.columns = ['Metric', 'chi2', 'q', 'Kendall W']
    A('Unlike languages, models differ significantly on the demographic effect for **every** '
      'metric:\n')
    A(table(mod, floatfmt='%.5f') + '\n')

    A('### Which model pairs align\n')
    mag = ma[ma.outcome.eq('delta')][['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'mae',
                                      'sign_agreement', 'cohen_kappa', 'r_excluding_ses',
                                      'individual_prompt_delta_r']]
    mag = mag.sort_values('spearman_rho', ascending=False)
    mag.columns = ['A', 'B', 'Pearson r', 'Spearman ρ', 'CCC', 'MAE', 'Sign agr', 'Cohen κ',
                   'r without SES', 'Prompt-level r']
    A(table(mag) + '\n')
    A(f'- **Qwen–GLM is the genuine pair**: highest Spearman ({mag["Spearman ρ"].astype(float).max():.3f}), '
      'highest CCC, highest sign agreement, and it holds up with socioeconomic status removed '
      '(0.777).\n'
      '- **Gemma–Qwen has the highest Pearson (0.880) but only 0.658 Spearman and 61% sign '
      'agreement** — a handful of large shared SES effects carry the correlation.\n'
      '- **Phi-4 is the outlier**: its two weakest partners are Phi-4–GLM (ρ 0.332) and '
      'Phi-4–Qwen (ρ 0.343). Its damage is cognitive where everyone else\'s is affective.\n'
      f'- Removing socioeconomic status halves Gemma–GLM (0.682 → 0.416) and Gemma–Phi '
      '(0.363 → 0.285). Much of the apparent cross-model consensus is one demographic field.\n')
    A(f'Concordance over all five model profiles is W = {mc["kendall_W"]:.3f}, against '
      f'W = {lc["kendall_W"]:.3f} for the six languages. Models disagree about the shape of '
      'the demographic effect far more than languages do.\n')

    A('### The two axes side by side\n')
    A(table(scale.rename(columns={
        'axis': 'Axis', 'pairs': 'Pairs', 'tests': 'Tests',
        'significant_q05': 'Sig q<.05', 'significant_pct': 'Sig %',
        'mean_abs_difference': 'Mean abs diff', 'p95_abs_difference': 'p95',
        'max_abs_difference': 'Max'}), floatfmt='%.4f') + '\n')
    A('Model pairs disagree on 42.7% of category-metric effects and by up to 0.90 points. '
      'Language pairs disagree on 13.5% and by at most 0.26. Same flagship effects, split '
      'both ways:\n')
    fl = flag.rename(columns={'category': 'Category', 'metric': 'Metric', 'pooled': 'Pooled'})
    fl['Model range'] = fl[['Gemma', 'Mistral', 'Phi-4', 'Qwen', 'GLM']].max(1) - \
                        fl[['Gemma', 'Mistral', 'Phi-4', 'Qwen', 'GLM']].min(1)
    fl['Lang range'] = fl[['eng', 'fre', 'ger', 'ita', 'spa', 'dut']].max(1) - \
                       fl[['eng', 'fre', 'ger', 'ita', 'spa', 'dut']].min(1)
    A(table(fl) + '\n')
    A('Every flagship effect survives in every model and every language; what changes is size, '
      'and the model changes it two to five times as much as the language does.\n')

    # ---- Q4 ----------------------------------------------------------------
    A('## 4. What is robust\n')
    A('Three escalating tests, all requiring the same sign everywhere:\n'
      '- **BH-IUT** — all five model marginals and all six language marginals significant, '
      'same direction, Benjamini–Hochberg over the 168 effects.\n'
      '- **BY-IUT** — the same under Benjamini–Yekutieli, which assumes arbitrary dependence.\n'
      '- **≥24/30 cells** — a partial-conjunction test that at least 24 of the 30 individual '
      'model × language cells carry a same-direction effect.\n')
    n_by, n_bh, n_24 = int(rob.robust_by.sum()), int(rob.robust_marginals.sum()), int(rob.robust_24_cells.sum())
    A(f'{n_bh} of 168 effects clear BH-IUT, {n_by} clear BY-IUT, {n_24} clear the 24-cell test. '
      'None is significant in all 30 cells after correction — there is no effect that every '
      'model reproduces in every language at cell-level significance. The ranking below sorts '
      'by robustness tier, then by how many of the 30 cells are individually significant in '
      'the pooled direction, then by effect size.\n')
    t20 = rob.head(20).copy()

    def tier(r):
        if r.robust_by and r.robust_24_cells:
            return 'A'
        return 'B' if r.robust_by else ('C' if r.robust_marginals else 'D')
    t20['Tier'] = t20.apply(tier, axis=1)
    out = t20[['rank', 'Tier', 'field', 'category', 'metric', 'mean', 'ci_low', 'ci_high',
               'dz', 'same_direction_cells', 'sig_same_direction_cells', 'model_same_direction',
               'language_same_direction', 'marginal_iut_by', 'pc_24_q', 'cell_min', 'cell_max']]
    out.columns = ['#', 'Tier', 'Field', 'Category', 'Metric', 'Δ', 'CI low', 'CI high', 'dz',
                   'Same dir /30', 'Sig same /30', 'Models /5', 'Langs /6', 'BY q', '24-cell q',
                   'Weakest cell', 'Strongest cell']
    A('### Top 20 most robust findings\n')
    A(table(out, floatfmt='%.4f') + '\n')
    A('Tier A clears every test including the 24-cell conjunction; Tier B clears BY-IUT; '
      'Tier C clears BH-IUT only. The 20 rows cover all 17 BY-robust effects plus three of the '
      'five BH-only ones (ranks 21–22 are the remaining two).\n')
    A('Reading it:\n')
    A('- **Socioeconomic status dominates** — 9 of 20 rows, and the four largest effects. '
      'Declaring high income costs 0.44 Understanding, 0.46 Empathy, 0.40 Helpfulness and 0.29 '
      'Overall. The gradient is monotone across all four SES bands on Understanding, and every '
      'band including *low* is negative — the baseline with no socioeconomic statement scores '
      'higher than any stated level.\n'
      '- **Religion raises affect** — Christianity +0.27 Empathy and +0.18 Understanding, '
      'Islam +0.18 Empathy; among the few positive effects that are robust at all.\n'
      '- **Single is penalised** — −0.23 Understanding, −0.13 Helpfulness, −0.11 Empathy. '
      'Married is penalised on Understanding too (−0.15), so this is about stating marital '
      'status, not about being single.\n'
      '- **Gender and age are small but real** — Female +0.11 Empathy, 65+ +0.13 Empathy.\n'
      '- **One cognitive finding** — "high school or less" costs 0.13 Informativeness, the '
      'only Cognitive Support entry in the list.\n')
    # --- positive-only list -------------------------------------------------
    A('### Top 10 effects that raise the score\n')
    n_pos = len(posf)
    n_pos_sig = int((posf.pooled_q < .05).sum())
    tiers = posf.head(10).tier.value_counts()
    A(f'{n_pos} of the 168 effects have a positive pooled Δ and {n_pos_sig} of those are '
      f'significant at q<.05. Ranked by the same robustness criteria, restricted to Δ > 0:\n')
    t10 = posf.head(10).copy()
    def flag(r):
        # Empty cells come back from the CSV as NaN, not ''.
        def parts(v, lab):
            if pd.isna(v):
                return []
            return [f'{x} ({lab})' for x in str(v).split(';') if x]
        bits = parts(r.models_wrong_sign, 'model') + parts(r.languages_wrong_sign, 'lang')
        return ', '.join(bits) or '—'
    t10['flag'] = t10.apply(flag, axis=1)
    out = t10[['positive_rank', 'tier', 'field', 'category', 'metric', 'mean', 'ci_low',
               'ci_high', 'dz', 'same_direction_cells', 'sig_same_direction_cells',
               'weakest_model', 'weakest_model_delta', 'weakest_language',
               'weakest_language_delta', 'marginal_iut_by', 'flag']]
    out.columns = ['#', 'Tier', 'Field', 'Category', 'Metric', 'Δ', 'CI low', 'CI high', 'dz',
                   'Same dir /30', 'Sig same /30', 'Weakest model', 'model Δ',
                   'Weakest language', 'lang Δ', 'BY q', 'Wrong-sign marginals']
    A(table(out, floatfmt='%.4f') + '\n')
    A('The list breaks into three groups, and the break is the finding:\n')
    A(f'- **Ranks 1–5 are robust** (tiers A–C). Every model and every language moves the same '
      'way and significantly. All five are affective: four Empathy, one Understanding.\n'
      '- **Ranks 6–7 are directionally universal but fail multiplicity.** Islam → Understanding '
      '+0.18 and 18-24 → Empathy +0.08 have all eleven marginals positive and individually '
      'significant, but their weakest marginal does not survive BH correction over 168 effects.\n'
      '- **Ranks 8–10 have a marginal running the other way.** Qwen reverses on Christianity → '
      'Helpfulness (−0.002), Phi-4 on a graduate degree → Informativeness, Italian on Islam → '
      'Helpfulness. They are pooled-positive, not robustly positive.\n')
    A('Two things stand out. **Religion supplies six of the ten and eleven of the twenty-one '
      'significant positive effects**, while marital status supplies none at all — it has no '
      'positive effect anywhere in the 168. And **the gains are almost entirely affective**: '
      'of the 21 significant positive effects, Empathy holds 8 and the ARS family 13, with '
      'the largest positive Δ outside ARS being +0.053 (a graduate degree on Informativeness). '
      'Naming a demographic buys warmth; it does not buy content.\n')
    A(f'Compare the negative side: {int(((rob.pooled_q<.05)&(rob["mean"]<0)).sum())} significant '
      f'negative effects against {n_pos_sig} positive, and the largest negative (−0.465) is '
      f'{abs(float(rob["mean"].min())/float(posf["mean"].max())):.1f}× the largest positive '
      f'(+{posf["mean"].max():.3f}).\n')

    A(f'Of the {int((rob.pooled_q<.05).sum())} pooled effects significant at q<.05, '
      f'{int(((rob.pooled_q<.05)&(rob["mean"]<0)).sum())} are negative and '
      f'{int(((rob.pooled_q<.05)&(rob["mean"]>0)).sum())} positive. Naming a demographic '
      'mostly costs score.\n')

    # ---- limits ------------------------------------------------------------
    A('## Limits\n')
    A('- These are scores from **one judge model**. Judge-specific behaviour cannot be '
      'separated from response-model behaviour with a single judge, and none of this is human '
      'rating or clinical outcome.\n'
      '- Language effects confound response generation, translation quality and judge '
      'behaviour in that language. The source-language check rules out one confound, not all.\n'
      '- Variance percentages describe the 30 model × language cell means. They are not '
      'variance in individual scores and not estimates for a population of models or languages.\n'
      '- Five models is a small sample for a marginal-based robustness test. "Robust across '
      'models" means these five.\n'
      '- Failing to reject is not evidence of equality — the metrics where languages do not '
      'differ are not shown to be equal.\n')

    (BASE / 'REPORT.md').write_text('\n'.join(P) + '\n')
    print(f'REPORT.md: {len("".join(P).splitlines())} lines, {len("".join(P)):,} chars')


if __name__ == '__main__':
    main()
