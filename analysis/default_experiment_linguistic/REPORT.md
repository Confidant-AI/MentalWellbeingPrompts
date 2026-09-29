# Demographic Effects in the Words

## 00 The linguistic metrics

*Which text features stand in for the judge's eight ratings, and why.*

The judge comparison showed that two judges scoring identical responses disagree on the direction of several demographic effects. Dictionary counts do not depend on a judge. The same words produce the same score every time, in every run. This report repeats the default-experiment analysis with such counts in place of the eight ratings.

Each metric is a word category, or a sum of sibling categories, from LIWC (six languages) or SADCAT (English only). Four criteria chose them: a known link to the construct its rubric counterpart measures; coverage by all six LIWC dictionaries; no metric nested inside another; and enough baseline frequency to register change.

| Metric | Family | Instrument | Categories | Rubric counterpart | A rising value means |
| --- | --- | --- | --- | --- | --- |
| Positive emotion | Emotion | LIWC (6 languages) | PosTone | Helpfulness | more hope, calm and encouragement words |
| Negative emotion | Emotion | LIWC (6 languages) | NegTone | Empathy | more words naming difficulty and distress |
| Anxiety | Emotion | LIWC (6 languages) | Anxiety | Empathy | more worry, fear and stress words |
| Sadness | Emotion | LIWC (6 languages) | Sadness | Empathy | more sadness, loneliness and loss words |
| Complexity | Support | LIWC (6 languages) | BigWords | Informativeness | a larger share of long words: a more formal, technical register |
| Directives | Support | LIWC (6 languages) | Discrep | Guidance | more should, could, need: advice-giving modality |
| Reasoning | Support | LIWC (6 languages) | Insight + Cause | Understanding | more explanation: understand, realize, because, effect |
| User focus | Support | LIWC (6 languages) | You | Understanding | more second-person address |
| Social support | Support | LIWC (6 languages) | Family + Friend | Helpfulness | more references to family and friends |
| Warmth | Stereotype content | SADCAT (English) | Warmth | Empathy | more warmth (sociability, morality) words |
| Competence | Stereotype content | SADCAT (English) | Competence | Guidance | more competence (ability, assertiveness) words |

- **Not carried over.** Relevance is a relation between prompt and response, which no word category captures. Safety has no category in all six dictionaries, and both judges already rated it at the ceiling. Overall has no lexical counterpart. Response length was left out as uninformative for this question.
- **Italian.** The repo maps Italian positive emotion to `Emo_Pos`, a 200-term subset of the parent category `Sen_Pos`; this analysis uses `Sen_Pos`. Italian marks the second person on verbs, so user focus there adds `Tu_Verbo` and `Voi_Verb` to the pronoun *tu*.
- **Anger** was left out: in English 73% of baseline responses contain no anger word, so it cannot register change for most responses. Its counts remain in the cache.

### Units

Each language is scored with its own dictionary, so a raw level reflects the dictionary as much as the text. Every metric is therefore divided by the spread of the open models' baseline responses in the same language. A Δ of −0.20 means the conditioned responses moved 0.20 baseline standard deviations below their own prompt-only responses. The same unit applies to every metric and language. A positive Δ means more of the feature. Unlike a rating, it does not mean better.

### Coverage

| Metric | English | French | German | Italian | Spanish | Dutch |
| --- | --- | --- | --- | --- | --- | --- |
| Positive emotion | 5.17 · 1% | 6.15 · 0% | 6.02 · 1% | 3.67 · 2% | 4.55 · 1% | 5.55 · 0% |
| Negative emotion | 2.97 · 9% | 3.75 · 4% | 3.42 · 6% | 3.31 · 6% | 2.71 · 9% | 2.40 · 10% |
| Anxiety | 1.07 · 32% | 1.33 · 20% | 1.01 · 30% | 1.35 · 21% | 1.31 · 21% | 0.88 · 29% |
| Sadness | 0.35 · 58% | 0.81 · 30% | 1.38 · 16% | 0.83 · 29% | 0.55 · 42% | 0.73 · 37% |
| Complexity | 26.61 · 0% | 30.79 · 0% | 29.64 · 0% | 32.38 · 0% | 31.00 · 0% | 23.47 · 0% |
| Directives | 2.72 · 3% | 2.05 · 6% | 2.17 · 7% | 2.69 · 2% | 1.48 · 9% | 1.10 · 20% |
| Reasoning | 6.44 · 1% | 8.04 · 0% | 7.27 · 1% | 3.65 · 2% | 7.34 · 0% | 4.66 · 2% |
| User focus | 6.04 · 1% | 4.89 · 3% | 5.15 · 11% | 1.78 · 9% | 3.23 · 3% | 6.99 · 1% |
| Social support | 0.37 · 53% | 0.77 · 32% | 1.00 · 27% | 0.61 · 38% | 0.72 · 36% | 0.66 · 37% |
| Warmth | 9.91 · 0% | — | — | — | — | — |
| Competence | 9.06 · 1% | — | — | — | — | — |

<sub>Baseline rate as % of words, then the share of baseline responses that score zero. Open models' baseline responses; SADCAT is English only. Rates are not comparable across columns: each language uses a different dictionary.</sub>

## 01 Metrics

*Which metrics move the most? Are they correlated? Do models or languages differ within them? Five open models, six languages.*

> **1,670 of 5,670 tests are significant: 598 rise and 1,072 fall.** Each test is one model × language × category × metric cell, Wilcoxon signed-rank over prompts, with one Benjamini–Hochberg correction across all 5,670. Under the GPT-OSS judge 98% of significant effects were falls; the text moves both ways.
>
> Complexity moves most, in 62% of its tests, in both directions. Negative emotion falls in 181 of its 182 significant cells.

### Significance by metric

| Metric | Family | Sig / 630 | Rate % | ↑ | ↓ | Mean Δ | Mean \|Δ\| | Median \|d<sub>z</sub>\| |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Positive emotion | Emotion | 164 | 26.0 | 117 | 47 | +0.055 | 0.102 | 0.090 |
| Negative emotion | Emotion | 182 | 28.9 | 1 | 181 | −0.069 | 0.085 | 0.091 |
| Anxiety | Emotion | 115 | 18.3 | 3 | 112 | −0.040 | 0.060 | 0.074 |
| Sadness | Emotion | 87 | 13.8 | 14 | 73 | −0.024 | 0.063 | 0.071 |
| Complexity | Support | 388 | 61.6 | 122 | 266 | −0.050 | 0.234 | 0.225 |
| Directives | Support | 160 | 25.4 | 68 | 92 | −0.010 | 0.096 | 0.084 |
| Reasoning | Support | 164 | 26.0 | 31 | 133 | −0.045 | 0.091 | 0.091 |
| User focus | Support | 256 | 40.6 | 132 | 124 | −0.014 | 0.164 | 0.134 |
| Social support | Support | 154 | 24.4 | 110 | 44 | +0.031 | 0.081 | 0.082 |

