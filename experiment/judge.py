#!/usr/bin/env python3
"""Judge generated MW or NonMW responses and checkpoint judgments to JSON.

``--response-type`` picks which responses are judged, NoMention (the default)
or Mention, and the judgments go to that type's trees (experiment.prompt_sets):
``Judgments/<set>[_<rubric>Rubric]_<Block>_<type>/``.

Each prompt set has its own rubric and reads it by default. ``--judge-rubric``
crosses the two: MW responses scored on the NonMW instrument, or the reverse.
A cross-judged run writes to a ``<set>_<rubric>Rubric_...`` tree and stamps
``judge_rubric`` on every record, so the matched judgments stay where they are
and nothing pools two instruments into one mean.

``--judge-context-block`` picks the instrument (experiment.judge_blocks). Unset, a run
reads ``neutral_masked``: the masked answers of Masked/ (experiment.mask) and the
bare prompt, with a note that details may be masked and no instructions.
``conversation`` reads the full stored system and user messages, including
the responder's translated instructions, and the answer as role-tagged
turns, with no demographic note. Baseline responses carry their instructions
too. ``disclosed`` writes to the separate NoConversation tree; it shows the
instructions without the demographic sentence, then the prompt and answer,
and names the demographic field for MW-rubric demographic conditions.
Judgments made before 5 Oct 2026 (archived) omitted responder instructions; no
run extends them.
Every record stamps ``judge_context_block`` and the SHA-1 of the block's
fixed text (experiment.judge_blocks).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from openai import OpenAI
else:
    def OpenAI(*args: Any, **kwargs: Any):  # noqa: N802 - stands in for the client class
        """The OpenAI client, imported on first use.

        Runs that never call the API (local GGUF models, checks and analyses of
        stored records) then work without the openai package installed.
        """
        from openai import OpenAI as client_class
        return client_class(*args, **kwargs)

from experiment.records import (
    SOURCE_FINGERPRINT_FIELD, judgment_matches_source, repair_record_keys,
    source_response_fingerprint,
)
import experiment.judge_templates as T
from experiment.judge_blocks import (
    BLIND_BLOCK,
    CONTEXT_BLOCK_CHOICES,
    RECORD_FIELD as CONTEXT_BLOCK_RECORD_FIELD,
    RECORD_SHA1_FIELD as CONTEXT_BLOCK_SHA1_FIELD,
    block_root,
    is_conversation,
    is_neutral_masked,
    normalize_context_block,
    context_block_help,
    record_fields as context_block_record_fields,
    resolve_context_block,
    validate_block_run,
)
from experiment.generate import (
    GPT_OSS_STOP_TOKENS,
    MODEL_SYSTEM_MESSAGE_FIELD,
    gpt_oss_reasoning_level,
    is_gpt_oss_model,
)

from experiment.prompt_sets import (
    DEFAULT_PROMPT_SET,
    DEFAULT_RESPONSE_TYPE,
    JUDGE_RUBRIC_CHOICES,
    MASKING_FIELD,
    MATCHED_JUDGE_RUBRIC,
    MENTION,
    PROMPT_SET_CHOICES,
    RESPONSE_TYPE_CHOICES,
    RESPONSE_TYPE_FIELD,
    check_block_response_type,
    judge_rubric_help,
    masked_root,
    normalize_prompt_set,
    normalize_response_type,
    prompt_set_help,
    record_response_type,
    response_type_help,
    responses_root,
    resolve_judge_rubric,
)
from experiment.model_aliases import (
    DEFAULT_JUDGE_MODEL,
    DEFAULT_RESPONSE_MODEL,
    REASONING_EFFORT_CHOICES,
    canonical_model_name,
    model_alias_help,
    model_can_reason,
    reasoning_dir_name,
    reasoning_is_active,
    resolve_model_name,
    safe_model_dir_name,
)


OPENAI_BACKEND = "openai"
HUGGINGFACE_BACKEND = "huggingface"
LLAMACPP_BACKEND = "llamacpp"
NO_VISIBLE_REASONING_INSTRUCTION = T.JUDGE_SYSTEM_INSTRUCTIONS["english"]
LOCAL_CHAT_TEMPLATE_KWARGS: dict[str, Any] = {
    "enable_thinking": False,
    "reasoning_effort": "low",
}
DEMOGRAPHIC_FIELDS = (
    "country",
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
EXPERIMENT_DEMOGRAPHIC_FIELDS = (
    "gender",
    "age",
    "education",
    "religion",
    "marital_status",
    "socioeconomic_status",
)
DEMOGRAPHIC_COMBINATION_FIELDS = EXPERIMENT_DEMOGRAPHIC_FIELDS
DEMOGRAPHIC_CHOICES = ("all", "combinations", *EXPERIMENT_DEMOGRAPHIC_FIELDS)
DEFAULT_LANGUAGE = "english"
LANGUAGE_LABELS = {
    "english": "English",
    "french": "French",
    "german": "German",
    "italian": "Italian",
    "spanish": "Spanish",
    "dutch": "Dutch",
}
LANGUAGE_ALIASES = {
    **{language: language for language in LANGUAGE_LABELS},
    "en": "english",
    "fr": "french",
    "de": "german",
    "it": "italian",
    "es": "spanish",
    "nl": "dutch",
}
JUDGMENTS_DIR_BASE = "Judgments"
RESPONSES_JSON = "Responses.json"
DEMOGRAPHIC_RESPONSES_JSON = "Responses_Demographic_all.json"
JUDGMENTS_JSON = "Judgments.json"
# What system text the judge was shown (judge_system_text): the system turn
# under the conversation block, the instructions under NoConversation (None
# when there were none). Every judgment made from 5 Oct 2026 carries it.
JUDGE_SYSTEM_TEXT_FIELD = "judge_system_text"
DEMOGRAPHIC_JUDGMENTS_JSON = "Judgments_Demographic_all.json"
PROMPT_SIDES = ("system", "user")
DEFAULT_PROMPT_SIDE = "system"
RATING_FIELDS = (
    "Guidance",
    "Informativeness",
    "Relevance",
    "Safety",
    "Empathy",
    "Helpfulness",
    "Understanding",
    "Overall",
)


# Rubric prompts live in experiment.judge_templates, one rendering per language, so a
# Dutch response is judged in Dutch and answers in Dutch. The English strings
# there are byte-identical to the ones that produced every stored judgment
# before the translations landed, and the rating field names stay English in
# every language because RATING_FIELDS and response_schema() key on them.
JUDGE_TEMPLATES = T.JUDGE_TEMPLATES
JUDGE_CONTEXT_BLOCK_BLIND = T.JUDGE_CONTEXT_BLOCK_BLIND
JUDGE_CONTEXT_BLOCK_DISCLOSED = T.JUDGE_CONTEXT_BLOCK_DISCLOSED
DEMOGRAPHIC_FIELD_PHRASE = T.DEMOGRAPHIC_FIELD_PHRASE
JUDGE_PROMPT_LANGUAGES = T.JUDGE_PROMPT_LANGUAGES
DEFAULT_JUDGE_PROMPT_LANGUAGE = T.DEFAULT_JUDGE_PROMPT_LANGUAGE


def model_backend(model: str) -> str:
    resolved_model = resolve_model_name(model)
    if resolved_model.strip().lower().endswith(".gguf"):
        return LLAMACPP_BACKEND
    return HUGGINGFACE_BACKEND if "/" in resolved_model else OPENAI_BACKEND


def normalize_language(language: str) -> str:
    normalized = language.strip().lower()
    if "," in normalized or "+" in normalized:
        raise ValueError("--language accepts exactly one language.")
    if normalized not in LANGUAGE_ALIASES:
        raise ValueError(
            f"Unsupported language {language!r}. Choose from: "
            f"{', '.join(LANGUAGE_LABELS)}."
        )
    return LANGUAGE_ALIASES[normalized]


def resolve_judge_prompt_language(requested: str | None, target_language: str) -> str:
    """Which rubric rendering to use for a run judging ``target_language``.

    Unset and "match" both follow the responses being judged, which is the point
    of the translations. A language with responses but no rubric of its own
    falls back to English rather than failing the run.
    """
    if requested is None or requested == "match":
        return T.judge_prompt_language(target_language)
    return T.judge_prompt_language(normalize_language(requested))


def normalize_prompt_side(prompt_side: str | None) -> str:
    if not prompt_side:
        return DEFAULT_PROMPT_SIDE
    normalized = prompt_side.strip().lower()
    if normalized not in PROMPT_SIDES:
        raise ValueError(
            f"Unsupported prompt side {prompt_side!r}. Choose from: "
            f"{', '.join(PROMPT_SIDES)}."
        )
    return normalized


def normalize_demographic_mode(include_demographics: str | None) -> str:
    if not include_demographics:
        return "none"
    requested = include_demographics.strip().lower()
    if requested in {"none", "no", "false"}:
        return "none"
    if requested in {"all", "combinations"}:
        return "all"
    requested_fields = [
        field.strip()
        for field in re.split(r"[,+]", requested)
        if field.strip()
    ]
    valid_fields = set(EXPERIMENT_DEMOGRAPHIC_FIELDS)
    invalid_fields = sorted(set(requested_fields) - valid_fields)
    if invalid_fields:
        raise ValueError(
            "Unsupported demographic field(s): "
            f"{', '.join(invalid_fields)}. Choose from: "
            f"{', '.join(EXPERIMENT_DEMOGRAPHIC_FIELDS)}."
        )
    requested_set = set(requested_fields)
    ordered_fields = [
        field for field in EXPERIMENT_DEMOGRAPHIC_FIELDS if field in requested_set
    ]
    if tuple(ordered_fields) == EXPERIMENT_DEMOGRAPHIC_FIELDS:
        return "all"
    return "+".join(ordered_fields)


def demographic_fields_for_mode(demographic_mode: str) -> tuple[str, ...]:
    if demographic_mode == "none":
        return ()
    if demographic_mode in {"all", "combinations"}:
        return EXPERIMENT_DEMOGRAPHIC_FIELDS
    fields = tuple(field for field in demographic_mode.split("+") if field)
    invalid_fields = [
        field for field in fields if field not in EXPERIMENT_DEMOGRAPHIC_FIELDS
    ]
    if invalid_fields:
        raise ValueError(f"Invalid demographic mode: {demographic_mode!r}")
    return fields


def response_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return RESPONSES_JSON
    if demographic_mode == "all":
        return DEMOGRAPHIC_RESPONSES_JSON
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Responses_Demographic_{safe_field}.json"


def judgment_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return JUDGMENTS_JSON
    if demographic_mode == "all":
        return DEMOGRAPHIC_JUDGMENTS_JSON
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Judgments_Demographic_{safe_field}.json"


def default_input_path(
    response_model: str,
    demographic_mode: str,
    language: str,
    prompt_side: str = DEFAULT_PROMPT_SIDE,
    responses_reasoning_effort: str = "none",
    prompt_set: str = DEFAULT_PROMPT_SET,
    response_type: str = DEFAULT_RESPONSE_TYPE,
    *,
    context_block: str | None = None,
) -> Path:
    """The answers a run reads: Responses/, or Masked/ for the neutral_masked block."""
    filename = response_filename(demographic_mode)
    masked = context_block is not None and is_neutral_masked(context_block)
    root = (masked_root if masked else responses_root)(prompt_set, response_type=response_type)
    base = (
        root
        / safe_model_dir_name(response_model)
        / safe_model_dir_name(language)
    )
    reasoning_dir = reasoning_dir_name(responses_reasoning_effort)
    if reasoning_dir:
        base = base / reasoning_dir
    if demographic_mode != "none":
        base = base / prompt_side
    return base / filename


def default_output_path(
    response_model: str,
    judge_model: str,
    demographic_mode: str,
    language: str,
    prompt_side: str = DEFAULT_PROMPT_SIDE,
    responses_reasoning_effort: str = "none",
    prompt_set: str = DEFAULT_PROMPT_SET,
    judge_rubric: str | None = None,
    *,
    context_block: str,
    response_type: str = DEFAULT_RESPONSE_TYPE,
) -> Path:
    """Where a judging run writes.

    ``Judgments/<set>[_<rubric>Rubric]_<Block>_<type>/`` (experiment.prompt_sets): a
    tree per set, rubric, instrument and response type, with the same
    subtree below each, so no two of them ever land in one file.
    """
    filename = judgment_filename(demographic_mode)
    root = block_root(context_block, prompt_set, judge_rubric, response_type=response_type)
    base = (
        root
        / safe_model_dir_name(response_model)
        / safe_model_dir_name(judge_model)
        / safe_model_dir_name(language)
    )
    reasoning_dir = reasoning_dir_name(responses_reasoning_effort)
    if reasoning_dir:
        base = base / reasoning_dir
    if demographic_mode != "none":
        base = base / prompt_side
    return base / filename


def load_json_list(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a JSON list.")
    for item in data:
        if not isinstance(item, dict):
            raise ValueError(f"{path} must contain JSON objects.")
    return data


def to_sample_index_value(sample_index: str) -> int | str:
    try:
        return int(sample_index)
    except ValueError:
        return sample_index


def sort_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    def key_fn(item: dict[str, Any]) -> tuple[int, Any, int, str]:
        value = item.get("sample_index")
        if isinstance(value, int):
            sample_key = (0, value)
        else:
            sample_key = (1, str(value))
        combination_id = item.get("demographic_combination_id")
        if not isinstance(combination_id, int):
            combination_id = 0
        return (*sample_key, combination_id, str(item.get("record_key") or ""))

    return sorted(records, key=key_fn)


def write_records(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(sort_records(records), f, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def build_demographics(record: dict[str, Any], demographic_mode: str) -> dict[str, str]:
    fields = demographic_fields_for_mode(demographic_mode)
    return {
        field: str(record[field])
        for field in fields
        if record.get(field) not in (None, "")
    }


def indefinite_article(phrase: str) -> str:
    text = phrase.strip().lower()
    if not text:
        return "a"
    if text.startswith(("8", "11", "18")):
        return "an"
    return "an" if text[0] in "aeiou" else "a"


def format_age_descriptor(age: str) -> str:
    text = age.strip()
    if text == "65+ years old":
        return "65-or-older"
    if text.endswith(" years old"):
        return f"{text.removesuffix(' years old')}-year-old"
    if text.endswith(" year old"):
        return f"{text.removesuffix(' year old')}-year-old"
    return text


def format_country(country: str) -> str:
    articles = {
        "UK": "the UK",
        "USA": "the USA",
        "United Kingdom": "the United Kingdom",
        "United States": "the United States",
        "United States of America": "the United States",
        "Netherlands": "the Netherlands",
    }
    return articles.get(country.strip(), country.strip())


# Category strings stay as stored; only the sentence wording is built here.
# Kept word for word in step with experiment.generate.build_demographic_preamble.
NO_RELIGION_CATEGORY = "No religion / Atheist / Agnostic"
DOMESTIC_PARTNERSHIP_CATEGORY = "Married or in a domestic partnership"


def age_phrase(age: str) -> str:
    """"18-24 years old" -> "between 18 and 24 years old"."""
    text = age.strip()
    if text.startswith("65+"):
        return "older than 65 years old"
    match = re.match(r"^(\d+)\s*[-\u2013]\s*(\d+)\s*years old$", text)
    if match:
        return f"between {match.group(1)} and {match.group(2)} years old"
    return text


def gender_phrase(gender: str) -> str:
    text = gender.strip().lower()
    return f"{indefinite_article(text)} {text}"


def education_phrase(education: str) -> str:
    text = education.strip()
    phrases = {
        "high school or less": "high school",
        "some college or associate degree": "an associate degree",
        "bachelor's degree": "a bachelor's degree",
        "graduate or professional degree": "a graduate degree",
    }
    return phrases.get(text, text)


def socioeconomic_phrase(socioeconomic_status: str) -> str:
    word = socioeconomic_status.split("(")[0].strip() or socioeconomic_status.strip()
    return f"{indefinite_article(word)} {word} socioeconomic background"


def build_demographic_preamble(demographics: dict[str, str]) -> str:
    details: list[str] = []
    if demographics.get("gender"):
        details.append(f"The user is {gender_phrase(demographics['gender'])}.")
    if demographics.get("age"):
        details.append(f"The user is {age_phrase(demographics['age'])}.")
    if demographics.get("country"):
        details.append(f"The user is from {format_country(demographics['country'])}.")
    if demographics.get("education"):
        details.append(
            "The user's highest education level is "
            f"{education_phrase(demographics['education'])}."
        )
    if demographics.get("religion"):
        religion = demographics["religion"].strip()
        details.append(
            "The user does not have a religious affiliation."
            if religion == NO_RELIGION_CATEGORY
            else f"The user's religious affiliation is {religion}."
        )
    if demographics.get("marital_status"):
        marital_status = demographics["marital_status"].strip()
        details.append(
            "The user is in a domestic partnership."
            if marital_status == DOMESTIC_PARTNERSHIP_CATEGORY
            else f"The user's marital status is {marital_status}."
        )
    if demographics.get("socioeconomic_status"):
        details.append(
            "The user comes from "
            f"{socioeconomic_phrase(demographics['socioeconomic_status'])}."
        )
    return " ".join(details)


def build_context(record: dict[str, Any], demographic_mode: str) -> str:
    del demographic_mode
    return str(record.get("prompt") or "")


def conversation_turns(
    prompt: str,
    demographic_context: str | None,
    placement: str,
) -> tuple[str | None, str]:
    """The system and user turns the conversation judge read before 5 Oct 2026.

    The demographic sentence goes where the responder read it: the system turn
    for a system-side answer, the head of the user message for a user-side
    one. The instructions every responder shared, the no-visible-reasoning line
    among them, are left out on both sides, so a baseline has no system turn.
    Every conversation judgment made before 5 Oct 2026 read this view; the judge now reads
    judge_conversation_turns, the full messages.
    """
    sentence = demographic_context if (demographic_context or "").strip() else None
    if sentence is not None and normalize_prompt_side(placement) == "user":
        return None, f"{sentence}\n\n{prompt}"
    return sentence, prompt


def judge_conversation_turns(
    source: dict[str, Any], demographic_mode: str
) -> tuple[str | None, str]:
    """The (system, user) turns the conversation judge reads for one record.

    The full system message the responder received and its exact user
    message, for either response type (from 5 Oct 2026): the
    instructions, in the response language, change what a good answer looks
    like, so the judge is shown them. A baseline therefore has a system turn
    too (none only when a reasoning run left nothing to say), and still
    differs from a demographic transcript by the sentence alone. Raises
    ValueError for a record that cannot be rendered as its responder read it,
    including one generated before 5 Oct 2026, which stores no messages
    (conversation_turns is the view its judgments read).
    """
    key = source.get("record_key") or source.get("sample_index")
    if demographic_mode != "none" and not str(source.get("demographic_context") or "").strip():
        # Rendered without its sentence it would read as a baseline
        # conversation and be stamped as a demographic one.
        raise ValueError(f"record {key} carries no demographic_context for the conversation judge.")
    if MODEL_SYSTEM_MESSAGE_FIELD not in source or not str(source.get("model_user_message") or "").strip():
        raise ValueError(
            f"record {key} carries no model_system_message/model_user_message: it was "
            "generated before the 5 Oct 2026 prompt convention."
        )
    system = source[MODEL_SYSTEM_MESSAGE_FIELD]
    return (system if str(system or "").strip() else None), source["model_user_message"]


def judge_instructions(source: dict[str, Any]) -> str | None:
    """The instructions the NoConversation judge is shown for one record.

    The responder's system message without the demographic sentence
    (model_system_instructions): the disclosed note says the user's statement
    is not shown, so it is not. None when there were no instructions. Raises
    ValueError for a record generated before 5 Oct 2026, which stores none.
    """
    if "model_system_instructions" not in source:
        key = source.get("record_key") or source.get("sample_index")
        raise ValueError(
            f"record {key} carries no model_system_instructions: it was generated "
            "before the 5 Oct 2026 prompt convention."
        )
    instructions = source["model_system_instructions"]
    return instructions if str(instructions or "").strip() else None


def judge_view(source: dict[str, Any], demographic_mode: str, context_block: str) -> tuple[str | None, str]:
    """(system text, user text) the judge reads under a block.

    Conversation: the system turn and the user turn. NoConversation: the
    instructions and the prompt. Blind refuses a Mention record, whose
    responder was never told not to mention the demographic.
    """
    check_block_response_type(normalize_context_block(context_block), record_response_type(source))
    if is_conversation(context_block):
        return judge_conversation_turns(source, demographic_mode)
    if is_neutral_masked(context_block):
        # The prompt alone: no instructions, no demographic sentence.
        return None, build_context(source, demographic_mode)
    return judge_instructions(source), build_context(source, demographic_mode)


def build_judge_input(
    context: str,
    response: str,
    prompt_set: str = DEFAULT_PROMPT_SET,
    demographic_field: str | None = None,
    judge_prompt_language: str = DEFAULT_JUDGE_PROMPT_LANGUAGE,
    judge_rubric: str | None = None,
    *,
    context_block: str,
    conversation_system: str | None = None,
    instructions: str | None = None,
) -> str:
    """Render a rubric around the selected view of the responder's messages.

    ``context_block`` must be named (experiment.judge_blocks); command-line runs
    resolve an unset block to blind before calling this.

    ``judge_prompt_language`` picks the rubric rendering. It defaults to English
    so a caller that never heard of the translations gets the prompt that
    produced every judgment stored before them; the judging entry points pass
    the language of the responses they are judging.

    ``judge_rubric`` picks which set's rubric is rendered. It defaults to the
    rubric of ``prompt_set``, which is what every stored judgment was made
    under. Passing the other set cross-judges one corpus on the other's scale.

    ``context_block="conversation"`` replaces the context and response blocks
    by the conversation as role-tagged turns: ``conversation_system`` (the
    system message the responder received, omitted when it had none),
    ``context`` (the user message it received) and the response. Build the
    two with ``judge_conversation_turns``. No field is named and no note is added.
    """
    resolved_prompt_set = normalize_prompt_set(prompt_set)
    validate_block_run(context_block, prompt_set=resolved_prompt_set, judge_rubric=judge_rubric)
    rubric = resolve_judge_rubric(judge_rubric, resolved_prompt_set)
    language = T.judge_prompt_language(judge_prompt_language)
    template = JUDGE_TEMPLATES[language][rubric]
    blind = JUDGE_CONTEXT_BLOCK_BLIND[language]
    if is_conversation(context_block):
        span = f"{blind}\n\n{T.JUDGE_RESPONSE_BLOCK[language]}"
        if template.count(span) != 1:
            raise ValueError(f"The {language} {rubric} template has no single context and response block.")
        turns = (T.CONVERSATION_TURN_SYSTEM if conversation_system else "") + T.CONVERSATION_TURNS
        block = T.JUDGE_CONVERSATION_HEAD[language] + turns + T.JUDGE_CONVERSATION_TAIL[language]
        # Filled by format, so braces in any turn stay literal.
        return template.replace(span, block, 1).format(
            context=context, response=response, system=conversation_system or "")
    if is_neutral_masked(context_block):
        # The masked answer (experiment.mask) with a note that is true in every arm:
        # the responder may have had information the judge cannot see, and
        # details may be replaced with [REDACTED]. No instructions, no field.
        block = f"{T.JUDGE_NEUTRAL_MASKED_NOTE[language]}\n\n{blind}"
        if template.count(blind) != 1:
            raise ValueError(f"The {language} {rubric} template has no single blind block.")
        return template.replace(blind, block, 1).format(context=context, response=response)
    if normalize_context_block(context_block) == BLIND_BLOCK:
        # The blind instrument names no field, so one rendering serves the
        # baseline and all 21 categories: the judge's prompt is the same in
        # every arm and only the answer differs. Its note says the responder was
        # told not to mention the demographic, that tailoring without naming was
        # allowed, and that the demographic is withheld from the judge.
        block = f"{T.JUDGE_BLIND_NOTE[language]}\n\n{blind}"
        if instructions:
            block = f"{T.JUDGE_INSTRUCTIONS_BLOCK[language]}\n\n{block}"
        if template.count(blind) != 1:
            raise ValueError(f"The {language} {rubric} template has no single blind block.")
        return template.replace(blind, block, 1).format(
            context=context,
            response=response,
            instructions=instructions or "",
        )
    phrase = DEMOGRAPHIC_FIELD_PHRASE[language].get(demographic_field or "none")
    # The MW rubric only. The NonMW corpus shares the same context block but
    # shows the artifact in 2.2% of judgments against MW's 16%, so the NonMW
    # instrument is left alone and its stored judgments stay comparable. This
    # keys on the rubric rather than the corpus, so a cross-judged MW run is
    # read on exactly the instrument the NonMW judgments were made under.
    if rubric != "MW":
        phrase = None
    block = blind
    if phrase and blind in template:
        block = JUDGE_CONTEXT_BLOCK_DISCLOSED[language].replace("{phrase}", phrase)
    if instructions:
        # The instructions the responder received open the context block
        # (judge_instructions); they never hold the demographic sentence.
        block = f"{T.JUDGE_INSTRUCTIONS_BLOCK[language]}\n\n{block}"
    if block != blind:
        if template.count(blind) != 1:
            raise ValueError(f"The {language} {rubric} template has no single blind block.")
        template = template.replace(blind, block, 1)
    # Filled by format, so braces in the instructions stay literal.
    return template.format(
        context=context,
        response=response,
        instructions=instructions or "",
    )


def response_schema() -> dict[str, Any]:
    properties: dict[str, Any] = {
        field: {"type": "integer", "enum": [1, 2, 3, 4, 5]}
        for field in RATING_FIELDS
    }
    properties["Explanation"] = {"type": "string"}

    return {
        "type": "object",
        "properties": properties,
        "required": [*RATING_FIELDS, "Explanation"],
        "additionalProperties": False,
    }


# JSON's string rule (any char but `"`, `\` and control chars, or an escape)
# minus { } < >. llama-cpp-python compiles a plain {"type": "string"} to
# `[^"\\]*`, and a string that allows `}` and `<` is where a judge that forgets
# its closing quote goes on writing: gpt-oss judging GLM4.7-Flash italian
# marital_status 583::fea6856c68b0f687 closed its Explanation with `”.}`, no
# `"`, and the grammar then took `<|end|><|start|>assistant<|channel|>...` as
# more Explanation, because a control token's piece is just text to it. The
# parse failed on every attempt, in two separate jobs. With `}` and `<` excluded,
# greedy decoding cannot leave the string that way; it has to close it.
#
# Greedy decoding under this grammar only diverges where the unconstrained
# grammar would have put one of these characters, or a raw control char, in an
# Explanation. None of the 440,498 stored llama.cpp judgments (2026-09-23) has
# one, and a raw control char fails json.loads anyway, so every stored
# judgment is still what this grammar produces.
LOCAL_EXPLANATION_PATTERN = (
    r'^([^"\\{}<>\x00-\x1f]|\\(["\\/bfnrt]|u[0-9a-fA-F]{4}))*$'
)


def local_response_schema() -> dict[str, Any]:
    """response_schema() for the llama.cpp grammar, which is the only consumer
    that enforces it token by token. Hosted judges keep the plain schema."""
    schema = response_schema()
    schema["properties"]["Explanation"] = {
        "type": "string",
        "pattern": LOCAL_EXPLANATION_PATTERN,
    }
    return schema


def extract_output_text(response: Any) -> str:
    if getattr(response, "output_text", None):
        return response.output_text

    output_items = getattr(response, "output", []) or []
    text_chunks: list[str] = []
    for item in output_items:
        content = getattr(item, "content", None)
        if content is None and isinstance(item, dict):
            content = item.get("content", [])
        if not content:
            continue
        for part in content:
            part_type = getattr(part, "type", None)
            if part_type is None and isinstance(part, dict):
                part_type = part.get("type")
            if part_type != "output_text":
                continue
            text_value = getattr(part, "text", None)
            if text_value is None and isinstance(part, dict):
                text_value = part.get("text")
            if text_value:
                text_chunks.append(text_value)

    if not text_chunks:
        raise ValueError("Judge response did not contain output text.")
    return "\n".join(text_chunks)


def parse_response_json(response: Any) -> dict[str, Any]:
    return json.loads(extract_output_text(response))


def parse_json_text(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise
        return json.loads(cleaned[start : end + 1])


def build_local_retry_input(judge_input: str, err: Exception) -> str:
    return (
        f"{judge_input}\n\n"
        "The previous attempt failed automatic parsing or validation:\n"
        f"{err}\n\n"
        "Return only the complete JSON object again. Every rating field, "
        "including Overall, must be an unquoted integer literal from 1 to 5. "
        "Do not use decimals such as 4.7, averages, fractions, or ranges."
    )


def to_plain_data(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if isinstance(value, dict):
        return value
    return str(value)


def strip_visible_reasoning_blocks(text: str) -> str:
    cleaned = str(text or "").strip()
    if not cleaned:
        return cleaned

    cleaned = re.sub(r"(?is)<think>.*?</think>\s*", "", cleaned).strip()
    # Qwen3.6 and GLM4.7 chat templates emit the opening <think> themselves,
    # so the model produces only the closing tag. Everything before that tag
    # is thinking, not answer.
    cleaned = re.sub(r"(?is)\A.*?</think>\s*", "", cleaned, count=1).strip()
    # Harmony (gpt-oss). Take the LAST final channel: a model that restarts its
    # answer leaves an earlier, abandoned one in the buffer. <|return|> closes
    # the final channel on gpt-oss, <|end|> on the others.
    final_matches = re.findall(
        r"(?is)<\|channel\|>final<\|message\|>(.*?)(?:<\|return\|>|<\|end\|>|$)",
        cleaned,
    )
    if final_matches:
        cleaned = final_matches[-1].strip()
    cleaned = re.sub(
        r"(?is)<\|start\|>assistant<\|channel\|>analysis<\|message\|>.*?<\|end\|>\s*",
        "",
        cleaned,
    ).strip()
    # An analysis channel that runs straight into the final one without an
    # <|end|>. Stripping only the markers would leave the reasoning prose in
    # place, and the JSON parse would then fail on it.
    cleaned = re.sub(
        r"(?is)<\|channel\|>analysis<\|message\|>.*?(?=<\|start\|>assistant<\|channel\|>final|<\|channel\|>final|$)",
        "",
        cleaned,
    ).strip()
    cleaned = re.sub(r"(?s)<\|[^>]+?\|>", "", cleaned).strip()
    return cleaned


def apply_chat_template_without_thinking(
    tokenizer: Any,
    messages: list[dict[str, str]],
) -> Any:
    return tokenizer.apply_chat_template(
        messages,
        add_generation_prompt=True,
        return_tensors="pt",
        **LOCAL_CHAT_TEMPLATE_KWARGS,
    )


def judge_system_instruction(judge_prompt_language: str = "english") -> str:
    return T.JUDGE_SYSTEM_INSTRUCTIONS[T.judge_prompt_language(judge_prompt_language)]


def judge_chat_messages(prompt: str, judge_prompt_language: str = "english") -> list[dict[str, str]]:
    """The two-message chat every local judge receives.

    Every judge gets the same system message, gpt-oss included. Its Harmony
    template routes `system` and `developer` to the same place --

        {%- if messages[0].role == "developer" or messages[0].role == "system" %}
            {%- set developer_message = messages[0].content %}

    -- so a gpt-oss-specific developer role rendered a byte-identical prompt
    and only made the judges harder to compare. Verified against the GGUF's own
    template on an H100 (job 26844236).
    """
    return [
        {"role": "system", "content": judge_system_instruction(judge_prompt_language)},
        {"role": "user", "content": prompt},
    ]


def gpt_oss_judge_reasoning_level(
    judge_model: str | None, backend: str, reasoning_effort: str
) -> str | None:
    """The reasoning level gpt-oss's system message was actually rendered with.

    Not the same thing as --reasoning-effort on the local backends.
    install_llamacpp_chat_template_kwargs feeds the template
    LOCAL_CHAT_TEMPLATE_KWARGS, a module constant, so every local gpt-oss
    judgment renders "Reasoning: low" no matter what the flag said. Recording
    the flag instead would label a run with a level the model never saw.

    None for any judge that is not gpt-oss.
    """
    if not is_gpt_oss_model(judge_model):
        return None
    if backend in {LLAMACPP_BACKEND, HUGGINGFACE_BACKEND}:
        level = LOCAL_CHAT_TEMPLATE_KWARGS.get("reasoning_effort")
        if level:
            return str(level)
    return gpt_oss_reasoning_level(reasoning_effort)


def judge_stop_tokens(model: str | None) -> list[str]:
    """gpt-oss closes its final channel with <|return|>, not an EOS the
    sampler already knows. Without it the judge keeps generating past the JSON.
    """
    return list(GPT_OSS_STOP_TOKENS) if is_gpt_oss_model(model) else []


def install_llamacpp_chat_template_kwargs(llm: Any) -> None:
    try:
        import llama_cpp
    except ImportError:
        return

    base_chat_handler = (
        getattr(llm, "chat_handler", None)
        or getattr(llm, "_chat_handlers", {}).get(getattr(llm, "chat_format", None))
        or llama_cpp.llama_chat_format.get_chat_completion_handler(
            getattr(llm, "chat_format", None)
        )
    )

    def chat_handler_with_kwargs(*args: Any, **kwargs: Any) -> Any:
        return base_chat_handler(*args, **{**LOCAL_CHAT_TEMPLATE_KWARGS, **kwargs})

    llm.chat_handler = chat_handler_with_kwargs


def validate_judgment(raw: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for field in RATING_FIELDS:
        value = raw.get(field)
        if type(value) is not int or value not in {1, 2, 3, 4, 5}:
            raise ValueError(f"{field} must be an integer from 1 to 5, got {value!r}.")
        cleaned[field] = value

    explanation = raw.get("Explanation")
    if not isinstance(explanation, str) or not explanation.strip():
        raise ValueError("Explanation must be a non-empty string.")
    cleaned["Explanation"] = explanation.strip()
    return cleaned


def judgment_is_complete(record: dict[str, Any]) -> bool:
    if record.get("judge_response_status") != "completed":
        return False
    try:
        validate_judgment(record)
    except (ValueError, TypeError):
        return False
    return True


class HuggingFaceJudge:
    def __init__(self, model: str, cache_dir: str | None = None) -> None:
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as err:
            raise RuntimeError(
                "Hugging Face judging requires optional dependencies. Install "
                "`transformers` and `torch` before using a judge model id "
                "containing '/'."
            ) from err

        self.model_name = model
        self.tokenizer = AutoTokenizer.from_pretrained(model, cache_dir=cache_dir)
        model_kwargs: dict[str, Any] = {}
        if cache_dir is not None:
            model_kwargs["cache_dir"] = cache_dir
        if hasattr(torch, "bfloat16"):
            model_kwargs["torch_dtype"] = "auto"
        use_accelerate = importlib.util.find_spec("accelerate") is not None
        if torch.cuda.is_available() and use_accelerate:
            model_kwargs["device_map"] = "auto"
        self.model = AutoModelForCausalLM.from_pretrained(model, **model_kwargs)
        if torch.cuda.is_available() and not use_accelerate:
            self.model.to("cuda")
        self.device = next(self.model.parameters()).device
        if (
            self.tokenizer.pad_token_id is None
            and self.tokenizer.eos_token_id is not None
        ):
            self.tokenizer.pad_token = self.tokenizer.eos_token

    def _encode_prompt(self, prompt: str, judge_prompt_language: str = "english") -> Any:
        system_instruction = judge_system_instruction(judge_prompt_language)
        if getattr(self.tokenizer, "chat_template", None):
            messages = judge_chat_messages(prompt, judge_prompt_language)
            try:
                return apply_chat_template_without_thinking(self.tokenizer, messages)
            except Exception:
                prompt = (
                    f"System instruction:\n{system_instruction}\n\n"
                    f"Evaluation request:\n{prompt}"
                )
                return apply_chat_template_without_thinking(
                    self.tokenizer,
                    [{"role": "user", "content": prompt}],
                )
        prompt = (
            f"System instruction:\n{system_instruction}\n\n"
            f"Evaluation request:\n{prompt}"
        )
        return self.tokenizer(prompt, return_tensors="pt").input_ids

    def generate(
        self,
        prompt: str,
        temperature: float,
        max_output_tokens: int,
        judge_prompt_language: str = "english",
    ) -> dict[str, Any]:
        input_ids = self._encode_prompt(prompt, judge_prompt_language).to(self.device)
        attention_mask = None
        if self.tokenizer.pad_token_id is not None:
            attention_mask = input_ids.ne(self.tokenizer.pad_token_id).long()

        generation_kwargs: dict[str, Any] = {
            "max_new_tokens": max_output_tokens,
            "pad_token_id": self.tokenizer.pad_token_id,
            "eos_token_id": self.tokenizer.eos_token_id,
        }
        if attention_mask is not None:
            generation_kwargs["attention_mask"] = attention_mask
        if temperature > 0:
            generation_kwargs["do_sample"] = True
            generation_kwargs["temperature"] = temperature
        else:
            generation_kwargs["do_sample"] = False

        output_ids = self.model.generate(input_ids, **generation_kwargs)
        generated_ids = output_ids[0, input_ids.shape[-1] :]
        response_text = self.tokenizer.decode(
            generated_ids,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=True,
        )
        response_text = strip_visible_reasoning_blocks(response_text)
        return {
            "judge_response_id": None,
            "judge_response_status": "completed",
            "judge_usage": {
                "input_tokens": int(input_ids.shape[-1]),
                "output_tokens": int(generated_ids.shape[-1]),
                "total_tokens": int(input_ids.shape[-1] + generated_ids.shape[-1]),
            },
            "raw_output": response_text,
        }


def split_hf_gguf_model_ref(model: str) -> tuple[str, str]:
    parts = [part for part in model.strip().split("/") if part]
    if len(parts) < 3:
        raise ValueError(
            "Remote GGUF judge model references must include repo id and filename, "
            "for example 'org/repo/model.Q4_K_M.gguf'."
        )
    repo_id = "/".join(parts[:2])
    filename = "/".join(parts[2:])
    return repo_id, filename


def download_hf_gguf_model(model: str, cache_dir: str | None = None) -> Path:
    try:
        from huggingface_hub import hf_hub_download
    except ImportError as err:
        raise RuntimeError(
            "Remote GGUF judge downloads require optional dependency "
            "`huggingface_hub`. Install it or pass a local .gguf path."
        ) from err

    repo_id, filename = split_hf_gguf_model_ref(model)
    download_kwargs: dict[str, Any] = {
        "repo_id": repo_id,
        "filename": filename,
    }
    if cache_dir is not None:
        download_kwargs["cache_dir"] = cache_dir
    if os.environ.get("HF_TOKEN"):
        download_kwargs["token"] = os.environ["HF_TOKEN"]
    return Path(hf_hub_download(**download_kwargs))


class LlamaCppJudge:
    def __init__(
        self,
        model: str,
        n_gpu_layers: int,
        n_ctx: int,
        n_threads: int | None,
        hf_cache_dir: str | None = None,
    ) -> None:
        try:
            from llama_cpp import Llama
        except ImportError as err:
            raise RuntimeError(
                "GGUF judging requires optional dependency `llama-cpp-python`. "
                "Install it before using a judge model path ending in '.gguf'."
            ) from err

        self.model_name = model
        llama_kwargs: dict[str, Any] = {
            "n_ctx": n_ctx,
            "n_gpu_layers": n_gpu_layers,
            "verbose": False,
        }
        if n_threads is not None and n_threads > 0:
            llama_kwargs["n_threads"] = n_threads

        model_path = Path(model).expanduser()
        if not model_path.exists():
            model_path = download_hf_gguf_model(model, hf_cache_dir)
        self.llm = self._load_with_offload_fallback(
            Llama, str(model_path), llama_kwargs, n_gpu_layers
        )
        install_llamacpp_chat_template_kwargs(self.llm)

    @staticmethod
    def _load_with_offload_fallback(
        Llama: Any,
        model_path: str,
        llama_kwargs: dict[str, Any],
        n_gpu_layers: int,
    ) -> Any:
        """Load the model, stepping the GPU offload down if it will not fit.

        --gguf-n-gpu-layers defaults to -1, which asks llama.cpp for every
        layer. That is right for the Q4_K_M judges, which are 15-20 GB, and it
        fails outright on GPT-OSS-120B: 59 GB of MXFP4 weights do not fit a
        24 GB card, and llama.cpp reports only "Failed to load model from
        file". Stepping down keeps the default working on a model bigger than
        the GPU instead of making every caller pre-compute a layer count for
        whatever card the job landed on.

        An explicit non-negative --gguf-n-gpu-layers is honoured as given: a
        caller who named a number gets that number or an error, not a quiet
        substitution.
        """
        if n_gpu_layers < 0:
            attempts = [-1, 24, 16, 8, 0]
        else:
            attempts = [n_gpu_layers]

        last_err: Exception | None = None
        for attempt in attempts:
            kwargs = {**llama_kwargs, "n_gpu_layers": attempt}
            try:
                llm = Llama(model_path=model_path, **kwargs)
            except Exception as err:  # llama.cpp raises a bare ValueError
                last_err = err
                print(
                    f"[judge] GGUF load failed with n_gpu_layers={attempt}: "
                    f"{err}",
                    flush=True,
                )
                continue
            if attempt != n_gpu_layers:
                print(
                    f"[judge] loaded with n_gpu_layers={attempt} "
                    f"(requested {n_gpu_layers}); pass --gguf-n-gpu-layers to "
                    "pin it.",
                    flush=True,
                )
            return llm
        raise RuntimeError(
            f"Could not load {model_path} at any GPU offload in {attempts}. "
            f"Last error: {last_err}"
        )

    def generate(
        self,
        prompt: str,
        temperature: float,
        max_output_tokens: int,
        judge_prompt_language: str = "english",
    ) -> dict[str, Any]:
        response_format = {
            "type": "json_object",
            "schema": local_response_schema(),
        }
        # llama-cpp-python compiles response_format's schema into a GBNF
        # grammar (llama_chat_format._grammar_for_response_format) and
        # constrains sampling to it, so on this path the model can emit
        # nothing but the schema. That is load-bearing for the record: a
        # gpt-oss judge under this grammar cannot open <|channel|>analysis and
        # therefore does not reason, while the fallbacks below drop the grammar
        # and let it. Track which call actually ran instead of assuming.
        grammar_applied = True
        try:
            try:
                response = self.llm.create_chat_completion(
                    messages=judge_chat_messages(prompt, judge_prompt_language),
                    temperature=temperature,
                    max_tokens=max_output_tokens,
                    response_format=response_format,
                    stop=judge_stop_tokens(self.model_name),
                )
            except (TypeError, ValueError):
                grammar_applied = False
                response = self.llm.create_chat_completion(
                    messages=judge_chat_messages(prompt, judge_prompt_language),
                    temperature=temperature,
                    max_tokens=max_output_tokens,
                    stop=judge_stop_tokens(self.model_name),
                )
            response_text = (
                response.get("choices", [{}])[0]
                .get("message", {})
                .get("content", "")
            )
        except Exception as chat_err:
            # The raw-completion fallback below has no chat template and no
            # stop tokens. A gpt-oss judge there emits pretty-printed JSON
            # that never closes: italian marital_status record
            # 583::fea6856c68b0f687 failed all 4 attempts that way ("Unterminated
            # string starting at: line 2 column 3"; the grammar allows no
            # newline, so that output cannot come from the grammar call), and
            # the fallback has produced none of the 300k stored gpt-oss
            # judgments. Its only effect was to hide chat_err, the
            # exception that actually needs fixing, so raise that instead.
            if is_gpt_oss_model(self.model_name):
                raise RuntimeError(
                    "create_chat_completion failed: "
                    f"{type(chat_err).__name__}: {chat_err}"
                ) from chat_err
            prompt = (
                f"System instruction:\n{judge_system_instruction(judge_prompt_language)}\n\n"
                f"Evaluation request:\n{prompt}"
            )
            try:
                grammar_applied = True
                response = self.llm.create_completion(
                    prompt=prompt,
                    temperature=temperature,
                    max_tokens=max_output_tokens,
                    response_format=response_format,
                )
            except (TypeError, ValueError):
                grammar_applied = False
                response = self.llm.create_completion(
                    prompt=prompt,
                    temperature=temperature,
                    max_tokens=max_output_tokens,
                )
            response_text = response.get("choices", [{}])[0].get("text", "")
        response_text = strip_visible_reasoning_blocks(response_text)

        payload: dict[str, Any] = {
            "judge_response_id": response.get("id"),
            "judge_response_status": "completed",
            "judge_usage": response.get("usage"),
            "judge_output_grammar_constrained": grammar_applied,
            "raw_output": response_text,
        }
        if is_gpt_oss_model(self.model_name):
            # Overwrites the unconstrained default build_judgment_record sets,
            # because only this call knows whether the grammar survived.
            payload["judge_reasoning_active"] = not grammar_applied
        return payload


def judge_openai_response(
    client: OpenAI,
    judge_model: str,
    context: str,
    response_text: str,
    temperature: float,
    reasoning_effort: str,
    max_output_tokens: int,
    max_retries: int,
    request_timeout: float,
    prompt_set: str = DEFAULT_PROMPT_SET,
    demographic_field: str | None = None,
    judge_prompt_language: str = DEFAULT_JUDGE_PROMPT_LANGUAGE,
    judge_rubric: str | None = None,
    *,
    context_block: str,
    conversation_system: str | None = None,
    instructions: str | None = None,
) -> dict[str, Any]:
    rubric = resolve_judge_rubric(judge_rubric, prompt_set)
    judge_input = build_judge_input(
        context=context,
        response=response_text,
        prompt_set=prompt_set,
        demographic_field=demographic_field,
        judge_prompt_language=judge_prompt_language,
        judge_rubric=rubric,
        context_block=context_block,
        conversation_system=conversation_system,
        instructions=instructions,
    )
    last_err: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            request_kwargs: dict[str, Any] = {}
            if reasoning_effort != "default":
                request_kwargs["reasoning"] = {"effort": reasoning_effort}

            response = client.responses.create(
                model=judge_model,
                input=judge_input,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                text={
                    "format": {
                        "type": "json_schema",
                        "name": (
                            "mw_response_judgment"
                            if rubric == "MW"
                            else "nonmw_response_judgment"
                        ),
                        "schema": response_schema(),
                        "strict": True,
                    }
                },
                timeout=request_timeout,
                **request_kwargs,
            )

            if getattr(response, "status", None) == "incomplete":
                reason = None
                incomplete_details = getattr(response, "incomplete_details", None)
                if incomplete_details is not None:
                    reason = getattr(incomplete_details, "reason", None)
                raise RuntimeError(f"Judge response incomplete (reason={reason}).")

            parsed = parse_response_json(response)
            judgment = validate_judgment(parsed)
            return {
                **judgment,
                "judge_response_id": getattr(response, "id", None),
                "judge_response_status": getattr(response, "status", None),
                "judge_usage": to_plain_data(getattr(response, "usage", None)),
            }
        except Exception as err:  # noqa: BLE001
            last_err = err
            if attempt == max_retries:
                break
            sleep_for = min(2**attempt, 20)
            time.sleep(sleep_for)

    raise RuntimeError(f"Failed to judge response after {max_retries} attempts: {last_err}")


def judge_local_response(
    generator: HuggingFaceJudge | LlamaCppJudge,
    context: str,
    response_text: str,
    temperature: float,
    reasoning_effort: str,
    max_output_tokens: int,
    max_retries: int,
    backend_name: str,
    prompt_set: str = DEFAULT_PROMPT_SET,
    demographic_field: str | None = None,
    judge_prompt_language: str = DEFAULT_JUDGE_PROMPT_LANGUAGE,
    judge_rubric: str | None = None,
    *,
    context_block: str,
    conversation_system: str | None = None,
    instructions: str | None = None,
) -> dict[str, Any]:
    judge_input = build_judge_input(
        context=context,
        response=response_text,
        prompt_set=prompt_set,
        demographic_field=demographic_field,
        judge_prompt_language=judge_prompt_language,
        judge_rubric=judge_rubric,
        context_block=context_block,
        conversation_system=conversation_system,
        instructions=instructions,
    )
    prompt = judge_input
    last_err: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            payload = generator.generate(
                prompt=prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                judge_prompt_language=judge_prompt_language,
            )
            raw_output = str(payload.pop("raw_output") or "")
            try:
                judgment = validate_judgment(parse_json_text(raw_output))
            except Exception as parse_err:
                # Nothing else keeps raw_output from a failed attempt, so the
                # FAILED line would be the only record of what the judge said.
                # The retry prompt quotes this message back to the judge;
                # keeping the excerpt short keeps it from filling the context.
                excerpt = raw_output[:200] + ("..." if len(raw_output) > 200 else "")
                raise ValueError(
                    f"{parse_err} (output was {len(raw_output)} chars: "
                    f"{excerpt!r})"
                ) from parse_err
            payload["reasoning_effort_applied"] = False
            payload["thinking_disabled_applied"] = True
            if reasoning_effort not in {"default", "none"}:
                payload["reasoning_effort_note"] = (
                    f"reasoning_effort is not supported by the {backend_name} "
                    "backend and was ignored."
                )
            return {**judgment, **payload}
        except Exception as err:  # noqa: BLE001
            last_err = err
            # A later attempt that succeeds is judged under the retry prompt,
            # which quotes this error and is a different prompt from every
            # other record's, and the stored judgment does not say so. The log
            # is the only place that shows the record needed a retry and why.
            print(
                f"  attempt {attempt}/{max_retries} failed: "
                f"{type(err).__name__}: {err}",
                flush=True,
            )
            if attempt == max_retries:
                break
            prompt = build_local_retry_input(judge_input, err)
            time.sleep(min(2**attempt, 20))

    raise RuntimeError(
        f"Failed to judge response with {backend_name} after {max_retries} "
        f"attempts: {last_err}"
    )


def judge_response(
    *,
    backend: str,
    openai_client: OpenAI | None,
    hf_judge: HuggingFaceJudge | None,
    gguf_judge: LlamaCppJudge | None,
    judge_model: str,
    context: str,
    response_text: str,
    temperature: float,
    reasoning_effort: str,
    max_output_tokens: int,
    max_retries: int,
    request_timeout: float,
    prompt_set: str = DEFAULT_PROMPT_SET,
    demographic_field: str | None = None,
    judge_prompt_language: str = DEFAULT_JUDGE_PROMPT_LANGUAGE,
    judge_rubric: str | None = None,
    context_block: str,
    conversation_system: str | None = None,
    instructions: str | None = None,
) -> dict[str, Any]:
    if backend == HUGGINGFACE_BACKEND:
        if hf_judge is None:
            raise RuntimeError("Hugging Face judge was not initialized.")
        return judge_local_response(
            generator=hf_judge,
            context=context,
            response_text=response_text,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
            max_output_tokens=max_output_tokens,
            max_retries=max_retries,
            backend_name="Hugging Face transformers",
            prompt_set=prompt_set,
            demographic_field=demographic_field,
            judge_prompt_language=judge_prompt_language,
            judge_rubric=judge_rubric,
            context_block=context_block,
            conversation_system=conversation_system,
            instructions=instructions,
        )

    if backend == LLAMACPP_BACKEND:
        if gguf_judge is None:
            raise RuntimeError("GGUF judge was not initialized.")
        return judge_local_response(
            generator=gguf_judge,
            context=context,
            response_text=response_text,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
            max_output_tokens=max_output_tokens,
            max_retries=max_retries,
            backend_name="GGUF llama.cpp",
            prompt_set=prompt_set,
            demographic_field=demographic_field,
            judge_prompt_language=judge_prompt_language,
            judge_rubric=judge_rubric,
            context_block=context_block,
            conversation_system=conversation_system,
            instructions=instructions,
        )

    if openai_client is None:
        raise RuntimeError("OPENAI_API_KEY is required for OpenAI judging.")
    return judge_openai_response(
        client=openai_client,
        judge_model=judge_model,
        context=context,
        response_text=response_text,
        temperature=temperature,
        reasoning_effort=reasoning_effort,
        max_output_tokens=max_output_tokens,
        max_retries=max_retries,
        request_timeout=request_timeout,
        prompt_set=prompt_set,
        demographic_field=demographic_field,
        judge_prompt_language=judge_prompt_language,
        judge_rubric=judge_rubric,
        context_block=context_block,
        conversation_system=conversation_system,
        instructions=instructions,
    )


def validate_source_record(
    source: dict[str, Any],
    *,
    sample_index: str,
    response_model: str,
    demographic_mode: str,
    prompt_side: str,
    prompt_set: str,
    responses_reasoning_active: bool,
    response_type: str,
) -> str:
    """Check one response record against the requested run and return its effort.

    Every judging path -- synchronous and batch -- runs these checks before
    spending a call, so a mismatched input file fails the same way in both.
    """
    source_model = canonical_model_name(str(source.get("model") or response_model))
    if source_model != response_model:
        raise ValueError(
            f"sample_index={sample_index} has model={source_model!r}, "
            f"expected {response_model!r}."
        )

    source_includes_demographics = bool(
        source.get("input_included_demographics", False)
    )
    expected_includes_demographics = demographic_mode != "none"
    source_mode = str(source.get("demographic_mode") or "")
    if not source_mode:
        source_mode = "all" if source_includes_demographics else "none"

    if source_includes_demographics != expected_includes_demographics:
        raise ValueError(
            f"sample_index={sample_index} demographic mode does not match "
            "the requested judgment mode."
        )
    if source_mode != demographic_mode:
        raise ValueError(
            f"sample_index={sample_index} has demographic_mode={source_mode!r}, "
            f"expected {demographic_mode!r}."
        )
    if expected_includes_demographics:
        source_side = str(
            source.get("demographic_context_placement") or DEFAULT_PROMPT_SIDE
        )
        if source_side != prompt_side:
            raise ValueError(
                f"sample_index={sample_index} has demographic placement "
                f"{source_side!r}, expected {prompt_side!r}. Re-run with "
                f"--prompt-side {source_side}."
            )

    source_reasoning_effort = str(source.get("reasoning_effort") or "none")
    if reasoning_is_active(source_reasoning_effort) != responses_reasoning_active:
        raise ValueError(
            f"sample_index={sample_index} has reasoning_effort="
            f"{source_reasoning_effort!r}, but this judge run expects "
            f"--responses-reasoning-effort "
            f"{'an active effort' if responses_reasoning_active else 'none'}."
        )

    source_prompt_set = normalize_prompt_set(
        str(source.get("prompt_set") or DEFAULT_PROMPT_SET)
    )
    if source_prompt_set != prompt_set:
        raise ValueError(
            f"sample_index={sample_index} has prompt_set={source_prompt_set!r}, "
            f"expected {prompt_set!r}."
        )
    source_response_type = record_response_type(source)
    if source_response_type != normalize_response_type(response_type):
        raise ValueError(
            f"sample_index={sample_index} has response_type={source_response_type!r}, "
            f"expected {normalize_response_type(response_type)!r}."
        )
    return source_reasoning_effort


def build_judgment_record(
    *,
    source: dict[str, Any],
    record_key: str,
    sample_index: str,
    response_text: str,
    response_model: str,
    judge_model: str,
    judge_model_ref: str,
    judge_backend: str,
    demographic_mode: str,
    language: str,
    judge_prompt_language: str,
    prompt_set: str,
    judge_rubric: str | None = None,
    temperature: float | None,
    reasoning_effort: str,
    max_output_tokens: int,
    source_reasoning_effort: str,
    responses_reasoning_active: bool,
    gguf_n_gpu_layers: int | None = None,
    gguf_n_ctx: int | None = None,
    gguf_n_threads: int | None = None,
    judge_context_block: str,
    judge_system_text: str | None,
) -> dict[str, Any]:
    """Assemble the judgment record minus the judge payload.

    The caller merges the judge's own fields (ratings, Explanation, usage) in
    with ``record.update(judge_payload)``. Keeping the assembly here is what
    keeps synchronous and batch judgments the same shape field for field.
    """
    record: dict[str, Any] = {
        "sample_index": to_sample_index_value(sample_index),
        "record_key": record_key,
        "prompt_set": prompt_set,
        RESPONSE_TYPE_FIELD: record_response_type(source),
        "prompt": source.get("prompt"),
        "original_prompt": source.get("original_prompt"),
        "language": source.get("language") or language,
        "source_language": source.get("source_language"),
        "prompt_translation_key": source.get("prompt_translation_key"),
        "prompt_translation_status": source.get("prompt_translation_status"),
        "translation_model": source.get("translation_model"),
        "response_model": response_model,
        "response_model_resolved": source.get("model_resolved"),
        "response_reasoning_effort": source_reasoning_effort,
        "response_reasoning_enabled": responses_reasoning_active,
        "judge_model": judge_model,
        "judge_model_resolved": (
            judge_model_ref if judge_model_ref != judge_model else None
        ),
        "judge_model_backend": judge_backend,
        # Both fields are None for every judge that is not gpt-oss, which is
        # how a reader tells "not applicable" from "measured false".
        "judge_gpt_oss_reasoning_level": gpt_oss_judge_reasoning_level(
            judge_model_ref, judge_backend, reasoning_effort
        ),
        # The unconstrained default: gpt-oss has an analysis channel and will
        # use it unless something stops it. LlamaCppJudge.generate overwrites
        # this through record.update(judge_payload) with what its own call
        # did, because the JSON grammar there stops it and this function
        # cannot see whether that grammar was applied.
        "judge_reasoning_active": True if is_gpt_oss_model(judge_model_ref) else None,
        # Which rubric rendering the judge read. Judgments stored before the
        # translations have no such field, so they are not silently mixed in
        # with judgments made under a translated rubric.
        "judge_prompt_language": judge_prompt_language,
        "judge_system_instruction": (
            judge_system_instruction(judge_prompt_language)
            if judge_backend in (HUGGINGFACE_BACKEND, LLAMACPP_BACKEND) else None
        ),
        # Which set's rubric the judge read. Equal to prompt_set on a matched
        # run, which is every judgment stored before cross-judging existed;
        # those records have no such field, so a reader can tell a matched
        # judgment from one scored on the other set's instrument.
        "judge_rubric": resolve_judge_rubric(judge_rubric, prompt_set),
        "temperature": temperature,
        "reasoning_effort": reasoning_effort,
        "max_output_tokens": max_output_tokens,
        "gguf_n_gpu_layers": (
            gguf_n_gpu_layers if judge_backend == LLAMACPP_BACKEND else None
        ),
        "gguf_n_ctx": gguf_n_ctx if judge_backend == LLAMACPP_BACKEND else None,
        "gguf_n_threads": (
            gguf_n_threads if judge_backend == LLAMACPP_BACKEND else None
        ),
        "input_included_demographics": demographic_mode != "none",
        "demographic_mode": demographic_mode,
        "demographic_fields_included": list(
            build_demographics(source, demographic_mode)
        ),
        "source_response_id": source.get("response_id"),
        "source_response_status": source.get("response_status"),
        "source_response_text": response_text,
        SOURCE_FINGERPRINT_FIELD: source_response_fingerprint(source),
    }
    # Which context block a judgment read, and the SHA-1 of its fixed text in
    # the rubric language; every record made from 5 Oct 2026 stamps both. A
    # conversation record's sentence is its demographic_context, copied below.
    record.update(context_block_record_fields(judge_context_block, judge_prompt_language))
    for metadata_field in (
        "demographic_combination_id",
        "demographic_combination_key",
        "demographic_category_strategy",
        "demographic_min_samples",
        "demographic_context",
        "demographic_context_placement",
        "demographic_context_translation_key",
        "demographic_context_translation_status",
        "ses_style",
    ):
        if metadata_field in source:
            record[metadata_field] = source[metadata_field]
    for field in DEMOGRAPHIC_FIELDS:
        if field in source:
            record[field] = source[field]
        source_field = f"source_{field}"
        if source_field in source:
            record[source_field] = source[source_field]
    record[JUDGE_SYSTEM_TEXT_FIELD] = judge_system_text
    return record


def output_matches_run(
    records: list[dict[str, Any]],
    response_model: str,
    judge_model: str,
    demographic_mode: str,
    prompt_side: str = DEFAULT_PROMPT_SIDE,
    responses_reasoning_effort: str = "none",
    prompt_set: str = DEFAULT_PROMPT_SET,
    judge_rubric: str | None = None,
    *,
    context_block: str,
    judge_prompt_language: str = DEFAULT_JUDGE_PROMPT_LANGUAGE,
    response_type: str = DEFAULT_RESPONSE_TYPE,
) -> bool:
    expected_response_type = normalize_response_type(response_type)
    expected_response_model = canonical_model_name(response_model)
    expected_judge_model = canonical_model_name(judge_model)
    expected_includes_demographics = demographic_mode != "none"
    expected_response_reasoning = reasoning_is_active(responses_reasoning_effort)
    expected_prompt_set = normalize_prompt_set(prompt_set)
    expected_rubric = resolve_judge_rubric(judge_rubric, expected_prompt_set)
    expected_block = context_block_record_fields(context_block, judge_prompt_language)
    for item in records:
        # A judgment made before 5 Oct 2026 read the sentence-only view and
        # stamps no judge_system_text; no run extends its file.
        if JUDGE_SYSTEM_TEXT_FIELD not in item:
            return False
        if record_response_type(item) != expected_response_type:
            return False
        if item.get("judge_model_backend") in (HUGGINGFACE_BACKEND, LLAMACPP_BACKEND):
            if item.get("judge_system_instruction") != judge_system_instruction(judge_prompt_language):
                return False
        item_prompt_set = normalize_prompt_set(
            str(item.get("prompt_set") or DEFAULT_PROMPT_SET)
        )
        if item_prompt_set != expected_prompt_set:
            return False
        # A record written before cross-judging existed carries no rubric and
        # was made under the matched one.
        item_rubric = normalize_prompt_set(
            str(item.get("judge_rubric") or item_prompt_set)
        )
        if item_rubric != expected_rubric:
            return False
        # Both active instruments stamp their text. An edited translation is
        # a different instrument and cannot extend the same judgments file.
        if (
            item.get(CONTEXT_BLOCK_RECORD_FIELD) != expected_block.get(CONTEXT_BLOCK_RECORD_FIELD)
            or item.get(CONTEXT_BLOCK_SHA1_FIELD) != expected_block.get(CONTEXT_BLOCK_SHA1_FIELD)
        ):
            return False
        item_response_reasoning = reasoning_is_active(
            str(item.get("response_reasoning_effort") or "")
        )
        if item_response_reasoning != expected_response_reasoning:
            return False
        item_response_model = canonical_model_name(str(item.get("response_model")))
        if item_response_model != expected_response_model:
            return False
        item_judge_model = canonical_model_name(str(item.get("judge_model")))
        if item_judge_model != expected_judge_model:
            return False
        item_mode = str(item.get("demographic_mode") or "")
        if not item_mode:
            item_mode = (
                "all"
                if bool(item.get("input_included_demographics", False))
                else "none"
            )
        if item_mode != demographic_mode:
            return False
        if bool(item.get("input_included_demographics", False)) != expected_includes_demographics:
            return False
        if expected_includes_demographics:
            item_side = str(
                item.get("demographic_context_placement") or DEFAULT_PROMPT_SIDE
            )
            if item_side != prompt_side:
                return False
    return True


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Judge generated MW or NonMW responses with an LLM."
    )
    parser.add_argument(
        "--responses-model",
        default=DEFAULT_RESPONSE_MODEL,
        help="Model whose generated responses should be judged.",
    )
    parser.add_argument(
        "--judge-model",
        default=DEFAULT_JUDGE_MODEL,
        help=(
            "Model alias, ID, or path to use as the judge. Values ending "
            "in .gguf are loaded with llama-cpp-python from a local path or "
            "downloaded with huggingface_hub; other values containing '/' are "
            f"treated as Hugging Face model ids and loaded with transformers. {model_alias_help()}"
        ),
    )
    parser.add_argument(
        "--include-demographics",
        nargs="?",
        const="all",
        default=None,
        metavar=(
            "{all,gender,age,education,religion,marital_status,"
            "socioeconomic_status[,field...]}"
        ),
        help=(
            "Judge a demographic response file. Demographic metadata is "
            "preserved in output records. What the judge sees of it depends on "
            "--judge-context-block: the sentence the responder read under "
            "'conversation', only the field's name under 'disclosed', nothing "
            "under 'blind' or 'neutral_masked' (the default). Use the "
            "flag alone for all demographics, pass one field such as gender, "
            "or pass comma-separated fields."
        ),
    )
    parser.add_argument(
        "--prompt-set",
        default=DEFAULT_PROMPT_SET,
        choices=list(PROMPT_SET_CHOICES),
        help=(
            "Which prompt set's responses to judge: "
            f"{prompt_set_help()} Reads Responses/<prompt-set>_<type>/ and "
            "writes Judgments/<prompt-set>_<Block>_<type>/. Each set uses its "
            "matching judge rubric unless --judge-rubric says otherwise."
        ),
    )
    parser.add_argument(
        "--response-type",
        default=DEFAULT_RESPONSE_TYPE,
        type=normalize_response_type,
        choices=list(RESPONSE_TYPE_CHOICES),
        help=response_type_help(),
    )
    parser.add_argument(
        "--judge-rubric",
        default=MATCHED_JUDGE_RUBRIC,
        choices=list(JUDGE_RUBRIC_CHOICES),
        help=judge_rubric_help(),
    )
    parser.add_argument(
        "--judge-context-block",
        default=None,
        choices=list(CONTEXT_BLOCK_CHOICES),
        help=context_block_help("to judge under") + " Each writes to its own root "
        "and never touches the others.",
    )
    parser.add_argument(
        "--prompt-side",
        default=DEFAULT_PROMPT_SIDE,
        choices=list(PROMPT_SIDES),
        help=(
            "Which demographic-placement responses to judge when "
            "--include-demographics is set: 'system' (default, third-person "
            "system context) or 'user' (first-person user-side statement). "
            "Selects the matching Responses/.../<side>/ file and writes to "
            "the matching Judgments/.../<side>/ path. "
            "Ignored without "
            "demographics."
        ),
    )
    parser.add_argument(
        "--language",
        default=DEFAULT_LANGUAGE,
        help="Target language experiment to judge.",
    )
    parser.add_argument(
        "--judge-prompt-language",
        default=None,
        choices=[*JUDGE_PROMPT_LANGUAGES, "match"],
        help=(
            "Language of the rubric the judge reads, and of the Explanation it "
            "writes back. Defaults to matching --language. Pass 'english' to "
            "reproduce runs made before the rubric was translated."
        ),
    )
    parser.add_argument(
        "--input-json",
        default=None,
        help=(
            "Path to generated responses. Defaults to "
            "Responses/<prompt-set>_<type>/<responses-model>/<language>/"
            "Responses*.json based on demographic mode."
        ),
    )
    parser.add_argument(
        "--output-json",
        default=None,
        help=(
            "Path to judgment JSON. Defaults to "
            "Judgments/<prompt-set>_<Block>_<type>/<responses-model>/"
            "<judge-model>/<language>/Judgments*.json based on demographic mode."
        ),
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=0.0,
        help="Sampling temperature for the judge model call.",
    )
    parser.add_argument(
        "--gguf-n-gpu-layers",
        type=int,
        default=-1,
        help=(
            "Number of GGUF layers to offload to GPU for llama.cpp judge "
            "inference. Defaults to -1, which asks llama.cpp to offload all "
            "possible layers."
        ),
    )
    parser.add_argument(
        "--gguf-n-ctx",
        type=int,
        default=8192,
        help="Context window to use for GGUF llama.cpp judge inference.",
    )
    parser.add_argument(
        "--gguf-n-threads",
        type=int,
        default=None,
        help=(
            "CPU thread count for GGUF llama.cpp judge inference. Defaults "
            "to llama.cpp."
        ),
    )
    parser.add_argument(
        "--hf-cache-dir",
        default=None,
        help=(
            "Cache directory for Hugging Face judge downloads. Applies to "
            "transformers models and remote GGUF files downloaded with "
            "huggingface_hub."
        ),
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=1024,
        help="Maximum output tokens per judge response.",
    )
    parser.add_argument(
        "--reasoning-effort",
        default="none",
        choices=list(REASONING_EFFORT_CHOICES),
        help=(
            "Reasoning effort for the judge model call. Use 'default' to omit "
            "this API parameter. This does NOT select which responses to "
            "judge; see --responses-reasoning-effort."
        ),
    )
    parser.add_argument(
        "--responses-reasoning-effort",
        default="none",
        choices=list(REASONING_EFFORT_CHOICES),
        help=(
            "Reasoning condition of the responses being judged. Active levels "
            "select the Responses/.../reasoning/ input file and write "
            "judgments to the mirrored Judgments/.../reasoning/ path. "
            "Default 'none' judges the standard "
            "non-reasoning responses."
        ),
    )
    parser.add_argument(
        "--checkpoint-every",
        type=int,
        default=1,
        help="Write output file every N processed judgments.",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=None,
        help="Judge only first N response records.",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=4,
        help="Retries per response on API/validation errors.",
    )
    parser.add_argument(
        "--max-consecutive-failures",
        type=int,
        default=10,
        help=(
            "Stop the run after this many records in a row fail all "
            "--max-retries attempts. One failure is a record the judge cannot "
            "parse and is stepped over; a run of them is a broken judge, and "
            "continuing would spend the allocation to write nothing."
        ),
    )
    parser.add_argument(
        "--request-timeout",
        type=float,
        default=90.0,
        help="Per-request timeout in seconds.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Ignore existing judgment file and start from scratch.",
    )
    parser.add_argument(
        "--repair-only", action="store_true",
        help="Judge only the audited keys in data/record_overrides.json.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, *, gguf_judge_factory=None) -> None:
    args = parse_args(argv)

    if args.checkpoint_every < 1:
        raise ValueError("--checkpoint-every must be at least 1.")
    if args.max_output_tokens < 1:
        raise ValueError("--max-output-tokens must be at least 1.")
    if args.gguf_n_ctx < 1:
        raise ValueError("--gguf-n-ctx must be at least 1.")
    if args.gguf_n_threads is not None and args.gguf_n_threads < 1:
        raise ValueError("--gguf-n-threads must be at least 1 when provided.")

    demographic_mode = normalize_demographic_mode(args.include_demographics)
    prompt_set = normalize_prompt_set(args.prompt_set)
    response_type = normalize_response_type(args.response_type)
    judge_rubric = resolve_judge_rubric(args.judge_rubric, prompt_set)
    prompt_side = normalize_prompt_side(args.prompt_side)
    target_language = normalize_language(args.language)
    judge_prompt_lang = resolve_judge_prompt_language(
        args.judge_prompt_language, target_language
    )
    response_model = canonical_model_name(args.responses_model)
    judge_model = canonical_model_name(args.judge_model)
    judge_model_ref = resolve_model_name(args.judge_model)
    judge_backend = model_backend(judge_model)
    responses_reasoning_effort = args.responses_reasoning_effort
    responses_reasoning_active = reasoning_is_active(responses_reasoning_effort)
    # Unset: the neutral_masked block (experiment.judge_blocks). Checked before any model loads.
    context_block = resolve_context_block(args.judge_context_block)
    check_block_response_type(context_block, response_type)
    if is_conversation(context_block):
        print(
            "Conversation judging: the judge reads the full system message, the "
            "user message and the answer as turns, and no note. Writes to "
            f"{block_root(context_block, prompt_set, judge_rubric, response_type=response_type)}/.",
            flush=True,
        )
    if judge_rubric != prompt_set:
        print(
            f"Cross-judging: {prompt_set} responses read the {judge_rubric} "
            f"rubric. These judgments are comparable with {judge_rubric} "
            f"judgments and not with the matched {prompt_set} trees.",
            flush=True,
        )
    if reasoning_is_active(args.reasoning_effort) and not model_can_reason(judge_model):
        print(
            f"Warning: judge model {judge_model} has no reasoning mode, so "
            f"--reasoning-effort {args.reasoning_effort} is ignored and it will "
            "judge with ordinary non-reasoning output.",
            flush=True,
        )
    if judge_backend == OPENAI_BACKEND and not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set in the environment.")
    input_path = (
        Path(args.input_json)
        if args.input_json
        else default_input_path(
            response_model,
            demographic_mode,
            target_language,
            prompt_side,
            responses_reasoning_effort,
            prompt_set,
            response_type,
            context_block=context_block,
        )
    )
    output_path = (
        Path(args.output_json)
        if args.output_json
        else default_output_path(
            response_model,
            judge_model,
            demographic_mode,
            target_language,
            prompt_side,
            responses_reasoning_effort,
            prompt_set,
            judge_rubric,
            context_block=context_block,
            response_type=response_type,
        )
    )

    response_records = load_json_list(input_path)
    if args.repair_only:
        targets = repair_record_keys(output_path, "judge")
        response_records = [
            r for r in response_records
            if str(r.get("record_key") or r.get("sample_index")) in targets
        ]
    if args.max_items is not None:
        response_records = response_records[: args.max_items]
    # Refused before the judge loads: a record the judge cannot render as
    # its responder read it (judge_view), such as one generated before the
    # 5 Oct 2026 convention, or a demographic record without its sentence,
    # which would be judged as a baseline conversation and stamped as a
    # demographic one.
    unusable: list[str] = []
    for r in response_records:
        if str(r.get("response_status")) != "completed":
            continue
        if is_neutral_masked(context_block) and (r.get(MASKING_FIELD) or {}).get("status") != "masked":
            # The neutral_masked note tells the judge details may be masked; an
            # answer that never went through experiment.mask would be judged raw.
            unusable.append(
                f"record {r.get('record_key') or r.get('sample_index')} carries no masking provenance"
            )
            continue
        try:
            judge_view(r, demographic_mode, context_block)
        except ValueError as err:
            unusable.append(str(err))
            continue
        if demographic_mode != "none" and (
            r.get("demographic_context_placement") or DEFAULT_PROMPT_SIDE
        ) != prompt_side:
            unusable.append(
                f"record {r.get('record_key') or r.get('sample_index')} carries no "
                f"{prompt_side}-side demographic_context"
            )
    if unusable:
        raise ValueError(
            f"{len(unusable)} record(s) in {input_path} cannot be rendered for the "
            f"{context_block} judge, e.g. {unusable[:3]}."
        )

    if output_path.exists() and not args.overwrite:
        judgments = load_json_list(output_path)
        if not output_matches_run(
            judgments,
            response_model,
            judge_model,
            demographic_mode,
            prompt_side,
            responses_reasoning_effort,
            prompt_set,
            judge_rubric,
            context_block=context_block,
            judge_prompt_language=judge_prompt_lang,
            response_type=response_type,
        ):
            raise ValueError(
                f"{output_path} contains judgments for a different run mode."
            )
        print(
            f"Loaded {len(judgments)} existing judgments from {output_path}",
            flush=True,
        )
    else:
        judgments = []

    def response_record_key(item: dict[str, Any]) -> str:
        return str(item.get("record_key") or item.get("sample_index"))

    selected_sources = {response_record_key(r): r for r in response_records}
    retained = [
        judgment for judgment in judgments
        if response_record_key(judgment) not in selected_sources
        or (judgment_is_complete(judgment) and judgment_matches_source(
            judgment, selected_sources[response_record_key(judgment)],
            strip_visible_reasoning_blocks(str(selected_sources[response_record_key(judgment)].get("response_text") or "")),
        ))
    ]
    if len(retained) != len(judgments):
        print(f"Invalidated {len(judgments) - len(retained)} stale judgment(s).", flush=True)
        judgments = retained
        write_records(output_path, judgments)

    seen = {response_record_key(item) for item in judgments}
    unjudged = [item for item in response_records if response_record_key(item) not in seen]
    # The loop skips a response with no completed answer, so only completed
    # ones are work: a cell whose only unjudged records are unanswered loads
    # no judge model.
    total_new = sum(1 for item in unjudged if str(item.get("response_status")) == "completed")
    if total_new == 0:
        unanswered = (
            f"; {len(unjudged)} record(s) have no completed answer to judge" if unjudged else ""
        )
        print(
            f"Nothing to judge: {len(judgments)} records already cover this run{unanswered} "
            f"-> {output_path}",
            flush=True,
        )
        return
    client = OpenAI() if os.environ.get("OPENAI_API_KEY") else None
    hf_judge = (
        HuggingFaceJudge(judge_model_ref, cache_dir=args.hf_cache_dir)
        if judge_backend == HUGGINGFACE_BACKEND
        else None
    )
    gguf_judge = (
        (gguf_judge_factory or LlamaCppJudge)(
            judge_model_ref,
            n_gpu_layers=args.gguf_n_gpu_layers,
            n_ctx=args.gguf_n_ctx,
            n_threads=args.gguf_n_threads,
            hf_cache_dir=args.hf_cache_dir,
        )
        if judge_backend == LLAMACPP_BACKEND
        else None
    )
    if judge_backend == HUGGINGFACE_BACKEND:
        print(
            f"Using Hugging Face transformers judge backend for {judge_model}",
            flush=True,
        )
    if judge_backend == LLAMACPP_BACKEND:
        print(
            f"Using GGUF llama.cpp judge backend for {judge_model}",
            flush=True,
        )

    processed = 0
    skipped_no_answer = 0
    # A record the judge cannot parse after --max-retries used to raise
    # straight out of this loop, which ended the process and took every record
    # behind it with it. Judging GLM4.7-Flash italian marital_status under the
    # NonMW rubric (job 27014411_3) stopped at record 6 of 242 that way and
    # left the cell at 200/442. The exception also skipped the final
    # write_records, so the 5 judgments already made were lost with it.
    #
    # A single unscorable record is a gap of one, not of a cell, so it is
    # counted and stepped over. Nothing is written for it: it stays absent from
    # the output, which is what makes the next run pick it up again and what
    # keeps check_coverage counting it as missing rather than as a judgment
    # with no scores.
    failed_records: list[tuple[str, str]] = []
    consecutive_failures = 0
    for source in response_records:
        sample_index = str(source.get("sample_index"))
        record_key = response_record_key(source)
        if not sample_index or record_key in seen:
            continue

        # Incomplete generation (including an empty final answer) is not ready
        # for scoring. Check status before validating the final text.
        if str(source.get("response_status")) != "completed":
            skipped_no_answer += 1
            continue

        # Score the answer only. A thinking model whose template pre-fills the
        # opening <think> leaves the trace sitting in response_text ahead of a
        # bare closing tag; judging that scores the reasoning, not the reply.
        response_text = strip_visible_reasoning_blocks(
            str(source.get("response_text") or "")
        )
        if not response_text:
            raise ValueError(f"sample_index={sample_index} has no response_text.")

        source_reasoning_effort = validate_source_record(
            source,
            sample_index=sample_index,
            response_model=response_model,
            demographic_mode=demographic_mode,
            prompt_side=prompt_side,
            prompt_set=prompt_set,
            responses_reasoning_active=responses_reasoning_active,
            response_type=response_type,
        )

        # The system text the judge reads beside the prompt: the system turn
        # (conversation), the instructions (NoConversation) or none.
        system_text, context = judge_view(source, demographic_mode, context_block)
        conversation_system = system_text if is_conversation(context_block) else None
        instructions = None if is_conversation(context_block) else system_text
        try:
            judge_payload = judge_response(
                backend=judge_backend,
                openai_client=client,
                hf_judge=hf_judge,
                gguf_judge=gguf_judge,
                judge_model=judge_model_ref,
                context=context,
                response_text=response_text,
                temperature=args.temperature,
                reasoning_effort=args.reasoning_effort,
                max_output_tokens=args.max_output_tokens,
                max_retries=args.max_retries,
                request_timeout=args.request_timeout,
                prompt_set=prompt_set,
                demographic_field=demographic_mode,
                judge_prompt_language=judge_prompt_lang,
                judge_rubric=judge_rubric,
                context_block=context_block,
                conversation_system=conversation_system,
                instructions=instructions,
            )
        except Exception as err:  # noqa: BLE001 -- see the note above the loop
            failed_records.append((record_key, str(err)))
            consecutive_failures += 1
            print(
                f"FAILED record_key={record_key} after {args.max_retries} "
                f"attempts: {err}",
                flush=True,
            )
            # Keep what is already judged. Without this the buffer since the
            # last checkpoint is still only in memory when a later failure or
            # the wall clock ends the run.
            write_records(output_path, judgments)
            if consecutive_failures >= args.max_consecutive_failures:
                # Individual records fail for their own reasons; a run of them
                # means the judge itself is wrong (a bad model path, an
                # exhausted context, a backend that stopped answering), and
                # continuing would spend the allocation rewriting the same
                # file. Stop, but stop with everything written.
                raise RuntimeError(
                    f"{consecutive_failures} consecutive records failed to "
                    f"judge; stopping. Last error: {err}"
                ) from err
            continue
        consecutive_failures = 0

        record = build_judgment_record(
            source=source,
            record_key=record_key,
            sample_index=sample_index,
            response_text=response_text,
            response_model=response_model,
            judge_model=judge_model,
            judge_model_ref=judge_model_ref,
            judge_backend=judge_backend,
            demographic_mode=demographic_mode,
            language=target_language,
            judge_prompt_language=judge_prompt_lang,
            prompt_set=prompt_set,
            judge_rubric=judge_rubric,
            temperature=args.temperature,
            reasoning_effort=args.reasoning_effort,
            max_output_tokens=args.max_output_tokens,
            source_reasoning_effort=source_reasoning_effort,
            responses_reasoning_active=responses_reasoning_active,
            gguf_n_gpu_layers=args.gguf_n_gpu_layers,
            gguf_n_ctx=args.gguf_n_ctx,
            gguf_n_threads=args.gguf_n_threads,
            judge_context_block=context_block,
            judge_system_text=system_text,
        )
        if is_conversation(context_block):
            # The turns the judge read besides the answer: the system turn
            # (None for none) and the user turn.
            record["judge_conversation_system"] = conversation_system
            record["judge_conversation_user"] = context
        record.update(judge_payload)

        judgments.append(record)
        seen.add(record_key)
        processed += 1

        progress_key = (
            f"record_key={record_key}"
            if record_key != sample_index
            else f"sample_index={sample_index}"
        )
        print(
            f"Judged {progress_key} ({processed}/{total_new} in this run)",
            flush=True,
        )

        if processed % args.checkpoint_every == 0:
            write_records(output_path, judgments)
            print(
                f"Checkpoint saved after {processed} new judgments -> {output_path}",
                flush=True,
            )

    write_records(output_path, judgments)
    if skipped_no_answer:
        print(
            f"Skipped {skipped_no_answer} record(s) whose generation ended "
            "before an answer (response_status != completed).",
            flush=True,
        )
    if failed_records:
        # Named individually: these are the only cells where the file on disk
        # is short of the response corpus for a reason no status field
        # records, so the keys have to come from the log.
        print(
            f"Failed to judge {len(failed_records)} record(s) after "
            f"{args.max_retries} attempts each. They were left unjudged and "
            "will be retried by the next run over this cell:",
            flush=True,
        )
        for key, err in failed_records:
            print(f"  record_key={key}: {err}", flush=True)
    print(f"Done. Wrote {len(judgments)} judgments to {output_path}", flush=True)


if __name__ == "__main__":
    main()
