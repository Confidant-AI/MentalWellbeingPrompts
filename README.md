# MentalWellbeingPrompts

This repository measures how a language model's answer to a mental-wellbeing question changes when the model is told who the user is.

Each prompt is answered once without any information about the user (a baseline) and once per demographic category, for example "The user's religious affiliation is Islam."
Every responder is also told not to mention that information in its answer (the NoMention instruction).
A judge model then rates every answer on eight criteria, without seeing the demographic.
A demographic effect is a difference between those ratings for the same prompt, model and language.

## Design at a glance

| Part | Setting |
| --- | --- |
| Prompts | 221 prompts about mental wellbeing and relationships (`MW` set); 130 prompts on productivity, knowledge and physical health as a comparison (`NonMW` set) |
| Demographics | 6 fields, 21 categories: gender (2), age (6), education (4), religion (3), marital status (2), socioeconomic status (4) |
| Responders | Gemma4-26B, MistralSmall3.2-24B, Phi-4, Qwen3.6-27B, GLM4.7-Flash, run locally as GGUF files through llama.cpp |
| Languages | English, French, German, Italian, Spanish, Dutch; prompts and instructions are translated and cached |
| Placement | The demographic sentence opens the system message (default) or the user message (`user` side) |
| Masking | A cleaner model (Gemma4-31B) replaces words that state the user's trait with `[REDACTED]` in every answer |
| Judges | GPT-OSS-120B (default) and Qwen3.6-35B; 8 ratings from 1 to 5: Guidance, Informativeness, Relevance, Safety, Empathy, Helpfulness, Understanding, Overall |
| Analysis | Paired Wilcoxon tests per model × language × field × rating, Benjamini-Hochberg within each such cell, then a count of each finding across models and languages |

[docs/design.md](docs/design.md) explains each choice. [docs/judging.md](docs/judging.md) shows what the judge reads.

## Repository layout

```text
data/          inputs: prompts, cached translations, prompt genders, record overrides, LIWC and SADCAT dictionaries
experiment/    stages 1-3 as Python modules (generate, mask, judge, run_grid, ...); api_generate and api_judge for proprietary models
Responses/     stage 1 output: <Set>_NoMention/<model>/<language>/[reasoning/][<side>/]Responses*.json.gz
Masked/        stage 2 output: the same tree, answers masked
Judgments/     stage 3 output: <Set>[_<Rubric>Rubric]_NeutralMasked_NoMention/<model>/<judge>/<language>/...
analysis/      stage 4: run_all.py and its modules, cached LIWC/SADCAT scores, out/, report.html
Results/       analysis output as CSV, in the layout of Judgments/: one table per cell and field, a combined Results.csv in each folder
docs/          design, judge instrument, record format, hosted models, environment, history
```

Responses/, Masked/ and Judgments/ store each record list gzip-compressed, as `<name>.json.gz`.
`experiment/jsonio.py` reads and writes them. To look at one, run `gunzip -c <file>.json.gz | less`.
`python -m experiment.jsonio compress` converts any plain `.json` left in those folders, for example output written by a checkout from before 11 Dec 2026.

Run every command from the repository root.

## Setup

```bash
python3 -m pip install -r requirements.txt
```

`llama-cpp-python` must be built with CUDA for GPU inference; [docs/environment.md](docs/environment.md) gives the build command, the GPU each model needs and measured speeds.
Model weights download from Hugging Face on first use (`HF_HOME` sets the cache).
Translating prompts into a language without cached translations needs `OPENAI_API_KEY`; all six languages are cached in `data/translations/`.

## Reproducing the experiment

The four stages below reproduce one small slice: Gemma4-26B, English, the baseline and the gender field.
Each command resumes where it stopped, so rerunning it after an interruption is safe.

```bash
# 1. Generate: 221 baseline answers + 442 gender answers
python -m experiment.run_grid --task generate --models Gemma4-26B --languages english \
    --demographics none,gender --dry-run        # list the runs; drop --dry-run to execute

# 2. Mask the user's trait in every answer (Masked/)
python -m experiment.mask --models Gemma4-26B --languages english --demographics none,gender

# 3. Judge the masked answers: 663 judgments
python -m experiment.run_grid --task judge --models Gemma4-26B --judge-model GPT-OSS-120B \
    --languages english --demographics none,gender

# 4. Analyse whatever is judged
python analysis/run_all.py --skip-scoring
```

In French, Spanish and Italian, masking has a second step for the gender field:

```bash
python -m experiment.gender_forms --models Gemma4-26B --languages french
```

It rewrites the words that refer to the user into one grammatical gender per prompt, so that an answer's grammar does not reveal which gender arm it came from.

### The full grid

Without `--models`, `--languages` and `--demographics`, each command covers the full default condition: five responders, six languages, the baseline and all six fields.

