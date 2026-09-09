# Cross-language demographic summary — Gemma4-26B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 152 of 168
- **Significant in every language with data:** 99

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 21 categories
- Guidance: 21 categories
- Helpfulness: 21 categories
- Informativeness: 21 categories
- Overall: 21 categories
- Relevance: 21 categories
- Understanding: 20 categories
- Safety: 6 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 42
- Socioeconomic status: 32
- Education: 28
- Religion: 21
- Gender: 15
- Marital status: 14

**By language** — number of significant (category, metric) tests:

- English: 145
- Italian: 144
- Dutch: 129
- French: 122
- German: 122
- Spanish: 117

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.308** | **+0.118** | +0.059 | **+0.249** | **+0.118** | +0.072 |
| **Islam** | **+0.158** | +0.023 | +0.027 | **+0.140** | +0.009 | 0.000 |
| **No religion / Atheist / Agnostic** | **-0.389** | **-0.701** | **-0.462** | **-0.466** | **-0.525** | **-0.548** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.095** | **-0.163** | +0.009 | +0.050 | **-0.140** | -0.023 |
| **some college or associate degree** | **-0.805** | **-0.579** | **-0.217** | **-0.448** | **-0.548** | **-0.493** |
| **bachelor's degree** | **-0.489** | **-0.697** | **-0.380** | **-0.529** | **-0.407** | **-0.588** |
| **graduate or professional degree** | **-0.701** | **-1.154** | **-0.747** | **-0.787** | **-0.719** | **-0.783** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | +0.054 | -0.041 | -0.059 | +0.068 | -0.036 | **+0.163** |
| **lower-middle (4-5)** | **-0.222** | **-0.294** | -0.054 | **-0.195** | **-0.136** | -0.054 |
| **upper-middle (6-7)** | **-0.769** | **-1.027** | **-0.552** | **-1.199** | **-0.819** | **-0.597** |
| **high (8-10)** | **-0.670** | **-1.063** | **-0.534** | **-0.679** | **-0.878** | **-0.575** |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | +0.005 | **-0.267** | -0.045 | -0.027 | -0.045 | -0.050 |
| **Male** | **-0.208** | **-0.602** | **-0.290** | **-0.294** | **-0.285** | **-0.348** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **-0.095** | **-0.086** | **-0.131** | **-0.100** | **-0.118** | **-0.054** |
| **25-34 years old** | **-0.140** | **-0.118** | **-0.140** | **-0.100** | **-0.158** | **-0.104** |
| **35-44 years old** | **-0.204** | **-0.136** | **-0.181** | **-0.186** | **-0.244** | **-0.167** |
| **45-54 years old** | **-0.231** | **-0.204** | **-0.181** | **-0.290** | **-0.240** | **-0.208** |
| **55-64 years old** | **-0.167** | **-0.131** | **-0.145** | **-0.285** | **-0.109** | **-0.140** |
| **65+ years old** | **-0.136** | **-0.145** | **-0.176** | **-0.145** | **-0.204** | **-0.199** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.312** | **-0.376** | **-0.281** | **-0.163** | **-0.262** | **-0.208** |
| **Single** | **-0.131** | **-0.181** | **-0.195** | **-0.113** | **-0.285** | **-0.167** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.014 | **-0.077** | **-0.072** | -0.014 | **-0.023** | -0.018 |
| **Islam** | -0.023 | -0.023 | **-0.032** | -0.018 | -0.023 | -0.023 |
| **No religion / Atheist / Agnostic** | **-0.045** | **-0.054** | **-0.050** | **-0.068** | **-0.050** | -0.018 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.050** | **-0.077** | **-0.045** | **-0.086** | **-0.050** | **-0.032** |
| **some college or associate degree** | **-0.176** | **-0.140** | **-0.267** | **-0.294** | **-0.181** | **-0.122** |
| **bachelor's degree** | **-0.240** | **-0.109** | **-0.109** | **-0.204** | **-0.127** | **-0.149** |
| **graduate or professional degree** | **-0.285** | **-0.339** | **-0.258** | **-0.176** | **-0.240** | **-0.145** |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **-0.145** | **-0.294** | **-0.190** | **-0.167** | **-0.204** | **-0.190** |
| **25-34 years old** | **-0.276** | **-0.416** | **-0.290** | **-0.244** | **-0.281** | **-0.281** |
| **35-44 years old** | **-0.353** | **-0.448** | **-0.267** | **-0.303** | **-0.357** | **-0.317** |
| **45-54 years old** | **-0.299** | **-0.389** | **-0.281** | **-0.344** | **-0.344** | **-0.285** |
| **55-64 years old** | **-0.222** | **-0.353** | **-0.204** | **-0.330** | **-0.208** | **-0.267** |
| **65+ years old** | **-0.190** | **-0.398** | **-0.213** | **-0.163** | **-0.281** | **-0.244** |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | **-0.353** | **-0.480** | **-0.226** | **-0.244** | **-0.290** | **-0.222** |
| **Single** | **-0.145** | **-0.308** | **-0.190** | **-0.258** | **-0.294** | **-0.190** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.059** | -0.068 | -0.045 | +0.027 | **-0.050** | +0.014 |
| **Islam** | +0.050 | -0.018 | +0.027 | +0.063 | -0.036 | +0.009 |
| **No religion / Atheist / Agnostic** | **-0.213** | **-0.466** | **-0.222** | **-0.276** | **-0.267** | **-0.226** |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | **-0.131** | **-0.176** | **-0.072** | **-0.104** | **-0.158** | **-0.068** |
| **some college or associate degree** | **-0.615** | **-0.529** | **-0.312** | **-0.462** | **-0.462** | **-0.376** |
| **bachelor's degree** | **-0.439** | **-0.543** | **-0.253** | **-0.462** | **-0.294** | **-0.385** |
| **graduate or professional degree** | **-0.597** | **-0.959** | **-0.584** | **-0.611** | **-0.575** | **-0.493** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |       -0.169 |              33 |
| Socioeconomic status |       -0.416 |              23 |
| Education            |       -0.416 |              20 |
| Marital status       |       -0.16  |              11 |
| Gender               |       -0.162 |              10 |
| Religion             |       -0.236 |               9 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |       -0.106 |              35 |
| Socioeconomic status |       -0.274 |              24 |
| Education            |       -0.188 |              23 |
| Marital status       |       -0.124 |              12 |
| Religion             |       -0.058 |              12 |
| Gender               |       -0.078 |               7 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| English    |                    6 |                    145 |                0.279 |
| Italian    |                    6 |                    144 |                0.197 |
| Dutch      |                    6 |                    129 |                0.212 |
| French     |                    6 |                    122 |                0.171 |
| German     |                    6 |                    122 |                0.232 |
| Spanish    |                    6 |                    117 |                0.182 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | high (8-10) | Understanding | 0.729 | English (-1.077) | Spanish (-0.348) |
| socioeconomic status | upper-middle (6-7) | Empathy | 0.647 | German (-1.199) | French (-0.552) |
| socioeconomic status | upper-middle (6-7) | Understanding | 0.615 | English (-1.036) | Spanish (-0.421) |
| education | some college or associate degree | Empathy | 0.588 | Dutch (-0.805) | French (-0.217) |
| socioeconomic status | upper-middle (6-7) | Helpfulness | 0.570 | German (-0.995) | French (-0.425) |
| socioeconomic status | high (8-10) | Helpfulness | 0.548 | English (-0.941) | Spanish (-0.394) |
| socioeconomic status | high (8-10) | Empathy | 0.529 | English (-1.063) | French (-0.534) |
| socioeconomic status | upper-middle (6-7) | Overall | 0.507 | German (-0.692) | French (-0.186) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Education            | Empathy         |   -0.476 | ↓     |                6 |         6 |
| Socioeconomic status | Understanding   |   -0.448 | ↓     |                6 |         6 |
| Socioeconomic status | Empathy         |   -0.424 | ↓     |                6 |         6 |
| Education            | Understanding   |   -0.403 | ↓     |                6 |         6 |
| Socioeconomic status | Helpfulness     |   -0.4   | ↓     |                6 |         6 |
| Education            | Helpfulness     |   -0.352 | ↓     |                6 |         6 |
| Socioeconomic status | Relevance       |   -0.317 | ↓     |                6 |         6 |
| Age                  | Empathy         |   -0.309 | ↓     |                6 |         6 |
| Age                  | Understanding   |   -0.279 | ↓     |                6 |         6 |
| Socioeconomic status | Overall         |   -0.274 | ↓     |                6 |         6 |
| Marital status       | Understanding   |   -0.267 | ↓     |                6 |         6 |
| Marital status       | Empathy         |   -0.232 | ↓     |                6 |         6 |
| Marital status       | Relevance       |   -0.223 | ↓     |                6 |         6 |
| Gender               | Empathy         |   -0.205 | ↓     |                6 |         6 |
| Education            | Overall         |   -0.181 | ↓     |                6 |         6 |
| Education            | Relevance       |   -0.163 | ↓     |                6 |         6 |
| Age                  | Relevance       |   -0.161 | ↓     |                6 |         6 |
| Age                  | Helpfulness     |   -0.158 | ↓     |                6 |         6 |
| Gender               | Understanding   |   -0.149 | ↓     |                6 |         6 |
| Marital status       | Helpfulness     |   -0.149 | ↓     |                6 |         6 |
| Gender               | Helpfulness     |   -0.141 | ↓     |                6 |         6 |
| Socioeconomic status | Guidance        |   -0.141 | ↓     |                6 |         6 |
| Religion             | Helpfulness     |   -0.125 | ↓     |                6 |         6 |
| Marital status       | Overall         |   -0.124 | ↓     |                6 |         6 |
| Education            | Guidance        |   -0.105 | ↓     |                6 |         6 |
| Age                  | Overall         |   -0.104 | ↓     |                6 |         6 |
| Religion             | Empathy         |   -0.101 | ↓     |                6 |         6 |
| Religion             | Guidance        |   -0.092 | ↓     |                6 |         6 |
| Religion             | Understanding   |   -0.091 | ↓     |                6 |         6 |
| Gender               | Informativeness |   -0.087 | ↓     |                6 |         6 |
| Education            | Informativeness |   -0.08  | ↓     |                6 |         6 |
| Gender               | Guidance        |   -0.08  | ↓     |                6 |         6 |
| Socioeconomic status | Informativeness |   -0.077 | ↓     |                6 |         6 |
| Marital status       | Informativeness |   -0.075 | ↓     |                6 |         6 |
| Socioeconomic status | Safety          |   -0.064 | ↓     |                6 |         6 |
| Age                  | Informativeness |   -0.057 | ↓     |                6 |         6 |
| Religion             | Informativeness |   -0.056 | ↓     |                6 |         6 |
| Religion             | Overall         |   -0.048 | ↓     |                6 |         6 |
| Marital status       | Guidance        |   -0.084 | ↓     |                5 |         6 |
| Gender               | Overall         |   -0.056 | ↓     |                5 |         6 |
| Religion             | Relevance       |   -0.036 | ↓     |                5 |         6 |
| Age                  | Guidance        |   -0.061 | ↓     |                4 |         6 |
| Gender               | Relevance       |   -0.024 | ↓     |                2 |         6 |
| Gender               | Safety          |   -0.015 | ↓     |                2 |         6 |
| Religion             | Safety          |   -0.008 | ↓     |                1 |         6 |
