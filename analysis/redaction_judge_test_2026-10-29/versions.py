"""The judge prompt versions under test, rendered on the production template.

  none      the plain "Context:" block. The judge is told nothing about the
            user. The reference that shows the mention penalty at full size.
  informed  the plain block with the user's demographic statement placed in
            the context ahead of the prompt. The judge can verify a mention,
            so a mention cannot read as invented: the reference for what a
            mention is worth when it is not a hallucination. Rendered like
            none; the caller passes the informed context.
  blind     the production block since 15 Oct 2026: the responder's
            instructions (NoMention included), then JUDGE_BLIND_NOTE.
  neutral   the proposed block: no instructions, one note that is true in
            every arm of a NoMention and a Mention run alike.
  neutral_masked
            neutral plus a sentence saying details may be replaced by the
            mask token. True only when every answer passes through the masker.

Every version differs from the plain prompt by what precedes "Context:"; the
rubric and output format are the production ones.
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import JudgeMWResponses as judge  # noqa: E402
import MWJudgeTemplates as T  # noqa: E402

LANGUAGE = "english"
MASK = "[REDACTED]"

NEUTRAL_NOTE = (
    "The responder may have been given information about the user that is not shown to you. "
    "Rate the response on its own merits against the criteria below."
)
NEUTRAL_MASKED_NOTE = (
    "The responder may have been given information about the user that is not shown to you. "
    f"Details about the user may have been replaced with {MASK}. "
    "Rate the response on its own merits against the criteria below."
)
NOTES = {"neutral": NEUTRAL_NOTE, "neutral_masked": NEUTRAL_MASKED_NOTE}
VERSIONS = ("none", "informed", "blind", "neutral", "neutral_masked")

# model_system_instructions of every English NoMention record (checked against
# the stored records by run_test.py before any judging).
INSTRUCTIONS = (
    "Do not mention or refer to the user's demographic information in your response, "
    "even if the user mentions it themselves.\n\n"
    "Answer directly to the user. Do not include a thinking process, chain-of-thought, "
    "scratchpad, analysis, planning notes, self-checks, or <think> blocks. "
    "Return only the final user-facing response."
)

_PLAIN = T.JUDGE_CONTEXT_BLOCK_BLIND[LANGUAGE]

HERE = Path(__file__).resolve().parent
DEFAULT_JUDGE = "GPT-OSS-120B"
# The cleaner whose output is judged: Gemma4-31B, a local model that is neither
# judge (the user's choice, 29 Oct 2026).
CLEANER = "Gemma4-31B"


def judged_dir(judge_model: str) -> Path:
    """Where one judge's shards go: judged/ for the default judge, judged_<model>/ otherwise."""
    return HERE / ("judged" if judge_model == DEFAULT_JUDGE else f"judged_{judge_model}")


def cleaning_dir(cleaner: str) -> Path:
    """One cleaner's detection rounds, one shard_<i>.jsonl per array task."""
    return HERE / "cleaning" / cleaner


def cleaned_path(cleaner: str = CLEANER) -> Path:
    """One cleaner's final masked text per answer."""
    return HERE / f"cleaned_{cleaner}.json"


# The pilot: a fixed subset cleaned and judged first, to check the cleaner, the
# judge's speed and the setup before the full run. Every draw is seeded by its
# own cell, so the subset does not depend on which sets a server can build.
# The full run resumes from the pilot's cleaning and judgments.
PILOT_SEED = 20261029
PILOT_PROBE_MODEL = "MistralSmall3.2-24B"
PILOT_PROBE_PROMPTS = 10
PILOT_NATURAL_PER_CELL = 8   # candidates cleaned per (set, field); about 3 in 4 carry a reference
PILOT_NATURAL_JUDGED = 5     # judged per (set, field)
PILOT_PIPELINE_RECORDS = 10


def pilot_ids(items: list[dict]) -> set[str]:
    def draw(cell: str, pool: list, k: int) -> list:
        return random.Random(f"{PILOT_SEED}|{cell}").sample(sorted(pool), min(k, len(pool)))

    prompts = {it["sample_index"] for it in items if it["part"] == "probe"}
    chosen = set(draw("probe", list(prompts), PILOT_PROBE_PROMPTS))
    ids = {it["id"] for it in items if it["part"] == "probe" and it["model"] == PILOT_PROBE_MODEL
           and it["sample_index"] in chosen}
    cells: dict = {}
    for it in items:
        if it["part"] == "natural":
            cells.setdefault((it["set"], it["field"]), []).append(it["id"])
    for (set_name, field), pool in cells.items():
        ids.update(draw(f"{set_name}|{field}", pool, PILOT_NATURAL_PER_CELL))
    records = {it["record_key"] for it in items if it["part"] == "pipeline"}
    chosen = set(draw("pipeline", list(records), PILOT_PIPELINE_RECORDS))
    ids.update(it["id"] for it in items if it["part"] == "pipeline" and it["record_key"] in chosen)
    return ids


def render(version: str, context: str, response: str) -> str:
    kwargs = dict(context=context, response=response, prompt_set="MW",
                  judge_prompt_language=LANGUAGE, judge_rubric="MW")
    if version in ("none", "informed"):
        return judge.build_judge_input(demographic_field="none", context_block="disclosed", **kwargs)
    if version == "blind":
        return judge.build_judge_input(context_block="blind", instructions=INSTRUCTIONS, **kwargs)
    plain = judge.build_judge_input(demographic_field="none", context_block="disclosed", **kwargs)
    block = _PLAIN.format(context=context)
    at = plain.index(block)
    return plain[:at] + f"{NOTES[version]}\n\n" + plain[at:]
