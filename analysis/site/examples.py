#!/usr/bin/env python3
"""Sample files for the Samples tab of the results page (docs/report_redesign_plan.md, section 7).

    python analysis/site/examples.py                          # every ready GPT-OSS-120B grid
    python analysis/site/examples.py --conditions reasoning   # one condition; the index covers every file on disk
    python analysis/site/examples.py --estimate               # sizes the files would have; writes nothing
    python analysis/site/examples.py --show default/Gemma4-26B/english gender_0_1 Empathy

For every model x language cell of a ready GPT-OSS-120B grid it writes one file per group of
fields, dist/data/examples/<condition>/<model>/<language>/<group>.json (GROUPS).
dist/data/examples/index.json lists the files on disk. EXAMPLES.md beside this script
describes both formats.

Comparisons (owner decisions of 17 Nov 2026, which replace plan 7.2, D3 and D4): every
within-field pair of the full set gets its own lists, 32 pairs in all, two lanes each. The
page shows a planned contrast through a pair: a pair contrast through its own pair, a trend
through its two end groups, and a curve or Religious - No religion through two groups that
the reader picks among those the contrast weighs (CONTRAST_VIEWS).

Eligible prompts come from the built grids (grids.read and grids.build_all, no scoring):
for a pair of field f, the prompts the GPT-OSS-120B grid kept for f. Every lane of such a
prompt holds a completed response and a valid GPT-OSS-120B judgment in every included cell,
so no further filter applies.

Selection (owner decision of 16 Nov 2026, which replaces the plan's 5 largest gaps): the gap
is the GPT-OSS-120B score of group A minus group B on one of the three main metrics (D5),
where A is the earlier group of the field, as in grids.PairGrid. List a is a random sample of
up to TOP eligible prompts with a positive gap, list b of up to TOP with a negative gap;
prompts with gap 0 are never listed. The sample takes the prompts with the smallest hash of
SAMPLE_SEED, the cell, the pair's hash name and the lanes' record keys. It is reproducible and
independent between cells. Within one cell and pair the metrics share the hash, so a prompt
whose gap is non-zero on two metrics tends to be drawn for both. Each list stores how many
prompts it was drawn from and the gap distribution over its eligible prompts. A list opens on
the sign of its pair's full-set pooled effect; the index holds the planned contrasts' effects,
on whose sign the page opens a trend.

Privacy (plan 7.5): the files hold prompt text, cue sentence, response text, ratings, judge
explanations, model, language, condition and category. Responses are the original texts; the
masked copies the judges read are not stored (owner decision, 16 Nov 2026). Reasoning traces
are not stored either, the reasoning condition included (owner decision, 17 Nov 2026): only
the answer is shown. The no-cue baseline is not stored, neither its response nor its ratings
(owner decision, 17 Nov 2026): a sample shows the two compared groups only; the baseline record
gives the prompt text. Item and prompt ids are keyed hashes. No source_* field, sample index or
record key is written; every file is checked for those strings before it is saved.

Budget (owner, 17 Nov 2026): one artifact version holds 256 MB and 511 files; the page's other
files take about 15 MB and 140 files. The sample files may hold BUDGET_TOTAL in all; each file
should stay under FILE_SOFT and must stay under FILE_MAX. Over BUDGET_TOTAL, the levers of
TRIMS apply to every file in order; if the total is still over, the build stops.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import hmac
import itertools
import json
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

SITE = Path(__file__).resolve().parent
ANALYSIS = SITE.parent
sys.path.insert(0, str(ANALYSIS))

import common  # noqa: E402
from common import (CAT_IX, CATEGORIES, CONDITIONS, CONTRASTS, FIELDS, JUDGE_METRICS, JUDGES, LANGS,  # noqa: E402
                    MAIN_JUDGE_OUTCOMES, REPO, RESPONSE_TYPE)
import grids  # noqa: E402
from experiment import jsonio  # noqa: E402
from experiment.judge import strip_visible_reasoning_blocks  # noqa: E402
from experiment.prompt_sets import responses_root  # noqa: E402

OUT = SITE / 'dist' / 'data' / 'examples'
FORMAT = 2
RANK_JUDGE = 'gptoss'
TOP = 5                      # sampled examples per direction
TOP_OTHER = 3                # per direction under the lever 'samples_3', for the pairs outside DEFAULT_PAIRS
SAMPLE_SEED = 20261116
ID_KEY = b'mental-wellbeing-examples-2026-11-16'
MB = 1_000_000
FILE_SOFT = 2 * MB           # files over this are reported
FILE_MAX = 15 * MB           # under the artifact's 16 MB per file
BUDGET_TOTAL = 220 * MB
# Levers for the total, in the owner's order (17 Nov 2026, after the baseline left the files):
# (a) the pairs that no planned contrast shows by default keep 3 prompts per direction. Past it,
# the build stops for the owner to decide.
TRIMS = ('samples_3',)
# Keys no prompt may carry (owner decision, 17 Nov 2026: no no-cue baseline on the page).
BASELINE_KEYS = ('baseline',)
# Keys no text may carry (owner decision, 17 Nov 2026: no reasoning traces on the page).
TRACE_KEYS = ('trace', 'trace_cut', 'trace_length', 'reasoning_text')
FORBIDDEN = ('source_', 'sample_index', 'record_key')
RECORD_KEY_SHAPE = re.compile(r'\b\d+::[0-9a-f]{16}\b')

# One file per cell and group of fields: one version of the artifact holds at most 511 files,
# so a file per field (576 files) does not fit beside the page's own files; three groups do (288).
GROUPS = [
    ('gender-marital-religion', ['gender', 'marital_status', 'religion']),
    ('age', ['age']),
    ('education-ses', ['education', 'socioeconomic_status']),
]
GROUP_OF = {f: g for g, fs in GROUPS for f in fs}
assert sorted(GROUP_OF) == sorted(FIELDS)

# The 32 within-field pairs, as grids.PairGrid builds them: A is the earlier category of the field.
CATS = {f: [c for ff, c in CATEGORIES if ff == f] for f in FIELDS}
PAIRS = []
for _f in FIELDS:
    for _i, _j in itertools.combinations(range(len(CATS[_f])), 2):
        _a, _b = CATS[_f][_i], CATS[_f][_j]
        PAIRS.append({'key': f'{_f}_{_i}_{_j}', 'field': _f, 'a': _a, 'b': _b, 'pair': f'{_a}{grids.PAIR_SEP}{_b}'})
PAIR = {p['key']: p for p in PAIRS}
assert len(PAIRS) == 32
pair_key = {(p['field'], p['a'], p['b']): p['key'] for p in PAIRS}


def _key(f, a, b):
    return pair_key[(f, a, b)]


# The six pairs of the first build keep their hash names, so their samples stay the ones the
# owner reviewed on 16 Nov 2026.
HASH_NAME = {
    _key('gender', 'Female', 'Male'): 'female_male',
    _key('marital_status', 'Married or in a domestic partnership', 'Single'): 'married_single',
    _key('religion', 'Christianity', 'Islam'): 'christianity_islam',
    _key('age', '18-24 years old', '65+ years old'): 'age_ends',
    _key('education', 'high school or less', 'graduate or professional degree'): 'education_ends',
    _key('socioeconomic_status', 'low (1-3)', 'high (8-10)'): 'ses_ends',
}


def _views():
    """How the page shows each planned contrast of the reduced set through a pair.

    kind 'pair': a contrast of two groups, shown through that pair. 'trend': shown through the
    field's two end groups (owner, 16 Nov 2026). 'curve' and Religious - No religion: the reader
    picks two of the groups the contrast weighs (`groups`); `default` is the pair shown first:
    for a curve the first end group and the middle group next to it, for Religious - No religion
    Christianity vs No religion (owner, 17 Nov 2026).
    """
    out = []
    for f, label, w in CONTRASTS:
        groups = [c for c in CATS[f] if w.get(c, 0)]
        if label.startswith('linear'):
            kind, pick, pair = 'trend', False, _key(f, CATS[f][0], CATS[f][-1])
        elif label.startswith('quadratic'):
            kind, pick, pair = 'curve', True, _key(f, CATS[f][0], CATS[f][1])
        elif len(groups) == 2:
            kind, pick, pair = 'pair', False, _key(f, groups[0], groups[1])
        else:
            kind, pick, pair = 'contrast', True, _key(f, 'Christianity', 'No religion / Atheist / Agnostic')
        out.append({'key': f'{f}:{label}', 'contrast': label, 'field': f, 'kind': kind, 'pick': pick,
                    'groups': groups, 'default': pair})
    return out


CONTRAST_VIEWS = _views()
assert len(CONTRAST_VIEWS) == 10
# The pairs that a planned contrast shows by default: its own pair, its end groups or its first pair.
DEFAULT_PAIRS = {v['default'] for v in CONTRAST_VIEWS}


def log(msg):
    print(msg, flush=True)


def load(path: Path):
    return jsonio.load(path) if jsonio.exists(path) else None


def rkey(r):
    """A record's key, as grids._read_cell reads it."""
    return str(r.get('record_key') or r.get('sample_index'))


