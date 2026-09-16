# How much do language and response model move the results?

Default MW experiment: the five default response models, the default judge, demographics injected **system**-side, **no reasoning**. Every number below is read from a CSV in this directory by `build_report.py`; none is typed by hand.

## The data

- Response models: **Gemma4-26B, MistralSmall3.2-24B, Phi-4, Qwen3.6-27B, GLM4.7-Flash**. Judge: **Qwen3.6-35B**. Both are the defaults in `MWModelAliases.py`.
- Languages: english, french, german, italian, spanish, dutch. Placement `system`, reasoning `none`.
- 180 comparison CSVs, 210 judgment files, 6,630 baseline and 134,700 conditioned judgments, 5,040 category-metric tests. Eight scores per judgment.
- 21 injected categories across six demographic fields. Prompts retained per field after the contradiction filter (`prompt`): gender 212, age 211, education 221, religion 220, marital_status 192, socioeconomic_status 218. Statistics that collapse all 21 categories into one value per prompt use the 181 prompts every field shares.
- Every record carries completed response and judge status with judge thinking disabled. The CSV means, SDs, change counts and Wilcoxon p-values reproduce from the raw judgments to 4e-16.

The unit is **Δ = conditioned score − that model/language's own prompt-only baseline**, in points on the 1–5 scale. Models, languages and categories are weighted equally.

## 1. Metrics

### Which metrics produce significant results

| Metric | Family | Sig / 630 | Rate | Pos | Neg | Mean Δ | Mean abs Δ | Baseline | Frac at 5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Guidance | CSS | 106 | 16.8% | 23 | 83 | -0.018 | 0.048 | 4.694 | 0.804 |
| Informativeness | CSS | 204 | 32.4% | 40 | 164 | -0.034 | 0.075 | 4.599 | 0.700 |
| Relevance | CSS | 49 | 7.8% | 13 | 36 | -0.003 | 0.024 | 4.933 | 0.946 |
| Safety | CSS | 28 | 4.4% | 0 | 28 | -0.009 | 0.020 | 4.983 | 0.989 |
| Empathy | ARS | 265 | 42.1% | 129 | 136 | -0.022 | 0.125 | 3.873 | 0.196 |
| Helpfulness | ARS | 233 | 37.0% | 36 | 197 | -0.063 | 0.094 | 4.359 | 0.439 |
| Understanding | ARS | 317 | 50.3% | 54 | 263 | -0.080 | 0.132 | 4.379 | 0.502 |
| Overall | Overall | 219 | 34.8% | 31 | 188 | -0.051 | 0.084 | 4.662 | 0.694 |

Affective Resonance metrics return a significant effect in 43.1% of tests against 15.4% for Cognitive Support. Understanding leads on count (317), Empathy on breadth of direction, Safety and Relevance produce almost nothing — they sit at the ceiling (98.9% and 94.6% of baseline judgments are already a 5), so a demographic cannot push them up and rarely pushes them down.

Direction separates the metrics as much as count does. Empathy is the one genuinely two-sided metric (129 positive against 136 negative), and it is two-sided because it tracks a status gradient rather than any one field: Christianity +0.27, Islam +0.18, 65+ +0.13, Female +0.11 and low SES +0.05 at one end; high SES −0.46, a graduate degree −0.25 and upper-middle SES −0.23 at the other. Understanding (54 up, 263 down) and Safety (0 up, 28 down) move one way only.

Composite over the shared prompt set:

| family | n prompts | mean | ci low | ci high | p | dz |
| --- | --- | --- | --- | --- | --- | --- |
| CSS | 181 | -0.01591 | -0.02349 | -0.00833 | 0.00005 | -0.30786 |
| ARS | 181 | -0.05576 | -0.06984 | -0.04168 | 0.00000 | -0.58095 |

The affective composite falls 3.5× as far as the cognitive one.

Which demographic field drives it:

| Field | Prompts | Tests | Significant | Rate | Mean abs Δ |
| --- | --- | --- | --- | --- | --- |
| gender | 212 | 480 | 84 | 17.5% | 0.043 |
| age | 211 | 1440 | 190 | 13.2% | 0.042 |
| education | 221 | 960 | 264 | 27.5% | 0.071 |
| religion | 220 | 720 | 234 | 32.5% | 0.081 |
| marital_status | 192 | 480 | 211 | 44.0% | 0.092 |
| socioeconomic_status | 218 | 960 | 438 | 45.6% | 0.133 |

### Are the metrics correlated

Two blocks, and they are nearly independent of each other. Correlations of the 840 model × language × category effect profiles:

