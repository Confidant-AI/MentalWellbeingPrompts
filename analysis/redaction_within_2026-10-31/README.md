# Redaction at full scale, within comparisons — 31 Oct 2026

**Status.** Done (2 Nov 2026). Results below; `REPORT.md` has every table. Design choices are
the user's (31 Oct 2026).

## Results

Counts are over directed findings: one per model × side × pair × metric, 1,024 tests per arm
(2 models × 2 sides × 32 pairs × 8 metrics). A gap is category A's score minus category B's on the
same prompt, averaged over the kept prompts. Gaps use the 1–5 scale.

**Q1. Redacted NoMention instead of production: findings keep their direction, and more appear.**
- No finding flips direction (0 of 1,024). 90 of production's 123 findings appear in B too.
  33 disappear, and 79 are new. On Overall, production has 9 findings and B has 19, with 5 shared.
- **The prompt alone (A → B′)** adds 65 findings and loses 31. `neutral_masked` scores lower than
  `blind`, so fewer answers sit at the ceiling: Overall 5 in 77% of system-side answers against 82%
  under `blind`, and 72% of user-side answers against 77%. A lower ceiling leaves more room to
  detect a gap.
- **Masking alone (B′ → B)** matters on the user side only. There it edits 24% of NoMention answers;
  on the system side, 1%. It adds 27 findings and loses 15.
  - Its cost is uneven across categories. Christian answers are edited more often (63% on the user
    side) than No-religion answers (42%).
  - That unevenness creates religion gaps. Qwen user side, Christianity vs No religion, Overall:
    +0.027 raw, −0.168 masked.

**Q2. Under the same Redacted pipeline, Mention and NoMention answers give different findings.**
- B has 169 findings and C has 382. 243 appear only with Mention, and 1 is opposite. 205 of 1,024
  pair gaps shift (q < .05). On Overall: 19 against 53, with 32 shifts of 128.
- **The difference is in the answers, not the masking.** Raw against raw (B′ → C′, run on 2 Nov in
  the scratchpad with the same steps) gives 157 against 353 findings and 176 shifts.
- **The main gaps, Overall, Mention against NoMention:**
  - SES, low vs high: +0.21 to +0.33 in every model × side, against +0.04 to +0.13. Answers to
    high-SES users score lower when the responder may mention SES.
  - Gemma, user side: bachelor's vs graduate degree +0.31 against +0.03; 45–54 vs 65+ −0.14
    against +0.05; married vs single +0.09 against −0.12 (the one opposite finding).
- **Masking Mention answers (C′ → C)** again adds religion gaps. On the system side it edits 60% of
  Christian answers and none of the No-religion ones. Gemma system, Christianity vs No religion:
  −0.045 raw, −0.177 masked.

**Reading.**
- The NoMention instruction changes the demographic effects. Without it, the responders tailor and
  name the trait more, and the blind judge scores the answers for high-SES, graduate-educated and
  older users lower.
- Masking removes explicit references, not tailoring, so it does not bring Mention answers in line
  with NoMention ones.
- This design cannot tell whether the Mention gaps are real quality differences or a blind judge
  marking down tailoring it cannot verify. A judge shown the user's statement (`informed`) would
  separate the two.
