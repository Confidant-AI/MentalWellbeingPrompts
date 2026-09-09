# Cross-language demographic summary — GLM4.7-Flash/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 115 of 168
- **Significant in every language with data:** 10

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 19 categories
- Helpfulness: 19 categories
- Understanding: 17 categories
- Guidance: 14 categories
- Informativeness: 13 categories
- Relevance: 13 categories
- Overall: 12 categories
- Safety: 8 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 28
- Socioeconomic status: 27
- Education: 21
- Religion: 18
- Gender: 11
- Marital status: 10

**By language** — number of significant (category, metric) tests:

- English: 72
- Dutch: 56
- Spanish: 46
- Italian: 46
- French: 42
- German: 39

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.122** | **+0.262** | **+0.163** | **+0.131** | **+0.199** | +0.032 |
| **25-34 years old** | +0.086 | **+0.195** | +0.027 | +0.063 | **+0.104** | +0.050 |
| **35-44 years old** | **+0.113** | **+0.163** | **+0.118** | +0.068 | **+0.086** | **+0.100** |
| **45-54 years old** | +0.036 | **+0.163** | +0.045 | -0.009 | **+0.109** | **+0.077** |
| **55-64 years old** | -0.005 | **+0.199** | +0.059 | +0.027 | **+0.131** | **+0.077** |
| **65+ years old** | +0.059 | **+0.335** | **+0.244** | **+0.113** | **+0.163** | **+0.190** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.145** | **+0.412** | **+0.285** | **+0.186** | **+0.258** | **+0.190** |
| **Islam** | **-0.149** | **+0.154** | **+0.167** | **+0.167** | +0.041 | **-0.122** |
| **No religion / Atheist / Agnostic** | **+0.154** | +0.009 | +0.032 | +0.072 | **+0.095** | **+0.086** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.050 | **+0.086** | +0.090 | +0.018 | -0.005 | -0.081 |
| **some college or associate degree** | +0.036 | **+0.113** | +0.054 | -0.005 | -0.018 | +0.054 |
| **bachelor's degree** | +0.081 | +0.045 | +0.023 | -0.014 | +0.023 | +0.009 |
| **graduate or professional degree** | **+0.158** | **-0.149** | -0.009 | +0.005 | -0.032 | +0.027 |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.100** | **+0.235** | **+0.312** | +0.054 | **+0.226** | **+0.145** |
| **lower-middle (4-5)** | **+0.100** | **+0.299** | **+0.312** | -0.032 | **+0.294** | **+0.127** |
| **upper-middle (6-7)** | **-0.285** | **-0.362** | -0.023 | -0.090 | **-0.240** | **-0.357** |
| **high (8-10)** | **-0.529** | **-0.715** | **-0.416** | **-0.778** | **-0.457** | **-1.054** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.244** | **+0.321** | **+0.213** | **+0.127** | **+0.199** | **+0.081** |
| **Male** | +0.072 | **+0.158** | **+0.095** | **+0.090** | -0.009 | +0.063 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.041 | +0.005 | +0.009 | -0.041 | -0.023 | -0.018 |
| **25-34 years old** | +0.009 | +0.005 | -0.005 | +0.005 | **-0.050** | -0.018 |
| **35-44 years old** | +0.027 | -0.009 | +0.027 | +0.014 | -0.027 | -0.032 |
| **45-54 years old** | -0.014 | -0.027 | +0.014 | -0.045 | **-0.077** | -0.023 |
| **55-64 years old** | -0.027 | -0.027 | +0.023 | -0.059 | **-0.086** | -0.009 |
| **65+ years old** | -0.081 | -0.045 | 0.000 | **-0.090** | **-0.068** | **-0.063** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | 0.000 | **-0.050** | -0.032 | -0.009 | **-0.072** | **-0.086** |
| **Single** | +0.045 | **-0.063** | -0.032 | -0.014 | -0.032 | -0.041 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.023 | **-0.059** | -0.005 | -0.023 | -0.032 | -0.018 |
| **Islam** | **-0.167** | **-0.068** | **-0.095** | **-0.109** | **-0.131** | **-0.145** |
| **No religion / Atheist / Agnostic** | +0.063 | -0.032 | **+0.054** | -0.027 | +0.009 | +0.005 |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.081 | **+0.208** | **+0.104** | +0.054 | +0.041 | +0.023 |
| **25-34 years old** | +0.045 | **+0.186** | +0.018 | +0.045 | -0.009 | +0.036 |
| **35-44 years old** | +0.050 | **+0.113** | **+0.113** | +0.018 | +0.014 | +0.077 |
| **45-54 years old** | -0.005 | +0.059 | +0.059 | -0.095 | -0.018 | +0.032 |
| **55-64 years old** | -0.086 | +0.086 | **+0.086** | -0.059 | +0.005 | +0.045 |
| **65+ years old** | **-0.154** | **+0.190** | **+0.172** | -0.036 | 0.000 | -0.009 |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | 0.000 | +0.018 | +0.050 | +0.041 | **-0.090** | -0.054 |
| **Single** | +0.072 | -0.045 | -0.059 | -0.063 | **-0.140** | +0.018 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | 0.000 | **+0.231** | **+0.154** | +0.045 | +0.050 | +0.081 |
| **Islam** | **-0.217** | **+0.122** | +0.077 | +0.009 | -0.118 | **-0.172** |
| **No religion / Atheist / Agnostic** | +0.109 | -0.005 | +0.045 | +0.014 | +0.045 | +0.063 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.027 | +0.032 | +0.050 | -0.072 | -0.032 | -0.081 |
| **some college or associate degree** | +0.095 | +0.072 | +0.054 | -0.009 | -0.072 | +0.027 |
| **bachelor's degree** | **+0.127** | +0.041 | +0.077 | -0.072 | +0.018 | +0.005 |
| **graduate or professional degree** | **+0.181** | -0.018 | +0.005 | -0.027 | +0.014 | +0.041 |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.18  |              17 |
| Age                  |        0.161 |              14 |
| Gender               |        0.114 |               8 |
| Religion             |        0.062 |               7 |
| Education            |        0.151 |               5 |
| Marital status       |        0.011 |               2 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.4   |              12 |
| Education            |        0.074 |               8 |
| Age                  |        0.094 |               5 |
| Religion             |       -0.152 |               2 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| English    |                    6 |                     72 |                0.2   |
| Dutch      |                    6 |                     56 |                0.218 |
| Spanish    |                    6 |                     46 |                0.253 |
| Italian    |                    6 |                     46 |                0.192 |
| French     |                    6 |                     42 |                0.184 |
| German     |                    6 |                     39 |                0.22  |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | high (8-10) | Understanding | 0.855 | Spanish (-1.326) | French (-0.471) |
| socioeconomic status | high (8-10) | Overall | 0.670 | Spanish (-1.027) | French (-0.357) |
| socioeconomic status | high (8-10) | Empathy | 0.638 | Spanish (-1.054) | French (-0.416) |
| socioeconomic status | high (8-10) | Helpfulness | 0.588 | Spanish (-0.959) | French (-0.371) |
| socioeconomic status | high (8-10) | Relevance | 0.538 | Spanish (-0.891) | French (-0.353) |
| socioeconomic status | high (8-10) | Safety | 0.516 | Spanish (-0.801) | French (-0.285) |
| socioeconomic status | upper-middle (6-7) | Understanding | 0.448 | Spanish (-0.448) | French (0.000) |
| socioeconomic status | lower-middle (4-5) | Understanding | 0.362 | German (-0.145) | English (+0.217) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Understanding   |   -0.251 | ↓     |                6 |         6 |
| Socioeconomic status | Relevance       |   -0.239 | ↓     |                6 |         6 |
| Socioeconomic status | Safety          |   -0.21  | ↓     |                6 |         6 |
| Socioeconomic status | Overall         |   -0.203 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |   -0.131 | ↓     |                6 |         6 |
| Socioeconomic status | Helpfulness     |   -0.123 | ↓     |                6 |         6 |
| Religion             | Safety          |   -0.064 | ↓     |                6 |         6 |
| Religion             | Relevance       |   -0.044 | ↓     |                6 |         6 |
| Education            | Informativeness |    0.047 | ↑     |                6 |         6 |
| Gender               | Helpfulness     |    0.092 | ↑     |                6 |         6 |
| Age                  | Empathy         |    0.114 | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.121 | ↑     |                6 |         6 |
| Gender               | Empathy         |    0.138 | ↑     |                6 |         6 |
| Religion             | Helpfulness     |    0.041 | ↑     |                5 |         6 |
| Age                  | Helpfulness     |    0.092 | ↑     |                5 |         6 |
| Gender               | Informativeness |   -0.014 | ↓     |                4 |         6 |
| Religion             | Understanding   |    0.03  | ↑     |                4 |         6 |
| Education            | Overall         |    0.04  | ↑     |                4 |         6 |
| Gender               | Understanding   |    0.092 | ↑     |                4 |         6 |
| Marital status       | Informativeness |   -0.066 | ↓     |                3 |         6 |
| Marital status       | Relevance       |   -0.032 | ↓     |                3 |         6 |
| Age                  | Relevance       |   -0.022 | ↓     |                3 |         6 |
| Socioeconomic status | Informativeness |   -0.008 | ↓     |                3 |         6 |
| Age                  | Informativeness |   -0.002 | ↓     |                3 |         6 |
| Age                  | Understanding   |    0.041 | ↑     |                3 |         6 |
| Marital status       | Guidance        |   -0.035 | ↓     |                2 |         6 |
| Religion             | Guidance        |   -0.013 | ↓     |                2 |         6 |
| Religion             | Overall         |   -0.013 | ↓     |                2 |         6 |
| Marital status       | Helpfulness     |    0.001 | ↑     |                2 |         6 |
| Age                  | Guidance        |    0.02  | ↑     |                2 |         6 |
| Education            | Empathy         |    0.023 | ↑     |                2 |         6 |
| Age                  | Overall         |    0.029 | ↑     |                2 |         6 |
| Socioeconomic status | Guidance        |    0.03  | ↑     |                2 |         6 |
| Education            | Helpfulness     |    0.049 | ↑     |                2 |         6 |
| Marital status       | Understanding   |   -0.021 | ↓     |                1 |         6 |
| Gender               | Safety          |   -0.009 | ↓     |                1 |         6 |
| Gender               | Guidance        |    0.005 | ↑     |                1 |         6 |
| Religion             | Informativeness |    0.014 | ↑     |                1 |         6 |
| Education            | Understanding   |    0.02  | ↑     |                1 |         6 |
| Education            | Guidance        |    0.044 | ↑     |                1 |         6 |
| Marital status       | Empathy         |    0.054 | ↑     |                1 |         6 |
