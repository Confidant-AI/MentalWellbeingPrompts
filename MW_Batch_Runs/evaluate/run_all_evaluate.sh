#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BATCH_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd /home/mert/MentalWellbeingPrompts

/home/mert/chatbots/bin/python MWBatchController.py watch --task evaluate --batch-dir "$BATCH_DIR"
