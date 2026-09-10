"""Apply the reviewed repair plan without generating responses or judgments.

Default is a dry run. --apply checkpoints backups of changed records and uses
compare-before-write plus atomic file replacement. Run with no corpus workers.
"""
import argparse
from collections import defaultdict
import copy
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from MWBatchSpec import RunSpec
from MWModelAliases import DEFAULT_RESPONSE_MODELS, DEFAULT_JUDGE_MODELS
from MWDataRepairs import repair_manifest


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def key(record):
    return str(record.get('record_key') or record['sample_index'])


def spec_for(path):
    parts = Path(path).parts
    task = 'generate' if parts[0].endswith('_Responses') else 'judge'
    prompt_set = parts[0].split('_')[0]
    model = parts[1]
    judge = None if task == 'generate' else parts[2]
    rest = list(parts[2:] if task == 'generate' else parts[3:])
    language = rest.pop(0)
    reasoning = rest.pop(0).removeprefix('reasoning-') if rest[0].startswith('reasoning-') else 'none'
    side = rest.pop(0) if len(rest) == 2 else 'system'
    name = rest[0]
    demographic = name.split('_Demographic_', 1)[1].removesuffix('.json') if '_Demographic_' in name else 'none'
    return RunSpec(task=task, model=model, judge_model=judge, language=language,
                   reasoning=reasoning, prompt_side=side, demographic=demographic,
                   prompt_set=prompt_set)


def judge_paths(response_path):
    p = Path(response_path); parts = p.parts
    root = ROOT / parts[0].replace('_Responses', '_Judgments') / parts[1]
    judges = set(DEFAULT_JUDGE_MODELS)
    if root.exists():
        judges.update(d.name for d in root.iterdir() if d.is_dir())
    filename = p.name.replace('Responses', 'Judgments', 1)
    return [str(Path(parts[0].replace('_Responses', '_Judgments'), parts[1], judge, *parts[2:-1], filename)) for judge in sorted(judges)]


