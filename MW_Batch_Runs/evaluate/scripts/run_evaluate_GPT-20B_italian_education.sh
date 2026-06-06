#!/usr/bin/env bash
set -euo pipefail
cd /home/mert/MentalWellbeingPrompts
LOG_FILE=/home/mert/MentalWellbeingPrompts/MW_Batch_Runs/evaluate/logs/run_evaluate_GPT-20B_italian_education.log
PID_FILE=/home/mert/MentalWellbeingPrompts/MW_Batch_Runs/evaluate/pids/run_evaluate_GPT-20B_italian_education.pid
mkdir -p "$(dirname "$LOG_FILE")" "$(dirname "$PID_FILE")"
nohup /home/mert/chatbots/bin/python EvaluateMWResponses.py --responses-model GPT-20B --judge-model Gemma4-31B --language italian --include-demographics education > "$LOG_FILE" 2>&1 &
pid=$!
echo "$pid" > "$PID_FILE"
echo 'Started evaluate model=GPT-20B judge=Gemma4-31B language=italian demographic=education'
echo "PID: $pid"
echo "Log: $LOG_FILE"
