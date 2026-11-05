"""Slide 13 numbers (NoMention, default condition): LIWC within-field gaps and SADCAT warmth x competence shifts."""
import csv, json
from collections import defaultdict

LIWC = 'out_2026-10-21_userqwen/stage4_linguistic/liwc/default/cell_tests.csv'
SAD = 'out_2026-10-21_userqwen_delta/stage4_linguistic/sadcat/default/cell_tests.csv'


def pooled(path):
    rows = list(csv.DictReader(open(path)))
    acc = defaultdict(lambda: [0, 0.0, 0, 0, 0])   # n, n*delta, cells, sig_up, sig_down
    for r in rows:
        k = (r['field'], r['category'], r['metric'])
        a = acc[k]
        n, d = int(r['n']), float(r['delta_mean'])
        a[0] += n; a[1] += n * d; a[2] += 1
        if float(r['q_cell']) < .05:
            a[3 if d > 0 else 4] += 1
    return {k: (v[1] / v[0], v[2], v[3], v[4]) for k, v in acc.items()}, rows


liwc, lrows = pooled(LIWC)
print('LIWC metrics:', sorted({k[2] for k in liwc}))
print('models/languages:', sorted({r['model'] for r in lrows}), sorted({r['language'] for r in lrows}))
top = sorted(liwc.items(), key=lambda kv: -abs(kv[1][0]))[:25]
print('--- LIWC top |gap| (SD)')
for (f, c, m), (g, cells, up, dn) in top:
    print(f'{f:22s} | {c:70s} | {m:22s} {g:+.3f}  sig+ {up} sig- {dn} /{cells}')
print('--- LIWC most consistent')
cons = sorted(liwc.items(), key=lambda kv: -max(kv[1][2], kv[1][3]))[:20]
for (f, c, m), (g, cells, up, dn) in cons:
    print(f'{f:22s} | {c:70s} | {m:22s} {g:+.3f}  sig+ {up} sig- {dn} /{cells}')
groups = defaultdict(list)
for (f, c, m), v in liwc.items():
    groups[m].append(abs(v[0]))
print('--- LIWC mean |gap| per group')
for m, v in sorted(groups.items(), key=lambda kv: -sum(kv[1]) / len(kv[1])):
    print(f'{m:22s} {sum(v) / len(v):.3f}')

sad, srows = pooled(SAD)
print('SADCAT metrics:', sorted({k[2] for k in sad}))
print('models/languages:', sorted({r['model'] for r in srows}), sorted({r['language'] for r in srows}))
cats = sorted({(k[0], k[1]) for k in sad})
out = []
for f, c in cats:
    w = sad.get((f, c, 'Warmth direction')); comp = sad.get((f, c, 'Competence direction'))
    wd = sad.get((f, c, 'Warmth density')); cd = sad.get((f, c, 'Competence density'))
    out.append({'field': f, 'category': c, 'warmth_dir': w and round(w[0], 3), 'comp_dir': comp and round(comp[0], 3),
                'warmth_den': wd and round(wd[0], 3), 'comp_den': cd and round(cd[0], 3),
                'sig_w': w and (w[2], w[3]), 'sig_c': comp and (comp[2], comp[3])})
print('--- SADCAT (delta, pooled)')
for o in out:
    print(json.dumps(o))
json.dump({'liwc': {'|'.join(k): v for k, v in liwc.items()}, 'sadcat': out}, open('slide13_numbers.json', 'w'), indent=1)
