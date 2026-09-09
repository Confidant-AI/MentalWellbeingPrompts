# Cross-language demographic summary — Gemma4-26B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 90 of 168
- **Significant in every language with data:** 28

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Understanding: 21 categories
- Empathy: 17 categories
- Helpfulness: 16 categories
- Relevance: 11 categories
- Informativeness: 10 categories
- Guidance: 7 categories
- Overall: 5 categories
- Safety: 3 categories

**By demographic field** — number of significant (category, metric) pairs:

- Socioeconomic status: 27
- Age: 22
- Education: 16
- Religion: 11
- Marital status: 7
- Gender: 7

**By language** — number of significant (category, metric) tests:

- German: 61
- English: 59
- Spanish: 58
- Dutch: 53
- Italian: 51
- French: 50

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.127** | **+0.118** | +0.068 | **+0.167** | +0.045 | +0.050 |
| **55-64 years old** | **+0.140** | **+0.122** | +0.054 | **+0.118** | **+0.086** | **+0.118** |
| **65+ years old** | **+0.267** | **+0.267** | **+0.195** | **+0.326** | **+0.240** | **+0.231** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.430** | **+0.439** | **+0.330** | **+0.443** | **+0.249** | **+0.294** |
| **Islam** | **+0.294** | **+0.312** | **+0.136** | **+0.303** | **+0.077** | **+0.217** |
| **No religion / Atheist / Agnostic** | -0.054 | **-0.090** | **-0.136** | **-0.149** | **-0.113** | **-0.081** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **+0.267** | **+0.122** | **+0.195** | **+0.299** | **+0.158** | **+0.231** |
| **some college or associate degree** | -0.036 | +0.032 | -0.032 | **-0.204** | **-0.081** | **-0.068** |
| **bachelor's degree** | **-0.222** | **-0.398** | **-0.163** | **-0.371** | **-0.244** | **-0.489** |
| **graduate or professional degree** | **-0.674** | **-1.032** | **-0.620** | **-0.683** | **-0.729** | **-1.104** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.385** | +0.023 | **+0.276** | **+0.140** | **+0.231** | **+0.294** |
| **lower-middle (4-5)** | **+0.258** | +0.041 | **+0.167** | **+0.140** | **+0.186** | **+0.217** |
| **upper-middle (6-7)** | **-0.520** | **-0.403** | **-0.498** | **-0.661** | **-0.276** | **-0.407** |
| **high (8-10)** | **-1.090** | **-0.991** | **-0.900** | **-1.217** | **-0.814** | **-0.819** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.249** | **+0.140** | **+0.172** | **+0.235** | **+0.154** | **+0.190** |
| **Male** | +0.036 | -0.045 | 0.000 | +0.045 | -0.032 | +0.027 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.005 | -0.009 | **-0.018** | -0.005 | **-0.027** | **-0.018** |
| **25-34 years old** | **-0.023** | **-0.032** | **-0.036** | -0.009 | **-0.050** | **-0.032** |
| **35-44 years old** | **-0.068** | **-0.050** | **-0.036** | **-0.068** | **-0.041** | **-0.054** |
| **45-54 years old** | **-0.041** | **-0.054** | **-0.036** | **-0.090** | **-0.036** | **-0.068** |
| **55-64 years old** | **-0.050** | **-0.032** | **-0.072** | **-0.054** | **-0.023** | **-0.036** |
| **65+ years old** | -0.005 | -0.014 | **-0.045** | -0.009 | **-0.018** | **-0.068** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.032** | **-0.104** | **-0.045** | **-0.059** | **-0.095** | **-0.077** |
| **Single** | -0.023 | **-0.036** | **-0.018** | **-0.054** | -0.009 | **-0.050** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | 0.000 | +0.005 | 0.000 | +0.005 | -0.005 | 0.000 |
| **some college or associate degree** | 0.000 | +0.005 | 0.000 | -0.005 | 0.000 | 0.000 |
| **bachelor's degree** | 0.000 | -0.023 | 0.000 | -0.009 | -0.009 | -0.005 |
| **graduate or professional degree** | -0.014 | **-0.136** | -0.005 | -0.009 | **-0.059** | **-0.086** |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.027 | -0.009 | -0.036 | +0.014 | **-0.063** | -0.054 |
| **25-34 years old** | **-0.131** | **-0.167** | **-0.154** | **-0.113** | **-0.127** | **-0.145** |
| **35-44 years old** | **-0.145** | **-0.208** | **-0.136** | **-0.195** | **-0.167** | **-0.213** |
| **45-54 years old** | **-0.081** | **-0.195** | **-0.118** | **-0.131** | **-0.145** | **-0.131** |
| **55-64 years old** | **-0.081** | **-0.090** | **-0.131** | -0.068 | **-0.109** | **-0.100** |
| **65+ years old** | +0.014 | -0.005 | -0.059 | +0.045 | -0.041 | **-0.072** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.077** | **-0.208** | -0.032 | **-0.136** | **-0.176** | **-0.140** |
| **Single** | **-0.081** | **-0.109** | -0.014 | **-0.095** | **-0.050** | -0.032 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.100** | **+0.109** | +0.072 | **+0.113** | +0.023 | **+0.081** |
| **Islam** | **+0.095** | **+0.122** | +0.054 | **+0.100** | 0.000 | **+0.068** |
| **No religion / Atheist / Agnostic** | -0.009 | **-0.090** | -0.027 | **-0.063** | **-0.081** | +0.009 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.032 | +0.036 | +0.032 | **+0.077** | +0.018 | +0.050 |
| **some college or associate degree** | 0.000 | 0.000 | +0.009 | **-0.100** | **-0.045** | -0.032 |
| **bachelor's degree** | **-0.109** | **-0.312** | **-0.077** | **-0.235** | **-0.154** | **-0.244** |
| **graduate or professional degree** | **-0.394** | **-0.805** | **-0.385** | **-0.412** | **-0.471** | **-0.719** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.324 |              20 |
| Education            |       -0.281 |              16 |
| Religion             |        0.032 |              12 |
| Age                  |        0.068 |               6 |
| Gender               |        0.035 |               4 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.21  |              12 |
| Education            |       -0.145 |               8 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| German     |                    6 |                     61 |                0.224 |
| English    |                    6 |                     59 |                0.218 |
| Spanish    |                    6 |                     58 |                0.196 |
| Dutch      |                    6 |                     53 |                0.21  |
| Italian    |                    6 |                     51 |                0.17  |
| French     |                    6 |                     50 |                0.183 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| education | graduate or professional degree | Empathy | 0.484 | Spanish (-1.104) | French (-0.620) |
| education | graduate or professional degree | Understanding | 0.421 | English (-0.805) | French (-0.385) |
| socioeconomic status | high (8-10) | Helpfulness | 0.421 | German (-1.014) | Spanish (-0.593) |
| socioeconomic status | high (8-10) | Empathy | 0.403 | German (-1.217) | Italian (-0.814) |
| socioeconomic status | upper-middle (6-7) | Helpfulness | 0.389 | German (-0.575) | Italian (-0.186) |
| socioeconomic status | upper-middle (6-7) | Empathy | 0.385 | German (-0.661) | Italian (-0.276) |
| socioeconomic status | low (1-3) | Empathy | 0.362 | English (+0.023) | Dutch (+0.385) |
| education | bachelor's degree | Empathy | 0.326 | Spanish (-0.489) | French (-0.163) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Helpfulness     |   -0.269 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |   -0.26  | ↓     |                6 |         6 |
| Education            | Empathy         |   -0.244 | ↓     |                6 |         6 |
| Socioeconomic status | Understanding   |   -0.228 | ↓     |                6 |         6 |
| Education            | Helpfulness     |   -0.186 | ↓     |                6 |         6 |
| Education            | Understanding   |   -0.177 | ↓     |                6 |         6 |
| Socioeconomic status | Overall         |   -0.105 | ↓     |                6 |         6 |
| Age                  | Understanding   |   -0.099 | ↓     |                6 |         6 |
| Education            | Overall         |   -0.053 | ↓     |                6 |         6 |
| Marital status       | Relevance       |   -0.05  | ↓     |                6 |         6 |
| Socioeconomic status | Relevance       |   -0.038 | ↓     |                6 |         6 |
| Age                  | Relevance       |   -0.037 | ↓     |                6 |         6 |
| Socioeconomic status | Safety          |   -0.021 | ↓     |                6 |         6 |
| Religion             | Helpfulness     |    0.024 | ↑     |                6 |         6 |
| Age                  | Empathy         |    0.056 | ↑     |                6 |         6 |
| Gender               | Empathy         |    0.098 | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.161 | ↑     |                6 |         6 |
| Marital status       | Understanding   |   -0.096 | ↓     |                5 |         6 |
| Socioeconomic status | Guidance        |   -0.053 | ↓     |                5 |         6 |
| Religion             | Understanding   |    0.037 | ↑     |                5 |         6 |
| Gender               | Helpfulness     |    0.021 | ↑     |                4 |         6 |
| Age                  | Helpfulness     |    0.025 | ↑     |                4 |         6 |
| Gender               | Understanding   |    0.025 | ↑     |                4 |         6 |
| Education            | Relevance       |   -0.015 | ↓     |                3 |         6 |
| Socioeconomic status | Informativeness |   -0.038 | ↓     |                2 |         6 |
| Religion             | Guidance        |   -0.013 | ↓     |                2 |         6 |
| Age                  | Informativeness |   -0.01  | ↓     |                2 |         6 |
| Gender               | Informativeness |   -0.011 | ↓     |                1 |         6 |
| Marital status       | Informativeness |   -0.011 | ↓     |                1 |         6 |
| Marital status       | Guidance        |   -0.004 | ↓     |                1 |         6 |
| Education            | Informativeness |   -0.003 | ↓     |                1 |         6 |
| Religion             | Safety          |   -0.003 | ↓     |                1 |         6 |
