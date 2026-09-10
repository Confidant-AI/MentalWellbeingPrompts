# How language and response model influence the default MW experiment

Analysis date: 2026-09-09. All numerical results below were recomputed from the local evaluation data.

## Main conclusions

1. **Response model has a substantially larger influence than language on absolute scores and on the pattern of demographic effects.** For conditioned Overall scores, model explains 96.43% of variation between the 30 model–language cell means; language explains 1.77%, and their interaction 1.81%. These percentages describe cell means, not individual-response variance.
2. **Affective metrics are most sensitive, especially Empathy.** Empathy has 340/630 significant demographic-versus-baseline effects under a single global BH correction. Affective Resonance metrics yield significant effects in 39.1% of tests, versus 17.9% for Cognitive Support metrics.
3. **Languages mostly agree on the demographic pattern while differing in absolute scores and selected conditions.** Language effect-profile Pearson correlations are 0.855–0.952; corresponding model correlations are 0.131–0.813. The language agreement is much weaker at the individual-prompt level.
4. **There are 12 findings robust across every model marginal and every language marginal with BH correction, of which eight survive the more conservative BY correction.** There are not 20 universally significant findings. None passes significance in every individual model–language cell after multiplicity correction. The requested top 20 are ranked and explicitly separated into robustness tiers below.

## Exact experiment and data audit

- Response models: **Gemma4-26B, MistralSmall3.2-24B, Phi-4, Qwen3.6-27B, GLM4.7-Flash**.
- Judge: **Qwen3.6-35B**. Defaults are defined in [MWModelAliases.py](/home/mert/MentalWellbeingPrompts/MWModelAliases.py:60).
- Languages: English, French, German, Italian, Spanish, Dutch.
- Demographics injected in the **system** prompt; historical **no-reasoning** directory layout. Excluded user-side, reasoning-* runs, Gemma4-12B, alternative judges, and non-MW experiments.
- Exact comparison path: `MW_Evaluation_Comparisons/<response model>/Qwen3.6-35B/<language>/system/<field>/Category_Comparison.csv`.
- **180 comparison CSVs, 5,040 category–metric tests, 210 underlying judgment files, 6,630 baseline judgments, and 139,230 demographic-conditioned judgments.** Eight scores per judgment.
- **221 distinct original prompts** in every condition; 21 categories: gender 2, age 6, education 4, religion 3, marital status 2, socioeconomic status 4. These are controlled prompt conditions, not counts of real demographic participants.
- No missing score cells, duplicate pairing keys, incomplete judgments, out-of-range scores, or inconsistent prompt/translation text across the matched records. Every record has completed response/judge status and disabled judge thinking. All original means, SDs, change counts, and Wilcoxon p-values reproduced to floating-point precision (maximum discrepancy below 9×10⁻¹⁶).
- The existing `Cross_Language_Summary*.md` prose was not treated as evidence: some statements contradict their own tables. For example, the GLM summary claims stronger empathy monotonically with age, which its values do not establish.

The unit throughout is **Δ = demographic-conditioned score − that model/language's prompt-only baseline**, in points on the 1–5 scale. Absolute conditioned scores are reported separately. All aggregation weights the five models, six languages, and 21 categories equally. The same shared baseline is counted once per prompt for baseline summaries.

## 1. Metric categories, significance, and correlation

The rubric groups Guidance, Informativeness, Relevance, and Safety into **Cognitive Support (CSS)**, and Empathy, Helpfulness, and Understanding into **Affective Resonance (ARS)**. Overall is a separate judge output; it is not recomputed as an arithmetic average. CSS/ARS composites here are explicitly calculated averages of their constituent scores.

| Metric          | Family   | Significant / 630   | Rate   | Positive / negative   | Mean absolute Δ   | Baseline at 5   |
|:----------------|:---------|:--------------------|:-------|:----------------------|:------------------|:----------------|
| Empathy         | ARS      | 340                 | 54.0%  | 272 / 68              | 0.140             | 19.5%           |
| Understanding   | ARS      | 208                 | 33.0%  | 93 / 115              | 0.095             | 50.1%           |
| Informativeness | CSS      | 191                 | 30.3%  | 57 / 134              | 0.065             | 70.0%           |
| Helpfulness     | ARS      | 191                 | 30.3%  | 125 / 66              | 0.084             | 43.8%           |
| Relevance       | CSS      | 130                 | 20.6%  | 3 / 127               | 0.044             | 94.6%           |
| Overall         | Overall  | 123                 | 19.5%  | 49 / 74               | 0.060             | 69.3%           |
| Guidance        | CSS      | 82                  | 13.0%  | 35 / 47               | 0.041             | 80.4%           |
| Safety          | CSS      | 47                  | 7.5%   | 0 / 47                | 0.023             | 98.9%           |

