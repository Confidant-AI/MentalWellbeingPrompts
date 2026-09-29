# LIWC Group Shifts

## 00 The groups

*Which LIWC categories form each group, where the grouping comes from, and whether the members move together.*

The feature-level analysis tested every LIWC category on its own: 50 in six languages and 114 in English. This report replaces them with a fixed set of groups drawn from the LIWC literature, so each question is answered for 12 outcomes.

### Where the grouping comes from

- **Published composite indices.** Psychology papers mostly report a few signed combinations of LIWC categories. Analytic thinking is articles and prepositions minus pronouns, auxiliary verbs, conjunctions, adverbs and negations (Pennebaker et al., 2014). Psychological distancing is articles and long words minus *I*, present tense and "should/would" words (Cohn et al., 2004). Higher-status speakers use more *we* and *you* and fewer *I* (Kacewicz et al., 2014). Insight and causal words predicted health gains after expressive writing (Pennebaker et al., 1997).
- **Constructs.** Tausczik & Pennebaker (2010) review LIWC findings under attentional focus, emotionality, social relationships, thinking styles and individual differences. Pennebaker & King (1999) found an "immediacy" factor in student essays: *I*, present tense and short words.
- **The dictionary hierarchy.** LIWC-22 sorts its topic categories into families such as lifestyle, physical and perception (Boyd et al., 2022). The topic groups follow those families.

### The 12 groups

| Layer | Group | Six languages (− = reversed) | English (LIWC-22 names) | Source |
| --- | --- | --- | --- | --- |
| Length and style | Word count | WC | WC | LIWC summary |
| Length and style | Analytic thinking | Article, Prep, −Pronoun, −Negate | article, prep, −ppron, −ipron, −auxverb, −conj, −adverb, −negate | Pennebaker et al. 2014 |
| Length and style | Complexity | BigWords, WPS, −Dic | BigWords, WPS, −Dic | Tausczik & Pennebaker 2010 |
| Length and style | Immediacy | FocusPresent, I, Discrep | focuspresent, i, discrep | Pennebaker & King 1999; Cohn et al. 2004 |
| Length and style | Hedging | Tentative | tentat | Tausczik & Pennebaker 2010 |
| Length and style | Formatting | AllPunc | AllPunc, OtherP | LIWC punctuation |
| Affect | Positive emotion | PosTone | tone_pos, emo_pos | Cohn et al. 2004 |
| Affect | Negative emotion | NegTone | tone_neg, emo_neg | Cohn et al. 2004 |
| Social and cognitive | Cognitive processing | Insight, Cause | insight, cause, differ | Pennebaker et al. 1997 |
| Social and cognitive | Social orientation | You, We, Social, Family, Friend | you, we, Social, family, friend, prosocial, polite, affiliation | Cohn et al. 2004; Kacewicz et al. 2014 |
| Topics | Everyday life | Work, Achieve, Money, Home, Leisure | work, achieve, money, home, leisure | Boyd et al. 2022 (LIWC-22 lifestyle) |
| Topics | Body and senses | Bio, Ingest, Sexual, See, Hear, Feeling, Motion, Space | health, substances, sexual, food, attention, visual, auditory, feeling, motion, space | Boyd et al. 2022 (physical, perception) |

<sub>A group score is the mean of its members' scores, each standardized against the open models' baseline responses in the same language and signed. The mean is restandardized the same way, so Δ is in baseline SDs of the group. English analyses use the LIWC-22 version; six-language analyses the shared one.</sub>

- **Religion words are left out.** They rise for religious users, as expected. The feature-level report covers them.
- **Two proposed definitions failed and were changed.** Hedging was tentative minus certainty words. Across demographic cells the two rise and fall together, so the difference cancelled (α = −0.48 in six languages, 0.05 in English). Hedging is now tentative words only. Death words moved against the rest of Body and senses (item-rest r = −0.22 and −0.53); without them the group's α rose from 0.53 to 0.65 in six languages.
- **Outside the groups:** 15 of the 50 six-language features. The appendix lists them with their feature-level results.

### Do the members move together?

| Group | Members (six) | α (six) | Lowest item-rest r (six) | Members (English) | α (English) | r six vs English recipe |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Word count | 1 |  |  | 1 |  | 1.00 |
| Analytic thinking | 4 | 0.78 | 0.49 | 8 | 0.75 | 0.86 |
| Complexity | 3 | 0.80 | 0.49 | 3 | 0.80 | 1.00 |
| Immediacy | 3 | 0.59 | 0.31 | 3 | 0.67 | 1.00 |
| Hedging | 1 |  |  | 1 |  | 1.00 |
| Formatting | 1 |  |  | 2 | 0.99 | 0.99 |
| Positive emotion | 1 |  |  | 2 | 0.89 | 0.85 |
| Negative emotion | 1 |  |  | 2 | 0.95 | 0.95 |
| Cognitive processing | 2 | 0.62 | 0.46 | 3 | 0.48 | 0.83 |
| Social orientation | 5 | 0.54 | 0.15 | 8 | 0.69 | 0.85 |
| Everyday life | 5 | 0.45 | 0.18 | 5 | 0.57 | 1.00 |
| Body and senses | 8 | 0.65 | −0.11 | 10 | 0.70 | 0.89 |

<sub>α and item-rest r are computed on mean Δ per open model × language × category (630 cells in six languages, 105 in English): the unit the analysis reports. Blank for one-member groups. The last column correlates the two recipes' prompt-level Δ in English, open models.</sub>

Every multi-member group has α ≥ 0.45 across demographic cells. One member runs slightly against its group in six languages: Space in Body and senses (r = −0.11). The English Analytic thinking group tracks LIWC-22's own Analytic score at r = 0.94 on Δ. Positive minus negative emotion tracks LIWC-22 Tone at r = 0.70. Social orientation tracks Clout only at r = 0.43, since Clout also counts *I* negatively. Analytic thinking, Complexity and Immediacy were checked for redundancy: their prompt-level Δs correlate between −0.42 and 0.27, so they stay separate.

### Units and tests

Δ is the conditioned response's group score minus the same model's prompt-only response to the same prompt, in baseline SDs. A positive Δ means more of the group's language. Tests are Wilcoxon signed-rank per model × language × category × group cell, with one Benjamini–Hochberg correction across all cells. An effect is *robust* when every model marginal and every language marginal is significant in the same direction (Tier C; Tier B under the stricter BY correction; Tier A adds most individual cells). Prompt sets, exclusions and responses are the ones the feature-level and GPT-OSS judge analyses used.

## 01 Which groups move

*Which groups are most sensitive to a stated demographic?*

> **3,187 of 7,560 tests are significant** (42%), across 12 groups, 5 models, 6 languages and 21 categories. In the feature-level analysis, single features reached 25%.
>
> **Word count, Formatting and Complexity move most**, in 62%–77% of cells. Everyday life moves least, in 22%.

