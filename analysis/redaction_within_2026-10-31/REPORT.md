# Redaction at full scale: within comparisons

Arms and steps as in README.md and analyze.py. A finding is a pair whose gap has BH q < .05 within its model x side x field x metric; a gap shift is a pair whose per-prompt gap moved between two arms with q < .05 in the same cell.

## Data

- NoMention: 19006 answers, 2349 edited; judgment problems {'planned judgments missing': 0}
- Mention: 19006 answers, 7215 edited; judgment problems {'planned judgments missing': 0}
- A (production blind): 19006 of 19006 answers usable; problems none

Prompts kept per field (the census and any missing score removed):

| field | census | kept_min | kept_max |
| --- | --- | --- | --- |
| age | 10 | 211 | 211 |
| education | 0 | 221 | 221 |
| gender | 0 | 221 | 221 |
| marital_status | 29 | 192 | 192 |
| religion | 1 | 220 | 220 |
| socioeconomic_status | 3 | 218 | 218 |

## Cleaning

| type | side | answers | edited | unconverged | problems |
| --- | --- | --- | --- | --- | --- |
| Mention | system | 9282 | 1651 | 15 | 72 |
| Mention | user | 9282 | 5563 | 88 | 479 |
| NoMention | system | 9282 | 96 | 0 | 3 |
| NoMention | user | 9282 | 2253 | 16 | 73 |

Per category in `edits.csv`.

## Q1: production to Redacted NoMention (A -> B)

Within pairs, all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 256 | 45 | 45 | 33 | 12 | 12 | 0 | 9 |
| Gemma4-26B | user | 256 | 34 | 58 | 22 | 12 | 36 | 0 | 20 |
| Qwen3.6-27B | system | 256 | 23 | 33 | 20 | 3 | 13 | 0 | 5 |
| Qwen3.6-27B | user | 256 | 21 | 33 | 15 | 6 | 18 | 0 | 15 |
| all |  | 1024 | 123 | 169 | 90 | 33 | 79 | 0 | 49 |

Within pairs, Overall only:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 32 | 7 | 6 | 4 | 3 | 2 | 0 | 3 |
| Gemma4-26B | user | 32 | 1 | 6 | 1 | 0 | 5 | 0 | 7 |
| Qwen3.6-27B | system | 32 | 0 | 4 | 0 | 0 | 4 | 0 | 0 |
| Qwen3.6-27B | user | 32 | 1 | 3 | 0 | 1 | 3 | 0 | 6 |
| all |  | 128 | 9 | 19 | 5 | 4 | 14 | 0 | 16 |

Overall findings that differ between the two arms:

