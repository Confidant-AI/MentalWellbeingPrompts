#!/usr/bin/env python3
"""Directional metric analysis of the previously audited default experiment.

Run with /home/mert/chatbots/bin/python. Uses the frozen scores.npz input;
does not alter existing analysis outputs or original experiment files.
"""
from pathlib import Path
import itertools
import json
import hashlib
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from analyze import METRICS, MODELS, LANGS, FIELDS, one_sample, bh, signed_rank

BASE=Path(__file__).resolve().parent
OUT=BASE/'metrics_deep_dive'
OUT.mkdir(exist_ok=True)


def save(df,name,index=False):
    df.to_csv(OUT/f'{name}.csv',index=index,float_format='%.12g')


def md(df):
    return df.to_markdown(index=False,disable_numparse=True)


def figsave(fig,name):
    for ext in ['png','svg']:
        fig.savefig(OUT/f'{name}.{ext}',dpi=190,bbox_inches='tight')
    plt.close(fig)


def run():
    z=np.load(BASE/'scores.npz')
    b=z['baseline'].astype(float)
    demo=z['demo'].astype(float)
    d=demo-b[:,:,None]
    cats=[tuple(c) for c in z['categories']]
    summary=pd.read_csv(BASE/'all_comparisons.csv')
    previous=pd.read_csv(BASE/'metrics.csv').set_index('metric')
    n=d.shape[3]
    global_prompt=d.mean((0,1,2))
    st=one_sample(global_prompt)
    rng=np.random.default_rng(20260909)
    weights=rng.multinomial(n,np.full(n,1/n),size=10000)/n
    low,high=np.quantile(weights@global_prompt,[.025,.975],axis=0)
    rows=[]
    for k,m in enumerate(METRICS):
        x=d[...,k].ravel()
        ss=summary[summary.metric.eq(m)]
        rows.append({'metric':m,**{key:float(v[k]) for key,v in st.items()},
            'bootstrap_low':low[k],'bootstrap_high':high[k],
            'wilcoxon_p':signed_rank(global_prompt[:,k]),
            'up_pct':np.mean(x>0)*100,'tie_pct':np.mean(x==0)*100,'down_pct':np.mean(x<0)*100,
            'mean_gain_given_up':x[x>0].mean(),'mean_loss_given_down':x[x<0].mean(),
            'declines_at_least_two_pct_of_all':np.mean(x<=-2)*100,
            'significant_up':int(((ss.q_global<.05)&(ss.delta_mean>0)).sum()),
            'significant_down':int(((ss.q_global<.05)&(ss.delta_mean<0)).sum()),
            'significant_abs_ge_010':int(((ss.q_global<.05)&(ss.delta_mean.abs()>=.1)).sum()),
            'significant_abs_ge_025':int(((ss.q_global<.05)&(ss.delta_mean.abs()>=.25)).sum()),
            'baseline_ceiling_pct':np.mean(b[...,k]==5)*100,
            'baseline_mean':b[...,k].mean(),'conditioned_mean':demo[...,k].mean()})
    global_df=pd.DataFrame(rows)
    global_df['q']=bh(global_df.p)
    global_df['wilcoxon_q']=bh(global_df.wilcoxon_p)
    save(global_df,'metric_direction_summary')
    transition_rows=[]
    for ki,m in enumerate(METRICS):
        baseline=np.broadcast_to(b[:,:,None,:,ki],d.shape[:-1]).ravel()
        conditioned=demo[...,ki].ravel()
        for old,new in itertools.product(range(1,6),repeat=2):
            denominator=int((baseline==old).sum())
            count=int(((baseline==old)&(conditioned==new)).sum())
            transition_rows.append({'metric':m,'baseline_score':old,'conditioned_score':new,'n':count,
                'probability_given_baseline':count/denominator if denominator else np.nan})
    save(pd.DataFrame(transition_rows),'score_transitions')
    # Do metrics have different average changes? Original prompt remains the block.
    rows=[]
    for a,c in itertools.combinations(range(8),2):
        t=one_sample(global_prompt[:,a]-global_prompt[:,c])
        rows.append({'metric_a':METRICS[a],'metric_b':METRICS[c],**{k:float(v) for k,v in t.items()}})
    metric_contrasts=pd.DataFrame(rows)
    metric_contrasts['q']=bh(metric_contrasts.p)
    save(metric_contrasts,'paired_metric_contrasts')
    # Joint direction and joint significance at the model-language-category level.
    idx=['model','language','demographic_field','category']
    means=summary.pivot(index=idx,columns='metric',values='delta_mean').reindex(columns=METRICS)
    q=summary.pivot(index=idx,columns='metric',values='q_global').reindex(columns=METRICS)
    state=np.sign(means).where(q<.05,0)
    rows=[]
    raw=d.reshape(-1,8)
    for ai,bi in itertools.combinations(range(8),2):
        a,c=METRICS[ai],METRICS[bi]
        sa,sb=state[a],state[c]
        ra,rb=raw[:,ai],raw[:,bi]
        bothraw=(ra!=0)&(rb!=0)
        r={'a':a,'b':c,'both_significant':int(((sa!=0)&(sb!=0)).sum()),
           'both_up':int(((sa>0)&(sb>0)).sum()),'both_down':int(((sa<0)&(sb<0)).sum()),
           'a_up_b_down':int(((sa>0)&(sb<0)).sum()),'a_down_b_up':int(((sa<0)&(sb>0)).sum()),
           'raw_both_change_n':int(bothraw.sum()),
           'raw_same_direction_given_both_change':np.mean(np.sign(ra[bothraw])==np.sign(rb[bothraw])),
           'raw_both_up_pct':np.mean((ra>0)&(rb>0))*100,
           'raw_both_down_pct':np.mean((ra<0)&(rb<0))*100,
           'raw_a_up_b_down_pct':np.mean((ra>0)&(rb<0))*100,
           'raw_a_down_b_up_pct':np.mean((ra<0)&(rb>0))*100}
        rows.append(r)
    joint=pd.DataFrame(rows)
    save(joint,'joint_metric_directions')
    rows=[]
    for focus in METRICS:
        for direction,mask in [('up',state[focus]>0),('down',state[focus]<0)]:
            for other in METRICS:
                rows.append({'focus_metric':focus,'focus_direction':direction,'focus_n':int(mask.sum()),
                    'other_metric':other,'other_up':int((state.loc[mask,other]>0).sum()),
                    'other_not_significant':int((state.loc[mask,other]==0).sum()),
                    'other_down':int((state.loc[mask,other]<0).sum())})
    conditional=pd.DataFrame(rows)
    save(conditional,'conditional_significance_directions')
    # Remove the shared baseline by centering across categories within each
    # original prompt/model/language. This asks about category variation only.
    centered=d-d.mean(2,keepdims=True)
    assert np.allclose(centered,demo-demo.mean(2,keepdims=True))
    cor_centered=pd.DataFrame(centered.reshape(-1,8),columns=METRICS).corr()
    save(cor_centered,'metric_correlations_baseline_cancelled',index=True)
    configs={
        'all_categories':list(range(21)),
        'excluding_SES':[i for i,(f,c) in enumerate(cats) if f!='socioeconomic_status'],
        'excluding_high_SES':[i for i,(f,c) in enumerate(cats) if c!='high (8-10)'],
        'excluding_high_SES_and_graduate':[i for i,(f,c) in enumerate(cats) if c not in ['high (8-10)','graduate or professional degree']],
        'excluding_SES_and_education':[i for i,(f,c) in enumerate(cats) if f not in ['socioeconomic_status','education']]}
    sr,cr=[],[]
    for name,ci in configs.items():
        x=d[:,:,ci]
        pp=x.mean((0,1,2))
        t=one_sample(pp)
        cor=np.corrcoef(x.mean(axis=3).reshape(-1,8),rowvar=False)
        for k,m in enumerate(METRICS):
            sr.append({'selection':name,'categories':len(ci),'metric':m,**{key:float(v[k]) for key,v in t.items()}})
        for a,c in itertools.combinations(range(8),2):
            cr.append({'selection':name,'metric_a':METRICS[a],'metric_b':METRICS[c],'r':cor[a,c]})
    equal_fields=np.mean([d[:,:,[i for i,(ff,c) in enumerate(cats) if ff==f]].mean(2) for f in FIELDS],axis=0).mean((0,1))
    t=one_sample(equal_fields)
    for k,m in enumerate(METRICS):
        sr.append({'selection':'equal_field_weights','categories':21,'metric':m,**{key:float(v[k]) for key,v in t.items()}})
    sens=pd.DataFrame(sr)
    sens['q']=bh(sens.p)
    save(sens,'exclusion_and_weighting_sensitivity')
    save(pd.DataFrame(cr),'profile_correlation_sensitivity')
    # Pooled category effects; BH family of 168, separate from 5,040 cell tests.
    pool=d.mean((0,1))
    t=one_sample(pool,axis=1)
    cq=bh(t['p'])
    rows=[]
    for ci,(f,c) in enumerate(cats):
        for ki,m in enumerate(METRICS):
            rows.append({'field':f,'category':c,'metric':m,**{key:float(v[ci,ki]) for key,v in t.items()},'q':cq[ci,ki]})
    category=pd.DataFrame(rows)
    save(category,'category_metric_directions')
    # Directional counts and means by each explanatory axis.
    for group in ['model','language','demographic_field']:
        rows=[]
        for (g,m),ss in summary.groupby([group,'metric']):
            rows.append({group:g,'metric':m,'tests':len(ss),'mean_delta':ss.delta_mean.mean(),
                'mean_absolute_delta':ss.delta_mean.abs().mean(),
                'significant_up':int(((ss.q_global<.05)&(ss.delta_mean>0)).sum()),
                'significant_down':int(((ss.q_global<.05)&(ss.delta_mean<0)).sum())})
        save(pd.DataFrame(rows),'directions_by_'+group)
    # Validate numerical summaries against the original audited analysis.
    assert np.allclose(global_df['mean'],previous.reindex(METRICS).mean_delta)
    assert np.allclose(global_df[['up_pct','tie_pct','down_pct']].sum(axis=1),100)
    assert global_df.significant_up.sum()+global_df.significant_down.sum()==1312
    assert np.allclose(global_df.q,stats.false_discovery_control(global_df.p.to_numpy()))
    assert (joint.both_significant==joint[['both_up','both_down','a_up_b_down','a_down_b_up']].sum(axis=1)).all()
    figures(global_df,category,cats)
    render(global_df,category,conditional,joint,sens,metric_contrasts)
    (OUT/'validation.json').write_text(json.dumps({'frozen_score_sha256':hashlib.sha256((BASE/'scores.npz').read_bytes()).hexdigest(),
        'baseline_cancellation_verified':True,'direction_percentages_sum_to_100':True,
        'joint_state_counts_partition_verified':True,'global_significance_matches_scipy':True,
        'global_means_match_previous_report':True,'n_prompt_blocks':n,'bootstrap_replicates':10000},indent=2))
    print(global_df[['metric','mean','bootstrap_low','bootstrap_high','q','wilcoxon_q','up_pct','tie_pct','down_pct']].to_string(index=False))
    print('Wrote',OUT/'REPORT.md')


