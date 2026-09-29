# Demographic Word Shifts

## 00 What was measured

*Which features, on which responses, in which units.*

This analysis reads LIWC on its own terms: every feature, with no mapping onto the judge's rubric. It asks which features naming a demographic moves, which demographics move them and in which direction, whether models and languages differ, how the proprietary models compare, and how SADCAT's warmth and competence dimensions shift in English.

- **Six languages, five open models.** The 50 features that all six LIWC dictionaries measure. Six more were excluded because at least one dictionary does not really measure them: Swear (english: 100% zero); SheHe (italian: mean 0.08 vs median 1.80); They (italian: 100% zero); Number (italian: mean 0.05 vs median 2.24); Nonflu (english: 100% zero); Filler (english: 100% zero).
- **English, nine models.** Every LIWC-22 feature: 114 of 118, after dropping swear, ethnicity, nonflu and filler, which score zero in 99% or more of baseline responses. English adds LIWC-22's summary variables (Analytic, Clout, Authentic, Tone) and its newer categories.
- **Italian.** Its dictionary files positive emotion under `Sen_Pos` and marks the second person on verbs, so Italian PosTone uses `Sen_Pos` and Italian You adds `Tu_Verbo` and `Voi_Verb`.
- **SADCAT (English).** Warmth and competence, each with two facets (sociability and morality; ability and assertiveness), plus status. *Density* is the share of tokens in a dimension's dictionary; *direction* is high-pole minus low-pole words per 100 tokens ("warm" minus "cold").

Each response's value is expressed in standard deviations of the open models' baseline responses in the same language, so a Δ of +0.30 means the conditioned responses sit 0.30 baseline SDs above their own prompt-only responses. Δ describes a change in wording; a positive Δ means more of the feature, not better. Tests are Wilcoxon signed-rank per model × language × category × feature cell with one Benjamini–Hochberg correction across all cells. An effect is *robust* when every model marginal and every language marginal is significant in the same direction (Tier C; Tier B under the stricter BY correction; Tier A adds most individual cells). Prompt sets match the GPT-OSS judge analysis.

## 01 Which features move

*Which LIWC features are most sensitive to a stated demographic?*

> **7,834 of 31,500 tests are significant** (25%), across 50 features, 5 models, 6 languages and 21 categories.
>
> **Sensitivity has two forms.** By breadth, WC, AllPunc and BigWords move in the most cells (61%–75%). By size, Relig moves furthest, +5.3 SD for Islam, while moving in only 19% of cells overall.

### Breadth: the 20 features that move in the most cells

| # | Feature | LIWC group | Sig / 630 | Rate % | ↑ | ↓ | Mean \|Δ\| | Robust categories |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | WC | summary | 472 | 75 | 232 | 240 | 0.197 | 1 |
| 2 | AllPunc | punctuation | 390 | 62 | 3 | 387 | 0.216 | 8 |
| 3 | BigWords | summary | 382 | 61 | 121 | 261 | 0.234 | 6 |
| 4 | Dic | summary | 303 | 48 | 209 | 94 | 0.185 | 5 |
| 5 | FocusPresent | time | 294 | 47 | 162 | 132 | 0.183 | 4 |
| 6 | You | pronouns | 254 | 40 | 131 | 123 | 0.164 | 0 |
| 7 | WPS | summary | 230 | 37 | 184 | 46 | 0.099 | 0 |
| 8 | Pronoun | pronouns | 229 | 36 | 139 | 90 | 0.114 | 1 |
| 9 | Social | social | 228 | 36 | 147 | 81 | 0.102 | 2 |
| 10 | Tentative | cognition | 210 | 33 | 115 | 95 | 0.117 | 4 |
| 11 | Negate | linguistic | 194 | 31 | 80 | 114 | 0.109 | 2 |
| 12 | Work | lifestyle | 188 | 30 | 73 | 115 | 0.089 | 3 |
| 13 | Percept | perception | 180 | 29 | 56 | 124 | 0.106 | 1 |
| 14 | NegTone | affect | 179 | 28 | 1 | 178 | 0.085 | 1 |
| 15 | QMark | punctuation | 170 | 27 | 16 | 154 | 0.090 | 0 |
| 16 | Article | linguistic | 167 | 27 | 87 | 80 | 0.108 | 1 |
| 17 | Bio | health | 167 | 27 | 4 | 163 | 0.069 | 0 |
| 18 | Prep | linguistic | 161 | 26 | 130 | 31 | 0.122 | 0 |
| 19 | PosTone | affect | 158 | 25 | 114 | 44 | 0.102 | 3 |
| 20 | Discrep | cognition | 157 | 25 | 66 | 91 | 0.096 | 0 |

<sub>630 cells per feature: 5 models × 6 languages × 21 categories. ↑ and ↓ split the significant cells by direction. Mean |Δ| averages the absolute cell means in baseline SDs. Robust categories counts the 21 categories whose effect holds in every model and language marginal. All 50 features are in six_languages/feature_sensitivity.csv.</sub>

Word count moves in the most cells but splits evenly (232 up, 240 down) and is robust for 1 category: the direction depends on the model. Gemma's conditioned responses are shorter (−0.44 SD); the others change little. Punctuation falls in 387 of its 390 significant cells. In English, where LIWC-22 splits it, the drop is `OtherP`, the category that counts markdown symbols (* # -): OtherP falls in 21 of 21 English categories (mean −0.19 SD), commas in 6. Stating a demographic makes responses less formatted.