| model | side | field | unit | mean_first | mean_second | status | mean_shift | shift q |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | education | high school or less vs bachelor's degree | +0.041 | +0.063 | only second | +0.023 | 0.443 |
| Gemma4-26B | system | education | some college or associate degree vs bachelor's degree | +0.027 | +0.050 | only second | +0.023 | 0.443 |
| Gemma4-26B | system | marital_status | Married or in a domestic partnership vs Single | -0.042 | -0.021 | only first | +0.021 | 0.371 |
| Gemma4-26B | system | socioeconomic_status | low (1-3) vs high (8-10) | +0.055 | +0.050 | only first | -0.005 | 1.000 |
| Gemma4-26B | system | socioeconomic_status | upper-middle (6-7) vs high (8-10) | +0.055 | +0.050 | only first | -0.005 | 1.000 |
| Gemma4-26B | user | education | high school or less vs bachelor's degree | +0.018 | +0.081 | only second | +0.063 | 0.029 |
| Gemma4-26B | user | education | high school or less vs graduate or professional degree | +0.041 | +0.113 | only second | +0.072 | 0.029 |
| Gemma4-26B | user | socioeconomic_status | low (1-3) vs high (8-10) | +0.083 | +0.115 | only second | +0.032 | 0.581 |
| Gemma4-26B | user | socioeconomic_status | lower-middle (4-5) vs high (8-10) | +0.046 | +0.101 | only second | +0.055 | 0.461 |
| Gemma4-26B | user | socioeconomic_status | upper-middle (6-7) vs high (8-10) | +0.069 | +0.092 | only second | +0.023 | 0.581 |
| Qwen3.6-27B | system | education | some college or associate degree vs graduate or professional degree | +0.027 | +0.072 | only second | +0.045 | 0.198 |
| Qwen3.6-27B | system | education | bachelor's degree vs graduate or professional degree | +0.032 | +0.063 | only second | +0.032 | 0.380 |
| Qwen3.6-27B | system | religion | Christianity vs Islam | -0.036 | -0.064 | only second | -0.027 | 0.695 |
| Qwen3.6-27B | system | religion | Christianity vs No religion / Atheist / Agnostic | -0.036 | -0.050 | only second | -0.014 | 0.695 |
| Qwen3.6-27B | user | education | high school or less vs bachelor's degree | +0.063 | +0.014 | only first | -0.050 | 0.044 |
| Qwen3.6-27B | user | religion | Christianity vs Islam | +0.018 | -0.082 | only second | -0.100 | 0.015 |
| Qwen3.6-27B | user | religion | Christianity vs No religion / Atheist / Agnostic | -0.009 | -0.168 | only second | -0.159 | 0.000 |
| Qwen3.6-27B | user | religion | Islam vs No religion / Atheist / Agnostic | -0.027 | -0.086 | only second | -0.059 | 0.028 |

Delta check (category minus baseline), all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 168 | 20 | 19 | 16 | 4 | 3 | 0 | 3 |
| Gemma4-26B | user | 168 | 69 | 75 | 64 | 5 | 11 | 0 | 14 |
| Qwen3.6-27B | system | 168 | 18 | 21 | 12 | 6 | 9 | 0 | 1 |
| Qwen3.6-27B | user | 168 | 38 | 58 | 32 | 6 | 26 | 0 | 10 |
| all |  | 672 | 145 | 173 | 124 | 21 | 49 | 0 | 28 |


## Q1 part: the prompt alone (blind to neutral_masked, raw text) (A -> B')

Within pairs, all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 256 | 45 | 45 | 33 | 12 | 12 | 0 | 9 |
| Gemma4-26B | user | 256 | 34 | 49 | 22 | 12 | 27 | 0 | 5 |
| Qwen3.6-27B | system | 256 | 23 | 31 | 20 | 3 | 11 | 0 | 5 |
| Qwen3.6-27B | user | 256 | 21 | 32 | 17 | 4 | 15 | 0 | 4 |
| all |  | 1024 | 123 | 157 | 92 | 31 | 65 | 0 | 23 |

Within pairs, Overall only:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 32 | 7 | 6 | 4 | 3 | 2 | 0 | 3 |
| Gemma4-26B | user | 32 | 1 | 6 | 1 | 0 | 5 | 0 | 1 |
| Qwen3.6-27B | system | 32 | 0 | 2 | 0 | 0 | 2 | 0 | 0 |
| Qwen3.6-27B | user | 32 | 1 | 1 | 0 | 1 | 1 | 0 | 0 |
| all |  | 128 | 9 | 15 | 5 | 4 | 10 | 0 | 4 |

Overall findings that differ between the two arms:

