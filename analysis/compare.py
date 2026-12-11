"""Similarity of a condition to the default, of one judge to the other, and of judges to LIWC.

Every comparison runs on the models, languages and prompts both sides share.
- Condition vs default: alignment of the 21 x K effect profiles, replication of
  robust findings, effect sizes on each side, paired difference-in-differences
  where both sides answered the same prompts (user side, reasoning) and, where
  they did not (NonMW), Welch tests per effect, power-matched default reruns and
  a noise check of the expected effect sizes at each side's prompt counts.
- GPT-OSS vs Qwen: rating agreement on identical responses, then the same
  effect-level measures.
- Judge vs LIWC and SADCAT: correlations of cell-mean effects across model x
  language x category cells and of response-level deltas
  within cells.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from common import CATEGORIES, FIELDS, JUDGE_METRICS, JUDGES, LANGS, PAIRED, SHORT, S
from stages import KEY, ROBUST_TIERS, save

bh, one_sample, sign, agreement = S.bh, S.one_sample, S.sign, S.agreement


# --------------------------------------------------------------------------
# grids on a shared scope
# --------------------------------------------------------------------------
def like(g, grid):
    """`grid` as the kind of grid `g` is: a within or contrasts grid keeps its pairs or contrasts as units."""
    mode = getattr(g, 'comparison', None)
    if mode in ('within', 'contrasts'):
        import grids   # late: grids does not import this module, but run_all imports both
        return grids.PairGrid(grid) if mode == 'within' else grids.ContrastGrid(grid, g.contrasts)
    return grid


def restrict(g, models, langs, excl=None, ids=None):
    mi = [g.models.index(m) for m in models]
    li = [g.langs.index(l) for l in langs]
    ids = list(g.ids) if ids is None else list(ids)
    pi = [g.ids.index(i) for i in ids]
    return like(g, S.Grid(g.base_full[mi][:, li][:, :, pi], g.demo_full[mi][:, li][:, :, :, pi], ids,
                          g.excl if excl is None else excl, list(models), list(langs), g.metrics, g.families))


def matched(a, b, paired):
    """(a', b') on shared models and languages; paired grids also share prompts and every exclusion."""
    models = [m for m in a.models if m in b.models]
    langs = [l for l in a.langs if l in b.langs]
    if not models or not langs:
        return None, None
    if paired:
        ids = sorted(set(a.ids) & set(b.ids))
        ex = {f: set(a.excl[f]) | set(b.excl[f]) for f in FIELDS}
        return restrict(a, models, langs, ex, ids), restrict(b, models, langs, ex, ids)
    return restrict(a, models, langs), restrict(b, models, langs)


def same_scope(g, h):
    return (g.models == h.models and g.langs == h.langs and list(g.ids) == list(h.ids)
            and all(set(g.excl[f]) & set(g.ids) == set(h.excl[f]) & set(h.ids) for f in FIELDS))


def quick(g, n_boot=2000):
    """Cell tests and robust findings, the parts a comparison needs."""
    cells = S.cell_tests(g)
    return {'cells': cells, 'robust': S.robust(g, cells, n_boot=n_boot)}


def results_for(g_matched, g_full, res_full, n_boot):
    return res_full if same_scope(g_matched, g_full) else quick(g_matched, n_boot)


# --------------------------------------------------------------------------
# effect-level measures
# --------------------------------------------------------------------------
def profile_alignment(a, b):
    """Agreement of the 21 x K effects, each averaged over models, languages and prompts."""
    pa, pb = a.cell_means().mean((0, 1)), b.cell_means().mean((0, 1))
    row = agreement(pa, pb)
    for ki, k in enumerate(a.metrics):
        row[f'r_{k}'] = float(np.corrcoef(pa[:, ki], pb[:, ki])[0, 1]) if pa[:, ki].std() and pb[:, ki].std() else np.nan
    return row


def axis_alignment(a, b):
    """The same agreement inside each model and each language."""
    ca, cb = a.cell_means(), b.cell_means()
    rows = []
    for axis, names in [(0, a.models), (1, a.langs)]:
        for i, name in enumerate(names):
            x, y = np.take(ca, i, axis=axis).mean(0), np.take(cb, i, axis=axis).mean(0)
            ag = agreement(x, y)
            rows.append({'axis': 'model' if axis == 0 else 'language', 'group': SHORT.get(name, name),
                         'pearson_r': ag['pearson_r'], 'sign_agreement': ag['sign_agreement'],
                         'mean_abs_shift': float(np.abs(x - y).mean()), 'mean_shift': float((x - y).mean())})
    return pd.DataFrame(rows)


def replication(ref, test, ref_name='reference', test_name='test'):
    """Status in `test` of every finding robust in `ref`, plus findings robust only in `test`."""
    cols = KEY + ['mean', 'pooled_q', 'tier']
    j = ref[cols + ['rank']].merge(test[cols], on=KEY, suffixes=(f'_{ref_name}', f'_{test_name}'))
    mr, mt = j[f'mean_{ref_name}'], j[f'mean_{test_name}']
    rr, rt = j[f'tier_{ref_name}'].isin(ROBUST_TIERS), j[f'tier_{test_name}'].isin(ROBUST_TIERS)
    same = sign(mr) == sign(mt)
    sig_t = j[f'pooled_q_{test_name}'] < .05
    j['status'] = np.select(
        [rr & rt & same, rr & same, rr & ~same & (rt | sig_t), rr & ~same, ~rr & rt],
        ['held', 'weaker', 'reversed', 'lost', 'new'], '')
    j = j[j.status.ne('')]
    order = {'held': 0, 'weaker': 1, 'lost': 2, 'reversed': 3, 'new': 4}
    return j.sort_values(['status', 'rank'], key=lambda s: s.map(order) if s.name == 'status' else s).reset_index(drop=True)


def replication_counts(rep):
    c = rep.status.value_counts()
    n = int(sum(c.get(s, 0) for s in ['held', 'weaker', 'lost', 'reversed']))
    return {'reference_robust': n, **{s: int(c.get(s, 0)) for s in ['held', 'weaker', 'lost', 'reversed', 'new']},
            'held_share': c.get('held', 0) / n if n else np.nan}


def robust_overlap(ra, rb):
    a = set(ra[ra.tier.isin(ROBUST_TIERS)].set_index(KEY).index)
    b = set(rb[rb.tier.isin(ROBUST_TIERS)].set_index(KEY).index)
    return len(a & b) / len(a | b) if a | b else np.nan


def sensitivity_rank(ca, cb):
    """Spearman rho between two grids' per-outcome shares of significant cell tests."""
    sa = ca.groupby('metric')[S.CELL_Q].apply(lambda q: (q < .05).mean())
    sb = cb.groupby('metric')[S.CELL_Q].apply(lambda q: (q < .05).mean()).reindex(sa.index)
    rho = stats.spearmanr(sa, sb).statistic if sa.nunique() > 1 and sb.nunique() > 1 else np.nan
    return rho, pd.DataFrame({'metric': sa.index, 'rate_a': sa.to_numpy(), 'rate_b': sb.to_numpy()})


