"""Estimate repair workloads from audit records and historical worker timings.

No inference calls or source-data writes. Run from the repository root.
"""
from pathlib import Path
import collections as C
import csv
import hashlib
import json
import re
import sqlite3
import statistics

OUT = Path(__file__).resolve().parent
AUDIT = OUT.parent
SNAPSHOT = Path((AUDIT / 'snapshot_path.txt').read_text().strip())
DB = sqlite3.connect((AUDIT / 'database_path.txt').read_text().strip())
DB.row_factory = sqlite3.Row
MODELS = ['Gemma4-26B', 'MistralSmall3.2-24B', 'Phi-4', 'Qwen3.6-27B', 'GLM4.7-Flash']
THINKERS = ['Gemma4-26B', 'Qwen3.6-27B', 'GLM4.7-Flash']
JUDGE_SECONDS = 5.8

timings = list(csv.DictReader((OUT / 'timing_runs.csv').open()))
token_timings = []
for run in timings:
    if run['task'] != 'generate':
        continue
    text = Path(run['log']).read_text(errors='replace')
    segment = re.split(r'^===== .+ =====$', text, flags=re.M)[-1]
    output = re.search(r'Done\. Wrote \d+ total records to (.+)', segment)
    if not output:
        continue
    source = SNAPSHOT / output.group(1).strip()
    if not source.exists():
        continue
    records = json.loads(source.read_text())
    by_key = {(str(r['sample_index']), int(r.get('demographic_combination_id') or 0)): r for r in records}
    processed = re.findall(r'^Processed sample_index=(\S+)(?: combination_id=(\d+))? \(', segment, flags=re.M)
    if len(processed) != int(run['records']):
        continue
    tokens = 0
    missing = 0
    for sample, combination in processed:
        record = by_key.get((sample, int(combination or 0)))
        if record:
            tokens += record['usage']['completion_tokens']
        else:
            # The removed high-reasoning rows used the full 6144-token cap.
            missing += 1
            tokens += 6144
    token_timings.append({**run, 'completion_tokens': tokens, 'tokens_per_second': tokens / float(run['seconds']), 'removed_rows_imputed_at_cap': missing})

rates = {}
for model in MODELS:
    runs = [r for r in token_timings if r['model'] == model]
    if runs:
        rates[model] = dict(tokens_per_second=sum(r['completion_tokens'] for r in runs) / sum(float(r['seconds']) for r in runs), runs=len(runs), provenance='observed completion tokens / worker elapsed time')
rates['MistralSmall3.2-24B'] = dict(tokens_per_second=rates['Qwen3.6-27B']['tokens_per_second'], runs=0, provenance='Qwen dense-27B throughput proxy; no usable Mistral generation timing log remained')

fallback = {}
for row in DB.execute('SELECT model,reasoning,AVG(completion) tokens FROM responses GROUP BY 1,2'):
    fallback[row['model'], row['reasoning']] = row['tokens']

categories = json.load(open('analysis/default_experiment/audit.json'))['categories']
conditions = [('none', None)] + categories
translation_rows = list(csv.DictReader((AUDIT / 'confirmed_translation_skips.csv').open()))
jobs = []

