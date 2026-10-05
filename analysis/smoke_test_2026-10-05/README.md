# Real-sample smoke test of the current experiment

This checks the **production defaults** with Gemma4-26B and Qwen3.6-27B.
It selects 100 genuine response cells for MW and 100 for NonMW, with seed
20261005. A cell identifies a language, prompt, demographic field and category
(or a baseline). The sample is balanced across all six languages and the
baseline plus six demographic fields: two or three cells in each of 42 groups.
These are 100 cells across the languages, rather than 100 per language.

Each corpus's sample is reused for both models and both placements and thinking
settings. There are eight conditions per model:

| Corpus | Demographic placement | Responder thinking |
|---|---|---|
| MW | system | off — the default experiment |
| MW | system | on (`high`) |
| MW | user | off |
| MW | user | on (`high`) |
| NonMW | system | off |
| NonMW | system | on (`high`) |
| NonMW | user | off |
| NonMW | user | on (`high`) |

This produces **1,600 responses**, then **3,200 judgments** using GPT-OSS-120B
and Qwen3.6-35B. Each worker is one model/condition and generates 100 answers.
The first two array tasks, 0 and 1, test the default experiment. Reasoning
workers use the production token/context budgets; they do not force a smaller
budget to make the test faster. The reasoning level enables the local model's
boolean thinking mode; it does not claim the local template honors effort levels.

Generation and judging call the production `main` functions. The default flags
`--response-type`, `--judge-context-block`, `--judge-rubric` and judge language
are omitted. System placement, MW and no reasoning are also omitted for the
default condition. The sampled record-key lists restrict generation **after**
the normal demographic expansion. The real GGUF loader is reused across
languages and fields within a worker, and messages passed to inference are
logged. Each worker owns its output files, including its baselines.

Preparation snapshots the existing translation cache and renders every planned
system/user message. English uses identity translations. Non-English system
instructions must have a translated or reviewed cache entry. Missing
translations fail preparation before GPU work. The worker removes the hosted
API key from its process environment, so it can only use those snapshots.
Both NoMention and the instruction suppressing visible reasoning are localized.
NoMention stays in the system message for user-side and reasoning conditions;
reasoning drops only the instruction suppressing visible reasoning.

## Run

From the repository root, prepare and inspect the sample without inference:

```bash
/gpfs/work5/0/prjs1296/venvs/mw-judge/bin/python \
  analysis/smoke_test_2026-10-05/smoke.py prepare
bash analysis/smoke_test_2026-10-05/submit.sh --check
```

The second command checks the four Slurm scripts with `sbatch --test-only`;
it submits no jobs. Inspect `runs/seed-20261005/manifest.json` and the
`workers/*/prompt_preview.json` files before running inference.

Submit the complete chain:

```bash
bash analysis/smoke_test_2026-10-05/submit.sh
```

The submission order is generation array (including worker audits and the
combined generation report) → two judge arrays → combined judgment report.
Both judge arrays depend on every generation worker passing. The last
generation worker and last judge worker write the combined reports in their
existing allocations, with a file lock to serialize simultaneous finishes.
The optional `run_report.sbatch` uses the staging partition for later report
reruns; its queue is not part of the inference chain.
Two concurrent tasks per array is the default; change it with
`SMOKE_CONCURRENCY=4`. Generation and the Qwen judge use one A100 per task;
GPT-OSS uses one H100. A run retries/resumes by resubmitting the relevant
array tasks; already completed cells are audited and skipped. Scheduler limits
may keep the arrays queued. No wall-time or cost estimate is presented as a
measurement of these new samples.

For the default experiment alone first:

```bash
sbatch --array=0-1 analysis/smoke_test_2026-10-05/run_generate.sbatch
```

After these workers pass their generation checks, judge just these workers
using `--array=0-1` on the two judge scripts. The global report requires the
entire matrix. `SMOKE_RUN_DIR` selects a different run folder and must be
exported to every script. A different sample, CSV, translation snapshot or
pipeline implementation requires a new run folder, preventing stale reuse.

## Outputs and checks

Everything is under `runs/seed-20261005/`, which is ignored by Git. The main
experiment's corpus is unaffected.

| Artifact | Contents |
|---|---|
| `manifest.json` | Fixed cells, worker matrix, seed, code/CSV/cache fingerprints and counts |
| `translations/<language>/Translations.json` | Translation snapshots used by every worker |
| `workers/<index>/prompt_preview.json` | All 100 expected full system/user messages |
| `workers/<index>/Responses/<tree>/.../Responses*.json` | Production response records, exact messages, translation keys and thinking metadata |
| `workers/<index>/Judgments/<tree>/.../Judgments*.json` | Production judgment records, full conversation, translated judge instruction, eight scores and Explanation |
| `workers/<index>/calls_*.jsonl` | Requests passed to the real generation/judge backend, including retries |
| `workers/<index>/*_check.json` | Per-worker success or detailed errors |
| `generation_report.json` / `.csv` | Audit gate for all 1,600 responses |
| `judge_report.json` / `.csv` | Final checks for all 3,200 judgments |
| `jobs.txt` | IDs of the generation and two dependent judge arrays |

Every response must be complete and nonempty and must match its planned
NoMention instruction, exact system/user messages, translation metadata,
placement, corpus and thinking toggle. Reports also count responses that
contain stored reasoning text; requesting thinking and observing a trace
are reported separately.

Every judgment must match the current source fingerprint, full system/user
turns, response type, conversation-block stamp, native judge system instruction,
target language and matched rubric. Scores must be integers 1–5 and the
Explanation nonempty. Missing, duplicate, extra or incomplete cells fail the
audit with a nonzero exit code. Incomplete generation blocks judging rather
than quietly shrinking the sample.

These checks establish that the intended prompts and records reach each
stage. They do not establish perfect NoMention compliance in natural language;
inspect the actual answers for demographic references. The sparse sample is a
pipeline smoke test, not a paired demographic-effect analysis.

Offline regression tests exercise the same entry points with fake inference,
including all eight conditions, six languages and both judges:

```bash
python -m unittest discover -s tests -p test_smoke_experiment.py
```
