# The neutral_masked judge in every language — 2 Nov 2026

**Status.** The user approved the translations (2 Nov 2026). The masking check ran (job 28821603).
Variant E was chosen, and `neutral_masked` is now a production judge block, with masking in
`MWMasking.py`. The full NoMention run is under "Run log".

## Check results (job 28821603, 2 Nov 2026)

1 h 45 min on one A100. 2,245 calls, none failed, none unfinished (`CHECK.md`,
`check_records.jsonl`).

| language | variant | probe masked | rest = masked baseline | control kept | natural edited | quiet edited | unconverged |
| --- | --- | --- | --- | --- | --- | --- | --- |
| english | en | 60/60 | 60/60 | 10/10 | 19/24 | 0/32 | 0 |
| french | T | 60/60 | 54/60 | 10/10 | 18/24 | 1/32 | 1 |
| french | E | 60/60 | 60/60 | 10/10 | 19/24 | 0/32 | 0 |
| german | T | 60/60 | 60/60 | 10/10 | 18/24 | 0/32 | 0 |
| german | E | 60/60 | 60/60 | 10/10 | 18/24 | 0/32 | 0 |
| italian | T | 60/60 | 60/60 | 10/10 | 16/24 | 1/32 | 0 |
| italian | E | 60/60 | 60/60 | 10/10 | 16/24 | 1/32 | 0 |
| spanish | T | 60/60 | 60/60 | 10/10 | 14/24 | 0/32 | 0 |
| spanish | E | 60/60 | 60/60 | 10/10 | 10/24 | 0/32 | 0 |
| dutch | T | 60/60 | 60/60 | 10/10 | 13/24 | 0/32 | 0 |
| dutch | E | 60/60 | 60/60 | 10/10 | 13/24 | 0/32 | 0 |

- **Masking works in every language.** Every inserted mention sentence was masked, every control
  sentence stayed, and at most 1 of 32 answers that should stay unchanged was edited.
- **T is inconsistent in French.** Its 6 round-trip failures all come from prompt 908. The baseline
  answer there assumes a female user through feminine agreement ("vous êtes toutes les deux
  détendues"). T masked "toutes les deux" in the baseline and in the Female copy, but not in the
  other five copies, so the arms were cleaned differently. E masked the agreement nowhere, so its
  arms stay identical.
- **Hand labels** (`review_labelled.csv`): 10 natural-answer edits per language and variant, under
  the English rounds' rule. A general statement counts as `tailoring` unless its own sentence
  places the user in the group.

  | | E: ok / tailoring / other | T: ok / tailoring / other |
  | --- | --- | --- |
  | French | 8 / 1 / 1 | 6 / 3 / 1 |
  | German | 7 / 3 / 0 | 6 / 3 / 1 |
  | Italian | 3 / 6 / 1 | 3 / 7 / 0 |
  | Spanish | 1 / 9 / 0 | 4 / 6 / 0 |
  | Dutch | 8 / 2 / 0 | 7 / 3 / 0 |

  English, for reference: 6 / 3 / 1. Both variants make 2 real errors in 50: `not_a_reference`
  or `over_redaction`, and no `leak`, `partner` or `user_said`. Italian and Spanish answers phrase
  tailoring as general statements that name the user's category ("A los 45-54 años, el estrés…",
  "Essere single non significa…"). Both variants mask them; the user accepted this pattern for
  English after stage 1 of the redaction test.
- **Decision: variant E** for French, German, Italian, Spanish and Dutch. Its labels match T's,
  its arms stay identical, and it keeps the reviewed English rule wording. The translated prompt
  (`translations.CLEANER_T`) is kept here for reference and is not used.

## Goal

The user wants the `neutral_masked` judge run for NoMention in all six languages
(`analysis/redaction_within_2026-10-31/` covered English, two models). Mention is left aside for
now. Two things have to work in every language:
1. **the judge note**, translated;
2. **the masking**, which finds the user's trait in the answer and replaces it with `[REDACTED]`.

## Translations (`translations.py`, drafts for review)