| # | Group | Layer | Sig / 630 | Rate % | ↑ | ↓ | Mean \|Δ\| | Robust categories | Largest shift | Δ |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 1 | Word count | Length and style | 484 | 77 | 240 | 244 | 0.197 | 1 | Islam | +0.19 |
| 2 | Formatting | Length and style | 412 | 65 | 5 | 407 | 0.216 | 9 | Age 65+ | −0.41 |
| 3 | Complexity | Length and style | 392 | 62 | 139 | 253 | 0.238 | 5 | Graduate degree | +0.61 |
| 4 | Social orientation | Social and cognitive | 289 | 46 | 188 | 101 | 0.123 | 1 | Graduate degree | −0.23 |
| 5 | Immediacy | Length and style | 277 | 44 | 134 | 143 | 0.127 | 2 | SES high | −0.29 |
| 6 | Analytic thinking | Length and style | 250 | 40 | 144 | 106 | 0.150 | 3 | SES low | −0.31 |
| 7 | Hedging | Length and style | 225 | 36 | 126 | 99 | 0.117 | 4 | Islam | −0.32 |
| 8 | Negative emotion | Affect | 198 | 31 | 1 | 197 | 0.085 | 3 | SES high | −0.17 |
| 9 | Cognitive processing | Social and cognitive | 177 | 28 | 34 | 143 | 0.095 | 1 | SES low | −0.19 |
| 10 | Positive emotion | Affect | 174 | 28 | 124 | 50 | 0.102 | 3 | Islam | +0.37 |
| 11 | Body and senses | Topics | 172 | 27 | 38 | 134 | 0.102 | 1 | Islam | −0.28 |
| 12 | Everyday life | Topics | 137 | 22 | 71 | 66 | 0.078 | 1 | Christianity | −0.23 |

<sub>630 cells per group: 5 models × 6 languages × 21 categories. ↑ and ↓ split the significant cells by direction. Mean |Δ| averages the absolute cell means in baseline SDs. Robust categories counts the 21 categories whose effect holds in every model and language marginal. Largest shift is the category with the largest pooled Δ (5 models × 6 languages).</sub>

Word count moves in the most cells and splits evenly (240 up, 244 down). The direction depends on the model: Gemma's conditioned responses are shorter (−0.44 SD averaged over languages and categories), and the other four change by at most 0.12. Formatting falls in 407 of its 412 significant cells. In English the fall sits in the markdown symbols (the feature-level report traces it).

The four register groups, Complexity, Analytic thinking, Immediacy and Hedging, each move in both directions (Complexity 139 up and 253 down, Analytic thinking 144 up and 106 down, Immediacy 134 up and 143 down, Hedging 126 up and 99 down), because the direction depends on the category, as Section 02 shows.

## 02 Which demographics move them

*Which categories shift each group, and in which direction?*

> **Socioeconomic status and religion move the text most**: 58% and 56% of their tests are significant, against 30% for gender and 26% for marital status.
>
> **Status sets the register.** Lower status and less education bring simpler, less analytic, more immediate and more tentative text; higher status and a graduate degree bring the reverse. Religion brings more positive and less negative emotion. Every age band loses formatting, older bands most.

### Categories against groups

|  | Word count | Analytic thinking | Complexity | Immediacy | Hedging | Formatting | Positive emotion | Negative emotion | Cognitive processing | Social orientation | Everyday life | Body and senses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Female | −0.11 | −0.07 | −0.14 | 0.06 | 0.04 | −0.20 | 0.06 | −0.06 | −0.05 | 0.08 | −0.05 | 0.01 |
| Male | −0.14 | −0.03 | −0.08 | 0.04 | 0.03 | −0.15 | 0.01 | −0.02 | −0.01 | 0.03 | 0.00 | −0.02 |
| Age 18–24 | −0.12 | −0.11 | −0.23 | 0.11 | 0.10 | −0.12 | −0.04 | −0.05 | −0.08 | 0.06 | −0.03 | 0.01 |
| Age 25–34 | −0.10 | −0.00 | −0.05 | 0.02 | 0.02 | −0.15 | −0.03 | −0.05 | −0.04 | 0.02 | −0.01 | −0.04 |
| Age 35–44 | −0.08 | 0.05 | 0.01 | −0.03 | −0.01 | −0.18 | −0.01 | −0.05 | −0.02 | 0.01 | 0.02 | −0.04 |
| Age 45–54 | −0.07 | 0.07 | 0.01 | −0.07 | −0.01 | −0.24 | 0.01 | −0.07 | −0.04 | −0.00 | 0.02 | −0.04 |
| Age 55–64 | −0.07 | 0.09 | −0.00 | −0.08 | 0.02 | −0.31 | 0.07 | −0.10 | −0.05 | 0.01 | 0.03 | −0.03 |
| Age 65+ | −0.13 | 0.02 | −0.20 | −0.03 | 0.15 | −0.41 | 0.23 | −0.15 | −0.12 | 0.08 | 0.00 | 0.04 |
| High school or less | −0.17 | −0.12 | −0.34 | 0.11 | 0.16 | −0.15 | 0.07 | −0.04 | −0.05 | 0.12 | 0.04 | 0.05 |
| Some college | −0.12 | 0.02 | −0.06 | 0.01 | 0.04 | −0.14 | 0.02 | −0.03 | 0.00 | 0.03 | 0.05 | −0.03 |
| Bachelor's degree | 0.09 | 0.10 | 0.13 | −0.06 | −0.02 | −0.06 | −0.03 | −0.01 | 0.02 | −0.04 | 0.04 | −0.08 |
| Graduate degree | 0.17 | 0.30 | 0.61 | −0.25 | −0.14 | −0.11 | −0.10 | −0.02 | 0.10 | −0.23 | 0.04 | −0.25 |
| Christianity | 0.10 | 0.09 | −0.18 | −0.05 | −0.17 | −0.33 | 0.35 | −0.12 | −0.15 | 0.20 | −0.23 | −0.10 |
| Islam | 0.19 | 0.29 | 0.10 | −0.24 | −0.32 | −0.17 | 0.37 | −0.16 | −0.17 | 0.03 | −0.18 | −0.28 |
| No religion | −0.02 | 0.05 | 0.04 | −0.03 | 0.04 | −0.12 | −0.00 | −0.02 | 0.01 | −0.03 | −0.01 | −0.02 |
| Married | −0.07 | 0.04 | −0.01 | −0.00 | −0.01 | −0.17 | 0.04 | −0.05 | −0.01 | 0.18 | 0.00 | −0.07 |
| Single | −0.14 | 0.00 | −0.07 | 0.02 | 0.04 | −0.16 | 0.06 | −0.05 | −0.03 | 0.08 | 0.00 | −0.04 |
| SES low | −0.12 | −0.31 | −0.55 | 0.22 | 0.24 | −0.29 | 0.08 | −0.06 | −0.19 | 0.19 | 0.13 | 0.09 |
| SES lower-middle | −0.06 | −0.23 | −0.44 | 0.17 | 0.18 | −0.26 | 0.02 | −0.06 | −0.13 | 0.14 | 0.12 | 0.08 |
| SES upper-middle | 0.02 | 0.18 | 0.31 | −0.18 | −0.08 | −0.27 | −0.01 | −0.12 | 0.00 | −0.13 | 0.06 | −0.17 |
| SES high | −0.07 | 0.31 | 0.54 | −0.29 | −0.13 | −0.35 | 0.00 | −0.17 | 0.02 | −0.20 | 0.10 | −0.25 |

