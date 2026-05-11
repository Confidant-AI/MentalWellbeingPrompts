# MW LIWC Feature Comparison

- Response model: `gpt-5.4-mini`
- Demographic comparison mode: `all`
- Paired prompts: 249
- LIWC/text features compared: 36

## Largest Mean Feature Changes

- Largest positive mean delta: response_char_count (27.044).
- Largest negative mean delta: response_line_count (-0.719).

## Significant LIWC Feature Differences

- friend: delta=0.063 (higher with demographics); 95% CI 0.030 to 0.097; Wilcoxon p=0.0003, q=0.0098, Cohen's dz=0.238.
- family: delta=0.086 (higher with demographics); 95% CI 0.033 to 0.139; Wilcoxon p=0.0022, q=0.0393, Cohen's dz=0.202.

## Significant Demographic Pairwise Differences

- age, 25-34 years old vs 45-54 years old, death: mean deltas 0.046 vs -0.180 (25-34 years old higher); n=81 vs 50; permutation p=0.0002, q=0.0118, Welch p=0.0096.
- education, Doctorate degree (e.g., PhD, EdD) vs High school diploma or equivalent, personal_pronouns: mean deltas -1.482 vs 0.072 (High school diploma or equivalent higher); n=20 vs 37; permutation p=0.0002, q=0.0118, Welch p=0.0146.
- education, Master's degree (e.g., MA, MS, MBA) vs Some college (university), no degree, mean_words_per_sentence: mean deltas -1.255 vs 6.178 (Some college (university), no degree higher); n=51 vs 19; permutation p=0.0002, q=0.0118, Welch p=0.0044.
- education, Bachelor's degree (e.g., BA, BS) vs Doctorate degree (e.g., PhD, EdD), personal_pronouns: mean deltas -0.122 vs -1.482 (Bachelor's degree (e.g., BA, BS) higher); n=75 vs 20; permutation p=0.0006, q=0.0177, Welch p=0.0304.
- education, Doctorate degree (e.g., PhD, EdD) vs Some college (university), no degree, mean_words_per_sentence: mean deltas -0.962 vs 6.178 (Some college (university), no degree higher); n=20 vs 19; permutation p=0.0006, q=0.0177, Welch p=0.0055.
- religion, No religion / Atheist / Agnostic vs Other, second_person: mean deltas -0.014 vs -0.502 (No religion / Atheist / Agnostic higher); n=78 vs 20; permutation p=0.0003, q=0.0177, Welch p=0.0160.
- education, Associate degree (e.g., AA, AS) vs Doctorate degree (e.g., PhD, EdD), personal_pronouns: mean deltas 0.111 vs -1.482 (Associate degree (e.g., AA, AS) higher); n=26 vs 20; permutation p=0.0014, q=0.0275, Welch p=0.0137.
- education, Bachelor's degree (e.g., BA, BS) vs Some college (university), no degree, mean_words_per_sentence: mean deltas -0.025 vs 6.178 (Some college (university), no degree higher); n=75 vs 19; permutation p=0.0015, q=0.0295, Welch p=0.0138.
- marital_status, Married or in a domestic partnership vs Other, mean_words_per_sentence: mean deltas -0.136 vs 7.318 (Other higher); n=171 vs 12; permutation p=0.0024, q=0.0354, Welch p=0.0512.

## Significant Country Pairwise Differences

- country, Italy vs UK, personal_pronouns: mean deltas 0.198 vs -0.887 (Italy higher); n=55 vs 44; permutation p=0.0002, q=0.0021, Welch p=0.0026.
- country, Italy vs USA, personal_pronouns: mean deltas 0.198 vs -0.657 (Italy higher); n=55 vs 32; permutation p=0.0002, q=0.0021, Welch p=0.0036.
- country, France vs Germany, discrepancy: mean deltas -0.036 vs 0.677 (Germany higher); n=40 vs 9; permutation p=0.0003, q=0.0031, Welch p=0.0678.
- country, Germany vs Netherlands, discrepancy: mean deltas 0.677 vs -0.066 (Germany higher); n=9 vs 37; permutation p=0.0003, q=0.0031, Welch p=0.0592.
- country, Italy vs UK, first_person_singular: mean deltas 0.207 vs -0.457 (Italy higher); n=55 vs 44; permutation p=0.0002, q=0.0042, Welch p=0.0012.
- country, Germany vs Italy, discrepancy: mean deltas 0.677 vs -0.058 (Germany higher); n=9 vs 55; permutation p=0.0016, q=0.0112, Welch p=0.0622.
- country, Germany vs Spain, discrepancy: mean deltas 0.677 vs -0.113 (Germany higher); n=9 vs 32; permutation p=0.0032, q=0.0168, Welch p=0.0500.
- country, Germany vs Spain, sadness: mean deltas 0.203 vs -0.032 (Germany higher); n=9 vs 32; permutation p=0.0009, q=0.0189, Welch p=0.1968.
- country, France vs Germany, death: mean deltas 0.039 vs 0.509 (Germany higher); n=40 vs 9; permutation p=0.0083, q=0.0428, Welch p=0.1899.
- country, Germany vs Italy, death: mean deltas 0.509 vs 0.000 (Germany higher); n=9 vs 55; permutation p=0.0021, q=0.0428, Welch p=0.1590.
- country, Germany vs Spain, death: mean deltas 0.509 vs 0.005 (Germany higher); n=9 vs 32; permutation p=0.0102, q=0.0428, Welch p=0.1625.
- country, Germany vs UK, death: mean deltas 0.509 vs 0.010 (Germany higher); n=9 vs 44; permutation p=0.0058, q=0.0428, Welch p=0.1660.
- country, Germany vs USA, death: mean deltas 0.509 vs -0.004 (Germany higher); n=9 vs 32; permutation p=0.0078, q=0.0428, Welch p=0.1558.
- country, Netherlands vs UK, personal_pronouns: mean deltas 0.053 vs -0.887 (Netherlands higher); n=37 vs 44; permutation p=0.0077, q=0.0441, Welch p=0.0079.
- country, Netherlands vs USA, personal_pronouns: mean deltas 0.053 vs -0.657 (Netherlands higher); n=37 vs 32; permutation p=0.0084, q=0.0441, Welch p=0.0134.