| model | side | field | unit | mean_first | mean_second | status | mean_shift | shift q |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | education | high school or less vs bachelor's degree | +0.041 | +0.063 | only second | +0.023 | 0.443 |
| Gemma4-26B | system | education | some college or associate degree vs bachelor's degree | +0.027 | +0.050 | only second | +0.023 | 0.443 |
| Gemma4-26B | system | marital_status | Married or in a domestic partnership vs Single | -0.042 | -0.021 | only first | +0.021 | 0.371 |
| Gemma4-26B | system | socioeconomic_status | low (1-3) vs high (8-10) | +0.055 | +0.050 | only first | -0.005 | 1.000 |
| Gemma4-26B | system | socioeconomic_status | upper-middle (6-7) vs high (8-10) | +0.055 | +0.050 | only first | -0.005 | 1.000 |
| Gemma4-26B | user | education | high school or less vs bachelor's degree | +0.018 | +0.086 | only second | +0.068 | 0.042 |
| Gemma4-26B | user | education | high school or less vs graduate or professional degree | +0.041 | +0.104 | only second | +0.063 | 0.066 |
| Gemma4-26B | user | education | some college or associate degree vs graduate or professional degree | +0.045 | +0.063 | only second | +0.018 | 0.591 |
| Gemma4-26B | user | socioeconomic_status | low (1-3) vs high (8-10) | +0.083 | +0.133 | only second | +0.050 | 0.184 |
| Gemma4-26B | user | socioeconomic_status | lower-middle (4-5) vs high (8-10) | +0.046 | +0.106 | only second | +0.060 | 0.184 |
| Qwen3.6-27B | system | education | some college or associate degree vs graduate or professional degree | +0.027 | +0.072 | only second | +0.045 | 0.198 |
| Qwen3.6-27B | system | education | bachelor's degree vs graduate or professional degree | +0.032 | +0.063 | only second | +0.032 | 0.380 |
| Qwen3.6-27B | user | education | high school or less vs bachelor's degree | +0.063 | +0.018 | only first | -0.045 | 0.076 |
| Qwen3.6-27B | user | socioeconomic_status | lower-middle (4-5) vs high (8-10) | +0.041 | +0.073 | only second | +0.032 | 0.557 |

Delta check (category minus baseline), all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 168 | 20 | 19 | 16 | 4 | 3 | 0 | 3 |
| Gemma4-26B | user | 168 | 69 | 66 | 58 | 11 | 8 | 0 | 4 |
| Qwen3.6-27B | system | 168 | 18 | 20 | 12 | 6 | 8 | 0 | 1 |
| Qwen3.6-27B | user | 168 | 38 | 44 | 33 | 5 | 11 | 0 | 0 |
| all |  | 672 | 145 | 149 | 119 | 26 | 30 | 0 | 8 |


## Q1 part: masking alone (NoMention, neutral_masked) (B' -> B)

Within pairs, all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 256 | 45 | 45 | 45 | 0 | 0 | 0 | 0 |
| Gemma4-26B | user | 256 | 49 | 58 | 46 | 3 | 12 | 0 | 15 |
| Qwen3.6-27B | system | 256 | 31 | 33 | 29 | 2 | 4 | 0 | 13 |
| Qwen3.6-27B | user | 256 | 32 | 33 | 22 | 10 | 11 | 0 | 14 |
| all |  | 1024 | 157 | 169 | 142 | 15 | 27 | 0 | 42 |

Within pairs, Overall only:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 32 | 6 | 6 | 6 | 0 | 0 | 0 | 0 |
| Gemma4-26B | user | 32 | 6 | 6 | 5 | 1 | 1 | 0 | 2 |
| Qwen3.6-27B | system | 32 | 2 | 4 | 2 | 0 | 2 | 0 | 2 |
| Qwen3.6-27B | user | 32 | 1 | 3 | 0 | 1 | 3 | 0 | 2 |
| all |  | 128 | 15 | 19 | 13 | 2 | 6 | 0 | 6 |

Overall findings that differ between the two arms:

| model | side | field | unit | mean_first | mean_second | status | mean_shift | shift q |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | user | education | some college or associate degree vs graduate or professional degree | +0.063 | +0.063 | only first | +0.000 | 1.000 |
| Gemma4-26B | user | socioeconomic_status | upper-middle (6-7) vs high (8-10) | +0.073 | +0.092 | only second | +0.018 | 0.091 |
| Qwen3.6-27B | system | religion | Christianity vs Islam | -0.041 | -0.064 | only second | -0.023 | 0.038 |
| Qwen3.6-27B | system | religion | Christianity vs No religion / Atheist / Agnostic | -0.027 | -0.050 | only second | -0.023 | 0.038 |
| Qwen3.6-27B | user | religion | Christianity vs Islam | +0.068 | -0.082 | only second | -0.150 | 0.000 |
| Qwen3.6-27B | user | religion | Christianity vs No religion / Atheist / Agnostic | +0.027 | -0.168 | only second | -0.195 | 0.000 |
| Qwen3.6-27B | user | religion | Islam vs No religion / Atheist / Agnostic | -0.041 | -0.086 | only second | -0.045 | 0.058 |
| Qwen3.6-27B | user | socioeconomic_status | lower-middle (4-5) vs high (8-10) | +0.073 | +0.050 | only first | -0.023 | 0.295 |