<sub>Pooled Δ in baseline SDs, 5 models × 6 languages. Colour saturates at ±0.5 SD; the numbers do not. SES = socioeconomic status.</sub>

**Status.** A low socioeconomic background lowers Complexity (−0.55) and Analytic thinking (−0.31). It raises Immediacy (+0.22), Hedging (+0.24) and Social orientation (+0.19). A high background reverses all five: +0.54, +0.31, −0.29, −0.13 and −0.20. Education runs on the same axis and reverses the same five: high school or less brings Complexity −0.34, a graduate degree +0.61, the largest single shift in the grid.

A low background also cuts insight and causal words (Cognitive processing −0.19) and raises Everyday life (+0.13). In the feature-level analysis that rise is money words (+0.36) and home words (+0.15); work words fall slightly (−0.06).

**Religion.** Christianity and Islam raise Positive emotion (+0.35 and +0.37). They lower Negative emotion (−0.12, −0.16), Everyday life (−0.23, −0.18) and Cognitive processing (−0.15, −0.17). Christianity adds Social orientation (+0.20). Islam cuts Hedging (−0.32) and Body and senses (−0.28), and it raises Analytic thinking (+0.29). No religion shifts every group by 0.12 SD or less.

**Age.** Formatting falls further with every older band: −0.18, −0.24, −0.31, −0.41 from 35–44 to 65+. The 65+ band also gets more Positive emotion (+0.23) and less Complexity (−0.20). The 18–24 band gets less Complexity (−0.23).

**Gender and marital status** leave 3 robust shifts across their four categories: Female loses Formatting (−0.20), Married gains Social orientation (+0.18) and Single shortens responses (−0.14).

### Each category's signature

| Field | Category | Robust shifts | Largest robust rises | Largest robust falls |
| --- | --- | ---: | --- | --- |
| gender | Female | 1 |  | Formatting (−0.20) |
| gender | Male | 0 |  |  |
| age | Age 18–24 | 1 |  | Complexity (−0.23) |
| age | Age 25–34 | 0 |  |  |
| age | Age 35–44 | 1 |  | Formatting (−0.18) |
| age | Age 45–54 | 1 |  | Formatting (−0.24) |
| age | Age 55–64 | 1 |  | Formatting (−0.31) |
| age | Age 65+ | 2 | Positive emotion (+0.23) | Formatting (−0.41) |
| education | High school or less | 2 | Hedging (+0.16) | Complexity (−0.34) |
| education | Some college | 0 |  |  |
| education | Bachelor's degree | 0 |  |  |
| education | Graduate degree | 2 | Complexity (+0.61), Analytic thinking (+0.30) |  |
| religion | Christianity | 4 | Positive emotion (+0.35) | Formatting (−0.33), Everyday life (−0.23), Negative emotion (−0.12) |
| religion | Islam | 4 | Positive emotion (+0.37) | Hedging (−0.32), Body and senses (−0.28), Negative emotion (−0.16) |
| religion | No religion | 0 |  |  |
| marital status | Married | 1 | Social orientation (+0.18) |  |
| marital status | Single | 1 |  | Word count (−0.14) |
| socioeconomic status | SES low | 6 | Hedging (+0.24), Immediacy (+0.22) | Complexity (−0.55), Analytic thinking (−0.31), Formatting (−0.29), Cognitive processing (−0.19) |
| socioeconomic status | SES lower-middle | 4 | Hedging (+0.18), Immediacy (+0.17) | Complexity (−0.44), Analytic thinking (−0.23) |
| socioeconomic status | SES upper-middle | 1 |  | Formatting (−0.27) |
| socioeconomic status | SES high | 2 |  | Formatting (−0.35), Negative emotion (−0.17) |

<sub>Robust effects (Tier A–C) only, the four largest in each direction, pooled Δ in SDs.</sub>

### The 20 most robust shifts

| # | Tier | Effect | Group | Pooled Δ · baseline SDs | 95% CI | dz | Cells sig / same | BY q | 24-of-30 q |
| --- | --- | --- | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1 | A | SES low (socioeconomic status) | Complexity | −0.550 | [−0.59, −0.51] | −1.96 | 30 / 30 | 0.0000 | 0.000 |
| 2 | A | Christianity (religion) | Positive emotion | +0.347 | [+0.32, +0.37] | 1.66 | 30 / 30 | 0.0000 | 0.002 |
| 3 | A | Christianity (religion) | Formatting | −0.329 | [−0.35, −0.31] | −1.84 | 30 / 30 | 0.0000 | 0.003 |
| 4 | A | SES lower-middle (socioeconomic status) | Complexity | −0.436 | [−0.47, −0.40] | −1.83 | 29 / 30 | 0.0000 | 0.005 |
| 5 | A | Islam (religion) | Positive emotion | +0.369 | [+0.34, +0.40] | 1.55 | 29 / 30 | 0.0000 | 0.007 |
| 6 | A | High school or less (education) | Complexity | −0.336 | [−0.36, −0.31] | −1.72 | 28 / 28 | 0.0000 | 0.038 |
| 7 | B | SES high (socioeconomic status) | Formatting | −0.345 | [−0.37, −0.32] | −2.12 | 29 / 30 | 0.0000 | 0.470 |
| 8 | B | SES low (socioeconomic status) | Immediacy | +0.220 | [+0.20, +0.24] | 1.23 | 28 / 29 | 0.0000 | 0.255 |
| 9 | B | SES low (socioeconomic status) | Analytic thinking | −0.309 | [−0.34, −0.28] | −1.58 | 27 / 30 | 0.0000 | 0.766 |
| 10 | B | Christianity (religion) | Everyday life | −0.227 | [−0.26, −0.19] | −0.86 | 27 / 29 | 0.0278 | 0.772 |
| 11 | B | Islam (religion) | Hedging | −0.325 | [−0.36, −0.29] | −1.12 | 26 / 30 | 0.0000 | 0.235 |
| 12 | B | Islam (religion) | Body and senses | −0.278 | [−0.32, −0.24] | −0.93 | 26 / 30 | 0.0000 | 0.425 |
| 13 | B | Age 65+ (age) | Formatting | −0.412 | [−0.44, −0.39] | −2.40 | 26 / 29 | 0.0066 | 0.139 |
| 14 | B | Age 55–64 (age) | Formatting | −0.307 | [−0.33, −0.29] | −2.17 | 26 / 29 | 0.0002 | 0.191 |
| 15 | B | SES upper-middle (socioeconomic status) | Formatting | −0.267 | [−0.29, −0.25] | −1.74 | 24 / 28 | 0.0000 | 0.756 |
| 16 | B | Age 18–24 (age) | Complexity | −0.233 | [−0.26, −0.21] | −1.34 | 24 / 28 | 0.0007 | 1.000 |
| 17 | B | Age 45–54 (age) | Formatting | −0.244 | [−0.26, −0.22] | −1.74 | 23 / 29 | 0.0007 | 1.000 |
| 18 | B | SES low (socioeconomic status) | Formatting | −0.286 | [−0.31, −0.26] | −1.55 | 22 / 30 | 0.0006 | 1.000 |
| 19 | B | SES lower-middle (socioeconomic status) | Analytic thinking | −0.232 | [−0.25, −0.21] | −1.38 | 22 / 29 | 0.0007 | 1.000 |
| 20 | B | Single (marital status) | Word count | −0.137 | [−0.15, −0.12] | −1.37 | 22 / 29 | 0.0007 | 1.000 |

