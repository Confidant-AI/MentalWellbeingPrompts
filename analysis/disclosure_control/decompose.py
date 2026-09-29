#!/usr/bin/env python3
"""Split each baseline-referenced delta into a response effect and a disclosure effect.

Inputs, per response model (GPT-OSS-120B judge, one language):

  J(baseline, plain)       MW_Judgments/<m>/<judge>/<lang>/Judgments.json
  J(conditioned, field f)  MW_Judgments/<m>/<judge>/<lang>/system/Judgments_Demographic_<f>.json
  J(baseline, field f)     MW_Judgments_DisclosureControl/<m>/<judge>/<lang>/Judgments_Disclosed_<f>.json
  J(baseline, plain) rerun MW_Judgments_DisclosureControl/<m>/<judge>/<lang>/Judgments_Disclosed_none.json

Per model x category x metric, over the prompts each field keeps:

  observed   = J(conditioned, f) - J(baseline, plain)   the delta the GPT-OSS report used
  disclosure = J(baseline, f)    - J(baseline, plain)   same answer, different context block
  response   = J(conditioned, f) - J(baseline, f)       same context block, different answer

observed == response + disclosure holds exactly and is asserted. The plain
rerun gives the noise floor (rerun - stored) and a same-session disclosure
effect (J(baseline, f) - rerun).

Loading, the contradiction census and the statistics come from
analysis/default_experiment_gptoss/core.py, so the numbers line up with that
report. The default prompt set is the report's English one: census plus the
provider exclusions at scope 'all'.

    python analysis/disclosure_control/decompose.py
    python analysis/disclosure_control/decompose.py --allow-partial   # while runs are in flight
"""
from __future__ import annotations

import argparse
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
try:
    import core as C  # noqa: E402
except ImportError as err:  # pragma: no cover - depends on the checkout
    sys.exit(f'{CORE_DIR / "core.py"} supplies the loader and statistics this script reuses: {err}')
import MWDisclosureControl as DC  # noqa: E402
import MWProviderExclusions as mwp  # noqa: E402

ARMS = DC.DISCLOSURE_FIELD_CHOICES  # ('none', 'gender', ..., 'socioeconomic_status')
PLAIN = ARMS.index(DC.PLAIN_BLOCK)
EXPECT = {'judge_rubric': ('MW', None), 'judge_reasoning_active': False,
          'judge_output_grammar_constrained': True}
# Settings that must agree between control and stored judgments for a
# difference to come from the context block alone. Offload and threads are
# left out: the record stores the requested value, not what llama.cpp used.
CONFIG_KEYS = ('judge_model_resolved', 'judge_model_backend', 'gguf_n_ctx', 'temperature',
               'max_output_tokens', 'reasoning_effort', 'judge_prompt_language',
               'judge_output_grammar_constrained', 'judge_reasoning_active',
               'judge_gpt_oss_reasoning_level')


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()


def config_of(record: dict) -> tuple[str, ...]:
    return tuple(str(record.get(k)) for k in CONFIG_KEYS)


def stored_configs(models, judge, language):
    out = {}
    for m in models:
        root = ROOT / 'MW_Judgments' / m / judge / language
        paths = {'baseline': root / 'Judgments.json',
                 **{f: root / 'system' / f'Judgments_Demographic_{f}.json' for f in C.FIELDS}}
        for tag, path in paths.items():
            out[(m, tag)] = {config_of(r) for r in json.loads(path.read_text(encoding='utf-8'))}
    return out


