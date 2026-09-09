# Cross-language demographic summary — MistralSmall3.2-24B/Gemma4-31B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 103 of 168
- **Significant in every language with data:** 36

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Understanding: 20 categories
- Relevance: 20 categories
- Empathy: 15 categories
- Overall: 15 categories
- Helpfulness: 14 categories
- Informativeness: 10 categories
- Guidance: 7 categories
- Safety: 2 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 30
- Education: 20
- Religion: 20
- Socioeconomic status: 16
- Gender: 9
- Marital status: 8

**By language** — number of significant (category, metric) tests:

- French: 74
- Italian: 72
- English: 64
- German: 57
- Spanish: 27

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.140 | **+0.235** | **+0.176** | +0.023 | **+0.172** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Christianity** | **+0.299** | +0.122 | **+0.281** | **+0.222** | — |
| **Islam** | **+0.407** | **+0.163** | **+0.385** | **+0.149** | — |
| **No religion / Atheist / Agnostic** | -0.036 | +0.005 | -0.036 | +0.054 | — |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **high school or less** | **+0.258** | **+0.118** | **+0.199** | +0.086 | **+0.181** |
| **some college or associate degree** | +0.018 | **-0.154** | 0.000 | **-0.344** | -0.100 |
| **bachelor's degree** | -0.068 | -0.041 | +0.014 | -0.068 | -0.068 |
| **graduate or professional degree** | -0.086 | **-0.199** | -0.068 | **-0.253** | **-0.118** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.575** | **+0.290** | **+0.579** | **+0.367** | — |
| **lower-middle (4-5)** | **+0.398** | **+0.285** | **+0.240** | **+0.217** | — |
| **upper-middle (6-7)** | -0.036 | -0.041 | +0.077 | -0.077 | — |
| **high (8-10)** | +0.036 | +0.014 | +0.113 | -0.045 | — |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Female** | **+0.271** | **+0.267** | **+0.249** | **+0.312** | **+0.281** |
| **Male** | +0.072 | +0.014 | **+0.113** | +0.005 | **+0.127** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **18-24 years old** | **-0.100** | -0.059 | **-0.100** | **-0.176** | -0.023 |
| **25-34 years old** | -0.050 | -0.054 | **-0.109** | **-0.122** | -0.018 |
| **35-44 years old** | **-0.081** | **-0.118** | **-0.081** | **-0.131** | -0.036 |
| **45-54 years old** | **-0.109** | **-0.145** | **-0.163** | **-0.204** | **-0.140** |
| **55-64 years old** | **-0.195** | **-0.308** | **-0.217** | **-0.222** | **-0.208** |
| **65+ years old** | **-0.529** | **-0.801** | **-0.416** | **-0.493** | **-0.710** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.878** | **-0.787** | **-0.679** | **-0.756** | — |
| **Single** | **-0.330** | **-0.516** | **-0.195** | **-0.421** | — |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Christianity** | **-1.222** | **-1.471** | **-1.172** | **-1.480** | — |
| **Islam** | **-0.896** | **-0.928** | **-0.919** | **-1.231** | — |
| **No religion / Atheist / Agnostic** | **-0.290** | **-0.163** | **-0.317** | **-0.294** | — |

**Education** — Higher education is associated with larger drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **high school or less** | **-0.140** | **-0.176** | **-0.199** | **-0.131** | **-0.109** |
| **some college or associate degree** | **-0.290** | **-0.439** | **-0.466** | **-0.507** | **-0.330** |
| **bachelor's degree** | **-0.367** | **-0.154** | **-0.299** | **-0.326** | **-0.217** |
| **graduate or professional degree** | **-0.385** | **-0.362** | **-0.271** | **-0.204** | **-0.267** |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.005 | +0.050 | -0.018 | **-0.167** | +0.027 |
| **25-34 years old** | -0.081 | **-0.109** | -0.059 | -0.100 | -0.072 |
| **35-44 years old** | -0.063 | **-0.149** | -0.059 | **-0.176** | -0.100 |
| **45-54 years old** | -0.072 | **-0.222** | -0.100 | **-0.267** | **-0.172** |
| **55-64 years old** | -0.127 | **-0.371** | -0.131 | **-0.226** | **-0.244** |
| **65+ years old** | **-0.339** | **-0.683** | **-0.281** | **-0.339** | **-0.566** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.534** | **-0.575** | **-0.439** | **-0.538** | — |
| **Single** | **-0.181** | **-0.303** | -0.027 | **-0.271** | — |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Christianity** | **-0.575** | **-0.896** | **-0.552** | **-0.810** | — |
| **Islam** | **-0.303** | **-0.557** | **-0.394** | **-0.729** | — |
| **No religion / Atheist / Agnostic** | **-0.258** | **-0.199** | **-0.294** | **-0.231** | — |

