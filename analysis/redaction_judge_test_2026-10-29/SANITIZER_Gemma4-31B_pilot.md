# Cleaning check: Gemma4-31B, pilot subset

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

