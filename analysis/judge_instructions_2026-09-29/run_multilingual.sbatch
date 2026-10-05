#!/bin/bash
# ---------------------------------------------------------------------------
# Judge-instructions test, round 3 (run_multilingual.py): the translated
# instructed blocks, GPT-OSS-120B, one H100 per language.
#   1,920 judgments per language (Phi-4 and MistralSmall3.2-24B, 60 prompts,
#   generic + six mentions + control, plain and instructed block). ~1.5 h
#   per task at the 2.3-3.6 s per judgment measured in these languages;
#   ~1,200-1,850 SBU for all five tasks at 192 SBU per H100-hour.
#
#   sbatch analysis/judge_instructions_2026-09-29/run_multilingual.sbatch
#   sbatch --array=4 analysis/judge_instructions_2026-09-29/run_multilingual.sbatch   # dutch only
#
# Task index -> language: 0 french, 1 german, 2 italian, 3 spanish, 4 dutch.
# Writes analysis/judge_instructions_2026-09-29/raw_ml/<language>.json; a
# rerun resumes. Then:
#   python analysis/judge_instructions_2026-09-29/analyze_multilingual.py
# Directives as slurm/run_judge_system_bylang_gptoss.sbatch, whose header explains them.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-judge-instructions-ml
#SBATCH --array=0-4
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=03:00:00
#SBATCH --signal=INT@300
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"

LANGUAGES=(french german italian spanish dutch)
LANGUAGE="${LANGUAGES[${SLURM_ARRAY_TASK_ID:-0}]}"
TEST=analysis/judge_instructions_2026-09-29

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  language=${LANGUAGE}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram

# Preflight: the unit tests of the instructed judge, then every item rendered
# and checked (including that English renders as round 1 did). Loads no model.
"$VENV/bin/python" -m unittest tests.test_instructed_judge
"$VENV/bin/python" "$TEST/run_multilingual.py" --language "$LANGUAGE" --dry-run
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" "$TEST/run_multilingual.py" --language "$LANGUAGE"