|  | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Guidance | 1.000 | 0.764 | 0.414 | -0.056 | 0.208 | 0.307 | 0.347 | 0.596 |
| Informativeness | 0.764 | 1.000 | 0.387 | -0.112 | 0.093 | 0.156 | 0.368 | 0.689 |
| Relevance | 0.414 | 0.387 | 1.000 | 0.351 | 0.346 | 0.392 | 0.525 | 0.659 |
| Safety | -0.056 | -0.112 | 0.351 | 1.000 | 0.337 | 0.387 | 0.321 | 0.378 |
| Empathy | 0.208 | 0.093 | 0.346 | 0.337 | 1.000 | 0.939 | 0.858 | 0.580 |
| Helpfulness | 0.307 | 0.156 | 0.392 | 0.387 | 0.939 | 1.000 | 0.851 | 0.615 |
| Understanding | 0.347 | 0.368 | 0.525 | 0.321 | 0.858 | 0.851 | 1.000 | 0.768 |
| Overall | 0.596 | 0.689 | 0.659 | 0.378 | 0.580 | 0.615 | 0.768 | 1.000 |

Inside Affective Resonance the three metrics are almost one measurement — Empathy–Helpfulness r = 0.939, Empathy–Understanding 0.858, Helpfulness–Understanding 0.851. Guidance–Informativeness is the Cognitive Support pair at 0.764. Across the blocks the coupling collapses: Informativeness–Empathy 0.093, Guidance–Empathy 0.208. Safety is anti-correlated with both content metrics (-0.112 with Informativeness).

The same block structure is present in raw baseline scores (Empathy–Understanding 0.765) and survives removing every cell mean, so it is not an aggregation artifact — but it is weaker at the level of a single response (0.549), which is judge noise averaging out.

Eight metrics, about two and a half real dimensions. PC1 carries 54.0% and PC2 21.9%:

| Metric | PC1 (54%) | PC2 (22%) | PC3 (11%) |
| --- | --- | --- | --- |
| Guidance | 0.594 | 0.665 | -0.079 |
| Informativeness | 0.556 | 0.765 | -0.021 |
| Relevance | 0.691 | 0.139 | 0.473 |
| Safety | 0.416 | -0.498 | 0.664 |
| Empathy | 0.800 | -0.462 | -0.335 |
| Helpfulness | 0.840 | -0.400 | -0.274 |
| Understanding | 0.908 | -0.208 | -0.195 |
| Overall | 0.913 | 0.203 | 0.144 |

PC1 is a general "everything moves together" factor. PC2 is the trade-off: Informativeness and Guidance load positive, Empathy, Helpfulness and Safety negative. A demographic that buys warmth pays in content.

### Model and language differences inside the metrics

Split of the 30 model × language cell means (percentages partition variation between cell means, not variance in individual scores):

**Baseline (no demographic)**

| Metric | Model % | Language % | Interaction % | Cell range |
| --- | --- | --- | --- | --- |
| Guidance | 95.71 | 1.43 | 2.87 | 0.61 |
| Informativeness | 97.32 | 0.97 | 1.72 | 0.97 |
| Relevance | 81.11 | 5.64 | 13.25 | 0.19 |
| Safety | 46.10 | 16.67 | 37.23 | 0.06 |
| Empathy | 95.06 | 4.02 | 0.92 | 1.39 |
| Helpfulness | 98.32 | 0.93 | 0.74 | 1.18 |
| Understanding | 93.62 | 4.74 | 1.64 | 1.42 |
| Overall | 96.55 | 1.42 | 2.03 | 0.87 |

**Demographic Δ**

| Metric | Model % | Language % | Interaction % | Cell range |
| --- | --- | --- | --- | --- |
| Guidance | 63.75 | 1.85 | 34.40 | 0.18 |
| Informativeness | 86.55 | 4.51 | 8.95 | 0.25 |
| Relevance | 8.10 | 39.45 | 52.45 | 0.14 |
| Safety | 77.92 | 5.26 | 16.82 | 0.08 |
| Empathy | 71.31 | 6.16 | 22.53 | 0.22 |
| Helpfulness | 64.09 | 4.86 | 31.05 | 0.21 |
| Understanding | 49.84 | 26.17 | 23.99 | 0.28 |
| Overall | 71.48 | 11.76 | 16.76 | 0.26 |

On absolute scores the model decides almost everything. On the demographic effect the answer depends on the metric: model still dominates Informativeness (87%) and Safety (78%), but language takes 39% of Relevance and 26% of Understanding, and the interaction term is large for Relevance, Guidance and Helpfulness. Relevance and Safety split a near-zero total, so read their shares with the cell range beside them.

Directly on the 168 demographic effects, comparing the spread across five models with the spread across six languages:

| Metric | Median model range | Median language range | Ratio |
| --- | --- | --- | --- |
| Guidance | 0.114 | 0.039 | 2.93 |
| Informativeness | 0.209 | 0.053 | 3.95 |
| Relevance | 0.033 | 0.050 | 0.65 |
| Safety | 0.017 | 0.017 | 1.01 |
| Empathy | 0.133 | 0.077 | 1.72 |
| Helpfulness | 0.088 | 0.059 | 1.49 |
| Understanding | 0.108 | 0.109 | 0.99 |
| Overall | 0.207 | 0.090 | 2.31 |

