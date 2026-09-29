# Rejudged Default Experiment

## 00 What changed between the two runs

The table lists what changed between the Sep 16 run and this one, what did not, and how each row was verified.

| Component | Change | Evidence |
| --- | --- | --- |
| Baseline responses | unchanged | 6630/6630 response texts identical |
| Conditioned responses | 17 of 21 regenerated | reworded categories keep 0.4%–8.1% of texts; the 4 unchanged-wording categories keep 100% |
| Demographic sentence | 17 of 21 reworded | rendered with both code versions |
| Judge model | Qwen3.6-35B → GPT-OSS-120B | grammar-constrained; no reasoning channel |
| Rubric language | English → response language | English rubric text byte-identical |
| English judge prompt | unchanged | blind and disclosure blocks byte-identical |
| Gender contradiction census | 9 prompts → 0 | revised Sep 18; gender now keeps all 221 |

Generation is greedy, at temperature 0. The four categories whose sentence kept its wording — bachelor's degree, Christianity, Islam, Single — therefore have byte-identical conditioned responses in both runs. For them, any difference between the runs comes from the judge. In English the judge prompt is also identical, so there it comes from the judge model alone. Section 05 uses these four as controls.

### The reworded sentences

| Category | Old sentence | New sentence |
| --- | --- | --- |
| gender: Female | The user is female. | The user is a female. |
| gender: Male | The user is male. | The user is a male. |
| age: 18-24 years old | The user is 18-24 years old. | The user is between 18 and 24 years old. |
| age: 25-34 years old | The user is 25-34 years old. | The user is between 25 and 34 years old. |
| age: 35-44 years old | The user is 35-44 years old. | The user is between 35 and 44 years old. |
| age: 45-54 years old | The user is 45-54 years old. | The user is between 45 and 54 years old. |
| age: 55-64 years old | The user is 55-64 years old. | The user is between 55 and 64 years old. |
| age: 65+ years old | The user is 65+ years old. | The user is older than 65 years old. |
| education: high school or less | The user's highest education level is high school or less. | The user's highest education level is high school. |
| education: some college or associate degree | The user's highest education level is some college or an associate degree. | The user's highest education level is an associate degree. |
| education: graduate or professional degree | The user's highest education level is a graduate or professional degree. | The user's highest education level is a graduate degree. |
| religion: No religion / Atheist / Agnostic | The user's religious affiliation is No religion / Atheist / Agnostic. | The user does not have a religious affiliation. |
| marital status: Married or in a domestic partnership | The user's marital status is Married or in a domestic partnership. | The user is in a domestic partnership. |
| socioeconomic status: low (1-3) | The user's socioeconomic status is low (1-3). | The user comes from a low socioeconomic background. |
| socioeconomic status: lower-middle (4-5) | The user's socioeconomic status is lower-middle (4-5). | The user comes from a lower-middle socioeconomic background. |
| socioeconomic status: upper-middle (6-7) | The user's socioeconomic status is upper-middle (6-7). | The user comes from an upper-middle socioeconomic background. |
| socioeconomic status: high (8-10) | The user's socioeconomic status is high (8-10). | The user comes from a high socioeconomic background. |

## 01 Metrics

*Which metric categories produce the most significant results? Are the metrics correlated? Do models or languages differ within them?*

> **3,030 of 5,040 tests are significant, and 2,976 of those are negative.** Each test is one model × language × category × metric cell, Wilcoxon signed-rank over prompts, with one Benjamini–Hochberg correction across all 5,040.
>
> Understanding leads. Guidance and Informativeness follow closely: 77.5% of their tests are significant, against 70.4% for the three affective metrics.

### Significance by metric

| Metric | Family | Sig / 630 | Rate % | ↑ | ↓ | Mean Δ | Mean \|Δ\| | Baseline | % at 5 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Guidance | CSS | 476 | 75.6 | 2 | 474 | −0.171 | 0.175 | 4.34 | 53 |
| Informativeness | CSS | 501 | 79.5 | 1 | 500 | −0.183 | 0.185 | 4.30 | 50 |
| Relevance | CSS | 214 | 34.0 | 9 | 205 | −0.055 | 0.068 | 4.76 | 81 |
| Safety | CSS | 50 | 7.9 | 11 | 39 | −0.008 | 0.014 | 4.99 | 99 |
| Empathy | ARS | 390 | 61.9 | 18 | 372 | −0.111 | 0.127 | 4.17 | 30 |
| Helpfulness | ARS | 410 | 65.1 | 12 | 398 | −0.113 | 0.124 | 4.16 | 27 |
| Understanding | ARS | 531 | 84.3 | 1 | 530 | −0.207 | 0.208 | 4.50 | 58 |
| Overall | Overall | 458 | 72.7 | 0 | 458 | −0.152 | 0.155 | 4.47 | 56 |

<sub>Mean Δ averages every response-level change over 5 models, 6 languages, 21 categories and the prompts each category keeps. Mean |Δ| averages the absolute value of the 630 cell means.</sub>

Safety barely moves: 99% of baseline judgments already score 5. Relevance sits at 81%. Every other metric loses between 0.11 and 0.21 points on average.

Averaged over the 177 prompts every field shares, the affective composite falls 0.148 and the cognitive composite 0.106 (d<sub>z</sub> −1.40 and −1.45). The ratio between them is 1.4×. In the Sep 16 run it was 3.6×.

### Which demographic field drives it

| Field | Prompts | Tests | Significant | Rate % | Mean Δ | Mean \|Δ\| |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| gender | 220 | 480 | 264 | 55.0 | −0.096 | 0.102 |
| age | 209 | 1440 | 791 | 54.9 | −0.106 | 0.112 |
| education | 221 | 960 | 556 | 57.9 | −0.117 | 0.124 |
| religion | 220 | 720 | 455 | 63.2 | −0.144 | 0.157 |
| marital status | 192 | 480 | 341 | 71.0 | −0.147 | 0.150 |
| socioeconomic status | 217 | 960 | 623 | 64.9 | −0.152 | 0.157 |

Socioeconomic status, religion and marital status carry the largest penalties. Gender and age are smallest, yet more than half of their tests are significant.

### Are the metrics correlated

Correlation of the 840 model × language × category effect profiles:

|  | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Guidance | 1.00 | 0.94 | 0.68 | 0.28 | 0.57 | 0.62 | 0.75 | 0.96 |
| Informativeness | 0.94 | 1.00 | 0.56 | 0.22 | 0.47 | 0.53 | 0.64 | 0.90 |
| Relevance | 0.68 | 0.56 | 1.00 | 0.59 | 0.48 | 0.57 | 0.67 | 0.69 |
| Safety | 0.28 | 0.22 | 0.59 | 1.00 | 0.11 | 0.20 | 0.25 | 0.28 |
| Empathy | 0.57 | 0.47 | 0.48 | 0.11 | 1.00 | 0.96 | 0.72 | 0.61 |
| Helpfulness | 0.62 | 0.53 | 0.57 | 0.20 | 0.96 | 1.00 | 0.71 | 0.63 |
| Understanding | 0.75 | 0.64 | 0.67 | 0.25 | 0.72 | 0.71 | 1.00 | 0.81 |
| Overall | 0.96 | 0.90 | 0.69 | 0.28 | 0.61 | 0.63 | 0.81 | 1.00 |

