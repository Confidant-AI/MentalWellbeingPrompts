#!/usr/bin/env bash
# Disclosure-control judging: English, the five open-weight response models,
# GPT-OSS-120B. See MWDisclosureControl.py for the design.
#
# Judges the stored prompt-only baseline answers again, once under each
# demographic field's disclosure block (6 arms) and once under the plain block
# (a same-session rerun: the noise floor).
#   5 models x 7 arms x 221 answers = 7,735 judgments: ~4 h at ~1.9 s per
#   judgment on one H100, plus a ~78 s model load for each of the 35 runs.
#
# Writes  MW_Judgments_DisclosureControl/<model>/GPT-OSS-120B/english/Judgments_Disclosed_<arm>.json
# State   MW_Batch_Runs/disclosure-control-english-GPT-OSS-120B[-<model>]/{progress.json,logs/}
#
# Run from the repository root, in the environment your judge jobs use
# (python with llama-cpp-python; HF_HOME pointing at the cache that already
# holds the GPT-OSS weights). Slurm exports that environment to the job.
#   bash RunMWDisclosureControl.sh --dry-run    list the 35 runs and their commands
#   bash RunMWDisclosureControl.sh --status     done / pending for each run
#   bash RunMWDisclosureControl.sh              run everything in the foreground
#   sbatch RunMWDisclosureControl.sh            one H100, the models one after another (~5 h)
#   sbatch --array=0-4 RunMWDisclosureControl.sh   one H100 per model (~1 h each)
# sbatch writes to slurm/logs/, which must exist. Running again resumes:
# finished runs are skipped and partial files are extended.
# Overrides: PYTHON_BIN, MODELS, LANGUAGE, JUDGE, ARMS, BATCH_DIR, SKIP_GPU_CHECK=1.
#
#SBATCH --job-name=mw-disclosure-control-en
#SBATCH --partition=gpu_h100
#SBATCH --gpus=1
#SBATCH --cpus-per-task=16
#SBATCH --time=08:00:00
#SBATCH --output=slurm/logs/%x-%j.out

set -euo pipefail

# Under sbatch the script runs from a spooled copy, so work from the submit dir.
cd "${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
if [[ ! -f RunMWBatch.py || ! -f MWDisclosureControl.py ]]; then
  echo "Run this from the repository root: RunMWBatch.py or MWDisclosureControl.py is missing in $PWD." >&2
  exit 2
fi

PYTHON_BIN="${PYTHON_BIN:-$(command -v python3 || command -v python || true)}"
if [[ -z "$PYTHON_BIN" ]]; then
  echo "No python on PATH. Activate the judge environment or set PYTHON_BIN." >&2
  exit 2
fi
MODELS="${MODELS:-Gemma4-26B,MistralSmall3.2-24B,Phi-4,Qwen3.6-27B,GLM4.7-Flash}"
LANGUAGE="${LANGUAGE:-english}"
JUDGE="${JUDGE:-GPT-OSS-120B}"
# "none" first, so each model's noise floor exists before its disclosed arms.
ARMS="${ARMS:-none,all}"
BATCH_DIR="${BATCH_DIR:-MW_Batch_Runs/disclosure-control-${LANGUAGE}-${JUDGE}}"

# In a job array each task takes one model and a batch dir of its own, since
# two runners must never write one progress.json.
if [[ -n "${SLURM_ARRAY_TASK_ID:-}" ]]; then
  IFS=, read -r -a model_list <<< "$MODELS"
  if (( SLURM_ARRAY_TASK_ID >= ${#model_list[@]} )); then
    echo "Array index $SLURM_ARRAY_TASK_ID has no model; MODELS lists ${#model_list[@]}." >&2
    exit 2
  fi
  MODELS="${model_list[$SLURM_ARRAY_TASK_ID]}"
  BATCH_DIR="${BATCH_DIR}-${MODELS}"
fi

batch=(
  "$PYTHON_BIN" RunMWBatch.py
  --task judge
  --models "$MODELS"
  --judge-model "$JUDGE"
  --languages "$LANGUAGE"
  --demographics none
  --disclosure-fields "$ARMS"
  --batch-dir "$BATCH_DIR"
  --python-bin "$PYTHON_BIN"
)

case "${1:-}" in
  --dry-run|--status) exec "${batch[@]}" "$1" ;;
  "") ;;
  *) echo "Unknown option '$1'. Use --dry-run, --status, or no option to run." >&2; exit 2 ;;
esac

# Preflight: nothing below spends GPU time until these pass.
if ! test_log="$("$PYTHON_BIN" -m unittest tests/test_disclosure_control.py 2>&1)"; then
  printf '%s\n' "$test_log" >&2
  echo "tests/test_disclosure_control.py failed; not starting the judge." >&2
  exit 4
fi

if [[ "${SKIP_GPU_CHECK:-0}" != 1 ]]; then
  if ! command -v nvidia-smi >/dev/null 2>&1; then
    echo "nvidia-smi not found. Run this on a GPU node, or set SKIP_GPU_CHECK=1." >&2
    exit 3
  fi
  mem_mib="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -n 1 | tr -d ' ')"
  # GPT-OSS-120B takes ~62 GB with the KV cache at n_ctx 8192. On a smaller
  # card LlamaCppJudge steps the offload down and the run slows to days.
  if (( mem_mib < 64000 )); then
    echo "GPU has ${mem_mib} MiB; GPT-OSS-120B needs about 62 GB. Use an H100, or set SKIP_GPU_CHECK=1." >&2
    exit 3
  fi
fi

if [[ -z "${HF_HOME:-}${HF_HUB_CACHE:-}" ]]; then
  echo "Note: HF_HOME is unset, so the 59 GB GPT-OSS weights resolve to ~/.cache/huggingface." \
       "Export the HF_HOME your judge jobs use to avoid a second download." >&2
fi

echo "Disclosure control | models: $MODELS | language: $LANGUAGE | judge: $JUDGE | arms: $ARMS"
echo "python: $PYTHON_BIN | batch dir: $BATCH_DIR | host: $(hostname)"
"${batch[@]}" --dry-run | tail -n 1
exec "${batch[@]}"
