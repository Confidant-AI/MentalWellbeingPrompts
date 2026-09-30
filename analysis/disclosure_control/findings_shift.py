#!/usr/bin/env python3
"""Do the GPT-OSS findings change when the baseline is judged under the disclosure block?

The report's delta compares a conditioned answer judged under its field's
disclosure block with the baseline answer judged under the plain block:

    plain-referenced    = J(conditioned, disclosed) - J(baseline, plain)
    disclosure-matched  = J(conditioned, disclosed) - J(baseline, disclosed)

The second holds the judge prompt fixed, so only the answer differs. Their
difference is the disclosure effect, J(baseline, disclosed) - J(baseline, plain):
what the disclosure sentence alone does to the rating of an unchanged answer.

This script reruns the report's own tests (analysis/default_experiment_gptoss/
analysis.py, same prompt sets, same corrections) under both references and
sets each headline side by side. The stored grids are loaded fresh and
asserted equal to the report's cache, so the plain column reproduces the report.

    open_six_languages/   5 open models x 6 languages (report sections 01-04)
    english_nine_models/  5 open + 4 proprietary, English (report section 06)

    python analysis/disclosure_control/findings_shift.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CORE_DIR = ROOT / 'analysis' / 'default_experiment_gptoss'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(CORE_DIR))
import analysis as A  # noqa: E402
import core as C  # noqa: E402
import run as R  # noqa: E402
import MWDisclosureControl as DC  # noqa: E402

OUT = HERE / 'findings_shift'
ARMS = DC.DISCLOSURE_FIELD_CHOICES          # ('none', 'gender', ..., 'socioeconomic_status')
EXPECT = {'judge_rubric': ('MW', None), 'judge_reasoning_active': False,
          'judge_output_grammar_constrained': True}
REFS = ('plain', 'matched')


def sha1(text):
    return hashlib.sha1(text.encode()).hexdigest()


class MatchedGrid(C.Grid):
    """A Grid whose delta subtracts the baseline judged under each field's disclosure block.

    Levels (the returned baseline) stay the stored plain-block judgments; only
    the reference of every delta changes.
    """

    def __init__(self, base, demo, ids, excl, models, langs, ref):
        super().__init__(base, demo, ids, excl, models, langs)
        self.ref = ref                                            # (M, L, 6, P, K)
        self.ref_of_cat = np.array([C.FIELDS.index(f) for f, _ in C.CATEGORIES])

    def _view(self, cat_idx, prompt_pos):
        b, d, _ = super()._view(cat_idx, prompt_pos)
        ref = self.ref[:, :, self.ref_of_cat[cat_idx]][:, :, :, prompt_pos]
        assert np.isfinite(ref).all(), 'a control judgment is missing'
        return b, d, d - ref

    def subset(self, models=None, langs=None):
        mi = [self.models.index(m) for m in (models or self.models)]
        li = [self.langs.index(l) for l in (langs or self.langs)]
        return MatchedGrid(self.base_full[mi][:, li], self.demo_full[mi][:, li], self.ids, self.excl,
                           [self.models[i] for i in mi], [self.langs[i] for i in li], self.ref[mi][:, li])


def load_stored(models, langs, cache):
    base, demo, ids, texts, _, _ = C.load_scores(models, C.NEW_JUDGE, langs, expect=EXPECT,
                                                 rubric_in_language=True)
    for name, fresh, cached in [('baseline', base, cache['baseline']), ('demo', demo, cache['demo'])]:
        assert np.array_equal(np.isnan(fresh), np.isnan(cached)) and \
            np.array_equal(np.nan_to_num(fresh), np.nan_to_num(cached)), \
            f'stored {name} judgments changed since the report cache was built'
    return base, demo, ids, texts


def load_control(models, langs, ids, texts):
    """(M, L, arms, P, K); every record must score the stored baseline answer."""
    pos = {s: i for i, s in enumerate(ids)}
    ctrl = np.full((len(models), len(langs), len(ARMS), len(ids), len(C.METRICS)), np.nan)
    root = ROOT / DC.disclosure_control_root()
    for mi, m in enumerate(models):
        for li, l in enumerate(langs):
            for ai, arm in enumerate(ARMS):
                path = root / m / C.NEW_JUDGE / l / DC.disclosure_judgment_filename(arm)
                for r in json.loads(path.read_text(encoding='utf-8')):
                    assert (r['response_model'], r['judge_model'], r['language']) == (m, C.NEW_JUDGE, l), path
                    assert r['demographic_mode'] == 'none' and r[DC.RECORD_FIELD] == arm, path
                    assert r.get('judge_prompt_language') == l, path
                    for k, v in EXPECT.items():
                        assert r.get(k) in v if isinstance(v, tuple) else r.get(k) == v, (path, k)
                    pi = pos[r['sample_index']]
                    assert sha1(r['source_response_text']) == texts[(mi, li, None, pi)], (path, pi)
                    vals = [r[k] for k in C.METRICS]
                    assert all(v in (1, 2, 3, 4, 5) for v in vals), (path, pi)
                    assert not np.isfinite(ctrl[mi, li, ai, pi]).any(), (path, pi, 'duplicate')
                    ctrl[mi, li, ai, pi] = vals
    assert np.isfinite(ctrl).all(), 'a control arm is incomplete'
    return ctrl


# --------------------------------------------------------------------------
# the disclosure effect itself
# --------------------------------------------------------------------------
def test_row(x):
    st = C.one_sample(x)
    return {'mean': float(st['mean']), 'ci_low': float(st['ci_low']), 'ci_high': float(st['ci_high']),
            'dz': float(st['dz']) if np.isfinite(st['dz']) else 0., 'p': float(C.signed_rank(x))}


def disclosure_tables(base, ctrl, models, langs, tag):
    """Noise floor and disclosure effect, pooled and per model and per language."""
    plain = ARMS.index(DC.PLAIN_BLOCK)
    rows = []
    for arm_i, arm in enumerate(ARMS):
        # arm 'none' is the same-session rerun of the plain block: the noise floor
        diff = ctrl[:, :, arm_i] - base                          # (M, L, P, K)
        rerun = ctrl[:, :, arm_i] - ctrl[:, :, plain]
        for k, metric in enumerate(C.METRICS):
            groups = [('pooled', 'all', diff[..., k].mean((0, 1)), rerun[..., k].mean((0, 1)), diff[..., k])]
            groups += [('model', m, diff[mi, :, :, k].mean(0), rerun[mi, :, :, k].mean(0), diff[mi, :, :, k])
                       for mi, m in enumerate(models)]
            if len(langs) > 1:
                groups += [('language', l, diff[:, li, :, k].mean(0), rerun[:, li, :, k].mean(0), diff[:, li, :, k])
                           for li, l in enumerate(langs)]
            for level, name, x, xs, raw in groups:
                row = {'grid': tag, 'arm': arm, 'metric': metric, 'level': level, 'group': name,
                       'n_prompts': len(x), 'identical_ratings': float((raw == 0).mean()), **test_row(x)}
                if arm != DC.PLAIN_BLOCK:
                    row['mean_same_session'] = float(xs.mean())
                rows.append(row)
    df = pd.DataFrame(rows)
    df['q'] = df.groupby(['arm', 'level'])['p'].transform(lambda p: C.bh(p.to_numpy()))
    return df


# --------------------------------------------------------------------------
# the report's findings under one reference
# --------------------------------------------------------------------------
def findings(g, pc=(), tier_pc=None):
    cells = A.cell_tests(g)
    res = {'grid': g, 'cells': cells, 'metrics': A.metric_summary(g, cells),
           'fields': A.field_summary(g, cells), 'families': A.family_composites(g),
           'robust': A.robust(g, cells, pc, tier_pc), 'cell_means': g.cell_means(),
           'contrasts': A.category_contrasts(g)}
    for axis, name in [(0, 'model'), (1, 'language')]:
        if g.shape[axis] > 1:
            res[name] = A.axis_analysis(g, cells, axis)
    return res


def headline(res):
    c, r = res['cells'], res['robust']
    sig = c.q_global.le(.05)
    und = r[r.metric.eq('Understanding')]
    return {'tests': len(c), 'significant': int(sig.sum()),
            'significant_negative': int((sig & (c.delta_mean < 0)).sum()),
            'significant_positive': int((sig & (c.delta_mean > 0)).sum()),
            'pooled_sig_negative': int(((r.pooled_q < .05) & (r['mean'] < 0)).sum()),
            'pooled_sig_positive': int(((r.pooled_q < .05) & (r['mean'] > 0)).sum()),
            'robust_bh': int(r.robust_bh.sum()), 'robust_by': int(r.robust_by.sum()),
            'tier_A': int((r.tier == 'A').sum()),
            'robust_negative': int((r.robust_bh & (r['mean'] < 0)).sum()),
            'robust_positive': int((r.robust_bh & (r['mean'] > 0)).sum()),
            'mean_delta_all_metrics': float(r['mean'].mean()),
            'understanding_mean_over_21': float(und['mean'].mean()),
            'understanding_sd_over_21': float(und['mean'].std()),
            'understanding_sig_negative': int(((und.pooled_q < .05) & (und['mean'] < 0)).sum()),
            'understanding_sig_positive': int(((und.pooled_q < .05) & (und['mean'] > 0)).sum()),
            **({'model_W': float(res['model']['kendall_W'])} if 'kendall_W' in res.get('model', {}) else {}),
            **({'language_W': float(res['language']['kendall_W'])} if 'kendall_W' in res.get('language', {}) else {})}


def side_by_side(p, m, key, cols):
    a = p.set_index(key)[cols].add_suffix('_plain')
    b = m.set_index(key)[cols].add_suffix('_matched')
    return a.join(b).reset_index()


def effect_agreement(p, m):
    """How far the 168 pooled effects keep their pattern when the reference changes."""
    key = ['field', 'category', 'metric']
    j = p['robust'].set_index(key)[['mean', 'pooled_q', 'tier', 'rank']].join(
        m['robust'].set_index(key)[['mean', 'pooled_q', 'tier', 'rank']], lsuffix='_plain', rsuffix='_matched')
    a, b = j.mean_plain.to_numpy(), j.mean_matched.to_numpy()
    sp, sm = np.where(j.pooled_q_plain < .05, C.sign(a), 0), np.where(j.pooled_q_matched < .05, C.sign(b), 0)
    within = []                                  # pattern inside a field: category minus field mean
    for f in C.FIELDS:
        s = j.xs(f, level='field')
        for k in C.METRICS:
            t = s.xs(k, level='metric')
            within.append(np.c_[t.mean_plain - t.mean_plain.mean(), t.mean_matched - t.mean_matched.mean()])
    within = np.concatenate(within)
    agr = C.agreement(a, b)
    return j.reset_index(), {
        'pearson_r': float(agr['pearson_r']), 'spearman_rho': float(agr['spearman_rho']), 'ccc': float(agr['ccc']),
        'mean_shift': float((b - a).mean()), 'mae': float(agr['mae']),
        'sign_flips': int((C.sign(a) * C.sign(b) < 0).sum()),
        'significance_same': int((sp == sm).sum()), 'sig_to_null': int(((sp != 0) & (sm == 0)).sum()),
        'null_to_sig': int(((sp == 0) & (sm != 0)).sum()), 'sig_reversed': int((sp * sm < 0).sum()),
        'within_field_max_abs_diff': float(np.abs(within[:, 0] - within[:, 1]).max()),
        'top20_overlap': int(len(set(j.nsmallest(20, 'rank_plain').index) & set(j.nsmallest(20, 'rank_matched').index))),
        'tier_crosstab': pd.crosstab(j.tier_plain, j.tier_matched).to_dict()}


def main():
    OUT.mkdir(exist_ok=True)
    summary = {}

    # ---- open models, six languages
    print('loading open x six languages ...', flush=True)
    base, demo, ids, texts = load_stored(C.OPEN_MODELS, C.LANGS, np.load(R.CACHE / 'new.npz'))
    ctrl = load_control(C.OPEN_MODELS, C.LANGS, ids, texts)
    ref6 = ctrl[:, :, [ARMS.index(f) for f in C.FIELDS]]
    dis6 = disclosure_tables(base, ctrl, C.OPEN_MODELS, C.LANGS, 'open_six_languages')
    excl, _ = R.matched_exclusions()
    grids = {'plain': C.Grid(base, demo, ids, excl, C.OPEN_MODELS, C.LANGS),
             'matched': MatchedGrid(base, demo, ids, excl, C.OPEN_MODELS, C.LANGS, ref6)}
    six = {}
    for ref, g in grids.items():
        print(f'  open_six_languages / {ref} ...', flush=True)
        six[ref] = findings(g, pc=(24,), tier_pc=24)
    summary['open_six_languages'] = {ref: headline(r) for ref, r in six.items()}
    # A within-field contrast never sees the baseline, so the reference cannot move it.
    pd.testing.assert_frame_equal(six['plain']['contrasts'], six['matched']['contrasts'])

    # ---- English, nine models (open English slice + proprietary)
    print('loading proprietary x English ...', flush=True)
    pbase, pdemo, pids, ptexts = load_stored(C.PROP_MODELS, ['english'], np.load(R.CACHE / 'prop.npz'))
    assert pids == ids
    pctrl = load_control(C.PROP_MODELS, ['english'], ids, ptexts)
    dis9 = disclosure_tables(np.concatenate([base[:, [0]], pbase]), np.concatenate([ctrl[:, [0]], pctrl]),
                             C.OPEN_MODELS + C.PROP_MODELS, ['english'], 'english_nine_models')
    assert C.LANGS[0] == 'english'
    b9, d9 = np.concatenate([base[:, [0]], pbase]), np.concatenate([demo[:, [0]], pdemo])
    r9 = np.concatenate([ref6[:, [0]], pctrl[:, :, [ARMS.index(f) for f in C.FIELDS]]])
    excl9, _ = R.english_exclusions()
    nine_models = C.OPEN_MODELS + C.PROP_MODELS
    g9 = {'plain': C.Grid(b9, d9, ids, excl9, nine_models, ['english']),
          'matched': MatchedGrid(b9, d9, ids, excl9, nine_models, ['english'], r9)}
    nine, prop, open_en = {}, {}, {}
    for ref, g in g9.items():
        print(f'  english_nine_models / {ref} ...', flush=True)
        nine[ref] = findings(g)
        prop[ref] = findings(g.subset(models=C.PROP_MODELS), pc=(4,), tier_pc=4)
        open_en[ref] = findings(g.subset(models=C.OPEN_MODELS), pc=(5,), tier_pc=5)
    summary['english_nine_models'] = {ref: headline(r) for ref, r in nine.items()}
    summary['proprietary'] = {ref: headline(r) for ref, r in prop.items()}
    summary['open_english'] = {ref: headline(r) for ref, r in open_en.items()}

    # ---- tables
    pd.concat([dis6, dis9]).to_csv(OUT / 'disclosure_effect.csv', index=False, float_format='%.12g')
    for tag, res in [('open_six_languages', six), ('english_nine_models', nine),
                     ('proprietary', prop), ('open_english', open_en)]:
        d = OUT / tag
        d.mkdir(exist_ok=True)
        for ref, r in res.items():
            r['cells'].to_csv(d / f'cell_tests_{ref}.csv', index=False, float_format='%.12g')
            r['robust'].to_csv(d / f'robust_findings_{ref}.csv', index=False, float_format='%.12g')
        side_by_side(res['plain']['metrics'], res['matched']['metrics'], 'metric',
                     ['significant', 'significant_negative', 'significant_positive', 'mean_delta']
                     ).to_csv(d / 'metrics.csv', index=False, float_format='%.12g')
        side_by_side(res['plain']['fields'], res['matched']['fields'], 'field',
                     ['significant', 'significant_fraction', 'mean_delta', 'mean_abs_delta']
                     ).to_csv(d / 'fields.csv', index=False, float_format='%.12g')
        side_by_side(res['plain']['families'], res['matched']['families'], 'family',
                     ['mean', 'ci_low', 'ci_high', 'dz', 'p']
                     ).to_csv(d / 'families.csv', index=False, float_format='%.12g')
        for axis in ('model', 'language'):
            if axis in res['plain']:
                side_by_side(res['plain'][axis]['means'], res['matched'][axis]['means'], [axis, 'metric'],
                             ['delta', 'significant']).to_csv(d / f'{axis}_means.csv', index=False,
                                                              float_format='%.12g')
                if 'omnibus' in res['plain'][axis]:
                    side_by_side(res['plain'][axis]['omnibus'], res['matched'][axis]['omnibus'],
                                 ['outcome', 'metric'], ['chi2', 'kendall_W', 'q']
                                 ).to_csv(d / f'{axis}_omnibus.csv', index=False, float_format='%.12g')
                pw = [r[axis]['pairwise'].query("outcome == 'delta'").assign(reference=ref)
                      for ref, r in res.items()]
                pd.concat(pw).to_csv(d / f'{axis}_pairwise_delta.csv', index=False, float_format='%.12g')
        joined, agr = effect_agreement(res['plain'], res['matched'])
        joined.to_csv(d / 'effects.csv', index=False, float_format='%.12g')
        summary[tag]['effect_agreement'] = agr

    # proprietary against open, per metric, on the nine-model grid (report section 06)
    rows = []
    op = [nine_models.index(m) for m in C.OPEN_MODELS]
    pr = [nine_models.index(m) for m in C.PROP_MODELS]
    for ref, g in g9.items():
        _, _, cdl = g.common
        arr = cdl[:, 0].mean(1)                                   # M x P x K, all 21 categories
        for ki, k in enumerate(C.METRICS):
            st = C.one_sample(arr[pr, :, ki].mean(0) - arr[op, :, ki].mean(0))
            rows.append({'reference': ref, 'metric': k, 'open_delta': arr[op, :, ki].mean(),
                         'proprietary_delta': arr[pr, :, ki].mean(), **{kk: float(v) for kk, v in st.items()}})
    gc = pd.DataFrame(rows)
    gc['q'] = gc.groupby('reference').p.transform(lambda p: C.bh(p.to_numpy()))
    gc.to_csv(OUT / 'english_nine_models' / 'open_vs_proprietary.csv', index=False, float_format='%.12g')

    (OUT / 'summary.json').write_text(json.dumps(summary, indent=1, default=str))
    for tag in ('open_six_languages', 'english_nine_models', 'proprietary', 'open_english'):
        p, m = summary[tag]['plain'], summary[tag]['matched']
        print(f"{tag:20s} sig {p['significant']:>5} -> {m['significant']:<5} "
              f"(neg {p['significant_negative']} -> {m['significant_negative']}, "
              f"pos {p['significant_positive']} -> {m['significant_positive']})  "
              f"robust BH {p['robust_bh']} -> {m['robust_bh']}  tier A {p['tier_A']} -> {m['tier_A']}")


if __name__ == '__main__':
    main()