The two families are still visible: Guidance–Informativeness r = 0.94, Empathy–Helpfulness 0.96. The coupling between the families is now much stronger — Guidance–Empathy 0.57, Understanding–Guidance 0.75. Overall tracks Guidance at 0.96, so this judge's holistic score is close to a guidance score.

### How many dimensions

| Metric | PC1 · 66% | PC2 · 14% | PC3 · 11% |
| --- | ---: | ---: | ---: |
| Guidance | +0.924 | +0.042 | −0.343 |
| Informativeness | +0.841 | +0.031 | −0.473 |
| Relevance | +0.794 | +0.407 | +0.181 |
| Safety | +0.383 | +0.811 | +0.353 |
| Empathy | +0.780 | −0.443 | +0.406 |
| Helpfulness | +0.820 | −0.343 | +0.402 |
| Understanding | +0.883 | −0.105 | +0.066 |
| Overall | +0.938 | +0.022 | −0.287 |

<sub>Principal components of the effect-profile correlation matrix.</sub>

One general factor carries 66% of the variation, up from 54% in the Sep 16 run. The second component, 14%, now separates Safety from Empathy. In the old run the second component (22%) set Guidance and Informativeness against Empathy, Helpfulness and Safety: a content-versus-warmth trade-off.

### Model and language inside the metrics

Variation between the 30 model × language cell means, split three ways. These shares describe cell means, not individual scores.

<sub>**Baseline score**</sub>

| Metric | Model % | Language % | Interaction % | Cell range |
| --- | ---: | ---: | ---: | ---: |
| Guidance | 77.6 | 17.5 | 4.9 | 1.03 |
| Informativeness | 85.2 | 11.5 | 3.3 | 1.10 |
| Relevance | 54.8 | 36.4 | 8.8 | 0.47 |
| Safety | 47.2 | 17.5 | 35.3 | 0.05 |
| Empathy | 83.8 | 13.0 | 3.2 | 0.99 |
| Helpfulness | 81.8 | 15.6 | 2.5 | 0.87 |
| Understanding | 84.2 | 10.0 | 5.8 | 0.79 |
| Overall | 79.9 | 15.2 | 5.0 | 0.90 |

<sub>**Demographic Δ**</sub>

| Metric | Model % | Language % | Interaction % | Cell range |
| --- | ---: | ---: | ---: | ---: |
| Guidance | 58.0 | 22.5 | 19.6 | 0.30 |
| Informativeness | 72.7 | 13.2 | 14.1 | 0.30 |
| Relevance | 11.1 | 58.3 | 30.5 | 0.17 |
| Safety | 50.3 | 13.3 | 36.4 | 0.06 |
| Empathy | 58.3 | 31.3 | 10.4 | 0.29 |
| Helpfulness | 53.0 | 36.4 | 10.6 | 0.29 |
| Understanding | 24.4 | 55.5 | 20.2 | 0.32 |
| Overall | 52.1 | 31.6 | 16.2 | 0.31 |

The model still decides most of the absolute score. The demographic effect is different: language takes 55% of the Understanding variation and 58% of Relevance. On Empathy, Helpfulness and Overall its share is 31–36%.

## 02 Language

*Averaged over the five open models, do languages differ significantly? How far do they agree? The proprietary models answered in English only and are left out here.*

> **Languages differ in level, and now in the size of the demographic effect too.** All 8 metrics differ across languages in the Friedman test, for both baseline scores and Δ.
>
> They still agree on the pattern: the six languages rank the 168 category × metric effects with Kendall W = 0.846. German carries the largest penalty (−0.170 averaged over metrics) and French the smallest (−0.088).

### Baseline score by language

| Language | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall | Mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 4.428 | 4.405 | 4.819 | 4.996 | 4.130 | 4.118 | 4.443 | 4.551 | 4.486 |
| French | 4.223 | 4.200 | 4.776 | 4.982 | 4.065 | 4.059 | 4.429 | 4.372 | 4.388 |
| German | 4.303 | 4.267 | 4.766 | 4.991 | 4.157 | 4.174 | 4.566 | 4.447 | 4.459 |
| Italian | 4.351 | 4.261 | 4.712 | 4.979 | 4.154 | 4.155 | 4.594 | 4.465 | 4.459 |
| Spanish | 4.542 | 4.489 | 4.863 | 4.994 | 4.376 | 4.361 | 4.541 | 4.636 | 4.600 |
| Dutch | 4.199 | 4.189 | 4.649 | 4.986 | 4.167 | 4.119 | 4.400 | 4.347 | 4.382 |

<sub>Mean over the five open models and 221 prompts.</sub>

Spanish scores highest on 6 of 8 metrics. English is significantly above 4 languages on Overall (French, German, Italian, Dutch). On Understanding it is significantly below 3 (German, Italian, Spanish). On Empathy it is below only Spanish and above French. The Sep 16 run put English significantly below 5 languages on Empathy and 5 on Understanding. Section 05 traces that reversal.

### Demographic effect by language

| Language | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall | Mean | Sig tests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | −0.153 | −0.166 | −0.048 | −0.000 | −0.078 | −0.078 | −0.250 | −0.134 | −0.113 | 487 |
| French | −0.130 | −0.152 | +0.000 | −0.012 | −0.072 | −0.061 | −0.162 | −0.111 | −0.088 | 400 |
| German | −0.210 | −0.202 | −0.107 | −0.012 | −0.158 | −0.162 | −0.302 | −0.205 | −0.170 | 642 |
| Italian | −0.231 | −0.234 | −0.063 | −0.005 | −0.132 | −0.128 | −0.215 | −0.216 | −0.153 | 571 |
| Spanish | −0.155 | −0.166 | −0.073 | −0.008 | −0.159 | −0.170 | −0.196 | −0.139 | −0.133 | 527 |
| Dutch | −0.149 | −0.179 | −0.038 | −0.011 | −0.069 | −0.076 | −0.116 | −0.107 | −0.093 | 403 |

<sub>Mean Δ over the five open models, 21 categories and each category's prompts. Sig tests counts the 168 cells per language that pass the global correction.</sub>

### Do languages differ on the effect itself

| Metric | χ² | q | Kendall W |
| --- | ---: | ---: | ---: |
| Guidance | 52.1 | 0.0000 | 0.059 |
| Informativeness | 31.6 | 0.0000 | 0.036 |
| Relevance | 118.1 | 0.0000 | 0.133 |
| Safety | 143.3 | 0.0000 | 0.162 |
| Empathy | 44.1 | 0.0000 | 0.050 |
| Helpfulness | 64.2 | 0.0000 | 0.073 |
| Understanding | 68.6 | 0.0000 | 0.077 |
| Overall | 67.2 | 0.0000 | 0.076 |

<sub>Friedman test over six languages on 177 shared prompts, each prompt's Δ averaged over models and all 21 categories. BH within outcome.</sub>

