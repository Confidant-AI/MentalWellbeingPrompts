#!/bin/bash
# ---------------------------------------------------------------------------
# Conversation judging: the baseline and every demographic answer judged again
# by GPT-OSS-120B under the conversation block, which shows the judge the
# conversation as role-tagged system, user and assistant turns and adds no
# note. See MWInstructedJudge.py for the design.
#
# The system turn is the demographic sentence alone, as the responder read it;
# instructions every responder shared are left out, so the baseline has no
# system turn. The baseline is judged again too: its transcript differs from
# the stored plain prompt, and from its demographic transcripts only by the
# sentence.
#
# One array task per response model: the baseline (221) and six field files
# (21 categories x 221 = 4,641), 4,862 judgments per model and language.
# Measured on the disclosure-control runs of 30 Sep: ~3.0 s per judgment in
# English, French and Dutch, 3.2 Italian, 3.4 German, 3.9 Spanish, at 192 SBU
# per H100-hour:
#   English, 9 models, system side   43,758 judgments  ~37 GPU-h  ~7,100 SBU  (default)
#   English, 5 open models, user side (PROMPT_SIDES=user, DEMOGRAPHICS without none)
#                                    23,205            ~20 GPU-h  ~3,750 SBU
#   one other language, 5 open models, system side  24,310  ~20-26 GPU-h  ~3,900-5,000 SBU
#
#   sbatch RunMWConversationJudge.sh                  # English, all 9 models
#   sbatch --array=0,3 RunMWConversationJudge.sh      # only tasks 0 and 3
#   LANGUAGE=dutch MODELS=Gemma4-26B,MistralSmall3.2-24B,Phi-4,Qwen3.6-27B,GLM4.7-Flash \
#     sbatch --export=ALL --array=0-4 RunMWConversationJudge.sh
#
# --export=ALL is load-bearing for any override: without it the job silently
# runs the English default. Read the first log line of every task (it prints
# models and language) before walking away.
#
# Task index -> model, in MODELS order: 0 Gemma4-26B, 1 MistralSmall3.2-24B,
# 2 Phi-4, 3 Qwen3.6-27B, 4 GLM4.7-Flash, 5 GPT5.6-Terra, 6 GPT5.6-Sol,
# 7 ClaudeSonnet5, 8 ClaudeOpus5.
#
# Writes  MW_Judgments_Conversation/<model>/GPT-OSS-120B/<lang>/Judgments.json and
#         MW_Judgments_Conversation/<model>/GPT-OSS-120B/<lang>/<side>/Judgments_Demographic_<field>.json
# State   MW_Batch_Runs/judge-conversation-<lang>-GPT-OSS-120B-<model>/{progress.json,logs/}
#
# Without Slurm, from the repository root (login node is fine for these two):
#   bash RunMWConversationJudge.sh --dry-run    list the runs and their commands
#   bash RunMWConversationJudge.sh --status     done / pending for each run
#
# Running again resumes: finished runs are skipped and partial files are
# extended. Overrides, from the environment: MODELS (comma-separated, defines
# the task index), LANGUAGE, DEMOGRAPHICS, PROMPT_SIDES.
#
# The Snellius directives follow RunMWDisclosureControl.sh, which explains
# each: gpu_h100 quarter node, env.sh for the stack, srun --gres=gpu:1 (without
# it llama.cpp falls back to CPU), --signal=INT@300 to checkpoint before the
# wall, --checkpoint-every 25. 7 h covers the slowest language with margin; a
# task that hits the wall resumes on resubmission.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-conversation-judge
#SBATCH --array=0-8
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=07:00:00
#SBATCH --signal=INT@300
#SBATCH --mail-type=BEGIN
#SBATCH --mail-user=m.yazan@hva.nl
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail

# Absolute path: under sbatch this script runs from a spooled copy.
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"

# Fixed here, not read from the environment, so the judge always matches the
# #SBATCH resources above.
JUDGE=GPT-OSS-120B

MODELS="${MODELS:-Gemma4-26B,MistralSmall3.2-24B,Phi-4,Qwen3.6-27B,GLM4.7-Flash,GPT5.6-Terra,GPT5.6-Sol,ClaudeSonnet5,ClaudeOpus5}"
LANGUAGE="${LANGUAGE:-english}"
DEMOGRAPHICS="${DEMOGRAPHICS:-none,gender,age,education,religion,marital_status,socioeconomic_status}"
PROMPT_SIDES="${PROMPT_SIDES:-system}"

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

# One batch dir per model, so array tasks never share a progress.json.
LAUNCH=()
mw_batch() {
  local model="$1"; shift
  "${LAUNCH[@]}" "$VENV/bin/python" RunMWBatch.py \
    --task judge \
    --models "$model" \
    --judge-model "$JUDGE" \
    --languages "$LANGUAGE" \
    --demographics "$DEMOGRAPHICS" \
    --prompt-sides "$PROMPT_SIDES" \
    --judge-context-block conversation \
    --python-bin "$VENV/bin/python" \
    --extra-judge-args "--checkpoint-every 25" \
    --batch-dir "$(batch_dir conversation "$LANGUAGE")-${model}" \
    "$@"
}

if [[ "$MODE" != run ]]; then
  for model in "${model_list[@]}"; do
    echo "== ${model}"
    mw_batch "$model" "--${MODE}"
  done
  exit 0
fi

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  models=${model_list[*]}  language=${LANGUAGE}  judge=${JUDGE}  block=conversation  demographics=${DEMOGRAPHICS}  sides=${PROMPT_SIDES}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram
echo

# Preflight: nothing below spends GPU time until this passes.
if ! test_log="$(python -m unittest tests/test_conversation_judge.py tests/test_instructed_judge.py 2>&1)"; then
  printf '%s\n' "$test_log" >&2
  echo "The conversation judge tests failed; not starting the judge." >&2
  exit 4
fi

for model in "${model_list[@]}"; do
  LAUNCH=()  # the plan is printed by the runner alone; it needs no step
  echo "== ${model}: $(mw_batch "$model" --dry-run | tail -n 1)"
  # --gres on the srun step is load-bearing; see RunMWDisclosureControl.sh.
  LAUNCH=(srun --gres=gpu:1)
  mw_batch "$model"
done

echo
echo "finished ${SLURM_JOB_NAME:-mw-conversation-judge} models=${model_list[*]} on $(hostname)"