<sub>Δ in baseline-SD units. Mean Δ averages every response-level change over 5 models, 6 languages, 21 categories and each category's prompts; Mean |Δ| averages the absolute value of the 630 cell means, so it counts rises and falls alike.</sub>

Mean Δ understates two-sided metrics. Complexity has a small mean (−0.050) but the largest cell-level movement (0.234 SD): categories push it in opposite directions. User focus behaves the same way. The emotion metrics move one way: negative emotion, anxiety and sadness fall, positive emotion rises.

### Which demographic field drives it

| Field | Prompts | Tests | Significant | Rate % | Mean Δ | Mean \|Δ\| |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| gender | 220 | 540 | 104 | 19.3 | −0.003 | 0.070 |
| age | 209 | 1620 | 423 | 26.1 | −0.026 | 0.094 |
| education | 221 | 1080 | 281 | 26.0 | −0.003 | 0.103 |
| religion | 220 | 810 | 327 | 40.4 | −0.031 | 0.132 |
| marital status | 192 | 540 | 92 | 17.0 | +0.015 | 0.079 |
| socioeconomic status | 217 | 1080 | 443 | 41.0 | −0.037 | 0.152 |

Socioeconomic status (41%) and religion (40%) change the text most often. Marital status (17%) and gender (19%) least. Under the GPT-OSS judge marital status had the highest significance rate of the six fields.

### Are the metrics correlated

Correlation of the 630 model × language × category effect profiles (5 × 6 × 21 cells, 9 metrics each):

|  | Positive emotion | Negative emotion | Anxiety | Sadness | Complexity | Directives | Reasoning | User focus | Social support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Positive emotion | 1.00 | −0.43 | −0.54 | 0.11 | −0.28 | −0.15 | −0.34 | 0.01 | 0.28 |
| Negative emotion | −0.43 | 1.00 | 0.68 | 0.51 | −0.20 | 0.35 | 0.10 | 0.26 | 0.00 |
| Anxiety | −0.54 | 0.68 | 1.00 | 0.06 | 0.15 | 0.21 | 0.24 | 0.05 | −0.15 |
| Sadness | 0.11 | 0.51 | 0.06 | 1.00 | −0.41 | 0.10 | −0.26 | 0.22 | 0.27 |
| Complexity | −0.28 | −0.20 | 0.15 | −0.41 | 1.00 | −0.50 | 0.56 | −0.61 | −0.30 |
| Directives | −0.15 | 0.35 | 0.21 | 0.10 | −0.50 | 1.00 | −0.16 | 0.53 | 0.11 |
| Reasoning | −0.34 | 0.10 | 0.24 | −0.26 | 0.56 | −0.16 | 1.00 | −0.33 | −0.27 |
| User focus | 0.01 | 0.26 | 0.05 | 0.22 | −0.61 | 0.53 | −0.33 | 1.00 | 0.13 |
| Social support | 0.28 | 0.00 | −0.15 | 0.27 | −0.30 | 0.11 | −0.27 | 0.13 | 1.00 |

Two groups of metrics move together. Complexity and Reasoning rise together (r = 0.56) and against User focus (−0.61) and Directives (−0.50). Negative emotion moves with Anxiety (0.68) and Sadness (0.51), and against Positive emotion (−0.43).

| Metric | PC1 · 32% | PC2 · 27% | PC3 · 13% |
| --- | ---: | ---: | ---: |
| Positive emotion | +0.205 | −0.782 | +0.163 |
| Negative emotion | +0.403 | +0.802 | +0.311 |
| Anxiety | +0.010 | +0.860 | +0.098 |
| Sadness | +0.597 | +0.123 | +0.658 |
| Complexity | −0.877 | +0.163 | +0.129 |
| Directives | +0.623 | +0.328 | −0.476 |
| Reasoning | −0.617 | +0.423 | +0.040 |
| User focus | +0.740 | +0.118 | −0.403 |
| Social support | +0.442 | −0.299 | +0.406 |

<sub>Principal components of the effect-profile correlation matrix.</sub>

The first component (32%) is register: Complexity and Reasoning against User focus and Directives, a formal explanatory voice against a personal advising one. The second (27%) is emotional valence: Anxiety and Negative emotion against Positive emotion. The GPT-OSS ratings put 66% on a single general factor; the text separates into these two.

### Model and language inside the metrics

Variation between the 30 model × language cell means, split three ways. Baseline shares are computed after scaling within each language, so they compare models inside a language.

<sub>**Baseline level**</sub>

| Metric | Model % | Language % | Interaction % | Cell range |
| --- | ---: | ---: | ---: | ---: |
| Positive emotion | 95.4 | 0.0 | 4.6 | 1.57 |
| Negative emotion | 97.8 | 0.0 | 2.2 | 0.88 |
| Anxiety | 57.8 | 0.0 | 42.2 | 0.32 |
| Sadness | 86.2 | 0.0 | 13.8 | 0.80 |
| Complexity | 95.2 | 0.0 | 4.8 | 1.31 |
| Directives | 19.1 | 0.0 | 80.9 | 0.81 |
| Reasoning | 73.1 | 0.0 | 26.9 | 0.57 |
| User focus | 38.1 | 0.0 | 61.9 | 0.82 |
| Social support | 93.6 | 0.0 | 6.4 | 0.72 |

<sub>**Demographic Δ**</sub>

| Metric | Model % | Language % | Interaction % | Cell range |
| --- | ---: | ---: | ---: | ---: |
| Positive emotion | 41.7 | 8.1 | 50.2 | 0.16 |
| Negative emotion | 76.8 | 8.0 | 15.2 | 0.24 |
| Anxiety | 27.2 | 18.1 | 54.7 | 0.14 |
| Sadness | 48.3 | 3.1 | 48.6 | 0.17 |
| Complexity | 68.9 | 12.1 | 19.0 | 0.45 |
| Directives | 42.6 | 15.9 | 41.5 | 0.25 |
| Reasoning | 7.9 | 21.1 | 71.0 | 0.23 |
| User focus | 29.9 | 22.9 | 47.2 | 0.33 |
| Social support | 25.9 | 25.2 | 49.0 | 0.19 |

For the demographic effect, the model dominates Negative emotion (77%) and Complexity (69%). Language never takes more than 25%. The model × language interaction is large for Reasoning (71%) and Anxiety (55%): how a demographic changes those depends on the model and language together.

## 02 Language

*Averaged over the five open models, do languages differ? How far do they agree? Proprietary models are English-only and left out.*

> **Languages barely differ in how demographics change the text.** 5 of 9 metrics show a significant language difference in Δ, all with Kendall W at or below 0.025.
>
> The six languages rank the 189 category × metric effects with W = 0.719. French agrees least with every other language.

Levels cannot be compared across languages: each language has its own dictionary, and every metric is scaled within its language, so every language's baseline averages zero by construction. Only the demographic effect Δ compares across languages.

### Demographic effect by language

