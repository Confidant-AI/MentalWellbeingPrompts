# Slurm budget investigation — 21 October 2026

The account has sufficient SBU for the current six-language job at Slurm's
requested billing rate. SURF's installed `budget-overview` instead estimates
each task as a whole four-GPU node, inflating the maximum cost fourfold.
A second defect makes its JSON dispatch result include all queued work.
These are confirmed calculation defects and a strong explanation for the
recent budget cancellations. The exact cancellation path needs SURF's
controller/compute-node prolog logs, which were unavailable on the login node.

## Account and job evidence

Account `ulsr72125`, user `myazan1`, budget `2312140_26/L1/35`:

- Initial allocation: **660,000 SBU**.
- Used: **528,500:22 SBU**; remaining: **131,499:37 SBU** (hours:minutes).
- Expiry: **31 December 2026**; excess usage is disabled.
- Both `gpu_a100` and `gpu_h100` are enabled.
- At capture there were no running jobs or unregistered completed jobs since
  the accounting snapshot at 20 October 23:59:59. Daily accounting lag therefore
  does not explain the current discrepancy.

Job **28418042**, `mw-judge-rsn-gptoss`, has six tasks, one per language,
requesting one H100, 16 CPUs and 180 GB each, for at most 36 hours per task.
`scontrol` reports `billing=192`, `Exclusive=NO`, and an administrative
comment of `shared=1,cpu=16,node=1`. It was **PENDING, reason Priority** at
capture, so the current wait is a queue-priority wait; it has not yet passed
the start-time budget check.

| Current array | Slurm request | SURF budget estimate |
|---|---:|---:|
| Rate per language task | 192 SBU/hour | 768 SBU/hour |
| Maximum per task, 36 hours | 6,912 SBU | 27,648 SBU |
| Maximum across six tasks | **41,472 SBU** | **165,888 SBU** |
| Remaining less maximum | +90,027:37 SBU | **−34,388:23 SBU** |

