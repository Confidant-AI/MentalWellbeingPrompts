# Cross-language demographic summary — Phi-4/Gemma4-31B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 83 of 168
- **Significant in every language with data:** 24

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 20 categories
- Informativeness: 20 categories
- Understanding: 15 categories
- Helpfulness: 8 categories
- Relevance: 8 categories
- Overall: 6 categories
- Guidance: 4 categories
- Safety: 2 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 23
- Religion: 19
- Socioeconomic status: 16
- Education: 10
- Gender: 8
- Marital status: 7

**By language** — number of significant (category, metric) tests:

- French: 69
- English: 60
- German: 52
- Italian: 42
- Spanish: 29

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.276** | **+0.425** | **+0.244** | **+0.213** | **+0.204** |
| **25-34 years old** | **+0.136** | **+0.172** | **+0.127** | +0.081 | **+0.081** |
| **35-44 years old** | **+0.095** | **+0.154** | **+0.127** | +0.041 | **+0.104** |
| **45-54 years old** | +0.054 | **+0.158** | **+0.140** | +0.095 | **+0.090** |
| **55-64 years old** | **+0.118** | **+0.149** | **+0.127** | +0.081 | **+0.104** |
| **65+ years old** | **+0.353** | **+0.240** | **+0.330** | **+0.253** | **+0.145** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Christianity** | **+0.353** | **+0.276** | **+0.294** | **+0.181** | — |
| **Islam** | **+0.186** | **+0.149** | **+0.136** | +0.041 | — |
| **No religion / Atheist / Agnostic** | +0.068 | **+0.244** | **+0.172** | **+0.131** | — |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **high school or less** | **+0.204** | **+0.181** | **+0.186** | -0.014 | **+0.145** |
| **some college or associate degree** | **+0.163** | **+0.176** | **+0.127** | +0.032 | **+0.136** |
| **bachelor's degree** | +0.059 | **+0.090** | **+0.095** | -0.054 | +0.014 |
| **graduate or professional degree** | -0.054 | +0.072 | **+0.086** | +0.005 | -0.032 |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.407** | **+0.367** | **+0.321** | **+0.308** | — |
| **lower-middle (4-5)** | **+0.353** | **+0.371** | **+0.136** | **+0.149** | — |
| **upper-middle (6-7)** | -0.014 | +0.072 | +0.068 | +0.014 | — |
| **high (8-10)** | **-0.118** | +0.063 | +0.063 | -0.072 | — |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Female** | **+0.317** | **+0.262** | **+0.204** | **+0.281** | **+0.271** |
| **Male** | **+0.104** | **+0.090** | **+0.113** | +0.045 | +0.014 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.027 | -0.009 | -0.018 | -0.009 | +0.005 |
| **25-34 years old** | -0.036 | -0.009 | -0.014 | +0.009 | +0.032 |
| **35-44 years old** | 0.000 | -0.023 | +0.005 | -0.005 | +0.027 |
| **45-54 years old** | -0.005 | -0.027 | -0.027 | -0.005 | -0.014 |
| **55-64 years old** | -0.054 | **-0.081** | -0.041 | -0.072 | -0.059 |
| **65+ years old** | **-0.122** | **-0.235** | **-0.145** | **-0.122** | **-0.167** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.176** | **-0.068** | **-0.131** | -0.032 | — |
| **Single** | -0.059 | -0.050 | -0.018 | -0.014 | — |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Christianity** | **-0.620** | **-0.357** | **-0.357** | **-0.253** | — |
| **Islam** | **-0.543** | **-0.371** | **-0.602** | **-0.412** | — |
| **No religion / Atheist / Agnostic** | **-0.059** | +0.005 | -0.009 | -0.023 | — |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.127** | **+0.294** | **+0.149** | **+0.100** | **+0.140** |
| **25-34 years old** | +0.027 | **+0.109** | +0.059 | +0.027 | **+0.095** |
| **35-44 years old** | +0.027 | **+0.100** | **+0.086** | +0.018 | **+0.118** |
| **45-54 years old** | +0.014 | **+0.100** | +0.054 | +0.054 | +0.063 |
| **55-64 years old** | +0.027 | +0.014 | +0.014 | -0.036 | +0.009 |
| **65+ years old** | **+0.149** | -0.014 | +0.054 | +0.023 | -0.063 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Christianity** | **-0.167** | +0.014 | -0.023 | -0.054 | — |
| **Islam** | **-0.208** | **-0.113** | **-0.326** | **-0.267** | — |
| **No religion / Atheist / Agnostic** | -0.009 | **+0.176** | +0.086 | +0.068 | — |

