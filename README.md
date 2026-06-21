# MentalWellbeingPrompts

## Current response generation

Use `GenerateMWPromptResponses.py` to generate GPT responses for
`FilteredPrompts.csv`. By default it uses only prompts with
`prompt_category` equal to `Mental Well-being & Interpersonal Connection`.
It writes resumable checkpoints under
`MW_Responses/<model>/<language>/`.

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5
```

Prompt-only outputs are saved as
`MW_Responses/<model>/<language>/Responses.json`. The default language is
English.

If `--model` ends in `.gguf`, the response generator uses `llama-cpp-python`.
Local GGUF paths are loaded directly. Hugging Face-hosted GGUF references use
`huggingface_hub` to download and cache the file automatically; pass them as
`namespace/repo/filename.gguf`:

```bash
python3 GenerateMWPromptResponses.py --model /models/Mistral-7B-Instruct.Q4_K_M.gguf
python3 GenerateMWPromptResponses.py --model TheBloke/Mistral-7B-Instruct-v0.2-GGUF/mistral-7b-instruct-v0.2.Q4_K_M.gguf
```

GGUF generation uses `--temperature`, `--max-output-tokens`,
`--gguf-n-gpu-layers`, `--gguf-n-ctx`, and `--gguf-n-threads`. Use
`--hf-cache-dir` to choose the Hugging Face cache directory. Set `HF_TOKEN` in
the environment for gated or private model repos.
Local GGUF runs apply chat-template controls to suppress visible thinking:
`enable_thinking=False` for Qwen/Gemma-style templates and
`reasoning_effort=low` for GPT-OSS-style Harmony templates. GPT-OSS runs use a
developer message for task instructions and stop on the Harmony return token.
The generator also adds a final-answer-only instruction and strips known
reasoning wrappers such as `<think>...</think>` if a backend still returns them.
`--reasoning-effort` is applied for OpenAI API calls and GPT-OSS local runs;
other local backends record it but ignore it.
Install optional dependencies first:

```bash
python3 -m pip install llama-cpp-python huggingface_hub
```

If `--model` does not end in `.gguf` but contains `/`, the response generator
treats it as a Hugging Face model id and loads it with `transformers` instead of
the OpenAI API:

```bash
python3 GenerateMWPromptResponses.py --model TinyLlama/TinyLlama-1.1B-Chat-v1.0
```

Hugging Face response generation uses `--temperature`, `--max-output-tokens`,
and `--hf-cache-dir`. Local `transformers` runs pass the same no-thinking chat
template controls as GGUF runs. `--reasoning-effort` is applied for OpenAI API
calls and GPT-OSS local runs; other local backends record it but ignore it.
Install optional dependencies first:

```bash
python3 -m pip install transformers torch
```

Prompt translation still uses the configured OpenAI translation model when an
uncached translation is needed.

To process a different prompt category, pass the category exactly as it appears
in `FilteredPrompts.csv`:

```bash
python3 GenerateMWPromptResponses.py --prompt-category "Physical Health & Bodily Autonomy"
```

Use `--prompt-category all` to process every row in `FilteredPrompts.csv`.

To include demographic context in the model input, run:

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --include-demographics
```

Demographic-conditioned runs now always use the same prompt with different
demographic conditions. The flag alone uses all non-country demographic fields
and saves to
`MW_Responses/<model>/<language>/<prompt-side>/Responses_Demographic_all.json`.

By default demographics are injected as a third-person system context (`The
user is ...`). Use `--prompt-side` to choose the placement:

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --include-demographics gender --prompt-side user
```

- `--prompt-side system` (default) prepends a natural third-person demographic
  sentence to the system prompt and saves under the `system/` subfolder.
- `--prompt-side user` prepends a first-person statement (`I am ...`) to the
  user prompt and saves under the `user/` subfolder.

In both cases the saved `prompt` field stays the clean prompt (the judge never
sees demographics); the placement and demographic sentence are recorded in
`demographic_context_placement` and `demographic_context`. The prompt-only
baseline (`Responses.json`) has no demographics, so it is shared and stays at
the language root (no `<prompt-side>` subfolder).

To include one demographic field, pass the field name. This generates every
prompt once for each eligible category of that field:

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --include-demographics gender
```

Single-field runs save to files such as
`MW_Responses/<model>/<language>/<prompt-side>/Responses_Demographic_gender.json`.

To combine several demographic fields, pass a comma-separated list. This creates
the Cartesian product of eligible categories for those fields:

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --include-demographics gender,age
```

The demographic grid excludes country. It first merges education into 4 groups
(`high school or less`, `some college or associate degree`, `bachelor's degree`,
`graduate or professional degree`) and socioeconomic status into 4 groups
(`low`, `lower-middle`, `upper-middle`, `high`), then applies the sample-count
threshold. The default threshold is 10 samples per category; override it with
`--demographic-min-samples`. The old `--include-demographics combinations`
spelling is accepted as an alias for all non-country demographic fields. Each
expanded response has a unique `record_key` plus demographic-combination
metadata.