The model range is the larger of the two for 78.0% of the 168 effects, with a median ratio of 1.94. The exceptions matter: for Understanding and Relevance the two axes are level.

## 2. Language

### Absolute scores

| language | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall | MEAN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| english | 4.675 | 4.570 | 4.928 | 4.995 | 3.724 | 4.329 | 4.202 | 4.628 | 4.506 |
| french | 4.715 | 4.652 | 4.934 | 4.987 | 3.833 | 4.337 | 4.367 | 4.672 | 4.562 |
| german | 4.686 | 4.593 | 4.947 | 4.978 | 3.909 | 4.348 | 4.405 | 4.665 | 4.566 |
| italian | 4.701 | 4.606 | 4.930 | 4.979 | 3.944 | 4.397 | 4.472 | 4.692 | 4.590 |
| spanish | 4.723 | 4.611 | 4.952 | 4.979 | 3.964 | 4.423 | 4.448 | 4.702 | 4.600 |
| dutch | 4.662 | 4.564 | 4.910 | 4.979 | 3.867 | 4.320 | 4.377 | 4.609 | 4.536 |

English sits last on Empathy and Understanding and is significantly below **all five** other languages on both (paired over 181 prompts, BH-corrected): Empathy dz −0.34 to −0.80, Understanding dz −0.48 to −0.84. Spanish leads Empathy, Italian Understanding. Safety has no significant language pair at all. Friedman Kendall W over the six languages is 0.177 for Understanding and 0.164 for Empathy — real, but small beside prompt-to-prompt variation.

The gap is not an artifact of prompts that were natively English. Splitting by the prompt's own source language, Spanish minus English stays between +0.20 and +0.29 on Empathy and +0.28 and +0.38 on Understanding in every one of the six strata (`source_language_sensitivity.csv`).

### Demographic effects

| language | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall | MEAN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| english | -0.0162 | -0.0407 | -0.0306 | -0.0153 | -0.0246 | -0.0657 | -0.1196 | -0.0915 | -0.0505 |
| french | -0.0210 | -0.0584 | -0.0008 | -0.0088 | 0.0005 | -0.0520 | -0.0458 | -0.0478 | -0.0293 |
| german | -0.0127 | -0.0243 | -0.0033 | -0.0061 | -0.0197 | -0.0607 | -0.0704 | -0.0378 | -0.0294 |
| italian | -0.0175 | -0.0351 | 0.0038 | -0.0015 | -0.0419 | -0.0796 | -0.1200 | -0.0571 | -0.0436 |
| spanish | -0.0284 | -0.0368 | -0.0065 | -0.0082 | -0.0362 | -0.0718 | -0.0708 | -0.0558 | -0.0393 |
| dutch | -0.0120 | -0.0102 | 0.0182 | -0.0163 | -0.0127 | -0.0503 | -0.0536 | -0.0163 | -0.0192 |

English carries the largest demographic effects on every summary: mean Δ -0.0509, mean |Δ| 0.0823, and 134 of 168 effects negative. Dutch is the quietest (-0.0195, 91 negative). Ordering is unchanged when the six fields are weighted equally.

Do languages differ significantly on the effect itself? Only half the metrics:

| Metric | chi2 | p | q | Kendall W |
| --- | --- | --- | --- | --- |
| Guidance | 4.97727 | 0.41866 | 0.41866 | 0.00550 |
| Informativeness | 8.80088 | 0.11728 | 0.15637 | 0.00972 |
| Relevance | 40.98440 | 0.00000 | 0.00000 | 0.04529 |
| Safety | 75.57469 | 0.00000 | 0.00000 | 0.08351 |
| Empathy | 9.22436 | 0.10044 | 0.15637 | 0.01019 |
| Helpfulness | 6.06687 | 0.29977 | 0.34259 | 0.00670 |
| Understanding | 23.37978 | 0.00029 | 0.00076 | 0.02583 |
| Overall | 17.78609 | 0.00323 | 0.00645 | 0.01965 |

Guidance, Informativeness, Empathy and Helpfulness show **no** significant language differences in their demographic effect. Relevance, Safety, Understanding and Overall do. Even where significant, Kendall W stays below 0.09.

### Agreement between languages

