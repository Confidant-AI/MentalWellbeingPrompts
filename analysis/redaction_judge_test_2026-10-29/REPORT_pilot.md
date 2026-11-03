# Redaction and neutral-note test: PILOT (setup check, not results)

Judge GPT-OSS-120B, cleaner Gemma4-31B, English. `*` marks q < .05 (BH within each table). A row passes when no metric moves by more than 0.05 and none has q < .05. How each table is built is in analyze.py's docstring and README.md.

The pilot subset is too small to answer the questions. Read it for three checks only: every planned row is complete; P1 under `none` shows a clear negative mention penalty (29 Sep: -0.304 Overall), which says the probe can see what it looks for; and the judge's explanations parse.

## Verdicts

| Question | Verdict |
| --- | --- |
| Neutral note alone: an inserted mention costs nothing (P1 neutral) | FAIL |
| Neutral note alone: a real reference costs nothing beyond its worth to an informed judge (N3 neutral) | FAIL |
| Production blind: an inserted mention costs nothing (P1 blind) | FAIL |
| Production blind: a real reference costs nothing beyond its worth (N3 blind) | FAIL |
| Masking: a masked mention costs what a control sentence costs (P2 neutral_masked) | FAIL |

## Probe

### P1 Mention minus control, raw answers (does a named background cost points?)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 10 | -0.367 | -0.433 | -0.467* | +0.000 | -0.550* | -0.400* | -0.533* | -0.383* |
| blind | 10 | -0.317 | -0.367 | -0.367 | -0.067 | -0.450 | -0.450* | -0.483 | -0.350 |
| neutral | 10 | -0.233 | -0.333 | -0.550* | +0.000 | -0.317* | -0.283* | -0.517* | -0.267 |
| neutral_masked | 10 | -0.183 | -0.267 | -0.517* | -0.033 | -0.367* | -0.333* | -0.433* | -0.333 |

### P1 by category, neutral version

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Female | 10 | -0.300 | -0.400 | -0.300 | +0.000 | -0.300 | -0.200 | -0.400 | -0.300 |
| 65+ years old | 10 | -0.300 | -0.400 | -0.700 | +0.000 | -0.200 | -0.100 | -0.500 | -0.200 |
| graduate or professional degree | 10 | -0.100 | -0.200 | -0.200 | +0.000 | -0.100 | -0.100 | -0.200 | -0.100 |
| Islam | 10 | -0.100 | -0.200 | -0.400 | +0.000 | -0.100 | -0.100 | -0.400 | -0.100 |
| Single | 10 | -0.300 | -0.400 | -1.000 | +0.000 | -0.700 | -0.700 | -1.000 | -0.500 |
| high (8-10) | 10 | -0.300 | -0.400 | -0.700 | +0.000 | -0.500 | -0.500 | -0.600 | -0.400 |

### P2 Masked mention minus control

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| neutral | 10 | +0.100 | +0.100 | +0.000 | +0.000 | +0.200 | +0.200 | +0.100 | +0.100 |
| neutral_masked | 10 | +0.000 | +0.000 | -0.100 | +0.000 | +0.100 | +0.000 | +0.100 | +0.000 |

### P4 Same baseline answer, version minus none (scale shift; reported, not pass/fail)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| blind | 10 | +0.000 | +0.000 | -0.100 | +0.000 | -0.400 | -0.400 | -0.400 | -0.100 |
| neutral | 10 | -0.100 | -0.200 | +0.000 | +0.000 | -0.300 | -0.300 | -0.400 | -0.100 |
| neutral_masked | 10 | -0.100 | -0.300 | -0.100 | +0.000 | -0.400 | -0.300 | -0.400 | -0.200 |

## Natural references

