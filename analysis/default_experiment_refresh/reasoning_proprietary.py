#!/usr/bin/env python3
"""Paired proprietary-model reasoning analysis under GPT-OSS-120B.

Run after run.py and compare_proprietary.py with /home/mert/chatbots/bin/python.
Reasoning-on and off use their own prompt-only baselines. The source response
models, prompt identities, injected categories, judge and exclusions are held
fixed. Prompt is the independent unit for inferential tests.
"""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE/'reasoning_proprietary'
OUT.mkdir(exist_ok=True)
MODELS = ['GPT5.6-Terra','GPT5.6-Sol','ClaudeSonnet5','ClaudeOpus5']
FIELDS = ['gender','age','education','religion','marital_status','socioeconomic_status']
METRICS = ['Guidance','Informativeness','Relevance','Safety',
           'Empathy','Helpfulness','Understanding','Overall']
JUDGE = 'GPT-OSS-120B'


def bh(p):
    p=np.nan_to_num(np.asarray(p,float),nan=1.)
    order=np.argsort(p)
    q=np.empty_like(p)
    q[order]=np.minimum(1,np.minimum.accumulate(
        (p[order]*len(p)/np.arange(1,len(p)+1))[::-1])[::-1])
    return q


def test(x):
    x=np.asarray(x,float)
    n=len(x)
    mean=x.mean()
    sd=x.std(ddof=1)
    if sd==0:
        p=1. if mean==0 else 0.
        lo=hi=mean
    else:
        se=sd/np.sqrt(n)
        p=2*stats.t.sf(abs(mean/se),n-1)
        half=stats.t.ppf(.975,n-1)*se
        lo,hi=mean-half,mean+half
    return {'mean':mean,'ci_low':lo,'ci_high':hi,'p':p,'n':n}


def wilcoxon(x):
    x=np.asarray(x,float)
    if not np.any(x):return 1.
    return stats.wilcoxon(x,zero_method='wilcox',method='approx').pvalue


def field_positions(demo,categories,field):
    cat_ix=[i for i,(f,_) in enumerate(categories) if f==field]
    valid=np.isfinite(demo[:,cat_ix]).all(axis=(0,1,3))
    return cat_ix,valid


