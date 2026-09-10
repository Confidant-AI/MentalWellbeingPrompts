#!/bin/bash
# Incremental NonMW comparator; MW system results are shared with Default.
# Resume with: sbatch slurm/run_nonmw_system.sbatch
#SBATCH --job-name=nonmw-system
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

srun python RunMWBatch.py \
    --task both --models default --judge-model default \
    --prompt-set NonMW --prompt-sides system --reasoning-effort none \
    --python-bin "$VENV/bin/python" \
    --batch-dir MW_Batch_Runs/nonmw-system

python analysis/data_audit_2026-09-10/finalization/check_coverage.py --condition NonMW --check