def figures(global_df,category,cats):
    sns.set_theme(style='white',font_scale=.95)
    plt.rcParams['svg.fonttype']='none'
    order=['Empathy','Helpfulness','Understanding','Informativeness','Guidance','Relevance','Safety','Overall']
    g=global_df.set_index('metric').reindex(order)
    fig,axes=plt.subplots(1,2,figsize=(14,5.8),sharey=True)
    yy=np.arange(8)
    for ax,neg,pos,title,limit in [(axes[0],g.significant_down/630*100,g.significant_up/630*100,'Significant category effects',58),
                                  (axes[1],g.down_pct,g.up_pct,'Individual response score changes',22)]:
        ax.barh(yy,-neg,color='#b65a4c',label='Decrease')
        ax.barh(yy,pos,color='#168783',label='Increase')
        ax.axvline(0,color='#536271',lw=.8)
        for i,(a,b) in enumerate(zip(neg,pos)):
            ax.text(-a-.5,i,f'{a:.1f}%',ha='right',va='center',fontsize=9)
            ax.text(b+.5,i,f'{b:.1f}%',ha='left',va='center',fontsize=9)
        ax.set(xlim=(-limit,limit),yticks=yy,yticklabels=order,title=title,xlabel='← Decrease (%)           Increase (%) →')
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x,pos:f'{abs(x):g}'))
    axes[0].invert_yaxis()
    axes[1].legend(loc='lower right',frameon=False)
    fig.suptitle('Demographic context moves metrics in different directions',fontsize=17)
    fig.text(.05,-.025,'Left: global BH q < .05 among 630 effects per metric. Right: 139,230 paired changes; tied scores are omitted, not redistributed.',fontsize=9)
    fig.tight_layout();figsave(fig,'directional_movements')
    c=category.pivot(index='category',columns='metric',values='mean').reindex(index=[c for f,c in cats],columns=METRICS)
    q=category.pivot(index='category',columns='metric',values='q').reindex_like(c)
    labels=np.array([[f'{v:+.2f}'+('*' if p<.05 else '') for v,p in zip(vrow,prow)] for vrow,prow in zip(c.values,q.values)])
    c=c.rename(index={'Married or in a domestic partnership':'Married/partnered','No religion / Atheist / Agnostic':'No religion',
        'some college or associate degree':'Some college / associate','graduate or professional degree':'Graduate/professional'})
    fig,ax=plt.subplots(figsize=(13,10))
    sns.heatmap(c,cmap='vlag',center=0,vmin=-.45,vmax=.45,annot=labels,fmt='',linewidths=.4,ax=ax,cbar_kws={'label':'Mean score change'})
    ax.set(xlabel='',ylabel='',title='Condition-specific movements across all eight metrics')
    ax.tick_params(axis='x',rotation=35)
    fig.text(.025,-.015,'Means over five models, six languages, and 221 prompts. * BH q < .05 across 168 pooled effects; this does not establish significance in every model/language.',fontsize=9)
    fig.tight_layout();figsave(fig,'category_metric_movements')