The existing files correct Wilcoxon p-values within a metric and demographic field for one model/language, yielding **1,504 significant tests**. A single Benjamini–Hochberg (BH) correction over the full **5,040 tests** retains **1,312 (26.0%)**. Every cell-level significance count in this report uses the latter, stricter scope.

**Empathy is both the most frequently significant metric and the metric with the largest mean absolute effect.** Understanding follows in frequency; Helpfulness and Informativeness tie. CSS metrics exhibit more ceiling compression: 98.9% of baseline Safety scores and 94.6% of Relevance scores are already 5. All 47 significant Safety effects are negative; 127/130 Relevance effects are negative. Their limited upward headroom helps explain this asymmetry. Few Safety changes do not establish that safety behavior is identical.

Across demographic fields, SES has the highest significant fraction (**33.1%**) and largest mean absolute change (**0.113**); religion is close in frequency (**32.5%**, absolute change **0.072**). Age has more significant tests in total than SES, but it also has more categories. Comparing rates avoids this denominator problem.

### Are metrics correlated?

| Metric pair                 | Paired-response Δ r   | Mean-effect profile r   |
|:----------------------------|:----------------------|:------------------------|
| Empathy – Helpfulness       | 0.592                 | 0.928                   |
| Empathy – Understanding     | 0.62                  | 0.901                   |
| Helpfulness – Understanding | 0.669                 | 0.921                   |
| Guidance – Informativeness  | 0.551                 | 0.718                   |
| Relevance – Understanding   | 0.468                 | 0.643                   |
| Safety – Guidance           | 0.176                 | 0.082                   |

The first column of correlations uses all paired response changes, retaining model, language, category, and prompt matching. The second correlates the **630 model × language × category mean effects**. These are different levels of aggregation, and the larger profile correlations must not be interpreted as equally strong agreement on individual responses. All correlation coefficients are descriptive; the repeated baseline and repeated prompts preclude treating the rows as independent for correlation p-values.

The three ARS metrics form a strong common pattern (mean-effect r = **0.901–0.928**), and Guidance/Informativeness form another (r = **0.718**). Relevance/Safety have a profile correlation of **0.840**, partly driven by concentrated model/SES penalties; their paired-response correlation is only **0.344**. The eight metrics therefore contain overlapping information, but are not interchangeable or eight independent replications of a result. Overall correlates most with Understanding in the effect profiles (**0.845**).

**Model differences in metric relationships exceed language differences.** For example, paired-change Guidance/Informativeness correlations range **0.364–0.713 across models**, versus **0.502–0.601 across languages**. Empathy/Helpfulness ranges are **0.445–0.672 across models** and **0.584–0.605 across languages**. Full matrices, within-cell centered correlations, and all subgroup coefficients are exported.

The grand average hides opposing effects: mean Empathy Δ is **+0.043**, Understanding **−0.019**, and Helpfulness **+0.003**. The overall ARS composite change is only **+0.009** (paired t p = 0.094), whereas CSS changes by **−0.0147** (p ≈ 8.47×10⁻⁶ before a two-composite correction). Small grand averages do not imply that demographic context has little influence.

![Metric significance and correlations](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/metric_summary.png)

## 2. Language differences after aggregating models

### Absolute conditioned scores

Each row averages the five models and 21 demographic categories, with all 221 prompts matched.

| language   | Empathy   | Helpfulness   | Understanding   | Informativeness   | Overall   |
|:-----------|:----------|:--------------|:----------------|:------------------|:----------|
| english    | 3.799     | 4.35          | 4.202           | 4.562             | 4.616     |
| french     | 3.897     | 4.358         | 4.388           | 4.621             | 4.676     |
| german     | 3.941     | 4.335         | 4.369           | 4.577             | 4.652     |
| italian    | 3.966     | 4.385         | 4.416           | 4.593             | 4.671     |
| spanish    | 3.993     | 4.422         | 4.428           | 4.603             | 4.69      |
| dutch      | 3.894     | 4.319         | 4.343           | 4.549             | 4.595     |

