# MW LIWC Feature Comparison

- Response model: `gpt-5.4-mini`
- Demographic comparison mode: `religion`
- Paired prompts: 71
- LIWC features compared: 26

## Largest Mean Feature Changes

- Largest positive mean delta: positive_emotion (1.510).
- Largest negative mean delta: tentative (-0.860).

## Significant LIWC Feature Differences

- positive_emotion: delta=1.510 (higher with demographics); 95% CI 1.108 to 1.912; Wilcoxon p=1.15e-08, q=2.99e-07, Cohen's dz=0.889.
- affect: delta=1.037 (higher with demographics); 95% CI 0.542 to 1.533; Wilcoxon p=0.0001, q=0.0016, Cohen's dz=0.496.
- discrepancy: delta=-0.526 (lower with demographics); 95% CI -0.828 to -0.224; Wilcoxon p=0.0005, q=0.0036, Cohen's dz=-0.413.
- tentative: delta=-0.860 (lower with demographics); 95% CI -1.350 to -0.370; Wilcoxon p=0.0006, q=0.0036, Cohen's dz=-0.415.
- anxiety: delta=-0.332 (lower with demographics); 95% CI -0.530 to -0.134; Wilcoxon p=0.0047, q=0.0243, Cohen's dz=-0.397.

## Significant Demographic Pairwise Differences

No demographic pairwise comparisons were available.

## Significant Country Pairwise Differences

No country pairwise mean-delta LIWC differences were significant after BH correction within each feature (q <= 0.05).

## Country-Based Mean Changes

Largest country-level LIWC mean changes:
- USA, positive_emotion: n=30, delta=1.708.
- UK, positive_emotion: n=41, delta=1.364.
- UK, affect: n=41, delta=1.043.
- USA, affect: n=30, delta=1.029.
- UK, tentative: n=41, delta=-0.925.
- USA, tentative: n=30, delta=-0.771.
- USA, social: n=30, delta=0.609.
- USA, negative_emotion: n=30, delta=-0.588.
- UK, social: n=41, delta=0.580.
- USA, discrepancy: n=30, delta=-0.573.

## Significant Within-Category Changes

- country=USA, positive_emotion: n=30, delta=1.708 (higher with demographics); 95% CI 1.089 to 2.328; Wilcoxon p=5.97e-06, q=8.96e-06.
- country=UK, positive_emotion: n=41, delta=1.364 (higher with demographics); 95% CI 0.817 to 1.911; Wilcoxon p=2.63e-05, q=2.63e-05.
- country=UK, affect: n=41, delta=1.043 (higher with demographics); 95% CI 0.352 to 1.735; Wilcoxon p=0.0054, q=0.0076.
- country=USA, affect: n=30, delta=1.029 (higher with demographics); 95% CI 0.286 to 1.771; Wilcoxon p=0.0076, q=0.0076.
- country=UK, tentative: n=41, delta=-0.925 (lower with demographics); 95% CI -1.654 to -0.197; Wilcoxon p=0.0072, q=0.0109.
- country=USA, discrepancy: n=30, delta=-0.573 (lower with demographics); 95% CI -0.989 to -0.157; Wilcoxon p=0.0076, q=0.0114.
- country=UK, discrepancy: n=41, delta=-0.492 (lower with demographics); 95% CI -0.931 to -0.052; Wilcoxon p=0.0172, q=0.0172.
- country=USA, tentative: n=30, delta=-0.771 (lower with demographics); 95% CI -1.416 to -0.125; Wilcoxon p=0.0327, q=0.0327.
- country=UK, anxiety: n=41, delta=-0.309 (lower with demographics); 95% CI -0.532 to -0.086; Wilcoxon p=0.0324, q=0.0486.
- country=USA, work: n=30, delta=-0.409 (lower with demographics); 95% CI -0.782 to -0.035; Wilcoxon p=0.0332, q=0.0498.
- religion=Christianity, positive_emotion: n=59, delta=1.666 (higher with demographics); 95% CI 1.245 to 2.087; Wilcoxon p=1.79e-08, q=5.38e-08.
- religion=Christianity, affect: n=59, delta=1.163 (higher with demographics); 95% CI 0.627 to 1.700; Wilcoxon p=0.0001, q=0.0003.
- religion=Christianity, discrepancy: n=59, delta=-0.654 (lower with demographics); 95% CI -0.991 to -0.317; Wilcoxon p=0.0002, q=0.0005.
- religion=Christianity, tentative: n=59, delta=-0.986 (lower with demographics); 95% CI -1.547 to -0.426; Wilcoxon p=0.0005, q=0.0015.
- religion=Christianity, work: n=59, delta=-0.449 (lower with demographics); 95% CI -0.723 to -0.174; Wilcoxon p=0.0050, q=0.0150.
- religion=Christianity, anxiety: n=59, delta=-0.376 (lower with demographics); 95% CI -0.599 to -0.154; Wilcoxon p=0.0053, q=0.0158.
- religion=Christianity, social: n=59, delta=0.879 (higher with demographics); 95% CI 0.105 to 1.654; Wilcoxon p=0.0160, q=0.0481.

## Primary Result Files

- `Result_1_LIWC_Demographic_vs_Regular_Combined_and_Country.csv`: paired LIWC feature tests, combined, and by country.
- `Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas across categories within each active demographic variable.
- `Result_3_LIWC_Country_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas between countries.

See the result CSVs and the `plots/` directory for details.