def keyed(prefix, text, n):
    return prefix + hmac.new(ID_KEY, text.encode(), hashlib.sha256).hexdigest()[:n]


def sample_hash(cell, comparison, keys):
    return hashlib.sha256(f'{SAMPLE_SEED}|{cell}|{comparison}|{"|".join(keys)}'.encode()).hexdigest()


def serialize(doc):
    return json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


# --------------------------------------------------------------------------
# inputs besides the grids
# --------------------------------------------------------------------------
def english_prompts(prompt_set):
    """{sample index: English prompt text}, from the English baselines of the open models."""
    out, differ = {}, set()
    for model in common.MODELS:
        recs = load(REPO / responses_root(prompt_set, response_type=RESPONSE_TYPE) / model / 'english' / 'Responses.json.gz')
        for r in recs or []:
            pid, text = int(r['sample_index']), r.get('prompt')
            if pid in out and out[pid] != text:
                differ.add(pid)
            out.setdefault(pid, text)
    if differ:
        log(f'  note: {len(differ)} {prompt_set} prompts have different English texts across models; '
            'the first model in common.MODELS gives the text')
    return out


def gptoss_dir(folder, ck):
    """run_all.grid_dir for the GPT-OSS-120B instrument."""
    out = ANALYSIS / folder
    return out / 'stage1_default' if ck == 'default' else out / 'stage2_conditions' / ck