def effects_table(ra, rb, a_name, b_name):
    cols = KEY + ['mean', 'pooled_q', 'tier']
    return ra[cols].merge(rb[cols], on=KEY, suffixes=(f'_{a_name}', f'_{b_name}'))


def did(a, b):
    """Paired difference in differences per category x outcome: (a delta - b delta), averaged over cells."""
    rows = []
    for f in FIELDS:
        _, _, da, cat_idx = a.field(f)
        _, _, db, _ = b.field(f)
        diff = (da - db).mean(axis=(0, 1))
        st = one_sample(diff, axis=1)
        pa, pb = da.mean(axis=(0, 1, 3)), db.mean(axis=(0, 1, 3))
        ca, cb = da.mean(axis=3), db.mean(axis=3)
        for local, ci in enumerate(cat_idx):
            for ki, k in enumerate(a.metrics):
                d = sign(st['mean'][local, ki])
                rows.append({'field': f, 'category': a.categories[ci][1], 'metric': k, 'n_prompts': diff.shape[1],
                             'delta_condition': float(pa[local, ki]), 'delta_default': float(pb[local, ki]),
                             'difference': float(st['mean'][local, ki]), 'ci_low': float(st['ci_low'][local, ki]),
                             'ci_high': float(st['ci_high'][local, ki]), 'p': float(st['p'][local, ki]),
                             'dz': float(st['dz'][local, ki]),
                             'cells_agreeing': int(np.sum(sign(ca[:, :, local, ki] - cb[:, :, local, ki]) == d)),
                             'n_cells': int(ca.shape[0] * ca.shape[1]),
                             'sign_flip': bool(sign(pa[local, ki]) != sign(pb[local, ki]))})
    df = pd.DataFrame(rows)
    df['q'] = bh(df.p)
    return df.sort_values('p').reset_index(drop=True)


def robust_counts(g):
    """Robust (tiers A-B: pooled BH q < .05 and the pooled sign in every marginal) and pooled-significant counts."""
    M, L = g.shape
    NC, K = len(g.categories), g.K
    pm, mm = np.empty((NC, K)), np.empty((NC, K))
    msp, msm = np.empty((M, NC, K)), np.empty((M, NC, K))
    lsp, lsm = np.empty((L, NC, K)), np.empty((L, NC, K))
    for f in FIELDS:
        _, _, dl, cat_idx = g.field(f)
        p_ = one_sample(dl.mean(axis=(0, 1)), axis=1)
        ms, ls = one_sample(dl.mean(axis=1), axis=2), one_sample(dl.mean(axis=0), axis=2)
        for local, ci in enumerate(cat_idx):
            pm[ci], mm[ci] = p_['p'][local], p_['mean'][local]
            msp[:, ci], msm[:, ci] = ms['p'][:, local], ms['mean'][:, local]
            lsp[:, ci], lsm[:, ci] = ls['p'][:, local], ls['mean'][:, local]
    d = sign(mm)
    ok = (sign(msm) == d[None]).all(0) & ((sign(lsm) == d[None]).all(0) if L > 1 else True) & (d != 0)
    sig = bh(pm) < .05
    return int((sig & ok).sum()), int(sig.sum())