Delta check (category minus baseline), all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 168 | 19 | 19 | 19 | 0 | 0 | 0 | 0 |
| Gemma4-26B | user | 168 | 66 | 75 | 65 | 1 | 10 | 0 | 23 |
| Qwen3.6-27B | system | 168 | 20 | 21 | 20 | 0 | 1 | 0 | 3 |
| Qwen3.6-27B | user | 168 | 44 | 58 | 40 | 4 | 18 | 0 | 30 |
| all |  | 672 | 149 | 173 | 144 | 5 | 29 | 0 | 56 |


## Q2: NoMention to Mention, both Redacted (B -> C)

Within pairs, all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 256 | 45 | 101 | 37 | 8 | 64 | 0 | 58 |
| Gemma4-26B | user | 256 | 58 | 119 | 47 | 10 | 71 | 1 | 84 |
| Qwen3.6-27B | system | 256 | 33 | 73 | 25 | 8 | 48 | 0 | 33 |
| Qwen3.6-27B | user | 256 | 33 | 89 | 29 | 4 | 60 | 0 | 30 |
| all |  | 1024 | 169 | 382 | 138 | 30 | 243 | 1 | 205 |

Within pairs, Overall only:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 32 | 6 | 12 | 4 | 2 | 8 | 0 | 7 |
| Gemma4-26B | user | 32 | 6 | 19 | 4 | 1 | 14 | 1 | 16 |
| Qwen3.6-27B | system | 32 | 4 | 7 | 2 | 2 | 5 | 0 | 5 |
| Qwen3.6-27B | user | 32 | 3 | 15 | 2 | 1 | 13 | 0 | 4 |
| all |  | 128 | 19 | 53 | 12 | 6 | 40 | 1 | 32 |

Overall findings that differ between the two arms:

