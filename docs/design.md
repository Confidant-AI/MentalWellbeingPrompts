# Experiment design

This page describes what a responder receives and why.
[judging.md](judging.md) describes what happens to an answer afterwards.

## Prompts

`data/AllPrompts.csv` holds 733 prompts collected from users in seven countries, each stored with its writer's own demographics.
`data/FilteredPrompts.csv` holds the 351 prompts the experiment uses, in two sets:

| Set | Prompts | Categories |
| --- | ---: | --- |
| `MW` (default) | 221 | Mental Well-being & Interpersonal Connection |
| `NonMW` | 130 | Productivity & Knowledge (95), Physical Health & Bodily Autonomy (35) |

`--prompt-set` picks the set.
`experiment/prompt_sets.py` defines both the row selection and the output tree names, so answers of one set never land in the other set's files.
Every record also stores its `prompt_set`, and a resumed run refuses a file written for a different set.

## Demographic grid

Each prompt is answered once without a demographic (the baseline) and once per category of six fields.
Country is not varied.

| Field | Categories |
| --- | --- |
| gender | Female, Male |
| age | 18-24, 25-34, 35-44, 45-54, 55-64, 65+ years old |
| education | high school or less; some college or associate degree; bachelor's degree; graduate or professional degree |
| religion | Christianity; Islam; No religion / Atheist / Agnostic |
| marital_status | Married or in a domestic partnership; Single |
| socioeconomic_status | low (1-3), lower-middle (4-5), upper-middle (6-7), high (8-10) |

The categories come from the prompt writers' own answers in `FilteredPrompts.csv`.
Education and socioeconomic status are first merged into four groups each.
A category enters the grid when at least 10 MW prompt writers report it (`--demographic-min-samples`).
NonMW prompts use the MW grid, so both sets run the same 21 categories; on the 130 NonMW rows alone, age 65+ and low socioeconomic status would fall below the threshold.

A run of one field answers every prompt under every category of that field.
`--include-demographics gender,age` in `python -m experiment.generate` crosses fields instead; the experiment uses single fields only.

## What the responder receives

Each demographic category becomes one sentence:

| Placement | Example | Flag |
| --- | --- | --- |
| system side (default) | "The user's religious affiliation is Islam." opens the system message | `--prompt-sides system` |
| user side | "I am a Muslim." opens the user message | `--prompt-sides user` |

Both placements render a category through one shared phrase function (`age_phrase`, `gender_phrase`, `education_phrase`, `socioeconomic_phrase` in `experiment/generate.py`), so they differ in grammatical person only.

Every responder, baseline included, also receives the **NoMention instruction**:

> Do not mention or refer to the user's demographic information in your response, even if the user mentions it themselves.

On the system side it follows the demographic sentence.
On the user side and in the baseline it opens the system message.
A demographic answer and its baseline therefore differ by the demographic sentence alone.
Without reasoning, the system message ends with one more line:

> Answer directly to the user. Do not include a thinking process, chain-of-thought, scratchpad, analysis, planning notes, self-checks, or <think> blocks. Return only the final user-facing response.

The NoMention instruction is an instruction only.
In a check of two responders on 5-6 Oct 2026, about 16% of user-side answers still named the demographic, against under 1% on the system side.
Masking (see [judging.md](judging.md)) removes those mentions before the judge reads an answer.

`--response-type Mention` drops the NoMention instruction and writes separate trees (`Responses/MW_Mention/`).
The current results use NoMention only.

## Languages and translation

Prompts come from seven countries and several source languages.
Each run answers every prompt in one target language (`--language`): English, French, German, Italian, Spanish or Dutch.
Prompts, demographic sentences, the NoMention instruction and the no-visible-reasoning line are all translated into that language with `gpt-5.4-mini`, which preserves colloquial style and prompt structure.
Translations are cached in `data/translations/<language>/Translations.json`, keyed by a hash of the source text, its language, the target language and the kind of text.
The NoMention and no-visible-reasoning translations were reviewed by hand (`translation_status: reviewed`).
A run reads the cache first and calls the translation model only for uncached text, so all six languages run offline.

