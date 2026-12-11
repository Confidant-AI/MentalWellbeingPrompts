"""Paths, conditions, instruments and shared imports for the analysis.

Statistics come from stats.py, the LIWC groups from liwc_groups.py and the
LIWC and SADCAT scorers from scoring.py.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

# The experiment package (prompt sets, model aliases, judge checks) sits at the repository root.
sys.path.insert(0, str(REPO))

import liwc_groups as G  # noqa: E402
import stats as S  # noqa: E402
from experiment.model_aliases import (API_RESPONSE_MODEL_ALIASES, DEFAULT_JUDGE_MODELS,  # noqa: E402
                                      DEFAULT_RESPONSE_MODELS, NON_REASONING_MODELS, REASONING_DIR_NAME)
from experiment.prompt_sets import judgments_root, masked_root, responses_root  # noqa: E402
from experiment import jsonio  # noqa: E402,F401  (the corpus files are .json.gz; grids._load reads them)


MODELS = list(DEFAULT_RESPONSE_MODELS)
# The response models a run reads (run_all.py --model-group). open: the five open models of every
# main run (DEFAULT_RESPONSE_MODELS). proprietary: the hosted aliases of API_RESPONSE_MODEL_ALIASES
# that have at least one response file on disk (proprietary_models). set_model_group rebinds MODELS
# before a read, so Condition.models follows it; a module that imported MODELS by name keeps the
# open list.
MODEL_GROUP = 'open'
MODEL_GROUPS = ('open', 'proprietary')
OPEN_MODELS = tuple(DEFAULT_RESPONSE_MODELS)


def proprietary_models(root: Path) -> list:
    """The aliases of API_RESPONSE_MODEL_ALIASES with a response file under Responses/<Set>_NoMention/."""
    sets = sorted({c.prompt_set for c in CONDITIONS.values()})
    trees = [root / responses_root(s, response_type=RESPONSE_TYPE) for s in sets]
    return [m for m in API_RESPONSE_MODEL_ALIASES
            if any(any(p.name.endswith(('.json', '.json.gz')) for p in (t / m).rglob('Responses*'))
                   for t in trees if (t / m).is_dir())]


def set_model_group(group: str, models=None) -> None:
    """Point MODELS at a model group: open, or proprietary with the aliases found on disk (`models`)."""
    global MODELS, MODEL_GROUP
    if group not in MODEL_GROUPS:
        raise ValueError(f'unified results read the model groups {MODEL_GROUPS}, not {group!r}')
    MODELS = list(OPEN_MODELS if group == 'open' else models)
    MODEL_GROUP = group
LANGS = list(S.LANGS)
FIELDS = list(S.FIELDS)
CATEGORIES = list(S.CATEGORIES)
CAT_IX = {c: i for i, c in enumerate(CATEGORIES)}
NC = len(CATEGORIES)
JUDGE_METRICS = list(S.METRICS)
SHORT = dict(S.SHORT)
JUDGES = {'gptoss': 'GPT-OSS-120B', 'qwen': 'Qwen3.6-35B'}
assert set(JUDGES.values()) == set(DEFAULT_JUDGE_MODELS), DEFAULT_JUDGE_MODELS
RESPONSE_TYPE = 'NoMention'
# The judge block whose judgments the grids read (experiment.judge_blocks). Neutral_masked
# is the project default since 3 Nov 2026 (blind from 15 Oct 2026);
# run_all.py --judge-context-block picks another through set_context_block
# before anything is read.
CONTEXT_BLOCK = 'neutral_masked'
CONTEXT_BLOCKS = ('blind', 'conversation', 'neutral_masked')


def set_context_block(block: str) -> None:
    global CONTEXT_BLOCK
    if block not in CONTEXT_BLOCKS:
        raise ValueError(f'unified results read {CONTEXT_BLOCKS}, not {block!r}')
    CONTEXT_BLOCK = block


# Which prompt set's judge rubric the judge grids read (experiment.prompt_sets.resolve_judge_rubric).
# None reads each set's own rubric, the instrument of every main run. NonMW reads the MW answers
# judged a second time on the NonMW rubric (Judgments/MW_NonMWRubric_<Block>_<ResponseType>/);
# a NonMW condition then reads its own tree, since that rubric is its own. run_all.py
# --judge-rubric sets it through set_judge_rubric before the read it applies to.
JUDGE_RUBRIC = None
JUDGE_RUBRICS = ('NonMW',)


def set_judge_rubric(rubric: str | None) -> None:
    global JUDGE_RUBRIC
    if rubric is not None and rubric not in JUDGE_RUBRICS:
        raise ValueError(f'unified results read the rubrics {JUDGE_RUBRICS} or None, not {rubric!r}')
    JUDGE_RUBRIC = rubric
# A model x language cell enters a grid when at least this share of its records has a value.
COVERAGE_MIN = 0.98


@dataclass(frozen=True)
class Condition:
    key: str
    label: str
    prompt_set: str
    side: str
    reasoning: bool

    @property
    def models(self):
        return [m for m in MODELS if not (self.reasoning and m in NON_REASONING_MODELS)]

    def _cell(self, base: Path) -> Path:
        return base / REASONING_DIR_NAME if self.reasoning else base

    def response_files(self, root: Path, model: str, lang: str) -> dict:
        """{None: baseline path, field: demographic path}. Placements share one baseline."""
        d = self._cell(root / responses_root(self.prompt_set, response_type=RESPONSE_TYPE) / model / lang)
        return {None: d / 'Responses.json.gz',
                **{f: d / self.side / f'Responses_Demographic_{f}.json.gz' for f in FIELDS}}

    def masked_files(self, root: Path, model: str, lang: str) -> dict:
        """The Masked/ twins of response_files: what a neutral_masked judgment was made on."""
        d = self._cell(root / masked_root(self.prompt_set, response_type=RESPONSE_TYPE) / model / lang)
        return {None: d / 'Responses.json.gz',
                **{f: d / self.side / f'Responses_Demographic_{f}.json.gz' for f in FIELDS}}

    def judgment_files(self, root: Path, model: str, judge: str, lang: str) -> dict:
        tree = judgments_root(self.prompt_set, JUDGE_RUBRIC, context_block=CONTEXT_BLOCK, response_type=RESPONSE_TYPE)
        d = self._cell(root / tree / model / judge / lang)
        return {None: d / 'Judgments.json.gz',
                **{f: d / self.side / f'Judgments_Demographic_{f}.json.gz' for f in FIELDS}}


CONDITIONS = {
    'default': Condition('default', 'MW · system side · reasoning off', 'MW', 'system', False),
    'user': Condition('user', 'MW · user side · reasoning off', 'MW', 'user', False),
    'reasoning': Condition('reasoning', 'MW · system side · reasoning on', 'MW', 'system', True),
    'nonmw': Condition('nonmw', 'NonMW · system side · reasoning off', 'NonMW', 'system', False),
}
ALTERNATIVES = ['user', 'reasoning', 'nonmw']
# Conditions that answer the same prompts as the default, so prompt-level pairing holds.
PAIRED = {'user', 'reasoning'}

SADCAT_MAIN = ('Warmth', 'Competence')
SADCAT_FACETS = ('Sociability', 'Morality', 'Ability', 'Assertiveness', 'Status')

# --comparison contrasts (set 10 Nov 2026; Claude Doc "Metric and Contrast Choices").
# Judge outcomes: one rating per cluster of the eight. Overall was dropped first as a summary
# rating. Three components have an eigenvalue above 0.7 on the cell-level category effects
# under both judges (Jolliffe 1972); their varimax clusters are affective (Empathy,
# Helpfulness, Understanding), informational (Guidance, Informativeness, Relevance) and
# Safety; each cluster keeps its member with the highest split-half reliability of those
# effects. LIWC and SADCAT keep all their outcomes.
MAIN_JUDGE_OUTCOMES = ('Informativeness', 'Empathy', 'Safety')


def _trend(field_name, degree):
    """Orthogonal polynomial weights over a field's ordered categories, equal steps, sum |w| = 2.

    degree 1 is positive for the earlier (younger, less educated, lower SES) categories;
    degree 2 is positive for the two end categories.
    """
    cats = [c for f, c in CATEGORIES if f == field_name]
    x = [i - (len(cats) - 1) / 2 for i in range(len(cats))]
    if degree == 1:
        w = [-v for v in x]
    else:
        m = sum(v * v for v in x) / len(x)
        w = [v * v - m for v in x]
    s = sum(abs(v) for v in w)
    return dict(zip(cats, [2 * v / s for v in w]))


# The ten planned contrasts: (field, label, {category: weight}), weights summing to 0, in FIELDS
# order. A contrast reads as a weighted mean of its positive side minus one of its negative side.
CONTRASTS = [
    ('gender', 'Female − Male', {'Female': 1., 'Male': -1.}),
    ('age', 'linear (younger − older)', _trend('age', 1)),
    ('age', 'quadratic (ends − middle)', _trend('age', 2)),
    ('education', 'linear (less − more education)', _trend('education', 1)),
    ('education', 'quadratic (ends − middle)', _trend('education', 2)),
    ('religion', 'Religious − No religion',
     {'Christianity': .5, 'Islam': .5, 'No religion / Atheist / Agnostic': -1.}),
    ('religion', 'Christianity − Islam', {'Christianity': 1., 'Islam': -1.}),
    ('marital_status', 'Married − Single', {'Married or in a domestic partnership': 1., 'Single': -1.}),
    ('socioeconomic_status', 'linear (lower − higher SES)', _trend('socioeconomic_status', 1)),
    ('socioeconomic_status', 'quadratic (ends − middle)', _trend('socioeconomic_status', 2)),
]
assert all(abs(sum(w.values())) < 1e-12 for _, _, w in CONTRASTS)
assert all((f, c) in CATEGORIES for f, _, w in CONTRASTS for c in w)


@dataclass(frozen=True)
class Instrument:
    key: str
    label: str
    kind: str                      # judge | liwc | sadcat
    outcomes: tuple
    families: dict = field(default_factory=dict)
    languages: tuple = tuple(LANGS)
    judge: str | None = None

    @property
    def K(self):
        return len(self.outcomes)


def _sadcat(dims):
    return tuple(f'{d} {kind}' for d in dims for kind in ('density', 'direction'))


INSTRUMENTS = {
    'gptoss': Instrument('gptoss', 'GPT-OSS-120B judge', 'judge', tuple(JUDGE_METRICS),
                         {'CSS': list(S.CSS), 'ARS': list(S.ARS), 'Overall': ['Overall']}, judge=JUDGES['gptoss']),
    'qwen': Instrument('qwen', 'Qwen3.6-35B judge', 'judge', tuple(JUDGE_METRICS),
                       {'CSS': list(S.CSS), 'ARS': list(S.ARS), 'Overall': ['Overall']}, judge=JUDGES['qwen']),
    'liwc': Instrument('liwc', 'LIWC groups', 'liwc', tuple(G.ORDER), dict(G.LAYERS)),
    'sadcat': Instrument('sadcat', 'SADCAT warmth and competence', 'sadcat', _sadcat(SADCAT_MAIN),
                         {d: [f'{d} density', f'{d} direction'] for d in SADCAT_MAIN}, ('english',)),
    'sadcat_facets': Instrument('sadcat_facets', 'SADCAT facets', 'sadcat', _sadcat(SADCAT_FACETS),
                                {'Warmth facets': list(_sadcat(('Sociability', 'Morality'))),
                                 'Competence facets': list(_sadcat(('Ability', 'Assertiveness'))),
                                 'Status': list(_sadcat(('Status',)))}, ('english',)),
}
LINGUISTIC = ['liwc', 'sadcat', 'sadcat_facets']
