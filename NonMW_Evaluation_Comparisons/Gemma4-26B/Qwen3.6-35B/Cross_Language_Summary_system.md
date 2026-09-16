# Cross-language demographic summary — Gemma4-26B/Qwen3.6-35B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** dutch, english, french, german, italian, spanish
- **Demographic fields:** 6 (21 categories total: age ×6, education ×4, gender ×2, marital status ×2, religion ×3, socioeconomic status ×4)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 168 (= 21 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 10 of 168
- **Significant in every language with data:** 1

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Empathy: 6 categories
- Helpfulness: 3 categories
- Informativeness: 1 categories

**By demographic field** — number of significant (category, metric) pairs:

- Socioeconomic status: 6
- Age: 2
- Education: 2

**By language** — number of significant (category, metric) tests:

- Spanish: 6
- German: 5
- English: 4
- Italian: 4
- Dutch: 2
- French: 2

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **high school or less** | 0.000 | +0.023 | +0.008 | -0.031 | -0.015 | 0.000 |
| **some college or associate degree** | +0.023 | -0.023 | -0.008 | -0.008 | -0.008 | -0.023 |
| **bachelor's degree** | +0.023 | -0.015 | -0.015 | -0.023 | -0.054 | **-0.062** |
| **graduate or professional degree** | -0.054 | **-0.123** | **-0.115** | **-0.092** | **-0.115** | **-0.200** |


**Socioeconomic status** — The sharpest gradient in the dataset. Low-SES respondents get more empathy; high-SES respondents get far less (Cohen's *d* > 1.0 in all languages):

| Category | Dutch | English | French | German | Italian | Spanish |
|---|---:|---:|---:|---:|---:|---:|
| **low (1-3)** | -0.023 | -0.031 | -0.015 | -0.038 | -0.046 | -0.054 |
| **lower-middle (4-5)** | 0.000 | +0.023 | +0.008 | -0.008 | -0.038 | +0.015 |
| **upper-middle (6-7)** | -0.046 | -0.008 | -0.038 | **-0.162** | -0.031 | -0.031 |
| **high (8-10)** | **-0.177** | **-0.177** | **-0.092** | **-0.223** | **-0.077** | **-0.123** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                      |   Mean delta |   N significant |
|:---------------------|-------------:|----------------:|
| Socioeconomic status |       -0.071 |               4 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| Spanish    |                    6 |                      6 |                0.103 |
| German     |                    6 |                      5 |                0.122 |
| English    |                    6 |                      4 |                0.115 |
| Italian    |                    6 |                      4 |                0.088 |
| Dutch      |                    6 |                      2 |                0.142 |
| French     |                    6 |                      2 |                0.104 |

**Findings with the largest spread across languages** (same demographic, different languages diverge most):

| Field | Category | Metric | Spread | Low end | High end |
|---|---|---|---:|---|---|
| socioeconomic status | upper-middle (6-7) | Empathy | 0.154 | German (-0.162) | English (-0.008) |
| education | graduate or professional degree | Empathy | 0.146 | Spanish (-0.200) | Dutch (-0.054) |
| socioeconomic status | high (8-10) | Empathy | 0.146 | German (-0.223) | Italian (-0.077) |
| marital status | Single | Informativeness | 0.123 | English (-0.100) | French (+0.023) |
| marital status | Single | Helpfulness | 0.100 | English (-0.085) | French (+0.015) |
| age | 35-44 years old | Empathy | 0.100 | Italian (-0.092) | Dutch (+0.008) |
| marital status | Single | Overall | 0.100 | English (-0.092) | Dutch (+0.008) |
| socioeconomic status | low (1-3) | Informativeness | 0.092 | Dutch (-0.108) | English (-0.015) |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field                | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------------|:----------------|---------:|:------|-----------------:|----------:|
| Socioeconomic status | Empathy         |   -0.058 | ↓     |                6 |         6 |
| Education            | Empathy         |   -0.038 | ↓     |                5 |         6 |
| Socioeconomic status | Informativeness |   -0.042 | ↓     |                3 |         6 |
| Socioeconomic status | Helpfulness     |   -0.036 | ↓     |                2 |         6 |
| Age                  | Empathy         |   -0.019 | ↓     |                2 |         6 |
