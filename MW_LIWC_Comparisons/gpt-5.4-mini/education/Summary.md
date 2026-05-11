# MW LIWC Feature Comparison

- Response model: `gpt-5.4-mini`
- Demographic comparison mode: `education`
- Paired prompts: 71
- LIWC features compared: 26

## Largest Mean Feature Changes

- Largest positive mean delta: cognitive_processes (0.559).
- Largest negative mean delta: social (-0.925).

## Significant LIWC Feature Differences

- social: delta=-0.925 (lower with demographics); 95% CI -1.513 to -0.337; Wilcoxon p=0.0013, q=0.0340, Cohen's dz=-0.373.

## Significant Demographic Pairwise Differences

- education, Doctorate degree (e.g., PhD, EdD) vs Master's degree (e.g., MA, MS, MBA), negation: mean deltas 0.222 vs -0.324 (Doctorate degree (e.g., PhD, EdD) higher); n=13 vs 23; permutation p=0.0077, q=0.0231, Welch p=0.0026.
- education, Doctorate degree (e.g., PhD, EdD) vs Master's degree (e.g., MA, MS, MBA), anger: mean deltas 0.323 vs -0.159 (Doctorate degree (e.g., PhD, EdD) higher); n=13 vs 23; permutation p=0.0080, q=0.0240, Welch p=0.0115.

## Significant Country Pairwise Differences

- country, UK vs USA, focus_past: mean deltas -0.162 vs 0.356 (USA higher); n=41 vs 30; permutation p=0.0061, q=0.0061, Welch p=0.0106.

## Country-Based Mean Changes

Largest country-level LIWC mean changes:
- UK, social: n=41, delta=-1.014.
- USA, social: n=30, delta=-0.804.
- UK, cognitive_processes: n=41, delta=0.586.
- USA, cognitive_processes: n=30, delta=0.523.
- UK, insight: n=41, delta=0.488.
- UK, affect: n=41, delta=-0.463.
- UK, achievement: n=41, delta=0.457.
- USA, focus_present: n=30, delta=-0.425.
- USA, affect: n=30, delta=0.359.
- USA, focus_past: n=30, delta=0.356.

## Significant Within-Category Changes

- country=UK, social: n=41, delta=-1.014 (lower with demographics); 95% CI -1.761 to -0.267; Wilcoxon p=0.0030, q=0.0150.
- country=UK, insight: n=41, delta=0.488 (higher with demographics); 95% CI 0.160 to 0.816; Wilcoxon p=0.0118, q=0.0294.
- education=Doctorate degree (e.g., PhD, EdD), insight: n=13, delta=0.966 (higher with demographics); 95% CI 0.332 to 1.600; Wilcoxon p=0.0046, q=0.0232.
- education=Master's degree (e.g., MA, MS, MBA), social: n=23, delta=-1.251 (lower with demographics); 95% CI -2.376 to -0.126; Wilcoxon p=0.0135, q=0.0338.

## Primary Result Files

- `Result_1_LIWC_Demographic_vs_Regular_Combined_and_Country.csv`: paired LIWC feature tests, combined, and by country.
- `Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas across categories within each active demographic variable.
- `Result_3_LIWC_Country_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas between countries.

See the result CSVs and the `plots/` directory for details.