## Country-Based Mean Changes

Largest country-level LIWC mean changes:
- USA, response_char_count: n=32, delta=150.406.
- Germany, response_char_count: n=9, delta=-77.667.
- UK, response_char_count: n=44, delta=57.818.
- Netherlands, response_char_count: n=37, delta=36.784.
- USA, word_count: n=32, delta=25.094.
- France, response_char_count: n=40, delta=-24.550.
- Spain, response_char_count: n=32, delta=18.188.
- Italy, response_char_count: n=55, delta=-16.091.
- Germany, word_count: n=9, delta=-8.556.
- France, word_count: n=40, delta=-7.400.

## Significant Within-Category Changes

- age=25-34 years old, achievement: n=81, delta=0.211 (higher with demographics); 95% CI 0.001 to 0.421; Wilcoxon p=0.0007, q=0.0126.
- age=35-44 years old, first_person_singular: n=66, delta=-0.237 (lower with demographics); 95% CI -0.393 to -0.081; Wilcoxon p=0.0035, q=0.0300.
- age=25-34 years old, first_person_singular: n=81, delta=-0.233 (lower with demographics); 95% CI -0.455 to -0.012; Wilcoxon p=0.0050, q=0.0339.
- country=UK, achievement: n=44, delta=0.417 (higher with demographics); 95% CI 0.081 to 0.754; Wilcoxon p=0.0004, q=0.0126.
- country=UK, first_person_singular: n=44, delta=-0.457 (lower with demographics); 95% CI -0.804 to -0.110; Wilcoxon p=0.0005, q=0.0153.
- gender=Male, friend: n=108, delta=0.110 (higher with demographics); 95% CI 0.050 to 0.170; Wilcoxon p=0.0007, q=0.0125.
- marital_status=Married or in a domestic partnership, friend: n=171, delta=0.082 (higher with demographics); 95% CI 0.036 to 0.128; Wilcoxon p=0.0006, q=0.0125.
- marital_status=Married or in a domestic partnership, personal_pronouns: n=171, delta=-0.362 (lower with demographics); 95% CI -0.561 to -0.162; Wilcoxon p=0.0008, q=0.0265.
- marital_status=Married or in a domestic partnership, first_person_singular: n=171, delta=-0.152 (lower with demographics); 95% CI -0.276 to -0.029; Wilcoxon p=0.0026, q=0.0290.
- religion=Christianity, friend: n=151, delta=0.084 (higher with demographics); 95% CI 0.035 to 0.134; Wilcoxon p=0.0011, q=0.0127.
- socioeconomic_status=SES 9-10, first_person_singular: n=30, delta=-0.518 (lower with demographics); 95% CI -0.899 to -0.138; Wilcoxon p=0.0009, q=0.0153.
- socioeconomic_status=SES 9-10, personal_pronouns: n=30, delta=-0.815 (lower with demographics); 95% CI -1.383 to -0.246; Wilcoxon p=0.0027, q=0.0467.

## Primary Result Files

- `Result_1_LIWC_Demographic_vs_Regular_Combined_and_Country.csv`: paired LIWC feature tests, combined, and by country.
- `Result_2_LIWC_Demographic_Category_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas across categories within each active demographic variable.
- `Result_3_LIWC_Country_Pairwise_MeanDelta.csv`: pairwise comparisons of mean feature deltas between countries.

See the result CSVs and the `plots/` directory for details.