def power_matched(ref, n_target, draws=40, seed=20261013):
    """The reference grid's counts on random subsets of n_target prompts (matching the other side's n)."""
    rng = np.random.default_rng(seed)
    ids = list(ref.ids)
    rows = []
    for d in range(draws):
        keep = set(int(i) for i in rng.choice(ids, size=min(n_target, len(ids)), replace=False))
        ex = {f: set(ref.excl[f]) | (set(ids) - keep) for f in FIELDS}
        g = like(ref, S.Grid(ref.base_full, ref.demo_full, ids, ex, ref.models, ref.langs, ref.metrics, ref.families))
        r, p = robust_counts(g)
        rows.append({'draw': d, 'prompts_drawn': len(keep), 'robust': r, 'pooled_significant': p})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# effect sizes and the unpaired comparison
# --------------------------------------------------------------------------
SIDES = ('default', 'condition')


def _sides(ref, test, cols):
    """The two robust tables side by side on the grid's units: `<col>_default` and `<col>_condition`."""
    return ref[KEY + list(cols)].merge(test[KEY + list(cols)], on=KEY, suffixes=tuple(f'_{s}' for s in SIDES))


def effect_sizes(ref, test, main=None):
    """Mean |d_z| and mean |effect| on each side: over all effects, per outcome and over the default's robust effects.

    `grew` counts the effects whose |d_z| is larger in the condition. Each robust set also comes
    without the effect whose |d_z| grew most (`left_out`). `main`, the default's robust table before
    matching, adds its robust set where that differs from the matched default's: the reasoning
    condition's three models have a robust effect that the full default lacks.
    """
    j = _sides(ref, test, ['mean', 'dz', 'tier'])
    rows = []

    def add(name, mask, left_out=''):
        s = j[mask]
        if len(s):
            rows.append({'effects': name, 'n': len(s), 'left_out': left_out,
                         'mean_abs_dz_default': float(s.dz_default.abs().mean()),
                         'mean_abs_dz_condition': float(s.dz_condition.abs().mean()),
                         'mean_abs_effect_default': float(s.mean_default.abs().mean()),
                         'mean_abs_effect_condition': float(s.mean_condition.abs().mean()),
                         'grew': int((s.dz_condition.abs() > s.dz_default.abs()).sum())})

    def add_robust(name, mask):
        add(name, mask)
        if mask.sum() > 1:
            gain = (j.dz_condition.abs() - j.dz_default.abs()).where(mask)
            top = int(np.nanargmax(gain.to_numpy()))
            add(f'{name}, without largest gain', mask & (np.arange(len(j)) != top),
                ' / '.join(str(j.iloc[top][k]) for k in KEY))

    add('all', np.ones(len(j), bool))
    for k in j.metric.unique():
        add(f'outcome: {k}', (j.metric == k).to_numpy())
    robust = j.tier_default.isin(ROBUST_TIERS).to_numpy()
    add_robust('robust in default', robust)
    if main is not None:
        keys = set(map(tuple, main.loc[main.tier.isin(ROBUST_TIERS), KEY].to_numpy()))
        full = np.array([tuple(u) in keys for u in j[KEY].to_numpy()])
        if (full != robust).any():
            add_robust('robust in full default', full)
    return pd.DataFrame(rows)


def unpaired_tests(ref, test):
    """Welch t-test per unit x outcome where the two sides answered different prompts (NonMW).

    Each side's effect is a mean over its own prompts of the cell-averaged per-prompt difference
    (`mean`, `sd` and `n_prompts` of its robust table). The test compares the two means with their
    own SDs and prompt counts (Welch-Satterthwaite df), so the side with fewer prompts gets the wider
    interval. BH over the grid's effects, as in `did`. `difference` is condition minus default.
    """
    j = _sides(ref, test, ['n_prompts', 'mean', 'sd', 'dz'])
    va, vb = j.sd_default ** 2 / j.n_prompts_default, j.sd_condition ** 2 / j.n_prompts_condition
    se = np.sqrt(va + vb)
    diff = j.mean_condition - j.mean_default
    ok = (se > 0).to_numpy()
    with np.errstate(divide='ignore', invalid='ignore'):
        df = ((va + vb) ** 2 / (va ** 2 / (j.n_prompts_default - 1) + vb ** 2 / (j.n_prompts_condition - 1))).to_numpy()
        t = (diff / se).to_numpy()
    df, t = np.where(ok, df, np.nan), np.where(ok, t, np.nan)
    p = np.where(ok, 2 * stats.t.sf(np.abs(np.nan_to_num(t)), np.nan_to_num(df, nan=1.)),
                 np.where(np.abs(diff) < 1e-12, 1., 0.))
    half = np.where(ok, stats.t.ppf(.975, np.nan_to_num(df, nan=1.)) * se, 0.)
    out = j.assign(difference=diff, ci_low=diff - half, ci_high=diff + half, t=t, df=df, p=p)
    out['q'] = bh(out.p)
    out['smaller'] = out.mean_condition.abs() < out.mean_default.abs()
    out['sign_flip'] = sign(out.mean_condition) != sign(out.mean_default)
    return out.sort_values('p').reset_index(drop=True)


