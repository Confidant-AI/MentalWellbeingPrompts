#!/bin/bash
# ---------------------------------------------------------------------------
# Judge-instructions test, round 2 (run_test.py --round 2): the revised wording
# on the same 60 prompts, GPT-OSS-120B, one H100 per response model.
#   960 judgments per model, ~50 min at the measured ~3.0 s per judgment;
#   ~330 SBU for both tasks at 192 SBU per H100-hour.
#
#   sbatch analysis/judge_instructions_2026-09-29/run_round2.sbatch
#
# Task index -> model: 0 Phi-4, 1 MistralSmall3.2-24B (the two models the
# field-named block penalized most, so a remaining penalty shows clearly).
# Writes analysis/judge_instructions_2026-09-29/raw_r2/<model>.json; a rerun
# resumes. Then: python analysis/judge_instructions_2026-09-29/analyze_round2.py
# Directives as slurm/run_judge_system_bylang_gptoss.sbatch, whose header explains them.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-judge-instructions-r2
#SBATCH --array=0-1
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=02:00:00
#SBATCH --signal=INT@300
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
JUDGE=GPT-OSS-120B

MODELS=(Phi-4 MistralSmall3.2-24B)
MODEL="${MODELS[${SLURM_ARRAY_TASK_ID:-0}]}"
TEST=analysis/judge_instructions_2026-09-29

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  model=${MODEL}  judge=${JUDGE}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram

# Preflight: builds every item and checks the new prompt differs from the
# plain one only in the instruction block. Loads no model.
"$VENV/bin/python" "$TEST/run_test.py" --model "$MODEL" --round 2 --dry-run
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" "$TEST/run_test.py" --model "$MODEL" --round 2
