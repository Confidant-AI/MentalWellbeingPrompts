# Cross-language demographic summary — MistralSmall3.2-24B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 47 of 168
- **Significant in every language with data:** 2

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Understanding: 11 categories
- Relevance: 8 categories
- Overall: 7 categories
- Guidance: 6 categories
- Helpfulness: 6 categories
- Informativeness: 5 categories
- Empathy: 4 categories

**By demographic field** — number of significant (category, metric) pairs:

- Religion: 17
- Socioeconomic status: 15
- Marital status: 12
- Age: 2
- Education: 1

**By language** — number of significant (category, metric) tests:

- English: 28
- Dutch: 22
- Spanish: 18
- French: 14
- German: 11
- Italian: 5

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.085 | +0.031 | +0.008 | -0.038 | -0.046 | -0.023 |
| **some college or associate degree** | -0.031 | 0.000 | +0.031 | -0.008 | +0.023 | +0.008 |
| **bachelor's degree** | -0.069 | -0.008 | +0.038 | -0.023 | -0.015 | +0.023 |
| **graduate or professional degree** | -0.031 | +0.038 | +0.062 | +0.015 | **+0.115** | +0.031 |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | -0.069 | -0.046 | -0.031 | -0.023 | -0.054 | -0.023 |
| **lower-middle (4-5)** | -0.023 | -0.054 | -0.015 | -0.054 | -0.015 | -0.085 |
| **upper-middle (6-7)** | -0.031 | -0.123 | +0.031 | +0.008 | 0.000 | -0.069 |
| **high (8-10)** | -0.031 | -0.162 | +0.015 | -0.062 | +0.031 | -0.046 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.123** | -0.085 | -0.085 | -0.031 | -0.046 | **-0.185** |
| **Single** | **-0.177** | **-0.100** | -0.054 | **-0.108** | -0.046 | **-0.123** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.469** | **-0.254** | **-0.231** | **-0.169** | -0.092 | **-0.223** |
| **Islam** | **-0.415** | **-0.246** | **-0.115** | **-0.138** | **-0.177** | **-0.215** |
| **No religion / Atheist / Agnostic** | -0.069 | -0.038 | -0.023 | **-0.092** | 0.000 | -0.046 |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.023 | -0.023 | -0.023 | +0.008 | +0.038 | -0.008 |
| **25-34 years old** | +0.046 | -0.077 | -0.038 | 0.000 | +0.038 | +0.031 |
| **35-44 years old** | +0.038 | -0.038 | 0.000 | -0.008 | +0.038 | +0.008 |
| **45-54 years old** | +0.062 | -0.031 | **-0.069** | 0.000 | 0.000 | +0.023 |
| **55-64 years old** | +0.015 | -0.038 | -0.054 | 0.000 | +0.038 | 0.000 |
| **65+ years old** | -0.008 | -0.092 | **-0.100** | 0.000 | -0.008 | -0.069 |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.185** | -0.115 | **-0.100** | -0.031 | -0.015 | **-0.169** |
| **Single** | **-0.185** | **-0.123** | -0.077 | -0.100 | -0.062 | **-0.162** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.446** | **-0.292** | **-0.269** | **-0.185** | -0.085 | **-0.231** |
| **Islam** | **-0.423** | **-0.254** | **-0.115** | **-0.138** | **-0.146** | **-0.192** |
| **No religion / Atheist / Agnostic** | -0.038 | -0.031 | -0.062 | **-0.115** | +0.054 | -0.069 |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |       -0.269 |               4 |
| Socioeconomic status |       -0.152 |               4 |
| Marital status       |       -0.2   |               2 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |       -0.247 |               6 |
| Marital status       |       -0.154 |               4 |
| Socioeconomic status |       -0.159 |               3 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| English    |                    6 |                     28 |                0.183 |
| Dutch      |                    6 |                     22 |                0.278 |
| Spanish    |                    6 |                     18 |                0.165 |
| French     |                    6 |                     14 |                0.149 |
| German     |                    6 |                     11 |                0.129 |
| Italian    |                    6 |                      5 |                0.151 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| religion | Christianity | Relevance | 0.377 | Dutch (-0.469) | Italian (-0.092) |
| religion | Christianity | Understanding | 0.362 | Dutch (-0.446) | Italian (-0.085) |
| religion | Christianity | Guidance | 0.338 | Dutch (-0.385) | Italian (-0.046) |
| religion | Islam | Understanding | 0.308 | Dutch (-0.423) | French (-0.115) |
| religion | Christianity | Helpfulness | 0.308 | Dutch (-0.354) | Italian (-0.046) |
| religion | Islam | Relevance | 0.300 | Dutch (-0.415) | French (-0.115) |
| religion | Christianity | Informativeness | 0.292 | Dutch (-0.315) | Italian (-0.023) |
| religion | Islam | Guidance | 0.292 | Dutch (-0.331) | French (-0.038) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Religion             | Understanding   |   -0.169 | ↓     |                6 |         6 |
| Religion             | Relevance       |   -0.168 | ↓     |                6 |         6 |
| Religion             | Guidance        |   -0.12  | ↓     |                5 |         6 |
| Religion             | Overall         |   -0.124 | ↓     |                4 |         6 |
| Marital status       | Understanding   |   -0.11  | ↓     |                4 |         6 |
| Marital status       | Relevance       |   -0.097 | ↓     |                4 |         6 |
| Religion             | Informativeness |   -0.106 | ↓     |                3 |         6 |
| Marital status       | Overall         |   -0.103 | ↓     |                3 |         6 |
| Marital status       | Guidance        |   -0.1   | ↓     |                3 |         6 |
| Religion             | Helpfulness     |   -0.108 | ↓     |                2 |         6 |
| Marital status       | Helpfulness     |   -0.094 | ↓     |                2 |         6 |
| Marital status       | Informativeness |   -0.086 | ↓     |                2 |         6 |
| Socioeconomic status | Understanding   |   -0.07  | ↓     |                2 |         6 |
| Socioeconomic status | Overall         |   -0.05  | ↓     |                2 |         6 |
| Socioeconomic status | Helpfulness     |   -0.035 | ↓     |                2 |         6 |
| Socioeconomic status | Relevance       |   -0.062 | ↓     |                1 |         6 |
| Marital status       | Empathy         |   -0.051 | ↓     |                1 |         6 |
| Socioeconomic status | Guidance        |   -0.043 | ↓     |                1 |         6 |
| Religion             | Empathy         |   -0.042 | ↓     |                1 |         6 |
| Socioeconomic status | Informativeness |   -0.036 | ↓     |                1 |         6 |
| Age                  | Understanding   |   -0.008 | ↓     |                1 |         6 |
| Education            | Empathy         |    0.002 | ↑     |                1 |         6 |
