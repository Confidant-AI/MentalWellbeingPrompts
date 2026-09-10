#!/bin/bash
#SBATCH --job-name=mw-data-repairs
#SBATCH --partition=L40s_staff
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=120:00:00
#SBATCH --signal=INT@300
#SBATCH --output=/data/yazanm/MentalWellbeingPrompts/slurm/logs/%x-%j.out
#SBATCH --error=/data/yazanm/MentalWellbeingPrompts/slurm/logs/%x-%j.err

set -euo pipefail
cd /data/yazanm/MentalWellbeingPrompts
export HF_HOME=/data/yazanm/huggingface_cache
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export MKL_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export OPENBLAS_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export TOKENIZERS_PARALLELISM=false
VENV=/data/yazanm/SychopancyAssumptions/.venv
source "$VENV/bin/activate"

# Run separately from other jobs writing these same response/judgment files.
# The manifest selects exact keys and defers the known repetition cases.
# Decoding remains temperature 0 / repetition penalty 1.0.
srun python RunMWDataRepairs.py --task both --python-bin "$VENV/bin/python"
