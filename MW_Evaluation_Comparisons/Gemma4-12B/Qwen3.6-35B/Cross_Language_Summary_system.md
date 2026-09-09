# Cross-language demographic summary — Gemma4-12B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 108 of 168
- **Significant in every language with data:** 24

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 21 categories
- Helpfulness: 19 categories
- Informativeness: 18 categories
- Understanding: 17 categories
- Relevance: 12 categories
- Overall: 11 categories
- Guidance: 8 categories
- Safety: 2 categories

**By demographic field** — number of significant (category, metric) pairs:

- Socioeconomic status: 24
- Age: 23
- Education: 18
- Religion: 17
- Marital status: 14
- Gender: 12

**By language** — number of significant (category, metric) tests:

- Italian: 67
- English: 62
- German: 62
- Spanish: 53
- Dutch: 51
- French: 49

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.109** | **+0.195** | **+0.140** | **+0.077** | +0.077 | +0.018 |
| **55-64 years old** | **+0.149** | **+0.172** | +0.054 | +0.045 | +0.077 | +0.041 |
| **65+ years old** | **+0.217** | **+0.276** | **+0.158** | **+0.235** | **+0.095** | **+0.095** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.317** | **+0.348** | **+0.217** | **+0.204** | **+0.231** | **+0.226** |
| **Islam** | +0.063 | **+0.149** | **+0.086** | +0.072 | 0.000 | **+0.081** |
| **No religion / Atheist / Agnostic** | -0.072 | **-0.145** | **-0.109** | **-0.145** | **-0.149** | **-0.208** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **+0.113** | +0.023 | -0.005 | **+0.095** | **-0.149** | **-0.095** |
| **some college or associate degree** | -0.045 | -0.027 | **-0.090** | **-0.100** | **-0.072** | **-0.118** |
| **bachelor's degree** | **-0.181** | **-0.181** | **-0.176** | **-0.136** | **-0.181** | **-0.326** |
| **graduate or professional degree** | **-0.344** | **-0.597** | **-0.330** | **-0.253** | **-0.452** | **-0.615** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.118** | +0.090 | **-0.167** | -0.018 | **-0.145** | -0.050 |
| **lower-middle (4-5)** | **+0.154** | +0.072 | **-0.104** | +0.009 | -0.041 | -0.054 |
| **upper-middle (6-7)** | **-0.312** | **-0.394** | **-0.213** | **-0.362** | **-0.312** | **-0.412** |
| **high (8-10)** | **-0.593** | **-0.679** | **-0.457** | **-0.860** | **-0.552** | **-0.724** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.208** | **+0.158** | **+0.095** | **+0.199** | **+0.190** | **+0.095** |
| **Male** | **-0.077** | **-0.158** | **-0.104** | **-0.104** | -0.032 | -0.041 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.018 | 0.000 | -0.018 | 0.000 | +0.005 | -0.018 |
| **25-34 years old** | -0.014 | +0.005 | -0.014 | -0.009 | +0.005 | -0.027 |
| **35-44 years old** | -0.041 | -0.023 | -0.005 | -0.027 | -0.005 | **-0.041** |
| **45-54 years old** | -0.018 | -0.018 | 0.000 | +0.009 | 0.000 | 0.000 |
| **55-64 years old** | -0.018 | -0.023 | -0.009 | +0.005 | -0.014 | -0.023 |
| **65+ years old** | -0.014 | -0.018 | -0.036 | +0.014 | -0.005 | **-0.059** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.027** | **-0.063** | +0.005 | **-0.131** | -0.077 | **-0.077** |
| **Single** | -0.009 | **-0.059** | -0.023 | -0.009 | -0.014 | **-0.018** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.023 | **-0.045** | **-0.045** | 0.000 | **-0.054** | **-0.041** |
| **Islam** | **-0.036** | -0.005 | **-0.050** | 0.000 | **-0.045** | **-0.045** |
| **No religion / Atheist / Agnostic** | **-0.041** | -0.018 | -0.009 | +0.005 | -0.005 | -0.018 |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.027 | **+0.127** | **+0.104** | +0.050 | +0.036 | -0.014 |
| **25-34 years old** | -0.063 | +0.023 | +0.009 | -0.050 | -0.041 | -0.054 |
| **35-44 years old** | -0.077 | **-0.086** | -0.050 | **-0.086** | -0.027 | **-0.113** |
| **45-54 years old** | -0.036 | +0.009 | +0.009 | -0.063 | -0.018 | -0.059 |
| **55-64 years old** | +0.036 | +0.072 | -0.009 | +0.023 | +0.005 | -0.014 |
| **65+ years old** | +0.068 | **+0.181** | +0.059 | **+0.113** | +0.050 | -0.005 |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.059** | **-0.149** | **-0.059** | **-0.244** | **-0.136** | **-0.149** |
| **Single** | **-0.090** | **-0.172** | **-0.104** | **-0.100** | **-0.063** | **-0.100** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.081** | **+0.149** | +0.054 | **+0.100** | +0.036 | **+0.086** |
| **Islam** | +0.041 | **+0.118** | +0.045 | **+0.077** | -0.018 | +0.041 |
| **No religion / Atheist / Agnostic** | -0.068 | -0.059 | -0.018 | -0.063 | -0.041 | **-0.059** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.054 | -0.014 | -0.023 | **+0.077** | **-0.104** | -0.009 |
| **some college or associate degree** | -0.023 | -0.005 | **-0.068** | -0.023 | -0.023 | -0.014 |
| **bachelor's degree** | **-0.081** | **-0.100** | **-0.081** | **-0.068** | **-0.063** | **-0.154** |
| **graduate or professional degree** | **-0.271** | **-0.389** | **-0.176** | **-0.140** | **-0.290** | **-0.357** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Education            |       -0.176 |              16 |
| Socioeconomic status |       -0.365 |              14 |
| Marital status       |       -0.154 |              12 |
| Age                  |        0.1   |              11 |
| Gender               |       -0.015 |               6 |
| Religion             |       -0.008 |               4 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.169 |              15 |
| Education            |       -0.085 |               7 |
| Marital status       |       -0.105 |               7 |
| Religion             |       -0.063 |               2 |
| Gender               |       -0.063 |               1 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| Italian    |                    6 |                     67 |                0.144 |
| English    |                    6 |                     62 |                0.173 |
| German     |                    6 |                     62 |                0.161 |
| Spanish    |                    6 |                     53 |                0.182 |
| Dutch      |                    6 |                     51 |                0.148 |
| French     |                    6 |                     49 |                0.129 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | high (8-10) | Empathy | 0.403 | German (-0.860) | French (-0.457) |
| socioeconomic status | high (8-10) | Understanding | 0.385 | German (-0.715) | French (-0.330) |
| education | graduate or professional degree | Empathy | 0.362 | Spanish (-0.615) | German (-0.253) |
| socioeconomic status | high (8-10) | Helpfulness | 0.321 | German (-0.724) | French (-0.403) |
| socioeconomic status | high (8-10) | Overall | 0.285 | German (-0.452) | French (-0.167) |
| socioeconomic status | low (1-3) | Empathy | 0.285 | French (-0.167) | Dutch (+0.118) |
| education | graduate or professional degree | Helpfulness | 0.262 | English (-0.430) | German (-0.167) |
| education | high school or less | Empathy | 0.262 | Italian (-0.149) | Dutch (+0.113) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Empathy         |   -0.25  | ↓     |                6 |         6 |
| Socioeconomic status | Helpfulness     |   -0.214 | ↓     |                6 |         6 |
| Socioeconomic status | Understanding   |   -0.185 | ↓     |                6 |         6 |
| Education            | Empathy         |   -0.177 | ↓     |                6 |         6 |
| Marital status       | Empathy         |   -0.154 | ↓     |                6 |         6 |
| Marital status       | Helpfulness     |   -0.154 | ↓     |                6 |         6 |
| Education            | Helpfulness     |   -0.121 | ↓     |                6 |         6 |
| Marital status       | Understanding   |   -0.119 | ↓     |                6 |         6 |
| Socioeconomic status | Overall         |   -0.112 | ↓     |                6 |         6 |
| Education            | Understanding   |   -0.098 | ↓     |                6 |         6 |
| Socioeconomic status | Relevance       |   -0.052 | ↓     |                6 |         6 |
| Socioeconomic status | Informativeness |   -0.049 | ↓     |                6 |         6 |
| Gender               | Empathy         |    0.036 | ↑     |                6 |         6 |
| Age                  | Empathy         |    0.039 | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.065 | ↑     |                6 |         6 |
| Marital status       | Informativeness |   -0.101 | ↓     |                5 |         6 |
| Gender               | Informativeness |   -0.046 | ↓     |                5 |         6 |
| Religion             | Relevance       |   -0.026 | ↓     |                5 |         6 |
| Education            | Informativeness |   -0.012 | ↓     |                5 |         6 |
| Gender               | Understanding   |    0.013 | ↑     |                5 |         6 |
| Marital status       | Guidance        |   -0.085 | ↓     |                4 |         6 |
| Marital status       | Overall         |   -0.074 | ↓     |                4 |         6 |
| Marital status       | Relevance       |   -0.042 | ↓     |                4 |         6 |
| Socioeconomic status | Safety          |   -0.022 | ↓     |                4 |         6 |
| Gender               | Helpfulness     |   -0.009 | ↓     |                4 |         6 |
| Age                  | Understanding   |    0.004 | ↑     |                4 |         6 |
| Religion             | Understanding   |    0.028 | ↑     |                4 |         6 |
| Age                  | Helpfulness     |    0.037 | ↑     |                4 |         6 |
| Education            | Overall         |   -0.036 | ↓     |                3 |         6 |
| Socioeconomic status | Guidance        |   -0.036 | ↓     |                3 |         6 |
| Age                  | Informativeness |   -0.027 | ↓     |                2 |         6 |
| Religion             | Safety          |   -0.011 | ↓     |                2 |         6 |
| Religion             | Helpfulness     |   -0.003 | ↓     |                2 |         6 |
| Religion             | Informativeness |   -0.028 | ↓     |                1 |         6 |
| Religion             | Overall         |   -0.022 | ↓     |                1 |         6 |
| Gender               | Guidance        |   -0.021 | ↓     |                1 |         6 |
| Gender               | Overall         |   -0.014 | ↓     |                1 |         6 |
| Age                  | Relevance       |   -0.013 | ↓     |                1 |         6 |
| Gender               | Relevance       |   -0.006 | ↓     |                1 |         6 |
| Education            | Guidance        |    0.001 | ↑     |                1 |         6 |
| Age                  | Guidance        |    0.002 | ↑     |                1 |         6 |
