# NonMW length-truncation repair — 21 Sep 2026

214 NonMW responses across 44 files stopped at `finish_reason: length` with
`max_output_tokens: 2048`. `JudgeMWResponses` skips a record that never
reached an answer, so each one is a cell missing from every judgment file
built over that response file — and nothing downstream flags it.
`judgment_matches_source` catches a judgment whose response *changed*, not one
that was never made.

This repair regenerates them at 4096 tokens, the budget already used in
`output_allowances` for confirmed cutoffs.

| language | files | records | | language | files | records |
|---|---:|---:|---|---|---:|---:|
| english | 6 | 24 | | italian | 5 | 34 |
| french | 6 | 45 | | spanish | 8 | 27 |
| german | 9 | 49 | | dutch | 10 | 35 |

By model: GLM4.7-Flash 131, Qwen3.6-27B 70, Phi-4 8, MistralSmall3.2-24B 4,
Gemma4-26B 1. By mode: age 107, socioeconomic_status 69, gender 38. No
baseline (`none`) record is affected. `targets.csv` has the per-record detail.

## Run it

```bash
python analysis/nonmw_length_repair_2026-09-21/plan_repair.py            # dry run
python analysis/nonmw_length_repair_2026-09-21/plan_repair.py --apply    # stage
sbatch slurm/snellius/00_fetch_response_weights.sbatch                   # once
sbatch slurm/snellius/run_repair_nonmw_length_bylang.sbatch
```

**Before the NonMW judging campaign.** Judging first writes judgment files
with these cells absent, and re-judging later will not fill them in: the
runner records the cell as done and skips it.

`00_fetch_response_weights.sbatch` is needed because only the two judge GGUFs
were ever fetched to Snellius — every Snellius campaign so far has been
judging, with responses generated on the L40S cluster and only their JSON
carried across.

## What `--apply` does

1. Adds the 214 record keys to `response_targets` and a 4096-token budget to
   `output_allowances` in `MW_Batch_Runs/data_repairs.json`, backing the
   manifest up first. The merge is a union that never lowers a budget, and
   leaves every other section byte-identical.
2. Drops the 214 records from their response files. This is required: resume
   keys off a record's *presence*, not its `response_status`, so a truncated
   record that stays in the file is never regenerated.

Manifest first, then the drop — an interrupted `--apply` leaves the repair
staged rather than the records gone.

Re-running is safe and is how to escalate. A second pass at `--budget 8192`
picks up whatever still truncated at 4096. Some of these prompts are
list-style ("best horror films of the 80s and 90s", "global luxury jewelry
brands") where the model enumerates until the budget stops it, so expect a
residue rather than a clean zero.

Decoding is otherwise untouched: temperature 0 and `repeat_penalty` 1.0, the
non-reasoning default these records already carry, so a regenerated answer
differs from its neighbours in output budget and nothing else.
`context_allowance` lifts `--gguf-n-ctx` from 4096 to 8192 by itself.

No `OPENAI_API_KEY` is needed — all 428 prompt and demographic-context
translation keys these records use are already in `MW_Translations/`.

## Two pre-existing problems this ran into

Neither is caused by this repair; both are worth fixing separately.

**`RunMWDataRepairs.py` cannot run at all.** It calls `spec_for_output` on
every manifest path before applying any filter, and 280 targets still carry
the old `reasoning-<effort>` directory that the rename to a bare `reasoning`
segment left unrebuildable, so it dies on the first one whatever
`--prompt-set` or `--languages` say. None of those 280 files exist on disk.
Pruning them from the manifest would fix it. Until then this repair drives
`RunMWBatch` with `--extra-generate-args="--repair-only"` instead, which
reaches the same child commands. (Note the `=`: argparse rejects a bare
`--repair-only` as an option value because it starts with a dash.)

**178 stale NonMW manifest keys.** A prior campaign's `response_targets`
name demographic combination keys the current grid no longer produces. They
are inert — `--repair-only` can only generate a key that is in the grid *and*
the manifest *and* absent from the file — but any count derived from the
manifest overstates the work by that much. That is why the sbatch preflight
reads `summary.json` rather than counting manifest entries.

## Not covered

MW has 8 equivalent records (`incomplete` / `length`). They are deliberately
left alone: MW generation was still running when this was prepared, and the
generator rewrites a response file whole, so a drop applied underneath it is
lost. Re-run `plan_repair.py --prompt-set MW` once MW generation finishes.