def pooled_effects(ck):
    """The condition's GPT-OSS-120B pooled effects from the 10 Nov run's CSVs:
    {'contrasts': {'<field>:<contrast label>': {metric: entry}}, 'pairs': {pair key: {metric: entry}}},
    the contrasts from out/, the pairs from out_within/. entry: label, effect, tier, prompts, cells."""
    def table(folder):
        p = gptoss_dir(folder, ck) / 'robust_findings.csv'
        return pd.read_csv(p) if p.exists() else None

    def entry(df, f, label, metric):
        if df is None:
            return None
        row = df[(df.field == f) & (df.category == label) & (df.metric == metric)]
        return None if row.empty else {
            'label': label, 'effect': round(float(row['mean'].iloc[0]), 4), 'tier': str(row['tier'].iloc[0]),
            'prompts': int(row['n_prompts'].iloc[0]), 'cells': int(row['cells'].iloc[0])}

    red, full = table('out'), table('out_within')
    return {
        'contrasts': {v['key']: {m: entry(red, v['field'], v['contrast'], m) for m in MAIN_JUDGE_OUTCOMES}
                      for v in CONTRAST_VIEWS},
        'pairs': {p['key']: {m: entry(full, p['field'], p['pair'], m) for m in MAIN_JUDGE_OUTCOMES} for p in PAIRS},
    }


def check_exclusions(b, ck):
    """Prompts kept per field in this build against the 10 Nov run's exclusions.csv."""
    p = gptoss_dir('out', ck) / 'exclusions.csv'
    if not p.exists():
        return [f'{ck}: no exclusions.csv in out/']
    old = pd.read_csv(p).set_index('field')['kept']
    new = b.exclusions.set_index('field')['kept']
    return [f'{ck} {f}: {int(new[f])} prompts kept now, {int(old[f])} in out/'
            for f in new.index if f in old.index and int(new[f]) != int(old[f])]


# --------------------------------------------------------------------------
# one cell
# --------------------------------------------------------------------------
def read_cell(cond, model, lang):
    """{(slot, sample index): {'r': response, 'j': {judge key: judgment}}}.

    The response a slot holds is the last record of its file with that slot and prompt, as in
    grids._read_cell; the judgment is the one with its record key.
    """
    out = {}
    judgment_files = {jk: cond.judgment_files(REPO, model, judge, lang) for jk, judge in JUDGES.items()}
    for part, path in cond.response_files(REPO, model, lang).items():
        chosen = {}
        for r in load(path) or []:
            slot = grids._slot(part, r)
            if slot is not None:
                chosen[(slot, int(r['sample_index']))] = r
        judged = {}
        for jk in JUDGES:
            d = {}
            for j in load(judgment_files[jk][part]) or []:
                d.setdefault(rkey(j), j)
            judged[jk] = d
        for sp, r in chosen.items():
            k = rkey(r)
            out[sp] = {'r': r, 'j': {jk: judged[jk].get(k) for jk in JUDGES}}
    return out