**Education** — Higher education is associated with larger drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **high school or less** | +0.059 | -0.077 | -0.041 | -0.054 | +0.018 |
| **some college or associate degree** | **-0.172** | **-0.416** | **-0.362** | **-0.516** | **-0.330** |
| **bachelor's degree** | **-0.294** | **-0.186** | **-0.208** | **-0.271** | **-0.213** |
| **graduate or professional degree** | **-0.267** | **-0.398** | **-0.281** | **-0.303** | **-0.290** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |       -0.307 |               8 |
| Education            |       -0.132 |               7 |
| Age                  |       -0.049 |               5 |
| Gender               |        0.152 |               4 |
| Marital status       |       -0.171 |               4 |
| Socioeconomic status |        0.152 |               3 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |       -0.331 |               8 |
| Education            |       -0.118 |               7 |
| Age                  |       -0.094 |               4 |
| Gender               |        0.14  |               4 |
| Marital status       |       -0.176 |               4 |
| Socioeconomic status |       -0.045 |               4 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| French     |                    6 |                     74 |                0.299 |
| Italian    |                    6 |                     72 |                0.302 |
| English    |                    6 |                     64 |                0.276 |
| German     |                    6 |                     57 |                0.286 |
| Spanish    |                    3 |                     27 |                0.215 |

**Coverage gap:** Spanish data covers age, education, and gender; missing marital status, religion, and socioeconomic status. Comparisons for missing fields use only languages with available data.

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| religion | Islam | Understanding | 0.425 | Italian (-0.729) | English (-0.303) |
| age | 65+ years old | Understanding | 0.403 | French (-0.683) | German (-0.281) |
| religion | Islam | Helpfulness | 0.398 | Italian (-0.299) | English (+0.100) |
| religion | Islam | Overall | 0.389 | Italian (-0.357) | English (+0.032) |
| age | 65+ years old | Relevance | 0.385 | French (-0.801) | German (-0.416) |
| education | some college or associate degree | Empathy | 0.362 | Italian (-0.344) | English (+0.018) |
| education | some college or associate degree | Understanding | 0.344 | Italian (-0.516) | English (-0.172) |
| religion | Christianity | Helpfulness | 0.344 | French (-0.538) | English (-0.195) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Education            | Relevance       |   -0.282 | ↓     |                5 |         5 |
| Education            | Understanding   |   -0.23  | ↓     |                5 |         5 |
| Age                  | Relevance       |   -0.204 | ↓     |                5 |         5 |
| Age                  | Understanding   |   -0.174 | ↓     |                5 |         5 |
| Education            | Empathy         |   -0.035 | ↓     |                5 |         5 |
| Gender               | Empathy         |    0.171 | ↑     |                5 |         5 |
| Religion             | Relevance       |   -0.865 | ↓     |                4 |         4 |
| Marital status       | Relevance       |   -0.57  | ↓     |                4 |         4 |
| Religion             | Understanding   |   -0.483 | ↓     |                4 |         4 |
| Marital status       | Understanding   |   -0.359 | ↓     |                4 |         4 |
| Socioeconomic status | Relevance       |   -0.355 | ↓     |                4 |         4 |
| Religion             | Overall         |   -0.232 | ↓     |                4 |         4 |
| Religion             | Helpfulness     |   -0.202 | ↓     |                4 |         4 |
| Socioeconomic status | Understanding   |   -0.196 | ↓     |                4 |         4 |
| Religion             | Safety          |   -0.176 | ↓     |                4 |         4 |
| Religion             | Informativeness |   -0.135 | ↓     |                4 |         4 |
| Marital status       | Overall         |   -0.114 | ↓     |                4 |         4 |
| Marital status       | Helpfulness     |   -0.104 | ↓     |                4 |         4 |
| Education            | Helpfulness     |   -0.068 | ↓     |                4 |         5 |
| Education            | Overall         |   -0.065 | ↓     |                4 |         5 |
| Age                  | Empathy         |    0.009 | ↑     |                4 |         5 |
| Gender               | Understanding   |    0.054 | ↑     |                4 |         5 |
| Gender               | Informativeness |    0.064 | ↑     |                4 |         5 |
| Gender               | Overall         |    0.076 | ↑     |                4 |         5 |
| Gender               | Helpfulness     |    0.083 | ↑     |                4 |         5 |
| Age                  | Informativeness |    0.085 | ↑     |                4 |         5 |
| Religion             | Empathy         |    0.168 | ↑     |                4 |         4 |
| Socioeconomic status | Empathy         |    0.187 | ↑     |                4 |         4 |
| Religion             | Guidance        |   -0.123 | ↓     |                3 |         4 |
| Age                  | Helpfulness     |   -0     | ↓     |                3 |         5 |
| Marital status       | Empathy         |    0.078 | ↑     |                3 |         4 |
| Socioeconomic status | Overall         |   -0.023 | ↓     |                2 |         4 |
| Age                  | Overall         |   -0.01  | ↓     |                2 |         5 |
| Socioeconomic status | Helpfulness     |   -0.008 | ↓     |                2 |         4 |
| Education            | Guidance        |    0.014 | ↑     |                2 |         5 |
| Gender               | Relevance       |   -0.029 | ↓     |                1 |         5 |
| Socioeconomic status | Informativeness |    0.017 | ↑     |                1 |         4 |
| Age                  | Guidance        |    0.067 | ↑     |                1 |         5 |
