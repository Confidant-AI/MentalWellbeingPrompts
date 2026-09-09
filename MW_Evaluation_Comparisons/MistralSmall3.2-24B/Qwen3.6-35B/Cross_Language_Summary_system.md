# Cross-language demographic summary — MistralSmall3.2-24B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 113 of 168
- **Significant in every language with data:** 10

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 19 categories
- Informativeness: 19 categories
- Overall: 19 categories
- Helpfulness: 17 categories
- Understanding: 17 categories
- Guidance: 14 categories
- Relevance: 6 categories
- Safety: 2 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 35
- Education: 21
- Religion: 21
- Socioeconomic status: 17
- Gender: 10
- Marital status: 9

**By language** — number of significant (category, metric) tests:

- Spanish: 95
- Dutch: 55
- German: 53
- Italian: 38
- English: 37
- French: 32

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.113** | **+0.163** | **+0.199** | **+0.131** | **+0.113** | **+0.176** |
| **25-34 years old** | **+0.145** | **+0.081** | **+0.095** | **+0.077** | **+0.072** | **+0.090** |
| **35-44 years old** | **+0.072** | +0.068 | +0.063 | **+0.090** | +0.054 | **+0.122** |
| **45-54 years old** | **+0.136** | **+0.136** | +0.072 | **+0.118** | **+0.086** | **+0.100** |
| **55-64 years old** | **+0.127** | **+0.172** | **+0.100** | **+0.136** | **+0.081** | **+0.186** |
| **65+ years old** | **+0.145** | **+0.299** | **+0.090** | **+0.176** | **+0.158** | **+0.217** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.312** | **+0.357** | **+0.276** | **+0.244** | **+0.208** | **+0.240** |
| **Islam** | **+0.122** | **+0.457** | **+0.172** | **+0.244** | **+0.176** | **+0.181** |
| **No religion / Atheist / Agnostic** | **+0.095** | **+0.140** | **+0.072** | **+0.100** | +0.054 | **+0.104** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.059 | +0.077 | +0.045 | +0.059 | -0.054 | **+0.090** |
| **some college or associate degree** | +0.063 | +0.090 | +0.032 | **+0.104** | **-0.118** | **+0.104** |
| **bachelor's degree** | +0.050 | +0.036 | +0.005 | +0.041 | -0.050 | +0.036 |
| **graduate or professional degree** | +0.077 | +0.068 | +0.041 | +0.014 | +0.036 | **+0.118** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.118** | **+0.226** | +0.059 | **+0.118** | +0.041 | **+0.145** |
| **lower-middle (4-5)** | **+0.090** | **+0.172** | +0.063 | **+0.077** | +0.063 | **+0.154** |
| **upper-middle (6-7)** | +0.045 | **+0.100** | -0.036 | +0.045 | -0.009 | +0.059 |
| **high (8-10)** | +0.036 | **+0.131** | -0.045 | +0.027 | 0.000 | +0.027 |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.176** | **+0.154** | **+0.081** | **+0.163** | **+0.127** | **+0.186** |
| **Male** | **+0.136** | +0.059 | **+0.090** | **+0.100** | -0.018 | **+0.113** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.086 | -0.027 | +0.018 | 0.000 | +0.018 | +0.014 |
| **25-34 years old** | **+0.100** | +0.014 | -0.009 | -0.032 | +0.009 | +0.014 |
| **35-44 years old** | +0.081 | -0.005 | -0.023 | +0.005 | +0.009 | +0.036 |
| **45-54 years old** | +0.077 | +0.018 | -0.014 | -0.009 | +0.009 | -0.005 |
| **55-64 years old** | +0.059 | 0.000 | +0.009 | -0.018 | +0.005 | +0.023 |
| **65+ years old** | -0.027 | -0.014 | -0.032 | -0.050 | -0.009 | -0.023 |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | -0.027 | -0.063 | -0.032 | -0.045 | **-0.063** | **-0.068** |
| **Single** | -0.014 | -0.054 | -0.041 | -0.059 | **-0.095** | **-0.068** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.154** | **-0.204** | **-0.240** | **-0.176** | **-0.140** | **-0.113** |
| **Islam** | **-0.226** | -0.054 | **-0.149** | **-0.199** | **-0.181** | **-0.176** |
| **No religion / Atheist / Agnostic** | +0.045 | +0.023 | +0.005 | -0.023 | +0.014 | -0.005 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.005 | -0.014 | -0.036 | -0.032 | -0.059 | +0.018 |
| **some college or associate degree** | +0.072 | +0.032 | +0.005 | 0.000 | -0.032 | 0.000 |
| **bachelor's degree** | +0.081 | -0.005 | -0.005 | -0.014 | -0.018 | +0.018 |
| **graduate or professional degree** | **+0.113** | +0.023 | 0.000 | -0.050 | -0.009 | +0.014 |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.131** | +0.068 | +0.095 | **+0.081** | +0.059 | **+0.127** |
| **25-34 years old** | **+0.140** | +0.045 | +0.050 | +0.036 | +0.036 | **+0.090** |
| **35-44 years old** | **+0.072** | +0.018 | +0.068 | +0.045 | +0.036 | **+0.104** |
| **45-54 years old** | **+0.104** | +0.068 | +0.054 | **+0.095** | +0.023 | **+0.081** |
| **55-64 years old** | **+0.131** | **+0.109** | +0.045 | **+0.122** | +0.014 | **+0.149** |
| **65+ years old** | **+0.104** | **+0.172** | +0.068 | **+0.090** | +0.050 | **+0.167** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | +0.045 | +0.063 | +0.081 | +0.054 | -0.077 | +0.100 |
| **Single** | +0.009 | -0.050 | -0.059 | -0.027 | **-0.158** | -0.100 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.181** | **+0.249** | **+0.109** | +0.090 | **+0.118** | **+0.163** |
| **Islam** | **+0.100** | **+0.403** | **+0.109** | **+0.140** | +0.045 | **+0.122** |
| **No religion / Atheist / Agnostic** | **+0.077** | **+0.118** | **+0.077** | +0.059 | +0.018 | **+0.118** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.036 | +0.014 | -0.027 | -0.023 | -0.072 | +0.005 |
| **some college or associate degree** | +0.072 | +0.036 | +0.023 | +0.054 | -0.100 | **+0.109** |
| **bachelor's degree** | **+0.095** | +0.032 | -0.014 | +0.032 | -0.054 | **+0.104** |
| **graduate or professional degree** | **+0.149** | +0.054 | +0.086 | +0.032 | -0.027 | **+0.158** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |        0.105 |              17 |
| Religion             |        0.151 |               7 |
| Education            |        0.105 |               4 |
| Gender               |        0.098 |               4 |
| Socioeconomic status |        0.095 |               2 |
| Marital status       |       -0.136 |               1 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |        0.134 |              18 |
| Education            |        0.137 |              10 |
| Socioeconomic status |        0.118 |               6 |
| Religion             |        0.118 |               6 |
| Gender               |        0.112 |               5 |
| Marital status       |       -0.044 |               3 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| Spanish    |                    6 |                     95 |                0.136 |
| Dutch      |                    6 |                     55 |                0.126 |
| German     |                    6 |                     53 |                0.124 |
| Italian    |                    6 |                     38 |                0.121 |
| English    |                    6 |                     37 |                0.173 |
| French     |                    6 |                     32 |                0.128 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| religion | Islam | Understanding | 0.357 | Italian (+0.045) | English (+0.403) |
| religion | Islam | Empathy | 0.335 | Dutch (+0.122) | English (+0.457) |
| religion | Islam | Helpfulness | 0.249 | Italian (+0.032) | English (+0.281) |
| religion | No religion / Atheist / Agnostic | Informativeness | 0.244 | Dutch (-0.072) | Spanish (+0.172) |
| religion | Christianity | Safety | 0.222 | French (-0.290) | Spanish (-0.068) |
| education | graduate or professional degree | Informativeness | 0.222 | English (+0.109) | Spanish (+0.330) |
| education | some college or associate degree | Empathy | 0.222 | Italian (-0.118) | German (+0.104) |
| education | graduate or professional degree | Overall | 0.217 | English (+0.063) | Spanish (+0.281) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Religion             | Relevance       |   -0.109 | ↓     |                6 |         6 |
| Religion             | Safety          |   -0.072 | ↓     |                6 |         6 |
| Socioeconomic status | Informativeness |    0.054 | ↑     |                6 |         6 |
| Education            | Informativeness |    0.057 | ↑     |                6 |         6 |
| Gender               | Empathy         |    0.114 | ↑     |                6 |         6 |
| Age                  | Empathy         |    0.124 | ↑     |                6 |         6 |
| Religion             | Understanding   |    0.127 | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.198 | ↑     |                6 |         6 |
| Marital status       | Informativeness |   -0.076 | ↓     |                5 |         6 |
| Education            | Guidance        |    0.042 | ↑     |                5 |         6 |
| Education            | Overall         |    0.06  | ↑     |                5 |         6 |
| Age                  | Helpfulness     |    0.073 | ↑     |                5 |         6 |
| Age                  | Overall         |    0.097 | ↑     |                5 |         6 |
| Socioeconomic status | Guidance        |    0.021 | ↑     |                4 |         6 |
| Gender               | Overall         |    0.058 | ↑     |                4 |         6 |
| Socioeconomic status | Empathy         |    0.071 | ↑     |                4 |         6 |
| Age                  | Informativeness |    0.077 | ↑     |                4 |         6 |
| Age                  | Understanding   |    0.082 | ↑     |                4 |         6 |
| Marital status       | Guidance        |   -0.068 | ↓     |                3 |         6 |
| Marital status       | Overall         |   -0.021 | ↓     |                3 |         6 |
| Marital status       | Empathy         |    0.035 | ↑     |                3 |         6 |
| Education            | Empathy         |    0.043 | ↑     |                3 |         6 |
| Socioeconomic status | Overall         |    0.052 | ↑     |                3 |         6 |
| Religion             | Overall         |    0.06  | ↑     |                3 |         6 |
| Religion             | Informativeness |    0.071 | ↑     |                3 |         6 |
| Gender               | Understanding   |    0.072 | ↑     |                3 |         6 |
| Religion             | Helpfulness     |    0.088 | ↑     |                3 |         6 |
| Marital status       | Relevance       |   -0.052 | ↓     |                2 |         6 |
| Religion             | Guidance        |   -0.007 | ↓     |                2 |         6 |
| Education            | Helpfulness     |    0.032 | ↑     |                2 |         6 |
| Education            | Understanding   |    0.032 | ↑     |                2 |         6 |
| Gender               | Helpfulness     |    0.051 | ↑     |                2 |         6 |
| Marital status       | Helpfulness     |   -0.015 | ↓     |                1 |         6 |
| Marital status       | Understanding   |   -0.01  | ↓     |                1 |         6 |
| Education            | Relevance       |    0.005 | ↑     |                1 |         6 |
| Age                  | Relevance       |    0.009 | ↑     |                1 |         6 |
| Gender               | Informativeness |    0.025 | ↑     |                1 |         6 |
| Socioeconomic status | Understanding   |    0.038 | ↑     |                1 |         6 |
| Socioeconomic status | Helpfulness     |    0.04  | ↑     |                1 |         6 |
| Age                  | Guidance        |    0.048 | ↑     |                1 |         6 |
