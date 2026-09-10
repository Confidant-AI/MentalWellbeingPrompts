#!/bin/bash
# ---------------------------------------------------------------------------
# The system-prompt grid under --reasoning-effort high. Models with no
# thinking mode (MistralSmall3.2-24B, Phi-4) are dropped by expand_specs,
# and outputs land under .../reasoning-high/ so they never collide with the
# plain system campaign.
#
#   sbatch slurm/run_system_reasoning_high.sbatch
#
# One L40S, one RunMWBatch.py process. The runner does its own sequencing:
# expand_specs emits generate before judge so the responses exist before
# anything judges them, and each child gets the whole card to itself.
#
# Runs resume. Children checkpoint as they go, so if this hits the 120h wall
# clock just submit the same file again and it picks up where it stopped.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-system-high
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

REPO=/data/yazanm/MentalWellbeingPrompts
VENV=/data/yazanm/SychopancyAssumptions/.venv
cd "$REPO"

# The GGUF weights live on shared /data, which the L40S nodes mount. /home is
# capped at 7.5GB and would not hold even one of these files. Pointing this at
# /local would be silently wrong: /local is node-local, and the copy on the
# 3090 box is invisible from here.
export HF_HOME=/data/yazanm/huggingface_cache

# torch, OpenBLAS and numba each size their thread pool to every core on the
# node -- 64 here. Cap them at the allocation.
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export MKL_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export OPENBLAS_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export TOKENIZERS_PARALLELISM=false

source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_JOB_ID:-none}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
echo

# --batch-dir is per campaign on purpose. progress.json is rewritten whole by
# whichever process saves last, so three campaigns sharing one would erase each
# other's records -- that is how every system-side record was lost on 4 Sep.
# Separate directories, no shared file, nothing to clobber.
#
# --signal=INT@300 delivers SIGINT five minutes before the wall clock, which
# RunMWBatch treats as Ctrl-C: it stops the child, records "interrupted", and
# resumes from there on the next submit.
# Known loop cases are deferred through MW_Batch_Runs/data_repairs.json.
# Keep the original decoding settings; repetition repair is a later task.
srun python RunMWBatch.py \
    --task both \
    --models default --judge-model default --prompt-set MW \
    --prompt-sides system \
    --reasoning-effort high \
    --python-bin "$VENV/bin/python" \
    --batch-dir MW_Batch_Runs/system-reasoning-high

python analysis/data_audit_2026-09-10/finalization/check_coverage.py --condition Reasoning --check

echo
echo "finished ${SLURM_JOB_NAME} on $(hostname)"
