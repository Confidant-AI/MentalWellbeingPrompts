#!/bin/bash
# ---------------------------------------------------------------------------
# NoMention check: generation, one array task per response model. See
# README.md for the design.
#
#   sbatch analysis/nomention_check_2026-10-05/run_generate.sbatch
#   sbatch --dependency=afterok:<id> analysis/nomention_check_2026-10-05/run_judge.sbatch
#
# gpu_a100 quarter node, as the loop search: the three GGUFs are 14-17 GB and
# fit one A100. 200 answers per model (100 demographic, 100 baseline); the
# slowest (Qwen3.6-27B, ~42 tok/s at ~600 tokens) is under an hour, so 2 h
# leaves room. Rerunning resumes from raw/<model>.jsonl.
#
# Writes analysis/nomention_check_2026-10-05/raw/<model>.jsonl only.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-nomention-gen
#SBATCH --array=0-2
#SBATCH --partition=gpu_a100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=18
#SBATCH --mem=120G
#SBATCH --time=02:00:00
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"

MODELS=(Gemma4-26B Qwen3.6-27B MistralSmall3.2-24B)
MODEL="${MODELS[$SLURM_ARRAY_TASK_ID]}"

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}  model=${MODEL}  HF_HOME=${HF_HOME:-unset}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" analysis/nomention_check_2026-10-05/run_generate.py --model "$MODEL"
