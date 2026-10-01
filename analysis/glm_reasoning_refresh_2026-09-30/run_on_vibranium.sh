#!/usr/bin/env bash
# Direct, sequential GLM reasoning run on vibranium. No Slurm allocation.
# Usage: bash run_on_vibranium.sh pilot|full

set -euo pipefail

PHASE="${1:-pilot}"
case "$PHASE" in
    pilot|full) ;;
    *) echo "Usage: $0 pilot|full" >&2; exit 2 ;;
esac
if [[ "$(hostname -s)" != "vibranium" ]]; then
    echo "This launcher must run on vibranium." >&2
    exit 2
fi

REPO=/data/yazanm/MentalWellbeingPrompts
PY=/data/yazanm/SychopancyAssumptions/.venv/bin/python
PROFILE=t10_r100_p095_m001
ROOT="$REPO/analysis/glm_reasoning_refresh_2026-09-30/${PHASE}_${PROFILE}"
GPU_IDS="${GPU_IDS:-0,1}"
GPU_LAYERS="${GPU_LAYERS:--1}"
MAX_ATTEMPTS="${MAX_ATTEMPTS:-5}"

cd "$REPO"
mkdir -p "$ROOT"
exec 9>"$REPO/analysis/glm_reasoning_refresh_2026-09-30/vibranium.lock"
if ! flock -n 9; then
    echo "Another GLM refresh is already running on vibranium." >&2
    exit 1
fi

export CUDA_VISIBLE_DEVICES="$GPU_IDS"
export HF_HOME=/data/yazanm/huggingface_cache
export OMP_NUM_THREADS=8 MKL_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8
export TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1

echo "host=$(hostname) phase=$PHASE profile=$PROFILE GPUs=$GPU_IDS layers=$GPU_LAYERS attempts=$MAX_ATTEMPTS"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader

failed=0
for language in english french german italian spanish dutch; do
    echo "===== $(date -Is) $language ====="
    if "$PY" RunGLMReasoningRefresh.py run \
        --phase "$PHASE" \
        --language "$language" \
        --output-root "$ROOT" \
        --temperature 1.0 \
        --repeat-penalty 1.0 \
        --top-p 0.95 \
        --min-p 0.01 \
        --max-output-tokens 12288 \
        --max-attempts-per-cell "$MAX_ATTEMPTS" \
        --gguf-n-gpu-layers "$GPU_LAYERS"; then
        echo "Completed $language"
    else
        status=$?
        failed=1
        echo "Unresolved $language; see $ROOT/audit/${language}_issues.csv and $ROOT/logs/" >&2
        if [[ "$status" -eq 2 ]]; then
            echo "Model load failed. Stopping the run; check GPU memory and model-load log." >&2
            break
        fi
    fi
done

if "$PY" RunGLMReasoningRefresh.py summary --phase "$PHASE" --output-root "$ROOT"; then
    echo "All staged records passed the structural audit."
else
    failed=1
    echo "The audit lists unresolved records; no records were promoted or judged." >&2
fi
exit "$failed"