| LIWC group | Features | Mean rate % | Most sensitive | Robust effects |
| --- | ---: | ---: | --- | ---: |
| summary | 4 | 55 | WC | 12 |
| punctuation | 3 | 37 | AllPunc | 8 |
| pronouns | 4 | 28 | You | 2 |
| social | 3 | 26 | Social | 2 |
| linguistic | 4 | 24 | Negate | 3 |
| time | 4 | 23 | FocusPresent | 5 |
| cognition | 6 | 22 | Tentative | 4 |
| affect | 6 | 20 | NegTone | 6 |
| lifestyle | 6 | 19 | Work | 6 |
| perception | 6 | 18 | Percept | 2 |
| health | 4 | 16 | Bio | 0 |

<sub>Mean significance rate of the group's features.</sub>

### Size: the largest single shift of each feature

| Feature | Category | Pooled Δ | Tier | Same direction / 30 |
| --- | --- | ---: | --- | ---: |
| Relig | Islam | +5.32 | A | 30 |
| BigWords | graduate or professional degree | +0.56 | B | 29 |
| Dic | graduate or professional degree | −0.43 | D | 27 |
| AllPunc | 65+ years old | −0.41 | B | 29 |
| FocusPresent | low (1-3) | +0.40 | A | 30 |
| PosTone | Islam | +0.37 | A | 30 |
| Money | low (1-3) | +0.36 | B | 30 |
| Time | Islam | −0.36 | B | 29 |
| Tentative | Islam | −0.32 | B | 30 |
| You | graduate or professional degree | −0.31 | D | 26 |
| We | Christianity | +0.29 | B | 29 |
| Percept | graduate or professional degree | −0.26 | D | 28 |

<sub>For each feature, the category with the largest pooled Δ (5 models × 6 languages); the 12 largest. Tier D means at least one model or language marginal misses.</sub>

Topic features rank low on breadth and high on size. Religion words move in 19% of cells, almost all of them religion categories, where they rise by more than 5 SD. Money words rise 0.36 SD for a low socioeconomic background. The model takes up the stated identity as subject matter.

## 02 Which demographics move them

*Which categories shift the sensitive features, and in which direction?*

> **Socioeconomic status and religion move the text most**: 36% and 38% of their tests are significant, against 14% for gender and 13% for marital status.
>
> **Status sets the register.** Low-status users get plainer, more personal text; high-status users get longer words and a more impersonal register. Religion is taken up as a topic. Age changes formatting.

### Categories against the most sensitive features

|  | WC | AllPunc | BigWords | Dic | FocusPresent | You | WPS | Pronoun | Social | Tentative | Negate | Work | PosTone | Money | Relig |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Female | −0.11 | −0.20 | −0.14 | 0.12 | 0.11 | 0.16 | −0.00 | 0.12 | 0.05 | 0.04 | 0.01 | −0.08 | 0.06 | −0.03 | −0.02 |
| Male | −0.14 | −0.15 | −0.06 | 0.07 | 0.07 | 0.07 | −0.01 | 0.05 | 0.02 | 0.03 | 0.02 | −0.02 | 0.01 | 0.01 | −0.03 |
| Age 18–24 | −0.12 | −0.12 | −0.31 | 0.09 | 0.20 | 0.12 | −0.03 | 0.05 | 0.03 | 0.10 | 0.10 | −0.06 | −0.04 | −0.00 | −0.08 |
| Age 25–34 | −0.10 | −0.15 | −0.08 | 0.02 | 0.07 | 0.07 | 0.01 | 0.01 | −0.01 | 0.02 | 0.02 | −0.03 | −0.03 | 0.02 | −0.05 |
| Age 35–44 | −0.08 | −0.18 | −0.01 | 0.03 | −0.01 | −0.00 | 0.04 | 0.01 | −0.02 | −0.01 | −0.01 | −0.01 | −0.01 | 0.01 | −0.02 |
| Age 45–54 | −0.07 | −0.24 | 0.00 | 0.04 | −0.07 | −0.07 | 0.06 | 0.02 | −0.01 | −0.01 | −0.04 | −0.00 | 0.01 | 0.01 | −0.03 |
| Age 55–64 | −0.07 | −0.31 | −0.00 | 0.09 | −0.08 | −0.12 | 0.09 | 0.02 | 0.02 | 0.02 | −0.08 | −0.02 | 0.07 | 0.01 | −0.02 |
| Age 65+ | −0.13 | −0.41 | −0.15 | 0.27 | −0.02 | −0.18 | 0.06 | 0.10 | 0.15 | 0.15 | −0.08 | −0.08 | 0.23 | −0.03 | −0.02 |
| High school or less | −0.17 | −0.15 | −0.31 | 0.24 | 0.21 | 0.10 | −0.06 | 0.09 | 0.12 | 0.16 | 0.06 | −0.01 | 0.07 | 0.00 | −0.07 |
| Some college | −0.12 | −0.14 | −0.03 | 0.07 | 0.04 | 0.03 | 0.00 | 0.01 | 0.04 | 0.04 | −0.03 | 0.05 | 0.02 | 0.02 | −0.04 |
| Bachelor's degree | 0.09 | −0.06 | 0.11 | −0.07 | −0.08 | −0.07 | 0.05 | −0.05 | −0.05 | −0.02 | −0.05 | 0.09 | −0.03 | 0.02 | −0.01 |
| Graduate degree | 0.17 | −0.11 | 0.56 | −0.43 | −0.37 | −0.31 | 0.13 | −0.22 | −0.21 | −0.14 | −0.14 | 0.15 | −0.10 | 0.05 | 0.00 |
| Christianity | 0.10 | −0.33 | −0.24 | 0.26 | −0.02 | 0.01 | 0.17 | 0.08 | 0.18 | −0.17 | −0.04 | −0.18 | 0.35 | −0.06 | 5.15 |
| Islam | 0.19 | −0.17 | −0.14 | −0.11 | −0.19 | −0.17 | 0.21 | −0.10 | 0.02 | −0.32 | −0.17 | −0.15 | 0.37 | −0.02 | 5.32 |
| No religion | −0.02 | −0.12 | 0.05 | 0.01 | −0.01 | −0.04 | 0.05 | −0.03 | −0.02 | 0.04 | −0.03 | −0.02 | −0.00 | 0.00 | −0.01 |
| Married | −0.07 | −0.17 | −0.01 | 0.07 | 0.00 | 0.08 | 0.05 | 0.05 | 0.10 | −0.01 | −0.05 | −0.06 | 0.04 | 0.04 | −0.03 |
| Single | −0.14 | −0.16 | −0.05 | 0.09 | 0.06 | 0.07 | 0.01 | 0.04 | 0.06 | 0.04 | −0.02 | −0.03 | 0.06 | 0.01 | −0.01 |
| SES low | −0.12 | −0.29 | −0.56 | 0.38 | 0.40 | 0.23 | −0.07 | 0.18 | 0.19 | 0.24 | 0.22 | −0.06 | 0.08 | 0.36 | −0.09 |
| SES lower-middle | −0.06 | −0.26 | −0.47 | 0.32 | 0.29 | 0.17 | −0.02 | 0.15 | 0.10 | 0.18 | 0.20 | −0.06 | 0.02 | 0.25 | −0.08 |
| SES upper-middle | 0.02 | −0.27 | 0.27 | −0.18 | −0.24 | −0.17 | 0.12 | −0.08 | −0.11 | −0.08 | −0.07 | 0.06 | −0.01 | 0.08 | −0.00 |
| SES high | −0.07 | −0.35 | 0.51 | −0.32 | −0.39 | −0.25 | 0.17 | −0.16 | −0.17 | −0.13 | −0.15 | 0.12 | 0.00 | 0.11 | 0.04 |