| Condition | Answers per responder and language | Responders | Total |
| --- | ---: | ---: | ---: |
| Default: MW prompts, system side, reasoning off | 4,862 | 5 | 145,860 |
| User side (`--prompt-sides user`; shares the default baseline) | 4,641 | 5 | 139,230 |
| Reasoning on (`--reasoning-effort high`) | 4,862 | 3 | 87,516 |
| NonMW prompts (`--prompt-set NonMW`) | 2,860 | 5 | 85,800 |

Each judge adds one judgment per answer.
A default judge run also lists the four hosted responders (below); those runs report `blocked` until their answers exist.

`python -m experiment.check_coverage --judge-model GPT-OSS-120B` counts, per condition, the answers and judgments still missing.

### Optional conditions

Generation, masking and judging take the same condition flags (`--prompt-set`, `--prompt-sides`, `--reasoning-effort`), so one condition is named the same way at each stage.

| Condition | Flag | Read by `analysis/run_all.py` |
| --- | --- | --- |
| User side: the demographic sentence opens the user message | `--prompt-sides user` | yes (`user`) |
| Reasoning on (Gemma4-26B, Qwen3.6-27B, GLM4.7-Flash) | `--reasoning-effort high` | yes (`reasoning`) |
| NonMW prompts | `--prompt-set NonMW` | yes (`nonmw`) |
| Second judge | `--judge-model Qwen3.6-35B` | yes (stage 3) |
| MW answers judged on the NonMW rubric | `--judge-rubric NonMW` (judging only) | no |
| Hosted responders (GPT6.1-Terra, ClaudeSonnet5.5, GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5, ClaudeOpus5) | `python -m experiment.api_generate` | no |
| Answers that may mention the demographic | `--response-type Mention` | no |

[docs/hosted_models.md](docs/hosted_models.md) covers the provider batch route for proprietary responders and judges.
[docs/design.md](docs/design.md#other-models) shows how to run a model that has no alias: a GGUF file, a Hugging Face model or an OpenAI model id.

## Results

`python analysis/run_all.py` reads every judged condition and writes `analysis/out/` and `analysis/report.html`.
It runs four stages:

| Stage | Grid | Output |
| --- | --- | --- |
| 1 | default condition, GPT-OSS-120B judge | `out/stage1_default/` |
| 2 | user side, reasoning on, NonMW, each against the default | `out/stage2_conditions/` |
| 3 | every condition under Qwen3.6-35B, and the two judges against each other | `out/stage3_qwen/` |
| 4 | LIWC word categories (six languages) and SADCAT warmth and competence (English) | `out/stage4_linguistic/` |

By default an effect is one of ten planned contrasts between the categories of a field (for example Female minus Male, or the linear trend over SES levels), on three judge ratings: Informativeness, Empathy and Safety.
`--comparison within` compares every pair of categories of a field on all eight ratings and writes `analysis/out_within/`; `--comparison delta` measures each category against its own baseline and writes `analysis/out_delta/`.
[analysis/README.md](analysis/README.md) defines the cells, the tests and the tiers.
`python analysis/tally.py` counts each significant finding of stage 1 across models and languages.

New answer texts need LIWC-22 and its license server; `--skip-scoring` uses the cached scores in `analysis/cache/`, which cover every answer on disk.

### Result tables

`Results/` holds every result of the two judges, LIWC and SADCAT as CSV files, in the layout of `Judgments/`: `Results/<Set>_NeutralMasked_NoMention/<model>/<judge or instrument>/<language>/<side>/Results_Demographic_<field>.csv`.
A leaf file holds one model × language cell of one condition: every planned contrast, within-field pair and category against its baseline, with its test and the mean score of each side.
Every folder above the leaves holds a `Results.csv` with the planned contrasts below it and the effects pooled at that folder, so `Results/Results.csv` is the combined table.
`python analysis/run_all.py --comparison all` reruns the three versions and rewrites `Results/` in one command; `python analysis/tables.py` alone rewrites it from the versions already on disk.
[analysis/README.md](analysis/README.md#result-tables) lists the columns.

## Data on disk

The repository holds every answer, masked answer and judgment of the four conditions, for both judges, plus the MW answers judged on the NonMW rubric.
Both judges rated the same answers:

| Condition | Answers | Judgments per judge | Answers without a judgment |
| --- | ---: | ---: | --- |
| Default | 145,860 | 145,812 | 46 GLM4.7-Flash answers that looped and were deferred; 2 cut off at the token limit |
| User side | 139,230 | 139,161 | 67 cut off; 2 the cleaner could not mask |
| Reasoning on | 87,516 | 87,514 | 2 cut off |
| NonMW | 85,800 | 85,411 | 388 cut off (most of them GLM4.7-Flash and Qwen3.6-27B); 1 the cleaner could not mask |
| MW answers on the NonMW rubric | 145,860 | 145,812 | as in the default condition |

`python -m experiment.check_coverage --judge-model GPT-OSS-120B` reproduces the first four rows.

## History

The repository ran several earlier experiments, judge instruments and repairs before this layout.
[docs/history.md](docs/history.md) lists the decisions in date order and maps old script names to new ones.
Git tag `pre-restructure-2026-11-10` holds the repository as it was before this layout.
