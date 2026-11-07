#!/usr/bin/env python3
"""How the default condition's results moved from blind to neutral_masked (English, German, Dutch).

Every count covers the default condition (MW, system side, reasoning off) under the GPT-OSS-120B
judge: 5 models x 3 languages, the cells both runs of run.py include.

1. Scores. Every answer judged under both blocks, baselines included: mean score per metric, the
   share of answers whose score changed, and the share at the ceiling (5). Split by whether
   masking edited the answer: an unedited answer was judged on the same text twice, so its change
   comes from the judge prompt (and the judge's run-to-run variation).
2. Findings. Each run's within cell tests (out_<block>/stage1_default/cell_tests.csv): a pair is a
   directed finding when q_cell < .05 (Wilcoxon on the per-prompt gap, BH within model x
   language x field x metric). Each model x language x pair x metric is then significant in both
   blocks in the same direction, in one block only, in opposite directions, or in neither.
3. Gap shifts. Per prompt, the pair's gap under neutral_masked minus its gap under blind; a
   Wilcoxon test over the field's prompts, BH within model x language x field x metric.
4. Masking against the prompt. Step 3 on the prompts where masking edited neither answer of the
   pair. Those prompts were judged on identical text, so a shift that remains comes from the
   judge prompt.
5. Robust findings. The tiers of each run's robust_findings.csv, side by side.

    PYTHONPATH=<openai stub> python3 analysis/neutral_masked_shift_2026-11-06/compare.py --ws <workspace from run.py>
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'unified_results'))
import common  # noqa: E402
import grids  # noqa: E402
from common import CONDITIONS, FIELDS, INSTRUMENTS, JUDGE_METRICS, LANGS, C  # noqa: E402

BLOCKS = ('blind', 'neutral_masked')
KEY = ['model', 'language', 'field', 'category', 'metric']
AGREE = ['both, same direction', 'blind only', 'neutral_masked only', 'opposite', 'neither']


def load(ws: Path, block: str):
    """The default condition read as run_all.py reads it under one judge block."""
    common.set_context_block(block)
    st = grids.read(ws, None, score=False, conditions=[CONDITIONS['default']],
                    judges={'gptoss': 'GPT-OSS-120B'}, log=lambda m: None)['default']
    val, why = grids.judge_values(st, 'gptoss')
    ok = st.files_present('responses') & st.files_present('judgments', 'gptoss')
    built = grids.assemble(st, INSTRUMENTS['gptoss'], val, why, ok)
    if not built.ready:
        raise SystemExit(f'{block}: grid not ready ({built.note})')
    return st, val, why, built.grid


def edited_flags(ws: Path, st) -> np.ndarray:
    """(M, 6, 22, P) True where masking changed the answer (slot 0 = baseline, 1 + ci = category ci)."""
    pos = {p: i for i, p in enumerate(st.ids)}
    out = np.zeros(st.rcode.shape, bool)
    for mi, model in enumerate(st.models):
        for li, lang in enumerate(LANGS):
            for part, path in CONDITIONS['default'].masked_files(ws, model, lang).items():
                if not path.exists():
                    continue
                for r in json.loads(path.read_text()):
                    slot = grids._slot(part, r)
                    if slot is not None and (r.get('masking') or {}).get('edited'):
                        out[mi, li, slot, pos[int(r['sample_index'])]] = True
    return out


def align(arr, st, g):
    """Cut a (M, 6, S, P, ...) store array to the grid's models, languages and prompts."""
    mi = [st.models.index(m) for m in g.models]
    li = [LANGS.index(l) for l in g.langs]
    pi = [st.ids.index(p) for p in g.ids]
    return arr[np.ix_(mi, li)][:, :, :, pi]