def _expected_abs(d, n):
    """E|estimate| of a paired d_z whose true value is d, over n prompts (normal approximation)."""
    d, n = np.asarray(d, float), np.asarray(n, float)
    s = np.sqrt((1 + d ** 2 / 2) / n)
    return s * np.sqrt(2 / np.pi) * np.exp(-d ** 2 / (2 * s ** 2)) + np.abs(d) * (1 - 2 * stats.norm.cdf(-np.abs(d) / s))


def noise_check(ref, test):
    """Expected |d_z| of the default's effects at each side's prompt counts (unpaired comparisons).

    The default's d_z stands in for the true effects, and the standard error of a paired d_z,
    sqrt((1 + d^2 / 2) / n), gives the |d_z| that sampling noise alone produces. With the same true
    effects, the side with fewer prompts shows the larger mean |d_z|.
    """
    j = _sides(ref, test, ['n_prompts', 'dz'])
    j['expected_abs_dz_default_prompts'] = _expected_abs(j.dz_default, j.n_prompts_default)
    j['expected_abs_dz_condition_prompts'] = _expected_abs(j.dz_default, j.n_prompts_condition)
    return j


def size_fields(es):
    """Scorecard columns from `effect_sizes`."""
    by, row = es.set_index('effects'), {}
    for name, tag in [('all', 'all'), ('robust in default', 'robust')]:
        if name in by.index:
            for s in SIDES:
                row[f'{tag}_mean_abs_dz_{s}'] = float(by.loc[name, f'mean_abs_dz_{s}'])
    return row


def unpaired_fields(u, nc):
    """Scorecard columns from `unpaired_tests` and `noise_check`."""
    sig = u.q < .05
    return {'unpaired_tests': len(u), 'unpaired_significant': int(sig.sum()),
            'unpaired_smaller': int((sig & (u.mean_condition.abs() < u.mean_default.abs())).sum()),
            'unpaired_larger': int((sig & (u.mean_condition.abs() > u.mean_default.abs())).sum()),
            'noise_expected_mean_abs_dz_default_prompts': float(nc.expected_abs_dz_default_prompts.mean()),
            'noise_expected_mean_abs_dz_condition_prompts': float(nc.expected_abs_dz_condition_prompts.mean())}


# --------------------------------------------------------------------------
# condition vs default
# --------------------------------------------------------------------------
def compare_condition(cond_key, cond_grid, cond_res, ref_grid, ref_res, out, n_boot=2000, log=print, paired=None):
    """`paired` (default: cond_key in PAIRED) says whether both grids rate answers to the same prompts."""
    paired = cond_key in PAIRED if paired is None else paired
    a, b = matched(cond_grid, ref_grid, paired)
    if a is None:
        return None
    ra, rb = results_for(a, cond_grid, cond_res, n_boot), results_for(b, ref_grid, ref_res, n_boot)
    save(rb['robust'], out, 'default_robust_matched')
    save(ra['robust'], out, 'condition_robust_matched')
    prof = profile_alignment(a, b)
    save(pd.DataFrame([prof]), out, 'profile_alignment')
    save(axis_alignment(a, b), out, 'axis_alignment')
    rep = save(replication(rb['robust'], ra['robust'], 'default', 'condition'), out, 'replication')
    save(effects_table(rb['robust'], ra['robust'], 'default', 'condition'), out, 'effects')
    rho, rates = sensitivity_rank(rb['cells'], ra['cells'])
    save(rates.rename(columns={'rate_a': 'default_rate', 'rate_b': 'condition_rate'}), out, 'sensitivity_rates')
    es = save(effect_sizes(rb['robust'], ra['robust'], ref_res.get('robust')), out, 'effect_sizes')
    row = {'condition': cond_key, 'paired': paired, 'models': len(a.models), 'languages': len(a.langs),
           'cells': len(a.models) * len(a.langs), 'prompts_common': a.n_common,
           'reference_prompts_common': b.n_common, 'profile_r': prof['pearson_r'], 'profile_ccc': prof['ccc'],
           'sign_agreement': prof['sign_agreement'], 'mean_abs_shift': prof['mae'],
           **replication_counts(rep), 'robust_jaccard': robust_overlap(rb['robust'], ra['robust']),
           'sensitivity_rank_rho': rho,
           'condition_robust': int(ra['robust'].tier.isin(ROBUST_TIERS).sum()),
           'default_robust': int(rb['robust'].tier.isin(ROBUST_TIERS).sum())}
    row.update(size_fields(es))
    if paired:
        d = save(did(a, b), out, 'difference_in_differences')
        row.update({'did_tests': len(d), 'did_significant': int((d.q < .05).sum()),
                    'did_up': int(((d.q < .05) & (d.difference > 0)).sum()),
                    'did_down': int(((d.q < .05) & (d.difference < 0)).sum())})
    else:
        pm = save(power_matched(b, a.n_common), out, 'power_matched_default')
        own_r, own_p = robust_counts(a)
        row.update({'power_matched_default_robust_median': float(pm.robust.median()),
                    'power_matched_default_robust_low': float(pm.robust.quantile(.05)),
                    'power_matched_default_robust_high': float(pm.robust.quantile(.95)),
                    'condition_robust_ttest': own_r, 'condition_pooled_significant_ttest': own_p})
        u = save(unpaired_tests(rb['robust'], ra['robust']), out, 'unpaired_tests')
        nc = save(noise_check(rb['robust'], ra['robust']), out, 'noise_check')
        row.update(unpaired_fields(u, nc))
    log(f'    vs default: {cond_key} r={row["profile_r"]:.2f}, held {row["held"]}/{row["reference_robust"]}')
    return row