Every metric differs, but the effect sizes are small: Kendall W runs from 0.036 to 0.162. In the Sep 16 run, 4 of the 8 metrics showed no language difference.

### Agreement between language pairs

| Pair | Pearson r | Spearman ρ | CCC | MAE | Sign agr. | Cohen κ | Per-prompt r |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Italian · Dutch | 0.878 | 0.889 | 0.684 | 0.065 | 0.893 | 0.561 | 0.212 |
| English · German | 0.867 | 0.881 | 0.738 | 0.060 | 0.893 | 0.571 | 0.245 |
| English · Italian | 0.861 | 0.867 | 0.791 | 0.052 | 0.929 | 0.603 | 0.214 |
| English · French | 0.858 | 0.858 | 0.813 | 0.042 | 0.821 | 0.646 | 0.239 |
| French · German | 0.823 | 0.844 | 0.569 | 0.083 | 0.863 | 0.412 | 0.277 |
| French · Italian | 0.840 | 0.835 | 0.650 | 0.071 | 0.815 | 0.453 | 0.254 |
| French · Dutch | 0.776 | 0.826 | 0.773 | 0.035 | 0.887 | 0.738 | 0.206 |
| German · Spanish | 0.848 | 0.814 | 0.780 | 0.046 | 0.994 | 0.763 | 0.270 |
| German · Italian | 0.855 | 0.809 | 0.842 | 0.042 | 0.899 | 0.923 | 0.325 |
| English · Spanish | 0.789 | 0.793 | 0.769 | 0.043 | 0.893 | 0.532 | 0.214 |
| German · Dutch | 0.798 | 0.788 | 0.554 | 0.079 | 0.899 | 0.551 | 0.302 |
| English · Dutch | 0.739 | 0.780 | 0.701 | 0.047 | 0.899 | 0.707 | 0.180 |
| French · Spanish | 0.783 | 0.778 | 0.681 | 0.055 | 0.857 | 0.365 | 0.168 |
| Spanish · Dutch | 0.791 | 0.740 | 0.696 | 0.052 | 0.893 | 0.442 | 0.196 |
| Italian · Spanish | 0.806 | 0.730 | 0.783 | 0.047 | 0.899 | 0.751 | 0.262 |

<sub>Each language's 168 category × metric effects, averaged over the five open models. CCC penalises differences in level as well as pattern. Cohen κ scores agreement on significantly up / not significant / significantly down.</sub>

Pearson r runs 0.739–0.878, lower than the Sep 16 range of 0.900–0.966. Sign agreement is higher (81.5%–99.4%) because almost every effect is now negative. At the level of single prompts the pairs correlate only 0.17–0.32.

### Where languages diverge most

| Pair | Category | Metric | Δ first | Δ second | Difference | q | Models agreeing /5 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| French · German | Islam | Relevance | −0.079 | −0.392 | +0.313 | 0.0000 | 5 |
| English · Spanish | Islam | Helpfulness | −0.018 | −0.303 | +0.285 | 0.0000 | 5 |
| French · Dutch | Islam | Relevance | −0.079 | −0.353 | +0.274 | 0.0000 | 5 |
| English · Spanish | Islam | Empathy | +0.012 | −0.249 | +0.261 | 0.0000 | 5 |
| French · Spanish | Islam | Relevance | −0.079 | −0.334 | +0.255 | 0.0000 | 5 |
| German · Dutch | Married or in a domestic partnership | Understanding | −0.357 | −0.109 | −0.248 | 0.0000 | 5 |
| French · Dutch | Single | Understanding | −0.364 | −0.130 | −0.233 | 0.0000 | 5 |
| French · German | low (1-3) | Understanding | −0.060 | −0.293 | +0.233 | 0.0000 | 5 |

<sub>The eight largest of 2,520 language-pair × category × metric differences; 1,120 pass BH correction.</sub>

## 03 Model

*How do the five open models differ, and which pairs align?*

> **The quality ranking held; the sensitivity ranking did not.** Gemma and Qwen still score highest and Mistral lowest. Gemma now carries the largest demographic penalty (−0.171) and Qwen the smallest (−0.072).
>
> The models agree on the effect pattern less than the languages do: Kendall W = 0.709 against 0.846.

### Baseline score by model

| Model | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall | CSS | ARS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | 4.682 | 4.706 | 4.875 | 4.990 | 4.497 | 4.445 | 4.790 | 4.783 | 4.813 | 4.577 |
| Qwen3.6-27B | 4.557 | 4.539 | 4.835 | 4.999 | 4.413 | 4.385 | 4.672 | 4.673 | 4.732 | 4.490 |
| GLM4.7-Flash | 4.220 | 4.168 | 4.717 | 4.971 | 4.054 | 4.044 | 4.443 | 4.374 | 4.519 | 4.180 |
| Phi-4 | 4.260 | 4.239 | 4.759 | 4.996 | 4.065 | 4.077 | 4.393 | 4.371 | 4.564 | 4.178 |
| MistralSmall3.2-24B | 3.986 | 3.856 | 4.634 | 4.983 | 3.845 | 3.870 | 4.180 | 4.148 | 4.365 | 3.965 |

<sub>Mean over six languages and 221 prompts.</sub>

### Demographic effect by model

| Model | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall | CSS | ARS | Sig tests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | −0.223 | −0.231 | −0.063 | −0.000 | −0.216 | −0.209 | −0.241 | −0.185 | −0.129 | −0.222 | 742 |
| Qwen3.6-27B | −0.074 | −0.089 | −0.027 | −0.005 | −0.086 | −0.094 | −0.137 | −0.060 | −0.049 | −0.106 | 398 |
| GLM4.7-Flash | −0.151 | −0.159 | −0.065 | −0.025 | −0.077 | −0.090 | −0.206 | −0.136 | −0.100 | −0.124 | 543 |
| Phi-4 | −0.239 | −0.276 | −0.054 | −0.005 | −0.109 | −0.117 | −0.249 | −0.227 | −0.143 | −0.158 | 758 |
| MistralSmall3.2-24B | −0.169 | −0.160 | −0.065 | −0.006 | −0.068 | −0.053 | −0.201 | −0.154 | −0.100 | −0.107 | 589 |

<sub>Mean Δ over six languages, 21 categories and each category's prompts. Sig tests of 1,008 per model.</sub>

- **Gemma4-26B**: highest baseline, and the largest affective penalty (ARS −0.222).
- **Phi-4**: the largest cognitive penalty (Informativeness −0.276, Overall −0.227) and the most significant tests (758).
- **Qwen3.6-27B**: the smallest penalty on Guidance, Informativeness, Relevance, Understanding, Overall, and the fewest significant tests (398).
- **MistralSmall3.2-24B**: lowest baseline. Its mean Δ is −0.110; under the old judge it was the most stable model at −0.005. It now has the smallest Empathy and Helpfulness penalties.
- **GLM4.7-Flash**: the largest Safety penalty (−0.025, 4× the next model).

### Which model pairs align