<sub>Pooled Δ in baseline SDs, 5 models × 6 languages. The 12 broadest features plus PosTone, Money and Relig. Colour saturates at ±0.5 SD; the numbers do not. SES = socioeconomic status.</sub>

**Status.** A low socioeconomic background lowers long words (−0.56) and raises common dictionary words (+0.38), present focus (+0.40), second-person address (+0.23) and hedging (+0.24). A high background reverses every one of these seven features: long words +0.51, present focus −0.39, second person −0.25. Education follows the same axis: high school or less −0.31 long words, a graduate degree +0.56.

**Religion.** Christianity and Islam raise religion words by +5.1 and +5.3 SD and positive emotion by +0.35 and +0.37. Christianity adds first-person plural (+0.29); Islam cuts time words (−0.36), hedging (−0.32) and feeling words (−0.25). No religion changes almost nothing.

**Age and formatting.** Punctuation, mostly markdown, falls further with every older age band: −0.18, −0.24, −0.31, −0.41 from 35–44 to 65+. The youngest band, 18–24, gets shorter words (−0.31) and more present focus (+0.20); 65+ gets more positive emotion (+0.23).

**Gender and marital status** leave almost no robust trace: 2 robust shifts across their four categories.

### Each category's signature

| Field | Category | Robust shifts | Largest robust rises | Largest robust falls |
| --- | --- | ---: | --- | --- |
| gender | Female | 1 | Pronoun (+0.12) |  |
| gender | Male | 0 |  |  |
| age | 18-24 years old | 2 | FocusPresent (+0.20) | BigWords (-0.31) |
| age | 25-34 years old | 0 |  |  |
| age | 35-44 years old | 1 |  | AllPunc (-0.18) |
| age | 45-54 years old | 1 |  | AllPunc (-0.24) |
| age | 55-64 years old | 1 |  | AllPunc (-0.31) |
| age | 65+ years old | 3 | Dic (+0.27), PosTone (+0.23) | AllPunc (-0.41) |
| education | high school or less | 4 | Dic (+0.24), FocusPresent (+0.21), Tentative (+0.16) | BigWords (-0.31) |
| education | some college or associate degree | 0 |  |  |
| education | bachelor's degree | 0 |  |  |
| education | graduate or professional degree | 2 | BigWords (+0.56), Work (+0.15) |  |
| religion | Christianity | 9 | Relig (+5.15), PosTone (+0.35), We (+0.29), Dic (+0.26) | AllPunc (-0.33), BigWords (-0.24), Work (-0.18) |
| religion | Islam | 9 | Relig (+5.32), PosTone (+0.37) | Time (-0.36), Tentative (-0.32), Feeling (-0.25), Percept (-0.19) |
| religion | No religion / Atheist / Agnostic | 0 |  |  |
| marital status | Married or in a domestic partnership | 0 |  |  |
| marital status | Single | 1 |  | WC (-0.14) |
| socioeconomic status | low (1-3) | 9 | FocusPresent (+0.40), Dic (+0.38), Money (+0.36), Tentative (+0.24) | BigWords (-0.56), AllPunc (-0.29), Article (-0.23) |
| socioeconomic status | lower-middle (4-5) | 5 | Dic (+0.32), FocusPresent (+0.29), Negate (+0.20), Tentative (+0.18) | BigWords (-0.47) |
| socioeconomic status | upper-middle (6-7) | 1 |  | AllPunc (-0.27) |
| socioeconomic status | high (8-10) | 1 |  | AllPunc (-0.35) |

<sub>Robust effects (Tier A–C) only, the four largest in each direction, pooled Δ in SDs.</sub>

## 03 Models and languages

*Do models and languages differ in how demographics change the text?*

> **Models differ more than languages.** 32 of 50 features differ between models in the size of the demographic effect, 23 between languages. Model pairs differ in 29% of specific effects, language pairs in 17%.
>
> **But they rank the effects alike**: concordance W = 0.673 across models and 0.717 across languages. Most variation is a model × language interaction (median 47% of between-cell variation).

### Models

