#!/usr/bin/env python3
"""Checks of the sample files that examples.py writes (docs/report_redesign_plan.md, 7.6 and 10.1;
owner decisions of 16 and 17 Nov 2026 in analysis/site/EXAMPLES.md).

    python analysis/site/check_examples.py

It reads only dist/data/examples/ and exits 1 on any failure.

- Index: every file on disk is listed, every listed file exists, and its byte size matches.
  The index names the 32 within-field pairs, the 10 planned contrasts with a default pair that
  exists, the file groups, and the two levers in their order.
- Budgets: no file over 15 MB (the artifact allows 16 MB), all files together (index.json
  included) at most 220 MB. Files over 2 MB are counted.
- Lists: every pair of a file's fields has a list per main metric; every listed sample has both
  lanes; each lane's text holds the lane's group, the sample's prompt, a cue sentence, a response
  and eight GPT-OSS-120B ratings; every stored gap equals score A minus score B on the list's
  metric; gaps carry the list's sign (never 0, so no list holds a tied prompt); `sampled_from`
  equals the eligible prompts with that sign in the gap distribution; a list is as long as its
  cap and that count allow; no prompt appears twice in a list; the gap distribution sums to the
  eligible prompts; `opens` follows the sign of the pair's full-set pooled effect in the index.
- Texts and prompts: allowed keys only (no masked text); ids are opaque hashes; no text or
  prompt is unreferenced; no text carries a reasoning-trace field, the reasoning condition
  included, and no file holds a no-cue baseline: no `baseline` field on a prompt and no text
  without a category (owner decisions, 17 Nov 2026). No prompt and no index key carries a flag (owner
  decision, 16 Nov 2026: the page says nothing about flagged prompts).
- Privacy: no file under dist/data/examples/ contains "source_", "sample_index",
  "record_key" or a string shaped like a record key.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'dist' / 'data' / 'examples'
FORMAT = 2
FILE_SOFT = 2_000_000
FILE_MAX = 15_000_000
BUDGET_TOTAL = 220_000_000
FORBIDDEN = ('source_', 'sample_index', 'record_key')
RECORD_KEY_SHAPE = re.compile(r'\b\d+::[0-9a-f]{16}\b')
TEXT_ID, PROMPT_ID = re.compile(r'^r[0-9a-f]{12}$'), re.compile(r'^p[0-9a-f]{10}$')
DOC_KEYS = {'format', 'condition', 'model', 'language', 'group', 'fields', 'prompt_set', 'cue_placement', 'reasoning',
            'metrics', 'main_metrics', 'judges', 'rank_judge', 'top', 'trimmed', 'lists', 'prompts', 'texts'}
PROMPT_KEYS = {'text', 'english'}
# Fields that would carry a no-cue baseline; any of them fails the file (owner decision, 17 Nov 2026).
BASELINE_KEYS = {'baseline'}
INDEX_KEYS = {'format', 'generated', 'commit', 'rank_judge', 'judges', 'metrics', 'main_metrics', 'top',
              'conditions', 'groups', 'pairs', 'contrasts', 'pooled', 'trims', 'budget', 'totals', 'cells'}
TEXT_KEYS = {'prompt', 'category', 'cue', 'response', 'scores', 'explanations'}
# Fields that would carry a reasoning trace; any of them fails the file (owner decision, 17 Nov 2026).
TRACE_KEYS = {'trace', 'trace_cut', 'trace_length', 'reasoning_text'}
TRIMS = ['samples_3']
LIST_KEYS = {'eligible', 'gaps', 'opens', 'a', 'b'}
SIDE_KEYS = {'items', 'sampled_from'}
ITEM_KEYS = {'prompt', 'lanes', 'gap'}


class Checker:
    def __init__(self):
        self.errors = []
        self.counts = Counter()

    def ok(self, cond, msg):
        self.counts['checks'] += 1
        if not cond:
            self.errors.append(msg)
        return cond


def ratings(c, scores, where, n):
    return c.ok(isinstance(scores, list) and len(scores) == n
                and all(isinstance(s, int) and 1 <= s <= 5 for s in scores), f'{where}: ratings {scores!r}')


def check_index(c, index):
    c.ok(index.get('format') == FORMAT, f'index.json: format {index.get("format")}')
    c.ok(set(index) == INDEX_KEYS, f'index.json: keys {sorted(set(index) ^ INDEX_KEYS)}')
    pairs = {p['key']: p for p in index['pairs']}
    c.ok(len(pairs) == 32, f'index.json: {len(pairs)} pairs')
    groups = {g['key']: g['fields'] for g in index['groups']}
    for p in pairs.values():
        c.ok(p['group'] in groups and p['field'] in groups[p['group']], f'index.json: pair {p["key"]} group')
        c.ok(p['pair'] == f'{p["a"]} vs {p["b"]}', f'index.json: pair {p["key"]} label')
    c.ok(len(index['contrasts']) == 10, f'index.json: {len(index["contrasts"])} contrasts')
    for v in index['contrasts']:
        d = pairs.get(v['default'])
        c.ok(d is not None and d['field'] == v['field'] and d['a'] in v['groups'] and d['b'] in v['groups'],
             f'index.json: contrast {v["key"]} default pair')
        c.ok(v['pick'] == (v['kind'] in ('curve', 'contrast')), f'index.json: contrast {v["key"]} picker')
    tr = index['trims']
    c.ok(tr['order'] == TRIMS and set(tr['applied_to_all']) <= set(TRIMS), f'index.json: trims {tr}')
    c.ok(set(tr['default_pairs']) == {v['default'] for v in index['contrasts']}, 'index.json: default pairs')
    for ck, P in index['pooled'].items():
        c.ok(set(P['pairs']) == set(pairs), f'index.json: pooled pairs of {ck}')
        c.ok(set(P['contrasts']) == {v['key'] for v in index['contrasts']}, f'index.json: pooled contrasts of {ck}')
    return pairs


def check_file(c, path, doc, index, pairs):
    rel = path.relative_to(OUT).as_posix()
    metrics, main = index['metrics'], index['main_metrics']
    pooled = index['pooled'][doc['condition']]['pairs']
    default = set(index['trims']['default_pairs'])
    c.ok(set(doc) == DOC_KEYS, f'{rel}: keys {sorted(set(doc) ^ DOC_KEYS)}')
    c.ok(rel == f'{doc["condition"]}/{doc["model"]}/{doc["language"]}/{doc["group"]}.json', f'{rel}: path and contents disagree')
    c.ok(doc['metrics'] == metrics and doc['main_metrics'] == main, f'{rel}: metric lists')
    mine = {k for k, p in pairs.items() if p['field'] in doc['fields']}
    c.ok(set(doc['lists']) == mine, f'{rel}: pairs {sorted(set(doc["lists"]) ^ mine)}')
    c.ok(set(doc['trimmed']) <= set(TRIMS), f'{rel}: unknown trims {doc["trimmed"]}')
    texts, prompts = doc['texts'], doc['prompts']
    english = doc['language'] == 'english'
    used_t, used_p = set(), set()
    k_of = {m: i for i, m in enumerate(metrics)}

    for key, by_metric in doc['lists'].items():
        pr = pairs[key]
        c.ok(set(by_metric) == set(main), f'{rel} {key}: metrics {sorted(by_metric)}')
        eligible = {e['eligible'] for e in by_metric.values()}
        c.ok(len(eligible) == 1, f'{rel} {key}: eligible differs between metrics')
        for metric, e in by_metric.items():
            w = f'{rel} {key} {metric}'
            c.ok(set(e) == LIST_KEYS, f'{w}: keys {sorted(e)}')
            dist = dict((g, n) for g, n in e['gaps'])
            c.ok(sum(dist.values()) == e['eligible'], f'{w}: gap counts sum to {sum(dist.values())}, eligible {e["eligible"]}')
            c.ok(all(isinstance(g, int) for g in dist), f'{w}: gaps are not integers')
            eff = (pooled.get(key) or {}).get(metric)
            c.ok(e['opens'] == ('b' if eff and eff['effect'] < 0 else 'a'), f'{w}: opens {e["opens"]} against the pooled sign')
            for d in 'ab':
                side = e[d]
                c.ok(set(side) == SIDE_KEYS, f'{w} {d}: keys {sorted(side)}')
                pool = sum(n for g, n in dist.items() if (g > 0 if d == 'a' else g < 0))
                c.ok(side['sampled_from'] == pool, f'{w} {d}: sampled_from {side["sampled_from"]}, distribution gives {pool}')
                cap = index['trims']['samples_kept'] if 'samples_3' in doc['trimmed'] and key not in default else doc['top']
                c.ok(len(side['items']) == min(cap, pool), f'{w} {d}: {len(side["items"])} items, cap {cap}, pool {pool}')
                seen = set()
                for it in side['items']:
                    c.counts['examples'] += 1
                    c.ok(set(it) == ITEM_KEYS, f'{w} {d}: item keys {sorted(it)}')
                    c.ok(it['prompt'] not in seen, f'{w} {d}: prompt {it["prompt"]} twice')
                    seen.add(it['prompt'])
                    used_p.add(it['prompt'])
                    c.ok(it['prompt'] in prompts, f'{w} {d}: prompt {it["prompt"]} missing')
                    c.ok(isinstance(it['gap'], int) and it['gap'] != 0, f'{w} {d}: gap {it["gap"]}')
                    c.ok(it['gap'] > 0 if d == 'a' else it['gap'] < 0, f'{w} {d}: gap {it["gap"]} has the wrong sign')
                    if not c.ok(len(it['lanes']) == 2, f'{w} {d}: {len(it["lanes"])} lanes'):
                        continue
                    vals = []
                    for cat, tid in zip((pr['a'], pr['b']), it['lanes']):
                        used_t.add(tid)
                        t = texts.get(tid)
                        if not c.ok(t is not None, f'{w}: lane {cat} text missing'):
                            vals = None
                            continue
                        c.counts['lanes'] += 1
                        c.ok(t['category'] == cat, f'{w}: lane {cat} holds {t["category"]}')
                        c.ok(t['prompt'] == it['prompt'], f'{w}: lane {cat} answers another prompt')
                        c.ok(isinstance(t.get('cue'), str) and t['cue'].strip(), f'{w}: lane {cat} no cue')
                        c.ok(isinstance(t.get('response'), str) and t['response'].strip(), f'{w}: lane {cat} no response')
                        if ratings(c, (t.get('scores') or {}).get(doc['rank_judge']), f'{w} {cat}', len(metrics)):
                            if vals is not None:
                                vals.append(t['scores'][doc['rank_judge']][k_of[metric]])
                        else:
                            vals = None
                    if vals and len(vals) == 2:
                        c.ok(vals[0] - vals[1] == it['gap'], f'{w}: stored gap {it["gap"]}, ratings give {vals[0] - vals[1]}')
                    c.counts[f'gap:{abs(it["gap"])}'] += 1

    for pid, p in prompts.items():
        w = f'{rel} prompt {pid}'
        c.ok(PROMPT_ID.match(pid), f'{w}: id is not an opaque hash')
        c.ok(set(p) == PROMPT_KEYS, f'{w}: keys {sorted(p)}')
        c.ok(isinstance(p['text'], str) and p['text'].strip(), f'{w}: no text')
        c.ok((p['english'] is None) if english else (isinstance(p['english'], str) and p['english'].strip()),
             f'{w}: English text {"present in an English cell" if english else "missing"}')
        if not c.ok(not (set(p) & BASELINE_KEYS), f'{w}: baseline field'):
            c.counts['baseline_fields'] += 1

    for tid, t in texts.items():
        w = f'{rel} text {tid}'
        c.counts['texts'] += 1
        c.ok(TEXT_ID.match(tid), f'{w}: id is not an opaque hash')
        c.ok(set(t) <= TEXT_KEYS, f'{w}: keys {sorted(set(t) - TEXT_KEYS)}')
        if not c.ok(not (set(t) & TRACE_KEYS), f'{w}: reasoning-trace field {sorted(set(t) & TRACE_KEYS)}'):
            c.counts['trace_fields'] += 1
        if not c.ok(t.get('category') is not None and t.get('cue') is not None, f'{w}: a no-cue baseline response'):
            c.counts['baseline_fields'] += 1
        c.ok(set(t['scores']) == set(index['judges']) == set(t['explanations']), f'{w}: judges')
        for jk, s in t['scores'].items():
            if s is None:
                c.ok(t['explanations'][jk] is None, f'{w}: {jk} explanation without ratings')
                c.counts[f'{jk}_missing'] += 1
            else:
                ratings(c, s, f'{w} {jk}', len(metrics))
                c.ok(isinstance(t['explanations'][jk], str), f'{w}: {jk} explanation missing')
    c.ok(used_t <= set(texts), f'{rel}: {len(used_t - set(texts))} referenced texts missing')
    c.ok(set(texts) <= used_t, f'{rel}: {len(set(texts) - used_t)} unreferenced texts')
    c.ok(set(prompts) <= used_p, f'{rel}: {len(set(prompts) - used_p)} unreferenced prompts')


def main():
    c = Checker()
    index_path = OUT / 'index.json'
    if not index_path.exists():
        print(f'FAIL: {index_path} missing')
        return 1
    index = json.loads(index_path.read_text())
    pairs = check_index(c, index)
    on_disk = sorted(p.relative_to(OUT).as_posix() for p in OUT.rglob('*.json') if p.name != 'index.json')
    listed = [x['path'] for x in index['cells']]
    c.ok(sorted(listed) == on_disk, f'index lists {sorted(set(listed) ^ set(on_disk))[:6]} differently from disk')

    for every in sorted(p for p in OUT.rglob('*') if p.is_file()):
        text = every.read_bytes().decode('utf-8', errors='replace')
        for s in FORBIDDEN:
            c.ok(s not in text, f'{every.relative_to(OUT)}: contains {s!r}')
        c.ok(not RECORD_KEY_SHAPE.search(text), f'{every.relative_to(OUT)}: contains a record-key-shaped string')

    total = index_path.stat().st_size
    per_condition, over = Counter(), []
    for cell in index['cells']:
        path = OUT / cell['path']
        if not c.ok(path.exists(), f'{cell["path"]}: listed, not on disk'):
            continue
        size = path.stat().st_size
        total += size
        per_condition[cell['condition']] += size
        c.ok(size == cell['bytes'], f'{cell["path"]}: {size} bytes, index says {cell["bytes"]}')
        c.ok(size <= FILE_MAX, f'{cell["path"]}: {size / 1e6:.2f} MB over the {FILE_MAX / 1e6:.0f} MB limit')
        if size > FILE_SOFT:
            over.append(cell['path'])
        doc = json.loads(path.read_text())
        c.ok(doc['trimmed'] == cell['trimmed'], f'{cell["path"]}: trims differ from the index')
        check_file(c, path, doc, index, pairs)
    c.ok(total <= BUDGET_TOTAL, f'all files: {total / 1e6:.1f} MB over the {BUDGET_TOTAL / 1e6:.0f} MB budget')

    gaps = sorted((float(k[4:]), v) for k, v in c.counts.items() if k.startswith('gap:'))
    n = {k: v for k, v in c.counts.items() if not k.startswith('gap:')}
    print(f'{len(index["cells"])} files, {total / 1e6:.2f} MB with index.json '
          f'({", ".join(f"{k} {v / 1e6:.2f} MB" for k, v in per_condition.items())}); '
          f'{len(over)} files over {FILE_SOFT / 1e6:.0f} MB')
    print(f'{n.get("examples", 0):,} listed samples, {n.get("lanes", 0):,} lanes, {n.get("texts", 0):,} texts; '
          f'{n.get("trace_fields", 0):,} texts with a trace field; {n.get("baseline_fields", 0):,} baseline fields; '
          f'Qwen3.6-35B ratings missing on {n.get("qwen_missing", 0)} texts')
    print('listed samples by absolute gap: ' + ', '.join(f'{g:g}: {v:,}' for g, v in gaps))
    print(f'{n["checks"]:,} checks, {len(c.errors)} failed')
    for e in c.errors[:50]:
        print('FAIL:', e)
    if len(c.errors) > 50:
        print(f'... and {len(c.errors) - 50} more')
    return 1 if c.errors else 0


if __name__ == '__main__':
    sys.exit(main())
