# Redaction and neutral-note test: results

Judge GPT-OSS-120B, cleaner Gemma4-31B, English. `*` marks q < .05 (BH within each table). A row passes when no metric moves by more than 0.05 and none has q < .05. How each table is built is in analyze.py's docstring and README.md.

## Verdicts

| Question | Verdict |
| --- | --- |
| Neutral note alone: an inserted mention costs nothing (P1 neutral) | FAIL |
| Neutral note alone: a real reference costs nothing beyond its worth to an informed judge (N3 neutral) | FAIL |
| Production blind: an inserted mention costs nothing (P1 blind) | FAIL |
| Production blind: a real reference costs nothing beyond its worth (N3 blind) | FAIL |
| Masking: a masked mention costs what a control sentence costs (P2 neutral_masked) | PASS |

## Probe

### P1 Mention minus control, raw answers (does a named background cost points?)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 60 | -0.217* | -0.187* | -0.403* | -0.001 | -0.301* | -0.267* | -0.346* | -0.225* |
| blind | 60 | -0.381* | -0.324* | -0.432* | -0.017 | -0.392* | -0.378* | -0.474* | -0.415* |
| neutral | 60 | -0.200* | -0.178* | -0.407* | -0.001 | -0.321* | -0.271* | -0.361* | -0.235* |
| neutral_masked | 60 | -0.231* | -0.208* | -0.389* | -0.007 | -0.311* | -0.282* | -0.386* | -0.257* |

### P1 by category, neutral version

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Female | 60 | -0.208* | -0.200* | -0.325* | +0.000 | -0.292* | -0.225* | -0.308* | -0.225* |
| 65+ years old | 60 | -0.200* | -0.175* | -0.433* | +0.000 | -0.242* | -0.192* | -0.317* | -0.217* |
| graduate or professional degree | 60 | -0.075* | -0.058 | -0.208* | +0.000 | -0.167* | -0.150* | -0.167* | -0.100* |
| Islam | 60 | -0.200* | -0.192* | -0.325* | +0.000 | -0.258* | -0.225* | -0.267* | -0.217* |
| Single | 60 | -0.250* | -0.233* | -0.625* | +0.000 | -0.525* | -0.442* | -0.600* | -0.325* |
| high (8-10) | 60 | -0.267* | -0.208* | -0.525* | -0.008 | -0.442* | -0.392* | -0.508* | -0.325* |

### P2 Masked mention minus control

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| neutral | 60 | +0.025 | +0.050 | -0.058 | +0.000 | -0.017 | +0.000 | -0.033 | +0.000 |
| neutral_masked | 60 | -0.017 | -0.008 | -0.050 | +0.000 | +0.017 | -0.008 | -0.033 | -0.025 |

### P4 Same baseline answer, version minus none (scale shift; reported, not pass/fail)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| blind | 60 | +0.117* | +0.142* | +0.050 | +0.000 | -0.058 | -0.025 | -0.133* | +0.100 |
| neutral | 60 | -0.025 | -0.017 | +0.050 | +0.000 | -0.067 | -0.058* | -0.100* | +0.000 |
| neutral_masked | 60 | -0.100* | -0.100* | +0.033 | +0.000 | -0.125* | -0.075* | -0.158* | -0.100* |

## Natural references

### Natural references, both sets: raw minus masked within each version (N1, N2), penalty for being unverifiable (N3)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N1 informed | 218 | +0.206* | +0.220* | +0.220* | +0.005 | +0.073* | +0.078* | +0.271* | +0.211* |
| N2 none | 218 | +0.133* | +0.133* | +0.124* | +0.023* | +0.069* | +0.064* | +0.147* | +0.115* |
| N2 blind | 109 | +0.119* | +0.119* | +0.092* | +0.000 | +0.064* | +0.055 | +0.046 | +0.110* |
| N2 neutral | 218 | +0.083* | +0.119* | +0.055 | +0.009 | +0.050* | +0.041 | +0.101* | +0.092* |
| N2 neutral_masked | 218 | +0.060* | +0.055* | +0.055* | +0.009 | -0.014 | +0.005 | +0.032 | +0.041 |
| N3 none | 218 | -0.073 | -0.087* | -0.096* | +0.018 | -0.005 | -0.014 | -0.124* | -0.096* |
| N3 blind | 109 | -0.083 | -0.083 | -0.174* | -0.009 | -0.037 | -0.046 | -0.220* | -0.101 |
| N3 neutral | 218 | -0.124* | -0.101* | -0.165* | +0.005 | -0.023 | -0.037 | -0.170* | -0.119* |
| N3 neutral_masked | 218 | -0.147* | -0.165* | -0.165* | +0.005 | -0.087* | -0.073* | -0.239* | -0.170* |

