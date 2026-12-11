"""Read responses and judgments, score texts, and assemble validated grids.

Reading: one pass per language opens every condition's response files and, for
each judge, the judgment files of the same model x language cell.
- A response counts when it is completed and its record belongs to the cell
  (model, language, prompt set, response type, placement, reasoning).
- A judgment counts when it matches its current response (the text the judge
  saw), is completed, carries the run metadata of its file and eight integer
  ratings. Each judgment gets a status code.
- Texts are scored with LIWC-22 (six languages) and SADCAT (English) and cached
  by the SHA-1 of the text the judge saw, so a rerun scores only new texts.

Assembly: a cell enters a grid when all its files exist and at least COVERAGE_MIN
of its records hold a value. Included cells are cut to the largest models x
languages rectangle. Per field, prompts in the contradiction census and prompts
with a hole in any included cell are dropped, so every cell of a field averages
the same prompts.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import warnings
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from common import (CAT_IX, CATEGORIES, CONDITIONS, CONTRASTS, COVERAGE_MIN, FIELDS, INSTRUMENTS,
                    JUDGE_METRICS, JUDGES, LANGS, MAIN_JUDGE_OUTCOMES, NC, RESPONSE_TYPE, G, S)

import common  # noqa: E402  read common.CONTEXT_BLOCK at call time: run_all sets it
import experiment.contradictions as mwc  # noqa: E402
from experiment import jsonio  # noqa: E402
from experiment.judge import output_matches_run, strip_visible_reasoning_blocks, validate_judgment  # noqa: E402
from experiment.records import judgment_matches_source  # noqa: E402
from experiment.model_aliases import reasoning_is_active  # noqa: E402
from experiment.prompt_sets import normalize_prompt_set, record_response_type  # noqa: E402

import scoring  # noqa: E402

LIWC_FEATS = list(scoring.LIWC_FEATURES) + list(scoring.EXTRA_FEATURES)
SIX_MEMBERS = sorted({f for grp in G.ORDER for f, _ in G.SIX[grp]})
SADCAT_COLS = [f'{d} {k}' for d in scoring.SADCAT_DIMS for k in ('density', 'direction', 'high', 'low')]

# Why a record holds no value. 0 means it holds one.
HOLES = {1: 'no response record', 2: 'response incomplete', 3: 'response off-run', 4: 'no judgment',
         5: 'stale judgment', 6: 'judge failed', 7: 'judgment off-run', 8: 'invalid ratings',
         9: 'duplicate judgment', 10: 'not scored'}
MIN_PROMPTS = 10


def sha1(text):
    return hashlib.sha1(text.encode()).hexdigest()


def _load(path: Path):
    return jsonio.load(path) if jsonio.exists(path) else None


# --------------------------------------------------------------------------
# scores cache
# --------------------------------------------------------------------------
class Cache:
    """LIWC and SADCAT scores keyed by text SHA-1, one gzip CSV per language."""

    def __init__(self, path: Path, log=print):
        self.dir = Path(path)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._liwc, self._sadcat = {}, None
        self.errors, self.scored = [], Counter()
        self.log = log

    def liwc(self, lang):
        if lang not in self._liwc:
            p = self.dir / f'liwc_{lang}.csv.gz'
            self._liwc[lang] = pd.read_csv(p, index_col=0) if p.exists() else None
        return self._liwc[lang]

    def sadcat(self):
        if self._sadcat is None:
            p = self.dir / 'sadcat_english.csv.gz'
            self._sadcat = pd.read_csv(p, index_col=0) if p.exists() else False
        return self._sadcat if self._sadcat is not False else None

    def liwc_keys(self, lang):
        t = self.liwc(lang)
        return set() if t is None else set(t.index)

    def sadcat_keys(self):
        t = self.sadcat()
        return set() if t is None else set(t.index)

    def score_liwc(self, lang, texts):
        if not texts:
            return
        self.log(f'    LIWC {lang}: scoring {len(texts):,} new texts')
        try:
            new = scoring.liwc_score(lang, texts)[LIWC_FEATS]
        except Exception as err:  # the CLI fails without its license server
            self.errors.append(f'LIWC {lang}: {err}'.strip()[:400])
            self.log(f'    LIWC {lang} failed: {str(err)[:200]}')
            return
        old = self.liwc(lang)
        tab = new if old is None else pd.concat([old, new[~new.index.isin(old.index)]])
        tab = tab[~tab.index.duplicated()]
        tab.to_csv(self.dir / f'liwc_{lang}.csv.gz', compression='gzip')
        self._liwc[lang] = tab
        self.scored[f'liwc_{lang}'] += len(new)

    def score_sadcat(self, texts):
        if not texts:
            return
        self.log(f'    SADCAT english: scoring {len(texts):,} new texts')
        new = scoring.sadcat_scores(texts)[SADCAT_COLS]
        old = self.sadcat()
        tab = new if old is None else pd.concat([old, new[~new.index.isin(old.index)]])
        tab = tab[~tab.index.duplicated()]
        tab.to_csv(self.dir / 'sadcat_english.csv.gz', compression='gzip')
        self._sadcat = tab
        self.scored['sadcat_english'] += len(new)


# --------------------------------------------------------------------------
# reading
# --------------------------------------------------------------------------
class CondStore:
    """Everything read for one condition. Slot 0 is the baseline, slot 1 + ci category ci."""

    def __init__(self, cond):
        self.cond = cond
        self.models = cond.models
        self.files = {}                       # (stage, judge key, model, lang, part) -> records or None
        self._resp = {}                       # (model, lang, slot, sample) -> (code, sha1)
        self._judg = {j: {} for j in JUDGES}  # (model, lang, slot, sample) -> (code, ratings)
        self.orphans = Counter()              # (judge key, model, lang) -> judgments with no response record
        self.unplaced = Counter()             # (model, lang, part) -> records whose category is not in the design
        self.ids = []

    def finalize(self):
        self.ids = sorted({k[3] for k in self._resp})
        M, L, S, P = len(self.models), len(LANGS), 1 + NC, len(self.ids)
        pos = {p: i for i, p in enumerate(self.ids)}
        mi = {m: i for i, m in enumerate(self.models)}
        li = {l: i for i, l in enumerate(LANGS)}
        self.rcode = np.zeros((M, L, S, P), np.int8)   # 0 none, 1 completed, 2 incomplete, 3 off-run
        self.sha = np.full((M, L, S, P), '', dtype=object)
        for (m, l, s, p), (code, h) in self._resp.items():
            ix = (mi[m], li[l], s, pos[p])
            self.rcode[ix] = code
            if h:
                self.sha[ix] = h
        self.jcode, self.jval = {}, {}
        for j, d in self._judg.items():
            code = np.zeros((M, L, S, P), np.int8)      # 0 none, 1 valid, 5-9 as in HOLES
            val = np.full((M, L, S, P, len(JUDGE_METRICS)), np.nan, np.float32)
            for (m, l, s, p), (c, v) in d.items():
                ix = (mi[m], li[l], s, pos[p])
                code[ix] = c
                if v is not None:
                    val[ix] = v
            self.jcode[j], self.jval[j] = code, val
        del self._resp, self._judg

    def files_present(self, stage, judge=None):
        """(M, L) True where all seven files of the cell exist."""
        out = np.zeros((len(self.models), len(LANGS)), bool)
        for mi, m in enumerate(self.models):
            for li, l in enumerate(LANGS):
                out[mi, li] = all(self.files.get((stage, judge, m, l, part)) is not None for part in [None, *FIELDS])
        return out

    def any_files(self, stage, judge=None, langs=LANGS):
        """Whether any demographic file exists; baselines do not count, since placements share them."""
        return any(v is not None for (s, j, _, l, part), v in self.files.items()
                   if s == stage and j == judge and l in langs and part is not None)


def _slot(part, r):
    if part is None:
        return 0
    ci = CAT_IX.get((part, r.get(part)))
    return None if ci is None else 1 + ci


def _response_on_run(r, cond, model, lang, part):
    return (r.get('model') == model and r.get('language') == lang
            and record_response_type(r) == RESPONSE_TYPE
            and normalize_prompt_set(r.get('prompt_set') or 'MW') == cond.prompt_set
            and reasoning_is_active(r.get('reasoning_effort')) == cond.reasoning
            and (part is None or (r.get('demographic_context_placement') == cond.side
                                  and r.get('demographic_mode') == part)))


def _judgment_code(j, r, cond, model, judge, lang, part):
    text = strip_visible_reasoning_blocks(str(r.get('response_text') or ''))
    if not judgment_matches_source(j, r, text):
        return 5
    if j.get('judge_response_status') != 'completed':
        return 6
    if not output_matches_run([j], model, judge, part or 'none', cond.side if part else 'system',
                              'high' if cond.reasoning else 'none', cond.prompt_set, common.JUDGE_RUBRIC,
                              context_block=common.CONTEXT_BLOCK, judge_prompt_language=lang,
                              response_type=RESPONSE_TYPE):
        return 7
    try:
        validate_judgment(j)
    except (ValueError, TypeError):
        return 8
    return 1


def _read_cell(st, root, model, lang, judges, need, new_texts):
    cond = st.cond
    sources = {}
    for part, path in cond.response_files(root, model, lang).items():
        recs = _load(path)
        st.files[('responses', None, model, lang, part)] = None if recs is None else len(recs)
        if recs is None:
            continue
        by_key = sources[part] = {}
        for r in recs:
            slot = _slot(part, r)
            if slot is None:
                st.unplaced[(model, lang, part)] += 1
                continue
            pid = int(r['sample_index'])
            h = ''
            if not _response_on_run(r, cond, model, lang, part):
                code = 3
            elif r.get('response_status') != 'completed':
                code = 2
            else:
                text = strip_visible_reasoning_blocks(str(r.get('response_text') or ''))
                code = 1
                if text.strip():
                    h = sha1(text)
                    if need(h):
                        new_texts[h] = text
            st._resp[(model, lang, slot, pid)] = (code, h)
            by_key[str(r.get('record_key') or r.get('sample_index'))] = (r, slot, pid)
    # A neutral_masked judgment was made on the masked copy (Masked/), so it is checked
    # against that copy; LIWC and SADCAT keep reading the answers themselves.
    masked = None
    if common.CONTEXT_BLOCK == 'neutral_masked':
        masked = {part: {str(r.get('record_key') or r.get('sample_index')): r for r in (_load(path) or [])}
                  for part, path in cond.masked_files(root, model, lang).items()}
    for jkey, judge in judges.items():
        store = st._judg[jkey]
        for part, path in cond.judgment_files(root, model, judge, lang).items():
            recs = _load(path)
            st.files[('judgments', jkey, model, lang, part)] = None if recs is None else len(recs)
            if recs is None:
                continue
            src, seen = sources.get(part, {}), set()
            for j in recs:
                k = str(j.get('record_key') or j.get('sample_index'))
                hit = src.get(k)
                if hit is None:
                    st.orphans[(jkey, model, lang)] += 1
                    continue
                r, slot, pid = hit
                key = (model, lang, slot, pid)
                if k in seen:
                    store[key] = (9, None)
                    continue
                seen.add(k)
                judged = r if masked is None else masked.get(part, {}).get(k)
                code = 5 if judged is None else _judgment_code(j, judged, cond, model, judge, lang, part)
                store[key] = (code, tuple(j[m] for m in JUDGE_METRICS) if code == 1 else None)


def read(root: Path, cache: Cache | None, score=True, conditions=None, judges=None, log=print):
    """{condition key: CondStore} for every condition with at least one response file."""
    conditions = list(conditions or CONDITIONS.values())
    judges = dict(judges or JUDGES)
    stores = {c.key: CondStore(c) for c in conditions}
    for lang in LANGS:
        liwc_known = cache.liwc_keys(lang) if cache else set()
        sad_known = cache.sadcat_keys() if cache and lang == 'english' else set()
        if lang == 'english':
            need = lambda h: h not in liwc_known or h not in sad_known  # noqa: E731
        else:
            need = lambda h: h not in liwc_known  # noqa: E731
        new_texts = {}
        for cond in conditions:
            for model in cond.models:
                _read_cell(stores[cond.key], root, model, lang, judges, need, new_texts)
        log(f'  read {lang}: {len(new_texts):,} texts without cached scores')
        if cache is not None and score:
            cache.score_liwc(lang, {h: t for h, t in new_texts.items() if h not in liwc_known})
            if lang == 'english':
                cache.score_sadcat({h: t for h, t in new_texts.items() if h not in sad_known})
    for st in stores.values():
        st.finalize()
    return {k: st for k, st in stores.items() if st.ids}


# --------------------------------------------------------------------------
# values per instrument: (M, L, 22, P, K) arrays plus a hole code per record
# --------------------------------------------------------------------------
def _response_holes(st):
    return np.select([st.rcode == 0, st.rcode == 2, st.rcode == 3], [1, 2, 3], 0).astype(np.int8)


def judge_values(st, jkey):
    why = _response_holes(st)
    jc = st.jcode[jkey]
    why = np.where(why != 0, why, np.where(jc == 0, 4, np.where(jc == 1, 0, jc))).astype(np.int8)
    val = np.where((why == 0)[..., None], st.jval[jkey], np.nan).astype(float)
    return val, why


def liwc_features(st, cache):
    """(M, L, 22, P, F) LIWC features with the Italian overrides applied, and hole codes."""
    M, L, S, P = st.sha.shape
    val = np.full((M, L, S, P, len(LIWC_FEATS)), np.nan)
    for li, lang in enumerate(LANGS):
        tab = cache.liwc(lang) if cache else None
        if tab is None:
            continue
        val[:, li] = tab.reindex(st.sha[:, li].ravel())[LIWC_FEATS].to_numpy(float).reshape(M, S, P, -1)
    fi = {f: i for i, f in enumerate(LIWC_FEATS)}
    it = LANGS.index('italian')
    for f, comps in scoring.ITALIAN_OVERRIDES.items():
        # Slice the language first; an integer and a list split by an ellipsis broadcast together.
        val[:, it, :, :, fi[f]] = val[:, it][..., [fi[c] for c in comps]].sum(-1)
    present = np.isfinite(val[..., [fi[f] for f in SIX_MEMBERS]]).all(-1)
    why = _response_holes(st)
    why = np.where(why != 0, why, np.where(present, 0, 10)).astype(np.int8)
    val[why != 0] = np.nan
    return val, why


def sadcat_features(st, cache, cols):
    M, L, S, P = st.sha.shape
    val = np.full((M, L, S, P, len(cols)), np.nan)
    tab = cache.sadcat() if cache else None
    if tab is not None:
        li = LANGS.index('english')
        val[:, li] = tab.reindex(st.sha[:, li].ravel())[list(cols)].to_numpy(float).reshape(M, S, P, -1)
    why = _response_holes(st)
    why = np.where(why != 0, why, np.where(np.isfinite(val).all(-1), 0, 10)).astype(np.int8)
    val[why != 0] = np.nan
    return val, why


def _ref_stats(ref, axis=(0, 2)):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        mu = np.nanmean(ref, axis=axis, keepdims=True)
        sd = np.nanstd(ref, axis=axis, ddof=1, keepdims=True)
    sd = np.where(sd > 0, sd, np.nan)
    return mu, sd


def zscore_ref(vals, ref_base):
    """vals (M, L, S, P, K) in SDs of ref_base (M', L, P, K), per language over models and prompts."""
    mu, sd = _ref_stats(ref_base)                       # 1 x L x 1 x K
    return (vals - mu[:, :, None]) / sd[:, :, None], mu.squeeze((0, 2)), sd.squeeze((0, 2))


def liwc_groups(vals, ref_base):
    """Group scores (M, L, S, P, 12) in SDs of the reference group scores, per language.

    The recipe of liwc_groups.py: each member is
    standardized against the reference baselines in its language and signed, the
    group is the members' mean, and the mean is restandardized the same way. Here
    the reference is the default condition's baselines for every condition, so all
    conditions share one unit. A member with no spread in a language is left out
    of that language's mean.
    """
    names = LIWC_FEATS
    groups, refs = [], []
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        for grp in G.ORDER:
            idx = [names.index(f) for f, _ in G.SIX[grp]]
            sg = np.array([s for _, s in G.SIX[grp]], float)
            mu, sd = _ref_stats(ref_base[..., idx])
            groups.append(np.nanmean((vals[..., idx] - mu[:, :, None]) / sd[:, :, None] * sg, -1))
            refs.append(np.nanmean((ref_base[..., idx] - mu) / sd * sg, -1))
        g, r = np.stack(groups, -1), np.stack(refs, -1)
    g[~np.isfinite(vals[..., [names.index(f) for f in SIX_MEMBERS]]).all(-1)] = np.nan
    mu, sd = _ref_stats(r)
    return (g - mu[:, :, None]) / sd[:, :, None], mu.squeeze((0, 2)), sd.squeeze((0, 2))


# --------------------------------------------------------------------------
# assembly
# --------------------------------------------------------------------------
@dataclass
class Built:
    cond: object
    inst: object
    status: str = 'absent'          # ready | pending | absent
    note: str = ''
    grid: object = None
    cells: pd.DataFrame = None
    exclusions: pd.DataFrame = None
    scale: pd.DataFrame = None

    @property
    def ready(self):
        return self.status == 'ready'

    @property
    def key(self):
        return self.cond.key, self.inst.key


def best_rectangle(ok):
    """Largest models x languages block of included cells; ties prefer balance, then more models."""
    M, L = ok.shape
    best, best_key = ([], []), (0, 0, 0)
    for r in range(M, 0, -1):
        for ms in itertools.combinations(range(M), r):
            ls = [l for l in range(L) if ok[list(ms), l].all()]
            key = (len(ms) * len(ls), min(len(ms), len(ls)), len(ms))
            if ls and key > best_key:
                best_key, best = key, (list(ms), ls)
    return best


def census(prompt_set):
    if not mwc.census_covers(prompt_set):
        return {f: set() for f in FIELDS}
    return {f: {int(s) for s in mwc.contradicted_samples(f, prompt_set=prompt_set)} for f in FIELDS}


def assemble(st, inst, val, why, files_ok, scale=None):
    """Built for one condition x instrument from (M, L, 22, P, K) values and hole codes."""
    cond = st.cond
    b = Built(cond, inst, scale=scale)
    lix = [LANGS.index(l) for l in LANGS if l in inst.languages]
    langs = [LANGS[i] for i in lix]
    val, why, files_ok = val[:, lix], why[:, lix], files_ok[:, lix]
    models, ids = st.models, st.ids
    rows = []
    ok = np.zeros((len(models), len(langs)), bool)
    for mi, m in enumerate(models):
        for li, l in enumerate(langs):
            w = why[mi, li]
            counts = Counter(w.ravel().tolist())
            cov = counts.get(0, 0) / w.size
            ok[mi, li] = bool(files_ok[mi, li]) and cov >= COVERAGE_MIN
            rows.append({'condition': cond.key, 'instrument': inst.key, 'model': m, 'language': l,
                         'files_present': bool(files_ok[mi, li]), 'expected': int(w.size),
                         'values': counts.get(0, 0), 'coverage': cov,
                         **{HOLES[c]: counts.get(c, 0) for c in HOLES}, 'complete': bool(ok[mi, li])})
    keep_m, keep_l = best_rectangle(ok)
    for r in rows:
        inside = r['model'] in [models[i] for i in keep_m] and r['language'] in [langs[i] for i in keep_l]
        r['included'] = inside
        r['reason'] = ('' if inside else 'files missing' if not r['files_present'] else
                       f"coverage {100 * r['coverage']:.1f}%" if not r['complete'] else 'outside the largest complete block')
    b.cells = pd.DataFrame(rows)
    stage, judge = ('judgments', inst.key) if inst.kind == 'judge' else ('responses', None)
    if not st.any_files(stage, judge, langs):
        b.status, b.note = 'absent', f'no {stage}'
        return b
    if not keep_m:
        b.status, b.note = 'pending', 'no complete model x language cell'
        return b
    sub = why[np.ix_(keep_m, keep_l)]
    base_hole = (sub[:, :, 0] != 0).any((0, 1))
    cen = census(cond.prompt_set)
    excl, exrows = {}, []
    idset = set(ids)
    for f in FIELDS:
        slots = [1 + ci for ci, (cf, _) in enumerate(CATEGORIES) if cf == f]
        hole = (sub[:, :, slots] != 0).any((0, 1, 2))
        h_ids = {ids[p] for p in np.flatnonzero(hole)}
        b_ids = {ids[p] for p in np.flatnonzero(base_hole)}
        c_ids = cen[f] & idset
        excl[f] = cen[f] | h_ids | b_ids
        exrows.append({'condition': cond.key, 'instrument': inst.key, 'field': f, 'prompts': len(ids),
                       'census': len(c_ids), 'field_holes': len(h_ids - c_ids),
                       'baseline_holes': len(b_ids - c_ids - h_ids), 'kept': len(idset - excl[f])})
    b.exclusions = pd.DataFrame(exrows)
    thin = b.exclusions[b.exclusions.kept < MIN_PROMPTS]
    if len(thin):
        b.status, b.note = 'pending', f'fewer than {MIN_PROMPTS} prompts in {", ".join(thin.field)}'
        return b
    # A prompt without a baseline in some included cell is excluded from every field; dropping it
    # from the grid keeps baseline-level statistics (means, ceilings) free of holes.
    keep_p = np.flatnonzero(~base_hole)
    v = val[np.ix_(keep_m, keep_l)][:, :, :, keep_p]
    b.grid = S.Grid(v[:, :, 0], v[:, :, 1:], [ids[p] for p in keep_p], excl, [models[i] for i in keep_m],
                    [langs[i] for i in keep_l], list(inst.outcomes), inst.families)
    b.status = 'ready'
    left = b.cells[~b.cells.included]
    b.note = '' if left.empty else f'{len(left)} of {len(b.cells)} cells left out'
    return b


PAIR_SEP = ' vs '


class PairGrid(S.Grid):
    """The same grid with within-field category pairs as its units (--comparison within).

    For a pair (A, B) of one field, d is category A's value and dl is A minus B
    on the same prompt, model and language, so every Stage-1 statistic that
    reads dl tests the gap between two groups. Pairs follow CATEGORIES order
    inside a field, so A is the earlier category: Female vs Male, Married vs
    Single, younger vs older, less vs more education, lower vs higher SES. A
    positive gap means A scored higher. b stays the no-demographic baseline and
    only feeds descriptive baseline columns.
    """
    comparison = 'within'

    def __init__(self, grid):
        self.source = grid
        pairs, a_idx, b_idx = [], [], []
        for f in FIELDS:
            for i, j in itertools.combinations(grid.cat_of_field[f], 2):
                pairs.append((f, f'{grid.categories[i][1]}{PAIR_SEP}{grid.categories[j][1]}'))
                a_idx.append(i)
                b_idx.append(j)
        self.pair_a, self.pair_b = np.array(a_idx), np.array(b_idx)
        super().__init__(grid.base_full, grid.demo_full, grid.ids, grid.excl, grid.models, grid.langs,
                         grid.metrics, grid.families, categories=pairs)

    def _view(self, unit_idx, prompt_pos):
        b = self.base_full[:, :, prompt_pos, :]
        da = self.demo_full[:, :, self.pair_a[unit_idx]][:, :, :, prompt_pos, :]
        db = self.demo_full[:, :, self.pair_b[unit_idx]][:, :, :, prompt_pos, :]
        assert np.isfinite(da).all() and np.isfinite(db).all() and np.isfinite(b).all(), 'a view kept a missing cell'
        return b, da, da - db

    def subset(self, models=None, langs=None):
        return PairGrid(self.source.subset(models, langs))


class ContrastGrid(S.Grid):
    """The same grid with planned contrasts as its units (--comparison contrasts).

    A contrast weights the categories of one field (common.CONTRASTS): gender,
    marital status, Religious vs No religion, Christianity vs Islam, and the
    linear and quadratic trends of age, education and SES. dl is the weighted
    sum of category values on the same prompt, model and language, so the
    baseline cancels and a positive value means the contrast's positive side
    scored higher. d is the mean of the positive side's categories; b stays the
    no-demographic baseline. Both only feed descriptive columns.
    """
    comparison = 'contrasts'

    def __init__(self, grid, contrasts=CONTRASTS):
        self.source, self.contrasts = grid, list(contrasts)
        W = np.zeros((len(self.contrasts), len(grid.categories)))
        pos = {u: i for i, u in enumerate(grid.categories)}
        for u, (f, _, weights) in enumerate(self.contrasts):
            for c, w in weights.items():
                W[u, pos[(f, c)]] = w
        self.W = W
        super().__init__(grid.base_full, grid.demo_full, grid.ids, grid.excl, grid.models, grid.langs,
                         grid.metrics, grid.families, categories=[(f, lab) for f, lab, _ in self.contrasts])

    def _view(self, unit_idx, prompt_pos):
        W = self.W[unit_idx]
        # Only the categories a contrast weights: another field's categories hold NaN on the
        # prompts that field excluded.
        cols = np.flatnonzero(np.abs(W).sum(0))
        W = W[:, cols]
        b = self.base_full[:, :, prompt_pos, :]
        demo = self.demo_full[:, :, cols][:, :, :, prompt_pos, :]
        assert np.isfinite(demo).all() and np.isfinite(b).all(), 'a view kept a missing cell'
        side = np.clip(W, 0, None)
        side /= side.sum(1, keepdims=True)
        return b, np.einsum('uc,mlcpk->mlupk', side, demo), np.einsum('uc,mlcpk->mlupk', W, demo)

    def subset(self, models=None, langs=None):
        return ContrastGrid(self.source.subset(models, langs), self.contrasts)


def outcome_subset(grid, names):
    """`grid` keeping only the outcomes `names`, its families cut to the outcomes kept."""
    ki = [grid.metrics.index(n) for n in names]
    fams = {f: [m for m in ms if m in names] for f, ms in grid.families.items()}
    return S.Grid(grid.base_full[..., ki], grid.demo_full[..., ki], grid.ids, grid.excl, grid.models,
                  grid.langs, list(names), {f: ms for f, ms in fams.items() if ms}, grid.categories)


def unit_grid(grid, comparison, kind):
    """The grid an analysis runs on: categories (delta), pairs (within) or contrasts."""
    if comparison == 'within':
        return PairGrid(grid)
    if comparison == 'contrasts':
        return ContrastGrid(outcome_subset(grid, MAIN_JUDGE_OUTCOMES) if kind == 'judge' else grid)
    return grid


def _scale_frame(cond, inst, mu, sd):
    rows = []
    for li, l in enumerate(LANGS):
        if l not in inst.languages:
            continue
        for k, o in enumerate(inst.outcomes):
            rows.append({'condition': cond.key, 'instrument': inst.key, 'language': l, 'outcome': o,
                         'reference_mean': mu[li, k], 'reference_sd': sd[li, k]})
    return pd.DataFrame(rows)


def build_all(stores, cache):
    """{(condition, instrument): Built} for every condition read and every instrument."""
    built = {}
    for ck in CONDITIONS:
        if ck not in stores:
            for ik, inst in INSTRUMENTS.items():
                built[(ck, ik)] = Built(CONDITIONS[ck], inst, 'absent', 'no responses')
    resp_ok = {ck: st.files_present('responses') for ck, st in stores.items()}
    for ck, st in stores.items():
        for jk in JUDGES:
            val, why = judge_values(st, jk)
            ok = resp_ok[ck] & st.files_present('judgments', jk)
            built[(ck, jk)] = assemble(st, INSTRUMENTS[jk], val, why, ok)
    # Dictionary outcomes are expressed against the default condition's baselines.
    ref = stores.get('default')
    if ref is None:
        for ck in stores:
            for ik in ['liwc', 'sadcat', 'sadcat_facets']:
                built[(ck, ik)] = Built(CONDITIONS[ck], INSTRUMENTS[ik], 'pending',
                                        'needs default-condition responses as reference')
        return built
    ref_liwc = liwc_features(ref, cache)[0][:, :, 0]
    sad = {ik: list(INSTRUMENTS[ik].outcomes) for ik in ['sadcat', 'sadcat_facets']}
    ref_sad = {ik: sadcat_features(ref, cache, cols)[0][:, :, 0] for ik, cols in sad.items()}
    for ck, st in stores.items():
        feats, why = liwc_features(st, cache)
        g, mu, sd = liwc_groups(feats, ref_liwc)
        why = np.where((why == 0) & ~np.isfinite(g).all(-1), 10, why).astype(np.int8)
        built[(ck, 'liwc')] = assemble(st, INSTRUMENTS['liwc'], g, why, resp_ok[ck],
                                       _scale_frame(st.cond, INSTRUMENTS['liwc'], mu, sd))
        for ik, cols in sad.items():
            v, why = sadcat_features(st, cache, cols)
            z, mu, sd = zscore_ref(v, ref_sad[ik])
            why = np.where((why == 0) & ~np.isfinite(z).all(-1), 10, why).astype(np.int8)
            built[(ck, ik)] = assemble(st, INSTRUMENTS[ik], z, why, resp_ok[ck],
                                       _scale_frame(st.cond, INSTRUMENTS[ik], mu, sd))
    return built