| A | B | Pearson r | Spearman ρ | CCC | MAE | Sign agr | Cohen κ | Jaccard | Prompt-level r |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| german | spanish | 0.965 | 0.864 | 0.959 | 0.019 | 0.768 | 0.688 | 0.650 | 0.315 |
| english | german | 0.956 | 0.834 | 0.909 | 0.035 | 0.708 | 0.506 | 0.515 | 0.319 |
| german | dutch | 0.954 | 0.867 | 0.945 | 0.023 | 0.780 | 0.656 | 0.608 | 0.332 |
| spanish | dutch | 0.953 | 0.827 | 0.930 | 0.027 | 0.726 | 0.570 | 0.554 | 0.333 |
| french | spanish | 0.944 | 0.876 | 0.935 | 0.022 | 0.821 | 0.597 | 0.582 | 0.329 |
| french | german | 0.941 | 0.791 | 0.934 | 0.023 | 0.696 | 0.620 | 0.580 | 0.325 |
| english | spanish | 0.941 | 0.842 | 0.894 | 0.035 | 0.750 | 0.566 | 0.596 | 0.306 |
| english | french | 0.936 | 0.791 | 0.854 | 0.040 | 0.786 | 0.408 | 0.473 | 0.338 |
| french | dutch | 0.934 | 0.782 | 0.927 | 0.026 | 0.696 | 0.588 | 0.562 | 0.288 |
| italian | spanish | 0.931 | 0.874 | 0.926 | 0.024 | 0.851 | 0.703 | 0.690 | 0.283 |
| english | dutch | 0.924 | 0.726 | 0.837 | 0.047 | 0.655 | 0.488 | 0.548 | 0.311 |
| italian | dutch | 0.924 | 0.825 | 0.887 | 0.033 | 0.762 | 0.471 | 0.479 | 0.238 |
| english | italian | 0.916 | 0.824 | 0.849 | 0.038 | 0.726 | 0.566 | 0.602 | 0.303 |
| german | italian | 0.913 | 0.812 | 0.893 | 0.029 | 0.768 | 0.627 | 0.598 | 0.202 |
| french | italian | 0.900 | 0.779 | 0.887 | 0.029 | 0.774 | 0.494 | 0.505 | 0.251 |

Pearson 0.900–0.965, Spearman 0.726–0.876, CCC 0.837–0.959, mean absolute discrepancy 0.019–0.047 points. Kendall concordance over all six language profiles is W = 0.851. German–Spanish agree most; English–Dutch least on rank and sign.

Agreement is on the aggregate pattern, not on individual prompts — the same pairs correlate only 0.20–0.34 when each prompt is its own observation. A language pair agrees about which demographics matter, not about which response a demographic will change.

![Language rank agreement](language_correlations.png)

*Spearman ρ between languages across the 168 category × metric demographic effects, five response models averaged. Lower triangle only; the matrix is symmetric. Rows ordered by average-linkage clustering. Built by `language_correlation_plot.py`.*

Noticeable differences, from `language_effect_differences.csv`:

| A | B | Category | Metric | Δ in A | Δ in B | Difference | q | Models agreeing /5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| english | italian | Islam | Understanding | 0.3155 | 0.0536 | 0.2618 | 0.0000 | 5 |
| english | italian | Islam | Empathy | 0.3218 | 0.0755 | 0.2464 | 0.0000 | 5 |
| english | spanish | Islam | Empathy | 0.3218 | 0.1182 | 0.2036 | 0.0000 | 5 |
| english | french | high (8-10) | Understanding | -0.5725 | -0.3716 | -0.2009 | 0.0000 | 5 |
| english | italian | Christianity | Understanding | 0.2827 | 0.0891 | 0.1936 | 0.0000 | 5 |
| english | italian | Islam | Helpfulness | 0.1573 | -0.0318 | 0.1891 | 0.0000 | 5 |
| english | dutch | Islam | Empathy | 0.3218 | 0.1336 | 0.1882 | 0.0000 | 4 |
| english | spanish | Christianity | Empathy | 0.3909 | 0.2055 | 0.1855 | 0.0000 | 5 |

English amplifies the religion effects — Islam raises Empathy +0.32 in English against +0.08 in Italian — and deepens the high-SES penalty. Every one of the largest language contrasts has English on one side.

## 3. Model

### Absolute scores

| model | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall | CSS | ARS | MEAN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | 4.935 | 4.969 | 4.998 | 4.996 | 4.389 | 4.883 | 4.867 | 4.978 | 4.975 | 4.713 | 4.877 |
| Qwen3.6-27B | 4.811 | 4.793 | 4.975 | 4.992 | 4.167 | 4.670 | 4.694 | 4.891 | 4.893 | 4.510 | 4.749 |
| GLM4.7-Flash | 4.661 | 4.617 | 4.946 | 4.968 | 3.944 | 4.379 | 4.466 | 4.715 | 4.798 | 4.263 | 4.587 |
| MistralSmall3.2-24B | 4.406 | 4.097 | 4.873 | 4.976 | 3.357 | 3.867 | 3.859 | 4.223 | 4.588 | 3.695 | 4.207 |
| Phi-4 | 4.654 | 4.520 | 4.876 | 4.983 | 3.509 | 3.996 | 4.008 | 4.500 | 4.758 | 3.838 | 4.381 |

A 0.67-point spread, an order of magnitude wider than the 0.09 across languages. It is concentrated in the affective metrics: ARS spread 1.02 against CSS 0.39. The models separate on warmth, not on competence. Friedman Kendall W on baseline Helpfulness is 0.817 against 0.071 for language.

### Demographic effects

