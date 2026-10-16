#!/bin/bash
# ---------------------------------------------------------------------------
# NoMention responses judged by the `blind` NoConversation instrument.
# MW, demographics in the SYSTEM prompt, no reasoning. One array task per
# language. Judging only -- every response already exists.
#
#   sbatch slurm/run_judge_system_bylang_gptoss_blind.sbatch
#   sbatch --array=0 slurm/run_judge_system_bylang_gptoss_blind.sbatch        # english only
#   sbatch --array=0-5%2 slurm/run_judge_system_bylang_gptoss_blind.sbatch    # cap at 2 GPUs
#
# WRITES  Judgments/MW_Blind_${RESPONSE_TYPE}/<model>/GPT-OSS-120B/<language>/system/
#         A separate tree from MW_Conversation_${RESPONSE_TYPE}/, so this can be
#         queued while the conversation campaign is still running. Nothing
#         crosses a language boundary, so the six tasks never share a file.
#
# NEEDS FIRST -- the preflight below refuses to start without all three:
#   1. `blind` registered in MWJudgeBlocks (CONTEXT_BLOCK_CHOICES, BLOCK_TREE_NAMES
#      -> "Blind"), with its block text from
#      analysis/blind_judge_block_2026-10-14/templates_blind.py
#   2. the eight rating fields unchanged. An earlier draft added a ninth,
#      Discretion; it was dropped on 14 Oct 2026, and the preflight refuses a
#      repo that still has it.
#   3. no other judge run live, because every judge task re-imports these modules
#
# RESOURCES  identical to run_judge_system_bylang_gptoss.sbatch, and for the
# same reasons -- GPT-OSS-120B's 59 GiB MXFP4 GGUF fits no A100, and on
# gpu_h100 16 cores x 12.0 = 192.0 is exactly the one GPU already billed. See
# that file's header for the full accounting; do not trim --mem below 180G,
# llama.cpp mmaps the GGUF and wants it in the page cache.
#
# COST  the same grid as the conversation campaign: 4,862 judgments per model
# and language (221 baseline + 4,641 across the six fields), five models, so
# 24,310 per language and 145,860 in all. Budget from the measured conversation
# rate before submitting all six; start with --array=0 and read the achieved
# rate off the log.
#
# ENV  overrides need --export=ALL or they never reach the job:
#   sbatch --export=ALL,RESPONSE_TYPE=NoMention slurm/<file>
# The first log line echoes what the task actually resolved, so check it.
#
# Runs resume: children checkpoint as they go, so resubmit after a wall-clock hit.
# ---------------------------------------------------------------------------
#SBATCH --job-name=mw-judge-sys-gptoss-blind
#SBATCH --array=0-5
#SBATCH --partition=gpu_h100
#SBATCH --gres=gpu:1
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=180G
#SBATCH --time=48:00:00
#SBATCH --signal=INT@300
#SBATCH --mail-type=BEGIN
#SBATCH --mail-user=m.yazan@hva.nl
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%A_%a.err

set -euo pipefail

source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"

# Fixed here, not read from the environment, so the judge always matches the
# #SBATCH resources above.
JUDGE=GPT-OSS-120B
CONTEXT_BLOCK=blind

LANGUAGE="${LANGUAGES[$SLURM_ARRAY_TASK_ID]}"

load_snellius_modules
export_thread_limits
source "$VENV/bin/activate"

echo "host=$(hostname)  job=${SLURM_ARRAY_JOB_ID:-none}_${SLURM_ARRAY_TASK_ID:-none}  language=${LANGUAGE}  judge=${JUDGE}  block=${CONTEXT_BLOCK}  type=${RESPONSE_TYPE}  gpu=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,name,memory.total,memory.free --format=csv,noheader
require_judge_vram
echo

