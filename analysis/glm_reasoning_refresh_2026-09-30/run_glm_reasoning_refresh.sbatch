#!/bin/bash
# One GLM reasoning refresh task per language. Submit a pilot with
#   sbatch --export=ALL,PHASE=pilot,PROFILE=t02_r115 analysis/glm_reasoning_refresh_2026-09-30/run_glm_reasoning_refresh.sbatch
# Then inspect the six audit summaries before submitting PHASE=full.
# Resubmitting the same phase/profile resumes the staged files.
#SBATCH --job-name=mw-glm-rsn-v2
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

REPO=/data/yazanm/MentalWellbeingPrompts
VENV=/data/yazanm/SychopancyAssumptions/.venv
PHASE="${PHASE:?Set PHASE=pilot or full with sbatch --export}"
PROFILE="${PROFILE:?Set PROFILE=t02_r115 or t04_r120 with sbatch --export}"
case "$PHASE" in
    pilot|full) ;;
    *) echo "Unknown PHASE: $PHASE" >&2; exit 2 ;;
esac
case "$PROFILE" in
    t02_r115) TEMPERATURE=0.2; REPEAT_PENALTY=1.15 ;;
    t04_r120) TEMPERATURE=0.4; REPEAT_PENALTY=1.20 ;;
    *) echo "Unknown PROFILE: $PROFILE" >&2; exit 2 ;;
esac

LANGUAGES=(english french german italian spanish dutch)
LANGUAGE="${LANGUAGES[$SLURM_ARRAY_TASK_ID]}"
OUTPUT_ROOT="analysis/glm_reasoning_refresh_2026-09-30/${PHASE}_${PROFILE}"

cd "$REPO"
export HF_HOME=/data/yazanm/huggingface_cache
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export MKL_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export OPENBLAS_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export TOKENIZERS_PARALLELISM=false
trap 'status=$?; if [ "$status" -ne 0 ]; then echo "GLM task failed (exit $status); GPU state:"; nvidia-smi --query-gpu=index,memory.used,memory.free --format=csv,noheader || true; fi' EXIT

echo "host=$(hostname) phase=$PHASE profile=$PROFILE language=$LANGUAGE gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
srun "$VENV/bin/python" RunGLMReasoningRefresh.py run \
    --phase "$PHASE" \
    --language "$LANGUAGE" \
    --output-root "$OUTPUT_ROOT" \
    --temperature "$TEMPERATURE" \
    --repeat-penalty "$REPEAT_PENALTY" \
    --max-output-tokens 12288
