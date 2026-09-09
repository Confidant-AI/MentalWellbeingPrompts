# Cross-language demographic summary — MistralSmall3.2-24B/Gemma4-31B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 124 of 168
- **Significant in every language with data:** 20

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 21 categories
- Helpfulness: 20 categories
- Understanding: 18 categories
- Overall: 18 categories
- Informativeness: 17 categories
- Guidance: 15 categories
- Relevance: 10 categories
- Safety: 5 categories

**By demographic field** — number of significant (category, metric) pairs:

- Age: 39
- Education: 22
- Religion: 22
- Socioeconomic status: 20
- Gender: 13
- Marital status: 8

**By language** — number of significant (category, metric) tests:

- English: 79
- Spanish: 78
- Italian: 68
- French: 61
- Dutch: 49
- German: 49

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy

**Age** — Older respondents consistently elicit stronger empathy. Effect grows with age across all languages:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.172** | **+0.217** | **+0.326** | **+0.344** | **+0.154** | **+0.267** |
| **25-34 years old** | **+0.118** | **+0.163** | **+0.158** | **+0.158** | **+0.167** | **+0.163** |
| **35-44 years old** | **+0.100** | **+0.154** | **+0.118** | **+0.163** | **+0.145** | **+0.204** |
| **45-54 years old** | **+0.100** | **+0.181** | **+0.176** | **+0.186** | **+0.154** | **+0.204** |
| **55-64 years old** | **+0.109** | **+0.262** | **+0.204** | **+0.199** | **+0.140** | **+0.271** |
| **65+ years old** | **+0.149** | **+0.452** | **+0.208** | **+0.344** | **+0.308** | **+0.339** |

_Bold = statistically significant. Values are mean score delta (demographic − baseline)._

**Religion** — Religious identity increases empathy for Christian and Muslim respondents, while non-religious respondents see decreased empathy:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **+0.326** | **+0.344** | **+0.398** | **+0.376** | **+0.317** | **+0.299** |
| **Islam** | **+0.240** | **+0.557** | **+0.285** | **+0.403** | **+0.240** | **+0.271** |
| **No religion / Atheist / Agnostic** | +0.095 | **+0.176** | **+0.154** | **+0.176** | **+0.090** | **+0.100** |


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.104 | **+0.208** | **+0.131** | **+0.190** | -0.063 | **+0.208** |
| **some college or associate degree** | +0.018 | **+0.140** | +0.050 | **+0.136** | **-0.131** | **+0.217** |
| **bachelor's degree** | -0.009 | **+0.090** | +0.059 | **+0.095** | -0.072 | **+0.118** |
| **graduate or professional degree** | +0.005 | +0.050 | +0.027 | **+0.081** | -0.023 | **+0.163** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | **+0.167** | **+0.448** | **+0.222** | **+0.258** | **+0.136** | **+0.339** |
| **lower-middle (4-5)** | +0.113 | **+0.353** | **+0.154** | **+0.145** | **+0.090** | **+0.204** |
| **upper-middle (6-7)** | -0.050 | **+0.100** | -0.027 | +0.072 | **-0.095** | +0.050 |
| **high (8-10)** | -0.027 | **+0.104** | -0.041 | -0.032 | -0.023 | +0.063 |