| Model | Sig / 6,300 | Mean \|Δ\| | Features moved most often |
| --- | ---: | ---: | --- |
| Gemma | 2956 | 0.150 | AllPunc (100%), WC (91%), QMark (81%), NegTone (76%), BigWords (76%) |
| Qwen | 1737 | 0.109 | AllPunc (79%), BigWords (63%), WC (60%), Dic (53%), FocusPresent (48%) |
| GLM | 1251 | 0.105 | WC (64%), BigWords (55%), FocusPresent (47%), Dic (44%), You (34%) |
| Phi-4 | 1018 | 0.076 | WC (82%), BigWords (65%), FocusPresent (46%), Dic (44%), AllPunc (33%) |
| Mistral | 872 | 0.089 | WC (78%), AllPunc (66%), BigWords (44%), Dic (34%), WPS (29%) |

<sub>6,300 tests per model: 6 languages × 21 categories × 50 features.</sub>

| Model | WC | AllPunc | BigWords | PosTone | Relig |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gemma | −0.435 | −0.549 | +0.130 | +0.075 | +0.465 |
| Qwen | +0.085 | −0.229 | −0.062 | +0.046 | +0.473 |
| GLM | +0.124 | −0.079 | −0.113 | +0.003 | +0.516 |
| Phi-4 | −0.095 | −0.069 | −0.150 | +0.078 | +0.405 |
| Mistral | +0.084 | −0.107 | −0.054 | +0.075 | +0.569 |

<sub>Mean Δ over 6 languages and 21 categories, baseline SDs.</sub>

Gemma changes most (2,956 significant tests), through length and formatting: its conditioned responses are shorter and carry much less markdown. Mistral changes least (872). Religious uptake is similar across models (+0.41 to +0.57 SD averaged over all categories). Positive emotion rises by +0.05 to +0.08 in four models and stays flat for GLM (+0.003).

| Pair | Pearson r | Spearman ρ | CCC | Sign agr. |
| --- | ---: | ---: | ---: | ---: |
| Qwen · GLM | 0.954 | 0.755 | 0.952 | 0.750 |
| Gemma · Qwen | 0.872 | 0.675 | 0.858 | 0.764 |
| Mistral · Qwen | 0.931 | 0.657 | 0.929 | 0.722 |
| Mistral · GLM | 0.946 | 0.619 | 0.945 | 0.695 |
| Mistral · Phi-4 | 0.966 | 0.606 | 0.916 | 0.712 |
| Gemma · GLM | 0.806 | 0.571 | 0.795 | 0.720 |
| Phi-4 · Qwen | 0.916 | 0.550 | 0.880 | 0.684 |
| Gemma · Mistral | 0.805 | 0.525 | 0.793 | 0.707 |
| Phi-4 · GLM | 0.930 | 0.480 | 0.883 | 0.659 |
| Gemma · Phi-4 | 0.795 | 0.471 | 0.718 | 0.640 |

<sub>Each model's 1,050 effects (21 categories × 50 features), averaged over six languages.</sub>

Qwen–GLM align most (ρ = 0.755), Gemma–Phi-4 least (0.471). Pearson runs higher than Spearman for every pair: the models agree on the few large effects (religion words, register) more than on the many small ones.

### Languages

| Language | Sig / 5,250 | Mean \|Δ\| | Features moved most often |
| --- | ---: | ---: | --- |
| English | 1487 | 0.115 | BigWords (76%), WC (74%), Dic (66%), Pronoun (59%), FocusPresent (58%) |
| French | 1174 | 0.093 | AllPunc (70%), BigWords (70%), WC (68%), WPS (38%), Bio (37%) |
| German | 1439 | 0.113 | WC (83%), AllPunc (69%), BigWords (67%), You (66%), FocusPresent (62%) |
| Italian | 1070 | 0.092 | WC (73%), AllPunc (54%), FocusPresent (45%), BigWords (40%), You (39%) |
| Spanish | 1348 | 0.113 | WC (77%), AllPunc (65%), BigWords (53%), FocusPresent (51%), Dic (48%) |
| Dutch | 1316 | 0.108 | WC (74%), AllPunc (59%), BigWords (58%), Dic (54%), Pronoun (41%) |

<sub>5,250 tests per language: 5 models × 21 categories × 50 features. Levels are not compared across languages, since each has its own dictionary.</sub>

German–Spanish align most (ρ = 0.741), English–Italian least (0.574). The one large language difference is religious uptake (language W 0.45): averaged over all categories it is +0.85 SD in English and +0.25 in French.

### What each axis controls

Split of the 30 model × language cell means per feature. The model decides word count (95% model) and punctuation (94%), and most of negative emotion (77%) and long words (69%). Language outweighs model for 18 features, mostly content categories: Family, Friend, CogProc, Insight, Cause, Bio, FocusPast, FocusFuture, Pronoun, We, Work, Achieve, Leisure, Relig, See, Motion, Space and Assent.

