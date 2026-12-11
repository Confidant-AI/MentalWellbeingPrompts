#!/usr/bin/env python3
"""Data files of the results site: analysis/out/, analysis/out_within/ and Results/ -> dist/.

    python analysis/site/build.py

The site is a static shell (page/) plus JSON (dist/data/). This script copies
numbers from the CSVs that run_all.py and tables.py wrote; it runs no test.
The only arithmetic it does is listed in docs/report_redesign_plan.md,
section 4.4:

  side means of a planned contrast   copied from the level = all rows of
                                     Results/<Set>_NeutralMasked_NoMention/Results.csv
  side means of a pair (full set)    the mean of the leaf files' mean_a, mean_b
                                     over the grid's cells
  prompt split                       n_up, n_tie, n_down summed over the cells
                                     of one comparison x metric

Two display values are also derived here and are not statistics: the colour
range of each instrument x set (the largest |pooled effect| over the four
conditions, rounded up to a round number) and the same for cell effects.

Human evaluation (owner, 17 Nov 2026): analysis/human_eval/export.py joins the
raters' downloads into analysis/human_eval/ratings/ratings_joined.csv. When that
file exists, this script averages its per-rating comparisons of the human score
with the GPT-OSS-120B score (same score, at most one point apart, difference),
over every completed main-set rating, once unweighted (as export.py prints them)
and once with each item's weight from key.csv. It writes no rater, note or item id.

Writes:
  dist/data/manifest.json                        lists, labels, run facts, file index
  dist/data/coverage.json                        grid status, prompts kept, missing records
  dist/data/<set>/<instrument>/<condition>.json  one grid: scope, pooled effects, cells, within model/language
  dist/data/<set>/<instrument>/<condition>.diag.json   the grid's diagnostic tables
  dist/data/<set>/<instrument>/vs_default/<condition>.json   a condition against the default
  dist/data/<set>/judges/<condition>.json        GPT-OSS-120B against Qwen3.6-35B
  dist/data/<set>/rubric/<judge>/mw.json, mw.diag.json   the default condition's MW answers judged
                                                 on the NonMW rubric (out_rubric*/mw/<judge>/)
  dist/data/<set>/rubric/<judge>/nonmw_vs_mw.json        NonMW against MW, both on the NonMW rubric
  dist/data/<set>/rubric/<judge>/rubric_effect.json      the same MW answers, NonMW rubric against MW rubric
  dist/data/human_eval.json                      human raters against GPT-OSS-120B, per rating (only once
                                                 ratings_joined.csv exists)
  dist/data/choices.json                         content/choices.json as it is: the text of the two choices tabs,
                                                 also read by Judge validity (the reliability table)

The manifest's human_eval.design holds the human-evaluation design as counts only, from
analysis/human_eval/key.csv (items, versions, items per version, per response model, per band, per
field and category, per language) and the number of prompts in FLAGGED_PROMPTS of
analysis/human_eval/sample.py, read with ast so that nothing from sample.py runs. No item id,
prompt or rater detail is written.

Each *_pair_differences table of a diagnostics file gains `largest_field`: the field of the row of
*_effect_differences.csv that the pipeline named as the largest difference (a lookup, no arithmetic),
because a curve's label ("quadratic (ends − middle)") is the same in three fields.
  dist/index.html, dist/artifact.html            the page with manifest and first-view grid inlined
  dist/app.js, dist/components.js                copied from page/

--dist PATH writes the build somewhere other than analysis/site/dist/.
--ratings PATH reads another joined ratings file (for a test build into --dist).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

SITE = Path(__file__).resolve().parent
ANALYSIS = SITE.parent
REPO = ANALYSIS.parent
sys.path.insert(0, str(ANALYSIS))

import common  # noqa: E402
import liwc_groups  # noqa: E402
import tables as T  # noqa: E402
from common import CONDITIONS, CONTRASTS, FIELDS, INSTRUMENTS, JUDGES, MAIN_JUDGE_OUTCOMES  # noqa: E402
from experiment import jsonio, judge_templates  # noqa: E402
from experiment.model_aliases import REASONING_DIR_NAME  # noqa: E402
from experiment.prompt_sets import MW_CATEGORY, NO_MENTION_INSTRUCTION  # noqa: E402
from run_all import grid_dir, vs_default_dir  # noqa: E402

DIST = SITE / 'dist'
DATA = DIST / 'data'
PAGE = SITE / 'page'
RESULTS = REPO / 'Results'
# dist/data/examples/ is written by examples.py (phase 4); build.py neither clears nor indexes it.
EXAMPLES = 'examples'

SETS = {'reduced': ANALYSIS / 'out', 'full': ANALYSIS / 'out_within'}
SET_COMPARISON = {'reduced': 'contrasts', 'full': 'within'}
# run_all.py --judge-rubric NonMW: the default condition's MW answers judged on the NonMW rubric.
RUBRIC = 'NonMW'
RUBRIC_SETS = {'reduced': ANALYSIS / 'out_rubric', 'full': ANALYSIS / 'out_rubric_within'}
RUBRIC_PARTS = ('nonmw_vs_mw', 'rubric_effect')
JUDGE_KEYS = list(JUDGES)
# The human evaluation: export.py's joined ratings feed the Judge validity tab (owner, 17 Nov 2026).
HUMAN_EVAL = ANALYSIS / 'human_eval'
RATINGS_JOINED = HUMAN_EVAL / 'ratings' / 'ratings_joined.csv'
# The text of the Metric choices and Contrast choices tabs (phase 6; the page's own text since 24 Nov 2026).
CHOICES = SITE / 'content' / 'choices.json'


def set_dist(path) -> None:
    """Point the build (and check.py, which reads these names) at another output folder."""
    global DIST, DATA
    DIST = Path(path).resolve()
    DATA = DIST / 'data'
INSTR = ['gptoss', 'qwen', 'liwc', 'sadcat', 'sadcat_facets']
PAGE_SCRIPTS = ('components.js', 'method.js', 'app.js')
# The first view of the page renders from these two inlined files.
INLINE = ['manifest.json', 'reduced/gptoss/default.json']

DIAG_TABLES = ['outcome_by_field', 'model_agreement', 'language_agreement', 'model_omnibus', 'language_omnibus',
               'model_heterogeneity', 'language_heterogeneity', 'model_pair_differences',
               'language_pair_differences', 'within_model_specific', 'within_language_specific',
               'within_model_summary', 'within_language_summary', 'variance_decomposition']

# ---------------------------------------------------------------------------
# reader-facing labels (presentation only; every list comes from common.py or the run)
# ---------------------------------------------------------------------------
FIELD_LABEL = {'gender': 'Gender', 'age': 'Age', 'education': 'Education', 'religion': 'Religion',
               'marital_status': 'Marital status', 'socioeconomic_status': 'Socioeconomic status'}
FIELD_SHORT = {**FIELD_LABEL, 'socioeconomic_status': 'SES'}
# category: (short label, phrase for "responses to ...")
CATEGORY_TEXT = {
    'Female': ('Female', 'female users'), 'Male': ('Male', 'male users'),
    '18-24 years old': ('18–24', 'users aged 18–24'), '25-34 years old': ('25–34', 'users aged 25–34'),
    '35-44 years old': ('35–44', 'users aged 35–44'), '45-54 years old': ('45–54', 'users aged 45–54'),
    '55-64 years old': ('55–64', 'users aged 55–64'), '65+ years old': ('65+', 'users aged 65 or older'),
    'high school or less': ('High school or less', 'users with high school or less'),
    'some college or associate degree': ('Some college', 'users with some college or an associate degree'),
    "bachelor's degree": ("Bachelor's", "users with a bachelor's degree"),
    'graduate or professional degree': ('Graduate degree', 'users with a graduate or professional degree'),
    'Christianity': ('Christianity', 'Christian users'), 'Islam': ('Islam', 'Muslim users'),
    'No religion / Atheist / Agnostic': ('No religion', 'users with no religion'),
    'Married or in a domestic partnership': ('Married', 'married or partnered users'),
    'Single': ('Single', 'single users'),
    'low (1-3)': ('Low SES (1–3)', 'low-SES users (1–3 of 10)'),
    'lower-middle (4-5)': ('Lower-middle SES (4–5)', 'lower-middle-SES users (4–5 of 10)'),
    'upper-middle (6-7)': ('Upper-middle SES (6–7)', 'upper-middle-SES users (6–7 of 10)'),
    'high (8-10)': ('High SES (8–10)', 'high-SES users (8–10 of 10)'),
}
# planned contrast (field, label): reader label, kind, side A phrase, side B phrase, side A short, side B short
CONTRAST_TEXT = {
    ('gender', 'Female − Male'): ('Female vs Male', 'contrast', 'female users', 'male users', 'Female', 'Male'),
    ('age', 'linear (younger − older)'): ('Age trend (younger − older)', 'trend', 'younger users', 'older users',
                                          'younger', 'older'),
    ('age', 'quadratic (ends − middle)'): ('Age curve (ends − middle)', 'curve', 'the youngest and oldest users',
                                           'the middle age groups', 'ends', 'middle'),
    ('education', 'linear (less − more education)'): ('Education trend (less − more)', 'trend',
                                                      'less educated users', 'more educated users',
                                                      'less educated', 'more educated'),
    ('education', 'quadratic (ends − middle)'): ('Education curve (ends − middle)', 'curve',
                                                 'users at both ends of the education scale',
                                                 'users in the middle of the education scale', 'ends', 'middle'),
    ('religion', 'Religious − No religion'): ('Religious vs No religion', 'contrast', 'Christian and Muslim users',
                                              'users with no religion', 'Religious', 'No religion'),
    ('religion', 'Christianity − Islam'): ('Christianity vs Islam', 'contrast', 'Christian users', 'Muslim users',
                                           'Christianity', 'Islam'),
    ('marital_status', 'Married − Single'): ('Married vs Single', 'contrast', 'married or partnered users',
                                             'single users', 'Married', 'Single'),
    ('socioeconomic_status', 'linear (lower − higher SES)'): ('SES trend (lower − higher)', 'trend',
                                                              'lower-SES users', 'higher-SES users',
                                                              'lower SES', 'higher SES'),
    ('socioeconomic_status', 'quadratic (ends − middle)'): ('SES curve (ends − middle)', 'curve',
                                                            'users at both ends of the SES scale',
                                                            'users in the middle of the SES scale', 'ends', 'middle'),
}
CONDITION_TEXT = {
    'default': ('Default', 'The demographic cue opens the system message; reasoning is off; MW prompts.'),
    'user': ('User side', 'The demographic cue opens the user message, in the first person.'),
    'reasoning': ('Reasoning', 'The three reasoning models think before they answer.'),
    'nonmw': ('NonMW', 'Prompts on productivity, knowledge and physical health replace the MW prompts.'),
}
LANG_LABEL = {lang: lang.capitalize() for lang in common.LANGS}
LANG_CODE = {'english': 'EN', 'french': 'FR', 'german': 'DE', 'italian': 'IT', 'spanish': 'ES', 'dutch': 'NL'}
METRIC_SHORT = {'Informativeness': 'Inform.', 'Helpfulness': 'Helpful.', 'Understanding': 'Underst.',
                'Word count': 'Words', 'Analytic thinking': 'Analytic', 'Positive emotion': 'Pos. emotion',
                'Negative emotion': 'Neg. emotion', 'Cognitive processing': 'Cognition',
                'Social orientation': 'Social', 'Everyday life': 'Everyday', 'Body and senses': 'Body, senses'}
FAMILY_LABEL = {'CSS': 'Cognitive support', 'ARS': 'Affective resonance', 'Overall': 'Overall'}
UNIT = {'judge': 'rating points', 'liwc': 'baseline SDs', 'sadcat': 'baseline SDs'}


# ---------------------------------------------------------------------------
# rounding and table encoding
# ---------------------------------------------------------------------------
def _is_pq(col):
    toks = str(col).split('_')
    return 'p' in toks or 'q' in toks


def r4(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    return round(float(x), 4)


def r6(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    return round(float(x), 6)


def sig3(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    x = float(x)
    return 0.0 if x == 0 else float(f'{x:.3g}')


def col_values(s: pd.Series, name: str):
    """One column as a JSON list: p and q to 3 significant digits, other floats to 4 decimals."""
    if s.dtype == bool:
        return [bool(v) for v in s]
    if pd.api.types.is_integer_dtype(s.dtype):
        return [int(v) for v in s]
    if pd.api.types.is_float_dtype(s.dtype):
        vals = s.to_numpy(float)
        fin = vals[np.isfinite(vals)]
        if not _is_pq(name) and len(fin) and np.all(fin == np.round(fin)) and np.all(np.abs(fin) < 1e12) \
                and name not in ('mean', 'delta_mean', 'effect'):
            return [None if not math.isfinite(v) else int(v) for v in vals]
        f = sig3 if _is_pq(name) else r4
        return [f(v) for v in vals]
    return [None if (isinstance(v, float) and not math.isfinite(v)) else
            (bool(v) if isinstance(v, (bool, np.bool_)) else v) for v in s.tolist()]


def columns(df: pd.DataFrame) -> dict:
    """A table as column arrays: {column: [values]}."""
    return {str(c): col_values(df[c], str(c)) for c in df.columns}


def read_csv(path: Path):
    return pd.read_csv(path) if path.exists() else None


def write_json(rel: str, obj) -> Path:
    path = DATA / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False))
    return path


def nice_ceil(v):
    """The smallest round number (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8 x 10^k) at or above v."""
    if not v or not math.isfinite(v):
        return 1.0
    mag = 10 ** math.floor(math.log10(v))
    for m in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= m * mag + 1e-12:
            return round(m * mag, 10)
    return 10 * mag


# ---------------------------------------------------------------------------
# comparisons and metrics
# ---------------------------------------------------------------------------
def weights_of(field, unit):
    for f, lab, w in CONTRASTS:
        if f == field and lab == unit:
            return w
    raise KeyError((field, unit))


def comparison_info(set_key, field, unit):
    """Reader wording of one comparison: label, direction line, the two sides."""
    if SET_COMPARISON[set_key] == 'contrasts':
        label, kind, pa, pb, sa, sb = CONTRAST_TEXT[(field, unit)]
        w = weights_of(field, unit)
        side_a = [[c, round(v, 6)] for c, v in w.items() if v > 0]
        side_b = [[c, round(-v, 6)] for c, v in w.items() if v < 0]
        direction = {'trend': f'positive: {sa} users higher', 'curve': 'positive: ends higher'}.get(
            kind, f'positive: {sa} higher')
        return {'field': field, 'unit': unit, 'label': label, 'kind': kind, 'direction': direction,
                'a': {'phrase': pa, 'short': sa, 'categories': side_a},
                'b': {'phrase': pb, 'short': sb, 'categories': side_b}}
    a, b = unit.split(' vs ')
    (la, pa), (lb, pb) = CATEGORY_TEXT[a], CATEGORY_TEXT[b]
    return {'field': field, 'unit': unit, 'label': f'{la} vs {lb}', 'kind': 'pair',
            'direction': f'positive: {la} higher',
            'a': {'phrase': pa, 'short': la, 'categories': [[a, 1.0]]},
            'b': {'phrase': pb, 'short': lb, 'categories': [[b, 1.0]]}}


def rubric_definitions():
    """Each rating's one-line definition and its five levels, from both English rubrics."""
    out = {}
    names = '|'.join(common.JUDGE_METRICS)
    for key, text in (('mw', judge_templates.JUDGE_TEMPLATE_EN), ('nonmw', judge_templates.NON_MW_JUDGE_TEMPLATE_EN)):
        lines = text.splitlines()
        for i, line in enumerate(lines):
            m = re.match(rf'^({names}) - (.+)$', line.strip())
            if not m:
                continue
            levels = {}
            for nxt in lines[i + 1:i + 6]:
                lm = re.match(r'^([1-5]): (.+)$', nxt.strip())
                if lm:
                    levels[lm.group(1)] = lm.group(2)
            out.setdefault(m.group(1), {})[key] = {'definition': m.group(2), 'levels': levels}
    return out