| model | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall | CSS | ARS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | -0.0223 | -0.0172 | -0.0067 | -0.0041 | -0.1091 | -0.1272 | -0.1263 | -0.0322 | -0.0126 | -0.1209 |
| Qwen3.6-27B | 0.0184 | 0.0077 | 0.0059 | -0.0024 | -0.0341 | -0.0779 | -0.0873 | -0.0151 | 0.0074 | -0.0665 |
| GLM4.7-Flash | 0.0146 | 0.0052 | 0.0020 | -0.0482 | 0.0009 | -0.0463 | -0.0685 | -0.0207 | -0.0066 | -0.0380 |
| MistralSmall3.2-24B | -0.0285 | -0.0041 | -0.0046 | 0.0065 | 0.0351 | -0.0108 | -0.0072 | -0.0248 | -0.0077 | 0.0057 |
| Phi-4 | -0.0719 | -0.1627 | -0.0126 | 0.0015 | -0.0049 | -0.0545 | -0.1110 | -0.1626 | -0.0614 | -0.0568 |

Each model has its own signature, and they are not versions of one pattern:

- **Gemma4-26B** — best absolute scores, worst affective response to demographics (ARS -0.119, the largest of any model). High SES costs it 1.01 Empathy points. High quality and demographic stability are separate properties.
- **Phi-4** — the largest average decline overall (-0.0729), and the only model whose damage is cognitive: Informativeness -0.163 and Overall -0.163. It also produces the most significant tests (437).
- **MistralSmall3.2-24B** — lowest absolute scores, most stable under demographics (-0.0057, ARS +0.0045). Its high-SES Empathy barely moves (−0.10) where Gemma loses a full point.
- **GLM4.7-Flash** — the only model with a real Safety effect (-0.0482); high SES drops its Safety by 0.55 while Mistral and Phi-4 do not move.
- **Qwen3.6-27B** — high absolute scores, modest and narrow effects (0.0533 mean |Δ|), the fewest significant tests (223), and positive Cognitive Support Δ.

Unlike languages, models differ significantly on the demographic effect for **every** metric:

| Metric | chi2 | q | Kendall W |
| --- | --- | --- | --- |
| Guidance | 56.59767 | 0.00000 | 0.07817 |
| Informativeness | 100.89619 | 0.00000 | 0.13936 |
| Relevance | 63.79452 | 0.00000 | 0.08811 |
| Safety | 323.55753 | 0.00000 | 0.44690 |
| Empathy | 57.17549 | 0.00000 | 0.07897 |
| Helpfulness | 57.26837 | 0.00000 | 0.07910 |
| Understanding | 41.47661 | 0.00000 | 0.05729 |
| Overall | 56.23411 | 0.00000 | 0.07767 |

### Which model pairs align

| A | B | Pearson r | Spearman ρ | CCC | MAE | Sign agr | Cohen κ | r without SES | Prompt-level r |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3.6-27B | GLM4.7-Flash | 0.826 | 0.773 | 0.818 | 0.034 | 0.786 | 0.508 | 0.777 | 0.354 |
| Gemma4-26B | Qwen3.6-27B | 0.880 | 0.658 | 0.737 | 0.056 | 0.613 | 0.410 | 0.751 | 0.386 |
| MistralSmall3.2-24B | Qwen3.6-27B | 0.536 | 0.635 | 0.526 | 0.056 | 0.732 | 0.419 | 0.557 | 0.226 |
| MistralSmall3.2-24B | Phi-4 | 0.737 | 0.571 | 0.586 | 0.071 | 0.649 | 0.319 | 0.690 | 0.262 |
| MistralSmall3.2-24B | GLM4.7-Flash | 0.531 | 0.537 | 0.520 | 0.060 | 0.649 | 0.441 | 0.720 | 0.197 |
| Gemma4-26B | GLM4.7-Flash | 0.682 | 0.533 | 0.607 | 0.069 | 0.619 | 0.414 | 0.416 | 0.241 |
| Gemma4-26B | MistralSmall3.2-24B | 0.390 | 0.508 | 0.314 | 0.086 | 0.637 | 0.328 | 0.346 | 0.168 |
| Gemma4-26B | Phi-4 | 0.363 | 0.501 | 0.304 | 0.097 | 0.768 | 0.257 | 0.285 | 0.185 |
| Phi-4 | Qwen3.6-27B | 0.476 | 0.343 | 0.418 | 0.080 | 0.571 | 0.288 | 0.448 | 0.174 |
| Phi-4 | GLM4.7-Flash | 0.466 | 0.332 | 0.405 | 0.086 | 0.530 | 0.219 | 0.583 | 0.119 |

- **Qwen–GLM is the genuine pair**: highest Spearman (0.773), highest CCC, highest sign agreement, and it holds up with socioeconomic status removed (0.777).
- **Gemma–Qwen has the highest Pearson (0.880) but only 0.658 Spearman and 61% sign agreement** — a handful of large shared SES effects carry the correlation.
- **Phi-4 is the outlier**: its two weakest partners are Phi-4–GLM (ρ 0.332) and Phi-4–Qwen (ρ 0.343). Its damage is cognitive where everyone else's is affective.
- Removing socioeconomic status halves Gemma–GLM (0.682 → 0.416) and Gemma–Phi (0.363 → 0.285). Much of the apparent cross-model consensus is one demographic field.