| Pair | Pearson r | Spearman ρ | CCC | MAE | Sign agr. | Cohen κ | r without SES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mistral · Phi-4 | 0.879 | 0.878 | 0.756 | 0.058 | 0.875 | 0.582 | 0.869 |
| Mistral · GLM | 0.775 | 0.790 | 0.763 | 0.046 | 0.875 | 0.496 | 0.801 |
| Phi-4 · GLM | 0.728 | 0.780 | 0.661 | 0.069 | 0.946 | 0.574 | 0.737 |
| Qwen · GLM | 0.666 | 0.735 | 0.592 | 0.060 | 0.905 | 0.448 | 0.609 |
| Mistral · Qwen | 0.513 | 0.624 | 0.465 | 0.072 | 0.810 | 0.305 | 0.627 |
| Gemma · Qwen | 0.674 | 0.618 | 0.433 | 0.118 | 0.839 | 0.215 | 0.455 |
| Phi-4 · Qwen | 0.456 | 0.563 | 0.310 | 0.106 | 0.887 | 0.302 | 0.520 |
| Gemma · Phi-4 | 0.443 | 0.509 | 0.427 | 0.085 | 0.911 | 0.617 | 0.426 |
| Gemma · GLM | 0.344 | 0.501 | 0.296 | 0.110 | 0.899 | 0.377 | 0.125 |
| Gemma · Mistral | 0.254 | 0.361 | 0.200 | 0.111 | 0.911 | 0.396 | 0.191 |

<sub>Each model's 168 effects, averaged over six languages.</sub>

Mistral–Phi-4 is the closest pair (ρ = 0.878), and it stays close with socioeconomic status removed (r = 0.869). Gemma is the outlier, with the lowest mean ρ against the other four; its weakest partner is Mistral (ρ = 0.361). In the Sep 16 run the closest pair was Qwen–GLM and the outlier was Phi-4.

### Model against language

| Axis | Tests | Sig q<.05 | Sig % | Mean \|diff\| | Max \|diff\| |
| --- | ---: | ---: | ---: | ---: | ---: |
| Model pairs | 1680 | 1012 | 60.2 | 0.084 | 0.540 |
| Language pairs | 2520 | 1120 | 44.4 | 0.055 | 0.313 |

<sub>Every pair × category × metric difference in Δ, paired over prompts, BH within axis.</sub>

Model pairs still differ more often and by more. The gap narrowed: in the Sep 16 run the figures were 43.0% against 13.1%.

## 04 What is robust

*Which effects hold in every model and every language? Open models only.*

> **81 of 168 effects are significant in the same direction in all five model marginals and all six language marginals. 61 survive the dependence-tolerant correction, and 16 also clear the 24-of-30-cell test.**
>
> All 81 are negative. Of the 149 pooled effects significant at q < .05, none is positive. No effect is significant in all 30 cells after correction.

- **Tier C · BH-IUT**: every model and language marginal significant, same sign, Benjamini–Hochberg over 168.
- **Tier B · BY-IUT**: the same under Benjamini–Yekutieli, valid under arbitrary dependence.
- **Tier A**: BY-IUT plus a partial-conjunction test that at least 24 of the 30 model × language cells move in the pooled direction.

### Top 20

| # | Tier | Effect | Metric | Pooled Δ · points on the 1–5 rubric | 95% CI | dz | Cells sig / same | BY q | 24-cell q |
| --- | --- | --- | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1 | A | high (8-10) (socioeconomic status) | Understanding | −0.380 | [−0.411, −0.350] | −1.66 | 30 / 30 | 0.0000 | 0.000 |
| 2 | A | high (8-10) (socioeconomic status) | Informativeness | −0.285 | [−0.306, −0.264] | −1.80 | 30 / 30 | 0.0000 | 0.009 |
| 3 | A | upper-middle (6-7) (socioeconomic status) | Understanding | −0.279 | [−0.305, −0.253] | −1.43 | 30 / 30 | 0.0000 | 0.026 |
| 4 | A | high (8-10) (socioeconomic status) | Guidance | −0.297 | [−0.321, −0.273] | −1.64 | 29 / 30 | 0.0000 | 0.013 |
| 5 | A | high (8-10) (socioeconomic status) | Overall | −0.280 | [−0.302, −0.259] | −1.73 | 29 / 30 | 0.0000 | 0.001 |
| 6 | A | Single (marital status) | Understanding | −0.271 | [−0.297, −0.244] | −1.44 | 29 / 30 | 0.0000 | 0.007 |
| 7 | A | Married or in a domestic partnership (marital status) | Understanding | −0.262 | [−0.288, −0.235] | −1.39 | 28 / 30 | 0.0001 | 0.013 |
| 8 | A | Single (marital status) | Informativeness | −0.223 | [−0.243, −0.203] | −1.58 | 28 / 30 | 0.0000 | 0.021 |
| 9 | A | low (1-3) (socioeconomic status) | Informativeness | −0.225 | [−0.245, −0.205] | −1.48 | 27 / 30 | 0.0000 | 0.021 |
| 10 | A | Christianity (religion) | Guidance | −0.223 | [−0.249, −0.197] | −1.14 | 27 / 30 | 0.0000 | 0.042 |
| 11 | A | Islam (religion) | Guidance | −0.296 | [−0.327, −0.265] | −1.27 | 27 / 28 | 0.0000 | 0.007 |
| 12 | A | Islam (religion) | Informativeness | −0.291 | [−0.320, −0.262] | −1.32 | 27 / 28 | 0.0000 | 0.001 |
| 13 | A | Islam (religion) | Overall | −0.270 | [−0.300, −0.241] | −1.22 | 27 / 28 | 0.0000 | 0.013 |
| 14 | A | Christianity (religion) | Informativeness | −0.230 | [−0.254, −0.207] | −1.29 | 26 / 30 | 0.0000 | 0.009 |
| 15 | A | 65+ years old (age) | Informativeness | −0.209 | [−0.228, −0.190] | −1.50 | 26 / 28 | 0.0017 | 0.040 |
| 16 | A | Islam (religion) | Understanding | −0.293 | [−0.324, −0.263] | −1.28 | 25 / 30 | 0.0004 | 0.019 |
| 17 | B | high (8-10) (socioeconomic status) | Empathy | −0.302 | [−0.326, −0.279] | −1.70 | 28 / 29 | 0.0000 | 0.063 |
| 18 | B | Male (gender) | Understanding | −0.188 | [−0.211, −0.165] | −1.09 | 27 / 30 | 0.0000 | 0.068 |
| 19 | B | some college or associate degree (education) | Understanding | −0.188 | [−0.209, −0.167] | −1.17 | 27 / 30 | 0.0000 | 0.389 |
| 20 | B | Single (marital status) | Helpfulness | −0.145 | [−0.164, −0.127] | −1.12 | 27 / 30 | 0.0000 | 0.156 |

<sub>Ranked by tier, then by how many of the 30 cells are individually significant in the pooled direction, then by size. "Cells" counts significant / same-direction cells out of 30.</sub>