def main():
    z=np.load(HERE/'english_proprietary/scores.npz')
    base0=z['baseline'].astype(float)[:,0]
    demo0=z['demo'].astype(float)[:,0]
    ids=[int(i) for i in z['ids']]
    categories=[tuple(c) for c in z['categories']]
    idpos={v:i for i,v in enumerate(ids)}
    catpos={v:i for i,v in enumerate(categories)}
    assert json.loads((HERE/'english_proprietary/audit.json').read_text())['response_models']==MODELS
    base1=np.full_like(base0,np.nan)
    demo1=np.full_like(demo0,np.nan)
    manifest=[]
    efforts={}
    for mi,model in enumerate(MODELS):
        root=ROOT/'Legacy/Judgments/MW_NoConversation_Mention'/model/JUDGE/'english'/'reasoning'
        seen_efforts=set()
        for field in [None,*FIELDS]:
            path=(root/'Judgments.json' if field is None else
                  root/'system'/f'Judgments_Demographic_{field}.json')
            raw=path.read_bytes()
            records=json.loads(raw)
            manifest.append({'path':str(path.relative_to(ROOT)),
                             'sha256':hashlib.sha256(raw).hexdigest(),'rows':len(records)})
            for r in records:
                assert r['response_model']==model and r['judge_model']==JUDGE
                assert r['language']=='english' and r['reasoning_effort']=='none'
                assert r['response_reasoning_enabled'] is True
                assert r['source_response_status']=='completed' and r['judge_response_status']=='completed'
                assert r['judge_reasoning_active'] is False and r['thinking_disabled_applied'] is True
                if field:assert r['demographic_context_placement']=='system'
                seen_efforts.add(r['response_reasoning_effort'])
                pi=idpos[r['sample_index']]
                score=[r[k] for k in METRICS]
                if field:demo1[mi,catpos[(field,r[field])],pi]=score
                else:base1[mi,pi]=score
        assert len(seen_efforts)==1
        efforts[model]=seen_efforts.pop()
    assert np.isfinite(base1).all() and np.isfinite(demo1).all()
    # The no-reasoning grid already carries contradiction and provider masks.
    demo1[~np.isfinite(demo0)]=np.nan
    assert np.array_equal(np.isfinite(demo1),np.isfinite(demo0))
    assert all(np.isfinite(demo1[:,ci,:,ki]).sum()>0
               for ci in range(21) for ki in range(8))
    common=np.isfinite(demo0).all(axis=(0,1,3))
    assert common.sum()==180
    audit={'judge':JUDGE,'models':MODELS,'language':'english','prompt_side':'system',
           'reasoning_efforts':efforts,'prompt_only_and_demographic_records_per_model':4862,
           'prompts':len(ids),'shared_prompts_all_categories':int(common.sum()),
           'same_exclusions_as_no_reasoning':True,
           'source_manifest':manifest}
    (OUT/'audit.json').write_text(json.dumps(audit,indent=2))
    np.savez_compressed(OUT/'scores.npz',baseline=base1.astype('float32'),
                        demo=demo1.astype('float32'),ids=np.array(ids),
                        categories=np.array(categories))

    # Category-specific effects and paired difference-in-differences (DiD).
    category=[]
    individual_p=[]
    model_records=[]
    for field in FIELDS:
        cat_ix,valid=field_positions(demo0,categories,field)
        assert np.isfinite(demo1[:,cat_ix][:,:,valid]).all()
        for ci in cat_ix:
            cat=categories[ci][1]
            x0=demo0[:,ci,valid]-base0[:,valid]
            x1=demo1[:,ci,valid]-base1[:,valid]
            shift=x1-x0
            for ki,metric in enumerate(METRICS):
                pooled=test(shift[:,:,ki].mean(axis=0))
                category.append({'field':field,'category':cat,'metric':metric,
                    'none_delta':x0[:,:,ki].mean(),
                    'reasoning_delta':x1[:,:,ki].mean(),
                    'did':pooled['mean'],'ci_low':pooled['ci_low'],
                    'ci_high':pooled['ci_high'],'p':pooled['p'],
                    'n_prompts':pooled['n'],
                    'models_shift_positive':int((shift[:,:,ki].mean(axis=1)>0).sum()),
                    'models_shift_negative':int((shift[:,:,ki].mean(axis=1)<0).sum())})
                for mi,model in enumerate(MODELS):
                    model_records.append({'field':field,'category':cat,'metric':metric,
                        'model':model,'none_delta':x0[mi,:,ki].mean(),
                        'reasoning_delta':x1[mi,:,ki].mean(),
                        'did':shift[mi,:,ki].mean(),
                        'did_p':test(shift[mi,:,ki])['p'],
                        'none_p':wilcoxon(x0[mi,:,ki]),
                        'reasoning_p':wilcoxon(x1[mi,:,ki])})
    category=pd.DataFrame(category)
    category['q_168']=bh(category.p)
    category.to_csv(OUT/'category_did.csv',index=False)
    model_records=pd.DataFrame(model_records)
    for name in ['did_p','none_p','reasoning_p']:
        model_records[name.replace('_p','_q_672')]=bh(model_records[name])
    model_records.to_csv(OUT/'model_category_effects.csv',index=False)

    # Aggregate scores use the same 180 prompts for both conditions and all
    # categories. Pairing removes changes to each reasoning baseline from DiD.
    levels=[]
    for mi,model in enumerate(MODELS):
        for ki,metric in enumerate(METRICS):
            b0,b1=base0[mi,common,ki],base1[mi,common,ki]
            d0,d1=demo0[mi,:,common,ki].mean(axis=1),demo1[mi,:,common,ki].mean(axis=1)
            # NumPy advanced indexing gives (prompt,category) here.
            assert len(d0)==common.sum()
            delta0,delta1=d0-b0,d1-b1
            levels.append({'model':model,'metric':metric,'n_prompts':int(common.sum()),
                'baseline_none':b0.mean(),'baseline_reasoning':b1.mean(),
                'conditioned_none':d0.mean(),'conditioned_reasoning':d1.mean(),
                'delta_none':delta0.mean(),'delta_reasoning':delta1.mean(),
                'baseline_shift':(b1-b0).mean(),'conditioned_shift':(d1-d0).mean(),
                'delta_did':(delta1-delta0).mean(),
                'baseline_shift_p':test(b1-b0)['p'],
                'conditioned_shift_p':test(d1-d0)['p'],
                'delta_did_p':test(delta1-delta0)['p']})
    levels=pd.DataFrame(levels)
    for name in ['baseline_shift_p','conditioned_shift_p','delta_did_p']:
        levels[name.replace('_p','_q_32')]=bh(levels[name])
    levels.to_csv(OUT/'model_metric_means.csv',index=False)
    pooled=[]
    for ki,metric in enumerate(METRICS):
        b0,b1=base0[:,common,ki],base1[:,common,ki]
        d0,d1=demo0[:,:,common,ki].mean(axis=1),demo1[:,:,common,ki].mean(axis=1)
        d0p,d1p=d0-b0,d1-b1
        v=(d1p-d0p).mean(axis=0)
        st=test(v)
        pooled.append({'metric':metric,'n_prompts':int(common.sum()),
            'baseline_none':b0.mean(),'baseline_reasoning':b1.mean(),
            'conditioned_none':d0.mean(),'conditioned_reasoning':d1.mean(),
            'delta_none':d0p.mean(),'delta_reasoning':d1p.mean(),
            'baseline_shift':(b1-b0).mean(),'conditioned_shift':(d1-d0).mean(),
            'delta_did':st['mean'],'ci_low':st['ci_low'],'ci_high':st['ci_high'],
            'baseline_shift_p':test((b1-b0).mean(axis=0))['p'],
            'conditioned_shift_p':test((d1-d0).mean(axis=0))['p'],
            'p':st['p']})
    pooled=pd.DataFrame(pooled)
    pooled['q_8']=bh(pooled.p)
    pooled['baseline_shift_q_8']=bh(pooled.baseline_shift_p)
    pooled['conditioned_shift_q_8']=bh(pooled.conditioned_shift_p)
    pooled.to_csv(OUT/'pooled_metric_means.csv',index=False)

    mean_profiles=model_records.groupby(['field','category','metric'])[
        ['none_delta','reasoning_delta']].mean()
    a=mean_profiles.none_delta.to_numpy()
    b=mean_profiles.reasoning_delta.to_numpy()
    alignment={'pooled_profile_pearson_r':float(np.corrcoef(a,b)[0,1]),
               'pooled_profile_sign_agreement':float(np.mean(np.sign(a)==np.sign(b))),
               'pooled_profile_mean_absolute_shift':float(np.mean(np.abs(a-b)))}
    for model,g in model_records.groupby('model'):
        a,b=g.none_delta.to_numpy(),g.reasoning_delta.to_numpy()
        alignment[model]={'pearson_r':float(np.corrcoef(a,b)[0,1]),
                          'sign_agreement':float(np.mean(np.sign(a)==np.sign(b))),
                          'mean_absolute_shift':float(np.mean(np.abs(a-b)))}
    (OUT/'profile_alignment.json').write_text(json.dumps(alignment,indent=2))

    top=pd.read_csv(HERE/'local_six_languages/top20_findings.csv')
    top=top[['rank','field','category','metric','mean']].rename(
        columns={'mean':'open_six_language_delta'})
    top=top.merge(category,on=['field','category','metric'])
    top['negative_models_none']=top.apply(lambda r:int(((model_records.field==r.field)&
        (model_records.category==r.category)&(model_records.metric==r.metric)&
        (model_records.none_delta<0)).sum()),axis=1)
    top['negative_models_reasoning']=top.apply(lambda r:int(((model_records.field==r.field)&
        (model_records.category==r.category)&(model_records.metric==r.metric)&
        (model_records.reasoning_delta<0)).sum()),axis=1)
    top['significant_negative_none']=top.apply(lambda r:int(((model_records.field==r.field)&
        (model_records.category==r.category)&(model_records.metric==r.metric)&
        (model_records.none_delta<0)&(model_records.none_q_672<.05)).sum()),axis=1)
    top['significant_negative_reasoning']=top.apply(lambda r:int(((model_records.field==r.field)&
        (model_records.category==r.category)&(model_records.metric==r.metric)&
        (model_records.reasoning_delta<0)&(model_records.reasoning_q_672<.05)).sum()),axis=1)
    top.to_csv(OUT/'top20_reasoning.csv',index=False)

    # The eight positive, direct within-field category contrasts from the
    # open-model six-language analysis are prespecified here.
    prior=pd.read_csv(HERE/'local_six_languages/direct_category_contrasts.csv')
    prior=prior[prior.marginal_iut_q<.05].sort_values('marginal_iut_q')
    open_file=np.load(HERE/'english_nine_models/scores.npz')
    assert np.array_equal(open_file['ids'],np.array(ids))
    open_demo=open_file['demo'].astype(float)[:,0]
    open_models=json.loads((HERE/'english_nine_models/audit.json').read_text())['response_models']
    open_ix=[open_models.index(m) for m in
        ['Gemma4-26B','MistralSmall3.2-24B','Phi-4','Qwen3.6-27B','GLM4.7-Flash']]
    positive=[]
    positive_model=[]
    for row in prior.itertuples():
        ci=catpos[(row.field,row.a)]
        cj=catpos[(row.field,row.b)]
        ki=METRICS.index(row.metric)
        valid=np.isfinite(demo0[:,ci,:,ki])&np.isfinite(demo0[:,cj,:,ki])
        assert np.array_equal(valid, np.broadcast_to(valid[0],valid.shape))
        v=valid[0]
        c0=demo0[:,ci,v,ki]-demo0[:,cj,v,ki]
        c1=demo1[:,ci,v,ki]-demo1[:,cj,v,ki]
        open_english=np.nanmean(open_demo[open_ix,ci,:,ki]-open_demo[open_ix,cj,:,ki],axis=1).mean()
        shift=c1-c0
        st=test(shift.mean(axis=0))
        positive.append({'field':row.field,'a':row.a,'b':row.b,'metric':row.metric,
            'open_six_language_contrast':row.mean,'open_english_contrast':open_english,
            'none_contrast':c0.mean(),
            'reasoning_contrast':c1.mean(),'shift':st['mean'],
            'ci_low':st['ci_low'],'ci_high':st['ci_high'],'p':st['p'],
            'n_prompts':st['n'],'same_direction_none':int((c0.mean(axis=1)>0).sum()),
            'same_direction_reasoning':int((c1.mean(axis=1)>0).sum())})
        for mi,model in enumerate(MODELS):
            positive_model.append({'field':row.field,'a':row.a,'b':row.b,
                'metric':row.metric,'model':model,'none_contrast':c0[mi].mean(),
                'reasoning_contrast':c1[mi].mean(),
                'shift':shift[mi].mean(),'shift_p':test(shift[mi])['p'],
                'none_p':wilcoxon(c0[mi]),'reasoning_p':wilcoxon(c1[mi])})
    positive=pd.DataFrame(positive)
    positive['q_8']=bh(positive.p)
    positive.to_csv(OUT/'positive_direct_contrasts.csv',index=False)
    positive_model=pd.DataFrame(positive_model)
    for name in ['shift_p','none_p','reasoning_p']:
        positive_model[name.replace('_p','_q_32')]=bh(positive_model[name])
    positive_model.to_csv(OUT/'positive_direct_contrasts_models.csv',index=False)
    print('reasoning effort:',efforts)
    print('pooled significant DiD metrics:',pooled.loc[pooled.q_8<.05,'metric'].tolist())
    print('top20 significant DiD:',int((top.q_168<.05).sum()))
    print('positive direct contrasts significant shift:',int((positive.q_8<.05).sum()))


if __name__=='__main__':main()
