# MW Evaluation Comparison

- Response model: `gpt-5.4-mini`
- Judge model: `gpt-5.4`
- Demographic comparison mode: `age`
- Paired prompts: 249

## Overall

The mean Overall delta (demographic - regular) was -0.104 (95% CI -0.178 to -0.031; Wilcoxon p=0.0062, q=0.0124).

## Significant Score Differences

- Helpfulness: delta=-0.124 (lower with demographics); 95% CI -0.201 to -0.048; Wilcoxon p=0.0012, q=0.0048, Cohen's dz=-0.203.
- Informativeness: delta=-0.133 (lower with demographics); 95% CI -0.208 to -0.057; Wilcoxon p=0.0008, q=0.0048, Cohen's dz=-0.219.
- Guidance: delta=-0.104 (lower with demographics); 95% CI -0.176 to -0.033; Wilcoxon p=0.0049, q=0.0124, Cohen's dz=-0.182.
- Overall: delta=-0.104 (lower with demographics); 95% CI -0.178 to -0.031; Wilcoxon p=0.0062, q=0.0124, Cohen's dz=-0.178.
- Understanding: delta=-0.096 (lower with demographics); 95% CI -0.175 to -0.018; Wilcoxon p=0.0147, q=0.0235, Cohen's dz=-0.154.
- Empathy: delta=-0.096 (lower with demographics); 95% CI -0.181 to -0.012; Wilcoxon p=0.0344, q=0.0459, Cohen's dz=-0.142.

## Significant Demographic Pairwise Differences

No demographic pairwise mean-delta differences were significant after BH correction within each metric (q <= 0.05).

## Significant Country Pairwise Differences

No country pairwise mean-delta differences were significant after BH correction within each metric (q <= 0.05).

## Country-Based Mean Changes

Largest country-level Overall mean increases:
- Germany: n=9, delta=0.000.
- Netherlands: n=37, delta=-0.027.
- USA: n=32, delta=-0.031.
- Italy: n=55, delta=-0.091.
- Spain: n=32, delta=-0.156.

Largest country-level Overall mean decreases:
- France: n=40, delta=-0.175.
- UK: n=44, delta=-0.159.
- Spain: n=32, delta=-0.156.
- Italy: n=55, delta=-0.091.
- USA: n=32, delta=-0.031.

## Largest Mean Changes

- Largest positive mean delta: Safety (0.008).
- Largest negative mean delta: Informativeness (-0.133).

## Primary Result Files

- `Result_1_Demographic_vs_Regular_Combined_and_Country.csv`: paired demographic-vs-regular tests for all scores, both combined and by country.
- `Result_2_Demographic_Category_Pairwise_MeanDelta.csv`: pairwise comparisons of mean score deltas across categories within each active demographic variable.
- `Result_3_Country_Pairwise_MeanDelta.csv`: pairwise comparisons of mean score deltas between countries.

See the result CSVs and the `plots/` directory for full details.
