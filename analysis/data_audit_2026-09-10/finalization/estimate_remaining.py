"""Estimate remaining GPU time from the coverage snapshot and observed timings."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
coverage = json.loads((HERE / 'coverage_before.json').read_text())
rates = json.loads((HERE.parent / 'followup/rerun_estimates.json').read_text())['generation_throughput']
manifest = json.loads((ROOT / 'MW_Batch_Runs/data_repairs.json').read_text())
old_tokens = {}
with (HERE.parent / 'repairs/backups/changed_records.jsonl').open() as stream:
    for line in stream:
        item = json.loads(line)
        if item['kind'] != 'responses':
            continue
        for key, removed in item['removed'].items():
            old_tokens[item['path'], key] = removed['record']['usage']['completion_tokens']


def hours(generation, judgments, workers):
    core = (generation + judgments * 5.8) / 3600
    return dict(generation_core_hours=generation / 3600,
                judgment_core_hours=judgments * 5.8 / 3600,
                model_workers=workers,
                central_hours=core + workers * 30 / 3600,
                low_hours=core * .75 + workers * 10 / 3600,
                high_hours=core * 1.5 + workers * 60 / 3600)


repair_seconds = repair_judgments = repair_workers = 0
after = {}
for condition in coverage['conditions']:
    judging = workers = 0
    for file in coverage['files']:
        if file['condition'] != condition:
            continue
        path = file['response_file']
        pending = file['missing_response_keys']
        for key in pending:
            # Budget the entire enlarged allowance for the 11 cutoff retries.
            tokens = manifest['output_allowances'].get(path, {}).get(key, old_tokens[path, key])
            repair_seconds += tokens / rates[file['model']]['tokens_per_second']
        repair_judgments += file['repair_judgments_remaining']
        repair_workers += bool(pending) + bool(file['repair_judgments_remaining'])
        remaining = file['judgments_remaining'] - file['repair_judgments_remaining']
        judging += remaining
        workers += remaining > 0
    after[condition] = dict(judgments=judging, **hours(0, judging, workers))

repair = dict(responses=sum(f['missing_responses'] for f in coverage['files']),
              judgments=repair_judgments, **hours(repair_seconds, repair_judgments, repair_workers))
result = dict(coverage_at=coverage['created_at'], repair_job=repair, campaigns_after_repairs=after,
              assumptions=['One L40S per active job, shared weights already cached; no queue time.',
                           'Generation throughput from historical worker tokens/elapsed time; Mistral uses Qwen-27B proxy.',
                           'Translated replies assumed similar length to removed originals; cutoff retries budget full 4096 tokens.',
                           'Default judge 5.8 seconds per record (historical median, only 7 timing runs).',
                           'Each active model worker adds 30 seconds centrally, 10–60 seconds in bounds.',
                           'Bounds apply 0.75–1.5 times inference time; heuristic planning range, not a confidence interval.',
                           'Allow another 10–30 minutes per campaign for checkpoint/no-op processes and final coverage scan.',
                           'Retries, new defective outputs, and deferred repetition work are excluded.'])
result['total_gpu_hours'] = {k: repair[k] + sum(v[k] for v in after.values())
                             for k in ('central_hours', 'low_hours', 'high_hours')}
(HERE / 'time_estimates.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