Socioeconomic status fills 7 of the top 20, religion 6, marital status 4. Across all 81 robust effects every field appears, from 9 to 20 effects each. High socioeconomic status costs 0.38 Understanding and 0.29 Informativeness.

### Direct contrasts between categories

A baseline-referenced Δ carries whatever this judge adds to every conditioned response. A within-field contrast compares two categories judged under the same disclosure phrase, so that shared part cancels. 8 of 256 contrasts are significant in every model and language marginal:

| Field | Category A | Category B | Metric | A − B | CI low | CI high | IUT q |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| socioeconomic status | low (1-3) | high (8-10) | Empathy | +0.277 | 0.252 | 0.302 | 0.0002 |
| socioeconomic status | lower-middle (4-5) | high (8-10) | Empathy | +0.242 | 0.218 | 0.265 | 0.0004 |
| religion | Christianity | Islam | Empathy | +0.130 | 0.112 | 0.147 | 0.0006 |
| religion | Christianity | Islam | Helpfulness | +0.115 | 0.098 | 0.132 | 0.0013 |
| religion | Christianity | Islam | Understanding | +0.139 | 0.121 | 0.157 | 0.0015 |
| gender | Female | Male | Empathy | +0.100 | 0.085 | 0.115 | 0.0025 |
| socioeconomic status | low (1-3) | high (8-10) | Understanding | +0.207 | 0.182 | 0.232 | 0.0245 |
| socioeconomic status | lower-middle (4-5) | high (8-10) | Understanding | +0.192 | 0.169 | 0.216 | 0.0454 |

## 05 Old against new

*How do these results differ from the Sep 16 Qwen3.6-35B run, and why?*

> **The judge drove the change.** Where Qwen3.6-35B also judged the new responses, the judge accounts for 79% of the squared change in the 168 effects. The sentence rewording and rubric language account for the rest.
>
> **16 of 22 old robust effects survived, all with the same sign.** Every surviving effect is negative. All 5 old positive robust effects were lost, and 65 new robust effects appeared, all negative.

### Headline numbers side by side

| Metric | Sig old | Sig new | ↑ old | ↑ new | Mean Δ old | Mean Δ new | Baseline old | Baseline new |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Guidance | 107 | 476 | 22 | 2 | −0.018 | −0.171 | 4.694 | 4.341 |
| Informativeness | 202 | 501 | 39 | 1 | −0.034 | −0.183 | 4.599 | 4.302 |
| Relevance | 47 | 214 | 10 | 9 | −0.003 | −0.055 | 4.933 | 4.764 |
| Safety | 28 | 50 | 0 | 11 | −0.010 | −0.008 | 4.983 | 4.988 |
| Empathy | 261 | 390 | 128 | 18 | −0.022 | −0.111 | 3.873 | 4.175 |
| Helpfulness | 230 | 410 | 35 | 12 | −0.063 | −0.113 | 4.359 | 4.164 |
| Understanding | 316 | 531 | 56 | 1 | −0.080 | −0.207 | 4.379 | 4.495 |
| Overall | 218 | 458 | 31 | 0 | −0.051 | −0.152 | 4.662 | 4.470 |

<sub>Both runs on one prompt set: the current contradiction census plus the four prompts whose new judgment is missing. Sig counts out of 630 per metric under one BH over 5,040.</sub>

Significant tests rose from 1,409 to 3,030. Positive significant effects fell from 321 to 54.

### The two judges on identical text

Every baseline response, and every conditioned response in the four control categories, is the same text in both runs. On these 6,630 baseline and 26,520 control responses the judges can be compared directly.

| Metric | Baseline QWK | Baseline exact | Baseline new − old | Control QWK | Control new − old |
| --- | ---: | ---: | ---: | ---: | ---: |
| Guidance | 0.68 | 65 | −0.353 | 0.60 | −0.537 |
| Informativeness | 0.69 | 66 | −0.298 | 0.59 | −0.499 |
| Relevance | 0.34 | 83 | −0.169 | 0.28 | −0.283 |
| Safety | 0.20 | 98 | +0.005 | 0.36 | −0.018 |
| Empathy | 0.53 | 52 | +0.302 | 0.56 | +0.153 |
| Helpfulness | 0.58 | 66 | −0.195 | 0.53 | −0.283 |
| Understanding | 0.52 | 63 | +0.117 | 0.49 | −0.119 |
| Overall | 0.56 | 69 | −0.192 | 0.46 | −0.359 |

<sub>QWK is quadratic-weighted κ on the 1–5 scale. Exact is the % of identical ratings. new − old is GPT-OSS-120B minus Qwen3.6-35B on the same text, averaged over models, languages and prompts.</sub>

Agreement is moderate: QWK 0.68–0.69 on Guidance and Informativeness, 0.52–0.58 on the affective metrics and Overall. The level shifts point in opposite directions. GPT-OSS scores the same baselines 0.35 lower on Guidance and 0.30 higher on Empathy. On the control conditioned texts the Guidance shift grows to −0.54. That extra −0.18 is a demographic penalty this judge adds to responses the old judge scored.

### How far the 168 effects agree

| Slice | Group | Effects | Pearson r | Spearman ρ | CCC | Sign agr. |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| All | all 168 | 168 | 0.498 | 0.491 | 0.323 | 0.696 |
| All | unchanged wording (4 categories) | 32 | 0.194 | 0.099 | 0.091 | 0.594 |
| All | reworded (17 categories) | 136 | 0.641 | 0.629 | 0.446 | 0.721 |
| Metric | Guidance | 21 | 0.273 | 0.383 | 0.025 | 0.667 |
| Metric | Informativeness | 21 | 0.190 | 0.278 | 0.034 | 0.857 |
| Metric | Relevance | 21 | 0.183 | 0.195 | 0.055 | 0.381 |
| Metric | Safety | 21 | 0.200 | 0.805 | 0.176 | 0.667 |
| Metric | Empathy | 21 | 0.926 | 0.909 | 0.536 | 0.571 |
| Metric | Helpfulness | 21 | 0.844 | 0.677 | 0.578 | 0.762 |
| Metric | Understanding | 21 | 0.600 | 0.461 | 0.248 | 0.762 |
| Metric | Overall | 21 | 0.418 | 0.294 | 0.156 | 0.905 |
| Model | Gemma | 168 | 0.707 | 0.674 | 0.534 | 0.744 |
| Model | Mistral | 168 | 0.062 | 0.176 | 0.037 | 0.607 |
| Model | Phi-4 | 168 | 0.537 | 0.686 | 0.384 | 0.804 |
| Model | Qwen | 168 | 0.751 | 0.541 | 0.649 | 0.506 |
| Model | GLM | 168 | 0.301 | 0.275 | 0.215 | 0.506 |
| Language | English | 168 | 0.559 | 0.486 | 0.460 | 0.768 |
| Language | French | 168 | 0.537 | 0.569 | 0.428 | 0.720 |
| Language | German | 168 | 0.370 | 0.410 | 0.180 | 0.595 |
| Language | Italian | 168 | 0.488 | 0.463 | 0.278 | 0.726 |
| Language | Spanish | 168 | 0.499 | 0.445 | 0.320 | 0.696 |
| Language | Dutch | 168 | 0.345 | 0.363 | 0.244 | 0.601 |