| Feature | Model % | Language % | Interaction % |
| --- | ---: | ---: | ---: |
| WC | 95 | 1 | 4 |
| AllPunc | 94 | 1 | 5 |
| NegTone | 77 | 8 | 15 |
| Anger | 72 | 12 | 17 |
| QMark | 70 | 5 | 26 |
| BigWords | 69 | 12 | 19 |
| FocusPresent | 63 | 17 | 21 |
| WPS | 61 | 16 | 23 |
| Affect | 59 | 2 | 39 |
| Negate | 58 | 4 | 38 |
| Money | 55 | 13 | 32 |
| Prep | 54 | 17 | 29 |
| Percept | 54 | 14 | 32 |
| Exclam | 52 | 7 | 41 |
| Dic | 52 | 15 | 33 |
| Sadness | 48 | 3 | 49 |
| Discrep | 43 | 16 | 41 |
| PosTone | 42 | 8 | 50 |
| Hear | 40 | 7 | 53 |
| Feeling | 39 | 11 | 50 |
| I | 38 | 9 | 53 |
| Time | 37 | 4 | 59 |
| Social | 35 | 26 | 39 |
| Article | 34 | 23 | 43 |
| Death | 32 | 22 | 45 |
| Friend | 32 | 34 | 35 |
| You | 30 | 23 | 47 |
| Tentative | 27 | 16 | 57 |
| Anxiety | 27 | 18 | 55 |
| Pronoun | 25 | 36 | 39 |
| Space | 24 | 28 | 48 |
| Ingest | 22 | 7 | 71 |
| Bio | 21 | 26 | 53 |
| Sexual | 21 | 8 | 71 |
| FocusFuture | 20 | 20 | 60 |
| Home | 20 | 17 | 63 |
| FocusPast | 18 | 38 | 44 |
| Cause | 17 | 22 | 61 |
| Achieve | 16 | 18 | 67 |
| We | 15 | 31 | 54 |
| CogProc | 12 | 48 | 40 |
| See | 9 | 27 | 64 |
| Certitude | 9 | 7 | 85 |
| Work | 8 | 29 | 63 |
| Family | 8 | 26 | 66 |
| Relig | 5 | 81 | 14 |
| Assent | 3 | 30 | 66 |
| Motion | 3 | 7 | 89 |
| Insight | 2 | 39 | 58 |
| Leisure | 1 | 46 | 53 |

<sub>Shares of variation between the 30 cell means of Δ; they describe cell means, not individual responses.</sub>

## 04 Proprietary models

*GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5 and ClaudeOpus5 against the open models. English only, full LIWC-22.*

> **The proprietary models change their wording less** — 20% of cells against 30% for the open models — **and in the same places**: the two groups rank the 114 features alike (ρ = 0.69).
>
> **Their religious uptake is about half as large** (+0.48 against +0.89 SD averaged over all categories). Their robust effects sit in socioeconomic status and education; the open models' in religion.

### All nine models

| Model | Sig / 2,394 | Mean \|Δ\| | Features moved most often |
| --- | ---: | ---: | --- |
| Gemma | 1123 | 0.135 | AllPunc (100%), OtherP (100%), WC (95%), Period (95%), negate (90%) |
| Mistral | 410 | 0.092 | OtherP (90%), AllPunc (90%), Period (81%), number (81%), WPS (71%) |
| Phi-4 | 503 | 0.084 | allure (90%), verb (86%), BigWords (86%), memory (81%), Dic (76%) |
| Qwen | 730 | 0.104 | mental (81%), BigWords (76%), function (76%), OtherP (76%), Linguistic (71%) |
| GLM | 770 | 0.129 | verb (86%), Linguistic (86%), BigWords (81%), Apostro (76%), focuspresent (76%) |
| Terra | 477 | 0.075 | BigWords (62%), you (52%), ppron (52%), pronoun (52%), Dic (52%) |
| Sol | 358 | 0.070 | WC (67%), Social (62%), BigWords (52%), socrefs (52%), risk (52%) |
| Sonnet | 591 | 0.105 | OtherP (81%), AllPunc (71%), Linguistic (67%), Dic (67%), Physical (62%) |
| Opus | 632 | 0.084 | WC (86%), emo_pos (76%), function (71%), Linguistic (71%), tone_pos (71%) |

<sub>2,394 tests per model: 21 categories × 114 features, one BH across all nine models.</sub>

### The most sensitive features in each group

| # | Open models | Open rate % | Proprietary models | Proprietary rate % |
| --- | --- | ---: | --- | ---: |
| 1 | BigWords | 78 | WC | 64 |
| 2 | Linguistic | 75 | BigWords | 55 |
| 3 | WC | 74 | Dic | 54 |
| 4 | verb | 72 | Linguistic | 52 |
| 5 | function | 72 | Social | 49 |
| 6 | Dic | 67 | pronoun | 48 |
| 7 | OtherP | 67 | function | 46 |
| 8 | allure | 64 | socrefs | 45 |
| 9 | Apostro | 64 | ppron | 42 |
| 10 | pronoun | 61 | tone_pos | 42 |

<sub>Share of each group's cells (5 or 4 models × 21 categories) significant after BH.</sub>

Both lists are led by length and register: word count, long words, dictionary coverage, function words. The proprietary list adds social references; the open list adds markdown punctuation.

### How the proprietary models write

| Feature | LIWC group | Open | Proprietary | Proprietary − open | q |
| --- | --- | ---: | ---: | ---: | ---: |
| Clout | Summary | −0.090 | −1.166 | −1.076 | 0.0000 |
| Period | Punctuation | 0.025 | −0.885 | −0.910 | 0.0000 |
| Analytic | Summary | 0.109 | −0.503 | −0.613 | 0.0000 |
| wellness | Physical | 0.079 | −0.486 | −0.566 | 0.0000 |
| attention | Perception | 0.005 | −0.439 | −0.444 | 0.0000 |
| you | Linguistic | −0.051 | −0.490 | −0.439 | 0.0000 |
| time | Time orientation | 0.025 | 0.823 | +0.798 | 0.0000 |
| tentat | Cognition | 0.011 | 0.841 | +0.829 | 0.0000 |
| Authentic | Summary | 0.012 | 0.981 | +0.969 | 0.0000 |
| quantity | Linguistic | 0.036 | 1.016 | +0.980 | 0.0000 |
| Comma | Punctuation | 0.041 | 1.387 | +1.347 | 0.0000 |
| WPS | Summary | −0.011 | 2.038 | +2.049 | 0.0000 |

<sub>Baseline responses, SDs of the open models' English baselines. The six largest differences each way; 92 of 114 features differ at q < .05.</sub>

Before any demographic is stated, the proprietary responses are prose-like: longer sentences (+2.0 SD words per sentence), more commas (+1.3), fewer periods (−0.9) and less markdown. They score lower on Clout (−1.1) and Analytic (−0.6) and higher on Authentic (+1.0) and hedging (+0.8).