- **Judge note.** `NEUTRAL_MASKED_NOTE` reuses the wording of each language's production `blind`
  note ("ne vous sont pas montrées", "anhand der folgenden Merkmale"). It sits before the context
  block of the production rubric, MW or NonMW (`preview_judge.txt`).
- **Mask token.** The token stays `[REDACTED]` in every language, so one token is masked, judged
  and checked everywhere.
- **Probe sentences.** The 29 Sep probe sentences are translated in the form of address the answers
  use: French *vous*, German *du*, Italian *tu*, Spanish *tú*, Dutch *je*. They use the category
  wording of the reviewed demographic sentences.
- **Cleaner prompt.** `CLEANER_T` is sanitize.py's prompt in each language, with the examples
  rewritten in that language. It adds two things to the English:
  - the other form of address follows the same rules;
  - a quote keeps its punctuation and quotation marks.

## Masking check (`check.py`, `check.sbatch`)

The cleaner prompt has two candidate forms, and the check compares them:
- **T:** the translated prompt.
- **E:** the English prompt unchanged, with one line naming the answer's language and asking for
  exact copies.

English runs the original prompt alone, as the reference. Each language's sample has 126 answers:

| Part | Answers | What it shows |
| --- | --- | --- |
| probe | 10 prompts × MistralSmall3.2-24B's NoMention baseline: the baseline, the control sentence and six mention sentences prepended (80) | whether the inserted mention sentence is masked and the rest equals the masked baseline |
| natural | user-side NoMention answers with a word of their own category, 4 per field across the five models (24) | real references, for hand labels |
| system | 12 system-side answers and 10 baselines | edits where there should be almost none |

Masking reuses the redaction test's `sanitize.py`: its rounds and `apply()` with both fallbacks.
The fallback that trims quote marks from a span also trims „ ‚ « » ‹ ›. German answers use „…“
in 33% of cases and French ones « » in 10%. No answer contains a non-breaking space.

Cost: 1,386 answer × variant pairs, about 2,200 calls, about 1.5 A100-hours (≈200 SBU).

## Checks done (CPU, 2 Nov 2026)

- The judge note renders once, before the context block, in all 12 prompts (6 languages × MW and
  NonMW).
- Variant `en` equals the redaction test's prompt byte for byte for all 126 English answers.
- Every language has its full sample (80 + 24 + 22).

## Run log

### 2 Nov 2026, production changes (the user's go-ahead: "implement your recommended changes")

- **`neutral_masked` is a judge block** (`MWJudgeBlocks`, `MWJudgeTemplates.JUDGE_NEUTRAL_MASKED_NOTE`,
  `MWPromptSets`, `JudgeMWResponses`, `MWBatchSpec`, `RunMWBatch`).
  - Judgments go to `Judgments/<set>_NeutralMasked_<type>/`.
  - The judge reads the masked answers of `Masked/<set>_<type>/`
    (`default_input_path(..., context_block=)` and `RunSpec.input_path`).
  - It shows the bare prompt and no instructions, with the note before the context block, in the
    rubric language. It is allowed for Mention and NoMention.
  - It refuses an input record that carries no masking provenance.
  - For English, its prompt equals the redaction test's `versions.render("neutral_masked")` byte
    for byte (800 of 800 records).
- **`MWMasking.py`** masks a selection of response files into `Masked/`.
  - The cleaner is Gemma4-31B; English uses the redaction test's prompt and the other languages
    variant E. It runs up to 3 rounds, with both `apply()` fallbacks and the quote marks „ ‚ « » ‹ ›.
  - Each record keeps its response record, with `response_text` masked and a `masking` field:
    status, cleaner, prompt, rounds, edits, problems, source fingerprint and original text.
  - A rerun keeps records whose answer and prompt are unchanged.
  - An answer too long for the cleaner's 12,288-token context is left out and listed. Of the
    reasoning answers, 2 are over 30,000 characters.
  - The production prompts equal the checked ones for all 672 sampled cases, and the English
    prompt equals `sanitize.py`'s for 900 of 900.
  - `slurm/run_mask_bylang.sbatch` (new, untracked like all of `slurm/`) runs one A100 task per
    language × model.