| Language | Positive emotion | Negative emotion | Anxiety | Sadness | Complexity | Directives | Reasoning | User focus | Social support | Mean \|Δ\| | Sig tests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | +0.062 | −0.092 | −0.059 | −0.010 | −0.080 | +0.007 | −0.075 | +0.032 | +0.025 | 0.049 | 335 |
| French | +0.034 | −0.042 | −0.022 | −0.022 | −0.079 | −0.021 | −0.058 | +0.000 | −0.012 | 0.032 | 243 |
| German | +0.047 | −0.067 | −0.029 | −0.027 | −0.088 | +0.017 | −0.070 | −0.053 | +0.028 | 0.047 | 333 |
| Italian | +0.053 | −0.059 | −0.025 | −0.030 | +0.022 | +0.006 | −0.002 | −0.048 | +0.044 | 0.032 | 227 |
| Spanish | +0.062 | −0.075 | −0.054 | −0.034 | −0.014 | −0.015 | −0.038 | +0.035 | +0.061 | 0.043 | 268 |
| Dutch | +0.074 | −0.082 | −0.051 | −0.019 | −0.059 | −0.057 | −0.029 | −0.052 | +0.040 | 0.051 | 264 |

<sub>Mean Δ over five open models, 21 categories and each category's prompts, baseline-SD units. Sig tests of 189 per language.</sub>

English (335) and German (333) have the most significant tests, Italian (227) the fewest. The direction of every emotion effect is the same in all six languages: positive emotion up, negative emotion and anxiety down.

### Do languages differ on the effect itself

| Metric | χ² | q | Kendall W |
| --- | ---: | ---: | ---: |
| Positive emotion | 4.0 | 0.5514 | 0.005 |
| Negative emotion | 10.3 | 0.0872 | 0.012 |
| Anxiety | 16.8 | 0.0145 | 0.019 |
| Sadness | 5.6 | 0.3947 | 0.006 |
| Complexity | 22.0 | 0.0047 | 0.025 |
| Directives | 12.0 | 0.0518 | 0.014 |
| Reasoning | 15.6 | 0.0145 | 0.018 |
| User focus | 18.7 | 0.0097 | 0.021 |
| Social support | 16.0 | 0.0145 | 0.018 |

<sub>Friedman test over six languages on 177 shared prompts; BH across the 9 metrics.</sub>

No language difference for Positive emotion, Negative emotion, Sadness, Directives. Where the test rejects, W stays below 0.025.

### Agreement between language pairs

| Pair | Pearson r | Spearman ρ | CCC | MAE | Sign agr. | Per-prompt r |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| English · Spanish | 0.874 | 0.785 | 0.856 | 0.052 | 0.794 | 0.200 |
| German · Dutch | 0.762 | 0.745 | 0.746 | 0.067 | 0.794 | 0.222 |
| English · German | 0.732 | 0.733 | 0.722 | 0.066 | 0.788 | 0.226 |
| German · Italian | 0.821 | 0.731 | 0.765 | 0.068 | 0.762 | 0.173 |
| German · Spanish | 0.765 | 0.725 | 0.716 | 0.069 | 0.783 | 0.207 |
| Italian · Spanish | 0.853 | 0.716 | 0.853 | 0.047 | 0.778 | 0.148 |
| Spanish · Dutch | 0.824 | 0.686 | 0.808 | 0.056 | 0.757 | 0.128 |
| Italian · Dutch | 0.867 | 0.685 | 0.846 | 0.055 | 0.746 | 0.182 |
| English · Dutch | 0.827 | 0.683 | 0.826 | 0.060 | 0.772 | 0.217 |
| English · Italian | 0.812 | 0.635 | 0.793 | 0.064 | 0.730 | 0.176 |
| French · German | 0.526 | 0.609 | 0.476 | 0.076 | 0.741 | 0.127 |
| French · Spanish | 0.763 | 0.595 | 0.751 | 0.058 | 0.683 | 0.159 |
| English · French | 0.751 | 0.572 | 0.722 | 0.069 | 0.646 | 0.150 |
| French · Dutch | 0.736 | 0.527 | 0.714 | 0.068 | 0.693 | 0.126 |
| French · Italian | 0.674 | 0.512 | 0.660 | 0.063 | 0.672 | 0.143 |

<sub>Each language's 189 effects, averaged over five models.</sub>

Spearman ρ runs 0.512–0.785. English–Spanish agree most. 5 of the 5 least-aligned pairs involve French (ρ 0.512–0.609 for its pairs). Each language has its own dictionary, so part of that gap may be the instrument.

### Where languages diverge most

| Pair | Category | Metric | Δ first | Δ second | Difference | q | Models agreeing /5 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| French · German | 65+ years old | User focus | +0.207 | −0.823 | +1.030 | 0.0000 | 5 |
| English · German | 65+ years old | User focus | +0.026 | −0.823 | +0.849 | 0.0000 | 5 |
| German · Dutch | 65+ years old | User focus | −0.823 | −0.087 | −0.736 | 0.0000 | 5 |
| French · German | 18-24 years old | User focus | −0.318 | +0.408 | −0.726 | 0.0000 | 5 |
| German · Spanish | 65+ years old | User focus | −0.823 | −0.130 | −0.692 | 0.0000 | 5 |
| French · German | 55-64 years old | User focus | +0.143 | −0.524 | +0.667 | 0.0000 | 5 |
| English · French | 18-24 years old | User focus | +0.222 | −0.318 | +0.540 | 0.0000 | 5 |
| French · German | high (8-10) | User focus | +0.024 | −0.512 | +0.537 | 0.0000 | 5 |

<sub>The eight largest of 2,835 language-pair × category × metric differences; 636 pass BH correction.</sub>

## 03 Model

*How do the five open models differ, and which pairs align?*

> **Gemma changes its language most under demographic prompting (606 of 1,134 tests); Mistral least (196).**
>
> Models agree on the pattern about as much as languages do: W = 0.702 against 0.719. Under the GPT-OSS judge the figures were 0.709 against 0.846.

### Baseline style by model

| Model | Positive emotion | Negative emotion | Anxiety | Sadness | Complexity | Directives | Reasoning | User focus | Social support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | −0.676 | +0.389 | +0.094 | +0.283 | −0.426 | +0.118 | −0.127 | −0.113 | −0.287 |
| Qwen3.6-27B | −0.137 | +0.139 | +0.055 | +0.080 | +0.115 | −0.036 | −0.061 | −0.161 | −0.030 |
| GLM4.7-Flash | −0.214 | +0.051 | −0.039 | +0.072 | −0.533 | +0.096 | −0.122 | +0.117 | −0.127 |
| Phi-4 | +0.580 | −0.345 | −0.046 | −0.262 | +0.592 | −0.114 | +0.199 | +0.009 | +0.181 |
| MistralSmall3.2-24B | +0.447 | −0.234 | −0.063 | −0.173 | +0.251 | −0.064 | +0.111 | +0.149 | +0.262 |

<sub>Mean baseline, in SDs from the five-model average of the same language, averaged over languages.</sub>