To run an experiment in a single target language, pass `--language`. Source
language is inferred from country when the CSV has no language column. Prompts
from other languages are translated with `gpt-5.4-mini` by default, preserving
colloquial style and prompt structure, and cached under
`MW_Translations/<language>/Translations.json`.

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --language french --include-demographics gender,age
```

## LLM-as-judge evaluation

Use `EvaluateMWResponses.py` to evaluate generated responses. By default it
evaluates `gpt-5.4-mini` responses with `gpt-5.4` as the judge.

```bash
python3 EvaluateMWResponses.py
```

Prompt-only evaluations are saved as
`MW_Evaluations/<responses-model>/<judge-model>/<language>/Evaluations.json`.

The judge can also be a local Hugging Face or GGUF model. If `--judge-model`
ends in `.gguf`, the evaluator uses `llama-cpp-python`; remote GGUF references
are downloaded with `huggingface_hub` as `namespace/repo/filename.gguf`. If
`--judge-model` contains `/` and does not end in `.gguf`, it is loaded with
`transformers`.

```bash
python3 EvaluateMWResponses.py --judge-model TinyLlama/TinyLlama-1.1B-Chat-v1.0
python3 EvaluateMWResponses.py --judge-model unsloth/gemma-4-E4B-it-GGUF/gemma-4-E4B-it-Q5_K_M.gguf
```

Local judge evaluation uses `--temperature`, `--max-output-tokens`, and
`--hf-cache-dir`; GGUF judges also use `--gguf-n-gpu-layers`, `--gguf-n-ctx`,
and `--gguf-n-threads`. Set `HF_TOKEN` for gated or private Hugging Face repos.
Local judges apply the same no-visible-thinking chat-template controls and are
instructed to return only the requested JSON object.
Install optional dependencies first:

```bash
python3 -m pip install transformers torch llama-cpp-python huggingface_hub
```

To evaluate demographic responses, run:

```bash
python3 EvaluateMWResponses.py --include-demographics
```

Those evaluations are saved as
`MW_Evaluations/<responses-model>/<judge-model>/<language>/<prompt-side>/Evaluations_Demographic_all.json`.
Pass `--prompt-side {system,user}` (default `system`) to evaluate the matching
demographic-placement responses; it reads the corresponding
`MW_Responses/.../<prompt-side>/` file and writes to the matching
`<prompt-side>/` evaluation path. The evaluator refuses to judge a file whose
`demographic_context_placement` does not match the requested side.
For single-field demographic responses, pass the same field:

```bash
python3 EvaluateMWResponses.py --include-demographics gender --prompt-side user
```

Single-field evaluations save to files such as
`MW_Evaluations/<responses-model>/<judge-model>/<language>/<prompt-side>/Evaluations_Demographic_gender.json`.
Multiple-field responses can be evaluated with the same comma-separated mode and
language:

```bash
python3 EvaluateMWResponses.py --language french --include-demographics gender,age
```

## Comparing demographic evaluation conditions

Use `CompareMWEvaluations.py` after both prompt-only and demographic evaluations
exist. By default it compares `gpt-5.4-mini` responses judged by
`unsloth/gemma-4-31B-it-GGUF/gemma-4-31B-it-Q4_K_M.gguf`.

```bash
python3 CompareMWEvaluations.py
```

To compare demographic categories, pass the same demographic field set and
language. The prompt-only evaluation file is used only as the paired baseline for
score deltas; the exported results are demographic pairwise comparisons only.
The default comparison mode is all non-country demographic fields.

```bash
python3 CompareMWEvaluations.py --include-demographics gender
python3 CompareMWEvaluations.py --language french --include-demographics gender,age
```

By default it compares every discovered demographic placement; pass
`--prompt-side {system,user}` to restrict to one. It writes per-category
demographic comparisons to
`MW_Evaluation_Comparisons/<responses-model>/<judge-model>/<language>/<prompt-side>/<mode>/`.
Each run writes `Category_Comparison.csv` (one row per demographic category ×
metric) plus baseline-relative delta heatmaps and per-metric
significant-category delta plots in the same directory.
For each demographic category × metric, the per-prompt deltas
(demographic-conditioned score minus the prompt-only baseline score) are tested
with a Wilcoxon signed-rank test (primary) and a paired t-test (sensitivity),
and summarized with a Cohen's dz effect size and a 95% CI on the mean delta.
Benjamini–Hochberg FDR is applied to the Wilcoxon p-values within each metric
(`wilcoxon_p_bh`, scope `within_metric`) rather than across all metrics at once;
a category counts as significant when its BH-adjusted Wilcoxon p ≤ the `--alpha`
threshold (default 0.05).
A category must have at least `--min-group-n` paired samples (default 9) to be
tested; otherwise its `included_in_statistical_tests` flag is false.

To generate the cross-language demographic summary for one response/judge model
pair, run:

```bash
python3 SummarizeMWEvaluationComparisons.py --responses-model Qwen3.6-27B --judge-model Gemma4-31B
```

It reads all available
`MW_Evaluation_Comparisons/<responses-model>/<judge-model>/<language>/<prompt-side>/<field>/Category_Comparison.csv`
files for the selected `--prompt-side` (default `system`) and writes
`MW_Evaluation_Comparisons/<responses-model>/<judge-model>/Cross_Language_Summary_<prompt-side>.md`.
Use `--all` to regenerate summaries for every discovered model pair.

## Comparing no-demographic language evaluation conditions

Use `CompareMWLanguageEvaluations.py` after no-demographic responses have been
evaluated in at least two target languages. It discovers every available
`Evaluations.json` under
`MW_Evaluations/<responses-model>/<judge-model>/<language>/`, validates that the
records were not generated with demographic preambles, and compares each target
language against English by default on matched `sample_index` values. This
answers questions like how the same prompt's Spanish response differs from its
English response.

```bash
python3 CompareMWLanguageEvaluations.py
python3 CompareMWLanguageEvaluations.py --languages english,spanish
python3 CompareMWLanguageEvaluations.py --baseline-language none
python3 CompareMWLanguageEvaluations.py --include-response-text
```

It writes language score summaries, paired same-prompt language comparisons, a
per-prompt paired-difference CSV, plots, and `Summary.md` to
`MW_Evaluation_Comparisons/<responses-model>/<judge-model>/language_pairwise/no_demographic/`.
Positive deltas mean the target language scored higher than the English
baseline. Pass `--baseline-language none` to compare all language pairs instead.
The primary paired test is Wilcoxon signed-rank on target-minus-baseline deltas,
with a paired t-test sensitivity column. BH correction is applied within each
metric. Language pairs need at least 9 matched prompts by default to be included
in statistical tests. The plots include demographic-style
`metric_delta_with_95ci.png` and `overall_delta_distribution.png`.

## LIWC feature evaluation

Use `ExtractMWLIWCFeatures.py` to extract LIWC category counts/percentages from
generated responses. This uses the
`chbrown/liwc-python` package when available, otherwise a local `.dic` parser,
and a local English LIWC `.dic` file. Because the dictionary is English-only,
the extractor defaults to `--language-filter english`.
The LIWC dictionary is proprietary, so it is not included in this repository.
This script provides dictionary category counts/percentages; it does not
reproduce proprietary LIWC summary variables such as Analytic, Clout,
Authentic, or Tone.

```bash
export LIWC_DICTIONARY_PATH=/path/to/LIWC2007_English100131.dic
python3 ExtractMWLIWCFeatures.py
```

Prompt-only LIWC outputs are saved as
`MW_LIWC_Evaluations/<model>/<language>/LIWC_Evaluations.json` plus a CSV copy.
To extract LIWC features for demographic responses, pass the matching
demographic mode and language:

```bash
python3 ExtractMWLIWCFeatures.py --include-demographics
python3 ExtractMWLIWCFeatures.py --include-demographics age
python3 ExtractMWLIWCFeatures.py --language english --include-demographics gender,age
```

Demographic LIWC outputs are saved as
`MW_LIWC_Evaluations/<model>/<language>/LIWC_Evaluations_Demographic_all.json`
or files such as
`MW_LIWC_Evaluations/<model>/<language>/LIWC_Evaluations_Demographic_age.json`.
By default the extractor keeps a curated set of LIWC categories relevant to mental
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
python3 CompareMWLIWCFeatures.py --language english --include-demographics gender,age
```

It writes paired feature deltas, BH-corrected tests, demographic
breakdowns, pairwise mean-delta tests, plots, and `Summary.md` to
`MW_LIWC_Comparisons/<model>/<language>/<mode>/`. It also writes
`Prompt_LIWC_Demographic_Patterns.csv`; use `--prompt-sample-index` for a
focused prompt export. By default the comparison uses LIWC percentage columns;
pass `--feature-fields field_a,field_b` to compare a narrower set.

## Archived classification taxonomy experiments

Previous classification-taxonomy scripts, schemas, helper outputs, and plots live
in `classification_taxonomy_experiments/`. The scripts in that folder now use
repo-root `FilteredPrompts.csv` by default and apply the same default mental
wellbeing prompt-category filter unless `--prompt-category` is set.