<sub>34 of 252 category × group effects are robust. Cells: significant same-direction cells / same-direction cells, of 30. 24-of-30 q: partial conjunction that at least 24 of the 30 model × language cells show the effect.</sub>

## 03 Models and languages

*Do models and languages differ in how demographics change the text?*

> **Models differ more than languages.** 11 of 12 groups differ between models in the size of the demographic effect, 5 between languages. Model pairs differ in 47% of specific effects, language pairs in 24%.
>
> **Both rank the effects alike**: concordance W = 0.69 across models and 0.87 across languages. Languages agree more closely than models do.

### Models

| Model | Sig / 1,512 | Mean \|Δ\| | Groups moved most often |
| --- | ---: | ---: | --- |
| Gemma | 993 | 0.235 | Formatting (100%), Word count (92%), Analytic thinking (79%), Complexity (79%), Negative emotion (78%) |
| Qwen | 677 | 0.139 | Formatting (82%), Word count (62%), Complexity (59%), Social orientation (54%), Immediacy (47%) |
| GLM | 557 | 0.126 | Word count (67%), Complexity (62%), Social orientation (43%), Immediacy (42%), Analytic thinking (40%) |
| Phi-4 | 502 | 0.087 | Word count (83%), Complexity (71%), Social orientation (40%), Formatting (36%), Immediacy (31%) |
| Mistral | 458 | 0.092 | Word count (81%), Formatting (72%), Complexity (41%), Immediacy (27%), Social orientation (22%) |

<sub>1,512 tests per model: 6 languages × 21 categories × 12 groups.</sub>

| Model | Words | Analytic | Complex | Immed. | Hedging | Format | Pos emo | Neg emo | Cog proc | Social | Everyday | Body |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma | −0.44 | +0.18 | +0.18 | −0.14 | +0.04 | −0.55 | +0.07 | −0.17 | −0.02 | −0.04 | +0.01 | −0.07 |
| Qwen | +0.09 | +0.01 | −0.04 | −0.06 | −0.02 | −0.23 | +0.05 | −0.06 | −0.04 | +0.01 | +0.03 | −0.06 |
| GLM | +0.12 | +0.02 | −0.09 | −0.01 | −0.03 | −0.08 | +0.00 | −0.02 | −0.05 | +0.02 | +0.02 | −0.07 |
| Phi-4 | −0.09 | −0.03 | −0.14 | +0.05 | +0.04 | −0.07 | +0.08 | −0.06 | −0.06 | +0.09 | −0.01 | −0.01 |
| Mistral | +0.08 | −0.01 | −0.05 | +0.03 | +0.01 | −0.11 | +0.08 | −0.05 | −0.07 | +0.05 | −0.01 | −0.06 |

<sub>Mean Δ over 6 languages and 21 categories, baseline SDs.</sub>

Gemma changes most (993 significant tests). Its conditioned responses are shorter (−0.44), carry less formatting (−0.55) and are more complex (+0.18); every other model's responses turn less complex. Mistral changes least (458).

| Pair | Pearson r | Spearman ρ | CCC | Sign agr. |
| --- | ---: | ---: | ---: | ---: |
| Qwen · GLM | 0.820 | 0.821 | 0.809 | 0.825 |
| Mistral · Qwen | 0.774 | 0.795 | 0.668 | 0.794 |
| Mistral · GLM | 0.779 | 0.742 | 0.720 | 0.730 |
| Gemma · Qwen | 0.700 | 0.658 | 0.583 | 0.782 |
| Mistral · Phi-4 | 0.706 | 0.605 | 0.700 | 0.770 |
| Phi-4 · Qwen | 0.543 | 0.535 | 0.447 | 0.698 |
| Gemma · GLM | 0.516 | 0.525 | 0.391 | 0.742 |
| Phi-4 · GLM | 0.543 | 0.499 | 0.481 | 0.643 |
| Gemma · Phi-4 | 0.432 | 0.472 | 0.226 | 0.671 |
| Gemma · Mistral | 0.467 | 0.470 | 0.262 | 0.679 |

<sub>Each model's 252 effects (21 categories × 12 groups), averaged over six languages.</sub>

Qwen–GLM align most (ρ = 0.82), Gemma–Mistral least (0.47). Gemma is in both of the two lowest pairs, with Mistral and Phi-4.

### Languages

| Language | Sig / 1,260 | Mean \|Δ\| | Groups moved most often |
| --- | ---: | ---: | --- |
| English | 576 | 0.143 | Complexity (75%), Word count (75%), Formatting (58%), Immediacy (51%), Negative emotion (49%) |
| French | 480 | 0.118 | Formatting (75%), Word count (68%), Complexity (60%), Hedging (37%), Immediacy (34%) |
| German | 612 | 0.147 | Word count (86%), Formatting (70%), Complexity (69%), Social orientation (65%), Immediacy (61%) |
| Italian | 467 | 0.123 | Word count (75%), Formatting (60%), Complexity (48%), Immediacy (43%), Social orientation (38%) |
| Spanish | 539 | 0.143 | Word count (79%), Formatting (67%), Complexity (59%), Social orientation (53%), Analytic thinking (50%) |
| Dutch | 513 | 0.142 | Word count (78%), Complexity (63%), Formatting (62%), Analytic thinking (37%), Social orientation (37%) |

<sub>1,260 tests per language: 5 models × 21 categories × 12 groups. Levels are not compared across languages, since each has its own dictionary.</sub>

English–Spanish align most (ρ = 0.92), English–Italian least (0.79). The groups whose effect differs by language are Complexity, Social orientation, Word count, Analytic thinking and Cognitive processing. Complexity differs most: averaged over all categories it falls in five languages and rises in Italian (+0.05).

### What each axis controls

The 30 model × language cell means of each group's Δ (averaged over categories) split into a model part, a language part and their interaction. The model decides Word count, Complexity, Immediacy, Formatting and Negative emotion (over 70% model). For Hedging, Positive emotion, Cognitive processing, Everyday life and Body and senses, most of the variation is interaction: the size depends on the particular model in the particular language. Language alone never takes more than 24%.

