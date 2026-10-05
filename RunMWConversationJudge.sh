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
# One array task per language; each runs every model of that language in turn,
# the baseline (221) and six field files (21 categories x 221 = 4,641), 4,862
# judgments per model. The five open models answered every language; the four
# hosted models English only. Splitting by model instead costs the same SBU
# (one judge load per field file either way) and only shortens the wall clock.
#
# Measured: 3.0-3.2 s per judgment in English on the 30 Sep conversation run
# (27404190); earlier GPT-OSS-120B runs put French and Dutch level with
# English, Italian 5%, German 14% and Spanish 28% slower. At 192 SBU per
# H100-hour:
#   task 0  english   9 models  43,758 judgments  ~37 GPU-h  ~7,100 SBU  (done: 27404190)
#   task 1  french    5 models  24,310            ~21 GPU-h  ~4,000 SBU
#   task 2  german    5 models  24,310            ~24 GPU-h  ~4,600 SBU
#   task 3  italian   5 models  24,310            ~22 GPU-h  ~4,200 SBU
#   task 4  spanish   5 models  24,310            ~27 GPU-h  ~5,200 SBU
#   task 5  dutch     5 models  24,310            ~21 GPU-h  ~4,000 SBU
#
#   sbatch --array=1-5 RunMWConversationJudge.sh     # the five non-English languages
#   sbatch --array=2 RunMWConversationJudge.sh       # German only
#   PROMPT_SIDES=user DEMOGRAPHICS=gender,age,education,religion,marital_status,socioeconomic_status \
#     sbatch --export=ALL --array=0 RunMWConversationJudge.sh
#
# The task index picks the language, so no override is needed for a
# language. --export=ALL is load-bearing for any other override: without it
# the job silently runs the defaults. Read the first log line of every task
# (it prints language and models) before walking away.
#
# Task index -> language, in env.sh's LANGUAGES order: 0 english, 1 french,
# 2 german, 3 italian, 4 spanish, 5 dutch.
#
# Writes  MW_Judgments_Conversation/<model>/GPT-OSS-120B/<lang>/Judgments.json and
#         MW_Judgments_Conversation/<model>/GPT-OSS-120B/<lang>/<side>/Judgments_Demographic_<field>.json
# State   MW_Batch_Runs/judge-conversation-<lang>-GPT-OSS-120B-<model>/{progress.json,logs/}
#         (one per language and model, as the English run of 30 Sep left them)
#
# Without Slurm, from the repository root (login node is fine for these two):
#   bash RunMWConversationJudge.sh --dry-run    list every language's runs and commands
#   bash RunMWConversationJudge.sh --status     done / pending for each run
#
# Running again resumes: finished runs are skipped and partial files are
# extended. Overrides, from the environment: CONVERSATION_LANGUAGES
# (comma-separated, defines the task index; default env.sh's LANGUAGES),
# OPEN_MODELS, HOSTED_MODELS, DEMOGRAPHICS, PROMPT_SIDES.
#
# The Snellius directives are those of slurm/run_judge_system_bylang_gptoss.sbatch,
# which explains each: gpu_h100 quarter node, env.sh for the stack, srun
# --gres=gpu:1 (without it llama.cpp falls back to CPU), --checkpoint-every 25.
# --signal=INT@300 reaches the srun step, so the runner gets five minutes to
# checkpoint before the wall. 36 h covers the slowest language (Spanish,
# ~27 h) with margin, inside the partition's 5-day limit; a task that hits the
# wall resumes on resubmission.
#
# The judge campaigns in slurm/ (run_judge_system_bylang_gptoss.sbatch and
# run_judge_user_bylang_gptoss.sbatch) judge under the same block by default
# and write the same files. Do not queue one of them and this file for the
# same language and side at once: each child checkpoints the whole file, so
# two of them on one cell overwrite each other's judgments.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-conversation-judge
#SBATCH --array=0-5
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=36:00:00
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