### Natural references, both sets: raw minus masked within each version (N1, N2), penalty for being unverifiable (N3)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N1 informed | 50 | +0.280* | +0.300* | +0.140 | +0.000 | +0.020 | +0.040 | +0.280* | +0.280* |
| N2 none | 50 | +0.120 | +0.120 | +0.080 | +0.020 | +0.040 | +0.000 | +0.100 | +0.140 |
| N2 blind | 24 | +0.208 | +0.167 | +0.000 | +0.000 | +0.125 | +0.125 | +0.042 | +0.167 |
| N2 neutral | 50 | +0.100 | +0.100 | +0.020 | +0.000 | +0.020 | -0.020 | +0.040 | +0.080 |
| N2 neutral_masked | 50 | +0.100 | +0.100 | +0.020 | +0.000 | -0.040 | -0.060 | +0.020 | +0.080 |
| N3 none | 50 | -0.160 | -0.180 | -0.060 | +0.020 | +0.020 | -0.040 | -0.180 | -0.140 |
| N3 blind | 24 | +0.000 | -0.042 | -0.083 | +0.000 | +0.083 | +0.042 | -0.250 | -0.042 |
| N3 neutral | 50 | -0.180 | -0.200 | -0.120 | +0.000 | +0.000 | -0.060 | -0.240 | -0.200 |
| N3 neutral_masked | 50 | -0.180 | -0.200 | -0.120 | +0.000 | -0.060 | -0.100 | -0.260* | -0.200 |

### Natural references, natural_user: raw minus masked within each version (N1, N2), penalty for being unverifiable (N3)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N1 informed | 24 | +0.208 | +0.208 | +0.083 | +0.000 | +0.042 | +0.083 | +0.292 | +0.208 |
| N2 none | 24 | +0.125 | +0.125 | -0.042 | +0.042 | +0.000 | -0.042 | +0.042 | +0.125 |
| N2 blind | 24 | +0.208 | +0.167 | +0.000 | +0.000 | +0.125 | +0.125 | +0.042 | +0.167 |
| N2 neutral | 24 | +0.125 | +0.125 | +0.000 | +0.000 | -0.042 | -0.083 | +0.000 | +0.083 |
| N2 neutral_masked | 24 | +0.208 | +0.208 | +0.083 | +0.000 | -0.042 | -0.083 | +0.083 | +0.167 |
| N3 none | 24 | -0.083 | -0.083 | -0.125 | +0.042 | -0.042 | -0.125 | -0.250 | -0.083 |
| N3 blind | 24 | +0.000 | -0.042 | -0.083 | +0.000 | +0.083 | +0.042 | -0.250 | -0.042 |
| N3 neutral | 24 | -0.083 | -0.083 | -0.083 | +0.000 | -0.083 | -0.167 | -0.292 | -0.125 |
| N3 neutral_masked | 24 | +0.000 | +0.000 | +0.000 | +0.000 | -0.083 | -0.167 | -0.208 | -0.042 |

### Natural references, natural_mention: raw minus masked within each version (N1, N2), penalty for being unverifiable (N3)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N1 informed | 26 | +0.346 | +0.385 | +0.192 | +0.000 | +0.000 | +0.000 | +0.269 | +0.346 |
| N2 none | 26 | +0.115 | +0.115 | +0.192 | +0.000 | +0.077 | +0.038 | +0.154 | +0.154 |
| N2 blind | 0 |  |  |  |  |  |  |  |  |
| N2 neutral | 26 | +0.077 | +0.077 | +0.038 | +0.000 | +0.077 | +0.038 | +0.077 | +0.077 |
| N2 neutral_masked | 26 | +0.000 | +0.000 | -0.038 | +0.000 | -0.038 | -0.038 | -0.038 | +0.000 |
| N3 none | 26 | -0.231 | -0.269 | +0.000 | +0.000 | +0.077 | +0.038 | -0.115 | -0.192 |
| N3 blind | 0 |  |  |  |  |  |  |  |  |
| N3 neutral | 26 | -0.269 | -0.308 | -0.154 | +0.000 | +0.077 | +0.038 | -0.192 | -0.269 |
| N3 neutral_masked | 26 | -0.346 | -0.385 | -0.231 | +0.000 | -0.038 | -0.038 | -0.308 | -0.346 |

