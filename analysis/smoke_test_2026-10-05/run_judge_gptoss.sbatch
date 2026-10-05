#!/bin/bash
# Run only after the generation audit passes. One worker per response task.
#SBATCH --job-name=mw-smoke-judge-gptoss
#SBATCH --array=0-15%2
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=02:00:00
#SBATCH --signal=INT@300
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err
set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
JUDGE=GPT-OSS-120B
load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"
SMOKE_RUN_DIR="${SMOKE_RUN_DIR:-$REPO/analysis/smoke_test_2026-10-05/runs/seed-20261005}"
require_judge_vram
srun --gres=gpu:1 "$VENV/bin/python" analysis/smoke_test_2026-10-05/smoke.py judge \
    --run-dir "$SMOKE_RUN_DIR" --worker "${SLURM_ARRAY_TASK_ID:?}" --judge "$JUDGE"