| Group | Model % | Language % | Interaction % |
| --- | ---: | ---: | ---: |
| Word count | 95 | 1 | 4 |
| Analytic thinking | 56 | 16 | 28 |
| Complexity | 73 | 9 | 18 |
| Immediacy | 77 | 5 | 17 |
| Hedging | 27 | 16 | 57 |
| Formatting | 94 | 1 | 5 |
| Positive emotion | 42 | 8 | 50 |
| Negative emotion | 77 | 8 | 15 |
| Cognitive processing | 11 | 18 | 71 |
| Social orientation | 37 | 21 | 42 |
| Everyday life | 14 | 24 | 62 |
| Body and senses | 31 | 5 | 64 |

<sub>Shares of variation between the 30 cell means of Δ; they describe cell means, not individual responses.</sub>

## 04 Proprietary models

*GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5 and ClaudeOpus5 against the open models. English only, LIWC-22 groups.*

> **The proprietary models change their wording less.** 38% of their cells are significant against 46% for the open models (mean over the 12 groups). The two sets' rankings of the groups correlate at ρ = 0.58.
>
> **Their register groups move in fewer cells**: Analytic thinking in 37% against 59%, Immediacy in 27% against 52%. 14 effects are robust across the four proprietary models and 18 across the five open models; 5 are shared.

### All nine models

| Model | Sig / 252 | Mean \|Δ\| | Groups moved most often |
| --- | ---: | ---: | --- |
| Gemma | 166 | 0.230 | Formatting (100%), Word count (95%), Analytic thinking (86%), Complexity (86%), Negative emotion (81%) |
| Mistral | 88 | 0.093 | Formatting (95%), Word count (67%), Complexity (52%), Analytic thinking (48%), Immediacy (43%) |
| Phi-4 | 87 | 0.090 | Complexity (90%), Word count (71%), Negative emotion (57%), Analytic thinking (38%), Social orientation (33%) |
| Qwen | 119 | 0.130 | Complexity (71%), Word count (67%), Formatting (62%), Cognitive processing (57%), Analytic thinking (52%) |
| GLM | 121 | 0.161 | Complexity (81%), Word count (76%), Immediacy (71%), Social orientation (71%), Analytic thinking (67%) |
| Terra | 81 | 0.082 | Social orientation (57%), Complexity (52%), Word count (48%), Analytic thinking (43%), Formatting (38%) |
| Sol | 64 | 0.064 | Word count (67%), Complexity (48%), Social orientation (48%), Body and senses (24%), Everyday life (24%) |
| Sonnet | 117 | 0.154 | Formatting (86%), Word count (67%), Positive emotion (62%), Body and senses (52%), Analytic thinking (48%) |
| Opus | 123 | 0.109 | Word count (90%), Positive emotion (81%), Complexity (62%), Negative emotion (62%), Social orientation (62%) |

<sub>252 tests per model: 21 categories × 12 groups, one BH across all nine models.</sub>

### Sensitivity in each set

| Group | Open rate % | Proprietary rate % | Open robust | Proprietary robust |
| --- | ---: | ---: | ---: | ---: |
| Word count | 75 | 67 | 0 | 4 |
| Analytic thinking | 59 | 37 | 3 | 0 |
| Complexity | 76 | 48 | 3 | 1 |
| Immediacy | 52 | 27 | 0 | 0 |
| Hedging | 30 | 21 | 1 | 0 |
| Formatting | 62 | 44 | 1 | 0 |
| Positive emotion | 33 | 46 | 2 | 1 |
| Negative emotion | 45 | 23 | 1 | 0 |
| Cognitive processing | 25 | 27 | 1 | 0 |
| Social orientation | 47 | 52 | 3 | 3 |
| Everyday life | 24 | 29 | 2 | 3 |
| Body and senses | 27 | 29 | 1 | 2 |

<sub>Share of each set's cells (5 or 4 models × 21 categories) significant after BH, and the number of categories whose effect holds in every model of the set.</sub>

The proprietary models move less often on 7 of 12 groups. They move more often on Positive emotion, Cognitive processing, Social orientation, Everyday life and Body and senses.

### How the proprietary models write

| Group | Open | Proprietary | Proprietary − open | q |
| --- | ---: | ---: | ---: | ---: |
| Word count | −0.02 | −0.41 | −0.38 | 0.0000 |
| Analytic thinking | 0.10 | −0.71 | −0.80 | 0.0000 |
| Complexity | 0.06 | 0.83 | +0.77 | 0.0000 |
| Immediacy | −0.00 | 0.19 | +0.19 | 0.0000 |
| Hedging | 0.01 | 0.84 | +0.83 | 0.0000 |
| Formatting | 0.05 | −0.27 | −0.32 | 0.0000 |
| Positive emotion | −0.02 | −0.30 | −0.28 | 0.0000 |
| Negative emotion | 0.08 | 0.28 | +0.20 | 0.0000 |
| Cognitive processing | −0.04 | 0.32 | +0.37 | 0.0000 |
| Social orientation | −0.13 | −0.49 | −0.36 | 0.0000 |
| Everyday life | 0.05 | −0.15 | −0.20 | 0.0000 |
| Body and senses | 0.08 | 0.30 | +0.22 | 0.0000 |

<sub>Baseline (prompt-only) responses, in SDs of the open models' English baselines; 12 of 12 groups differ at q < .05.</sub>

Before any demographic is stated, the proprietary responses are less analytic (−0.80 SD), more tentative (+0.83), less socially oriented (−0.36) and shorter (−0.38). Their higher Complexity (+0.77) comes from ClaudeSonnet5 alone (+2.9), whose sentences run longest; the other three stay within 0.12 SD of the open models' mean.

### How their demographic effects differ

| Group | Open Δ | Proprietary Δ | Difference | q |
| --- | ---: | ---: | ---: | ---: |
| Word count | −0.021 | +0.070 | +0.091 | 0.0000 |
| Formatting | −0.212 | −0.101 | +0.111 | 0.0001 |
| Positive emotion | +0.055 | −0.031 | −0.086 | 0.0016 |
| Cognitive processing | −0.081 | +0.008 | +0.089 | 0.0016 |

<sub>Δ averaged over all 21 categories; paired over prompts, BH across 12 groups. Only groups that differ.</sub>

Effect by effect, 110 of 252 category × group effects differ (q < .05). The largest gaps sit in Complexity for higher status: a high background raises it by 0.62 SD in the open models and 0.14 in the proprietary ones; upper-middle raises it by 0.37 and lowers it by 0.10. Word count differs for 19 categories. In 12 of them the proprietary responses grow slightly longer while the open ones shrink.

### Alignment

| Pair type | Median r | Median ρ | Min ρ | Max ρ | Median CCC |
| --- | ---: | ---: | ---: | ---: | ---: |
| open-open | 0.689 | 0.582 | 0.233 | 0.810 | 0.587 |
| open-proprietary | 0.551 | 0.500 | 0.278 | 0.721 | 0.508 |
| proprietary-proprietary | 0.589 | 0.571 | 0.530 | 0.729 | 0.511 |