OPEN_MODELS="${OPEN_MODELS:-Gemma4-26B,MistralSmall3.2-24B,Phi-4,Qwen3.6-27B,GLM4.7-Flash}"
# Answered English prompts only.
HOSTED_MODELS="${HOSTED_MODELS:-GPT5.6-Terra,GPT5.6-Sol,ClaudeSonnet5,ClaudeOpus5}"
DEMOGRAPHICS="${DEMOGRAPHICS:-none,gender,age,education,religion,marital_status,socioeconomic_status}"
PROMPT_SIDES="${PROMPT_SIDES:-system}"

MODE=run
case "${1:-}" in
  --dry-run) MODE=dry-run ;;
  --status)  MODE=status ;;
  "") ;;
  *) echo "Unknown option '$1'. Use --dry-run, --status, or no option to run." >&2; exit 2 ;;
esac

# env.sh's LANGUAGES array (english french german italian spanish dutch, the
# RunMWBatch order) defines the task index. CONVERSATION_LANGUAGES overrides
# it; a plain LANGUAGES would be overwritten by env.sh, whose array expands to
# its first element in a string context.
if [[ -n "${CONVERSATION_LANGUAGES:-}" ]]; then
  IFS=, read -r -a language_list <<< "$CONVERSATION_LANGUAGES"
else
  language_list=("${LANGUAGES[@]}")
fi
if [[ -n "${SLURM_ARRAY_TASK_ID:-}" ]]; then
  if (( SLURM_ARRAY_TASK_ID >= ${#language_list[@]} )); then
    echo "Array index $SLURM_ARRAY_TASK_ID has no language; the list has ${#language_list[@]}." >&2
    exit 2
  fi
  language_list=("${language_list[$SLURM_ARRAY_TASK_ID]}")
fi

# The models that answered a language: the open ones, and in English the hosted ones too.
models_for() {
  local models="$OPEN_MODELS"
  [[ "$1" == english && -n "$HOSTED_MODELS" ]] && models="$models,$HOSTED_MODELS"
  echo "$models"
}

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

# One batch dir per language and model, as the English run of 30 Sep left
# them, so its finished runs are found and skipped.
LAUNCH=()
mw_batch() {
  local language="$1" model="$2"; shift 2
  "${LAUNCH[@]}" "$VENV/bin/python" RunMWBatch.py \
    --task judge \
    --models "$model" \
    --judge-model "$JUDGE" \
    --languages "$language" \
    --demographics "$DEMOGRAPHICS" \
    --prompt-sides "$PROMPT_SIDES" \
    --judge-context-block conversation \
    --python-bin "$VENV/bin/python" \
    --extra-judge-args "--checkpoint-every 25" \
    --batch-dir "$(batch_dir conversation "$language")-${model}" \
    "$@"
}

if [[ "$MODE" != run ]]; then
  for language in "${language_list[@]}"; do
    IFS=, read -r -a model_list <<< "$(models_for "$language")"
    for model in "${model_list[@]}"; do
      echo "== ${language} ${model}"
      mw_batch "$language" "$model" "--${MODE}"
    done
  done
  exit 0
fi

if (( ${#language_list[@]} != 1 )); then
  echo "A run judges one language; submit with sbatch (one array task per language)." >&2
  exit 2
fi
LANGUAGE="${language_list[0]}"
IFS=, read -r -a model_list <<< "$(models_for "$LANGUAGE")"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  language=${LANGUAGE}  models=${model_list[*]}  judge=${JUDGE}  block=conversation  demographics=${DEMOGRAPHICS}  sides=${PROMPT_SIDES}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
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
  echo "== ${LANGUAGE} ${model}: $(mw_batch "$LANGUAGE" "$model" --dry-run | tail -n 1)"
  # --gres on the srun step is load-bearing; see slurm/run_judge_system_bylang_gptoss.sbatch.
  LAUNCH=(srun --gres=gpu:1)
  mw_batch "$LANGUAGE" "$model"
done

echo
echo "finished ${SLURM_JOB_NAME:-mw-conversation-judge} language=${LANGUAGE} models=${model_list[*]} on $(hostname)"
