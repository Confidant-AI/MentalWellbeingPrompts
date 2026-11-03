#!/bin/bash
# ---------------------------------------------------------------------------
# Redaction within experiment, judging (judge.py) with GPT-OSS-120B under
# neutral_masked, one H100 per shard. TYPE picks the answers; the shard count is
# fixed at 6, so a resubmitted task (--array=<i>) keeps its shard.
#
#   TYPE=NoMention sbatch --dependency=afterok:<NoMention cleaning> --time=05:00:00 --export=ALL \
#       analysis/redaction_within_2026-10-31/judge.sbatch
#   TYPE=Mention sbatch --dependency=afterok:<Mention cleaning> --time=06:00:00 --export=ALL \
#       analysis/redaction_within_2026-10-31/judge.sbatch
#
# The preflight (judge.py --dry-run) needs every answer cleaned, builds the plan
# and checks every rendered prompt; it loads no model. The run exits non-zero
# when a judgment failed. HF_HUB_OFFLINE=1 pins the cached GGUF.
# Writes judged/<TYPE>/shard_<i>.jsonl.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-within-judge
#SBATCH --array=0-5
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=06:00:00
#SBATCH --signal=INT@300
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
: "${TYPE:?set TYPE=NoMention or TYPE=Mention}"
JUDGE=GPT-OSS-120B
EXP=analysis/redaction_within_2026-10-31
SHARDS=6
SELECT=(--type "$TYPE" --shard "${SLURM_ARRAY_TASK_ID:-0}" --of "$SHARDS")
export HF_HUB_OFFLINE=1

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  type=${TYPE}  judge=${JUDGE}  select=${SELECT[*]}  offline=${HF_HUB_OFFLINE}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram

"$VENV/bin/python" "$EXP/judge.py" "${SELECT[@]}" --judge "$JUDGE" --dry-run
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" "$EXP/judge.py" "${SELECT[@]}" --judge "$JUDGE"
