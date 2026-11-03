#!/bin/bash
# ---------------------------------------------------------------------------
# Redaction within experiment, cleaning (clean.py) with Gemma4-31B, one A100 per
# shard. TYPE picks the answers; the shard count is fixed at 4, so a
# resubmitted task (--array=<i>) keeps its shard.
#
#   TYPE=NoMention sbatch --time=07:00:00 --export=ALL analysis/redaction_within_2026-10-31/clean.sbatch
#   TYPE=Mention sbatch --dependency=afterok:<generation jobs> --time=08:00:00 --export=ALL \
#       analysis/redaction_within_2026-10-31/clean.sbatch
#
# The preflight (clean.py --dry-run) checks every answer and loads no model;
# for Mention it stops unless each answer matches its NoMention twin in all but
# the NoMention sentence. The run exits non-zero when a call failed or an
# answer of its shard is unfinished, so a dependent judging job does not start.
# HF_HUB_OFFLINE=1 pins the cached GGUF. Writes cleaning/<TYPE>/shard_<i>.jsonl.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-within-clean
#SBATCH --array=0-3
#SBATCH --partition=gpu_a100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=18
#SBATCH --mem=120G
#SBATCH --time=08:00:00
#SBATCH --signal=INT@300
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
: "${TYPE:?set TYPE=NoMention or TYPE=Mention}"
EXP=analysis/redaction_within_2026-10-31
SHARDS=4
SELECT=(--type "$TYPE" --shard "${SLURM_ARRAY_TASK_ID:-0}" --of "$SHARDS")
export HF_HUB_OFFLINE=1

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  type=${TYPE}  select=${SELECT[*]}  offline=${HF_HUB_OFFLINE}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader

"$VENV/bin/python" "$EXP/clean.py" "${SELECT[@]}" --dry-run
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" "$EXP/clean.py" "${SELECT[@]}"