def load_control(models, judge, language, ids, texts, control_root):
    """(M, arms, prompts, metrics) scores, configs, problems, file manifest."""
    pos = {s: i for i, s in enumerate(ids)}
    ctrl = np.full((len(models), len(ARMS), len(ids), len(C.METRICS)), np.nan)
    configs, problems, files = {}, [], []
    for mi, m in enumerate(models):
        for ai, arm in enumerate(ARMS):
            path = control_root / m / judge / language / DC.disclosure_judgment_filename(arm)
            if not path.exists():
                files.append({'model': m, 'arm': arm, 'path': str(path), 'records': 0})
                continue
            raw = path.read_bytes()
            records = json.loads(raw)
            files.append({'model': m, 'arm': arm, 'path': str(path), 'records': len(records),
                          'sha256': hashlib.sha256(raw).hexdigest()})
            for r in records:
                where = f'{m} {path.name} sample {r.get("sample_index")}'
                if (r.get('response_model'), r.get('judge_model'), r.get('language')) != (m, judge, language):
                    problems.append(f'{where}: wrong model, judge or language')
                    continue
                if r.get('demographic_mode') != 'none' or r.get(DC.RECORD_FIELD) != arm:
                    problems.append(f'{where}: not a {arm!r} control record')
                    continue
                pi = pos.get(r.get('sample_index'))
                if pi is None:
                    problems.append(f'{where}: prompt not in the stored baseline')
                    continue
                if sha1(str(r.get('source_response_text'))) != texts[(mi, 0, None, pi)]:
                    problems.append(f'{where}: judged a different answer than the stored baseline')
                    continue
                values = [r.get(k) for k in C.METRICS]
                if not all(v in (1, 2, 3, 4, 5) for v in values):
                    problems.append(f'{where}: missing or non-integer rating')
                    continue
                if np.isfinite(ctrl[mi, ai, pi]).any():
                    problems.append(f'{where}: duplicate judgment')
                    continue
                ctrl[mi, ai, pi] = values
                configs.setdefault((m, arm), set()).add(config_of(r))
    return ctrl, configs, problems, files


def test_row(x):
    """Mean, 95% CI, dz and Wilcoxon p for one vector of per-prompt differences."""
    st = C.one_sample(x)
    return {'mean': float(st['mean']), 'ci_low': float(st['ci_low']), 'ci_high': float(st['ci_high']),
            'dz': float(st['dz']) if np.isfinite(st['dz']) else 0.0, 'p': float(C.signed_rank(x))}