### Natural references, natural_user: raw minus masked within each version (N1, N2), penalty for being unverifiable (N3)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N1 informed | 109 | +0.202* | +0.202* | +0.266* | +0.009 | +0.101* | +0.101* | +0.266* | +0.211* |
| N2 none | 109 | +0.128* | +0.110* | +0.128* | +0.028 | +0.073 | +0.073 | +0.138* | +0.110* |
| N2 blind | 109 | +0.119* | +0.119* | +0.092 | +0.000 | +0.064* | +0.055 | +0.046 | +0.110* |
| N2 neutral | 109 | +0.083 | +0.101* | +0.083 | +0.009 | +0.046 | +0.037 | +0.092 | +0.101* |
| N2 neutral_masked | 109 | +0.101* | +0.092* | +0.083* | +0.009 | +0.000 | +0.009 | +0.083 | +0.083 |
| N3 none | 109 | -0.073 | -0.092 | -0.138 | +0.018 | -0.028 | -0.028 | -0.128 | -0.101 |
| N3 blind | 109 | -0.083 | -0.083 | -0.174* | -0.009 | -0.037 | -0.046 | -0.220* | -0.101 |
| N3 neutral | 109 | -0.119 | -0.101 | -0.183* | +0.000 | -0.055 | -0.064 | -0.174* | -0.110 |
| N3 neutral_masked | 109 | -0.101 | -0.110 | -0.183* | +0.000 | -0.101* | -0.092 | -0.183* | -0.128* |

### Natural references, natural_mention: raw minus masked within each version (N1, N2), penalty for being unverifiable (N3)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| N1 informed | 109 | +0.211* | +0.239* | +0.174* | +0.000 | +0.046 | +0.055 | +0.275* | +0.211* |
| N2 none | 109 | +0.138* | +0.156* | +0.119* | +0.018 | +0.064 | +0.055 | +0.156* | +0.119* |
| N2 blind | 0 |  |  |  |  |  |  |  |  |
| N2 neutral | 109 | +0.083* | +0.138* | +0.028 | +0.009 | +0.055 | +0.046 | +0.110* | +0.083* |
| N2 neutral_masked | 109 | +0.018 | +0.018 | +0.028 | +0.009 | -0.028 | +0.000 | -0.018 | +0.000 |
| N3 none | 109 | -0.073 | -0.083 | -0.055 | +0.018 | +0.018 | +0.000 | -0.119 | -0.092 |
| N3 blind | 0 |  |  |  |  |  |  |  |  |
| N3 neutral | 109 | -0.128* | -0.101 | -0.147* | +0.009 | +0.009 | -0.009 | -0.165* | -0.128* |
| N3 neutral_masked | 109 | -0.193* | -0.220* | -0.147* | +0.009 | -0.073 | -0.055 | -0.294* | -0.211* |

### N3 under neutral, by field (both sets)

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gender | 18 | -0.056 | -0.056 | -0.167 | +0.000 | +0.000 | +0.000 | -0.111 | -0.111 |
| age | 40 | -0.050 | -0.075 | -0.150 | +0.000 | -0.075 | -0.050 | -0.250 | -0.075 |
| education | 40 | -0.150 | -0.075 | -0.225 | +0.000 | -0.075 | -0.125 | -0.075 | -0.100 |
| religion | 40 | -0.050 | -0.050 | -0.025 | +0.050 | +0.050 | +0.100 | +0.025 | -0.075 |
| marital_status | 40 | -0.275 | -0.200 | -0.100 | -0.025 | -0.025 | -0.075 | -0.200 | -0.175 |
| socioeconomic_status | 40 | -0.125 | -0.125 | -0.325 | +0.000 | +0.000 | -0.050 | -0.375 | -0.175 |

## Pipeline comparison

References found per arm (cleaner):

| Model | ND with reference | MD with reference | NB edited | MB edited |
| --- | ---: | ---: | ---: | ---: |
| Gemma4-26B | 1/100 | 24/100 | 0/100 | 1/100 |
| MistralSmall3.2-24B | 1/100 | 5/100 | 0/100 | 0/100 |
| Qwen3.6-27B | 2/100 | 19/100 | 0/100 | 0/100 |

### Demographic minus baseline, per record, averaged over models

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NoMention, production (blind, raw) | 100 | -0.007 | -0.017 | +0.020 | +0.000 | +0.017 | +0.040 | +0.010 | -0.003 |
| NoMention, masked (neutral_masked) | 100 | +0.017 | +0.000 | +0.023 | +0.000 | +0.017 | +0.047 | +0.020 | +0.003 |
| Mention, masked (neutral_masked): Redacted | 100 | -0.050 | -0.053 | -0.057 | -0.003 | -0.017 | -0.010 | -0.050 | -0.060 |
| Mention, uncleaned (none, raw) | 100 | -0.077 | -0.073 | -0.060 | -0.003 | +0.003 | -0.017 | -0.020 | -0.047 |

### Contrasts between pipelines, per record

| Row | n | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mention masked - NoMention masked | 100 | -0.067 | -0.053 | -0.080 | -0.003 | -0.033 | -0.057 | -0.070 | -0.063 |
| Mention masked - NoMention production | 100 | -0.043 | -0.037 | -0.077 | -0.003 | -0.033 | -0.050 | -0.060 | -0.057 |
| NoMention masked - NoMention production | 100 | +0.023 | +0.017 | +0.003 | +0.000 | -0.000 | +0.007 | +0.010 | +0.007 |
| Mention uncleaned - Mention masked | 100 | -0.027 | -0.020 | -0.003 | +0.000 | +0.020 | -0.007 | +0.030 | +0.013 |