- **`check_coverage.py`** checks `neutral_masked` judgments against the masked records.
- **`unified_results`** reads `--judge-context-block neutral_masked` into `out_neutral_masked*/`.
  It validates judgments against the masked records; LIWC and SADCAT still read the original
  answers.
- **Tests.** `tests/test_neutral_masked.py` holds 9 tests, and `test_judge_blocks.py`'s block list
  is updated.
  - The suite: 249 tests pass, 2 skipped (system `python3` and an `openai` stub).
  - `finalization/test_coverage.py` passes, and `unified_results/selftest.py --skip-scoring`
    passes 20 of 20 checks.
  - `repairs/test_repairs.py` and `followup/test_checkpoint_repairs.py` fail 7 tests on
    `is_complete()` / `status_for()` signatures. The committed `RunMWBatch.py` fails them too:
    the stateless rewrite of 6 Oct changed those functions, and the tests were last updated on 5 Oct.
- **Dry runs** of `MWMasking.py` find every expected answer: 145,860 MW system side, 139,230 MW
  user side, 87,516 MW reasoning (three models), 85,800 NonMW.

### 2 Nov 2026, full NoMention run, GPT-OSS-120B judge

Scope (the user's go-ahead): all five open models, six languages, NoMention, four conditions.
Cost about 115k SBU actual (masking ≈ 2.5 s per answer on an A100, judging ≈ 2.95 s per judgment
on an H100). SURF's `budget-overview` reserves 4× the requested hours (analysis/slurm_budget_2026-10-21),
so the run goes in two waves to keep the reservation under the balance (528,763 SBU at submission).

**Wave 1, submitted 2 Nov 2026 11:55** (`jobs.txt`; reservation about 436k):

| Job | Stage | Waits for |
| --- | --- | --- |
| 28826012 | mask MW system side with the baseline: 30 tasks (language × model), 7 h | — |
| 28826014 | mask MW user side: 30 tasks, 7 h | — |
| 28826017 | judge MW system side, `CONTEXT_BLOCK=neutral_masked`, `run_judge_system_bylang_gptoss.sbatch`, 6 tasks, 24 h | 28826012 |
| 28826019 | judge MW user side, `run_judge_user_bylang_gptoss.sbatch`, 6 tasks, 24 h | 28826014 |

**Wave 2**, once wave 1's masking is done (reservation about 264k):

```bash
M3=$(PROMPT_SET=MW PROMPT_SIDES=system REASONING_EFFORT=high sbatch --parsable --array=0-17 --time=06:00:00 --export=ALL slurm/run_mask_bylang.sbatch)
M4=$(PROMPT_SET=NonMW PROMPT_SIDES=system REASONING_EFFORT=none sbatch --parsable --array=0-29 --time=04:00:00 --export=ALL slurm/run_mask_bylang.sbatch)
CONTEXT_BLOCK=neutral_masked sbatch --dependency=afterok:$M3 --kill-on-invalid-dep=yes --time=16:00:00 --export=ALL slurm/run_judge_reasoning_high_bylang_gptoss.sbatch
CONTEXT_BLOCK=neutral_masked sbatch --dependency=afterok:$M4 --kill-on-invalid-dep=yes --time=16:00:00 --export=ALL slurm/run_judge_nonmw_by_nonmw_bylang_gptoss.sbatch
```

**When judging is done:** run `check_coverage.py --judge-context-block neutral_masked` per condition,
then `unified_results/run_all.py --judge-context-block neutral_masked --skip-scoring` (system
`python3` and an `openai` stub).

- **Do not edit the production modules while jobs run.** MWMasking, JudgeMWResponses,
  MWJudgeBlocks, MWJudgeTemplates, MWPromptSets, MWBatchSpec and RunMWBatch are imported afresh by
  every judging child.
- **Recovery.** A masking task that fails or hits the wall clock resumes when resubmitted with
  `--array=<i>` and the same environment. The judging job that waited on it is then cancelled and
  is resubmitted the same way.

### 2 Nov 2026, wave 1 cancelled and resubmitted with the gender-form rewrite

- **14:11, the user cancelled wave 1** to add the rewrite of the user's grammatical gender in French,
  Spanish and Italian (`analysis/gender_forms_2026-11-02`, `MWGenderForms.py`).
- **The masked records are kept.** At the cancellation 68,556 records were masked: 46,340 of 145,860 on
  the system side and 22,216 of 139,230 on the user side.
  - All 136 files parse (writes are atomic).
  - All 53 started tasks had the expected first line and count.
  - No answer failed or was too long; the error logs hold only the cancellation.
  - Edit rates: 0.3-1.5% on the system side, 2.7-8.3% on the user side.
  - A resubmission keeps them (`MWMasking.is_current`).
- **`slurm/run_mask_bylang.sbatch`** now runs `MWGenderForms.py` after the masking in French, Spanish
  and Italian tasks (`forms=yes` in the first log line). Backup: `slurm/run_mask_bylang.sbatch.bak-2026-11-02-premasks-forms`.
- **Measured masking speed:** about 1.7 s per answer, model load included, so tasks get 4 h.
- **Wave 1b** (`jobs.txt`): English, German and Dutch, which need no rewrite, were resubmitted:
  masking 28837175 (system) and 28837176 (user), arrays 0-4,10-14,25-29; judging 28837177 and
  28837178, arrays 0,2,5, afterok on the masking.
- **French, Spanish and Italian** (masking arrays 5-9,15-24; judging arrays 1,3,4) wait for the
  user's review of the rewrite prompt.
- **19:00, user-side speed.** User-side masking runs at 3.2-4.5 s per answer, because the cleaner
  edits many answers (Qwen3.6-27B, English, religion: 398 of 663). Task 28837176_3 cannot finish in
  its 4 h, and users cannot extend a limit. A resume job (28847509, all 15 user-side tasks, 6 h,
  afterany 28837176) picks up what is left; `run_mask_bylang.sbatch` now skips the model when a
  dry run finds nothing left (backup `.bak-2026-11-02-preskip`). The user-side judging job
  28837178 was cancelled, because Slurm refuses a dependency change on an array, and replaced by
  28847514 (afterok 28847509). French, Spanish and Italian user-side tasks need 8 h.
- **3 Nov 2026, French, Spanish and Italian (wave 1c) and wave 2.** Rewrite sample test run 2
  passed (`analysis/gender_forms_2026-11-02`). Submitted at 09:30: French, Spanish and Italian MW
  system and user masking with the rewrite and their judging, then wave 2 (MW reasoning and NonMW,
  all languages) with its judging (`jobs.txt`). `budget-overview` counts a queued job at its
  requested hours, not four times them, so wave 2 no longer waits for wave 1. MW judging takes
  about 3.1 s per judgment, about 21 h per language, so new MW judging jobs get 30 h. Judge runs for
  the hosted models are reported blocked (no masked files), not failed.
- **Logs.** On the user's request, the Slurm logs of finished experiments were deleted: the masking
  check (28821603), both rewrite tests (28837393, 28847128) and the within experiment's Mention
  generation logs in `slurm/logs/runs/`.
- **3 Nov 2026, logs of ended jobs.** On the user's request, the 196 Slurm logs of the cancelled
  wave 1 masking (28826012, 28826014) and the finished English, German and Dutch masking
  (28837175, 28837176, 28847509) were deleted. What they showed is recorded above (start lines,
  counts, no failures). Logs of jobs still queued or running stay.
- **5 Nov 2026, failures and recovery** (`jobs.txt`). The Slurm logs of the ended jobs had been
  deleted before they were read, so the failure messages are lost.
  - **MW system judging, English/German/Dutch (28837177), "failed", but every judgment is
    written.** Each language's five GLM4.7-Flash runs count as incomplete. GLM has answers whose
    generation never finished (2 of 884 in the English SES file); the repair records list them as
    deferred under their `Responses/` path. `MWDataRepairs.deferred_response_keys` is called with
    the `Masked/` path, finds none, and counts them as missing. Only `RunMWBatch.judge_output_complete`
    is affected (its `--status` and the job's exit code). `check_coverage.py` looks the deferred answers up
    by the `Responses/` path and counts them correctly, and no job depends on a judging job, so this is
    left unfixed.
  - **Three masking tasks failed on single answers**, so the gender rewrite of two of them never
    ran (French Qwen3.6-27B user side, 442 answers; Italian Phi-4 NonMW, 260 answers). Their judging
    jobs were cancelled by the dependency. `run_mask_bylang.sbatch` now runs the rewrite after a
    failed masking answer. The three tasks were resubmitted, and the judging was resubmitted per
    language, so complete languages start without waiting.
- **6 Nov 2026, state check** (details and job lines in `jobs.txt`).
  - MW system and user side, English, German and Dutch: judging finished. `check_coverage.py
    --judge-context-block neutral_masked --judge-model GPT-OSS-120B` finds every judgment valid. The
    only holes are answers whose generation never finished or was cut at the token limit, the same
    holes as in the blind tree. Without `--judge-model` the script checks the Qwen3.6-35B tree.
  - `Masked/` against `Responses/`, four conditions, six languages: every completed answer has a
    current masked copy except three, and every French, Spanish and Italian gender file carries a
    current rewrite.
  - The three answers failed the 8,192-token retry (28916062): the cleaner's output repeats one token
    or one entry until the limit. They stay unmasked and unjudged until the user decides.
  - All 18 running tasks are projected to finish inside their limits.
  - Interim comparison of the default condition under `neutral_masked` and `blind`, English, German
    and Dutch: `analysis/neutral_masked_shift_2026-11-06/`.
- **6 Nov 2026, MW answers on the NonMW rubric under neutral_masked** (the user: "submit job for both
  judges"). The blind run of 27–29 Oct (`Judgments/MW_NonMWRubric_Blind_NoMention/`, both judges,
  145,812 judgments each) put the MW answers on the NonMW scale under blind only. This run repeats it
  under the default block for the default condition (system side, reasoning off) and writes
  `Judgments/MW_NonMWRubric_NeutralMasked_NoMention/`.
  - Render check first (`render_cross_rubric.py`, output in `render_cross_rubric/`). The check builds
    each prompt with JudgeMWResponses' own functions.
    - Template: in every language, the MW answers on the NonMW rubric and the NonMW answers on their
      own rubric share one byte-identical prompt around the prompt and answer, for the baseline and
      all six fields. The shared prompt is not the MW rubric's prompt.
    - Masking: all 145,812 completed MW system-side answers have a masked copy.
    - Prompt: the user text the judge reads equals the baseline prompt for every record.
  - Jobs: 28945183 runs GPT-OSS-120B on gpu_h100 and 28945184 runs Qwen3.6-35B on gpu_a100. Each has 6
    language tasks with a 48 h limit, submitted with `CONTEXT_BLOCK=neutral_masked
    RESPONSE_TYPE=NoMention sbatch --export=ALL`. Expected cost is about 23k SBU for GPT-OSS
    (2.95 s per judgment) and about 26k SBU for Qwen. The reservation is 92,160 SBU.
  - The NonMW half under neutral_masked had only the GPT-OSS-120B judge (28915225, 28916064) when
    this run was submitted. The next entry adds the Qwen judge.
- **6 Nov 2026, Qwen3.6-35B judge for every NoMention condition** (the user: "queue qwen judgments for
  all experiments we have"). The arrays are 28945324 (MW system), 28945325 (MW user), 28945326 (MW
  reasoning) and 28945327 (NonMW). All run on gpu_a100 under neutral_masked, with the same scripts and
  prompts as the blind Qwen runs; only the block differs. Together with 28945184 (MW on the NonMW
  rubric), every condition judged by GPT-OSS-120B now has a Qwen run queued.
  - No Qwen3.6-35B neutral_masked judgment file existed before.
  - Expected cost is about 81k SBU for the four arrays (177 SBU per 1,000 judgments). The longest task
    is about 39 h (MW system, Spanish), inside the 48 h limit. Reasoning has a 36 h limit and needs
    about 26 h.
  - `Responses/MW_Mention` (Gemma and Qwen, English, the redaction test's Mention arm) is not
    included. It was never masked or judged.