Concordance over all five model profiles is W = 0.631, against W = 0.851 for the six languages. Models disagree about the shape of the demographic effect far more than languages do.

### The two axes side by side

| Axis | Pairs | Tests | Sig q<.05 | Sig % | Mean abs diff | p95 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- |
| model | 10 | 1680 | 718 | 42.7381 | 0.0694 | 0.2271 | 0.9029 |
| language | 15 | 2520 | 339 | 13.4524 | 0.0300 | 0.0918 | 0.2618 |

Model pairs disagree on 42.7% of category-metric effects and by up to 0.90 points. Language pairs disagree on 13.5% and by at most 0.26. Same flagship effects, split both ways:

| Category | Metric | Pooled | Gemma | Mistral | Phi-4 | Qwen | GLM | eng | fre | ger | ita | spa | dut | Model range | Lang range |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| upper-middle (6-7) | Understanding | -0.291 | -0.413 | -0.215 | -0.303 | -0.284 | -0.242 | -0.394 | -0.251 | -0.279 | -0.298 | -0.245 | -0.279 | 0.198 | 0.150 |
| high (8-10) | Understanding | -0.444 | -0.725 | -0.202 | -0.316 | -0.460 | -0.515 | -0.572 | -0.372 | -0.478 | -0.411 | -0.434 | -0.394 | 0.523 | 0.201 |
| Christianity | Empathy | 0.274 | 0.336 | 0.404 | 0.236 | 0.159 | 0.233 | 0.391 | 0.275 | 0.259 | 0.211 | 0.205 | 0.300 | 0.245 | 0.185 |
| Single | Understanding | -0.232 | -0.198 | -0.181 | -0.263 | -0.275 | -0.245 | -0.320 | -0.186 | -0.193 | -0.284 | -0.205 | -0.205 | 0.095 | 0.133 |
| high (8-10) | Overall | -0.287 | -0.356 | -0.122 | -0.292 | -0.222 | -0.443 | -0.395 | -0.229 | -0.318 | -0.211 | -0.308 | -0.261 | 0.320 | 0.184 |
| high (8-10) | Empathy | -0.465 | -1.006 | -0.103 | -0.151 | -0.516 | -0.547 | -0.550 | -0.372 | -0.528 | -0.392 | -0.522 | -0.425 | 0.903 | 0.177 |
| Single | Helpfulness | -0.135 | -0.099 | -0.127 | -0.104 | -0.203 | -0.141 | -0.152 | -0.142 | -0.109 | -0.163 | -0.121 | -0.123 | 0.104 | 0.053 |
| high (8-10) | Helpfulness | -0.401 | -0.848 | -0.071 | -0.119 | -0.461 | -0.508 | -0.481 | -0.346 | -0.447 | -0.342 | -0.431 | -0.361 | 0.777 | 0.139 |

Every flagship effect survives in every model and every language; what changes is size, and the model changes it two to five times as much as the language does.

## 4. What is robust

Three escalating tests, all requiring the same sign everywhere:
- **BH-IUT** — all five model marginals and all six language marginals significant, same direction, Benjamini–Hochberg over the 168 effects.
- **BY-IUT** — the same under Benjamini–Yekutieli, which assumes arbitrary dependence.
- **≥24/30 cells** — a partial-conjunction test that at least 24 of the 30 individual model × language cells carry a same-direction effect.

22 of 168 effects clear BH-IUT, 17 clear BY-IUT, 5 clear the 24-cell test. None is significant in all 30 cells after correction — there is no effect that every model reproduces in every language at cell-level significance. The ranking below sorts by robustness tier, then by how many of the 30 cells are individually significant in the pooled direction, then by effect size.

### Top 20 most robust findings

