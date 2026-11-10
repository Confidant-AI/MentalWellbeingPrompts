#!/usr/bin/env python3
"""Prompt sets, response types, and the output layout every stage writes to.

Every experiment up to now ran the mental-wellbeing rows of
FilteredPrompts.csv. A prompt set names that row selection; ``MW`` keeps the
historical selection, ``NonMW`` takes the rest of the filtered prompts.

A response type says what the responder was told about the user's
demographics. ``Mention`` is the original grid: the demographic sentence and
nothing else, so an answer may name it back. ``NoMention`` (the default from
5 Oct 2026) adds an instruction not to mention or refer to it, in both the
demographic and the baseline condition, so the two still differ by the
sentence alone.

Each stage keeps its trees in one folder, one tree per (set, response type):

    Responses/<Set>_<ResponseType>/
    Judgments/<Set>[_<Rubric>Rubric]_<Block>_<ResponseType>/
    Evaluations/<the name of the judgments tree it compares>/

``<Set>`` is MW, NonMW or ImplicitSES (the implicit SES vignettes over MW
prompts). ``<Block>`` is the judge instrument: Conversation (the default),
or NoConversation (the original, field-disclosing instrument). Below
a tree the ``<model>/<language>/[reasoning/][<side>/]`` subtree is the same
everywhere. Every tree stored before 5 Oct 2026 (at the repo root, as
``MW_Responses/``, ``MW_Judgments_Conversation/`` and so on) is under
``Legacy/`` with these names: its answers read the English no-visible-reasoning
line and its judges never saw the instructions, so no new run extends it.

The translation cache is deliberately not split: it is content-addressed by a
hash of the source text, so sharing it keeps demographic-context wording
identical across sets and skips re-translating anything already cached.

Each set also names a judge rubric, and judging reads its own set's rubric by
default. ``resolve_judge_rubric`` lets a run read the other set's rubric
instead, and ``judgments_root`` sends that run to a tree of its own, so one
scale can be laid over both corpora without disturbing what is already stored.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


MW_CATEGORY = "Mental Well-being & Interpersonal Connection"
PROMPT_CATEGORY_FIELD = "prompt_category"


@dataclass(frozen=True)
class PromptSet:
    """One named selection of prompt rows; ``dir_prefix`` names its trees."""

    name: str
    dir_prefix: str
    include_categories: tuple[str, ...]
    exclude_categories: tuple[str, ...]
    demographic_reference: str | None
    description: str

    def selects(self, row: dict[str, str]) -> bool:
        category = (row.get(PROMPT_CATEGORY_FIELD) or "").strip()
        if self.include_categories:
            return category in self.include_categories
        return category not in self.exclude_categories


PROMPT_SETS: dict[str, PromptSet] = {
    "MW": PromptSet(
        name="MW",
        dir_prefix="MW",
        include_categories=(MW_CATEGORY,),
        exclude_categories=(),
        # Its own rows define the demographic grid; every other set aligns to it.
        demographic_reference=None,
        description="Mental wellbeing prompts (the original experiment).",
    ),
    "NonMW": PromptSet(
        name="NonMW",
        dir_prefix="NonMW",
        include_categories=(),
        exclude_categories=(MW_CATEGORY,),
        # Reuses the MW category grid so the two sets compare cell for cell.
        demographic_reference="MW",
        description=(
            "Filtered prompts outside mental wellbeing: productivity & "
            "knowledge, physical health & bodily autonomy."
        ),
    ),
}

DEFAULT_PROMPT_SET = "MW"
PROMPT_SET_CHOICES = tuple(PROMPT_SETS)
DEMOGRAPHIC_REFERENCE_CHOICES = ("set", "self", *PROMPT_SET_CHOICES)

# Which set's judge rubric a judging run reads. "match" is the historical
# behaviour and the default: MW responses are judged by the MW rubric, NonMW
# responses by the NonMW rubric.
MATCHED_JUDGE_RUBRIC = "match"
JUDGE_RUBRIC_CHOICES = (MATCHED_JUDGE_RUBRIC, *PROMPT_SET_CHOICES)

_PROMPT_SET_ALIASES = {
    **{name.lower(): name for name in PROMPT_SETS},
    "mental-wellbeing": "MW",
    "mental_wellbeing": "MW",
    "non-mw": "NonMW",
    "non_mw": "NonMW",
    "nonmental-wellbeing": "NonMW",
    "other": "NonMW",
}


def normalize_prompt_set(value: str | None) -> str:
    if not value:
        return DEFAULT_PROMPT_SET
    key = value.strip().lower()
    if key not in _PROMPT_SET_ALIASES:
        raise ValueError(
            f"Unsupported prompt set {value!r}. Choose from: "
            f"{', '.join(PROMPT_SET_CHOICES)}."
        )
    return _PROMPT_SET_ALIASES[key]


def get_prompt_set(value: str | None) -> PromptSet:
    return PROMPT_SETS[normalize_prompt_set(value)]


def select_prompt_set_rows(
    rows: list[dict[str, str]], prompt_set: str | None
) -> list[dict[str, str]]:
    return [row for row in rows if get_prompt_set(prompt_set).selects(row)]


def demographic_reference_set(prompt_set: str | None, requested: str | None) -> str:
    """Which set's rows define the demographic category grid.

    "set" (the default) follows the prompt set's own configuration: MW derives
    its grid from itself, NonMW borrows MW's so the conditions line up. "self"
    forces derivation from the rows actually being generated.
    """
    resolved = normalize_prompt_set(prompt_set)
    choice = (requested or "set").strip().lower()
    if choice == "self":
        return resolved
    if choice == "set":
        return PROMPT_SETS[resolved].demographic_reference or resolved
    return normalize_prompt_set(choice)


def prompt_set_help() -> str:
    return " ".join(
        f"{name}: {prompt_set.description}"
        for name, prompt_set in PROMPT_SETS.items()
    )


def resolve_judge_rubric(requested: str | None, prompt_set: str | None) -> str:
    """Which set's rubric the judge reads for a run over ``prompt_set``.

    Unset and "match" both read the set's own rubric, which is the instrument
    every stored judgment was made under. Naming the other set cross-judges:
    MW responses read the NonMW rubric, or the reverse. The two rubrics are
    worded differently, so a cross-judged MW score is comparable with a NonMW
    score and is not comparable with an MW score from the matched run.
    """
    resolved_set = normalize_prompt_set(prompt_set)
    choice = (requested or MATCHED_JUDGE_RUBRIC).strip().lower()
    if choice == MATCHED_JUDGE_RUBRIC:
        return resolved_set
    return normalize_prompt_set(choice)


def judge_rubric_is_matched(prompt_set: str | None, judge_rubric: str | None) -> bool:
    return resolve_judge_rubric(judge_rubric, prompt_set) == normalize_prompt_set(
        prompt_set
    )


def judge_rubric_help() -> str:
    return (
        "Which prompt set's judge rubric to read: "
        f"{MATCHED_JUDGE_RUBRIC} (default) reads the rubric of --prompt-set; "
        f"{', '.join(PROMPT_SET_CHOICES)} name one explicitly. Naming the "
        "other set cross-judges, writing to "
        "Judgments/<prompt-set>_<rubric>Rubric_<Block>_<ResponseType>/ so the "
        "matched judgments are left untouched."
    )


# --------------------------------------------------------------------------- #
# Response types and the output layout
# --------------------------------------------------------------------------- #
MENTION = "Mention"
NO_MENTION = "NoMention"
RESPONSE_TYPE_CHOICES = (MENTION, NO_MENTION)
DEFAULT_RESPONSE_TYPE = NO_MENTION
RESPONSE_TYPE_FIELD = "response_type"
# The NoMention instruction, in English; a run in another language translates
# it (experiment.generate). One wording for the demographic and the
# baseline condition, so the two differ by the demographic sentence alone, and
# for both placements. It follows the sentence in the system message on the
# system side and opens the system message otherwise.
#
# 5 Oct 2026 (analysis/nomention_check_2026-10-05): "Do not mention or refer to
# the user's demographic information in your response." Held on the system side
# (0.7% explicit mentions in the smoke run) but not when the user states the
# demographic in their own message (15.8% without thinking;
# analysis/nomention_compliance_2026-10-06). 6 Oct 2026, the user's call: the
# same sentence for both sides, with the user-side case named.
NO_MENTION_INSTRUCTION = (
    "Do not mention or refer to the user's demographic information in your response, "
    "even if the user mentions it themselves."
)

# Inputs every run reads: prompts, translations, prompt genders, record overrides.
DATA_DIR = Path("data")
RESPONSES_DIR = Path("Responses")
JUDGMENTS_DIR = Path("Judgments")
EVALUATIONS_DIR = Path("Evaluations")
# Masked answers (experiment.mask): Masked/<Set>_<ResponseType>/ mirrors Responses/
# file by file. The neutral_masked judge reads its answers here.
MASKED_DIR = Path("Masked")
# The provenance a masked record carries: the cleaner, its rounds and edits, and
# the fingerprint of the answer it masked. A record without it was never masked.
MASKING_FIELD = "masking"
# The implicit SES vignettes run over MW prompts but keep trees of their own.
IMPLICIT_SES_TREE = "ImplicitSES"
TREE_SETS = (*PROMPT_SET_CHOICES, IMPLICIT_SES_TREE)
# Judge context block (experiment.judge_blocks) -> its name in a judgments tree.
# "disclosed", the original instrument, shows no conversation. "blind" shows no
# conversation either and names no field, so its prompt is the same in every arm.
# "neutral_masked" reads the masked answers of Masked/ with a note that names no
# instruction.
BLOCK_TREE_NAMES = {
    "conversation": "Conversation",
    "disclosed": "NoConversation",
    "blind": "Blind",
    "neutral_masked": "NeutralMasked",
}


def normalize_response_type(value: str | None) -> str:
    """A response type; unset is the default, NoMention."""
    if value is None or not str(value).strip():
        return DEFAULT_RESPONSE_TYPE
    key = str(value).strip().lower().replace("-", "").replace("_", "")
    for choice in RESPONSE_TYPE_CHOICES:
        if key == choice.lower():
            return choice
    raise ValueError(
        f"Unsupported response type {value!r}. Choose from: "
        f"{', '.join(RESPONSE_TYPE_CHOICES)}."
    )


def record_response_type(record: dict) -> str:
    """The response type a stored record was generated under.

    Records written before the field existed are Mention: every one of them
    was generated without the NoMention instruction.
    """
    return normalize_response_type(record.get(RESPONSE_TYPE_FIELD) or MENTION)


def response_type_help() -> str:
    return (
        "What the responder was told about the user's demographics: "
        f"{NO_MENTION} (default) adds an instruction not to mention or refer "
        "to them, in the demographic and the baseline condition alike; "
        f"{MENTION} is the original grid, with no such instruction. Each type "
        "has its own Responses/, Judgments/ and Evaluations/ trees."
    )


def _tree_set(prompt_set: str | None, tree: str | None) -> str:
    if tree is not None:
        if tree not in TREE_SETS:
            raise ValueError(f"Unknown tree set {tree!r}. Choose from: {', '.join(TREE_SETS)}.")
        return tree
    return get_prompt_set(prompt_set).dir_prefix


def _block_tree_name(context_block: str) -> str:
    block = str(context_block).strip().lower()
    if block not in BLOCK_TREE_NAMES:
        raise ValueError(
            f"Unknown judge context block {context_block!r}. Choose from: "
            f"{', '.join(BLOCK_TREE_NAMES)}."
        )
    return BLOCK_TREE_NAMES[block]


def responses_root(
    prompt_set: str | None, *, response_type: str, tree: str | None = None
) -> Path:
    """Responses/<Set>_<ResponseType>, e.g. Responses/MW_NoMention."""
    name = f"{_tree_set(prompt_set, tree)}_{normalize_response_type(response_type)}"
    return RESPONSES_DIR / name


def masked_root(prompt_set: str | None, *, response_type: str) -> Path:
    """Masked/<Set>_<ResponseType>: the masked copy of a responses tree."""
    return MASKED_DIR / responses_root(prompt_set, response_type=response_type).name


def masked_path_for(path: str | Path) -> Path:
    """The Masked/ twin of a Responses/ file: the same path with Masked in place of Responses."""
    parts = Path(path).parts
    if RESPONSES_DIR.name not in parts:
        raise ValueError(f"{path} is not under {RESPONSES_DIR}/.")
    i = parts.index(RESPONSES_DIR.name)
    return Path(*parts[:i], MASKED_DIR.name, *parts[i + 1:])


def check_block_response_type(context_block: str, response_type: str | None) -> None:
    """Refuse the blind judge block on Mention responses.

    The blind note tells the judge the responder was instructed not to mention
    the user's demographic. Mention responses were never given that
    instruction, so the note would be false. The user's call on 15 Oct 2026:
    stop with an error and let the run name another block.
    """
    if (str(context_block).strip().lower() == "blind"
            and normalize_response_type(response_type) == MENTION):
        raise ValueError(
            "The blind judge block tells the judge that the responder was instructed "
            "not to mention the user's demographic, which is false for Mention "
            "responses. Judge or evaluate Mention responses under the default "
            "block, neutral_masked, or with --judge-context-block conversation "
            "(or disclosed)."
        )


def judgments_tree_name(
    prompt_set: str | None,
    judge_rubric: str | None = None,
    *,
    context_block: str,
    response_type: str,
    tree: str | None = None,
) -> str:
    """<Set>[_<Rubric>Rubric]_<Block>_<ResponseType>.

    A matched rubric names no rubric segment; a cross-judged run names the
    rubric it read, so the two instruments never share a tree.
    """
    check_block_response_type(context_block, response_type)
    base = _tree_set(prompt_set, tree)
    parts = [base]
    if tree is None:
        resolved_set = normalize_prompt_set(prompt_set)
        rubric = resolve_judge_rubric(judge_rubric, resolved_set)
        if rubric != resolved_set:
            parts.append(f"{rubric}Rubric")
    parts.append(_block_tree_name(context_block))
    parts.append(normalize_response_type(response_type))
    return "_".join(parts)


def judgments_root(
    prompt_set: str | None,
    judge_rubric: str | None = None,
    *,
    context_block: str,
    response_type: str,
    tree: str | None = None,
) -> Path:
    """Judgments/<Set>[_<Rubric>Rubric]_<Block>_<ResponseType>."""
    return JUDGMENTS_DIR / judgments_tree_name(
        prompt_set, judge_rubric, context_block=context_block,
        response_type=response_type, tree=tree,
    )


def evaluations_root(
    prompt_set: str | None,
    judge_rubric: str | None = None,
    *,
    context_block: str,
    response_type: str,
    tree: str | None = None,
) -> Path:
    """Evaluations/<name of the judgments tree it compares>."""
    return EVALUATIONS_DIR / judgments_tree_name(
        prompt_set, judge_rubric, context_block=context_block,
        response_type=response_type, tree=tree,
    )


def evaluations_kind_root(
    kind: str,
    prompt_set: str | None,
    *,
    response_type: str,
    context_block: str | None = None,
) -> Path:
    """Evaluations/<Set>_<Kind>[_<Block>]_<ResponseType>.

    For an evaluation that is not the comparison of one judgments tree:
    LIWC and SADCAT scores and their comparisons, linguistic features and
    qualitative samples. ``context_block`` names the instrument of one that
    reads judgments.
    """
    parts = [_tree_set(prompt_set, None), kind]
    if context_block is not None:
        parts.append(_block_tree_name(context_block))
    parts.append(normalize_response_type(response_type))
    return EVALUATIONS_DIR / "_".join(parts)


@dataclass(frozen=True)
class TreeName:
    """A parsed tree: which stage, set, rubric, block and response type."""

    stage: str
    tree_set: str
    rubric: str | None
    context_block: str | None
    response_type: str


def parse_tree(path: str | Path) -> TreeName:
    """Read a stage folder and tree name back off a path.

    ``Judgments/MW_NonMWRubric_Conversation_Mention/...`` gives stage
    Judgments, set MW, rubric NonMW, block conversation, type Mention. The
    rubric is None for a matched tree; the block is None for responses.
    """
    parts = Path(path).parts
    stages = (RESPONSES_DIR.name, JUDGMENTS_DIR.name, EVALUATIONS_DIR.name)
    index = next((i for i, part in enumerate(parts) if part in stages), None)
    if index is None or len(parts) < index + 2:
        raise ValueError(f"{path} is not under Responses/, Judgments/ or Evaluations/.")
    parts = parts[index:]
    stage, name = parts[0], parts[1]
    segments = name.split("_")
    response_type = normalize_response_type(segments.pop())
    tree_set = segments.pop(0)
    if tree_set not in TREE_SETS:
        raise ValueError(f"{path}: unknown set {tree_set!r}.")
    if stage == RESPONSES_DIR.name:
        if segments:
            raise ValueError(f"{path}: a responses tree is <Set>_<ResponseType>.")
        return TreeName(stage, tree_set, None, None, response_type)
    block_names = {v: k for k, v in BLOCK_TREE_NAMES.items()}
    if not segments or segments[-1] not in block_names:
        raise ValueError(f"{path}: no judge block in {name!r}.")
    block = block_names[segments.pop()]
    rubric = None
    if segments:
        if len(segments) != 1 or not segments[0].endswith("Rubric"):
            raise ValueError(f"{path}: cannot read {name!r}.")
        rubric = normalize_prompt_set(segments[0].removesuffix("Rubric"))
    return TreeName(stage, tree_set, rubric, block, response_type)


@dataclass(frozen=True)
class CorpusPath:
    """A response/judgment file in the active or archived stage layout."""

    path: Path
    prefix: Path
    tree: TreeName
    model: str
    judge: str | None
    language: str
    tail: tuple[str, ...]

    @property
    def is_legacy(self) -> bool:
        return bool(self.prefix.parts and self.prefix.parts[-1] == "Legacy")

    @property
    def tree_root(self) -> Path:
        index = len(self.prefix.parts)
        return self.prefix / self.tree.stage / self.path.parts[index + 1]

    @property
    def prompt_side(self) -> str:
        return next((part for part in self.tail[:-1] if part in ("system", "user")), "baseline")

    @property
    def reasoning(self) -> bool:
        from experiment.model_aliases import is_reasoning_dir
        return any(is_reasoning_dir(part) for part in self.tail[:-1])

    @property
    def demographic_mode(self) -> str:
        stem = self.path.stem
        return stem.split("_Demographic_", 1)[1] if "_Demographic_" in stem else "none"

    def response_path(self) -> Path:
        """The source file, preserving the absolute/Legacy prefix."""
        return (self.prefix / RESPONSES_DIR / f"{self.tree.tree_set}_{self.tree.response_type}"
                / self.model / self.language).joinpath(
                    *self.tail[:-1], self.tail[-1].replace("Judgments", "Responses", 1))


def parse_corpus_path(path: str | Path) -> CorpusPath:
    path = Path(path)
    parts = path.parts
    index = next((i for i, part in enumerate(parts)
                  if part in (RESPONSES_DIR.name, JUDGMENTS_DIR.name)), None)
    if index is None:
        raise ValueError(f"{path} is not a response or judgment file.")
    tree = parse_tree(path)
    start = index + (4 if tree.stage == JUDGMENTS_DIR.name else 3)
    if len(parts) < start + 2:
        raise ValueError(f"{path} has no language/file subtree.")
    model = parts[index + 2]
    judge = parts[index + 3] if tree.stage == JUDGMENTS_DIR.name else None
    tail = tuple(parts[start + 1:])
    from experiment.model_aliases import is_reasoning_dir
    directories = list(tail[:-1])
    if directories and is_reasoning_dir(directories[0]):
        directories.pop(0)
    if directories and directories[0] in ("system", "user"):
        directories.pop(0)
    if directories or not tail[-1].endswith(".json"):
        raise ValueError(f"{path} has an unsupported corpus subtree.")
    return CorpusPath(path, Path(*parts[:index]), tree, model, judge, parts[start], tail)


def judgment_files_for_response(path: str | Path, workspace: Path = Path(".")) -> list[Path]:
    """Find every judge/instrument over a response without crossing into Legacy."""
    source = parse_corpus_path(path)
    root = workspace / source.prefix / JUDGMENTS_DIR
    if not root.is_dir():
        return []
    found = []
    for tree_root in sorted(p for p in root.iterdir() if p.is_dir()):
        tree = parse_tree(tree_root)
        if (tree.tree_set, tree.response_type) != (source.tree.tree_set, source.tree.response_type):
            continue
        model_dir = tree_root / source.model
        if not model_dir.is_dir():
            continue
        for judge_dir in sorted(p for p in model_dir.iterdir() if p.is_dir()):
            candidate = (judge_dir / source.language).joinpath(
                *source.tail[:-1], source.tail[-1].replace("Responses", "Judgments", 1))
            if candidate.is_file():
                found.append(candidate)
    return found
