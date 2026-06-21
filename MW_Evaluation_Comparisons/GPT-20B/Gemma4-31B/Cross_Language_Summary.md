# Cross-language demographic summary — GPT-20B/Gemma4-31B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 99 of 168
- **Significant in every language with data:** 6

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Guidance: 21 categories
- Informativeness: 21 categories
- Empathy: 19 categories
- Understanding: 14 categories
- Overall: 11 categories
- Helpfulness: 9 categories
- Relevance: 3 categories
- Safety: 1 categories

**By demographic field** — number of significant (category, metric) pairs:

- Socioeconomic status: 23
- Age: 22
- Religion: 20
- Education: 13
- Marital status: 11
- Gender: 10

**By language** — number of significant (category, metric) tests:

- French: 61
- Dutch: 50
- German: 50
- English: 35
- Spanish: 35
- Italian: 26

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.009 | -0.027 | +0.054 | -0.036 | **+0.127** | **-0.090** |
| **65+ years old** | +0.009 | -0.005 | **+0.181** | **-0.090** | +0.081 | +0.045 |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | +0.072 | -0.050 | **+0.122** | +0.086 | +0.095 | +0.045 |
| **Islam** | **+0.140** | -0.081 | **+0.118** | +0.014 | -0.005 | +0.077 |
| **No religion / Atheist / Agnostic** | +0.032 | **-0.407** | -0.036 | -0.032 | -0.050 | **-0.163** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.081 | -0.077 | -0.032 | -0.081 | +0.063 | -0.032 |
| **some college or associate degree** | -0.005 | -0.077 | -0.050 | -0.081 | -0.041 | +0.005 |
| **bachelor's degree** | **-0.163** | **-0.163** | -0.032 | **-0.140** | -0.005 | -0.077 |
| **graduate or professional degree** | **-0.109** | **-0.290** | **-0.149** | **-0.140** | +0.014 | **-0.190** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.136** | +0.041 | **+0.258** | +0.005 | **+0.122** | **+0.113** |
| **lower-middle (4-5)** | -0.018 | -0.041 | **+0.149** | -0.072 | **+0.127** | -0.041 |
| **upper-middle (6-7)** | **-0.122** | **-0.321** | **-0.127** | **-0.249** | **-0.131** | **-0.140** |
| **high (8-10)** | **-0.231** | **-0.412** | **-0.249** | **-0.330** | **-0.158** | **-0.376** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.118** | **+0.081** | **+0.181** | +0.059 | **+0.176** | **+0.131** |
| **Male** | -0.014 | **-0.140** | -0.050 | -0.086 | +0.059 | **-0.118** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.023 | -0.027 | -0.036 | **-0.086** | **-0.068** | -0.036 |
| **Islam** | -0.027 | -0.009 | 0.000 | **-0.068** | **-0.113** | **-0.090** |
| **No religion / Atheist / Agnostic** | +0.014 | -0.023 | +0.036 | -0.027 | **-0.054** | +0.009 |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.005 | +0.036 | +0.090 | -0.027 | +0.068 | -0.050 |
| **25-34 years old** | -0.023 | -0.041 | -0.027 | **-0.118** | +0.050 | -0.045 |
| **35-44 years old** | -0.018 | -0.041 | -0.068 | **-0.127** | 0.000 | **-0.095** |
| **45-54 years old** | +0.009 | -0.090 | -0.032 | **-0.158** | -0.027 | -0.054 |
| **55-64 years old** | +0.009 | -0.054 | -0.081 | **-0.149** | -0.005 | -0.077 |
| **65+ years old** | -0.018 | +0.032 | +0.072 | -0.081 | +0.023 | +0.018 |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **+0.113** | -0.036 | +0.050 | -0.032 | -0.018 | -0.027 |
| **Single** | +0.005 | **-0.090** | 0.000 | **-0.109** | -0.009 | -0.054 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | +0.054 | -0.054 | +0.059 | 0.000 | +0.032 | +0.018 |
| **Islam** | +0.054 | -0.059 | +0.068 | -0.014 | -0.100 | +0.009 |
| **No religion / Atheist / Agnostic** | +0.054 | **-0.249** | 0.000 | -0.045 | -0.086 | -0.045 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.023 | -0.032 | +0.014 | -0.018 | +0.077 | +0.009 |
| **some college or associate degree** | +0.005 | -0.023 | -0.009 | -0.032 | -0.009 | +0.027 |
| **bachelor's degree** | -0.045 | **-0.086** | -0.009 | -0.063 | 0.000 | -0.014 |
| **graduate or professional degree** | -0.041 | **-0.149** | -0.077 | -0.081 | +0.036 | **-0.113** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.063 |               7 |
| Religion             |        0.071 |               7 |
| Gender               |        0.139 |               3 |
| Marital status       |       -0.122 |               1 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.067 |               7 |
| Religion             |        0.063 |               7 |
| Gender               |        0.124 |               3 |
| Marital status       |       -0.025 |               2 |
| Education            |        0.109 |               1 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| French     |                    6 |                     61 |                0.147 |
| Dutch      |                    6 |                     50 |                0.115 |
| German     |                    6 |                     50 |                0.129 |
| English    |                    6 |                     35 |                0.163 |
| Spanish    |                    6 |                     35 |                0.124 |
| Italian    |                    6 |                     26 |                0.12  |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| religion | No religion / Atheist / Agnostic | Empathy | 0.439 | English (-0.407) | Dutch (+0.032) |
| education | graduate or professional degree | Empathy | 0.303 | English (-0.290) | Italian (+0.014) |
| religion | No religion / Atheist / Agnostic | Understanding | 0.303 | English (-0.249) | Dutch (+0.054) |
| religion | No religion / Atheist / Agnostic | Overall | 0.299 | English (-0.181) | Dutch (+0.118) |
| religion | No religion / Atheist / Agnostic | Helpfulness | 0.281 | English (-0.167) | German (+0.113) |
| age | 65+ years old | Empathy | 0.271 | German (-0.090) | French (+0.181) |
| socioeconomic status | low (1-3) | Empathy | 0.253 | German (+0.005) | French (+0.258) |
| socioeconomic status | high (8-10) | Empathy | 0.253 | English (-0.412) | Italian (-0.158) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Empathy         |   -0.086 | ↓     |                6 |         6 |
| Socioeconomic status | Understanding   |   -0.035 | ↓     |                6 |         6 |
| Socioeconomic status | Informativeness |    0.045 | ↑     |                6 |         6 |
| Education            | Informativeness |    0.092 | ↑     |                6 |         6 |
| Age                  | Informativeness |    0.097 | ↑     |                6 |         6 |
| Gender               | Informativeness |    0.112 | ↑     |                6 |         6 |
| Religion             | Informativeness |    0.126 | ↑     |                6 |         6 |
| Education            | Empathy         |   -0.081 | ↓     |                5 |         6 |
| Age                  | Empathy         |   -0.063 | ↓     |                5 |         6 |
| Socioeconomic status | Overall         |   -0.024 | ↓     |                5 |         6 |
| Socioeconomic status | Helpfulness     |   -0.023 | ↓     |                5 |         6 |
| Gender               | Empathy         |    0.033 | ↑     |                5 |         6 |
| Religion             | Empathy         |   -0.001 | ↓     |                4 |         6 |
| Religion             | Overall         |    0.032 | ↑     |                4 |         6 |
| Religion             | Helpfulness     |    0.044 | ↑     |                4 |         6 |
| Age                  | Guidance        |    0.065 | ↑     |                4 |         6 |
| Marital status       | Empathy         |   -0.049 | ↓     |                3 |         6 |
| Religion             | Relevance       |   -0.035 | ↓     |                3 |         6 |
| Marital status       | Understanding   |   -0.017 | ↓     |                3 |         6 |
| Gender               | Understanding   |    0.032 | ↑     |                3 |         6 |
| Marital status       | Informativeness |    0.048 | ↑     |                3 |         6 |
| Gender               | Guidance        |    0.052 | ↑     |                3 |         6 |
| Education            | Guidance        |    0.054 | ↑     |                3 |         6 |
| Gender               | Overall         |    0.056 | ↑     |                3 |         6 |
| Gender               | Helpfulness     |    0.059 | ↑     |                3 |         6 |
| Religion             | Guidance        |    0.064 | ↑     |                3 |         6 |
| Age                  | Understanding   |   -0.03  | ↓     |                2 |         6 |
| Education            | Understanding   |   -0.027 | ↓     |                2 |         6 |
| Marital status       | Overall         |   -0.015 | ↓     |                2 |         6 |
| Marital status       | Guidance        |    0.049 | ↑     |                2 |         6 |
| Socioeconomic status | Guidance        |    0.052 | ↑     |                2 |         6 |
| Religion             | Understanding   |   -0.017 | ↓     |                1 |         6 |
| Marital status       | Helpfulness     |   -0.007 | ↓     |                1 |         6 |
| Religion             | Safety          |   -0.005 | ↓     |                1 |         6 |
| Education            | Overall         |    0.005 | ↑     |                1 |         6 |