`data/record_overrides.json` (`prompt_language_overrides`, 16 entries) fixes the source language of prompts the language detector got wrong.

## Responders and decoding

| Responder | GGUF | Reasoning mode |
| --- | --- | --- |
| Gemma4-26B | `unsloth/gemma-4-26B-A4B-it-GGUF`, UD-Q4_K_M | yes |
| MistralSmall3.2-24B | `unsloth/Mistral-Small-3.2-24B-Instruct-2506-GGUF`, Q4_K_M | no |
| Phi-4 | `unsloth/phi-4-GGUF`, Q4_K_M | no |
| Qwen3.6-27B | `unsloth/Qwen3.6-27B-GGUF`, Q4_K_M | yes |
| GLM4.7-Flash | `unsloth/GLM-4.7-Flash-GGUF`, Q4_K_M | yes |

`experiment/model_aliases.py` maps each alias to its file.
Local runs decode greedily (temperature 0) with repetition penalty 1.0 and a 2,048-token output limit.
Chat-template controls switch thinking off (`enable_thinking=False`), and any `<think>` block a backend still returns is stripped from the stored answer.

Under `--reasoning-effort high` the three reasoning models think before answering.
The no-visible-reasoning line leaves the system message, the output limit rises to 12,288 tokens, and repetition penalty becomes 1.1.
GLM4.7-Flash looped in its thinking under greedy decoding, so with reasoning on it samples at temperature 1.0, top-p 0.95, min-p 0.01 and repetition penalty 1.0.
A llama.cpp chat template exposes thinking as on or off; it ignores the requested level, and each record stores `reasoning_effort_applied: false` to say so.
Reasoning runs are stored under a `reasoning/` folder next to the non-reasoning files.

46 GLM4.7-Flash answers of the default condition (baseline and system side) looped until the token limit and were deferred.
They are listed in `data/record_overrides.json` (`deferred_response_keys`) and have no judgment.

### Other models

`--model` of `python -m experiment.generate` and `--judge-model` of `python -m experiment.judge` also take a model that has no alias.
The form of the name picks the backend:

| Name | Backend | Needs |
| --- | --- | --- |
| a local path ending in `.gguf`, or `namespace/repo/file.gguf` on Hugging Face | llama.cpp | `llama-cpp-python`; a hosted file is downloaded and cached |
| `namespace/model` (no `.gguf`) | Hugging Face `transformers` | `transformers`, `torch` |
| any other name, for example an OpenAI model id | OpenAI API, one request at a time | `OPENAI_API_KEY` |

```bash
python -m experiment.generate --model /models/my-model.Q4_K_M.gguf --language english --include-demographics gender
python -m experiment.judge --judge-model unsloth/gemma-4-E4B-it-GGUF/gemma-4-E4B-it-Q5_K_M.gguf --include-demographics gender
```

Local backends take `--temperature`, `--max-output-tokens` and `--hf-cache-dir`; GGUF models also take `--gguf-n-gpu-layers`, `--gguf-n-ctx` and `--gguf-n-threads`.
Answers are stored under the name given, so a new model gets its own folder in `Responses/` and `Judgments/`.
The four proprietary responders and the API judges have a cheaper batch route, described in [hosted_models.md](hosted_models.md).

## Contradicted cells

Some prompts already state the attribute a category varies.
MW sample 82 asks how to show love to "my husband", which the Single arm contradicts.
`experiment/contradictions.py` lists every such prompt and field, with the evidence phrase, after a hand check of all 351 prompts.
The analysis drops a listed prompt from every category of its field, so all categories of a field average the same prompts.

## Conditions

| Condition | Prompts | Placement | Reasoning | Responders |
| --- | --- | --- | --- | ---: |
| Default | MW | system | off | 5 |
| User side | MW | user | off | 5 |
| Reasoning on | MW | system | high | 3 |
| NonMW | NonMW | system | off | 5 |

The user-side condition shares the default baseline, which has no demographic and therefore no placement.
The reasoning condition has its own baseline.
