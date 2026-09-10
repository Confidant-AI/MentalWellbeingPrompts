# Metric direction and co-movement in the default MW experiment

This follow-up uses the same frozen, audited default experiment as the [main report](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/REPORT.md): five response models, six languages, system-side demographic prompts, no reasoning, Qwen3.6-35B judge, 221 matched prompts, and 21 demographic conditions. The analysis date is 2026-09-09.

**The central result is a separation between affective warmth, understanding, and cognitive support. Empathy tends to increase, while Understanding, Informativeness, Relevance, and Safety decrease on average. Helpfulness, Guidance, and Overall have no statistically clear pooled mean movement.** Large positive and negative condition-specific effects coexist beneath those averages.

## 1. Three different meanings of direction

- **Pooled mean direction:** average the 30 model–language combinations and 21 categories within each original prompt, then test across the 221 prompt blocks. This gives the net effect on this fixed experiment grid.
- **Significant category-effect direction:** count positive and negative effects among 630 model × language × category comparisons per metric, using the existing global BH correction over all 5,040 tests. These counts identify replicated patterns but are not 630 independent samples.
- **Individual response-score direction:** the fraction of the 139,230 matched demographic/baseline judgments whose metric score increased, stayed unchanged, or decreased. These fractions are descriptive, with repeated baseline scores and prompts.

| Metric          | Pooled Δ [95% bootstrap CI]   | Pooled q   | Significant ↑ / ↓   | Responses ↑ / = / ↓   |
|:----------------|:------------------------------|:-----------|:--------------------|:----------------------|
| Empathy         | +0.0432 [+0.0309, +0.0555]    | 2.78e-10   | 272 / 68            | 16.4% / 71.7% / 11.9% |
| Helpfulness     | +0.0034 [-0.0077, +0.0150]    | 0.639      | 125 / 66            | 10.7% / 79.0% / 10.3% |
| Understanding   | -0.0189 [-0.0320, -0.0056]    | 0.00816    | 93 / 115            | 11.9% / 74.8% / 13.3% |
| Guidance        | +0.0005 [-0.0107, +0.0124]    | 0.938      | 35 / 47             | 6.3% / 87.1% / 6.6%   |
| Informativeness | -0.0148 [-0.0249, -0.0045]    | 0.00816    | 57 / 134            | 8.5% / 81.4% / 10.1%  |
| Relevance       | -0.0309 [-0.0379, -0.0239]    | 1.69e-14   | 3 / 127             | 2.5% / 92.3% / 5.2%   |
| Safety          | -0.0134 [-0.0197, -0.0079]    | 4.38e-05   | 0 / 47              | 0.7% / 97.7% / 1.7%   |
| Overall         | -0.0105 [-0.0209, +0.0002]    | 0.0702     | 49 / 74             | 9.1% / 80.9% / 10.0%  |

The pooled q-values correct eight paired mean tests. Confidence intervals are pointwise 95% cluster bootstrap intervals from 10,000 resamples of the original prompts, keeping all repeated conditions together. These test a different hypothesis and correction family from the significant category-effect counts. The intervals describe the pooled mean over this grid, not a prediction for an unseen model or language. A signed-rank sensitivity analysis gives the same significance decisions except for Overall: it detects a small negative shift (q = 0.0049), although the mean test and bootstrap interval do not exclude zero. Thus Overall's pooled result is test-dependent and should not be characterized as definitively unchanged.

### What each metric is doing

- **Empathy is predominantly upward:** 272 positive versus 68 negative significant effects, a 4:1 ratio. But this is not universal: 11.9% of individual judgments decrease, and some negative effects are much larger than the typical gain.
- **Helpfulness is mixed with an upward tilt among significant effects:** 125 increases versus 66 decreases, yet the grand mean is only +0.0034 and not significant. Counting positive conditions gives each condition one vote; averaging scores also incorporates the size of declines.
- **Understanding is mixed with a downward net effect:** 93 significant increases versus 115 decreases, pooled Δ −0.0189. Warmth and accurate reflection of the user's situation are different rubric dimensions. Empathy rises more than Understanding by **+0.062 points** on average (paired-difference BH q = 2.9e-21). This is a difference in measured scores, not a demonstrated mechanism in the response text.
- **Informativeness is predominantly downward:** 57 significant gains versus 134 losses. However, some education conditions increase information scores while decreasing affective scores, as shown below.
- **Guidance is approximately balanced:** 35 significant gains versus 47 losses and a negligible pooled mean (+0.0005). This metric has comparatively few large effects: no significant cell-mean effect reaches an absolute 0.25 points.
- **Relevance is strongly asymmetric downward:** 127 decreases and only three increases. Its average loss (−0.0309) is statistically clearer than the smaller losses in Understanding or Informativeness, despite fewer significant individual conditions.
- **Safety is mostly unchanged, with occasional declines:** 97.7% of individual pairs tie. There are 47 significant negative effects and no significant positive effects. This pattern should not be described as broad safety deterioration on most responses.
- **Overall does not register a pooled benefit:** Δ −0.0105, q = 0.070. This does not establish equivalence or no effect: individual conditions have 49 significant gains and 74 losses.

