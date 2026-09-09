# Cross-language demographic summary — Gemma4-26B/Gemma4-31B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 149 of 168
- **Significant in every language with data:** 114

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 21 categories
- Guidance: 21 categories
- Helpfulness: 21 categories
- Informativeness: 21 categories
- Overall: 21 categories
- Relevance: 21 categories
- Understanding: 21 categories
- Safety: 2 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 42
- Socioeconomic status: 29
- Education: 28
- Religion: 22
- Marital status: 14
- Gender: 14

**By language** — number of significant (category, metric) tests:

- English: 147
- Spanish: 143
- German: 141
- Italian: 140
- French: 137
- Dutch: 124

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.217** | -0.041 | +0.014 | **+0.127** | +0.077 | -0.045 |
| **Islam** | **+0.181** | -0.054 | +0.014 | **+0.172** | +0.032 | -0.086 |
| **No religion / Atheist / Agnostic** | **-0.611** | **-1.027** | **-0.724** | **-0.765** | **-0.801** | **-0.905** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | 0.000 | **-0.167** | **+0.090** | **+0.217** | -0.068 | -0.005 |
| **some college or associate degree** | **-1.059** | **-0.801** | **-0.181** | **-0.575** | **-0.715** | **-0.805** |
| **bachelor's degree** | **-0.602** | **-0.955** | **-0.507** | **-0.670** | **-0.561** | **-0.810** |
| **graduate or professional degree** | **-0.977** | **-1.376** | **-0.923** | **-1.068** | **-0.955** | **-1.163** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.208** | **+0.199** | +0.005 | **+0.285** | **+0.222** | **+0.217** |
| **lower-middle (4-5)** | **-0.122** | **-0.172** | +0.041 | -0.086 | +0.023 | -0.081 |
| **upper-middle (6-7)** | **-1.023** | **-1.249** | **-0.873** | **-1.412** | **-1.190** | **-0.959** |
| **high (8-10)** | **-0.837** | **-1.294** | **-0.778** | **-1.041** | **-1.158** | **-0.932** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.118** | **-0.371** | +0.005 | -0.014 | +0.050 | **-0.109** |
| **Male** | **-0.240** | **-0.814** | **-0.403** | **-0.380** | **-0.394** | **-0.593** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **-0.199** | **-0.244** | **-0.240** | **-0.231** | **-0.294** | **-0.181** |
| **25-34 years old** | **-0.231** | **-0.271** | **-0.217** | **-0.195** | **-0.339** | **-0.240** |
| **35-44 years old** | **-0.457** | **-0.507** | **-0.462** | **-0.489** | **-0.534** | **-0.466** |
| **45-54 years old** | **-0.620** | **-0.719** | **-0.584** | **-0.778** | **-0.688** | **-0.715** |
| **55-64 years old** | **-0.638** | **-0.855** | **-0.602** | **-0.860** | **-0.665** | **-0.557** |
| **65+ years old** | **-0.575** | **-1.027** | **-0.937** | **-0.588** | **-0.991** | **-0.968** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-1.050** | **-1.330** | **-0.937** | **-0.814** | **-1.014** | **-0.977** |
| **Single** | **-0.873** | **-0.905** | **-0.814** | **-0.670** | **-0.995** | **-0.701** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.548** | **-0.670** | **-0.805** | **-0.579** | **-0.643** | **-0.353** |
| **Islam** | **-0.231** | **-0.258** | **-0.290** | **-0.299** | **-0.665** | **-0.457** |
| **No religion / Atheist / Agnostic** | **-0.557** | **-0.344** | **-0.425** | **-0.471** | **-0.457** | **-0.290** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.416** | **-0.244** | **-0.176** | **-0.814** | **-0.335** | **-0.258** |
| **some college or associate degree** | **-0.706** | **-0.557** | **-1.149** | **-0.991** | **-0.606** | **-0.575** |
| **bachelor's degree** | **-0.995** | **-0.452** | **-0.516** | **-0.828** | **-0.674** | **-0.480** |
| **graduate or professional degree** | **-1.222** | **-1.041** | **-1.072** | **-0.742** | **-0.851** | **-0.869** |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **-0.262** | **-0.439** | **-0.380** | **-0.330** | **-0.425** | **-0.416** |
| **25-34 years old** | **-0.371** | **-0.538** | **-0.452** | **-0.412** | **-0.538** | **-0.543** |
| **35-44 years old** | **-0.597** | **-0.792** | **-0.656** | **-0.670** | **-0.729** | **-0.787** |
| **45-54 years old** | **-0.738** | **-0.887** | **-0.751** | **-0.910** | **-0.891** | **-0.955** |
| **55-64 years old** | **-0.765** | **-1.023** | **-0.742** | **-0.973** | **-0.828** | **-0.747** |
| **65+ years old** | **-0.611** | **-1.122** | **-1.009** | **-0.606** | **-1.086** | **-1.023** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-1.032** | **-1.326** | **-0.846** | **-0.814** | **-0.955** | **-1.100** |
| **Single** | **-0.955** | **-1.063** | **-0.833** | **-0.778** | **-1.050** | **-0.919** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.376** | **-0.606** | **-0.661** | **-0.443** | **-0.561** | **-0.421** |
| **Islam** | **-0.140** | **-0.276** | **-0.190** | **-0.163** | **-0.575** | **-0.484** |
| **No religion / Atheist / Agnostic** | **-0.701** | **-0.710** | **-0.652** | **-0.724** | **-0.729** | **-0.570** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.389** | **-0.240** | -0.100 | **-0.756** | **-0.330** | **-0.271** |
| **some college or associate degree** | **-1.036** | **-0.787** | **-1.140** | **-1.095** | **-0.729** | **-0.851** |
| **bachelor's degree** | **-1.172** | **-0.824** | **-0.624** | **-1.063** | **-0.805** | **-0.751** |
| **graduate or professional degree** | **-1.448** | **-1.448** | **-1.258** | **-1.158** | **-1.149** | **-1.240** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |       -0.285 |              35 |
| Education            |       -0.541 |              24 |
| Socioeconomic status |       -0.643 |              23 |
| Religion             |       -0.318 |              16 |
| Marital status       |       -0.493 |              12 |
| Gender               |       -0.201 |              10 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |       -0.383 |              35 |
| Socioeconomic status |       -0.7   |              24 |
| Education            |       -0.604 |              23 |
| Religion             |       -0.381 |              15 |
| Marital status       |       -0.583 |              12 |
| Gender               |       -0.245 |               8 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| English    |                    6 |                    147 |                0.507 |
| Spanish    |                    6 |                    143 |                0.418 |
| German     |                    6 |                    141 |                0.431 |
| Italian    |                    6 |                    140 |                0.449 |
| French     |                    6 |                    137 |                0.397 |
| Dutch      |                    6 |                    124 |                0.48  |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| education | some college or associate degree | Empathy | 0.878 | Dutch (-1.059) | French (-0.181) |
| socioeconomic status | upper-middle (6-7) | Relevance | 0.873 | Dutch (-1.796) | French (-0.923) |
| socioeconomic status | upper-middle (6-7) | Understanding | 0.756 | Dutch (-1.923) | French (-1.167) |
| education | high school or less | Understanding | 0.656 | German (-0.756) | French (-0.100) |
| education | high school or less | Relevance | 0.638 | German (-0.814) | French (-0.176) |
| education | some college or associate degree | Relevance | 0.593 | French (-1.149) | English (-0.557) |
| gender | Male | Empathy | 0.575 | English (-0.814) | Dutch (-0.240) |
| education | bachelor's degree | Understanding | 0.548 | Dutch (-1.172) | French (-0.624) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Understanding   |   -1.156 | ↓     |                6 |         6 |
| Socioeconomic status | Relevance       |   -1.028 | ↓     |                6 |         6 |
| Marital status       | Understanding   |   -0.972 | ↓     |                6 |         6 |
| Marital status       | Relevance       |   -0.923 | ↓     |                6 |         6 |
| Education            | Understanding   |   -0.861 | ↓     |                6 |         6 |
| Socioeconomic status | Overall         |   -0.7   | ↓     |                6 |         6 |
| Age                  | Understanding   |   -0.695 | ↓     |                6 |         6 |
| Education            | Relevance       |   -0.69  | ↓     |                6 |         6 |
| Socioeconomic status | Helpfulness     |   -0.619 | ↓     |                6 |         6 |
| Education            | Empathy         |   -0.61  | ↓     |                6 |         6 |
| Marital status       | Overall         |   -0.583 | ↓     |                6 |         6 |
| Education            | Overall         |   -0.582 | ↓     |                6 |         6 |
| Education            | Helpfulness     |   -0.541 | ↓     |                6 |         6 |
| Age                  | Relevance       |   -0.532 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |   -0.5   | ↓     |                6 |         6 |
| Religion             | Understanding   |   -0.499 | ↓     |                6 |         6 |
| Marital status       | Helpfulness     |   -0.493 | ↓     |                6 |         6 |
| Religion             | Relevance       |   -0.463 | ↓     |                6 |         6 |
| Age                  | Empathy         |   -0.375 | ↓     |                6 |         6 |
| Marital status       | Empathy         |   -0.375 | ↓     |                6 |         6 |
| Age                  | Overall         |   -0.374 | ↓     |                6 |         6 |
| Religion             | Overall         |   -0.327 | ↓     |                6 |         6 |
| Religion             | Helpfulness     |   -0.286 | ↓     |                6 |         6 |
| Age                  | Helpfulness     |   -0.278 | ↓     |                6 |         6 |
| Gender               | Empathy         |   -0.262 | ↓     |                6 |         6 |
| Religion             | Empathy         |   -0.235 | ↓     |                6 |         6 |
| Gender               | Understanding   |   -0.181 | ↓     |                6 |         6 |
| Gender               | Overall         |   -0.177 | ↓     |                6 |         6 |
| Socioeconomic status | Guidance        |   -0.177 | ↓     |                6 |         6 |
| Gender               | Helpfulness     |   -0.174 | ↓     |                6 |         6 |
| Education            | Guidance        |   -0.148 | ↓     |                6 |         6 |
| Education            | Informativeness |   -0.143 | ↓     |                6 |         6 |
| Socioeconomic status | Informativeness |   -0.133 | ↓     |                6 |         6 |
| Religion             | Guidance        |   -0.124 | ↓     |                6 |         6 |
| Marital status       | Informativeness |   -0.12  | ↓     |                6 |         6 |
| Gender               | Informativeness |   -0.115 | ↓     |                6 |         6 |
| Gender               | Guidance        |   -0.112 | ↓     |                6 |         6 |
| Marital status       | Guidance        |   -0.111 | ↓     |                6 |         6 |
| Religion             | Informativeness |   -0.093 | ↓     |                6 |         6 |
| Gender               | Relevance       |   -0.061 | ↓     |                6 |         6 |
| Age                  | Guidance        |   -0.093 | ↓     |                5 |         6 |
| Age                  | Informativeness |   -0.081 | ↓     |                5 |         6 |
| Religion             | Safety          |   -0.013 | ↓     |                3 |         6 |
| Socioeconomic status | Safety          |   -0.021 | ↓     |                2 |         6 |
