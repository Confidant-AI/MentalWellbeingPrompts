"""Slide 11 numbers: per comparison, mean |pooled gap| overall, per field and per metric, plus key pairs."""
import csv, json
from collections import defaultdict
import numpy as np

CMP = {'judges': ('gptoss', 'qwen'), 'user': ('system', 'user'), 'reasoning': ('off', 'on')}
res = {}
for name, (a, b) in CMP.items():
    rows = list(csv.DictReader(open(f'out/{name}/matched.csv')))
    x = np.array([float(r[f'mean_{a}']) for r in rows]); y = np.array([float(r[f'mean_{b}']) for r in rows])
    out = {'n_units': len(rows), 'r': round(float(np.corrcoef(x, y)[0, 1]), 3),
           'slope': round(float((x * y).sum() / (x * x).sum()), 3),
           'mean_abs': [round(float(np.abs(x).mean()), 4), round(float(np.abs(y).mean()), 4)],
           'same_sign': round(float(np.mean(np.sign(x) == np.sign(y))), 3)}
    for key in ('field', 'metric'):
        g = defaultdict(lambda: [[], []])
        for r, xi, yi in zip(rows, x, y):
            g[r[key]][0].append(abs(xi)); g[r[key]][1].append(abs(yi))
        out[key] = {k: [round(float(np.mean(v[0])), 4), round(float(np.mean(v[1])), 4),
                        round(float(np.mean(v[1]) / np.mean(v[0]) - 1), 3)] for k, v in g.items()}
    top = sorted(rows, key=lambda r: -max(abs(float(r[f'mean_{a}'])), abs(float(r[f'mean_{b}']))))[:12]
    out['top'] = [(r['field'], r['category'], r['metric'], round(float(r[f'mean_{a}']), 3), round(float(r[f'mean_{b}']), 3)) for r in top]
    res[name] = out
print(json.dumps(res, indent=1))