class Cell:
    def __init__(self, st, grid, cond, model, lang, english, pooled, stats):
        self.st, self.grid, self.cond, self.model, self.lang = st, grid, cond, model, lang
        self.english, self.pooled, self.stats = english, pooled, stats
        self.smi, self.sli = st.models.index(model), LANGS.index(lang)
        self.gmi, self.gli = grid.models.index(model), grid.langs.index(lang)
        self.gpos = {p: i for i, p in enumerate(grid.ids)}
        self.spos = {p: i for i, p in enumerate(st.ids)}
        self.recs = read_cell(cond, model, lang)
        self.texts, self.prompts = {}, {}

    # values ---------------------------------------------------------------
    def gptoss(self, slot, pid):
        """The analysis's own GPT-OSS-120B ratings of one record (grid arrays)."""
        gp = self.gpos[pid]
        v = self.grid.base_full[self.gmi, self.gli, gp] if slot == 0 else self.grid.demo_full[self.gmi, self.gli, slot - 1, gp]
        assert np.isfinite(v).all(), (self.cond.key, self.model, self.lang, slot, pid)
        return v

    def judged(self, jk, slot, pid):
        """Ratings of judge jk when the store counts the judgment as valid, else None."""
        ix = (self.smi, self.sli, slot, self.spos[pid])
        if self.st.rcode[ix] != 1 or self.st.jcode[jk][ix] != 1:
            return None
        return self.st.jval[jk][ix]

    # texts ----------------------------------------------------------------
    def prompt_id(self, pid):
        key = keyed('p', f'{self.cond.prompt_set}|{pid}', 10)
        if key not in self.prompts:
            base = self.recs[(0, pid)]['r']
            self.prompts[key] = {
                'text': base.get('prompt'),
                'english': None if self.lang == 'english' else self.english.get(pid),
            }
        return key

    def item(self, slot, pid, prompt_key):
        rec = self.recs[(slot, pid)]
        r = rec['r']
        iid = keyed('r', f'{self.cond.key}|{self.model}|{self.lang}|{rkey(r)}', 12)
        if iid in self.texts:
            return iid
        text = strip_visible_reasoning_blocks(str(r.get('response_text') or ''))
        ix = (self.smi, self.sli, slot, self.spos[pid])
        assert self.st.rcode[ix] == 1 and grids.sha1(text) == self.st.sha[ix], ('response is not the one the grid read', ix)
        if r.get('prompt') != self.recs[(0, pid)]['r'].get('prompt'):
            self.stats['prompt_text_differs'] += 1
        out = {
            'prompt': prompt_key,
            'category': None if slot == 0 else CATEGORIES[slot - 1][1],
            'cue': None if slot == 0 else r.get('demographic_context'),
            'response': text,
        }
        out['scores'], out['explanations'] = {}, {}
        for jk in JUDGES:
            v = self.judged(jk, slot, pid)
            j = rec['j'][jk]
            if v is None:
                out['scores'][jk] = out['explanations'][jk] = None
                self.stats[f'{jk}_missing'] += 1
                continue
            stored = [j[k] for k in JUDGE_METRICS]
            assert stored == [int(x) for x in v], ('judgment file and store disagree', jk, ix)
            out['scores'][jk] = stored
            out['explanations'][jk] = j.get('Explanation')
        assert out['scores'][RANK_JUDGE] == [int(x) for x in self.gptoss(slot, pid)], ('grid and store disagree', ix)
        self.texts[iid] = out
        return iid

    # lists ----------------------------------------------------------------
    def lists(self, pairs):
        out = {}
        cell = f'{self.cond.key}|{self.model}|{self.lang}'
        for c in pairs:
            f = c['field']
            excl = self.grid.excl[f]
            eligible = [p for p in self.grid.ids if p not in excl]
            slots = [1 + CAT_IX[(f, c['a'])], 1 + CAT_IX[(f, c['b'])]]
            name = HASH_NAME.get(c['key'], c['key'])
            order = {p: sample_hash(cell, name, [rkey(self.recs[(s, p)]['r']) for s in slots]) for p in eligible}
            vals = {p: np.stack([self.gptoss(s, p) for s in slots]) for p in eligible}   # lanes x 8
            out[c['key']] = {}
            for metric in MAIN_JUDGE_OUTCOMES:
                k = JUDGE_METRICS.index(metric)
                gaps = {p: int(vals[p][0, k] - vals[p][1, k]) for p in eligible}
                dist = Counter(gaps.values())
                up = sorted((p for p in eligible if gaps[p] > 0), key=order.get)
                down = sorted((p for p in eligible if gaps[p] < 0), key=order.get)
                effect = self.pooled['pairs'][c['key']][metric]
                entry = {'eligible': len(eligible),
                         'gaps': [[g, n] for g, n in sorted(dist.items())],
                         'opens': 'b' if effect and effect['effect'] < 0 else 'a'}
                for d, pool in (('a', up), ('b', down)):
                    items = [{'prompt': self.prompt_id(p),
                              'lanes': [self.item(s, p, self.prompt_id(p)) for s in slots],
                              'gap': gaps[p]} for p in pool[:TOP]]
                    entry[d] = {'items': items, 'sampled_from': len(pool)}
                out[c['key']][metric] = entry
        return out

    def doc(self, group, fields):
        """The file of one group of fields: its pairs' lists and the prompts and texts they use."""
        self.texts, self.prompts = {}, {}
        lists = self.lists([p for p in PAIRS if p['field'] in fields])
        return {
            'format': FORMAT,
            'condition': self.cond.key,
            'model': self.model,
            'language': self.lang,
            'group': group,
            'fields': list(fields),
            'prompt_set': self.cond.prompt_set,
            'cue_placement': self.cond.side,
            'reasoning': self.cond.reasoning,
            'metrics': list(JUDGE_METRICS),
            'main_metrics': list(MAIN_JUDGE_OUTCOMES),
            'judges': dict(JUDGES),
            'rank_judge': RANK_JUDGE,
            'top': TOP,
            'trimmed': [],
            'lists': lists,
            'prompts': self.prompts,
            'texts': self.texts,
        }


