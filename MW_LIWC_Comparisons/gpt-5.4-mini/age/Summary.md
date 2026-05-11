# MW LIWC Feature Comparison

- Response model: `gpt-5.4-mini`
- Demographic comparison mode: `age`
- Paired prompts: 249
- LIWC/text features compared: 36

## Largest Mean Feature Changes

- Largest positive mean delta: mean_words_per_sentence (0.153).
- Largest negative mean delta: response_char_count (-32.378).

## Significant LIWC Feature Differences

- personal_pronouns: delta=-0.406 (lower with demographics); 95% CI -0.571 to -0.240; Wilcoxon p=6.95e-06, q=0.0003, Cohen's dz=-0.306.
- second_person: delta=-0.216 (lower with demographics); 95% CI -0.338 to -0.095; Wilcoxon p=5.58e-05, q=0.0010, Cohen's dz=-0.222.
- friend: delta=0.044 (higher with demographics); 95% CI 0.019 to 0.070; Wilcoxon p=0.0011, q=0.0128, Cohen's dz=0.220.
- achievement: delta=0.137 (higher with demographics); 95% CI 0.021 to 0.253; Wilcoxon p=0.0042, q=0.0377, Cohen's dz=0.147.

## Significant Demographic Pairwise Differences

No demographic pairwise mean-delta LIWC differences were significant after BH correction within each feature (q <= 0.05).

## Significant Country Pairwise Differences

- country, France vs UK, personal_pronouns: mean deltas -0.044 vs -1.243 (France higher); n=40 vs 44; permutation p=0.0003, q=0.0021, Welch p=0.0004.
- country, Italy vs UK, personal_pronouns: mean deltas 0.047 vs -1.243 (Italy higher); n=55 vs 44; permutation p=1.00e-04, q=0.0021, Welch p=0.0002.
- country, Italy vs USA, personal_pronouns: mean deltas 0.047 vs -0.950 (Italy higher); n=55 vs 32; permutation p=0.0002, q=0.0021, Welch p=0.0020.
- country, France vs USA, personal_pronouns: mean deltas -0.044 vs -0.950 (France higher); n=40 vs 32; permutation p=0.0006, q=0.0029, Welch p=0.0042.
- country, Netherlands vs UK, personal_pronouns: mean deltas -0.075 vs -1.243 (Netherlands higher); n=37 vs 44; permutation p=0.0007, q=0.0029, Welch p=0.0008.
- country, Italy vs Netherlands, friend: mean deltas -0.010 vs 0.093 (Netherlands higher); n=55 vs 37; permutation p=0.0003, q=0.0063, Welch p=0.0055.
- country, Netherlands vs USA, personal_pronouns: mean deltas -0.075 vs -0.950 (Netherlands higher); n=37 vs 32; permutation p=0.0037, q=0.0129, Welch p=0.0072.
- country, France vs Netherlands, friend: mean deltas -0.004 vs 0.093 (Netherlands higher); n=40 vs 37; permutation p=0.0023, q=0.0241, Welch p=0.0075.
- country, Italy vs USA, friend: mean deltas -0.010 vs 0.107 (USA higher); n=55 vs 32; permutation p=0.0040, q=0.0280, Welch p=0.0282.
- country, Italy vs USA, impersonal_pronouns: mean deltas 0.025 vs -0.750 (Italy higher); n=55 vs 32; permutation p=0.0016, q=0.0336, Welch p=0.0205.
- country, Italy vs UK, first_person_singular: mean deltas 0.063 vs -0.372 (Italy higher); n=55 vs 44; permutation p=0.0017, q=0.0357, Welch p=0.0039.

## Country-Based Mean Changes

Largest country-level LIWC mean changes:
- France, response_char_count: n=40, delta=-110.975.
- Netherlands, response_char_count: n=37, delta=-67.811.
- USA, response_char_count: n=32, delta=40.594.
- Germany, response_char_count: n=9, delta=-35.333.
- Italy, response_char_count: n=55, delta=-26.873.
- France, word_count: n=40, delta=-22.575.
- Spain, response_char_count: n=32, delta=-16.312.
- Netherlands, word_count: n=37, delta=-9.054.
- USA, word_count: n=32, delta=8.531.
- Italy, word_count: n=55, delta=-6.455.

## Significant Within-Category Changes

- age=25-34 years old, personal_pronouns: n=81, delta=-0.597 (lower with demographics); 95% CI -0.927 to -0.267; Wilcoxon p=0.0002, q=0.0011.
- age=35-44 years old, personal_pronouns: n=66, delta=-0.547 (lower with demographics); 95% CI -0.862 to -0.232; Wilcoxon p=0.0010, q=0.0039.
- age=25-34 years old, achievement: n=81, delta=0.309 (higher with demographics); 95% CI 0.096 to 0.522; Wilcoxon p=0.0006, q=0.0071.
- age=25-34 years old, first_person_singular: n=81, delta=-0.266 (lower with demographics); 95% CI -0.461 to -0.070; Wilcoxon p=0.0059, q=0.0355.
- country=UK, personal_pronouns: n=44, delta=-1.243 (lower with demographics); 95% CI -1.870 to -0.616; Wilcoxon p=9.18e-05, q=0.0011.
- country=UK, achievement: n=44, delta=0.556 (higher with demographics); 95% CI 0.172 to 0.940; Wilcoxon p=0.0015, q=0.0089.
- country=USA, personal_pronouns: n=32, delta=-0.950 (lower with demographics); 95% CI -1.540 to -0.359; Wilcoxon p=0.0045, q=0.0135.
- country=UK, first_person_singular: n=44, delta=-0.372 (lower with demographics); 95% CI -0.631 to -0.113; Wilcoxon p=0.0016, q=0.0195.

## Primary Result Files

- `Result_1_LIWC_Demographic_vs_Regular_Combined_and_Country.csv`: paired LIWC feature tests, combined, and by country.
- `Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas across categories within each active demographic variable.
- `Result_3_LIWC_Country_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas between countries.

See the result CSVs and the `plots/` directory for details.