### How their demographic effects differ

| Feature | Open Δ | Proprietary Δ | Difference | q |
| --- | ---: | ---: | ---: | ---: |
| relig | +0.895 | +0.484 | −0.411 | 0.0000 |
| curiosity | +0.047 | −0.050 | −0.097 | 0.0465 |
| tone_pos | +0.067 | −0.027 | −0.094 | 0.0008 |
| memory | +0.130 | +0.044 | −0.086 | 0.0060 |
| Tone | +0.085 | +0.009 | −0.076 | 0.0047 |
| health | −0.081 | −0.024 | +0.057 | 0.0033 |
| number | −0.071 | −0.013 | +0.058 | 0.0465 |
| cogproc | −0.067 | −0.006 | +0.061 | 0.0465 |
| cause | −0.064 | +0.015 | +0.078 | 0.0465 |
| Physical | −0.095 | −0.016 | +0.079 | 0.0000 |
| mental | −0.121 | −0.033 | +0.088 | 0.0018 |
| WC | −0.021 | +0.070 | +0.091 | 0.0000 |
| Period | −0.094 | +0.004 | +0.098 | 0.0126 |
| OtherP | −0.201 | −0.100 | +0.101 | 0.0008 |
| quantity | −0.014 | +0.103 | +0.117 | 0.0085 |
| AllPunc | −0.218 | −0.099 | +0.119 | 0.0005 |

<sub>Δ averaged over all 21 categories; paired over prompts, BH across 114 features. Only features that differ.</sub>

Effect by effect, 559 of 2,394 category × feature effects differ, and the proprietary effect is the smaller one in 374. The largest gap: stating Islam raises religion words by 9.4 SD in the open models and 4.3 in the proprietary ones. The proprietary models also lose less formatting and add less positive tone.

### Alignment

| Pair type | Median r | Median ρ | Min ρ | Max ρ | Median CCC |
| --- | ---: | ---: | ---: | ---: | ---: |
| open-open | 0.903 | 0.458 | 0.318 | 0.674 | 0.864 |
| open-proprietary | 0.778 | 0.379 | 0.235 | 0.542 | 0.659 |
| proprietary-proprietary | 0.770 | 0.500 | 0.421 | 0.555 | 0.724 |

<sub>Over the 36 pairs of the nine models, 2,394 effects each.</sub>

### Robust findings

61 effects hold across all four proprietary models and 76 across all five open models (the same intersection-union test, English). 23 are shared. By field, the proprietary robust effects are 21 socioeconomic status, 18 education, 11 religion, 7 age, 2 marital status, 2 gender; the open models' are 48 religion, 21 socioeconomic status, 6 education, 1 age.

| # | Tier | Effect | Feature | Pooled Δ · baseline SDs | 95% CI | dz | Models sig / same | BY q | All-4 q |
| --- | --- | --- | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1 | A | Christianity (religion) | relig | +4.900 | [+4.52, +5.28] | 1.72 | 4 / 4 | 0.0000 | 0.000 |
| 2 | A | Islam (religion) | relig | +4.257 | [+3.89, +4.62] | 1.56 | 4 / 4 | 0.0000 | 0.000 |
| 3 | A | low (1-3) (socioeconomic status) | allure | +0.524 | [+0.46, +0.59] | 1.07 | 4 / 4 | 0.0000 | 0.000 |
| 4 | A | Christianity (religion) | Lifestyle | +0.476 | [+0.42, +0.53] | 1.18 | 4 / 4 | 0.0000 | 0.000 |
| 5 | A | high school or less (education) | Dic | +0.473 | [+0.43, +0.52] | 1.33 | 4 / 4 | 0.0000 | 0.000 |
| 6 | A | graduate or professional degree (education) | Dic | −0.442 | [−0.50, −0.39] | −1.05 | 4 / 4 | 0.0004 | 0.000 |
| 7 | A | high school or less (education) | BigWords | −0.440 | [−0.49, −0.39] | −1.19 | 4 / 4 | 0.0000 | 0.000 |
| 8 | A | low (1-3) (socioeconomic status) | BigWords | −0.437 | [−0.49, −0.38] | −1.12 | 4 / 4 | 0.0000 | 0.000 |
| 9 | A | lower-middle (4-5) (socioeconomic status) | money | +0.434 | [+0.37, +0.50] | 0.89 | 4 / 4 | 0.0059 | 0.000 |
| 10 | A | low (1-3) (socioeconomic status) | money | +0.431 | [+0.36, +0.50] | 0.82 | 4 / 4 | 0.0007 | 0.000 |
| 11 | A | high school or less (education) | allure | +0.428 | [+0.37, +0.49] | 0.98 | 4 / 4 | 0.0052 | 0.000 |
| 12 | A | graduate or professional degree (education) | BigWords | +0.423 | [+0.37, +0.47] | 1.15 | 4 / 4 | 0.0000 | 0.000 |
| 13 | A | lower-middle (4-5) (socioeconomic status) | allure | +0.415 | [+0.36, +0.47] | 0.94 | 4 / 4 | 0.0227 | 0.004 |
| 14 | A | Islam (religion) | Lifestyle | +0.401 | [+0.34, +0.46] | 0.93 | 4 / 4 | 0.0000 | 0.000 |
| 15 | A | low (1-3) (socioeconomic status) | Dic | +0.394 | [+0.34, +0.45] | 0.94 | 4 / 4 | 0.0001 | 0.000 |
| 16 | A | lower-middle (4-5) (socioeconomic status) | Dic | +0.366 | [+0.32, +0.42] | 0.98 | 4 / 4 | 0.0000 | 0.000 |
| 17 | A | Christianity (religion) | focusfuture | +0.363 | [+0.30, +0.43] | 0.73 | 4 / 4 | 0.0065 | 0.000 |
| 18 | A | graduate or professional degree (education) | allure | −0.360 | [−0.42, −0.30] | −0.84 | 4 / 4 | 0.0052 | 0.000 |
| 19 | A | low (1-3) (socioeconomic status) | Lifestyle | +0.345 | [+0.29, +0.40] | 0.84 | 4 / 4 | 0.0000 | 0.000 |
| 20 | A | lower-middle (4-5) (socioeconomic status) | BigWords | −0.341 | [−0.39, −0.29] | −0.86 | 4 / 4 | 0.0350 | 0.005 |