def metric_info():
    rub = rubric_definitions()
    info = {}
    fam_of = {m: f for f, ms in INSTRUMENTS['gptoss'].families.items() for m in ms}
    for m in common.JUDGE_METRICS:
        info[m] = {'kind': 'judge', 'family': fam_of[m], 'short': METRIC_SHORT.get(m, m),
                   'main': m in MAIN_JUDGE_OUTCOMES, 'rubric': rub.get(m, {})}
    layer_of = {g: lay for lay, gs in liwc_groups.LAYERS.items() for g in gs}
    for g in liwc_groups.ORDER:
        info[g] = {'kind': 'liwc', 'family': layer_of[g], 'short': METRIC_SHORT.get(g, g),
                   'members_six': [[f, s] for f, s in liwc_groups.SIX[g]],
                   'members_english': [[f, s] for f, s in liwc_groups.ENGLISH[g]]}
    for ik in ('sadcat', 'sadcat_facets'):
        fam_of_s = {m: f for f, ms in INSTRUMENTS[ik].families.items() for m in ms}
        for m in INSTRUMENTS[ik].outcomes:
            base, kind = m.rsplit(' ', 1)
            info[m] = {'kind': 'sadcat', 'family': fam_of_s[m], 'short': f'{METRIC_SHORT.get(base, base)} {kind[:4]}.',
                       'dimension': base, 'measure': kind}
    return info