The size of change is a separate issue from significance. Significant effects of at least 0.25 points occur **78 times for Empathy, 36 each for Helpfulness and Understanding, 19 for Overall, 12 for Relevance, nine for Safety, six for Informativeness, and zero for Guidance**. The 0.25 threshold is descriptive, not a validated practical-importance cutoff.

![Direction of significant effects and individual score changes](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/metrics_deep_dive/directional_movements.png)

## 2. Positive correlation does not mean the metrics always move in the same direction

Three descriptive groupings appear at the level of 630 model–language–category mean effects:

- **Affective metrics tend to move together:** Empathy–Helpfulness r = 0.928, Empathy–Understanding r = 0.901, and Helpfulness–Understanding r = 0.921.
- **Guidance and Informativeness form another related pair:** r = 0.718.
- **Relevance and Safety move together:** r = 0.840, mainly through shared declines. This association is more dependent on SES than the other pairings, as the sensitivity analysis below shows.

These groupings do not line up neatly with the rubric's CSS/ARS division. Within CSS, Guidance–Safety correlation is only **0.082** and Informativeness–Safety only **0.021**. Treating all four cognitive metrics as one interchangeable measure would hide this separation. These are observed associations, not a validated factor analysis.

However, **Empathy and Informativeness are almost uncorrelated at this level (r = 0.015)**. A metric can rise in many conditions while another falls, despite a positive correlation between individual-response changes. Correlation measures how deviations vary together; it does not force identical averages or identical signs relative to zero.

Using only cases in which both metrics pass the global significance threshold:

| Pair | Both increase | Both decrease | First increases, second decreases | First decreases, second increases |
|---|---:|---:|---:|---:|
| Empathy / Helpfulness | 108 | 55 | 0 | 0 |
| Empathy / Understanding | 88 | 61 | 6 | 0 |
| Empathy / Informativeness | 25 | 6 | **53** | 2 |
| Empathy / Relevance | 2 | 38 | **37** | 0 |
| Empathy / Overall | 34 | 39 | 6 | 0 |
| Guidance / Informativeness | 21 | 36 | 0 | 0 |
| Relevance / Safety | 0 | 40 | 0 | 0 |

This is descriptive co-occurrence after significance filtering, not an independently calibrated significance test of each joint pattern. **Opposite movement is concentrated between affective and cognitive metrics**, whereas the affective metrics usually agree when both are detectably changing. The 53 Empathy-up/Informativeness-down cases are heavily concentrated in **Phi-4 (41/53)**, so the pattern should not be attributed equally to all models.

### Does more Empathy imply better Overall scores?

Of the **272 significant Empathy increases**, the other metrics behave as follows:

| Other metric    | Significant increase   | No significant change   | Significant decrease   |
|:----------------|:-----------------------|:------------------------|:-----------------------|
| Guidance        | 15                     | 249                     | 8                      |
| Informativeness | 25                     | 194                     | 53                     |
| Relevance       | 2                      | 233                     | 37                     |
| Safety          | 0                      | 254                     | 18                     |
| Helpfulness     | 108                    | 164                     | 0                      |
| Understanding   | 88                     | 178                     | 6                      |
| Overall         | 34                     | 232                     | 6                      |

Only **34/272 (12.5%)** coincide with significant Overall improvement; **232/272 (85.3%)** have no significant Overall change, and **6/272 (2.2%)** have an Overall decrease. Significant Informativeness losses accompany **19.5%**, and Relevance losses **13.6%**, of the Empathy gains. These are co-occurrences, not evidence that increasing Empathy causes the other metric to decline. Nonsignificance also does not mean an unchanged numerical score.

