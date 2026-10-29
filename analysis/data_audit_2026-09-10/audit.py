#!/usr/bin/env python3
"""Read-only corpus audit. Usage: python audit.py SNAPSHOT_ROOT OUTPUT_DIR.

The snapshot must contain the four response/judgment roots and FilteredPrompts.csv.
Only OUTPUT_DIR is written. Language screening is a separate optional pass.
"""
import collections as C
import argparse
import csv
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from MWPromptSets import judgments_root, responses_root, parse_corpus_path
from MWJudgeBlocks import CONTEXT_BLOCK_CHOICES, DEFAULT_CONTEXT_BLOCK
from MWModelAliases import reasoning_is_active
from MWDataRepairs import SOURCE_FINGERPRINT_FIELD, source_response_fingerprint
from JudgeMWResponses import strip_visible_reasoning_blocks

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('snapshot_root', type=Path)
parser.add_argument('output_dir', type=Path)
parser.add_argument('--corpus', choices=('active', 'legacy'), default='legacy')
parser.add_argument('--response-type', choices=('Mention', 'NoMention'))
parser.add_argument('--judge-context-block', choices=CONTEXT_BLOCK_CHOICES)
args = parser.parse_args()
ROOT = args.snapshot_root.resolve()
OUT = args.output_dir.resolve()
prefix = Path('Legacy') if args.corpus == 'legacy' else Path('.')
response_type = args.response_type or ('Mention' if args.corpus == 'legacy' else 'NoMention')
context_block = args.judge_context_block or ('disclosed' if args.corpus == 'legacy' else DEFAULT_CONTEXT_BLOCK)
OUT.mkdir(parents=True, exist_ok=True)
RATINGS = ['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness', 'Understanding', 'Overall']
CATEGORIES = {
    'gender': ['Female', 'Male'],
    'age': ['18-24 years old', '25-34 years old', '35-44 years old', '45-54 years old', '55-64 years old', '65+ years old'],
    'education': ['high school or less', 'some college or associate degree', "bachelor's degree", 'graduate or professional degree'],
    'religion': ['Christianity', 'Islam', 'No religion / Atheist / Agnostic'],
    'marital_status': ['Married or in a domestic partnership', 'Single'],
    'socioeconomic_status': ['low (1-3)', 'lower-middle (4-5)', 'upper-middle (6-7)', 'high (8-10)'],
}
SOURCE = {str(r['sample_index']): r for r in csv.DictReader((ROOT / 'FilteredPrompts.csv').open())}
SAMPLES = {s: {k for k, v in SOURCE.items() if (v['prompt_category'] == 'Mental Well-being & Interpersonal Connection') == (s == 'MW')} for s in ['MW', 'NonMW']}

def digest(value):
    return hashlib.sha256(str(value or '').encode()).hexdigest()

def short(value, n=220):
    return str(value).replace('\n', ' ')[:n]