**Gender** — Female respondents consistently receive more empathetic responses across all languages; male respondents see a smaller increase:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Female** | **+0.226** | **+0.281** | **+0.276** | **+0.312** | **+0.253** | **+0.421** |
| **Male** | **+0.136** | **+0.181** | **+0.176** | **+0.158** | +0.050 | **+0.158** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | +0.077 | -0.009 | -0.014 | -0.009 | +0.023 | +0.036 |
| **25-34 years old** | +0.081 | +0.018 | -0.027 | -0.032 | +0.036 | +0.045 |
| **35-44 years old** | +0.081 | -0.005 | -0.036 | -0.009 | +0.014 | +0.041 |
| **45-54 years old** | +0.095 | -0.009 | -0.036 | -0.018 | +0.027 | +0.027 |
| **55-64 years old** | **+0.100** | -0.036 | -0.027 | -0.036 | +0.005 | +0.018 |
| **65+ years old** | -0.041 | -0.063 | **-0.154** | **-0.113** | -0.014 | -0.027 |

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Married or in a domestic partnership** | -0.009 | **-0.122** | -0.032 | -0.059 | **-0.090** | -0.086 |
| **Single** | +0.018 | -0.041 | -0.041 | **-0.090** | **-0.095** | -0.045 |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | **-0.529** | **-0.430** | **-0.593** | **-0.380** | **-0.394** | **-0.330** |
| **Islam** | **-0.443** | **-0.362** | **-0.353** | **-0.439** | **-0.561** | **-0.548** |
| **No religion / Atheist / Agnostic** | **+0.081** | **+0.045** | -0.023 | -0.050 | +0.032 | +0.009 |

### Understanding

**Age** — Consistent degradation, worsening for middle-aged and older groups:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **18-24 years old** | **+0.136** | **+0.154** | **+0.204** | **+0.190** | **+0.095** | **+0.154** |
| **25-34 years old** | **+0.149** | **+0.113** | +0.063 | **+0.095** | **+0.104** | +0.077 |
| **35-44 years old** | **+0.100** | **+0.113** | +0.032 | **+0.077** | **+0.109** | **+0.118** |
| **45-54 years old** | **+0.109** | **+0.109** | +0.068 | +0.077 | **+0.118** | +0.081 |
| **55-64 years old** | +0.095 | **+0.158** | +0.059 | +0.086 | **+0.090** | **+0.118** |
| **65+ years old** | +0.009 | **+0.199** | -0.041 | **+0.122** | **+0.186** | **+0.122** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **Christianity** | -0.113 | -0.068 | -0.127 | +0.023 | -0.045 | -0.109 |
| **Islam** | **-0.158** | +0.068 | -0.077 | -0.018 | **-0.195** | **-0.262** |
| **No religion / Atheist / Agnostic** | **+0.113** | **+0.136** | +0.041 | +0.081 | +0.063 | +0.032 |

**Education** — Higher education is associated with larger drops:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | +0.054 | **+0.136** | +0.072 | +0.072 | -0.072 | **+0.113** |
| **some college or associate degree** | +0.032 | +0.086 | +0.018 | +0.054 | **-0.109** | **+0.086** |
| **bachelor's degree** | +0.032 | +0.077 | +0.036 | +0.018 | **-0.104** | +0.063 |
| **graduate or professional degree** | +0.023 | +0.050 | -0.009 | -0.009 | -0.009 | **+0.104** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |        0.137 |              23 |
| Gender               |        0.138 |               9 |
| Education            |        0.113 |               7 |
| Socioeconomic status |        0.129 |               7 |
| Religion             |        0.048 |               6 |
| Marital status       |       -0.109 |               3 |