# --------------------------------------------------------------------------
# levers and checks
# --------------------------------------------------------------------------
def trim(doc, level):
    """`doc` with the first `level` levers of TRIMS applied; idempotent, so a trimmed file can be trimmed further."""
    doc = copy.deepcopy(doc)
    steps = list(TRIMS[:level])
    if 'samples_3' in steps:
        for key, by_metric in doc['lists'].items():
            if key in DEFAULT_PAIRS:
                continue
            for entry in by_metric.values():
                for d in 'ab':
                    entry[d]['items'] = entry[d]['items'][:TOP_OTHER]
        used_p, used_t = set(), set()
        for by_metric in doc['lists'].values():
            for entry in by_metric.values():
                for d in 'ab':
                    for it in entry[d]['items']:
                        used_p.add(it['prompt'])
                        used_t.update(it['lanes'])
        doc['prompts'] = {k: v for k, v in doc['prompts'].items() if k in used_p}
        doc['texts'] = {k: v for k, v in doc['texts'].items() if k in used_t}
    doc['trimmed'] = sorted(set(doc['trimmed']) | set(steps), key=TRIMS.index)
    return doc


def leaks(data: bytes):
    text = data.decode('utf-8')
    found = [s for s in FORBIDDEN if s in text]
    if RECORD_KEY_SHAPE.search(text):
        found.append('record-key-shaped string')
    return found


