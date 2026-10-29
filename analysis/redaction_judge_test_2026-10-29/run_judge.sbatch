#!/bin/bash
# ---------------------------------------------------------------------------
# Redaction and neutral-note test (run_judge.py): GPT-OSS-120B, one H100 per shard.
#   ~10,300 unique judgments split over 4 shards, ~2.1 h each at the 29 Sep
#   rate of ~2.9 s per judgment; ~1,600 SBU actual at 192 SBU per H100-hour.
#   Run `python run_judge.py --dry-run` first: it prints the real count.
#
#   pilot (one task, the pilot subset, about an hour):
#     sbatch --array=0 --time=01:30:00 --export=ALL,PILOT=1 analysis/redaction_judge_test_2026-10-29/run_judge.sbatch
#   full run (4 tasks; resumes the pilot's judgments):
#     sbatch analysis/redaction_judge_test_2026-10-29/run_judge.sbatch
#
# Task index -> shard. Shards hold whole (part, model, prompt) groups, so a
# task that stops early still leaves complete comparisons. Writes
# analysis/redaction_judge_test_2026-10-29/judged/shard_<i>.jsonl; a rerun
# resumes. Then: python analysis/redaction_judge_test_2026-10-29/analyze.py
# Directives as analysis/judge_instructions_2026-09-29/run_test.sbatch, whose
# header explains them; the wall time is short on purpose, since SURF's
# budget-overview reserves 4x the billed rate for the whole requested time
# (analysis/slurm_budget_2026-10-21/REPORT.md).
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-redaction-test
#SBATCH --array=0-3
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=03:30:00
#SBATCH --signal=INT@300
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
JUDGE="${JUDGE:-GPT-OSS-120B}"  # sbatch --export=ALL,JUDGE=Qwen3.6-35B for the second judge
TEST=analysis/redaction_judge_test_2026-10-29
if [[ "${PILOT:-0}" == 1 ]]; then
  SELECT=(--pilot --shard 0 --of 1)
else
  SELECT=(--shard "${SLURM_ARRAY_TASK_ID:-0}" --of 4)
fi

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  judge=${JUDGE}  select=${SELECT[*]}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram

# Preflight: builds the plan, checks every rendered prompt, prints counts. Loads no model.
"$VENV/bin/python" "$TEST/run_judge.py" --dry-run --judge "$JUDGE" "${SELECT[@]}"
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" "$TEST/run_judge.py" --judge "$JUDGE" "${SELECT[@]}"
