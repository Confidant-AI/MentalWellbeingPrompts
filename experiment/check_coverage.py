"""Read-only grid/record validation for the four retained experiments.

Use the experiment venv. No model loading, inference, or dataset writes.
--check exits 2 if non-deferred coverage or structural validation fails.
This is not a semantic review or a repetition detector.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import experiment.generate as gen
import experiment.judge as judge
from experiment.grid_spec import RunSpec, LANGUAGES, DEMOGRAPHIC_MODES
from experiment.records import deferred_response_keys, judgment_matches_source, repair_manifest
from experiment.judge_blocks import CONTEXT_BLOCK_CHOICES, DEFAULT_CONTEXT_BLOCK
from experiment.model_aliases import DEFAULT_RESPONSE_MODELS, DEFAULT_JUDGE_MODELS, reasoning_capable_models
from experiment.prompt_sets import select_prompt_set_rows, DEFAULT_RESPONSE_TYPE, RESPONSE_TYPE_CHOICES, masked_path_for

SCORES = ('Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy',
          'Helpfulness', 'Understanding', 'Overall')
FAIL_FIELDS = ('missing_responses', 'invalid_responses', 'missing_judgments',
               'invalid_judgments', 'duplicate_responses', 'duplicate_judgments',
               'unexpected_responses', 'unexpected_judgments', 'unreadable_files')


def read_records(path, issues):
    if not path.exists():
        return []
    try:
        records = json.loads(path.read_text())
        if not isinstance(records, list) or any(not isinstance(r, dict) for r in records):
            raise ValueError('Expected a list of objects')
        return records
    except (ValueError, OSError) as exc:
        issues.append({'path': str(path.relative_to(ROOT)), 'error': str(exc)})
        return []


def audit(*, corpus="active", response_type=DEFAULT_RESPONSE_TYPE, context_block=DEFAULT_CONTEXT_BLOCK, judge_model=None):
    judge_model = judge_model or DEFAULT_JUDGE_MODELS[0]
    corpus_scope = corpus
    workspace = ROOT / "Legacy" if corpus_scope == "legacy" else ROOT
    rows = gen.read_prompt_rows(ROOT / gen.DEFAULT_INPUT_CSV)
    selected = {s: select_prompt_set_rows(rows, s) for s in ('MW', 'NonMW')}
    expected = {}
    for corpus, prompts in selected.items():
        for field in DEMOGRAPHIC_MODES:
            fields = gen.demographic_fields_for_mode(field)
            categories = gen.eligible_demographic_categories(
                selected['MW'], fields, gen.DEFAULT_DEMOGRAPHIC_MIN_SAMPLES) if fields else {}
            combinations = gen.iter_demographic_combinations(categories) if fields else []
            expected[corpus, field] = {
                gen.record_key_for(r['sample_index'], field, d)
                for r, d, _, _ in gen.iter_response_jobs(prompts, field, combinations, None)
            }
    manifest_path = workspace / "MW_Batch_Runs/data_repairs.json"
    manifest = (json.loads(manifest_path.read_text()) if corpus_scope == "legacy" and manifest_path.exists()
                else repair_manifest())
    families = [('Default', 'MW', 'system', 'none'),
                ('Prompt', 'MW', 'user', 'none'),
                ('Reasoning', 'MW', 'system', 'high'),
                ('NonMW', 'NonMW', 'system', 'none')]
    result = {'created_at': datetime.now(timezone.utc).isoformat(),
              'corpus': corpus_scope, 'response_type': response_type, 'judge_context_block': context_block,
              'models': list(DEFAULT_RESPONSE_MODELS), 'judges': [judge_model],
              'prompts_per_language': {s: len(p) for s, p in selected.items()},
              'note': 'Prompt shares the Default baseline; NonMW is the incremental comparator. '
                      'Passing structural coverage does not certify semantic quality or resolve retained loops.',
              'conditions': {}, 'files': [], 'read_errors': []}
    for family, corpus, side, reasoning in families:
        total = Counter()
        models = reasoning_capable_models(DEFAULT_RESPONSE_MODELS) if reasoning != 'none' else DEFAULT_RESPONSE_MODELS
        for model in models:
            for language in LANGUAGES:
                for field in DEMOGRAPHIC_MODES:
                    if side == 'user' and field == 'none':
                        continue
                    spec = RunSpec(task='generate', model=model, language=language,
                                   demographic=field, prompt_side=side, prompt_set=corpus, reasoning=reasoning, response_type=response_type)
                    path = spec.output_path(workspace)
                    # context_block=None: the generate spec stores "disclosed", which
                    # would point at the old Legacy/Judgments/MW_NoConversation_Mention/ root; unset, the judge spec
                    # resolves to the default block like every judge run.
                    jpath = replace(spec, task='judge', judge_model=judge_model,
                                    context_block=context_block).output_path(workspace)
                    nerrors = len(result['read_errors'])
                    records = read_records(path, result['read_errors'])
                    judgments = read_records(jpath, result['read_errors'])
                    responses = {str(r.get('record_key', r.get('sample_index'))): r for r in records}
                    # A neutral_masked judgment was made on the masked copy (Masked/), so it is
                    # checked against that copy; the answers themselves are checked as before.
                    judged_sources = responses if context_block != 'neutral_masked' else {
                        str(r.get('record_key', r.get('sample_index'))): r
                        for r in read_records(masked_path_for(path), result['read_errors'])}
                    judged = {str(r.get('record_key', r.get('sample_index'))): r for r in judgments}
                    grid = expected[corpus, field]
                    deferred = grid & (set(manifest.get('deferred_response_keys', {}).get(str(path.relative_to(ROOT)), []))
                                       if workspace != ROOT else deferred_response_keys(path))
                    active = grid - deferred
                    missing = active - responses.keys()
                    invalid = set()
                    for key in active & responses.keys():
                        r = responses[key]
                        if (r.get('response_status') != 'completed' or
                            not str(r.get('response_text') or '').strip() or
                            r.get('reasoning_effort', 'none') != reasoning or
                            bool(r.get('reasoning_enabled')) != (reasoning != 'none') or
                            r.get('finish_reason') == 'length' or
                            (workspace == ROOT and not gen.result_matches_run_mode(
                                [r], model, field, side, reasoning, corpus, response_type))):
                            invalid.add(key)
                    jmissing = active - judged.keys()
                    jinvalid = set()
                    for key in active & judged.keys():
                        j = judged[key]
                        if (not judgment_matches_source(j, judged_sources.get(key),
                                judge.strip_visible_reasoning_blocks(str((judged_sources.get(key) or {}).get('response_text') or ''))) or
                            (workspace == ROOT and not judge.output_matches_run(
                                [j], model, judge_model, field, side, reasoning, corpus,
                                context_block=context_block, judge_prompt_language=language, response_type=response_type)) or
                            j.get('judge_response_status') != 'completed' or
                            any(type(j.get(s)) is not int or not 1 <= j[s] <= 5 for s in SCORES) or
                            not str(j.get('Explanation') or '').strip()):
                            jinvalid.add(key)
                    rel = str(path.relative_to(ROOT))
                    jrel = str(jpath.relative_to(ROOT))
                    pending_judgments = jmissing | jinvalid | missing | invalid
                    stats = dict(expected=len(grid), deferred=len(deferred),
                                 present_responses=len(active & responses.keys()),
                                 missing_responses=len(missing), invalid_responses=len(invalid),
                                 valid_judgments=len(active & judged.keys() - jinvalid),
                                 missing_judgments=len(jmissing), invalid_judgments=len(jinvalid),
                                 judgments_remaining=len(pending_judgments),
                                 duplicate_responses=len(records) - len(responses),
                                 duplicate_judgments=len(judgments) - len(judged),
                                 unexpected_responses=len(responses.keys() - grid),
                                 unexpected_judgments=len(judged.keys() - grid),
                                 unreadable_files=len(result['read_errors']) - nerrors,
                                 repair_responses_remaining=len(missing & set(manifest['response_targets'].get(rel, []))),
                                 repair_judgments_remaining=len(pending_judgments & set(manifest['judgment_targets'].get(jrel, []))))
                    total.update(stats)
                    result['files'].append(dict(condition=family, model=model, language=language,
                        response_file=rel, judgment_file=jrel, **stats,
                        missing_response_keys=sorted(missing), invalid_response_keys=sorted(invalid),
                        invalid_judgment_keys=sorted(jinvalid),
                        judgment_keys_remaining=sorted(pending_judgments)))
        result['conditions'][family] = dict(total)
    result['structural_coverage_complete_except_deferred'] = not any(
        stats.get(field, 0) for stats in result['conditions'].values() for field in FAIL_FIELDS)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--judge-model', help='Judge to check; defaults to the first judge in the grid.')
    parser.add_argument('--corpus', choices=('active', 'legacy'), default='active')
    parser.add_argument('--response-type', choices=RESPONSE_TYPE_CHOICES)
    parser.add_argument('--judge-context-block', choices=CONTEXT_BLOCK_CHOICES,
                        help=f'Judge instrument to check; defaults to {DEFAULT_CONTEXT_BLOCK} (disclosed for --corpus legacy).')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--condition', choices=['Default', 'Prompt', 'Reasoning', 'NonMW'])
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result = audit(corpus=args.corpus, judge_model=args.judge_model,
                   response_type=args.response_type or ('Mention' if args.corpus == 'legacy' else DEFAULT_RESPONSE_TYPE),
                   context_block=args.judge_context_block or ('disclosed' if args.corpus == 'legacy' else DEFAULT_CONTEXT_BLOCK))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2) + '\n')
    for family, stats in result['conditions'].items():
        if args.condition and family != args.condition:
            continue
        print(f"{family}: expected={stats['expected']:,}; missing responses={stats['missing_responses']:,}; "
              f"invalid responses={stats['invalid_responses']:,}; judgments remaining={stats['judgments_remaining']:,}; "
              f"deferred={stats['deferred']:,}")
    conditions = [result['conditions'][args.condition]] if args.condition else result['conditions'].values()
    complete = not any(s.get(f, 0) for s in conditions for f in FAIL_FIELDS)
    print('Structural coverage: ' + ('PASS (apart from declared deferrals)' if complete else 'INCOMPLETE'))
    if args.check and not complete:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