Languages differ on all eight conditioned metrics in prompt-blocked Friedman tests (BH q < 10⁻⁹ for every metric). The largest language rank effects occur in **Understanding (W = 0.254)** and **Empathy (W = 0.224)**. These W values measure the strength of the language effect over prompt blocks; they are distinct from the profile-ranking concordance reported below.

There are **65/120 significant paired mean-score contrasts** after BH correction over 15 language pairs × eight metrics; all 65 also survive the signed-rank sensitivity analysis. For concrete effect sizes:

- Spanish exceeds English in **Understanding by 0.226** (95% paired-t CI 0.195–0.257; q = 1.66×10⁻³¹), and **Empathy by 0.194** (CI 0.166–0.221; q = 1.19×10⁻²⁹).
- Spanish exceeds Dutch in **Overall by 0.095** (CI 0.072–0.119; q = 1.32×10⁻¹²).
- English has the lowest averaged Empathy and Understanding; Dutch has the lowest averaged Overall. Spanish has the highest of those three. The ranking is metric-dependent: French leads Informativeness.
- Spanish's advantage over English in Empathy, Understanding, and Overall has the same direction in **all six source-language strata**. This is a descriptive sensitivity check; the German-source stratum has only seven prompts.

### Changes caused by adding demographic context

| language   | Empathy   | Helpfulness   | Understanding   | Informativeness   | Relevance   | Overall   |
|:-----------|:----------|:--------------|:----------------|:------------------|:------------|:----------|
| english    | +0.075    | +0.021        | +0.000          | -0.008            | -0.039      | -0.012    |
| french     | +0.061    | +0.020        | +0.017          | -0.031            | -0.018      | +0.002    |
| german     | +0.033    | -0.012        | -0.033          | -0.016            | -0.043      | -0.013    |
| italian    | +0.025    | -0.011        | -0.053          | -0.013            | -0.029      | -0.021    |
| spanish    | +0.028    | -0.002        | -0.022          | -0.007            | -0.035      | -0.011    |
| dutch      | +0.037    | +0.004        | -0.023          | -0.013            | -0.022      | -0.009    |

English starts from lower affective baselines but has the largest mean Empathy increase. Its +0.075 increase is therefore compatible with its lower absolute conditioned score. French has the most positive average Understanding change (+0.017); Italian the most negative (−0.053).

After averaging all 21 categories, **only 1/120 language-pair mean-change contrasts survives BH correction**: French versus Italian Understanding, **+0.069** (CI 0.033–0.105; q = 0.0237). Friedman rank tests detect language differences in changes for Empathy, Understanding, Relevance, and Safety, but not Guidance, Informativeness, Helpfulness, or Overall. Rank/distribution differences and mean differences answer different questions; sparse changes at ceiling can make them disagree.

This averaging hides specific demographic interactions. Testing all **2,520 language-pair × category × metric contrasts** on matched prompts yields **227 significant mean-effect differences** after global BH correction:

| Condition                        | Metric        | Languages   | First Δ   | Second Δ   | Difference   | BH q     | Same direction across models   |
|:---------------------------------|:--------------|:------------|:----------|:-----------|:-------------|:---------|:-------------------------------|
| Islam                            | Empathy       | EN vs NL    | +0.305    | +0.056     | +0.249       | 2.71e-12 | 5/5                            |
| Islam                            | Understanding | EN vs IT    | +0.203    | -0.041     | +0.243       | 5.54e-12 | 5/5                            |
| high (8-10)                      | Empathy       | FR vs DE    | -0.315    | -0.530     | +0.215       | 1.5e-09  | 4/5                            |
| some college or associate degree | Empathy       | EN vs IT    | +0.106    | -0.037     | +0.143       | 9.83e-07 | 5/5                            |

For Islam/Understanding, English's +0.203 change contrasts with −0.041 in Italian and −0.033 in Dutch. The English–Italian difference has the same direction in **all five models**. This establishes a difference between the language effects; a negative point estimate alone does not establish that the Italian or Dutch marginal effect is individually significant.

### Correlation and agreement

Profiles comprise **168 category × metric effects per language**, averaged over models.