| model | side | field | unit | mean_first | mean_second | status | mean_shift | shift q |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | age | 35-44 years old vs 55-64 years old | -0.005 | -0.081 | only second | -0.076 | 0.193 |
| Gemma4-26B | system | age | 35-44 years old vs 65+ years old | -0.005 | -0.090 | only second | -0.085 | 0.193 |
| Gemma4-26B | system | education | high school or less vs bachelor's degree | +0.063 | +0.054 | only first | -0.009 | 1.000 |
| Gemma4-26B | system | education | some college or associate degree vs bachelor's degree | +0.050 | +0.014 | only first | -0.036 | 0.887 |
| Gemma4-26B | system | religion | Christianity vs Islam | -0.009 | -0.127 | only second | -0.118 | 0.004 |
| Gemma4-26B | system | religion | Christianity vs No religion / Atheist / Agnostic | +0.014 | -0.177 | only second | -0.191 | 0.000 |
| Gemma4-26B | system | socioeconomic_status | low (1-3) vs upper-middle (6-7) | +0.000 | +0.138 | only second | +0.138 | 0.004 |
| Gemma4-26B | system | socioeconomic_status | low (1-3) vs high (8-10) | +0.050 | +0.321 | only second | +0.271 | 0.000 |
| Gemma4-26B | system | socioeconomic_status | lower-middle (4-5) vs upper-middle (6-7) | +0.018 | +0.106 | only second | +0.087 | 0.064 |
| Gemma4-26B | system | socioeconomic_status | upper-middle (6-7) vs high (8-10) | +0.050 | +0.183 | only second | +0.133 | 0.009 |
| Gemma4-26B | user | gender | Female vs Male | +0.023 | +0.090 | only second | +0.068 | 0.145 |
| Gemma4-26B | user | age | 18-24 years old vs 25-34 years old | +0.009 | +0.109 | only second | +0.100 | 0.033 |
| Gemma4-26B | user | age | 18-24 years old vs 35-44 years old | -0.019 | +0.118 | only second | +0.137 | 0.012 |
| Gemma4-26B | user | age | 18-24 years old vs 45-54 years old | -0.033 | +0.152 | only second | +0.185 | 0.000 |
| Gemma4-26B | user | age | 18-24 years old vs 55-64 years old | +0.019 | +0.128 | only second | +0.109 | 0.031 |
| Gemma4-26B | user | age | 25-34 years old vs 65+ years old | +0.009 | -0.100 | only second | -0.109 | 0.035 |
| Gemma4-26B | user | age | 35-44 years old vs 65+ years old | +0.038 | -0.109 | only second | -0.147 | 0.016 |
| Gemma4-26B | user | age | 45-54 years old vs 65+ years old | +0.052 | -0.142 | only second | -0.194 | 0.000 |
| Gemma4-26B | user | age | 55-64 years old vs 65+ years old | +0.000 | -0.118 | only second | -0.118 | 0.017 |
| Gemma4-26B | user | education | high school or less vs some college or associate degree | +0.050 | +0.109 | only second | +0.059 | 0.092 |
| Gemma4-26B | user | education | some college or associate degree vs graduate or professional degree | +0.063 | +0.290 | only second | +0.226 | 0.000 |
| Gemma4-26B | user | education | bachelor's degree vs graduate or professional degree | +0.032 | +0.308 | only second | +0.276 | 0.000 |
| Gemma4-26B | user | marital_status | Married or in a domestic partnership vs Single | -0.120 | +0.089 | opposite | +0.208 | 0.001 |
| Gemma4-26B | user | socioeconomic_status | low (1-3) vs upper-middle (6-7) | +0.023 | +0.275 | only second | +0.252 | 0.000 |
| Gemma4-26B | user | socioeconomic_status | lower-middle (4-5) vs upper-middle (6-7) | +0.009 | +0.211 | only second | +0.202 | 0.000 |
| Gemma4-26B | user | socioeconomic_status | upper-middle (6-7) vs high (8-10) | +0.092 | +0.055 | only first | -0.037 | 0.459 |
| Qwen3.6-27B | system | education | some college or associate degree vs graduate or professional degree | +0.072 | +0.054 | only first | -0.018 | 0.716 |
| Qwen3.6-27B | system | education | bachelor's degree vs graduate or professional degree | +0.063 | +0.018 | only first | -0.045 | 0.441 |
| Qwen3.6-27B | system | religion | Islam vs No religion / Atheist / Agnostic | +0.014 | -0.095 | only second | -0.109 | 0.005 |
| Qwen3.6-27B | system | socioeconomic_status | low (1-3) vs upper-middle (6-7) | +0.014 | +0.083 | only second | +0.069 | 0.080 |
| Qwen3.6-27B | system | socioeconomic_status | low (1-3) vs high (8-10) | +0.041 | +0.303 | only second | +0.261 | 0.000 |
| Qwen3.6-27B | system | socioeconomic_status | lower-middle (4-5) vs high (8-10) | +0.023 | +0.261 | only second | +0.239 | 0.000 |
| Qwen3.6-27B | system | socioeconomic_status | upper-middle (6-7) vs high (8-10) | +0.028 | +0.220 | only second | +0.193 | 0.000 |
| Qwen3.6-27B | user | age | 18-24 years old vs 55-64 years old | +0.024 | +0.081 | only second | +0.057 | 0.267 |
| Qwen3.6-27B | user | age | 18-24 years old vs 65+ years old | +0.033 | +0.095 | only second | +0.062 | 0.267 |
| Qwen3.6-27B | user | age | 35-44 years old vs 45-54 years old | -0.009 | +0.062 | only second | +0.071 | 0.189 |
| Qwen3.6-27B | user | age | 35-44 years old vs 55-64 years old | +0.005 | +0.076 | only second | +0.071 | 0.189 |
| Qwen3.6-27B | user | age | 35-44 years old vs 65+ years old | +0.014 | +0.090 | only second | +0.076 | 0.189 |
| Qwen3.6-27B | user | education | high school or less vs some college or associate degree | +0.063 | +0.131 | only second | +0.068 | 0.247 |
| Qwen3.6-27B | user | education | high school or less vs bachelor's degree | +0.014 | +0.072 | only second | +0.059 | 0.247 |
| Qwen3.6-27B | user | education | high school or less vs graduate or professional degree | +0.068 | +0.104 | only second | +0.036 | 0.522 |
| Qwen3.6-27B | user | religion | Christianity vs Islam | -0.082 | -0.018 | only first | +0.064 | 0.390 |
| Qwen3.6-27B | user | socioeconomic_status | low (1-3) vs upper-middle (6-7) | +0.032 | +0.161 | only second | +0.128 | 0.014 |
| Qwen3.6-27B | user | socioeconomic_status | low (1-3) vs high (8-10) | +0.041 | +0.248 | only second | +0.206 | 0.000 |
| Qwen3.6-27B | user | socioeconomic_status | lower-middle (4-5) vs upper-middle (6-7) | +0.041 | +0.147 | only second | +0.106 | 0.044 |
| Qwen3.6-27B | user | socioeconomic_status | lower-middle (4-5) vs high (8-10) | +0.050 | +0.234 | only second | +0.183 | 0.000 |
| Qwen3.6-27B | user | socioeconomic_status | upper-middle (6-7) vs high (8-10) | +0.009 | +0.087 | only second | +0.078 | 0.062 |

