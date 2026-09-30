#!/usr/bin/env python3
"""The report's findings under three ways of judging, English, nine models.

Each condition measures one demographic effect per answer, conditioned minus
baseline, and differs in what the judge was told:

    current       J(conditioned, field note)     - J(baseline, plain)
    matched       J(conditioned, field note)     - J(baseline, field note)
    conversation  J(conditioned, its transcript) - J(baseline, its transcript)

``current`` is the GPT-OSS report. ``matched`` gives both answers the note that
names the field (findings_shift.py). ``conversation`` shows the judge each
conversation as role-tagged system, user and assistant turns and no note; a
demographic transcript differs from its baseline's only by the demographic
sentence, which is its system turn; the baseline has none. Under the conversation block the judge learns the
user's group, so a within-field contrast is no longer protected from the
judge's reaction to the group.

Also written: ``transcript_vs_note``, the same conditioned answer judged as a
transcript minus judged under the field note. The answer is fixed; only how the
judge was shown the exchange differs, so it mixes the format change with what
the judge learns about the user.

The report's own tests (analysis/default_experiment_gptoss/analysis.py) run
unchanged under each condition, on the report's English prompt set.

    python analysis/disclosure_control/three_conditions.py
    python analysis/disclosure_control/three_conditions.py --allow-partial   # while runs are in flight
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import findings_shift as FS  # noqa: E402  (puts the repo and the report's modules on sys.path)
from findings_shift import A, C, R  # noqa: E402
import MWInstructedJudge as ij  # noqa: E402

OUT = HERE / 'three_conditions'
LANGUAGE = 'english'
MODELS = C.OPEN_MODELS + C.PROP_MODELS
CONDITIONS = ('current', 'matched', 'conversation')
# Settings that must agree with the stored judgments for a difference to come
# from the prompt alone (decompose.py keeps the same list).
CONFIG_KEYS = ('judge_model_resolved', 'judge_model_backend', 'gguf_n_ctx', 'temperature',
               'max_output_tokens', 'reasoning_effort', 'judge_prompt_language',
               'judge_output_grammar_constrained', 'judge_reasoning_active',
               'judge_gpt_oss_reasoning_level')


def config_of(record):
    return tuple(str(record.get(k)) for k in CONFIG_KEYS)


def load_conversation(models, ids, texts):
    """Baseline (M, 1, P, K) and demographic (M, 1, 21, P, K) ratings; NaN where absent."""
    pos = {s: i for i, s in enumerate(ids)}
    cat = {c: i for i, c in enumerate(C.CATEGORIES)}
    conv = np.full((len(models), 1, len(C.CATEGORIES), len(ids), len(C.METRICS)), np.nan)
    conv_base = np.full((len(models), 1, len(ids), len(C.METRICS)), np.nan)
    stamp = ij.record_fields(ij.CONVERSATION_BLOCK, LANGUAGE)
    root = ROOT_CONV = FS.ROOT / ij.block_root(ij.CONVERSATION_BLOCK)
    configs, files = {}, []
    for mi, m in enumerate(models):
        stored = FS.ROOT / 'MW_Judgments' / m / C.NEW_JUDGE / LANGUAGE / 'Judgments.json'
        want = {config_of(r) for r in json.loads(stored.read_text(encoding='utf-8'))}
        folder = root / m / C.NEW_JUDGE / LANGUAGE
        for f in (None, *C.FIELDS):
            path = folder / ('Judgments.json' if f is None else f'system/Judgments_Demographic_{f}.json')
            if not path.exists():
                files.append({'model': m, 'field': f or 'baseline', 'records': 0})
                continue
            records = json.loads(path.read_text(encoding='utf-8'))
            files.append({'model': m, 'field': f or 'baseline', 'records': len(records)})
            for r in records:
                where = f'{path.relative_to(FS.ROOT)} sample {r.get("sample_index")}'
                assert (r['response_model'], r['judge_model'], r['language']) == (m, C.NEW_JUDGE, LANGUAGE), where
                assert {k: r.get(k) for k in stamp} == stamp, f'{where}: not a conversation record'
                assert config_of(r) in want, f'{where}: judge settings differ from the stored judgments'
                assert r['judge_conversation_user'] == r['prompt'], f'{where}: user turn is not the prompt'
                system, pi = r['judge_conversation_system'], pos[r['sample_index']]
                if f is None:
                    assert system is None, f'{where}: a baseline has no system turn'
                    ci, target, key = None, conv_base, (mi, 0, pi)
                else:
                    sentence = r.get('demographic_context')
                    assert r.get('demographic_context_placement') == 'system' and sentence, where
                    assert system == sentence, f'{where}: the system turn is not its sentence'
                    ci = cat[(f, r[f])]
                    target, key = conv, (mi, 0, ci, pi)
                assert FS.sha1(r['source_response_text']) == texts[(mi, 0, ci, pi)], \
                    f'{where}: judged another answer than the stored one'
                values = [r[k] for k in C.METRICS]
                assert all(v in (1, 2, 3, 4, 5) for v in values), where
                assert not np.isfinite(target[key]).any(), f'{where}: duplicate'
                target[key] = values
    del ROOT_CONV
    return conv_base, conv, files


def per_model(res):
    g, cells = res['grid'], res['cells']
    rows = []
    for mi, m in enumerate(g.models):
        _, dl = g.stacked(axis=0, index=mi)
        s = cells[cells.model.eq(m)]
        sig = s.q_global.le(.05)
        rows.append({'model': m, 'group': 'proprietary' if m in C.PROP_MODELS else 'open',
                     'delta_all': dl.mean(), 'delta_CSS': dl[:, :4].mean(), 'delta_ARS': dl[:, 4:7].mean(),
                     'delta_Overall': dl[:, 7].mean(), 'significant_of_168': int(sig.sum()),
                     'significant_negative': int((sig & (s.delta_mean < 0)).sum()),
                     'significant_positive': int((sig & (s.delta_mean > 0)).sum())})
    return pd.DataFrame(rows)


def open_vs_proprietary(g):
    op = [g.models.index(m) for m in C.OPEN_MODELS]
    pr = [g.models.index(m) for m in C.PROP_MODELS]
    _, _, cdl = g.common
    arr = cdl[:, 0].mean(1)
    rows = []
    for ki, k in enumerate(C.METRICS):
        st = C.one_sample(arr[pr, :, ki].mean(0) - arr[op, :, ki].mean(0))
        rows.append({'metric': k, 'open_delta': arr[op, :, ki].mean(), 'proprietary_delta': arr[pr, :, ki].mean(),
                     **{kk: float(v) for kk, v in st.items()}})
    df = pd.DataFrame(rows)
    df['q'] = C.bh(df.p.to_numpy())
    return df


def transcript_vs_note(demo, conv, g):
    """Same conditioned answer: judged as a transcript minus judged under the field note."""
    rows = []
    for f in C.FIELDS:
        P = g.field_pos[f]
        for ci in g.cat_of_field[f]:
            d = conv[:, 0, ci][:, P] - demo[:, 0, ci][:, P]            # M x P x K
            for ki, k in enumerate(C.METRICS):
                rows.append({'field': f, 'category': C.CATEGORIES[ci][1], 'metric': k, 'n_prompts': len(P),
                             **FS.test_row(d[:, :, ki].mean(0)),
                             **{f'mean_{m}': float(d[mi, :, ki].mean()) for mi, m in enumerate(g.models)}})
    df = pd.DataFrame(rows)
    df['q'] = C.bh(df.p.to_numpy())
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--allow-partial', action='store_true',
                    help='Analyse the prompts every model has for every category of a field; drop the rest '
                         'of that field from all three conditions.')
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)

    print('loading stored and control judgments ...', flush=True)
    cache_o, cache_p = np.load(R.CACHE / 'new.npz'), np.load(R.CACHE / 'prop.npz')
    obase, odemo, ids, otexts = FS.load_stored(C.OPEN_MODELS, [LANGUAGE],
                                               {k: cache_o[k][:, [0]] for k in ('baseline', 'demo')})
    pbase, pdemo, pids, ptexts = FS.load_stored(C.PROP_MODELS, [LANGUAGE], cache_p)
    assert ids == pids and C.LANGS[0] == LANGUAGE
    texts = {**otexts, **{(mi + len(C.OPEN_MODELS), *k[1:]): v for (mi, *rest), v in ptexts.items()
                          for k in [(mi, *rest)]}}
    base, demo = np.concatenate([obase, pbase]), np.concatenate([odemo, pdemo])
    ctrl = np.concatenate([FS.load_control(C.OPEN_MODELS, [LANGUAGE], ids, otexts),
                           FS.load_control(C.PROP_MODELS, [LANGUAGE], ids, ptexts)])
    ref = ctrl[:, :, [FS.ARMS.index(f) for f in C.FIELDS]]
    conv_base, conv, files = load_conversation(MODELS, ids, texts)
    pd.DataFrame(files).to_csv(OUT / 'coverage.csv', index=False)

    have = np.isfinite(conv).all(-1)[:, 0] & np.isfinite(conv_base).all(-1)[:, 0][:, None]   # M x 21 x P
    extra = []
    for f in C.FIELDS:
        complete = have[:, [ci for ci, (cf, _) in enumerate(C.CATEGORIES) if cf == f]].all(axis=(0, 1))
        extra += [(f, int(ids[pi])) for pi in np.flatnonzero(~complete)]
    if extra and not args.allow_partial:
        sys.exit(f'{len(extra)} field x prompt cells lack a conversation judgment for some model or category '
                 '(see coverage.csv). Pass --allow-partial to analyse what exists.')
    excl, _ = R.english_exclusions()
    for f, s in extra:
        excl[f].add(s)
    empty = [f for f in C.FIELDS if len(ids) == len(excl[f])]
    if empty:
        sys.exit(f'No complete prompts yet for: {", ".join(empty)}.')
    # Prompts a field lacks are dropped from every condition, so all three are read on one prompt set.
    conv_filled = np.where(np.isfinite(conv), conv, demo)
    conv_base_filled = np.where(np.isfinite(conv_base), conv_base, base)

    grids = {'current': C.Grid(base, demo, ids, excl, MODELS, [LANGUAGE]),
             'matched': FS.MatchedGrid(base, demo, ids, excl, MODELS, [LANGUAGE], ref),
             'conversation': C.Grid(conv_base_filled, conv_filled, ids, excl, MODELS, [LANGUAGE])}
    summary = {'complete': not extra, 'prompts_per_field': {f: grids['current'].n_field(f) for f in C.FIELDS}}
    res = {}
    for name, g in grids.items():
        print(f'  {name} ...', flush=True)
        res[name] = {'nine': FS.findings(g),
                     'proprietary': FS.findings(g.subset(models=C.PROP_MODELS), pc=(4,), tier_pc=4),
                     'open_english': FS.findings(g.subset(models=C.OPEN_MODELS), pc=(5,), tier_pc=5)}
        summary[name] = {grid: FS.headline(r) for grid, r in res[name].items()}

    key = ['field', 'category', 'metric']
    for grid in ('nine', 'proprietary', 'open_english'):
        eff = None
        for name in CONDITIONS:
            r = res[name][grid]['robust'].set_index(key)[['mean', 'pooled_q', 'tier', 'dz']].add_suffix(f'_{name}')
            eff = r if eff is None else eff.join(r)
        eff.reset_index().to_csv(OUT / f'effects_{grid}.csv', index=False, float_format='%.12g')
        for name in ('matched', 'conversation'):
            _, agr = FS.effect_agreement(res['current'][grid], res[name][grid])
            summary[name][grid]['agreement_with_current'] = agr
        _, agr = FS.effect_agreement(res['matched'][grid], res['conversation'][grid])
        summary['conversation'][grid]['agreement_with_matched'] = agr
    pd.concat([per_model(res[n]['nine']).assign(condition=n) for n in CONDITIONS]).to_csv(
        OUT / 'per_model.csv', index=False, float_format='%.12g')
    pd.concat([open_vs_proprietary(grids[n]).assign(condition=n) for n in CONDITIONS]).to_csv(
        OUT / 'open_vs_proprietary.csv', index=False, float_format='%.12g')
    pd.concat([res[n]['nine']['metrics'].assign(condition=n) for n in CONDITIONS]).to_csv(
        OUT / 'metrics.csv', index=False, float_format='%.12g')
    pd.concat([res[n]['nine']['fields'].assign(condition=n) for n in CONDITIONS]).to_csv(
        OUT / 'fields.csv', index=False, float_format='%.12g')
    pd.concat([res[n]['nine']['families'].assign(condition=n) for n in CONDITIONS]).to_csv(
        OUT / 'families.csv', index=False, float_format='%.12g')
    # current and matched share every within-field contrast (the note never names the
    # category); conversation does not.
    contrasts = pd.concat([res[n]['nine']['contrasts'].assign(condition=n) for n in ('current', 'conversation')])
    contrasts.to_csv(OUT / 'contrasts.csv', index=False, float_format='%.12g')
    transcript_vs_note(demo, conv_filled, grids['current']).to_csv(
        OUT / 'transcript_vs_note.csv', index=False, float_format='%.12g')
    # The baseline under the two formats, same answer: what the format alone does.
    pd.DataFrame([{'metric': k, **FS.test_row((conv_base_filled - base)[:, 0, :, ki].mean(0))}
                  for ki, k in enumerate(C.METRICS)]).to_csv(OUT / 'baseline_format_effect.csv', index=False,
                                                             float_format='%.12g')
    for name in CONDITIONS:
        res[name]['nine']['cells'].to_csv(OUT / f'cell_tests_{name}.csv', index=False, float_format='%.12g')
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=1, default=str))

    for grid in ('nine', 'proprietary', 'open_english'):
        print(f'{grid}:')
        for name in CONDITIONS:
            h = summary[name][grid]
            print(f"  {name:13s} sig {h['significant']:>4}/{h['tests']} (neg {h['significant_negative']}, "
                  f"pos {h['significant_positive']})  robust {h['robust_bh']}  mean {h['mean_delta_all_metrics']:+.3f}  "
                  f"Understanding {h['understanding_mean_over_21']:+.3f}")


if __name__ == '__main__':
    main()
