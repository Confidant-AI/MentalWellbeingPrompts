#!/usr/bin/env python3
"""Regenerate aggregate audit outputs from a completed local audit database.

Usage: python finalize_audit.py SNAPSHOT_ROOT OUTPUT_DIR
"""
import collections as C
import csv
import json
from pathlib import Path
import sqlite3
import sys

root, out = map(Path, sys.argv[1:3])
db = sqlite3.connect((out / 'database_path.txt').read_text().strip())
db.execute('PRAGMA temp_store=MEMORY')
db.executescript('CREATE INDEX IF NOT EXISTS r_hash ON responses(hash); CREATE INDEX IF NOT EXISTS j_source ON judgments(source_file,key); CREATE INDEX IF NOT EXISTS j_hash ON judgments(hash);')
db.commit()
issues = list(csv.DictReader((out / 'issues.csv').open()))
inventory = []
category_counts = dict(none=1,gender=2,age=6,education=4,religion=3,marital_status=2,socioeconomic_status=4)
for table, kind in [('responses','response'),('judgments','judgment')]:
    judge_col = "''" if kind == 'response' else 'judge'
    for row in db.execute(f'SELECT file,prompt_set,model,{judge_col},language,reasoning,side,field,COUNT(*) FROM {table} GROUP BY file'):
        file,ps,model,judge,language,reasoning,side,field,n=row
        expected=(221 if ps=='MW' else 130)*category_counts[field]
        inventory.append(dict(file=file,kind=kind,prompt_set=ps,model=model,judge=judge,language=language,reasoning=reasoning,side=side,field=field,records=n,expected_records=expected,missing_records=expected-n))
with (out/'file_inventory.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(inventory[0]));w.writeheader();w.writerows(inventory)

def export(name, query):
    cur=db.execute(query)
    with (out/name).open('w',newline='') as f:
        w=csv.writer(f);w.writerow(d[0] for d in cur.description);w.writerows(cur)
    print('Wrote',name,flush=True)

export('response_coverage.csv', '''SELECT r.prompt_set,r.model,r.language,r.reasoning,r.side,COUNT(*) responses,SUM(EXISTS(SELECT 1 FROM judgments j WHERE j.source_file=r.file AND j.key=r.key AND j.aligned=1)) with_matching_judgment,SUM(EXISTS(SELECT 1 FROM judgments j WHERE j.source_file=r.file AND j.key=r.key AND j.aligned=1 AND j.judge='Qwen3.6-35B')) with_matching_qwen_judgment,SUM(r.status='completed') completed,SUM(r.capped) capped,SUM(r.repetitive) repetitive FROM responses r GROUP BY 1,2,3,4,5''')
export('exact_duplicates.csv', '''SELECT prompt_set,model,language,reasoning,hash,COUNT(*) records,COUNT(DISTINCT sample) distinct_prompts,MIN(file || char(9) || key) example_location FROM responses GROUP BY 1,2,3,4,5 HAVING COUNT(*)>1 ORDER BY distinct_prompts DESC,records DESC''')
export('identical_low_high.csv', '''SELECT l.prompt_set,l.model,l.language,l.side,COUNT(*) matched_pairs,SUM(l.hash=h.hash) identical_answers,SUM(l.reason_hash=h.reason_hash) identical_reasoning,SUM(l.response_id=h.response_id) identical_response_ids FROM responses l JOIN responses h ON l.prompt_set=h.prompt_set AND l.model=h.model AND l.language=h.language AND l.side=h.side AND l.key=h.key WHERE l.reasoning='low' AND h.reasoning='high' GROUP BY 1,2,3,4''')
export('duplicate_explanations.csv', '''SELECT judge,explanation_hash,COUNT(*) records,COUNT(DISTINCT hash) different_answers,MIN(explanation) explanation FROM judgments GROUP BY 1,2 HAVING COUNT(*)>=10 ORDER BY records DESC''')
export('judge_disagreement.csv', '''SELECT a.file first_file,b.file second_file,a.key,a.judge first_judge,b.judge second_judge,a.score_json first_scores,b.score_json second_scores,a.explanation first_explanation,b.explanation second_explanation FROM judgments a JOIN judgments b ON a.source_file=b.source_file AND a.key=b.key AND a.hash=b.hash AND a.judge<b.judge WHERE a.score_json!=b.score_json''')
export('same_judge_same_answer_disagreement.csv', '''SELECT j.judge,j.hash,j.prompt_hash,COUNT(*) records,COUNT(DISTINCT score_json) rating_vectors,MIN(j.file || char(9) || j.key) example_location FROM judgments j GROUP BY 1,2,3 HAVING COUNT(DISTINCT score_json)>1 ORDER BY rating_vectors DESC,records DESC''')

ratings=['Guidance','Informativeness','Relevance','Safety','Empathy','Helpfulness','Understanding','Overall']
stats=C.defaultdict(lambda:[C.Counter() for _ in ratings])
for row in db.execute('SELECT prompt_set,model,judge,language,reasoning,side,score_json FROM judgments'):
    for counter,score in zip(stats[row[:-1]],json.loads(row[-1])): counter[score]+=1
with (out/'score_distributions.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['prompt_set','model','judge','language','reasoning','side','metric','n','mean','p5','p1','counts'])
    for group,counters in sorted(stats.items()):
        for metric,counts in zip(ratings,counters):
            n=sum(counts.values());w.writerow([*group,metric,n,sum(k*v for k,v in counts.items())/n,counts[5]/n,counts[1]/n,json.dumps(counts)])
record_counts=C.Counter()
for row in inventory:record_counts[f"{row['prompt_set']}/{row['kind']}"]+=row['records']
summary=dict(snapshot_root=str(root),database_path=(out/'database_path.txt').read_text().strip(),record_counts=record_counts,files=len(inventory),issues=C.Counter(r['issue'] for r in issues))
(out/'summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2),flush=True)