def make_job(corpus, model, language, effort, side, field, value, sample, family):
    suffix = '' if field == 'none' else '::' + hashlib.sha1(json.dumps({field: value}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
    key = sample + suffix
    path = Path('Legacy/Responses') / (corpus + '_Mention') / model / language
    if effort != 'none':
        path /= 'reasoning'
    if field != 'none':
        path /= side
    path /= 'Responses.json' if field == 'none' else 'Responses_Demographic_' + field + '.json'
    current = DB.execute('SELECT completion FROM responses WHERE file=? AND key=?', (str(path), key)).fetchone()
    tokens = current['completion'] if current else fallback.get((model, effort), fallback[(model, 'high' if effort != 'none' else 'none')])
    return dict(family=family, prompt_set=corpus, model=model, language=language, reasoning=effort, side='baseline' if field == 'none' else side, field=field, sample_index=sample, record_key=key, file=str(path), exists_in_snapshot=current is not None, estimated_output_tokens=tokens, generation_seconds=tokens / rates[model]['tokens_per_second'], judgment_seconds=JUDGE_SECONDS)

for item in translation_rows:
    ps, language, sample = item['prompt_set'], item['language'], item['sample']
    for model in MODELS:
        for field, value in conditions:
            jobs.append(make_job(ps, model, language, 'none', 'system', field, value, sample, 'Default' if ps == 'MW' else 'NonMW increment'))
            if ps == 'MW' and field != 'none':
                jobs.append(make_job(ps, model, language, 'none', 'user', field, value, sample, 'Prompt increment'))
    if ps == 'MW':
        for model in THINKERS:
            for effort in ['low', 'high']:
                for field, value in conditions:
                    jobs.append(make_job(ps, model, language, effort, 'system', field, value, sample, 'Reasoning-' + effort + ' increment'))

def summarize(items):
    n = len(items)
    generation = sum(r['generation_seconds'] for r in items) / 3600
    judging = sum(r['judgment_seconds'] for r in items) / 3600
    files = len({r['file'] for r in items})
    # Current runner launches a separate worker for each demographic file,
    # for generation and judging. Loading assumptions are explicit, not measured.
    overhead_low = files * 2 * 10 / 3600
    overhead_high = files * 2 * 60 / 3600
    return dict(responses=n, judgments=n, generation_files=files, generation_gpu_hours=generation, judging_gpu_hours=judging, core_gpu_hours=generation + judging, total_gpu_hours_central=generation + judging + files / 60, total_gpu_hours_low=(generation + judging) * .75 + overhead_low, total_gpu_hours_high=(generation + judging) * 1.5 + overhead_high, model_load_hours_at_10s=overhead_low, model_load_hours_at_60s=overhead_high)

groups = {}
for family in dict.fromkeys(r['family'] for r in jobs):
    groups[family] = summarize([r for r in jobs if r['family'] == family])

cap_jobs = []
for r in DB.execute("SELECT * FROM responses WHERE model!='Gemma4-12B' AND capped=1"):
    cap_jobs.append(dict(file=r['file'], record_key=r['key'], model=r['model'], generation_seconds=r['completion'] / rates[r['model']]['tokens_per_second'], judgment_seconds=JUDGE_SECONDS))

translations = [r for p in (SNAPSHOT / 'MW_Translations').glob('*/Translations.json') for r in json.loads(p.read_text())]
input_tokens = output_tokens = 0
for item in translation_rows:
    comparable = [r for r in translations if str(r.get('sample_index')) == item['sample'] and r.get('kind') == 'prompt' and r.get('translation_status') == 'translated' and r.get('translation_usage')]
    input_tokens += statistics.mean(r['translation_usage']['input_tokens'] for r in comparable)
    output_tokens += statistics.mean(r['translation_usage']['output_tokens'] for r in comparable)

result = dict(model_scope=MODELS, judge_scope=['Qwen3.6-35B'], generation_throughput=rates, translation_unique_calls=16,
              translation_estimated_input_tokens=input_tokens, translation_estimated_output_tokens=output_tokens,
              translation_estimated_usd=(input_tokens * .75 + output_tokens * 4.5) / 1e6,
              translation_output_cap_usd=(input_tokens * .75 + 16 * 1024 * 4.5) / 1e6,
              translation_reruns_by_condition=groups, translation_reruns_total=summarize(jobs),
              translation_reruns_by_language={language: summarize([r for r in jobs if r['language']==language]) for language in sorted({r['language'] for r in jobs})},
              existing_translation_affected_responses=sum(r['exists_in_snapshot'] for r in jobs),
              token_cap_reruns=summarize(cap_jobs),
              token_cap_reruns_at_double_output=summarize([{**r, 'generation_seconds': r['generation_seconds'] * 2} for r in cap_jobs]),
              overlap_translation_and_cap=sum((r['file'], r['record_key']) in {(x['file'], x['record_key']) for x in jobs} for r in cap_jobs),
              assumptions=['One Qwen judgment per regenerated answer', 'Same current generation budgets; output-token histories are estimates of rerun length', 'Double-output scenario assumes every capped answer consumes twice its previous output tokens; judge time is held fixed', 'No queue delay included', 'Historical runs may use different GPUs; Mistral uses a throughput proxy', 'Bounds allow 0.75x–1.5x core runtime and 10–60 seconds loading per file per stage', 'No inference, translation, regeneration, or job submission was executed'])
assert len(jobs) == len({(r['file'], r['record_key']) for r in jobs}) == 3893
(OUT / 'rerun_estimates.json').write_text(json.dumps(result, indent=2))
for name, rows in [('translation_rerun_records.csv', jobs), ('token_cap_rerun_records.csv', cap_jobs), ('token_timing_runs.csv', token_timings)]:
    with (OUT / name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(json.dumps(result, indent=2))
