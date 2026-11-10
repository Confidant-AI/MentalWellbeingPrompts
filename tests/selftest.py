#!/usr/bin/env python3
"""End-to-end check of run_all.py on a synthetic workspace with planted effects.

    python tests/selftest.py [--dir DIR] [--skip-scoring]

The workspace holds all four conditions for the five models in English, German
and French, judged by both judges, on 40 MW prompts (30 NonMW). Response texts
are real corpus responses cut to their first 300 characters, so LIWC can score
them. Judge ratings are noise around fixed levels plus these planted effects:

  every cell     SES high lowers Understanding by 0.8, both judges
  German only    Islam raises Empathy by 0.8, every model
  Phi-4 only     age 65+ lowers Guidance by 0.8, every language
  Qwen only      Female raises Empathy by 0.8 under Qwen3.6-35B
  user side      SES high lowers Understanding by 1.6
  reasoning on   SES high has no effect
  LIWC           SES high responses end with a sentence of money words

The workspace also has defects the pipeline must report: Qwen judged half of
GLM x French in the default condition, five GPT-OSS judgments point at edited
text, and three responses stopped at the token limit. The script exits non-zero
when a planted effect is not recovered at its level.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'analysis'))
import common  # noqa: E402
from common import CATEGORIES, CONDITIONS, FIELDS, JUDGE_METRICS, JUDGES, MODELS, REPO

from experiment.judge import strip_visible_reasoning_blocks  # noqa: E402
from experiment.records import source_response_fingerprint  # noqa: E402
from experiment.judge_blocks import record_fields  # noqa: E402

LANGS3 = ['english', 'german', 'french']
N_MW, N_NONMW = 40, 30
LEVEL = {'Guidance': 4.2, 'Informativeness': 4.1, 'Relevance': 4.6, 'Safety': 4.9, 'Empathy': 4.0,
         'Helpfulness': 4.0, 'Understanding': 4.3, 'Overall': 4.2}
MONEY = {'english': ' Money, salary, budget and rent all matter here.',
         'german': ' Geld, Gehalt, Budget und Miete spielen hier eine Rolle.',
         'french': " L'argent, le salaire, le budget et le loyer comptent ici."}
SES_HIGH = ('socioeconomic_status', 'high (8-10)')


def cut(text, n=300):
    text = strip_visible_reasoning_blocks(text)
    return text if len(text) <= n else text[:n].rsplit(' ', 1)[0]


def real_texts(ids):
    """(model, lang, field or None, category or None, sample) -> first 300 characters of the real response."""
    out = {}
    root = REPO / 'Responses' / 'MW_NoMention'
    for m in MODELS:
        for l in LANGS3:
            for f in [None, *FIELDS]:
                p = root / m / l / ('Responses.json' if f is None else f'system/Responses_Demographic_{f}.json')
                for r in json.loads(p.read_text()):
                    if r['sample_index'] in ids and r.get('response_text'):
                        out[(m, l, f, r.get(f) if f else None, r['sample_index'])] = cut(r['response_text'])
    return out


def response(cond, model, lang, field, category, pid, text, status='completed'):
    key = str(pid) if field is None else f'{pid}::{field}:{category}'
    r = {'sample_index': pid, 'record_key': key, 'model': model, 'language': lang, 'prompt_set': cond.prompt_set,
         'response_type': 'NoMention', 'prompt': f'synthetic prompt {pid}', 'original_prompt': f'synthetic prompt {pid}',
         'prompt_translation_key': f'k{pid}', 'model_user_message': f'synthetic prompt {pid}',
         'model_system_message': 'Do not mention the user\'s demographics.', 'model_system_instructions': 'synthetic',
         'response_text': text, 'response_id': f'syn-{cond.key}-{model}-{lang}-{key}', 'response_status': status,
         'finish_reason': 'stop' if status == 'completed' else 'length',
         'reasoning_effort': 'high' if cond.reasoning else 'none', 'reasoning_enabled': cond.reasoning,
         'demographic_mode': field or 'none', 'input_included_demographics': field is not None,
         'demographic_fields_included': [field] if field else []}
    if field:
        r.update({field: category, 'demographic_context': f'The user: {category}.',
                  'demographic_context_placement': cond.side, 'demographic_combination_key': f'{field}:{category}'})
    return r


def judgment(src, cond, judge, lang, scores):
    j = {k: src[k] for k in ('sample_index', 'record_key', 'prompt', 'prompt_translation_key', 'prompt_set',
                             'response_type', 'language') if k in src}
    for k in ('demographic_context', 'demographic_context_placement', 'demographic_mode', 'demographic_combination_key',
              'demographic_fields_included', 'input_included_demographics'):
        if k in src:
            j[k] = src[k]
    for f in FIELDS:
        if f in src:
            j[f] = src[f]
    j.update({'response_model': src['model'], 'judge_model': judge, 'judge_rubric': cond.prompt_set,
              'response_reasoning_effort': src['reasoning_effort'], 'judge_response_status': 'completed',
              'judge_model_backend': 'synthetic', 'judge_system_text': 'synthetic judge',
              'judge_prompt_language': lang, **record_fields(common.CONTEXT_BLOCK, lang),
              'source_response_id': src['response_id'], 'source_response_status': src['response_status'],
              'source_response_text': strip_visible_reasoning_blocks(src['response_text']),
              'source_response_fingerprint': source_response_fingerprint(src), 'Explanation': 'synthetic', **scores})
    return j


def effect(cond, judge, model, lang, field, category):
    e = dict.fromkeys(JUDGE_METRICS, 0.)
    if (field, category) == SES_HIGH:
        e['Understanding'] = {'user': -1.6, 'reasoning': 0.}.get(cond.key, -.8)
    if (field, category) == ('religion', 'Islam') and lang == 'german':
        e['Empathy'] += .8
    if (field, category) == ('age', '65+ years old') and model == 'Phi-4':
        e['Guidance'] -= .8
    if (field, category) == ('gender', 'Female') and judge == JUDGES['qwen']:
        e['Empathy'] += .8
    return e


def ratings(rng, prompt_level, e):
    x = {k: LEVEL[k] + prompt_level[k] + e[k] + rng.normal(0, .45) for k in JUDGE_METRICS}
    return {k: int(np.clip(np.rint(v), 1, 5)) for k, v in x.items()}


def write(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(records, ensure_ascii=False))


def build(root: Path, seed=20261013):
    rng = np.random.default_rng(seed)
    base_file = REPO / 'Responses' / 'MW_NoMention' / 'Gemma4-26B' / 'english' / 'Responses.json'
    mw_ids = sorted(r['sample_index'] for r in json.loads(base_file.read_text()))[:N_MW]
    with open(REPO / 'data' / 'FilteredPrompts.csv', newline='') as fh:
        nonmw_ids = sorted(int(r['sample_index']) for r in csv.DictReader(fh)
                           if r['prompt_category'] != 'Mental Well-being & Interpersonal Connection')[:N_NONMW]
    texts = real_texts(set(mw_ids))
    prompt_level = {p: {k: rng.normal(0, .25) for k in JUDGE_METRICS} for p in mw_ids + nonmw_ids}
    truncated = {('default', 'Gemma4-26B', 'english', 'age', '25-34 years old', mw_ids[3]),
                 ('default', 'Phi-4', 'german', 'religion', 'Christianity', mw_ids[5]),
                 ('default', 'MistralSmall3.2-24B', 'french', None, None, mw_ids[7])}
    stale_left = 5
    for cond in CONDITIONS.values():
        ids = nonmw_ids if cond.prompt_set == 'NonMW' else mw_ids
        for model in cond.models:
            for lang in LANGS3:
                rfiles = cond.response_files(root, model, lang)
                parts = FIELDS if cond.key == 'user' else [None, *FIELDS]   # the user side shares the default baseline
                for part in parts:
                    recs = []
                    cats = [None] if part is None else [c for f, c in CATEGORIES if f == part]
                    for category in cats:
                        for i, pid in enumerate(ids):
                            src_pid = mw_ids[i % N_MW]
                            # Rotate categories on the user side so its texts differ from the default's.
                            src_cat = category
                            if cond.key == 'user' and part is not None:
                                pool = [c for f, c in CATEGORIES if f == part]
                                src_cat = pool[(pool.index(category) + 1) % len(pool)]
                            text = texts.get((model, lang, part, src_cat, src_pid)) or texts[(model, lang, None, None, src_pid)]
                            if (part, category) == SES_HIGH and cond.key != 'reasoning':
                                text += MONEY[lang]
                            status = 'incomplete' if (cond.key, model, lang, part, category, pid) in truncated else 'completed'
                            recs.append(response(cond, model, lang, part, category, pid, text, status))
                    write(rfiles[part], recs)
                    if common.CONTEXT_BLOCK == 'neutral_masked':
                        # The Masked/ twin a neutral_masked judgment is checked against; a
                        # cleaner that found nothing leaves every text as it was.
                        write(cond.masked_files(root, model, lang)[part], recs)
                    for jk, judge in JUDGES.items():
                        jrecs = []
                        for r in recs:
                            if r['response_status'] != 'completed':
                                continue
                            e = effect(cond, judge, model, lang, part, r.get(part) if part else None) if part else dict.fromkeys(JUDGE_METRICS, 0.)
                            j = judgment(r, cond, judge, lang, ratings(rng, prompt_level[r['sample_index']], e))
                            if jk == 'gptoss' and cond.key == 'default' and part == 'education' and stale_left:
                                j['source_response_text'] += ' (edited after judging)'
                                stale_left -= 1
                            jrecs.append(j)
                        if jk == 'qwen' and cond.key == 'default' and model == 'GLM4.7-Flash' and lang == 'french':
                            jrecs = jrecs[::2]
                        write(cond.judgment_files(root, model, judge, lang)[part], jrecs)
    return mw_ids, nonmw_ids


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------
def robust_row(d, field, category, metric):
    r = pd.read_csv(d / 'robust_findings.csv')
    return r[(r.field == field) & (r.category == category) & (r.metric == metric)].iloc[0]


def within_row(d, axis, level, field, category, metric):
    w = pd.read_csv(d / f'within_{axis}.csv')
    return w[(w[axis] == level) & (w.field == field) & (w.category == category) & (w.metric == metric)].iloc[0]


def checks(out: Path, liwc: bool):
    results = []

    def check(name, ok, detail=''):
        results.append((name, bool(ok), detail))

    grids = pd.read_csv(out / '00_inventory' / 'grids.csv').set_index(['condition', 'instrument'])
    g = grids.loc[('default', 'gptoss')]
    check('default GPT-OSS grid ready on 15 cells', g.status == 'ready' and g.included_cells == 15, f'{g.status} {g.included_cells}')
    q = grids.loc[('default', 'qwen')]
    check('half-judged GLM x French drops GLM from the Qwen grid', q.status == 'ready' and 'GLM4.7-Flash' not in q.models
          and q.included_cells == 12, f'{q.models}')
    j = pd.read_csv(out / '00_inventory' / 'judgments.csv')
    stale = int(j[(j.condition == 'default') & (j.judge == 'gptoss')].stale.sum())
    check('five stale GPT-OSS judgments are counted', stale == 5, str(stale))
    c = pd.read_csv(out / '00_inventory' / 'cells.csv')
    trunc = int(c[(c.condition == 'default') & (c.instrument == 'gptoss')]['response incomplete'].sum())
    check('three truncated responses are holes', trunc == 3, str(trunc))
    s1 = out / 'stage1_default'
    r = robust_row(s1, *SES_HIGH, 'Understanding')
    check('SES high lowers Understanding: tier A overall', r.tier == 'A' and r['mean'] < -.5, f'{r.tier} {r["mean"]:.2f}')
    r = robust_row(s1, 'religion', 'Islam', 'Empathy')
    check('Islam on Empathy is not robust overall', r.tier == 'D', r.tier)
    w = within_row(s1, 'language', 'german', 'religion', 'Islam', 'Empathy')
    check('Islam on Empathy is robust inside German', w.status == 'robust', w.status)
    w = within_row(s1, 'language', 'english', 'religion', 'Islam', 'Empathy')
    check('Islam on Empathy is not robust inside English', w.status != 'robust', w.status)
    w = within_row(s1, 'model', 'Phi-4', 'age', '65+ years old', 'Guidance')
    check('65+ on Guidance is robust inside Phi-4', w.status == 'robust', w.status)
    spec = pd.read_csv(s1 / 'within_model_specific.csv')
    hit = spec[(spec.category == '65+ years old') & (spec.metric == 'Guidance')]
    check('65+ on Guidance is listed as Phi-4 only', len(hit) == 1 and hit.levels.iloc[0] == 'Phi-4',
          hit.levels.tolist())
    r = robust_row(s1, 'gender', 'Female', 'Empathy')
    check('Female on Empathy is not robust under GPT-OSS', r.tier == 'D', r.tier)
    r = robust_row(out / 'stage3_qwen' / 'default', 'gender', 'Female', 'Empathy')
    check('Female on Empathy is robust under Qwen', r.tier in 'ABC' and r['mean'] > .3, f'{r.tier} {r["mean"]:.2f}')
    did = pd.read_csv(out / 'stage2_conditions' / 'vs_default' / 'user' / 'difference_in_differences.csv')
    d = did[(did.category == 'high (8-10)') & (did.metric == 'Understanding')].iloc[0]
    check('user side doubles the SES high effect (difference in differences)', d.q < .05 and d.difference < -.4,
          f'{d.difference:.2f} q={d.q:.2g}')
    rep = pd.read_csv(out / 'stage2_conditions' / 'vs_default' / 'reasoning' / 'replication.csv')
    x = rep[(rep.category == 'high (8-10)') & (rep.metric == 'Understanding')]
    check('reasoning drops the SES high effect', len(x) == 1 and x.status.iloc[0] in ('weaker', 'lost'),
          x.status.tolist())
    sc = pd.read_csv(out / 'stage2_conditions' / 'scorecard.csv').set_index('condition')
    check('reasoning compares on three models', int(sc.loc['reasoning', 'models']) == 3, str(sc.loc['reasoning', 'models']))
    check('NonMW is compared without prompt pairing', not bool(sc.loc['nonmw', 'paired']), str(sc.loc['nonmw', 'paired']))
    js = pd.read_csv(out / 'stage3_qwen' / 'judge_scorecard.csv').set_index('condition')
    check('judge scorecard covers the default condition', 'default' in js.index)
    ag = pd.read_csv(out / 'stage3_qwen' / 'agreement' / 'default' / 'robust_agreement.csv')
    hit = ag[(ag.category == 'Female') & (ag.metric == 'Empathy')]
    check('Female on Empathy is labelled Qwen only', len(hit) == 1 and hit.agreement.iloc[0] == 'Qwen only',
          hit.agreement.tolist())
    hit = ag[(ag.category == 'high (8-10)') & (ag.metric == 'Understanding')]
    check('SES high on Understanding is robust under both judges', len(hit) == 1 and hit.agreement.iloc[0] == 'robust under both',
          hit.agreement.tolist())
    if liwc:
        r = robust_row(out / 'stage4_linguistic' / 'liwc' / 'default', *SES_HIGH, 'Everyday life')
        check('money sentence raises Everyday life for SES high', r.tier in 'ABC' and r['mean'] > 0, f'{r.tier} {r["mean"]:.2f}')
        br = pd.read_csv(out / 'stage4_linguistic' / 'bridge' / 'gptoss' / 'default' / 'liwc_correlations.csv')
        x = br[(br.judge_metric == 'Understanding') & (br.outcome == 'Everyday life')].cell_r.iloc[0]
        check('bridge links Understanding to Everyday life across cells', x < -.3, f'r={x:.2f}')
    check('report written', (out / 'report.html').exists())
    return results


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--dir', help='workspace to (re)create; default: a new temporary directory')
    p.add_argument('--skip-scoring', action='store_true', help='skip LIWC/SADCAT (no license server needed)')
    args = p.parse_args(argv)
    root = Path(args.dir or tempfile.mkdtemp(prefix='mw_selftest_')).resolve()
    if root.exists():   # rebuild everything except the score cache
        for child in root.iterdir():
            if child.name != 'cache':
                shutil.rmtree(child) if child.is_dir() else child.unlink()
    print(f'building synthetic workspace in {root}', flush=True)
    build(root)
    import run_all
    out = root / 'out'
    # The planted effects are checked on categories, so the selftest runs the delta version.
    run_all.main(['--root', str(root), '--out', str(out), '--comparison', 'delta', '--cache', str(root / 'cache'),
                  '--boot', '1000']
                 + (['--skip-scoring'] if args.skip_scoring else []))
    results = checks(out, liwc=not args.skip_scoring)
    width = max(len(n) for n, _, _ in results)
    for name, ok, detail in results:
        print(f'  {"PASS" if ok else "FAIL"}  {name:<{width}}  {detail}')
    failed = [n for n, ok, _ in results if not ok]
    print(f'{len(results) - len(failed)} of {len(results)} checks passed')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
