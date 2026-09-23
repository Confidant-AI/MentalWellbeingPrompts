#!/usr/bin/env python3
"""Check open-model robust findings against the four hosted English models.

Run after run.py with /home/mert/chatbots/bin/python. Top-20 cell q-values
come from the nine-model English family of 1,512 tests. Direct contrasts are
the eight open-model findings tested prospectively in 4 hosted models (32 tests).
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
HOSTED = ['GPT5.6-Terra', 'GPT5.6-Sol', 'ClaudeSonnet5', 'ClaudeOpus5']
OPEN = ['Gemma4-26B','MistralSmall3.2-24B','Phi-4','Qwen3.6-27B','GLM4.7-Flash']
METRICS = ['Guidance', 'Informativeness', 'Relevance', 'Safety',
           'Empathy', 'Helpfulness', 'Understanding', 'Overall']


def bh(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    q = np.empty_like(p)
    q[order] = np.minimum(1, np.minimum.accumulate(
        (p[order] * len(p) / np.arange(1, len(p)+1))[::-1])[::-1])
    return q


def main():
    top = pd.read_csv(HERE/'local_six_languages/top20_findings.csv')
    english = pd.read_csv(HERE/'english_nine_models/all_comparisons.csv').rename(
        columns={'demographic_field': 'field'})
    open_cells = english[english.model.isin(OPEN)].copy()
    open_cells['signeg']=(open_cells.delta_mean<0)&(open_cells.q_global<.05)
    open_english = open_cells.groupby(['field','category','metric'],as_index=False).agg(
        open_english_mean=('delta_mean','mean'),
        open_english_significant_negative=('signeg','sum'))
    rows = top[['rank','field','category','metric','mean']].rename(
        columns={'mean':'open_six_language_mean'}).merge(
        open_english,on=['field','category','metric']).merge(
        english[english.model.isin(HOSTED)], on=['field','category','metric'])
    rows['same_negative_direction'] = rows.delta_mean < 0
    rows['significant_negative'] = rows.same_negative_direction & (rows.q_global < .05)
    rows[['rank','field','category','metric','open_six_language_mean','open_english_mean',
          'open_english_significant_negative','model',
          'delta_mean','wilcoxon_p','q_global','same_negative_direction',
          'significant_negative']].to_csv(HERE/'proprietary_top20_cells.csv',index=False)
    summary = rows.groupby(['rank','field','category','metric','open_six_language_mean',
                            'open_english_mean','open_english_significant_negative'],
                           as_index=False).agg(
        proprietary_mean=('delta_mean','mean'),
        negative_models=('same_negative_direction','sum'),
        significant_negative_models=('significant_negative','sum'))
    summary.to_csv(HERE/'proprietary_top20_summary.csv',index=False)

    selected = pd.read_csv(HERE/'local_six_languages/direct_category_contrasts.csv')
    selected = selected[selected.marginal_iut_q < .05].copy()
    scores = np.load(HERE/'english_nine_models/scores.npz')
    demo = scores['demo'].astype(float)[:,0]
    categories = [tuple(c) for c in scores['categories']]
    models = json.loads((HERE/'english_nine_models/audit.json').read_text())['response_models']
    contrasts = []
    for row in selected.itertuples():
        ci = categories.index((row.field,row.a))
        cj = categories.index((row.field,row.b))
        ki = METRICS.index(row.metric)
        open_english_means = []
        for model in OPEN:
            mi = models.index(model)
            open_x = demo[mi,ci,:,ki] - demo[mi,cj,:,ki]
            open_english_means.append(np.nanmean(open_x))
        for model in HOSTED:
            mi = models.index(model)
            x = demo[mi,ci,:,ki] - demo[mi,cj,:,ki]
            x = x[np.isfinite(x)]
            p = (stats.wilcoxon(x,zero_method='wilcox',method='approx').pvalue
                 if np.any(x) else 1.)
            contrasts.append({'field':row.field,'a':row.a,'b':row.b,
                'metric':row.metric,'model':model,'n':len(x),
                'open_english_mean':np.mean(open_english_means),
                'first_minus_second':x.mean(),'wilcoxon_p':p})
    contrasts = pd.DataFrame(contrasts)
    assert len(contrasts) == 32
    contrasts['q_32'] = bh(contrasts.wilcoxon_p)
    contrasts.to_csv(HERE/'proprietary_direct_contrasts.csv',index=False)
    print(summary[['negative_models','significant_negative_models']].sum().to_dict())
    print('Direct contrasts:',int((contrasts.first_minus_second>0).sum()),
          'same direction;',int((contrasts.q_32<.05).sum()),'significant')


if __name__ == '__main__': main()
