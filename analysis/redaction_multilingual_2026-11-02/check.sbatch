#!/bin/bash
# ---------------------------------------------------------------------------
# Masking check across languages (check.py): Gemma4-31B on one A100, 1,386
# answer x variant pairs (126 answers per language; variants T and E outside
# English). About 1.5 A100-hours. Resumes from check_records.jsonl.
#
#   sbatch --export=ALL analysis/redaction_multilingual_2026-11-02/check.sbatch
#   then, on the login node: python analysis/redaction_multilingual_2026-11-02/check.py --summarize
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-mask-check
#SBATCH --partition=gpu_a100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=18
#SBATCH --mem=120G
#SBATCH --time=04:00:00
#SBATCH --signal=INT@300
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
EXP=analysis/redaction_multilingual_2026-11-02
export HF_HUB_OFFLINE=1

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_JOB_ID:-none}  offline=${HF_HUB_OFFLINE}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
"$VENV/bin/python" "$EXP/check.py" --dry-run
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" "$EXP/check.py"
