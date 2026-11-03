#!/bin/bash
# Sample test of MWGenderForms (rewrite_test.py run) on one A100, cleaner Gemma4-31B as MWMasking:
# classifies every French, Spanish and Italian prompt (MW and NonMW, about 1,440 short calls) into
# Masked/prompt_genders.json (hand corrections: Masked/prompt_gender_overrides.json), then rewrites the 270 sample answers.
#   sbatch analysis/gender_forms_2026-11-02/test.sbatch
#SBATCH --job-name=mw-forms-test
#SBATCH --partition=gpu_a100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=18
#SBATCH --mem=120G
#SBATCH --time=01:30:00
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
echo "host=$(hostname)  job=${SLURM_JOB_ID:-none}  rewrite sample test  prompt_sha1(fr)=$("$VENV/bin/python" -c 'import MWGenderForms as f; print(f.prompt_sha1("french")[:12])')  offline=${HF_HUB_OFFLINE}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
srun --gres=gpu:1 "$VENV/bin/python" analysis/gender_forms_2026-11-02/rewrite_test.py run
