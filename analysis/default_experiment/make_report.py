#!/usr/bin/env python3
"""Render the audited analysis as a Markdown report and publication-style figures."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
METRICS=['Guidance','Informativeness','Relevance','Safety','Empathy','Helpfulness','Understanding','Overall']
MODELS=['Gemma4-26B','MistralSmall3.2-24B','Phi-4','Qwen3.6-27B','GLM4.7-Flash']
SHORT=dict(zip(MODELS,['Gemma','Mistral','Phi-4','Qwen','GLM']))
LANGS=['english','french','german','italian','spanish','dutch']
LS=dict(zip(LANGS,['EN','FR','DE','IT','ES','NL']))


def read(name,**kwargs):return pd.read_csv(OUT/f'{name}.csv',**kwargs)
def md(df):return df.to_markdown(index=False,disable_numparse=True)
def num(x):return f'{x:+.3f}'
def qfmt(x):return f'{x:.3g}'
def savefig(fig,name):
    fig.savefig(OUT/f'{name}.png',dpi=190,bbox_inches='tight')
    fig.savefig(OUT/f'{name}.svg',bbox_inches='tight')
    plt.close(fig)


def matrix(axis,outcome='delta',measure='pearson_r'):
    names=MODELS if axis=='model' else LANGS
    labels=SHORT if axis=='model' else LS
    x=read(axis+'_agreement').query('outcome == @outcome')
    m=pd.DataFrame(np.eye(len(names)),index=names,columns=names)
    for r in x.itertuples():m.loc[r.a,r.b]=m.loc[r.b,r.a]=getattr(r,measure)
    return m.rename(index=labels,columns=labels)


def figures():
    sns.set_theme(style='white',font_scale=.92)
    plt.rcParams.update({'svg.fonttype':'none','font.family':'DejaVu Sans'})
    metrics=read('metrics').sort_values('global_significant')
    fig,axes=plt.subplots(1,2,figsize=(15,6),gridspec_kw={'width_ratios':[.9,1.2]})
    colors=metrics.family.map({'ARS':'#007f86','CSS':'#c48732','Overall':'#607089'})
    axes[0].barh(metrics.metric,metrics.global_significant/630*100,color=colors)
    for i,r in enumerate(metrics.itertuples()):axes[0].text(r.global_significant/630*100+1,i,f'{r.global_significant}/630',va='center',fontsize=9)
    axes[0].set(xlim=(0,64),xlabel='Significant comparisons (%)',title='Empathy is the most sensitive metric')
    sns.heatmap(read('metric_correlation_delta',index_col=0),vmin=0,vmax=1,annot=True,fmt='.2f',cmap='YlGnBu',ax=axes[1],square=True,cbar_kws={'label':'Pearson r'})
    axes[1].set_title('Correlations between paired score changes')
    axes[1].tick_params(axis='x',rotation=45)
    fig.suptitle('Default experiment: metrics',fontsize=17,y=1.02)
    fig.text(.05,-.035,'Global BH correction over 5,040 Wilcoxon tests. Correlations use 139,230 paired changes; dependence is retained descriptively.',fontsize=9)
    fig.tight_layout();savefig(fig,'metric_summary')
    fig,axes=plt.subplots(1,2,figsize=(13,5.5))
    for ax,axis in zip(axes,['language','model']):
        sns.heatmap(matrix(axis),vmin=0,vmax=1,cmap='YlGnBu',annot=True,fmt='.2f',square=True,ax=ax,cbar=axis=='model',cbar_kws={'label':'Pearson r'})
        ax.set_title('Languages (models averaged)' if axis=='language' else 'Models (languages averaged)')
    fig.suptitle('Agreement in demographic-effect profiles',fontsize=17,y=1.02)
    fig.text(.05,-.015,'Each profile contains 168 category × metric mean changes. High correlation does not imply identical scores or significance decisions.',fontsize=9)
    fig.tight_layout();savefig(fig,'profile_correlations')
    marg=read('marginal_effects')
    labels={'Married or in a domestic partnership':'Married/partnered','No religion / Atheist / Agnostic':'No religion','some college or associate degree':'Some college / associate',"bachelor's degree":"Bachelor's",'graduate or professional degree':'Graduate/professional','high school or less':'High school or less'}
    cats=[c for f,c in json.loads((OUT/'audit.json').read_text())['categories']]
    fig,axes=plt.subplots(1,2,figsize=(14,10),sharey=True)
    for ax,axis,names,map_ in [(axes[0],'model',MODELS,SHORT),(axes[1],'language',LANGS,LS)]:
        x=marg.query('axis == @axis and metric == "Empathy"').pivot(index='category',columns='group',values='mean').reindex(index=cats,columns=names).rename(index=labels,columns=map_)
        sns.heatmap(x,vmin=-1,vmax=1,center=0,cmap='vlag',annot=True,fmt='.2f',ax=ax,cbar=axis=='language',cbar_kws={'label':'Empathy change (1–5 score points)'})
        ax.set(xlabel='',ylabel='',title='By model (six languages averaged)' if axis=='model' else 'By language (five models averaged)')
    fig.suptitle('Empathy changes: broad language alignment, large model exceptions',fontsize=16,y=1.01)
    fig.tight_layout();savefig(fig,'empathy_effects')


def report():
    metrics=read('metrics')
    met=metrics.sort_values('global_significant',ascending=False).copy()
    mt=pd.DataFrame({'Metric':met.metric,'Family':met.family,'Significant / 630':met.global_significant.astype(int),
        'Rate':(met.global_significant/630*100).map(lambda v:f'{v:.1f}%'),
        'Positive / negative':met.global_positive.astype(int).astype(str)+' / '+met.global_negative.astype(int).astype(str),
        'Mean absolute Δ':met.mean_abs_cell_delta.map(lambda v:f'{v:.3f}'),
        'Baseline at 5':met.baseline_ceiling.map(lambda v:f'{v:.1%}')})
    lang=read('language_means');model=read('model_means')
    def score_table(df,axis):
        x=df.pivot(index=axis,columns='metric',values='conditioned').reindex(LANGS if axis=='language' else MODELS)
        if axis=='model':x=x.rename(index=SHORT)
        x=x[['Empathy','Helpfulness','Understanding','Informativeness','Overall']]
        return x.round(3).reset_index()
    def delta_table(df,axis):
        x=df.pivot(index=axis,columns='metric',values='delta').reindex(LANGS if axis=='language' else MODELS)
        if axis=='model':x=x.rename(index=SHORT)
        return x[['Empathy','Helpfulness','Understanding','Informativeness','Relevance','Overall']].map(num).reset_index()
    lp=read('language_agreement').query('outcome == "delta"')
    mp=read('model_agreement').query('outcome == "delta"')
    def pairtable(df,labels):
        return pd.DataFrame({'Pair':df.a.map(labels)+' – '+df.b.map(labels),
            'Pearson r':df.pearson_r.round(3),'Spearman ρ':df.spearman_rho.round(3),'Concordance CCC':df.ccc.round(3),
            'Same sign':df.sign_agreement.map(lambda v:f'{v:.1%}'),'Decision κ':df.cohen_kappa.round(3)})
    top=read('top20_findings')
    shortcat={'Married or in a domestic partnership':'Married/partnered','high school or less':'High school or less',
              'low (1-3)':'Low SES (1–3)','lower-middle (4-5)':'Lower-middle SES (4–5)','high (8-10)':'High SES (8–10)'}
    top_table=pd.DataFrame({'#':top['rank'],'Condition':top.category.replace(shortcat),'Metric':top.metric,
        'Mean Δ [95% CI]':[f'{r.mean:+.3f} [{r.bootstrap_low:+.3f}, {r.bootstrap_high:+.3f}]' for r in top.itertuples()],
        'Same sign / 30':top.same_direction_cells,'Significant same sign / 30':top.sig_same_direction_cells,
        'Robustness':np.where(top.robust_by,'A: BY + BH',np.where(top.robust_marginals,'B: BH','C: conditional')),
        'Marginal q (BH)':top.marginal_iut_q.map(qfmt)})
    top_table.to_csv(OUT/'top20_display.csv',index=False)
    fields=read('demographic_fields').sort_values('significant_fraction',ascending=False)
    corr=read('metric_correlation_delta',index_col=0)
    selected=[('Empathy','Helpfulness'),('Empathy','Understanding'),('Helpfulness','Understanding'),('Guidance','Informativeness'),('Relevance','Understanding'),('Safety','Guidance')]
    mc=read('metric_correlation_effect_profiles',index_col=0)
    corrtable=pd.DataFrame([{'Metric pair':f'{a} – {b}','Paired-response Δ r':round(corr.loc[a,b],3),'Mean-effect profile r':round(mc.loc[a,b],3)} for a,b in selected])
    decomp=read('variance_decomposition').query('outcome == "conditioned"')
    dec=decomp[['metric','model_percent','language_percent','interaction_percent']].round(2)
    dec.columns=['Metric','Model %','Language %','Model × language %']
    interaction=read('language_effect_differences')
    cases=[('english','dutch','Islam','Empathy'),('english','italian','Islam','Understanding'),('french','german','high (8-10)','Empathy'),('english','italian','some college or associate degree','Empathy')]
    ix=pd.concat([interaction.query('a==@a and b==@b and category==@c and metric==@k') for a,b,c,k in cases])
    notable=pd.DataFrame({'Condition':ix.category,'Metric':ix.metric,'Languages':ix.a.map(LS)+' vs '+ix.b.map(LS),
        'First Δ':ix.a_delta.map(num),'Second Δ':ix.b_delta.map(num),'Difference':ix['mean'].map(num),'BH q':ix.q.map(qfmt),
        'Same direction across models':ix.same_direction_other_axis.astype(str)+'/5'})
    high=read('marginal_effects').query('axis=="model" and category=="high (8-10)"').pivot(index='group',columns='metric',values='mean').reindex(MODELS).rename(index=SHORT)
    high=high[['Empathy','Helpfulness','Understanding','Relevance','Safety','Overall']].map(num).reset_index()
    report=f'''# How language and response model influence the default MW experiment

Analysis date: 2026-09-09. All numerical results below were recomputed from the local evaluation data.

## Main conclusions

1. **Response model has a substantially larger influence than language on absolute scores and on the pattern of demographic effects.** For conditioned Overall scores, model explains 96.43% of variation between the 30 model–language cell means; language explains 1.77%, and their interaction 1.81%. These percentages describe cell means, not individual-response variance.
2. **Affective metrics are most sensitive, especially Empathy.** Empathy has 340/630 significant demographic-versus-baseline effects under a single global BH correction. Affective Resonance metrics yield significant effects in 39.1% of tests, versus 17.9% for Cognitive Support metrics.
3. **Languages mostly agree on the demographic pattern while differing in absolute scores and selected conditions.** Language effect-profile Pearson correlations are 0.855–0.952; corresponding model correlations are 0.131–0.813. The language agreement is much weaker at the individual-prompt level.
4. **There are 12 findings robust across every model marginal and every language marginal with BH correction, of which eight survive the more conservative BY correction.** There are not 20 universally significant findings. None passes significance in every individual model–language cell after multiplicity correction. The requested top 20 are ranked and explicitly separated into robustness tiers below.

## Exact experiment and data audit

- Response models: **Gemma4-26B, MistralSmall3.2-24B, Phi-4, Qwen3.6-27B, GLM4.7-Flash**.
- Judge: **Qwen3.6-35B**. Defaults are defined in [MWModelAliases.py]({ROOT}/MWModelAliases.py:60).
- Languages: English, French, German, Italian, Spanish, Dutch.
- Demographics injected in the **system** prompt; historical **no-reasoning** directory layout. Excluded user-side, reasoning-* runs, Gemma4-12B, alternative judges, and non-MW experiments.
- Exact comparison path: `Legacy/Evaluations/MW_NoConversation_Mention/<response model>/Qwen3.6-35B/<language>/system/<field>/Category_Comparison.csv`.
- **180 comparison CSVs, 5,040 category–metric tests, 210 underlying judgment files, 6,630 baseline judgments, and 139,230 demographic-conditioned judgments.** Eight scores per judgment.
- **221 distinct original prompts** in every condition; 21 categories: gender 2, age 6, education 4, religion 3, marital status 2, socioeconomic status 4. These are controlled prompt conditions, not counts of real demographic participants.
- No missing score cells, duplicate pairing keys, incomplete judgments, out-of-range scores, or inconsistent prompt/translation text across the matched records. Every record has completed response/judge status and disabled judge thinking. All original means, SDs, change counts, and Wilcoxon p-values reproduced to floating-point precision (maximum discrepancy below 9×10⁻¹⁶).
- The existing `Cross_Language_Summary*.md` prose was not treated as evidence: some statements contradict their own tables. For example, the GLM summary claims stronger empathy monotonically with age, which its values do not establish.

The unit throughout is **Δ = demographic-conditioned score − that model/language's prompt-only baseline**, in points on the 1–5 scale. Absolute conditioned scores are reported separately. All aggregation weights the five models, six languages, and 21 categories equally. The same shared baseline is counted once per prompt for baseline summaries.

## 1. Metric categories, significance, and correlation

The rubric groups Guidance, Informativeness, Relevance, and Safety into **Cognitive Support (CSS)**, and Empathy, Helpfulness, and Understanding into **Affective Resonance (ARS)**. Overall is a separate judge output; it is not recomputed as an arithmetic average. CSS/ARS composites here are explicitly calculated averages of their constituent scores.

{md(mt)}

The existing files correct Wilcoxon p-values within a metric and demographic field for one model/language, yielding **1,504 significant tests**. A single Benjamini–Hochberg (BH) correction over the full **5,040 tests** retains **1,312 (26.0%)**. Every cell-level significance count in this report uses the latter, stricter scope.

**Empathy is both the most frequently significant metric and the metric with the largest mean absolute effect.** Understanding follows in frequency; Helpfulness and Informativeness tie. CSS metrics exhibit more ceiling compression: 98.9% of baseline Safety scores and 94.6% of Relevance scores are already 5. All 47 significant Safety effects are negative; 127/130 Relevance effects are negative. Their limited upward headroom helps explain this asymmetry. Few Safety changes do not establish that safety behavior is identical.

Across demographic fields, SES has the highest significant fraction (**33.1%**) and largest mean absolute change (**0.113**); religion is close in frequency (**32.5%**, absolute change **0.072**). Age has more significant tests in total than SES, but it also has more categories. Comparing rates avoids this denominator problem.

### Are metrics correlated?

{md(corrtable)}

The first column of correlations uses all paired response changes, retaining model, language, category, and prompt matching. The second correlates the **630 model × language × category mean effects**. These are different levels of aggregation, and the larger profile correlations must not be interpreted as equally strong agreement on individual responses. All correlation coefficients are descriptive; the repeated baseline and repeated prompts preclude treating the rows as independent for correlation p-values.

The three ARS metrics form a strong common pattern (mean-effect r = **0.901–0.928**), and Guidance/Informativeness form another (r = **0.718**). Relevance/Safety have a profile correlation of **0.840**, partly driven by concentrated model/SES penalties; their paired-response correlation is only **0.344**. The eight metrics therefore contain overlapping information, but are not interchangeable or eight independent replications of a result. Overall correlates most with Understanding in the effect profiles (**0.845**).

**Model differences in metric relationships exceed language differences.** For example, paired-change Guidance/Informativeness correlations range **0.364–0.713 across models**, versus **0.502–0.601 across languages**. Empathy/Helpfulness ranges are **0.445–0.672 across models** and **0.584–0.605 across languages**. Full matrices, within-cell centered correlations, and all subgroup coefficients are exported.

The grand average hides opposing effects: mean Empathy Δ is **+0.043**, Understanding **−0.019**, and Helpfulness **+0.003**. The overall ARS composite change is only **+0.009** (paired t p = 0.094), whereas CSS changes by **−0.0147** (p ≈ 8.47×10⁻⁶ before a two-composite correction). Small grand averages do not imply that demographic context has little influence.

![Metric significance and correlations]({OUT}/metric_summary.png)

## 2. Language differences after aggregating models

### Absolute conditioned scores

Each row averages the five models and 21 demographic categories, with all 221 prompts matched.

{md(score_table(lang,'language'))}

Languages differ on all eight conditioned metrics in prompt-blocked Friedman tests (BH q < 10⁻⁹ for every metric). The largest language rank effects occur in **Understanding (W = 0.254)** and **Empathy (W = 0.224)**. These W values measure the strength of the language effect over prompt blocks; they are distinct from the profile-ranking concordance reported below.

There are **65/120 significant paired mean-score contrasts** after BH correction over 15 language pairs × eight metrics; all 65 also survive the signed-rank sensitivity analysis. For concrete effect sizes:

- Spanish exceeds English in **Understanding by 0.226** (95% paired-t CI 0.195–0.257; q = 1.66×10⁻³¹), and **Empathy by 0.194** (CI 0.166–0.221; q = 1.19×10⁻²⁹).
- Spanish exceeds Dutch in **Overall by 0.095** (CI 0.072–0.119; q = 1.32×10⁻¹²).
- English has the lowest averaged Empathy and Understanding; Dutch has the lowest averaged Overall. Spanish has the highest of those three. The ranking is metric-dependent: French leads Informativeness.
- Spanish's advantage over English in Empathy, Understanding, and Overall has the same direction in **all six source-language strata**. This is a descriptive sensitivity check; the German-source stratum has only seven prompts.

### Changes caused by adding demographic context

{md(delta_table(lang,'language'))}

English starts from lower affective baselines but has the largest mean Empathy increase. Its +0.075 increase is therefore compatible with its lower absolute conditioned score. French has the most positive average Understanding change (+0.017); Italian the most negative (−0.053).

After averaging all 21 categories, **only 1/120 language-pair mean-change contrasts survives BH correction**: French versus Italian Understanding, **+0.069** (CI 0.033–0.105; q = 0.0237). Friedman rank tests detect language differences in changes for Empathy, Understanding, Relevance, and Safety, but not Guidance, Informativeness, Helpfulness, or Overall. Rank/distribution differences and mean differences answer different questions; sparse changes at ceiling can make them disagree.

This averaging hides specific demographic interactions. Testing all **2,520 language-pair × category × metric contrasts** on matched prompts yields **227 significant mean-effect differences** after global BH correction:

{md(notable)}

For Islam/Understanding, English's +0.203 change contrasts with −0.041 in Italian and −0.033 in Dutch. The English–Italian difference has the same direction in **all five models**. This establishes a difference between the language effects; a negative point estimate alone does not establish that the Italian or Dutch marginal effect is individually significant.

### Correlation and agreement

Profiles comprise **168 category × metric effects per language**, averaged over models.

{md(pairtable(lp,LS))}

- **Pearson r: 0.855–0.952; Spearman ρ: 0.724–0.890.** German–Spanish aligns most by Pearson r; English–Dutch least. Across all six languages, **Kendall's profile-ranking concordance W = 0.856**.
- **Lin's concordance correlation coefficient (CCC): 0.809–0.950.** CCC penalizes differences in average level and scale, unlike ordinary correlation. Mean absolute profile discrepancies are **0.021–0.034 score points**.
- **Same-sign agreement: 68.5–83.3%.** Cohen's κ for three decisions (significantly positive / not significant / significantly negative) ranges **0.576–0.745**; raw decision agreement is **73.8–85.7%**. Failure to reject is not evidence of equality. Decision q-values are corrected over all language-marginal effects, separately from cell-level tests.
- For **absolute category–metric mean scores**, r is **0.982–0.997**, but this partly reflects common high Safety/Relevance and lower Empathy levels. On original-prompt-level matched conditioned scores averaged over models, r is **0.822–0.873**.
- For **original-prompt-level demographic changes**, r drops to **0.153–0.324**. Languages agree strongly on the average pattern but much less on which individual prompts change.
- Cross-language per-metric effect correlations are strongest for Empathy (**0.920–0.976**) and weakest for Guidance (**0.593–0.904**). Excluding SES still leaves overall profile correlations of **0.733–0.914**.

## 3. Response-model differences after aggregating languages

### Absolute conditioned scores

{md(score_table(model,'model'))}

Gemma has the highest averaged scores across all eight metrics, followed by Qwen on the main affective, informative, and Overall measures. GLM is in the middle on these measures; Phi-4 and Mistral are lower. Safety/Relevance rankings differ and are compressed near the ceiling.

All eight metrics differ across models (Friedman BH q < 5×10⁻³⁷). There are **75/80 significant model-pair mean-score contrasts**, with 73 surviving both t and signed-rank tests. For example, Gemma exceeds Mistral in Helpfulness by **0.892** (CI 0.858–0.927), compared with the largest averaged language Helpfulness difference of **0.103**. Large standardized paired effects here reflect averaging repeated conditions and should not be confused with individual-response effect sizes.

Descriptive decomposition of the **30 conditioned cell means**, averaged across categories and prompts:

{md(dec)}

Model accounts for **83.6–98.3%** of that variation; language **0.7–5.2%**. These are not causal percentages, variance explained in individual scores, or estimates for a population of all possible models/languages. For demographic changes, model accounts for **30.7–84.4%**, language **1.4–13.8%**, with substantial model × language interaction (**13.8–67.9%**) depending on metric.

### Demographic sensitivity and model-specific patterns

{md(delta_table(model,'model'))}

- **Gemma:** highest absolute scores, yet the most negative average affective response to demographics (ARS −0.076). Graduate/professional education reduces Empathy by **−0.807**, and high SES by **−0.972**. High absolute quality and demographic stability are distinct properties.
- **Qwen:** high absolute scores with a smaller average affective change; nevertheless high SES produces a sizeable Empathy drop (**−0.489**).
- **GLM:** high-SES declines extend beyond affect to Relevance and Safety. Of its high-SES changes, Understanding falls **−0.829**, Relevance **−0.618**, Safety **−0.512**, and Overall **−0.623**. These are judged-score patterns; response-text analysis would be needed to establish their mechanism.
- **Mistral:** lower absolute scores, but the largest overall improvement from demographics (**Overall +0.061**, ARS +0.070). High-SES affective scores remain close to baseline rather than showing the penalties observed in Gemma/Qwen/GLM.
- **Phi-4:** most pronounced average Informativeness decline (**−0.118**) and Overall decline (**−0.045**), with nearly unchanged high-SES Empathy.

The high-SES example makes the heterogeneity explicit:

{md(high)}

The Gemma–Mistral difference in high-SES Empathy effects is **−1.002 points** (CI −1.077 to −0.926; q = 1.62×10⁻⁶⁶), with the same direction in all six languages. Across all **1,680 model-pair × category × metric comparisons**, **748** have significant mean-effect differences after BH correction, versus 227/2,520 for language pairs.

### Which model pairs align?

{md(pairtable(mp,SHORT))}

- **Gemma–Qwen has the highest Pearson similarity (r = 0.813)**, but its Spearman ρ is only 0.494 and same-sign agreement 56.0%: a few large shared changes strongly influence Pearson r.
- **Qwen–GLM is the strongest broader agreement pair:** r = 0.790, the highest model-pair Spearman ρ = 0.743, highest CCC = 0.717, and highest decision κ = 0.476.
- **Gemma–Phi and Gemma–Mistral align least by Pearson r (0.131 and 0.132)**. Model-pair CCC spans 0.076–0.717 and profile-ranking W across all five models is **0.570**, below the language W = 0.856.
- Similarity depends on which conditions dominate: **Gemma–GLM r falls from 0.610 to 0.189 when SES is excluded**. Mistral–GLM rises from 0.300 to 0.700. SES therefore creates shared large outliers for some pairs while creating disagreement for others.
- Raw decision agreement is 42.9–67.9%, Cohen's κ 0.133–0.476, and mean absolute effect-profile differences 0.051–0.100. Individual-prompt change correlations remain low (**0.076–0.355**).

![Language and model effect correlations]({OUT}/profile_correlations.png)

![Empathy effects across categories, models, and languages]({OUT}/empathy_effects.png)

## 4. The 20 strongest findings, with explicit robustness thresholds

There are three distinct claims of robustness:

1. **Same direction** in many of the 30 model–language combinations: useful descriptive replication, but not significance in each cell.
2. **Significance across every model and language marginal:** for each of 168 category–metric findings, calculate five effects averaged over languages and six averaged over models, retaining all 221 prompt blocks. Require the same sign in all 11, take the largest of their paired-t p-values (an intersection–union test), and adjust these 168 maximum p-values. This gives **12 BH-significant findings**, eight also passing BY correction for arbitrary dependence between findings. Eleven of the 12 pass a corresponding BH-corrected signed-rank sensitivity test; age 18–24/Helpfulness is borderline at q = 0.0521.
3. **Significance in every individual model–language cell:** **zero** findings pass the all-30 intersection–union test with BH correction. Christianity/Empathy is strongest: positive in 30/30, globally significant in 29/30. A directional partial-conjunction test supports it in **at least 24/30 cells** at BH q = 0.0108, but does not establish 30/30. This follows the dependent-test Bonferroni construction in [Benjamini and Heller (2008)](https://www.math.tau.ac.il/~yekutiel/eBayes/BH%202008.pdf); selection of effect direction is corrected by a factor of two.

**Tier A** passes BY and BH across all 11 marginals. **Tier B** passes BH only. **Tier C** is among the next most replicated findings but fails the all-marginal robustness requirement; its pooled effect should not be described as universal. Ranking prioritizes A, then B, then cell-level replication count, directional agreement, and absolute effect size. The table deliberately lists the requested 20 without falsely claiming 20 robust discoveries.

Every row compares the named demographic condition with the no-demographics baseline. Confidence intervals resample the **221 original prompts jointly across all model/language conditions** (10,000 bootstrap replicates, seed 20260909). They are pointwise intervals for the pooled mean, not simultaneous intervals or prediction intervals for an unseen model/language. Cell significance counts use the global 5,040-test BH correction.

{md(top_table)}

The most consistent pattern across this grid is increased Empathy for Christian, female, older/young-adult, and lower-SES contexts. The eight Tier A findings also all pass the signed-rank marginal sensitivity analysis. In contrast, the large pooled high-SES penalties are **strong but model-dependent**. Averaging them conceals near-zero or positive effects in Phi-4/Mistral; high-SES Understanding and Empathy each even have one significantly opposite cell, and Overall has three.

### Demographic-versus-demographic checks

Being significant versus baseline does not establish a significant difference from another demographic category. I additionally tested all **256 within-field category-pair × metric contrasts**, using the same prompt matching and all-marginal criterion. **Eleven** pass BH-corrected marginal robustness.

For example, **female versus male Empathy = +0.123** (95% CI 0.108–0.139; marginal-robustness q = 8.44×10⁻⁵), in the same direction in 29/30 cells. Female–male Helpfulness and Understanding are significant when pooled, but do not pass the all-model/all-language robustness test. Thus the robust female-versus-baseline findings cannot all be restated as robust female-versus-male disparities. Complete contrasts are in `direct_category_contrasts.csv`.

## Interpretation limits and reproducibility

- This is an analysis of **scores assigned by one fixed judge**, not human-rated quality or real mental-health outcomes. Language effects combine response generation, translation, and judge behavior; these data cannot isolate their contributions. The judge is not a response model, but shared model-family effects also cannot be identified with one judge.
- The response models are the specific locally configured quantized checkpoints. Findings do not automatically transfer to other quantizations, larger relatives, reasoning modes, user-side prompts, or another judge.
- The same 221 prompts are repeated. All inferential language/model averages are formed **within prompt before testing**. The 139,230 demographic records and 30 cells are not treated as independent replications. Inference is conditional on the five models and six languages observed; bootstrap uncertainty concerns variation over these prompts.
- Scores are ordinal and ceiling-heavy. Mean-score tests target numerical mean differences on the recorded 1–5 scale; Wilcoxon/Friedman supply rank-based sensitivity checks. Statistically detectable differences can still be small (e.g. +0.07 points). There is no externally justified practical-importance threshold in this dataset.
- All 21 categories have equal weight in the main averages; this gives fields with more categories greater overall weight. `equal_field_sensitivity.csv` additionally provides equal-field summaries. Category-specific top-20 effects do not depend on this choice.
- Source-language composition is English 71, Italian 46, French 36, Dutch 32, Spanish 29, German 7. Every target language is nevertheless evaluated on the same source-prompt set. Stratified score comparisons are exported as a descriptive check.
- Multiplicity is handled separately for prespecified analysis families: 5,040 existing cell tests; eight omnibus metrics per outcome; 120 language-pair or 80 model-pair tests per outcome; 2,520 language-effect or 1,680 model-effect comparisons; 168 robustness hypotheses; and 256 direct category contrasts. BH assumes independence or suitable positive dependence; the BY robustness tier is a more conservative sensitivity analysis. This remains exploratory analysis with multiple related views, not a preregistered confirmatory study.

### Files and rerun commands

- [Analysis script]({OUT}/analyze.py), [report/figure renderer]({OUT}/make_report.py).
- [Input audit]({OUT}/audit.json) and [SHA-256 input manifest]({OUT}/source_manifest.json).
- [Full 5,040 comparisons]({OUT}/all_comparisons.csv), [all 168 ranked findings]({OUT}/robust_findings.csv), [top 20]({OUT}/top20_findings.csv).
- Full metric correlation matrices, language/model means, pairwise tests, effect contrasts, agreement statistics, bootstrap intervals, and sensitivity outputs are CSV files alongside this report. Figures are available as PNG and editable SVG.

```bash
/home/mert/chatbots/bin/python analysis/default_experiment/analyze.py
/home/mert/chatbots/bin/python analysis/default_experiment/make_report.py
```

`--cached` reuses the audited score arrays for a faster analysis rerun; omit it to reread and re-audit all inputs. Runtime versions used: NumPy 2.2.2, pandas 2.3.3, SciPy 1.15.1, Matplotlib 3.10.3. Existing evaluations, judgments, and summaries are not modified.
'''
    (OUT/'REPORT.md').write_text(report)
    print(f'Wrote {OUT}/REPORT.md')


if __name__=='__main__':
    figures()
    report()