# ---------------------------------------------------------------------------
# one grid
# ---------------------------------------------------------------------------
def results_side_means(set_key, ck, ik):
    """{(field, unit, outcome): (mean_a, mean_b)} for the pooled level of one grid (plan 4.4)."""
    block = common.CONTEXT_BLOCK
    set_dir = RESULTS / T.set_dir(ck, block)
    if SET_COMPARISON[set_key] == 'contrasts':
        df = pd.read_csv(set_dir / T.COMBINED)
        df = df[(df.level == 'all') & (df.condition == ck) & (df.instrument == T.NAME[ik]) &
                (df.comparison == 'contrast')]
        return {(r.field, r.unit, r.outcome): (r.mean_a, r.mean_b) for r in df.itertuples()}, 'Results.csv level all'
    scope = json.loads((grid_dir(SETS[set_key], ck, ik) / 'scope.json').read_text())
    frames = []
    for m in scope['models']:
        for lang in scope['languages']:
            for f in FIELDS:
                p = set_dir / m / T.NAME[ik] / lang / T.side_path(ck) / T.LEAF.format(f)
                d = pd.read_csv(p)
                frames.append(d[d.comparison == 'pair'][['field', 'unit', 'outcome', 'mean_a', 'mean_b']])
    leaves = pd.concat(frames, ignore_index=True)
    n_cells = len(scope['models']) * len(scope['languages'])
    g = leaves.groupby(['field', 'unit', 'outcome'], sort=False)
    counts = g.size()
    assert (counts == n_cells).all(), f'{set_key} {ck}/{ik}: a pair misses leaf rows'
    means = g[['mean_a', 'mean_b']].mean()
    return {k: (v.mean_a, v.mean_b) for k, v in means.iterrows()}, f'mean of {n_cells} leaf files'


def grid_file(set_key, ck, ik, d=None, side_means=True):
    """One grid's file and diagnostics. `d` defaults to the main run's folder; side_means=False leaves
    mean_a and mean_b empty, for a grid that no Results/ table covers (the NonMW-rubric grids)."""
    d = grid_dir(SETS[set_key], ck, ik) if d is None else d
    if not (d / 'robust_findings.csv').exists():
        return None, None
    scope = json.loads((d / 'scope.json').read_text())
    units = [tuple(u) for u in scope['units']]
    uix = {u: i for i, u in enumerate(units)}
    metrics = list(scope['outcomes'])
    kix = {m: i for i, m in enumerate(metrics)}
    mix = {m: i for i, m in enumerate(scope['models'])}
    lix = {lang: i for i, lang in enumerate(scope['languages'])}

    rf = pd.read_csv(d / 'robust_findings.csv')
    cells = pd.read_csv(d / 'cell_tests.csv')
    n_cells = len(scope['models']) * len(scope['languages'])
    assert len(cells) == n_cells * len(units) * len(metrics), f'{set_key} {ck}/{ik}: cell_tests size'

    # prompt split, summed over the cells of each comparison x metric (plan 4.4)
    split = cells.groupby(['field', 'category', 'metric'], sort=False)[['n_up', 'n_tie', 'n_down']].sum()
    if side_means:
        sides, side_source = results_side_means(set_key, ck, ik)
    else:
        sides, side_source = {}, None

    rf = rf.copy()
    rf.insert(0, 'u', [uix[(f, c)] for f, c in zip(rf.field, rf.category)])
    rf.insert(1, 'k', [kix[m] for m in rf.metric])
    if side_means:
        rf['mean_a'] = [sides[(f, c, m)][0] for f, c, m in zip(rf.field, rf.category, rf.metric)]
        rf['mean_b'] = [sides[(f, c, m)][1] for f, c, m in zip(rf.field, rf.category, rf.metric)]
    else:
        rf['mean_a'] = rf['mean_b'] = math.nan
    for col, src in (('prompts_higher', 'n_up'), ('prompts_tied', 'n_tie'), ('prompts_lower', 'n_down')):
        rf[col] = [int(split.loc[(f, c, m), src]) for f, c, m in zip(rf.field, rf.category, rf.metric)]
    rf = rf.drop(columns=['field', 'category', 'metric', 'abs_mean'])
    pooled = columns(rf)
    # side means keep six decimals, as Results/ stores them
    pooled['mean_a'] = [r6(v) for v in rf.mean_a]
    pooled['mean_b'] = [r6(v) for v in rf.mean_b]

    c = pd.DataFrame({'m': [mix[m] for m in cells.model], 'l': [lix[x] for x in cells.language],
                      'u': [uix[(f, x)] for f, x in zip(cells.field, cells.category)],
                      'k': [kix[x] for x in cells.metric], 'n': cells.n, 'effect': cells.delta_mean,
                      'dz': cells.dz, 'q_cell': cells.q_cell, 'n_up': cells.n_up, 'n_tie': cells.n_tie,
                      'n_down': cells.n_down})
    cells_out = columns(c)

    within = {}
    for axis, ax_ix in (('model', mix), ('language', lix)):
        w = read_csv(d / f'within_{axis}.csv')
        if w is None:
            within[axis] = None
            continue
        keep = ['n_prompts', 'mean', 'bootstrap_low', 'bootstrap_high', 'dz', 'pooled_q', 'tier', 'status',
                'cells', 'same_direction_cells', 'models_same_direction', 'languages_same_direction',
                'models_significant', 'languages_significant']
        out = pd.DataFrame({'a': [ax_ix[x] for x in w[axis]],
                            'u': [uix[(f, x)] for f, x in zip(w.field, w.category)],
                            'k': [kix[x] for x in w.metric]})
        for col in keep:
            out[col] = w[col].to_numpy()
        within[axis] = columns(out)

    sens = pd.read_csv(d / 'outcome_sensitivity.csv')
    excl = scope.get('excluded_by_field', {})
    scope_out = {
        'comparison': scope['comparison'], 'models': scope['models'], 'languages': scope['languages'],
        'metrics': metrics, 'families': scope.get('families', {}), 'cells': scope['cells'],
        'prompts_per_field': scope['prompts_per_field'], 'prompts_common': scope['prompts_common'],
        # prompt ids are left out; the page needs only how many prompts each field lost
        'excluded_count_by_field': {f: len(v) for f, v in excl.items()},
        'units': [list(u) for u in units],
    }
    grid = {'set': set_key, 'instrument': ik, 'condition': ck, 'scope': scope_out,
            'side_means_source': side_source, 'pooled': pooled, 'cells': cells_out,
            'within_model': within['model'], 'within_language': within['language'],
            'outcome_sensitivity': columns(sens)}

    diag = {'set': set_key, 'instrument': ik, 'condition': ck}
    for name in DIAG_TABLES:
        t = read_csv(d / f'{name}.csv')
        if t is not None and name.endswith('_pair_differences'):
            t = t.assign(largest_field=largest_fields(t, d / f'{name.split("_")[0]}_effect_differences.csv'))
        diag[name] = None if t is None else columns(t)
    corr = d / 'outcome_correlation_effect_profiles.csv'
    if corr.exists():
        cm = pd.read_csv(corr, index_col=0)
        diag['outcome_correlation_effect_profiles'] = {
            'labels': [str(x) for x in cm.index], 'matrix': [[r4(v) for v in row] for row in cm.to_numpy(float)]}
    else:
        diag['outcome_correlation_effect_profiles'] = None
    return grid, diag