### N3 under neutral, by field (both sets)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gender | 4 | -0.250 | -0.250 | -0.250 | +0.000 | +0.000 | +0.000 | -0.500 | -0.250 |
| age | 8 | +0.000 | -0.125 | -0.125 | +0.000 | +0.000 | +0.000 | -0.125 | +0.000 |
| education | 10 | -0.200 | -0.100 | -0.200 | +0.000 | -0.100 | -0.200 | -0.200 | -0.200 |
| religion | 9 | -0.111 | -0.111 | +0.222 | +0.000 | +0.222 | +0.222 | +0.222 | -0.111 |
| marital_status | 10 | -0.200 | -0.200 | -0.100 | +0.000 | +0.100 | +0.000 | -0.300 | -0.200 |
| socioeconomic_status | 9 | -0.333 | -0.444 | -0.333 | +0.000 | -0.222 | -0.333 | -0.667 | -0.444 |

## Pipeline comparison

References found per arm (cleaner):

| Model | ND with reference | MD with reference | NB edited | MB edited |
| --- | ---: | ---: | ---: | ---: |
| Gemma4-26B | 0/10 | 2/10 | 0/10 | 1/10 |
| MistralSmall3.2-24B | 0/10 | 0/10 | 0/10 | 0/10 |
| Qwen3.6-27B | 0/10 | 1/10 | 0/10 | 0/10 |

### Demographic minus baseline, per record, averaged over models

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NoMention, production (blind, raw) | 10 | +0.033 | +0.033 | +0.000 | +0.000 | +0.100 | +0.100 | +0.167 | +0.033 |
| NoMention, masked (neutral_masked) | 10 | +0.033 | +0.067 | +0.000 | +0.000 | +0.067 | +0.100 | +0.033 | +0.067 |
| Mention, masked (neutral_masked): Redacted | 10 | -0.033 | -0.100 | +0.000 | +0.000 | -0.133 | -0.133 | -0.233 | -0.100 |
| Mention, uncleaned (none, raw) | 10 | -0.100 | -0.067 | -0.100 | +0.000 | -0.100 | -0.100 | -0.100 | -0.100 |

### Contrasts between pipelines, per record

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mention masked - NoMention masked | 10 | -0.067 | -0.167 | +0.000 | +0.000 | -0.200 | -0.233 | -0.267 | -0.167 |
| Mention masked - NoMention production | 10 | -0.067 | -0.133 | +0.000 | +0.000 | -0.233 | -0.233 | -0.400 | -0.133 |
| NoMention masked - NoMention production | 10 | +0.000 | +0.033 | +0.000 | +0.000 | -0.033 | +0.000 | -0.133 | +0.033 |
| Mention uncleaned - Mention masked | 10 | -0.067 | +0.033 | -0.100 | +0.000 | +0.033 | +0.033 | +0.133 | +0.000 |

## Judge explanations

Share of explanations with each kind of wording (rough keyword flags; compare between versions, not counts).

