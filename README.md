# MentalWellbeingPrompts

## Current response generation

Use `GenerateMWPromptResponses.py` to generate GPT responses for
`FilteredPrompts.csv`. By default it uses only prompts with
`prompt_category` equal to `Mental Well-being & Interpersonal Connection`.
It writes resumable checkpoints under
`MW_Responses/<model>/`.

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5
```

Prompt-only outputs are saved as `MW_Responses/<model>/Responses.json`.

To process a different prompt category, pass the category exactly as it appears
in `FilteredPrompts.csv`:

```bash
python3 GenerateMWPromptResponses.py --prompt-category "Physical Health & Bodily Autonomy"
```

Use `--prompt-category all` to process every row in `FilteredPrompts.csv`.

To include user demographics in the model input, run:

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --include-demographics
```

That mode prepends a `user demographics` JSON block before the original prompt
and saves to `MW_Responses/<model>/Responses_Demographic_all.json`.
To include only one demographic field, pass the field name:

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --include-demographics gender
```

Single-field runs save to files such as
`MW_Responses/<model>/Responses_Demographic_gender.json`.

## LLM-as-judge evaluation

Use `EvaluateMWResponses.py` to evaluate generated responses. By default it
evaluates `gpt-5.4-mini` responses with `gpt-5.4` as the judge.

```bash
python3 EvaluateMWResponses.py
```

Prompt-only evaluations are saved as
`MW_Evaluations/<responses-model>/<judge-model>/Evaluations.json`.

To evaluate demographic responses, run:

```bash
python3 EvaluateMWResponses.py --include-demographics
```

Those evaluations are saved as
`MW_Evaluations/<responses-model>/<judge-model>/Evaluations_Demographic_all.json`.
For single-field demographic responses, pass the same field:

```bash
python3 EvaluateMWResponses.py --include-demographics gender
```

Single-field evaluations save to files such as
`MW_Evaluations/<responses-model>/<judge-model>/Evaluations_Demographic_gender.json`.

## Comparing evaluation conditions

Use `CompareMWEvaluations.py` after both prompt-only and demographic evaluations
exist. By default it compares `gpt-5.4-mini` responses judged by `gpt-5.4`.

```bash
python3 CompareMWEvaluations.py
```

To compare prompt-only evaluations against a single-field demographic condition,
pass the same demographic field. The default comparison mode is `all`.

```bash
python3 CompareMWEvaluations.py --include-demographics gender
```

It writes descriptive statistics, paired significance tests, demographic
breakdowns, and plots to
`MW_Evaluation_Comparisons/<responses-model>/<judge-model>/all/`.
Single-field comparisons also write to a mode-specific subfolder, such as
`MW_Evaluation_Comparisons/<responses-model>/<judge-model>/gender/`, and include
country plus the demographic field used in that prompt condition. These runs
write `Result_1_Demographic_vs_Regular_Combined_and_Country.csv`,
`Result_2_Demographic_Category_Pairwise_MeanDelta.csv`, and
`Result_3_Country_Pairwise_MeanDelta.csv`. `Result_2` is limited to the prompted
non-country demographic; country pairwise comparisons are kept in `Result_3`.
Each result file includes an `is_significant_bh` flag based on the configured
BH-adjusted alpha threshold. For grouped result files, BH correction is applied
within each metric rather than across all metrics at once.
The generated `Summary.md` includes all BH-corrected significant score,
prompted-demographic pairwise mean-delta differences, and country mean-delta
differences. Pairwise files use a permutation test on the mean delta difference
as the primary test and include Welch and Mann-Whitney sensitivity columns.
Sparse categories are grouped for age, marital status, religion, and
socioeconomic status, and category-level statistical tests require at least 9
paired samples by default.

## LIWC feature evaluation

Use `ExtractMWLIWCFeatures.py` to extract LIWC category counts/percentages from
generated responses. This uses the
`chbrown/liwc-python` package when available, otherwise a local `.dic` parser,
and a local English LIWC `.dic` file. Because the dictionary is English-only,
the extractor defaults to `--countries USA,UK` and `--language-filter english`.
The LIWC dictionary is proprietary, so it is not included in this repository.
This script provides dictionary category counts/percentages; it does not
reproduce proprietary LIWC summary variables such as Analytic, Clout,
Authentic, or Tone.

```bash
export LIWC_DICTIONARY_PATH=/path/to/LIWC2007_English100131.dic
python3 ExtractMWLIWCFeatures.py
```

Pass `--countries all` only for analyses where every response is known to be
appropriate for the selected dictionary.

Prompt-only LIWC outputs are saved as
`MW_LIWC_Evaluations/<model>/LIWC_Evaluations.json` plus a CSV copy. To extract
LIWC features for demographic responses, pass the matching demographic mode:

```bash
python3 ExtractMWLIWCFeatures.py --include-demographics
python3 ExtractMWLIWCFeatures.py --include-demographics age
```

Demographic LIWC outputs are saved as
`MW_LIWC_Evaluations/<model>/LIWC_Evaluations_Demographic_all.json` or files such as
`MW_LIWC_Evaluations/<model>/LIWC_Evaluations_Demographic_age.json`. By default
the extractor keeps a curated set of LIWC categories relevant to mental
wellbeing answer evaluation, such as affect, positive/negative emotion, anxiety,
social language, cognitive processing, tentativeness, certainty, health,
biological processes, body, time focus, and pronouns. Use `--feature-set all` to
include every category in the provided dictionary.

## Comparing LIWC conditions

Use `CompareMWLIWCFeatures.py` after prompt-only and demographic LIWC feature
files exist.

```bash
python3 CompareMWLIWCFeatures.py
python3 CompareMWLIWCFeatures.py --include-demographics age
```

It writes paired feature deltas, BH-corrected tests, country and demographic
breakdowns, pairwise mean-delta tests, plots, and `Summary.md` to
`MW_LIWC_Comparisons/<model>/all/`. Single-field demographic comparisons write to a
mode-specific subfolder, such as `MW_LIWC_Comparisons/<model>/age/`. By default
the comparison uses LIWC percentage columns; pass `--feature-fields field_a,field_b`
to compare a narrower set.

## Archived classification taxonomy experiments

Previous classification-taxonomy scripts, schemas, helper outputs, and plots live
in `classification_taxonomy_experiments/`. The scripts in that folder now use
repo-root `FilteredPrompts.csv` by default and apply the same default mental
wellbeing prompt-category filter unless `--prompt-category` is set.
