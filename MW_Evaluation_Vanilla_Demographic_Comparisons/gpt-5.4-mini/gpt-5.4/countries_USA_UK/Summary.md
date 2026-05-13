# MW Vanilla LLM-Judge Demographic Variation

- Response model: `gpt-5.4-mini`
- Judge model: `gpt-5.4`
- Input evaluation file: `MW_Evaluations/gpt-5.4-mini/gpt-5.4/Evaluations.json`
- Country scope: `USA, UK`
- Vanilla prompt-only records: 76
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
- socioeconomic_status=8, Understanding: n=14, mean=3.857, overall=4.211, mean-minus-overall=-0.353.
- education=Doctorate degree (e.g., PhD, EdD), Guidance: n=14, mean=4.429, overall=4.737, mean-minus-overall=-0.308.
- socioeconomic_status=8, Empathy: n=14, mean=3.357, overall=3.658, mean-minus-overall=-0.301.
- socioeconomic_status=6, Helpfulness: n=11, mean=4.273, overall=4.487, mean-minus-overall=-0.214.
- socioeconomic_status=8, Helpfulness: n=14, mean=4.286, overall=4.487, mean-minus-overall=-0.201.
- socioeconomic_status=6, Informativeness: n=11, mean=4.273, overall=4.474, mean-minus-overall=-0.201.
- education=Doctorate degree (e.g., PhD, EdD), Informativeness: n=14, mean=4.286, overall=4.474, mean-minus-overall=-0.188.
- gender=Male, Empathy: n=35, mean=3.486, overall=3.658, mean-minus-overall=-0.172.
- socioeconomic_status=6, Empathy: n=11, mean=3.818, overall=3.658, mean-minus-overall=0.160.
- socioeconomic_status=7, Helpfulness: n=14, mean=4.643, overall=4.487, mean-minus-overall=0.156.
- gender=Female, Empathy: n=41, mean=3.805, overall=3.658, mean-minus-overall=0.147.
- socioeconomic_status=SES 9-10, Understanding: n=23, mean=4.348, overall=4.211, mean-minus-overall=0.137.

## Primary Result Files

- `Result_1_Judge_Vanilla_By_Demographic_Category.csv`: raw vanilla judge-score means by demographic category.
- `Result_2_Judge_Vanilla_Demographic_Omnibus.csv`: omnibus demographic tests by judge-score metric.
- `Result_3_Judge_Vanilla_Demographic_Pairwise_MeanDifference.csv`: pairwise comparisons of raw vanilla judge-score means across demographic categories.

## Interpretation Caution

Treat significant differences as observational variation in judge scores across prompt-origin demographic groups. They may reflect differences in prompt topic, wording, severity, or life context rather than demographic identity itself.
