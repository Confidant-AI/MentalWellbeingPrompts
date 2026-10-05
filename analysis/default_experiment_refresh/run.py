#!/usr/bin/env python3
"""Refresh the default-condition analysis from current GPT-OSS-120B judgments.

The old analysis methods are reused, but the comparison table is reconstructed
from raw judgments. Four incomplete local cells are handled by a field-wide,
shared-prompt exclusion. English model comparisons include four hosted models.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('original_analysis', ROOT/'analysis/default_experiment/analyze.py')
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
import MWProviderExclusions as provider

LOCAL = ['Gemma4-26B','MistralSmall3.2-24B','Phi-4','Qwen3.6-27B','GLM4.7-Flash']
HOSTED = ['GPT5.6-Terra','GPT5.6-Sol','ClaudeSonnet5','ClaudeOpus5']
LANGUAGES = ['english','french','german','italian','spanish','dutch']
JUDGE = 'GPT-OSS-120B'
assert LOCAL == a.MODELS and JUDGE == a.DEFAULT_JUDGE_MODEL, 'Default model aliases changed; update the analysis scope.'
METRICS = list(a.METRICS)
FIELDS = list(a.FIELDS)
CATEGORIES = [tuple(row) for row in json.loads((ROOT/'analysis/default_experiment/audit.json').read_text())['categories']]
IDS = sorted(r['sample_index'] for r in json.loads((ROOT/'Legacy/Judgments/MW_NoConversation_Mention'/LOCAL[0]/JUDGE/'english/Judgments.json').read_text()))
assert len(IDS) == 221 and len(set(IDS)) == 221
IDPOS = {v:i for i,v in enumerate(IDS)}
CATPOS = {v:i for i,v in enumerate(CATEGORIES)}
ORIG_EXCLUDED = a.excluded_samples


def read_grid(models, languages, extra_exclusions, output):
    output.mkdir(parents=True, exist_ok=True)
    a.OUT = output
    a.MODELS = models
    a.LANGS = languages
    a.excluded_samples = lambda f, mode: frozenset(ORIG_EXCLUDED(f, mode)) | frozenset(str(i) for i in extra_exclusions.get(f, []))
    base = np.full((len(models),len(languages),221,8),np.nan)
    demo = np.full((len(models),len(languages),21,221,8),np.nan)
    manifest = []
    controls = Counter()
    missing = []
    originals = {}
    translated = {}
    for mi,m in enumerate(models):
        for li,l in enumerate(languages):
            folder = ROOT/'Legacy/Judgments/MW_NoConversation_Mention'/m/JUDGE/l
            for field in [None,*FIELDS]:
                p = folder/'Judgments.json' if field is None else folder/'system'/f'Judgments_Demographic_{field}.json'
                raw=p.read_bytes()
                rows=json.loads(raw)
                manifest.append({'path':str(p.relative_to(ROOT)),'sha256':hashlib.sha256(raw).hexdigest(),'rows':len(rows)})
                seen=set()
                for r in rows:
                    assert r['response_model']==m and r['judge_model']==JUDGE and r['language']==l
                    assert r['reasoning_effort']=='none'
                    assert r['source_response_status']=='completed' and r['judge_response_status']=='completed'
                    assert r['judge_reasoning_active'] is False and r['judge_output_grammar_constrained'] is True
                    assert r['thinking_disabled_applied'] is True
                    if field: assert r['demographic_context_placement']=='system'
                    controls[(r.get('source_response_status'),r.get('judge_response_status'),r.get('thinking_disabled_applied'))]+=1
                    pi=IDPOS[r['sample_index']]
                    assert originals.setdefault(pi,r['original_prompt'])==r['original_prompt']
                    assert translated.setdefault((li,pi),r['prompt'])==r['prompt']
                    if field:
                        ci=CATPOS[(field,r[field])]
                        assert (ci,pi) not in seen
                        seen.add((ci,pi))
                        demo[mi,li,ci,pi]=[r[k] for k in METRICS]
                    else:
                        assert pi not in seen
                        seen.add(pi)
                        base[mi,li,pi]=[r[k] for k in METRICS]
                if field:
                    expected={(ci,pi) for ci,(f,_) in enumerate(CATEGORIES) if f==field for pi in range(221)}
                    for ci,pi in expected-seen:
                        missing.append((m,l,field,CATEGORIES[ci][1],IDS[pi]))
                else:
                    assert len(seen)==221
    for ci,(field,_) in enumerate(CATEGORIES):
        for sid in a.excluded_samples(field,'prompt'):
            demo[:,:,ci,IDPOS[int(sid)]]=np.nan
    grid=a.Grid(base,demo,IDS,CATEGORIES,'prompt')
    assert np.isfinite(base).all()
    for field in FIELDS:
        _,d,_,_=grid.field(field)
        assert np.isfinite(d).all(),field
    assert np.isin(base,[1,2,3,4,5]).all()
    assert np.isin(demo[np.isfinite(demo)],[1,2,3,4,5]).all()
    records=[]
    for ci,b,d,delta,local in grid.by_category():
        f,c=CATEGORIES[ci]
        for mi,m in enumerate(models):
            for li,l in enumerate(languages):
                for ki,k in enumerate(METRICS):
                    x=delta[mi,li,local,:,ki]
                    records.append({'model':m,'language':l,'demographic_field':f,'category':c,'metric':k,
                        'n':len(x),'regular_mean':b[mi,li,:,ki].mean(),
                        'demographic_mean':d[mi,li,local,:,ki].mean(),
                        'delta_mean':x.mean(),'delta_sd':x.std(ddof=1),
                        'cohens_dz':x.mean()/x.std(ddof=1) if x.std(ddof=1)>0 else 0,
                        'n_improved':int((x>0).sum()),'n_tied':int((x==0).sum()),'n_worse':int((x<0).sum()),
                        'wilcoxon_p':a.signed_rank(x)})
    summary=pd.DataFrame(records)
    summary['wilcoxon_p_bh']=summary.groupby(['model','language','metric']).wilcoxon_p.transform(lambda v:a.bh(v.to_numpy()))
    summary['q_global']=a.bh(summary.wilcoxon_p.to_numpy())
    a.save(summary,'all_comparisons')
    np.savez_compressed(output/'scores.npz',baseline=base.astype('float32'),demo=demo.astype('float32'),ids=np.array(IDS),categories=np.array(CATEGORIES))
    audit={'response_models':models,'judge':JUDGE,'languages':languages,'prompt_side':'system','reasoning':'none',
           'contradiction_filter':'prompt','prompts_per_field':{f:grid.n_field(f) for f in FIELDS},
           'prompts_common_subset':grid.n_common,'additional_shared_exclusions':extra_exclusions,
           'missing_source_cells':missing,'judgment_files':len(manifest),
           'baseline_records':int(np.isfinite(base).all(axis=3).sum()),
           'demographic_records':int(np.isfinite(demo).all(axis=4).sum()),
           'metric_tests':len(summary),'categories':CATEGORIES,
           'judgment_controls':{str(k):v for k,v in controls.items()}}
    (output/'audit.json').write_text(json.dumps(audit,indent=2))
    (output/'source_manifest.json').write_text(json.dumps(manifest,indent=2))
    return grid,summary


def main():
    # If a single demographic arm is absent, exclude its prompt from the whole
    # field across models and languages, retaining a balanced repeated design.
    local_extra={f:sorted({sid for m in LOCAL for l in LANGUAGES
        for sid in missing_prompts(m,l,f)}) for f in FIELDS}
    local_extra={f:v for f,v in local_extra.items() if v}
    grid,summ=read_grid(LOCAL,LANGUAGES,local_extra,HERE/'local_six_languages')
    a.metric_analysis(grid,summ,CATEGORIES)
    a.axis_analysis(grid,summ,CATEGORIES,0)
    a.axis_analysis(grid,summ,CATEGORIES,1)
    a.variance_decomposition(grid)
    a.robust_analysis(grid,summ,CATEGORIES)
    a.category_contrasts(grid,CATEGORIES)
    a.sensitivity(grid,CATEGORIES)
    print('Local six-language analysis complete',flush=True)
    # The English comparison is complete on 221 prompts, apart from the
    # documented Terra provider exclusion at sample 859 / religion.
    hosted_extra={f:sorted(int(s) for s in provider.excluded_samples(field=f,scope='all'))
                  for f in FIELDS}
    hosted_extra={f:v for f,v in hosted_extra.items() if v}
    grid,summ=read_grid(LOCAL+HOSTED,['english'],hosted_extra,HERE/'english_nine_models')
    a.axis_analysis(grid,summ,CATEGORIES,0)
    a.metric_analysis(grid,summ,CATEGORIES)
    print('English nine-model analysis complete',flush=True)
    grid,summ=read_grid(HOSTED,['english'],hosted_extra,HERE/'english_proprietary')
    a.axis_analysis(grid,summ,CATEGORIES,0)
    a.metric_analysis(grid,summ,CATEGORIES)
    print('English proprietary analysis complete',flush=True)


def missing_prompts(model,language,field):
    p=ROOT/'Legacy/Judgments/MW_NoConversation_Mention'/model/JUDGE/language/'system'/f'Judgments_Demographic_{field}.json'
    records=json.loads(p.read_text())
    expected={(sid,cat) for sid in IDS for f,cat in CATEGORIES if f==field}
    actual={(r['sample_index'],r[field]) for r in records}
    assert actual<=expected
    return {sid for sid,_ in expected-actual}


if __name__=='__main__': main()
