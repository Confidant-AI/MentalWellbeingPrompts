#!/bin/bash
# 100 cells x two models x eight conditions; each task reuses one real GGUF.
# Prepare first with smoke.py prepare. Tasks 0-1 are the default experiment.
# sbatch --array=0-1 run_generate.sbatch     # default experiment first
# sbatch --array=0-15%2 run_generate.sbatch # every condition
# Defaults and token budgets come from the production generator.
#SBATCH --job-name=mw-smoke-generate
#SBATCH --array=0-15%2
#SBATCH --partition=gpu_a100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=18
#SBATCH --mem=120G
#SBATCH --time=06:00:00
#SBATCH --signal=INT@300
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err
set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"
SMOKE_RUN_DIR="${SMOKE_RUN_DIR:-$REPO/analysis/smoke_test_2026-10-05/runs/seed-20261005}"
echo "worker=${SLURM_ARRAY_TASK_ID:?} run=$SMOKE_RUN_DIR gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
srun --gres=gpu:1 "$VENV/bin/python" analysis/smoke_test_2026-10-05/smoke.py generate \
    --run-dir "$SMOKE_RUN_DIR" --worker "$SLURM_ARRAY_TASK_ID"
