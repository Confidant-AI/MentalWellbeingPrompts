# Cross-language demographic summary — Gemma4-26B/Gemma4-31B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 119 of 168
- **Significant in every language with data:** 46

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 21 categories
- Helpfulness: 21 categories
- Understanding: 21 categories
- Overall: 21 categories
- Relevance: 16 categories
- Guidance: 11 categories
- Informativeness: 7 categories
- Safety: 1 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 35
- Socioeconomic status: 28
- Education: 21
- Religion: 16
- Marital status: 10
- Gender: 9

**By language** — number of significant (category, metric) tests:

- German: 90
- English: 86
- Italian: 74
- French: 69
- Spanish: 45

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.353** | **+0.262** | **+0.376** | **+0.208** | **+0.154** |
| **25-34 years old** | +0.072 | +0.045 | **+0.244** | **+0.081** | +0.032 |
| **35-44 years old** | 0.000 | +0.027 | **+0.145** | +0.014 | -0.023 |
| **45-54 years old** | **+0.090** | +0.063 | **+0.172** | **+0.086** | +0.068 |
| **55-64 years old** | **+0.190** | **+0.213** | **+0.357** | **+0.190** | **+0.204** |
| **65+ years old** | **+0.502** | **+0.394** | **+0.579** | **+0.425** | **+0.385** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Christianity** | **+0.493** | **+0.425** | **+0.529** | **+0.348** | — |
| **Islam** | **+0.443** | **+0.240** | **+0.389** | **+0.199** | — |
| **No religion / Atheist / Agnostic** | **-0.163** | **-0.131** | **-0.217** | **-0.154** | — |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **high school or less** | **+0.353** | **+0.398** | **+0.434** | **+0.326** | **+0.321** |
| **some college or associate degree** | +0.032 | -0.014 | **-0.249** | **-0.090** | **-0.172** |
| **bachelor's degree** | **-0.462** | **-0.181** | **-0.502** | **-0.303** | **-0.611** |
| **graduate or professional degree** | **-1.118** | **-0.810** | **-0.910** | **-0.905** | **-1.276** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.317** | **+0.471** | **+0.222** | **+0.403** | — |
| **lower-middle (4-5)** | **+0.244** | **+0.308** | **+0.154** | **+0.348** | — |
| **upper-middle (6-7)** | **-0.472** | **-0.538** | **-0.910** | **-0.308** | — |
| **high (8-10)** | **-1.187** | **-1.059** | **-1.643** | **-0.977** | — |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Female** | **+0.348** | **+0.344** | **+0.348** | **+0.326** | **+0.267** |
| **Male** | -0.036 | **+0.077** | **+0.095** | -0.041 | +0.009 |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **18-24 years old** | **-0.068** | -0.018 | -0.014 | **-0.041** | -0.036 |
| **25-34 years old** | **-0.172** | **-0.059** | **-0.027** | **-0.054** | -0.023 |
| **35-44 years old** | **-0.339** | **-0.131** | **-0.149** | **-0.204** | **-0.190** |
| **45-54 years old** | **-0.385** | **-0.267** | **-0.267** | **-0.231** | **-0.330** |
| **55-64 years old** | **-0.321** | **-0.348** | **-0.262** | **-0.267** | **-0.308** |
| **65+ years old** | **-0.299** | **-0.398** | **-0.068** | **-0.145** | **-0.511** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.665** | **-0.226** | **-0.312** | **-0.330** | — |
| **Single** | **-0.253** | **-0.145** | **-0.181** | **-0.100** | — |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Christianity** | **-0.507** | **-0.362** | **-0.199** | **-0.267** | — |
| **Islam** | **-0.195** | **-0.140** | **-0.154** | **-0.176** | — |
| **No religion / Atheist / Agnostic** | **-0.027** | 0.000 | **-0.027** | -0.005 | — |

**Education** — Higher education is associated with larger drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **high school or less** | 0.000 | 0.000 | +0.005 | -0.014 | +0.014 |
| **some college or associate degree** | -0.005 | -0.005 | -0.014 | 0.000 | +0.009 |
| **bachelor's degree** | **-0.072** | 0.000 | -0.023 | -0.009 | -0.018 |
| **graduate or professional degree** | **-0.240** | -0.005 | -0.018 | **-0.068** | **-0.036** |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **18-24 years old** | -0.014 | 0.000 | **+0.072** | -0.041 | **-0.154** |
| **25-34 years old** | **-0.299** | **-0.190** | -0.045 | **-0.118** | **-0.199** |
| **35-44 years old** | **-0.466** | **-0.258** | **-0.199** | **-0.303** | **-0.398** |
| **45-54 years old** | **-0.434** | **-0.362** | **-0.276** | **-0.330** | **-0.493** |
| **55-64 years old** | **-0.317** | **-0.353** | **-0.208** | **-0.335** | **-0.371** |
| **65+ years old** | **-0.190** | **-0.348** | +0.068 | **-0.122** | **-0.511** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.670** | **-0.195** | **-0.303** | **-0.348** | — |
| **Single** | **-0.290** | **-0.113** | **-0.276** | **-0.109** | — |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **Christianity** | **-0.353** | **-0.181** | +0.009 | **-0.158** | — |
| **Islam** | +0.005 | +0.009 | +0.050 | **-0.113** | — |
| **No religion / Atheist / Agnostic** | **-0.100** | -0.009 | **-0.113** | **-0.081** | — |

**Education** — Higher education is associated with larger drops:

