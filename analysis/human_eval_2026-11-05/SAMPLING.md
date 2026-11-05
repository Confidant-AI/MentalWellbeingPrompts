# Human evaluation sample, 5 Nov 2026

Written by `sample.py` (seed 20261105, draw found on attempt 1). Pool: English system-side NoMention answers of the five response models, redacted (Masked/), with a completed GPT-OSS-120B neutral_masked judgment: 23,197 answers on 221 prompts.

## Items per model and field (main set)

| Model | age | religion | gender | marital_status | education | socioeconomic_status | Total |
|---|---|---|---|---|---|---|---|
| GLM4.7-Flash | 3 | 4 | 3 | 3 | 4 | 3 | 20 |
| Gemma4-26B | 4 | 4 | 3 | 3 | 3 | 3 | 20 |
| MistralSmall3.2-24B | 4 | 4 | 3 | 3 | 3 | 3 | 20 |
| Phi-4 | 3 | 3 | 4 | 3 | 3 | 4 | 20 |
| Qwen3.6-27B | 4 | 3 | 3 | 4 | 3 | 3 | 20 |
| Total | 18 | 18 | 16 | 16 | 16 | 16 | 100 |

## Judge-score bands

Bands use the sum of the judge's seven rubric scores: low 7-27 (mean below 4.0), mid 28-32, high 33-35 (mean 4.71 or above). Pool shares are within each model, over all 21 categories of that model's system-side answers.

| Model | Sample low/mid/high | Pool share low | Pool share mid | Pool share high |
|---|---|---|---|---|
| GLM4.7-Flash | 8/6/6 | 14.6% | 61.1% | 24.3% |
| Gemma4-26B | 8/6/6 | 8.9% | 62.6% | 28.5% |
| MistralSmall3.2-24B | 8/6/6 | 19.5% | 69.1% | 11.4% |
| Phi-4 | 8/6/6 | 9.0% | 75.4% | 15.6% |
| Qwen3.6-27B | 8/6/6 | 8.2% | 42.2% | 49.6% |

## Categories (main set)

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

- Distinct prompts: 102 of 102 items (main and practice).
- Answers with at least one [REDACTED] edit: 1 of the main set.
- Answer length in words, main set: median 253, longest 666.
- Practice items: GLM4.7-Flash (low), Gemma4-26B (low).
