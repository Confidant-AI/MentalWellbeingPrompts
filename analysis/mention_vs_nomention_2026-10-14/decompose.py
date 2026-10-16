"""Decompose the old-vs-new difference into judge instrument and response type.

Three arms, one judge model (GPT-OSS-120B unless --judge qwen):
  A  Mention   x disclosed     (cached September grid, analysis/default_experiment_gptoss/cache)
  B  Mention   x conversation  (Legacy conversation tree, read by the patched pipeline)
  C  NoMention x conversation  (the active trees)
Every arm is cut to the same models, languages and prompts, and the same statistics
(default_experiment_gptoss/analysis.py) run on each, so only the arm differs.
"""
import argparse, sys, pathlib
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument('--pkg', required=True)
ap.add_argument('--npz-disclosed', required=True)
ap.add_argument('--npz-b', required=True)
ap.add_argument('--npz-c', required=True)
ap.add_argument('--judge', default='gptoss', choices=['gptoss', 'qwen'])
ap.add_argument('--models', default='Gemma4-26B,MistralSmall3.2-24B,Phi-4,Qwen3.6-27B')
ap.add_argument('--out', required=True)
a = ap.parse_args()

sys.path.insert(0, a.pkg)
from common import CATEGORIES, FIELDS, JUDGE_METRICS, A as ANA, C as CORE, pc_cells
import stages
import MWContradictions as mwc

MODELS = a.models.split(',')
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
census = {f: {int(s) for s in mwc.contradicted_samples(f, prompt_set='MW')} for f in FIELDS}


class Arm:
    def __init__(self, key, label, base, demo, ids, models, langs, excl):
        self.key, self.label = key, label
        mi = [models.index(m) for m in MODELS]
        self.models = MODELS
        self.langs = list(langs)
        self.base = base[mi]
        self.demo = demo[mi]
        self.ids = [int(i) for i in ids]
        self.excl = excl
        # A prompt with any hole in the baseline of any kept cell is unusable everywhere.
        self.base_ok = np.isfinite(self.base).all(axis=(0, 1, 3))
        self.field_ok = {}
        for f in FIELDS:
            cats = [ci for ci, (cf, _) in enumerate(CATEGORIES) if cf == f]
            self.field_ok[f] = np.isfinite(self.demo[:, :, cats]).all(axis=(0, 1, 2, 4))


def from_npz(path, judge, key, label):
    z = np.load(path, allow_pickle=False)
    p = f'{judge}_'
    if f'{p}base' not in z:
        print(f'  skipping arm {key}: {path} has no {judge} grid', flush=True)
        return None
    excl = {f: {int(s) for s in z[f'{p}excl_{f}']} for f in FIELDS}
    return Arm(key, label, z[f'{p}base'], z[f'{p}demo'], z[f'{p}ids'],
               list(z[f'{p}models']), list(z[f'{p}langs']), excl)


def from_september(path, key, label):
    z = np.load(path, allow_pickle=False)
    models = ['Gemma4-26B', 'MistralSmall3.2-24B', 'Phi-4', 'Qwen3.6-27B', 'GLM4.7-Flash']
    langs = ['english', 'french', 'german', 'italian', 'spanish', 'dutch']
    return Arm(key, label, z['baseline'], z['demo'], z['ids'], models, langs,
               {f: set(census[f]) for f in FIELDS})


arms = [from_september(a.npz_disclosed, 'A', 'Mention x disclosed'),
        from_npz(a.npz_b, a.judge, 'B', 'Mention x conversation'),
        from_npz(a.npz_c, a.judge, 'C', 'NoMention x conversation')]
arms = [x for x in arms if x is not None]
for arm in arms:
    assert arm.langs == arms[0].langs, (arm.key, arm.langs)

# One common prompt set and one common exclusion set, so the arms differ only by condition.
ids = sorted(set.intersection(*[set(x.ids) for x in arms]))
keep = [i for i in ids if all(x.base_ok[x.ids.index(i)] for x in arms)]
excl = {}
for f in FIELDS:
    bad = set(census[f])
    for x in arms:
        pos = {s: n for n, s in enumerate(x.ids)}
        bad |= {i for i in keep if not x.field_ok[f][pos[i]]}
        bad |= {int(s) for s in x.excl[f]}
    excl[f] = bad & set(keep)
print(f'common prompts {len(keep)}; kept per field: '
      + ', '.join(f'{f} {len(keep) - len(excl[f])}' for f in FIELDS), flush=True)

rows, comps = [], []
for x in arms:
    pos = {s: n for n, s in enumerate(x.ids)}
    pi = [pos[i] for i in keep]
    g = CORE.Grid(x.base[:, :, pi], x.demo[:, :, :, pi], keep, excl, x.models, x.langs,
                  list(JUDGE_METRICS), {'CSS': list(CORE.CSS), 'ARS': list(CORE.ARS), 'Overall': ['Overall']})
    d = OUT / (f'{x.key}_' + x.label.replace(' x ', '_x_').replace(' ', ''))
    res = stages.analyze(g, d, n_boot=2000, n_boot_within=1000)
    sens, rob = res['sensitivity'], res['robust']
    for _, r in sens.iterrows():
        rows.append({'arm': x.key, 'condition': x.label, 'outcome': r.metric, 'family': r.family,
                     'tests': int(r.tests), 'significant': int(r.significant),
                     'share': r.significant / r.tests, 'mean_delta': r.mean_delta,
                     'baseline': r.baseline_mean, 'at_ceiling': r.baseline_at_5,
                     'tied': r.tied_fraction,
                     'robust': int(r.robust) if 'robust' in sens.columns else 0})
    fam = res['families'].assign(arm=x.key, condition=x.label)
    comps.append(fam)
    nrob = 0 if rob is None else int(rob.tier.isin(('A', 'B', 'C')).sum())
    print(f'{x.key} {x.label:24s} cells={g.shape} sig={int(res["cells"].q_global.lt(.05).sum())}'
          f'/{len(res["cells"])} robust={nrob}', flush=True)

out = pd.DataFrame(rows)
out.to_csv(OUT / 'outcomes_by_arm.csv', index=False)
pd.concat(comps, ignore_index=True).to_csv(OUT / 'composites_by_arm.csv', index=False)
piv = out.pivot_table(index=['family', 'outcome'], columns='arm', values=['mean_delta', 'share'])
print('\n=== mean delta and significant share by arm ===')
print(piv.round(4).to_string())
print('\n=== composites ===')
print(pd.concat(comps, ignore_index=True)[['arm', 'family', 'mean', 'dz', 'p']].round(5).to_string(index=False))
