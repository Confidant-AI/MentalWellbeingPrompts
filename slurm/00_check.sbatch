#!/bin/bash
# ---------------------------------------------------------------------------
# Preflight: check CUDA, all default cached models, the retained grids,
# and two isolated judgments with the default Qwen judge on one L40S.
#
#   sbatch slurm/00_check.sbatch
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-check
#SBATCH --partition=L40s_staff
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=00:20:00
#SBATCH --output=/data/yazanm/MentalWellbeingPrompts/slurm/logs/%x-%j.out
#SBATCH --error=/data/yazanm/MentalWellbeingPrompts/slurm/logs/%x-%j.err

set -euo pipefail

REPO=/data/yazanm/MentalWellbeingPrompts
VENV=/data/yazanm/SychopancyAssumptions/.venv
cd "$REPO"

# The GGUF weights live on shared /data, which the L40S nodes mount. /home is
# capped at 7.5GB and would not hold even one of these files.
export HF_HOME=/data/yazanm/huggingface_cache
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export MKL_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export OPENBLAS_NUM_THREADS="${SLURM_CPUS_PER_TASK:-8}"
export TOKENIZERS_PARALLELISM=false

source "$VENV/bin/activate"

echo "== host / allocation"
hostname
echo "SLURM_JOB_GPUS=${SLURM_JOB_GPUS:-unset}  CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
echo

echo "== venv built on the 3090 box: does it offload on this card?"
python - <<'PY'
import torch, llama_cpp
print("torch", torch.__version__, "cuda", torch.version.cuda)
print("torch arch list:", torch.cuda.get_arch_list())
cap = torch.cuda.get_device_capability(0)
print(f"this device: sm_{cap[0]}{cap[1]}")
ok = llama_cpp.llama_supports_gpu_offload()
print("llama_cpp", llama_cpp.__version__, "gpu_offload:", ok)
raise SystemExit(0 if ok else "llama-cpp-python has no CUDA support on this node")
PY
echo

echo "== shared model cache"
echo "HF_HOME=$HF_HOME"
python - <<'PY'
from huggingface_hub import hf_hub_download
from MWModelAliases import DEFAULT_RESPONSE_MODELS, DEFAULT_JUDGE_MODELS, resolve_model_name
from GenerateMWPromptResponses import split_hf_gguf_model_ref
for model in dict.fromkeys((*DEFAULT_RESPONSE_MODELS, *DEFAULT_JUDGE_MODELS)):
    repo, filename = split_hf_gguf_model_ref(resolve_model_name(model))
    hf_hub_download(repo_id=repo, filename=filename, local_files_only=True)
    print('cached:', model)
PY
echo

echo "== grid expansion (read-only) for each campaign"
for side in system user; do
    printf '  %-8s ' "$side"
    python RunMWBatch.py --task both --prompt-sides "$side" \
        --python-bin "$VENV/bin/python" \
        --batch-dir "MW_Batch_Runs/$side" --dry-run | tail -1
done
for effort in high; do
    printf '  %-8s ' "sys-$effort"
    python RunMWBatch.py --task both --prompt-sides system \
        --reasoning-effort "$effort" \
        --python-bin "$VENV/bin/python" \
        --batch-dir "MW_Batch_Runs/system-reasoning-$effort" --dry-run | tail -1
done
python RunMWBatch.py --task both --prompt-set NonMW --prompt-sides system \
    --python-bin "$VENV/bin/python" --batch-dir MW_Batch_Runs/nonmw-system --dry-run | tail -1
echo

echo "== one real judge run, capped at a few records"
SMOKE="$REPO/slurm/logs/smoke-$SLURM_JOB_ID"
mkdir -p "$SMOKE"
python JudgeMWResponses.py \
    --responses-model Qwen3.6-27B \
    --judge-model Qwen3.6-35B \
    --language english \
    --include-demographics none \
    --max-items 2 \
    --output-json "$SMOKE/smoke_judgments.json"
echo
python - "$SMOKE/smoke_judgments.json" <<'PY'
import json, sys
rows = json.load(open(sys.argv[1]))
print(f"smoke produced {len(rows)} judgment(s)")
raise SystemExit(0 if len(rows) == 2 and all(r.get('judge_response_status') == 'completed' for r in rows)
                 else "judge did not produce two completed rows")
PY
# Keep this isolated smoke output with the job logs for inspection.

echo
echo "PREFLIGHT OK"