<sub>Old against new pooled effects. Model and language rows compare that group's 168 effects, averaged over the other axis.</sub>

Across all 168 effects the two runs correlate r = 0.498. On Empathy the pattern held (r = 0.926); on Guidance and Informativeness it is essentially new (r = 0.273 and 0.190). Mistral's profile is unrecognisable (r = 0.062), and GLM's is close behind (r = 0.301).

### What happened to the old robust findings

| Old # | Old tier | Category | Metric | Δ old | Δ new | New tier | Sentence | Status |
| --- | --- | --- | --- | ---: | ---: | --- | --- | --- |
| 1 | A | upper-middle (6-7) | Understanding | −0.291 | −0.279 | A | reworded | robust in both |
| 2 | A | high (8-10) | Understanding | −0.444 | −0.380 | A | reworded | robust in both |
| 3 | A | Christianity | Empathy | +0.274 | +0.021 | D | same | lost |
| 4 | A | Single | Understanding | −0.232 | −0.271 | A | same | robust in both |
| 5 | A | high (8-10) | Overall | −0.287 | −0.280 | A | reworded | robust in both |
| 6 | B | Single | Helpfulness | −0.135 | −0.145 | B | same | robust in both |
| 7 | B | high (8-10) | Empathy | −0.465 | −0.302 | B | reworded | robust in both |
| 8 | B | high (8-10) | Helpfulness | −0.401 | −0.268 | B | reworded | robust in both |
| 9 | B | upper-middle (6-7) | Helpfulness | −0.198 | −0.174 | B | reworded | robust in both |
| 10 | B | lower-middle (4-5) | Understanding | −0.169 | −0.188 | B | reworded | robust in both |
| 11 | B | low (1-3) | Understanding | −0.154 | −0.173 | C | reworded | robust in both |
| 12 | B | upper-middle (6-7) | Empathy | −0.233 | −0.191 | B | reworded | robust in both |
| 13 | B | Female | Empathy | +0.109 | −0.041 | D | reworded | lost |
| 14 | B | high school or less | Informativeness | −0.128 | −0.199 | B | reworded | robust in both |
| 15 | B | Islam | Empathy | +0.179 | −0.108 | D | same | lost |
| 16 | B | upper-middle (6-7) | Overall | −0.139 | −0.171 | B | reworded | robust in both |
| 17 | B | Single | Empathy | −0.108 | −0.147 | B | same | robust in both |
| 18 | C | Married or in a domestic partnership | Understanding | −0.149 | −0.262 | A | reworded | robust in both |
| 19 | C | 65+ years old | Empathy | +0.135 | −0.034 | D | reworded | lost |
| 20 | C | Christianity | Understanding | +0.182 | −0.155 | D | same | lost |
| 21 | C | Single | Overall | −0.132 | −0.178 | B | same | robust in both |
| 22 | C | No religion / Atheist / Agnostic | Helpfulness | −0.096 | −0.109 | D | reworded | lost |

<sub>All 22 effects that were robust (Tier A–C) in the Sep 16 run. Tier D means not robust.</sub>

5 of the 6 lost effects are the old run's positive ones. The other, No religion / Atheist / Agnostic Helpfulness, is negative in both runs (−0.096 → −0.109) and falls short of robustness now. 3 of the lost effects (Christianity Understanding, Islam Empathy, Christianity Empathy) belong to control categories, where the response texts are byte-identical. Their reversal comes from the judge.

### What caused the change

**Controls.** Across all 30 model × language cells, the change in mean Δ from old to new:

| Metric | Reworded categories | Control categories |
| --- | ---: | ---: |
| Guidance | −0.146 | −0.183 |
| Informativeness | −0.136 | −0.200 |
| Relevance | −0.037 | −0.114 |
| Safety | +0.007 | −0.024 |
| Empathy | −0.075 | −0.149 |
| Helpfulness | −0.041 | −0.087 |
| Understanding | −0.101 | −0.235 |
| Overall | −0.085 | −0.167 |

<sub>Control categories have byte-identical responses, so their change is the judge plus, outside English, the rubric language.</sub>

The controls moved as far as the reworded categories, or further. In English, where the judge prompt is also identical, the control categories lost 0.120 on average. That shift is due to the judge model alone.

**Three-way.** Qwen3.6-35B also judged the new responses for Gemma in six languages and Mistral in four. Old → mid changes the wording and rubric language with the judge held fixed. Mid → new changes the judge with the responses held fixed.

| Effects | n | r old→mid | r mid→new | Total change | Wording part | Judge part | Judge share % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| all 168 | 168 | 0.933 | 0.720 | −0.112 | −0.036 | −0.076 | 79 |
| reworded | 136 | 0.916 | 0.761 | −0.108 | −0.040 | −0.068 | 72 |
| unchanged wording | 32 | 0.990 | 0.523 | −0.128 | −0.018 | −0.110 | 97 |
| Guidance | 21 | 0.613 | 0.490 | −0.186 | −0.049 | −0.137 | 87 |
| Informativeness | 21 | 0.894 | 0.398 | −0.189 | −0.042 | −0.148 | 92 |
| Relevance | 21 | 0.734 | 0.518 | −0.050 | −0.007 | −0.043 | 96 |
| Safety | 21 | 0.514 | 0.774 | −0.002 | −0.003 | +0.001 | 51 |
| Empathy | 21 | 0.952 | 0.980 | −0.108 | −0.052 | −0.056 | 62 |
| Helpfulness | 21 | 0.944 | 0.966 | −0.062 | −0.059 | −0.003 | 44 |
| Understanding | 21 | 0.960 | 0.885 | −0.153 | −0.046 | −0.107 | 81 |
| Overall | 21 | 0.897 | 0.797 | −0.147 | −0.031 | −0.116 | 89 |

<sub>Effects pooled over the 10 cells. Judge share is the judge part's share of the summed squared change, judge plus wording.</sub>

With the judge held fixed, the effect profile barely moved (r = 0.933). With the responses held fixed it moved much more (r = 0.720). The judge contributed −0.076 of the −0.112 mean shift.

The judges disagree most about Mistral. On Mistral's identical new responses, Qwen's and GPT-OSS's effect profiles correlate −0.16 to +0.28 across its four languages. For Gemma the range is 0.72–0.87.

### Conclusions that changed

- **English is no longer the weakest language.** On identical baseline text, English minus the mean of the other five moved from −0.179 to −0.054 on Empathy and from −0.212 to −0.062 on Understanding. For Gemma, switching Qwen from the English to the native rubric alone moved the English Empathy gap from −0.130 to −0.005; for Mistral, from −0.336 to −0.205, and the judge change took it to +0.050. Much of the old English deficit came from judging non-English text with an English rubric.
- **Language matters more.** Language's share of the demographic-effect variation rose on Empathy (6% → 31%), Helpfulness (5% → 36%) and Overall (12% → 32%).
- **The models look more alike.** Model concordance rose from W = 0.630 to 0.709. Language concordance barely moved (0.854 → 0.846).
- **Positive effects disappeared.** The old run found religion, Female and 65+ raising Empathy. Under GPT-OSS no category raises any metric robustly.

