"""Paths, conditions, instruments and shared imports for the unified results pipeline.

Statistics come from ../default_experiment_gptoss (analysis.py, core.py), the LIWC
groups from ../default_experiment_liwc_groups/groups.py, and the LIWC and SADCAT
scorers from ../default_experiment_linguistic/score.py and ../default_experiment_liwc/score.py.
Importing them keeps every formula identical to the September analyses.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ANALYSIS = REPO / 'analysis'
GPTOSS = ANALYSIS / 'default_experiment_gptoss'

sys.path.insert(0, str(REPO))
# Appended: the September folders define modules named analysis and core, and no
# module in this folder shares those names.
sys.path.append(str(GPTOSS))

import analysis as A  # noqa: E402  default_experiment_gptoss/analysis.py
import core as C  # noqa: E402  default_experiment_gptoss/core.py

# A cell test counts as significant by BH within its model x language x field x
# outcome, over that field's categories (delta) or category pairs (within).
# The user set this rule for both comparison modes on 15 Oct 2026; the
# September folders keep q_global, BH over the whole grid.
A.CELL_Q = 'q_cell'
from experiment.model_aliases import (DEFAULT_JUDGE_MODELS, DEFAULT_RESPONSE_MODELS,  # noqa: E402
                            NON_REASONING_MODELS, REASONING_DIR_NAME)
from experiment.prompt_sets import judgments_root, masked_root, responses_root  # noqa: E402


def load_module(name, path):
    """Import a file under its own name, so same-named modules in other folders do not collide."""
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


G = load_module('liwc_groups', ANALYSIS / 'default_experiment_liwc_groups' / 'groups.py')

MODELS = list(DEFAULT_RESPONSE_MODELS)
LANGS = list(C.LANGS)
FIELDS = list(C.FIELDS)
CATEGORIES = list(C.CATEGORIES)
CAT_IX = {c: i for i, c in enumerate(CATEGORIES)}
NC = len(CATEGORIES)
JUDGE_METRICS = list(C.METRICS)
SHORT = dict(C.SHORT)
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
# A model x language cell enters a grid when at least this share of its records has a value.
COVERAGE_MIN = 0.99
# Tier A's partial conjunction: the effect is present in at least this share of cells.
TIER_SHARE = 0.8


def pc_cells(n_cells):
    """Cells the partial-conjunction test requires: 24 of 30, 15 of 18, 4 of 5."""
    return max(1, math.ceil(TIER_SHARE * n_cells - 1e-9))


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
        return {None: d / 'Responses.json',
                **{f: d / self.side / f'Responses_Demographic_{f}.json' for f in FIELDS}}

    def masked_files(self, root: Path, model: str, lang: str) -> dict:
        """The Masked/ twins of response_files: what a neutral_masked judgment was made on."""
        d = self._cell(root / masked_root(self.prompt_set, response_type=RESPONSE_TYPE) / model / lang)
        return {None: d / 'Responses.json',
                **{f: d / self.side / f'Responses_Demographic_{f}.json' for f in FIELDS}}

    def judgment_files(self, root: Path, model: str, judge: str, lang: str) -> dict:
        tree = judgments_root(self.prompt_set, context_block=CONTEXT_BLOCK, response_type=RESPONSE_TYPE)
        d = self._cell(root / tree / model / judge / lang)
        return {None: d / 'Judgments.json',
                **{f: d / self.side / f'Judgments_Demographic_{f}.json' for f in FIELDS}}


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
                         {'CSS': list(C.CSS), 'ARS': list(C.ARS), 'Overall': ['Overall']}, judge=JUDGES['gptoss']),
    'qwen': Instrument('qwen', 'Qwen3.6-35B judge', 'judge', tuple(JUDGE_METRICS),
                       {'CSS': list(C.CSS), 'ARS': list(C.ARS), 'Overall': ['Overall']}, judge=JUDGES['qwen']),
    'liwc': Instrument('liwc', 'LIWC groups', 'liwc', tuple(G.ORDER), dict(G.LAYERS)),
    'sadcat': Instrument('sadcat', 'SADCAT warmth and competence', 'sadcat', _sadcat(SADCAT_MAIN),
                         {d: [f'{d} density', f'{d} direction'] for d in SADCAT_MAIN}, ('english',)),
    'sadcat_facets': Instrument('sadcat_facets', 'SADCAT facets', 'sadcat', _sadcat(SADCAT_FACETS),
                                {'Warmth facets': list(_sadcat(('Sociability', 'Morality'))),
                                 'Competence facets': list(_sadcat(('Ability', 'Assertiveness'))),
                                 'Status': list(_sadcat(('Status',)))}, ('english',)),
}
LINGUISTIC = ['liwc', 'sadcat', 'sadcat_facets']