- Limits: two models, English, one judge. There is no re-run noise floor (the user's call): a
  re-run of the judge changes at least one score in 16% of records.

## Questions

The production results come from NoMention answers judged by the `blind` prompt. The redaction
test (`analysis/redaction_judge_test_2026-10-29/`) settled three points:
- A masked mention costs what a neutral sentence costs (P2 under `neutral_masked`: −0.025 Overall).
- A judge note does not stop the penalty for an unmasked mention (P1 `neutral`: −0.235).
- The production `blind` prompt penalizes an unmasked mention most (P1 `blind`: −0.415).

Its pipeline test used 100 records and the delta comparison, and it was inconclusive. Two
questions remain, to be answered on full data with the within comparison the results use:

| | Question | Comparison |
| --- | --- | --- |
| Q1 | How much do the findings change if NoMention answers are masked and judged by `neutral_masked` instead of `blind`? | A → B |
| Q2 | With both masked and judged by `neutral_masked`, do Mention answers give the same findings as NoMention answers? | B → C |

## Design

**Scope.** English, MW prompts, reasoning off. Gemma4-26B and Qwen3.6-27B. System and user side,
baselines included: 221 + 4,641 + 4,641 = 9,503 answers per model and response type.

**Arms.**

| Arm | Answers | Text judged | Judge prompt | Judgments |
| --- | --- | --- | --- | --- |
| A | NoMention, stored | raw | `blind` | production, `Judgments/MW_Blind_NoMention/` (reused) |
| B | NoMention, stored | masked | `neutral_masked` | new |
| B′ | NoMention, edited answers only | raw | `neutral_masked` | new |
| C | Mention, generated fresh | masked | `neutral_masked` | new |
| C′ | Mention, edited answers only | raw | `neutral_masked` | new |

An answer the cleaner leaves unchanged has the same raw and masked text, so B and C already hold
its raw judgment. B′ and C′ add the raw judgment of the edited answers. A → B′ is then the effect
of the prompt alone, and B′ → B the effect of masking alone.

**Fresh Mention answers.** `slurm/run_generate_bylang.sbatch` with `RESPONSE_TYPE=Mention` writes
`Responses/MW_Mention/<model>/english/`. Everything but the instruction matches the stored
NoMention answers:
- the same code: no commit on the generation path changed generation after 6 Oct;
- the same weights: the cached GGUFs are the Hub's current revisions, sha256 checked;
- the same llama-cpp-python 0.3.35, installed 13 Sep, before the NoMention answers of 13 Oct
  (system side) and 18 Oct (user side);
- the same decoding: greedy, 2,048 tokens, `n_ctx` 4,096.

The two prompts differ by the NoMention sentence alone (`preview_prompts.txt`).

**Cleaning.** Gemma4-31B through the redaction test's `sanitize.py`, unchanged: the prompt, up to
3 rounds, and the two `apply()` fallbacks. Every answer of every arm is cleaned, baselines included.

**Judging.** GPT-OSS-120B with the production settings: temperature 0, reasoning off, JSON grammar,
1,024 output tokens, `n_ctx` 8,192. The prompt is `neutral_masked` from the redaction test's
`versions.py`. The judge reads the bare prompt and the response. It sees no system message and no
demographic sentence, on the user side too (`preview_prompts.txt`).
- The production `blind` prompt, rebuilt for 600 records, is byte-identical to the test's.
- Re-judged, those 600 records got the same eight scores in 84% of cases, with a mean shift of
  −0.02 Overall. That is the judge's run-to-run variation; no separate noise arm is run (the
  user's call).

## Analysis

The within comparison of `analysis/unified_results/`, on one model × side × field × metric (the
cell; English only):
1. **Findings per arm.** For each pair of categories, in `CATEGORIES` order (A is the earlier
   category), take the per-prompt gap. Run a Wilcoxon signed-rank test, then BH within the cell
   over the field's pairs. q < .05 is a directed finding. Prompts in the field's contradiction
   census are dropped, as in `unified_results`.
2. **Agreement.** Each model × side × pair × metric is significant in both arms in the same
   direction, in one arm only, in opposite directions, or in neither.
3. **Gap shift.** Per prompt, take the gap in one arm minus the gap in the other. Run a Wilcoxon
   test, then BH within the cell.

Comparisons: Q1 is A → B, split into A → B′ (prompt) and B′ → B (masking). Q2 is B → C, with
C′ → C (masking of Mention answers). Each table shows the edit rate per category and arm beside
it, because masking reaches some categories more than others.

## Stages and cost (estimates)

| Step | GPU | GPU-hours | SBU |
| --- | --- | ---: | ---: |
| Generate Mention: 9,503 answers per model, Gemma 5 s and Qwen 13 s per answer | A100 | 47.5 | 6,100 |
| Clean 38,012 answers: about 45,600 calls at 2.3 s | A100 | 29 | 3,700 |
| Judge B, B′, C, C′: about 44,500 judgments at 2.95 s | H100 | 36.5 | 7,000 |
| Total | | | ~16,800 |

- **Generation** runs as 4 submissions, model × side (the baseline goes with the system side),
  English only: Gemma about 7 h each, Qwen about 17–18 h each.
- **NoMention** cleaning and judging run while the generation runs. Mention cleaning and judging
  follow it.
- **Rates.** Generation rates are from the job file's header. The cleaning rate is from the
  redaction test's full run, and the judging rate from its judge run. Calls per answer assume
  1–2% (system) and about 16% (user) NoMention answers with a reference, and 20–30% Mention
  answers.

## Outside this folder

- `Responses/MW_Mention/Gemma4-26B/english/` and `.../Qwen3.6-27B/english/` are a new tree in a
  tracked directory. They stay untracked until committed. `unified_results` reads NoMention only
  (`common.RESPONSE_TYPE`). Deleting the tree reverts it.
- Job logs go to `slurm/logs/`, run logs to `slurm/logs/runs/`. An answer capped at 2,048 tokens
  is staged in `MW_DataRepairs/escalations/` and reopened at double the budget on resubmission,
  as for NoMention. The stored NoMention answers of these models had none.
- `Judgments/` and the production code are not changed.

## How to run

Every job sets `HF_HUB_OFFLINE=1`, so it loads the cached GGUFs and never a newer revision. Each
stage starts only when the one before it exited 0. A failed check therefore stops the chain, and
`--kill-on-invalid-dep=yes` cancels the jobs that waited on it.

```bash
E=analysis/redaction_within_2026-10-31
# Mention answers: 4 submissions, model x side, English only (array index 0)
HF_HUB_OFFLINE=1 RESPONSE_TYPE=Mention MODELS=Gemma4-26B PROMPT_SIDES=system \
  sbatch --array=0 --time=12:00:00 --export=ALL slurm/run_generate_bylang.sbatch      # and PROMPT_SIDES=user
HF_HUB_OFFLINE=1 RESPONSE_TYPE=Mention MODELS=Qwen3.6-27B PROMPT_SIDES=system \
  sbatch --array=0 --time=30:00:00 --export=ALL slurm/run_generate_bylang.sbatch      # and PROMPT_SIDES=user
TYPE=NoMention sbatch --time=07:00:00 --export=ALL $E/clean.sbatch                    # 4 shards
TYPE=NoMention sbatch --dependency=afterok:<clean NoMention> --kill-on-invalid-dep=yes \
  --time=05:00:00 --export=ALL $E/judge.sbatch                                        # 6 shards
TYPE=Mention sbatch --dependency=afterok:<the 4 generation jobs> --kill-on-invalid-dep=yes \
  --time=08:00:00 --export=ALL $E/clean.sbatch
TYPE=Mention sbatch --dependency=afterok:<clean Mention> --kill-on-invalid-dep=yes \
  --time=06:00:00 --export=ALL $E/judge.sbatch
# when every judging task is done (system python3 with an openai stub; see the redaction test's Run log):
PYTHONPATH=<stub dir> python3 $E/analyze.py
```

A task stopped by the wall clock resumes when resubmitted with `--array=<i>` and the same `TYPE`.
A generation job that leaves an answer capped at 2,048 tokens exits 1. Resubmitting it reopens
the answer at double the budget. The Mention cleaning and judging then have to be submitted again.

## Files

| File | Role |
| --- | --- |
| `design.py` | paths, the answers (`load_items`) and their checks, including Mention–NoMention parity |
| `clean.py`, `clean.sbatch` | cleaning with the redaction test's `sanitize.py`: `cleaning/<type>/shard_*.jsonl` |
| `judge.py`, `judge.sbatch` | the plan (masked; raw for edited answers) and the judging: `judged/<type>/shard_*.jsonl` |
| `analyze.py` | steps 1–3 and edit rates: `REPORT.md`, `findings.csv`, `agreement.csv`, `shifts.csv`, `edits.csv`, `prompts_kept.csv` |
| `selftest.py` | the real loops with a fake cleaner and judge, and planted effects through the analysis |
| `jobs.txt` | the submitted job ids |
| `preview_prompts.txt` | generation messages (NoMention, Mention; both sides) and the `neutral_masked` judge prompt for one real record |

## Run log

### 31 Oct 2026, checks before submission

- **Repo and queue.** The local main equalled origin/main (`2de0e1d4`). No job was queued.
- **Weights.** The cached GGUFs of Gemma4-26B, Qwen3.6-27B, Gemma4-31B and GPT-OSS-120B resolve
  with `HF_HUB_OFFLINE=1`, through the generator's and the judge's download functions. The two
  response models' files equal the Hub's current sha256. Both GPT-OSS-120B snapshots point to one
  blob.
- **Generation.** The dry runs and `--status` list 7 runs (the baseline and six fields) for each
  system-side submission and 6 for each user-side one, all pending. No Mention tree existed.
- **Parity.** For all 19,006 NoMention records, `design.mention_system_message` equals the system
  message `GenerateMWPromptResponses.model_messages` builds for Mention. The user message is
  unchanged. `load_items("NoMention")` passed every check.
- **Production judgments (arm A).** All 19,006 answers of the two models have a completed `blind`
  judgment whose stored text equals the current answer.
- **Self-test.** `selftest.py` passed twice.
  - Part 1: the real loops with a fake cleaner and judge. 9,682 of 9,682 planned judgments were
    made, and each stored `prompt_sha1` equals the prompt received.
  - Part 2: every planted effect was recovered. Masking alone is exactly zero where nothing was
    edited. The false-positive rate of step 3 is 1.4%.
- **A fix before submission.** `clean.sbatch` first piped the preflight into `head -1`. Under
  `set -o pipefail` that would have ended every cleaning task, so the pipe was removed.
- **Budget.** `budget-overview`: 548,822 SBU left for dispatch, nothing queued. The chain's inflated
  reservation is about 124,000 SBU at most.

### 31 Oct 2026, submitted

| Job | Stage | Waits for |
| --- | --- | --- |
| 28791487 | generate Mention, Gemma4-26B, system (with the baseline) | — |
| 28791488 | generate Mention, Gemma4-26B, user | — |
| 28791489 | generate Mention, Qwen3.6-27B, system (with the baseline) | — |
| 28791490 | generate Mention, Qwen3.6-27B, user | — |
| 28791491 | clean NoMention (4 shards) | — |
| 28791492 | judge NoMention (6 shards) | 28791491 |
| 28791493 | clean Mention (4 shards) | 28791487–28791490 |
| 28791494 | judge Mention (6 shards) | 28791493 |

- The two Gemma jobs started at once on gcn69. Their first log lines read `language=english
  type=Mention`, with the right side and model, and 7 and 6 runs planned.
- The first 25 Mention records of each Gemma job (baseline; user-side gender) pass the parity
  checks. None is identical to its NoMention twin. The job logs show no Hub request, so offline
  mode holds.
- Within 8 minutes all 8 tasks without a dependency were running, each with the right first log
  line.
  - Qwen generation: `type=Mention`, the right side, 7 and 6 runs.
  - NoMention cleaning: `type=NoMention`, shards 0–3 of 4 holding 4,690 + 4,773 + 4,869 + 4,674
    answers, `offline=1`, and the same answer fingerprint `1b4ae61c…`.
- Cleaning started at 1.5 s/call. The first fallback masked "your cycle" in a female user's
  system-side answer, whose quote did not match the text exactly.

### 2 Nov 2026, finished and analysed

- **Every task completed with exit code 0.** No cleaning call or judgment failed, and the logs hold
  no retry line. No Mention answer reached the 2,048-token cap.

  | Stage | Wall time per task | Total |
  | --- | --- | --- |
  | Generation | Gemma 8.1 and 8.2 h; Qwen 18.3 and 18.9 h | 53.5 A100-h |
  | NoMention cleaning | 3.2–3.4 h | 13.1 A100-h |
  | Mention cleaning | 6.4–7.0 h, under the 8 h limit | 27.1 A100-h |
  | NoMention judging | 3.0 h | 18.3 H100-h |
  | Mention judging | 3.8 h | 22.6 H100-h |

  About 19,800 SBU in all, against the estimate of 16,800. Mention cleaning and judging took
  longer than estimated because 60% of user-side Mention answers were edited.
- **Data.** `analyze.py` loaded all 19,006 Mention answers, and every one passed the parity checks
  against its NoMention twin. No planned judgment is missing. All 19,006 production judgments are
  usable.
- **Edits.** NoMention: 96 system-side and 2,253 user-side answers edited. Mention: 1,651 and
  5,563. 104 answers are unconverged after 3 rounds, 88 of them user-side Mention answers.
