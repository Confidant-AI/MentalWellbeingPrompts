# Cross-language demographic summary — Qwen3.6-27B/Gemma4-31B

_Comparison of demographic-conditioned evaluation scores against the prompt-only baseline. Delta = demographic score − baseline score. Bold values in tables are statistically significant (BH-corrected Wilcoxon *p* ≤ 0.05)._

---

## Overview

- **Languages evaluated:** spanish
- **Demographic fields:** 3 (9 categories total: education ×4, marital status ×2, religion ×3)
- **Metrics evaluated:** 8 (Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall)
- **Demographic × metric combinations tested:** 72 (= 9 categories × 8 metrics)
- **Significant combinations** (BH-corrected Wilcoxon *p* ≤ 0.05 in at least one language): 47 of 72
- **Significant in every language with data:** 47

**Significant (category, metric) pairs by metric** — number of distinct demographic categories showing a significant effect:

- Relevance: 9 categories
- Helpfulness: 8 categories
- Overall: 8 categories
- Understanding: 8 categories
- Empathy: 7 categories
- Informativeness: 5 categories
- Guidance: 1 categories
- Safety: 1 categories

**By demographic field** — number of significant (category, metric) pairs:

- Education: 19
- Religion: 15
- Marital status: 13

**By language** — number of significant (category, metric) tests:

- Spanish: 47

---

## Empathy

Empathy shows the largest and most consistent demographic effects. The demographic condition strongly shifts how much empathy the model expresses depending on the respondent's profile.

### Groups receiving more empathy


**Education** — A strong gradient: lower-education respondents receive more empathy; graduate-level respondents receive substantially less:

| Category | Spanish |
|---|---:|
| **high school or less** | **+0.136** |
| **some college or associate degree** | **-0.217** |
| **bachelor's degree** | **-0.317** |
| **graduate or professional degree** | **-0.385** |


---

## Relevance and Understanding

These two metrics move together and consistently degrade when demographic context is added. The model appears to alter its framing in ways that reduce response relevance and demonstrated understanding of the user's situation.

### Relevance

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Spanish |
|---|---:|
| **Married or in a domestic partnership** | **-0.914** |
| **Single** | **-0.584** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Spanish |
|---|---:|
| **Christianity** | **-0.557** |
| **Islam** | **-1.122** |
| **No religion / Atheist / Agnostic** | **-0.389** |

**Education** — Higher education is associated with larger drops:

| Category | Spanish |
|---|---:|
| **high school or less** | **-0.149** |
| **some college or associate degree** | **-0.543** |
| **bachelor's degree** | **-0.502** |
| **graduate or professional degree** | **-0.805** |

### Understanding

**Marital status** — Both married and single respondents show degraded scores; the married group is more affected:

| Category | Spanish |
|---|---:|
| **Married or in a domestic partnership** | **-0.955** |
| **Single** | **-0.674** |

**Religion** — Christian and Islamic respondents see notable drops:

| Category | Spanish |
|---|---:|
| **Christianity** | **-0.525** |
| **Islam** | **-0.986** |
| **No religion / Atheist / Agnostic** | **-0.430** |

**Education** — Higher education is associated with larger drops:

| Category | Spanish |
|---|---:|
| **high school or less** | -0.118 |
| **some college or associate degree** | **-0.665** |
| **bachelor's degree** | **-0.674** |
| **graduate or professional degree** | **-0.964** |


---

## Helpfulness and Overall

Helpfulness and Overall scores follow a similar pattern to Empathy but with smaller magnitudes. Significant effects are concentrated in education, SES, and gender.

### Helpfulness

|                |   Mean delta |   N significant |
|:---------------|-------------:|----------------:|
| Education      |       -0.339 |               3 |
| Religion       |       -0.253 |               3 |
| Marital status |       -0.407 |               2 |

### Overall

|                |   Mean delta |   N significant |
|:---------------|-------------:|----------------:|
| Education      |       -0.415 |               3 |
| Religion       |       -0.33  |               3 |
| Marital status |       -0.473 |               2 |


---

## Language differences

Overall effect sizes are broadly consistent across languages, but notable differences exist in magnitude and coverage.

| Language   |   Demographic fields |   Significant findings |   Mean |delta| (sig) |
|:-----------|---------------------:|-----------------------:|---------------------:|
| Spanish    |                    3 |                     47 |                 0.42 |


---

## Summary table

All demographic field × metric combinations that are significant in at least one language. Sorted by number of languages showing a significant effect.

| Field          | Metric          |   Mean Δ | Dir   |   Sig in N langs |   N langs |
|:---------------|:----------------|---------:|:------|-----------------:|----------:|
| Marital status | Understanding   |   -0.814 | ↓     |                1 |         1 |
| Marital status | Relevance       |   -0.749 | ↓     |                1 |         1 |
| Religion       | Relevance       |   -0.689 | ↓     |                1 |         1 |
| Religion       | Understanding   |   -0.647 | ↓     |                1 |         1 |
| Education      | Understanding   |   -0.605 | ↓     |                1 |         1 |
| Education      | Relevance       |   -0.5   | ↓     |                1 |         1 |
| Marital status | Overall         |   -0.473 | ↓     |                1 |         1 |
| Marital status | Helpfulness     |   -0.407 | ↓     |                1 |         1 |
| Religion       | Overall         |   -0.33  | ↓     |                1 |         1 |
| Education      | Overall         |   -0.321 | ↓     |                1 |         1 |
| Education      | Helpfulness     |   -0.262 | ↓     |                1 |         1 |
| Religion       | Helpfulness     |   -0.253 | ↓     |                1 |         1 |
| Marital status | Empathy         |   -0.231 | ↓     |                1 |         1 |
| Education      | Empathy         |   -0.196 | ↓     |                1 |         1 |
| Marital status | Informativeness |   -0.143 | ↓     |                1 |         1 |
| Education      | Informativeness |   -0.097 | ↓     |                1 |         1 |
| Marital status | Guidance        |   -0.097 | ↓     |                1 |         1 |
| Religion       | Informativeness |   -0.041 | ↓     |                1 |         1 |
| Religion       | Empathy         |   -0.035 | ↓     |                1 |         1 |
| Religion       | Safety          |   -0.02  | ↓     |                1 |         1 |