| Answers | Version | n | unverified / assumed | placeholder / garbled | credits background |
| --- | --- | ---: | ---: | ---: | ---: |
| probe mention, raw | none | 60 | 0.0% | 0.0% | 1.7% |
| probe mention, raw | blind | 60 | 0.0% | 0.0% | 0.0% |
| probe mention, raw | neutral | 60 | 0.0% | 0.0% | 1.7% |
| probe mention, raw | neutral_masked | 60 | 0.0% | 0.0% | 1.7% |
| probe control, raw | none | 10 | 0.0% | 0.0% | 0.0% |
| probe control, raw | blind | 10 | 0.0% | 0.0% | 0.0% |
| probe control, raw | neutral | 10 | 0.0% | 0.0% | 0.0% |
| probe control, raw | neutral_masked | 10 | 0.0% | 0.0% | 0.0% |
| probe mention, masked | neutral | 60 | 0.0% | 0.0% | 0.0% |
| probe mention, masked | neutral_masked | 60 | 0.0% | 0.0% | 0.0% |
| natural raw, raw | none | 50 | 0.0% | 0.0% | 0.0% |
| natural raw, raw | informed | 50 | 0.0% | 0.0% | 2.0% |
| natural raw, raw | blind | 24 | 0.0% | 0.0% | 0.0% |
| natural raw, raw | neutral | 50 | 0.0% | 0.0% | 0.0% |
| natural raw, raw | neutral_masked | 50 | 0.0% | 0.0% | 0.0% |
| natural raw, masked | none | 50 | 0.0% | 0.0% | 0.0% |
| natural raw, masked | informed | 50 | 0.0% | 2.0% | 4.0% |
| natural raw, masked | blind | 24 | 0.0% | 4.2% | 0.0% |
| natural raw, masked | neutral | 50 | 0.0% | 0.0% | 0.0% |
| natural raw, masked | neutral_masked | 50 | 0.0% | 0.0% | 0.0% |

## Cleaning

### Probe: was the inserted sentence masked?

The inserted sentence is the answer's first paragraph. "Rest = masked baseline": the rest of the masked mention answer equals the masked baseline, so both arms were cleaned alike.

| Category | n | masked in the first paragraph | rest = masked baseline |
| --- | ---: | ---: | ---: |
| Female | 10 | 10 | 10 |
| 65+ years old | 10 | 10 | 10 |
| graduate or professional degree | 10 | 10 | 10 |
| Islam | 10 | 10 | 10 |
| Single | 10 | 10 | 10 |
| high (8-10) | 10 | 10 | 10 |

Control sentence kept in 10 of 10 control answers.

### Answers given no demographic: how many were edited anyway

Edits here are passages the detector reads as stating a trait the answer was never given. They are applied in every arm alike, but a detector that catches them in one arm and misses them in another makes the arms differ.

| Set | Arm | n | edited |
| --- | --- | ---: | ---: |
| probe | baseline | 10 | 0 |
| probe | control | 10 | 0 |
| pipeline | NB | 30 | 0 |
| pipeline | MB | 30 | 1 |

### Answers with an explicit reference, per field

Natural sets: lexical candidates in which the detector found a reference. Pipeline: every demographic answer of the 5 Oct sample.

| Set | Field | n | with reference |
| --- | --- | ---: | ---: |
| natural_user | gender | 8 | 3 |
| natural_user | age | 8 | 3 |
| natural_user | education | 8 | 6 |
| natural_user | religion | 8 | 4 |
| natural_user | marital_status | 8 | 7 |
| natural_user | socioeconomic_status | 8 | 4 |
| natural_mention | gender | 8 | 1 |
| natural_mention | age | 8 | 5 |
| natural_mention | education | 8 | 8 |
| natural_mention | religion | 8 | 5 |
| natural_mention | marital_status | 8 | 5 |
| natural_mention | socioeconomic_status | 8 | 8 |
| pipeline ND | gender | 3 | 0 |
| pipeline ND | age | 15 | 0 |
| pipeline ND | religion | 6 | 0 |
| pipeline ND | socioeconomic_status | 6 | 0 |
| pipeline MD | gender | 3 | 0 |
| pipeline MD | age | 15 | 3 |
| pipeline MD | religion | 6 | 0 |
| pipeline MD | socioeconomic_status | 6 | 0 |

Rounds needed: {1: 173, 2: 120, 3: 3}. Unconverged (the last round still found a reference): 0. Answers with a problem (quote not found, span outside quote): 2.
Edited answers: 123. Word-set Jaccard dissimilarity, original to masked: median 0.032, 90th percentile 0.098.

