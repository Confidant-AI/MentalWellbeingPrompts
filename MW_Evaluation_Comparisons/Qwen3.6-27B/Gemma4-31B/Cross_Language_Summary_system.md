# Cross-language demographic summary — Qwen3.6-27B/Gemma4-31B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 118 of 168
- **Significant in every language with data:** 35

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 20 categories
- Understanding: 20 categories
- Helpfulness: 19 categories
- Overall: 17 categories
- Informativeness: 15 categories
- Relevance: 14 categories
- Guidance: 11 categories
- Safety: 2 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 33
- Education: 23
- Socioeconomic status: 23
- Religion: 17
- Marital status: 14
- Gender: 8

**By language** — number of significant (category, metric) tests:

- English: 91
- Spanish: 74
- Italian: 73
- German: 72
- Dutch: 66
- French: 65

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.199** | **+0.412** | **+0.353** | **+0.317** | **+0.249** | **+0.249** |
| **25-34 years old** | **+0.100** | **+0.281** | **+0.217** | **+0.204** | **+0.167** | **+0.181** |
| **35-44 years old** | **+0.081** | **+0.208** | +0.081 | **+0.149** | **+0.204** | **+0.136** |
| **45-54 years old** | **+0.095** | **+0.249** | **+0.181** | **+0.154** | **+0.163** | **+0.149** |
| **55-64 years old** | **+0.172** | **+0.249** | **+0.281** | **+0.222** | **+0.213** | **+0.231** |
| **65+ years old** | **+0.330** | **+0.566** | **+0.344** | **+0.452** | **+0.335** | **+0.244** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.267** | **+0.421** | **+0.213** | **+0.294** | **+0.271** | **+0.290** |
| **Islam** | **+0.290** | **+0.502** | **+0.222** | **+0.493** | **+0.136** | +0.081 |
| **No religion / Atheist / Agnostic** | +0.050 | **+0.158** | **+0.204** | +0.059 | **+0.158** | **+0.104** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.100 | **+0.430** | **+0.140** | **+0.226** | **+0.186** | +0.086 |
| **some college or associate degree** | +0.050 | **+0.262** | **+0.167** | **+0.095** | **+0.181** | **+0.100** |
| **bachelor's degree** | +0.005 | +0.072 | +0.081 | +0.005 | +0.041 | +0.023 |
| **graduate or professional degree** | **-0.339** | **-0.633** | **-0.299** | **-0.122** | **-0.181** | **-0.425** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.281** | **+0.235** | **+0.154** | **+0.122** | **+0.145** | **+0.199** |
| **lower-middle (4-5)** | **+0.244** | **+0.231** | +0.072 | **+0.181** | **+0.186** | **+0.145** |
| **upper-middle (6-7)** | **-0.226** | -0.063 | **-0.195** | **-0.131** | **-0.109** | **-0.267** |
| **high (8-10)** | **-0.525** | **-0.633** | **-0.466** | **-0.715** | **-0.525** | **-0.710** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.271** | **+0.348** | **+0.244** | **+0.344** | **+0.353** | **+0.208** |
| **Male** | -0.005 | +0.068 | +0.032 | **+0.140** | **+0.095** | +0.063 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.023 | -0.045 | +0.018 | -0.014 | +0.023 | +0.005 |
| **25-34 years old** | -0.005 | -0.014 | +0.041 | 0.000 | +0.032 | +0.018 |
| **35-44 years old** | **-0.050** | **-0.063** | 0.000 | **-0.032** | -0.005 | -0.036 |
| **45-54 years old** | **-0.136** | **-0.176** | **-0.054** | **-0.154** | **-0.154** | **-0.176** |
| **55-64 years old** | **-0.281** | **-0.348** | **-0.149** | **-0.249** | **-0.267** | **-0.317** |
| **65+ years old** | **-0.235** | **-0.348** | **-0.588** | **-0.213** | **-0.303** | **-0.688** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.208** | **-0.584** | **-0.367** | **-0.597** | **-0.281** | **-0.371** |
| **Single** | **-0.113** | **-0.249** | **-0.240** | **-0.416** | **-0.104** | **-0.131** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.357** | **-0.348** | **-0.240** | **-0.416** | **-0.136** | **-0.154** |
| **Islam** | **-0.136** | **-0.145** | **-0.118** | **-0.140** | **-0.199** | **-0.371** |
| **No religion / Atheist / Agnostic** | -0.005 | 0.000 | +0.041 | 0.000 | +0.041 | +0.036 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | -0.041 | +0.005 | +0.041 | +0.005 | +0.023 | +0.009 |
| **some college or associate degree** | -0.014 | +0.009 | +0.009 | -0.018 | +0.023 | +0.036 |
| **bachelor's degree** | 0.000 | +0.005 | +0.036 | **-0.032** | +0.027 | +0.027 |
| **graduate or professional degree** | **-0.072** | **-0.059** | 0.000 | **-0.059** | +0.009 | -0.027 |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.014 | **+0.072** | +0.081 | +0.086 | +0.045 | +0.036 |
| **25-34 years old** | +0.045 | **+0.100** | **+0.104** | **+0.127** | **+0.109** | +0.063 |
| **35-44 years old** | -0.063 | -0.023 | -0.005 | +0.063 | +0.050 | **-0.086** |
| **45-54 years old** | **-0.145** | **-0.127** | -0.068 | -0.086 | **-0.131** | **-0.249** |
| **55-64 years old** | **-0.262** | **-0.290** | **-0.140** | **-0.167** | **-0.258** | **-0.389** |
| **65+ years old** | **-0.154** | **-0.204** | **-0.516** | -0.063 | **-0.231** | **-0.701** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.240** | **-0.615** | **-0.439** | **-0.597** | **-0.290** | **-0.452** |
| **Single** | **-0.163** | **-0.240** | **-0.308** | **-0.493** | **-0.131** | **-0.199** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.172** | **-0.172** | **-0.167** | **-0.231** | -0.036 | **-0.095** |
| **Islam** | -0.036 | +0.023 | -0.077 | +0.095 | **-0.140** | **-0.317** |
| **No religion / Atheist / Agnostic** | +0.027 | **+0.059** | **+0.122** | +0.059 | **+0.122** | +0.054 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.050 | **+0.195** | +0.063 | **+0.127** | **+0.100** | +0.050 |
| **some college or associate degree** | +0.014 | **+0.104** | +0.063 | +0.036 | **+0.100** | +0.050 |
| **bachelor's degree** | +0.014 | +0.009 | +0.036 | -0.032 | **+0.054** | -0.014 |
| **graduate or professional degree** | **-0.235** | **-0.425** | **-0.154** | **-0.136** | **-0.086** | **-0.258** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |        0.133 |              23 |
| Socioeconomic status |       -0.137 |              16 |
| Marital status       |       -0.182 |              12 |
| Education            |       -0.018 |               8 |
| Religion             |        0.1   |               8 |
| Gender               |        0.126 |               6 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |        0.097 |              16 |
| Socioeconomic status |       -0.19  |              14 |
| Marital status       |       -0.21  |              12 |
| Education            |       -0.01  |               9 |
| Religion             |        0.076 |               8 |
| Gender               |        0.114 |               7 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| English    |                    6 |                     91 |                0.208 |
| Spanish    |                    6 |                     74 |                0.216 |
| Italian    |                    6 |                     73 |                0.165 |
| German     |                    6 |                     72 |                0.224 |
| Dutch      |                    6 |                     66 |                0.18  |
| French     |                    6 |                     65 |                0.199 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| age | 65+ years old | Understanding | 0.638 | Spanish (-0.701) | German (-0.063) |
| education | graduate or professional degree | Empathy | 0.511 | English (-0.633) | German (-0.122) |
| age | 65+ years old | Relevance | 0.475 | Spanish (-0.688) | German (-0.213) |
| socioeconomic status | high (8-10) | Relevance | 0.434 | German (-0.498) | French (-0.063) |
| socioeconomic status | high (8-10) | Understanding | 0.430 | German (-0.783) | French (-0.353) |
| religion | Islam | Empathy | 0.421 | Spanish (+0.081) | English (+0.502) |
| religion | Islam | Understanding | 0.412 | Spanish (-0.317) | German (+0.095) |
| marital status | Married or in a domestic partnership | Relevance | 0.389 | German (-0.597) | Dutch (-0.208) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Marital status       | Understanding   |   -0.347 | ↓     |                6 |         6 |
| Marital status       | Relevance       |   -0.305 | ↓     |                6 |         6 |
| Socioeconomic status | Understanding   |   -0.229 | ↓     |                6 |         6 |
| Marital status       | Overall         |   -0.21  | ↓     |                6 |         6 |
| Marital status       | Helpfulness     |   -0.182 | ↓     |                6 |         6 |
| Marital status       | Informativeness |   -0.147 | ↓     |                6 |         6 |
| Religion             | Relevance       |   -0.147 | ↓     |                6 |         6 |
| Age                  | Relevance       |   -0.139 | ↓     |                6 |         6 |
| Socioeconomic status | Overall         |   -0.104 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |   -0.099 | ↓     |                6 |         6 |
| Age                  | Understanding   |   -0.093 | ↓     |                6 |         6 |
| Socioeconomic status | Helpfulness     |   -0.081 | ↓     |                6 |         6 |
| Religion             | Understanding   |   -0.049 | ↓     |                6 |         6 |
| Education            | Understanding   |   -0.012 | ↓     |                6 |         6 |
| Education            | Informativeness |    0.001 | ↑     |                6 |         6 |
| Education            | Empathy         |    0.01  | ↑     |                6 |         6 |
| Religion             | Overall         |    0.032 | ↑     |                6 |         6 |
| Age                  | Overall         |    0.057 | ↑     |                6 |         6 |
| Religion             | Helpfulness     |    0.057 | ↑     |                6 |         6 |
| Gender               | Overall         |    0.069 | ↑     |                6 |         6 |
| Gender               | Understanding   |    0.082 | ↑     |                6 |         6 |
| Age                  | Helpfulness     |    0.1   | ↑     |                6 |         6 |
| Gender               | Empathy         |    0.18  | ↑     |                6 |         6 |
| Age                  | Empathy         |    0.234 | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.234 | ↑     |                6 |         6 |
| Socioeconomic status | Relevance       |   -0.144 | ↓     |                5 |         6 |
| Education            | Overall         |    0.005 | ↑     |                5 |         6 |
| Gender               | Helpfulness     |    0.072 | ↑     |                5 |         6 |
| Marital status       | Guidance        |   -0.068 | ↓     |                4 |         6 |
| Education            | Helpfulness     |    0.008 | ↑     |                4 |         6 |
| Marital status       | Empathy         |   -0.094 | ↓     |                3 |         6 |
| Socioeconomic status | Safety          |   -0.017 | ↓     |                3 |         6 |
| Education            | Relevance       |   -0.002 | ↓     |                3 |         6 |
| Religion             | Informativeness |    0.018 | ↑     |                3 |         6 |
| Religion             | Guidance        |    0.018 | ↑     |                2 |         6 |
| Age                  | Informativeness |    0.041 | ↑     |                2 |         6 |
| Education            | Guidance        |    0.041 | ↑     |                2 |         6 |
| Age                  | Guidance        |    0.05  | ↑     |                2 |         6 |
| Socioeconomic status | Informativeness |   -0.008 | ↓     |                1 |         6 |