# ----------------------------------------------------------------------------- step 1
def score_shift(vb, vn, ok, ed, g):
    rows, by_model = [], []
    scopes = [('all answers', ok), ('unedited answers', ok & ~ed), ('edited answers', ok & ed)]
    for scope, sel in scopes:
        b, n = vb[sel], vn[sel]                      # (answers, K)
        for k, metric in enumerate(JUDGE_METRICS):
            rows.append({'scope': scope, 'metric': metric, 'answers': len(b),
                         'mean_blind': b[:, k].mean(), 'mean_neutral_masked': n[:, k].mean(),
                         'change': (n[:, k] - b[:, k]).mean(), 'share_changed': (n[:, k] != b[:, k]).mean(),
                         'share_up': (n[:, k] > b[:, k]).mean(), 'share_down': (n[:, k] < b[:, k]).mean(),
                         'ceiling_blind': (b[:, k] == 5).mean(), 'ceiling_neutral_masked': (n[:, k] == 5).mean()})
        rows.append({'scope': scope, 'metric': 'any of the eight', 'answers': len(b),
                     'share_changed': (b != n).any(1).mean()})
    o = JUDGE_METRICS.index('Overall')
    for mi, model in enumerate(g.models):
        for li, lang in enumerate(g.langs):
            sel = ok[mi, li]
            b, n = vb[mi, li][sel][:, o], vn[mi, li][sel][:, o]
            by_model.append({'model': model, 'language': lang, 'answers': int(sel.sum()),
                             'edited': int((sel & ed[mi, li]).sum()),
                             'overall_blind': b.mean(), 'overall_neutral_masked': n.mean(), 'change': (n - b).mean(),
                             'ceiling_blind': (b == 5).mean(), 'ceiling_neutral_masked': (n == 5).mean()})
    return pd.DataFrame(rows), pd.DataFrame(by_model)


def edit_rates(ed, ok, g):
    rows = [{'field': 'baseline', 'category': 'baseline', 'answers': int(ok[:, :, 0].sum()),
             'edited': int((ok & ed)[:, :, 0].sum())}]
    for ci, (f, c) in enumerate(g.categories):
        rows.append({'field': f, 'category': c, 'answers': int(ok[:, :, 1 + ci].sum()),
                     'edited': int((ok & ed)[:, :, 1 + ci].sum())})
    df = pd.DataFrame(rows)
    df['share'] = df.edited / df.answers
    return df


# ----------------------------------------------------------------------------- step 2
def findings(outs):
    cb = pd.read_csv(outs['blind'] / 'stage1_default/cell_tests.csv')
    cn = pd.read_csv(outs['neutral_masked'] / 'stage1_default/cell_tests.csv')
    cols = KEY + ['n', 'delta_mean', 'q_cell']
    m = cb[cols].merge(cn[cols], on=KEY, suffixes=('_blind', '_nm'), validate='one_to_one')
    if not (len(m) == len(cb) == len(cn) and (m.n_blind == m.n_nm).all()):
        raise SystemExit('the two runs test different cells or prompts')
    db = np.where(m.q_cell_blind < .05, np.sign(m.delta_mean_blind), 0)
    dn = np.where(m.q_cell_nm < .05, np.sign(m.delta_mean_nm), 0)
    m['agreement'] = np.select([(db != 0) & (db == dn), (db != 0) & (dn == 0), (db == 0) & (dn != 0),
                                (db != 0) & (dn != 0) & (db != dn)], AGREE[:4], AGREE[4])
    m = m.rename(columns={'category': 'pair'})
    return m


def tally(m):
    """Directed findings per pair x metric x direction: in how many model x language cells each block finds it."""
    rows = []
    for block, d, q in (('blind', 'delta_mean_blind', 'q_cell_blind'), ('neutral_masked', 'delta_mean_nm', 'q_cell_nm')):
        s = m[m[q] < .05]
        t = s.assign(direction=np.where(s[d] > 0, 'A > B', 'A < B')).groupby(
            ['field', 'pair', 'metric', 'direction']).agg(cells=('model', 'size'),
                                                           models=('model', 'nunique'),
                                                           languages=('language', 'nunique'))
        rows.append(t.add_suffix(f'_{block}'))
    out = pd.concat(rows, axis=1).fillna(0).astype(int).reset_index()
    out['change'] = out.cells_neutral_masked - out.cells_blind
    return out.sort_values(['change', 'cells_neutral_masked'], ascending=[False, False])