The current maximum is a reservation estimate, not an estimate of the time
needed to finish the experiment. Regular jobs are charged for their actual
allocated runtime, as explained in [SURF's shared usage accounting guide](https://servicedesk.surf.nl/wiki/spaces/WIKI/pages/300974114/Shared%2Busage%2Baccounting).

The earlier start failures are explicitly recorded in Slurm's administrative
comments, which are more informative here than its generic `Reason` field:

| Array | Submitted | Campaign | Result across six tasks |
|---|---|---|---|
| 28275741 | 19 October | GPT-OSS user, 48h | `CANCELLED by 0`, `reason=budget`, 0s runtime |
| 28275753 | 19 October | GPT-OSS reasoning, 36h | Same |
| 28275769 | 19 October | GPT-OSS reasoning retry, 36h | Same |
| 28356524 | 20 October | Qwen user, 48h | `CANCELLED by 0`, `reason=budget`, 1s runtime |

By comparison, Qwen reasoning array 28278062, also split into six language
tasks but requesting 36h on A100, ran on 19–20 October. Its maximum estimate
under the same defective calculation is approximately 110,592 SBU.
Splitting by language therefore does not inherently prevent execution.

## Confirmed defects in the installed SURF tool

1. **The `squeue` calculation confuses oversubscription with node exclusivity.**
   In `/usr/hpc/bin/budget-overview`, `process_jobs` sets the calculation's
   `shared` flag true only when `squeue`'s `oversubscribe` field is `OK`.
   Our jobs report `NO`, despite `Exclusive=NO` and the site's `shared=1`
   annotation. `calculate_cost` then substitutes all 64 H100-node CPUs for
   the requested 16 CPUs: 64 × 12 = 768 SBU/hour. On A100 it substitutes
   72 CPUs for 18, causing the same fourfold overestimate. This directly
   reproduces the live `budget-overview --details` result. Slurm documents
   that [oversubscription does not encode exclusivity](https://slurm.schedmd.com/squeue.html).

2. **JSON dispatch mode returns the submission balance.**
   The tool calculates a dispatch balance excluding pending jobs, and a
   submission balance including pending jobs. Its ordinary `--dispatch`
   check correctly passes while everything is pending. But the `--dispatch
   --json` branch prints `submit_balance`, returning `-123798174` SBU-seconds
   (−34,388:23 SBU) for the same job. A caller that checks that JSON balance
   can reject dispatch even though the ordinary dispatch check passes.

The first defect can also inflate dispatch estimates for newly allocated jobs
visible through `squeue` before `sacct` catches up. Once processed through the
`sacct` path, this tool uses partial-node CPU counts by default. Consequently,
the calculation defect is not evidence that all completed jobs were actually
charged four times too much.

SURF documents that [budget-overview supplements central accounting with live
Slurm jobs](https://servicedesk.surf.nl/wiki/spaces/WIKI/pages/300974118/Getting%2Baccount%2Band%2Bbudget%2Binformation).
Its installed help also identifies it as a check used by the job prolog.
We could inspect the login-node tool but not the configured prolog scripts
(`/etc/slurm/scripts/prolog_job.sh` and `prolog_slurmctld.sh`, absent here).
Whether the failing prolog uses JSON or sees the inflated active-job estimate
remains unconfirmed.

## Practical options

The durable fix belongs to SURF: determine shared-node billing from actual
exclusivity/site allocation metadata and billing TRES, and return
`dispatch_balance` in JSON dispatch mode. Changing language handling inside
`RunMWBatch.py` would not repair either defect.

Pending that fix, shorter requests or smaller batches can keep the inflated
maximum within the account balance. These examples assume **no other queued
or active work consumes the same budget**:

| H100 request | Correct maximum | Inflated maximum |
|---|---:|---:|
| Six tasks × 24h | 27,648 SBU | 110,592 SBU |
| Four tasks × 36h | 27,648 SBU | 110,592 SBU |
| Three tasks × 48h | 27,648 SBU | 110,592 SBU |

All three fit the present 131,499:37 SBU balance, even under the faulty
calculation. The existing six-task × 36h request already makes the tool's
submission balance negative; adding another array alongside it would worsen
that calculation. A workaround must shorten or replace that request first.

For the existing pending array, a candidate action is:

```bash
# Reduces this array's requested walltime; NOT executed in this investigation.
scontrol update JobId=28418042 TimeLimit=24:00:00
budget-overview --overview --details -p gpu_h100
```

Verify the walltime on all six elements after any change. The repository's
runner resumes from saved output, so shorter jobs can continue in a later
submission, although they may need more submissions to finish. These are
calculation-based workarounds; no new job was launched to validate them.

An array throttle such as `--array=0-5%3` still leaves all six tasks queued.
It can reduce active-job exposure but does **not** reduce the total queued
estimate returned in the defective JSON dispatch mode. Splitting actual task
indices into smaller submissions reduces that total; a throttle alone does
not guarantee a fix.

The budget section in `slurm/README.md` also contains historical figures
(160,000 initial SBU and a September balance). Those figures are stale;
they do not control scheduler eligibility.

## Reproduction and support handoff

Raw command outputs, timestamps, commands and the installed tool's source hash
are in `evidence/`. Reproduce the live discrepancy with:

```bash
budget-overview --overview --details -p gpu_h100 -j 28418042_0
scontrol show job 28418042
squeue --array -u myazan1 --Format=jobarrayid,numcpus,oversubscribe,admin_comment:90
budget-overview --dispatch --details -p gpu_h100 -j 28418042_0
budget-overview --dispatch --json -p gpu_h100 -j 28418042_0
/usr/bin/python3 analysis/slurm_budget_2026-10-21/reproduce_budget_estimate.py
```

Suggested support message, prepared only; not sent:

> Account ulsr72125 / budget 2312140_26/L1/35 has 131,499:37 SBU remaining.
> Six-task H100 array 28418042 requests billing=192 per task for 36h, maximum
> 41,472 SBU. budget-overview estimates 27,648 SBU per task / 165,888 total.
> Its squeue path interprets OverSubscribe=NO as exclusive despite
> Exclusive=NO and AdminComment shared=1, multiplying the estimate by four.
> Also --dispatch --json returns the negative submit_balance while ordinary
> --dispatch passes. Arrays 28275741, 28275753, 28275769 and 28356524 were
> cancelled by UID 0 with AdminComment reason=budget at launch. Please check
> the deployed prolog's budget-check path and correct both calculations.

No Slurm jobs were submitted, cancelled, requeued or updated, and no campaign
scripts or experiment outputs were changed during this investigation.
