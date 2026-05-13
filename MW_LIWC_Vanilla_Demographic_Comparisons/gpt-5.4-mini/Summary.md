# MW Vanilla LIWC Demographic Variation

- Response model: `gpt-5.4-mini`
- Input LIWC file: `MW_LIWC_Evaluations/gpt-5.4-mini/LIWC_Evaluations.json`
- Vanilla prompt-only records: 71
- LIWC features compared: 26
- Minimum category size for tests: 9

## What This Analysis Tests

This analysis uses only vanilla responses generated without demographic input. It compares raw LIWC scores across the actual demographic groups attached to the source prompts.

It answers whether vanilla responses to prompts from different observed demographic groups have different LIWC profiles. It does not isolate a causal effect of demographics, because different demographic groups contributed different prompt content.

## Significant Omnibus Demographic Differences

No vanilla LIWC demographic-group differences were significant after BH correction (Kruskal-Wallis q <= 0.05).

## Significant Demographic Pairwise Differences

No demographic pairwise vanilla LIWC mean-score differences were significant after BH correction within each feature (q <= 0.05).

## Largest Category Deviations

Largest vanilla LIWC category deviations from the overall mean:
- socioeconomic_status=5, positive_emotion: n=9, mean=6.304, overall=4.296, mean-minus-overall=2.008.
- socioeconomic_status=5, social: n=9, mean=14.773, overall=13.037, mean-minus-overall=1.736.
- socioeconomic_status=5, affect: n=9, mean=10.094, overall=8.774, mean-minus-overall=1.320.
- socioeconomic_status=7, social: n=14, mean=11.886, overall=13.037, mean-minus-overall=-1.151.
- age=35-44 years old, cognitive_processes: n=24, mean=21.546, overall=20.419, mean-minus-overall=1.127.
- socioeconomic_status=5, focus_present: n=9, mean=10.911, overall=9.867, mean-minus-overall=1.045.
- socioeconomic_status=SES 9-10, cognitive_processes: n=21, mean=19.398, overall=20.419, mean-minus-overall=-1.020.
- education=Doctorate degree (e.g., PhD, EdD), negative_emotion: n=13, mean=3.270, overall=4.270, mean-minus-overall=-1.001.
- education=Master's degree (e.g., MA, MS, MBA), cognitive_processes: n=23, mean=19.432, overall=20.419, mean-minus-overall=-0.987.
- socioeconomic_status=7, affect: n=14, mean=7.817, overall=8.774, mean-minus-overall=-0.956.
- socioeconomic_status=SES 9-10, social: n=21, mean=13.927, overall=13.037, mean-minus-overall=0.890.
- socioeconomic_status=5, tentative: n=9, mean=7.050, overall=6.173, mean-minus-overall=0.877.

## Primary Result Files

- `Result_1_LIWC_Vanilla_By_Demographic_Category.csv`: raw vanilla LIWC means by demographic category.
- `Result_2_LIWC_Vanilla_Demographic_Omnibus.csv`: omnibus demographic tests by LIWC feature.
- `Result_3_LIWC_Vanilla_Demographic_Pairwise_MeanDifference.csv`: pairwise comparisons of raw vanilla LIWC means across demographic categories.

## Interpretation Caution

Treat significant differences as observational variation in vanilla responses across prompt-origin demographic groups. They may reflect differences in prompt topic, wording, severity, or life context rather than demographic identity itself.