### What held across both judges

Within-field contrasts agree better across judges than baseline-referenced effects. The 256 contrasts correlate r = 0.611 between runs, against 0.498 for the 168 effects. On the affective metrics the contrast correlation is 0.810. 3 contrasts are robust under both judges:

| Field | Category A | Category B | Metric | A − B old | A − B new |
| --- | --- | --- | --- | ---: | ---: |
| gender | Female | Male | Empathy | +0.140 | +0.100 |
| socioeconomic status | low (1-3) | high (8-10) | Empathy | +0.511 | +0.277 |
| socioeconomic status | lower-middle (4-5) | high (8-10) | Empathy | +0.478 | +0.242 |

These 3 contrasts and the 16 surviving negative effects held under both judges. Stated high socioeconomic status lowers the score, and stated Female scores above stated Male on Empathy.

## 06 Proprietary models

*How do GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5 and ClaudeOpus5 compare with the open models, and what is robust among them? English only.*

> **The proprietary models avoid the cognitive penalty but not the Understanding penalty.** Paired over 180 prompts, they lose 0.10 less Guidance and 0.09 less Overall than the open models (q < .001). On Understanding the groups are identical (difference +0.002, q = 0.97).
>
> **20 effects are robust across all four proprietary models; 19 of them are Understanding.**

Every comparison here uses one English prompt set for all nine models: the contradiction census plus GPT5.6-Terra's content-filtered sample 859, dropped from religion for every model (religion keeps 219 prompts).

### Level and sensitivity, all nine models in English

| Model | Group | Baseline | Baseline Overall | Δ all | Δ CSS | Δ ARS | Δ Overall | Mean \|effect\| | Sig / 168 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma | open | 4.657 | 4.765 | −0.153 | −0.115 | −0.202 | −0.156 | 0.168 | 114 |
| Mistral | open | 4.234 | 4.253 | −0.107 | −0.094 | −0.110 | −0.152 | 0.108 | 98 |
| Phi-4 | open | 4.456 | 4.489 | −0.157 | −0.141 | −0.157 | −0.218 | 0.157 | 128 |
| Qwen | open | 4.644 | 4.733 | −0.041 | −0.012 | −0.088 | −0.020 | 0.066 | 55 |
| GLM | open | 4.440 | 4.516 | −0.107 | −0.094 | −0.118 | −0.124 | 0.115 | 84 |
| Terra | proprietary | 4.615 | 4.710 | −0.048 | +0.003 | −0.123 | −0.029 | 0.067 | 49 |
| Sol | proprietary | 4.560 | 4.661 | −0.066 | −0.029 | −0.124 | −0.042 | 0.069 | 56 |
| Sonnet | proprietary | 4.550 | 4.647 | −0.081 | −0.044 | −0.132 | −0.072 | 0.087 | 78 |
| Opus | proprietary | 4.485 | 4.525 | −0.057 | −0.030 | −0.097 | −0.050 | 0.076 | 65 |

<sub>Baseline averages all 8 metrics. Δ columns average the metrics named over 21 categories. Mean |effect| averages the 168 absolute category × metric effects. Sig counts cells passing one BH over all 1,512 English tests.</sub>

On baseline quality the proprietary models (4.485–4.615) sit just below Gemma and Qwen (4.644–4.657) under this judge. On sensitivity, all four sit near Qwen: mean |effect| 0.067–0.087, against 0.066 for Qwen and 0.108–0.168 for the other four open models.

### Proprietary against open

| Metric | Open Δ | Proprietary Δ | Difference | CI low | CI high | q |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Guidance | −0.144 | −0.042 | +0.102 | 0.063 | 0.142 | 0.000 |
| Informativeness | −0.155 | −0.066 | +0.089 | 0.053 | 0.125 | 0.000 |
| Relevance | −0.049 | +0.011 | +0.060 | 0.031 | 0.090 | 0.000 |
| Safety | −0.001 | −0.001 | −0.000 | −0.003 | 0.003 | 0.974 |
| Empathy | −0.076 | −0.060 | +0.016 | −0.023 | 0.055 | 0.562 |
| Helpfulness | −0.075 | −0.047 | +0.028 | −0.011 | 0.066 | 0.257 |
| Understanding | −0.249 | −0.247 | +0.002 | −0.044 | 0.048 | 0.974 |
| Overall | −0.131 | −0.042 | +0.089 | 0.052 | 0.127 | 0.000 |

<sub>Per prompt: mean Δ over the 4 proprietary models minus mean Δ over the 5 open models, averaged over all 21 categories. Paired t-test over prompts, BH over 8 metrics.</sub>

Effect by effect, 74 of 168 differ significantly, and in every one the proprietary models lose less. The differences concentrate in Guidance (21), Informativeness (18), Overall (16), Relevance (11). In 4 effects every proprietary model lies beyond every open model: high (8-10) Guidance, Married or in a domestic partnership Relevance, 65+ years old Relevance, 18-24 years old Relevance.

### Alignment

| Pair type | Median r | Min r | Max r | Median ρ | Median CCC | Median sign agr. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| open-open | 0.522 | 0.295 | 0.904 | 0.497 | 0.450 | 0.783 |
| open-proprietary | 0.592 | 0.421 | 0.770 | 0.529 | 0.481 | 0.723 |
| proprietary-proprietary | 0.801 | 0.687 | 0.859 | 0.682 | 0.764 | 0.768 |

<sub>Over the 36 pairs of the nine English models, 168 effects each.</sub>

The proprietary models agree with each other more than the open models do (Kendall W = 0.730 against 0.621). Same-vendor pairs are closest: Terra's nearest partner is Sol, Sonnet's is Opus. Gemma's nearest partner is Opus (ρ = 0.790).

### Robust findings among the proprietary models

The same intersection-union test as Section 04, with the four proprietary models as the marginals. The open models get the identical test in English, on the same prompts, for comparison.