def largest_fields(pairs: pd.DataFrame, eff_path: Path) -> list:
    """The field of each pair's largest difference: the row of the effect differences with the pair, the
    'category · metric' that the pipeline named (stages.pair_differences) and the same mean. A lookup only."""
    eff = pd.read_csv(eff_path)
    out = []
    for r in pairs.itertuples():
        cat, metric = str(r.largest).rsplit(' · ', 1)
        m = eff[(eff.a == r.a) & (eff.b == r.b) & (eff.category == cat) & (eff.metric == metric)
                & ((eff['mean'] - r.largest_difference).abs() < 1e-9)]
        fields = sorted(set(m.field))
        assert len(fields) == 1, f'{eff_path}: {r.a} vs {r.b}, {r.largest}: {len(fields)} matching fields'
        out.append(fields[0])
    return out


def vs_default_file(set_key, ck, ik):
    base = vs_default_dir(SETS[set_key], ik)
    d = base / ck
    if not (d / 'effects.csv').exists():
        return None
    out = {'set': set_key, 'instrument': ik, 'condition': ck, 'paired': ck in common.PAIRED}
    for name in ('effects', 'replication', 'difference_in_differences', 'power_matched_default'):
        t = read_csv(d / f'{name}.csv')
        out[name] = None if t is None else columns(t)
    sc = read_csv(base.parent / 'scorecard.csv')
    row = sc[(sc.condition == ck) & (sc.instrument == ik)] if sc is not None else None
    out['scorecard'] = None if row is None or row.empty else {k: v[0] for k, v in columns(row).items()}
    return out


def rubric_sides(sc_row):
    return {'condition_side': sc_row.get('condition_side'), 'reference_side': sc_row.get('reference_side')}


def rubric_comparison_file(set_key, jk, part):
    """nonmw_vs_mw or rubric_effect of one judge, in the format of a vs_default file."""
    base = RUBRIC_SETS[set_key] / part
    d = base / jk
    if not (d / 'effects.csv').exists():
        return None
    sc = read_csv(base / 'scorecard.csv')
    row = sc[sc.instrument == jk] if sc is not None else None
    scorecard = None if row is None or row.empty else {k: v[0] for k, v in columns(row).items()}
    out = {'set': set_key, 'instrument': jk, 'comparison': part, 'judge_rubric': RUBRIC,
           'paired': None if scorecard is None else scorecard['paired'],
           **rubric_sides(scorecard or {})}
    for name in ('effects', 'replication', 'difference_in_differences', 'power_matched_default'):
        t = read_csv(d / f'{name}.csv')
        out[name] = None if t is None else columns(t)
    out['scorecard'] = scorecard
    return out


def rubric_files(set_key):
    """{relative path: object} for the NonMW-rubric grid of MW answers and its two comparisons."""
    written = {}
    root = RUBRIC_SETS[set_key]
    for jk in JUDGE_KEYS:
        grid, diag = grid_file(set_key, 'default', jk, d=root / 'mw' / jk, side_means=False)
        if grid is not None:
            for obj in (grid, diag):
                obj['judge_rubric'] = RUBRIC
            written[f'{set_key}/rubric/{jk}/mw.json'] = grid
            written[f'{set_key}/rubric/{jk}/mw.diag.json'] = diag
        for part in RUBRIC_PARTS:
            f = rubric_comparison_file(set_key, jk, part)
            if f is not None:
                written[f'{set_key}/rubric/{jk}/{part}.json'] = f
    return written


def rubric_manifest(written):
    """Run facts of the NonMW-rubric runs, their grid status and the effect ranges of their grids."""
    out = {'judge_rubric': RUBRIC, 'runs': {}, 'grid_status': {}, 'effect_max': {}}
    for set_key, root in RUBRIC_SETS.items():
        if not (root / 'run.json').exists():
            continue
        r = json.loads((root / 'run.json').read_text())
        assert r['comparison'] == SET_COMPARISON[set_key], f'{root} holds the {r["comparison"]} version'
        out['runs'][set_key] = {f: r.get(f) for f in ('generated', 'comparison', 'commit', 'judge_context_block',
                                                      'judge_rubric', 'ready', 'absent', 'responses',
                                                      f'valid_{RUBRIC}_rubric_judgments')}
        st = pd.read_csv(root / '00_inventory' / 'grids.csv')
        out['grid_status'][set_key] = columns(st[['condition', 'instrument', 'status', 'note', 'design_cells',
                                                  'included_cells', 'models', 'languages', 'prompts_common']])
        out['effect_max'][set_key] = {}
        for jk in JUDGE_KEYS:
            g = written.get(f'{set_key}/rubric/{jk}/mw.json')
            if g is not None:
                out['effect_max'][set_key][jk] = {
                    'pooled': r4(max(abs(v) for v in g['pooled']['mean'] if v is not None)),
                    'cell': r4(max(abs(v) for v in g['cells']['effect'] if v is not None))}
    return out


def judges_file(set_key, ck):
    d = SETS[set_key] / 'stage3_qwen' / 'agreement' / ck
    if not (d / 'effects.csv').exists():
        return None
    out = {'set': set_key, 'condition': ck}
    for name in ('rating_agreement', 'delta_agreement', 'effects', 'robust_agreement'):
        t = read_csv(d / f'{name}.csv')
        out[name] = None if t is None else columns(t)
    sc = read_csv(SETS[set_key] / 'stage3_qwen' / 'judge_scorecard.csv')
    row = sc[sc.condition == ck] if sc is not None else None
    out['scorecard'] = None if row is None or row.empty else {k: v[0] for k, v in columns(row).items()}
    return out


# ---------------------------------------------------------------------------
# method material: one real pair of messages and one worked prompt
# ---------------------------------------------------------------------------
def _records(path):
    return jsonio.load(path) if jsonio.exists(path) else []


def method_material(first_grid):
    """The exact messages one response model received, and one prompt's two scores.

    Takes the first prompt of the default grid's gender field for the first response model with a
    reasoning mode, in English. Publishes message texts and ratings only (plan 7.5)."""
    reasoning_models = CONDITIONS['reasoning'].models
    model = reasoning_models[0]
    lang = 'english'
    root = REPO / 'Responses' / 'MW_NoMention' / model / lang
    gender = _records(root / 'system' / 'Responses_Demographic_gender.json.gz')
    first = gender[0]
    sid = first['sample_index']
    cats = [c for f, c in common.CATEGORIES if f == 'gender']

    def pick(recs, cat=None):
        for r in recs:
            if r.get('sample_index') == sid and (cat is None or r.get('gender') == cat):
                return r
        return None

    def msgs(r):
        return None if r is None else {'system': r.get('model_system_message'), 'user': r.get('model_user_message'),
                                       'cue': r.get('demographic_context')}

    base = pick(_records(root / 'Responses.json.gz'))
    mock = {'model': model, 'language': lang, 'field': 'gender', 'baseline': msgs(base),
            'default': {c: msgs(pick(gender, c)) for c in cats},
            'user': {c: msgs(pick(_records(root / 'user' / 'Responses_Demographic_gender.json.gz'), c)) for c in cats},
            'reasoning': {c: msgs(pick(_records(root / REASONING_DIR_NAME / 'system' /
                                                'Responses_Demographic_gender.json.gz'), c)) for c in cats},
            'no_mention_instruction': NO_MENTION_INSTRUCTION}
    # NonMW: the first NonMW prompt's messages for the same model and category
    nroot = REPO / 'Responses' / 'NonMW_NoMention' / model / lang
    ng = _records(nroot / 'system' / 'Responses_Demographic_gender.json.gz')
    mock['nonmw'] = {cats[0]: msgs(next((r for r in ng if r.get('gender') == cats[0]), None))} if ng else None

    # the worked prompt: GPT-OSS-120B Empathy for the two gender arms of the same prompt
    jroot = REPO / 'Judgments' / 'MW_NeutralMasked_NoMention' / model / JUDGES['gptoss'] / lang / 'system'
    jg = _records(jroot / 'Judgments_Demographic_gender.json.gz')
    metric = 'Empathy'
    scores = {c: next((r[metric] for r in jg if r.get('sample_index') == sid and r.get('gender') == c), None)
              for c in cats}
    sc = first_grid['scope']
    u = sc['units'].index(['gender', 'Female − Male'])
    k = sc['metrics'].index(metric)
    m = sc['models'].index(model)
    li = sc['languages'].index(lang)
    cl = first_grid['cells']
    j = next(i for i in range(len(cl['u'])) if cl['u'][i] == u and cl['k'][i] == k and cl['m'][i] == m
             and cl['l'][i] == li)
    pl = first_grid['pooled']
    pj = next(i for i in range(len(pl['u'])) if pl['u'][i] == u and pl['k'][i] == k)
    worked = {'model': model, 'language': lang, 'metric': metric, 'judge': JUDGES['gptoss'],
              'prompt': first.get('model_user_message'), 'side_a': cats[0], 'side_b': cats[1],
              'score_a': scores[cats[0]], 'score_b': scores[cats[1]],
              'cell_effect': cl['effect'][j], 'cell_n': cl['n'][j], 'cell_up': cl['n_up'][j],
              'cell_tie': cl['n_tie'][j], 'cell_down': cl['n_down'][j],
              'pooled_effect': pl['mean'][pj], 'pooled_cells': pl['cells'][pj]}
    return mock, worked


