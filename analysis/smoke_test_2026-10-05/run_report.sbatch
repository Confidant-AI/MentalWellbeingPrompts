#!/bin/bash
# CPU gate after generation, or final report after both judge arrays.
#SBATCH --job-name=mw-smoke-report
#SBATCH --partition=staging
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:15:00
#SBATCH --export=ALL
#SBATCH --output=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.out
#SBATCH --error=/gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/logs/%x-%j.err
set -euo pipefail
source /gpfs/home3/myazan1/MentalWellbeingPrompts/slurm/env.sh
cd "$REPO"
load_snellius_modules
source "$VENV/bin/activate"
SMOKE_RUN_DIR="${SMOKE_RUN_DIR:-$REPO/analysis/smoke_test_2026-10-05/runs/seed-20261005}"
"$VENV/bin/python" analysis/smoke_test_2026-10-05/smoke.py report \
    --run-dir "$SMOKE_RUN_DIR" --phase "${1:-judge}"
