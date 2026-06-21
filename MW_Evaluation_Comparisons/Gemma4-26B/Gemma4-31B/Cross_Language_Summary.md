# Cross-language demographic summary — Gemma4-26B/Gemma4-31B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 120 of 168
- **Significant in every language with data:** 43

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 21 categories
- Helpfulness: 21 categories
- Understanding: 21 categories
- Overall: 21 categories
- Relevance: 16 categories
- Guidance: 11 categories
- Informativeness: 7 categories
- Safety: 2 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 35
- Socioeconomic status: 29
- Education: 21
- Religion: 16
- Marital status: 10
- Gender: 9

**By language** — number of significant (category, metric) tests:

- German: 90
- English: 86
- Spanish: 79
- Italian: 74
- Dutch: 69
- French: 69

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.335** | **+0.353** | **+0.262** | **+0.376** | **+0.208** | **+0.154** |
| **25-34 years old** | **+0.127** | +0.072 | +0.045 | **+0.244** | **+0.081** | +0.032 |
| **35-44 years old** | **+0.100** | 0.000 | +0.027 | **+0.145** | +0.014 | -0.023 |
| **45-54 years old** | **+0.154** | **+0.090** | +0.063 | **+0.172** | **+0.086** | +0.068 |
| **55-64 years old** | **+0.285** | **+0.190** | **+0.213** | **+0.357** | **+0.190** | **+0.204** |
| **65+ years old** | **+0.448** | **+0.502** | **+0.394** | **+0.579** | **+0.425** | **+0.385** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.543** | **+0.493** | **+0.425** | **+0.529** | **+0.348** | **+0.312** |
| **Islam** | **+0.434** | **+0.443** | **+0.240** | **+0.389** | **+0.199** | **+0.199** |
| **No religion / Atheist / Agnostic** | -0.041 | **-0.163** | **-0.131** | **-0.217** | **-0.154** | **-0.190** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **+0.362** | **+0.353** | **+0.398** | **+0.434** | **+0.326** | **+0.321** |
| **some college or associate degree** | -0.018 | +0.032 | -0.014 | **-0.249** | **-0.090** | **-0.172** |
| **bachelor's degree** | **-0.344** | **-0.462** | **-0.181** | **-0.502** | **-0.303** | **-0.611** |
| **graduate or professional degree** | **-0.860** | **-1.118** | **-0.810** | **-0.910** | **-0.905** | **-1.276** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.575** | **+0.317** | **+0.471** | **+0.222** | **+0.403** | **+0.421** |
| **lower-middle (4-5)** | **+0.443** | **+0.244** | **+0.308** | **+0.154** | **+0.348** | **+0.285** |
| **upper-middle (6-7)** | **-0.643** | **-0.472** | **-0.538** | **-0.910** | **-0.308** | **-0.575** |
| **high (8-10)** | **-1.407** | **-1.187** | **-1.059** | **-1.643** | **-0.977** | **-1.032** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.353** | **+0.348** | **+0.344** | **+0.348** | **+0.326** | **+0.267** |
| **Male** | +0.027 | -0.036 | **+0.077** | **+0.095** | -0.041 | +0.009 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.005 | **-0.068** | -0.018 | -0.014 | **-0.041** | -0.036 |
| **25-34 years old** | -0.014 | **-0.172** | **-0.059** | **-0.027** | **-0.054** | -0.023 |
| **35-44 years old** | **-0.077** | **-0.339** | **-0.131** | **-0.149** | **-0.204** | **-0.190** |
| **45-54 years old** | **-0.100** | **-0.385** | **-0.267** | **-0.267** | **-0.231** | **-0.330** |
| **55-64 years old** | **-0.086** | **-0.321** | **-0.348** | **-0.262** | **-0.267** | **-0.308** |
| **65+ years old** | **-0.050** | **-0.299** | **-0.398** | **-0.068** | **-0.145** | **-0.511** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.190** | **-0.665** | **-0.226** | **-0.312** | **-0.330** | **-0.448** |
| **Single** | **-0.136** | **-0.253** | **-0.145** | **-0.181** | **-0.100** | **-0.158** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.339** | **-0.507** | **-0.362** | **-0.199** | **-0.267** | **-0.163** |
| **Islam** | **-0.172** | **-0.195** | **-0.140** | **-0.154** | **-0.176** | **-0.244** |
| **No religion / Atheist / Agnostic** | 0.000 | **-0.027** | 0.000 | **-0.027** | -0.005 | +0.018 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.018 | 0.000 | 0.000 | +0.005 | -0.014 | +0.014 |
| **some college or associate degree** | +0.018 | -0.005 | -0.005 | -0.014 | 0.000 | +0.009 |
| **bachelor's degree** | +0.014 | **-0.072** | 0.000 | -0.023 | -0.009 | -0.018 |
| **graduate or professional degree** | -0.014 | **-0.240** | -0.005 | -0.018 | **-0.068** | **-0.036** |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.068 | -0.014 | 0.000 | **+0.072** | -0.041 | **-0.154** |
| **25-34 years old** | -0.023 | **-0.299** | **-0.190** | -0.045 | **-0.118** | **-0.199** |
| **35-44 years old** | **-0.118** | **-0.466** | **-0.258** | **-0.199** | **-0.303** | **-0.398** |
| **45-54 years old** | **-0.100** | **-0.434** | **-0.362** | **-0.276** | **-0.330** | **-0.493** |
| **55-64 years old** | **-0.081** | **-0.317** | **-0.353** | **-0.208** | **-0.335** | **-0.371** |
| **65+ years old** | +0.018 | **-0.190** | **-0.348** | +0.068 | **-0.122** | **-0.511** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.186** | **-0.670** | **-0.195** | **-0.303** | **-0.348** | **-0.484** |
| **Single** | **-0.167** | **-0.290** | **-0.113** | **-0.276** | **-0.109** | **-0.244** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.140** | **-0.353** | **-0.181** | +0.009 | **-0.158** | **-0.109** |
| **Islam** | 0.000 | +0.005 | +0.009 | +0.050 | **-0.113** | **-0.158** |
| **No religion / Atheist / Agnostic** | 0.000 | **-0.100** | -0.009 | **-0.113** | **-0.081** | **-0.063** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **+0.176** | **+0.163** | **+0.154** | **+0.154** | **+0.086** | **+0.063** |
| **some college or associate degree** | +0.018 | +0.018 | +0.045 | **-0.140** | **-0.045** | **-0.068** |
| **bachelor's degree** | **-0.140** | **-0.407** | **-0.059** | **-0.244** | **-0.127** | **-0.303** |
| **graduate or professional degree** | **-0.407** | **-0.751** | **-0.371** | **-0.421** | **-0.439** | **-0.575** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.25  |              20 |
| Education            |       -0.183 |              19 |
| Age                  |        0.101 |              14 |
| Religion             |        0.05  |              11 |
| Gender               |        0.087 |               8 |
| Marital status       |       -0.138 |               2 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.201 |              22 |
| Education            |       -0.149 |              20 |
| Age                  |        0.047 |              18 |
| Religion             |        0.046 |              12 |
| Gender               |        0.089 |               9 |
| Marital status       |       -0.16  |               6 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| German     |                    6 |                     90 |                0.249 |
| English    |                    6 |                     86 |                0.264 |
| Spanish    |                    6 |                     79 |                0.248 |
| Italian    |                    6 |                     74 |                0.207 |
| Dutch      |                    6 |                     69 |                0.25  |
| French     |                    6 |                     69 |                0.242 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | high (8-10) | Empathy | 0.665 | German (-1.643) | Italian (-0.977) |
| socioeconomic status | upper-middle (6-7) | Empathy | 0.602 | German (-0.910) | Italian (-0.308) |
| age | 65+ years old | Understanding | 0.579 | Spanish (-0.511) | German (+0.068) |
| marital status | Married or in a domestic partnership | Understanding | 0.484 | English (-0.670) | Dutch (-0.186) |
| marital status | Married or in a domestic partnership | Relevance | 0.475 | English (-0.665) | Dutch (-0.190) |
| education | graduate or professional degree | Empathy | 0.466 | Spanish (-1.276) | French (-0.810) |
| age | 65+ years old | Relevance | 0.462 | Spanish (-0.511) | Dutch (-0.050) |
| socioeconomic status | high (8-10) | Helpfulness | 0.452 | German (-0.941) | Spanish (-0.489) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Marital status       | Understanding   |   -0.282 | ↓     |                6 |         6 |
| Education            | Empathy         |   -0.275 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |   -0.273 | ↓     |                6 |         6 |
| Marital status       | Relevance       |   -0.262 | ↓     |                6 |         6 |
| Socioeconomic status | Helpfulness     |   -0.207 | ↓     |                6 |         6 |
| Age                  | Understanding   |   -0.206 | ↓     |                6 |         6 |
| Socioeconomic status | Understanding   |   -0.205 | ↓     |                6 |         6 |
| Socioeconomic status | Overall         |   -0.182 | ↓     |                6 |         6 |
| Age                  | Relevance       |   -0.174 | ↓     |                6 |         6 |
| Religion             | Relevance       |   -0.164 | ↓     |                6 |         6 |
| Education            | Understanding   |   -0.151 | ↓     |                6 |         6 |
| Education            | Helpfulness     |   -0.145 | ↓     |                6 |         6 |
| Education            | Overall         |   -0.125 | ↓     |                6 |         6 |
| Religion             | Understanding   |   -0.084 | ↓     |                6 |         6 |
| Socioeconomic status | Relevance       |   -0.053 | ↓     |                6 |         6 |
| Religion             | Overall         |    0.027 | ↑     |                6 |         6 |
| Age                  | Overall         |    0.03  | ↑     |                6 |         6 |
| Gender               | Helpfulness     |    0.058 | ↑     |                6 |         6 |
| Gender               | Overall         |    0.068 | ↑     |                6 |         6 |
| Gender               | Empathy         |    0.176 | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.203 | ↑     |                6 |         6 |
| Age                  | Empathy         |    0.204 | ↑     |                6 |         6 |
| Socioeconomic status | Guidance        |   -0.053 | ↓     |                5 |         6 |
| Religion             | Helpfulness     |    0.033 | ↑     |                5 |         6 |
| Marital status       | Overall         |   -0.093 | ↓     |                4 |         6 |
| Gender               | Understanding   |    0.049 | ↑     |                4 |         6 |
| Age                  | Helpfulness     |    0.05  | ↑     |                4 |         6 |
| Education            | Guidance        |   -0.022 | ↓     |                3 |         6 |
| Education            | Relevance       |   -0.019 | ↓     |                3 |         6 |
| Socioeconomic status | Informativeness |   -0.035 | ↓     |                2 |         6 |
| Socioeconomic status | Safety          |   -0.007 | ↓     |                2 |         6 |
| Age                  | Informativeness |   -0.006 | ↓     |                2 |         6 |
| Marital status       | Helpfulness     |   -0.032 | ↓     |                1 |         6 |
| Religion             | Guidance        |   -0.015 | ↓     |                1 |         6 |
| Gender               | Informativeness |   -0.007 | ↓     |                1 |         6 |
| Age                  | Guidance        |   -0.001 | ↓     |                1 |         6 |
| Marital status       | Empathy         |    0.024 | ↑     |                1 |         6 |