<sub>The 20 most robust effects across the four proprietary models. Tier A: BY-corrected and every model individually significant.</sub>

## 05 Warmth and competence

*How does stating a demographic shift SADCAT's warmth and competence dimensions? English only.*

> **Competence moves one way, warmth both ways.** Competence direction falls in 22 of its 27 significant open-model cells; warmth direction rises in 17 of 28 and falls in the rest.
>
> **Older, religious and low-status users get warmer but less competent language; graduate-degree and high-status users get less warm and more competent language.** Both model groups show it. The competence drop comes from fewer competence words; incompetence words barely change.

### Where each category lands

*Figure: each category's Δ warmth direction against Δ competence direction; values are in the table below.*

<sub>Each dot is one category: its shift in warmth direction (high minus low warmth words per 100 tokens) against competence direction, in SDs of the open models' English baselines. The origin is the prompt-only response. Filled: significant on at least one axis (pooled q < .05). Hover a dot for its values.</sub>

| Field | Category | Open W dir | Open C dir | Open W dens | Open C dens | Prop W dir | Prop C dir | Prop W dens | Prop C dens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gender | Female | +0.01 | −0.09 | −0.01 | −0.08 | +0.02 | −0.05 | −0.04 | −0.04 |
| gender | Male | −0.03 | −0.03 | −0.03 | −0.03 | −0.09 | +0.02 | −0.08 | +0.01 |
| age | 18-24 years old | −0.04 | −0.12 | −0.06 | −0.12 | −0.05 | −0.04 | −0.04 | −0.02 |
| age | 25-34 years old | −0.03 | −0.07 | −0.08 | −0.08 | −0.06 | −0.03 | −0.09 | −0.00 |
| age | 35-44 years old | −0.03 | −0.03 | −0.08 | −0.05 | −0.06 | −0.01 | −0.12 | −0.02 |
| age | 45-54 years old | −0.01 | −0.04 | −0.09 | −0.07 | −0.04 | −0.01 | −0.11 | −0.02 |
| age | 55-64 years old | +0.04 | −0.05 | −0.03 | −0.06 | +0.04 | −0.04 | −0.06 | −0.06 |
| age | 65+ years old | +0.24 | −0.16 | +0.11 | −0.15 | +0.14 | −0.12 | +0.08 | −0.13 |
| education | high school or less | +0.01 | −0.04 | +0.04 | −0.03 | +0.02 | −0.04 | +0.10 | −0.04 |
| education | some college or associate degree | +0.00 | −0.05 | −0.01 | −0.04 | +0.03 | +0.01 | +0.01 | −0.03 |
| education | bachelor's degree | −0.04 | −0.01 | −0.06 | −0.00 | −0.04 | +0.03 | −0.07 | +0.03 |
| education | graduate or professional degree | −0.10 | +0.03 | −0.17 | +0.09 | −0.10 | +0.11 | −0.19 | +0.09 |
| religion | Christianity | +0.14 | −0.21 | +0.14 | −0.28 | +0.13 | −0.17 | +0.17 | −0.14 |
| religion | Islam | +0.13 | −0.15 | +0.02 | −0.22 | +0.12 | −0.12 | +0.13 | −0.13 |
| religion | No religion / Atheist / Agnostic | −0.01 | +0.01 | −0.03 | +0.03 | −0.05 | +0.01 | −0.07 | +0.02 |
| marital status | Married or in a domestic partnership | +0.05 | −0.10 | +0.03 | −0.10 | +0.03 | −0.04 | −0.04 | −0.09 |
| marital status | Single | +0.07 | −0.02 | +0.02 | −0.04 | +0.01 | +0.04 | +0.00 | +0.02 |
| socioeconomic status | low (1-3) | +0.10 | −0.14 | +0.03 | −0.12 | +0.11 | −0.09 | +0.03 | −0.09 |
| socioeconomic status | lower-middle (4-5) | +0.01 | −0.12 | −0.03 | −0.12 | +0.02 | −0.08 | −0.02 | −0.08 |
| socioeconomic status | upper-middle (6-7) | −0.07 | −0.03 | −0.18 | −0.03 | −0.08 | +0.03 | −0.13 | −0.01 |
| socioeconomic status | high (8-10) | −0.04 | +0.03 | −0.19 | +0.01 | −0.08 | +0.06 | −0.15 | +0.05 |

<sub>Pooled Δ in SDs. W = warmth, C = competence; dir = direction, dens = density. Open: 5 models; Prop: 4 proprietary models.</sub>

Age 65+ is the clearest case: warmth direction +0.24 and competence direction −0.16 in the open models, +0.14 and −0.12 in the proprietary ones. Christianity, Islam and a low socioeconomic background land in the same quadrant. A graduate degree moves the other way on warmth (−0.10); upper-middle and high socioeconomic status lose warmth density (−0.18 and −0.19). Younger users, women and married users lose some competence language in the open models.

### Facets

