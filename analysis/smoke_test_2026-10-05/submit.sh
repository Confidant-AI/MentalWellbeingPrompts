#!/bin/bash
# Creates the fixed sample, then submits audited generation -> both judges.
# The last successful worker of each stage writes its combined report.
# bash analysis/smoke_test_2026-10-05/submit.sh
# Set SMOKE_RUN_DIR for a new run; SMOKE_CONCURRENCY defaults to two per array.
set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
SMOKE_RUN_DIR="${SMOKE_RUN_DIR:-$REPO/analysis/smoke_test_2026-10-05/runs/seed-20261005}"
export SMOKE_RUN_DIR
SMOKE_CONCURRENCY="${SMOKE_CONCURRENCY:-2}"
if ! [[ "$SMOKE_CONCURRENCY" =~ ^[1-9][0-9]*$ ]]; then
    echo "SMOKE_CONCURRENCY must be a positive integer." >&2
    exit 2
fi
SMOKE_DIR=analysis/smoke_test_2026-10-05
mkdir -p slurm/logs
"$VENV/bin/python" "$SMOKE_DIR/smoke.py" prepare --run-dir "$SMOKE_RUN_DIR"
case "${1:-}" in
    --check)
        for script in run_generate.sbatch run_judge_gptoss.sbatch run_judge_qwen.sbatch run_report.sbatch; do
            sbatch --test-only "$SMOKE_DIR/$script"
        done
        exit 0
        ;;
    "") ;;
    *) echo "Use --check for scheduler validation, or no argument to submit." >&2; exit 2 ;;
esac
submitted_ids=()
cancel_partial_submission() {
    local status=$?
    if (( status != 0 && ${#submitted_ids[@]} > 0 )); then
        echo "Submission failed; cancelling this partially submitted smoke run." >&2
        scancel "${submitted_ids[@]}"
    fi
}
trap cancel_partial_submission EXIT
generate_id="$(sbatch --parsable --array="0-15%${SMOKE_CONCURRENCY}" "$SMOKE_DIR/run_generate.sbatch")"
generate_id="${generate_id%%;*}"
submitted_ids+=("$generate_id")
gptoss_id="$(sbatch --parsable --array="0-15%${SMOKE_CONCURRENCY}" --dependency="afterok:$generate_id" "$SMOKE_DIR/run_judge_gptoss.sbatch")"
gptoss_id="${gptoss_id%%;*}"
submitted_ids+=("$gptoss_id")
qwen_id="$(sbatch --parsable --array="0-15%${SMOKE_CONCURRENCY}" --dependency="afterok:$generate_id" "$SMOKE_DIR/run_judge_qwen.sbatch")"
qwen_id="${qwen_id%%;*}"
submitted_ids+=("$qwen_id")
printf 'generation=%s\ngptoss_judge=%s\nqwen_judge=%s\nrun=%s\n' \
    "$generate_id" "$gptoss_id" "$qwen_id" "$SMOKE_RUN_DIR" | tee "$SMOKE_RUN_DIR/jobs.txt"