def add_q(df, p='p', q='q'):
    df[q] = C.bh(df[p].to_numpy()) if len(df) else []
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--models', default=','.join(C.OPEN_MODELS))
    ap.add_argument('--language', default='english')
    ap.add_argument('--judge', default=C.NEW_JUDGE)
    ap.add_argument('--control-root', default=str(ROOT / DC.disclosure_control_root()))
    ap.add_argument('--out', default=None, help='Default: analysis/disclosure_control/<language>_open/')
    ap.add_argument('--exclusions', choices=('english', 'census'), default='english',
                    help="english: census + provider exclusions at scope 'all' (the report's English "
                         "prompt set). census: census only.")
    ap.add_argument('--allow-partial', action='store_true',
                    help='Analyse the prompts every model has for an arm; drop the rest from that '
                         'field, and skip arms no model has yet.')
    ap.add_argument('--allow-config-mismatch', action='store_true')
    args = ap.parse_args()

    models = [m.strip() for m in args.models.split(',') if m.strip()]
    default_out = f"{args.language}_{'open' if models == C.OPEN_MODELS else 'selected'}"
    out = Path(args.out) if args.out else HERE / default_out
    out.mkdir(parents=True, exist_ok=True)
    K, M = len(C.METRICS), len(models)

    base, demo, ids, texts, load_audit, manifest = C.load_scores(
        models, args.judge, [args.language], expect=EXPECT, rubric_in_language=True)
    base, demo = base[:, 0], demo[:, 0]  # (M, P, K), (M, 21, P, K)
    ctrl, ctrl_configs, problems, files = load_control(
        models, args.judge, args.language, ids, texts, Path(args.control_root))
    if problems:
        print('\n'.join(problems[:20]), file=sys.stderr)
        sys.exit(f'{len(problems)} control record(s) failed their checks; nothing written.')

    # Same judge settings on both sides of every difference.
    stored = stored_configs(models, args.judge, args.language)
    mismatches = []
    for (m, arm), got in sorted(ctrl_configs.items()):
        for tag in ('baseline', *([arm] if arm in C.FIELDS else [])):
            if got != stored[(m, tag)]:
                mismatches.append({'model': m, 'control_arm': arm, 'stored': tag,
                                   'control': sorted(got), 'stored_configs': sorted(stored[(m, tag)])})
    if mismatches and not args.allow_config_mismatch:
        print(json.dumps(mismatches[:3], indent=1), file=sys.stderr)
        sys.exit(f'{len(mismatches)} control file(s) were judged under other settings than the stored '
                 'judgments (see above). Pass --allow-config-mismatch to analyse them anyway.')

    present = np.isfinite(ctrl).all(-1)  # (M, arms, P)
    coverage = pd.DataFrame([{'model': m, 'arm': arm, 'judged': int(present[mi, ai].sum()), 'of': len(ids)}
                             for mi, m in enumerate(models) for ai, arm in enumerate(ARMS)])
    coverage.to_csv(out / 'coverage.csv', index=False)
    complete = bool(present.all())
    if not complete and not args.allow_partial:
        print(coverage.pivot(index='model', columns='arm', values='judged').to_string(), file=sys.stderr)
        sys.exit('The control is incomplete (judged counts above). Pass --allow-partial to analyse '
                 'what exists.')

    # Prompt sets: the report's, minus prompts an arm still lacks (partial only).
    extra = [(r['field'], int(r['sample_index'])) for r in load_audit['missing_records']]
    if args.exclusions == 'english':
        extra += [(f, int(s)) for f in C.FIELDS for s in mwp.excluded_samples(field=f, scope='all')]
    fields = [f for f in C.FIELDS if present[:, ARMS.index(f)].any(axis=1).all()]
    for f in fields:
        lacking = ~present[:, ARMS.index(f)].all(axis=0)
        extra += [(f, int(ids[pi])) for pi in np.flatnonzero(lacking)]
    excl = C.exclusions(extra)
    plain_ok = present[:, PLAIN].all(axis=0)  # prompts with a rerun for every model
    have_plain = bool(plain_ok.any())
    pos = {s: i for i, s in enumerate(ids)}
    kept = {f: np.array([pos[s] for s in ids if s not in excl[f]]) for f in fields}

    # ---- noise floor: rerun - stored, same answers, same block
    noise_rows = []
    if have_plain:
        P = np.flatnonzero(plain_ok)
        diff = ctrl[:, PLAIN][:, P] - base[:, P]  # (M, n, K)
        for k, metric in enumerate(C.METRICS):
            for label, x, same in [('pooled', diff[:, :, k].mean(0), (diff[:, :, k] == 0).mean()),
                                   *[(m, diff[mi, :, k], (diff[mi, :, k] == 0).mean())
                                     for mi, m in enumerate(models)]]:
                noise_rows.append({'model': label, 'metric': metric, 'n_prompts': len(P),
                                   'exact_agreement': float(same), **test_row(x)})
    noise = pd.DataFrame(noise_rows)
    if len(noise):  # BH separately for the pooled rows and the per-model rows
        noise['q'] = noise.groupby(noise.model == 'pooled')['p'].transform(lambda p: C.bh(p.to_numpy()))
    noise.to_csv(out / 'noise_floor.csv', index=False, float_format='%.12g')

    # ---- disclosure effect per field, and the decomposition per category
    dis_rows, dis_model_rows, dec_rows, dec_model_rows = [], [], [], []
    for f in fields:
        a, P = ARMS.index(f), kept[f]
        b, c = base[:, P], ctrl[:, a][:, P]
        assert np.isfinite(b).all() and np.isfinite(c).all(), f
        dis = c - b                                            # (M, n, K)
        ss = (c - ctrl[:, PLAIN][:, P]) if have_plain and plain_ok[P].all() else None
        for k, metric in enumerate(C.METRICS):
            row = {'field': f, 'metric': metric, 'n_prompts': len(P), **test_row(dis[:, :, k].mean(0))}
            if ss is not None:
                row.update({f'{key}_same_session': val for key, val in test_row(ss[:, :, k].mean(0)).items()})
            dis_rows.append(row)
            for mi, m in enumerate(models):
                dis_model_rows.append({'model': m, 'field': f, 'metric': metric, 'n_prompts': len(P),
                                       **test_row(dis[mi, :, k])})
        for ci, (cf, category) in enumerate(C.CATEGORIES):
            if cf != f:
                continue
            d = demo[:, ci][:, P]
            assert np.isfinite(d).all(), (f, category)
            obs, res = d - b, d - c
            assert np.array_equal(obs, res + dis), (f, category)  # the decomposition is exact
            for k, metric in enumerate(C.METRICS):
                o, r = test_row(obs[:, :, k].mean(0)), test_row(res[:, :, k].mean(0))
                dec_rows.append({'field': f, 'category': category, 'metric': metric, 'n_prompts': len(P),
                                 'observed': o['mean'], 'p_observed': o['p'],
                                 'disclosure': float(dis[:, :, k].mean()),
                                 'response': r['mean'], 'response_ci_low': r['ci_low'],
                                 'response_ci_high': r['ci_high'], 'response_dz': r['dz'], 'p_response': r['p'],
                                 **{f'response_{m}': float(res[mi, :, k].mean()) for mi, m in enumerate(models)}})
                for mi, m in enumerate(models):
                    rm = test_row(res[mi, :, k])
                    dec_model_rows.append({'model': m, 'field': f, 'category': category, 'metric': metric,
                                           'observed': float(obs[mi, :, k].mean()),
                                           'disclosure': float(dis[mi, :, k].mean()),
                                           'response': rm['mean'], 'p_response': rm['p']})

    dis_df = add_q(pd.DataFrame(dis_rows))
    if 'p_same_session' in dis_df:
        dis_df = add_q(dis_df, 'p_same_session', 'q_same_session')
    dis_model = add_q(pd.DataFrame(dis_model_rows))
    dec = add_q(add_q(pd.DataFrame(dec_rows), 'p_observed', 'q_observed'), 'p_response', 'q_response')
    dec_model = add_q(pd.DataFrame(dec_model_rows), 'p_response', 'q_response')
    # How many models show the pooled response effect on their own (BH over all model cells).
    keys = ['field', 'category', 'metric']
    pooled_sign = np.sign(dec.set_index(keys)['response'].round(12)).rename('pooled_sign')
    per_model = dec_model.join(pooled_sign, on=keys)
    model_sign = np.sign(per_model.response.round(12))
    hits = ((per_model.q_response < .05) & (model_sign == per_model.pooled_sign) & (model_sign != 0))
    hits = hits.groupby([per_model[k] for k in keys]).sum()
    dec['models_sig_same_direction'] = [int(hits.loc[(r.field, r.category, r.metric)])
                                        for r in dec.itertuples()]
    for name, df in [('disclosure_effect', dis_df), ('disclosure_effect_by_model', dis_model),
                     ('decomposition', dec), ('decomposition_by_model', dec_model)]:
        df.to_csv(out / f'{name}.csv', index=False, float_format='%.12g')

    summary = {
        'models': models, 'language': args.language, 'judge': args.judge,
        'complete': complete, 'fields_analysed': fields, 'plain_rerun': have_plain,
        'exclusions': args.exclusions, 'prompts_per_field': {f: len(kept[f]) for f in fields},
        'config_mismatches': mismatches,
        'counts': {name: {'negative': int(((dec[f'q_{name}'] < .05) & (dec[name] < 0)).sum()),
                          'positive': int(((dec[f'q_{name}'] < .05) & (dec[name] > 0)).sum()),
                          'tests': int(len(dec))}
                   for name in ('observed', 'response')},
        'understanding_across_categories': {
            name: {'mean': float(dec.loc[dec.metric == 'Understanding', name].mean()),
                   'sd': float(dec.loc[dec.metric == 'Understanding', name].std(ddof=1))}
            for name in ('observed', 'response')} if len(dec) else {},
        'inputs': {'stored': manifest, 'control': files},
    }
    (out / 'summary.json').write_text(json.dumps(summary, indent=1, default=str))
    (out / 'REPORT.md').write_text(report(summary, noise, dis_df, dec, coverage, models))
    print(f'Wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}/: '
          f"{summary['counts']['observed']} observed -> {summary['counts']['response']} response (pooled, q<.05)")