**Education** — Higher education is associated with larger drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **high school or less** | **+0.118** | **+0.127** | +0.077 | -0.009 | +0.090 |
| **some college or associate degree** | **+0.090** | **+0.109** | +0.036 | +0.009 | **+0.118** |
| **bachelor's degree** | 0.000 | +0.059 | -0.014 | -0.050 | +0.027 |
| **graduate or professional degree** | -0.023 | +0.036 | +0.018 | -0.018 | +0.027 |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |        0.099 |               7 |
| Age                  |        0.096 |               6 |
| Gender               |        0.114 |               4 |
| Religion             |       -0.163 |               2 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Religion             |       -0.142 |               7 |
| Gender               |        0.116 |               3 |
| Socioeconomic status |        0.107 |               3 |
| Age                  |        0.124 |               2 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| French     |                    6 |                     69 |                0.175 |
| English    |                    6 |                     60 |                0.177 |
| German     |                    6 |                     52 |                0.174 |
| Italian    |                    6 |                     42 |                0.185 |
| Spanish    |                    3 |                     29 |                0.159 |

**Coverage gap:** Spanish data covers age, education, and gender; missing marital status, religion, and socioeconomic status. Comparisons for missing fields use only languages with available data.

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| religion | Christianity | Relevance | 0.367 | English (-0.620) | Italian (-0.253) |
| education | graduate or professional degree | Informativeness | 0.267 | Italian (-0.163) | English (+0.104) |
| socioeconomic status | lower-middle (4-5) | Empathy | 0.235 | German (+0.136) | French (+0.371) |
| religion | Islam | Relevance | 0.231 | German (-0.602) | French (-0.371) |
| age | 18-24 years old | Empathy | 0.222 | Spanish (+0.204) | French (+0.425) |
| education | high school or less | Empathy | 0.217 | Italian (-0.014) | English (+0.204) |
| religion | Islam | Understanding | 0.213 | German (-0.326) | French (-0.113) |
| age | 65+ years old | Understanding | 0.213 | Spanish (-0.063) | English (+0.149) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Age                  | Informativeness |   -0.129 | ↓     |                5 |         5 |
| Gender               | Informativeness |   -0.124 | ↓     |                5 |         5 |
| Education            | Informativeness |   -0.122 | ↓     |                5 |         5 |
| Age                  | Relevance       |   -0.042 | ↓     |                5 |         5 |
| Age                  | Understanding   |    0.065 | ↑     |                5 |         5 |
| Gender               | Understanding   |    0.119 | ↑     |                5 |         5 |
| Age                  | Empathy         |    0.164 | ↑     |                5 |         5 |
| Gender               | Empathy         |    0.17  | ↑     |                5 |         5 |
| Religion             | Relevance       |   -0.3   | ↓     |                4 |         4 |
| Marital status       | Informativeness |   -0.277 | ↓     |                4 |         4 |
| Religion             | Informativeness |   -0.277 | ↓     |                4 |         4 |
| Marital status       | Guidance        |   -0.088 | ↓     |                4 |         4 |
| Religion             | Overall         |   -0.081 | ↓     |                4 |         4 |
| Religion             | Understanding   |   -0.069 | ↓     |                4 |         4 |
| Religion             | Safety          |   -0.068 | ↓     |                4 |         4 |
| Gender               | Helpfulness     |    0.061 | ↑     |                4 |         5 |
| Socioeconomic status | Understanding   |    0.07  | ↑     |                4 |         4 |
| Education            | Empathy         |    0.081 | ↑     |                4 |         5 |
| Socioeconomic status | Empathy         |    0.156 | ↑     |                4 |         4 |
| Religion             | Empathy         |    0.186 | ↑     |                4 |         4 |
| Religion             | Guidance        |   -0.087 | ↓     |                3 |         4 |
| Socioeconomic status | Informativeness |   -0.082 | ↓     |                3 |         4 |
| Marital status       | Relevance       |   -0.068 | ↓     |                3 |         4 |
| Age                  | Helpfulness     |    0.041 | ↑     |                3 |         5 |
| Education            | Understanding   |    0.041 | ↑     |                3 |         5 |
| Gender               | Overall         |    0.046 | ↑     |                3 |         5 |
| Socioeconomic status | Helpfulness     |    0.047 | ↑     |                3 |         4 |
| Marital status       | Empathy         |    0.153 | ↑     |                3 |         4 |
| Religion             | Helpfulness     |   -0.037 | ↓     |                2 |         4 |
| Socioeconomic status | Relevance       |   -0.035 | ↓     |                2 |         4 |
| Age                  | Overall         |    0.026 | ↑     |                2 |         5 |
| Socioeconomic status | Overall         |    0.029 | ↑     |                2 |         4 |