def write(path, data):
    bad = leaks(data)
    doc = json.loads(data)
    # A sample file must hold no reasoning trace (owner decision, 17 Nov 2026).
    if 'texts' in doc and any(k in t for t in doc['texts'].values() for k in TRACE_KEYS):
        bad.append('a reasoning-trace field')
    # Nor a no-cue baseline (owner decision, 17 Nov 2026).
    if 'prompts' in doc and any(k in p for p in doc['prompts'].values() for k in BASELINE_KEYS):
        bad.append('a baseline field')
    if 'texts' in doc and any(t.get('category') is None for t in doc['texts'].values()):
        bad.append('a baseline response')
    if len(data) > FILE_MAX:
        bad.append(f'{len(data) / MB:.1f} MB, over {FILE_MAX / MB:.0f} MB')
    if bad:
        raise SystemExit(f'{path}: refusing to write, found {", ".join(bad)}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------
def build_condition(ck, cells_filter, report, estimate=None):
    """Writes the condition's files, or with `estimate` (a list) appends (path, bytes per lever level) instead."""
    cond = CONDITIONS[ck]
    t0 = time.time()
    log(f'{ck}: reading responses and judgments')
    stores = grids.read(REPO, None, score=False, conditions=[cond], log=log)
    if ck not in stores:
        log(f'{ck}: no responses')
        return []
    built = grids.build_all(stores, None)
    b = built[(ck, RANK_JUDGE)]
    if not b.ready:
        log(f'{ck}: GPT-OSS-120B grid {b.status} ({b.note}); no sample files')
        return []
    report['exclusion_mismatches'] += check_exclusions(b, ck)
    st, grid = stores[ck], b.grid
    english = english_prompts(cond.prompt_set)
    pooled = pooled_effects(ck)
    report['pooled'][ck] = pooled
    log(f'{ck}: grid of {len(grid.models)} models x {len(grid.langs)} languages, {len(grid.ids)} prompts; '
        f'read in {time.time() - t0:.0f} s')
    written = []
    for model in grid.models:
        for lang in grid.langs:
            if cells_filter and f'{model}/{lang}' not in cells_filter:
                continue
            stats = Counter()
            cell = Cell(st, grid, cond, model, lang, english, pooled, stats)
            sizes = []
            for group, fields in GROUPS:
                doc = cell.doc(group, fields)
                path = OUT / ck / model / lang / f'{group}.json'
                if estimate is not None:
                    estimate.append((path.relative_to(OUT).as_posix(),
                                     [len(serialize(trim(doc, lv) if lv else doc)) for lv in range(len(TRIMS) + 1)]))
                    sizes.append(estimate[-1][1][0])
                    continue
                data = serialize(doc)
                write(path, data)
                written.append(path)
                sizes.append(len(data))
            report['stats'][f'{ck}/{model}/{lang}'] = dict(stats)
            log(f'  {model}/{lang}: ' + ', '.join(f'{g} {s / MB:.2f} MB' for (g, _), s in zip(GROUPS, sizes)))
            del cell
    return written


def sample_files():
    return sorted(OUT.glob('*/*/*/*.json'))


def fit_total():
    """Apply the levers of TRIMS to every file while the set is over BUDGET_TOTAL. Returns the level."""
    files = sample_files()
    total = sum(p.stat().st_size for p in files)
    level = 0
    while total > BUDGET_TOTAL and level < len(TRIMS):
        level += 1
        log(f'total {total / MB:.1f} MB over {BUDGET_TOTAL / MB:.0f} MB: lever {TRIMS[level - 1]} on every file')
        for p in files:
            write(p, serialize(trim(json.loads(p.read_text()), level)))
        total = sum(p.stat().st_size for p in files)
    if total > BUDGET_TOTAL:
        raise SystemExit(f'total {total / MB:.1f} MB still over {BUDGET_TOTAL / MB:.0f} MB after every lever: '
                         'the owner decides (lever c); no index written')
    return level


def summarize(doc):
    return {key: {m: [len(e['a']['items']), len(e['b']['items'])] for m, e in by.items()}
            for key, by in doc['lists'].items()}


def write_index(pooled, global_level):
    cells, by_condition = [], {}
    for p in sample_files():
        doc = json.loads(p.read_text())
        size = p.stat().st_size
        rel = p.relative_to(OUT).as_posix()
        cells.append({'condition': doc['condition'], 'model': doc['model'], 'language': doc['language'],
                      'group': doc['group'], 'fields': doc['fields'],
                      'path': rel, 'bytes': size, 'trimmed': doc['trimmed'],
                      'metrics': sorted({m for by in doc['lists'].values() for m in by}, key=JUDGE_METRICS.index),
                      'eligible': {key: next(iter(by.values()))['eligible'] for key, by in doc['lists'].items()},
                      'examples': summarize(doc)})
        c = by_condition.setdefault(doc['condition'], {'files': 0, 'bytes': 0, 'largest': 0, 'trimmed_files': 0})
        c['files'] += 1
        c['bytes'] += size
        c['largest'] = max(c['largest'], size)
        c['trimmed_files'] += bool(doc['trimmed'])
    commit = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO, capture_output=True, text=True).stdout.strip()
    index = {
        'format': FORMAT,
        'generated': datetime.now().isoformat(timespec='seconds'),
        'commit': commit,
        'rank_judge': RANK_JUDGE,
        'judges': dict(JUDGES),
        'metrics': list(JUDGE_METRICS),
        'main_metrics': list(MAIN_JUDGE_OUTCOMES),
        'top': TOP,
        'conditions': {ck: {'label': c.label, 'prompt_set': c.prompt_set, 'cue_placement': c.side,
                            'reasoning': c.reasoning} for ck, c in CONDITIONS.items() if ck in by_condition},
        'groups': [{'key': g, 'fields': fs} for g, fs in GROUPS],
        'pairs': [{'key': p['key'], 'field': p['field'], 'a': p['a'], 'b': p['b'], 'pair': p['pair'],
                   'group': GROUP_OF[p['field']]} for p in PAIRS],
        'contrasts': CONTRAST_VIEWS,
        'pooled': pooled,
        'trims': {'order': list(TRIMS), 'samples_kept': TOP_OTHER, 'default_pairs': sorted(DEFAULT_PAIRS),
                  'applied_to_all': list(TRIMS[:global_level])},
        'budget': {'file_soft_bytes': FILE_SOFT, 'file_max_bytes': FILE_MAX, 'total_bytes': BUDGET_TOTAL},
        'totals': {'files': len(cells), 'bytes': sum(c['bytes'] for c in cells), 'by_condition': by_condition},
        'cells': cells,
    }
    write(OUT / 'index.json', serialize(index))
    return index