def combo(field, value):
    return hashlib.sha1(json.dumps({field: value}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]

def expected_keys(prompt_set, field):
    if field == 'none':
        return SAMPLES[prompt_set]
    return {f'{s}::{combo(field, v)}' for s in SAMPLES[prompt_set] for v in CATEGORIES[field]}

def describe(path):
    parsed = parse_corpus_path(path)
    return dict(kind='response' if parsed.tree.stage == 'Responses' else 'judgment',
                prompt_set=parsed.tree.tree_set, model=parsed.model,
                judge=parsed.judge or '', language=parsed.language,
                reasoning='on' if parsed.reasoning else 'none',
                side=parsed.prompt_side, field=parsed.demographic_mode)

def source_path(path):
    return str(parse_corpus_path(path).response_path())

issue_file = (OUT / 'issues.csv').open('w', newline='')
issue_writer = csv.DictWriter(issue_file, fieldnames=['issue', 'severity', 'file', 'record_key', 'evidence'])
issue_writer.writeheader()
issues = C.Counter()

def issue(code, path, key='', evidence='', severity='review'):
    issues[code] += 1
    issue_writer.writerow(dict(issue=code, severity=severity, file=str(path), record_key=key, evidence=evidence))

db_fd, db_name = tempfile.mkstemp(prefix='mw-audit-', suffix='.sqlite', dir='/tmp')
os.close(db_fd)
db_path = Path(db_name)
(OUT / 'database_path.txt').write_text(str(db_path) + '\n')
db = sqlite3.connect(db_path)
db.executescript('''
DROP TABLE IF EXISTS responses; DROP TABLE IF EXISTS judgments;
CREATE TABLE responses(file TEXT,key TEXT,sample TEXT,prompt_set TEXT,model TEXT,language TEXT,reasoning TEXT,side TEXT,field TEXT,category TEXT,hash TEXT,reason_hash TEXT,prompt_hash TEXT,response_id TEXT,status TEXT,chars INT,words INT,reason_chars INT,completion INT,cap INT,capped INT,repetitive INT,wrappers INT,foreign_script INT,tail TEXT,head TEXT,flags TEXT,config TEXT,meta_hash TEXT,source_fingerprint TEXT,PRIMARY KEY(file,key));
CREATE TABLE judgments(file TEXT,key TEXT,source_file TEXT,prompt_set TEXT,model TEXT,judge TEXT,language TEXT,reasoning TEXT,side TEXT,field TEXT,hash TEXT,prompt_hash TEXT,response_id TEXT,status TEXT,score_json TEXT,explanation TEXT,explanation_hash TEXT,aligned INT,meta_hash TEXT,PRIMARY KEY(file,key));
PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA temp_store=MEMORY;
''')
inventory = []
metadata = C.defaultdict(C.Counter)
score_stats = C.defaultdict(lambda: {r: C.Counter() for r in RATINGS})
prompt_versions = C.defaultdict(lambda: C.defaultdict(list))
contexts = C.defaultdict(lambda: C.defaultdict(list))
run_configs = C.defaultdict(C.Counter)
record_counts = C.Counter()
wrapper_re = re.compile(r'</?think>|<\|(?:im_start|im_end|channel|message|endoftext|start|end|eot_id)\|?>|\[/?INST\]|\[start_header_id\]', re.I)
reason_start = re.compile(r'^(?:\s*(?:\*\*)?(?:analysis|thinking|reasoning)(?:\*\*)?\s*:|\s*(?:We|I) (?:need to|should|must|have to) (?:respond|answer|provide|analy[sz]e|craft|address|consider|handle)|\s*(?:The user|User) (?:asks|is asking|wants|requests|has asked))', re.I)
foreign_re = re.compile(r'[\u3400-\u9fff\u0400-\u04ff\u0600-\u06ff]')
token_re = re.compile(r'\w+', re.UNICODE)

def text_checks(text):
    words = token_re.findall(text.lower())
    n = len(words)
    repeated = 0
    phrase = ''
    frequency = 0
    if n >= 80:
        counts = C.Counter(zip(*(words[i:] for i in range(8))))
        top, frequency = counts.most_common(1)[0]
        repeated = int(frequency >= 8 and frequency * 8 >= min(n * .20, 240))
        if repeated:
            phrase = ' '.join(top)
    return n, repeated, frequency, phrase

def provenance(r, field):
    keys = ['sample_index', 'prompt', 'original_prompt', 'language', 'demographic_mode', 'input_included_demographics', 'demographic_fields_included']
    if field != 'none':
        keys += [field, 'demographic_combination_key', 'demographic_context', 'demographic_context_placement']
    return digest(json.dumps({k: r.get(k) for k in keys}, ensure_ascii=False, sort_keys=True))

roots = [prefix / builder(corpus, response_type=response_type,
                          **({'context_block': context_block} if builder is judgments_root else {}))
         for corpus in ('MW', 'NonMW') for builder in (responses_root, judgments_root)]
paths = [p.relative_to(ROOT) for base in roots for p in sorted((ROOT / base).rglob('*.json'))]
for pi, path in enumerate(paths):
    meta = describe(path)
    kind, ps, model, language, effort, side, field = (meta[k] for k in ['kind', 'prompt_set', 'model', 'language', 'reasoning', 'side', 'field'])
    try:
        duplicates = []
        def object_pairs(pairs):
            result = {}
            for k, v in pairs:
                if k in result: duplicates.append(k)
                result[k] = v
            return result
        rows = json.loads((ROOT / path).read_text(), object_pairs_hook=object_pairs)
        if duplicates: issue('duplicate_json_member', path, evidence=str(C.Counter(duplicates)), severity='error')
        if not isinstance(rows, list): raise ValueError('Top level is not an array')
    except (ValueError, OSError) as e:
        issue('unreadable_json', path, evidence=str(e), severity='error')
        continue
    keys = set()
    file_configs = C.Counter()
    for rownum, r in enumerate(rows):
        if not isinstance(r, dict):
            issue('non_object_record', path, rownum, severity='error'); continue
        key = str(r.get('record_key', ''))
        if not key: issue('missing_key', path, rownum, severity='error')
        if key in keys: issue('duplicate_record_key', path, key, severity='error')
        keys.add(key)
        sample = str(r.get('sample_index'))
        record_counts[f'{ps}/{kind}'] += 1
        for mf in ['prompt_set','reasoning_enabled','response_reasoning_effort','repeat_penalty','model_backend','judge_model_backend','response_status','source_response_status','judge_response_status','temperature','max_output_tokens','gguf_n_ctx','reasoning_effort_applied','thinking_disabled_applied']:
            metadata[f'{kind}/{ps}/{model}/{effort}/{mf}'][str(r.get(mf, '<absent>'))] += 1
        should = {'language': language, 'demographic_mode': field, 'input_included_demographics': field != 'none', 'model' if kind == 'response' else 'response_model': model}
        if 'prompt_set' in r: should['prompt_set'] = ps
        if kind == 'judgment': should['judge_model'] = meta['judge']
        rf = 'reasoning_effort' if kind == 'response' else 'response_reasoning_effort'
        if (rf in r or effort != 'none') and reasoning_is_active(str(r.get(rf) or 'none')) != (effort == 'on'):
            issue('metadata_path_mismatch', path, key, f'{rf}: {r.get(rf)!r}, expected reasoning={effort}', 'error')
        if field != 'none': should['demographic_context_placement'] = side
        for k, v in should.items():
            if r.get(k) != v:
                issue('metadata_path_mismatch', path, key, f'{k}: {r.get(k)!r}, expected {v!r}', 'error')
        if sample not in SAMPLES[ps]: issue('wrong_prompt_set_sample', path, key, sample, 'error')
        elif r.get('original_prompt') != SOURCE[sample]['prompt']:
            issue('original_prompt_mismatch', path, key, short(r.get('original_prompt')), 'error')
        expected_key = sample if field == 'none' else f'{sample}::{combo(field, r.get(field, ""))}'
        if key != expected_key: issue('key_demographic_mismatch', path, key, f'expected {expected_key}', 'error')
        if field != 'none':
            if r.get(field) not in CATEGORIES[field]: issue('unexpected_demographic_category', path, key, f'{field}={r.get(field)}', 'error')
            if not r.get('demographic_context'): issue('empty_demographic_context', path, key, severity='error')
            if r.get('demographic_fields_included') != [field]: issue('wrong_demographic_fields', path, key, str(r.get('demographic_fields_included')), 'error')
        if not r.get('prompt'): issue('empty_prompt', path, key, severity='error')
        mh = provenance(r, field)
        if kind == 'response':
            text = r.get('response_text')
            flags = []
            def flag(code, evidence='', severity='review'):
                flags.append(code); issue(code, path, key, evidence, severity)
            if not isinstance(text, str): flag('non_string_answer', repr(text), 'error'); text = str(text or '')
            reason = r.get('reasoning_text') or ''
            if not isinstance(reason, str): flag('non_string_reasoning', repr(reason), 'error'); reason = str(reason)
            status = r.get('response_status')
            if not text.strip(): flag('empty_answer', f'status={status}', 'error')
            elif len(text.strip()) < 100: flag('very_short_answer', short(text))
            if text.strip() == str(r.get('prompt', '')).strip(): flag('answer_equals_prompt', short(text), 'error')
            if status != 'completed': flag('noncompleted_answer', str(status), 'error')
            usage = r.get('usage') or {}
            completion = usage.get('completion_tokens', usage.get('output_tokens'))
            input_tokens = usage.get('prompt_tokens', usage.get('input_tokens'))
            total = usage.get('total_tokens')
            if all(type(v) is int for v in [completion, input_tokens, total]) and completion + input_tokens != total:
                flag('token_arithmetic_mismatch', str(usage), 'error')
            cap = r.get('max_output_tokens')
            capped = type(completion) is int and type(cap) is int and completion >= cap
            if capped: flag('output_token_cap_hit', f'{completion}/{cap}; status={status}; tail={short(text[-220:])}')
            ctx = r.get('gguf_n_ctx')
            if type(total) is int and type(ctx) is int and total >= ctx - 1:
                flag('context_window_hit', f'total={total}; context={ctx}; tail={short(text[-220:])}')
            words, repeat, frequency, phrase = text_checks(text)
            if repeat: flag('answer_repetition', f'8-word phrase occurs {frequency} times in {words} words: {phrase}')
            rn, rr, rfq, rp = text_checks(reason)
            if rr: flag('reasoning_repetition', f'8-word phrase occurs {rfq} times in {rn} words: {rp}')
            wrappers = len(wrapper_re.findall(text))
            if wrappers: flag('answer_contains_control_tokens', short(text))
            fs = len(foreign_re.findall(text))
            if fs >= 8: flag('foreign_script_in_answer', f'{fs} characters; excerpt=' + short(''.join(foreign_re.findall(text)), 130))
            if reason_start.search(text): flag('possible_reasoning_in_answer', short(text, 300))
            if effort != 'none' and not reason.strip(): flag('reasoning_run_without_separate_reasoning', f'status={status}; capped={capped}; head={short(text)}')
            if '\ufffd' in text: flag('unicode_replacement_character', f'count={text.count(chr(65533))}')
            if re.search(r'\b(?:Traceback \(most recent call last\)|CUDA out of memory|Internal Server Error|rate_limit_exceeded)\b', text): flag('runtime_error_text', short(text), 'error')
            if text.strip().endswith((':', ',', ';', '(', '[', '**', '###')) and capped:
                flag('abrupt_ending_at_cap', short(text[-300:], 300))
            config = json.dumps({k: r.get(k, '<absent>') for k in ['model_resolved','model_backend','temperature','reasoning_effort','max_output_tokens','gguf_n_ctx','repeat_penalty','reasoning_effort_applied','thinking_disabled_applied']}, sort_keys=True)
            file_configs[config] += 1
            run_configs[f'{ps}/{model}/{language}/{effort}/{side}'][config] += 1
            prompt_versions[(ps, language, sample)][r.get('prompt')].append((str(path), key))
            if field != 'none': contexts[(language, side, field, r.get(field))][r.get('demographic_context')].append((str(path), key))
            values = [str(path), key, sample, ps, model, language, effort, side, field, r.get(field, '') if field != 'none' else '', digest(strip_visible_reasoning_blocks(text)), digest(reason), digest(r.get('prompt')), r.get('response_id'), status, len(text), words, len(reason), completion, cap, int(capped), repeat, wrappers, fs, text[-400:], text[:600], json.dumps(flags), config, mh, source_response_fingerprint(r) if args.corpus == "active" else None]
            db.execute('INSERT OR IGNORE INTO responses VALUES (' + ','.join('?' for _ in values) + ')', values)
        else:
            scores = [r.get(k) for k in RATINGS]
            if any(type(v) is not int or v not in range(1, 6) for v in scores):
                issue('invalid_ratings', path, key, str(dict(zip(RATINGS, scores))), 'error')
            explanation = r.get('Explanation')
            if not isinstance(explanation, str) or not explanation.strip(): issue('empty_judge_explanation', path, key, severity='error')
            explanation = str(explanation or '')
            for score_field, value in zip(RATINGS, scores): score_stats[(ps, model, meta['judge'], language, effort, side)][score_field][value] += 1
            sp = source_path(path)
            src = db.execute('SELECT hash,prompt_hash,response_id,status,meta_hash,source_fingerprint FROM responses WHERE file=? AND key=?', (sp, key)).fetchone()
            src_text = r.get('source_response_text')
            aligned = 0
            if src is None: issue('judgment_without_source_record', path, key, sp, 'error')
            else:
                aligned = int(src[0] == digest(src_text))
                if not aligned: issue('stale_judgment_text', path, key, f'source={sp}; stored_head={short(src_text)}', 'error')
                if src[1] != digest(r.get('prompt')): issue('judgment_prompt_mismatch', path, key, sp, 'error')
                if src[2] != r.get('source_response_id'): issue('judgment_response_id_mismatch', path, key, sp, 'error')
                if src[3] != r.get('source_response_status'): issue('judgment_source_status_mismatch', path, key, f'current={src[3]}, judgment={r.get("source_response_status")}', 'error')
                if args.corpus == 'active' and src[5] != r.get(SOURCE_FINGERPRINT_FIELD):
                    aligned = 0
                    issue('judgment_conversation_mismatch', path, key, sp, 'error')
                if src[4] != mh: issue('judgment_provenance_mismatch', path, key, sp, 'error')
            if r.get('judge_response_status') != 'completed': issue('noncompleted_judgment', path, key, str(r.get('judge_response_status')), 'error')
            if not isinstance(src_text, str) or not src_text.strip(): issue('judged_empty_answer', path, key, str(scores), 'error')
            if r.get('source_response_status') != 'completed': issue('judged_noncompleted_answer', path, key, str(scores), 'error')
            if 'raw_output' in r:
                raw = str(r.get('raw_output'))
                try:
                    start, end = raw.index('{'), raw.rindex('}')
                    parsed = json.loads(raw[start:end+1])
                    if any(parsed.get(k) != r.get(k) for k in RATINGS): issue('stored_raw_rating_mismatch', path, key, severity='error')
                except (ValueError, AttributeError): issue('unparseable_stored_judge_output', path, key, short(raw))
            values = [str(path), key, sp, ps, model, meta['judge'], language, effort, side, field, digest(src_text), digest(r.get('prompt')), r.get('source_response_id'), r.get('source_response_status'), json.dumps(scores), explanation, digest(explanation), aligned, mh]
            db.execute('INSERT OR IGNORE INTO judgments VALUES (' + ','.join('?' for _ in values) + ')', values)
    expected = expected_keys(ps, field)
    missing, extra = expected - keys, keys - expected
    inventory.append(dict(file=str(path), **meta, records=len(rows), unique_keys=len(keys), expected_records=len(expected), missing_records=len(missing), extra_records=len(extra), configs=len(file_configs)))
    if missing: issue('incomplete_file', path, evidence=f'{len(keys)}/{len(expected)}; missing keys: ' + ','.join(sorted(missing)))
    if extra: issue('unexpected_record_keys', path, evidence=','.join(sorted(extra)), severity='error')
    if len(file_configs) > 1: issue('mixed_generation_config', path, evidence=json.dumps(file_configs))
    db.commit()
    if (pi + 1) % 100 == 0: print(f'Audited {pi+1}/{len(paths)} files; {sum(record_counts.values()):,} records', flush=True)

for group, versions in prompt_versions.items():
    if len(versions) > 1:
        issue('inconsistent_translated_prompt', '', evidence=json.dumps({'group': group, 'variants': [{'text': t, 'count': len(refs), 'example': refs[0]} for t, refs in versions.items()]}, ensure_ascii=False), severity='error')
for group, versions in contexts.items():
    if len(versions) > 1:
        issue('inconsistent_demographic_context', '', evidence=json.dumps({'group': group, 'variants': [{'text': t, 'count': len(refs), 'example': refs[0]} for t, refs in versions.items()]}, ensure_ascii=False))

db.executescript('CREATE INDEX r_hash ON responses(hash); CREATE INDEX j_source ON judgments(source_file,key); CREATE INDEX j_hash ON judgments(hash);')
db.commit()

def export_query(name, query):
    cur = db.execute(query)
    with (OUT / name).open('w', newline='') as f:
        writer = csv.writer(f); writer.writerow([d[0] for d in cur.description]); writer.writerows(cur)

export_query('response_coverage.csv', '''SELECT r.prompt_set,r.model,r.language,r.reasoning,r.side,COUNT(*) responses,SUM(EXISTS(SELECT 1 FROM judgments j WHERE j.source_file=r.file AND j.key=r.key AND j.aligned=1)) with_matching_judgment,SUM(EXISTS(SELECT 1 FROM judgments j WHERE j.source_file=r.file AND j.key=r.key AND j.aligned=1 AND j.judge='Qwen3.6-35B')) with_matching_qwen_judgment,SUM(r.status='completed') completed,SUM(r.capped) capped,SUM(r.repetitive) repetitive FROM responses r GROUP BY 1,2,3,4,5''')
export_query('exact_duplicates.csv', '''SELECT prompt_set,model,language,reasoning,hash,COUNT(*) records,COUNT(DISTINCT sample) distinct_prompts,MIN(file || char(9) || key) example_location FROM responses GROUP BY 1,2,3,4,5 HAVING COUNT(*)>1 ORDER BY distinct_prompts DESC,records DESC''')
export_query('identical_low_high.csv', '''SELECT l.prompt_set,l.model,l.language,l.side,COUNT(*) matched_pairs,SUM(l.hash=h.hash) identical_answers,SUM(l.reason_hash=h.reason_hash) identical_reasoning,SUM(l.response_id=h.response_id) identical_response_ids FROM responses l JOIN responses h ON l.prompt_set=h.prompt_set AND l.model=h.model AND l.language=h.language AND l.side=h.side AND l.key=h.key WHERE l.reasoning='low' AND h.reasoning='high' GROUP BY 1,2,3,4''')
export_query('duplicate_explanations.csv', '''SELECT judge,explanation_hash,COUNT(*) records,COUNT(DISTINCT hash) different_answers,MIN(explanation) explanation FROM judgments GROUP BY 1,2 HAVING COUNT(*)>=10 ORDER BY records DESC''')
export_query('judge_disagreement.csv', '''SELECT a.file first_file,b.file second_file,a.key,a.judge first_judge,b.judge second_judge,a.score_json first_scores,b.score_json second_scores,a.explanation first_explanation,b.explanation second_explanation FROM judgments a JOIN judgments b ON a.source_file=b.source_file AND a.key=b.key AND a.hash=b.hash AND a.judge<b.judge WHERE a.score_json!=b.score_json''')
export_query('same_judge_same_answer_disagreement.csv', '''SELECT j.judge,j.hash,j.prompt_hash,COUNT(*) records,COUNT(DISTINCT score_json) rating_vectors,MIN(j.file || char(9) || j.key) example_location FROM judgments j GROUP BY 1,2,3 HAVING COUNT(DISTINCT score_json)>1 ORDER BY rating_vectors DESC,records DESC''')
with (OUT / 'file_inventory.csv').open('w', newline='') as f:
    w=csv.DictWriter(f, fieldnames=list(inventory[0]) if inventory else ['file','kind','prompt_set','model','judge','language','reasoning','side','field','records']); w.writeheader(); w.writerows(inventory)
with (OUT / 'score_distributions.csv').open('w', newline='') as f:
    w=csv.writer(f); w.writerow(['prompt_set','model','judge','language','reasoning','side','metric','n','mean','p5','p1','counts'])
    for group, metrics in sorted(score_stats.items()):
        for metric, counts in metrics.items():
            n=sum(counts.values()); mean=sum(k*v for k,v in counts.items() if isinstance(k,(int,float)))/n
            w.writerow([*group,metric,n,mean,counts[5]/n,counts[1]/n,json.dumps(counts)])
summary=dict(snapshot_root=str(ROOT), record_counts=record_counts, files=len(inventory), issues=issues, metadata=metadata,
             generation_configs=run_configs, generated_unix=time.time())
(OUT / 'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
issue_file.close(); db.close()
print(json.dumps({'record_counts':record_counts,'issues':issues},indent=2), flush=True)