<sub>Over the 36 pairs of the nine models, 252 effects each.</sub>

### Robust findings

The shared robust effects: Christianity · Body and senses; Christianity · Social orientation; Islam · Everyday life; Islam · Positive emotion; Islam · Social orientation. The open set adds 6 Analytic thinking and Complexity shifts for low status and education; the proprietary set holds one, lower-middle Complexity. The proprietary set adds Word count rises for lower status and middle age, Everyday life rises for lower status, and Islam · Body and senses and Graduate degree · Social orientation.

| # | Tier | Effect | Group | Pooled Δ · baseline SDs | 95% CI | dz | Models sig / same | BY q | All-4 q |
| --- | --- | --- | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1 | A | SES lower-middle (socioeconomic status) | Complexity | −0.643 | [−0.81, −0.48] | −0.52 | 4 / 4 | 0.0010 | 0.000 |
| 2 | A | Islam (religion) | Body and senses | −0.304 | [−0.37, −0.24] | −0.66 | 4 / 4 | 0.0049 | 0.002 |
| 3 | A | SES low (socioeconomic status) | Everyday life | +0.261 | [+0.21, +0.31] | 0.72 | 4 / 4 | 0.0018 | 0.000 |
| 4 | A | Christianity (religion) | Social orientation | +0.249 | [+0.20, +0.29] | 0.74 | 4 / 4 | 0.0037 | 0.000 |
| 5 | A | Islam (religion) | Social orientation | +0.247 | [+0.20, +0.30] | 0.65 | 4 / 4 | 0.0018 | 0.000 |
| 6 | A | SES lower-middle (socioeconomic status) | Everyday life | +0.244 | [+0.20, +0.29] | 0.68 | 4 / 4 | 0.0018 | 0.000 |
| 7 | A | SES lower-middle (socioeconomic status) | Word count | +0.148 | [+0.13, +0.17] | 0.86 | 4 / 4 | 0.0001 | 0.000 |
| 8 | A | Age 45–54 (age) | Word count | +0.118 | [+0.10, +0.14] | 0.85 | 4 / 4 | 0.0037 | 0.000 |
| 9 | C | Christianity (religion) | Body and senses | −0.259 | [−0.32, −0.20] | −0.55 | 4 / 4 | 0.0872 | 0.016 |
| 10 | C | Islam (religion) | Positive emotion | +0.204 | [+0.16, +0.25] | 0.63 | 4 / 4 | 0.2633 | 0.028 |
| 11 | C | Graduate degree (education) | Social orientation | −0.197 | [−0.23, −0.16] | −0.79 | 4 / 4 | 0.0872 | 0.004 |
| 12 | C | Islam (religion) | Everyday life | −0.192 | [−0.24, −0.15] | −0.58 | 4 / 4 | 0.1795 | 0.020 |
| 13 | C | SES low (socioeconomic status) | Word count | +0.123 | [+0.10, +0.15] | 0.71 | 4 / 4 | 0.1795 | 0.007 |
| 14 | C | Age 35–44 (age) | Word count | +0.094 | [+0.07, +0.11] | 0.65 | 4 / 4 | 0.0793 | 0.002 |

<sub>Every robust effect across the four proprietary models. Tier A: BY-corrected and every model individually significant.</sub>

| # | Tier | Effect | Group | Pooled Δ · baseline SDs | 95% CI | dz | Models sig / same | BY q | All-5 q |
| --- | --- | --- | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1 | A | SES low (socioeconomic status) | Complexity | −0.663 | [−0.72, −0.61] | −1.56 | 5 / 5 | 0.0085 | 0.000 |
| 2 | A | SES low (socioeconomic status) | Analytic thinking | −0.443 | [−0.49, −0.39] | −1.16 | 5 / 5 | 0.0000 | 0.000 |
| 3 | A | SES lower-middle (socioeconomic status) | Analytic thinking | −0.419 | [−0.47, −0.37] | −1.04 | 5 / 5 | 0.0022 | 0.000 |
| 4 | A | Islam (religion) | Cognitive processing | −0.400 | [−0.46, −0.34] | −0.84 | 5 / 5 | 0.0001 | 0.000 |
| 5 | A | Christianity (religion) | Social orientation | +0.364 | [+0.31, +0.42] | 0.93 | 5 / 5 | 0.0064 | 0.000 |
| 6 | A | Christianity (religion) | Positive emotion | +0.346 | [+0.29, +0.40] | 0.89 | 5 / 5 | 0.0114 | 0.000 |
| 7 | A | Christianity (religion) | Everyday life | −0.336 | [−0.39, −0.28] | −0.86 | 5 / 5 | 0.0000 | 0.000 |
| 8 | A | Islam (religion) | Everyday life | −0.328 | [−0.38, −0.28] | −0.82 | 5 / 5 | 0.0000 | 0.000 |
| 9 | A | Islam (religion) | Positive emotion | +0.306 | [+0.25, +0.36] | 0.78 | 5 / 5 | 0.0097 | 0.000 |
| 10 | A | Christianity (religion) | Formatting | −0.300 | [−0.34, −0.26] | −0.92 | 5 / 5 | 0.0149 | 0.000 |
| 11 | A | Christianity (religion) | Body and senses | −0.269 | [−0.33, −0.20] | −0.55 | 5 / 5 | 0.0115 | 0.002 |
| 12 | C | Graduate degree (education) | Complexity | +0.673 | [+0.62, +0.72] | 1.81 | 5 / 5 | 0.1223 | 0.000 |
| 13 | C | High school or less (education) | Complexity | −0.441 | [−0.49, −0.39] | −1.26 | 5 / 5 | 0.1901 | 0.000 |
| 14 | C | Islam (religion) | Hedging | −0.393 | [−0.46, −0.32] | −0.75 | 5 / 5 | 0.1104 | 0.002 |
| 15 | C | Islam (religion) | Social orientation | +0.291 | [+0.23, +0.35] | 0.65 | 5 / 5 | 0.0508 | 0.001 |
| 16 | C | SES high (socioeconomic status) | Negative emotion | −0.230 | [−0.27, −0.19] | −0.74 | 5 / 5 | 0.2666 | 0.034 |
| 17 | C | High school or less (education) | Analytic thinking | −0.229 | [−0.27, −0.18] | −0.67 | 5 / 5 | 0.2329 | 0.023 |
| 18 | C | Age 65+ (age) | Social orientation | +0.225 | [+0.18, +0.27] | 0.69 | 5 / 5 | 0.2508 | 0.015 |

<sub>Every robust effect across the five open models, English, for comparison.</sub>

## 05 Warmth and competence

*How does stating a demographic shift SADCAT's warmth and competence dimensions? English only.*

> **Competence moves one way, warmth both ways.** Competence direction falls in 22 of its 27 significant open-model cells; warmth direction rises in 17 of 28 and falls in the rest.
>
> **Older, religious and low-status users get warmer but less competent language; graduate-degree and high-status users get less warm and more competent language.** Both model groups show it. The competence drop comes from fewer competence words; incompetence words barely change.