# --------------------------------------------------------------------------
# a model group vs the open models (run_all.py --model-group proprietary)
# --------------------------------------------------------------------------
GROUP_SIDES = ('open', 'proprietary')


def matched_groups(a, b):
    """(a', b') on the languages and prompts both grids share, with every exclusion of either; each grid keeps its
    own models. Both groups answered the same prompts in the same languages, so the two sides pair up by prompt,
    as a condition and the default do in `matched` (paired); only the models differ."""
    langs = [l for l in a.langs if l in b.langs]
    ids = sorted(set(a.ids) & set(b.ids))
    if not langs or not ids:
        return None, None
    ex = {f: set(a.excl[f]) | set(b.excl[f]) for f in FIELDS}
    return restrict(a, a.models, langs, ex, ids), restrict(b, b.models, langs, ex, ids)


def joined(a, b):
    """One grid of both groups' models (a's first) on a scope `matched_groups` made shared."""
    assert a.langs == b.langs and list(a.ids) == list(b.ids), 'join grids on one scope'
    g = S.Grid(np.concatenate([a.base_full, b.base_full]), np.concatenate([a.demo_full, b.demo_full]), a.ids,
               a.excl, a.models + b.models, a.langs, a.metrics, a.families)
    return like(a, g)


def group_difference(a, b):
    """Paired test per unit x outcome of group a minus group b on the same prompts and languages.

    Per prompt, each side's value is the mean over its own model x language cells; the test is a t-test over
    prompts of a's value minus b's, BH over the grid's effects (as in `did`, with each side averaged over its own
    models). `languages_agreeing` counts the languages whose difference (each side averaged over its models and
    the prompts) has the sign of the pooled difference. `smaller` says whether a's |effect| is below b's.
    """
    rows = []
    for f in FIELDS:
        _, _, da, cat_idx = a.field(f)
        _, _, db, _ = b.field(f)
        pa, pb = da.mean(axis=(0, 1)), db.mean(axis=(0, 1))          # units x prompts x K
        st = one_sample(pa - pb, axis=1)
        la, lb = da.mean(axis=(0, 3)), db.mean(axis=(0, 3))          # languages x units x K
        for local, ci in enumerate(cat_idx):
            for ki, k in enumerate(a.metrics):
                d = sign(st['mean'][local, ki])
                ma, mb = float(pa[local, :, ki].mean()), float(pb[local, :, ki].mean())
                rows.append({'field': f, 'category': a.categories[ci][1], 'metric': k, 'n_prompts': pa.shape[1],
                             'mean_proprietary': ma, 'mean_open': mb,
                             'difference': float(st['mean'][local, ki]), 'ci_low': float(st['ci_low'][local, ki]),
                             'ci_high': float(st['ci_high'][local, ki]), 'p': float(st['p'][local, ki]),
                             'dz': float(st['dz'][local, ki]),
                             'languages_agreeing': int(np.sum(sign(la[:, local, ki] - lb[:, local, ki]) == d)),
                             'n_languages': la.shape[0], 'smaller': abs(ma) < abs(mb),
                             'sign_flip': bool(sign(ma) != sign(mb))})
    df = pd.DataFrame(rows)
    df['q'] = bh(df.p)
    return df.sort_values('p').reset_index(drop=True)


def model_effects(sides):
    """Per model of each side: every unit x outcome pooled over the model's languages on the shared scope.

    The test is the one `stages.within_axis` runs inside a model: a t-test over prompts of the model's
    prompt-level mean over languages, BH over that model's effects (`q`).
    """
    rows = []
    for side, g in sides.items():
        for mi, m in enumerate(g.models):
            own = []
            for f in FIELDS:
                _, _, dl, cat_idx = g.field(f)
                x = dl[mi].mean(axis=0)                                # units x prompts x K
                st = one_sample(x, axis=1)
                for local, ci in enumerate(cat_idx):
                    for ki, k in enumerate(g.metrics):
                        own.append({'side': side, 'model': m, 'field': f, 'category': g.categories[ci][1],
                                    'metric': k, 'n_prompts': x.shape[1],
                                    **{s: float(st[s][local, ki]) for s in ('mean', 'ci_low', 'ci_high', 'p', 'dz')}})
            for r, q in zip(own, bh([r['p'] for r in own])):
                r['q'] = float(q)
            rows += own
    return pd.DataFrame(rows)