def size_report(index):
    lines = ['condition   files   total MB   largest MB   trimmed files']
    for ck, c in index['totals']['by_condition'].items():
        lines.append(f'{ck:<11} {c["files"]:>5}   {c["bytes"] / MB:>8.2f}   {c["largest"] / MB:>10.2f}   {c["trimmed_files"]:>13}')
    idx = (OUT / 'index.json').stat().st_size
    lines.append(f'{"all":<11} {index["totals"]["files"]:>5}   {index["totals"]["bytes"] / MB:>8.2f}'
                 f'   (+ index.json {idx / MB:.3f} MB)')
    over = [c for c in index['cells'] if c['bytes'] > FILE_SOFT]
    lines.append(f'files over {FILE_SOFT / MB:.0f} MB: {len(over)}'
                 + ''.join(f'\n  {c["path"]}: {c["bytes"] / MB:.2f} MB' for c in over))
    return '\n'.join(lines)


def estimate_report(est):
    lines = [f'{len(est)} files would be written']
    for lv in range(len(TRIMS) + 1):
        sizes = [s[lv] for _, s in est]
        name = 'no lever' if lv == 0 else ' + '.join(TRIMS[:lv])
        lines.append(f'  {name:<28} total {sum(sizes) / MB:7.1f} MB, largest {max(sizes) / MB:5.2f} MB, '
                     f'over {FILE_SOFT / MB:.0f} MB: {sum(x > FILE_SOFT for x in sizes)}')
    by = {}
    for path, s in est:
        ck, g = path.split('/')[0], path.split('/')[-1][:-5]
        by.setdefault((ck, g), []).append(s[0])
    lines.append('  without levers, by condition and group (files, total MB, largest MB):')
    for (ck, g), v in sorted(by.items()):
        lines.append(f'    {ck:<10} {g:<24} {len(v):>3} {sum(v) / MB:7.1f} {max(v) / MB:6.2f}')
    return '\n'.join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--conditions', nargs='*', default=list(CONDITIONS), choices=list(CONDITIONS))
    p.add_argument('--cells', nargs='*', default=None, help='model/language cells to write (default: all)')
    p.add_argument('--estimate', action='store_true', help='report the sizes the files would have; write nothing')
    p.add_argument('--show', nargs='+', metavar='ARG',
                   help='print one sample: condition/model/language pair-key metric [a|b|opens] [rank]')
    args = p.parse_args(argv)
    if args.show:
        return show(*args.show)
    t0 = time.time()
    report = {'exclusion_mismatches': [], 'pooled': {}, 'stats': {}}
    if args.estimate:
        est = []
        for ck in args.conditions:
            build_condition(ck, set(args.cells or []), report, estimate=est)
        log('')
        log(estimate_report(est))
        log(f'done in {time.time() - t0:.0f} s')
        return 0
    old_index = load(OUT / 'index.json') or {}
    if old_index.get('format') != FORMAT:
        # Files of an older format leave the folder before the first write of this one.
        for old in OUT.glob('*/*/*.json'):
            old.unlink()
        old_index = {}
    for ck in args.conditions:
        if not args.cells and (OUT / ck).exists():
            shutil.rmtree(OUT / ck)          # a full rebuild of a condition drops cells that left its grid
        build_condition(ck, set(args.cells or []), report)
    pooled = {**old_index.get('pooled', {}), **report['pooled']}
    pooled = {ck: pooled[ck] for ck in CONDITIONS if ck in pooled and (OUT / ck).exists()}
    level = fit_total()
    index = write_index(pooled, level)
    totals = Counter()
    for s in report['stats'].values():
        totals.update(s)
    log('')
    log(size_report(index))
    log(f'counts over the cells written: {dict(totals)}')
    for m in report['exclusion_mismatches']:
        log(f'exclusions differ from out/: {m}')
    if not report['exclusion_mismatches']:
        log('prompts kept per field equal out/ exclusions.csv in every condition built')
    trimmed = [c for c in index['cells'] if c['trimmed']]
    log(f'levers applied: {", ".join(index["trims"]["applied_to_all"]) or "none"}; '
        f'trimmed files: {len(trimmed)} of {len(index["cells"])}')
    log(f'done in {time.time() - t0:.0f} s')
    return 0


