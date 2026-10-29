#!/bin/bash
# ---------------------------------------------------------------------------
# Redaction test, cleaning (sanitize.py) with Gemma4-31B on one A100 per shard.
#
#   smoke test (one task, the given answer ids):
#     sbatch --array=0 --time=00:30:00 --export=ALL,IDS="<id>,<id>" analysis/redaction_judge_test_2026-10-29/run_sanitize.sbatch
#   pilot (one task, ~300 answers, about an hour):
#     sbatch --array=0 --time=01:30:00 --export=ALL,PILOT=1 analysis/redaction_judge_test_2026-10-29/run_sanitize.sbatch
#   full run (4 tasks; resumes the pilot's answers):
#     sbatch analysis/redaction_judge_test_2026-10-29/run_sanitize.sbatch
#   then, on the login node:
#     python analysis/redaction_judge_test_2026-10-29/sanitize.py --finalize [--pilot]
#
# Gemma4-31B Q4_K_M is ~19 GB and fits one A100, as the 14-17 GB response
# models do (analysis/nomention_check_2026-10-05/run_generate.sbatch). The full
# run is ~2,750 answers at ~2.6 calls each; the speed per call is unmeasured on
# an A100, so read the "s/call" line of the pilot log and set --time from it.
# A task that hits the wall time resumes when resubmitted.
#
# Writes analysis/redaction_judge_test_2026-10-29/cleaning/Gemma4-31B/shard_<i>.jsonl.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-redaction-clean
#SBATCH --array=0-3
#SBATCH --partition=gpu_a100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=18
#SBATCH --mem=120G
#SBATCH --time=04:00:00
#SBATCH --signal=INT@300
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
CLEANER="${CLEANER:-Gemma4-31B}"
TEST=analysis/redaction_judge_test_2026-10-29
if [[ -n "${IDS:-}" ]]; then
  SELECT=(--ids "$IDS")
elif [[ "${PILOT:-0}" == 1 ]]; then
  SELECT=(--pilot --shard 0 --of 1)
else
  SELECT=(--shard "${SLURM_ARRAY_TASK_ID:-0}" --of 4)
fi

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  cleaner=${CLEANER}  select=${SELECT[*]}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader

# Preflight: counts what is left. Loads no model.
"$VENV/bin/python" "$TEST/sanitize.py" --cleaner "$CLEANER" "${SELECT[@]}" --dry-run
# --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
srun --gres=gpu:1 "$VENV/bin/python" "$TEST/sanitize.py" --cleaner "$CLEANER" "${SELECT[@]}"
