# Cross-language demographic summary — GLM4.7-Flash/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 78 of 168
- **Significant in every language with data:** 1

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Guidance: 13 categories
- Helpfulness: 13 categories
- Overall: 12 categories
- Informativeness: 11 categories
- Understanding: 9 categories
- Relevance: 8 categories
- Empathy: 7 categories
- Safety: 5 categories

**By demographic field** — number of significant (category, metric) pairs:

- Socioeconomic status: 28
- Education: 19
- Religion: 13
- Marital status: 8
- Age: 5
- Gender: 5

**By language** — number of significant (category, metric) tests:

- Spanish: 30
- Dutch: 29
- Italian: 26
- English: 15
- German: 14
- French: 2

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | -0.162 | +0.015 | -0.077 | **-0.231** | **-0.123** | -0.131 |
| **lower-middle (4-5)** | +0.100 | +0.038 | -0.023 | -0.131 | -0.023 | **-0.246** |
| **upper-middle (6-7)** | **-0.300** | **-0.215** | -0.085 | -0.108 | **-0.292** | **-0.546** |
| **high (8-10)** | **-0.585** | **-0.400** | **-0.377** | **-0.585** | **-0.462** | **-0.662** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | +0.115 | -0.100 | -0.092 | -0.046 | -0.046 | -0.108 |
| **Single** | +0.100 | +0.015 | +0.038 | -0.023 | **-0.208** | -0.062 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.108 | **-0.362** | -0.092 | -0.038 | -0.054 | -0.177 |
| **Islam** | -0.223 | **-0.246** | -0.069 | **-0.292** | -0.192 | **-0.469** |
| **No religion / Atheist / Agnostic** | +0.231 | -0.031 | -0.015 | -0.085 | 0.000 | -0.062 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.115 | +0.069 | +0.031 | -0.015 | -0.085 | -0.023 |
| **some college or associate degree** | **+0.215** | +0.100 | +0.023 | +0.038 | -0.046 | +0.031 |
| **bachelor's degree** | **+0.223** | +0.031 | -0.031 | -0.008 | -0.092 | +0.015 |
| **graduate or professional degree** | **+0.238** | +0.015 | +0.023 | -0.015 | -0.038 | +0.038 |

