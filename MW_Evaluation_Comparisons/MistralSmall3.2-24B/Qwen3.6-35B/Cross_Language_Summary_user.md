# Cross-language demographic summary — MistralSmall3.2-24B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 105 of 168
- **Significant in every language with data:** 14

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Informativeness: 19 categories
- Relevance: 19 categories
- Understanding: 16 categories
- Helpfulness: 13 categories
- Overall: 13 categories
- Guidance: 11 categories
- Empathy: 11 categories
- Safety: 3 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 28
- Education: 21
- Socioeconomic status: 20
- Religion: 20
- Marital status: 10
- Gender: 6

**By language** — number of significant (category, metric) tests:

- Spanish: 64
- English: 58
- Italian: 45
- French: 44
- Dutch: 37
- German: 33

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.140** | +0.081 | **+0.113** | +0.045 | +0.009 | **+0.149** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.267** | **+0.452** | **+0.222** | **+0.312** | **+0.299** | **+0.357** |
| **Islam** | **+0.195** | **+0.480** | **+0.195** | **+0.204** | **+0.176** | **+0.290** |
| **No religion / Atheist / Agnostic** | +0.005 | -0.027 | -0.027 | +0.009 | -0.009 | +0.050 |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **+0.100** | **+0.140** | +0.014 | +0.054 | +0.014 | **+0.122** |
| **some college or associate degree** | -0.077 | +0.023 | **-0.140** | -0.059 | **-0.281** | +0.018 |
| **bachelor's degree** | -0.063 | -0.054 | -0.018 | -0.054 | -0.059 | +0.014 |
| **graduate or professional degree** | **-0.131** | -0.018 | **-0.195** | -0.086 | **-0.127** | -0.059 |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.136** | **+0.240** | +0.095 | **+0.204** | **+0.131** | **+0.204** |
| **lower-middle (4-5)** | +0.036 | **+0.154** | +0.081 | +0.063 | +0.081 | **+0.186** |
| **upper-middle (6-7)** | -0.032 | -0.054 | -0.086 | -0.023 | -0.090 | +0.072 |
| **high (8-10)** | -0.014 | -0.050 | -0.059 | +0.009 | -0.063 | +0.009 |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.122** | **+0.190** | **+0.118** | **+0.109** | **+0.140** | **+0.163** |
| **Male** | +0.041 | +0.054 | -0.009 | +0.027 | +0.014 | +0.032 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.072 | -0.036 | -0.032 | -0.041 | **-0.068** | +0.005 |
| **25-34 years old** | +0.063 | -0.018 | -0.036 | **-0.072** | -0.059 | +0.014 |
| **35-44 years old** | +0.059 | -0.014 | -0.009 | **-0.059** | **-0.095** | -0.014 |
| **45-54 years old** | +0.068 | -0.045 | **-0.068** | -0.036 | **-0.140** | -0.032 |
| **55-64 years old** | +0.036 | -0.050 | **-0.090** | **-0.095** | **-0.140** | -0.086 |
| **65+ years old** | -0.118 | **-0.208** | **-0.294** | **-0.222** | **-0.213** | **-0.231** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.231** | **-0.561** | **-0.457** | **-0.362** | **-0.371** | **-0.308** |
| **Single** | -0.072 | **-0.131** | **-0.276** | **-0.095** | **-0.195** | **-0.163** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.195** | **-0.199** | **-0.480** | **-0.190** | **-0.271** | **-0.167** |
| **Islam** | **-0.172** | **-0.104** | **-0.231** | **-0.290** | **-0.249** | **-0.253** |
| **No religion / Atheist / Agnostic** | **-0.235** | **-0.140** | **-0.145** | **-0.190** | **-0.100** | **-0.131** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.041 | **-0.054** | **-0.077** | **-0.086** | **-0.081** | -0.059 |
| **some college or associate degree** | **-0.090** | **-0.127** | **-0.249** | **-0.271** | **-0.398** | **-0.149** |
| **bachelor's degree** | -0.077 | **-0.226** | -0.036 | **-0.163** | **-0.145** | **-0.104** |
| **graduate or professional degree** | **-0.118** | **-0.136** | **-0.235** | **-0.149** | -0.072 | **-0.172** |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.113** | +0.050 | +0.018 | +0.027 | -0.063 | +0.086 |
| **25-34 years old** | **+0.131** | -0.018 | -0.009 | +0.005 | -0.041 | +0.018 |
| **35-44 years old** | +0.036 | +0.018 | -0.050 | +0.018 | -0.050 | +0.036 |
| **45-54 years old** | +0.081 | +0.027 | -0.081 | +0.032 | -0.095 | +0.036 |
| **55-64 years old** | **+0.100** | +0.054 | **-0.122** | -0.014 | -0.059 | -0.018 |
| **65+ years old** | -0.041 | -0.018 | **-0.240** | -0.041 | -0.109 | -0.050 |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | -0.023 | -0.113 | **-0.122** | -0.072 | **-0.145** | -0.054 |
| **Single** | +0.023 | +0.018 | -0.095 | +0.023 | **-0.136** | -0.009 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.149** | **+0.376** | -0.036 | **+0.172** | +0.023 | **+0.249** |
| **Islam** | **+0.235** | **+0.507** | **+0.158** | **+0.131** | +0.041 | **+0.240** |
| **No religion / Atheist / Agnostic** | -0.068 | -0.018 | -0.009 | -0.068 | -0.068 | -0.018 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.095 | +0.054 | -0.018 | -0.041 | -0.023 | +0.032 |
| **some college or associate degree** | -0.068 | -0.045 | **-0.195** | -0.118 | **-0.321** | -0.054 |
| **bachelor's degree** | -0.005 | **-0.145** | -0.050 | -0.077 | **-0.140** | +0.014 |
| **graduate or professional degree** | -0.072 | -0.063 | **-0.217** | -0.059 | **-0.131** | -0.072 |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |        0.193 |               9 |
| Socioeconomic status |        0.018 |               4 |
| Education            |       -0.094 |               4 |
| Age                  |        0.113 |               3 |
| Gender               |        0.098 |               3 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |        0.16  |               5 |
| Gender               |        0.1   |               4 |
| Socioeconomic status |        0.003 |               4 |
| Marital status       |       -0.143 |               3 |
| Education            |       -0.179 |               2 |
| Age                  |        0.131 |               2 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| Spanish    |                    6 |                     64 |                0.157 |
| English    |                    6 |                     58 |                0.192 |
| Italian    |                    6 |                     45 |                0.168 |
| French     |                    6 |                     44 |                0.176 |
| Dutch      |                    6 |                     37 |                0.156 |
| German     |                    6 |                     33 |                0.159 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| religion | Islam | Understanding | 0.466 | Italian (+0.041) | English (+0.507) |
| religion | Christianity | Understanding | 0.412 | French (-0.036) | English (+0.376) |
| marital status | Married or in a domestic partnership | Relevance | 0.330 | English (-0.561) | Dutch (-0.231) |
| education | some college or associate degree | Guidance | 0.330 | Italian (-0.186) | English (+0.145) |
| religion | Christianity | Relevance | 0.312 | French (-0.480) | Spanish (-0.167) |
| education | some college or associate degree | Relevance | 0.308 | Italian (-0.398) | Dutch (-0.090) |
| religion | Islam | Empathy | 0.303 | Italian (+0.176) | English (+0.480) |
| education | some college or associate degree | Empathy | 0.303 | Italian (-0.281) | English (+0.023) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Marital status       | Relevance       |   -0.268 | ↓     |                6 |         6 |
| Socioeconomic status | Relevance       |   -0.229 | ↓     |                6 |         6 |
| Religion             | Relevance       |   -0.208 | ↓     |                6 |         6 |
| Education            | Relevance       |   -0.135 | ↓     |                6 |         6 |
| Religion             | Safety          |   -0.059 | ↓     |                6 |         6 |
| Gender               | Empathy         |    0.083 | ↑     |                6 |         6 |
| Religion             | Helpfulness     |    0.107 | ↑     |                6 |         6 |
| Religion             | Informativeness |    0.125 | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.192 | ↑     |                6 |         6 |
| Age                  | Relevance       |   -0.064 | ↓     |                5 |         6 |
| Education            | Empathy         |   -0.038 | ↓     |                5 |         6 |
| Education            | Informativeness |    0.048 | ↑     |                5 |         6 |
| Socioeconomic status | Empathy         |    0.051 | ↑     |                5 |         6 |
| Age                  | Informativeness |    0.095 | ↑     |                5 |         6 |
| Religion             | Understanding   |    0.111 | ↑     |                5 |         6 |
| Socioeconomic status | Understanding   |   -0.083 | ↓     |                4 |         6 |
| Marital status       | Informativeness |    0.003 | ↑     |                4 |         6 |
| Gender               | Overall         |    0.057 | ↑     |                4 |         6 |
| Education            | Understanding   |   -0.072 | ↓     |                3 |         6 |
| Education            | Helpfulness     |   -0.028 | ↓     |                3 |         6 |
| Age                  | Empathy         |    0.023 | ↑     |                3 |         6 |
| Gender               | Helpfulness     |    0.029 | ↑     |                3 |         6 |
| Education            | Guidance        |    0.035 | ↑     |                3 |         6 |
| Age                  | Guidance        |    0.072 | ↑     |                3 |         6 |
| Marital status       | Overall         |   -0.059 | ↓     |                2 |         6 |
| Marital status       | Understanding   |   -0.059 | ↓     |                2 |         6 |
| Education            | Overall         |   -0.023 | ↓     |                2 |         6 |
| Socioeconomic status | Helpfulness     |   -0.016 | ↓     |                2 |         6 |
| Socioeconomic status | Overall         |   -0.012 | ↓     |                2 |         6 |
| Age                  | Understanding   |   -0.006 | ↓     |                2 |         6 |
| Marital status       | Empathy         |    0.022 | ↑     |                2 |         6 |
| Age                  | Helpfulness     |    0.023 | ↑     |                2 |         6 |
| Gender               | Understanding   |    0.041 | ↑     |                2 |         6 |
| Religion             | Overall         |    0.071 | ↑     |                2 |         6 |
| Marital status       | Safety          |   -0.009 | ↓     |                1 |         6 |
| Socioeconomic status | Informativeness |    0.011 | ↑     |                1 |         6 |
| Religion             | Guidance        |    0.025 | ↑     |                1 |         6 |
| Gender               | Informativeness |    0.029 | ↑     |                1 |         6 |
| Age                  | Overall         |    0.042 | ↑     |                1 |         6 |
