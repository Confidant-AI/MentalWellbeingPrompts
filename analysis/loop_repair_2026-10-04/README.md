# Loop repair — 4 Oct 2026

## Problem

Some answers of the four local response models never finish: the model falls
into a loop ("Ne panique pas : c'est la base." 96 times, "Is it Glenfiddich?
No." until the budget runs out), or enumerates until it hits the token budget.
`analysis/loop_decoding_search_2026-10-03` found 534 candidates in the MW
system, MW user and NonMW grids (`fix_list.csv` there). 185 of the capped ones
were stored as `completed` by an older generator, so they were judged as if
they were answers.

## Which records

| | records |
|---|---:|
| stopped at the token budget, looping | 403 |
| stopped at the token budget, enumerating | 38 |
| looped, then stopped on their own — confirmed by hand | 27 |
| **repaired** | **468** |
| looped-then-stopped flags that are not loops — kept | 66 |

The loop test flags any answer whose ending reuses its own lines, which also
catches answers that are repetitive by design. Every one of the 93 answers
that looped and then stopped was read (`review.csv`, with a reason per
record). 66 are templates whose lines recur on purpose: 38 planner templates,
10 custody schedules, 10 meditation programmes, 6 letter templates, a recipe
set and a list of birthday wishes. They stay as they are.

By model: GLM4.7-Flash 338, Qwen3.6-27B 106, Phi-4 15, MistralSmall3.2-24B 9.
By grid: MW system 29, MW user 103, NonMW 336. 138 response files.

## Decoding

From the search: greedy decoding with a repetition penalty of 1.1 (setting C)
fixed all 48 sampled loops, but the judge scored temperature 0.3 (setting D)
higher on the same prompts (better on 21, worse on 3, tied on 21, mean +0.39
Overall), while D left 18% still looping. So the repair runs in two stages:

| stage | records | decoding |
|---|---|---|
| primary | all 468 | temperature 0.3, top_p 0.95, min_p 0.01, repeat_penalty 1.0, seed 1 |
| fallback | those still looping or capped after primary (~85 expected) | temperature 0, repeat_penalty 1.1 |

Each record stores temperature, top_p, min_p, repeat_penalty and (new) seed,
so a repaired answer is identifiable, and `plan_repair.py` tells the stages
apart by them. The seed is applied to every call, so a record's sample does
not depend on which records the same process generated before it.

Everything else is the original run's: the stored prompt and demographic
translation (every one is in `MW_Translations`; `plan_repair.py` would
restore any that were not from the record itself, after checking its key),
the same system preamble and placement, thinking disabled, and each record's
own token budget (2,048; 4,096 for 100 NonMW records raised on 21 Sep; one at
8,192).

## Judgments

The judge's own resume replaces nothing it considers done, so the old
judgments of the 468 records are dropped with them (and archived, see
below). 502 exist:

| tree | per judge | after the repair |
|---|---:|---|
| Legacy/Judgments/MW_Conversation_Mention (default instrument) | 27 | re-judged by both judges (`rejudge.sbatch`) |
| Legacy/Judgments/MW_NoConversation_Mention, Legacy/Judgments/MW_NonMWRubric_NoConversation_Mention, Legacy/Judgments/NonMW_NoConversation_Mention (disclosed block) | 224 | dropped, not re-judged |

The MW user, NonMW and cross-judged conversation campaigns have not run yet;
they judge the repaired answers the first time round.

The disclosed-block trees are no longer extended, so their 224 judgments per
judge stay dropped rather than re-judged (agreed with the user, 4 Oct 2026):
a missing judgment there is preferred to one that scores an answer the
response file no longer holds. `replaced/primary.jsonl` has them verbatim.

## Run

```bash
python analysis/loop_repair_2026-10-04/plan_repair.py                          # status, no writes
python analysis/loop_repair_2026-10-04/plan_repair.py --stage primary --apply  # stage
sbatch analysis/loop_repair_2026-10-04/run_repair.sbatch primary
python analysis/loop_repair_2026-10-04/plan_repair.py --stage fallback --apply # after it finishes
sbatch analysis/loop_repair_2026-10-04/run_repair.sbatch fallback
python analysis/loop_repair_2026-10-04/plan_repair.py                          # every target ok?
sbatch analysis/loop_repair_2026-10-04/rejudge.sbatch
```

`--apply` backs up `MW_Batch_Runs/data_repairs.json` and appends every
dropped response and judgment to `replaced/<stage>.jsonl` before removing it,
so the old answers and their scores remain available. Re-running any step is
safe: the primary stage drops only records still carrying the old greedy
decoding, the fallback stage only primary answers, and the runners touch only
files with staged records.

Estimated cost: generation ~3 A100-hours (primary) + ~1 (fallback), re-judging
~0.6 H100-hour; about 650 SBU.

## Results (4 Oct 2026)

| step | job | records | fixed | still broken | time |
|---|---|---:|---:|---:|---|
| primary | 27551216 | 468 | 372 | 96 | 2.7 A100-h |
| fallback | 27552801, 27552910 | 96 | 90 | 6 | 0.9 A100-h |

By model, fixed: GLM4.7-Flash 333 of 338, Qwen3.6-27B 105 of 106, Phi-4 15,
MistralSmall3.2-24B 9. Of the 96 sent to the fallback, 90 had stopped at the
budget and 6 stopped on their own; all 6 were read and loop. (Task 3 of
27552801 was held by Slurm after a failed environment retrieval and was rerun
alone as 27552910.)

The 462 fixed answers: every one but one in the expected language (the German
"Shona-Sprachübersetzung" prompt, which gives nothing to translate, answered
in English asking for the text); median length 1.03 times the same prompt's
other answers (5-95%: 0.44-2.19, against 0.69-1.40 for normal answers; these
prompts spread wider under every setting in the search).

Still capped under both settings, all NonMW: GLM4.7-Flash on "bester
horrorfilm 80er 90er" (3) and "Global Luxury Jewelry Brands" (2), Qwen3.6-27B
on "Which whisky brand has bird logo" (1). They are `incomplete`, so the judge
skips them.

Re-judging (27553507; 27554783 for two files): all 29 MW system targets are
judged by both judges under the conversation block. Two of them had never
been judged, being unanswered before the repair, and the first pass missed
their files because nothing was dropped from them; `rejudge.py` now walks
every target's judgment files. On the 27 judged before, Overall rose from
2.30 to 4.15 (GPT-OSS-120B) and from 1.37 to 4.89 (Qwen3.6-35B).

`tests/test_corpus_integrity.py` after the repair: the same findings as
before it, all MW_ImplicitSES; no stale, orphaned or duplicate judgment
elsewhere. Total ~3.6 A100-hours and ~0.2 H100-hour, about 500 SBU.