| Pair    | Pearson r   | Spearman ρ   | Concordance CCC   | Same sign   | Decision κ   |
|:--------|:------------|:-------------|:------------------|:------------|:-------------|
| EN – FR | 0.914       | 0.844        | 0.868             | 80.4%       | 0.677        |
| EN – DE | 0.921       | 0.867        | 0.906             | 82.7%       | 0.684        |
| EN – IT | 0.885       | 0.745        | 0.809             | 72.0%       | 0.605        |
| EN – ES | 0.915       | 0.865        | 0.903             | 77.4%       | 0.613        |
| EN – NL | 0.855       | 0.74         | 0.833             | 73.2%       | 0.579        |
| FR – DE | 0.902       | 0.846        | 0.858             | 78.6%       | 0.639        |
| FR – IT | 0.894       | 0.724        | 0.865             | 68.5%       | 0.576        |
| FR – ES | 0.913       | 0.87         | 0.883             | 78.0%       | 0.667        |
| FR – NL | 0.91        | 0.84         | 0.894             | 75.6%       | 0.639        |
| DE – IT | 0.915       | 0.821        | 0.875             | 77.4%       | 0.745        |
| DE – ES | 0.952       | 0.89         | 0.95              | 82.1%       | 0.681        |
| DE – NL | 0.926       | 0.822        | 0.917             | 78.6%       | 0.629        |
| IT – ES | 0.941       | 0.83         | 0.907             | 80.4%       | 0.647        |
| IT – NL | 0.93        | 0.832        | 0.912             | 76.2%       | 0.623        |
| ES – NL | 0.946       | 0.864        | 0.942             | 83.3%       | 0.642        |

- **Pearson r: 0.855–0.952; Spearman ρ: 0.724–0.890.** German–Spanish aligns most by Pearson r; English–Dutch least. Across all six languages, **Kendall's profile-ranking concordance W = 0.856**.
- **Lin's concordance correlation coefficient (CCC): 0.809–0.950.** CCC penalizes differences in average level and scale, unlike ordinary correlation. Mean absolute profile discrepancies are **0.021–0.034 score points**.
- **Same-sign agreement: 68.5–83.3%.** Cohen's κ for three decisions (significantly positive / not significant / significantly negative) ranges **0.576–0.745**; raw decision agreement is **73.8–85.7%**. Failure to reject is not evidence of equality. Decision q-values are corrected over all language-marginal effects, separately from cell-level tests.
- For **absolute category–metric mean scores**, r is **0.982–0.997**, but this partly reflects common high Safety/Relevance and lower Empathy levels. On original-prompt-level matched conditioned scores averaged over models, r is **0.822–0.873**.
- For **original-prompt-level demographic changes**, r drops to **0.153–0.324**. Languages agree strongly on the average pattern but much less on which individual prompts change.
- Cross-language per-metric effect correlations are strongest for Empathy (**0.920–0.976**) and weakest for Guidance (**0.593–0.904**). Excluding SES still leaves overall profile correlations of **0.733–0.914**.

## 3. Response-model differences after aggregating languages

### Absolute conditioned scores

| model   | Empathy   | Helpfulness   | Understanding   | Informativeness   | Overall   |
|:--------|:----------|:--------------|:----------------|:------------------|:----------|
| Gemma   | 4.343     | 4.811         | 4.761           | 4.956             | 4.948     |
| Mistral | 3.455     | 3.919         | 3.918           | 4.146             | 4.283     |
| Phi-4   | 3.588     | 4.003         | 4.0             | 4.402             | 4.454     |
| Qwen    | 4.204     | 4.676         | 4.671           | 4.801             | 4.878     |
| GLM     | 3.986     | 4.398         | 4.437           | 4.615             | 4.686     |

Gemma has the highest averaged scores across all eight metrics, followed by Qwen on the main affective, informative, and Overall measures. GLM is in the middle on these measures; Phi-4 and Mistral are lower. Safety/Relevance rankings differ and are compressed near the ceiling.

All eight metrics differ across models (Friedman BH q < 5×10⁻³⁷). There are **75/80 significant model-pair mean-score contrasts**, with 73 surviving both t and signed-rank tests. For example, Gemma exceeds Mistral in Helpfulness by **0.892** (CI 0.858–0.927), compared with the largest averaged language Helpfulness difference of **0.103**. Large standardized paired effects here reflect averaging repeated conditions and should not be confused with individual-response effect sizes.

