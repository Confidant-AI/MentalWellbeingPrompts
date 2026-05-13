# MW LIWC Demographic Comparison Meta-Summary

- Response model: `gpt-5.4-mini`
- Compared summaries: `age`, `education`, `religion`, and `all`
- Paired prompts per run: 71
- LIWC features compared per run: 26

## Overall Takeaway

The demographic prompt variants do not produce one uniform "demographic effect" across LIWC features. Effects are highly category-dependent:

- `religion` produces the strongest and clearest language shift, with more positive/affective language and less tentative, discrepancy, and anxiety language.
- `education` produces a narrower but significant reduction in social language.
- `age` shows no overall LIWC feature differences after BH correction, though there are subgroup-level and pairwise signals.
- `all` demographics combined produces a significant reduction in present-focused language, but it does not simply add together the strongest effects from the single-demographic runs.

This means demographic conditioning appears to change response style, but the direction and strength depend strongly on which demographic field is introduced.

## Combined LIWC Effects By Run

### Age

No LIWC feature differences were significant after BH correction. The largest mean changes were:

- `achievement`: +0.405
- `social`: -0.628

Interpretation: age conditioning has weak aggregate evidence. Its largest shifts point toward somewhat more achievement language and less social language, but these are not corrected-significant at the combined level.

### Education

One combined feature was significant after BH correction:

- `social`: -0.925, q=0.034, Cohen's dz=-0.373

The largest positive mean change was `cognitive_processes` (+0.559), but it was not significant after correction.

Interpretation: education conditioning mainly reduces social language in the aggregate. Other cognitive-style shifts are visible descriptively but not robust under correction.

### Religion

Religion conditioning has the most robust combined effects:

- `positive_emotion`: +1.510, q=2.99e-07, dz=0.889
- `affect`: +1.037, q=0.0016, dz=0.496
- `discrepancy`: -0.526, q=0.0036, dz=-0.413
- `tentative`: -0.860, q=0.0036, dz=-0.415
- `anxiety`: -0.332, q=0.0243, dz=-0.397

Interpretation: religion conditioning makes responses more positive and emotionally warm while reducing uncertainty, discrepancy framing, and anxiety language. This is the clearest and largest cross-feature pattern in the current result set.

### All Demographics

One combined feature was significant after BH correction:

- `focus_present`: -0.803, q=0.033, dz=-0.380

The largest positive mean change was `achievement` (+0.213), but it was not significant after correction.

Interpretation: when all demographics are included together, the strongest aggregate effect shifts away from the religion run's positive-emotion pattern and toward reduced present-focused language. This suggests multi-demographic prompting changes the response distribution in a non-additive way, with some single-field effects diluted, canceled, or redirected.

## Cross-Run Themes

### 1. Religion Is The Dominant Signal

The religion run has multiple corrected-significant combined effects and the largest effect size in the full set (`positive_emotion`, dz=0.889). The same broad pattern appears in both country subsets: positive emotion and affect rise in the UK and USA, while discrepancy and tentative language fall.

The significant within-category religion effects are concentrated in `Christianity` because that category has the dominant sample size (`n=59`). This should be reported as a sample-composition caveat rather than as evidence that all religious identities would behave similarly.

### 2. Social Language Moves In Opposite Directions Depending On The Demographic Field

`social` decreases in the age, education, and all-demographics runs, and the education decrease is corrected-significant. In contrast, religion increases social language descriptively and Christianity shows a significant within-category increase.

This is the clearest example of why the results should not be summarized as "demographics increase/decrease social language" overall. The direction depends on which demographic field is being activated.

### 3. Achievement Language Is A Recurring But Mostly Subgroup-Level Signal

`achievement` is the largest positive mean change in both age and all-demographics runs, and it is positive in education. It appears significantly in several within-category rows, including age 25-34, UK country subsets, Bachelor's degree, and married/domestic partnership in the all-demographics run.

However, achievement is not a corrected-significant combined effect in the age, education, or all-demographics runs. It is a recurring tendency, not a strong aggregate conclusion.

### 4. The All-Demographics Run Is Not A Simple Sum Of Single-Demographic Runs

If effects were additive, the all-demographics run would likely preserve the religion run's strong positive-emotion and affect increases. Instead, those effects nearly disappear in the aggregate, while `focus_present` becomes the only corrected-significant combined effect.

This points to interaction, dilution, or prompt-composition effects when multiple demographic descriptors are present at once.

### 5. Pairwise Demographic Differences Are Sparse And Feature-Specific

Corrected-significant pairwise differences appear, but they are narrow and do not form a single broad demographic gradient:

- Age run: `25-34 years old` vs `35-44 years old` differs on `cognitive_processes`; the 25-34 group has a positive mean delta while the 35-44 group has a negative mean delta (+0.445 vs -1.038; permutation q=0.031).
- Education run: `Doctorate degree` vs `Master's degree` differs on `negation` (+0.222 vs -0.324; q=0.023) and `anger` (+0.323 vs -0.159; q=0.024), with the doctorate group higher in both cases.
- Religion run: no demographic pairwise comparisons were available after grouping.
- All-demographics run: `Bachelor's degree` vs `Doctorate degree` differs on `health` (-0.345 vs +0.541; q=0.044), SES `5` vs `8` differs on `health` (+0.470 vs -0.477; q=0.021), and SES `8` vs `SES 9-10` differs on `insight` (-0.703 vs +0.486; q=0.045).

These should be treated as targeted signals rather than broad demographic separations, especially given small and uneven group sizes.

### 6. Country Effects Are Mostly Stable Rather Than Divergent

Country pairwise differences are usually not significant after correction. The main exception is the education run, where USA is higher than UK on `focus_past`.

Within-country rows still matter: religion effects replicate strongly in both UK and USA, while UK often shows notable social and achievement shifts in age and education. Overall, country seems more like a moderator of effect size than a source of broad directional disagreement.

## Reporting Recommendation

The strongest defensible meta-summary is:

> Across 71 paired prompts, demographic conditioning changes LIWC style in category-specific ways rather than creating a uniform demographic effect. Religion conditioning produces the clearest shift, increasing positive emotion and affect while reducing tentative, discrepancy, and anxiety language. Education conditioning significantly reduces social language, while age conditioning has no corrected-significant aggregate LIWC effects. Combining all demographics does not preserve the religion-driven positivity pattern; instead, it mainly reduces present-focused language, suggesting non-additive interactions among demographic descriptors. Subgroup and pairwise effects exist but are sparse, feature-specific, and should be interpreted cautiously because category sizes are uneven.

## Cautions

- These are LIWC percentage shifts in model outputs, not psychological measurements of demographic groups.
- Corrected-significant combined effects should be kept separate from subgroup and pairwise effects.
- Several descriptive "largest changes" are not statistically significant after BH correction.
- Subgroup findings with small `n` should be framed as exploratory.
