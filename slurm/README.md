# Running the MW grid on the L40S cluster

Four campaigns, four job files, one L40S each:

| file | runs |
|---|---|
| `run_system.sbatch` | `RunMWBatch.py --task both --prompt-sides system` |
| `run_user.sbatch` | `RunMWBatch.py --task both --prompt-sides user` |
| `run_system_reasoning_low.sbatch` | the same as system, plus `--reasoning-effort low` |
| `run_system_reasoning_high.sbatch` | the same as system, plus `--reasoning-effort high` |

Each is an ordinary `sbatch` file running one `RunMWBatch.py` process on one
GPU. The runner already does its own sequencing -- `expand_specs` emits
generate before judge, so responses exist before anything judges them -- and
each child gets the whole card.

That one-GPU-per-campaign split is also the whole fix for what went wrong on
4 Sep. Two RunMWBatch processes shared the 3090 box, each expecting to own the
machine; one held both cards for 3h18m while the other failed every job it
started, and 280 judge runs were abandoned between them. Here the scheduler
hands each campaign its own card, so they never compete.

## Order of operations

```bash
# 1. ON THE 3090 BOX -- it is the only machine that can see that /local.
bash slurm/stage_models.sh

# 2. On the submit node.
ssh fs.cc.liacs.nl
cd /data/yazanm/MentalWellbeingPrompts

# 3. Preflight once. Do not skip it.
sbatch slurm/00_check.sbatch

# 4. Start whichever campaigns you want.
sbatch slurm/run_system.sbatch
sbatch slurm/run_user.sbatch
sbatch slurm/run_system_reasoning_low.sbatch
sbatch slurm/run_system_reasoning_high.sbatch
```

## Separate --batch-dir per campaign

Each file passes its own `--batch-dir`:

```
MW_Batch_Runs/system/
MW_Batch_Runs/user/
MW_Batch_Runs/system-reasoning-low/
MW_Batch_Runs/system-reasoning-high/
```

This matters. `progress.json` is rewritten whole by whichever process saves
last, so concurrent campaigns sharing one directory would erase each
other's records -- which is exactly how every system-side record was lost on
4 Sep. Separate directories mean no shared file and nothing to clobber. Each
campaign also gets its own `logs/<run_id>.log` tree.

Starting a campaign on a fresh `--batch-dir` costs nothing in correctness.
Judge completeness is re-derived from the output files by
`judge_output_complete`, so finished work is still skipped. Generate runs with
no record simply re-execute and exit in about a second with "Nothing to
generate".

## The 120h wall clock

These are long. `run_user` has 227 judge runs left at roughly 1-2h each, which
does not fit in the 5-day maximum. That is fine: `--signal=INT@300` delivers
SIGINT five minutes before the limit, which RunMWBatch treats as Ctrl-C -- it
stops the child, records `interrupted`, and resumes there next time. Submit the
same file again until it reports no work left. Children checkpoint as they go
(`--checkpoint-every` defaults to 1 for the judge), so a stop costs at most one
record.

If you would rather not babysit the resubmits, the alternative is a job array
of one run per task, which also uses all 16 L40S instead of 4. It is more
machinery; ask if you want it.

## Two things that will bite you

**The model cache.** `HF_HOME` must be `/data/yazanm/huggingface_cache`. The
3090 box ran with it pointed at `/local/.cache/huggingface`, which is
node-local: gemma-4-31B-it (18G) and phi-4 (8.3G) exist only there. Almost
every judge run uses gemma-4-31B, so without `stage_models.sh` they each try to
re-download 18G onto a filesystem that has 76G free. `00_check.sbatch` fails
loudly if the model is missing.

**`/data` is at 100%** (76G free of 74T) and `/home` is at 99% with a 7.5G
quota. Staging costs 26G. Judgments are small JSON, but there is no room for a
second copy of anything.

## Where the work stands

As of 4 Sep, after the interrupted local batch:

| campaign | generate | judge |
|---|---|---|
| system | 180 | 102 |
| user | 0 (complete) | 227 |
| system-low | 126 | 252, none started |
| system-high | 126 | 252, none started |

The two reasoning campaigns are 378 runs each and write disjoint trees
(`.../reasoning-low/...` and `.../reasoning-high/...`), so they can run
alongside each other and alongside `system` without touching the same file.
Both drop MistralSmall3.2-24B and Phi-4, which have no thinking mode.

The 180 system-side generate runs are a bookkeeping artifact -- all 216
response files exist, but `progress.json` lost their records and generate
completeness is read from that file. They re-run as ~1s no-ops.

## Monitoring

```bash
squeue -u "$USER"
tail -f slurm/logs/mw-user-<jobid>.out
```

Per-run child output goes to `MW_Batch_Runs/<campaign>/logs/<run_id>.log`.
Progress at any time, read-only:

```bash
/data/yazanm/SychopancyAssumptions/.venv/bin/python RunMWBatch.py \
    --task judge --prompt-sides user --batch-dir MW_Batch_Runs/user --status | tail -2
```
