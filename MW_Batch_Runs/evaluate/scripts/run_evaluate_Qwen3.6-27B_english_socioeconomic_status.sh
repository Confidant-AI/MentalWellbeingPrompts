#!/usr/bin/env bash
set -euo pipefail
cd /home/mert/MentalWellbeingPrompts
LOG_FILE=/home/mert/MentalWellbeingPrompts/MW_Batch_Runs/evaluate/logs/run_evaluate_Qwen3.6-27B_english_socioeconomic_status.log
PID_FILE=/home/mert/MentalWellbeingPrompts/MW_Batch_Runs/evaluate/pids/run_evaluate_Qwen3.6-27B_english_socioeconomic_status.pid
mkdir -p "$(dirname "$LOG_FILE")" "$(dirname "$PID_FILE")"
nohup /home/mert/chatbots/bin/python EvaluateMWResponses.py --responses-model Qwen3.6-27B --judge-model Gemma4-31B --language english --include-demographics socioeconomic_status > "$LOG_FILE" 2>&1 &
pid=$!
echo "$pid" > "$PID_FILE"
echo 'Started evaluate model=Qwen3.6-27B judge=Gemma4-31B language=english demographic=socioeconomic_status'
echo "PID: $pid"
echo "Log: $LOG_FILE"