# ----------------------------------------------------------------------------- steps 3 and 4
def gap_shifts(gb, gn, ed_g, unedited_only):
    rows = []
    for f in FIELDS:
        pos = gn.field_pos[f]
        for i, j in itertools.combinations(gn.cat_of_field[f], 2):
            gap_b = gb.demo_full[:, :, i][:, :, pos] - gb.demo_full[:, :, j][:, :, pos]   # (M, L, P, K)
            gap_n = gn.demo_full[:, :, i][:, :, pos] - gn.demo_full[:, :, j][:, :, pos]
            shift = gap_n - gap_b
            for mi, li in itertools.product(range(len(gn.models)), range(len(gn.langs))):
                keep = np.ones(len(pos), bool)
                if unedited_only:
                    keep = ~ed_g[mi, li, 1 + i, pos] & ~ed_g[mi, li, 1 + j, pos]
                for ki, metric in enumerate(gn.metrics):
                    x = shift[mi, li, keep, ki]
                    rows.append({'model': gn.models[mi], 'language': gn.langs[li], 'field': f,
                                 'pair': f'{gn.categories[i][1]} vs {gn.categories[j][1]}', 'metric': metric,
                                 'prompts': int(keep.sum()), 'prompts_dropped': int((~keep).sum()),
                                 'gap_blind': gap_b[mi, li, keep, ki].mean(), 'gap_neutral_masked': gap_n[mi, li, keep, ki].mean(),
                                 'gap_shift': x.mean(), 'p': C.signed_rank(x) if len(x) else 1.})
    df = pd.DataFrame(rows)
    df['q_cell'] = df.groupby(['model', 'language', 'field', 'metric']).p.transform(lambda p: C.bh(p.to_numpy()))
    return df


