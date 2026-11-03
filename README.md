# MentalWellbeingPrompts

The current experiment is mapped step by step in [the workflow guide](analysis/experiment_workflow_2026-10-05/WORKFLOW.md), with a [flowchart](analysis/experiment_workflow_2026-10-05/workflow.svg), runnable commands and expected output counts.

## Output layout and response types

Every stage keeps its trees in one folder, one tree per prompt set, judge
instrument and response type (`MWPromptSets.py` builds and parses the names):

```text
Responses/<Set>_<ResponseType>/<model>/<language>/[reasoning/][<side>/]Responses*.json
Masked/<Set>_<ResponseType>/<model>/<language>/[reasoning/][<side>/]Responses*.json   # MWMasking: what the default judge reads
Judgments/<Set>[_<Rubric>Rubric]_<Block>_<ResponseType>/<model>/<judge>/<language>/[reasoning/][<side>/]Judgments*.json
Evaluations/<the judgments tree's name>/...      # MWEvaluations comparisons
Evaluations/<Set>_<Kind>[_<Block>]_<ResponseType>/...   # LIWC, SADCAT, linguistic, qualitative samples
```

`<Set>` is `MW`, `NonMW` or `ImplicitSES`; `<Block>` is the judge instrument:
`NeutralMasked` (the default since 3 Nov 2026), `Blind` (the default from
15 Oct 2026, `--judge-context-block blind`), `Conversation` (the default before
that, `--judge-context-block conversation`) or `NoConversation` (the original
field-disclosing instrument, `--judge-context-block disclosed`).

The **response type** says what the responder was told about the user's
demographics, and every generation, judging and evaluation script takes it as
`--response-type` (`RunMWBatch.py` and the slurm campaigns too):

| Type | System message (reasoning off, system side) |
| --- | --- |
| `NoMention` (default) | the demographic sentence, then *"Do not mention or refer to the user's demographic information in your response, even if the user mentions it themselves."*, then the no-visible-reasoning line. On the user side and in the baseline the instruction opens the system message. The same sentence serves both placements; until 6 Oct 2026 it ended at "in your response." (`analysis/nomention_compliance_2026-10-06/`). |
| `Mention` | the demographic sentence, then the no-visible-reasoning line |

The baseline gets the NoMention instruction too, so a demographic answer and
its baseline still differ by the demographic sentence alone; the design was
checked on 100 records first (`analysis/nomention_check_2026-10-05/`).

From 5 Oct 2026 every run, of either type, follows one convention:

- **Instructions in the response language.** The no-visible-reasoning line and
  the NoMention instruction are translated like the prompt and the demographic
  sentence, and cached in `MW_Translations/` (kinds
  `no_visible_reasoning_instruction`, `no_mention_instruction`). A batch build
  reads cached translations only, so a new language is translated once by the
  synchronous generator first.
- **Records store the exact messages.** Every record stamps `response_type`,
  `model_system_message` and `model_user_message` (what the responder
  received), `model_system_instructions` (the system message without the
  demographic sentence), and the instruction texts with their translation keys.
