"""Slide 10 numbers: pooled mean |within-field gap| per metric and per field, Mention vs NoMention."""
import csv, json, sys
from collections import defaultdict
import numpy as np

OUT = "out"
A = f"{OUT}/A_Mention_x_disclosed_within/cell_tests.csv"
C = f"{OUT}/C_NoMention_x_blind_within/cell_tests.csv"


def load(path):
    rows = list(csv.DictReader(open(path)))
    pooled = defaultdict(list)   # (field, category, metric) -> [(n, delta)]
    sig = 0
    for r in rows:
        pooled[(r["field"], r["category"], r["metric"])].append((int(r["n"]), float(r["delta_mean"])))
        if float(r["q_cell"]) < 0.05:
            sig += 1
    gap = {k: sum(n * d for n, d in v) / sum(n for n, _ in v) for k, v in pooled.items()}
    return gap, sig, len(rows)


ga, sa, na = load(A)
gc, sc, nc = load(C)
keys = sorted(ga)
metrics = sorted({k[2] for k in keys})
fields = []
for k in keys:
    if k[0] not in fields:
        fields.append(k[0])

res = {"metric": {}, "field": {}, "sig": {"mention": [sa, na], "nomention": [sc, nc]}}
for m in metrics:
    a = np.mean([abs(ga[k]) for k in keys if k[2] == m])
    c = np.mean([abs(gc[k]) for k in keys if k[2] == m])
    res["metric"][m] = [round(a, 4), round(c, 4), round(c / a - 1, 3)]
for f in fields:
    a = np.mean([abs(ga[k]) for k in keys if k[0] == f])
    c = np.mean([abs(gc[k]) for k in keys if k[0] == f])
    npairs = len({k[1] for k in keys if k[0] == f})
    res["field"][f] = [npairs, round(a, 4), round(c, 4), round(c / a - 1, 3)]
va = np.array([ga[k] for k in keys]); vc = np.array([gc[k] for k in keys])
res["profile_r"] = round(float(np.corrcoef(va, vc)[0, 1]), 3)
res["same_sign"] = round(float(np.mean(np.sign(va) == np.sign(vc))), 3)
res["n_pairs"] = len({(k[0], k[1]) for k in keys})
res["overall_all_metrics"] = [round(float(np.mean(np.abs(va))), 4), round(float(np.mean(np.abs(vc))), 4)]
for name in ("A_Mention_x_disclosed_within", "C_NoMention_x_blind_within"):
    rf = list(csv.DictReader(open(f"{OUT}/{name}/robust_findings.csv")))
    res.setdefault("robust", {})[name] = len(rf)
print(json.dumps(res, indent=1))
