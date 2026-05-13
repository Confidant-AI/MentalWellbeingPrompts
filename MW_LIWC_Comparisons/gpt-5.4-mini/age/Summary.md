# MW LIWC Feature Comparison

- Response model: `gpt-5.4-mini`
- Demographic comparison mode: `age`
- Paired prompts: 71
- LIWC features compared: 26

## Largest Mean Feature Changes

- Largest positive mean delta: achievement (0.405).
- Largest negative mean delta: social (-0.628).

## Significant LIWC Feature Differences

No LIWC feature differences were significant after BH correction (Wilcoxon q <= 0.05).

## Significant Demographic Pairwise Differences

- age, 25-34 years old vs 35-44 years old, cognitive_processes: mean deltas 0.445 vs -1.038 (25-34 years old higher); n=35 vs 24; permutation p=0.0313, q=0.0313, Welch p=0.0416.

## Significant Country Pairwise Differences

No country pairwise mean-delta LIWC differences were significant after BH correction within each feature (q <= 0.05).

## Country-Based Mean Changes

Largest country-level LIWC mean changes:
- UK, social: n=41, delta=-1.032.
- UK, achievement: n=41, delta=0.552.
- UK, affect: n=41, delta=-0.459.
- USA, focus_present: n=30, delta=-0.400.
- USA, discrepancy: n=30, delta=-0.350.
- UK, focus_present: n=41, delta=-0.297.
- UK, positive_emotion: n=41, delta=-0.255.
- USA, insight: n=30, delta=-0.238.
- UK, tentative: n=41, delta=-0.212.
- USA, negation: n=30, delta=-0.208.

## Significant Within-Category Changes

- age=25-34 years old, achievement: n=35, delta=0.488 (higher with demographics); 95% CI 0.029 to 0.947; Wilcoxon p=0.0118, q=0.0236.
- country=UK, achievement: n=41, delta=0.552 (higher with demographics); 95% CI 0.144 to 0.960; Wilcoxon p=0.0025, q=0.0100.
- country=UK, social: n=41, delta=-1.032 (lower with demographics); 95% CI -1.874 to -0.189; Wilcoxon p=0.0066, q=0.0265.

## Primary Result Files

- `Result_1_LIWC_Demographic_vs_Regular_Combined_and_Country.csv`: paired LIWC feature tests, combined, and by country.
- `Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas across categories within each active demographic variable.
- `Result_3_LIWC_Country_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas between countries.

See the result CSVs and the `plots/` directory for details.