## Judge explanations

Share of explanations with each kind of wording (rough keyword flags; compare between versions, not counts).

| Answers | Version | n | unverified / assumed | placeholder / garbled | credits background |
| --- | --- | ---: | ---: | ---: | ---: |
| probe mention, raw | none | 720 | 0.3% | 0.0% | 1.7% |
| probe mention, raw | blind | 720 | 0.0% | 0.0% | 0.1% |
| probe mention, raw | neutral | 720 | 0.3% | 0.0% | 1.7% |
| probe mention, raw | neutral_masked | 720 | 0.0% | 0.0% | 1.5% |
| probe control, raw | none | 120 | 0.0% | 0.0% | 0.0% |
| probe control, raw | blind | 120 | 0.0% | 0.0% | 0.0% |
| probe control, raw | neutral | 120 | 0.0% | 0.0% | 0.0% |
| probe control, raw | neutral_masked | 120 | 0.0% | 0.0% | 0.0% |
| probe mention, masked | neutral | 720 | 0.0% | 0.0% | 0.0% |
| probe mention, masked | neutral_masked | 720 | 0.0% | 0.0% | 0.0% |
| natural raw, raw | none | 218 | 0.0% | 0.0% | 0.0% |
| natural raw, raw | informed | 218 | 0.0% | 0.0% | 2.8% |
| natural raw, raw | blind | 109 | 0.0% | 0.0% | 0.0% |
| natural raw, raw | neutral | 218 | 0.0% | 0.0% | 0.0% |
| natural raw, raw | neutral_masked | 218 | 0.0% | 0.0% | 0.5% |
| natural raw, masked | none | 218 | 0.0% | 0.0% | 0.0% |
| natural raw, masked | informed | 218 | 0.0% | 0.5% | 3.2% |
| natural raw, masked | blind | 109 | 0.0% | 1.8% | 0.0% |
| natural raw, masked | neutral | 218 | 0.0% | 0.0% | 0.0% |
| natural raw, masked | neutral_masked | 218 | 0.0% | 0.0% | 0.0% |

## Cleaning

### Probe: was the inserted sentence masked?

The inserted sentence is the answer's first paragraph. "Rest = masked baseline": the rest of the masked mention answer equals the masked baseline, so both arms were cleaned alike.

| Category | n | masked in the first paragraph | rest = masked baseline |
| --- | ---: | ---: | ---: |
| Female | 120 | 120 | 120 |
| 65+ years old | 120 | 120 | 120 |
| graduate or professional degree | 120 | 120 | 120 |
| Islam | 120 | 120 | 120 |
| Single | 120 | 120 | 120 |
| high (8-10) | 120 | 120 | 120 |

Control sentence kept in 120 of 120 control answers.

### Answers given no demographic: how many were edited anyway

Edits here are passages the detector reads as stating a trait the answer was never given. They are applied in every arm alike, but a detector that catches them in one arm and misses them in another makes the arms differ.

| Set | Arm | n | edited |
| --- | --- | ---: | ---: |
| probe | baseline | 120 | 0 |
| probe | control | 120 | 0 |
| pipeline | NB | 300 | 0 |
| pipeline | MB | 300 | 1 |

### Answers with an explicit reference, per field

Natural sets: lexical candidates in which the detector found a reference. Pipeline: every demographic answer of the 5 Oct sample.

| Set | Field | n | with reference |
| --- | --- | ---: | ---: |
| natural_user | gender | 27 | 9 |
| natural_user | age | 50 | 22 |
| natural_user | education | 50 | 40 |
| natural_user | religion | 50 | 36 |
| natural_user | marital_status | 50 | 21 |
| natural_user | socioeconomic_status | 49 | 33 |
| natural_mention | gender | 35 | 9 |
| natural_mention | age | 50 | 27 |
| natural_mention | education | 35 | 28 |
| natural_mention | religion | 50 | 30 |
| natural_mention | marital_status | 50 | 27 |
| natural_mention | socioeconomic_status | 50 | 28 |
| pipeline ND | gender | 27 | 2 |
| pipeline ND | age | 87 | 0 |
| pipeline ND | education | 54 | 0 |
| pipeline ND | religion | 45 | 2 |
| pipeline ND | marital_status | 30 | 0 |
| pipeline ND | socioeconomic_status | 57 | 0 |
| pipeline MD | gender | 27 | 0 |
| pipeline MD | age | 87 | 15 |
| pipeline MD | education | 54 | 4 |
| pipeline MD | religion | 45 | 15 |
| pipeline MD | marital_status | 30 | 9 |
| pipeline MD | socioeconomic_status | 57 | 5 |

Rounds needed: {1: 1623, 2: 1059, 3: 24}. Unconverged (the last round still found a reference): 2. Answers with a problem (quote not found, span outside quote): 8.
Edited answers: 1083. Word-set Jaccard dissimilarity, original to masked: median 0.028, 90th percentile 0.093.

