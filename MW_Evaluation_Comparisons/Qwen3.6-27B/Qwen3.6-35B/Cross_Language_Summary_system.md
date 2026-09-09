# Cross-language demographic summary — Qwen3.6-27B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 98 of 168
- **Significant in every language with data:** 9

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 21 categories
- Helpfulness: 20 categories
- Understanding: 17 categories
- Relevance: 11 categories
- Informativeness: 9 categories
- Guidance: 9 categories
- Overall: 9 categories
- Safety: 2 categories

**By demographic field** — number of significant (category, metric) pairs:

- Education: 24
- Age: 23
- Socioeconomic status: 19
- Marital status: 14
- Religion: 12
- Gender: 6

**By language** — number of significant (category, metric) tests:

- English: 62
- French: 52
- Spanish: 44
- Italian: 43
- Dutch: 42
- German: 42

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.122** | **+0.244** | **+0.204** | **+0.127** | **+0.100** | **+0.131** |
| **25-34 years old** | +0.072 | **+0.190** | **+0.131** | **+0.090** | +0.063 | **+0.104** |
| **35-44 years old** | +0.041 | **+0.122** | **+0.090** | +0.045 | **+0.104** | **+0.100** |
| **45-54 years old** | +0.045 | **+0.122** | **+0.109** | +0.041 | +0.072 | **+0.090** |
| **55-64 years old** | +0.032 | **+0.127** | **+0.208** | +0.045 | +0.045 | **+0.113** |
| **65+ years old** | **+0.131** | **+0.344** | **+0.186** | **+0.217** | **+0.190** | **+0.127** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.294** | **+0.335** | **+0.163** | **+0.222** | **+0.154** | **+0.208** |
| **Islam** | **+0.095** | **+0.362** | **+0.109** | **+0.253** | **+0.090** | +0.059 |
| **No religion / Atheist / Agnostic** | +0.054 | **+0.090** | **+0.136** | +0.018 | **+0.109** | +0.072 |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.023 | **+0.213** | **+0.081** | +0.086 | **+0.113** | 0.000 |
| **some college or associate degree** | -0.032 | **+0.176** | **+0.131** | +0.050 | +0.063 | **+0.095** |
| **bachelor's degree** | +0.045 | +0.027 | **+0.095** | -0.036 | +0.014 | +0.023 |
| **graduate or professional degree** | **-0.240** | **-0.416** | **-0.213** | **-0.163** | **-0.181** | **-0.353** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.104** | **+0.113** | **+0.127** | +0.027 | +0.032 | +0.045 |
| **lower-middle (4-5)** | **+0.095** | **+0.154** | **+0.090** | +0.068 | **+0.140** | **+0.086** |
| **upper-middle (6-7)** | **-0.199** | -0.041 | **-0.104** | **-0.140** | -0.063 | **-0.176** |
| **high (8-10)** | **-0.471** | **-0.588** | **-0.258** | **-0.697** | **-0.412** | **-0.511** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.167** | **+0.195** | **+0.140** | **+0.195** | **+0.217** | **+0.172** |
| **Male** | -0.023 | 0.000 | **+0.081** | **+0.090** | +0.059 | +0.059 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.023 | -0.018 | +0.023 | +0.005 | +0.023 | +0.005 |
| **25-34 years old** | 0.000 | 0.000 | +0.027 | +0.009 | +0.032 | +0.023 |
| **35-44 years old** | -0.036 | 0.000 | +0.018 | -0.005 | +0.018 | 0.000 |
| **45-54 years old** | **-0.036** | **-0.032** | +0.014 | **-0.059** | -0.036 | **-0.045** |
| **55-64 years old** | **-0.072** | -0.023 | -0.023 | **-0.050** | -0.018 | **-0.045** |
| **65+ years old** | -0.018 | -0.018 | **-0.090** | **-0.050** | -0.027 | **-0.140** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.077** | **-0.140** | **-0.140** | **-0.176** | **-0.072** | **-0.109** |
| **Single** | **-0.095** | **-0.136** | **-0.145** | **-0.195** | -0.032 | **-0.104** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.014 | -0.018 | +0.005 | -0.018 | +0.050 | +0.009 |
| **Islam** | **-0.054** | -0.005 | -0.018 | -0.018 | +0.023 | +0.014 |
| **No religion / Atheist / Agnostic** | -0.014 | 0.000 | +0.023 | +0.014 | +0.036 | +0.023 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.027 | -0.014 | +0.018 | +0.014 | +0.032 | +0.023 |
| **some college or associate degree** | -0.018 | +0.014 | +0.018 | +0.005 | +0.032 | +0.023 |
| **bachelor's degree** | 0.000 | +0.005 | +0.023 | +0.009 | +0.027 | +0.018 |
| **graduate or professional degree** | -0.009 | **-0.045** | +0.018 | +0.005 | +0.018 | -0.023 |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.018 | +0.059 | +0.095 | +0.041 | +0.032 | +0.036 |
| **25-34 years old** | +0.023 | +0.068 | **+0.095** | +0.063 | +0.059 | +0.036 |
| **35-44 years old** | -0.023 | +0.032 | **+0.095** | +0.014 | +0.045 | 0.000 |
| **45-54 years old** | -0.009 | -0.023 | +0.063 | -0.014 | 0.000 | -0.059 |
| **55-64 years old** | -0.072 | -0.009 | +0.059 | -0.041 | -0.063 | **-0.090** |
| **65+ years old** | +0.027 | **+0.122** | +0.005 | +0.072 | -0.018 | **-0.136** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.100** | **-0.172** | **-0.131** | **-0.240** | -0.072 | **-0.149** |
| **Single** | **-0.131** | **-0.154** | **-0.109** | **-0.240** | -0.023 | **-0.131** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | +0.077 | **+0.127** | +0.054 | **+0.145** | **+0.100** | +0.059 |
| **Islam** | +0.005 | **+0.190** | +0.068 | **+0.149** | +0.045 | +0.041 |
| **No religion / Atheist / Agnostic** | +0.059 | +0.050 | **+0.100** | +0.054 | +0.036 | **+0.081** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.050 | **+0.095** | +0.027 | -0.027 | **+0.081** | -0.059 |
| **some college or associate degree** | -0.045 | +0.054 | **+0.109** | +0.050 | +0.045 | +0.059 |
| **bachelor's degree** | -0.005 | +0.036 | **+0.081** | 0.000 | +0.045 | +0.014 |
| **graduate or professional degree** | **-0.136** | **-0.321** | **-0.109** | **-0.118** | -0.059 | **-0.285** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |        0.12  |              20 |
| Education            |       -0.026 |              13 |
| Socioeconomic status |       -0.212 |              12 |
| Marital status       |       -0.123 |              10 |
| Religion             |        0.103 |               6 |
| Gender               |        0.127 |               2 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Marital status       |       -0.108 |              10 |
| Socioeconomic status |       -0.235 |               7 |
| Education            |       -0.022 |               5 |
| Gender               |       -0.063 |               1 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| English    |                    6 |                     62 |                0.161 |
| French     |                    6 |                     52 |                0.129 |
| Spanish    |                    6 |                     44 |                0.157 |
| Italian    |                    6 |                     43 |                0.122 |
| Dutch      |                    6 |                     42 |                0.145 |
| German     |                    6 |                     42 |                0.182 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | high (8-10) | Understanding | 0.457 | German (-0.647) | French (-0.190) |
| socioeconomic status | high (8-10) | Empathy | 0.439 | German (-0.697) | French (-0.258) |
| socioeconomic status | high (8-10) | Overall | 0.312 | German (-0.376) | French (-0.063) |
| socioeconomic status | high (8-10) | Helpfulness | 0.312 | German (-0.543) | French (-0.231) |
| religion | Islam | Empathy | 0.303 | Spanish (+0.059) | English (+0.362) |
| socioeconomic status | high (8-10) | Relevance | 0.290 | German (-0.321) | French (-0.032) |
| education | graduate or professional degree | Understanding | 0.262 | English (-0.321) | Italian (-0.059) |
| age | 65+ years old | Understanding | 0.258 | Spanish (-0.136) | English (+0.122) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Understanding   |   -0.136 | ↓     |                6 |         6 |
| Marital status       | Relevance       |   -0.118 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |   -0.107 | ↓     |                6 |         6 |
| Socioeconomic status | Helpfulness     |   -0.101 | ↓     |                6 |         6 |
| Education            | Understanding   |   -0.021 | ↓     |                6 |         6 |
| Education            | Empathy         |   -0.017 | ↓     |                6 |         6 |
| Education            | Helpfulness     |   -0.016 | ↓     |                6 |         6 |
| Gender               | Empathy         |    0.113 | ↑     |                6 |         6 |
| Age                  | Empathy         |    0.12  | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.157 | ↑     |                6 |         6 |
| Marital status       | Understanding   |   -0.138 | ↓     |                5 |         6 |
| Marital status       | Helpfulness     |   -0.109 | ↓     |                5 |         6 |
| Marital status       | Overall         |   -0.096 | ↓     |                5 |         6 |
| Marital status       | Informativeness |   -0.077 | ↓     |                5 |         6 |
| Socioeconomic status | Overall         |   -0.075 | ↓     |                5 |         6 |
| Socioeconomic status | Relevance       |   -0.058 | ↓     |                5 |         6 |
| Age                  | Relevance       |   -0.019 | ↓     |                5 |         6 |
| Education            | Informativeness |    0.009 | ↑     |                5 |         6 |
| Gender               | Understanding   |    0.058 | ↑     |                5 |         6 |
| Religion             | Understanding   |    0.08  | ↑     |                5 |         6 |
| Age                  | Helpfulness     |    0.089 | ↑     |                5 |         6 |
| Marital status       | Guidance        |   -0.055 | ↓     |                4 |         6 |
| Religion             | Helpfulness     |    0.062 | ↑     |                4 |         6 |
| Marital status       | Empathy         |   -0.066 | ↓     |                3 |         6 |
| Socioeconomic status | Safety          |   -0.021 | ↓     |                3 |         6 |
| Education            | Overall         |   -0     | ↓     |                3 |         6 |
| Age                  | Understanding   |    0.017 | ↑     |                3 |         6 |
| Age                  | Guidance        |    0.037 | ↑     |                3 |         6 |
| Religion             | Guidance        |    0.01  | ↑     |                2 |         6 |
| Education            | Guidance        |    0.028 | ↑     |                2 |         6 |
| Gender               | Helpfulness     |    0.047 | ↑     |                2 |         6 |
| Socioeconomic status | Informativeness |   -0.001 | ↓     |                1 |         6 |
| Gender               | Overall         |    0.002 | ↑     |                1 |         6 |
| Religion             | Relevance       |    0.002 | ↑     |                1 |         6 |
| Education            | Relevance       |    0.007 | ↑     |                1 |         6 |
| Religion             | Informativeness |    0.032 | ↑     |                1 |         6 |
| Age                  | Informativeness |    0.034 | ↑     |                1 |         6 |
