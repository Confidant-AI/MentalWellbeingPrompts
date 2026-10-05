#!/bin/bash
# ---------------------------------------------------------------------------
# Decoding grid search for looping answers: generation, one array task per
# response model. See README.md for the design.
#
#   sbatch analysis/loop_decoding_search_2026-10-03/run_search.sbatch
#   then, once it has finished:
#   sbatch analysis/loop_decoding_search_2026-10-03/judge_search.sbatch
#
# gpu_a100 quarter node, as run_system_reasoning_high_bylang.sbatch: the four
# GGUFs are 9-18 GiB and fit one A100. 896 generations in all; the slowest
# task (Qwen3.6-27B, 224 generations, persisting loops run to 2,048 tokens) is
# about 1.5 h, so 4 h leaves room. Rerunning resumes from raw/<model>.jsonl.
#
# Writes analysis/loop_decoding_search_2026-10-03/raw/<model>.jsonl only.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-loop-search
#SBATCH --array=0-3
#SBATCH --partition=gpu_a100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=18
#SBATCH --mem=120G
#SBATCH --time=04:00:00
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"

MODELS=(GLM4.7-Flash Qwen3.6-27B Phi-4 MistralSmall3.2-24B)
MODEL="${MODELS[$SLURM_ARRAY_TASK_ID]}"

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}  model=${MODEL}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" analysis/loop_decoding_search_2026-10-03/run_search.py --model "$MODEL"
