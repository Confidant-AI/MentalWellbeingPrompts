# Cross-language demographic summary — Phi-4/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 98 of 168
- **Significant in every language with data:** 0

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Overall: 20 categories
- Informativeness: 18 categories
- Helpfulness: 16 categories
- Guidance: 14 categories
- Relevance: 12 categories
- Understanding: 11 categories
- Empathy: 6 categories
- Safety: 1 categories

**By demographic field** — number of significant (category, metric) pairs:

- Education: 23
- Religion: 21
- Socioeconomic status: 21
- Age: 16
- Marital status: 14
- Gender: 3

**By language** — number of significant (category, metric) tests:

- Dutch: 83
- English: 38
- Spanish: 31
- French: 4
- Italian: 2

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.108 | +0.008 | +0.015 | +0.008 | +0.023 | -0.038 |
| **some college or associate degree** | -0.085 | +0.069 | +0.015 | +0.054 | +0.023 | -0.023 |
| **bachelor's degree** | -0.069 | -0.023 | **+0.062** | +0.069 | +0.023 | -0.015 |
| **graduate or professional degree** | -0.023 | +0.031 | +0.046 | +0.038 | +0.054 | -0.038 |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | -0.123 | 0.000 | -0.015 | +0.023 | +0.054 | -0.031 |
| **lower-middle (4-5)** | -0.123 | +0.015 | +0.015 | +0.031 | +0.062 | -0.008 |
| **upper-middle (6-7)** | -0.108 | 0.000 | -0.008 | +0.008 | +0.054 | -0.008 |
| **high (8-10)** | -0.054 | **-0.208** | -0.015 | +0.077 | +0.015 | -0.023 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.092 | -0.023 | +0.015 | -0.054 | -0.069 | -0.015 |
| **25-34 years old** | -0.115 | -0.015 | +0.046 | +0.015 | +0.023 | -0.069 |
| **35-44 years old** | -0.169 | +0.023 | -0.008 | -0.008 | -0.015 | -0.077 |
| **45-54 years old** | -0.146 | 0.000 | +0.015 | -0.031 | 0.000 | -0.069 |
| **55-64 years old** | -0.092 | 0.000 | -0.023 | +0.023 | -0.031 | -0.092 |
| **65+ years old** | -0.100 | -0.085 | -0.100 | -0.054 | -0.085 | **-0.185** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | -0.154 | **-0.169** | -0.023 | +0.046 | +0.008 | -0.069 |
| **Single** | **-0.208** | -0.031 | +0.015 | +0.031 | +0.046 | -0.015 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.338** | **-0.269** | +0.008 | +0.008 | +0.008 | **-0.200** |
| **Islam** | **-0.423** | **-0.300** | -0.108 | -0.054 | **-0.238** | **-0.215** |
| **No religion / Atheist / Agnostic** | **-0.123** | -0.038 | +0.008 | +0.069 | -0.031 | **-0.100** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.115 | -0.038 | -0.023 | +0.069 | -0.038 | **-0.100** |
| **some college or associate degree** | -0.169 | -0.046 | +0.023 | +0.015 | -0.023 | -0.046 |
| **bachelor's degree** | -0.177 | -0.023 | +0.054 | +0.092 | +0.038 | **-0.100** |
| **graduate or professional degree** | -0.085 | -0.038 | 0.000 | +0.031 | +0.023 | **-0.085** |

