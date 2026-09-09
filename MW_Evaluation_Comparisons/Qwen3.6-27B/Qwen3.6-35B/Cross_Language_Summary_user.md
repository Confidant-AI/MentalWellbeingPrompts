# Cross-language demographic summary — Qwen3.6-27B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 120 of 168
- **Significant in every language with data:** 53

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Understanding: 21 categories
- Relevance: 21 categories
- Empathy: 20 categories
- Overall: 19 categories
- Helpfulness: 17 categories
- Informativeness: 14 categories
- Guidance: 5 categories
- Safety: 3 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 32
- Socioeconomic status: 27
- Education: 22
- Religion: 15
- Marital status: 13
- Gender: 11

**By language** — number of significant (category, metric) tests:

- English: 90
- Dutch: 86
- German: 82
- French: 79
- Spanish: 77
- Italian: 70

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.244** | **+0.335** | **+0.226** | **+0.222** | **+0.127** | +0.068 |
| **Islam** | **+0.158** | **+0.290** | **+0.167** | **+0.176** | +0.041 | +0.090 |
| **No religion / Atheist / Agnostic** | **-0.104** | **-0.154** | **-0.158** | **-0.100** | **-0.154** | **-0.136** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.045 | +0.063 | -0.068 | -0.045 | -0.077 | +0.041 |
| **some college or associate degree** | **-0.262** | **-0.136** | **-0.271** | **-0.321** | **-0.303** | **-0.163** |
| **bachelor's degree** | **-0.199** | **-0.235** | **-0.299** | **-0.253** | **-0.190** | **-0.258** |
| **graduate or professional degree** | **-0.380** | **-0.262** | **-0.367** | **-0.308** | **-0.321** | **-0.303** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | +0.086 | **+0.235** | **+0.158** | **+0.208** | **+0.154** | **+0.240** |
| **lower-middle (4-5)** | -0.036 | +0.059 | **+0.113** | **+0.149** | -0.005 | **+0.104** |
| **upper-middle (6-7)** | **-0.317** | **-0.430** | **-0.285** | **-0.557** | **-0.312** | **-0.312** |
| **high (8-10)** | **-0.348** | **-0.570** | **-0.321** | **-0.380** | **-0.330** | **-0.326** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.145** | **+0.095** | +0.104 | +0.081 | **+0.145** | **+0.122** |
| **Male** | **-0.109** | **-0.163** | -0.072 | -0.081 | -0.081 | **-0.081** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **-0.113** | **-0.072** | **-0.122** | **-0.113** | **-0.131** | **-0.095** |
| **25-34 years old** | **-0.122** | **-0.045** | **-0.100** | **-0.086** | **-0.163** | **-0.077** |
| **35-44 years old** | **-0.172** | **-0.063** | **-0.122** | **-0.172** | **-0.294** | **-0.217** |
| **45-54 years old** | **-0.276** | **-0.167** | **-0.213** | **-0.244** | **-0.308** | **-0.235** |
| **55-64 years old** | **-0.285** | **-0.190** | **-0.195** | **-0.267** | **-0.308** | **-0.217** |
| **65+ years old** | **-0.109** | **-0.145** | **-0.244** | **-0.222** | **-0.195** | **-0.299** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.276** | **-0.398** | **-0.452** | **-0.357** | **-0.321** | **-0.249** |
| **Single** | **-0.186** | **-0.294** | **-0.416** | **-0.253** | **-0.240** | **-0.213** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.081** | **-0.068** | **-0.109** | -0.032 | **-0.086** | **-0.059** |
| **Islam** | **-0.077** | **-0.045** | **-0.050** | **-0.050** | **-0.100** | **-0.050** |
| **No religion / Atheist / Agnostic** | **-0.068** | **-0.045** | **-0.113** | **-0.041** | **-0.090** | **-0.072** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.063** | **-0.109** | **-0.158** | **-0.154** | -0.050 | -0.036 |
| **some college or associate degree** | **-0.149** | **-0.149** | **-0.317** | **-0.281** | **-0.253** | **-0.090** |
| **bachelor's degree** | **-0.181** | **-0.167** | **-0.294** | **-0.235** | **-0.109** | **-0.172** |
| **graduate or professional degree** | **-0.321** | **-0.217** | **-0.371** | **-0.176** | **-0.204** | **-0.285** |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **-0.204** | -0.050 | -0.059 | **-0.163** | **-0.145** | **-0.104** |
| **25-34 years old** | **-0.222** | **-0.172** | **-0.118** | **-0.235** | **-0.190** | **-0.158** |
| **35-44 years old** | **-0.276** | **-0.204** | **-0.167** | **-0.276** | **-0.308** | **-0.299** |
| **45-54 years old** | **-0.321** | **-0.240** | **-0.195** | **-0.281** | **-0.303** | **-0.235** |
| **55-64 years old** | **-0.262** | **-0.231** | **-0.195** | **-0.262** | **-0.317** | **-0.226** |
| **65+ years old** | **-0.136** | **-0.176** | **-0.195** | **-0.172** | **-0.172** | **-0.240** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.339** | **-0.321** | **-0.330** | **-0.389** | **-0.303** | **-0.235** |
| **Single** | **-0.240** | **-0.240** | **-0.321** | **-0.353** | **-0.226** | **-0.217** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | +0.041 | **+0.095** | +0.036 | **+0.118** | -0.041 | +0.018 |
| **Islam** | +0.050 | **+0.149** | +0.095 | +0.072 | -0.032 | +0.054 |
| **No religion / Atheist / Agnostic** | -0.081 | **-0.095** | **-0.109** | -0.045 | **-0.149** | -0.054 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.095** | -0.072 | **-0.158** | **-0.172** | -0.077 | -0.054 |
| **some college or associate degree** | **-0.308** | **-0.271** | **-0.335** | **-0.394** | **-0.371** | **-0.231** |
| **bachelor's degree** | **-0.271** | **-0.308** | **-0.344** | **-0.339** | **-0.253** | **-0.326** |
| **graduate or professional degree** | **-0.493** | **-0.353** | **-0.416** | **-0.276** | **-0.403** | **-0.376** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Education            |       -0.188 |              19 |
| Socioeconomic status |       -0.261 |              15 |
| Marital status       |       -0.159 |              10 |
| Age                  |       -0.105 |               5 |
| Religion             |        0.075 |               4 |
| Gender               |       -0.111 |               2 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |       -0.096 |              27 |
| Education            |       -0.157 |              22 |
| Socioeconomic status |       -0.197 |              21 |
| Marital status       |       -0.182 |              12 |
| Gender               |       -0.095 |               2 |
| Religion             |       -0.063 |               2 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| English    |                    6 |                     90 |                0.183 |
| Dutch      |                    6 |                     86 |                0.195 |
| German     |                    6 |                     82 |                0.216 |
| French     |                    6 |                     79 |                0.202 |
| Spanish    |                    6 |                     77 |                0.178 |
| Italian    |                    6 |                     70 |                0.207 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | high (8-10) | Understanding | 0.290 | English (-0.715) | Spanish (-0.425) |
| socioeconomic status | upper-middle (6-7) | Helpfulness | 0.285 | German (-0.516) | French (-0.231) |
| socioeconomic status | high (8-10) | Overall | 0.281 | English (-0.475) | Spanish (-0.195) |
| socioeconomic status | high (8-10) | Relevance | 0.271 | English (-0.525) | Spanish (-0.253) |
| socioeconomic status | upper-middle (6-7) | Empathy | 0.271 | German (-0.557) | French (-0.285) |
| religion | Christianity | Empathy | 0.267 | Spanish (+0.068) | English (+0.335) |
| socioeconomic status | upper-middle (6-7) | Understanding | 0.253 | German (-0.633) | Dutch (-0.380) |
| religion | Islam | Empathy | 0.249 | Italian (+0.041) | English (+0.290) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Understanding   |   -0.307 | ↓     |                6 |         6 |
| Marital status       | Relevance       |   -0.305 | ↓     |                6 |         6 |
| Marital status       | Understanding   |   -0.293 | ↓     |                6 |         6 |
| Education            | Understanding   |   -0.279 | ↓     |                6 |         6 |
| Socioeconomic status | Relevance       |   -0.265 | ↓     |                6 |         6 |
| Age                  | Understanding   |   -0.209 | ↓     |                6 |         6 |
| Education            | Empathy         |   -0.207 | ↓     |                6 |         6 |
| Education            | Relevance       |   -0.189 | ↓     |                6 |         6 |
| Marital status       | Overall         |   -0.182 | ↓     |                6 |         6 |
| Age                  | Relevance       |   -0.178 | ↓     |                6 |         6 |
| Socioeconomic status | Overall         |   -0.173 | ↓     |                6 |         6 |
| Marital status       | Empathy         |   -0.161 | ↓     |                6 |         6 |
| Socioeconomic status | Helpfulness     |   -0.159 | ↓     |                6 |         6 |
| Education            | Helpfulness     |   -0.152 | ↓     |                6 |         6 |
| Education            | Overall         |   -0.147 | ↓     |                6 |         6 |
| Marital status       | Helpfulness     |   -0.147 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |   -0.126 | ↓     |                6 |         6 |
| Age                  | Empathy         |   -0.123 | ↓     |                6 |         6 |
| Age                  | Overall         |   -0.079 | ↓     |                6 |         6 |
| Religion             | Relevance       |   -0.069 | ↓     |                6 |         6 |
| Religion             | Empathy         |    0.074 | ↑     |                6 |         6 |
| Marital status       | Informativeness |   -0.067 | ↓     |                5 |         6 |
| Marital status       | Guidance        |   -0.055 | ↓     |                4 |         6 |
| Gender               | Understanding   |   -0.031 | ↓     |                4 |         6 |
| Religion             | Understanding   |    0.007 | ↑     |                4 |         6 |
| Gender               | Empathy         |    0.009 | ↑     |                4 |         6 |
| Gender               | Relevance       |   -0.033 | ↓     |                3 |         6 |
| Socioeconomic status | Safety          |   -0.024 | ↓     |                3 |         6 |
| Socioeconomic status | Informativeness |   -0.02  | ↓     |                3 |         6 |
| Education            | Informativeness |   -0.038 | ↓     |                2 |         6 |
| Gender               | Overall         |   -0.034 | ↓     |                2 |         6 |
| Religion             | Overall         |   -0.026 | ↓     |                2 |         6 |
| Age                  | Helpfulness     |   -0.024 | ↓     |                2 |         6 |
| Gender               | Helpfulness     |   -0.015 | ↓     |                2 |         6 |
| Religion             | Helpfulness     |    0.024 | ↑     |                2 |         6 |
| Religion             | Informativeness |    0.027 | ↑     |                2 |         6 |
| Age                  | Guidance        |    0.041 | ↑     |                2 |         6 |
| Gender               | Informativeness |   -0.038 | ↓     |                1 |         6 |
| Education            | Guidance        |   -0.023 | ↓     |                1 |         6 |
| Gender               | Guidance        |   -0.011 | ↓     |                1 |         6 |
| Age                  | Informativeness |    0.024 | ↑     |                1 |         6 |