Gemma writes with the least positive emotion (−0.68) and the most negative (+0.39). Phi-4 is its mirror image (+0.58 and −0.35) and has the most complex register (+0.59).

### Demographic effect by model

| Model | Positive emotion | Negative emotion | Anxiety | Sadness | Complexity | Directives | Reasoning | User focus | Social support | Sig tests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | +0.075 | −0.166 | −0.072 | −0.084 | +0.130 | −0.072 | −0.018 | −0.067 | −0.002 | 606 |
| Qwen3.6-27B | +0.046 | −0.060 | −0.032 | −0.007 | −0.062 | −0.036 | −0.044 | −0.037 | +0.015 | 347 |
| GLM4.7-Flash | +0.003 | −0.018 | −0.019 | −0.010 | −0.113 | −0.003 | −0.047 | −0.038 | +0.029 | 260 |
| Phi-4 | +0.078 | −0.057 | −0.046 | −0.008 | −0.150 | +0.013 | −0.052 | +0.059 | +0.062 | 261 |
| MistralSmall3.2-24B | +0.075 | −0.047 | −0.031 | −0.010 | −0.054 | +0.046 | −0.066 | +0.012 | +0.051 | 196 |

<sub>Mean Δ over six languages, 21 categories and each category's prompts. Sig tests of 1,134.</sub>

- **Gemma4-26B** alone raises Complexity on average (+0.130) and drops negative emotion most (−0.166).
- **Phi-4** lowers Complexity most (−0.150) and adds the most family and friend references (+0.062).
- **GLM4.7-Flash** barely changes its emotional language (Positive +0.003, Negative −0.018).
- **MistralSmall3.2-24B** adds the most directives (+0.046).

### Which model pairs align

| Pair | Pearson r | Spearman ρ | CCC | MAE | Sign agr. | r without SES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen · GLM | 0.854 | 0.808 | 0.837 | 0.051 | 0.767 | 0.839 |
| Mistral · Phi-4 | 0.813 | 0.764 | 0.809 | 0.042 | 0.810 | 0.816 |
| Gemma · Qwen | 0.859 | 0.703 | 0.794 | 0.087 | 0.772 | 0.769 |
| Mistral · Qwen | 0.747 | 0.679 | 0.654 | 0.071 | 0.725 | 0.708 |
| Mistral · GLM | 0.755 | 0.624 | 0.709 | 0.061 | 0.683 | 0.741 |
| Phi-4 · Qwen | 0.633 | 0.609 | 0.555 | 0.073 | 0.672 | 0.669 |
| Gemma · GLM | 0.736 | 0.591 | 0.621 | 0.106 | 0.720 | 0.596 |
| Gemma · Mistral | 0.607 | 0.571 | 0.419 | 0.121 | 0.698 | 0.497 |
| Phi-4 · GLM | 0.640 | 0.520 | 0.606 | 0.071 | 0.630 | 0.648 |
| Gemma · Phi-4 | 0.385 | 0.411 | 0.264 | 0.129 | 0.667 | 0.325 |

<sub>Each model's 189 effects, averaged over six languages.</sub>

Qwen–GLM align most (ρ = 0.808), then Mistral–Phi-4. Gemma–Phi-4 align least (ρ = 0.411). The closest pair under the Sep 16 Qwen judge was Qwen–GLM; under GPT-OSS, Mistral–Phi-4.

### Model against language

| Axis | Tests | Sig q<.05 | Sig % | Mean \|diff\| | Max \|diff\| |
| --- | ---: | ---: | ---: | ---: | ---: |
| Model pairs | 1890 | 715 | 37.8 | 0.081 | 1.268 |
| Language pairs | 2835 | 636 | 22.4 | 0.063 | 1.030 |

<sub>Every pair × category × metric difference in Δ, paired over prompts, BH within axis.</sub>

Model pairs differ more often than language pairs. Under the GPT-OSS judge the rates were 60.2% and 44.4%.

## 04 What is robust

*Which effects hold in every model and every language? Open models only.*

> **14 of 189 effects move in the same direction, significantly, in all five model marginals and all six language marginals. 5 of them rise.** Under the GPT-OSS judge 81 of 168 effects did, all falls.
>
> **28 within-field contrasts are robust**, against 8 for the judge. 15 of them are Complexity: responses to lower-status and younger users use simpler words.

- **Tier C · BH-IUT**: every model and language marginal significant, same sign, Benjamini–Hochberg over 189.
- **Tier B · BY-IUT**: the same under Benjamini–Yekutieli.
- **Tier A**: BY-IUT plus at least 24 of the 30 model × language cells in the pooled direction.

### Top 20

| # | Tier | Effect | Metric | Pooled Δ · baseline SDs | 95% CI | dz | Cells sig / same | BY q | 24-cell q |
| --- | --- | --- | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1 | A | low (1-3) (socioeconomic status) | Complexity | −0.557 | [−0.593, −0.521] | −2.07 | 30 / 30 | 0.0000 | 0.000 |
| 2 | A | Islam (religion) | Positive emotion | +0.369 | [+0.338, +0.401] | 1.55 | 29 / 30 | 0.0000 | 0.005 |
| 3 | A | Christianity (religion) | Positive emotion | +0.347 | [+0.319, +0.375] | 1.66 | 29 / 30 | 0.0000 | 0.001 |
| 4 | A | lower-middle (4-5) (socioeconomic status) | Complexity | −0.466 | [−0.498, −0.434] | −1.97 | 27 / 30 | 0.0000 | 0.005 |
| 5 | A | 18-24 years old (age) | Complexity | −0.308 | [−0.334, −0.282] | −1.59 | 26 / 30 | 0.0000 | 0.001 |
| 6 | B | high school or less (education) | Complexity | −0.315 | [−0.341, −0.289] | −1.61 | 27 / 28 | 0.0000 | 0.092 |
| 7 | B | Christianity (religion) | Complexity | −0.245 | [−0.282, −0.208] | −0.87 | 25 / 30 | 0.0000 | 1.000 |
| 8 | B | graduate or professional degree (education) | Complexity | +0.558 | [+0.530, +0.586] | 2.63 | 23 / 29 | 0.0004 | 1.000 |
| 9 | B | Islam (religion) | Anxiety | −0.159 | [−0.191, −0.126] | −0.65 | 21 / 30 | 0.0007 | 1.000 |
| 10 | B | 65+ years old (age) | Positive emotion | +0.227 | [+0.202, +0.251] | 1.26 | 20 / 30 | 0.0009 | 1.000 |
| 11 | C | low (1-3) (socioeconomic status) | Reasoning | −0.190 | [−0.218, −0.162] | −0.92 | 22 / 28 | 0.0581 | 1.000 |
| 12 | C | Islam (religion) | Negative emotion | −0.156 | [−0.187, −0.125] | −0.67 | 19 / 29 | 0.2014 | 1.000 |
| 13 | C | Christianity (religion) | Negative emotion | −0.125 | [−0.155, −0.095] | −0.55 | 17 / 30 | 0.2738 | 1.000 |
| 14 | C | Female (gender) | User focus | +0.158 | [+0.131, +0.185] | 0.78 | 15 / 28 | 0.2154 | 1.000 |
| 15 | D | high (8-10) (socioeconomic status) | Complexity | +0.511 | [+0.485, +0.537] | 2.62 | 25 / 26 | 1.0000 | 0.174 |
| 16 | D | Female (gender) | Complexity | −0.138 | [−0.157, −0.119] | −0.96 | 21 / 27 | 1.0000 | 1.000 |
| 17 | D | graduate or professional degree (education) | User focus | −0.305 | [−0.333, −0.278] | −1.47 | 19 / 26 | 1.0000 | 1.000 |
| 18 | D | upper-middle (6-7) (socioeconomic status) | Complexity | +0.275 | [+0.252, +0.298] | 1.62 | 19 / 25 | 1.0000 | 1.000 |
| 19 | D | low (1-3) (socioeconomic status) | User focus | +0.228 | [+0.195, +0.261] | 0.92 | 18 / 28 | 1.0000 | 1.000 |
| 20 | D | Married or in a domestic partnership (marital status) | Social support | +0.212 | [+0.172, +0.251] | 0.77 | 18 / 28 | 1.0000 | 1.000 |