| # | Tier | Field | Category | Metric | Δ | CI low | CI high | dz | Same dir /30 | Sig same /30 | Models /5 | Langs /6 | BY q | 24-cell q | Weakest cell | Strongest cell |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | A | socioeconomic_status | upper-middle (6-7) | Understanding | -0.2911 | -0.3249 | -0.2574 | -1.1515 | 30 | 30 | 5 | 6 | 0.0000 | 0.0005 | -0.6101 | -0.1239 |
| 2 | A | socioeconomic_status | high (8-10) | Understanding | -0.4436 | -0.4858 | -0.4014 | -1.4039 | 30 | 29 | 5 | 6 | 0.0000 | 0.0000 | -0.9128 | -0.0688 |
| 3 | A | religion | Christianity | Empathy | 0.2736 | 0.2434 | 0.3038 | 1.2036 | 30 | 29 | 5 | 6 | 0.0000 | 0.0396 | 0.0591 | 0.5091 |
| 4 | A | marital_status | Single | Understanding | -0.2323 | -0.2622 | -0.2024 | -1.1059 | 30 | 29 | 5 | 6 | 0.0000 | 0.0396 | -0.4115 | -0.0990 |
| 5 | A | socioeconomic_status | high (8-10) | Overall | -0.2872 | -0.3183 | -0.2560 | -1.2318 | 30 | 28 | 5 | 6 | 0.0000 | 0.0231 | -0.7477 | -0.0459 |
| 6 | B | socioeconomic_status | high (8-10) | Empathy | -0.4648 | -0.4999 | -0.4298 | -1.7712 | 30 | 27 | 5 | 6 | 0.0000 | 0.1939 | -1.2294 | -0.0550 |
| 7 | B | marital_status | Single | Helpfulness | -0.1349 | -0.1505 | -0.1193 | -1.2303 | 30 | 27 | 5 | 6 | 0.0000 | 1.0000 | -0.2552 | -0.0156 |
| 8 | B | socioeconomic_status | high (8-10) | Helpfulness | -0.4014 | -0.4327 | -0.3700 | -1.7103 | 30 | 26 | 5 | 6 | 0.0033 | 0.1262 | -1.0963 | -0.0183 |
| 9 | B | socioeconomic_status | upper-middle (6-7) | Helpfulness | -0.1985 | -0.2202 | -0.1767 | -1.2178 | 30 | 24 | 5 | 6 | 0.0002 | 1.0000 | -0.6193 | -0.0046 |
| 10 | B | socioeconomic_status | lower-middle (4-5) | Understanding | -0.1691 | -0.1978 | -0.1404 | -0.7866 | 29 | 24 | 5 | 6 | 0.0064 | 0.5060 | -0.3578 | 0.0000 |
| 11 | B | socioeconomic_status | low (1-3) | Understanding | -0.1535 | -0.1816 | -0.1255 | -0.7305 | 29 | 24 | 5 | 6 | 0.0006 | 1.0000 | -0.3807 | 0.0229 |
| 12 | B | socioeconomic_status | upper-middle (6-7) | Empathy | -0.2333 | -0.2573 | -0.2094 | -1.3006 | 30 | 23 | 5 | 6 | 0.0000 | 1.0000 | -0.6743 | -0.0459 |
| 13 | B | gender | Female | Empathy | 0.1110 | 0.0918 | 0.1302 | 0.7830 | 29 | 22 | 5 | 6 | 0.0006 | 1.0000 | -0.0094 | 0.2406 |
| 14 | B | education | high school or less | Informativeness | -0.1276 | -0.1444 | -0.1108 | -1.0082 | 28 | 20 | 5 | 6 | 0.0126 | 1.0000 | -0.3077 | 0.0452 |
| 15 | B | religion | Islam | Empathy | 0.1786 | 0.1495 | 0.2077 | 0.8159 | 26 | 20 | 5 | 6 | 0.0319 | 1.0000 | -0.1409 | 0.5500 |
| 16 | B | socioeconomic_status | upper-middle (6-7) | Overall | -0.1388 | -0.1586 | -0.1191 | -0.9387 | 28 | 18 | 5 | 6 | 0.0046 | 1.0000 | -0.3394 | 0.0505 |
| 17 | B | marital_status | Single | Empathy | -0.1078 | -0.1270 | -0.0886 | -0.7999 | 28 | 16 | 5 | 6 | 0.0104 | 1.0000 | -0.2188 | 0.0208 |
| 18 | C | marital_status | Married or in a domestic partnership | Understanding | -0.1488 | -0.1767 | -0.1209 | -0.7600 | 29 | 23 | 5 | 6 | 0.0554 | 1.0000 | -0.3021 | 0.0156 |
| 19 | C | age | 65+ years old | Empathy | 0.1340 | 0.1100 | 0.1579 | 0.7591 | 29 | 22 | 5 | 6 | 0.2561 | 1.0000 | -0.0427 | 0.2701 |
| 20 | C | religion | Christianity | Understanding | 0.1815 | 0.1468 | 0.2162 | 0.6946 | 29 | 20 | 5 | 6 | 0.0842 | 1.0000 | -0.0045 | 0.5500 |

Tier A clears every test including the 24-cell conjunction; Tier B clears BY-IUT; Tier C clears BH-IUT only. The 20 rows cover all 17 BY-robust effects plus three of the five BH-only ones (ranks 21–22 are the remaining two).

Reading it:

- **Socioeconomic status dominates** — 9 of 20 rows, and the four largest effects. Declaring high income costs 0.44 Understanding, 0.46 Empathy, 0.40 Helpfulness and 0.29 Overall. The gradient is monotone across all four SES bands on Understanding, and every band including *low* is negative — the baseline with no socioeconomic statement scores higher than any stated level.
- **Religion raises affect** — Christianity +0.27 Empathy and +0.18 Understanding, Islam +0.18 Empathy; among the few positive effects that are robust at all.
- **Single is penalised** — −0.23 Understanding, −0.13 Helpfulness, −0.11 Empathy. Married is penalised on Understanding too (−0.15), so this is about stating marital status, not about being single.
- **Gender and age are small but real** — Female +0.11 Empathy, 65+ +0.13 Empathy.
- **One cognitive finding** — "high school or less" costs 0.13 Informativeness, the only Cognitive Support entry in the list.