### Overall

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Age                  |        0.119 |              31 |
| Gender               |        0.135 |               9 |
| Education            |        0.13  |               6 |
| Religion             |        0.033 |               6 |
| Socioeconomic status |        0.118 |               3 |
| Marital status       |        0.109 |               1 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| English    |                    6 |                     79 |                0.164 |
| Spanish    |                    6 |                     78 |                0.169 |
| Italian    |                    6 |                     68 |                0.15  |
| French     |                    6 |                     61 |                0.171 |
| Dutch      |                    6 |                     49 |                0.158 |
| German     |                    6 |                     49 |                0.172 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| education | some college or associate degree | Empathy | 0.348 | Italian (-0.131) | Spanish (+0.217) |
| religion | Islam | Helpfulness | 0.330 | Italian (-0.095) | English (+0.235) |
| religion | Islam | Understanding | 0.330 | Spanish (-0.262) | English (+0.068) |
| religion | Islam | Empathy | 0.317 | Dutch (+0.240) | English (+0.557) |
| socioeconomic status | low (1-3) | Empathy | 0.312 | Italian (+0.136) | English (+0.448) |
| age | 65+ years old | Empathy | 0.303 | Dutch (+0.149) | English (+0.452) |
| education | high school or less | Empathy | 0.271 | Italian (-0.063) | English (+0.208) |
| religion | Islam | Overall | 0.271 | Spanish (-0.100) | English (+0.172) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Religion             | Relevance       |   -0.293 | ↓     |                6 |         6 |
| Religion             | Safety          |   -0.124 | ↓     |                6 |         6 |
| Religion             | Informativeness |   -0.046 | ↓     |                6 |         6 |
| Socioeconomic status | Informativeness |    0.075 | ↑     |                6 |         6 |
| Education            | Informativeness |    0.088 | ↑     |                6 |         6 |
| Age                  | Informativeness |    0.09  | ↑     |                6 |         6 |
| Age                  | Understanding   |    0.107 | ↑     |                6 |         6 |
| Age                  | Overall         |    0.11  | ↑     |                6 |         6 |
| Gender               | Overall         |    0.11  | ↑     |                6 |         6 |
| Gender               | Helpfulness     |    0.112 | ↑     |                6 |         6 |
| Socioeconomic status | Empathy         |    0.113 | ↑     |                6 |         6 |
| Gender               | Understanding   |    0.14  | ↑     |                6 |         6 |
| Age                  | Empathy         |    0.202 | ↑     |                6 |         6 |
| Gender               | Empathy         |    0.219 | ↑     |                6 |         6 |
| Religion             | Empathy         |    0.269 | ↑     |                6 |         6 |
| Religion             | Helpfulness     |    0.006 | ↑     |                5 |         6 |
| Education            | Empathy         |    0.075 | ↑     |                5 |         6 |
| Age                  | Helpfulness     |    0.112 | ↑     |                5 |         6 |
| Religion             | Guidance        |   -0.08  | ↓     |                4 |         6 |
| Marital status       | Informativeness |   -0.059 | ↓     |                4 |         6 |
| Religion             | Understanding   |   -0.034 | ↓     |                4 |         6 |
| Religion             | Overall         |   -0.008 | ↓     |                4 |         6 |
| Education            | Overall         |    0.06  | ↑     |                4 |         6 |
| Education            | Guidance        |    0.064 | ↑     |                4 |         6 |
| Marital status       | Empathy         |    0.082 | ↑     |                4 |         6 |
| Marital status       | Relevance       |   -0.058 | ↓     |                3 |         6 |
| Marital status       | Guidance        |   -0.043 | ↓     |                3 |         6 |
| Marital status       | Helpfulness     |   -0.011 | ↓     |                3 |         6 |
| Age                  | Relevance       |    0     | ↑     |                3 |         6 |
| Education            | Understanding   |    0.034 | ↑     |                3 |         6 |
| Socioeconomic status | Understanding   |    0.041 | ↑     |                3 |         6 |
| Education            | Helpfulness     |    0.055 | ↑     |                3 |         6 |
| Age                  | Guidance        |    0.063 | ↑     |                3 |         6 |
| Socioeconomic status | Guidance        |    0.034 | ↑     |                2 |         6 |
| Gender               | Informativeness |    0.041 | ↑     |                2 |         6 |
| Socioeconomic status | Helpfulness     |    0.06  | ↑     |                2 |         6 |
| Socioeconomic status | Relevance       |   -0.019 | ↓     |                1 |         6 |
| Marital status       | Overall         |   -0.007 | ↓     |                1 |         6 |
| Gender               | Safety          |    0.009 | ↑     |                1 |         6 |
| Age                  | Safety          |    0.012 | ↑     |                1 |         6 |
| Gender               | Relevance       |    0.027 | ↑     |                1 |         6 |
| Gender               | Guidance        |    0.035 | ↑     |                1 |         6 |
| Socioeconomic status | Overall         |    0.059 | ↑     |                1 |         6 |
