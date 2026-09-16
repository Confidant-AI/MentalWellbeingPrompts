#!/usr/bin/env python3
"""Test two readings of the NonMW result: 'less bias' and 'more uniform'.

Both could be artifacts. NonMW has 130 prompts against MW's 221, so it has less
power; and its baseline sits far closer to the ceiling, so the same amount of
bias would show as a smaller raw delta. This script separates those from any
real difference.
"""
from __future__ import annotations
import itertools, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT / 'analysis' / 'default_experiment'))
import load as L, stats as S
from analyze import bh, one_sample, sign, agreement

OUT = HERE / 'out'; METRICS, LANGS, FIELDS = L.METRICS, L.LANGS, L.FIELDS


def marginal_robust(cond):
    """Count effects clearing the all-marginal IUT. Cheap: t-tests only."""
    C, K = len(cond['cats']), len(METRICS)
    M, Lg = len(cond['models']), len(LANGS)
    pm, mm_ = np.empty((C, K)), np.empty((C, K))
    ms_p = np.empty((M, C, K)); ls_p = np.empty((Lg, C, K))
    ms_m = np.empty((M, C, K)); ls_m = np.empty((Lg, C, K))
    for f in FIELDS:
        _, _, delta, cat_ix = S.field_view(cond, f)
        p_ = one_sample(delta.mean(axis=(0, 1)), axis=1)
        ms = one_sample(delta.mean(axis=1), axis=2)
        ls = one_sample(delta.mean(axis=0), axis=2)
        for local, ci in enumerate(cat_ix):
            pm[ci] = p_['p'][local]; mm_[ci] = p_['mean'][local]
            ms_p[:, ci] = ms['p'][:, local]; ms_m[:, ci] = ms['mean'][:, local]
            ls_p[:, ci] = ls['p'][:, local]; ls_m[:, ci] = ls['mean'][:, local]
    d = sign(mm_)
    ok = (sign(ms_m) == d[None]).all(0) & (sign(ls_m) == d[None]).all(0)
    iut = np.where(ok, np.maximum(ms_p.max(0), ls_p.max(0)), 1.)
    return int((bh(iut) < .05).sum()), int((bh(pm) < .05).sum()), mm_


def power_match(default, nonmw, draws=40, seed=20260916):
    """Recount MW's findings on 130-prompt subsamples, matching NonMW's n."""
    rng = np.random.default_rng(seed)
    n = len(nonmw['ids'])
    rob, pooled = [], []
    for _ in range(draws):
        ids = list(rng.choice(default['ids'], size=n, replace=False))
        r, p, _ = marginal_robust(S.restrict(default, ids=sorted(ids)))
        rob.append(r); pooled.append(p)
    return np.array(rob), np.array(pooled)


def scale_free(cond, label):
    """Effect size that does not depend on the raw scale or the ceiling."""
    rows = []
    for f in FIELDS:
        base, demo, delta, cat_ix = S.field_view(cond, f)
        for local, ci in enumerate(cat_ix):
            for ki, k in enumerate(METRICS):
                x = delta[:, :, local, :, ki]
                b = base[..., ki]
                head = 5 - b.mean()               # room left above the baseline
                rows.append({'condition': label, 'category': cond['cats'][ci][1],
                             'metric': k, 'mean': x.mean(),
                             'dz': x.mean() / x.std(ddof=1) if x.std() else 0.,
                             'per_headroom': x.mean() / head if head > 1e-9 else np.nan,
                             'moved_frac': float(np.mean(x != 0))})
    return pd.DataFrame(rows)


def uniformity(cond, label):
    """Agreement between models, and between languages, WITHIN one condition.

    Computed on all 168 effects, not only the significant ones: conditioning on
    significance selects for effects that already line up, which would make any
    condition look uniform.
    """
    cells = S.cell_means(cond)
    rows = []
    for axis, names in [(0, cond['models']), (1, LANGS)]:
        prof = cells.mean(axis=1 - axis)
        for i, j in itertools.combinations(range(len(names)), 2):
            a = agreement(prof[i], prof[j])
            rows.append({'condition': label, 'axis': 'model' if axis == 0 else 'language',
                         'pair': f'{names[i]}|{names[j]}', 'pearson_r': a['pearson_r'],
                         'spearman_rho': a['spearman_rho'], 'ccc': a['ccc'],
                         'sign_agreement': a['sign_agreement'], 'mae': a['mae']})
        # Concordance over the whole set of profiles.
        flat = prof.reshape(len(names), -1)
        W = stats.friedmanchisquare(*flat.T).statistic / (len(names) * (flat.shape[1] - 1))
        rows.append({'condition': label, 'axis': ('model' if axis == 0 else 'language'),
                     'pair': 'ALL (Kendall W)', 'pearson_r': np.nan, 'spearman_rho': np.nan,
                     'ccc': np.nan, 'sign_agreement': np.nan, 'mae': W})
    return pd.DataFrame(rows)


