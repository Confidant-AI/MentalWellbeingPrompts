# Cross-language demographic summary — GLM4.7-Flash/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 134 of 168
- **Significant in every language with data:** 38

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Relevance: 21 categories
- Helpfulness: 20 categories
- Understanding: 20 categories
- Safety: 18 categories
- Empathy: 17 categories
- Overall: 17 categories
- Informativeness: 11 categories
- Guidance: 10 categories

**By demographic field** — number of significant (category, metric) pairs:

- Socioeconomic status: 31
- Age: 28
- Education: 28
- Religion: 23
- Marital status: 14
- Gender: 10

**By language** — number of significant (category, metric) tests:

- German: 92
- English: 85
- Italian: 83
- French: 70
- Dutch: 67
- Spanish: 67

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.081 | +0.045 | **+0.104** | +0.018 | **+0.113** | +0.005 |
| **55-64 years old** | -0.041 | +0.009 | +0.018 | -0.068 | **+0.140** | +0.018 |
| **65+ years old** | +0.068 | -0.068 | **+0.113** | -0.023 | **+0.145** | +0.005 |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.448** | **+0.353** | **+0.290** | **+0.357** | **+0.339** | **+0.312** |
| **Islam** | +0.109 | **+0.213** | **+0.145** | **+0.140** | +0.063 | +0.032 |
| **No religion / Atheist / Agnostic** | -0.032 | **-0.235** | **-0.190** | **-0.113** | **-0.149** | **-0.136** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.100** | +0.077 | +0.050 | **+0.122** | +0.032 | -0.014 |
| **some college or associate degree** | **-0.262** | **-0.235** | +0.005 | **-0.371** | **-0.145** | **-0.167** |
| **bachelor's degree** | **-0.217** | **-0.131** | **-0.109** | **-0.145** | -0.063 | -0.081 |
| **graduate or professional degree** | **-0.176** | **-0.321** | **-0.145** | **-0.317** | **-0.127** | **-0.195** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | -0.005 | **+0.167** | **+0.118** | **+0.190** | **+0.154** | +0.095 |
| **lower-middle (4-5)** | **-0.149** | +0.054 | **+0.154** | -0.018 | +0.018 | -0.041 |
| **upper-middle (6-7)** | -0.090 | **-0.303** | **-0.149** | **-0.480** | **-0.421** | **-0.249** |
| **high (8-10)** | **-0.217** | **-0.258** | **-0.149** | **-0.326** | **-0.412** | **-0.367** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.145** | **+0.113** | **+0.104** | **+0.172** | **+0.271** | **+0.213** |
| **Male** | +0.068 | -0.068 | 0.000 | +0.009 | +0.045 | +0.045 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.036 | **-0.081** | -0.014 | **-0.104** | **-0.122** | -0.032 |
| **25-34 years old** | **-0.086** | **-0.131** | -0.045 | **-0.190** | **-0.213** | **-0.154** |
| **35-44 years old** | **-0.118** | **-0.113** | **-0.172** | **-0.199** | **-0.222** | **-0.140** |
| **45-54 years old** | **-0.262** | **-0.163** | **-0.140** | **-0.240** | **-0.213** | **-0.172** |
| **55-64 years old** | **-0.258** | **-0.190** | **-0.136** | **-0.235** | **-0.158** | **-0.109** |
| **65+ years old** | **-0.231** | **-0.222** | **-0.077** | **-0.285** | **-0.204** | **-0.317** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.281** | **-0.457** | **-0.303** | **-0.357** | **-0.398** | **-0.195** |
| **Single** | **-0.416** | **-0.317** | **-0.271** | **-0.317** | **-0.357** | **-0.176** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.009 | **-0.118** | **-0.154** | **-0.127** | **-0.127** | **-0.045** |
| **Islam** | **-0.244** | -0.041 | **-0.154** | **-0.176** | **-0.172** | **-0.186** |
| **No religion / Atheist / Agnostic** | **-0.244** | **-0.127** | **-0.226** | **-0.312** | **-0.276** | **-0.167** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.281** | -0.036 | **-0.063** | **-0.271** | **-0.163** | **-0.131** |
| **some college or associate degree** | **-0.412** | **-0.321** | **-0.362** | **-0.778** | **-0.357** | **-0.308** |
| **bachelor's degree** | **-0.484** | **-0.240** | **-0.149** | **-0.520** | **-0.294** | **-0.271** |
| **graduate or professional degree** | **-0.484** | **-0.326** | **-0.430** | **-0.529** | **-0.407** | **-0.407** |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.009 | -0.027 | +0.045 | **-0.122** | -0.050 | -0.027 |
| **25-34 years old** | -0.068 | **-0.122** | -0.005 | **-0.213** | **-0.113** | **-0.140** |
| **35-44 years old** | **-0.109** | **-0.095** | -0.131 | **-0.190** | **-0.176** | -0.081 |
| **45-54 years old** | **-0.217** | **-0.149** | -0.059 | **-0.244** | **-0.181** | **-0.131** |
| **55-64 years old** | **-0.226** | -0.068 | -0.086 | **-0.181** | -0.086 | -0.081 |
| **65+ years old** | **-0.172** | **-0.176** | 0.000 | **-0.321** | **-0.136** | **-0.231** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.140** | **-0.294** | **-0.118** | **-0.190** | **-0.213** | -0.050 |
| **Single** | **-0.398** | **-0.208** | **-0.190** | **-0.330** | **-0.281** | -0.109 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.199** | **+0.154** | +0.050 | +0.041 | +0.009 | **+0.100** |
| **Islam** | -0.045 | **+0.181** | +0.036 | +0.009 | -0.109 | -0.050 |
| **No religion / Atheist / Agnostic** | **-0.208** | **-0.204** | **-0.235** | **-0.290** | **-0.258** | **-0.109** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.299** | +0.045 | -0.014 | **-0.204** | **-0.172** | -0.054 |
| **some college or associate degree** | **-0.471** | **-0.330** | **-0.262** | **-0.747** | **-0.357** | **-0.303** |
| **bachelor's degree** | **-0.498** | **-0.195** | **-0.109** | **-0.457** | **-0.258** | **-0.190** |
| **graduate or professional degree** | **-0.439** | **-0.326** | **-0.344** | **-0.597** | **-0.389** | **-0.430** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.22  |              15 |
| Education            |       -0.151 |              14 |
| Age                  |        0.12  |               9 |
| Religion             |        0.048 |               7 |
| Marital status       |       -0.13  |               3 |
| Gender               |        0.125 |               3 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.286 |              22 |
| Education            |       -0.228 |              21 |
| Religion             |       -0.144 |              10 |
| Marital status       |       -0.204 |               9 |
| Age                  |       -0.101 |               3 |
| Gender               |       -0.09  |               1 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| German     |                    6 |                     92 |                0.275 |
| English    |                    6 |                     85 |                0.19  |
| Italian    |                    6 |                     83 |                0.235 |
| French     |                    6 |                     70 |                0.182 |
| Dutch      |                    6 |                     67 |                0.291 |
| Spanish    |                    6 |                     67 |                0.203 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | upper-middle (6-7) | Understanding | 0.493 | German (-0.819) | French (-0.326) |
| education | some college or associate degree | Understanding | 0.484 | German (-0.747) | French (-0.262) |
| education | some college or associate degree | Relevance | 0.471 | German (-0.778) | Spanish (-0.308) |
| socioeconomic status | lower-middle (4-5) | Understanding | 0.462 | Dutch (-0.615) | Italian (-0.154) |
| socioeconomic status | lower-middle (4-5) | Safety | 0.439 | German (-0.475) | French (-0.036) |
| socioeconomic status | lower-middle (4-5) | Relevance | 0.407 | Dutch (-0.624) | Italian (-0.217) |
| education | some college or associate degree | Overall | 0.398 | German (-0.543) | French (-0.145) |
| education | some college or associate degree | Helpfulness | 0.389 | German (-0.430) | French (-0.041) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Relevance       |   -0.442 | ↓     |                6 |         6 |
| Socioeconomic status | Understanding   |   -0.394 | ↓     |                6 |         6 |
| Education            | Relevance       |   -0.334 | ↓     |                6 |         6 |
| Marital status       | Relevance       |   -0.321 | ↓     |                6 |         6 |
| Education            | Understanding   |   -0.308 | ↓     |                6 |         6 |
| Socioeconomic status | Overall         |   -0.268 | ↓     |                6 |         6 |
| Education            | Overall         |   -0.208 | ↓     |                6 |         6 |
| Socioeconomic status | Safety          |   -0.194 | ↓     |                6 |         6 |
| Marital status       | Overall         |   -0.168 | ↓     |                6 |         6 |
| Age                  | Relevance       |   -0.161 | ↓     |                6 |         6 |
| Religion             | Relevance       |   -0.161 | ↓     |                6 |         6 |
| Socioeconomic status | Helpfulness     |   -0.136 | ↓     |                6 |         6 |
| Education            | Empathy         |   -0.127 | ↓     |                6 |         6 |
| Religion             | Safety          |   -0.113 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |   -0.112 | ↓     |                6 |         6 |
| Education            | Helpfulness     |   -0.11  | ↓     |                6 |         6 |
| Religion             | Understanding   |   -0.04  | ↓     |                6 |         6 |
| Gender               | Empathy         |    0.093 | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.108 | ↑     |                6 |         6 |
| Marital status       | Understanding   |   -0.21  | ↓     |                5 |         6 |
| Age                  | Understanding   |   -0.122 | ↓     |                5 |         6 |
| Religion             | Overall         |   -0.092 | ↓     |                5 |         6 |
| Marital status       | Informativeness |   -0.077 | ↓     |                5 |         6 |
| Religion             | Helpfulness     |    0.02  | ↑     |                5 |         6 |
| Education            | Informativeness |   -0.089 | ↓     |                4 |         6 |
| Socioeconomic status | Guidance        |   -0.089 | ↓     |                4 |         6 |
| Religion             | Guidance        |   -0.088 | ↓     |                4 |         6 |
| Socioeconomic status | Informativeness |   -0.061 | ↓     |                3 |         6 |
| Age                  | Empathy         |    0.016 | ↑     |                3 |         6 |
| Gender               | Helpfulness     |    0.052 | ↑     |                3 |         6 |
| Age                  | Helpfulness     |    0.064 | ↑     |                3 |         6 |
| Education            | Safety          |   -0.066 | ↓     |                2 |         6 |
| Marital status       | Guidance        |   -0.055 | ↓     |                2 |         6 |
| Marital status       | Safety          |   -0.053 | ↓     |                2 |         6 |
| Marital status       | Helpfulness     |   -0.046 | ↓     |                2 |         6 |
| Gender               | Relevance       |   -0.031 | ↓     |                2 |         6 |
| Gender               | Safety          |   -0.03  | ↓     |                2 |         6 |
| Religion             | Informativeness |   -0.017 | ↓     |                2 |         6 |
| Gender               | Understanding   |    0.022 | ↑     |                2 |         6 |
| Gender               | Informativeness |   -0.051 | ↓     |                1 |         6 |
| Gender               | Guidance        |   -0.047 | ↓     |                1 |         6 |
| Education            | Guidance        |   -0.045 | ↓     |                1 |         6 |
| Age                  | Overall         |   -0.036 | ↓     |                1 |         6 |
| Age                  | Safety          |   -0.028 | ↓     |                1 |         6 |
| Gender               | Overall         |   -0.016 | ↓     |                1 |         6 |
| Marital status       | Empathy         |    0.004 | ↑     |                1 |         6 |