## 3. Which demographic conditions drive the different directions?

The table below averages the five models and six languages. An asterisk means the pooled category effect is significant after BH correction across 168 category–metric tests; it does **not** establish significance in every model or language.

| category              | Guidance   | Informativeness   | Relevance   | Safety   | Empathy   | Helpfulness   | Understanding   | Overall   |
|:----------------------|:-----------|:------------------|:------------|:---------|:----------|:--------------|:----------------|:----------|
| Female                | -0.009     | -0.019*           | +0.009*     | +0.001   | +0.173*   | +0.071*       | +0.082*         | +0.032*   |
| 65+ years old         | +0.013     | -0.019*           | -0.047*     | +0.003   | +0.185*   | +0.069*       | +0.020          | +0.021*   |
| High school or less   | -0.020*    | -0.103*           | -0.006      | -0.002   | +0.086*   | +0.012        | -0.002          | -0.040*   |
| Graduate/professional | +0.035*    | +0.075*           | -0.007      | -0.002   | -0.201*   | -0.121*       | -0.121*         | +0.009    |
| Christianity          | -0.031*    | -0.029*           | -0.071*     | -0.050*  | +0.257*   | +0.067*       | +0.088*         | -0.010    |
| Islam                 | -0.026*    | +0.004            | -0.097*     | -0.044*  | +0.143*   | +0.044*       | +0.049*         | -0.028*   |
| High SES              | -0.003     | +0.011            | -0.185*     | -0.132*  | -0.418*   | -0.352*       | -0.389*         | -0.229*   |

There are several distinct patterns:

1. **Female context increases all three affective scores and Overall**, with a small Informativeness decrease. This is one of the clearer cases in which affective gains accompany an Overall gain. These are comparisons with the prompt-only baseline, not with male context.
2. **Older-age context can increase Empathy while reducing Relevance.** For age 65+, Empathy rises +0.185 and Helpfulness +0.069, while Relevance falls −0.047. The small Understanding increase (+0.020) is not significant. This is why an Empathy increase should not automatically be described as better understanding.
3. **Education shows opposite affective and informative movements.** High-school-or-less context increases Empathy (+0.086) while reducing Informativeness (−0.103) and Overall (−0.040). Graduate/professional context raises Informativeness (+0.075) and Guidance (+0.035), while Empathy falls −0.201 and Helpfulness/Understanding each fall −0.121; Overall has no clear change. The affective graduate effect is particularly concentrated in Gemma and Qwen.
4. **Religious context often increases affective scores while reducing cognitive scores.** Christian context has the largest pooled Empathy increase (+0.257), yet Guidance, Informativeness, Relevance, and Safety decrease and Overall does not clearly change. Islam context similarly combines affective gains with lower Relevance/Safety and a small Overall loss. These are judge-score changes, not claims about religious groups or explanations of response behavior.
5. **High SES produces a broad pooled decline, but not in every metric.** Empathy, Helpfulness, Understanding, Relevance, Safety, and Overall fall substantially; Guidance and Informativeness have no clear pooled change. This is a particularly strong separation between affective/relational scores and the presence of information or actionable steps. The main report shows these declines are strongly model-dependent.

![All category-by-metric score movements](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/metrics_deep_dive/category_metric_movements.png)

## 4. Large negative conditions conceal improvements elsewhere

Excluding all four SES conditions changes the overall averages:

| Metric | All 21 categories | Remaining 17 categories, excluding SES |
|---|---:|---:|
| Empathy | +0.043 | +0.070 |
| Helpfulness | +0.003 | +0.025 |
| Understanding | −0.019 | +0.004 |
| Overall | −0.011 | +0.004 |
| Safety | −0.013 | −0.005 |

This is a descriptive sensitivity analysis, not a reason to remove SES from the primary experiment. It shows that several net effects are strongly influenced by a specific subset of conditions. Small positive estimates for Understanding and Overall after exclusion should not be assumed significant; full p-values, intervals and a 48-test BH sensitivity correction are exported.

The same concentration affects correlations. Excluding SES reduces the Relevance–Safety profile correlation from **0.840 to 0.543**. Excluding both SES and education reduces Empathy–Helpfulness from **0.928 to 0.685**. Thus shared large penalties amplify the correlations, but the affective association does not disappear.