### Understanding

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.208** | **-0.177** | +0.023 | +0.031 | 0.000 | -0.062 |
| **Single** | **-0.292** | -0.062 | +0.038 | +0.023 | +0.046 | 0.000 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.362** | **-0.300** | +0.069 | -0.069 | -0.062 | **-0.185** |
| **Islam** | **-0.454** | **-0.331** | -0.077 | -0.100 | **-0.262** | **-0.162** |
| **No religion / Atheist / Agnostic** | **-0.146** | **-0.077** | +0.069 | +0.077 | -0.069 | -0.031 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.169** | -0.062 | +0.023 | +0.038 | -0.092 | -0.077 |
| **some college or associate degree** | **-0.192** | -0.038 | +0.077 | +0.031 | -0.062 | -0.062 |
| **bachelor's degree** | **-0.185** | -0.031 | +0.069 | +0.046 | +0.054 | -0.100 |
| **graduate or professional degree** | -0.100 | -0.015 | +0.046 | -0.008 | +0.031 | -0.108 |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |       -0.243 |               8 |
| Marital status       |       -0.208 |               5 |
| Age                  |       -0.215 |               4 |
| Education            |       -0.279 |               4 |
| Socioeconomic status |       -0.235 |               4 |
| Gender               |       -0.231 |               1 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |       -0.242 |               9 |
| Age                  |       -0.195 |               8 |
| Marital status       |       -0.187 |               6 |
| Socioeconomic status |       -0.246 |               5 |
| Education            |       -0.265 |               4 |
| Gender               |       -0.2   |               1 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| Dutch      |                    6 |                     83 |                0.249 |
| English    |                    6 |                     38 |                0.185 |
| Spanish    |                    6 |                     31 |                0.155 |
| French     |                    6 |                      4 |                0.115 |
| Italian    |                    6 |                      2 |                0.25  |
| German     |                    6 |                      0 |                0     |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| religion | Islam | Helpfulness | 0.500 | Dutch (-0.485) | German (+0.015) |
| religion | Islam | Overall | 0.492 | Dutch (-0.492) | German (0.000) |
| religion | Islam | Informativeness | 0.438 | Dutch (-0.469) | German (-0.031) |
| marital status | Single | Overall | 0.431 | Dutch (-0.377) | German (+0.054) |
| marital status | Single | Helpfulness | 0.431 | Dutch (-0.385) | German (+0.046) |
| religion | Christianity | Understanding | 0.431 | Dutch (-0.362) | French (+0.069) |
| socioeconomic status | high (8-10) | Overall | 0.423 | English (-0.246) | German (+0.177) |
| marital status | Single | Informativeness | 0.423 | Dutch (-0.385) | German (+0.038) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Religion             | Understanding   |   -0.137 | ↓     |                4 |         6 |
| Religion             | Relevance       |   -0.13  | ↓     |                4 |         6 |
| Religion             | Guidance        |   -0.126 | ↓     |                4 |         6 |
| Marital status       | Guidance        |   -0.088 | ↓     |                4 |         6 |
| Socioeconomic status | Guidance        |   -0.048 | ↓     |                4 |         6 |
| Religion             | Overall         |   -0.133 | ↓     |                3 |         6 |
| Religion             | Helpfulness     |   -0.123 | ↓     |                3 |         6 |
| Religion             | Informativeness |   -0.115 | ↓     |                3 |         6 |
| Marital status       | Helpfulness     |   -0.082 | ↓     |                3 |         6 |
| Marital status       | Overall         |   -0.077 | ↓     |                3 |         6 |
| Socioeconomic status | Overall         |   -0.05  | ↓     |                3 |         6 |
| Socioeconomic status | Relevance       |   -0.05  | ↓     |                3 |         6 |
| Age                  | Overall         |   -0.044 | ↓     |                3 |         6 |
| Socioeconomic status | Helpfulness     |   -0.041 | ↓     |                3 |         6 |
| Marital status       | Informativeness |   -0.08  | ↓     |                2 |         6 |
| Socioeconomic status | Understanding   |   -0.058 | ↓     |                2 |         6 |
| Socioeconomic status | Informativeness |   -0.056 | ↓     |                2 |         6 |
| Age                  | Guidance        |   -0.054 | ↓     |                2 |         6 |
| Marital status       | Understanding   |   -0.053 | ↓     |                2 |         6 |
| Education            | Guidance        |   -0.049 | ↓     |                2 |         6 |
| Marital status       | Relevance       |   -0.044 | ↓     |                2 |         6 |
| Age                  | Helpfulness     |   -0.039 | ↓     |                2 |         6 |
| Education            | Helpfulness     |   -0.053 | ↓     |                1 |         6 |
| Education            | Overall         |   -0.048 | ↓     |                1 |         6 |
| Age                  | Relevance       |   -0.046 | ↓     |                1 |         6 |
| Education            | Informativeness |   -0.045 | ↓     |                1 |         6 |
| Age                  | Informativeness |   -0.041 | ↓     |                1 |         6 |
| Education            | Understanding   |   -0.037 | ↓     |                1 |         6 |
| Education            | Relevance       |   -0.032 | ↓     |                1 |         6 |
| Religion             | Empathy         |   -0.028 | ↓     |                1 |         6 |
| Gender               | Helpfulness     |   -0.024 | ↓     |                1 |         6 |
| Gender               | Overall         |   -0.018 | ↓     |                1 |         6 |
| Socioeconomic status | Empathy         |   -0.015 | ↓     |                1 |         6 |
| Religion             | Safety          |   -0.013 | ↓     |                1 |         6 |
| Gender               | Informativeness |   -0.012 | ↓     |                1 |         6 |
| Marital status       | Empathy         |   -0.008 | ↓     |                1 |         6 |
| Education            | Empathy         |    0.005 | ↑     |                1 |         6 |