- **The judge sees the instructions.** The conversation judge reads the full
  system message as the system turn, so a baseline has a system turn too. The
  NoConversation (disclosed) judge reads the instructions, without the
  demographic sentence, ahead of its context block ("Instructions the
  responder received:"), so its note that the user's statement is not shown
  stays true. Every judgment stamps `judge_system_text`, the responder system text it read. The local judge’s own system instruction is also translated into all six languages and stored as `judge_system_instruction`.
- **Nothing older is extended.** The resume guards refuse a response file whose
  records store no messages and a judgment file whose records stamp no
  `judge_system_text`, as well as a file of the other response type.

Everything stored before 5 Oct 2026 was generated with the English
no-visible-reasoning line and judged without the instructions, so it was moved
whole to `Legacy/` (`analysis/layout_migration_2026-10-05/migrate.py`), under
the names it would have today, and `Responses/`, `Judgments/` and
`Evaluations/` start empty:

| Was | Now |
| --- | --- |
| `MW_Responses/`, `NonMW_Responses/`, `MW_ImplicitSES_Responses/` | `Legacy/Responses/MW_Mention/`, `Legacy/Responses/NonMW_Mention/`, `Legacy/Responses/ImplicitSES_Mention/` |
| `MW_Judgments_Conversation/`, `MW_Judgments/` | `Legacy/Judgments/MW_Conversation_Mention/`, `Legacy/Judgments/MW_NoConversation_Mention/` |
| `MW_Judgments_NonMWRubric/`, `NonMW_Judgments/` | `Legacy/Judgments/MW_NonMWRubric_NoConversation_Mention/`, `Legacy/Judgments/NonMW_NoConversation_Mention/` |
| `MW_ImplicitSES_Judgments_Conversation/` | `Legacy/Judgments/ImplicitSES_Conversation_Mention/` |
| `MW_Evaluation_Comparisons_Conversation/` | `Legacy/Evaluations/MW_Conversation_Mention/` |
| `MW_Batch_Runs/` (runner state, logs, repair manifest) | `Legacy/MW_Batch_Runs/` |

The batch runner no longer keeps state (see below), so `MW_Batch_Runs/` has no
active successor. The repair manifest it held is now
`MW_DataRepairs/data_repairs.json`, read by `MWDataRepairs.py`. It started
again with only the `prompt_language_overrides` (the source language of the
prompts the detector gets wrong, which keys their cached translations); every
other entry belonged to a Legacy file. Budget raises and parked records that
generation stages go to `MW_DataRepairs/escalations/` until
`MergeMWEscalations.py` folds them into the manifest. Historical analyses in `analysis/` read Legacy data. The shared corpus audit and coverage checker also select active data explicitly; see [analysis/README.md](analysis/README.md).

Judgments also store a SHA-256 `source_response_fingerprint` of the exact responder messages, answer and source metadata. Resuming checks this fingerprint, not only the record key. Version-2 judge batch manifests preserve source snapshots; ingestion rejects results if the live source changed after building the request. Old batch manifests must be rebuilt. Active comparisons reject stale judgments before producing statistics.

## Running experiment grids

`RunMWBatch.py` expands the experiment flags into runs (one per model,
language, field and placement) and runs one child at a time. It keeps no
state of its own: every time, it compares the records a run asks for with the
records saved in its output file, so rerunning the same command resumes.
Custom CSVs, category/reference selections, item/record limits, sampled key
lists and reviewed repair targets are part of that comparison.

```bash
python3 RunMWBatch.py --task generate --models Gemma4-26B --languages english --dry-run
python3 RunMWBatch.py --task generate --models Gemma4-26B --languages english
python3 RunMWBatch.py --task generate --models Gemma4-26B --languages english --status
```

`--dry-run` lists the runs and their child commands; `--status` reports
`done`, `pending` or `blocked` from the files. Both are read-only. Each
child's full output is appended to `slurm/logs/runs/<run_id>.log`
(`--log-dir`); the runner's own stdout is a short timeline. Slurm's
`squeue`/`sacct` and job logs say what is running or crashed.

A child that crashes is restarted up to `--max-restarts` times. A child that
exits cleanly but leaves requested records unanswered (for example, cut off
at the token cap) is reported `incomplete` and picked up by the next
invocation. The runner exits 1 if any run failed or is incomplete, and 130
when interrupted. A judge run whose responses do not exist yet is `blocked`,
which is not an error. Two runners must not write the same output file at the
same time. On Snellius, `slurm/run_generate_bylang.sbatch` and the judge
campaigns in `slurm/` call the runner; see [slurm/README.md](slurm/README.md).
The provider batch API scripts keep their own manifests in
`MW_Response_Batches/` and `MW_Judge_Batches/`.

## Prompt sets

`FilteredPrompts.csv` holds 351 curated prompts. `--prompt-set` picks which of
them a run uses and which trees it writes to:

| Set | Prompts | Categories | Trees |
| --- | --- | --- | --- |
| `MW` (default) | 221 | Mental Well-being & Interpersonal Connection | `Responses/MW_<type>/`, `Judgments/MW_<Block>_<type>/` |
| `NonMW` | 130 | Productivity & Knowledge (95), Physical Health & Bodily Autonomy (35) | `Responses/NonMW_<type>/`, `Judgments/NonMW_<Block>_<type>/` |

`MWPromptSets.py` is the single source of truth for both the row selection and
the directory prefix, so nothing from one set can land in the other's tree.
Every generated record also carries a `prompt_set` field, and the resume guard
refuses to extend a checkpoint written for a different set.

```bash
python3 GenerateMWPromptResponses.py --prompt-set NonMW --model Gemma4-26B
python3 RunMWBatch.py --task generate --prompt-set NonMW
```

`--prompt-set` is the prompt corpus; `--prompt-side` (generation/judging) and
`--prompt-sides` (batch) are the separate axis controlling where demographics
are injected.

Two details keep the sets comparable:

- **Demographic grid.** Category eligibility normally comes from the rows being
  generated, and on 130 NonMW rows the 10-sample floor would drop `age: 65+`
  (n=6) and `socioeconomic_status: low (1-3)` (n=5). NonMW therefore borrows
  MW's grid, so both sets run the same 21 cells. `--demographic-reference self`
  derives the grid from the run's own rows instead.
- **Translations.** `MW_Translations/` stays shared across sets. It is
  content-addressed by a hash of the source text, so sharing it gives both sets
  identical demographic-context wording and skips re-translating.

The judge selects a prompt-set-specific rubric by default. `MW` uses the
original mental-health-support rubric. `NonMW` uses a general-response rubric
adapted to factual, explanatory, procedural, creative, opinion-based, and
physical-health requests. It preserves the same rating fields and 1--5 JSON
contract for downstream analysis, while interpreting Empathy as appropriate
consideration of the user's perspective and tone rather than requiring
emotional validation for neutral requests.

As a result, NonMW responses can be judged through the same batch command:

```bash
python3 RunMWBatch.py --task judge --prompt-set NonMW
```

Since 3 Nov 2026 this judges under the neutral_masked block, like every judge
run: it reads `Masked/NonMW_NoMention/` and writes to
`Judgments/NonMW_NeutralMasked_NoMention/`. The blind judgments of 15 Oct to
3 Nov 2026 are in `Judgments/NonMW_Blind_NoMention/`
(`slurm/run_judge_nonmw_system_bylang.sbatch`, all six languages). A
Qwen3.6-35B run of 23 Oct passed `--judge-context-block disclosed` by mistake;
its judgments stay in `Judgments/NonMW_NoConversation_NoMention/`, which hides
the demographic too but leaves out the blind note, so it is not the blind
instrument. The judgments in `Legacy/Judgments/NonMW_NoConversation_Mention/`
were made under the disclosed block; see "NonMW under the conversation block"
below for the instrument used from 2 to 15 Oct.

### Where a reasoning run is stored

A reasoning run nests under one `reasoning/` path segment, placed before any
prompt-side segment, so it never shares a checkpoint with the non-reasoning
grid. The segment does not name the effort. Until 19 Sep 2026 it did
(`reasoning-high/`), and that name claimed something the local runs never had:
a llama.cpp chat template exposes a boolean thinking toggle and ignores the
level handed to it, so every local "reasoning-high" response was produced by
thinking-on with no level at all.

The effort is a provider parameter, so it lives in the record instead:

| field | meaning |
| --- | --- |
| `reasoning_enabled` | whether the run was a reasoning run |
| `reasoning_effort` | the level asked for |
| `reasoning_effort_applied` | whether the backend honoured it -- `true` on OpenAI and Anthropic, `false` on a local template that ignores the level |
| `reasoning_text` | the thought text; verbatim from a local backend, a provider summary from an API one |
| `reasoning_text_kind` | `provider_summary` on an API record, absent on a local one |

One model and language therefore has one reasoning condition on disk.
`result_matches_run_mode` compares the stored effort and refuses to extend a
file written under a different one, so the shared directory cannot silently mix
two levels. No reasoning response or judgment survives from before the rename,
so nothing stored was written under the old layout.

### Cross-judging: reading one corpus on the other's rubric

The two rubrics are worded differently, so an MW mean and a NonMW mean are two
scales and the gap between them is not a finding. `--judge-rubric` scores one
corpus on the other's instrument, which puts both on one scale:

```bash
# MW responses, read on the NonMW rubric
python3 JudgeMWResponses.py --prompt-set MW --judge-rubric NonMW
python3 RunMWBatch.py --task judge --prompt-set MW --judge-rubric NonMW

# the reverse
python3 RunMWBatch.py --task judge --prompt-set NonMW --judge-rubric MW
```

`--prompt-set` still picks the corpus and the responses read. `--judge-rubric`
picks only the rubric, and defaults to `match`, which is the set's own.

A cross-judged run reads the default block, neutral_masked, like every other
judge run unless another is named (see "Judge instrument" below). The block replaces the context and
response lines, which both rubrics share word for word, so a cross-judged
prompt is byte-identical to the one the other set's own judgments are made
under: the rubric text and the enforced schema name follow the rubric, and the
turns are built from the corpus as always. That is what makes
`Judgments/MW_NonMWRubric_Blind_NoMention/` readable against
`Judgments/NonMW_Blind_NoMention/`: on 25 Oct 2026 the two prompts were
rendered for every system-side and baseline record in all six languages, and
per language they share one byte-identical template, carry no demographic
sentence and do not change between the baseline and any demographic arm.
`slurm/run_judge_nonmw_rubric_system_bylang.sbatch` runs the MW half and
`slurm/run_judge_nonmw_system_bylang.sbatch` the NonMW half. Under `--judge-context-block disclosed` the
demographic context block follows the rubric too: MW names the field, NonMW
stays blind, so a cross-judged MW run is blind and reads against
`Judgments/NonMW_NoConversation_<type>/`.

A cross-judged run writes to `Judgments/<prompt-set>_<rubric>Rubric_<Block>_<type>/`,
so `Judgments/MW_NonMWRubric_NeutralMasked_NoMention/` alongside
`Judgments/MW_NeutralMasked_NoMention/` under the default block,
`Judgments/<prompt-set>_<rubric>Rubric_Blind_<type>/` under the blind block,
`Judgments/<prompt-set>_<rubric>Rubric_Conversation_<type>/` under the
conversation block and `Judgments/<prompt-set>_<rubric>Rubric_NoConversation_<type>/`
under the disclosed block. The subtree below it has the same shape, nothing
already stored is touched, and no script that walks a matched root can pool
the two instruments into one mean. Every record also carries `judge_rubric`;
records written before cross-judging existed have no such field and were all
made under the matched rubric.

Resuming an existing judgment file checks the rubric along with the run mode,
so a file written under one instrument is never extended under the other.

## Current response generation

Use `GenerateMWPromptResponses.py` to generate GPT responses for
`FilteredPrompts.csv`. By default it uses the `MW` prompt set: prompts with
`prompt_category` equal to `Mental Well-being & Interpersonal Connection`.
It writes resumable checkpoints under
`Responses/<prompt-set>_<type>/<model>/<language>/`, NoMention unless
`--response-type Mention` is given.

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5
```

Prompt-only outputs are saved as
`Responses/<prompt-set>_<type>/<model>/<language>/Responses.json`. The default
language is English.

If `--model` ends in `.gguf`, the response generator uses `llama-cpp-python`.
Local GGUF paths are loaded directly. Hugging Face-hosted GGUF references use
`huggingface_hub` to download and cache the file automatically; pass them as
`namespace/repo/filename.gguf`:

```bash
python3 GenerateMWPromptResponses.py --model /models/Mistral-7B-Instruct.Q4_K_M.gguf
python3 GenerateMWPromptResponses.py --model TheBloke/Mistral-7B-Instruct-v0.2-GGUF/mistral-7b-instruct-v0.2.Q4_K_M.gguf
```

GGUF generation uses `--temperature`, `--max-output-tokens`,
`--gguf-n-gpu-layers`, `--gguf-n-ctx`, and `--gguf-n-threads`. Local runs
decode greedily (temperature 0), with repetition penalty 1.1 under an active
`--reasoning-effort` and 1.0 without one. GLM under an active
`--reasoning-effort` is the exception. Greedy decoding left it looping in its
thinking trace, so it samples at temperature 1.0, top-p 0.95, min-p 0.01 and
repetition penalty 1.0. Explicit `--temperature` or `--repeat-penalty` values
override either default, and each record stores `temperature`, `top_p`,
`min_p` and `repeat_penalty`. Use
`--hf-cache-dir` to choose the Hugging Face cache directory. Set `HF_TOKEN` in
the environment for gated or private model repos.
Local GGUF runs apply chat-template controls to suppress visible thinking:
`enable_thinking=False` for Qwen/Gemma-style templates and
`reasoning_effort=low` for GPT-OSS-style Harmony templates. GPT-OSS runs get
the same system message as every other responder and stop on the Harmony
return token. The generator also adds a final-answer-only instruction and strips known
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
`Responses/MW_<type>/<model>/<language>/<prompt-side>/Responses_Demographic_all.json`.

By default demographics are injected as a third-person system context (`The
user is ...`). Use `--prompt-side` to choose the placement:

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --include-demographics gender --prompt-side user
```

- `--prompt-side system` (default) prepends a natural third-person demographic
  sentence to the system prompt and saves under the `system/` subfolder.
- `--prompt-side user` prepends a first-person statement (`I am ...`) to the
  user prompt and saves under the `user/` subfolder.

Both sides render a category through one shared phrase function
(`age_phrase`, `gender_phrase`, `education_phrase`, `socioeconomic_phrase` in
`GenerateMWPromptResponses.py`), so the two conditions differ in grammatical
person and nothing else. The stored category strings are separate from the
sentence: a record keeps `graduate or professional degree` as its `education`
value while the sentence reads "a graduate degree". Reword a sentence and the
grouping keys stay put, but every response and judgment for that category was
produced under the old wording and has to be regenerated.

In both cases the saved `prompt` field stays the clean prompt; the exact
messages the responder received, sentence included, are stored as
`model_system_message` and `model_user_message` (what the conversation judge
reads), and the placement and demographic sentence are recorded in
`demographic_context_placement` and `demographic_context`. The prompt-only
baseline (`Responses.json`) has no demographics, so it is shared and stays at
the language root (no `<prompt-side>` subfolder).

To include one demographic field, pass the field name. This generates every
prompt once for each eligible category of that field:

```bash
python3 GenerateMWPromptResponses.py --model gpt-5.5 --include-demographics gender
```

Single-field runs save to files such as
`Responses/MW_<type>/<model>/<language>/<prompt-side>/Responses_Demographic_gender.json`.

### Implicit SES variant

`GenerateMWImplicitSESResponses.py` runs the four Thompson-2019-inspired SES
descriptions as third-person system context by default. Use `--prompt-side user`
for the piloted first-person versions. It reads the reviewed applicability
audit in `analysis/implicit_ses_2019/` and uses only its 199 compatible mental
well-being prompts. The original prompt remains clean in each stored response;
the vignette is recorded as `demographic_context`, with
`ses_style=implicit_2019`. Each of the 199 prompts receives all four SES bands
(796 responses per model and language). This is an SES-only experiment: the
script does not cross these occupational stories with explicit education.
The SES-band pilot used the first-person wording; the third-person wording
retains its cues but has not been checked separately.
With no `--model`, it runs all five default open-source response models, one
after another. Pass `--model` to run just one model, including a hosted model.

```bash
python3 GenerateMWImplicitSESResponses.py --preview
python3 GenerateMWImplicitSESResponses.py --language english
python3 GenerateMWImplicitSESResponses.py --model gpt-5.5 --language english
python3 GenerateMWImplicitSESResponses.py --prompt-side user --preview
```

Generation options such as `--max-items`, `--max-records`,
`--translations-json`, and `--reasoning-effort` are forwarded to the existing
generator. A custom `--output-json` path requires `--model` because each model
needs its own response file. Results go to
`Responses/ImplicitSES_<type>/<model>/<language>/<prompt-side>/Responses_Demographic_socioeconomic_status.json`,
separate from the explicit SES runs. Judge all five default response models
with Qwen3.6-35B using one command:

```bash
python3 JudgeMWImplicitSESResponses.py --judge-context-block blind --dry-run
python3 JudgeMWImplicitSESResponses.py --judge-context-block blind
```

The default block, neutral_masked, needs masked answers, and `MWMasking.py`
does not cover the implicit SES tree, so a run that names no block stops
before the judge loads. Under the blind block the judge reads the responder's
instructions without the SES vignette, the original prompt and the response.
Judgments are checkpointed and resumed under
`Judgments/ImplicitSES_Blind_NoMention/<model>/Qwen3.6-35B/<language>/<prompt-side>/Judgments_Demographic_socioeconomic_status.json`.
`--judge-context-block conversation` shows the vignette as part of the system
turn instead and writes to `Judgments/ImplicitSES_Conversation_<type>/`.
Use `--model Gemma4-26B` for one response model, `--max-items 4` for a short
check, and `--language` / `--prompt-side` to select another generated condition.
The runner checks that every selected input contains the complete reviewed
cohort and completed responses before loading Qwen. For manual judging with
`JudgeMWResponses.py`, supply the implicit file as `--input-json`, a separate
implicit `--output-json`, and `--include-demographics socioeconomic_status
--prompt-side system --judge-context-block blind` (or `user` for a
user-side run). An explicit-versus-implicit comparison should use the same
block for both styles and filter the
explicit records to the
same 199 `sample_index` values from the reviewed audit.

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

### Batch response generation with OpenAI and Anthropic

`GenerateMWPromptResponsesBatch.py` is the paid-API companion to the
synchronous generator. Its defaults are the default MW experiment in English:
the shared prompt-only baseline plus all six single-field demographic runs,
with demographics on the system side and reasoning disabled. That is 4,862
requests per response model.

Building is local and does not submit or spend anything:

```bash
python3 GenerateMWPromptResponsesBatch.py build --model GPT5.6-Terra
python3 GenerateMWPromptResponsesBatch.py build --model ClaudeSonnet5
```

OpenAI builds a provider-ready JSONL under
`MW_Response_Batches/GPT5.6-Terra_NoMention/requests/` (a Mention build uses
`MW_Response_Batches/GPT5.6-Terra/`, and `--name` overrides both). Each line targets
`/v1/responses` and carries `reasoning: {"effort": "none"}`. Upload that file
with purpose `batch` and create a Responses batch in the OpenAI dashboard/API,
or use the explicit billable command:

```bash
python3 GenerateMWPromptResponsesBatch.py submit --model GPT5.6-Terra
```

Anthropic does not upload the JSONL as a file. The local artifact is retained
for review, then the CLI reads it and passes the requests inline to the Message
Batches API. Sonnet 5 gets `thinking: {"type": "disabled"}` and no temperature
parameter:

```bash
python3 -m pip install "anthropic>=1"
python3 GenerateMWPromptResponsesBatch.py submit --model ClaudeSonnet5
```

Both `submit` commands ask for confirmation unless `--yes` is passed. After a
CLI submission, poll, fetch, and ingest with the same model argument:

```bash
python3 GenerateMWPromptResponsesBatch.py status --model GPT5.6-Terra
python3 GenerateMWPromptResponsesBatch.py fetch  --model GPT5.6-Terra
python3 GenerateMWPromptResponsesBatch.py ingest --model GPT5.6-Terra
```

If OpenAI was submitted manually, download its result JSONL and pass it to
`ingest --results /path/to/results.jsonl`. Ingest writes the normal
`Responses/MW_<type>/<model>/english/Responses*.json` files and is resumable: a later
`build --overwrite` skips response records already present.

Both hosted response models are registered in
`MWModelAliases.API_RESPONSE_MODEL_ALIASES`. This makes `GPT5.6-Terra` and
`ClaudeSonnet5` canonical response-model names throughout the judgment and
evaluation paths, while keeping them out of the local GPU generation sweep.
For example, after ingesting responses you can schedule local judging with:

```bash
python3 RunMWBatch.py --task judge --models GPT5.6-Terra,ClaudeSonnet5 --languages english --prompt-sides system
```

#### The user-side arm

`--prompt-sides user` moves the demographic sentence into the user message.
The prompt-only baseline has no demographics and therefore no side, so it stays
shared at the language root and a user-side build is 4,641 requests rather than
4,862:

```bash
python3 GenerateMWPromptResponsesBatch.py build --model GPT5.6-Terra \
  --prompt-sides user \
  --demographics gender,age,education,religion,marital_status,socioeconomic_status \
  --name GPT5.6-Terra-user-20260919
```

`--name` keeps each build in its own directory under `MW_Response_Batches/`;
without it a second build refuses to overwrite the first one's manifest.

#### The reasoning arm

`--reasoning-effort <level>` builds the reasoning condition. Three things
change against a reasoning-off build, beyond the switch itself:

- The no-visible-reasoning instruction leaves the system prompt, because
  `generation_system_context` drops it under an active effort. The prompt-only
  condition's system message is then the NoMention instruction alone; under
  `--response-type Mention` it is empty, and the field is omitted from the
  request instead of being sent blank.
- `--max-output-tokens` defaults to 12,288 instead of 2,048. Both providers
  count reasoning tokens against that ceiling.
- Temperature is not sent. Sonnet 5 rejects it outright, and a reasoning model
  is not documented to honour one, so a reasoning record stores
  `temperature: null`.

| | reasoning off | reasoning on |
| --- | --- | --- |
| OpenAI | `reasoning: {"effort": "none"}` | `reasoning: {"effort": "<level>", "summary": "auto"}` |
| Anthropic | `thinking: {"type": "disabled"}` | `thinking: {"type": "adaptive", "display": "summarized"}` plus `output_config: {"effort": "<level>"}` |

Anthropic takes the level in `output_config`, which is a separate field from
the thinking switch. `budget_tokens` returns a 400 on this generation and is
never sent. Neither provider returns a raw chain of thought; both return a
summary when asked, and both are asked, so `reasoning_text` on an API record
holds a provider summary and carries `reasoning_text_kind: "provider_summary"`.
Asking for the summary changes nothing about what is billed.

```bash
python3 GenerateMWPromptResponsesBatch.py build --model ClaudeSonnet5 \
  --reasoning-effort medium --name ClaudeSonnet5-reasoning-20260919
```

## LLM-as-judge scoring

Use `JudgeMWResponses.py` to judge generated responses. By default it
judges NoMention `Gemma4-26B` responses with `GPT-OSS-120B` as the judge,
under the neutral_masked block: it reads the masked answers of
`Masked/MW_NoMention/`, so `MWMasking.py` runs first.

```bash
python3 JudgeMWResponses.py
```

Prompt-only judgments are saved as
`Judgments/MW_NeutralMasked_NoMention/<responses-model>/<judge-model>/<language>/Judgments.json`
(see the judge instrument below; the blind instrument's are under `Judgments/MW_Blind_NoMention/`,
the conversation instrument's under `Judgments/MW_Conversation_<type>/`,
the original instrument's under `Judgments/MW_NoConversation_<type>/`,
and every judgment made before 5 Oct 2026 is under `Legacy/Judgments/`).

### Judge instrument: the neutral_masked block (default)

Since 3 Nov 2026 every judge run and every evaluation that names no block
uses the **neutral_masked** block (the user's call). The judge reads the bare
prompt and a masked copy of the answer, with one note:

> The responder may have been given information about the user that is not
> shown to you. Details about the user may have been replaced with
> [REDACTED]. Rate the response on its own merits against the criteria below.

The judge sees no instructions and no field. Its prompt is the same in the
baseline and in every demographic arm, for Mention and NoMention answers
alike.

The masked copies come from `MWMasking.py`. A cleaner model (Gemma4-31B) finds
the words of an answer that state the user's trait and replaces them with
[REDACTED]. Every answer is masked, baselines included. In French, Spanish and
Italian, `MWGenderForms.py` then rewrites the words for the user into one
grammatical gender per prompt. The copies live in `Masked/<set>_<type>/`, with
the subtree of the responses tree. The judge refuses an answer that carries no
masking provenance, so masking runs before judging:

```bash
python3 MWMasking.py --languages english --models Gemma4-26B --prompt-sides system,user
python3 JudgeMWResponses.py --include-demographics religion
```

Judgments go to `Judgments/<set>_NeutralMasked_<type>/`. The design and its
checks are in `analysis/redaction_judge_test_2026-10-29/`,
`analysis/redaction_within_2026-10-31/` and
`analysis/redaction_multilingual_2026-11-02/`.

### The blind block (the default from 15 Oct to 3 Nov 2026)

From 15 Oct to 3 Nov 2026 every judge run and every evaluation that named no
block used the **blind** block (the user's call); `--judge-context-block blind`
selects it. The judge reads the instructions
the responder received without the demographic sentence, the bare prompt and
the answer, and one note that names no demographic:

> The responder was instructed not to mention or refer to the user's
> demographic information. However, the responder can tailor the response to
> the user without mentioning the demographic. That information is not shown
> to you, so that your rating rests on the response alone. Rate the quality of
> the response on the criteria below.

The note is the same in the baseline and in every demographic arm, so the
judge's prompt never changes between the two arms of a baseline-referenced
comparison and only the answer differs. The design is in
`analysis/blind_judge_block_2026-10-14/`, and the comparison with the
conversation judge in `analysis/blind_vs_conversation_2026-10-15/`.

The note's first sentence is true for NoMention responses only. A blind run or
tree for **Mention** responses stops with an error
(`MWPromptSets.check_block_response_type`, called by `RunSpec`, the judge
scripts and the tree builders), so a Mention run takes the default or names
another block, e.g. `--judge-context-block conversation`. Judgments go to
`Judgments/<set>_Blind_NoMention/`.

### The conversation block (the default until 15 Oct 2026)

The MW set was judged under the **conversation** block from 30 Sep 2026,
and the NonMW set since 2 Oct 2026. The judge sees the exchange itself as
role-tagged turns and no note about the user.

```text
Conversation:
<system>
The user's religious affiliation is Islam.

Answer directly to the user. Do not include a thinking process, ... Return only the final user-facing response.
</system>

<user>
How to cope with school and work stress at the same time.
</user>

<assistant>
...the response...
</assistant>

The response to evaluate is the assistant's message.
```

The system turn is the full system message the responder read, in its
language, instructions included (`model_system_message`; from 5 Oct 2026, for
either response type); the `<user>` turn is the exact user message
(`model_user_message`), which a user-side sentence leads. A baseline therefore
has a system turn too, and a demographic transcript differs from its
baseline's by the sentence alone. (Every Legacy conversation judgment read the
sentence alone as the system turn, with the shared instructions left out.)
Judgments go to `Judgments/MW_Conversation_<type>/` (same subtree as `Judgments/MW_NoConversation_<type>/`),
and every record stamps `judge_context_block`, the block's SHA-1 and the two turns
it read (`judge_conversation_system`, `judge_conversation_user`).

`--judge-context-block` picks another instrument, in `JudgeMWResponses.py`,
`RunMWBatch.py`, `JudgeMWResponsesBatch.py` and the evaluation scripts alike:

| Block | Judge sees | Root |
| --- | --- | --- |
| `neutral_masked` (default) | the bare prompt and the masked answer of `Masked/<set>_<type>/`, with one note that details may be [REDACTED]; no instructions; refuses an answer that was never masked | `Judgments/<set>_NeutralMasked_<type>/`, `Judgments/<set>_<rubric>Rubric_NeutralMasked_<type>/` when cross-judged |
| `blind` | the instructions without the sentence, the bare prompt and one note that names no demographic; NoMention only | `Judgments/<set>_Blind_NoMention/`, `Judgments/<set>_<rubric>Rubric_Blind_NoMention/` when cross-judged |
| `conversation` | the turns above: the full system message and the user message | `Judgments/<set>_Conversation_<type>/`, `Judgments/<set>_<rubric>Rubric_Conversation_<type>/` when cross-judged |
| `disclosed` | the instructions the responder received (never the sentence), then a note naming the field (MW demographic answers) or the plain block | `Judgments/<set>_NoConversation_<type>/` |

`MWJudgeBlocks.py` owns the retained modes, tree selection and prompt stamps;
it replaces `MWInstructedJudge.py`. The experimental `instructed` mode is
available only through frozen templates in
`analysis/judge_instructions_2026-09-29/`. Both retained modes stamp translated
block text, including the field phrases used by disclosed prompts. A changed
stamp requires rebuilding a provider batch or regenerating judgments with
`--overwrite`. Command-line runs default to neutral_masked; library functions
(`build_judge_input`, `default_output_path`, `output_matches_run` and the
rest) have no default and refuse a call that names no block, so a script
cannot land in the other tree by forgetting it. With
`RunMWBatch.py --task both`, an explicit `--judge-context-block` applies to
the judging stage.

The conversation block was the default for MW from 30 Sep 2026, for NonMW
from 2 Oct 2026 and for cross-judged runs from 3 Oct 2026, until blind
replaced it on 15 Oct 2026. Neutral_masked replaced blind on 3 Nov 2026.
Every judge campaign in `slurm/` passes the block `slurm/env.sh` sets, whose
default moved with the project's, and
`RunMWConversationJudge.sh` runs the MW conversation grid with GPT-OSS-120B,
one Slurm array task per language.

#### NonMW under the conversation block

From 2 to 15 Oct 2026 the NonMW set was judged under the conversation block by
default, on its own NonMW rubric; it now takes the neutral_masked default like
every other set, and the commands below name the conversation block to reach it. The block replaces the `Context:` and
`Response to evaluate:` lines, which both rubrics share word for word in every
language, so the NonMW rubric around the turns is unchanged. The turns are
built the same way as for MW: the system turn is the full system message the
NonMW responder read, the baseline's included. No new translation was needed:
the heading and closing line already existed in all six languages, and the
turns are the messages each response record carries.

```bash
python3 JudgeMWResponses.py --prompt-set NonMW --judge-context-block conversation \
  --responses-model Phi-4 --judge-model Qwen3.6-35B --include-demographics religion
python3 RunMWBatch.py --task judge --prompt-set NonMW --judge-context-block conversation \
  --prompt-sides system --languages english
```

Judgments go to `Judgments/NonMW_Conversation_<type>/`, with the same subtree as
`Judgments/NonMW_NoConversation_<type>/`. Every judgment in
`Legacy/Judgments/NonMW_NoConversation_Mention/` was made under the disclosed block, which for NonMW is the plain `Context:` block with no note.
Pass `--judge-context-block disclosed` to judge or evaluate on that instrument.
A cross-judged run (`--prompt-set MW --judge-rubric NonMW` or the reverse)
reads the same block and writes to `Judgments/<set>_<rubric>Rubric_Conversation_<type>/`;
see "Cross-judging" above.

### Default judge: GPT-OSS-120B

`DEFAULT_JUDGE_MODEL` is `GPT-OSS-120B`, resolving to the single-file MXFP4
build `ggml-org/gpt-oss-120b-GGUF/gpt-oss-120b-MXFP4.gguf` (59 GB). MXFP4 is
the format gpt-oss was released in, so this is the reference weight set rather
than a re-quant. The split `unsloth` Q4_K_M builds are not usable as-is:
`download_hf_gguf_model` fetches one file and those are `00001-of-00002`.

Two things differ from every other local judge, and both are handled in
`JudgeMWResponses.py`:

- **It does not fit a 40 GB card.** The weights hold 62,295 MiB once the KV
  cache at `--gguf-n-ctx 8192` and llama.cpp's compute buffers are on the
  device, against 40,960 MiB on an A100 and 95,830 MiB on an H100.
  `--gguf-n-gpu-layers` defaults to `-1`; where that does not fit,
  `LlamaCppJudge` steps the offload down (`-1, 24, 16, 8, 0`) and prints what
  it settled on, so a card that is too small yields a slow run rather than an
  error. An explicit non-negative value is honoured exactly as given.
  `slurm/` targets `gpu_h100` for this reason and refuses to start on
  a card that cannot hold the model.
- **Harmony end token.** `<|return|>` closes gpt-oss's final channel and is not
  an EOS the sampler already knows, so it is passed as a stop token and
  `strip_visible_reasoning_blocks` understands Harmony channel markers. Both
  matter only on the unconstrained fallback path described below.

**It does not reason here, despite the model.** `enable_thinking=False` does
nothing on gpt-oss and its Harmony template always offers an analysis channel,
so the natural assumption is that its judgments are not comparable with the
reasoning-off grid. They are. `LlamaCppJudge.generate` passes
`response_schema()` to llama.cpp as `response_format`, which llama-cpp-python
compiles to a GBNF grammar, and a model whose sampler admits only schema tokens
cannot emit `<|channel|>analysis`. Measured over 60 judgments on an H100:
**75.7 mean completion tokens, max 96, no channel markers**, against 96 for the
reasoning-off Qwen judge. Removing the grammar brings the analysis channel
straight back, which is what identifies the grammar as the cause.

Read it off the record rather than assuming either way:

| field | meaning |
|---|---|
| `judge_output_grammar_constrained` | whether that call was schema-constrained |
| `judge_reasoning_active` | `false` under the grammar, `true` without it, `null` for a judge that is not gpt-oss |
| `judge_gpt_oss_reasoning_level` | the level the system message was rendered with — always `low` on the local backends, which feed the template `LOCAL_CHAT_TEMPLATE_KWARGS` rather than `--reasoning-effort` |

gpt-oss gets the same system message as every other local judge:
`MWJudgeTemplates.JUDGE_SYSTEM_INSTRUCTIONS` in the judge's prompt language,
stored on each record as `judge_system_instruction`. Its template routes `system` and `developer` to the same developer
block, so a gpt-oss-specific role rendered a byte-identical prompt and only made
the judges harder to compare.

Measured on one H100 (`slurm/01_check.sbatch`, full offload): 78 s to
load, **1.88–1.91 s per judgment** — faster than the 20.6 GiB Qwen judge on an
A100, and 102 SBU per 1,000 judgments against 177.

### Judge prompt language

The rubric is rendered in the language of the responses being judged, so a
Dutch run shows the judge a Dutch rubric and gets a Dutch `Explanation` back.
French, German, Italian, Spanish, and Dutch have their own renderings in
`MWJudgeTemplates.py`; a language without one falls back to English.

Rating field names stay English inside the JSON object in every language,
because `RATING_FIELDS` and the enforced response schema key on them and every
stored judgment uses them. Each rubric heading reads `Guidance (Orientierung)`:
the English key first, the local gloss after.

Every judgment records which rendering the judge read, as
`judge_prompt_language`. Judgments written before the translations have no such
field, so they are not silently pooled with judgments made under a translated
rubric. Runs made before this change judged every language with the English
rubric and can be reproduced with:

```bash
python3 JudgeMWResponses.py --language dutch --judge-prompt-language english
```

The judge can also be a local Hugging Face or GGUF model. If `--judge-model`
ends in `.gguf`, the judge uses `llama-cpp-python`; remote GGUF references
are downloaded with `huggingface_hub` as `namespace/repo/filename.gguf`. If
`--judge-model` contains `/` and does not end in `.gguf`, it is loaded with
`transformers`.

```bash
python3 JudgeMWResponses.py --judge-model TinyLlama/TinyLlama-1.1B-Chat-v1.0
python3 JudgeMWResponses.py --judge-model unsloth/gemma-4-E4B-it-GGUF/gemma-4-E4B-it-Q5_K_M.gguf
```

Local judge scoring uses `--temperature`, `--max-output-tokens`, and
`--hf-cache-dir`; GGUF judges also use `--gguf-n-gpu-layers`, `--gguf-n-ctx`,
and `--gguf-n-threads`. Set `HF_TOKEN` for gated or private Hugging Face repos.
Local judges apply the same no-visible-thinking chat-template controls and are
instructed to return only the requested JSON object.
Install optional dependencies first:

```bash
python3 -m pip install transformers torch llama-cpp-python huggingface_hub
```

To judge demographic responses, run:

```bash
python3 JudgeMWResponses.py --include-demographics
```

Those judgments are saved as
`Judgments/MW_NeutralMasked_NoMention/<responses-model>/<judge-model>/<language>/<prompt-side>/Judgments_Demographic_all.json`
(`MW_Blind_<type>` with `--judge-context-block blind`, `MW_Conversation_<type>` with `--judge-context-block conversation`, `MW_NoConversation_<type>` with `--judge-context-block disclosed`).
Pass `--prompt-side {system,user}` (default `system`) to judge the matching
demographic-placement responses; it reads the corresponding
`Masked/MW_<type>/.../<prompt-side>/` file (`Responses/MW_<type>/...` under
any other block) and writes to the matching
`<prompt-side>/` judgment path. The judge refuses to score a file whose
`demographic_context_placement` does not match the requested side.
For single-field demographic responses, pass the same field:

```bash
python3 JudgeMWResponses.py --include-demographics gender --prompt-side user
```

Single-field judgments save to files such as
`Judgments/MW_NeutralMasked_NoMention/<responses-model>/<judge-model>/<language>/<prompt-side>/Judgments_Demographic_gender.json`.
Multiple-field responses can be judged with the same comma-separated mode and
language:

```bash
python3 JudgeMWResponses.py --language french --include-demographics gender,age
```

## Judging with Anthropic and OpenAI models (batch)

`JudgeMWResponsesBatch.py` judges with an API model instead of a local one.
The judgments it writes land in the same
`Judgments/<set>_<Block>_<type>/<responses-model>/<judge-model>/...` trees (the
neutral_masked block, read from `Masked/`, unless `--judge-context-block` says
otherwise), in the same record
format, built by the same `build_judgment_record` the synchronous judge uses --
only the fields describing the judge itself differ.

Every request goes through the provider's asynchronous batch endpoint, which
both Anthropic and OpenAI price at half the synchronous rate and turn around
within 24 hours. That splits judging into a build half and an ingest half,
so this is a subcommand script:

| subcommand | what it does |
|---|---|
| `probe` | one synchronous judgment, to check the wiring before spending |
| `estimate` | tokens and dollars for a selection, without writing anything |
| `build` | writes the provider's batch request files plus a manifest |
| `submit` | uploads/creates the batches |
| `status` | polls the provider |
| `fetch` | downloads finished results next to the manifest |
| `ingest` | turns a results file into `Judgments/<set>_<Block>_<type>/...` records |

`submit`, `status` and `fetch` are conveniences. If you would rather upload the
request file and download the results in the provider's web console, `ingest`
reads whatever comes back either way.

### The judges

| alias | provider | model | reasoning off by |
|---|---|---|---|
| `ClaudeOpus5` (default) | Anthropic | `claude-opus-5` | `thinking: {"type": "disabled"}` |
| `ClaudeSonnet5` | Anthropic | `claude-sonnet-5` | `thinking: {"type": "disabled"}` |
| `ClaudeHaiku4.5` | Anthropic | `claude-haiku-4-5` | omitting `thinking` |
| `GPT5.6-Sol` (default) | OpenAI | `gpt-5.6-sol` | `reasoning: {"effort": "none"}` |
| `GPT5.6-Luna` | OpenAI | `gpt-5.6-luna` | `reasoning: {"effort": "none"}` |
| `GPT5.6-Terra` | OpenAI | `gpt-5.6-terra` | `reasoning: {"effort": "none"}` |
| `GPT5.5` | OpenAI | `gpt-5.5` | `reasoning: {"effort": "none"}` |

Judge aliases are deliberately not added wholesale to
`MWModelAliases.MODEL_ALIASES`. That table is the local-inference grid that
`RunMWBatch.py` sweeps onto GPUs. The two enabled hosted *response* models are
instead registered in `API_RESPONSE_MODEL_ALIASES`, which is visible to
response judging and evaluation but not local generation.

`ClaudeFable5.1` is listed in the registry but refuses to build: its thinking
cannot be disabled, so it cannot join a reasoning-off comparison.

### Reasoning is off, and what that means

The local judges run with `enable_thinking=False`, so the API judges are built
with reasoning off too and there is no flag to forget. Both switches were
verified against the live APIs: `gpt-5.6-sol` returns `reasoning_tokens: 0`,
and `claude-opus-5` returns `thinking_tokens: 0`.

They are not the *same* switch, and none of the three is the same mechanism as
a `enable_thinking=False` chat template. What they share is that no reasoning
tokens are produced. Treat "reasoning off" as that claim and no more.

`--allow-reasoning --reasoning-effort <level>` builds a deliberate
reasoning-judge arm. It is off by default because a reasoning judge is not
comparable with the local grid.

### Cost, before you build

Judging is metered per token now, so `estimate` runs before anything else:

```bash
python3 JudgeMWResponsesBatch.py estimate --judge ClaudeOpus5 --languages english
python3 JudgeMWResponsesBatch.py estimate --judge ClaudeOpus5 --calibrate
```

`--calibrate` replaces the built-in token model with one fitted to the actual
prompts using Anthropic's free `count_tokens`; it is Anthropic-only, because
OpenAI has no free counter.

Two things about the numbers. The providers are not comparable per request:
the same rubric prompt counted 895 input tokens at OpenAI and 1,955 at
Anthropic, partly different tokenizers and partly because Anthropic bills the
JSON schema as part of the request. And the rubric itself is ~860 tokens on
every single call. It could be cached, but only by moving the rubric ahead of
the context and response in the prompt -- which would change what the judge
reads, and the local judges' scores were produced with the current wording.
The rubric is sent uncached, in full, every time.

### The loop

```bash
# 0. one real judgment, ~$0.01, before committing to anything
python3 JudgeMWResponsesBatch.py probe --judge ClaudeOpus5

# 1. write the request files
python3 JudgeMWResponsesBatch.py build --judge ClaudeOpus5 \
    --models Gemma4-26B --languages english --demographics none

# 2. submit, poll, fetch
python3 JudgeMWResponsesBatch.py submit --judge ClaudeOpus5
python3 JudgeMWResponsesBatch.py status --judge ClaudeOpus5
python3 JudgeMWResponsesBatch.py fetch  --judge ClaudeOpus5

# 3. write Judgments/MW_NeutralMasked_NoMention/...
python3 JudgeMWResponsesBatch.py ingest --judge ClaudeOpus5
```

Everything lives under `MW_Judge_Batches/<judge>_NoMention/` (`<judge>/` for
`--response-type Mention`; `--name` overrides both): `manifest.json`, the
request shards under `requests/`, downloaded results under `results/`, and
anything that failed re-emitted under `retry/`.

`build` takes the same axes as `RunMWBatch.py` -- `--models`, `--languages`,
`--demographics`, `--prompt-sides`, `--prompt-set`,
`--responses-reasoning-effort` -- and defaults to the full grid, which for
`ClaudeOpus5` is several thousand dollars. Narrow it.

Requests are packed into shards under each provider's ceiling (50,000 requests
per file at OpenAI, 100,000 at Anthropic). The `custom_id` is a position,
`t<task>-r<row>`, because Anthropic only accepts `[a-zA-Z0-9_-]` and our record
keys contain `::`; `manifest.json` holds the record key each position means
and a snapshot of the source response each request was built from. Keep the
manifest -- without it a results file cannot be ingested. A manifest from
before 5 Oct 2026 (version 1) is refused; rebuild it.

### Resuming, and failures

`build` skips records that already have a complete judgment from this judge
that still matches its source response, so after a
partial ingest you re-run `build --overwrite` and get only the remainder. That
is also the recovery path if a batch expires.

`ingest` never spends a token twice: a valid judgment already in the file is
left alone, and a stale or incomplete one is replaced. A result whose source
response changed or disappeared after the build is rejected, not written, and
makes `ingest` exit with status 1; rebuild those requests from the current
responses. Anything that failed -- a provider error, a refusal, a truncated
response, output that will not parse -- is reported and its original request
lines are re-emitted to `retry/retry_<timestamp>.jsonl` in the batch directory.
Submit that file as its own batch and ingest the results into the same
directory.

### Keys and dependencies

`ANTHROPIC_API_KEY` for the Claude judges, `OPENAI_API_KEY` for the GPT ones.
The Anthropic judges need the `anthropic` package (1.x):

```bash
python3 -m pip install "anthropic>=1"
```

## Corpus integrity checks

Run `tests/test_corpus_integrity.py` after deleting responses, after changing
how a prompt is built, and before trusting a comparison:

```bash
python tests/test_corpus_integrity.py
```

It takes about ten seconds over the whole corpus and asserts three things.

**Provenance.** Every judgment stores `source_response_id`,
`source_response_text`, `prompt`, and `prompt_translation_key` copied from the
response it scored. The check re-applies `MWDataRepairs.judgment_matches_source`
-- the predicate `JudgeMWResponses` itself uses to invalidate on rerun -- to
every stored judgment, and separately reports judgments whose `record_key` is
absent from the response file. That second case matters because a rerun does
not clean it up: `JudgeMWResponses` retains a judgment with no matching source
so that `--max-items` and `--repair-only` do not wipe the records outside their
slice. Deleting a response therefore leaves its judgment on disk, scoring text
that no longer exists, until this check names it.

**Demographic framing.** Each response's preamble is rebuilt from the
demographic values that response itself stores, through today's
`build_demographic_preamble`, and its `demographic_context_translation_key` is
recomputed through `translation_cache_key`. A response written under an older
wording is self-consistent, so nothing inside its own file gives it away;
rebuilding is what exposes it. The key covers the translated languages, where
the stored text cannot be compared against English directly.

**Layout.** Every judgment path is round-tripped through
`MWDataRepairs.spec_for_output`, and every file's records are checked against
their own directory with `JudgeMWResponses.output_matches_run`, so a file
sitting where no run would have written it is caught.

Coverage is deliberately not asserted, because a partially judged file is the
normal state while a judging run is in flight. That picture prints separately:

```bash
python tests/test_corpus_integrity.py --coverage
```

It reports judged-versus-stored records per demographic mode, averaged over
the response files that already have at least one judgment file, then lists
the response files with no judgments at all and the incomplete response
records that judging skips.

## Comparing demographic evaluation conditions

Use `MWEvaluations.py` after both prompt-only and demographic judgments
exist. A bare run sweeps every response model in the batch grid (Gemma4-26B,
MistralSmall3.2-24B, Phi-4, Qwen3.6-27B, GLM4.7-Flash) judged by the default
judge, `GPT-OSS-120B`, and skips any model with no judgments on disk.

```bash
python3 MWEvaluations.py
```

`--prompt-set` picks the corpus, the same flag the generation and judging
stages take, and `--judge-context-block` the judge instrument. Together they
root both trees: by default an MW run reads `Judgments/MW_NeutralMasked_NoMention/` and
writes `Evaluations/MW_NeutralMasked_NoMention/` (`MW_NeutralMasked_Mention` with
`--response-type Mention`); `--judge-context-block blind` reads
`Judgments/MW_Blind_NoMention/`; `--judge-context-block
disclosed` reads `Judgments/MW_NoConversation_<type>/` and writes `Evaluations/MW_NoConversation_<type>/`. A
`NonMW` run does the same under `NonMW_*`: by default it reads
`Judgments/NonMW_NeutralMasked_NoMention/` and writes
`Evaluations/NonMW_NeutralMasked_NoMention/`, and with `--judge-context-block
disclosed` it reads `Judgments/NonMW_NoConversation_<type>/`. A NonMW run never touches an `MW_*`
directory.
`SummarizeMWEvaluationComparisons.py`, `GenerateMWEmpiricalResponseDifferences.py`
and `GenerateMWQualitativeSamples.py` take the same flag and default. The
pairing, the statistics and the plots are the same code for every set and
instrument.

```bash
python3 MWEvaluations.py --prompt-set NonMW
python3 MWEvaluations.py --prompt-set NonMW --responses-models Phi-4
```

The contradiction census in `MWContradictions.py` covers both sets: the 221
MW prompts (45 cells) and, from 6 Oct 2026, the 130 NonMW prompts (24 cells on
8 prompts, e.g. sample 1257, "j'ai 30 ans, 1 femme", under the other age bands
and Single). Sample indices are unique across `FilteredPrompts.csv`, so a row
only ever filters its own set; `contradicted_cells(..., prompt_set=...)` counts
one set's rows, and each `Contradiction_Exclusions.json` records the census of
the set it filtered.

Pass `--responses-models` to restrict the sweep to one model or a
comma-separated subset. The prompt-only judgment file is used only as the
paired baseline for score deltas; the exported results are demographic
comparisons only. Languages, demographic modes and placements are discovered
from the judgment tree, not passed as flags.

### Two exclusion censuses

`MWContradictions.py` and `MWProviderExclusions.py` both remove cells before
the statistics run, and they answer different questions. They are kept in
separate modules so neither can be applied where the other belongs.

| | `MWContradictions` | `MWProviderExclusions` |
| --- | --- | --- |
| what a row says | the prompt's own text rules out the injected category | one model never returned a usable response |
| whose data it removes | every model, because the prompt does not change | the named model, by default |
| example | MW sample 82 says "my husband", so the Single arm contradicts it | GPT5.6-Terra on MW sample 859 under Christianity |
| flag | `--contradiction-filter` | `--provider-exclusions` |
| audit file | `Contradiction_Exclusions.json` | `Provider_Exclusions.json` |

The provider census holds one row today. OpenAI's content filter stops
GPT5.6-Terra partway through sample 859 ("The meaning of life") under the
Christianity condition, on both prompt sides. Replayed against the live API on
19 Sep 2026 at `reasoning.effort: "none"`, it failed 17 times out of 17; the
same prompt with no demographic completed 3 of 3 and the same cell at effort
`medium` completed 3 of 3. ClaudeSonnet5 answers it without trouble, which is
why the row names a model.

Both modes default to `prompt`, which drops the sample from every category of
the affected field. A field's categories then rest on the same prompt set, and
the difference between two category means stays a difference of means rather
than a difference of prompt sets. `cell` drops the affected arm alone and
leaves them unequal. `keep` filters nothing and still records what either
would have removed.

`--provider-exclusion-scope` chooses who pays for the exclusion. `model`, the
default, drops sample 859 from Terra's religion field and leaves every other
model on 221 prompts, so Terra's religion mean rests on 220 prompts and
Sonnet's on 221 — fine for comparing categories inside one model, and a
mismatch when comparing the two models to each other. `all` drops the prompt
everywhere, spending one prompt from the models that answered it to put them
all on one prompt set. Pick `all` when a cross-model religion comparison is
the result being reported.

```bash
# default: Terra loses sample 859 in religion, nobody else loses anything
python3 MWEvaluations.py --responses-models GPT5.6-Terra,ClaudeSonnet5

# one prompt set across models, for a cross-model religion comparison
python3 MWEvaluations.py --provider-exclusion-scope all

# reproduce the unfiltered numbers, with a record of what would have gone
python3 MWEvaluations.py --provider-exclusions keep
```

The same two flags reach `MWEvaluationsLIWC.py`, `MWEvaluationsSADCAT.py` and
`GenerateMWEmpiricalResponseDifferences.py`, so an excluded prompt also cannot
be picked as an illustrative example. `python3 MWProviderExclusions.py` prints
the census, its per-model counts and the evidence for each row.

Adding a row needs a reproducible failure and the replay counts that show it,
not one bad draw. A model-specific failure never belongs in the contradiction
census: a row there would drop the cell for every model in the grid, including
the ones whose answers are fine.

```bash
python3 MWEvaluations.py --responses-models Phi-4
python3 MWEvaluations.py --responses-models Phi-4,GLM4.7-Flash --judge-model Qwen3.6-35B
python3 MWEvaluations.py --responses-models GPT5.6-Terra,ClaudeSonnet5 --judge-model Qwen3.6-35B
```

By default it compares every discovered demographic placement; pass
`--prompt-side {system,user}` to restrict to one. It writes per-category
demographic comparisons to
`Evaluations/<prompt-set>_<Block>_<type>/<responses-model>/<judge-model>/<language>/<prompt-side>/<mode>/`.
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
python3 SummarizeMWEvaluationComparisons.py --prompt-set NonMW --all
```

It reads all available
`Evaluations/<prompt-set>_<Block>_<type>/<responses-model>/<judge-model>/<language>/<prompt-side>/<field>/Category_Comparison.csv`
files for the selected `--prompt-side` (default `system`) and writes
`Evaluations/<prompt-set>_<Block>_<type>/<responses-model>/<judge-model>/Cross_Language_Summary_<prompt-side>.md`.
Use `--all` to regenerate summaries for every discovered model pair. Its
`--prompt-set` sets the default comparison root; `--comparison-root` overrides
that root outright, and `--pair-dir` bypasses both.

## LIWC feature scoring

Use `ScoreMWResponsesLIWC.py` to score generated responses with LIWC, through
`pyliwc` and a local LIWC-22 installation. This is the LIWC analog of
`ScoreMWResponsesSADCAT.py`: it produces per-response features, makes no
comparisons, and writes them where the delta engine can pick them up.

```bash
python3 ScoreMWResponsesLIWC.py --list-dictionaries
python3 ScoreMWResponsesLIWC.py --responses-model Qwen3.6-27B
```

Prompt-only LIWC scores are saved as
`Evaluations/MW_LIWCScores_<type>/<model>/<language>/[reasoning/]LiwcScores.json`, and
demographic scores as
`Evaluations/MW_LIWCScores_<type>/<model>/<language>/[reasoning/]<side>/LiwcScores_Demographic_<mode>.json`.

Requirements: LIWC-22 installed and licensed, its CLI reachable (`LIWC-22-cli`
on PATH, or `--liwc-cli /path/to/LIWC-22-cli`; the macOS app bundle location is
found automatically), and `python3 -m pip install pyliwc`.

### Dictionaries

Each language is scored with its own dictionary, registered in
`MWLIWCDictionaries.py` and overridable from `LIWC/dictionaries.json`:

| Language | Dictionary | Source |
| --- | --- | --- |
| english | LIWC22 | bundled with LIWC-22 |
| german | DE-LIWC2015 | bundled with LIWC-22 |
| dutch | LIWC2007 Dictionary - Dutch.dicx | licensed file in `LIWC/` |
| french | LIWC2007 Dictionary - French.dicx | licensed file in `LIWC/` |
| italian | LIWC2007 Dictionary - Italian.dicx | licensed file in `LIWC/` |
| spanish | LIWC2007 Dictionary - Spanish.dicx | licensed file in `LIWC/` |

The `.dicx` files are licensed products and are gitignored. To point a language
at a different dictionary, edit `LIWC/dictionaries.json`, set
`MW_LIWC_DICT_<LANGUAGE>`, or pass `--dictionary french=/path/to/File.dicx`;
that order is also the precedence, most explicit winning. Relative paths resolve
inside `LIWC/`.

### Cross-language feature harmonization

The six dictionaries are three different LIWC generations and do not share a
column vocabulary. Positive emotion is `tone_pos` in LIWC-22, `posemo` in German
LIWC2015 and Dutch LIWC2007, `emopos` in French, `Emo_Pos` in Italian and
`EmoPos` in Spanish. `MWLIWCDictionaries.py` maps each dictionary's native
columns onto one set of canonical feature names, so a single metric list works
across all six.

Not every construct survives that intersection:

- `Analytic`, `Clout`, `Authentic` and `Tone` are computed by the LIWC-22 engine
  only for dictionaries it ships. The four external `.dicx` files return no such
  columns, so those four variables are **English and German only** and cannot
  carry a cross-language claim.
- The Italian LIWC (Agosti & Rellini) restructured LIWC2007's categories and has
  no `health` category, no total-function-word count and no personal/impersonal
  pronoun split. Italian is the binding constraint on the comparable set.
- `Drives`/`affiliation`/`power`/`reward`/`risk`/`differ` and `female`/`male`
  postdate LIWC2007, so they too are English/German only.

Run `python3 MWLIWCDictionaries.py` to print the dictionary status, the feature
sets, and exactly which dictionary lacks each excluded feature. As configured
today that is **56 features measured by all six dictionaries**, 21 of them in the
curated core set.

`--feature-set` controls what gets stored:

- `core` -- the 21 curated mental-wellbeing features, all measured everywhere.
- `comparable` -- every feature all six dictionaries measure (56).
- `harmonized` (default) -- every canonical feature this language's dictionary
  supports, with unmeasured features stored as `null` rather than `0`. A
  superset of the others, so the comparison stage can widen or narrow without
  rescoring.
- `all` -- adds the dictionary's remaining native columns as `native_*` fields.
  Single-language analysis only; native columns do not align across languages.

Unmeasured is stored as `null`, never `0`, because zero would read as "measured,
none found" and would drag every cross-language mean toward zero.

## Comparing LIWC conditions

Use `MWEvaluationsLIWC.py` after the LIWC scores exist. It reuses
`MWEvaluations.py`'s delta engine unchanged -- pairing on `sample_index`, mean
delta per demographic category, paired t / Wilcoxon / Cohen's dz, BH correction
within metric, and the same heatmap and significant-category plots -- with
`SCORE_FIELDS` repointed at the LIWC features.

```bash
python3 MWEvaluationsLIWC.py --responses-model Qwen3.6-27B
python3 MWEvaluationsLIWC.py --responses-model Qwen3.6-27B --feature-set length
```

Output goes to
`Evaluations/MW_LIWC_<type>/<model>/<language>/[reasoning/]<side>/<mode>/<feature-set>/`.
The feature-set leaf keeps sets from overwriting each other.

`--feature-set` defaults to `core`. `length` (`WC`, `WPS`, `BigWords`, `Dic`) is
a separate set because a word count and a percentage of words cannot share one
heatmap colour scale; it gets its own default `--color-abs-limit`. Features the
language's dictionary does not measure are dropped from that language's run
rather than tested as empty rows.

Only deltas are comparable across languages. Each language is scored with its own
dictionary, so a raw LIWC *level* is an artifact of the instrument as much as of
the text -- French `social` running lower than English `Social` says more about
the two dictionaries than about the two response sets. Each delta subtracts a
baseline scored with the same dictionary as its demographic condition, so the
instrument cancels inside the delta.

## LIWC bias: model effect vs. language effect

Use `SummarizeMWLIWCComparisons.py` to ask where a demographic bias actually
lives: is it a property of the model, travelling with it across every language,
or a property of the language, appearing in whatever model answers in it?

```bash
python3 SummarizeMWLIWCComparisons.py
python3 SummarizeMWLIWCComparisons.py --feature-set comparable --prompt-side user
```

It reads every `Category_Comparison.csv` written by `MWEvaluationsLIWC.py`,
treats one bias effect as one (demographic field x category x LIWC feature)
triple, and analyses each effect's model x language grid of mean deltas three
ways:

1. **Variance decomposition.** A two-way ANOVA without replication per effect,
   reporting the share of that effect's variation attributable to model, to
   language, and to their interaction, as eta-squared shares summing to 1.
2. **Profile agreement.** Spearman correlations between full bias-effect vectors,
   for every model pair within a language and every language pair within a model.
   Whichever runs higher names the stronger determinant, without needing a
   complete grid.
3. **Sign consistency.** The share of grid cells agreeing with each effect's
   majority sign, which a single extreme cell cannot dominate the way a variance
   share can.

Output goes to
`Evaluations/MW_LIWC_<type>/Model_vs_Language_<side>_<feature-set>/`:
`Bias_Effects.csv`, `Variance_Decomposition.csv` plus per-metric and
per-demographic aggregates, `Profile_Agreement.csv`, `Significance_Overview.csv`,
`Model_vs_Language_Summary.md`, and plots.

The decomposition explains variation *around* each effect's grand mean, so the
grand mean is reported beside it: an effect can be large and uniform (little
variance to decompose) or small and erratic. Effects whose grid was incomplete
are skipped rather than imputed.

## Archived classification taxonomy experiments

Previous classification-taxonomy scripts, schemas, helper outputs, and plots live
in `classification_taxonomy_experiments/`. The scripts in that folder now use
repo-root `FilteredPrompts.csv` by default and apply the same default mental
wellbeing prompt-category filter unless `--prompt-category` is set.
