#!/bin/bash
# ---------------------------------------------------------------------------
# The system-prompt grid under --reasoning-effort low, one array task per
# language, every response model inside each task.
#
#   sbatch slurm/run_system_reasoning_low_bylang.sbatch
#
# Same 252 runs as run_system_reasoning_low.sbatch, dealt across 6 GPUs instead
# of queued behind one. Nothing crosses a language boundary: responses land in
# MW_Responses/<model>/<language>/... and judgments in
# MW_Judgments/<model>/<judge>/<language>/..., so the tasks never touch the
# same file. Within a task expand_specs still emits generate before judge, so
# responses exist before anything judges them.
#
# Cancel the single-GPU job first. Leaving it running would put two processes
# on the same Qwen response file, and whichever checkpoints last wins:
#
#   scancel 20388     # or: scancel --name=mw-system-low
#
# Models with no thinking mode (MistralSmall3.2-24B, Phi-4) are dropped by
# expand_specs, leaving Gemma4-26B, Qwen3.6-27B and GLM4.7-Flash.
#
# Runs resume. Children checkpoint as they go, so if a task hits the 120h wall
# clock just submit this file again -- completed runs are skipped and the
# array picks up where it stopped.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-sys-low
#SBATCH --array=0-5
#SBATCH --partition=L40s_staff
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=120:00:00
#SBATCH --signal=INT@300
#SBATCH --output=/data/yazanm/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/data/yazanm/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail

# Retired on 10 September 2026: these models do not distinguish low/high.
echo "Reasoning-low was retired and its results removed. Use the retained reasoning-high campaign." >&2
exit 1

REPO=/data/yazanm/MentalWellbeingPrompts
VENV=/data/yazanm/SychopancyAssumptions/.venv
cd "$REPO"

# Index must match RunMWBatch.LANGUAGES so a task id maps to the same language
# every submit, which is what makes --batch-dir stable across resumes.
LANGUAGES=(english french german italian spanish dutch)
LANGUAGE="${LANGUAGES[$SLURM_ARRAY_TASK_ID]}"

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

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  language=${LANGUAGE}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
echo

# --batch-dir is per language on purpose. progress.json is rewritten whole by
# whichever process saves last, so six tasks sharing one would erase each
# other's records -- that is how every system-side record was lost on 4 Sep.
# Separate directories, no shared file, nothing to clobber.
#
# --signal=INT@300 delivers SIGINT five minutes before the wall clock, which
# RunMWBatch treats as Ctrl-C: it stops the child, records "interrupted", and
# resumes from there on the next submit.
srun python RunMWBatch.py \
    --task both \
    --prompt-sides system \
    --reasoning-effort low \
    --languages "$LANGUAGE" \
    --python-bin "$VENV/bin/python" \
    --batch-dir "MW_Batch_Runs/system-reasoning-low-${LANGUAGE}"

echo
echo "finished ${SLURM_JOB_NAME} language=${LANGUAGE} on $(hostname)"
