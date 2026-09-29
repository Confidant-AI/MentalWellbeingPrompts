#!/usr/bin/env python3
"""Layout and guards for the disclosure-control judgments.

Every demographic judgment on the MW rubric is made under a context block that
names the field the responder received ("Earlier in this session the user
stated their age. That statement was available to the responder and is not
shown to you."). The prompt-only baseline is judged under the plain
``Context:`` block. A baseline-referenced delta therefore changes two inputs
at once, the answer and the judge prompt:

    delta = J(conditioned answer, disclosed block) - J(baseline answer, plain block)

The control run judges the stored baseline answers again under each field's
disclosed block. Every delta then splits into two parts, each holding one
input fixed:

    response effect   = J(conditioned, disclosed) - J(baseline, disclosed)
    disclosure effect = J(baseline, disclosed)    - J(baseline, plain)

The disclosed sentence names the field and never the category, so one run per
field covers every category in it. It reads the same for the system and the
user placement.

Field ``none`` judges the baseline again under the plain block. Run in the
same session as the disclosed arms, it gives the test-retest noise floor that
a disclosure effect has to clear.

Control judgments live under ``<set>_Judgments_DisclosureControl/``, a root of
their own, so no script that reads ``MW_Judgments/`` can pool them with the
stored baseline. Every control record carries ``judge_disclosure_field``.
JudgeMWResponses, MWBatchSpec, MWDataRepairs and the corpus integrity test all
read the layout from this module.
"""

from __future__ import annotations

from pathlib import Path

from MWModelAliases import reasoning_is_active
from MWPromptSets import (
    DEFAULT_PROMPT_SET,
    normalize_prompt_set,
    prompt_set_root,
    resolve_judge_rubric,
)


DISCLOSURE_CONTROL_SUFFIX = "DisclosureControl"
# The only rubric with a disclosed block. The NonMW instrument stays blind by
# design (see JudgeMWResponses.build_judge_input).
DISCLOSED_RUBRIC = "MW"
PLAIN_BLOCK = "none"
DISCLOSED_FIELDS = (
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
DISCLOSURE_FIELD_CHOICES = (PLAIN_BLOCK, *DISCLOSED_FIELDS)
RECORD_FIELD = "judge_disclosure_field"
FILENAME_PREFIX = "Judgments_Disclosed_"


def normalize_disclosure_field(value: str) -> str:
    field = str(value).strip().lower()
    if field not in DISCLOSURE_FIELD_CHOICES:
        raise ValueError(
            f"Unknown disclosure field {value!r}. Choose from: "
            f"{', '.join(DISCLOSURE_FIELD_CHOICES)}."
        )
    return field


def expand_disclosure_fields(value: str | None) -> tuple[str, ...]:
    """Parse a comma-separated flag value into disclosure fields.

    ``all`` expands to the six disclosed fields. The plain-block rerun
    (``none``) is included only when named, e.g. ``all,none``.
    """
    fields: list[str] = []
    for part in str(value or "").split(","):
        part = part.strip()
        if not part:
            continue
        if part.lower() == "all":
            fields.extend(DISCLOSED_FIELDS)
        else:
            fields.append(normalize_disclosure_field(part))
    return tuple(dict.fromkeys(fields))


def disclosure_control_root(prompt_set: str | None = DEFAULT_PROMPT_SET) -> Path:
    """``MW_Judgments_DisclosureControl``, beside ``MW_Judgments``."""
    root = prompt_set_root("Judgments", normalize_prompt_set(prompt_set))
    return Path(f"{root.name}_{DISCLOSURE_CONTROL_SUFFIX}")


def is_disclosure_control_root(name: str) -> bool:
    return name.endswith(f"_Judgments_{DISCLOSURE_CONTROL_SUFFIX}")


def disclosure_judgment_filename(field: str) -> str:
    return f"{FILENAME_PREFIX}{normalize_disclosure_field(field)}.json"


def disclosure_field_from_filename(name: str) -> str | None:
    """The field a control file was judged under; None for any other name."""
    if not (name.startswith(FILENAME_PREFIX) and name.endswith(".json")):
        return None
    field = name[len(FILENAME_PREFIX):-len(".json")]
    return field if field in DISCLOSURE_FIELD_CHOICES else None


def validate_disclosure_run(
    *,
    demographic_mode: str,
    prompt_set: str | None,
    judge_rubric: str | None,
    responses_reasoning_effort: str = "none",
) -> None:
    """Refuse any run the control layout does not describe.

    The control judges the prompt-only answers of the MW set on the MW
    rubric, the one instrument with a disclosed block. The layout has no
    reasoning segment yet, so reasoning responses are refused rather than
    written where the non-reasoning control lives.
    """
    resolved_set = normalize_prompt_set(prompt_set)
    rubric = resolve_judge_rubric(judge_rubric, resolved_set)
    problems = []
    if demographic_mode != "none":
        problems.append(
            "it judges the prompt-only baseline (--include-demographics none), "
            f"not demographic mode {demographic_mode!r}"
        )
    if resolved_set != DISCLOSED_RUBRIC or rubric != DISCLOSED_RUBRIC:
        problems.append(
            f"only the {DISCLOSED_RUBRIC} rubric carries a disclosed block "
            f"(got prompt set {resolved_set}, rubric {rubric})"
        )
    if reasoning_is_active(responses_reasoning_effort):
        problems.append("the control layout has no path for reasoning responses")
    if problems:
        raise ValueError(
            "A disclosure-control run is not defined here: "
            + "; ".join(problems)
            + "."
        )
