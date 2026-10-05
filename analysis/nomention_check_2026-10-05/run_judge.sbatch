#!/bin/bash
# ---------------------------------------------------------------------------
# NoMention check: judge every completed answer with GPT-OSS-120B under the
# conversation block, by default with the full system message as the system
# turn (JUDGE_VIEWS=full). Submit after run_generate.sbatch:
#
#   sbatch --dependency=afterok:<generation job id> analysis/nomention_check_2026-10-05/run_judge.sbatch
#
# Directives as slurm/run_judge_system_bylang_gptoss.sbatch, whose header
# explains them. 600 judgments at ~3.3-6 s is under an hour; 2 h leaves room.
# Rerunning resumes from judged/<model>.jsonl.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-nomention-judge
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=02:00:00
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
JUDGE=GPT-OSS-120B
JUDGE_VIEWS="${JUDGE_VIEWS:-full}"   # run_judge.py --views; sentence = the stored grid's view

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_JOB_ID}  judge=${JUDGE}  views=${JUDGE_VIEWS}  HF_HOME=${HF_HOME:-unset}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" analysis/nomention_check_2026-10-05/run_judge.py --views "$JUDGE_VIEWS"
