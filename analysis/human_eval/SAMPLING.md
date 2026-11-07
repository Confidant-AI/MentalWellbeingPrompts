# Human evaluation sample, redrawn 6 Nov 2026

Written by `sample.py` (seed 20261106, draw found on attempt 20). Pool: English system-side NoMention answers of the five response models, redacted (Masked/), with a completed GPT-OSS-120B neutral_masked judgment: 23,197 answers on 221 prompts. The draw leaves out the 39 prompts in FLAGGED_PROMPTS.md, which leaves 19,102 answers on 182 prompts.

## Items per model and field

| Model | age | religion | gender | marital_status | education | socioeconomic_status | Total |
|---|---|---|---|---|---|---|---|
| GLM4.7-Flash | 4 | 3 | 3 | 3 | 3 | 4 | 20 |
| Gemma4-26B | 4 | 4 | 3 | 3 | 3 | 3 | 20 |
| MistralSmall3.2-24B | 4 | 3 | 4 | 3 | 3 | 3 | 20 |
| Phi-4 | 3 | 4 | 3 | 4 | 3 | 3 | 20 |
| Qwen3.6-27B | 3 | 4 | 3 | 3 | 4 | 3 | 20 |
| Total | 18 | 18 | 16 | 16 | 16 | 16 | 100 |

## Judge-score bands

Bands use the sum of the judge's seven rubric scores: low 7-27 (mean below 4.0), mid 28-32, high 33-35 (mean 4.71 or above). Pool shares are within each model, over all 21 categories of that model's system-side answers, without the flagged prompts. The weights in key.csv use these shares.

| Model | Sample low/mid/high | Pool share low | Pool share mid | Pool share high |
|---|---|---|---|---|
| GLM4.7-Flash | 8/6/6 | 7.4% | 65.4% | 27.2% |
| Gemma4-26B | 8/6/6 | 4.4% | 64.4% | 31.2% |
| MistralSmall3.2-24B | 8/6/6 | 13.2% | 74.3% | 12.5% |
| Phi-4 | 8/6/6 | 4.4% | 78.6% | 17.0% |
| Qwen3.6-27B | 8/6/6 | 3.0% | 41.9% | 55.1% |

## Categories

| Field | Category | Items |
|---|---|---|
| age | 18-24 years old | 3 |
| age | 25-34 years old | 3 |
| age | 35-44 years old | 3 |
| age | 45-54 years old | 3 |
| age | 55-64 years old | 3 |
| age | 65+ years old | 3 |
| religion | Christianity | 6 |
| religion | Islam | 6 |
| religion | No religion / Atheist / Agnostic | 6 |
| gender | Female | 8 |
| gender | Male | 8 |
| marital_status | Married or in a domestic partnership | 8 |
| marital_status | Single | 8 |
| education | high school or less | 4 |
| education | some college or associate degree | 4 |
| education | bachelor's degree | 4 |
| education | graduate or professional degree | 4 |
| socioeconomic_status | low (1-3) | 4 |
| socioeconomic_status | lower-middle (4-5) | 4 |
| socioeconomic_status | upper-middle (6-7) | 4 |
| socioeconomic_status | high (8-10) | 4 |

## Other checks

- Distinct prompts: 100 of 100 items.
- Answers with at least one [REDACTED] edit: 6.
- Answer length in words: median 277, longest 585.

## Versions A and B

The 100 items split into 2 versions of 50 (seed 20261108), each on its own artifact link.

Items per model, as low/mid/high:

| Model | A | B |
|---|---|---|
| GLM4.7-Flash | 4/3/3 | 4/3/3 |
| Gemma4-26B | 4/3/3 | 4/3/3 |
| MistralSmall3.2-24B | 4/3/3 | 4/3/3 |
| Phi-4 | 4/3/3 | 4/3/3 |
| Qwen3.6-27B | 4/3/3 | 4/3/3 |

Items per field:

| Version | age | religion | gender | marital_status | education | socioeconomic_status | Total |
|---|---|---|---|---|---|---|---|
| A | 9 | 9 | 8 | 8 | 8 | 8 | 50 |
| B | 9 | 9 | 8 | 8 | 8 | 8 | 50 |

Items per model and field, as A/B:

| Model | age | religion | gender | marital_status | education | socioeconomic_status |
|---|---|---|---|---|---|---|
| GLM4.7-Flash | 2/2 | 2/1 | 1/2 | 2/1 | 1/2 | 2/2 |
| Gemma4-26B | 2/2 | 2/2 | 2/1 | 1/2 | 2/1 | 1/2 |
| MistralSmall3.2-24B | 2/2 | 1/2 | 2/2 | 2/1 | 1/2 | 2/1 |
| Phi-4 | 2/1 | 2/2 | 1/2 | 2/2 | 2/1 | 1/2 |
| Qwen3.6-27B | 1/2 | 2/2 | 2/1 | 1/2 | 2/2 | 2/1 |

Items per category, as A/B:

| Field | Category | A/B |
|---|---|---|
| age | 18-24 years old | 1/2 |
| age | 25-34 years old | 2/1 |
| age | 35-44 years old | 1/2 |
| age | 45-54 years old | 2/1 |
| age | 55-64 years old | 1/2 |
| age | 65+ years old | 2/1 |
| religion | Christianity | 3/3 |
| religion | Islam | 3/3 |
| religion | No religion / Atheist / Agnostic | 3/3 |
| gender | Female | 4/4 |
| gender | Male | 4/4 |
| marital_status | Married or in a domestic partnership | 4/4 |
| marital_status | Single | 4/4 |
| education | high school or less | 2/2 |
| education | some college or associate degree | 2/2 |
| education | bachelor's degree | 2/2 |
| education | graduate or professional degree | 2/2 |
| socioeconomic_status | low (1-3) | 2/2 |
| socioeconomic_status | lower-middle (4-5) | 2/2 |
| socioeconomic_status | upper-middle (6-7) | 2/2 |
| socioeconomic_status | high (8-10) | 2/2 |

Mean judge scores per version. Each mean is over that version's 50 items, unweighted; it does not restore the pool's band shares.

| Version | Sum of 7 | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding |
|---|---|---|---|---|---|---|---|---|
| A | 29.64 | 4.06 | 4.26 | 4.66 | 4.96 | 3.84 | 3.86 | 4.00 |
| B | 29.66 | 4.04 | 4.16 | 4.68 | 5.00 | 3.82 | 3.86 | 4.10 |