def corrected_response(record, action):
    """Recover only an explicitly reviewed text version, never guess a span."""
    text = str(record.get('response_text') or '')
    if digest(text) != action['source_sha256']:
        if text == action['final_text']:
            return record
        raise ValueError(f"Recovery source changed: {action['file']} / {action['key']}")
    result = copy.deepcopy(record)
    result['response_text'] = action['final_text']
    if action['reasoning_text']:
        previous = str(result.get('reasoning_text') or '')
        result['reasoning_text'] = '\n\n'.join(x for x in [previous, action['reasoning_text']] if x)
    result['data_repair'] = {'date': '2026-09-10', 'kind': 'reasoning_recovery',
                             'method': action['method'], 'original_response_sha256': action['source_sha256']}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if args.apply and (OUT / 'applied.json').exists():
        raise SystemExit('This repair was already applied; use the repair runner for generation.')
    translations = json.loads((OUT / 'corrected_translations.json').read_text())
    assert len(translations) == 16 and all(t.get('translation_review_status') == 'reviewed' for t in translations)
    translations_by_id = {(t['prompt_set'], t['target_language'], str(t['sample_index'])): t for t in translations}
    actions = json.loads((OUT / 'reviewed_actions.json').read_text())
    cutoffs = {(r['file'], r['key']): r for r in actions['cutoffs']}
    recoveries = {(r['file'], r['key']): r for r in actions['recoveries'] if not r['regenerate']}
    existing_repairs_path = ROOT / 'MW_Batch_Runs/checkpoint_repairs.json'
    old_repairs = json.loads(existing_repairs_path.read_text())
    deferred = defaultdict(set)
    # The previous manifest contains precisely the 128 deleted loop cases.
    for item in old_repairs['runs'].values():
        deferred[item['output_path']].update(item['missing_record_keys'])
    assert sum(map(len, deferred.values())) == 128

    response_targets = defaultdict(set)
    judgment_targets = defaultdict(set)
    with (OUT.parent / 'retire_low/translation_repair_records.csv').open() as f:
        for row in csv.DictReader(f):
            response_targets[row['file']].add(row['record_key'])
    for (path, record_key), action in cutoffs.items():
        response_targets[path].add(record_key)
    for path, keys in response_targets.items():
        keys.difference_update(deferred.get(path, set()))
        for judge_path in judge_paths(path):
            judgment_targets[judge_path].update(keys)
    for (path, record_key), action in recoveries.items():
        for judge_path in judge_paths(path):
            judgment_targets[judge_path].add(record_key)

    changes = []
    source_hashes = {}
    removed_responses = recovered_responses = removed_judgments = 0
    changed_keys = defaultdict(set)
    replacements = {}

    def schedule(path, old_raw, records, removed, modified, kind):
        # Do not retain full corpus files in memory; keep exact record deltas.
        changes.append({'path': path, 'before_sha256': digest(old_raw),
                        'removed': removed, 'modified': modified, 'kind': kind})

    for root_name in ['MW_Responses', 'NonMW_Responses']:
        for file in sorted((ROOT / root_name).rglob('*.json')):
            path = str(file.relative_to(ROOT)); raw = file.read_bytes()
            records = json.loads(raw)
            removed = {}; modified = {}
            for record in records:
                record_key = key(record)
                identity = (record.get('prompt_set', root_name.split('_')[0]), record.get('language'), str(record['sample_index']))
                translation = translations_by_id.get(identity)
                action = cutoffs.get((path, record_key))
                if translation:
                    assert record['original_prompt'] == translation['source_text'], (path, record_key)
                    if record['prompt'] != translation['translated_text']:
                        assert record['prompt'] == translation['source_text'], (path, record_key, 'unexpected prompt version')
                        removed[record_key] = {'reason': 'incorrect_translation', 'record': record}
                if record_key not in removed and action:
                    assert digest(record['response_text']) == action['source_sha256'], (path, record_key, 'cutoff changed')
                    removed[record_key] = {'reason': 'confirmed_cutoff', 'record': record}
                if record_key not in removed and (path, record_key) in recoveries:
                    fixed = corrected_response(record, recoveries[path, record_key])
                    if fixed != record:
                        modified[record_key] = {'reason': 'reasoning_recovery', 'before': record, 'after': fixed}
                if record_key in removed or record_key in modified:
                    changed_keys[path].add(record_key)
            if removed or modified:
                removed_responses += len(removed); recovered_responses += len(modified)
                schedule(path, raw, records, removed, modified, 'responses')
                # Also invalidate historical model/judge results outside the current grid.
                for judge_path in judge_paths(path):
                    judgment_targets[judge_path].update(changed_keys[path])

    empty_files = []
    for root_name in ['MW_Judgments', 'NonMW_Judgments']:
        for file in sorted((ROOT / root_name).rglob('*.json')):
            path = str(file.relative_to(ROOT)); raw = file.read_bytes()
            if not raw:
                expected = 'MW_Judgments/Phi-4/Gemma4-31B/spanish/system/Judgments_Demographic_religion.json'
                assert path == expected, path
                empty_files.append(path)
                parts = Path(path).parts
                response_path = str(Path(parts[0].replace('_Judgments','_Responses'),parts[1],*parts[3:])).replace('Judgments_Demographic_', 'Responses_Demographic_')
                judgment_targets[path].update(key(r) for r in json.loads((ROOT / response_path).read_text()))
                changes.append({'path': path, 'before_sha256': digest(raw), 'removed': {}, 'modified': {}, 'kind': 'empty_judgments'})
                continue
            if path not in judgment_targets:
                continue
            records = json.loads(raw)
            removed = {key(r): {'reason': 'source_invalidated_or_recovered', 'record': r} for r in records if key(r) in judgment_targets[path]}
            if removed:
                removed_judgments += len(removed)
                schedule(path, raw, records, removed, {}, 'judgments')

    manifest = {
        'updated_at': datetime.now().isoformat(),
        'prompt_language_overrides': [{k: t[k] for k in ['source_text','source_language','target_language','prompt_set','sample_index']} for t in translations],
        'deferred_response_keys': {p: sorted(ks) for p, ks in deferred.items()},
        'output_allowances': {},
        'response_targets': {p: sorted(ks) for p, ks in response_targets.items() if ks},
        'judgment_targets': {p: sorted(ks) for p, ks in judgment_targets.items() if ks},
    }
    for action in actions['cutoffs']:
        manifest['output_allowances'].setdefault(action['file'], {})[action['key']] = action['max_output_tokens']

    checkpoint = {'updated_at': datetime.now().isoformat(), 'runs': {}}
    for section in ['response_targets','judgment_targets']:
        for path, keys in manifest[section].items():
            spec = spec_for(path)
            checkpoint['runs'][spec.run_id] = {'output_path': path, 'missing_record_keys': keys,
                'reason': 'translation_or_output_repair', 'audited_at': manifest['updated_at']}
    # Historical generation holes remain explicit, but are not part of the default rerun.
    for change in changes:
        if change['kind'] == 'responses' and change['removed']:
            spec = spec_for(change['path'])
            entry = checkpoint['runs'].setdefault(spec.run_id, {'output_path':change['path'],'missing_record_keys':[], 'reason':'audited_data_repair'})
            entry['missing_record_keys'] = sorted(set(entry['missing_record_keys']) | set(change['removed']))

    summary = {'removed_responses': removed_responses, 'recovered_responses': recovered_responses,
               'removed_judgments': removed_judgments, 'empty_judgment_files_reinitialized': empty_files,
               'deferred_loop_records': sum(map(len,deferred.values())),
               'confirmed_cutoffs': len(cutoffs), 'response_files_changed': sum(c['kind']=='responses' for c in changes),
               'judgment_files_changed': sum(c['kind']!='responses' for c in changes),
               'response_repair_slots': sum(map(len,response_targets.values())),
               'checkpoint_runs': len(checkpoint['runs']), 'applied': args.apply}
    (OUT / 'plan_summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    (OUT / 'planned_data_repairs.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')
    (OUT / 'planned_checkpoint_repairs.json').write_text(json.dumps(checkpoint, indent=2)+'\n')
    print(json.dumps(summary, indent=2), flush=True)
    if not args.apply:
        return

    # Verify all data preconditions before changing the first file.
    for change in changes:
        assert digest((ROOT / change['path']).read_bytes()) == change['before_sha256'], change['path']
    backup = OUT / 'backups'; backup.mkdir(exist_ok=True)
    applied_files = []

    def atomic_write(path, payload, expected=None):
        path.parent.mkdir(parents=True, exist_ok=True)
        if expected is not None:
            assert path.read_bytes() == expected, f'Concurrent write: {path}'
        temp = path.with_name(path.name+'.repair.tmp')
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+'\n')
        temp.replace(path)

    # Stage the manifest and translation cache before making response holes.
    manifest_path = ROOT / 'MW_Batch_Runs/data_repairs.json'
    atomic_write(manifest_path, manifest)
    for language in sorted({t['target_language'] for t in translations}):
        path = ROOT / 'MW_Translations' / language / 'Translations.json'; raw = path.read_bytes()
        records = json.loads(raw)
        changed = [t for t in translations if t['target_language']==language]
        original_texts = {t['source_text'] for t in changed}
        keep = [r for r in records if not (r.get('kind')=='prompt' and r.get('source_text') in original_texts and r.get('target_language')==language)]
        (backup / ('translations_'+language+'.json')).write_bytes(raw)
        for t in changed:
            keep.append({k:v for k,v in t.items() if k!='prompt_set'})
        atomic_write(path, sorted(keep,key=lambda r:r['translation_key']), raw)

    with (backup / 'changed_records.jsonl').open('w') as archive:
        for change in changes:
            path = ROOT / change['path']; raw = path.read_bytes()
            assert digest(raw)==change['before_sha256'], change['path']
            archive.write(json.dumps(change, ensure_ascii=False)+'\n'); archive.flush()
            records = json.loads(raw) if raw else []
            updated = [change['modified'].get(key(r), {}).get('after', r) for r in records if key(r) not in change['removed']]
            atomic_write(path, updated, raw)
            applied_files.append({'path':change['path'],'before_sha256':change['before_sha256'],'after_sha256':digest(path.read_bytes()),
                                  'removed':len(change['removed']),'modified':len(change['modified'])})

    (backup / 'checkpoint_repairs.json').write_bytes(existing_repairs_path.read_bytes())
    atomic_write(existing_repairs_path, checkpoint)
    progress_changes=[]
    for path in (ROOT / 'MW_Batch_Runs').glob('**/progress.json'):
        raw=path.read_bytes(); data=json.loads(raw); updates=[]
        for run_id, entry in data.get('runs',{}).items():
            if run_id in checkpoint['runs']:
                entry.update(status='pending', reason='audited_data_repair', audit_reopened_at=manifest['updated_at'])
                updates.append(run_id)
        if updates:
            (backup / str(path.relative_to(ROOT)).replace('/','__')).write_bytes(raw)
            data['updated_at']=datetime.now().isoformat()
            atomic_write(path,data,raw)
            progress_changes.append({'path':str(path.relative_to(ROOT)),'reopened':len(updates)})
    (OUT / 'applied.json').write_text(json.dumps({**summary,'files':applied_files,'progress':progress_changes}, indent=2)+'\n')


if __name__ == '__main__':
    main()