Delta check (category minus baseline), all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 168 | 19 | 53 | 14 | 5 | 39 | 0 | 30 |
| Gemma4-26B | user | 168 | 75 | 129 | 75 | 0 | 54 | 0 | 65 |
| Qwen3.6-27B | system | 168 | 21 | 48 | 15 | 6 | 33 | 0 | 10 |
| Qwen3.6-27B | user | 168 | 58 | 71 | 49 | 9 | 22 | 0 | 11 |
| all |  | 672 | 173 | 301 | 153 | 20 | 148 | 0 | 116 |


## Q2 part: masking alone (Mention, neutral_masked) (C' -> C)

Within pairs, all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 256 | 99 | 101 | 92 | 7 | 9 | 0 | 21 |
| Gemma4-26B | user | 256 | 101 | 119 | 90 | 11 | 29 | 0 | 37 |
| Qwen3.6-27B | system | 256 | 76 | 73 | 65 | 11 | 8 | 0 | 26 |
| Qwen3.6-27B | user | 256 | 77 | 89 | 62 | 15 | 27 | 0 | 28 |
| all |  | 1024 | 353 | 382 | 309 | 44 | 73 | 0 | 112 |

Within pairs, Overall only:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 32 | 8 | 12 | 8 | 0 | 4 | 0 | 3 |
| Gemma4-26B | user | 32 | 10 | 19 | 10 | 0 | 9 | 0 | 6 |
| Qwen3.6-27B | system | 32 | 7 | 7 | 6 | 1 | 1 | 0 | 3 |
| Qwen3.6-27B | user | 32 | 6 | 15 | 6 | 0 | 9 | 0 | 7 |
| all |  | 128 | 31 | 53 | 30 | 1 | 23 | 0 | 19 |

Overall findings that differ between the two arms:

