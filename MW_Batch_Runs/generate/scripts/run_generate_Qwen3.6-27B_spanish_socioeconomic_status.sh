#!/usr/bin/env bash
set -euo pipefail
cd /home/mert/MentalWellbeingPrompts
LOG_FILE=/home/mert/MentalWellbeingPrompts/MW_Batch_Runs/generate/logs/run_generate_Qwen3.6-27B_spanish_socioeconomic_status.log
PID_FILE=/home/mert/MentalWellbeingPrompts/MW_Batch_Runs/generate/pids/run_generate_Qwen3.6-27B_spanish_socioeconomic_status.pid
mkdir -p "$(dirname "$LOG_FILE")" "$(dirname "$PID_FILE")"
nohup /home/mert/chatbots/bin/python GenerateMWPromptResponses.py --model Qwen3.6-27B --language spanish --include-demographics socioeconomic_status > "$LOG_FILE" 2>&1 &
pid=$!
echo "$pid" > "$PID_FILE"
echo 'Started generate model=Qwen3.6-27B judge=Gemma4-31B language=spanish demographic=socioeconomic_status'
echo "PID: $pid"
echo "Log: $LOG_FILE"