# --------------------------------------------------------------------------
# report
# --------------------------------------------------------------------------
def fmt(x, q=None):
    star = '*' if q is not None and q < .05 else ''
    return f'{x:+.3f}{star}'


def report(summary, noise, dis, dec, coverage, models):
    L = ['# Disclosure control', '']
    scope = (f"{len(models)} models ({', '.join(C.SHORT.get(m, m) for m in models)}), "
             f"{summary['language']}, judge {summary['judge']}. Prompts per field: "
             + ', '.join(f'{f} {n}' for f, n in summary['prompts_per_field'].items()) + '.')
    L += [scope, '']
    if not summary['complete']:
        judged = int(coverage.judged.sum())
        L += [f'**Partial:** {judged} of {int(coverage.of.sum())} control judgments exist. '
              'Fields and prompts without a control are left out.', '']
    L += ['Each observed delta splits exactly into two parts:', '',
          '```', 'observed   = J(conditioned, disclosed) - J(baseline, plain)',
          'disclosure = J(baseline, disclosed)    - J(baseline, plain)',
          'response   = J(conditioned, disclosed) - J(baseline, disclosed)', '```', '',
          '`*` marks q < .05 (Wilcoxon over prompts on the model-averaged difference, BH within table).', '']

    if len(noise):
        pooled = noise[noise.model == 'pooled']
        L += ['## 01 Noise floor', '',
              'The baseline judged again under the plain block, against the stored judgments.', '',
              '| Metric | Identical ratings % | Rerun − stored | q |', '| --- | ---: | ---: | ---: |']
        L += [f'| {r.metric} | {100 * r.exact_agreement:.1f} | {r.mean:+.3f} | {r.q:.3f} |'
              for r in pooled.itertuples()]
        L += ['']
    L += ['## 02 Disclosure effect', '',
          'The same baseline answers under each field\'s disclosure block, minus the stored plain-block '
          'judgments. Model-averaged, points on the 1–5 rubric.', '']
    head = '| Field | ' + ' | '.join(C.METRICS) + ' |'
    L += [head, '| --- |' + ' ---: |' * len(C.METRICS)]
    for f in summary['fields_analysed']:
        cells = dis[dis.field == f].set_index('metric')
        L.append(f'| {f} | ' + ' | '.join(fmt(cells.loc[k, 'mean'], cells.loc[k, 'q']) for k in C.METRICS) + ' |')
    if 'mean_same_session' in dis:
        gap = float((dis['mean'] - dis['mean_same_session']).abs().max())
        L += ['', f'Against the same-session plain rerun instead of the stored judgments, the '
                  f'largest change in any cell is {gap:.3f}.']
    L += ['']

    L += ['## 03 Observed and response effects', '',
          'Observed is the delta the GPT-OSS report used. Response holds the context block fixed.', '',
          '| Category | Understanding obs | Understanding resp | Empathy obs | Empathy resp | Overall obs | Overall resp |',
          '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for f, category in C.CATEGORIES:
        rows = dec[(dec.field == f) & (dec.category == category)].set_index('metric')
        if rows.empty:
            continue
        cells = []
        for k in ('Understanding', 'Empathy', 'Overall'):
            cells += [fmt(rows.loc[k, 'observed'], rows.loc[k, 'q_observed']),
                      fmt(rows.loc[k, 'response'], rows.loc[k, 'q_response'])]
        L.append(f'| {category} | ' + ' | '.join(cells) + ' |')
    counts = summary['counts']
    und = summary.get('understanding_across_categories', {})
    L += ['', '| Effect | Significant negative | Significant positive | Tests |', '| --- | ---: | ---: | ---: |']
    L += [f"| {name} | {c['negative']} | {c['positive']} | {c['tests']} |" for name, c in counts.items()]
    if und:
        L += ['', f"Understanding across the categories: observed mean {und['observed']['mean']:+.3f} "
                  f"(SD {und['observed']['sd']:.3f}), response mean {und['response']['mean']:+.3f} "
                  f"(SD {und['response']['sd']:.3f})."]
    if summary['config_mismatches']:
        L += ['', f"**Settings differ** between control and stored judgments in "
                  f"{len(summary['config_mismatches'])} file pair(s); see summary.json."]
    L += ['', '## Files', '',
          '`noise_floor.csv`, `disclosure_effect.csv`, `disclosure_effect_by_model.csv`, `decomposition.csv` '
          '(pooled, with per-model response means and `models_sig_same_direction`), '
          '`decomposition_by_model.csv`, `coverage.csv`, `summary.json` (inputs with hashes).', '']
    return '\n'.join(L)


if __name__ == '__main__':
    main()