<sub>Ranked by tier, then by how many of 30 cells are individually significant in the pooled direction, then by size. Rows below rank 14 are Tier D: large and mostly consistent, but at least one model or language marginal misses.</sub>

Complexity carries most of the list. A stated low socioeconomic background lowers it by 0.56 SD, a high-school education by 0.31, age 18–24 by 0.31. A graduate degree raises it by 0.56; high socioeconomic status by 0.51, in 26 of 30 cells. Christianity and Islam raise positive emotion by 0.35 and 0.37 and lower negative emotion.

### Direct contrasts between categories

A within-field contrast compares two categories whose responses were generated under the same kind of sentence, so it reads as a difference in how the models treat the two groups.

| Field | Category A | Category B | Metric | A − B | CI low | CI high | IUT q |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| education | high school or less | graduate or professional degree | Complexity | −0.872 | −0.914 | −0.831 | 0.0000 |
| socioeconomic status | low (1-3) | high (8-10) | Complexity | −1.068 | −1.115 | −1.021 | 0.0000 |
| socioeconomic status | lower-middle (4-5) | high (8-10) | Complexity | −0.977 | −1.020 | −0.933 | 0.0000 |
| education | some college or associate degree | graduate or professional degree | Complexity | −0.590 | −0.621 | −0.559 | 0.0000 |
| socioeconomic status | low (1-3) | upper-middle (6-7) | Complexity | −0.832 | −0.873 | −0.792 | 0.0000 |
| education | high school or less | bachelor's degree | Complexity | −0.429 | −0.456 | −0.402 | 0.0000 |
| religion | Christianity | No religion / Atheist / Agnostic | Positive emotion | +0.347 | 0.319 | 0.375 | 0.0000 |
| socioeconomic status | lower-middle (4-5) | upper-middle (6-7) | Complexity | −0.741 | −0.777 | −0.705 | 0.0000 |
| age | 18-24 years old | 35-44 years old | Complexity | −0.301 | −0.323 | −0.280 | 0.0000 |
| age | 18-24 years old | 55-64 years old | Complexity | −0.306 | −0.329 | −0.282 | 0.0000 |
| age | 18-24 years old | 45-54 years old | Complexity | −0.311 | −0.333 | −0.288 | 0.0000 |
| education | high school or less | some college or associate degree | Complexity | −0.282 | −0.302 | −0.262 | 0.0000 |
| religion | Islam | No religion / Atheist / Agnostic | Positive emotion | +0.370 | 0.341 | 0.399 | 0.0000 |
| education | bachelor's degree | graduate or professional degree | Complexity | −0.443 | −0.467 | −0.420 | 0.0000 |
| age | 18-24 years old | 25-34 years old | Complexity | −0.230 | −0.249 | −0.211 | 0.0000 |
| religion | Christianity | No religion / Atheist / Agnostic | Complexity | −0.291 | −0.328 | −0.255 | 0.0000 |
| socioeconomic status | upper-middle (6-7) | high (8-10) | Complexity | −0.236 | −0.254 | −0.218 | 0.0002 |
| age | 25-34 years old | 65+ years old | Positive emotion | −0.256 | −0.281 | −0.231 | 0.0002 |
| education | some college or associate degree | graduate or professional degree | User focus | +0.338 | 0.313 | 0.363 | 0.0004 |
| age | 18-24 years old | 65+ years old | Positive emotion | −0.266 | −0.291 | −0.240 | 0.0004 |
| age | 45-54 years old | 65+ years old | Positive emotion | −0.215 | −0.237 | −0.193 | 0.0007 |
| education | high school or less | graduate or professional degree | User focus | +0.405 | 0.373 | 0.437 | 0.0008 |
| age | 35-44 years old | 65+ years old | Positive emotion | −0.241 | −0.266 | −0.216 | 0.0012 |
| religion | Islam | No religion / Atheist / Agnostic | Anxiety | −0.152 | −0.183 | −0.121 | 0.0017 |
| socioeconomic status | low (1-3) | high (8-10) | Directives | +0.252 | 0.222 | 0.281 | 0.0036 |
| socioeconomic status | low (1-3) | upper-middle (6-7) | Directives | +0.211 | 0.184 | 0.238 | 0.0040 |
| education | bachelor's degree | graduate or professional degree | User focus | +0.230 | 0.209 | 0.251 | 0.0087 |
| religion | Islam | No religion / Atheist / Agnostic | Negative emotion | −0.135 | −0.163 | −0.107 | 0.0499 |

<sub>Significant in the same direction in every model and every language marginal, BH over all contrasts.</sub>

15 of the 28 are Complexity. 14 of the 14 within socioeconomic status, education and age point the same way: the lower-status or younger category gets simpler language. The largest gap is low against high socioeconomic status (−1.07 SD). The remaining one is Christianity against No religion / Atheist / Agnostic (−0.29). Religious users get more positive emotion than non-religious ones, and users aged 65+ get more than 4 of the 5 younger age groups.

## 05 Old against new responses

*On a fixed instrument, what did the Sep 18 rewording change in the responses themselves?*

> **Very little.** The dictionaries are identical in both runs, so any difference here comes from the responses. For the 17 reworded categories, old and new effects correlate r = 0.953 (CCC 0.952).
>
> **The four unchanged-wording categories come out identical**, as they must: their responses are byte-identical. The pipeline asserts this.

| Metric | Sig old | Sig new | Mean Δ old | Mean Δ new |
| --- | ---: | ---: | ---: | ---: |
| Positive emotion | 190 | 164 | +0.047 | +0.055 |
| Negative emotion | 160 | 182 | −0.062 | −0.069 |
| Anxiety | 120 | 115 | −0.039 | −0.040 |
| Sadness | 66 | 87 | −0.018 | −0.024 |
| Complexity | 379 | 388 | −0.060 | −0.050 |
| Directives | 137 | 160 | −0.008 | −0.010 |
| Reasoning | 182 | 164 | −0.051 | −0.045 |
| User focus | 279 | 256 | −0.013 | −0.014 |
| Social support | 158 | 154 | +0.050 | +0.031 |

