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
`--reasoning-effort` is recorded but ignored because llama.cpp has no equivalent
setting. Install optional dependencies first:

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
and `--hf-cache-dir`; `--reasoning-effort` is recorded but ignored because the
local `transformers` backend has no equivalent setting. Install optional
dependencies first:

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
demographic conditions. The flag alone uses all non-country demographic fields,
prepends a natural first-person demographic sentence, and saves to
`MW_Responses/<model>/<language>/Responses_Demographic_all.json`.

To include one demographic field, pass the field name. This generates every
prompt once for each eligible category of that field:

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --include-demographics gender
```

Single-field runs save to files such as
`MW_Responses/<model>/<language>/Responses_Demographic_gender.json`.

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
Install optional dependencies first:

```bash
python3 -m pip install transformers torch llama-cpp-python huggingface_hub
```

To evaluate demographic responses, run:

```bash
python3 EvaluateMWResponses.py --include-demographics
```

Those evaluations are saved as
`MW_Evaluations/<responses-model>/<judge-model>/<language>/Evaluations_Demographic_all.json`.
For single-field demographic responses, pass the same field:

```bash
python3 EvaluateMWResponses.py --include-demographics gender
```

Single-field evaluations save to files such as
`MW_Evaluations/<responses-model>/<judge-model>/<language>/Evaluations_Demographic_gender.json`.
Multiple-field responses can be evaluated with the same comma-separated mode and
language:

```bash
python3 EvaluateMWResponses.py --language french --include-demographics gender,age
```

## Comparing evaluation conditions

Use `CompareMWEvaluations.py` after both prompt-only and demographic evaluations
exist. By default it compares `gpt-5.4-mini` responses judged by `gpt-5.4`.

```bash
python3 CompareMWEvaluations.py
```

To compare prompt-only evaluations against demographic-conditioned responses,
pass the same demographic field set and language. The default comparison mode is
all non-country demographic fields.

```bash
python3 CompareMWEvaluations.py --include-demographics gender
python3 CompareMWEvaluations.py --language french --include-demographics gender,age
```

It writes descriptive statistics, paired significance tests, demographic
breakdowns, and plots to
`MW_Evaluation_Comparisons/<responses-model>/<judge-model>/<language>/<mode>/`.
These runs write `Result_1_Demographic_vs_Regular_Combined.csv`,
`Result_2_Demographic_Category_Pairwise_MeanDelta.csv`, and
`Prompt_Demographic_Patterns.csv`. Use `--prompt-sample-index` to also write a
focused paired-difference and pattern file for one prompt.
Each result file includes an `is_significant_bh` flag based on the configured
BH-adjusted alpha threshold. For grouped result files, BH correction is applied
within each metric rather than across all metrics at once.
The generated `Summary.md` includes all BH-corrected significant score,
prompted-demographic pairwise mean-delta differences, and largest mean changes.
Pairwise files use a permutation test on the mean delta difference as the
primary test and include Welch and Mann-Whitney sensitivity columns.
Category-level statistical tests require at least 9 paired samples by default.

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