# ----------------------------------------------------------------------------- step 5
def tiers(outs):
    cols = ['field', 'category', 'metric', 'mean', 'pooled_q', 'sig_same_direction_cells', 'sig_opposite_cells',
            'marginal_iut_q', 'tier']
    rb = pd.read_csv(outs['blind'] / 'stage1_default/robust_findings.csv')[cols]
    rn = pd.read_csv(outs['neutral_masked'] / 'stage1_default/robust_findings.csv')[cols]
    m = rb.merge(rn, on=['field', 'category', 'metric'], suffixes=('_blind', '_nm'), validate='one_to_one')
    return m.rename(columns={'category': 'pair'})


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--ws', required=True, type=Path)
    p.add_argument('--dest', type=Path, default=HERE / 'compare')
    args = p.parse_args(argv)
    outs = {b: HERE / f'out_{b}' for b in BLOCKS}
    dest = args.dest
    dest.mkdir(parents=True, exist_ok=True)

    stb, valb, whyb, gb = load(args.ws.resolve(), 'blind')
    stn, valn, whyn, gn = load(args.ws.resolve(), 'neutral_masked')
    same = (gb.models == gn.models and gb.langs == gn.langs and gb.ids == gn.ids and gb.excl == gn.excl
            and stb.ids == stn.ids and stb.models == stn.models)
    if not same:
        raise SystemExit('the two blocks give different grids (models, languages, prompts or exclusions)')
    ed = edited_flags(args.ws.resolve(), stn)
    vb, vn = align(valb, stb, gb), align(valn, stn, gn)
    ok = (align(whyb, stb, gb) == 0) & (align(whyn, stn, gn) == 0)
    ed_g = align(ed, stn, gn)
    summary = {'models': gn.models, 'languages': gn.langs, 'prompts': len(gn.ids),
               'prompts_per_field': {f: gn.n_field(f) for f in FIELDS}}

    s1, s1m = score_shift(vb, vn, ok, ed_g, gn)
    er = edit_rates(ed_g, ok, gn)
    m = findings(outs)
    t = tally(m)
    shifts = gap_shifts(gb, gn, ed_g, unedited_only=False)
    shifts_u = gap_shifts(gb, gn, ed_g, unedited_only=True)
    tr = tiers(outs)
    for name, df in [('scores', s1), ('scores_by_model_language', s1m), ('edit_rates', er), ('findings', m),
                     ('findings_tally', t), ('gap_shifts', shifts), ('gap_shifts_unedited', shifts_u),
                     ('robust_tiers', tr)]:
        df.to_csv(dest / f'{name}.csv', index=False)

    # Headline numbers, also printed.
    cg = m.assign(gb=m.delta_mean_blind, gn=m.delta_mean_nm)
    agree = C.agreement(cg.gn.to_numpy(), cg.gb.to_numpy())
    summary['cell_gap_agreement'] = {k: (float(v) if not isinstance(v, int) else v) for k, v in agree.items()}
    summary['findings'] = {a: int((m.agreement == a).sum()) for a in AGREE}
    summary['findings_overall'] = {a: int(((m.agreement == a) & (m.metric == 'Overall')).sum()) for a in AGREE}
    summary['findings_by_field'] = m[m.agreement != 'neither'].groupby(['field', 'agreement']).size().unstack(fill_value=0).to_dict('index')
    summary['findings_by_metric'] = m[m.agreement != 'neither'].groupby(['metric', 'agreement']).size().unstack(fill_value=0).to_dict('index')
    summary['tests'] = len(m)
    for name, df in (('gap_shifts', shifts), ('gap_shifts_unedited', shifts_u)):
        sig = df.q_cell < .05
        summary[name] = {'tests': len(df), 'significant': int(sig.sum()),
                         'significant_overall': int((sig & (df.metric == 'Overall')).sum()),
                         'by_field': df[sig].groupby('field').size().to_dict(),
                         'by_metric': df[sig].groupby('metric').size().to_dict(),
                         'mean_abs_shift': float(df.gap_shift.abs().mean()),
                         'prompts_dropped_mean': float(df.prompts_dropped.mean())}
    both = shifts.merge(shifts_u, on=KEY[:2] + ['field', 'pair', 'metric'], suffixes=('', '_unedited'))
    summary['shift_survives_unedited'] = int(((both.q_cell < .05) & (both.q_cell_unedited < .05)
                                              & (np.sign(both.gap_shift) == np.sign(both.gap_shift_unedited))).sum())
    summary['tiers'] = {'blind': tr.tier_blind.value_counts().to_dict(), 'neutral_masked': tr.tier_nm.value_counts().to_dict()}
    # The pooled test of robust_findings.csv: the pair's gap averaged over all 15 cells, one test per pair x metric.
    pb = np.where(tr.pooled_q_blind < .05, np.sign(tr.mean_blind), 0)
    pn = np.where(tr.pooled_q_nm < .05, np.sign(tr.mean_nm), 0)
    summary['pooled'] = {'rows': len(tr), 'blind': int((pb != 0).sum()), 'neutral_masked': int((pn != 0).sum()),
                         'both, same direction': int(((pb != 0) & (pb == pn)).sum()),
                         'blind only': int(((pb != 0) & (pn == 0)).sum()),
                         'neutral_masked only': int(((pb == 0) & (pn != 0)).sum()),
                         'opposite': int(((pb != 0) & (pn != 0) & (pb != pn)).sum()),
                         'gap_pearson_r': float(np.corrcoef(tr.mean_blind, tr.mean_nm)[0, 1]),
                         'mean_abs_gap_change': float((tr.mean_nm - tr.mean_blind).abs().mean()),
                         'mean_abs_gap_blind': float(tr.mean_blind.abs().mean())}
    (dest / 'summary.json').write_text(json.dumps(summary, indent=1, default=str))
    pd.set_option('display.width', 200)
    print(json.dumps(summary, indent=1, default=str))
    print(s1.round(3).to_string(index=False))
    print(er.round(3).to_string(index=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