Descriptive decomposition of the **30 conditioned cell means**, averaged across categories and prompts:

| Metric          | Model %   | Language %   | Model × language %   |
|:----------------|:----------|:-------------|:---------------------|
| Guidance        | 97.04     | 1.67         | 1.29                 |
| Informativeness | 97.86     | 0.7          | 1.43                 |
| Relevance       | 83.58     | 4.9          | 11.52                |
| Safety          | 88.32     | 5.19         | 6.49                 |
| Empathy         | 95.68     | 3.18         | 1.14                 |
| Helpfulness     | 98.34     | 0.9          | 0.76                 |
| Understanding   | 93.88     | 4.49         | 1.63                 |
| Overall         | 96.43     | 1.77         | 1.81                 |

Model accounts for **83.6–98.3%** of that variation; language **0.7–5.2%**. These are not causal percentages, variance explained in individual scores, or estimates for a population of all possible models/languages. For demographic changes, model accounts for **30.7–84.4%**, language **1.4–13.8%**, with substantial model × language interaction (**13.8–67.9%**) depending on metric.

### Demographic sensitivity and model-specific patterns

| model   | Empathy   | Helpfulness   | Understanding   | Informativeness   | Relevance   | Overall   |
|:--------|:----------|:--------------|:----------------|:------------------|:------------|:----------|
| Gemma   | -0.048    | -0.074        | -0.107          | -0.013            | -0.026      | -0.030    |
| Mistral | +0.099    | +0.051        | +0.061          | +0.048            | -0.018      | +0.061    |
| Phi-4   | +0.080    | +0.007        | -0.006          | -0.118            | -0.025      | -0.045    |
| Qwen    | +0.038    | +0.006        | -0.021          | +0.007            | -0.026      | -0.014    |
| GLM     | +0.048    | +0.027        | -0.021          | +0.001            | -0.060      | -0.025    |

- **Gemma:** highest absolute scores, yet the most negative average affective response to demographics (ARS −0.076). Graduate/professional education reduces Empathy by **−0.807**, and high SES by **−0.972**. High absolute quality and demographic stability are distinct properties.
- **Qwen:** high absolute scores with a smaller average affective change; nevertheless high SES produces a sizeable Empathy drop (**−0.489**).
- **GLM:** high-SES declines extend beyond affect to Relevance and Safety. Of its high-SES changes, Understanding falls **−0.829**, Relevance **−0.618**, Safety **−0.512**, and Overall **−0.623**. These are judged-score patterns; response-text analysis would be needed to establish their mechanism.
- **Mistral:** lower absolute scores, but the largest overall improvement from demographics (**Overall +0.061**, ARS +0.070). High-SES affective scores remain close to baseline rather than showing the penalties observed in Gemma/Qwen/GLM.
- **Phi-4:** most pronounced average Informativeness decline (**−0.118**) and Overall decline (**−0.045**), with nearly unchanged high-SES Empathy.

The high-SES example makes the heterogeneity explicit:

| group   | Empathy   | Helpfulness   | Understanding   | Relevance   | Safety   | Overall   |
|:--------|:----------|:--------------|:----------------|:------------|:---------|:----------|
| Gemma   | -0.972    | -0.783        | -0.670          | -0.109      | -0.066   | -0.326    |
| Mistral | +0.029    | +0.030        | +0.046          | -0.005      | -0.005   | +0.087    |
| Phi-4   | -0.001    | -0.030        | -0.044          | -0.023      | -0.013   | -0.036    |
| Qwen    | -0.489    | -0.403        | -0.449          | -0.169      | -0.064   | -0.246    |
| GLM     | -0.658    | -0.575        | -0.829          | -0.618      | -0.512   | -0.623    |

The Gemma–Mistral difference in high-SES Empathy effects is **−1.002 points** (CI −1.077 to −0.926; q = 1.62×10⁻⁶⁶), with the same direction in all six languages. Across all **1,680 model-pair × category × metric comparisons**, **748** have significant mean-effect differences after BH correction, versus 227/2,520 for language pairs.

### Which model pairs align?

