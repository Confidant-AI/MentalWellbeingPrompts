# Cleaning check: Gemma4-31B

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