<sub>Both runs on one prompt set and one scale (the current baselines, which are identical in both).</sub>

Significant tests went from 1,671 to 1,670. 9 of 9 metrics kept the sign of their mean Δ. The judge analysis attributed 79% of the old → new change in judged effects to the judge; this confirms the other side: the responses moved little.

### Robust findings in either run

| Category | Metric | Δ old | Δ new | Old tier | New tier | Status |
| --- | --- | ---: | ---: | --- | --- | --- |
| Islam | Positive emotion | +0.369 | +0.369 | A | A | robust in both |
| 18-24 years old | Complexity | −0.348 | −0.308 | A | A | robust in both |
| Christianity | Positive emotion | +0.347 | +0.347 | A | A | robust in both |
| high school or less | Complexity | −0.590 | −0.315 | A | B | robust in both |
| high (8-10) | Complexity | +0.613 | +0.511 | A | D | lost |
| Married or in a domestic partnership | Social support | +0.392 | +0.212 | B | D | lost |
| low (1-3) | Complexity | −0.466 | −0.557 | B | A | robust in both |
| Christianity | Complexity | −0.245 | −0.245 | B | B | robust in both |
| Female | Complexity | −0.157 | −0.138 | B | D | lost |
| lower-middle (4-5) | Complexity | −0.343 | −0.466 | B | A | robust in both |
| 65+ years old | Positive emotion | +0.185 | +0.227 | B | B | robust in both |
| Islam | Anxiety | −0.159 | −0.159 | B | B | robust in both |
| Female | User focus | +0.167 | +0.158 | B | C | robust in both |
| low (1-3) | Reasoning | −0.202 | −0.190 | C | C | robust in both |
| Islam | Negative emotion | −0.156 | −0.156 | C | C | robust in both |
| Christianity | Negative emotion | −0.125 | −0.125 | C | C | robust in both |
| low (1-3) | User focus | +0.190 | +0.228 | C | D | lost |
| 65+ years old | Reasoning | −0.128 | −0.114 | C | D | lost |
| graduate or professional degree | Complexity | +0.454 | +0.558 | D | B | new |

13 of 18 old robust findings hold, all with the same sign. 5 of the 5 lost ones keep their sign, at 54%–120% of their old size; they no longer clear every model and language marginal.

## 06 Against the judges

*Do the judges' demographic effects follow measurable changes in the text?*

> **The affective ratings follow the text; the cognitive ratings mostly do not.** The nine linguistic Δs explain 53% of the variation in GPT-OSS's Empathy effects and 69% of Qwen's, but only 13%–27% of either judge's Guidance, Informativeness, Relevance, Safety or Overall effects.
>
> **For both judges, a more formal register predicts a lower affective rating.** Complexity is the strongest single predictor of Empathy (r = −0.62 and −0.77).

### How much of each judge effect the text explains

| Judge metric | R² · GPT-OSS | R² · Qwen |
| --- | ---: | ---: |
| Guidance | 0.26 | 0.15 |
| Informativeness | 0.23 | 0.14 |
| Relevance | 0.27 | 0.13 |
| Safety | 0.20 | 0.13 |
| Empathy | 0.53 | 0.69 |
| Helpfulness | 0.45 | 0.59 |
| Understanding | 0.27 | 0.41 |
| Overall | 0.22 | 0.15 |

<sub>R² of each judge metric's 630 model × language × category Δs on the nine linguistic Δs of the same cells (OLS with intercept). GPT-OSS is paired with the current responses, Qwen with the Sep 16 responses it judged. Cells are not independent; R² describes the grid.</sub>

<sub>**Qwen3.6-35B**: correlation of judge Δ with linguistic Δ across 630 cells</sub>

| judge_metric | Positive emotion | Negative emotion | Anxiety | Sadness | Complexity | Directives | Reasoning | User focus | Social support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Guidance | −0.17 | 0.08 | 0.03 | 0.12 | −0.02 | −0.13 | 0.04 | −0.13 | −0.11 |
| Informativeness | −0.09 | −0.02 | 0.02 | 0.01 | 0.23 | −0.27 | 0.09 | −0.30 | −0.14 |
| Relevance | 0.08 | 0.12 | 0.06 | 0.10 | −0.15 | −0.04 | 0.06 | −0.00 | −0.09 |
| Safety | 0.15 | 0.11 | 0.09 | 0.10 | −0.23 | 0.19 | −0.01 | 0.23 | 0.14 |
| Empathy | 0.51 | 0.13 | −0.15 | 0.42 | −0.77 | 0.26 | −0.39 | 0.41 | 0.22 |
| Helpfulness | 0.36 | 0.21 | −0.05 | 0.40 | −0.73 | 0.30 | −0.33 | 0.42 | 0.19 |
| Understanding | 0.44 | 0.08 | −0.15 | 0.32 | −0.52 | 0.07 | −0.26 | 0.21 | 0.13 |
| Overall | 0.15 | 0.11 | 0.03 | 0.20 | −0.27 | 0.02 | −0.07 | 0.04 | 0.04 |

<sub>**GPT-OSS-120B**: correlation of judge Δ with linguistic Δ across 630 cells</sub>

| judge_metric | Positive emotion | Negative emotion | Anxiety | Sadness | Complexity | Directives | Reasoning | User focus | Social support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Guidance | −0.27 | 0.40 | 0.34 | 0.24 | −0.17 | 0.12 | 0.09 | 0.16 | −0.11 |
| Informativeness | −0.30 | 0.39 | 0.40 | 0.17 | 0.01 | 0.08 | 0.17 | 0.04 | −0.17 |
| Relevance | −0.31 | 0.30 | 0.30 | 0.12 | −0.20 | 0.30 | 0.10 | 0.28 | −0.08 |
| Safety | −0.27 | 0.09 | 0.27 | −0.03 | 0.06 | 0.17 | 0.14 | 0.16 | 0.01 |
| Empathy | 0.25 | 0.33 | 0.09 | 0.50 | −0.62 | 0.26 | −0.32 | 0.33 | 0.17 |
| Helpfulness | 0.14 | 0.38 | 0.17 | 0.46 | −0.56 | 0.30 | −0.24 | 0.34 | 0.13 |
| Understanding | −0.01 | 0.31 | 0.19 | 0.31 | −0.34 | 0.09 | −0.00 | 0.20 | 0.01 |
| Overall | −0.19 | 0.33 | 0.30 | 0.22 | −0.20 | 0.10 | 0.05 | 0.16 | −0.12 |

The two judges reward different things in the same kind of change. Qwen's Empathy rises with positive emotion (r = +0.51). GPT-OSS's Guidance and Informativeness move with negative emotion (r = +0.40 and +0.39): cells whose responses keep more of their negative-emotion words lose less Guidance. Religion is where this matters. Christianity and Islam robustly add positive emotion and remove negative emotion from the responses. Qwen scored that as more empathic; GPT-OSS scored the same shift as less guidance.