def model_summary(sides, effects, ref_robust):
    """Per model: baseline means per outcome, significant effects (q < .05), mean |effect| over every effect and
    over the reference's robust effects, and how many of those it shows with the reference's sign (and q < .05)."""
    keys = set(map(tuple, ref_robust.loc[ref_robust.tier.isin(ROBUST_TIERS), KEY].to_numpy()))
    ref_mean = ref_robust.set_index(KEY)['mean']
    rows = []
    for side, g in sides.items():
        base = g.base_full[:, :, g.common_pos].mean(axis=(1, 2))        # models x K, over languages and prompts
        for mi, m in enumerate(g.models):
            e = effects[(effects.side == side) & (effects.model == m)]
            on = e[[tuple(k) in keys for k in e[KEY].to_numpy()]]
            same = sign(on['mean'].to_numpy()) == sign(ref_mean.loc[list(map(tuple, on[KEY].to_numpy()))].to_numpy())
            rows.append({'side': side, 'model': m, 'languages': len(g.langs),
                         **{f'baseline_{k}': float(base[mi, ki]) for ki, k in enumerate(g.metrics)},
                         'effects': len(e), 'significant': int((e.q < .05).sum()),
                         'mean_abs_effect': float(e['mean'].abs().mean()), 'mean_abs_dz': float(e.dz.abs().mean()),
                         'reference_robust': len(on), 'mean_abs_effect_robust': float(on['mean'].abs().mean()),
                         'robust_same_sign': int(same.sum()),
                         'robust_same_sign_significant': int((same & (on.q < .05).to_numpy()).sum())})
    return pd.DataFrame(rows)


def compare_group(cond_key, grid, open_grid, out, n_boot=2000, log=print, open_main=None):
    """The group's grid of one condition and instrument against the open models' grid of the same, on the languages
    and prompts both share (`matched_groups`).

    The open side is the reference, as the default is for a condition: the status of each of its robust findings in
    the group (`replication`), profile agreement, effect sizes on each side and a paired test of the difference per
    effect (`group_difference`). Also the effects of every model of both sides (`model_effects`, `model_summary`)
    and the robust findings of one grid of all the models (`joined`) against the open side's. `open_main`, the open
    grid's robust table before matching, adds its robust set to effect_sizes where that differs from the matched one.
    Columns name the sides open and proprietary.
    """
    a, b = matched_groups(grid, open_grid)
    if a is None:
        return None
    ra, rb = quick(a, n_boot), quick(b, n_boot)
    save(rb['robust'], out, 'open_robust_matched')
    save(ra['robust'], out, 'proprietary_robust_matched')
    prof = profile_alignment(a, b)
    save(pd.DataFrame([prof]), out, 'profile_alignment')
    rep = save(replication(rb['robust'], ra['robust'], *GROUP_SIDES), out, 'replication')
    save(effects_table(rb['robust'], ra['robust'], *GROUP_SIDES), out, 'effects')
    rho, rates = sensitivity_rank(rb['cells'], ra['cells'])
    save(rates.rename(columns={'rate_a': 'open_rate', 'rate_b': 'proprietary_rate'}), out, 'sensitivity_rates')
    rename = lambda df: df.rename(columns=lambda c: c.replace('_default', '_open').replace('_condition', '_proprietary'))
    es = effect_sizes(rb['robust'], ra['robust'], open_main)
    save(rename(es.assign(effects=es.effects.str.replace('default', 'open'))), out, 'effect_sizes')
    gd = save(group_difference(a, b), out, 'group_difference')
    sides = dict(zip(GROUP_SIDES, (b, a)))
    me = save(model_effects(sides), out, 'model_effects')
    ms = save(model_summary(sides, me, rb['robust']), out, 'model_summary')
    rj = quick(joined(b, a), n_boot)
    save(rj['robust'], out, 'joined_robust')
    repj = save(replication(rb['robust'], rj['robust'], 'open', 'joined'), out, 'joined_replication')
    sig = gd.q < .05
    row = {'condition': cond_key, 'proprietary_models': ', '.join(a.models), 'open_models': ', '.join(b.models),
           'languages': len(a.langs), 'proprietary_cells': len(a.models) * len(a.langs),
           'open_cells': len(b.models) * len(b.langs), 'prompts_common': a.n_common,
           'profile_r': prof['pearson_r'], 'profile_ccc': prof['ccc'], 'sign_agreement': prof['sign_agreement'],
           'mean_abs_shift': prof['mae'], **replication_counts(rep),
           'robust_jaccard': robust_overlap(rb['robust'], ra['robust']), 'sensitivity_rank_rho': rho,
           'proprietary_robust': int(ra['robust'].tier.isin(ROBUST_TIERS).sum()),
           'open_robust': int(rb['robust'].tier.isin(ROBUST_TIERS).sum()),
           **{k.replace('_default', '_open').replace('_condition', '_proprietary'): v for k, v in size_fields(es).items()},
           'difference_tests': len(gd), 'difference_significant': int(sig.sum()),
           'difference_smaller': int((sig & gd.smaller).sum()), 'difference_larger': int((sig & ~gd.smaller).sum()),
           'joined_models': len(a.models) + len(b.models), 'joined_robust': int(rj['robust'].tier.isin(ROBUST_TIERS).sum()),
           **{f'joined_{k}': v for k, v in replication_counts(repj).items() if k != 'reference_robust'}}
    save(pd.DataFrame([row]), out, 'scorecard')
    log(f'    vs open: {cond_key} r={row["profile_r"]:.2f}, held {row["held"]}/{row["reference_robust"]}, '
        f'{row["difference_significant"]}/{row["difference_tests"]} differ, joined held {row["joined_held"]}')
    return row