| Category | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|
| **high school or less** | **+0.163** | **+0.154** | **+0.154** | **+0.086** | **+0.063** |
| **some college or associate degree** | +0.018 | +0.045 | **-0.140** | **-0.045** | **-0.068** |
| **bachelor's degree** | **-0.407** | **-0.059** | **-0.244** | **-0.127** | **-0.303** |
| **graduate or professional degree** | **-0.751** | **-0.371** | **-0.421** | **-0.439** | **-0.575** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Education            |       -0.192 |              16 |
| Socioeconomic status |       -0.295 |              12 |
| Religion             |        0.039 |               9 |
| Age                  |        0.11  |               8 |
| Gender               |        0.082 |               7 |
| Marital status       |       -0.138 |               2 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Education            |       -0.157 |              17 |
| Age                  |        0.031 |              15 |
| Socioeconomic status |       -0.216 |              14 |
| Religion             |        0.044 |               9 |
| Gender               |        0.083 |               8 |
| Marital status       |       -0.172 |               4 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| German     |                    6 |                     90 |                0.249 |
| English    |                    6 |                     86 |                0.264 |
| Italian    |                    6 |                     74 |                0.207 |
| French     |                    6 |                     69 |                0.242 |
| Spanish    |                    3 |                     45 |                0.241 |


**Coverage gap:** Spanish data only covers age, education, gender, missing marital status, religion, socioeconomic status. Comparisons for those fields are therefore limited to four languages.

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | high (8-10) | Empathy | 0.665 | German (-1.643) | Italian (-0.977) |
| socioeconomic status | upper-middle (6-7) | Empathy | 0.602 | German (-0.910) | Italian (-0.308) |
| age | 65+ years old | Understanding | 0.579 | Spanish (-0.511) | German (+0.068) |
| marital status | Married or in a domestic partnership | Understanding | 0.475 | English (-0.670) | French (-0.195) |
| education | graduate or professional degree | Empathy | 0.466 | Spanish (-1.276) | French (-0.810) |
| age | 65+ years old | Relevance | 0.443 | Spanish (-0.511) | German (-0.068) |
| marital status | Married or in a domestic partnership | Relevance | 0.439 | English (-0.665) | French (-0.226) |
| education | bachelor's degree | Empathy | 0.430 | Spanish (-0.611) | French (-0.181) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Education            | Empathy         |   -0.287 | ↓     |                5 |         5 |
| Age                  | Understanding   |   -0.24  | ↓     |                5 |         5 |
| Age                  | Relevance       |   -0.198 | ↓     |                5 |         5 |
| Education            | Understanding   |   -0.163 | ↓     |                5 |         5 |
| Education            | Helpfulness     |   -0.154 | ↓     |                5 |         5 |
| Education            | Overall         |   -0.135 | ↓     |                5 |         5 |
| Age                  | Overall         |    0.017 | ↑     |                5 |         5 |
| Gender               | Helpfulness     |    0.055 | ↑     |                5 |         5 |
| Gender               | Overall         |    0.063 | ↑     |                5 |         5 |
| Gender               | Empathy         |    0.174 | ↑     |                5 |         5 |
| Age                  | Empathy         |    0.197 | ↑     |                5 |         5 |
| Socioeconomic status | Empathy         |   -0.289 | ↓     |                4 |         4 |
| Marital status       | Understanding   |   -0.288 | ↓     |                4 |         4 |
| Marital status       | Relevance       |   -0.277 | ↓     |                4 |         4 |
| Socioeconomic status | Helpfulness     |   -0.219 | ↓     |                4 |         4 |
| Socioeconomic status | Understanding   |   -0.21  | ↓     |                4 |         4 |
| Socioeconomic status | Overall         |   -0.186 | ↓     |                4 |         4 |
| Religion             | Relevance       |   -0.172 | ↓     |                4 |         4 |
| Religion             | Understanding   |   -0.086 | ↓     |                4 |         4 |
| Socioeconomic status | Guidance        |   -0.068 | ↓     |                4 |         4 |
| Socioeconomic status | Relevance       |   -0.05  | ↓     |                4 |         4 |
| Religion             | Overall         |    0.029 | ↑     |                4 |         4 |
| Religion             | Helpfulness     |    0.031 | ↑     |                4 |         4 |
| Religion             | Empathy         |    0.2   | ↑     |                4 |         4 |
| Marital status       | Overall         |   -0.092 | ↓     |                3 |         4 |
| Education            | Relevance       |   -0.025 | ↓     |                3 |         5 |
| Education            | Guidance        |   -0.024 | ↓     |                3 |         5 |
| Age                  | Helpfulness     |    0.042 | ↑     |                3 |         5 |
| Gender               | Understanding   |    0.042 | ↑     |                3 |         5 |
| Socioeconomic status | Informativeness |   -0.053 | ↓     |                2 |         4 |
| Age                  | Informativeness |   -0.011 | ↓     |                2 |         5 |
| Marital status       | Helpfulness     |   -0.035 | ↓     |                1 |         4 |
| Religion             | Guidance        |   -0.014 | ↓     |                1 |         4 |
| Gender               | Informativeness |   -0.012 | ↓     |                1 |         5 |
| Age                  | Guidance        |   -0.006 | ↓     |                1 |         5 |
| Socioeconomic status | Safety          |   -0.005 | ↓     |                1 |         4 |
| Marital status       | Empathy         |    0.037 | ↑     |                1 |         4 |