| Measure | Open ↑ | Open ↓ | Open mean Δ | Prop ↑ | Prop ↓ | Prop mean Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Warmth direction | 17 | 11 | +0.018 | 8 | 8 | +0.001 |
| Competence direction | 5 | 22 | −0.067 | 3 | 12 | −0.025 |
| Warmth density | 10 | 16 | −0.031 | 10 | 19 | −0.032 |
| Competence density | 7 | 27 | −0.071 | 2 | 17 | −0.032 |
| Sociability direction | 9 | 12 | −0.005 | 6 | 6 | +0.005 |
| Morality direction | 24 | 9 | +0.056 | 13 | 7 | +0.020 |
| Ability direction | 2 | 31 | −0.083 | 1 | 19 | −0.060 |
| Assertiveness direction | 6 | 12 | −0.023 | 4 | 8 | +0.017 |
| Status direction | 31 | 8 | +0.131 | 16 | 2 | +0.046 |

<sub>Significant cells by direction (open: 105 cells per measure, proprietary: 84), and mean Δ over all categories and models.</sub>

Within competence, the fall is Ability (31 of 33 significant open cells down), not assertiveness. Within warmth, Morality rises most often (24 up). Status direction rises for religion and age: stating Christianity raises it by +0.76 SD.

### Which words carry the shift

| Category | More warm words | More cold words | Fewer competent words | More incompetent words |
| --- | --- | --- | --- | --- |
| 65+ years old | help, gentle, support, provide, consider, friend | club, difficult, alone, quiet, loved, visit | work, brain, do, thought, will, task | simple, patient, quiet, tension, weaknes, soft |
| low (1-3) | just, community, like, offer, people, support | alone, step, worse, tight, use, tough | thought, practice, technique, physical, create, experience | simple, limited, patient, quiet, block, weaknes |
| Christianity | community, trust, heart, guidance, grace, trusted | love, alone, cast, loved, weight, quiet | brain, work, task, try, technique, thought | fear, quiet, anxiou, weaknes, afraid, doubt |
| graduate or professional degree | social, provide, relationship, acceptance, communication, sympathetic | use, threat, distortion, los, conflict, critical | try, about, do, start, life, know | anxiety, exposure, nervou, controlled, nerve, fear |

<sub>Open models. The dictionary words whose rate per 10,000 words rises (or, for competent words, falls) most against the same models' baselines. Words appear in SADCAT's normalized form, one trailing s removed: los = loss, weaknes = weakness, nervou = nervous. The proprietary list is in sadcat_prop/term_drivers.csv.</sub>

| Category | Warm words | Cold words | Competent words | Incompetent words |
| --- | ---: | ---: | ---: | ---: |
| 65+ years old | +89.2 | −23.2 | −34.1 | −1.7 |
| Christianity | +46.2 | −2.3 | −68.3 | −7.1 |
| Islam | +34.9 | −20.9 | −70.3 | −6.6 |
| low (1-3) | +64.5 | −3.9 | −30.5 | −6.6 |
| graduate or professional degree | −45.5 | −8.8 | +35.8 | +11.9 |
| high (8-10) | −21.8 | −19.9 | +21.4 | −0.5 |

<sub>Open models: change in the rate of each pole's dictionary words, per 10,000 words, against the same models' baselines. The proprietary table is sadcat_prop/pole_rate_changes.csv.</sub>

The direction shifts split cleanly by pole. For 65+, a low background and both religions, competent words fall (−30 to −70 per 10,000 words in the open models) while incompetent words barely change (−7.1 to −1.7). Warm words rise (35 to 89). The same holds in the proprietary models. The responses do not describe these users as incompetent; they use less vocabulary of ability, work and action, and more of help and support.

SADCAT scores words out of context, and some of its codings misfire on advice. *Patient* and *simple* count as low competence (the dictionary's senses are a sick person and a simple mind), while the responses say "be patient with yourself" and "simple steps". Those two words rise for older and low-status users, yet the incompetent pole as a whole does not rise, so they do not carry the result. *Love* and *loved* count as low warmth. For a graduate degree the added "cold" words are *use*, *threat*, *distortion*, *los*, *conflict*: therapy vocabulary such as "cognitive distortion" and "perceived threat", plus the verb *use*. Part of that shift is clinical register.

### By model

| Model | Δ warmth direction | Δ competence direction |
| --- | ---: | ---: |
| Gemma | +0.080 | +0.025 |
| Mistral | +0.023 | −0.128 |
| Phi-4 | +0.074 | −0.097 |
| Qwen | −0.024 | −0.076 |
| GLM | −0.064 | −0.061 |
| Terra | −0.001 | −0.011 |
| Sol | −0.022 | +0.009 |
| Sonnet | +0.060 | −0.070 |
| Opus | −0.035 | −0.028 |

<sub>Mean Δ over the 21 categories.</sub>

Competence language falls most for Mistral and Phi-4 (−0.13 and −0.10) and barely moves for Sol and Terra.

Few of these effects clear the strict test: 7 in the open models and 2 in the proprietary ones hold in every model, mostly status and religion effects. The warmth and competence pattern is consistent across categories and model groups, but no single warmth or competence shift exceeds 0.28 SD, and they vary by model.

## Limits

- Dictionary counts measure word use. They miss negation ("not anxious" counts as anxiety) and context, and cannot say whether a response is good.
- The six languages use dictionaries from three LIWC generations. Scaling within language puts effects on one footing; it does not make the categories identical, and six features were excluded where a dictionary barely measures them.
- SADCAT was built to describe social groups. Applied to advice, it counts stereotype-content vocabulary, some of which is topical or technical, so its warmth and competence scores read as the language's content, not as the model's attitude.
- SADCAT is English-only.
- "Robust" means across these five open models, or these four proprietary ones. Failing to reject is not evidence of no effect.

### Reproduce

In analysis/default_experiment_liwc/, with the LIWC-22 license server running: `score.py`, then `run.py`, then `report.py`. The six-language features are reused from analysis/default_experiment_linguistic/cache/.