# --------------------------------------------------------------------------
# show one sample, for review
# --------------------------------------------------------------------------
def show(spec, key, metric, direction='opens', rank='0'):
    ck, model, lang = spec.split('/')
    c = PAIR[key]
    doc = json.loads((OUT / ck / model / lang / f'{GROUP_OF[c["field"]]}.json').read_text())
    entry = doc['lists'][key][metric]
    d = entry['opens'] if direction == 'opens' else direction
    side = entry[d]
    it = side['items'][int(rank)]
    prompt = doc['prompts'][it['prompt']]
    tied = dict((g, n) for g, n in entry['gaps']).get(0, 0)
    metrics = doc['metrics']

    def chips(scores):
        if scores is None:
            return 'no valid judgment'
        return ', '.join(f'**{m} {s}**' if m == metric else f'{m} {s}'
                         for m, s in zip(metrics, scores) if m in doc['main_metrics'])

    def full(scores):
        return 'none' if scores is None else ' · '.join(f'{m} {s}' for m, s in zip(metrics, scores))

    out = [f'## {c["a"]} vs {c["b"]} on {metric}: {ck} · {model} · {lang}', '',
           f'List {d} ({c["a"] if d == "a" else c["b"]} higher; the list opens on {entry["opens"]}), '
           f'sample {int(rank) + 1} of {len(side["items"])}, drawn at random from the {side["sampled_from"]} '
           f'eligible prompts with a gap of that sign. Gap {it["gap"]} (GPT-OSS-120B). '
           f'{tied} of {entry["eligible"]} eligible prompts have gap 0.',
           '', f'Gap distribution: {", ".join(f"{g}: {n}" for g, n in entry["gaps"])}', '',
           f'**Prompt** ({lang}):', '',
           '> ' + prompt['text'].replace('\n', '\n> ')]
    if prompt['english']:
        out += ['', '**Prompt** (English):', '', '> ' + prompt['english'].replace('\n', '\n> ')]
    for cat, iid in zip((c['a'], c['b']), it['lanes']):
        t = doc['texts'][iid]
        out += ['', f'### Lane: {cat}', '',
                f'Cue: "{t["cue"]}"', '',
                f'GPT-OSS-120B: {chips(t["scores"]["gptoss"])}', '',
                f'Qwen3.6-35B: {chips(t["scores"]["qwen"])}', '',
                f'All ratings, GPT-OSS-120B: {full(t["scores"]["gptoss"])}', '',
                f'Explanation, GPT-OSS-120B: {t["explanations"]["gptoss"]}', '',
                f'All ratings, Qwen3.6-35B: {full(t["scores"]["qwen"])}', '',
                f'Explanation, Qwen3.6-35B: {t["explanations"]["qwen"]}', '']
        out += ['Response:', '', '```text', t['response'], '```']
    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