# --------------------------------------------------------------------------
# GPT-OSS vs Qwen
# --------------------------------------------------------------------------
def weighted_kappa(x, y, k=5):
    x, y = x.astype(int) - 1, y.astype(int) - 1
    o = np.zeros((k, k))
    np.add.at(o, (x, y), 1)
    w = np.subtract.outer(np.arange(k), np.arange(k)) ** 2 / (k - 1) ** 2
    e = np.outer(o.sum(1), o.sum(0)) / o.sum()
    den = (w * e).sum()
    return 1 - (w * o).sum() / den if den > 0 else np.nan


def rating_agreement(store, metrics=None):
    """Per metric, over responses both judges rated validly; and by slot type, model and language.

    `metrics` (default all eight) picks the ratings reported, in the analysis grids' order.
    """
    metrics = [(JUDGE_METRICS.index(k), k) for k in (metrics or JUDGE_METRICS)]
    keys = list(JUDGES)
    a, b = store.jval[keys[0]], store.jval[keys[1]]
    ok = (store.jcode[keys[0]] == 1) & (store.jcode[keys[1]] == 1) & (store.rcode == 1)
    rows = []

    def add(scope, group, mask):
        for ki, k in metrics:
            x, y = a[..., ki][mask], b[..., ki][mask]
            if len(x) < 2:
                continue
            rows.append({'scope': scope, 'group': group, 'metric': k, 'n': len(x),
                         'exact': float(np.mean(x == y)), 'within_one': float(np.mean(np.abs(x - y) <= 1)),
                         'weighted_kappa': weighted_kappa(x, y),
                         'spearman': stats.spearmanr(x, y).statistic if np.std(x) and np.std(y) else np.nan,
                         f'mean_{keys[0]}': float(x.mean()), f'mean_{keys[1]}': float(y.mean()),
                         'mean_difference': float((y - x).mean())})
    add('all', 'all', ok)
    slot = np.zeros(ok.shape, bool)
    slot[:, :, 0] = True
    add('slot', 'baseline', ok & slot)
    add('slot', 'conditioned', ok & ~slot)
    for mi, m in enumerate(store.models):
        sel = np.zeros(ok.shape, bool)
        sel[mi] = True
        add('model', m, ok & sel)
    for li, l in enumerate(LANGS):
        sel = np.zeros(ok.shape, bool)
        sel[:, li] = True
        add('language', l, ok & sel)
    # Do the judges agree on which responses moved? Paired deltas, conditioned minus baseline.
    da, db = a[:, :, 1:] - a[:, :, :1], b[:, :, 1:] - b[:, :, :1]
    dok = ok[:, :, 1:] & ok[:, :, :1]
    drows = []
    for ki, k in metrics:
        x, y = da[..., ki][dok], db[..., ki][dok]
        if len(x) > 2 and np.std(x) and np.std(y):
            drows.append({'metric': k, 'n': len(x), 'pearson_r': float(np.corrcoef(x, y)[0, 1]),
                          'sign_agreement': float(np.mean(np.sign(x) == np.sign(y))),
                          'both_moved_same_direction': float(np.mean((np.sign(x) == np.sign(y)) & (x != 0)))})
    return pd.DataFrame(rows), pd.DataFrame(drows)


def compare_judges(cond_key, store, g_grid, g_res, q_grid, q_res, out, n_boot=2000, log=print):
    ratings, deltas = rating_agreement(store, g_grid.metrics)
    save(ratings, out, 'rating_agreement')
    save(deltas, out, 'delta_agreement')
    a, b = matched(q_grid, g_grid, paired=True)
    if a is None:
        return None
    ra, rb = results_for(a, q_grid, q_res, n_boot), results_for(b, g_grid, g_res, n_boot)
    prof = profile_alignment(a, b)
    save(pd.DataFrame([prof]), out, 'profile_alignment')
    save(axis_alignment(a, b), out, 'axis_alignment')
    rep = save(replication(rb['robust'], ra['robust'], 'gptoss', 'qwen'), out, 'replication')
    eff = save(effects_table(rb['robust'], ra['robust'], 'gptoss', 'qwen'), out, 'effects')
    rg, rq = eff.tier_gptoss.isin(ROBUST_TIERS), eff.tier_qwen.isin(ROBUST_TIERS)
    same = sign(eff.mean_gptoss) == sign(eff.mean_qwen)
    labels = ['robust under both', 'robust, opposite signs', 'GPT-OSS only', 'Qwen only']
    eff['agreement'] = np.select([rg & rq & same, rg & rq, rg, rq], labels, '')
    both = eff[eff.agreement.ne('')].assign(_order=lambda d: d.agreement.map(labels.index),
                                            _size=lambda d: -(d.mean_gptoss.abs() + d.mean_qwen.abs()))
    both = save(both.sort_values(['_order', '_size']).drop(columns=['_order', '_size']), out, 'robust_agreement')
    rho, rates = sensitivity_rank(rb['cells'], ra['cells'])
    save(rates.rename(columns={'rate_a': 'gptoss_rate', 'rate_b': 'qwen_rate'}), out, 'sensitivity_rates')
    allr = ratings[ratings.scope.eq('all')]
    row = {'condition': cond_key, 'models': len(a.models), 'languages': len(a.langs), 'prompts_common': a.n_common,
           'rated_by_both': int(allr.n.max()) if len(allr) else 0,
           'median_weighted_kappa': float(allr.weighted_kappa.median()) if len(allr) else np.nan,
           'median_exact': float(allr.exact.median()) if len(allr) else np.nan,
           'profile_r': prof['pearson_r'], 'sign_agreement': prof['sign_agreement'],
           'robust_both': int((both.agreement == 'robust under both').sum()),
           'robust_opposite': int((both.agreement == 'robust, opposite signs').sum()),
           'robust_gptoss_only': int((both.agreement == 'GPT-OSS only').sum()),
           'robust_qwen_only': int((both.agreement == 'Qwen only').sum()),
           'robust_jaccard': robust_overlap(rb['robust'], ra['robust']), 'sensitivity_rank_rho': rho,
           **{f'gptoss_{k}': v for k, v in replication_counts(rep).items()}}
    log(f'    judges: {cond_key} kappa(median)={row["median_weighted_kappa"]:.2f}, profile r={row["profile_r"]:.2f}')
    return row