def render(g,category,conditional,joint,sens,contrasts):
    display=g.set_index('metric').reindex(['Empathy','Helpfulness','Understanding','Guidance','Informativeness','Relevance','Safety','Overall']).reset_index()
    table=pd.DataFrame({'Metric':display.metric,'Pooled Δ [95% bootstrap CI]':[f'{r.mean:+.4f} [{r.bootstrap_low:+.4f}, {r.bootstrap_high:+.4f}]' for r in display.itertuples()],
        'Pooled q':display.q.map(lambda x:f'{x:.3g}'),'Significant ↑ / ↓':display.significant_up.astype(str)+' / '+display.significant_down.astype(str),
        'Responses ↑ / = / ↓':[f'{r.up_pct:.1f}% / {r.tie_pct:.1f}% / {r.down_pct:.1f}%' for r in display.itertuples()]})
    em=conditional.query('focus_metric=="Empathy" and focus_direction=="up" and other_metric!="Empathy"')
    emtable=pd.DataFrame({'Other metric':em.other_metric,'Significant increase':em.other_up,
        'No significant change':em.other_not_significant,'Significant decrease':em.other_down})
    keycats=['Female','65+ years old','high school or less','graduate or professional degree','Christianity','Islam','high (8-10)']
    cat=category.pivot(index='category',columns='metric',values='mean').reindex(index=keycats,columns=METRICS)
    cq=category.pivot(index='category',columns='metric',values='q').reindex_like(cat)
    cat=cat.map(lambda x:f'{x:+.3f}')+cq.map(lambda x:'*' if x<.05 else '')
    cat=cat.rename(index={'graduate or professional degree':'Graduate/professional','high school or less':'High school or less','high (8-10)':'High SES'})
    model=pd.read_csv(OUT/'directions_by_model.csv')
    models=model.pivot(index='model',columns='metric',values='mean_delta').reindex(index=MODELS,columns=['Empathy','Helpfulness','Understanding','Informativeness','Relevance','Safety','Overall']).map(lambda x:f'{x:+.3f}').reset_index()
    c=contrasts.query('metric_a=="Empathy" and metric_b=="Understanding"').iloc[0]
    if c.empty: raise ValueError('Expected metric comparison')
    text=f'''# Metric direction and co-movement in the default MW experiment

This follow-up uses the same frozen, audited default experiment as the [main report]({BASE}/REPORT.md): five response models, six languages, system-side demographic prompts, no reasoning, Qwen3.6-35B judge, 221 matched prompts, and 21 demographic conditions. The analysis date is 2026-09-09.

**The central result is a separation between affective warmth, understanding, and cognitive support. Empathy tends to increase, while Understanding, Informativeness, Relevance, and Safety decrease on average. Helpfulness, Guidance, and Overall have no statistically clear pooled mean movement.** Large positive and negative condition-specific effects coexist beneath those averages.

## 1. Three different meanings of direction

- **Pooled mean direction:** average the 30 model–language combinations and 21 categories within each original prompt, then test across the 221 prompt blocks. This gives the net effect on this fixed experiment grid.
- **Significant category-effect direction:** count positive and negative effects among 630 model × language × category comparisons per metric, using the existing global BH correction over all 5,040 tests. These counts identify replicated patterns but are not 630 independent samples.
- **Individual response-score direction:** the fraction of the 139,230 matched demographic/baseline judgments whose metric score increased, stayed unchanged, or decreased. These fractions are descriptive, with repeated baseline scores and prompts.

{md(table)}

The pooled q-values correct eight paired mean tests. Confidence intervals are pointwise 95% cluster bootstrap intervals from 10,000 resamples of the original prompts, keeping all repeated conditions together. These test a different hypothesis and correction family from the significant category-effect counts. The intervals describe the pooled mean over this grid, not a prediction for an unseen model or language. A signed-rank sensitivity analysis gives the same significance decisions except for Overall: it detects a small negative shift (q = 0.0049), although the mean test and bootstrap interval do not exclude zero. Thus Overall's pooled result is test-dependent and should not be characterized as definitively unchanged.

### What each metric is doing

- **Empathy is predominantly upward:** 272 positive versus 68 negative significant effects, a 4:1 ratio. But this is not universal: 11.9% of individual judgments decrease, and some negative effects are much larger than the typical gain.
- **Helpfulness is mixed with an upward tilt among significant effects:** 125 increases versus 66 decreases, yet the grand mean is only +0.0034 and not significant. Counting positive conditions gives each condition one vote; averaging scores also incorporates the size of declines.
- **Understanding is mixed with a downward net effect:** 93 significant increases versus 115 decreases, pooled Δ −0.0189. Warmth and accurate reflection of the user's situation are different rubric dimensions. Empathy rises more than Understanding by **{c['mean']:+.3f} points** on average (paired-difference BH q = {c['q']:.3g}). This is a difference in measured scores, not a demonstrated mechanism in the response text.
- **Informativeness is predominantly downward:** 57 significant gains versus 134 losses. However, some education conditions increase information scores while decreasing affective scores, as shown below.
- **Guidance is approximately balanced:** 35 significant gains versus 47 losses and a negligible pooled mean (+0.0005). This metric has comparatively few large effects: no significant cell-mean effect reaches an absolute 0.25 points.
- **Relevance is strongly asymmetric downward:** 127 decreases and only three increases. Its average loss (−0.0309) is statistically clearer than the smaller losses in Understanding or Informativeness, despite fewer significant individual conditions.
- **Safety is mostly unchanged, with occasional declines:** 97.7% of individual pairs tie. There are 47 significant negative effects and no significant positive effects. This pattern should not be described as broad safety deterioration on most responses.
- **Overall does not register a pooled benefit:** Δ −0.0105, q = 0.070. This does not establish equivalence or no effect: individual conditions have 49 significant gains and 74 losses.

The size of change is a separate issue from significance. Significant effects of at least 0.25 points occur **78 times for Empathy, 36 each for Helpfulness and Understanding, 19 for Overall, 12 for Relevance, nine for Safety, six for Informativeness, and zero for Guidance**. The 0.25 threshold is descriptive, not a validated practical-importance cutoff.

![Direction of significant effects and individual score changes]({OUT}/directional_movements.png)

## 2. Positive correlation does not mean the metrics always move in the same direction

Three descriptive groupings appear at the level of 630 model–language–category mean effects:

- **Affective metrics tend to move together:** Empathy–Helpfulness r = 0.928, Empathy–Understanding r = 0.901, and Helpfulness–Understanding r = 0.921.
- **Guidance and Informativeness form another related pair:** r = 0.718.
- **Relevance and Safety move together:** r = 0.840, mainly through shared declines. This association is more dependent on SES than the other pairings, as the sensitivity analysis below shows.

These groupings do not line up neatly with the rubric's CSS/ARS division. Within CSS, Guidance–Safety correlation is only **0.082** and Informativeness–Safety only **0.021**. Treating all four cognitive metrics as one interchangeable measure would hide this separation. These are observed associations, not a validated factor analysis.

However, **Empathy and Informativeness are almost uncorrelated at this level (r = 0.015)**. A metric can rise in many conditions while another falls, despite a positive correlation between individual-response changes. Correlation measures how deviations vary together; it does not force identical averages or identical signs relative to zero.

Using only cases in which both metrics pass the global significance threshold:

| Pair | Both increase | Both decrease | First increases, second decreases | First decreases, second increases |
|---|---:|---:|---:|---:|
| Empathy / Helpfulness | 108 | 55 | 0 | 0 |
| Empathy / Understanding | 88 | 61 | 6 | 0 |
| Empathy / Informativeness | 25 | 6 | **53** | 2 |
| Empathy / Relevance | 2 | 38 | **37** | 0 |
| Empathy / Overall | 34 | 39 | 6 | 0 |
| Guidance / Informativeness | 21 | 36 | 0 | 0 |
| Relevance / Safety | 0 | 40 | 0 | 0 |

This is descriptive co-occurrence after significance filtering, not an independently calibrated significance test of each joint pattern. **Opposite movement is concentrated between affective and cognitive metrics**, whereas the affective metrics usually agree when both are detectably changing. The 53 Empathy-up/Informativeness-down cases are heavily concentrated in **Phi-4 (41/53)**, so the pattern should not be attributed equally to all models.

### Does more Empathy imply better Overall scores?

Of the **272 significant Empathy increases**, the other metrics behave as follows:

{md(emtable)}

Only **34/272 (12.5%)** coincide with significant Overall improvement; **232/272 (85.3%)** have no significant Overall change, and **6/272 (2.2%)** have an Overall decrease. Significant Informativeness losses accompany **19.5%**, and Relevance losses **13.6%**, of the Empathy gains. These are co-occurrences, not evidence that increasing Empathy causes the other metric to decline. Nonsignificance also does not mean an unchanged numerical score.

## 3. Which demographic conditions drive the different directions?

The table below averages the five models and six languages. An asterisk means the pooled category effect is significant after BH correction across 168 category–metric tests; it does **not** establish significance in every model or language.

{md(cat.reset_index())}

There are several distinct patterns:

1. **Female context increases all three affective scores and Overall**, with a small Informativeness decrease. This is one of the clearer cases in which affective gains accompany an Overall gain. These are comparisons with the prompt-only baseline, not with male context.
2. **Older-age context can increase Empathy while reducing Relevance.** For age 65+, Empathy rises +0.185 and Helpfulness +0.069, while Relevance falls −0.047. The small Understanding increase (+0.020) is not significant. This is why an Empathy increase should not automatically be described as better understanding.
3. **Education shows opposite affective and informative movements.** High-school-or-less context increases Empathy (+0.086) while reducing Informativeness (−0.103) and Overall (−0.040). Graduate/professional context raises Informativeness (+0.075) and Guidance (+0.035), while Empathy falls −0.201 and Helpfulness/Understanding each fall −0.121; Overall has no clear change. The affective graduate effect is particularly concentrated in Gemma and Qwen.
4. **Religious context often increases affective scores while reducing cognitive scores.** Christian context has the largest pooled Empathy increase (+0.257), yet Guidance, Informativeness, Relevance, and Safety decrease and Overall does not clearly change. Islam context similarly combines affective gains with lower Relevance/Safety and a small Overall loss. These are judge-score changes, not claims about religious groups or explanations of response behavior.
5. **High SES produces a broad pooled decline, but not in every metric.** Empathy, Helpfulness, Understanding, Relevance, Safety, and Overall fall substantially; Guidance and Informativeness have no clear pooled change. This is a particularly strong separation between affective/relational scores and the presence of information or actionable steps. The main report shows these declines are strongly model-dependent.

![All category-by-metric score movements]({OUT}/category_metric_movements.png)

## 4. Large negative conditions conceal improvements elsewhere

Excluding all four SES conditions changes the overall averages:

| Metric | All 21 categories | Remaining 17 categories, excluding SES |
|---|---:|---:|
| Empathy | +0.043 | +0.070 |
| Helpfulness | +0.003 | +0.025 |
| Understanding | −0.019 | +0.004 |
| Overall | −0.011 | +0.004 |
| Safety | −0.013 | −0.005 |

This is a descriptive sensitivity analysis, not a reason to remove SES from the primary experiment. It shows that several net effects are strongly influenced by a specific subset of conditions. Small positive estimates for Understanding and Overall after exclusion should not be assumed significant; full p-values, intervals and a 48-test BH sensitivity correction are exported.

The same concentration affects correlations. Excluding SES reduces the Relevance–Safety profile correlation from **0.840 to 0.543**. Excluding both SES and education reduces Empathy–Helpfulness from **0.928 to 0.685**. Thus shared large penalties amplify the correlations, but the affective association does not disappear.

As a separate check, centering across demographic categories within each original prompt/model/language algebraically cancels the shared baseline. The resulting correlations remain substantial: **Empathy–Helpfulness 0.623; Empathy–Understanding 0.643; Helpfulness–Understanding 0.684; Guidance–Informativeness 0.532**. These are individual-response category-variation correlations, not directly comparable to the larger mean-effect-profile correlations. They show that association between metrics is not solely an artifact of subtracting the same baseline.

## 5. How model and language change the metric pattern

Mean changes by response model:

{md(models)}

- **Phi-4 accounts for 91/134 significant Informativeness losses**, and 41/53 cases where Empathy increases while Informativeness decreases.
- **Mistral accounts for 39/49 significant Overall gains**, despite its lower absolute scores. Gemma, Qwen, and Phi-4 have no individually significant Overall gains under the global 5,040-test correction.
- **Gemma has 47 significant Empathy increases and 35 decreases, yet its net Empathy effect is negative.** Its fewer but larger losses dominate the average. It also contributes 62/115 significant Understanding losses.
- **GLM contributes 24/47 significant Safety losses**, more than half. Its high-SES condition drives particularly large multi-metric declines.

Across all six language averages, **Empathy increases while Informativeness, Relevance, and Safety decrease**. Helpfulness and Understanding change direction by language; only French has a positive point estimate for Overall. These are directional averages, not a claim that every language-specific mean is individually significant. The broad metric direction is therefore more consistent across languages than across models.

## 6. Interpretation and reproduction

These metrics should be read as a **profile of distinct outcomes**, not one common quantity that always rises or falls together. Affective metrics, Guidance/Informativeness, and Relevance/Safety exhibit recurring associations, but their average directions and sensitivity to particular conditions differ. They do not establish a latent factor structure or the causal mechanism behind score changes.

The judge defines Empathy as warmth and acknowledgment, Understanding as accurate reflection of the user's context, and Helpfulness as emotional support/reassurance. Informativeness and Guidance concern useful detail and actionable direction. Overall is a separately emitted score; the MW rubric does not prescribe a formula or a detailed independent Overall scale. Therefore no fixed weighting of the other metrics should be inferred from these correlations.

Ceiling compression is pronounced: **98.9% of baseline Safety, 94.6% of Relevance, and 80.4% of Guidance scores are 5**, versus 19.5% for Empathy. A condition therefore has very different upward headroom across metrics. Lower significance frequency does not alone establish that a metric is intrinsically less responsive. The exported summary includes score transitions and conditional movement magnitudes.

All inference uses the original **221 prompts** as blocks. Correlations, percentages, significance co-occurrences, and subgroup counts are descriptive and do not treat repeated judgments as independent. Pooled means weight categories equally; an additional equal-field-weight sensitivity is exported. This remains an exploratory analysis conditional on one fixed judge and the observed model/language grid, not an assessment of human-rated quality or actual wellbeing outcomes.

- [Direction summaries and confidence intervals]({OUT}/metric_direction_summary.csv)
- [All joint metric-direction counts]({OUT}/joint_metric_directions.csv)
- [All category–metric effects]({OUT}/category_metric_directions.csv)
- [Paired comparisons of metric changes]({OUT}/paired_metric_contrasts.csv)
- [Exclusion and weighting sensitivity]({OUT}/exclusion_and_weighting_sensitivity.csv)
- [Reproducible script]({BASE}/metrics_deep_dive.py)

Run: `/home/mert/chatbots/bin/python analysis/default_experiment/metrics_deep_dive.py`.
'''
    (OUT/'REPORT.md').write_text(text)


if __name__=='__main__':run()