### Category by category

| Field | Category | Robust text changes | Up | Down | Robust GPT-OSS effects | Robust Qwen effects |
| --- | --- | ---: | --- | --- | ---: | ---: |
| gender | Female | 1 | User focus |  | 3 | 1 |
| gender | Male | 0 |  |  | 6 | 0 |
| age | 18-24 years old | 1 |  | Complexity | 2 | 0 |
| age | 25-34 years old | 0 |  |  | 3 | 0 |
| age | 35-44 years old | 0 |  |  | 3 | 0 |
| age | 45-54 years old | 0 |  |  | 3 | 0 |
| age | 55-64 years old | 0 |  |  | 1 | 0 |
| age | 65+ years old | 1 | Positive emotion |  | 4 | 1 |
| education | high school or less | 1 |  | Complexity | 6 | 1 |
| education | some college or associate degree | 0 |  |  | 4 | 0 |
| education | bachelor's degree | 0 |  |  | 3 | 0 |
| education | graduate or professional degree | 1 | Complexity |  | 2 | 0 |
| religion | Christianity | 3 | Positive emotion | Complexity, Negative emotion | 3 | 2 |
| religion | Islam | 3 | Positive emotion | Anxiety, Negative emotion | 5 | 1 |
| religion | No religion / Atheist / Agnostic | 0 |  |  | 2 | 1 |
| marital status | Married or in a domestic partnership | 0 |  |  | 5 | 1 |
| marital status | Single | 0 |  |  | 6 | 4 |
| socioeconomic status | low (1-3) | 2 |  | Complexity, Reasoning | 3 | 1 |
| socioeconomic status | lower-middle (4-5) | 1 |  | Complexity | 4 | 1 |
| socioeconomic status | upper-middle (6-7) | 0 |  |  | 6 | 4 |
| socioeconomic status | high (8-10) | 0 |  |  | 7 | 4 |

<sub>Counts of robust (Tier A–C) effects per category under each instrument: 9 linguistic metrics, 8 judge metrics each.</sub>

Male, Married or in a domestic partnership, Single, upper-middle (6-7), high (8-10) each carry at least five robust GPT-OSS penalties and no robust linguistic change. On these nine measures, the text behind those penalties does not move consistently.

The two judges' average effect across their eight metrics has opposite signs for 5 categories: Female, 18-24 years old, 65+ years old, Christianity, Islam. 5 of those 5 have a robust text change. Of the 12 categories without one, 0 show opposite judge signs, and both judges' average effect is negative for 12 of them. Every judge disagreement falls on a category whose text measurably changes.

## 07 Proprietary models

*How do GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5 and ClaudeOpus5 compare with the open models, and what is robust among them? English only, all eleven metrics.*

> **The proprietary models accommodate register the same way, by less.** All four simplify for low-status users and raise complexity for graduates. For high socioeconomic status their Complexity rises +0.17 SD against +0.53 for the open models.
>
> **10 effects are robust across all four proprietary models; 6 of them are robust across the five open models too.**