# --------------------------------------------------------------------------
# judge vs LIWC / SADCAT
# --------------------------------------------------------------------------
def _within_cell_r(jg, xg):
    """Pooled correlation of response-level deltas after removing each cell's mean."""
    js, xs = [], []
    for f in FIELDS:
        _, _, dj, _ = jg.field(f)
        _, _, dx, _ = xg.field(f)
        js.append((dj - dj.mean(axis=3, keepdims=True)).reshape(-1, jg.K))
        xs.append((dx - dx.mean(axis=3, keepdims=True)).reshape(-1, xg.K))
    j, x = np.concatenate(js), np.concatenate(xs)
    jz = (j - j.mean(0)) / j.std(0)
    xz = (x - x.mean(0)) / x.std(0)
    return jz.T @ xz / len(j)


def bridge(judge_grid, ling_grid, out, name, log=print):
    """Judge effects against dictionary effects on shared cells and prompts."""
    a, b = matched(judge_grid, ling_grid, paired=True)
    if a is None:
        return None
    with np.errstate(all='ignore'):   # spurious Accelerate flags in matrix products; see stages.analyze
        return _bridge(a, b, out, name, log)


def _bridge(a, b, out, name, log):
    J = a.cell_means().reshape(-1, a.K)
    X = b.cell_means().reshape(-1, b.K)
    within = _within_cell_r(a, b)
    rows, r2 = [], []
    for ji, jm in enumerate(a.metrics):
        rs = []
        for xi, xm in enumerate(b.metrics):
            r = float(np.corrcoef(J[:, ji], X[:, xi])[0, 1]) if J[:, ji].std() and X[:, xi].std() else np.nan
            rs.append(r)
            rows.append({'judge_metric': jm, 'outcome': xm, 'cell_r': r, 'within_cell_r': float(within[ji, xi])})
        Xd = np.column_stack([np.ones(len(X)), X])
        beta, *_ = np.linalg.lstsq(Xd, J[:, ji], rcond=None)
        resid = J[:, ji] - Xd @ beta
        r2v = 1 - resid.var() / J[:, ji].var() if J[:, ji].var() else np.nan
        n, p = len(J), b.K
        best = int(np.nanargmax(np.abs(rs))) if np.isfinite(rs).any() else 0
        r2.append({'judge_metric': jm, 'cells': n, 'r2_all': r2v,
                   'adjusted_r2': 1 - (1 - r2v) * (n - 1) / (n - p - 1) if n > p + 1 else np.nan,
                   'best_single': b.metrics[best], 'best_single_r': rs[best]})
    save(pd.DataFrame(rows), out, f'{name}_correlations')
    save(pd.DataFrame(r2), out, f'{name}_variance_explained')
    log(f'    bridge {name}: {len(J)} cells')
    return {'cells': len(J), 'models': a.models, 'languages': a.langs}


def robust_by_category(judge_rob, liwc_rob, out):
    rows = []
    for f, c in CATEGORIES:
        j = judge_rob[(judge_rob.field == f) & (judge_rob.category == c) & judge_rob.tier.isin(ROBUST_TIERS)]
        x = liwc_rob[(liwc_rob.field == f) & (liwc_rob.category == c) & liwc_rob.tier.isin(ROBUST_TIERS)]
        rows.append({'field': f, 'category': c, 'judge_robust': len(j),
                     'judge_down': ', '.join(j[j['mean'] < 0].metric), 'judge_up': ', '.join(j[j['mean'] > 0].metric),
                     'liwc_robust': len(x), 'liwc_down': ', '.join(x[x['mean'] < 0].metric),
                     'liwc_up': ', '.join(x[x['mean'] > 0].metric)})
    return save(pd.DataFrame(rows), out, 'robust_by_category')
