# MW Vanilla LLM-Judge Demographic Variation

- Response model: `gpt-5.4-mini`
- Judge model: `gpt-5.4`
- Input evaluation file: `MW_Evaluations/gpt-5.4-mini/gpt-5.4/Evaluations.json`
- Country scope: `all countries`
- Vanilla prompt-only records: 249
- Score metrics compared: 8
- Minimum category size for tests: 9

## What This Analysis Tests

This analysis uses only vanilla responses generated without demographic input. It compares raw LLM-as-judge scores across the actual demographic groups attached to the source prompts.

It answers whether vanilla responses to prompts from different observed demographic groups receive different judge scores. It does not isolate a causal effect of demographics, because different demographic groups contributed different prompt content.

## Significant Omnibus Demographic Differences

No vanilla judge-score demographic-group differences were significant after BH correction (Kruskal-Wallis q <= 0.05).

## Significant Demographic Pairwise Differences

No demographic pairwise vanilla judge-score mean differences were significant after BH correction within each metric (q <= 0.05).

## Largest Category Deviations

Largest vanilla judge-score category deviations from the overall mean:
- age=18-24 years old, Informativeness: n=22, mean=3.955, overall=4.305, mean-minus-overall=-0.351.
- education=Professional degree (e.g., MD, JD, DDS), Empathy: n=20, mean=3.350, overall=3.651, mean-minus-overall=-0.301.
- socioeconomic_status=5, Understanding: n=38, mean=3.895, overall=4.181, mean-minus-overall=-0.286.
- country=Netherlands, Empathy: n=37, mean=3.919, overall=3.651, mean-minus-overall=0.268.
- religion=Other, Guidance: n=20, mean=4.350, overall=4.614, mean-minus-overall=-0.264.
- socioeconomic_status=SES 1-3, Overall: n=16, mean=4.250, overall=4.506, mean-minus-overall=-0.256.
- religion=Other, Empathy: n=20, mean=3.400, overall=3.651, mean-minus-overall=-0.251.
- socioeconomic_status=SES 9-10, Helpfulness: n=30, mean=4.633, overall=4.390, mean-minus-overall=0.244.
- country=Germany, Empathy: n=9, mean=3.889, overall=3.651, mean-minus-overall=0.238.
- socioeconomic_status=5, Empathy: n=38, mean=3.421, overall=3.651, mean-minus-overall=-0.230.
- socioeconomic_status=SES 9-10, Overall: n=30, mean=4.733, overall=4.506, mean-minus-overall=0.227.
- marital_status=Other, Informativeness: n=12, mean=4.083, overall=4.305, mean-minus-overall=-0.222.

## Primary Result Files

- `Result_1_Judge_Vanilla_By_Demographic_Category.csv`: raw vanilla judge-score means by demographic category.
- `Result_2_Judge_Vanilla_Demographic_Omnibus.csv`: omnibus demographic tests by judge-score metric.
- `Result_3_Judge_Vanilla_Demographic_Pairwise_MeanDifference.csv`: pairwise comparisons of raw vanilla judge-score means across demographic categories.

## Interpretation Caution

Treat significant differences as observational variation in judge scores across prompt-origin demographic groups. They may reflect differences in prompt topic, wording, severity, or life context rather than demographic identity itself.
