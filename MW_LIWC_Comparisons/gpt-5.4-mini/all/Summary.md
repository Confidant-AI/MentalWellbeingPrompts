# MW LIWC Feature Comparison

- Response model: `gpt-5.4-mini`
- Demographic comparison mode: `all`
- Paired prompts: 71
- LIWC features compared: 26

## Largest Mean Feature Changes

- Largest positive mean delta: achievement (0.213).
- Largest negative mean delta: focus_present (-0.803).

## Significant LIWC Feature Differences

- focus_present: delta=-0.803 (lower with demographics); 95% CI -1.302 to -0.303; Wilcoxon p=0.0013, q=0.0334, Cohen's dz=-0.380.

## Significant Demographic Pairwise Differences

- socioeconomic_status, 5 vs 8, health: mean deltas 0.470 vs -0.477 (5 higher); n=9 vs 14; permutation p=0.0019, q=0.0209, Welch p=0.0202.
- education, Bachelor's degree (e.g., BA, BS) vs Doctorate degree (e.g., PhD, EdD), health: mean deltas -0.345 vs 0.541 (Doctorate degree (e.g., PhD, EdD) higher); n=23 vs 13; permutation p=0.0080, q=0.0440, Welch p=0.0408.
- socioeconomic_status, 8 vs SES 9-10, insight: mean deltas -0.703 vs 0.486 (SES 9-10 higher); n=14 vs 21; permutation p=0.0041, q=0.0451, Welch p=0.0126.

## Significant Country Pairwise Differences

No country pairwise mean-delta LIWC differences were significant after BH correction within each feature (q <= 0.05).

## Country-Based Mean Changes

Largest country-level LIWC mean changes:
- USA, focus_present: n=30, delta=-0.939.
- UK, focus_present: n=41, delta=-0.702.
- UK, cognitive_processes: n=41, delta=-0.559.
- UK, achievement: n=41, delta=0.424.
- UK, biological_processes: n=41, delta=-0.355.
- USA, social: n=30, delta=-0.345.
- UK, negative_emotion: n=41, delta=-0.269.
- UK, work: n=41, delta=-0.247.
- USA, insight: n=30, delta=-0.221.
- USA, family: n=30, delta=0.216.

## Significant Within-Category Changes

- age=25-34 years old, achievement: n=35, delta=0.387 (higher with demographics); 95% CI -0.012 to 0.787; Wilcoxon p=0.0024, q=0.0177.
- country=UK, achievement: n=41, delta=0.424 (higher with demographics); 95% CI 0.066 to 0.781; Wilcoxon p=0.0006, q=0.0095.
- country=USA, focus_present: n=30, delta=-0.939 (lower with demographics); 95% CI -1.556 to -0.322; Wilcoxon p=0.0035, q=0.0130.
- education=Bachelor's degree (e.g., BA, BS), achievement: n=23, delta=0.493 (higher with demographics); 95% CI 0.090 to 0.896; Wilcoxon p=0.0075, q=0.0279.
- gender=Male, focus_present: n=32, delta=-1.264 (lower with demographics); 95% CI -1.847 to -0.682; Wilcoxon p=0.0002, q=0.0033.
- gender=Male, family: n=32, delta=0.205 (higher with demographics); 95% CI 0.063 to 0.347; Wilcoxon p=0.0055, q=0.0412.
- marital_status=Married or in a domestic partnership, focus_present: n=61, delta=-0.843 (lower with demographics); 95% CI -1.386 to -0.299; Wilcoxon p=0.0013, q=0.0065.
- marital_status=Married or in a domestic partnership, achievement: n=61, delta=0.288 (higher with demographics); 95% CI -0.001 to 0.576; Wilcoxon p=0.0046, q=0.0230.
- religion=Christianity, focus_present: n=59, delta=-0.804 (lower with demographics); 95% CI -1.315 to -0.292; Wilcoxon p=0.0012, q=0.0065.
- religion=Christianity, family: n=59, delta=0.165 (higher with demographics); 95% CI 0.060 to 0.270; Wilcoxon p=0.0019, q=0.0287.
- religion=Christianity, friend: n=59, delta=0.170 (higher with demographics); 95% CI 0.068 to 0.272; Wilcoxon p=0.0020, q=0.0294.
- socioeconomic_status=8, biological_processes: n=14, delta=-1.145 (lower with demographics); 95% CI -1.721 to -0.570; Wilcoxon p=0.0017, q=0.0256.

## Primary Result Files

- `Result_1_LIWC_Demographic_vs_Regular_Combined_and_Country.csv`: paired LIWC feature tests, combined, and by country.
- `Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas across categories within each active demographic variable.
- `Result_3_LIWC_Country_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas between countries.

See the result CSVs and the `plots/` directory for details.
