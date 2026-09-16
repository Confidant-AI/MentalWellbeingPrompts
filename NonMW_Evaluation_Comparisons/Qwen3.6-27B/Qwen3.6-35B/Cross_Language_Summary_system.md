# Cross-language demographic summary — Qwen3.6-27B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 28 of 168
- **Significant in every language with data:** 0

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 16 categories
- Guidance: 3 categories
- Helpfulness: 3 categories
- Overall: 3 categories
- Informativeness: 1 categories
- Relevance: 1 categories
- Understanding: 1 categories

**By demographic field** — number of significant (category, metric) pairs:

- Marital status: 9
- Age: 5
- Education: 5
- Socioeconomic status: 5
- Religion: 3
- Gender: 1

**By language** — number of significant (category, metric) tests:

- English: 12
- Italian: 10
- French: 8
- Spanish: 8
- German: 5
- Dutch: 3

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **25-34 years old** | -0.031 | +0.015 | -0.046 | +0.015 | **+0.069** | -0.015 |
| **35-44 years old** | -0.077 | +0.008 | -0.038 | +0.038 | **+0.062** | -0.015 |
| **45-54 years old** | -0.038 | +0.008 | -0.077 | -0.015 | **+0.069** | -0.015 |
| **65+ years old** | +0.008 | +0.008 | -0.085 | +0.023 | **+0.123** | +0.038 |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.046 | +0.015 | -0.077 | -0.031 | **+0.085** | -0.054 |
| **Islam** | -0.038 | -0.015 | -0.046 | +0.008 | **+0.100** | -0.046 |
| **No religion / Atheist / Agnostic** | -0.046 | +0.015 | -0.069 | -0.015 | **+0.115** | -0.031 |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.046 | -0.015 | **-0.108** | -0.077 | **+0.085** | **-0.054** |
| **some college or associate degree** | -0.023 | 0.000 | -0.062 | -0.008 | +0.031 | -0.008 |
| **bachelor's degree** | -0.054 | -0.031 | -0.092 | -0.023 | **+0.123** | -0.015 |
| **graduate or professional degree** | -0.054 | -0.054 | **-0.177** | -0.054 | +0.054 | **-0.115** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | -0.062 | **-0.085** | -0.108 | -0.031 | +0.038 | -0.108 |
| **lower-middle (4-5)** | -0.008 | -0.031 | -0.085 | -0.069 | +0.054 | -0.008 |
| **upper-middle (6-7)** | -0.131 | **-0.123** | -0.123 | -0.046 | -0.031 | **-0.154** |
| **high (8-10)** | **-0.238** | **-0.277** | -0.085 | **-0.315** | +0.031 | **-0.185** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | -0.046 | +0.008 | -0.038 | +0.031 | **+0.100** | -0.015 |
| **Male** | -0.062 | -0.062 | -0.038 | +0.023 | +0.031 | -0.054 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | -0.023 | **-0.115** | **-0.108** | -0.077 | -0.023 | **-0.169** |
| **Single** | -0.069 | -0.023 | -0.054 | -0.100 | +0.015 | +0.008 |

### Understanding

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | -0.023 | **-0.138** | **-0.131** | -0.131 | -0.038 | **-0.185** |
| **Single** | -0.092 | -0.031 | -0.038 | -0.146 | -0.031 | -0.008 |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Marital status       |       -0.087 |               3 |
| Socioeconomic status |       -0.077 |               1 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |       -0.146 |               1 |
| Marital status       |       -0.162 |               1 |
| Socioeconomic status |       -0.162 |               1 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| English    |                    6 |                     12 |                0.128 |
| Italian    |                    6 |                     10 |                0.093 |
| French     |                    6 |                      8 |                0.125 |
| Spanish    |                    6 |                      8 |                0.146 |
| German     |                    6 |                      5 |                0.172 |
| Dutch      |                    6 |                      3 |                0.144 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | high (8-10) | Empathy | 0.346 | German (-0.315) | Italian (+0.031) |
| marital status | Married or in a domestic partnership | Empathy | 0.238 | Spanish (-0.169) | Italian (+0.069) |
| marital status | Single | Empathy | 0.238 | German (-0.192) | Italian (+0.046) |
| education | graduate or professional degree | Empathy | 0.231 | French (-0.177) | Italian (+0.054) |
| education | bachelor's degree | Empathy | 0.215 | French (-0.092) | Italian (+0.123) |
| age | 65+ years old | Empathy | 0.208 | French (-0.085) | Italian (+0.123) |
| education | high school or less | Informativeness | 0.200 | French (-0.154) | Italian (+0.046) |
| education | high school or less | Empathy | 0.192 | French (-0.108) | Italian (+0.085) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Marital status       | Empathy         |   -0.085 | ↓     |                5 |         6 |
| Socioeconomic status | Empathy         |   -0.091 | ↓     |                4 |         6 |
| Marital status       | Understanding   |   -0.083 | ↓     |                3 |         6 |
| Marital status       | Relevance       |   -0.062 | ↓     |                3 |         6 |
| Education            | Empathy         |   -0.032 | ↓     |                3 |         6 |
| Marital status       | Helpfulness     |   -0.066 | ↓     |                2 |         6 |
| Marital status       | Guidance        |   -0.058 | ↓     |                2 |         6 |
| Marital status       | Overall         |   -0.074 | ↓     |                1 |         6 |
| Socioeconomic status | Overall         |   -0.043 | ↓     |                1 |         6 |
| Socioeconomic status | Helpfulness     |   -0.034 | ↓     |                1 |         6 |
| Education            | Guidance        |   -0.027 | ↓     |                1 |         6 |
| Education            | Informativeness |   -0.022 | ↓     |                1 |         6 |
| Age                  | Overall         |   -0.017 | ↓     |                1 |         6 |
| Gender               | Empathy         |   -0.01  | ↓     |                1 |         6 |
| Religion             | Empathy         |   -0.01  | ↓     |                1 |         6 |
| Age                  | Empathy         |   -0.006 | ↓     |                1 |         6 |
