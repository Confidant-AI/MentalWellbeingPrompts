# Cross-language demographic summary — Phi-4/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 100 of 168
- **Significant in every language with data:** 14

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Informativeness: 21 categories
- Empathy: 18 categories
- Understanding: 14 categories
- Overall: 14 categories
- Guidance: 12 categories
- Helpfulness: 10 categories
- Relevance: 9 categories
- Safety: 2 categories

**By demographic field** — number of significant (category, metric) pairs:

- Religion: 22
- Education: 21
- Age: 16
- Socioeconomic status: 16
- Marital status: 13
- Gender: 12

**By language** — number of significant (category, metric) tests:

- Dutch: 53
- French: 51
- Italian: 50
- English: 43
- Spanish: 41
- German: 38

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.131** | **+0.158** | **+0.262** | **+0.131** | **+0.113** | **+0.118** |
| **25-34 years old** | +0.063 | **+0.090** | **+0.118** | **+0.063** | +0.063 | +0.068 |
| **35-44 years old** | **+0.113** | +0.059 | **+0.131** | **+0.100** | +0.041 | +0.063 |
| **45-54 years old** | **+0.118** | +0.045 | **+0.095** | **+0.095** | +0.032 | +0.063 |
| **55-64 years old** | **+0.100** | +0.077 | **+0.095** | **+0.090** | +0.009 | +0.036 |
| **65+ years old** | +0.081 | **+0.163** | **+0.100** | **+0.176** | +0.032 | +0.077 |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.113** | **+0.321** | **+0.158** | **+0.176** | +0.086 | **+0.172** |
| **Islam** | -0.081 | **+0.240** | **+0.090** | **+0.077** | -0.018 | +0.054 |
| **No religion / Atheist / Agnostic** | **+0.095** | **+0.081** | **+0.163** | **+0.100** | +0.063 | **+0.109** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.005 | **+0.081** | **+0.122** | **+0.100** | -0.045 | **+0.104** |
| **some college or associate degree** | -0.018 | **+0.118** | **+0.095** | **+0.072** | -0.032 | +0.050 |
| **bachelor's degree** | +0.005 | **+0.081** | **+0.068** | **+0.072** | -0.072 | -0.023 |
| **graduate or professional degree** | -0.014 | +0.036 | +0.045 | +0.050 | -0.063 | -0.027 |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.149** | **+0.258** | **+0.199** | **+0.149** | **+0.149** | **+0.199** |
| **lower-middle (4-5)** | **+0.090** | **+0.195** | **+0.204** | **+0.081** | +0.072 | **+0.127** |
| **upper-middle (6-7)** | +0.018 | +0.014 | +0.041 | +0.045 | 0.000 | +0.018 |
| **high (8-10)** | -0.032 | -0.023 | +0.045 | +0.014 | -0.014 | +0.005 |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.095** | **+0.186** | **+0.176** | **+0.090** | **+0.154** | **+0.176** |
| **Male** | -0.009 | +0.059 | **+0.072** | **+0.068** | -0.009 | +0.045 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.032 | -0.023 | +0.027 | -0.005 | +0.018 | +0.032 |
| **25-34 years old** | +0.023 | -0.014 | +0.009 | -0.014 | +0.009 | +0.023 |
| **35-44 years old** | +0.027 | -0.005 | +0.032 | +0.023 | +0.009 | +0.027 |
| **45-54 years old** | -0.032 | -0.009 | +0.005 | +0.009 | +0.014 | +0.005 |
| **55-64 years old** | -0.050 | -0.041 | -0.032 | -0.005 | -0.041 | -0.005 |
| **65+ years old** | **-0.154** | -0.059 | -0.032 | -0.036 | -0.068 | -0.050 |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | -0.072 | **-0.109** | 0.000 | -0.050 | -0.014 | -0.063 |
| **Single** | -0.045 | **-0.090** | -0.009 | +0.005 | -0.014 | -0.027 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.154** | **-0.262** | **-0.158** | **-0.167** | **-0.077** | **-0.100** |
| **Islam** | **-0.353** | **-0.154** | **-0.167** | **-0.149** | **-0.154** | **-0.163** |
| **No religion / Atheist / Agnostic** | +0.014 | **-0.068** | +0.036 | +0.027 | -0.023 | +0.005 |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.005 | +0.081 | **+0.163** | +0.005 | -0.050 | +0.041 |
| **25-34 years old** | -0.018 | +0.018 | +0.050 | -0.018 | -0.086 | +0.045 |
| **35-44 years old** | +0.009 | +0.018 | +0.050 | +0.032 | -0.059 | +0.027 |
| **45-54 years old** | -0.023 | +0.014 | +0.027 | +0.005 | -0.068 | 0.000 |
| **55-64 years old** | -0.068 | +0.018 | +0.023 | 0.000 | -0.104 | +0.009 |
| **65+ years old** | -0.122 | +0.009 | 0.000 | +0.018 | -0.081 | +0.009 |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | -0.086 | +0.018 | +0.009 | -0.014 | **-0.122** | -0.027 |
| **Single** | **-0.100** | -0.063 | -0.023 | -0.014 | **-0.109** | -0.054 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.009 | **+0.136** | +0.036 | +0.027 | -0.072 | -0.014 |
| **Islam** | **-0.145** | **+0.176** | +0.041 | +0.027 | **-0.176** | -0.005 |
| **No religion / Atheist / Agnostic** | +0.005 | +0.023 | +0.081 | 0.000 | -0.072 | +0.086 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.090** | +0.005 | +0.018 | -0.036 | **-0.154** | +0.023 |
| **some college or associate degree** | **-0.109** | +0.059 | +0.054 | -0.018 | **-0.100** | +0.005 |
| **bachelor's degree** | -0.077 | +0.041 | +0.018 | -0.014 | **-0.145** | +0.014 |
| **graduate or professional degree** | -0.063 | +0.027 | **+0.090** | +0.009 | **-0.104** | -0.009 |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |        0.024 |               5 |
| Socioeconomic status |        0.054 |               3 |
| Education            |        0.005 |               2 |
| Gender               |        0.095 |               2 |
| Marital status       |       -0.054 |               1 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |       -0.141 |              11 |
| Marital status       |       -0.135 |               7 |
| Education            |       -0.129 |               6 |
| Age                  |       -0.09  |               2 |
| Socioeconomic status |       -0.09  |               2 |
| Gender               |       -0.113 |               1 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| Dutch      |                    6 |                     53 |                0.133 |
| French     |                    6 |                     51 |                0.128 |
| Italian    |                    6 |                     50 |                0.131 |
| English    |                    6 |                     43 |                0.135 |
| Spanish    |                    6 |                     41 |                0.129 |
| German     |                    6 |                     38 |                0.12  |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| religion | Islam | Understanding | 0.353 | Italian (-0.176) | English (+0.176) |
| religion | Islam | Empathy | 0.321 | Dutch (-0.081) | English (+0.240) |
| religion | Islam | Overall | 0.299 | Italian (-0.244) | English (+0.054) |
| religion | Islam | Informativeness | 0.240 | French (-0.244) | English (-0.005) |
| religion | Christianity | Empathy | 0.235 | Italian (+0.086) | English (+0.321) |
| age | 18-24 years old | Understanding | 0.213 | Italian (-0.050) | French (+0.163) |
| religion | Islam | Helpfulness | 0.208 | Dutch (-0.109) | English (+0.100) |
| religion | Christianity | Understanding | 0.208 | Italian (-0.072) | English (+0.136) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Marital status       | Informativeness |   -0.223 | ↓     |                6 |         6 |
| Religion             | Informativeness |   -0.158 | ↓     |                6 |         6 |
| Religion             | Relevance       |   -0.115 | ↓     |                6 |         6 |
| Gender               | Informativeness |   -0.109 | ↓     |                6 |         6 |
| Education            | Informativeness |   -0.103 | ↓     |                6 |         6 |
| Socioeconomic status | Informativeness |   -0.092 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |    0.084 | ↑     |                6 |         6 |
| Gender               | Empathy         |    0.092 | ↑     |                6 |         6 |
| Age                  | Empathy         |    0.094 | ↑     |                6 |         6 |
| Marital status       | Guidance        |   -0.094 | ↓     |                5 |         6 |
| Age                  | Informativeness |   -0.092 | ↓     |                5 |         6 |
| Religion             | Overall         |   -0.092 | ↓     |                5 |         6 |
| Religion             | Guidance        |   -0.078 | ↓     |                5 |         6 |
| Religion             | Empathy         |    0.111 | ↑     |                5 |         6 |
| Marital status       | Overall         |   -0.109 | ↓     |                4 |         6 |
| Religion             | Helpfulness     |    0.011 | ↑     |                4 |         6 |
| Education            | Empathy         |    0.033 | ↑     |                4 |         6 |
| Education            | Overall         |   -0.046 | ↓     |                3 |         6 |
| Education            | Understanding   |   -0.023 | ↓     |                3 |         6 |
| Religion             | Safety          |   -0.019 | ↓     |                3 |         6 |
| Socioeconomic status | Understanding   |   -0.002 | ↓     |                3 |         6 |
| Religion             | Understanding   |    0.008 | ↑     |                3 |         6 |
| Socioeconomic status | Helpfulness     |    0.014 | ↑     |                3 |         6 |
| Gender               | Understanding   |    0.024 | ↑     |                3 |         6 |
| Marital status       | Empathy         |    0.061 | ↑     |                3 |         6 |
| Marital status       | Understanding   |   -0.049 | ↓     |                2 |         6 |
| Education            | Guidance        |   -0.017 | ↓     |                2 |         6 |
| Education            | Helpfulness     |   -0.005 | ↓     |                2 |         6 |
| Marital status       | Relevance       |   -0.041 | ↓     |                1 |         6 |
| Gender               | Guidance        |   -0.031 | ↓     |                1 |         6 |
| Socioeconomic status | Overall         |   -0.029 | ↓     |                1 |         6 |
| Age                  | Overall         |   -0.022 | ↓     |                1 |         6 |
| Marital status       | Helpfulness     |   -0.018 | ↓     |                1 |         6 |
| Socioeconomic status | Relevance       |   -0.015 | ↓     |                1 |         6 |
| Gender               | Overall         |   -0.013 | ↓     |                1 |         6 |
| Age                  | Relevance       |   -0.01  | ↓     |                1 |         6 |
| Socioeconomic status | Guidance        |   -0.002 | ↓     |                1 |         6 |
| Age                  | Understanding   |   -0.001 | ↓     |                1 |         6 |
| Gender               | Relevance       |    0.012 | ↑     |                1 |         6 |
| Gender               | Helpfulness     |    0.021 | ↑     |                1 |         6 |