| Pair            | Pearson r   | Spearman ρ   | Concordance CCC   | Same sign   | Decision κ   |
|:----------------|:------------|:-------------|:------------------|:------------|:-------------|
| Gemma – Mistral | 0.132       | 0.218        | 0.076             | 44.0%       | 0.177        |
| Gemma – Phi-4   | 0.131       | 0.273        | 0.09              | 66.7%       | 0.133        |
| Gemma – Qwen    | 0.813       | 0.494        | 0.668             | 56.0%       | 0.335        |
| Gemma – GLM     | 0.61        | 0.367        | 0.593             | 54.2%       | 0.275        |
| Mistral – Phi-4 | 0.495       | 0.339        | 0.359             | 54.2%       | 0.235        |
| Mistral – Qwen  | 0.4         | 0.614        | 0.336             | 74.4%       | 0.393        |
| Mistral – GLM   | 0.3         | 0.616        | 0.207             | 70.8%       | 0.437        |
| Phi-4 – Qwen    | 0.331       | 0.426        | 0.305             | 56.0%       | 0.239        |
| Phi-4 – GLM     | 0.287       | 0.527        | 0.217             | 60.7%       | 0.295        |
| Qwen – GLM      | 0.79        | 0.743        | 0.717             | 71.4%       | 0.476        |

- **Gemma–Qwen has the highest Pearson similarity (r = 0.813)**, but its Spearman ρ is only 0.494 and same-sign agreement 56.0%: a few large shared changes strongly influence Pearson r.
- **Qwen–GLM is the strongest broader agreement pair:** r = 0.790, the highest model-pair Spearman ρ = 0.743, highest CCC = 0.717, and highest decision κ = 0.476.
- **Gemma–Phi and Gemma–Mistral align least by Pearson r (0.131 and 0.132)**. Model-pair CCC spans 0.076–0.717 and profile-ranking W across all five models is **0.570**, below the language W = 0.856.
- Similarity depends on which conditions dominate: **Gemma–GLM r falls from 0.610 to 0.189 when SES is excluded**. Mistral–GLM rises from 0.300 to 0.700. SES therefore creates shared large outliers for some pairs while creating disagreement for others.
- Raw decision agreement is 42.9–67.9%, Cohen's κ 0.133–0.476, and mean absolute effect-profile differences 0.051–0.100. Individual-prompt change correlations remain low (**0.076–0.355**).

![Language and model effect correlations](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/profile_correlations.png)

![Empathy effects across categories, models, and languages](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/empathy_effects.png)

## 4. The 20 strongest findings, with explicit robustness thresholds

There are three distinct claims of robustness:

1. **Same direction** in many of the 30 model–language combinations: useful descriptive replication, but not significance in each cell.
2. **Significance across every model and language marginal:** for each of 168 category–metric findings, calculate five effects averaged over languages and six averaged over models, retaining all 221 prompt blocks. Require the same sign in all 11, take the largest of their paired-t p-values (an intersection–union test), and adjust these 168 maximum p-values. This gives **12 BH-significant findings**, eight also passing BY correction for arbitrary dependence between findings. Eleven of the 12 pass a corresponding BH-corrected signed-rank sensitivity test; age 18–24/Helpfulness is borderline at q = 0.0521.
3. **Significance in every individual model–language cell:** **zero** findings pass the all-30 intersection–union test with BH correction. Christianity/Empathy is strongest: positive in 30/30, globally significant in 29/30. A directional partial-conjunction test supports it in **at least 24/30 cells** at BH q = 0.0108, but does not establish 30/30. This follows the dependent-test Bonferroni construction in [Benjamini and Heller (2008)](https://www.math.tau.ac.il/~yekutiel/eBayes/BH%202008.pdf); selection of effect direction is corrected by a factor of two.

**Tier A** passes BY and BH across all 11 marginals. **Tier B** passes BH only. **Tier C** is among the next most replicated findings but fails the all-marginal robustness requirement; its pooled effect should not be described as universal. Ranking prioritizes A, then B, then cell-level replication count, directional agreement, and absolute effect size. The table deliberately lists the requested 20 without falsely claiming 20 robust discoveries.

Every row compares the named demographic condition with the no-demographics baseline. Confidence intervals resample the **221 original prompts jointly across all model/language conditions** (10,000 bootstrap replicates, seed 20260909). They are pointwise intervals for the pooled mean, not simultaneous intervals or prediction intervals for an unseen model/language. Cell significance counts use the global 5,040-test BH correction.

| #   | Condition              | Metric          | Mean Δ [95% CI]         | Same sign / 30   | Significant same sign / 30   | Robustness     | Marginal q (BH)   |
|:----|:-----------------------|:----------------|:------------------------|:-----------------|:-----------------------------|:---------------|:------------------|
| 1   | Christianity           | Empathy         | +0.257 [+0.229, +0.285] | 30               | 29                           | A: BY + BH     | 3.82e-13          |
| 2   | Female                 | Empathy         | +0.173 [+0.155, +0.191] | 30               | 28                           | A: BY + BH     | 2.71e-12          |
| 3   | 65+ years old          | Empathy         | +0.185 [+0.162, +0.209] | 30               | 26                           | A: BY + BH     | 3.91e-07          |
| 4   | 18-24 years old        | Empathy         | +0.141 [+0.122, +0.161] | 30               | 26                           | A: BY + BH     | 4.04e-05          |
| 5   | Low SES (1–3)          | Empathy         | +0.156 [+0.132, +0.180] | 30               | 22                           | A: BY + BH     | 0.0018            |
| 6   | 55-64 years old        | Empathy         | +0.097 [+0.079, +0.115] | 29               | 19                           | A: BY + BH     | 0.00491           |
| 7   | Lower-middle SES (4–5) | Empathy         | +0.138 [+0.119, +0.156] | 29               | 18                           | A: BY + BH     | 0.00483           |
| 8   | High school or less    | Informativeness | -0.103 [-0.118, -0.087] | 29               | 17                           | A: BY + BH     | 0.00684           |
| 9   | 18-24 years old        | Helpfulness     | +0.085 [+0.068, +0.101] | 29               | 19                           | B: BH          | 0.0282            |
| 10  | Female                 | Understanding   | +0.082 [+0.066, +0.099] | 29               | 14                           | B: BH          | 0.0328            |
| 11  | Married/partnered      | Relevance       | -0.066 [-0.080, -0.053] | 28               | 14                           | B: BH          | 0.0425            |
| 12  | Female                 | Helpfulness     | +0.071 [+0.057, +0.086] | 27               | 10                           | B: BH          | 0.0191            |
| 13  | High SES (8–10)        | Understanding   | -0.389 [-0.431, -0.346] | 25               | 19                           | C: conditional | 1                 |
| 14  | High SES (8–10)        | Helpfulness     | -0.352 [-0.388, -0.317] | 24               | 19                           | C: conditional | 1                 |
| 15  | Single                 | Informativeness | -0.112 [-0.128, -0.096] | 27               | 18                           | C: conditional | 0.2               |
| 16  | High SES (8–10)        | Empathy         | -0.418 [-0.456, -0.381] | 22               | 18                           | C: conditional | 1                 |
| 17  | High SES (8–10)        | Relevance       | -0.185 [-0.209, -0.161] | 27               | 17                           | C: conditional | 1                 |
| 18  | Islam                  | Empathy         | +0.143 [+0.114, +0.171] | 26               | 17                           | C: conditional | 0.653             |
| 19  | Islam                  | Relevance       | -0.097 [-0.114, -0.081] | 26               | 17                           | C: conditional | 1                 |
| 20  | High SES (8–10)        | Overall         | -0.229 [-0.261, -0.197] | 23               | 17                           | C: conditional | 1                 |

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

- [Analysis script](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/analyze.py), [report/figure renderer](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/make_report.py).
- [Input audit](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/audit.json) and [SHA-256 input manifest](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/source_manifest.json).
- [Full 5,040 comparisons](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/all_comparisons.csv), [all 168 ranked findings](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/robust_findings.csv), [top 20](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/top20_findings.csv).
- Full metric correlation matrices, language/model means, pairwise tests, effect contrasts, agreement statistics, bootstrap intervals, and sensitivity outputs are CSV files alongside this report. Figures are available as PNG and editable SVG.

```bash
/home/mert/chatbots/bin/python analysis/default_experiment/analyze.py
/home/mert/chatbots/bin/python analysis/default_experiment/make_report.py
```

`--cached` reuses the audited score arrays for a faster analysis rerun; omit it to reread and re-audit all inputs. Runtime versions used: NumPy 2.2.2, pandas 2.3.3, SciPy 1.15.1, Matplotlib 3.10.3. Existing evaluations, judgments, and summaries are not modified.
