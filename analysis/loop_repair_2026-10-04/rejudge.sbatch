#!/bin/bash
# ---------------------------------------------------------------------------
# Loop repair, judging: complete the judgment files whose judgments of the
# replaced answers plan_repair.py dropped, with both judges in turn. Submit
# after the fallback generation stage has finished:
#
#   sbatch analysis/loop_repair_2026-10-04/rejudge.sbatch
#
# Conversation tree only (rejudge.py's default): 29 records per judge in 13
# files. Each file reloads the judge (~1.5 min for GPT-OSS-120B), so about
# 35 min in all; 2 h leaves room.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-loop-repair-judge
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=02:00:00
#SBATCH --signal=INT@300
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_JOB_ID}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram
for JUDGE in GPT-OSS-120B Qwen3.6-35B; do
    # --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
    srun --gres=gpu:1 "$VENV/bin/python" analysis/loop_repair_2026-10-04/rejudge.py \
        --judge "$JUDGE" --python-bin "$VENV/bin/python"
done
