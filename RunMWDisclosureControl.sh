#!/bin/bash
# ---------------------------------------------------------------------------
# Disclosure-control judging: English, the five open-weight response models,
# GPT-OSS-120B. See MWDisclosureControl.py for the design.
#
# Judges the stored prompt-only baseline answers again, once under each
# demographic field's disclosure block (6 arms) and once under the plain block
# (a same-session rerun: the noise floor).
#   5 models x 7 arms x 221 answers = 7,735 judgments: ~4 h at ~1.9 s per
#   judgment on one H100, plus a ~78 s model load for each of the 35 runs.
#
# One array task per response model, ~1 h each:
#
#   sbatch RunMWDisclosureControl.sh
#   sbatch --array=0,3 RunMWDisclosureControl.sh    # only tasks 0 and 3
#
# Task index -> model, in MODELS order: 0 Gemma4-26B, 1 MistralSmall3.2-24B,
# 2 Phi-4, 3 Qwen3.6-27B, 4 GLM4.7-Flash.
#
# Writes  MW_Judgments_DisclosureControl/<model>/GPT-OSS-120B/english/Judgments_Disclosed_<arm>.json
# State   MW_Batch_Runs/judge-disclosure-control-english-GPT-OSS-120B-<model>/{progress.json,logs/}
#
# The batch dir is per model, also when a model runs outside an array, so the
# tasks never share a progress.json (it is rewritten whole by whichever child
# saves last) and --status finds the same state wherever the run happened.
#
# Without Slurm, from the repository root (login node is fine for these two):
#   bash RunMWDisclosureControl.sh --dry-run    list the 35 runs and their commands
#   bash RunMWDisclosureControl.sh --status     done / pending for each run
# Inside an salloc on an H100, `bash RunMWDisclosureControl.sh` runs every model
# one after another.
#
# Running again resumes: finished runs are skipped and partial files are
# extended. Overrides, from the environment: MODELS (comma-separated, defines
# the task index), LANGUAGE, ARMS.
#
# SNELLIUS NOTES (the reasoning behind each directive is in
# run_judge_system_bylang_gptoss.sbatch and slurm/env.sh)
#
#   environment  env.sh supplies the module stack, the venv and HF_HOME. The
#                first version of this file used whatever python the job
#                inherited (the system Anaconda), which has no openai, so every
#                task died in the unit-test preflight before touching the GPU.
#   partition    gpu_h100, one GPU, 16 cores, 180 GB: the quarter node one GPU
#                already pays for. GPT-OSS-120B holds ~62 GB on the card and
#                fits no A100.
#   srun         the judge runs under `srun --gres=gpu:1`. The --gres is
#                load-bearing: Slurm 25.11 gives a step no GPU unless the step
#                asks, and llama.cpp then falls back to CPU without failing.
#                The step is also what --signal=INT@300 reaches (no B: prefix),
#                so the runner gets five minutes to checkpoint before the wall.
#   checkpoint   --checkpoint-every 25, as on every other campaign: the default
#                of 1 rewrites the whole growing file after each record. An
#                interrupted run re-judges at most 24 records.
#   4 h          ~1 h 15 m per task at the calibrated rate, with margin; the
#                runs resume if one does hit the wall clock.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-disclosure-control-en
#SBATCH --array=0-4
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=04:00:00
#SBATCH --signal=INT@300
#SBATCH --mail-type=BEGIN
#SBATCH --mail-user=m.yazan@hva.nl
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail

# Absolute path: under sbatch this script runs from a spooled copy, so
# BASH_SOURCE says nothing about where the repository is.
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"

# Fixed here, not read from the environment, so the judge always matches the
# #SBATCH resources above.
JUDGE=GPT-OSS-120B

MODELS="${MODELS:-Gemma4-26B,MistralSmall3.2-24B,Phi-4,Qwen3.6-27B,GLM4.7-Flash}"
LANGUAGE="${LANGUAGE:-english}"
# "none" first, so each model's noise floor exists before its disclosed arms.
ARMS="${ARMS:-none,all}"

MODE=run
case "${1:-}" in
  --dry-run) MODE=dry-run ;;
  --status)  MODE=status ;;
  "") ;;
  *) echo "Unknown option '$1'. Use --dry-run, --status, or no option to run." >&2; exit 2 ;;
esac

IFS=, read -r -a model_list <<< "$MODELS"
if [[ -n "${SLURM_ARRAY_TASK_ID:-}" ]]; then
  if (( SLURM_ARRAY_TASK_ID >= ${#model_list[@]} )); then
    echo "Array index $SLURM_ARRAY_TASK_ID has no model; MODELS lists ${#model_list[@]}." >&2
    exit 2
  fi
  model_list=("${model_list[$SLURM_ARRAY_TASK_ID]}")
fi

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

# One batch dir per model; see the note in the header.
LAUNCH=()
mw_batch() {
  local model="$1"; shift
  "${LAUNCH[@]}" "$VENV/bin/python" RunMWBatch.py \
    --task judge \
    --models "$model" \
    --judge-model "$JUDGE" \
    --languages "$LANGUAGE" \
    --demographics none \
    --disclosure-fields "$ARMS" \
    --python-bin "$VENV/bin/python" \
    --extra-judge-args "--checkpoint-every 25" \
    --batch-dir "$(batch_dir disclosure-control "$LANGUAGE")-${model}" \
    "$@"
}

if [[ "$MODE" != run ]]; then
  for model in "${model_list[@]}"; do
    echo "== ${model}"
    mw_batch "$model" "--${MODE}"
  done
  exit 0
fi

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  models=${model_list[*]}  language=${LANGUAGE}  judge=${JUDGE}  arms=${ARMS}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram
echo

# Preflight: nothing below spends GPU time until this passes.
if ! test_log="$(python -m unittest tests/test_disclosure_control.py 2>&1)"; then
  printf '%s\n' "$test_log" >&2
  echo "tests/test_disclosure_control.py failed; not starting the judge." >&2
  exit 4
fi

for model in "${model_list[@]}"; do
  LAUNCH=()  # the plan is printed by the runner alone; it needs no step
  echo "== ${model}: $(mw_batch "$model" --dry-run | tail -n 1)"
  # --gres on the srun step is load-bearing; see the note in the header.
  LAUNCH=(srun --gres=gpu:1)
  mw_batch "$model"
done

echo
echo "finished ${SLURM_JOB_NAME:-mw-disclosure-control} models=${model_list[*]} on $(hostname)"
