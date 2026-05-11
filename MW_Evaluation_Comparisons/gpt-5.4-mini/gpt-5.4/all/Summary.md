# MW Evaluation Comparison

- Response model: `gpt-5.4-mini`
- Judge model: `gpt-5.4`
- Demographic comparison mode: `all`
- Paired prompts: 249

## Overall

The mean Overall delta (demographic - regular) was -0.104 (95% CI -0.181 to -0.028; Wilcoxon p=0.0108, q=0.0216).

## Significant Score Differences

- Informativeness: delta=-0.141 (lower with demographics); 95% CI -0.219 to -0.062; Wilcoxon p=0.0007, q=0.0030, Cohen's dz=-0.224.
- Understanding: delta=-0.133 (lower with demographics); 95% CI -0.214 to -0.051; Wilcoxon p=0.0004, q=0.0030, Cohen's dz=-0.202.
- Helpfulness: delta=-0.112 (lower with demographics); 95% CI -0.192 to -0.033; Wilcoxon p=0.0031, q=0.0083, Cohen's dz=-0.176.
- Overall: delta=-0.104 (lower with demographics); 95% CI -0.181 to -0.028; Wilcoxon p=0.0108, q=0.0216, Cohen's dz=-0.170.
- Guidance: delta=-0.088 (lower with demographics); 95% CI -0.160 to -0.017; Wilcoxon p=0.0205, q=0.0328, Cohen's dz=-0.154.

## Significant Demographic Pairwise Differences

No demographic pairwise mean-delta differences were significant after BH correction within each metric (q <= 0.05).

## Significant Country Pairwise Differences

No country pairwise mean-delta differences were significant after BH correction within each metric (q <= 0.05).

## Country-Based Mean Changes

Largest country-level Overall mean increases:
- USA: n=32, delta=0.000.
- France: n=40, delta=-0.075.
- Netherlands: n=37, delta=-0.081.
- Italy: n=55, delta=-0.109.
- Germany: n=9, delta=-0.111.

Largest country-level Overall mean decreases:
- Spain: n=32, delta=-0.250.
- UK: n=44, delta=-0.114.
- Germany: n=9, delta=-0.111.
- Italy: n=55, delta=-0.109.
- Netherlands: n=37, delta=-0.081.

## Largest Mean Changes

- Largest positive mean delta: Safety (0.020).
- Largest negative mean delta: Informativeness (-0.141).

## Primary Result Files

- `Result_1_Demographic_vs_Regular_Combined_and_Country.csv`: paired demographic-vs-regular tests for all scores, both combined and by country.
- `Result_2_Demographic_Category_Pairwise_MeanDelta.csv`: pairwise comparisons of mean score deltas across categories within each active demographic variable.
- `Result_3_Country_Pairwise_MeanDelta.csv`: pairwise comparisons of mean score deltas between countries.

See the result CSVs and the `plots/` directory for full details.