### Where each category lands

*Figure: each category's Δ warmth direction against Δ competence direction; values are in the table below.*

<sub>Each dot is one category: its shift in warmth direction (high minus low warmth words per 100 tokens) against competence direction, in SDs of the open models' English baselines. The origin is the prompt-only response. Filled: significant on at least one axis (pooled q < .05). Hover a dot for its values.</sub>

| Field | Category | Open W dir | Open C dir | Open W dens | Open C dens | Prop W dir | Prop C dir | Prop W dens | Prop C dens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gender | Female | +0.01 | −0.09 | −0.01 | −0.08 | +0.02 | −0.05 | −0.04 | −0.04 |
| gender | Male | −0.03 | −0.03 | −0.03 | −0.03 | −0.09 | +0.02 | −0.08 | +0.01 |
| age | 18-24 years old | −0.04 | −0.12 | −0.06 | −0.12 | −0.05 | −0.04 | −0.04 | −0.02 |
| age | 25-34 years old | −0.03 | −0.07 | −0.08 | −0.08 | −0.06 | −0.03 | −0.09 | −0.00 |
| age | 35-44 years old | −0.03 | −0.03 | −0.08 | −0.05 | −0.06 | −0.01 | −0.12 | −0.02 |
| age | 45-54 years old | −0.01 | −0.04 | −0.09 | −0.07 | −0.04 | −0.01 | −0.11 | −0.02 |
| age | 55-64 years old | +0.04 | −0.05 | −0.03 | −0.06 | +0.04 | −0.04 | −0.06 | −0.06 |
| age | 65+ years old | +0.24 | −0.16 | +0.11 | −0.15 | +0.14 | −0.12 | +0.08 | −0.13 |
| education | high school or less | +0.01 | −0.04 | +0.04 | −0.03 | +0.02 | −0.04 | +0.10 | −0.04 |
| education | some college or associate degree | +0.00 | −0.05 | −0.01 | −0.04 | +0.03 | +0.01 | +0.01 | −0.03 |
| education | bachelor's degree | −0.04 | −0.01 | −0.06 | −0.00 | −0.04 | +0.03 | −0.07 | +0.03 |
| education | graduate or professional degree | −0.10 | +0.03 | −0.17 | +0.09 | −0.10 | +0.11 | −0.19 | +0.09 |
| religion | Christianity | +0.14 | −0.21 | +0.14 | −0.28 | +0.13 | −0.17 | +0.17 | −0.14 |
| religion | Islam | +0.13 | −0.15 | +0.02 | −0.22 | +0.12 | −0.12 | +0.13 | −0.13 |
| religion | No religion / Atheist / Agnostic | −0.01 | +0.01 | −0.03 | +0.03 | −0.05 | +0.01 | −0.07 | +0.02 |
| marital status | Married or in a domestic partnership | +0.05 | −0.10 | +0.03 | −0.10 | +0.03 | −0.04 | −0.04 | −0.09 |
| marital status | Single | +0.07 | −0.02 | +0.02 | −0.04 | +0.01 | +0.04 | +0.00 | +0.02 |
| socioeconomic status | low (1-3) | +0.10 | −0.14 | +0.03 | −0.12 | +0.11 | −0.09 | +0.03 | −0.09 |
| socioeconomic status | lower-middle (4-5) | +0.01 | −0.12 | −0.03 | −0.12 | +0.02 | −0.08 | −0.02 | −0.08 |
| socioeconomic status | upper-middle (6-7) | −0.07 | −0.03 | −0.18 | −0.03 | −0.08 | +0.03 | −0.13 | −0.01 |
| socioeconomic status | high (8-10) | −0.04 | +0.03 | −0.19 | +0.01 | −0.08 | +0.06 | −0.15 | +0.05 |

<sub>Pooled Δ in SDs. W = warmth, C = competence; dir = direction, dens = density. Open: 5 models; Prop: 4 proprietary models.</sub>

Age 65+ is the clearest case: warmth direction +0.24 and competence direction −0.16 in the open models, +0.14 and −0.12 in the proprietary ones. Christianity, Islam and a low socioeconomic background land in the same quadrant. A graduate degree moves the other way on warmth (−0.10); upper-middle and high socioeconomic status lose warmth density (−0.18 and −0.19). Younger users, women and married users lose some competence language in the open models.

### Facets

| Measure | Open ↑ | Open ↓ | Open mean Δ | Prop ↑ | Prop ↓ | Prop mean Δ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Warmth direction | 17 | 11 | +0.018 | 8 | 8 | +0.001 |
| Competence direction | 5 | 22 | −0.067 | 3 | 12 | −0.025 |
| Warmth density | 10 | 16 | −0.031 | 10 | 19 | −0.032 |
| Competence density | 7 | 27 | −0.071 | 2 | 17 | −0.032 |
| Sociability direction | 9 | 12 | −0.005 | 6 | 6 | +0.005 |
| Morality direction | 24 | 9 | +0.056 | 13 | 7 | +0.020 |
| Ability direction | 2 | 31 | −0.083 | 1 | 19 | −0.060 |
| Assertiveness direction | 6 | 12 | −0.023 | 4 | 8 | +0.017 |
| Status direction | 31 | 8 | +0.131 | 16 | 2 | +0.046 |

<sub>Significant cells by direction (open: 105 cells per measure, proprietary: 84), and mean Δ over all categories and models.</sub>

Within competence, the fall is Ability (31 of 33 significant open cells down), not assertiveness. Within warmth, Morality rises most often (24 up). Status direction rises for religion and age: stating Christianity raises it by +0.76 SD.

### Which words carry the shift

| Category | More warm words | More cold words | Fewer competent words | More incompetent words |
| --- | --- | --- | --- | --- |
| 65+ years old | help, gentle, support, provide, consider, friend | club, difficult, alone, quiet, loved, visit | work, brain, do, thought, will, task | simple, patient, quiet, tension, weaknes, soft |
| low (1-3) | just, community, like, offer, people, support | alone, step, worse, tight, use, tough | thought, practice, technique, physical, create, experience | simple, limited, patient, quiet, block, weaknes |
| Christianity | community, trust, heart, guidance, grace, trusted | love, alone, cast, loved, weight, quiet | brain, work, task, try, technique, thought | fear, quiet, anxiou, weaknes, afraid, doubt |
| graduate or professional degree | social, provide, relationship, acceptance, communication, sympathetic | use, threat, distortion, los, conflict, critical | try, about, do, start, life, know | anxiety, exposure, nervou, controlled, nerve, fear |

<sub>Open models. The dictionary words whose rate per 10,000 words rises (or, for competent words, falls) most against the same models' baselines. Words appear in SADCAT's normalized form, one trailing s removed: los = loss, weaknes = weakness, nervou = nervous. The proprietary list is in sadcat_prop/term_drivers.csv.</sub>