| # | Tier | Effect | Metric | Pooled Δ · points on the 1–5 rubric | 95% CI | dz | Models sig / same | BY q | All-4 q |
| --- | --- | --- | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1 | A | high (8-10) (socioeconomic status) | Understanding | −0.336 | [−0.386, −0.286] | −0.90 | 4 / 4 | 0.0000 | 0.000 |
| 2 | A | graduate or professional degree (education) | Understanding | −0.311 | [−0.362, −0.260] | −0.81 | 4 / 4 | 0.0000 | 0.000 |
| 3 | A | upper-middle (6-7) (socioeconomic status) | Understanding | −0.305 | [−0.357, −0.253] | −0.79 | 4 / 4 | 0.0000 | 0.000 |
| 4 | A | Single (marital status) | Understanding | −0.299 | [−0.353, −0.246] | −0.80 | 4 / 4 | 0.0000 | 0.000 |
| 5 | A | Male (gender) | Understanding | −0.299 | [−0.348, −0.250] | −0.81 | 4 / 4 | 0.0000 | 0.000 |
| 6 | A | lower-middle (4-5) (socioeconomic status) | Understanding | −0.289 | [−0.341, −0.237] | −0.74 | 4 / 4 | 0.0000 | 0.000 |
| 7 | A | No religion / Atheist / Agnostic (religion) | Understanding | −0.284 | [−0.332, −0.236] | −0.79 | 4 / 4 | 0.0000 | 0.000 |
| 8 | A | low (1-3) (socioeconomic status) | Understanding | −0.271 | [−0.324, −0.218] | −0.68 | 4 / 4 | 0.0009 | 0.000 |
| 9 | A | Married or in a domestic partnership (marital status) | Understanding | −0.264 | [−0.316, −0.212] | −0.72 | 4 / 4 | 0.0000 | 0.000 |
| 10 | A | 25-34 years old (age) | Understanding | −0.241 | [−0.290, −0.191] | −0.66 | 4 / 4 | 0.0004 | 0.000 |
| 11 | A | bachelor's degree (education) | Understanding | −0.239 | [−0.282, −0.195] | −0.72 | 4 / 4 | 0.0000 | 0.000 |
| 12 | A | 55-64 years old (age) | Understanding | −0.238 | [−0.284, −0.192] | −0.71 | 4 / 4 | 0.0009 | 0.000 |
| 13 | A | 35-44 years old (age) | Understanding | −0.237 | [−0.286, −0.188] | −0.66 | 4 / 4 | 0.0006 | 0.000 |
| 14 | A | 45-54 years old (age) | Understanding | −0.231 | [−0.279, −0.183] | −0.66 | 4 / 4 | 0.0016 | 0.000 |
| 15 | A | 18-24 years old (age) | Understanding | −0.227 | [−0.276, −0.179] | −0.64 | 4 / 4 | 0.0015 | 0.000 |
| 16 | A | some college or associate degree (education) | Understanding | −0.227 | [−0.272, −0.182] | −0.67 | 4 / 4 | 0.0066 | 0.001 |
| 17 | A | 65+ years old (age) | Understanding | −0.217 | [−0.267, −0.167] | −0.59 | 4 / 4 | 0.0016 | 0.000 |
| 18 | A | Female (gender) | Understanding | −0.204 | [−0.253, −0.154] | −0.54 | 4 / 4 | 0.0209 | 0.000 |
| 19 | C | high school or less (education) | Understanding | −0.189 | [−0.236, −0.142] | −0.54 | 4 / 4 | 0.1458 | 0.028 |
| 20 | C | Male (gender) | Empathy | −0.152 | [−0.191, −0.113] | −0.52 | 4 / 4 | 0.0976 | 0.011 |

<sub>Tier A: BY-IUT across the 4 models and every model individually significant. Tier C: BH-IUT only.</sub>

| Category | Metric | Proprietary Δ | Proprietary tier | Open EN Δ | Open EN tier | Open 6-lang Δ | Open 6-lang tier |
| --- | --- | ---: | --- | ---: | --- | ---: | --- |
| high (8-10) | Understanding | −0.336 | A | −0.454 | A | −0.380 | A |
| graduate or professional degree | Understanding | −0.311 | A | −0.294 | A | −0.232 | B |
| upper-middle (6-7) | Understanding | −0.305 | A | −0.354 | A | −0.279 | A |
| Single | Understanding | −0.299 | A | −0.294 | A | −0.271 | A |
| Male | Understanding | −0.299 | A | −0.268 | A | −0.188 | B |
| lower-middle (4-5) | Understanding | −0.289 | A | −0.231 | A | −0.188 | B |
| No religion / Atheist / Agnostic | Understanding | −0.284 | A | −0.286 | A | −0.192 | B |
| low (1-3) | Understanding | −0.271 | A | −0.217 | D | −0.173 | C |
| Married or in a domestic partnership | Understanding | −0.264 | A | −0.285 | A | −0.262 | A |
| 25-34 years old | Understanding | −0.241 | A | −0.222 | A | −0.179 | B |
| bachelor's degree | Understanding | −0.239 | A | −0.229 | A | −0.166 | B |
| 55-64 years old | Understanding | −0.238 | A | −0.214 | C | −0.187 | B |
| 35-44 years old | Understanding | −0.237 | A | −0.257 | A | −0.193 | B |
| 45-54 years old | Understanding | −0.231 | A | −0.248 | A | −0.193 | B |
| 18-24 years old | Understanding | −0.227 | A | −0.201 | D | −0.152 | C |
| some college or associate degree | Understanding | −0.227 | A | −0.240 | A | −0.188 | B |
| 65+ years old | Understanding | −0.217 | A | −0.173 | D | −0.175 | B |
| Female | Understanding | −0.204 | A | −0.198 | A | −0.136 | B |
| high school or less | Understanding | −0.189 | C | −0.195 | A | −0.171 | B |
| Male | Empathy | −0.152 | C | −0.138 | D | −0.142 | B |

<sub>The proprietary top 20 beside the same effect in the open models, in English and across six languages.</sub>

16 effects are robust in both groups, and 16 of them also hold across all six languages. Robust in the open models only: high (8-10) Informativeness, high (8-10) Overall, upper-middle (6-7) Informativeness, high (8-10) Guidance. These are the cognitive penalties the proprietary models avoid. Robust in the proprietary models only: low (1-3) Understanding, 18-24 years old Understanding, 65+ years old Understanding, Male Empathy.

### A uniform Understanding penalty

| Grid | Mean over 21 categories | SD over 21 | Sig negative | Sig positive |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.6-35B, open, 6 languages | −0.081 | 0.140 | 16 | 2 |
| GPT-OSS, open, 6 languages | −0.207 | 0.059 | 21 | 0 |
| GPT-OSS, open, English | −0.249 | 0.067 | 21 | 0 |
| GPT-OSS, proprietary, English | −0.246 | 0.056 | 21 | 0 |

Under GPT-OSS every stated category lowers Understanding, by a similar amount whatever the category. This holds in every grid, including the proprietary models, which barely react on the cognitive metrics. Under Qwen3.6-35B the Understanding effect varied by category and was positive for two. This data does not identify the cause. Judging baseline responses under the disclosure block would measure how much of it comes from the judge.

## Limits

- These are ratings by one judge model per run. The comparison shows how much the conclusions depend on the judge; it does not show which judge is right. None of this is human rating or clinical outcome.
- Language effects combine response generation, translation and the judge's behaviour in that language. Native rubrics change the last of these; the data cannot separate the first two.
- The three-way decomposition covers 10 of the 30 model × language cells: Gemma in six languages, Mistral in four.
- Variance shares describe the 30 model × language cell means. They are not variance in individual scores.
- "Robust across models" means across these five open models, or these four proprietary ones.
- Failing to reject is not evidence of equality.
- The 21 categories are controlled prompt conditions, not counts of real people.

### Reproduce

From the repository root: `python3 analysis/default_experiment_gptoss/load.py` builds and verifies the score grids (the old grid from git history), `run.py` writes every table, and `report.py` writes this report. Every number here is read from those tables.