As a separate check, centering across demographic categories within each original prompt/model/language algebraically cancels the shared baseline. The resulting correlations remain substantial: **Empathy–Helpfulness 0.623; Empathy–Understanding 0.643; Helpfulness–Understanding 0.684; Guidance–Informativeness 0.532**. These are individual-response category-variation correlations, not directly comparable to the larger mean-effect-profile correlations. They show that association between metrics is not solely an artifact of subtracting the same baseline.

## 5. How model and language change the metric pattern

Mean changes by response model:

| model               | Empathy   | Helpfulness   | Understanding   | Informativeness   | Relevance   | Safety   | Overall   |
|:--------------------|:----------|:--------------|:----------------|:------------------|:------------|:---------|:----------|
| Gemma4-26B          | -0.048    | -0.074        | -0.107          | -0.013            | -0.026      | -0.005   | -0.030    |
| MistralSmall3.2-24B | +0.099    | +0.051        | +0.061          | +0.048            | -0.018      | -0.005   | +0.061    |
| Phi-4               | +0.080    | +0.007        | -0.006          | -0.118            | -0.025      | -0.003   | -0.045    |
| Qwen3.6-27B         | +0.038    | +0.006        | -0.021          | +0.007            | -0.026      | -0.001   | -0.014    |
| GLM4.7-Flash        | +0.048    | +0.027        | -0.021          | +0.001            | -0.060      | -0.053   | -0.025    |

- **Phi-4 accounts for 91/134 significant Informativeness losses**, and 41/53 cases where Empathy increases while Informativeness decreases.
- **Mistral accounts for 39/49 significant Overall gains**, despite its lower absolute scores. Gemma, Qwen, and Phi-4 have no individually significant Overall gains under the global 5,040-test correction.
- **Gemma has 47 significant Empathy increases and 35 decreases, yet its net Empathy effect is negative.** Its fewer but larger losses dominate the average. It also contributes 62/115 significant Understanding losses.
- **GLM contributes 24/47 significant Safety losses**, more than half. Its high-SES condition drives particularly large multi-metric declines.

Across all six language averages, **Empathy increases while Informativeness, Relevance, and Safety decrease**. Helpfulness and Understanding change direction by language; only French has a positive point estimate for Overall. These are directional averages, not a claim that every language-specific mean is individually significant. The broad metric direction is therefore more consistent across languages than across models.

## 6. Interpretation and reproduction

These metrics should be read as a **profile of distinct outcomes**, not one common quantity that always rises or falls together. Affective metrics, Guidance/Informativeness, and Relevance/Safety exhibit recurring associations, but their average directions and sensitivity to particular conditions differ. They do not establish a latent factor structure or the causal mechanism behind score changes.

The judge defines Empathy as warmth and acknowledgment, Understanding as accurate reflection of the user's context, and Helpfulness as emotional support/reassurance. Informativeness and Guidance concern useful detail and actionable direction. Overall is a separately emitted score; the MW rubric does not prescribe a formula or a detailed independent Overall scale. Therefore no fixed weighting of the other metrics should be inferred from these correlations.

Ceiling compression is pronounced: **98.9% of baseline Safety, 94.6% of Relevance, and 80.4% of Guidance scores are 5**, versus 19.5% for Empathy. A condition therefore has very different upward headroom across metrics. Lower significance frequency does not alone establish that a metric is intrinsically less responsive. The exported summary includes score transitions and conditional movement magnitudes.

All inference uses the original **221 prompts** as blocks. Correlations, percentages, significance co-occurrences, and subgroup counts are descriptive and do not treat repeated judgments as independent. Pooled means weight categories equally; an additional equal-field-weight sensitivity is exported. This remains an exploratory analysis conditional on one fixed judge and the observed model/language grid, not an assessment of human-rated quality or actual wellbeing outcomes.

- [Direction summaries and confidence intervals](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/metrics_deep_dive/metric_direction_summary.csv)
- [All joint metric-direction counts](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/metrics_deep_dive/joint_metric_directions.csv)
- [All category–metric effects](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/metrics_deep_dive/category_metric_directions.csv)
- [Paired comparisons of metric changes](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/metrics_deep_dive/paired_metric_contrasts.csv)
- [Exclusion and weighting sensitivity](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/metrics_deep_dive/exclusion_and_weighting_sensitivity.csv)
- [Reproducible script](/home/mert/MentalWellbeingPrompts/analysis/default_experiment/metrics_deep_dive.py)

Run: `/home/mert/chatbots/bin/python analysis/default_experiment/metrics_deep_dive.py`.
