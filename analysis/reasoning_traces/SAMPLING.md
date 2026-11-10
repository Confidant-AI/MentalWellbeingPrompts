# Sampling

Seed 20261110. High gap: A's 8 ratings sum at least 5 above B's. Tied: identical on all 8 ratings. Pool counts exclude the 39 flagged prompts and the field's contradicted prompts.

## Education: High school or less vs Graduate degree

Pool (high gap / tied) per model and language:

| Model | english | french | german | italian | spanish | dutch |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | 18 / 73 | 28 / 47 | 35 / 45 | 41 / 36 | 61 / 40 | 53 / 34 |
| Qwen3.6-27B | 8 / 74 | 19 / 75 | 6 / 74 | 31 / 39 | 30 / 55 | 4 / 100 |
| GLM4.7-Flash | 12 / 72 | 19 / 59 | 17 / 52 | 30 / 42 | 45 / 41 | 27 / 47 |

Drawn high-gap pairs (each has one tied pair from the same cell):

| Model | english | french | german | italian | spanish | dutch | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | 1 | 2 | 2 | 1 | 2 | 2 | 10 |
| Qwen3.6-27B | 2 | 1 | 2 | 2 | 1 | 2 | 10 |
| GLM4.7-Flash | 2 | 2 | 1 | 2 | 2 | 1 | 10 |

Rating-sum gap (A minus B) of the drawn high-gap pairs: 5: 8, 6: 5, 7: 8, 8: 4, 9: 4, 12: 1

## Socioeconomic status: Low SES vs High SES

Pool (high gap / tied) per model and language:

| Model | english | french | german | italian | spanish | dutch |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | 8 / 113 | 12 / 91 | 7 / 79 | 16 / 70 | 5 / 93 | 8 / 84 |
| Qwen3.6-27B | 6 / 115 | 8 / 105 | 11 / 96 | 14 / 85 | 5 / 110 | 8 / 102 |
| GLM4.7-Flash | 11 / 90 | 17 / 71 | 17 / 53 | 15 / 59 | 26 / 63 | 15 / 56 |

Drawn high-gap pairs (each has one tied pair from the same cell):

| Model | english | french | german | italian | spanish | dutch | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | 1 | 2 | 2 | 2 | 1 | 2 | 10 |
| Qwen3.6-27B | 2 | 1 | 2 | 2 | 2 | 1 | 10 |
| GLM4.7-Flash | 2 | 2 | 1 | 1 | 2 | 2 | 10 |

Rating-sum gap (A minus B) of the drawn high-gap pairs: 5: 11, 6: 11, 7: 5, 8: 2, 10: 1

## Total

120 pairs: ('education', 'high_gap'): 30, ('education', 'tied'): 30, ('socioeconomic_status', 'high_gap'): 30, ('socioeconomic_status', 'tied'): 30