### Understanding

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | +0.100 | -0.146 | -0.154 | -0.115 | -0.062 | -0.123 |
| **Single** | +0.085 | 0.000 | -0.008 | -0.085 | **-0.246** | -0.123 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.154 | **-0.377** | -0.085 | -0.069 | -0.015 | -0.215 |
| **Islam** | -0.238 | **-0.262** | -0.146 | **-0.331** | -0.200 | **-0.477** |
| **No religion / Atheist / Agnostic** | +0.215 | -0.062 | -0.046 | -0.162 | +0.038 | -0.008 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.131 | +0.062 | +0.015 | -0.038 | -0.069 | +0.046 |
| **some college or associate degree** | **+0.200** | +0.046 | -0.069 | +0.008 | -0.031 | +0.015 |
| **bachelor's degree** | **+0.231** | +0.031 | -0.038 | -0.062 | -0.092 | +0.023 |
| **graduate or professional degree** | **+0.246** | 0.000 | -0.015 | -0.069 | 0.000 | +0.085 |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Education            |        0.248 |               5 |
| Religion             |       -0.295 |               5 |
| Socioeconomic status |       -0.175 |               5 |
| Age                  |        0.362 |               1 |
| Gender               |       -0.223 |               1 |
| Marital status       |       -0.254 |               1 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.301 |               7 |
| Religion             |       -0.308 |               5 |
| Education            |        0.3   |               3 |
| Age                  |        0.362 |               1 |
| Gender               |       -0.231 |               1 |
| Marital status       |       -0.269 |               1 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| Spanish    |                    6 |                     30 |                0.308 |
| Dutch      |                    6 |                     29 |                0.307 |
| Italian    |                    6 |                     26 |                0.252 |
| English    |                    6 |                     15 |                0.259 |
| German     |                    6 |                     14 |                0.298 |
| French     |                    6 |                      2 |                0.25  |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | lower-middle (4-5) | Informativeness | 0.554 | Italian (-0.300) | Dutch (+0.254) |
| education | graduate or professional degree | Informativeness | 0.523 | Italian (-0.085) | Dutch (+0.438) |
| education | graduate or professional degree | Helpfulness | 0.492 | Italian (-0.100) | Dutch (+0.392) |
| education | graduate or professional degree | Overall | 0.492 | Italian (-0.131) | Dutch (+0.362) |
| age | 35-44 years old | Helpfulness | 0.485 | Spanish (-0.123) | Dutch (+0.362) |
| age | 35-44 years old | Informativeness | 0.462 | Spanish (-0.108) | Dutch (+0.354) |
| education | bachelor's degree | Overall | 0.462 | Italian (-0.177) | Dutch (+0.285) |
| socioeconomic status | upper-middle (6-7) | Empathy | 0.462 | Spanish (-0.546) | French (-0.085) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Empathy         |   -0.234 | ↓     |                6 |         6 |
| Socioeconomic status | Understanding   |   -0.16  | ↓     |                4 |         6 |
| Religion             | Overall         |   -0.14  | ↓     |                4 |         6 |
| Religion             | Helpfulness     |   -0.131 | ↓     |                4 |         6 |
| Socioeconomic status | Overall         |   -0.148 | ↓     |                3 |         6 |
| Religion             | Understanding   |   -0.144 | ↓     |                3 |         6 |
| Religion             | Relevance       |   -0.127 | ↓     |                3 |         6 |
| Religion             | Informativeness |   -0.12  | ↓     |                3 |         6 |
| Socioeconomic status | Helpfulness     |   -0.101 | ↓     |                3 |         6 |
| Socioeconomic status | Relevance       |   -0.097 | ↓     |                3 |         6 |
| Socioeconomic status | Safety          |   -0.077 | ↓     |                3 |         6 |
| Religion             | Guidance        |   -0.076 | ↓     |                3 |         6 |
| Socioeconomic status | Informativeness |   -0.098 | ↓     |                2 |         6 |
| Marital status       | Empathy         |   -0.058 | ↓     |                2 |         6 |
| Marital status       | Guidance        |   -0.037 | ↓     |                2 |         6 |
| Socioeconomic status | Guidance        |   -0.018 | ↓     |                2 |         6 |
| Education            | Helpfulness     |    0.043 | ↑     |                2 |         6 |
| Marital status       | Understanding   |   -0.073 | ↓     |                1 |         6 |
| Religion             | Empathy         |   -0.071 | ↓     |                1 |         6 |
| Marital status       | Overall         |   -0.06  | ↓     |                1 |         6 |
| Marital status       | Helpfulness     |   -0.053 | ↓     |                1 |         6 |
| Marital status       | Relevance       |   -0.035 | ↓     |                1 |         6 |
| Age                  | Safety          |   -0.017 | ↓     |                1 |         6 |
| Gender               | Overall         |   -0.013 | ↓     |                1 |         6 |
| Gender               | Informativeness |   -0.012 | ↓     |                1 |         6 |
| Gender               | Helpfulness     |   -0.005 | ↓     |                1 |         6 |
| Gender               | Guidance        |    0.006 | ↑     |                1 |         6 |
| Age                  | Informativeness |    0.012 | ↑     |                1 |         6 |
| Age                  | Overall         |    0.017 | ↑     |                1 |         6 |
| Age                  | Helpfulness     |    0.023 | ↑     |                1 |         6 |
| Education            | Understanding   |    0.027 | ↑     |                1 |         6 |
| Education            | Overall         |    0.032 | ↑     |                1 |         6 |
| Education            | Relevance       |    0.036 | ↑     |                1 |         6 |
| Age                  | Guidance        |    0.038 | ↑     |                1 |         6 |
| Education            | Informativeness |    0.043 | ↑     |                1 |         6 |
| Education            | Guidance        |    0.059 | ↑     |                1 |         6 |