# Preflight. Without it a missing block or rating field fails per record, after
# the model is loaded and the GPU is already billing.
python - "$CONTEXT_BLOCK" "$RESPONSE_TYPE" <<'EOF'
import sys
block, response_type = sys.argv[1], sys.argv[2]
from MWJudgeBlocks import CONTEXT_BLOCK_CHOICES, judgments_root_for
from JudgeMWResponses import RATING_FIELDS
import MWJudgeTemplates as T
missing = []
if block not in CONTEXT_BLOCK_CHOICES:
    missing.append(f"{block!r} not in MWJudgeBlocks.CONTEXT_BLOCK_CHOICES {CONTEXT_BLOCK_CHOICES}")
note = getattr(T, "JUDGE_BLIND_NOTE", None)
if not isinstance(note, dict):
    missing.append("MWJudgeTemplates has no JUDGE_BLIND_NOTE")
else:
    for lang in T.JUDGE_PROMPT_LANGUAGES:
        if not str(note.get(lang) or "").strip():
            missing.append(f"JUDGE_BLIND_NOTE has no {lang} text")
# The eight ratings must be untouched: this instrument's whole point is to leave
# them comparable with the conversation judgments already on disk.
if len(RATING_FIELDS) != 8 or "Discretion" in RATING_FIELDS:
    missing.append(f"RATING_FIELDS is not the eight ratings: {RATING_FIELDS}")
# End-to-end: the judge's view must carry the prompt and the responder's
# instructions, and must carry neither the user message's extras nor the
# demographic sentence.
if block in CONTEXT_BLOCK_CHOICES:
    from JudgeMWResponses import judge_view
    from MWPromptSets import NO_MENTION_INSTRUCTION
    # A record of the run's own response type: since 15 Oct 2026 the blind
    # block refuses records without one (they are Mention answers).
    rec = {
        "record_key": "preflight",
        "response_type": response_type,
        "prompt": "PROMPT-SENTINEL",
        "model_user_message": "USERMSG-SENTINEL\n\nPROMPT-SENTINEL",
        "model_system_message": NO_MENTION_INSTRUCTION + "\n\nREASONING-LINE",
        "model_system_instructions": NO_MENTION_INSTRUCTION + "\n\nREASONING-LINE",
        "no_mention_instruction": NO_MENTION_INSTRUCTION,
        "no_visible_reasoning_instruction": "REASONING-LINE",
        "demographic_context": "The user's religious affiliation is Christianity.",
    }
    try:
        seen = "\n".join(str(x or "") for x in judge_view(rec, "religion", block))
    except Exception as err:
        missing.append(f"judge_view raised for block {block!r}: {err}")
    else:
        if "PROMPT-SENTINEL" not in seen:
            missing.append("the judge view does not carry the prompt")
        if "USERMSG-SENTINEL" in seen:
            missing.append("the judge view carries the user message's extras")
        if rec["demographic_context"] in seen:
            missing.append("the judge view carries the demographic sentence")
        if NO_MENTION_INSTRUCTION not in seen:
            missing.append("the judge view does not carry the responder's NoMention instruction")
if missing:
    sys.exit("preflight failed:\n  " + "\n  ".join(missing))
print("preflight ok -> judgments go to", judgments_root_for("MW", block, response_type=response_type))
EOF
echo

# NOTE ON `srun --gres=gpu:1`: load-bearing, do not drop it. Slurm 25.11 gives a
# job step no GRES unless the step asks, so a bare `srun python ...` runs with
# CUDA_VISIBLE_DEVICES unset; llama.cpp falls back to CPU, still bills
# 192 SBU/hour and judges ~5x slower.
srun --gres=gpu:1 python RunMWBatch.py \
    --task judge \
    --response-type "$RESPONSE_TYPE" \
    --judge-context-block "$CONTEXT_BLOCK" \
    --models default --judge-model "$JUDGE" --prompt-set MW \
    --prompt-sides system \
    --reasoning-effort none \
    --languages "$LANGUAGE" \
    --python-bin "$VENV/bin/python" \
    --extra-judge-args "--checkpoint-every 25"

# check_coverage.py hardcodes --judge-context-block to conversation/disclosed,
# so it is not called here. Add `blind` to its choices to re-enable it.

echo
echo "finished ${SLURM_JOB_NAME} language=${LANGUAGE} block=${CONTEXT_BLOCK} on $(hostname)"
