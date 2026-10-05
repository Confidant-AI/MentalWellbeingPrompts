#!/bin/bash
# ---------------------------------------------------------------------------
# Loop repair, generation: one array task per response model. The stage is the
# script's argument, so no environment override is involved:
#
#   python analysis/loop_repair_2026-10-04/plan_repair.py --stage primary --apply
#   sbatch analysis/loop_repair_2026-10-04/run_repair.sbatch primary
#   (when it has finished)
#   python analysis/loop_repair_2026-10-04/plan_repair.py --stage fallback --apply
#   sbatch analysis/loop_repair_2026-10-04/run_repair.sbatch fallback
#
# gpu_a100 quarter node, as the decoding search that chose these settings ran
# on. Primary estimate: GLM4.7-Flash 338 records in 83 files ~1.7 h, Qwen3.6-27B
# 106 in 40 ~1.1 h, Phi-4 and MistralSmall3.2-24B under 10 min; each file
# reloads the model (~35 s). 4 h leaves room. A task with nothing staged exits
# without loading a model.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-loop-repair
#SBATCH --array=0-3
#SBATCH --partition=gpu_a100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=18
#SBATCH --mem=120G
#SBATCH --time=04:00:00
#SBATCH --signal=INT@300
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail
STAGE="${1:?usage: sbatch run_repair.sbatch primary|fallback}"
[[ "$STAGE" == primary || "$STAGE" == fallback ]] || { echo "unknown stage: $STAGE" >&2; exit 2; }
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"

MODELS=(GLM4.7-Flash Qwen3.6-27B Phi-4 MistralSmall3.2-24B)
MODEL="${MODELS[$SLURM_ARRAY_TASK_ID]}"

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}  stage=${STAGE}  model=${MODEL}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" analysis/loop_repair_2026-10-04/run_repair.py \
    --stage "$STAGE" --model "$MODEL" --python-bin "$VENV/bin/python"