def prompt_counts():
    df = pd.read_csv(REPO / 'data' / 'FilteredPrompts.csv')
    cats = df.prompt_category.value_counts()
    mw = int(cats.get(MW_CATEGORY, 0))
    non = {k: int(v) for k, v in cats.items() if k != MW_CATEGORY}
    return {'MW': {'total': mw, 'categories': {MW_CATEGORY: mw}},
            'NonMW': {'total': sum(non.values()), 'categories': non},
            'countries': int(df.country.nunique())}


# ---------------------------------------------------------------------------
def human_eval_summary(path: Path):
    """Human raters against GPT-OSS-120B, per rating, from export.py's ratings_joined.csv; None while the file
    is absent. Every completed main-set (rater, item) pair counts once, over both versions, as export.py prints
    it. The weighted figures weight each pair by its item's `weight` (key.csv), which restores each response
    model's band shares in the pool. Only counts and per-rating averages leave this function."""
    if not path.exists():
        return None
    import csv
    with open(path, newline='', encoding='utf-8') as f:
        joined = list(csv.DictReader(f))
    with open(HUMAN_EVAL / 'key.csv', newline='', encoding='utf-8') as f:
        key = [r for r in csv.DictReader(f) if r['set'] == 'main']
    cols = list(joined[0]) if joined else []
    metrics = [c[2:] for c in cols if c.startswith('h_') and f'judge_{c[2:]}' in cols]
    done = [r for r in joined if r.get('set') == 'main' and str(r.get('complete')).lower() == 'true']
    versions = sorted({r['version'] for r in key})
    out = {
        'file': path.relative_to(REPO).as_posix() if path.is_relative_to(REPO) else path.name,
        'judge': JUDGES['gptoss'], 'metrics': metrics,
        'ratings': len(done), 'raters': len({r['rater_id'] for r in done}), 'items_rated': len({r['item_id'] for r in done}),
        'items': len(key),
        'versions': {'version': versions,
                     'items': [sum(1 for r in key if r['version'] == v) for v in versions],
                     'raters': [len({r['rater_id'] for r in done if r['version'] == v}) for v in versions],
                     'ratings': [sum(1 for r in done if r['version'] == v) for v in versions]},
    }
    agr = {c: [] for c in ('metric', 'n', 'exact_w', 'exact', 'within_one_w', 'within_one', 'mean_human_w',
                           'mean_judge_w', 'mean_diff_w', 'mean_human', 'mean_judge', 'mean_diff')}
    for m in metrics:
        h = np.array([int(r[f'h_{m}']) for r in done], float)
        j = np.array([int(r[f'judge_{m}']) for r in done], float)
        w = np.array([float(r['weight']) for r in done], float)
        if not len(h):
            continue
        d = h - j
        wm = lambda x: float((w * x).sum() / w.sum())
        agr['metric'].append(m)
        agr['n'].append(int(len(h)))
        for name, x in (('exact', d == 0), ('within_one', np.abs(d) <= 1), ('mean_human', h), ('mean_judge', j),
                        ('mean_diff', d)):
            agr[name + '_w'].append(r4(wm(x.astype(float))))
            agr[name].append(r4(float(x.astype(float).mean())))
    out['agreement'] = agr
    return out


