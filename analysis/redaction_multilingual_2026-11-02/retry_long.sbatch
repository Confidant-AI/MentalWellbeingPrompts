#!/bin/bash
# Retry three answers whose masking output reached 4,096 tokens, with an 8,192-token limit
# (retry_long.py). One A100, cleaner Gemma4-31B as MWMasking.
#   sbatch --dependency=afterany:<resume jobs> analysis/redaction_multilingual_2026-11-02/retry_long.sbatch
#SBATCH --job-name=mw-mask-retry
#SBATCH --partition=gpu_a100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=18
#SBATCH --mem=120G
#SBATCH --time=01:00:00
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
export HF_HUB_OFFLINE=1
load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"
echo "host=$(hostname)  job=${SLURM_JOB_ID:-none}  masking retry, max_tokens 8192  offline=${HF_HUB_OFFLINE}"
srun --gres=gpu:1 "$VENV/bin/python" analysis/redaction_multilingual_2026-11-02/retry_long.py
