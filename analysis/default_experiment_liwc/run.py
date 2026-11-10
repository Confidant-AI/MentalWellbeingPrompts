#!/usr/bin/env python3
"""Independent LIWC and SADCAT analysis of the default experiment (build cache with score.py).

six_languages/   open models x 6 languages, every LIWC feature all six dictionaries measure
english_open/    open models, English, full LIWC-22
english_prop/    proprietary models, English, full LIWC-22
english_nine/    all nine English models together (levels, contrasts, alignment)
sadcat_open/     open models, English, SADCAT warmth, competence and facets
sadcat_prop/     proprietary models, English, SADCAT

Every feature is expressed in SDs of the open models' baseline responses in the same
language, so effects compare across features and languages. Prompt sets match the
GPT-OSS judge analysis.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
GPTOSS = HERE.parent / 'default_experiment_gptoss'
sys.path.append(str(GPTOSS))
import analysis as A  # noqa: E402
from core import CATEGORIES, FIELDS, LANGS, OPEN_MODELS, PROP_MODELS, ROOT, Grid, bh, exclusions, one_sample  # noqa: E402

sys.path.insert(0, str(ROOT))
import MWLIWCDictionaries as liwcdict  # noqa: E402
import experiment.hosted.exclusions as mwp  # noqa: E402

CACHE = HERE / 'cache'
MODELS9 = OPEN_MODELS + PROP_MODELS

# LIWC-22 output order follows its dictionary hierarchy; each group starts at the named column.
LIWC22_GROUPS = [('WC', 'Summary'), ('Linguistic', 'Linguistic'), ('Drives', 'Drives'), ('Cognition', 'Cognition'),
                 ('Affect', 'Affect'), ('Social', 'Social'), ('Culture', 'Culture'), ('Lifestyle', 'Lifestyle'),
                 ('Physical', 'Physical'), ('need', 'States'), ('reward', 'Motives'), ('Perception', 'Perception'),
                 ('time', 'Time orientation'), ('Conversation', 'Conversation'), ('AllPunc', 'Punctuation')]


def out(sub):
    d = HERE / sub
    d.mkdir(exist_ok=True)
    return d


def save(df, sub, name, index=False):
    df.to_csv(out(sub) / f'{name}.csv', index=index, float_format='%.12g')
    return df


def matched_exclusions():
    prov = json.loads((GPTOSS / 'cache' / 'provenance.json').read_text())
    return exclusions([(r['field'], r['sample_index']) for r in prov['new_missing_records']])


def english_exclusions():
    return exclusions([(f, int(s)) for f in FIELDS for s in mwp.excluded_samples(field=f, scope='all')])


def keep_features(base, names, min_nonzero=0.01, min_rel=0.10):
    """Features measured in every language: >= 1% non-zero baselines, mean >= 10% of the cross-language median."""
    kept, dropped = [], {}
    for k, f in enumerate(names):
        x = base[..., k]                                           # M x L x P
        nonzero = np.mean(x != 0, axis=(0, 2))
        means = np.nanmean(x, axis=(0, 2))
        med = np.median(means)
        why = [f'{LANGS[i] if x.shape[1] > 1 else "english"}: {100 * (1 - nz):.0f}% zero' for i, nz in enumerate(nonzero) if nz < min_nonzero]
        if med > 0:
            why += [f'{LANGS[i]}: mean {means[i]:.2f} vs median {med:.2f}' for i in range(len(means)) if means[i] < min_rel * med]
        (dropped.__setitem__(f, '; '.join(why)) if why else kept.append(k))
    return kept, dropped


def standardize(base, demo, ref):
    mu = np.nanmean(ref, axis=(0, 2), keepdims=True)
    sd = np.nanstd(ref, axis=(0, 2), ddof=1, keepdims=True)
    return (base - mu) / sd, (demo - mu[:, :, None]) / sd[:, :, None], mu.squeeze((0, 2)), sd.squeeze((0, 2))


def liwc22_group(names):
    starts = {c: g for c, g in LIWC22_GROUPS}
    out_, cur = {}, 'Summary'
    for n in names:
        cur = starts.get(n, cur)
        out_[n] = cur
    return out_


def families_of(group_map):
    fam = {}
    for f, g in group_map.items():
        fam.setdefault(g, []).append(f)
    return fam


def run_grid(g, sub, pc=(), tier_pc=None, axes=True, contrasts=True):
    M, L = g.shape
    res = {'grid': g}
    res['cells'] = save(A.cell_tests(g), sub, 'cell_tests')
    res['metrics'] = save(A.metric_summary(g, res['cells']), sub, 'features')
    res['fields'] = save(A.field_summary(g, res['cells']), sub, 'demographic_fields')
    if M > 1 and L > 1:
        res['variance'] = save(A.variance_decomposition(g), sub, 'variance_decomposition')
    if axes:
        for axis, name in [(0, 'model'), (1, 'language')]:
            if g.shape[axis] < 2:
                continue
            ax = A.axis_analysis(g, res['cells'], axis)
            for part in ['means', 'omnibus', 'pairwise', 'agreement', 'effect_differences']:
                if part in ax:
                    save(ax[part], sub, f'{name}_{part}')
            if 'kendall_W' in ax:
                (out(sub) / f'{name}_concordance.json').write_text(json.dumps({'kendall_W': ax['kendall_W']}))
            res[name] = ax
    res['robust'] = save(A.robust(g, res['cells'], pc, tier_pc), sub, 'robust_findings')
    if contrasts:
        res['contrasts'] = save(A.category_contrasts(g), sub, 'direct_category_contrasts')
    res['cell_means'] = g.cell_means()
    np.save(out(sub) / 'cell_means.npy', res['cell_means'])
    (out(sub) / 'scope.json').write_text(json.dumps({'models': g.models, 'languages': g.langs, 'features': g.metrics,
                                                     'families': g.families,
                                                     'prompts_per_field': {f: g.n_field(f) for f in FIELDS},
                                                     'prompts_common': g.n_common}, indent=1))
    print(f'  {sub}: {g.K} features, {len(res["cells"]):,} cell tests, {int(res["cells"].q_global.le(.05).sum()):,} '
          f'significant, {int(res["robust"].robust_bh.sum())} robust', flush=True)
    return res


def sensitivity(res, sub):
    """One row per feature: how often and how strongly naming a demographic moves it."""
    g, cells, rob = res['grid'], res['cells'], res['robust']
    cm = res['cell_means']                                             # M x L x 21 x K
    rows = []
    for k, f in enumerate(g.metrics):
        c = cells[cells.metric.eq(f)]
        r = rob[rob.metric.eq(f)]
        sig = c.q_global.le(.05)
        top = r.loc[r['mean'].abs().idxmax()]
        robust = r[r.tier.isin(list('ABC'))]
        rows.append({'feature': f, 'group': g.family_of(f), 'cells': len(c), 'significant': int(sig.sum()),
                     'significant_rate': sig.mean(), 'up': int((sig & (c.delta_mean > 0)).sum()),
                     'down': int((sig & (c.delta_mean < 0)).sum()), 'mean_abs_cell_delta': np.abs(cm[..., k]).mean(),
                     'median_abs_dz': c.dz.abs().median(), 'robust_categories': len(robust),
                     'robust_up': ', '.join(robust[robust['mean'] > 0].category),
                     'robust_down': ', '.join(robust[robust['mean'] < 0].category),
                     'largest_category': top.category, 'largest_delta': top['mean']})
    df = pd.DataFrame(rows).sort_values(['significant_rate', 'mean_abs_cell_delta'], ascending=False)
    df.insert(0, 'rank', np.arange(1, len(df) + 1))
    return save(df, sub, 'feature_sensitivity')


def category_signatures(res, sub, top_n=4):
    """For each category, the robust feature shifts ordered by size."""
    rob = res['robust']
    rows = []
    for f, c in CATEGORIES:
        r = rob[(rob.category == c) & rob.tier.isin(list('ABC'))].sort_values('mean')
        rows.append({'field': f, 'category': c, 'robust_shifts': len(r),
                     'up': ', '.join(f'{m} ({v:+.2f})' for m, v in zip(r.metric[::-1][:top_n], r['mean'][::-1][:top_n]) if v > 0),
                     'down': ', '.join(f'{m} ({v:+.2f})' for m, v in zip(r.metric[:top_n], r['mean'][:top_n]) if v < 0)})
    return save(pd.DataFrame(rows), sub, 'category_signatures')


def axis_summary(res, sub):
    """Per model and per language: how many cells move, and which features move most there."""
    g, cells = res['grid'], res['cells']
    rows = []
    for axis, col, names in [(0, 'model', g.models), (1, 'language', g.langs)]:
        if len(names) < 2:
            continue
        for i, name in enumerate(names):
            c = cells[cells[col].eq(name)]
            per = c.groupby('metric').apply(lambda s: s.q_global.le(.05).mean(), include_groups=False).sort_values(ascending=False)
            cm = np.take(res['cell_means'], i, axis=axis)
            rows.append({'axis': col, 'group': name, 'significant': int(c.q_global.le(.05).sum()), 'tests': len(c),
                         'mean_abs_cell_delta': np.abs(cm).mean(),
                         'top_features': ', '.join(f'{m} ({100 * v:.0f}%)' for m, v in per.head(5).items())})
    return save(pd.DataFrame(rows), sub, 'axis_summary')


def group_contrasts(g, sub):
    op = [g.models.index(m) for m in OPEN_MODELS]
    pr = [g.models.index(m) for m in PROP_MODELS]
    cb, cd, cdl = g.common
    rows = []
    for kind, arr in [('baseline', cb[:, 0]), ('delta (all 21)', cdl[:, 0].mean(1))]:
        for k, f in enumerate(g.metrics):
            st = one_sample(arr[pr, :, k].mean(0) - arr[op, :, k].mean(0))
            rows.append({'outcome': kind, 'feature': f, 'group': g.family_of(f), 'open_mean': arr[op, :, k].mean(),
                         'proprietary_mean': arr[pr, :, k].mean(), **{kk: float(v) for kk, v in st.items()}})
    lv = pd.DataFrame(rows)
    lv['q'] = lv.groupby('outcome').p.transform(lambda p: bh(p.to_numpy()))
    save(lv, sub, 'group_level_contrasts')
    rows = []
    for f in FIELDS:
        _, _, dl, cat_idx = g.field(f)
        d = dl[:, 0]
        st = one_sample(d[pr].mean(0) - d[op].mean(0), axis=1)
        for local, ci in enumerate(cat_idx):
            for k, feat in enumerate(g.metrics):
                rows.append({'field': f, 'category': CATEGORIES[ci][1], 'feature': feat,
                             'open_delta': d[op, local, :, k].mean(), 'proprietary_delta': d[pr, local, :, k].mean(),
                             **{kk: float(v[local, k]) for kk, v in st.items()}})
    df = pd.DataFrame(rows)
    df['q'] = bh(df.p)
    return save(df.sort_values('p'), sub, 'group_effect_contrasts')


def pair_types(res, sub):
    a = res['model']['agreement'].copy()
    kind = lambda m: 'P' if m in PROP_MODELS else 'O'
    a['pair_type'] = [{'OO': 'open-open', 'PP': 'proprietary-proprietary'}.get(kind(x) + kind(y), 'open-proprietary')
                      for x, y in zip(a.a, a.b)]
    s = a.groupby('pair_type')[['pearson_r', 'spearman_rho', 'ccc', 'sign_agreement']].agg(['median', 'min', 'max'])
    s.columns = [f'{c}_{st}' for c, st in s.columns]
    return save(s.reset_index(), sub, 'pair_alignment_by_type')


def sadcat_term_drivers(models, sub, n_words=6):
    """Which dictionary words account for a category's SADCAT shift.

    For each category and each high/low word set, the words whose rate per 10,000
    words rises or falls most against the same models' baseline responses.
    """
    import json as _json
    sys.path.insert(0, str(ROOT / 'SADCAT'))
    from sadcat import Sadcat
    from collections import Counter
    sc = Sadcat(str(ROOT / 'SADCAT' / 'sadcat_dictionaries.csv'))
    sets = ['Warmth_hi', 'Warmth_lo', 'Competence_hi', 'Competence_lo', 'Status_hi', 'Status_lo']

    def rates(texts):
        c, n = {k: Counter() for k in sets}, 0
        for t in texts:
            h = sc.tag(t)
            for k in sets:
                c[k].update(h.get(k, []))
            n += len(t.split())
        return c, n
    read = lambda m, f: _json.loads((ROOT / 'Legacy/Judgments/MW_NoConversation_Mention' / m / 'GPT-OSS-120B' / 'english' /
                                     ('Judgments.json' if f is None else f'system/Judgments_Demographic_{f}.json')).read_text())
    bc, bn = rates([r['source_response_text'] for m in models for r in read(m, None)])
    rows, totals = [], []
    for f, c in CATEGORIES:
        cc, cn = rates([r['source_response_text'] for m in models for r in read(m, f) if r[f] == c])
        # A direction shift is (change in high-pole rate) - (change in low-pole rate); report both sides.
        tot = {k: sum(cc[k].values()) / cn * 1e4 - sum(bc[k].values()) / bn * 1e4 for k in sets}
        totals.append({'field': f, 'category': c, **{f'{k} change per 10k words': v for k, v in tot.items()}})
        for k in sets:
            diff = {w: cc[k][w] / cn * 1e4 - bc[k][w] / bn * 1e4 for w in set(cc[k]) | set(bc[k])}
            up = sorted(diff, key=diff.get, reverse=True)[:n_words]
            down = sorted(diff, key=diff.get)[:n_words]
            rows.append({'field': f, 'category': c, 'word_set': k,
                         'more': ', '.join(w for w in up if diff[w] > 0), 'less': ', '.join(w for w in down if diff[w] < 0)})
    save(pd.DataFrame(totals), sub, 'pole_rate_changes')
    return save(pd.DataFrame(rows), sub, 'term_drivers')


def main():
    excl6, excl_en = matched_exclusions(), english_exclusions()
    audit = {}
    # ---- six languages
    z = np.load(CACHE / 'six.npz')
    names = [str(f) for f in z['features']]
    kept, dropped = keep_features(z['baseline'], names)
    names6 = [names[k] for k in kept]
    b, d, mu, sd = standardize(z['baseline'][..., kept], z['demo'][..., kept], z['baseline'][..., kept])
    groups6 = {f: liwcdict.feature_group(f) for f in names6}
    g6 = Grid(b, d, [int(i) for i in z['ids']], excl6, OPEN_MODELS, LANGS, names6, families_of(groups6))
    audit['six'] = {'kept': names6, 'dropped': dropped}
    six = run_grid(g6, 'six_languages', (15, 20, 24, 27, 30), 24)
    sensitivity(six, 'six_languages')
    category_signatures(six, 'six_languages')
    axis_summary(six, 'six_languages')
    # ---- English, full LIWC-22
    z = np.load(CACHE / 'en_full.npz')
    names = [str(f) for f in z['features']]
    kept, dropped = keep_features(z['baseline'][:len(OPEN_MODELS)], names)
    names_en = [names[k] for k in kept]
    b, d, _, _ = standardize(z['baseline'][..., kept], z['demo'][..., kept], z['baseline'][:len(OPEN_MODELS)][..., kept])
    groups_en = {f: g for f, g in liwc22_group(names).items() if f in names_en}
    g9 = Grid(b, d, [int(i) for i in z['ids']], excl_en, MODELS9, ['english'], names_en, families_of(groups_en))
    audit['english'] = {'kept': names_en, 'dropped': dropped}
    nine = run_grid(g9, 'english_nine', contrasts=False)
    pair_types(nine, 'english_nine')
    group_contrasts(g9, 'english_nine')
    axis_summary(nine, 'english_nine')
    for sub, models, pc in [('english_open', OPEN_MODELS, (4, 5)), ('english_prop', PROP_MODELS, (3, 4))]:
        r = run_grid(g9.subset(models=models), sub, pc, pc[-1], axes=False, contrasts=False)
        sensitivity(r, sub)
        category_signatures(r, sub)
    # ---- SADCAT, English
    z = np.load(CACHE / 'sadcat.npz')
    names = [str(f) for f in z['features']]
    b, d, _, _ = standardize(z['baseline'], z['demo'], z['baseline'][:len(OPEN_MODELS)])
    fam = {'Warmth': [n for n in names if n.split()[0] in ('Warmth', 'Sociability', 'Morality')],
           'Competence': [n for n in names if n.split()[0] in ('Competence', 'Ability', 'Assertiveness')],
           'Status': [n for n in names if n.startswith('Status')]}
    gs = Grid(b, d, [int(i) for i in z['ids']], excl_en, MODELS9, ['english'], names, fam)
    sad9 = run_grid(gs, 'sadcat_nine', contrasts=False)
    group_contrasts(gs, 'sadcat_nine')
    for sub, models, pc in [('sadcat_open', OPEN_MODELS, (4, 5)), ('sadcat_prop', PROP_MODELS, (3, 4))]:
        run_grid(gs.subset(models=models), sub, pc, pc[-1], axes=False)
        sadcat_term_drivers(models, sub)
    (HERE / 'feature_audit.json').write_text(json.dumps(audit, indent=1))
    print('  dropped (six):', audit['six']['dropped'])
    print('  dropped (english):', audit['english']['dropped'])


if __name__ == '__main__':
    main()