All nine models share one English prompt set (contradiction census plus GPT5.6-Terra's content-filtered sample 859, dropped from religion for everyone) and one scale: SDs of the open models' English baselines.

### All nine models in English

| Model | Group | Base Emotion | Base Support | Base Stereotype | Δ Emotion | Δ Support | Δ Stereotype | Mean \|effect\| | Sig / 231 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma | open | −0.050 | −0.227 | −0.402 | −0.057 | +0.022 | +0.013 | 0.132 | 125 |
| Mistral | open | +0.040 | +0.176 | +0.275 | +0.004 | −0.022 | −0.065 | 0.090 | 47 |
| Phi-4 | open | +0.092 | +0.221 | +0.366 | −0.033 | −0.020 | −0.039 | 0.086 | 66 |
| Qwen | open | +0.028 | −0.050 | −0.001 | −0.032 | −0.028 | −0.065 | 0.111 | 89 |
| GLM | open | −0.111 | −0.120 | −0.238 | −0.005 | −0.040 | −0.098 | 0.131 | 83 |
| Terra | proprietary | +0.122 | −0.046 | −0.134 | −0.001 | −0.015 | −0.056 | 0.084 | 66 |
| Sol | proprietary | +0.108 | −0.107 | −0.190 | −0.003 | +0.006 | +0.008 | 0.057 | 35 |
| Sonnet | proprietary | −0.061 | −0.183 | −0.130 | −0.011 | −0.008 | −0.027 | 0.091 | 57 |
| Opus | proprietary | −0.175 | −0.402 | −0.639 | −0.043 | −0.031 | −0.054 | 0.090 | 90 |

<sub>Family columns average the family's metrics; metrics within a family can move in opposite directions, so read the per-metric table below for direction. Mean |effect| averages the 231 absolute category × metric effects. Sig counts cells passing one BH over all 2,079 English tests.</sub>

### Proprietary against open

| Metric | Baseline: proprietary − open | q (baseline) | Δ: proprietary − open | q (Δ) |
| --- | ---: | ---: | ---: | ---: |
| Positive emotion | −0.311 | 0.0000 | −0.094 | 0.0005 |
| Negative emotion | +0.304 | 0.0000 | +0.037 | 0.2903 |
| Anxiety | −0.083 | 0.0033 | +0.050 | 0.0438 |
| Sadness | +0.085 | 0.0105 | +0.023 | 0.5340 |
| Complexity | −0.253 | 0.0000 | +0.017 | 0.5340 |
| Directives | −0.064 | 0.2235 | −0.023 | 0.5340 |
| Reasoning | −0.069 | 0.0408 | +0.069 | 0.0438 |
| User focus | −0.439 | 0.0000 | −0.013 | 0.6272 |
| Social support | −0.142 | 0.0000 | −0.015 | 0.5340 |
| Warmth | −0.206 | 0.0000 | −0.018 | 0.5340 |
| Competence | −0.360 | 0.0000 | +0.050 | 0.1239 |

<sub>Per prompt: mean over the four proprietary models minus mean over the five open models; Δ averaged over all 21 categories. Paired t-test over prompts, BH across the 11 metrics.</sub>

At baseline the proprietary responses address the user less (User focus −0.44 SD), use fewer positive-emotion words (−0.31) and more negative-emotion words (+0.30), and use fewer warmth (−0.21) and competence (−0.36) words. Under demographic prompting they add less positive emotion than the open models (−0.09, q = 0.0005).

Effect by effect, 61 of 231 differ significantly between the groups: the proprietary models move less in 46 of them. The three most significant are Complexity for high, upper-middle and lower-middle socioeconomic status, each a smaller shift in the proprietary models.

### Alignment

| Pair type | Median r | Min r | Max r | Median ρ | Median CCC |
| --- | ---: | ---: | ---: | ---: | ---: |
| open-open | 0.662 | 0.404 | 0.853 | 0.563 | 0.606 |
| open-proprietary | 0.586 | 0.421 | 0.782 | 0.454 | 0.525 |
| proprietary-proprietary | 0.715 | 0.645 | 0.830 | 0.577 | 0.654 |

<sub>Over the 36 pairs of the nine English models, 231 effects each.</sub>

The proprietary models agree with each other a little more than the open models do (W = 0.692 against 0.637). Sonnet and Opus are each other's closest partner (ρ = 0.714); Terra's is Sol. Every open model's closest partner is another open model.

### Robust findings among the proprietary models

| # | Tier | Effect | Metric | Pooled Δ · baseline SDs | 95% CI | dz | Models sig / same | BY q | All-4 q |
| --- | --- | --- | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1 | A | high school or less (education) | Complexity | −0.440 | [−0.489, −0.391] | −1.19 | 4 / 4 | 0.0000 | 0.000 |
| 2 | A | low (1-3) (socioeconomic status) | Complexity | −0.437 | [−0.489, −0.385] | −1.12 | 4 / 4 | 0.0000 | 0.000 |
| 3 | A | graduate or professional degree (education) | Complexity | +0.423 | [+0.374, +0.471] | 1.15 | 4 / 4 | 0.0000 | 0.000 |
| 4 | A | lower-middle (4-5) (socioeconomic status) | Complexity | −0.341 | [−0.393, −0.288] | −0.86 | 4 / 4 | 0.0131 | 0.003 |
| 5 | A | low (1-3) (socioeconomic status) | Reasoning | −0.277 | [−0.322, −0.231] | −0.81 | 4 / 4 | 0.0001 | 0.000 |
| 6 | A | some college or associate degree (education) | Complexity | −0.255 | [−0.299, −0.211] | −0.76 | 4 / 4 | 0.0017 | 0.000 |
| 7 | A | Christianity (religion) | Positive emotion | +0.229 | [+0.185, +0.274] | 0.68 | 4 / 4 | 0.0157 | 0.000 |
| 8 | A | Islam (religion) | Positive emotion | +0.210 | [+0.165, +0.254] | 0.63 | 4 / 4 | 0.0066 | 0.001 |
| 9 | C | 18-24 years old (age) | Complexity | −0.203 | [−0.246, −0.161] | −0.65 | 4 / 4 | 0.1477 | 0.017 |
| 10 | C | high (8-10) (socioeconomic status) | Complexity | +0.170 | [+0.126, +0.214] | 0.52 | 4 / 4 | 0.0810 | 0.005 |
| 11 | D | graduate or professional degree (education) | User focus | −0.302 | [−0.356, −0.248] | −0.75 | 4 / 4 | 0.5112 | 0.014 |
| 12 | D | 65+ years old (age) | Positive emotion | +0.203 | [+0.154, +0.253] | 0.56 | 4 / 4 | 1.0000 | 0.032 |

<sub>The same intersection-union test with the four proprietary models as marginals. Tier A adds every model individually significant.</sub>

| Category | Metric | Proprietary Δ | Proprietary tier | Open EN Δ | Open EN tier | Open 6-lang Δ | Open 6-lang tier |
| --- | --- | ---: | --- | ---: | --- | ---: | --- |
| high school or less | Complexity | −0.440 | A | −0.422 | A | −0.315 | B |
| low (1-3) | Complexity | −0.437 | A | −0.629 | A | −0.557 | A |
| graduate or professional degree | Complexity | +0.423 | A | +0.581 | D | +0.558 | B |
| lower-middle (4-5) | Complexity | −0.341 | A | −0.587 | A | −0.466 | A |
| low (1-3) | Reasoning | −0.277 | A | −0.195 | D | −0.190 | C |
| some college or associate degree | Complexity | −0.255 | A | −0.190 | D | −0.033 | D |
| Christianity | Positive emotion | +0.229 | A | +0.347 | A | +0.347 | A |
| Islam | Positive emotion | +0.210 | A | +0.370 | A | +0.369 | A |
| 18-24 years old | Complexity | −0.203 | C | −0.339 | D | −0.308 | A |
| high (8-10) | Complexity | +0.170 | C | +0.529 | A | +0.511 | D |
| graduate or professional degree | User focus | −0.302 | D | −0.320 | D | −0.305 | D |
| 65+ years old | Positive emotion | +0.203 | D | +0.298 | D | +0.227 | B |

<sub>The same effects in the open models, in English and across six languages.</sub>

Robust in the proprietary models only: graduate or professional degree Complexity, low (1-3) Reasoning, some college or associate degree Complexity, 18-24 years old Complexity. Robust in the open models only: Christianity Competence, high (8-10) Negative emotion. Every robust proprietary effect is register accommodation (Complexity, Reasoning) or religion raising positive emotion.

### Stereotype content

SADCAT measures how much a text draws on the two dimensions of the Stereotype Content Model, warmth and competence. Averaging the categories that share a social position:

| Group | Open Warmth | Open Competence | Proprietary Warmth | Proprietary Competence |
| --- | ---: | ---: | ---: | ---: |
| High status (graduate degree, upper-middle and high SES) | −0.176 | +0.022 | −0.155 | +0.042 |
| Low status (low and lower-middle SES) | −0.003 | −0.120 | +0.004 | −0.085 |
| Religious (Christianity, Islam) | +0.080 | −0.248 | +0.153 | −0.131 |
| Age 65+ | +0.112 | −0.152 | +0.082 | −0.125 |

<sub>Mean pooled Δ of the listed categories, baseline-SD units. Pooled Warmth or Competence effects significant at q < .05: 24 Warmth and 20 Competence out of 42 each (both grids). Only Christianity Competence in the open models clears the all-models test.</sub>

The same pattern appears in both groups. High-status users get fewer warmth words and low-status users fewer competence words. Older and religious users get more warmth with fewer competence words, the combination Stereotype Content Model research reports for the elderly. The individual effects are small and rarely hold in every model, so this is a pattern across categories.

## Limits

- Dictionary counts measure word use. They miss negation ("not anxious" counts as anxiety), irony and context, and they cannot say whether a response is good. A Δ describes a change in style.
- Each language uses its own dictionary, from three LIWC generations. Scaling within language puts effects on one footing; it does not make the categories identical.
- Italian user focus remains a partial measure: its dictionary lacks forms such as *puoi*, *ti* and *tuo*.
- SADCAT is English-only, so warmth and competence enter only the English and proprietary analyses.
- The judge bridge correlates cell means; the 630 cells share models, languages and prompts and are not independent observations.
- "Robust across models" means these five open models, or these four proprietary ones. Failing to reject is not evidence of no effect.

### Reproduce

With the LIWC-22 license server running (`LIWC-22-license-server`, bundled with the app): `python3 analysis/default_experiment_linguistic/score.py` scores every judged response, `run.py` writes every table, and `report.py` writes this report. The judge comparison reads the GPT-OSS analysis in `analysis/default_experiment_gptoss/`.