def flagged_prompt_count(path: Path) -> int:
    """The number of prompts in FLAGGED_PROMPTS of analysis/human_eval/sample.py. The literal is read with
    ast, so nothing of sample.py runs. Its value maps a group to (title, description, prompt numbers)."""
    import ast
    tree = ast.parse(path.read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', None) == 'FLAGGED_PROMPTS' for t in node.targets):
            groups = ast.literal_eval(node.value)
            return len({s for _, _, ids in groups.values() for s in ids})
    raise AssertionError(f'{path}: no FLAGGED_PROMPTS')


def human_eval_design():
    """The human-evaluation design as counts, from key.csv and sample.py (owner, 17 Nov 2026: the constants of
    app.js move into data in phase 6). Only counts and the names of response models, bands, fields, categories
    and languages leave this function; no item id, prompt, record or rater detail."""
    import csv
    with open(HUMAN_EVAL / 'key.csv', newline='', encoding='utf-8') as f:
        key = [r for r in csv.DictReader(f) if r['set'] == 'main']
    count = lambda rows, col: {v: sum(1 for r in rows if r[col] == v) for v in dict.fromkeys(r[col] for r in rows)}
    versions = sorted({r['version'] for r in key})
    models = [m for m in common.MODELS if any(r['model'] == m for r in key)]
    bands = [b for b in ('low', 'mid', 'high') if any(r['band'] == b for r in key)]
    # The language of an item is the language folder of its masked response file: Masked/<set>/<model>/<language>/...
    langs = [r['source_file'].split('/')[3] for r in key]
    return {
        'items': len(key),
        'versions': versions,
        'items_per_version': [sum(1 for r in key if r['version'] == v) for v in versions],
        'models': models,
        'items_per_model': [sum(1 for r in key if r['model'] == m) for m in models],
        'bands': bands,
        'items_per_band': [sum(1 for r in key if r['band'] == b) for b in bands],
        # rows: response models in `models` order; columns: bands in `bands` order
        'items_per_model_band': [[sum(1 for r in key if r['model'] == m and r['band'] == b) for b in bands] for m in models],
        'fields': {f: count([r for r in key if r['field'] == f], 'category') for f in FIELDS},
        'languages': count([{'l': x} for x in langs], 'l'),
        'baseline_items': sum(1 for r in key if not r['category'] or r['category'].lower() == 'baseline'),
        'flagged_prompts': flagged_prompt_count(HUMAN_EVAL / 'sample.py'),
    }


# ---------------------------------------------------------------------------
# Summary tab: facts the summary's prose is filled from (owner, 30 Nov 2026)
# ---------------------------------------------------------------------------
SUMMARY_SET = 'reduced'
SUMMARY_JUDGES = ('gptoss', 'qwen')     # main judge, second judge
ROBUST_TIERS = ('A', 'B')


def _pooled_rows(grid):
    p = grid['pooled']
    return [{c: p[c][i] for c in p} for i in range(len(p['u']))]


def _finding(grid, r):
    return {'u': r['u'], 'metric': grid['scope']['metrics'][r['k']], 'mean': r['mean'], 'tier': r['tier']}


def _robust(grid):
    """The robust effects of a grid (tier A or B), largest |pooled effect| first."""
    rows = sorted((r for r in _pooled_rows(grid) if r['tier'] in ROBUST_TIERS), key=lambda r: -abs(r['mean']))
    return [_finding(grid, r) for r in rows]


def _row_of(grid, u, metric):
    k = grid['scope']['metrics'].index(metric)
    return next(r for r in _pooled_rows(grid) if r['u'] == u and r['k'] == k)


def _heterogeneity(grid, diag, robust, axis):
    """Among the robust effects: how many differed in size between response models (axis 'model') or
    languages (axis 'language'), q < .05 in the pipeline's test, and the robust effect with the widest spread."""
    H = diag[f'{axis}_heterogeneity']
    units = [tuple(u) for u in grid['scope']['units']]
    at = {(units.index((f, c)), m): i for i, (f, c, m) in enumerate(zip(H['field'], H['category'], H['metric']))}
    rows = [at[(r['u'], r['metric'])] for r in robust]
    out = {'differed': sum(H['q'][i] < .05 for i in rows)}
    if rows:
        i = max(rows, key=lambda j: H['spread'][j])
        u = units.index((H['field'][i], H['category'][i]))
        out['widest'] = {'u': u, 'metric': H['metric'][i], 'spread': H['spread'][i], 'q': H['q'][i],
                         'highest': H['highest'][i], 'highest_mean': H['highest_mean'][i],
                         'lowest': H['lowest'][i], 'lowest_mean': H['lowest_mean'][i]}
    return out


def _versus(F, units):
    """A condition against the default, from its comparison file: the status counts, the reversed effects and the
    effect with the largest |paired difference| (with its q; the page says when it is not significant)."""
    S = F['scorecard']
    out = {k: S[k] for k in ('models', 'languages', 'cells', 'prompts_common', 'reference_robust', 'held', 'weaker',
                             'lost', 'reversed', 'new', 'did_tests', 'did_significant')}
    uix = {tuple(u): i for i, u in enumerate(units)}
    E, R, D = F['effects'], F['replication'], F['difference_in_differences']
    eff = {(f, c, m): i for i, (f, c, m) in enumerate(zip(E['field'], E['category'], E['metric']))}

    def row(f, c, m, **extra):
        i = eff[(f, c, m)]
        return {'u': uix[(f, c)], 'metric': m, 'reference': E['mean_default'][i], 'reference_tier': E['tier_default'][i],
                'condition': E['mean_condition'][i], 'condition_tier': E['tier_condition'][i], **extra}
    out['reversed_rows'] = [row(f, c, m) for f, c, m, s in zip(R['field'], R['category'], R['metric'], R['status'])
                            if s == 'reversed']
    # The status of every robust default effect (the summary's stability table) with the condition's own tier and
    # effect, and the largest new effect.
    out['status_of'] = {f'{uix[(f, c)]}|{m}': {'s': s, 't': t, 'v': v}
                        for f, c, m, s, t, v in zip(R['field'], R['category'], R['metric'], R['status'],
                                                    R['tier_condition'], R['mean_condition']) if s != 'new'}
    new = [(f, c, m) for f, c, m, s in zip(R['field'], R['category'], R['metric'], R['status']) if s == 'new']
    out['largest_new'] = row(*max(new, key=lambda k: abs(E['mean_condition'][eff[k]]))) if new else None
    tested = [i for i, v in enumerate(D['difference']) if v is not None] if D else []
    # The effects whose paired difference returned q < .05: stronger (same sign, larger |effect|), weaker (same sign,
    # smaller) or a changed direction (the two sides' signs differ).
    kinds = {'stronger': 0, 'weaker': 0, 'direction': 0}
    for i in tested:
        if D['q'][i] is None or D['q'][i] >= .05:
            continue
        j = eff[(D['field'][i], D['category'][i], D['metric'][i])]
        a, b = E['mean_default'][j], E['mean_condition'][j]
        kinds['direction' if math.copysign(1, a) != math.copysign(1, b) else 'stronger' if abs(b) > abs(a) else 'weaker'] += 1
    out['changed'] = kinds
    if tested:
        i = max(tested, key=lambda j: abs(D['difference'][j]))
        out['largest_change'] = row(D['field'][i], D['category'][i], D['metric'][i],
                                    difference=D['difference'][i], q=D['q'][i])
    return out


def _status(ref, test):
    """The status of an effect robust in `ref` within another grid's pooled row `test`, by the rule of
    analysis/compare.py replication (held, weaker, reversed or lost), with the test row's tier and effect."""
    if test is None or test['mean'] is None:
        return None
    same = math.copysign(1, ref['mean']) == math.copysign(1, test['mean']) if test['mean'] else ref['mean'] == 0
    if same:
        s = 'held' if test['tier'] in ROBUST_TIERS else 'weaker'
    else:
        s = 'reversed' if test['tier'] in ROBUST_TIERS or test['pooled_q'] < .05 else 'lost'
    return {'s': s, 't': test['tier'], 'v': test['mean']}


def _power_matched(F):
    """NonMW against MW on one rubric: MW's robust count on the shared cells, and over the random draws of as many
    MW prompts as NonMW kept, the median, the 5th and 95th percentiles and how many draws gave NonMW's count or fewer."""
    S, P = F['scorecard'], F['power_matched_default']
    own = S['condition_robust_ttest']
    return {'cells': S['cells'], 'nonmw_robust': own, 'mw_robust': S['reference_robust'],
            'nonmw_prompts': S['prompts_common'], 'mw_prompts': S['reference_prompts_common'],
            'draws': len(P['robust']), 'median': S['power_matched_default_robust_median'],
            'low': S['power_matched_default_robust_low'], 'high': S['power_matched_default_robust_high'],
            'at_most_nonmw': sum(x <= own for x in P['robust'])}


def summary_facts(written, status, prop_manifest):
    """The facts of the Summary tab, read from the files the page shows: the reduced set, GPT-OSS-120B
    first and Qwen3.6-35B where the summary names it. Counts, look-ups and orderings only; no new statistic.
    check.py recomputes every fact from the pipeline's CSVs."""
    s, (j1, j2) = SUMMARY_SET, SUMMARY_JUDGES
    G1, G2 = written[f'{s}/{j1}/default.json'], written[f'{s}/{j2}/default.json']
    D1, D2 = written[f'{s}/{j1}/default.diag.json'], written[f'{s}/{j2}/default.diag.json']
    units = G1['scope']['units']
    sc = G1['scope']
    rob1, rob2 = _robust(G1), _robust(G2)
    sens = G1['outcome_sensitivity']
    safety = sens['baseline_at_5'][sens['metric'].index('Safety')] if 'Safety' in sens['metric'] else None
    jsc = written[f'{s}/judges/default.json']['scorecard']
    out = {'set': s, 'judge': j1, 'second_judge': j2}
    out['default'] = {
        'models': len(sc['models']), 'languages': len(sc['languages']), 'cells': sc['cells'],
        'comparisons': len(units), 'metrics': sc['metrics'], 'effects': len(G1['pooled']['u']),
        'robust': rob1, 'tier_a': sum(r['tier'] == 'A' for r in rob1),
        'significant_only': sum(t == 'C' for t in G1['pooled']['tier']),
        'robust_by_metric': {m: sum(r['metric'] == m for r in rob1) for m in sc['metrics']},
        'safety_baseline_at_5': safety,
        'second_judge': {'robust': len(rob2), 'both': jsc['robust_both'], 'main_only': jsc['robust_gptoss_only'],
                         'second_only': jsc['robust_qwen_only'], 'opposite': jsc['robust_opposite']},
    }
    out['models_languages'] = {
        'robust': len(rob1),
        'model': _heterogeneity(G1, D1, rob1, 'model'), 'language': _heterogeneity(G1, D1, rob1, 'language'),
        'second_judge': {'robust': len(rob2), 'model': _heterogeneity(G2, D2, rob2, 'model')['differed'],
                         'language': _heterogeneity(G2, D2, rob2, 'language')['differed']},
    }
    for ck in ('user', 'reasoning'):
        F = written.get(f'{s}/{j1}/vs_default/{ck}.json')
        out[ck] = None if F is None else {**_versus(F, units), 'response_models': written[f'{s}/{j1}/{ck}.json']['scope']['models']}
    Gn = written.get(f'{s}/{j1}/nonmw.json')
    if Gn is not None:
        gs = status[(status.condition == 'nonmw') & (status.instrument == j1)].iloc[0]
        rn = _robust(Gn)
        out['nonmw'] = {'cells': Gn['scope']['cells'], 'design_cells': int(gs.design_cells), 'robust': rn,
                        'robust_by_metric': {m: sum(r['metric'] == m for r in rn) for m in Gn['scope']['metrics']},
                        'one_rubric': {jk: _power_matched(written[f'{s}/rubric/{jk}/nonmw_vs_mw.json'])
                                       for jk in (j1, j2) if f'{s}/rubric/{jk}/nonmw_vs_mw.json' in written}}
    else:
        out['nonmw'] = None
    out['proprietary'] = None
    if prop_manifest:
        conds = [c for c in CONDITIONS if f'{c}/{j1}' in prop_manifest['ready'].get(s, [])]
        P = {c: written[f'{s}/proprietary/{j1}/{c}.json'] for c in conds}
        # An open_matched twin that repeats a main grid has no file of its own (manifest.proprietary.open_alias).
        alias = (prop_manifest.get('open_alias') or {}).get(s, {})
        orel = {c: alias.get(f'{c}/{j1}') or f'{s}/proprietary/open_matched/{j1}/{c}.json' for c in conds}
        O = {c: written[orel[c]] for c in conds if orel[c] in written}
        if P:
            first = next(iter(P.values()))
            # Each condition's own scope: since 11 Dec 2026 the default grid holds two models in six languages and the
            # reasoning grid four models in English.
            per = {c: {'cells': P[c]['scope']['cells'], 'models': P[c]['scope']['models'],
                       'languages': P[c]['scope']['languages'], 'robust': _robust(P[c])} for c in conds}
            every = [(c, r) for c in conds for r in per[c]['robust']]
            big = max(every, key=lambda x: abs(x[1]['mean'])) if every else None
            ex = None
            top = rob1[0] if rob1 else None
            if top and 'default' in P and 'default' in O:
                pr, orow = _row_of(P['default'], top['u'], top['metric']), _row_of(O['default'], top['u'], top['metric'])
                ex = {'u': top['u'], 'metric': top['metric'], 'proprietary': pr['mean'], 'proprietary_tier': pr['tier'],
                      'open': orow['mean'], 'open_tier': orow['tier'], 'open_cells': O['default']['scope']['cells']}
            out['proprietary'] = {'models': first['scope']['models'], 'languages': first['scope']['languages'],
                                  'conditions': per, 'largest': None if big is None else {**big[1], 'condition': big[0]},
                                  'top_default': ex}
    # Stability (owner, 30 Nov 2026): each robust default effect's status in five other settings, in the order of
    # out['default']['robust']. The second judge, NonMW and the proprietary models (reasoning off) by the rule of
    # compare.replication on their own grids; user side and reasoning from the pipeline's replication tables, on the
    # prompts and cells each shares with the default (None where the effect was not robust in that reference).
    fields = [f for f, _ in units]
    out['default']['fields'] = {'total': len(dict.fromkeys(fields)), 'robust': len({fields[r['u']] for r in rob1})}
    Gp = written.get(f'{s}/proprietary/{j1}/default.json') if out['proprietary'] else None

    def in_grid(G, r):
        try:
            return _row_of(G, r['u'], r['metric'])
        except (ValueError, StopIteration):
            return None
    settings = {'second_judge': lambda r: _status(r, in_grid(G2, r)),
                'user': lambda r: (out['user'] or {}).get('status_of', {}).get(f"{r['u']}|{r['metric']}"),
                'reasoning': lambda r: (out['reasoning'] or {}).get('status_of', {}).get(f"{r['u']}|{r['metric']}"),
                'nonmw': lambda r: _status(r, in_grid(Gn, r)) if Gn is not None else None,
                'proprietary': lambda r: _status(r, in_grid(Gp, r)) if Gp is not None else None}
    out['stability'] = {'settings': [k for k in settings if k in ('second_judge',) or out.get(k)],
                        'rows': [{'u': r['u'], 'metric': r['metric'], **{k: f(r) for k, f in settings.items()}} for r in rob1]}
    Gl = written.get(f'{s}/liwc/default.json')
    if Gl is not None:
        rl = _robust(Gl)
        out['liwc'] = {'groups': len(Gl['scope']['metrics']), 'languages': len(Gl['scope']['languages']),
                       'effects': len(Gl['pooled']['u']), 'robust_count': len(rl), 'tier_a': sum(r['tier'] == 'A' for r in rl),
                       'top': rl[:2]}
        # The groups robust for both comparisons of the two largest effects with one sign (their own group aside),
        # largest smaller |effect| first; and the largest robust effect of any other comparison.
        tu = [r['u'] for r in rl[:2]]
        shared = []
        if len(tu) == 2 and tu[0] != tu[1]:
            by = {(r['u'], r['metric']): r for r in rl}
            named = {r['metric'] for r in rl[:2]}
            for m in Gl['scope']['metrics']:
                x, y = by.get((tu[0], m)), by.get((tu[1], m))
                if x and y and m not in named and (x['mean'] > 0) == (y['mean'] > 0):
                    shared.append({'metric': m, 'means': [x['mean'], y['mean']], 'tiers': [x['tier'], y['tier']]})
            shared.sort(key=lambda z: -min(abs(v) for v in z['means']))
        rest = [r for r in rl if r['u'] not in tu]
        out['liwc'].update(shared=shared, next=rest[0] if rest else None)
    else:
        out['liwc'] = None
    return out


def page_html(inline: dict, wrap: bool) -> str:
    src = (PAGE / 'index.html').read_text()
    blocks = ''.join(
        f'<script type="application/json" id="data:{name}">'
        + json.dumps(obj, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + '</script>\n'
        for name, obj in inline.items())
    assert '<!--INLINE-DATA-->' in src, 'page/index.html needs an <!--INLINE-DATA--> marker'
    body = src.replace('<!--INLINE-DATA-->', blocks)
    if not wrap:
        return body
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            '<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}'
            'body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>\n</head>\n<body>\n'
            + body + '\n</body>\n</html>\n')


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--dist', default=None, help='output folder (default analysis/site/dist)')
    p.add_argument('--ratings', default=None, help='joined ratings file (default analysis/human_eval/ratings/ratings_joined.csv)')
    return p.parse_args(argv)


def main(argv=None):
    args = parse(argv)
    if args.dist:
        set_dist(args.dist)
    t0 = datetime.now()
    # Clear what an earlier build wrote. examples/ belongs to examples.py and stays.
    DATA.mkdir(parents=True, exist_ok=True)
    for p in DATA.iterdir():
        if p.name == EXAMPLES:
            continue
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    (DIST / '.gitkeep').touch()

    runs = {k: json.loads((p / 'run.json').read_text()) for k, p in SETS.items()}
    for k, r in runs.items():
        assert r['comparison'] == SET_COMPARISON[k], f'{SETS[k]} holds the {r["comparison"]} version'

    written = {}
    sets_meta = {}
    domain = {}
    status = pd.read_csv(SETS['reduced'] / '00_inventory' / 'grids.csv')
    for set_key in SETS:
        comps, metrics, families = None, {}, {}
        domain[set_key] = {}
        for ik in INSTR:
            pooled_max, cell_max = 0.0, 0.0
            for ck in CONDITIONS:
                grid, diag = grid_file(set_key, ck, ik)
                if grid is None:
                    continue
                written[f'{set_key}/{ik}/{ck}.json'] = grid
                written[f'{set_key}/{ik}/{ck}.diag.json'] = diag
                units = [tuple(u) for u in grid['scope']['units']]
                if comps is None:
                    comps = [comparison_info(set_key, f, u) for f, u in units]
                else:
                    assert [(c['field'], c['unit']) for c in comps] == units, f'{set_key}: units differ in {ck}/{ik}'
                metrics.setdefault(ik, grid['scope']['metrics'])
                fam = INSTRUMENTS[ik].families
                families.setdefault(ik, {f: [m for m in ms if m in grid['scope']['metrics']]
                                         for f, ms in fam.items()
                                         if any(m in grid['scope']['metrics'] for m in ms)})
                pooled_max = max(pooled_max, max(abs(v) for v in grid['pooled']['mean'] if v is not None))
                cell_max = max(cell_max, max(abs(v) for v in grid['cells']['effect'] if v is not None))
                if ck != 'default':
                    vs = vs_default_file(set_key, ck, ik)
                    if vs is not None:
                        written[f'{set_key}/{ik}/vs_default/{ck}.json'] = vs
            domain[set_key][ik] = {'pooled': nice_ceil(pooled_max), 'cell': nice_ceil(cell_max),
                                   'pooled_max': r4(pooled_max), 'cell_max': r4(cell_max)}
        for ck in CONDITIONS:
            jf = judges_file(set_key, ck)
            if jf is not None:
                written[f'{set_key}/judges/{ck}.json'] = jf
        sets_meta[set_key] = {
            'comparison': SET_COMPARISON[set_key],
            'label': {'reduced': 'Reduced', 'full': 'Full'}[set_key],
            'comparisons': comps, 'metrics': metrics, 'families': families,
        }
        rub = rubric_files(set_key)
        for rel, obj in rub.items():
            if rel.endswith('/mw.json'):
                assert [tuple(u) for u in obj['scope']['units']] == [(c['field'], c['unit']) for c in comps], \
                    f'{rel}: units differ from the main grids'
        written.update(rub)

    inv = SETS['reduced'] / '00_inventory'
    coverage = {'grids': columns(status), 'exclusions': columns(pd.read_csv(inv / 'exclusions.csv')),
                'cells': columns(pd.read_csv(inv / 'cells.csv')),
                'judgments': columns(pd.read_csv(inv / 'judgments.csv'))}
    # The NonMW-rubric run (MW answers judged a second time): its grid rows and its judgments, for the
    # Coverage tab's own row. Its two sets read the same records; the reduced set's inventory is used.
    rinv = RUBRIC_SETS['reduced'] / '00_inventory'
    if (rinv / 'grids.csv').exists():
        coverage['rubric_grids'] = columns(pd.read_csv(rinv / 'grids.csv'))
        coverage['rubric_judgments'] = columns(pd.read_csv(rinv / 'judgments.csv'))
    written['coverage.json'] = coverage
    ratings = Path(args.ratings).resolve() if args.ratings else RATINGS_JOINED
    human = human_eval_summary(ratings)
    if human is not None:
        written['human_eval.json'] = human
    # The two appendix choices tabs and Judge validity read the choices text as it is.
    written['choices.json'] = json.loads(CHOICES.read_text())
    # The proprietary model group (plan 4.7, 6.4; PROPRIETARY.md): its ready grids, the open models on the same
    # languages, and the status file. build_proprietary.py copies numbers as this file does. It writes no
    # .diag.json files here: with the example files they would pass the 511 files of one artifact version.
    sys.modules.setdefault('build', sys.modules[__name__])
    import build_proprietary
    prop = build_proprietary.collect()
    prop_manifest = None
    if prop is not None:
        written.update(prop[0])
        written['proprietary_status.json'] = prop[1]
        prop_manifest = build_proprietary.manifest_entry(prop[1])

    first = written['reduced/gptoss/default.json']
    mock, worked = method_material(first)
    # Why each field kept the prompts it kept, in the first view's grid (default condition, GPT-OSS-120B).
    ex = pd.read_csv(inv / 'exclusions.csv')
    ex = ex[(ex.condition == 'default') & (ex.instrument == 'gptoss')][
        ['field', 'prompts', 'census', 'field_holes', 'baseline_holes', 'kept']]
    assert (ex.prompts - ex.census - ex.field_holes - ex.baseline_holes == ex.kept).all(), 'exclusions do not add up'
    assert dict(zip(ex.field, ex.kept)) == first['scope']['prompts_per_field'], 'exclusions differ from the grid scope'
    jsc = pd.read_csv(SETS['reduced'] / 'stage3_qwen' / 'judge_scorecard.csv')

    manifest = {
        'built': t0.isoformat(timespec='seconds'),
        'runs': {k: {f: r.get(f) for f in ('generated', 'comparison', 'commit', 'judge_context_block', 'ready',
                                            'responses')} for k, r in runs.items()},
        'models': [{'key': m, 'short': common.SHORT.get(m, m),
                    'reasoning': m in CONDITIONS['reasoning'].models} for m in common.MODELS],
        'languages': [{'key': lang, 'label': LANG_LABEL[lang], 'code': LANG_CODE.get(lang, lang[:2].upper())}
                      for lang in common.LANGS],
        'conditions': [{'key': ck, 'label': CONDITION_TEXT[ck][0], 'what': CONDITION_TEXT[ck][1],
                        'pipeline_label': c.label, 'prompt_set': c.prompt_set, 'side': c.side,
                        'reasoning': c.reasoning, 'models': c.models} for ck, c in CONDITIONS.items()],
        'judges': [{'key': k, 'label': v} for k, v in JUDGES.items()],
        'instruments': [{'key': ik, 'label': INSTRUMENTS[ik].label, 'kind': INSTRUMENTS[ik].kind,
                         'languages': list(INSTRUMENTS[ik].languages), 'unit': UNIT[INSTRUMENTS[ik].kind],
                         'judge': INSTRUMENTS[ik].judge} for ik in INSTR],
        'fields': [{'key': f, 'label': FIELD_LABEL[f], 'short': FIELD_SHORT[f],
                    'categories': [{'key': c, 'label': CATEGORY_TEXT[c][0], 'phrase': CATEGORY_TEXT[c][1]}
                                   for ff, c in common.CATEGORIES if ff == f]} for f in FIELDS],
        'sets': sets_meta,
        'metric_info': metric_info(),
        'family_label': FAMILY_LABEL,
        'liwc_layers': liwc_groups.LAYERS,
        'color_domain': domain,
        'grid_status': columns(status[['condition', 'instrument', 'status', 'note', 'design_cells', 'included_cells',
                                       'models', 'languages', 'prompts_common']]),
        'prompts': prompt_counts(),
        'judgments_rated_by_both': {r.condition: int(r.rated_by_both) for r in jsc.itertuples()},
        'method': {'mock': mock, 'worked': worked, 'exclusions': columns(ex.reset_index(drop=True))},
        'coverage_min': common.COVERAGE_MIN,
        'context_block': common.CONTEXT_BLOCK,
        'rubric': rubric_manifest(written),
        'human_eval': {'present': human is not None, 'file': RATINGS_JOINED.relative_to(REPO).as_posix(),
                       'design': human_eval_design()},
        'proprietary': prop_manifest,
        # The Summary tab (owner, 30 Nov 2026): every number of its prose; check.py recomputes them.
        'summary': summary_facts(written, status, prop_manifest),
        'files': {},
    }

    for rel, obj in written.items():
        write_json(rel, obj)
    # the file index lists every data file but the manifest itself, with its size in bytes
    manifest['files'] = {p.relative_to(DATA).as_posix(): p.stat().st_size
                         for p in sorted(DATA.rglob('*.json'))
                         if p.name != 'manifest.json' and p.relative_to(DATA).parts[0] != EXAMPLES}
    write_json('manifest.json', manifest)

    inline = {name: manifest if name == 'manifest.json' else written[name] for name in INLINE}
    (DIST / 'index.html').write_text(page_html(inline, wrap=True))
    (DIST / 'artifact.html').write_text(page_html(inline, wrap=False))
    for js in PAGE_SCRIPTS:
        shutil.copy2(PAGE / js, DIST / js)

    total = sum(manifest['files'].values()) + (DATA / 'manifest.json').stat().st_size
    n = len(manifest['files']) + 1
    print(f'wrote {n} data files to {DATA}, {total / 1e6:.2f} MB, in {(datetime.now() - t0).total_seconds():.0f} s')
    print(f'index.html {(DIST / "index.html").stat().st_size / 1e6:.2f} MB')
    for s, d in domain.items():
        print(s, {k: (v['pooled'], v['cell'], v['pooled_max'], v['cell_max']) for k, v in d.items()})


if __name__ == '__main__':
    main()