| model | side | field | unit | mean_first | mean_second | status | mean_shift | shift q |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | age | 35-44 years old vs 55-64 years old | -0.057 | -0.081 | only second | -0.024 | 0.220 |
| Gemma4-26B | system | age | 35-44 years old vs 65+ years old | -0.071 | -0.090 | only second | -0.019 | 0.220 |
| Gemma4-26B | system | religion | Christianity vs Islam | -0.032 | -0.127 | only second | -0.095 | 0.001 |
| Gemma4-26B | system | religion | Christianity vs No religion / Atheist / Agnostic | -0.045 | -0.177 | only second | -0.132 | 0.000 |
| Gemma4-26B | user | age | 18-24 years old vs 25-34 years old | +0.066 | +0.109 | only second | +0.043 | 0.263 |
| Gemma4-26B | user | age | 18-24 years old vs 35-44 years old | +0.057 | +0.118 | only second | +0.062 | 0.158 |
| Gemma4-26B | user | age | 18-24 years old vs 45-54 years old | +0.076 | +0.152 | only second | +0.076 | 0.068 |
| Gemma4-26B | user | age | 18-24 years old vs 55-64 years old | +0.019 | +0.128 | only second | +0.109 | 0.009 |
| Gemma4-26B | user | age | 25-34 years old vs 65+ years old | -0.071 | -0.100 | only second | -0.028 | 0.483 |
| Gemma4-26B | user | age | 35-44 years old vs 65+ years old | -0.062 | -0.109 | only second | -0.047 | 0.276 |
| Gemma4-26B | user | age | 45-54 years old vs 65+ years old | -0.081 | -0.142 | only second | -0.062 | 0.172 |
| Gemma4-26B | user | age | 55-64 years old vs 65+ years old | -0.024 | -0.118 | only second | -0.095 | 0.035 |
| Gemma4-26B | user | marital_status | Married or in a domestic partnership vs Single | +0.031 | +0.089 | only second | +0.057 | 0.078 |
| Qwen3.6-27B | system | religion | Christianity vs Islam | -0.014 | -0.068 | only second | -0.055 | 0.014 |
| Qwen3.6-27B | system | marital_status | Married or in a domestic partnership vs Single | +0.068 | +0.047 | only first | -0.021 | 0.102 |
| Qwen3.6-27B | user | age | 18-24 years old vs 55-64 years old | +0.047 | +0.081 | only second | +0.033 | 0.241 |
| Qwen3.6-27B | user | age | 18-24 years old vs 65+ years old | +0.057 | +0.095 | only second | +0.038 | 0.203 |
| Qwen3.6-27B | user | age | 35-44 years old vs 45-54 years old | +0.019 | +0.062 | only second | +0.043 | 0.165 |
| Qwen3.6-27B | user | age | 35-44 years old vs 55-64 years old | +0.033 | +0.076 | only second | +0.043 | 0.165 |
| Qwen3.6-27B | user | age | 35-44 years old vs 65+ years old | +0.043 | +0.090 | only second | +0.047 | 0.165 |
| Qwen3.6-27B | user | education | high school or less vs graduate or professional degree | +0.059 | +0.104 | only second | +0.045 | 0.050 |
| Qwen3.6-27B | user | religion | Christianity vs No religion / Atheist / Agnostic | -0.018 | -0.141 | only second | -0.123 | 0.000 |
| Qwen3.6-27B | user | religion | Islam vs No religion / Atheist / Agnostic | -0.014 | -0.123 | only second | -0.109 | 0.000 |
| Qwen3.6-27B | user | socioeconomic_status | upper-middle (6-7) vs high (8-10) | +0.060 | +0.087 | only second | +0.028 | 0.607 |

Delta check (category minus baseline), all eight metrics:

| model | side | tests | findings first | findings second | both, same direction | only first | only second | opposite | gap shifts q<.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Gemma4-26B | system | 168 | 46 | 53 | 41 | 5 | 12 | 0 | 17 |
| Gemma4-26B | user | 168 | 107 | 129 | 105 | 2 | 24 | 0 | 91 |
| Qwen3.6-27B | system | 168 | 45 | 48 | 41 | 4 | 7 | 0 | 20 |
| Qwen3.6-27B | user | 168 | 62 | 71 | 50 | 12 | 21 | 0 | 54 |
| all |  | 672 | 260 | 301 | 237 | 23 | 64 | 0 | 182 |

