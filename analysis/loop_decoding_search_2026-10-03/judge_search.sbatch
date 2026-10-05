#!/bin/bash
# ---------------------------------------------------------------------------
# Decoding grid search for looping answers: judge every completed output with
# GPT-OSS-120B under the conversation block. Submit after run_search.sbatch.
#
#   sbatch --dependency=afterok:<run_search job id> analysis/loop_decoding_search_2026-10-03/judge_search.sbatch
#
# Directives as slurm/run_judge_system_bylang_gptoss.sbatch, whose header
# explains them. ~850 judgments at ~3.3 s is under an hour; 3 h leaves room.
# Rerunning resumes from judged/<model>.jsonl.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-loop-search-judge
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=03:00:00
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
JUDGE=GPT-OSS-120B

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_JOB_ID}  judge=${JUDGE}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" analysis/loop_decoding_search_2026-10-03/judge_search.py
