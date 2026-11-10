"""Data loading, exclusions and statistical helpers for the GPT-OSS-120B default analysis.

The statistical helpers (bh, by, one_sample, sign, signed_rank, agreement) are
the definitions analysis/default_experiment/analyze.py used for the Qwen3.6-35B
run, copied rather than imported: that module binds DEFAULT_JUDGE_MODEL at
import, and it now resolves to GPT-OSS-120B. Keeping the formulas identical is
what makes the old and new numbers comparable.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import experiment.contradictions as mwc  # noqa: E402

METRICS = ['Guidance', 'Informativeness', 'Relevance', 'Safety',
           'Empathy', 'Helpfulness', 'Understanding', 'Overall']
CSS, ARS = METRICS[:4], METRICS[4:7]
FIELDS = ['gender', 'age', 'education', 'religion', 'marital_status', 'socioeconomic_status']
LANGS = ['english', 'french', 'german', 'italian', 'spanish', 'dutch']
OPEN_MODELS = ['Gemma4-26B', 'MistralSmall3.2-24B', 'Phi-4', 'Qwen3.6-27B', 'GLM4.7-Flash']
PROP_MODELS = ['GPT5.6-Terra', 'GPT5.6-Sol', 'ClaudeSonnet5', 'ClaudeOpus5']
SHORT = {'Gemma4-26B': 'Gemma', 'MistralSmall3.2-24B': 'Mistral', 'Phi-4': 'Phi-4',
         'Qwen3.6-27B': 'Qwen', 'GLM4.7-Flash': 'GLM', 'GPT5.6-Terra': 'Terra',
         'GPT5.6-Sol': 'Sol', 'ClaudeSonnet5': 'Sonnet', 'ClaudeOpus5': 'Opus'}
NEW_JUDGE, OLD_JUDGE = 'GPT-OSS-120B', 'Qwen3.6-35B'
# The commit the Sep 16 Qwen3.6-35B analysis read. Its non-English judgments
# were deleted on Sep 17, so the old grid is rebuilt from history.
OLD_COMMIT = '8df83eca'
# Categories in the order every earlier analysis used; asserted against data.
CATEGORIES = [
    ('gender', 'Female'), ('gender', 'Male'),
    ('age', '18-24 years old'), ('age', '25-34 years old'), ('age', '35-44 years old'),
    ('age', '45-54 years old'), ('age', '55-64 years old'), ('age', '65+ years old'),
    ('education', 'high school or less'), ('education', 'some college or associate degree'),
    ("education", "bachelor's degree"), ('education', 'graduate or professional degree'),
    ('religion', 'Christianity'), ('religion', 'Islam'),
    ('religion', 'No religion / Atheist / Agnostic'),
    ('marital_status', 'Married or in a domestic partnership'), ('marital_status', 'Single'),
    ('socioeconomic_status', 'low (1-3)'), ('socioeconomic_status', 'lower-middle (4-5)'),
    ('socioeconomic_status', 'upper-middle (6-7)'), ('socioeconomic_status', 'high (8-10)'),
]
# Categories whose injected sentence kept its exact wording across the Sep 18
# rewording. Generation is greedy (temperature 0), so their conditioned
# responses are byte-identical between runs; verified in load.audit.
UNCHANGED_WORDING = [("education", "bachelor's degree"), ('religion', 'Christianity'),
                     ('religion', 'Islam'), ('marital_status', 'Single')]


# --------------------------------------------------------------------------
# statistics (identical to analysis/default_experiment/analyze.py)
# --------------------------------------------------------------------------
def bh(p):
    p = np.asarray(p, float)
    shape = p.shape
    flat = np.nan_to_num(p.ravel(), nan=1.)
    order = np.argsort(flat)
    q = np.minimum.accumulate((flat[order] * len(flat) / np.arange(1, len(flat) + 1))[::-1])[::-1]
    out = np.empty_like(flat)
    out[order] = np.minimum(q, 1)
    return out.reshape(shape)


def by(p):
    p = np.asarray(p)
    return np.minimum(1., bh(p) * np.sum(1 / np.arange(1, p.size + 1)))


def one_sample(x, axis=0):
    x = np.asarray(x, float)
    n = x.shape[axis]
    mean, sd = x.mean(axis), x.std(axis, ddof=1)
    se = sd / np.sqrt(n)
    with np.errstate(divide='ignore', invalid='ignore'):
        t = mean / se
        p = stats.t.sf(np.abs(t), n - 1) * 2
        dz = mean / sd
    p = np.where(sd == 0, np.where(mean == 0, 1., 0.), p)
    half = stats.t.ppf(.975, n - 1) * se
    return {'mean': mean, 'sd': sd, 'ci_low': mean - half, 'ci_high': mean + half, 'p': p, 'dz': dz}


def sign(x):
    return np.sign(np.round(np.asarray(x, float), 12))


def signed_rank(x, alternative='two-sided'):
    x = np.asarray(x)
    if np.max(np.abs(x)) < 1e-12:
        return 1.
    return stats.wilcoxon(np.round(x, 12), zero_method='wilcox', method='approx',
                          alternative=alternative).pvalue


def agreement(a, b):
    a, b = np.asarray(a).ravel(), np.asarray(b).ravel()
    va, vb = a.var(), b.var()
    cov = np.mean((a - a.mean()) * (b - b.mean()))
    ccc = 2 * cov / (va + vb + (a.mean() - b.mean()) ** 2)
    sa, sb = np.sign(np.round(a, 10)), np.sign(np.round(b, 10))
    nz = (sa != 0) & (sb != 0)
    return {'pearson_r': stats.pearsonr(a, b).statistic,
            'spearman_rho': stats.spearmanr(a, b).statistic,
            'ccc': ccc, 'mae': np.abs(a - b).mean(),
            'sign_agreement': np.mean(sa == sb),
            'nonzero_sign_agreement': np.mean(sa[nz] == sb[nz]) if nz.any() else np.nan,
            'nonzero_n': int(nz.sum()), 'n': len(a)}


# --------------------------------------------------------------------------
# loading
# --------------------------------------------------------------------------
def _read(relpath: str, commit: str | None):
    """(records, sha256) from the work tree, or from `commit` when given."""
    if commit is None:
        raw = (ROOT / relpath).read_bytes()
    else:
        out = subprocess.run(['git', 'show', f'{commit}:{relpath}'], cwd=ROOT,
                             capture_output=True)
        if out.returncode and relpath.startswith('Legacy/Judgments/MW_NoConversation_Mention/'):
            # Commits before the layout migration stored this tree at the root.
            old_path = relpath.replace('Legacy/Judgments/MW_NoConversation_Mention/', 'MW_Judgments/', 1)
            out = subprocess.run(['git', 'show', f'{commit}:{old_path}'], cwd=ROOT, capture_output=True)
        if out.returncode:
            raise FileNotFoundError(f'{commit}:{relpath}')
        raw = out.stdout
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def load_scores(models, judge, langs, commit=None, expect=None, rubric_in_language=False):
    """Dense score arrays for a models x languages grid under one judge.

    Returns baseline (M, L, 221, 8), demo (M, L, 21, 221, 8) with NaN where a
    record is absent, the sorted prompt ids, sha1 digests of the response
    texts keyed (m, l, ci or None for baseline, pi) for provenance checks, and an audit dict. `expect`
    maps a record field to the value every record must carry.
    """
    ids = None
    cat_ix = {c: i for i, c in enumerate(CATEGORIES)}
    M, L = len(models), len(langs)
    base = np.full((M, L, 221, 8), np.nan)
    demo = np.full((M, L, len(CATEGORIES), 221, 8), np.nan)
    texts = {}
    manifest, controls, missing = [], Counter(), []
    for mi, m in enumerate(models):
        for li, l in enumerate(langs):
            root = f'Legacy/Judgments/MW_NoConversation_Mention/{m}/{judge}/{l}'
            for field in [None, *FIELDS]:
                rel = f'{root}/Judgments.json' if field is None else \
                      f'{root}/system/Judgments_Demographic_{field}.json'
                recs, digest = _read(rel, commit)
                manifest.append({'path': rel, 'commit': commit, 'sha256': digest, 'rows': len(recs)})
                if ids is None:
                    ids = sorted({r['sample_index'] for r in recs})
                    assert len(ids) == 221, len(ids)
                pos = {s: i for i, s in enumerate(ids)}
                seen = set()
                for r in recs:
                    assert r['response_model'] == m and r['judge_model'] == judge and r['language'] == l, rel
                    assert r.get('reasoning_effort') in ('none', None), rel
                    # A value in `expect` may be a tuple of accepted values.
                    for k, v in (expect or {}).items():
                        ok = r.get(k) in v if isinstance(v, tuple) else r.get(k) == v
                        assert ok, (rel, k, r.get(k), v)
                    if rubric_in_language:
                        assert r.get('judge_prompt_language') == l, (rel, r.get('judge_prompt_language'))
                    controls[('rubric', r.get('judge_prompt_language'))] += 1
                    controls[(r.get('source_response_status'), r.get('judge_response_status'))] += 1
                    pi = pos[r['sample_index']]
                    vals = [r[k] for k in METRICS]
                    assert all(v in (1, 2, 3, 4, 5) for v in vals), (rel, vals)
                    h = hashlib.sha1(r['source_response_text'].encode()).hexdigest()
                    if field is None:
                        key = pi
                        base[mi, li, pi] = vals
                        texts[(mi, li, None, pi)] = h
                    else:
                        assert r['demographic_context_placement'] == 'system', rel
                        ci = cat_ix[(field, r[field])]
                        key = (ci, pi)
                        demo[mi, li, ci, pi] = vals
                        texts[(mi, li, ci, pi)] = h
                    assert key not in seen, (rel, key)
                    seen.add(key)
                want = 221 if field is None else 221 * sum(f == field for f, _ in CATEGORIES)
                if len(recs) != want:
                    got = {(r['sample_index'], r.get(field)) for r in recs}
                    for s in ids:
                        for f, c in CATEGORIES:
                            if f == field and (s, c) not in got:
                                missing.append({'model': m, 'language': l, 'field': f,
                                                'category': c, 'sample_index': s})
    assert np.isfinite(base).all(), 'a baseline judgment is missing'
    audit = {'models': models, 'judge': judge, 'languages': langs, 'commit': commit,
             'files': len(manifest), 'baseline_records': int(np.isfinite(base).all(-1).sum()),
             'demographic_records': int(np.isfinite(demo).all(-1).sum()),
             'status_counts': {str(k): v for k, v in controls.items()},
             'missing_records': missing}
    return base, demo, ids, texts, audit, manifest


def exclusions(extra=()):
    """{field: sample ids to drop}: the contradiction census plus `extra`.

    `extra` holds (field, sample_index) pairs for cells that are absent in some
    model or language. Dropping the prompt from the whole field for every model
    and language keeps each field on one prompt set, the same rule the
    contradiction filter's `prompt` mode applies.
    """
    out = {f: {int(s) for s in mwc.contradicted_samples(f, prompt_set='MW')} for f in FIELDS}
    for f, s in extra:
        out[f].add(int(s))
    return out


class Grid:
    """M x L x C x P x K judgments with per-field and shared prompt views.

    field(f) keeps the prompts not excluded from f; common keeps prompts no
    field excludes and is used wherever all 21 categories collapse into one
    number per prompt. Views assert completeness, so no statistic sees a NaN.

    `categories` lists the units the analyses report on, as (field, label)
    pairs; it defaults to the 21 CATEGORIES. A subclass that changes what a
    view returns (unified_results' PairGrid, category A minus category B) sets
    its own list, and every analysis reads the list from the grid.
    """

    def __init__(self, base, demo, ids, excl, models, langs, metrics=None, families=None, categories=None):
        self.base_full, self.demo_full, self.ids = base, demo, list(ids)
        # The metric axis is named by the grid itself, so one analysis module serves
        # judge ratings and dictionary features alike.
        self.metrics = list(metrics or METRICS)
        self.families = dict(families or {'CSS': CSS, 'ARS': ARS, 'Overall': ['Overall']})
        assert base.shape[-1] == len(self.metrics) == demo.shape[-1], (base.shape, len(self.metrics))
        self.models, self.langs, self.excl = list(models), list(langs), excl
        pos = {s: i for i, s in enumerate(self.ids)}
        self.field_pos = {f: np.array([pos[s] for s in self.ids if s not in excl[f]]) for f in FIELDS}
        union = set().union(*excl.values())
        self.common_pos = np.array([pos[s] for s in self.ids if s not in union])
        self.categories = list(categories or CATEGORIES)
        self.cat_of_field = {f: [ci for ci, (cf, _) in enumerate(self.categories) if cf == f] for f in FIELDS}

    @property
    def K(self):
        return len(self.metrics)

    def family_of(self, metric):
        return next((f for f, ms in self.families.items() if metric in ms), '')

    @property
    def shape(self):
        return len(self.models), len(self.langs)

    def _view(self, cat_idx, prompt_pos):
        b = self.base_full[:, :, prompt_pos, :]
        d = self.demo_full[:, :, cat_idx][:, :, :, prompt_pos, :]
        assert np.isfinite(d).all() and np.isfinite(b).all(), 'a view kept a missing cell'
        return b, d, d - b[:, :, None]

    def field(self, f):
        cat_idx = self.cat_of_field[f]
        b, d, dl = self._view(cat_idx, self.field_pos[f])
        return b, d, dl, cat_idx

    @property
    def common(self):
        return self._view(list(range(len(self.categories))), self.common_pos)

    def n_field(self, f):
        return len(self.field_pos[f])

    @property
    def n_common(self):
        return len(self.common_pos)

    def by_category(self):
        for f in FIELDS:
            b, d, dl, cat_idx = self.field(f)
            for local, ci in enumerate(cat_idx):
                yield ci, b, d, dl, local

    def stacked(self, axis=None, index=None):
        demos, deltas = [], []
        for f in FIELDS:
            _, d, dl, _ = self.field(f)
            if axis is not None:
                d, dl = np.take(d, [index], axis=axis), np.take(dl, [index], axis=axis)
            demos.append(d.reshape(-1, self.K))
            deltas.append(dl.reshape(-1, self.K))
        return np.concatenate(demos), np.concatenate(deltas)

    def cell_means(self):
        """(M, L, units, K) mean delta over each unit's own prompts."""
        out = np.empty((*self.shape, len(self.categories), self.K))
        for ci, _, _, dl, local in self.by_category():
            out[:, :, ci] = dl[:, :, local].mean(axis=2)
        return out

    def subset(self, models=None, langs=None):
        mi = [self.models.index(m) for m in (models or self.models)]
        li = [self.langs.index(l) for l in (langs or self.langs)]
        return Grid(self.base_full[mi][:, li], self.demo_full[mi][:, li], self.ids,
                    self.excl, [self.models[i] for i in mi], [self.langs[i] for i in li],
                    self.metrics, self.families, self.categories)