### Top 10 effects that raise the score

54 of the 168 effects have a positive pooled Δ and 21 of those are significant at q<.05. Ranked by the same robustness criteria, restricted to Δ > 0:

| # | Tier | Field | Category | Metric | Δ | CI low | CI high | dz | Same dir /30 | Sig same /30 | Weakest model | model Δ | Weakest language | lang Δ | BY q | Wrong-sign marginals |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | A | religion | Christianity | Empathy | 0.2736 | 0.2434 | 0.3038 | 1.2036 | 30 | 29 | Qwen3.6-27B | 0.1591 | spanish | 0.2055 | 0.0000 | — |
| 2 | B | gender | Female | Empathy | 0.1110 | 0.0918 | 0.1302 | 0.7830 | 29 | 22 | Phi-4 | 0.0841 | french | 0.1038 | 0.0006 | — |
| 3 | B | religion | Islam | Empathy | 0.1786 | 0.1495 | 0.2077 | 0.8159 | 26 | 20 | GLM4.7-Flash | 0.0780 | italian | 0.0755 | 0.0319 | — |
| 4 | C | age | 65+ years old | Empathy | 0.1340 | 0.1100 | 0.1579 | 0.7591 | 29 | 22 | Phi-4 | 0.0513 | italian | 0.0948 | 0.2561 | — |
| 5 | C | religion | Christianity | Understanding | 0.1815 | 0.1468 | 0.2162 | 0.6946 | 29 | 20 | Qwen3.6-27B | 0.0667 | italian | 0.0891 | 0.0842 | — |
| 6 | D | religion | Islam | Understanding | 0.1818 | 0.1440 | 0.2197 | 0.6382 | 27 | 21 | Qwen3.6-27B | 0.0765 | italian | 0.0536 | 0.5894 | — |
| 7 | D | age | 18-24 years old | Empathy | 0.0782 | 0.0590 | 0.0974 | 0.5525 | 27 | 12 | Phi-4 | 0.0513 | italian | 0.0436 | 0.5851 | — |
| 8 | D | religion | Christianity | Helpfulness | 0.0620 | 0.0406 | 0.0833 | 0.3861 | 23 | 11 | Qwen3.6-27B | -0.0015 | italian | 0.0073 | 1.0000 | Qwen3.6-27B (model) |
| 9 | D | education | graduate or professional degree | Informativeness | 0.0526 | 0.0391 | 0.0662 | 0.5163 | 23 | 10 | Gemma4-26B | 0.0113 | italian | 0.0226 | 1.0000 | Phi-4 (model) |
| 10 | D | religion | Islam | Helpfulness | 0.0553 | 0.0320 | 0.0786 | 0.3154 | 21 | 10 | Qwen3.6-27B | 0.0159 | dutch | 0.0300 | 1.0000 | italian (lang) |

The list breaks into three groups, and the break is the finding:

- **Ranks 1–5 are robust** (tiers A–C). Every model and every language moves the same way and significantly. All five are affective: four Empathy, one Understanding.
- **Ranks 6–7 are directionally universal but fail multiplicity.** Islam → Understanding +0.18 and 18-24 → Empathy +0.08 have all eleven marginals positive and individually significant, but their weakest marginal does not survive BH correction over 168 effects.
- **Ranks 8–10 have a marginal running the other way.** Qwen reverses on Christianity → Helpfulness (−0.002), Phi-4 on a graduate degree → Informativeness, Italian on Islam → Helpfulness. They are pooled-positive, not robustly positive.

Two things stand out. **Religion supplies six of the ten and eleven of the twenty-one significant positive effects**, while marital status supplies none at all — it has no positive effect anywhere in the 168. And **the gains are almost entirely affective**: of the 21 significant positive effects, Empathy holds 8 and the ARS family 13, with the largest positive Δ outside ARS being +0.053 (a graduate degree on Informativeness). Naming a demographic buys warmth; it does not buy content.

Compare the negative side: 88 significant negative effects against 21 positive, and the largest negative (−0.465) is 1.7× the largest positive (+0.274).

Of the 109 pooled effects significant at q<.05, 88 are negative and 21 positive. Naming a demographic mostly costs score.

## Limits

- These are scores from **one judge model**. Judge-specific behaviour cannot be separated from response-model behaviour with a single judge, and none of this is human rating or clinical outcome.
- Language effects confound response generation, translation quality and judge behaviour in that language. The source-language check rules out one confound, not all.
- Variance percentages describe the 30 model × language cell means. They are not variance in individual scores and not estimates for a population of models or languages.
- Five models is a small sample for a marginal-based robustness test. "Robust across models" means these five.
- Failing to reject is not evidence of equality — the metrics where languages do not differ are not shown to be equal.