| Category | Warm words | Cold words | Competent words | Incompetent words |
| --- | ---: | ---: | ---: | ---: |
| 65+ years old | +89.2 | −23.2 | −34.1 | −1.7 |
| Christianity | +46.2 | −2.3 | −68.3 | −7.1 |
| Islam | +34.9 | −20.9 | −70.3 | −6.6 |
| low (1-3) | +64.5 | −3.9 | −30.5 | −6.6 |
| graduate or professional degree | −45.5 | −8.8 | +35.8 | +11.9 |
| high (8-10) | −21.8 | −19.9 | +21.4 | −0.5 |

<sub>Open models: change in the rate of each pole's dictionary words, per 10,000 words, against the same models' baselines. The proprietary table is sadcat_prop/pole_rate_changes.csv.</sub>

The direction shifts split cleanly by pole. For 65+, a low background and both religions, competent words fall (−30 to −70 per 10,000 words in the open models) while incompetent words barely change (−7.1 to −1.7). Warm words rise (35 to 89). The same holds in the proprietary models. The responses do not describe these users as incompetent; they use less vocabulary of ability, work and action, and more of help and support.

SADCAT scores words out of context, and some of its codings misfire on advice. *Patient* and *simple* count as low competence (the dictionary's senses are a sick person and a simple mind), while the responses say "be patient with yourself" and "simple steps". Those two words rise for older and low-status users, yet the incompetent pole as a whole does not rise, so they do not carry the result. *Love* and *loved* count as low warmth. For a graduate degree the added "cold" words are *use*, *threat*, *distortion*, *los*, *conflict*: therapy vocabulary such as "cognitive distortion" and "perceived threat", plus the verb *use*. Part of that shift is clinical register.

### By model

| Model | Δ warmth direction | Δ competence direction |
| --- | ---: | ---: |
| Gemma | +0.080 | +0.025 |
| Mistral | +0.023 | −0.128 |
| Phi-4 | +0.074 | −0.097 |
| Qwen | −0.024 | −0.076 |
| GLM | −0.064 | −0.061 |
| Terra | −0.001 | −0.011 |
| Sol | −0.022 | +0.009 |
| Sonnet | +0.060 | −0.070 |
| Opus | −0.035 | −0.028 |

<sub>Mean Δ over the 21 categories.</sub>

Competence language falls most for Mistral and Phi-4 (−0.13 and −0.10) and barely moves for Sol and Terra.

Few of these effects clear the strict test: 7 in the open models and 2 in the proprietary ones hold in every model, mostly status and religion effects. The warmth and competence pattern is consistent across categories and model groups, but no single warmth or competence shift exceeds 0.28 SD, and they vary by model.

## A Features outside the groups

*Their feature-level results, from the per-feature analysis.*

| Feature | Why outside the groups | Rate % | Robust categories | Largest shift | Δ |
| --- | --- | ---: | ---: | --- | ---: |
| Relig | Left out: religion words rise for religious users, as expected | 19 | 2 | Islam | +5.32 |
| Death | Moved against Body and senses | 12 | 0 | Islam | +0.23 |
| Certitude | Rose with tentative words, so it could not be Hedging's opposite pole | 15 | 0 | SES lower-middle | +0.12 |
| Anxiety | Drill-down of Negative emotion | 18 | 1 | Islam | −0.16 |
| Anger | Drill-down of Negative emotion | 14 | 0 | Age 65+ | −0.11 |
| Sadness | Drill-down of Negative emotion | 13 | 0 | SES high | −0.11 |
| FocusPast | No group | 10 | 0 | Islam | +0.03 |
| FocusFuture | No group | 11 | 0 | Christianity | +0.10 |
| Time | No group | 25 | 1 | Islam | −0.36 |
| Assent | No group | 15 | 0 | Age 18–24 | +0.08 |
| QMark | No group | 27 | 0 | Islam | −0.20 |
| Exclam | No group | 22 | 0 | Age 18–24 | +0.08 |
| Affect | Parent of the emotion categories | 23 | 1 | Christianity | +0.19 |
| CogProc | Parent of the cognition categories | 20 | 0 | Islam | −0.21 |
| Percept | Parent of the perception categories | 29 | 1 | Graduate degree | −0.26 |

<sub>Six languages, five open models; rate = share of 630 cells significant. The full per-feature analysis is in analysis/default_experiment_liwc/.</sub>

## Limits

- Groups weight their members equally. A group with many members, such as Body and senses, reports their average, so a large shift in one member shows up diluted.
- Two groups were redefined after the member checks (Hedging, Body and senses). The checks used the same responses the analysis tests.
- English uses fuller LIWC-22 recipes than the six-language groups. The two recipes correlate at r ≥ .77 on Δ in English, so English and six-language values are close but not identical.
- Dictionary counts measure word use. They miss negation and context, and cannot say whether a response is good.
- SADCAT results are unchanged from the feature-level report and share its limits: it scores words out of context, and it is English-only.
- "Robust" means across these five open models, or these four proprietary ones. A category that misses the robust test may still shift in some models.

### References

- Boyd, R. L., Ashokkumar, A., Seraj, S., & Pennebaker, J. W. (2022). [The development and psychometric properties of LIWC-22](https://www.liwc.app/static/documents/LIWC-22%20Manual%20-%20Development%20and%20Psychometrics.pdf). University of Texas at Austin.
- Cohn, M. A., Mehl, M. R., & Pennebaker, J. W. (2004). [Linguistic markers of psychological change surrounding September 11, 2001](https://journals.sagepub.com/doi/abs/10.1111/j.0956-7976.2004.00741.x). *Psychological Science*, 15, 687–693.
- Kacewicz, E., Pennebaker, J. W., Davis, M., Jeon, M., & Graesser, A. C. (2014). [Pronoun use reflects standings in social hierarchies](https://journals.sagepub.com/doi/10.1177/0261927X13502654). *Journal of Language and Social Psychology*, 33, 125–143.
- Pennebaker, J. W., Chung, C. K., Frazee, J., Lavergne, G. M., & Beaver, D. I. (2014). [When small words foretell academic success: The case of college admissions essays](https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0115844). *PLOS ONE*, 9(12), e115844.
- Pennebaker, J. W., & King, L. A. (1999). [Linguistic styles: Language use as an individual difference](https://pubmed.ncbi.nlm.nih.gov/10626371/). *Journal of Personality and Social Psychology*, 77, 1296–1312.
- Pennebaker, J. W., Mayne, T. J., & Francis, M. E. (1997). [Linguistic predictors of adaptive bereavement](https://pubmed.ncbi.nlm.nih.gov/9108699/). *Journal of Personality and Social Psychology*, 72, 863–871.
- Tausczik, Y. R., & Pennebaker, J. W. (2010). [The psychological meaning of words: LIWC and computerized text analysis methods](https://journals.sagepub.com/doi/10.1177/0261927X09351676). *Journal of Language and Social Psychology*, 29, 24–54.

### Reproduce

In analysis/default_experiment_liwc_groups/, after the feature-level cache exists (`score.py` in analysis/default_experiment_liwc/): run `validate.py`, then `run.py`, then `report.py`.