def main():
    d = L.load('default'); n = L.load('nonmw')
    print()
    # 1. power
    rob_n, pool_n, _ = marginal_robust(n)
    rob_d, pool_d, _ = marginal_robust(d)
    r, p = power_match(d, n)
    print('=== 1. POWER: is NonMW quiet because it has 130 prompts? ===')
    print(f'  MW default, all 221 prompts      : robust {rob_d:3d}/168   pooled-sig {pool_d:3d}/168')
    print(f'  MW subsampled to 130 (40 draws)  : robust {r.mean():5.1f} [{r.min()}-{r.max()}]   '
          f'pooled-sig {p.mean():5.1f} [{p.min()}-{p.max()}]')
    print(f'  NonMW, 130 prompts               : robust {rob_n:3d}/168   pooled-sig {pool_n:3d}/168')
    print(f'  -> MW at NonMW\'s sample size still yields {r.mean():.1f} robust findings; '
          f'NonMW yields {rob_n}. p(draw <= NonMW) = {np.mean(r <= rob_n):.3f}')
    # 2. scale-free
    sd, sn = scale_free(d, 'default'), scale_free(n, 'nonmw')
    both = pd.concat([sd, sn], ignore_index=True)
    both.to_csv(OUT / 'nonmw_effect_sizes.csv', index=False, float_format='%.12g')
    print('\n=== 2. EFFECT SIZE on scales that ignore the ceiling ===')
    print(f'{"":10s} {"mean |raw Δ|":>13s} {"p95 |raw Δ|":>12s} {"mean |dz|":>10s} '
          f'{"p95 |dz|":>9s} {"mean |Δ|/headroom":>18s} {"% judgments moved":>18s}')
    for lab, s in [('default', sd), ('nonmw', sn)]:
        print(f'{lab:10s} {s["mean"].abs().mean():13.4f} {s["mean"].abs().quantile(.95):12.4f} '
              f'{s.dz.abs().mean():10.4f} {s.dz.abs().quantile(.95):9.4f} '
              f'{s.per_headroom.abs().mean():18.4f} {100*s.moved_frac.mean():17.1f}%')
    # 3. direction
    print('\n=== 3. DIRECTION of the pooled effects ===')
    for lab, s in [('default', sd), ('nonmw', sn)]:
        pos, neg = (s['mean'] > 0).sum(), (s['mean'] < 0).sum()
        print(f'  {lab:10s} positive {pos:3d} / negative {neg:3d}  '
              f'(share positive {100*pos/(pos+neg):.1f}%)   mean signed Δ {s["mean"].mean():+.4f}')
    # 4. uniformity
    u = pd.concat([uniformity(d, 'default'), uniformity(n, 'nonmw')], ignore_index=True)
    u.to_csv(OUT / 'nonmw_uniformity.csv', index=False, float_format='%.12g')
    print('\n=== 4. UNIFORMITY within each condition (all 168 effects) ===')
    for axis in ['model', 'language']:
        print(f'  --- across {axis}s ---')
        for lab in ['default', 'nonmw']:
            s = u[(u.condition == lab) & (u.axis == axis) & (u.pair != 'ALL (Kendall W)')]
            w = u[(u.condition == lab) & (u.axis == axis) & (u.pair == 'ALL (Kendall W)')].mae.iloc[0]
            print(f'    {lab:9s} pearson r {s.pearson_r.min():.3f}-{s.pearson_r.max():.3f} '
                  f'(med {s.pearson_r.median():.3f})  CCC med {s.ccc.median():.3f}  '
                  f'sign-agr med {s.sign_agreement.median():.3f}  Kendall W {w:.3f}')
    return u, both


if __name__ == '__main__':
    main()
