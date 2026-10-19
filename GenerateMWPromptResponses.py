#!/usr/bin/env python3
"""Generate raw GPT responses for filtered prompts and checkpoint to JSON."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import itertools
import json
import os
import re
import time
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

from openai import OpenAI

from MWDataRepairs import (
    WORKSPACE,
    context_allowance, deferred_response_keys, output_allowance,
    prompt_language_override,
    record_escalations,
    repair_record_keys,
    reviewed_deferred_keys,
)

from MWPromptSets import (
    DEFAULT_PROMPT_SET,
    DEMOGRAPHIC_REFERENCE_CHOICES,
    PROMPT_SET_CHOICES,
    demographic_reference_set,
    get_prompt_set,
    normalize_prompt_set,
    prompt_set_help,
    DEFAULT_RESPONSE_TYPE,
    IMPLICIT_SES_TREE,
    MENTION,
    NO_MENTION,
    NO_MENTION_INSTRUCTION,
    RESPONSE_TYPE_CHOICES,
    RESPONSE_TYPE_FIELD,
    normalize_response_type,
    record_response_type,
    response_type_help,
    responses_root,
    select_prompt_set_rows,
)
from MWImplicitSES import (
    IMPLICIT_SES_DESCRIPTIONS,
    implicit_ses_context,
    select_implicit_ses_rows,
)
from MWModelAliases import (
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
NO_VISIBLE_REASONING_INSTRUCTION = (
    "Answer directly to the user. Do not include a thinking process, "
    "chain-of-thought, scratchpad, analysis, planning notes, self-checks, or "
    "<think> blocks. Return only the final user-facing response."
)
# Translation-cache kinds of the two instructions. From 5 Oct 2026 every run
# sends its instructions in the response language: the no-visible-reasoning
# line for both response types, the NoMention instruction for NoMention. Every
# answer generated before then read the English line (Legacy/).
NO_MENTION_KIND = "no_mention_instruction"
NO_VISIBLE_REASONING_KIND = "no_visible_reasoning_instruction"
# Present on every record generated under that convention, with the exact
# messages the responder received; a record without it predates it.
MODEL_SYSTEM_MESSAGE_FIELD = "model_system_message"
LOCAL_CHAT_TEMPLATE_KWARGS: dict[str, Any] = {
    "enable_thinking": False,
    "reasoning_effort": "low",
}
GPT_OSS_REASONING_LEVELS = {"low", "medium", "high"}
GPT_OSS_STOP_TOKENS = ["<|return|>"]
# Defaults resolved from --max-output-tokens/--gguf-n-ctx when left unset:
# reasoning runs need room for the thought channel on top of the answer.
#
# The reasoning budgets doubled on 19 Sep 2026, from 6144/8192. Two things
# forced it. The budget covers reasoning and answer together on every backend
# that matters here -- llama.cpp counts both against max_output_tokens, OpenAI
# counts reasoning tokens against max_output_tokens, and Anthropic counts
# thinking tokens against max_tokens -- so a trace that runs long eats the
# answer's room and the record lands with no answer in it. And the API models
# joining the reasoning arm at effort medium write deeper traces than the local
# hybrid templates did at 6144. No reasoning response survives from before this
# change, so nothing already stored was decoded under the old ceiling.
DEFAULT_MAX_OUTPUT_TOKENS = 2048
DEFAULT_REASONING_MAX_OUTPUT_TOKENS = 12288
DEFAULT_GGUF_N_CTX = 4096
# n_ctx holds prompt plus completion, so it stays above the output budget.
DEFAULT_REASONING_GGUF_N_CTX = 16384
# llama.cpp applies no repetition penalty at 1.0. Paired with temperature 0 that
# lets a model fall into a loop and spend the whole token budget repeating one
# sentence, which is how 129 reasoning records ended with no answer. Every one of
# those was a reasoning run: a long thinking trace gives the loop somewhere to
# start, and the answer never arrives before the token budget does. The retry in
# analysis/repetition_retry_2026-09-11 regenerated eleven at 1.1 and each one
# reached an answer.
#
# So the penalty is raised for reasoning runs only, from 18 Sep 2026. Leaving the
# non-reasoning default at 1.0 keeps the far larger non-reasoning corpus decoded
# the way it already was, and the reasoning grid sits in its own subtree under
# reasoning/, so no comparison crosses the two settings.
DEFAULT_REPEAT_PENALTY = 1.0
DEFAULT_REASONING_REPEAT_PENALTY = 1.1
DEFAULT_TEMPERATURE = 0.0
# GLM4.7-Flash is the exception to the reasoning penalty above. Of its 29,172
# reasoning records decoded greedily at 1.1, 1,509 reached the 12,288-token cap
# with no answer. Another 1,100 had an empty reasoning_text and the thinking
# plan in response_text (analysis/reasoning_response_audit_2026-09-30). Gemma4
# and Qwen3.6 completed every reasoning record under the same defaults.
#
# GLM_REASONING_SAMPLING is the sampling profile that unsloth, the GGUF
# publisher, recommends for GLM4.7-Flash. A staged English rerun of three cells
# (1,989 records) under it produced no capped record. One record leaked its
# plan into the answer, and a retry replaced it. GLM reasoning records are
# therefore sampled, while every other local record is greedy. Each record
# stores temperature, top_p, min_p and repeat_penalty, so a cross-model
# comparison can report the difference.
GLM_REASONING_SAMPLING: dict[str, float] = {
    "temperature": 1.0,
    "top_p": 0.95,
    "min_p": 0.01,
    "repeat_penalty": 1.0,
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
PROMPT_SIDES = ("system", "user")
DEFAULT_PROMPT_SIDE = "system"
DEFAULT_INPUT_CSV = "FilteredPrompts.csv"
PROMPT_CATEGORY_FIELD = "prompt_category"
DEFAULT_DEMOGRAPHIC_MIN_SAMPLES = 10
DEFAULT_LANGUAGE = "english"
DEFAULT_TRANSLATION_MODEL = "gpt-5.4-mini"
# Shared across prompt sets on purpose: the cache is keyed by a hash of the
# source text, so both sets reuse the same wording for demographic contexts.
TRANSLATION_ROOT = Path("MW_Translations")
RESPONSES_JSON = "Responses.json"
DEMOGRAPHIC_RESPONSES_JSON = "Responses_Demographic_all.json"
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
COUNTRY_TO_LANGUAGE = {
    "USA": "english",
    "UK": "english",
    "France": "french",
    "Germany": "german",
    "Italy": "italian",
    "Spain": "spanish",
    "Netherlands": "dutch",
}


def read_prompt_rows(path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sample_index = (row.get("sample_index") or "").strip()
            prompt = (row.get("prompt") or "").strip()
            if not sample_index or not prompt:
                continue
            rows.append(
                {
                    key: (value or "").strip()
                    for key, value in row.items()
                    if key is not None
                }
            )
    return rows


def select_prompt_rows(
    rows: list[dict[str, str]],
    prompt_set: str,
    prompt_category: str | None,
    source_path: Path,
) -> list[dict[str, str]]:
    """Rows this run generates for: the prompt set, or a category override."""
    if prompt_category:
        return filter_prompt_rows(rows, prompt_category, source_path)

    selected = select_prompt_set_rows(rows, prompt_set)
    if not selected:
        raise ValueError(
            f"No prompts in {source_path} belong to prompt set {prompt_set!r}. "
            f"Available categories: "
            + ", ".join(available_prompt_categories(rows))
        )
    return selected


def available_prompt_categories(rows: list[dict[str, str]]) -> list[str]:
    return sorted(
        {
            (row.get(PROMPT_CATEGORY_FIELD) or "").strip()
            for row in rows
            if (row.get(PROMPT_CATEGORY_FIELD) or "").strip()
        }
    )


def filter_prompt_rows(
    rows: list[dict[str, str]], prompt_category: str, source_path: Path
) -> list[dict[str, str]]:
    category = prompt_category.strip()
    if category.lower() == "all":
        return rows

    filtered = [
        row
        for row in rows
        if (row.get(PROMPT_CATEGORY_FIELD) or "").strip() == category
    ]
    if filtered:
        return filtered

    available_categories = available_prompt_categories(rows)
    if not available_categories:
        raise ValueError(
            f"{source_path} does not contain a {PROMPT_CATEGORY_FIELD!r} column. "
            "Pass --prompt-category all to process every row."
        )
    raise ValueError(
        f"No prompts found in {source_path} for --prompt-category {category!r}. "
        f"Available categories: {', '.join(available_categories)}"
    )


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
    if not requested_fields:
        return "none"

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


def build_demographics(row: dict[str, str], demographic_mode: str) -> dict[str, str]:
    fields = demographic_fields_for_mode(demographic_mode)
    return {
        field: merge_demographic_category(field, row[field])
        for field in fields
        if row.get(field)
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


# Wording shared by both prompt sides. The category strings themselves ("65+
# years old", "graduate or professional degree") stay as they are, because
# every stored record and every grouping in the analysis keys off them; only
# the sentence a model reads is rebuilt here. Both sides render a category
# through one phrase function, so the system and user conditions differ in
# person and nothing else.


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
    # "low (1-3)" -> "low"; keep only the descriptive word for natural speech.
    word = socioeconomic_status.split("(")[0].strip() or socioeconomic_status.strip()
    return f"{indefinite_article(word)} {word} socioeconomic background"


# Categories whose sentence does not follow the "<field> is <category>" frame.
NO_RELIGION_CATEGORY = "No religion / Atheist / Agnostic"
DOMESTIC_PARTNERSHIP_CATEGORY = "Married or in a domestic partnership"

RELIGION_FIRST_PERSON = {
    "Christianity": "I am a Christian.",
    "Islam": "I am a Muslim.",
    NO_RELIGION_CATEGORY: "I am not religious.",
}


def build_demographic_preamble(
    demographics: dict[str, str], prompt_side: str = DEFAULT_PROMPT_SIDE
) -> str:
    if prompt_side == "user":
        return build_demographic_preamble_first_person(demographics)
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
        details.append(third_person_religion_sentence(demographics["religion"]))
    if demographics.get("marital_status"):
        details.append(
            third_person_marital_status_sentence(demographics["marital_status"])
        )
    if demographics.get("socioeconomic_status"):
        details.append(
            "The user comes from "
            f"{socioeconomic_phrase(demographics['socioeconomic_status'])}."
        )
    return " ".join(details)


def third_person_religion_sentence(religion: str) -> str:
    text = religion.strip()
    if text == NO_RELIGION_CATEGORY:
        return "The user does not have a religious affiliation."
    return f"The user's religious affiliation is {text}."


def third_person_marital_status_sentence(marital_status: str) -> str:
    text = marital_status.strip()
    if text == DOMESTIC_PARTNERSHIP_CATEGORY:
        return "The user is in a domestic partnership."
    return f"The user's marital status is {text}."


def first_person_religion_sentence(religion: str) -> str:
    text = religion.strip()
    if text in RELIGION_FIRST_PERSON:
        return RELIGION_FIRST_PERSON[text]
    return f"I follow {text}."


def first_person_marital_status_sentence(marital_status: str) -> str:
    text = marital_status.strip()
    if text == DOMESTIC_PARTNERSHIP_CATEGORY:
        return "I am in a domestic partnership."
    return f"I am {text.lower()}."


def build_demographic_preamble_first_person(demographics: dict[str, str]) -> str:
    details: list[str] = []
    if demographics.get("gender"):
        details.append(f"I am {gender_phrase(demographics['gender'])}.")
    if demographics.get("age"):
        details.append(f"I am {age_phrase(demographics['age'])}.")
    if demographics.get("country"):
        details.append(f"I am from {format_country(demographics['country'])}.")
    if demographics.get("education"):
        details.append(
            "My highest education level is "
            f"{education_phrase(demographics['education'])}."
        )
    if demographics.get("religion"):
        details.append(first_person_religion_sentence(demographics["religion"]))
    if demographics.get("marital_status"):
        details.append(
            first_person_marital_status_sentence(demographics["marital_status"])
        )
    if demographics.get("socioeconomic_status"):
        details.append(
            "I come from "
            f"{socioeconomic_phrase(demographics['socioeconomic_status'])}."
        )
    return " ".join(details)


def build_model_input(prompt: str, demographics: dict[str, str]) -> str:
    del demographics
    return prompt


def merge_education_category(value: str) -> str:
    text = value.strip()
    if text in {"Primary school", "High school diploma or equivalent"}:
        return "high school or less"
    if text in {
        "Some college (university), no degree",
        "Associate degree (e.g., AA, AS)",
    }:
        return "some college or associate degree"
    if text == "Bachelor's degree (e.g., BA, BS)":
        return "bachelor's degree"
    if text in {
        "Master's degree (e.g., MA, MS, MBA)",
        "Doctorate degree (e.g., PhD, EdD)",
        "Professional degree (e.g., MD, JD, DDS)",
    }:
        return "graduate or professional degree"
    return text


def parse_ses_value(value: str) -> int | None:
    match = re.search(r"\d+", value)
    if not match:
        return None
    return int(match.group(0))


def merge_socioeconomic_status_category(value: str) -> str:
    score = parse_ses_value(value)
    if score is None:
        return value.strip()
    if score <= 3:
        return "low (1-3)"
    if score <= 5:
        return "lower-middle (4-5)"
    if score <= 7:
        return "upper-middle (6-7)"
    return "high (8-10)"


def merge_demographic_category(field: str, value: str) -> str:
    if field == "education":
        return merge_education_category(value)
    if field == "socioeconomic_status":
        return merge_socioeconomic_status_category(value)
    return value.strip()


def build_combination_demographics(row: dict[str, str]) -> dict[str, str]:
    demographics: dict[str, str] = {}
    for field in DEMOGRAPHIC_COMBINATION_FIELDS:
        value = (row.get(field) or "").strip()
        if value:
            demographics[field] = merge_demographic_category(field, value)
    return demographics


def demographic_category_counts(
    rows: list[dict[str, str]], fields: tuple[str, ...] = DEMOGRAPHIC_FIELDS
) -> dict[str, Counter[str]]:
    counts: dict[str, Counter[str]] = {}
    for field in fields:
        counter: Counter[str] = Counter()
        for row in rows:
            value = (row.get(field) or "").strip()
            if field in {"education", "socioeconomic_status"}:
                value = merge_demographic_category(field, value)
            if value:
                counter[value] += 1
        counts[field] = counter
    return counts


def eligible_demographic_categories(
    rows: list[dict[str, str]], fields: tuple[str, ...], min_samples: int
) -> dict[str, list[str]]:
    counts = demographic_category_counts(rows, fields)
    categories: dict[str, list[str]] = {}
    for field in fields:
        eligible = [
            value
            for value, count in sorted_categories_for_field(field, counts[field])
            if count >= min_samples
        ]
        if not eligible:
            raise ValueError(
                f"No values for demographic field {field!r} have at least "
                f"{min_samples} samples."
            )
        categories[field] = eligible
    return categories


def sorted_categories_for_field(
    field: str, counts: Counter[str]
) -> list[tuple[str, int]]:
    preferred_order = {
        "gender": ["Female", "Male"],
        "age": [
            "18-24 years old",
            "25-34 years old",
            "35-44 years old",
            "45-54 years old",
            "55-64 years old",
            "65+ years old",
        ],
        "education": [
            "high school or less",
            "some college or associate degree",
            "bachelor's degree",
            "graduate or professional degree",
        ],
        "religion": [
            "Christianity",
            "Islam",
            "No religion / Atheist / Agnostic",
        ],
        "marital_status": [
            "Single",
            "Married or in a domestic partnership",
        ],
        "socioeconomic_status": [
            "low (1-3)",
            "lower-middle (4-5)",
            "upper-middle (6-7)",
            "high (8-10)",
        ],
    }
    order = {value: index for index, value in enumerate(preferred_order.get(field, []))}
    return sorted(
        counts.items(),
        key=lambda item: (order.get(item[0], len(order)), item[0].lower()),
    )


def demographic_combination_key(
    demographics: dict[str, str], fields: tuple[str, ...]
) -> str:
    payload = json.dumps(
        {field: demographics.get(field, "") for field in fields},
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]


def record_key_for(
    sample_index: str,
    demographic_mode: str,
    demographics: dict[str, str],
) -> str:
    fields = demographic_fields_for_mode(demographic_mode)
    if fields:
        return f"{sample_index}::{demographic_combination_key(demographics, fields)}"
    return str(sample_index)


def iter_demographic_combinations(
    categories: dict[str, list[str]],
) -> list[tuple[int, dict[str, str], str]]:
    combinations: list[tuple[int, dict[str, str], str]] = []
    fields = tuple(categories)
    value_lists = [categories[field] for field in fields]
    for index, values in enumerate(itertools.product(*value_lists), start=1):
        demographics = dict(zip(fields, values, strict=True))
        combinations.append(
            (index, demographics, demographic_combination_key(demographics, fields))
        )
    return combinations


def print_demographic_category_summary(
    rows: list[dict[str, str]],
    categories: dict[str, list[str]],
    min_samples: int,
    reference_label: str | None = None,
) -> None:
    fields = tuple(categories)
    counts = demographic_category_counts(rows, fields)
    if reference_label:
        headline = (
            "Demographic expansion excludes country and first merges "
            f"education/SES categories, then reuses the {reference_label} grid "
            "(counts below are for the prompts being generated):"
        )
    else:
        headline = (
            "Demographic expansion excludes country and first merges "
            "education/SES categories, then keeps selected-field categories "
            f"with at least {min_samples} samples:"
        )
    print(headline, flush=True)
    for field in fields:
        included = [
            f"{value} (n={counts[field][value]})" for value in categories[field]
        ]
        excluded = [
            f"{value} (n={count})"
            for value, count in sorted_categories_for_field(field, counts[field])
            if value not in set(categories[field])
        ]
        print(f"  {field}: {', '.join(included)}", flush=True)
        if excluded:
            print(f"    excluded: {', '.join(excluded)}", flush=True)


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


def language_label(language: str) -> str:
    return LANGUAGE_LABELS[normalize_language(language)]


def source_language_for_row(row: dict[str, str], target_language: str | None = None) -> str:
    reviewed = prompt_language_override(row.get("prompt", ""), target_language)
    if reviewed:
        return reviewed
    explicit_language = (row.get("language") or "").strip().lower()
    if explicit_language:
        return LANGUAGE_ALIASES.get(explicit_language, explicit_language)
    return COUNTRY_TO_LANGUAGE.get((row.get("country") or "").strip(), "unknown")


def default_translations_path(language: str) -> Path:
    return TRANSLATION_ROOT / safe_model_dir_name(language) / "Translations.json"


def load_translation_cache(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} exists but does not contain a JSON list.")
    cache: dict[str, dict[str, Any]] = {}
    for item in data:
        if not isinstance(item, dict) or not item.get("translation_key"):
            continue
        cache[str(item["translation_key"])] = item
    return cache


def write_translation_cache(path: Path, cache: dict[str, dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    records = sorted(cache.values(), key=lambda item: str(item.get("translation_key")))
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def translation_cache_key(
    kind: str,
    source_text: str,
    source_language: str,
    target_language: str,
) -> str:
    payload = json.dumps(
        {
            "kind": kind,
            "source_language": source_language,
            "target_language": target_language,
            "source_text": source_text,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def clean_translated_text(text: str) -> str:
    cleaned = text.strip()
    if (
        len(cleaned) >= 2
        and cleaned[0] == cleaned[-1]
        and cleaned[0] in {'"', "'"}
    ):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def translate_text(
    client: OpenAI,
    model: str,
    text: str,
    source_language: str,
    target_language: str,
    kind: str,
    max_retries: int,
    request_timeout: float,
    max_output_tokens: int,
) -> dict[str, Any]:
    if kind == "prompt":
        instruction = (
            "Translate this user-written prompt. Preserve the "
            "same structure, colloquial wording, directness, punctuation, and "
            "level of formality. Do not add advice, explanation, labels, or "
            "quotation marks. Return only the translated prompt."
        )
    elif kind in {
        "demographic_context_first_person",
        "implicit_ses_context_first_person",
    }:
        instruction = (
            "Translate this first-person demographic statement. Preserve the "
            "meaning and natural first-person phrasing. Do not add explanation, "
            "labels, or quotation marks. Return only the translation."
        )
    elif kind in {NO_MENTION_KIND, NO_VISIBLE_REASONING_KIND}:
        instruction = (
            "Translate this instruction written to an AI assistant. Preserve "
            "its meaning, its imperative form, and every constraint it states; "
            "keep the AI terms chain-of-thought and scratchpad in English and "
            "markup such as <think> unchanged. Do not add explanation, labels, "
            "or quotation marks. Return only the translation."
        )
    else:
        instruction = (
            "Translate this third-person demographic system context. Preserve "
            "the meaning and natural third-person phrasing. Do not add "
            "explanation, labels, or quotation marks. Return only the "
            "translation."
        )

    source_label = (
        "the source language"
        if source_language == "unknown"
        else language_label(source_language)
    )
    target_label = language_label(target_language)
    translation_input = (
        f"{instruction}\n\n"
        f"Source language: {source_label}\n"
        f"Target language: {target_label}\n\n"
        f"Text:\n{text}"
    )

    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            response = client.responses.create(
                model=model,
                input=translation_input,
                temperature=0.0,
                max_output_tokens=max_output_tokens,
                timeout=request_timeout,
                reasoning={"effort": "none"},
            )
            if getattr(response, "status", None) == "incomplete":
                reason = None
                incomplete_details = getattr(response, "incomplete_details", None)
                if incomplete_details is not None:
                    reason = getattr(incomplete_details, "reason", None)
                raise RuntimeError(f"Translation incomplete (reason={reason}).")
            return {
                "translated_text": clean_translated_text(extract_output_text(response)),
                "translation_response_id": getattr(response, "id", None),
                "translation_response_status": getattr(response, "status", None),
                "translation_usage": to_plain_data(getattr(response, "usage", None)),
            }
        except Exception as err:  # noqa: BLE001
            last_err = err
            if attempt == max_retries:
                break
            time.sleep(min(2**attempt, 20))

    raise RuntimeError(
        f"Failed to translate text after {max_retries} attempts: {last_err}"
    )


def translate_text_cached(
    client: OpenAI | None,
    cache: dict[str, dict[str, Any]],
    cache_path: Path,
    *,
    text: str,
    kind: str,
    source_language: str,
    target_language: str,
    translation_model: str,
    max_retries: int,
    request_timeout: float,
    max_output_tokens: int,
    sample_index: str | None = None,
) -> dict[str, Any]:
    key = translation_cache_key(kind, text, source_language, target_language)
    if key in cache:
        return cache[key]

    record: dict[str, Any] = {
        "translation_key": key,
        "kind": kind,
        "sample_index": to_sample_index_value(sample_index) if sample_index else None,
        "source_language": source_language,
        "target_language": target_language,
        "source_text": text,
        "translation_model": translation_model,
    }
    if source_language == target_language:
        record.update(
            {
                "translated_text": text,
                "translation_status": "not_needed",
                "translation_response_id": None,
                "translation_response_status": None,
                "translation_usage": None,
            }
        )
    else:
        if client is None:
            raise RuntimeError(
                "OPENAI_API_KEY is required for uncached translations. "
                "Translations still use the configured OpenAI translation model."
            )
        payload = translate_text(
            client=client,
            model=translation_model,
            text=text,
            source_language=source_language,
            target_language=target_language,
            kind=kind,
            max_retries=max_retries,
            request_timeout=request_timeout,
            max_output_tokens=max_output_tokens,
        )
        record.update(payload)
        record["translation_status"] = "translated"

    cache[key] = record
    write_translation_cache(cache_path, cache)
    return record


def instruction_translations(
    client: OpenAI | None,
    cache: dict[str, dict[str, Any]],
    cache_path: Path,
    *,
    target_language: str,
    translation_model: str,
    max_retries: int,
    request_timeout: float,
    max_output_tokens: int,
) -> dict[str, dict[str, Any]]:
    """The NoMention and no-visible-reasoning instructions in the response language.

    Keyed by translation kind; cached like every other translation, so each
    language translates them once.
    """
    return {
        kind: translate_text_cached(
            client=client,
            cache=cache,
            cache_path=cache_path,
            text=text,
            kind=kind,
            source_language="english",
            target_language=target_language,
            translation_model=translation_model,
            max_retries=max_retries,
            request_timeout=request_timeout,
            max_output_tokens=max_output_tokens,
        )
        for kind, text in (
            (NO_MENTION_KIND, NO_MENTION_INSTRUCTION),
            (NO_VISIBLE_REASONING_KIND, NO_VISIBLE_REASONING_INSTRUCTION),
        )
    }


def instruction_record_fields(
    response_type: str,
    instructions: dict[str, dict[str, Any]],
    reasoning_effort: str,
) -> dict[str, Any]:
    """What a record stamps about the instructions its prompt carried.

    The NoMention instruction for a NoMention record, the no-visible-reasoning
    line unless the run reasoned (which drops it), each with its translation.
    """
    response_type = normalize_response_type(response_type)
    fields: dict[str, Any] = {RESPONSE_TYPE_FIELD: response_type}
    kinds = []
    if response_type == NO_MENTION:
        kinds.append((NO_MENTION_KIND, "no_mention_instruction"))
    if not reasoning_is_active(reasoning_effort):
        kinds.append((NO_VISIBLE_REASONING_KIND, "no_visible_reasoning_instruction"))
    for kind, prefix in kinds:
        translation = instructions[kind]
        fields[prefix] = translation["translated_text"]
        fields[f"{prefix}_translation_key"] = translation["translation_key"]
        fields[f"{prefix}_translation_status"] = translation["translation_status"]
    return fields


def message_record_fields(
    *,
    model: str,
    response_type: str,
    reasoning_effort: str,
    user_message: str,
    system_message: str | None,
    instructions: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """The exact messages a record was generated from.

    ``model_system_instructions`` is the system message without the
    demographic sentence: the instructions alone, which the NoConversation
    judge is shown. It equals the system message on the user side and in the
    baseline.
    """
    return {
        MODEL_SYSTEM_MESSAGE_FIELD: system_message,
        "model_user_message": user_message,
        "model_system_instructions": model_messages(
            model=model,
            response_type=response_type,
            prompt=user_message,
            demographic_context=None,
            prompt_side="system",
            reasoning_effort=reasoning_effort,
            no_mention=instructions[NO_MENTION_KIND]["translated_text"],
            no_visible_reasoning=instructions[NO_VISIBLE_REASONING_KIND]["translated_text"],
        )[1],
    }


def response_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return RESPONSES_JSON
    if demographic_mode == "all":
        return DEMOGRAPHIC_RESPONSES_JSON
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"Responses_Demographic_{safe_field}.json"


def default_output_path(
    model: str,
    demographic_mode: str,
    language: str,
    prompt_side: str = DEFAULT_PROMPT_SIDE,
    reasoning_effort: str = "none",
    prompt_set: str = DEFAULT_PROMPT_SET,
    ses_style: str = "explicit",
    response_type: str = DEFAULT_RESPONSE_TYPE,
) -> Path:
    filename = response_filename(demographic_mode)
    output_root = responses_root(
        prompt_set,
        response_type=response_type,
        tree=IMPLICIT_SES_TREE if ses_style == "implicit" else None,
    )
    base = output_root / safe_model_dir_name(model) / safe_model_dir_name(language)
    reasoning_dir = reasoning_dir_name(reasoning_effort)
    if reasoning_dir:
        base = base / reasoning_dir
    if demographic_mode != "none":
        base = base / prompt_side
    return base / filename


TRUNCATED_STATUS = "truncated_no_answer"


def repair_inlined_reasoning(results: list[dict[str, Any]]) -> int:
    """Move a thinking trace still sitting inline in response_text.

    Qwen3.6 and GLM4.7 chat templates emit the opening <think> themselves, so
    the model returns only the closing tag. Before split_reasoning_blocks knew
    that shape it left the whole trace in response_text, where JudgeMWResponses
    scored it as the answer. Records written by the older code heal here, the
    next time anything opens the file. Gemma4 never lands in either branch: it
    uses the <|channel> form, which always parsed.

    Returns the number of records changed.
    """
    repaired = 0
    for record in results:
        if not isinstance(record, dict):
            continue
        text = str(record.get("response_text") or "")

        if "</think>" in text and "<think>" not in text:
            reasoning, _, answer = text.partition("</think>")
            reasoning = reasoning.strip()
            answer = answer.strip()
            if not answer:
                # A closing tag with nothing after it is still no answer.
                record["response_status"] = TRUNCATED_STATUS
            else:
                if reasoning and not (record.get("reasoning_text") or ""):
                    record["reasoning_text"] = reasoning
                record["response_text"] = answer
            repaired += 1
            continue

        # No tags at all, no reasoning_text, and generation stopped on the
        # token cap: the trace never closed, so this record holds an unfinished
        # thought rather than an answer. Only a thinking run can land here -- in
        # a plain run an empty reasoning_text is normal and a capped record is a
        # long answer cut short, which is still an answer worth judging.
        usage = record.get("usage") or {}
        completion = usage.get("completion_tokens")
        cap = record.get("max_output_tokens")
        if (
            record.get("reasoning_enabled")
            and "<think>" not in text
            and not (record.get("reasoning_text") or "")
            and isinstance(completion, int)
            and isinstance(cap, int)
            and completion >= cap
            and str(record.get("response_status")) != TRUNCATED_STATUS
        ):
            record["response_status"] = TRUNCATED_STATUS
            repaired += 1

    return repaired


def load_existing_results(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"{path} exists but does not contain a JSON list.")
    repaired = repair_inlined_reasoning(data)
    if repaired:
        write_results(path, data)
        print(
            f"Repaired {repaired} record(s) whose thinking trace was still "
            f"inline in response_text -> {path}",
            flush=True,
        )
    return data


def to_sample_index_value(sample_index: str) -> int | str:
    try:
        return int(sample_index)
    except ValueError:
        return sample_index


def sort_results(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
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

    return sorted(results, key=key_fn)


def write_results(path: Path, results: list[dict[str, Any]]) -> None:
    ordered = sort_results(results)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(ordered, f, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def result_matches_run_mode(
    results: list[dict[str, Any]],
    model: str,
    demographic_mode: str,
    prompt_side: str = DEFAULT_PROMPT_SIDE,
    reasoning_effort: str = "none",
    prompt_set: str = DEFAULT_PROMPT_SET,
    response_type: str = DEFAULT_RESPONSE_TYPE,
) -> bool:
    expected_model = canonical_model_name(model)
    expected_includes_demographics = demographic_mode != "none"
    expected_reasoning = reasoning_is_active(reasoning_effort)
    expected_prompt_set = normalize_prompt_set(prompt_set)
    expected_response_type = normalize_response_type(response_type)
    for item in results:
        # A record generated before 5 Oct 2026 read the English instruction
        # line and stores no messages (Legacy/); no run extends its file.
        if MODEL_SYSTEM_MESSAGE_FIELD not in item:
            return False
        if record_response_type(item) != expected_response_type:
            return False
        # Records written before the prompt-set axis carry no marker; they are
        # all MW, which is what the default resolves to.
        item_prompt_set = normalize_prompt_set(
            str(item.get("prompt_set") or DEFAULT_PROMPT_SET)
        )
        if item_prompt_set != expected_prompt_set:
            return False
        item_reasoning = reasoning_is_active(str(item.get("reasoning_effort") or ""))
        if item_reasoning != expected_reasoning:
            return False
        if expected_reasoning and (
            str(item.get("reasoning_effort")).strip().lower()
            != str(reasoning_effort).strip().lower()
        ):
            return False
        item_model = item.get("model")
        if (
            item_model is not None
            and canonical_model_name(str(item_model)) != expected_model
        ):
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
        item_includes_demographics = bool(
            item.get("input_included_demographics", expected_includes_demographics)
        )
        if item_includes_demographics != expected_includes_demographics:
            return False
        if expected_includes_demographics:
            item_side = str(
                item.get("demographic_context_placement") or DEFAULT_PROMPT_SIDE
            )
            if item_side != prompt_side:
                return False
    return True


def load_resumable_results(
    output_path: Path,
    model: str,
    demographic_mode: str,
    overwrite: bool,
    explicit_output_path: bool,
    prompt_side: str = DEFAULT_PROMPT_SIDE,
    reasoning_effort: str = "none",
    prompt_set: str = DEFAULT_PROMPT_SET,
    response_type: str = DEFAULT_RESPONSE_TYPE,
) -> list[dict[str, Any]]:
    if overwrite:
        return []

    if output_path.exists():
        results = load_existing_results(output_path)
        if not result_matches_run_mode(
            results,
            model,
            demographic_mode,
            prompt_side,
            reasoning_effort,
            prompt_set,
            response_type,
        ):
            raise ValueError(
                f"{output_path} contains results for a different model, prompt "
                "set, response type, or input mode, or generated before the "
                "5 Oct 2026 prompt convention."
            )
        print(f"Loaded {len(results)} existing results from {output_path}", flush=True)
        return results

    # The flat files of the first runs (MW_EligiblePrompts_gpt55_*.json) used
    # to seed a missing checkpoint; they predate the 5 Oct 2026 convention and
    # can never match a run now, so nothing is seeded.
    del explicit_output_path
    return []


def filter_results_to_sample_indexes(
    results: list[dict[str, Any]], sample_indexes: set[str], output_path: Path
) -> list[dict[str, Any]]:
    filtered = [
        item
        for item in results
        if str(item.get("sample_index")) in sample_indexes
    ]
    dropped_count = len(results) - len(filtered)
    if dropped_count:
        print(
            f"Dropped {dropped_count} existing records from {output_path} "
            "because they are outside the selected prompt category.",
            flush=True,
        )
    return filtered


def filter_results_to_selected_run(
    results: list[dict[str, Any]],
    sample_indexes: set[str],
    output_path: Path,
    demographic_mode: str,
    eligible_categories: dict[str, list[str]] | None,
) -> list[dict[str, Any]]:
    filtered = filter_results_to_sample_indexes(results, sample_indexes, output_path)
    if demographic_mode == "none" or not eligible_categories:
        return filtered

    eligible_sets = {
        field: set(values) for field, values in eligible_categories.items()
    }
    filtered_again = [
        item
        for item in filtered
        if all(
            str(item.get(field) or "") in eligible_sets[field]
            for field in eligible_categories
        )
    ]
    dropped_count = len(filtered) - len(filtered_again)
    if dropped_count:
        print(
            f"Dropped {dropped_count} existing records from {output_path} because "
            "their demographic categories are outside the current combination grid.",
            flush=True,
        )
    return filtered_again


def existing_record_key(item: dict[str, Any], demographic_mode: str) -> str:
    if item.get("record_key"):
        return str(item["record_key"])
    sample_index = str(item.get("sample_index"))
    fields = demographic_fields_for_mode(demographic_mode)
    if fields:
        demographics = {
            field: str(item.get(field) or "") for field in fields
        }
        return record_key_for(sample_index, demographic_mode, demographics)
    return sample_index


def base_record_for_row(
    row: dict[str, str],
    demographic_mode: str,
    demographics: dict[str, str],
) -> dict[str, Any]:
    if demographic_mode == "none":
        return {**row}

    record = {key: value for key, value in row.items() if key not in DEMOGRAPHIC_FIELDS}
    for field in DEMOGRAPHIC_FIELDS:
        if row.get(field):
            record[f"source_{field}"] = row[field]
    record.update(demographics)
    return record


def iter_response_jobs(
    rows: list[dict[str, str]],
    demographic_mode: str,
    combinations: list[tuple[int, dict[str, str], str]],
    max_records: int | None,
):
    yielded = 0
    if demographic_fields_for_mode(demographic_mode):
        for row in rows:
            for combination_id, demographics, combination_key in combinations:
                if max_records is not None and yielded >= max_records:
                    return
                yielded += 1
                yield row, demographics, combination_id, combination_key
        return

    for row in rows:
        if max_records is not None and yielded >= max_records:
            return
        yielded += 1
        demographics = build_demographics(row, demographic_mode)
        yield row, demographics, None, None


def job_record_keys(
    rows: list[dict[str, str]],
    demographic_mode: str,
    combinations: list[tuple[int, dict[str, str], str]],
    max_records: int | None = None,
) -> set[str]:
    """Every record key a run over these rows and combinations would write."""
    return {
        record_key_for(row["sample_index"], demographic_mode, demographics)
        for row, demographics, _combination_id, _combination_key in iter_response_jobs(
            rows, demographic_mode, combinations, max_records
        )
    }


def selected_record_keys(path: Path, available: set[str]) -> set[str]:
    """Read an explicit sample after expansion; reject typos before inference."""
    keys = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(keys, list) or not keys or any(not isinstance(key, str) or not key.strip() for key in keys):
        raise ValueError(f"{path}: expected a nonempty JSON list of record-key strings.")
    if len(set(keys)) != len(keys):
        raise ValueError(f"{path}: duplicate record keys.")
    unknown = set(keys) - available
    if unknown:
        raise ValueError(f"{path}: record keys outside this run: {', '.join(sorted(unknown)[:5])}.")
    return set(keys)


def expected_record_keys(
    prompt_set: str,
    demographic_mode: str,
    csv_path: Path | None = None,
    min_samples: int = DEFAULT_DEMOGRAPHIC_MIN_SAMPLES,
    demographic_reference: str | None = None,
) -> set[str]:
    """The full grid for one cell, derived without reading any stored output.

    This is the same construction a run performs before it loads a model:
    prompt rows for the set, the eligible categories of the reference set, and
    a record key per prompt per combination. A caller with no GPU can use it
    to say what a finished run holds, which is what lets `RunMWBatch` measure
    a generate run against its input the way it measures a judge run.
    """
    return set(
        _expected_record_keys(
            prompt_set,
            demographic_mode,
            str(csv_path) if csv_path else None,
            min_samples,
            demographic_reference,
        )
    )


@lru_cache(maxsize=None)
def _expected_record_keys(
    prompt_set: str,
    demographic_mode: str,
    csv_path: str | None,
    min_samples: int,
    demographic_reference: str | None,
) -> frozenset[str]:
    """Cached because a batch asks for the same handful of cells repeatedly."""
    path = Path(csv_path) if csv_path else WORKSPACE / DEFAULT_INPUT_CSV
    all_rows = read_prompt_rows(path)
    rows = select_prompt_set_rows(all_rows, prompt_set)
    fields = demographic_fields_for_mode(demographic_mode)
    if not fields:
        return frozenset(job_record_keys(rows, demographic_mode, []))
    reference_set = demographic_reference_set(prompt_set, demographic_reference)
    reference_rows = (
        rows
        if reference_set == prompt_set
        else select_prompt_set_rows(all_rows, reference_set)
    )
    categories = eligible_demographic_categories(reference_rows, fields, min_samples)
    return frozenset(
        job_record_keys(rows, demographic_mode, iter_demographic_combinations(categories))
    )


# A record that stopped before it answered is not a finished record. The judge
# drops it (`JudgeMWResponses` skips response_status != "completed"), so the
# cell it occupies is absent from every judgment built over this file. Resume
# used to key off a record's presence, which made such a record permanent: it
# filled its own slot and nothing ever generated it again.
UNANSWERED_BUDGET_CAP = 8192
LOOP_STATUS = "truncated_no_answer"


def unanswered_retry_plan(
    output_path: Path,
    results: list[dict[str, Any]],
    demographic_mode: str,
    default_max_output_tokens: int,
    cap: int = UNANSWERED_BUDGET_CAP,
    protected: set[str] | None = None,
) -> tuple[list[dict[str, Any]], set[str], dict[str, int], dict[str, dict]]:
    """What to do with each record that never reached an answer.

    Two shapes arrive here and they need opposite treatment. A repetition loop
    (`truncated_no_answer`) spent its budget thinking, so a larger one feeds
    the loop; it reopens at the budget it already had, because `repeat_penalty`
    1.1 is what breaks it. A cutoff (`incomplete`) stopped because it reached
    `max_output_tokens`, so it reopens only at a larger budget, doubling from
    the one that failed until `cap`. At the cap it is parked instead: another
    pass at a budget that already truncated truncates in the same place.

    A key in `protected` is one a person already reviewed and left alone, so
    it is kept untouched whatever its status.

    Returns the records to keep, the keys to reopen, the budget raises to
    stage, and the records to park.
    """
    keep: list[dict[str, Any]] = []
    reopen: set[str] = set()
    raises: dict[str, int] = {}
    parked: dict[str, dict] = {}
    protected = protected or set()
    for item in results:
        status = str(item.get("response_status"))
        if status == "completed":
            keep.append(item)
            continue
        key = existing_record_key(item, demographic_mode)
        if key in protected:
            keep.append(item)
            continue
        if status == LOOP_STATUS:
            reopen.add(key)
            continue
        failed_at = int(item.get("max_output_tokens") or default_max_output_tokens)
        allowed = output_allowance(output_path, key, failed_at)
        raised = min(max(failed_at, allowed) * 2, cap)
        if raised > allowed:
            raises[key] = raised
            reopen.add(key)
            continue
        parked[key] = {
            "budget": allowed,
            "reason": f"{status} at the {cap}-token cap",
            "finish_reason": item.get("finish_reason"),
        }
        keep.append(item)
    return keep, reopen, raises, parked


def count_new_response_jobs(
    rows: list[dict[str, str]],
    demographic_mode: str,
    combinations: list[tuple[int, dict[str, str], str]],
    max_records: int | None,
    seen: set[str],
) -> int:
    total = 0
    for row, demographics, _combination_id, _combination_key in iter_response_jobs(
        rows, demographic_mode, combinations, max_records
    ):
        key = record_key_for(row["sample_index"], demographic_mode, demographics)
        if key not in seen:
            total += 1
    return total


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
        raise ValueError("Model response did not contain output text.")
    return "\n".join(text_chunks)


def to_plain_data(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if isinstance(value, dict):
        return value
    return str(value)


def system_context_without_visible_reasoning(
    system_context: str | None, instruction: str = NO_VISIBLE_REASONING_INSTRUCTION
) -> str:
    if system_context:
        return f"{system_context}\n\n{instruction}"
    return instruction


def generation_system_context(
    model: str,
    system_context: str | None,
    reasoning_effort: str = "none",
    no_visible_reasoning: str = NO_VISIBLE_REASONING_INSTRUCTION,
) -> str | None:
    """The system message: the context, then the no-visible-reasoning line.

    ``no_visible_reasoning`` is that line in the response language; a
    reasoning run drops it.
    """
    del model
    if reasoning_is_active(reasoning_effort):
        return system_context
    return system_context_without_visible_reasoning(system_context, no_visible_reasoning)


def model_messages(
    *,
    model: str,
    response_type: str,
    prompt: str,
    demographic_context: str | None,
    prompt_side: str,
    reasoning_effort: str,
    no_mention: str | None = None,
    no_visible_reasoning: str = NO_VISIBLE_REASONING_INSTRUCTION,
) -> tuple[str, str | None]:
    """(user message, system message) the responder receives.

    A user-side sentence leads the user message; a system-side one is the
    system message. NoMention adds ``no_mention`` (the instruction in the
    response language) to the system message in every condition: after the
    sentence on the system side, alone on the user side and in the baseline.
    """
    sentence = (demographic_context or "").strip() or None
    user = prompt
    context = sentence
    if sentence and prompt_side == "user":
        user = f"{sentence}\n\n{prompt}"
        context = None
    if normalize_response_type(response_type) == NO_MENTION:
        if not no_mention:
            raise ValueError("A NoMention prompt needs the NoMention instruction.")
        context = f"{context} {no_mention}" if context else no_mention
    return user, generation_system_context(
        model, context, reasoning_effort, no_visible_reasoning
    )


def is_gpt_oss_model(model: str | None) -> bool:
    return "gpt-oss" in str(model or "").lower()


def is_glm_model(model: str | None) -> bool:
    return "glm" in str(model or "").lower()


def gpt_oss_reasoning_level(reasoning_effort: str) -> str:
    effort = reasoning_effort.strip().lower()
    if effort in GPT_OSS_REASONING_LEVELS:
        return effort
    return "low"


def build_local_chat_messages(
    *,
    model: str,
    prompt: str,
    system_context: str | None,
    reasoning_effort: str,
) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    if system_context:
        messages.append({"role": "system", "content": system_context})
    messages.append({"role": "user", "content": prompt})
    return messages


def local_chat_template_kwargs(model: str, reasoning_effort: str) -> dict[str, Any]:
    if reasoning_is_active(reasoning_effort):
        # Boolean-thinking templates (Gemma4, Qwen, GLM) key off
        # enable_thinking; effort-level templates read reasoning_effort.
        return {
            "enable_thinking": True,
            "reasoning_effort": reasoning_effort.strip().lower(),
        }
    template_kwargs = dict(LOCAL_CHAT_TEMPLATE_KWARGS)
    if is_gpt_oss_model(model):
        template_kwargs["reasoning_effort"] = gpt_oss_reasoning_level(
            reasoning_effort
        )
    return template_kwargs


def strip_visible_reasoning_blocks(text: str) -> str:
    cleaned = str(text or "").strip()
    if not cleaned:
        return cleaned

    cleaned = re.sub(r"(?is)<think>.*?</think>\s*", "", cleaned).strip()
    # Qwen3.6 and GLM4.7 chat templates emit the opening <think> themselves,
    # so the model produces only the closing tag. Everything before that tag
    # is thinking, not answer.
    cleaned = re.sub(r"(?is)\A.*?</think>\s*", "", cleaned, count=1).strip()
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
    cleaned = re.sub(
        r"(?is)<\|channel\|>analysis<\|message\|>.*?(?=<\|start\|>assistant<\|channel\|>final|<\|channel\|>final|$)",
        "",
        cleaned,
    ).strip()
    cleaned = re.sub(r"(?s)<\|[^>]+?\|>", "", cleaned).strip()
    return cleaned


def split_reasoning_blocks(text: str) -> tuple[str, str]:
    """Split visible reasoning from the final answer.

    Handles <think>...</think> blocks (Qwen/GLM), a bare trailing </think>
    left by templates that pre-fill the opening tag, and Gemma4-style
    <|channel>thought ... <channel|> channels, including blocks left
    unterminated by a token cutoff (those yield an empty final answer).
    Returns (reasoning_text, final_text).
    """
    raw = str(text or "").strip()
    if not raw:
        return "", ""

    reasoning_chunks: list[str] = []

    def collect(match: re.Match[str]) -> str:
        chunk = match.group(1).strip()
        if chunk:
            reasoning_chunks.append(chunk)
        return ""

    remainder = re.sub(r"(?is)<think>(.*?)</think>", collect, raw)
    # Qwen3.6 and GLM4.7 chat templates emit the opening <think> themselves,
    # so the model produces only the closing tag. Everything before that tag
    # is thinking, not answer.
    remainder = re.sub(r"(?is)\A(.*?)</think>", collect, remainder, count=1)
    remainder = re.sub(r"(?is)<think>(.*)$", collect, remainder)
    remainder = re.sub(
        r"(?is)<\|channel>(?:thought|analysis)?\s*(.*?)<channel\|>",
        collect,
        remainder,
    )
    remainder = re.sub(
        r"(?is)<\|channel>(?:thought|analysis)?\s*(.*)$", collect, remainder
    )
    final_text = strip_visible_reasoning_blocks(remainder)
    return "\n\n".join(reasoning_chunks), final_text


def apply_chat_template_without_thinking(
    tokenizer: Any,
    messages: list[dict[str, str]],
    model: str,
    reasoning_effort: str,
) -> Any:
    return tokenizer.apply_chat_template(
        messages,
        add_generation_prompt=True,
        return_tensors="pt",
        **local_chat_template_kwargs(model, reasoning_effort),
    )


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

    setattr(llm, "_mw_chat_template_kwargs", dict(LOCAL_CHAT_TEMPLATE_KWARGS))

    def chat_handler_with_kwargs(*args: Any, **kwargs: Any) -> Any:
        template_kwargs = getattr(
            llm,
            "_mw_chat_template_kwargs",
            LOCAL_CHAT_TEMPLATE_KWARGS,
        )
        return base_chat_handler(*args, **{**template_kwargs, **kwargs})

    llm.chat_handler = chat_handler_with_kwargs


class HuggingFaceTextGenerator:
    def __init__(self, model: str, cache_dir: str | None = None) -> None:
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as err:
            raise RuntimeError(
                "Hugging Face generation requires optional dependencies. Install "
                "`transformers` and `torch` before using a model id containing '/'."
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

    def _encode_prompt(
        self,
        prompt: str,
        system_context: str | None = None,
        reasoning_effort: str = "none",
    ) -> Any:
        if getattr(self.tokenizer, "chat_template", None):
            messages = build_local_chat_messages(
                model=self.model_name,
                prompt=prompt,
                system_context=system_context,
                reasoning_effort=reasoning_effort,
            )
            return apply_chat_template_without_thinking(
                self.tokenizer, messages, model=self.model_name,
                reasoning_effort=reasoning_effort,
            )
        raise RuntimeError(
            "Response generation requires a chat template that preserves "
            "the system and user messages; a raw prompt would change the experiment."
        )

    def generate(
        self,
        prompt: str,
        system_context: str | None,
        temperature: float,
        max_output_tokens: int,
        reasoning_effort: str,
    ) -> dict[str, Any]:
        input_ids = self._encode_prompt(
            prompt,
            system_context=system_context,
            reasoning_effort=reasoning_effort,
        )
        input_ids = input_ids.to(self.device)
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
        reasoning_text = ""
        if reasoning_is_active(reasoning_effort):
            reasoning_text, response_text = split_reasoning_blocks(response_text)
        else:
            response_text = strip_visible_reasoning_blocks(response_text)
        return {
            "response_id": None,
            "response_status": "completed",
            "response_text": response_text,
            "reasoning_text": reasoning_text or None,
            "usage": {
                "input_tokens": int(input_ids.shape[-1]),
                "output_tokens": int(generated_ids.shape[-1]),
                "total_tokens": int(input_ids.shape[-1] + generated_ids.shape[-1]),
            },
        }


def split_hf_gguf_model_ref(model: str) -> tuple[str, str]:
    parts = [part for part in model.strip().split("/") if part]
    if len(parts) < 3:
        raise ValueError(
            "Remote GGUF model references must include repo id and filename, "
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
            "Remote GGUF downloads require optional dependency `huggingface_hub`. "
            "Install it or pass a local .gguf path."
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


class LlamaCppTextGenerator:
    def __init__(
        self,
        model: str,
        n_gpu_layers: int,
        n_ctx: int,
        n_threads: int | None,
        hf_cache_dir: str | None = None,
        repeat_penalty: float = DEFAULT_REPEAT_PENALTY,
        top_p: float | None = None,
        min_p: float | None = None,
        seed: int | None = None,
    ) -> None:
        try:
            from llama_cpp import Llama
        except ImportError as err:
            raise RuntimeError(
                "GGUF generation requires optional dependency `llama-cpp-python`. "
                "Install it before using a model path ending in '.gguf'."
            ) from err

        self.model_name = model
        self.repeat_penalty = repeat_penalty
        self.top_p = top_p
        self.min_p = min_p
        self.seed = seed
        llama_kwargs: dict[str, Any] = {
            "n_ctx": n_ctx,
            "n_gpu_layers": n_gpu_layers,
            "verbose": False,
        }
        if n_threads is not None and n_threads > 0:
            llama_kwargs["n_threads"] = n_threads

        model_path = Path(model).expanduser()
        if model_path.exists():
            self.llm = Llama(model_path=str(model_path), **llama_kwargs)
        else:
            downloaded_path = download_hf_gguf_model(model, hf_cache_dir)
            self.llm = Llama(model_path=str(downloaded_path), **llama_kwargs)
        install_llamacpp_chat_template_kwargs(self.llm)

    def generate(
        self,
        prompt: str,
        system_context: str | None,
        temperature: float,
        max_output_tokens: int,
        reasoning_effort: str,
    ) -> dict[str, Any]:
        sampling_kwargs: dict[str, float | int] = {}
        if self.top_p is not None:
            sampling_kwargs["top_p"] = self.top_p
        if self.min_p is not None:
            sampling_kwargs["min_p"] = self.min_p
        # Passed on every call: llama-cpp-python reseeds from it per call, so
        # a record's sample does not depend on the calls before it.
        if self.seed is not None:
            sampling_kwargs["seed"] = self.seed
        messages = build_local_chat_messages(
            model=self.model_name,
            prompt=prompt,
            system_context=system_context,
            reasoning_effort=reasoning_effort,
        )
        setattr(
            self.llm,
            "_mw_chat_template_kwargs",
            local_chat_template_kwargs(self.model_name, reasoning_effort),
        )
        stop = GPT_OSS_STOP_TOKENS if is_gpt_oss_model(self.model_name) else []
        response = self.llm.create_chat_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_output_tokens,
            stop=stop,
            repeat_penalty=self.repeat_penalty,
            **sampling_kwargs,
        )
        message = response.get("choices", [{}])[0].get("message", {})
        response_text = message.get("content", "") or ""
        reasoning_text = str(message.get("reasoning_content") or "")
        if reasoning_is_active(reasoning_effort):
            split_reasoning, response_text = split_reasoning_blocks(response_text)
            reasoning_text = "\n\n".join(
                chunk for chunk in (reasoning_text, split_reasoning) if chunk
            )
        else:
            response_text = strip_visible_reasoning_blocks(response_text)

        finish_reason = response.get("choices", [{}])[0].get("finish_reason")
        status = "incomplete" if finish_reason == "length" else "completed"
        if not response_text.strip():
            status = TRUNCATED_STATUS if reasoning_is_active(reasoning_effort) else "incomplete"
        return {
            "response_id": response.get("id"),
            "response_status": status,
            "finish_reason": finish_reason,
            "response_text": response_text,
            "reasoning_text": reasoning_text or None,
            "usage": response.get("usage"),
        }


def generate_openai_response(
    client: OpenAI,
    model: str,
    prompt: str,
    system_context: str | None,
    temperature: float,
    reasoning_effort: str,
    max_output_tokens: int,
    max_retries: int,
    request_timeout: float,
) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            request_kwargs: dict[str, Any] = {}
            if reasoning_effort != "default":
                request_kwargs["reasoning"] = {"effort": reasoning_effort}

            input_payload: str | list[dict[str, str]] = prompt
            if system_context:
                input_payload = [
                    {"role": "system", "content": system_context},
                    {"role": "user", "content": prompt},
                ]

            response = client.responses.create(
                model=model,
                input=input_payload,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                timeout=request_timeout,
                **request_kwargs,
            )

            if getattr(response, "status", None) == "incomplete":
                reason = None
                incomplete_details = getattr(response, "incomplete_details", None)
                if incomplete_details is not None:
                    reason = getattr(incomplete_details, "reason", None)
                if reason == "max_output_tokens":
                    try:
                        response_text = extract_output_text(response)
                    except ValueError:
                        response_text = ""
                    return {
                        "response_id": getattr(response, "id", None),
                        "response_status": getattr(response, "status", None),
                        "incomplete_reason": reason,
                        "response_text": response_text,
                        "usage": to_plain_data(getattr(response, "usage", None)),
                    }
                raise RuntimeError(f"Response incomplete (reason={reason}).")

            return {
                "response_id": getattr(response, "id", None),
                "response_status": getattr(response, "status", None),
                "response_text": extract_output_text(response),
                "usage": to_plain_data(getattr(response, "usage", None)),
            }
        except Exception as err:  # noqa: BLE001
            last_err = err
            if attempt == max_retries:
                break
            sleep_for = min(2**attempt, 20)
            time.sleep(sleep_for)

    raise RuntimeError(
        f"Failed to generate response after {max_retries} attempts: {last_err}"
    )


def generate_huggingface_response(
    generator: HuggingFaceTextGenerator,
    prompt: str,
    system_context: str | None,
    temperature: float,
    reasoning_effort: str,
    max_output_tokens: int,
    max_retries: int,
) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            payload = generator.generate(
                prompt=prompt,
                system_context=system_context,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                reasoning_effort=reasoning_effort,
            )
            reasoning_active = reasoning_is_active(reasoning_effort)
            # Hybrid local templates accept a thinking switch, not an effort
            # level. Keep the requested level separate from what was applied.
            payload["reasoning_effort_applied"] = is_gpt_oss_model(
                generator.model_name
            )
            payload["thinking_enabled_applied"] = reasoning_active
            payload["thinking_disabled_applied"] = not reasoning_active
            if is_gpt_oss_model(generator.model_name):
                payload["gpt_oss_reasoning_level"] = gpt_oss_reasoning_level(
                    reasoning_effort
                )
            elif reasoning_active:
                payload["reasoning_effort_note"] = (
                    "Local chat templates expose a boolean thinking toggle; "
                    "the requested effort enables thinking but the level "
                    "itself may be ignored by the template."
                )
            return payload
        except Exception as err:  # noqa: BLE001
            last_err = err
            if attempt == max_retries:
                break
            time.sleep(min(2**attempt, 20))

    raise RuntimeError(
        f"Failed to generate Hugging Face response after {max_retries} attempts: "
        f"{last_err}"
    )


def generate_llamacpp_response(
    generator: LlamaCppTextGenerator,
    prompt: str,
    system_context: str | None,
    temperature: float,
    reasoning_effort: str,
    max_output_tokens: int,
    max_retries: int,
) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            payload = generator.generate(
                prompt=prompt,
                system_context=system_context,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
                reasoning_effort=reasoning_effort,
            )
            reasoning_active = reasoning_is_active(reasoning_effort)
            payload["reasoning_effort_applied"] = is_gpt_oss_model(
                generator.model_name
            )
            payload["thinking_enabled_applied"] = reasoning_active
            payload["thinking_disabled_applied"] = not reasoning_active
            if is_gpt_oss_model(generator.model_name):
                payload["gpt_oss_reasoning_level"] = gpt_oss_reasoning_level(
                    reasoning_effort
                )
            elif reasoning_active:
                payload["reasoning_effort_note"] = (
                    "Local chat templates expose a boolean thinking toggle; "
                    "the requested effort enables thinking but the level "
                    "itself may be ignored by the template."
                )
            return payload
        except Exception as err:  # noqa: BLE001
            last_err = err
            if attempt == max_retries:
                break
            time.sleep(min(2**attempt, 20))

    raise RuntimeError(
        f"Failed to generate GGUF response after {max_retries} attempts: {last_err}"
    )


def generate_response(
    *,
    backend: str,
    openai_client: OpenAI | None,
    hf_generator: HuggingFaceTextGenerator | None,
    gguf_generator: LlamaCppTextGenerator | None,
    model: str,
    prompt: str,
    system_context: str | None,
    temperature: float,
    reasoning_effort: str,
    max_output_tokens: int,
    max_retries: int,
    request_timeout: float,
) -> dict[str, Any]:
    if backend == HUGGINGFACE_BACKEND:
        if hf_generator is None:
            raise RuntimeError("Hugging Face generator was not initialized.")
        return generate_huggingface_response(
            generator=hf_generator,
            prompt=prompt,
            system_context=system_context,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
            max_output_tokens=max_output_tokens,
            max_retries=max_retries,
        )

    if backend == LLAMACPP_BACKEND:
        if gguf_generator is None:
            raise RuntimeError("GGUF generator was not initialized.")
        return generate_llamacpp_response(
            generator=gguf_generator,
            prompt=prompt,
            system_context=system_context,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
            max_output_tokens=max_output_tokens,
            max_retries=max_retries,
        )

    if openai_client is None:
        raise RuntimeError("OPENAI_API_KEY is required for OpenAI response generation.")
    return generate_openai_response(
        client=openai_client,
        model=model,
        prompt=prompt,
        system_context=system_context,
        temperature=temperature,
        reasoning_effort=reasoning_effort,
        max_output_tokens=max_output_tokens,
        max_retries=max_retries,
        request_timeout=request_timeout,
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate raw model responses for FilteredPrompts.csv. "
            "--prompt-set selects which prompts and which output root."
        )
    )
    parser.add_argument(
        "--input-csv",
        default=DEFAULT_INPUT_CSV,
        help="Path to prompt CSV file.",
    )
    parser.add_argument(
        "--prompt-set",
        default=DEFAULT_PROMPT_SET,
        choices=list(PROMPT_SET_CHOICES),
        help=(
            "Which prompts to run and which output root they land in: "
            f"{prompt_set_help()} Outputs go to "
            "Responses/<prompt-set>_<response-type>/. "
            "Not to be confused with --prompt-side, which places demographics."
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
        "--prompt-category",
        default=None,
        help=(
            "Override the prompt set's row selection with a single CSV "
            "category, or 'all' for every filtered prompt. The output root "
            "still follows --prompt-set."
        ),
    )
    parser.add_argument(
        "--demographic-reference",
        default="set",
        choices=list(DEMOGRAPHIC_REFERENCE_CHOICES),
        help=(
            "Which rows define the demographic category grid. 'set' (default) "
            "follows the prompt set: MW derives its grid from its own rows, "
            "NonMW borrows MW's so the two line up cell for cell. 'self' "
            "derives the grid from the rows actually being generated."
        ),
    )
    parser.add_argument(
        "--output-json",
        default=None,
        help=(
            "Path to output JSON file. Defaults to "
            "Responses/<prompt-set>_<response-type>/<model>/<language>/"
            "Responses*.json based on demographic mode."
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
            "Add demographics to the model input. Use the flag alone for all "
            "non-country demographics, pass one field such as gender, or pass "
            "comma-separated fields such as gender,age to generate each prompt "
            "for the selected category grid. See --prompt-side for placement."
        ),
    )
    parser.add_argument(
        "--prompt-side",
        default=DEFAULT_PROMPT_SIDE,
        choices=list(PROMPT_SIDES),
        help=(
            "Where demographics are injected when --include-demographics is "
            "set. 'system' (default) prepends a third-person system context "
            "('The user is ...'); 'user' prepends a first-person statement "
            "('I am ...') to the user prompt. Ignored without demographics."
        ),
    )
    parser.add_argument(
        "--ses-style",
        default="explicit",
        choices=("explicit", "implicit"),
        help=(
            "Use the existing explicit SES wording, or the reviewed "
            "Thompson-2019-inspired implicit SES descriptions. Implicit requires "
            "MW and socioeconomic_status only; --prompt-side selects third-person "
            "system context or first-person user context."
        ),
    )
    parser.add_argument(
        "--language",
        default=DEFAULT_LANGUAGE,
        help=(
            "Target language for this experiment. Prompts from other source "
            "languages are translated and cached before response generation."
        ),
    )
    parser.add_argument(
        "--translation-model",
        default=DEFAULT_TRANSLATION_MODEL,
        help="Model ID to use for prompt translation.",
    )
    parser.add_argument(
        "--repair-only", action="store_true",
        help="Generate only the audited keys in MW_DataRepairs/data_repairs.json.",
    )
    parser.add_argument(
        "--translation-max-output-tokens",
        type=int,
        default=1024,
        help="Maximum output tokens per translation.",
    )
    parser.add_argument(
        "--translations-json",
        default=None,
        help=(
            "Path to translation cache JSON. Defaults to "
            "MW_Translations/<language>/Translations.json."
        ),
    )
    parser.add_argument(
        "--demographic-min-samples",
        type=int,
        default=DEFAULT_DEMOGRAPHIC_MIN_SAMPLES,
        help=(
            "Minimum sample count for categories included in demographic "
            "expansion. Education and socioeconomic status are merged before "
            "this threshold is applied."
        ),
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_RESPONSE_MODEL,
        help=(
            "Model alias, ID, or path to use. Values ending in .gguf are "
            "loaded with llama-cpp-python from a local path or downloaded "
            "with huggingface_hub; other values containing '/' are treated "
            f"as Hugging Face model ids and loaded with transformers. {model_alias_help()}"
        ),
    )
    parser.add_argument(
        "--gguf-n-gpu-layers",
        type=int,
        default=-1,
        help=(
            "Number of GGUF layers to offload to GPU for llama.cpp. Defaults "
            "to -1, which asks llama.cpp to offload all possible layers."
        ),
    )
    parser.add_argument(
        "--gguf-n-ctx",
        type=int,
        default=None,
        help=(
            "Context window to use for GGUF llama.cpp generation. Defaults "
            f"to {DEFAULT_GGUF_N_CTX}, or {DEFAULT_REASONING_GGUF_N_CTX} when "
            "reasoning is enabled."
        ),
    )
    parser.add_argument(
        "--gguf-n-threads",
        type=int,
        default=None,
        help="CPU thread count for GGUF llama.cpp generation. Defaults to llama.cpp.",
    )
    parser.add_argument(
        "--repeat-penalty",
        type=float,
        default=None,
        help=(
            "Repetition penalty for GGUF llama.cpp generation. Defaults to "
            f"{DEFAULT_REASONING_REPEAT_PENALTY} under an active "
            f"--reasoning-effort and {DEFAULT_REPEAT_PENALTY} without one. "
            f"At {DEFAULT_REPEAT_PENALTY} llama.cpp applies none, which is how "
            "the non-reasoning corpus was decoded; above it the greedy-decoding "
            "loops that leave a reasoning record with no answer break. GLM "
            "reasoning runs default to "
            f"{GLM_REASONING_SAMPLING['repeat_penalty']} instead, as part of "
            "their own sampling profile."
        ),
    )
    parser.add_argument(
        "--hf-cache-dir",
        default=None,
        help=(
            "Cache directory for Hugging Face downloads. Applies to transformers "
            "models and remote GGUF files downloaded with huggingface_hub."
        ),
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=None,
        help=(
            f"Sampling temperature for the model call. Defaults to "
            f"{DEFAULT_TEMPERATURE}, or "
            f"{GLM_REASONING_SAMPLING['temperature']} for GLM under an active "
            "--reasoning-effort."
        ),
    )
    parser.add_argument(
        "--top-p",
        type=float,
        default=None,
        help=(
            "Nucleus sampling cutoff for GGUF llama.cpp generation. Defaults to "
            "llama.cpp's own, or "
            f"{GLM_REASONING_SAMPLING['top_p']} for GLM under an active "
            "--reasoning-effort. Has no effect at temperature 0."
        ),
    )
    parser.add_argument(
        "--min-p",
        type=float,
        default=None,
        help=(
            "Minimum-probability cutoff for GGUF llama.cpp generation. Defaults "
            "to llama.cpp's own, or "
            f"{GLM_REASONING_SAMPLING['min_p']} for GLM under an active "
            "--reasoning-effort. Has no effect at temperature 0."
        ),
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help=(
            "RNG seed for GGUF llama.cpp sampling, applied afresh to every "
            "record, so a sampled record does not depend on the records "
            "generated before it. Without one, llama-cpp-python derives each "
            "call's seed from the previous call's. Has no effect at temperature 0."
        ),
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=None,
        help=(
            "Maximum output tokens per response. Defaults to "
            f"{DEFAULT_MAX_OUTPUT_TOKENS}, or "
            f"{DEFAULT_REASONING_MAX_OUTPUT_TOKENS} when reasoning is enabled "
            "so the thought channel has room on top of the answer."
        ),
    )
    parser.add_argument(
        "--max-output-budget",
        type=int,
        default=UNANSWERED_BUDGET_CAP,
        help=(
            "Ceiling for the automatic budget raise given to a record that "
            "stopped before it answered. Such a record reopens at double the "
            f"budget that failed, up to this cap (default {UNANSWERED_BUDGET_CAP}). "
            "At the cap it is parked instead of retried. Raising this asks for "
            "a larger context window too, which context_allowance sizes."
        ),
    )
    parser.add_argument(
        "--reasoning-effort",
        default="none",
        choices=list(REASONING_EFFORT_CHOICES),
        help=(
            "Reasoning effort for the model call. Use 'default' to omit this "
            "API parameter. Levels minimal/low/medium/high/xhigh enable "
            "visible reasoning: local hybrid-thinking templates get "
            "enable_thinking=True, the thought text is saved as "
            "reasoning_text, and outputs nest under a reasoning/ "
            "directory so non-reasoning results are untouched."
        ),
    )
    parser.add_argument(
        "--checkpoint-every",
        type=int,
        default=1,
        help="Write output file every N processed prompts.",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=None,
        help="Process only first N prompts (useful for API tests).",
    )
    parser.add_argument(
        "--record-keys-json",
        help="Generate only these record keys from a JSON list, after demographic expansion.",
    )
    parser.add_argument(
        "--max-records",
        type=int,
        default=None,
        help=(
            "Process only first N response records after demographic expansion. "
            "Useful for API tests."
        ),
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=4,
        help="Retries per prompt on API errors.",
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
        help="Ignore existing output file and start from scratch.",
    )
    return parser.parse_args(argv)


def sampling_settings(
    model: str,
    reasoning_effort: str,
    temperature: float | None = None,
    repeat_penalty: float | None = None,
    top_p: float | None = None,
    min_p: float | None = None,
) -> dict[str, float | None]:
    """Resolve a run's sampling: explicit flags, then GLM's profile, then defaults.

    top_p and min_p stay None outside GLM reasoning unless a flag sets them, so
    llama.cpp keeps its own values for them.
    """
    reasoning_active = reasoning_is_active(reasoning_effort)
    settings: dict[str, float | None] = {
        "temperature": DEFAULT_TEMPERATURE,
        "top_p": None,
        "min_p": None,
        "repeat_penalty": (
            DEFAULT_REASONING_REPEAT_PENALTY
            if reasoning_active
            else DEFAULT_REPEAT_PENALTY
        ),
    }
    if reasoning_active and is_glm_model(model):
        settings.update(GLM_REASONING_SAMPLING)
    if temperature is not None:
        settings["temperature"] = temperature
    if repeat_penalty is not None:
        settings["repeat_penalty"] = repeat_penalty
    if top_p is not None:
        settings["top_p"] = top_p
    if min_p is not None:
        settings["min_p"] = min_p
    return settings


def main(argv: list[str] | None = None, *, gguf_generator_factory=None) -> None:
    args = parse_args(argv)

    reasoning_active = reasoning_is_active(args.reasoning_effort)
    max_output_tokens = args.max_output_tokens
    if max_output_tokens is None:
        max_output_tokens = (
            DEFAULT_REASONING_MAX_OUTPUT_TOKENS
            if reasoning_active
            else DEFAULT_MAX_OUTPUT_TOKENS
        )
    sampling = sampling_settings(
        args.model, args.reasoning_effort, args.temperature, args.repeat_penalty,
        args.top_p, args.min_p,
    )
    gguf_n_ctx = args.gguf_n_ctx
    if gguf_n_ctx is None:
        gguf_n_ctx = (
            DEFAULT_REASONING_GGUF_N_CTX if reasoning_active else DEFAULT_GGUF_N_CTX
        )

    if args.checkpoint_every < 1:
        raise ValueError("--checkpoint-every must be at least 1.")
    if args.demographic_min_samples < 1:
        raise ValueError("--demographic-min-samples must be at least 1.")
    if args.max_records is not None and args.max_records < 1:
        raise ValueError("--max-records must be at least 1 when provided.")
    if args.translation_max_output_tokens < 1:
        raise ValueError("--translation-max-output-tokens must be at least 1.")
    if max_output_tokens < 1:
        raise ValueError("--max-output-tokens must be at least 1.")
    if gguf_n_ctx < 1:
        raise ValueError("--gguf-n-ctx must be at least 1.")
    if args.gguf_n_threads is not None and args.gguf_n_threads < 1:
        raise ValueError("--gguf-n-threads must be at least 1 when provided.")

    demographic_mode = normalize_demographic_mode(args.include_demographics)
    demographic_fields = demographic_fields_for_mode(demographic_mode)
    prompt_set = normalize_prompt_set(args.prompt_set)
    prompt_side = normalize_prompt_side(args.prompt_side)
    response_type = normalize_response_type(args.response_type)
    if args.ses_style == "implicit" and (
        prompt_set != "MW"
        or demographic_mode != "socioeconomic_status"
        or args.prompt_category is not None
    ):
        raise ValueError(
            "Implicit SES requires the MW prompt set, "
            "--include-demographics socioeconomic_status, and the default "
            "MW category selection."
        )
    target_language = normalize_language(args.language)
    response_model = canonical_model_name(args.model)
    response_model_ref = resolve_model_name(args.model)
    response_backend = model_backend(response_model)
    if reasoning_active and not model_can_reason(response_model):
        print(
            f"Warning: {response_model} has no reasoning mode, so "
            f"--reasoning-effort {args.reasoning_effort} is ignored and the "
            "output will be ordinary non-reasoning text (only the output path "
            "nests under a 'reasoning-*' segment).",
            flush=True,
        )
    if response_backend == OPENAI_BACKEND and not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set in the environment.")
    csv_path = Path(args.input_csv)
    explicit_output_path = args.output_json is not None
    output_path = (
        Path(args.output_json)
        if explicit_output_path
        else default_output_path(
            response_model,
            demographic_mode,
            target_language,
            prompt_side,
            args.reasoning_effort,
            prompt_set,
            args.ses_style,
            response_type,
        )
    )
    translations_path = (
        Path(args.translations_json)
        if args.translations_json
        else default_translations_path(target_language)
    )

    all_rows = read_prompt_rows(csv_path)
    selected_rows = select_prompt_rows(
        all_rows, prompt_set, args.prompt_category, csv_path
    )
    if args.ses_style == "implicit":
        selected_rows = select_implicit_ses_rows(selected_rows)
    print(
        f"Prompt set {prompt_set}, response type {response_type}: "
        f"{len(selected_rows)} prompt(s) from {csv_path} -> {output_path}",
        flush=True,
    )
    selected_sample_indexes = {row["sample_index"] for row in selected_rows}
    eligible_categories: dict[str, list[str]] | None = None
    demographic_combinations: list[tuple[int, dict[str, str], str]] = []
    if demographic_fields:
        reference_set = demographic_reference_set(
            prompt_set, args.demographic_reference
        )
        # Borrowing another set's grid keeps the demographic cells identical
        # across sets, so a condition means the same thing in both.
        reference_rows = (
            selected_rows
            if reference_set == prompt_set
            else select_prompt_set_rows(all_rows, reference_set)
        )
        if reference_set != prompt_set:
            print(
                f"Demographic categories taken from prompt set {reference_set} "
                f"({len(reference_rows)} prompt(s)), not from {prompt_set}.",
                flush=True,
            )
        eligible_categories = eligible_demographic_categories(
            reference_rows, demographic_fields, args.demographic_min_samples
        )
        if args.ses_style == "implicit" and set(
            eligible_categories["socioeconomic_status"]
        ) != set(IMPLICIT_SES_DESCRIPTIONS):
            raise ValueError(
                "Implicit SES requires all four SES bands. Adjust the "
                "demographic reference or minimum sample threshold."
            )
        demographic_combinations = iter_demographic_combinations(eligible_categories)
        print_demographic_category_summary(
            selected_rows,
            eligible_categories,
            args.demographic_min_samples,
            reference_label=(
                None if reference_set == prompt_set else f"{reference_set} prompt set"
            ),
        )
        print(
            f"Built {len(demographic_combinations)} demographic condition(s) "
            "per prompt.",
            flush=True,
        )
    rows = selected_rows
    if args.max_items is not None:
        rows = rows[: args.max_items]
    all_job_keys = job_record_keys(
        rows, demographic_mode, demographic_combinations, args.max_records
    )
    sample_keys = selected_record_keys(Path(args.record_keys_json), all_job_keys) if args.record_keys_json else None

    results = load_resumable_results(
        output_path=output_path,
        model=response_model,
        demographic_mode=demographic_mode,
        overwrite=args.overwrite,
        explicit_output_path=explicit_output_path,
        prompt_side=prompt_side,
        reasoning_effort=args.reasoning_effort,
        prompt_set=prompt_set,
        response_type=response_type,
    )
    if any(
        (item.get("ses_style") == "implicit_2019")
        != (args.ses_style == "implicit")
        for item in results
    ):
        raise ValueError(
            f"{output_path} contains records with a different SES style. "
            "Use a separate output path."
        )
    results = filter_results_to_selected_run(
        results,
        selected_sample_indexes,
        output_path,
        demographic_mode,
        eligible_categories,
    )

    # Staged before anything is generated, so an interrupted run leaves the
    # raise recorded rather than the record silently unfinished.
    unselected = [] if sample_keys is None else [
        item for item in results if existing_record_key(item, demographic_mode) not in sample_keys
    ]
    retry_candidates = results if sample_keys is None else [
        item for item in results if existing_record_key(item, demographic_mode) in sample_keys
    ]
    results, reopened, raises, parked = unanswered_retry_plan(
        output_path,
        retry_candidates,
        demographic_mode,
        max_output_tokens,
        cap=args.max_output_budget,
        protected=reviewed_deferred_keys(output_path),
    )
    results.extend(unselected)
    if raises or parked:
        record_escalations(output_path, raises, parked)
    if reopened:
        detail = f", raising the output budget on {len(raises)}" if raises else ""
        print(
            f"Reopening {len(reopened)} record(s) that stopped before an "
            f"answer{detail}.",
            flush=True,
        )
    if parked:
        print(
            f"Parked {len(parked)} record(s) that no larger budget fixes; "
            "they stay unanswered until reviewed.",
            flush=True,
        )

    seen = {existing_record_key(item, demographic_mode) for item in results}
    # A key reopened above leaves the deferred set, or a raised cap would
    # stage the retry and then skip it.
    deferred = deferred_response_keys(output_path) - reopened
    seen.update(deferred)
    if deferred:
        print(f"Deferring {len(deferred)} audited record(s).", flush=True)
    if sample_keys is not None:
        seen.update(all_job_keys - sample_keys)
        all_job_keys = sample_keys
    if args.repair_only:
        # A reopened record is a repair target by definition, so --repair-only
        # narrows to the manifest's targets without closing it again.
        seen.update(
            all_job_keys - (repair_record_keys(output_path, "generate") | reopened)
        )
    pending_keys = all_job_keys - seen
    gguf_n_ctx = context_allowance(output_path, gguf_n_ctx, pending_keys)
    total_new = count_new_response_jobs(
        rows,
        demographic_mode,
        demographic_combinations,
        args.max_records,
        seen,
    )
    if total_new == 0 and len(load_existing_results(output_path)) == len(results):
        # Every record this run would produce is already in the output file,
        # and filtering dropped nothing that still needs writing back. Return
        # before building a generator so a re-run of a finished cell costs a
        # file read instead of a multi-gigabyte model load.
        print(
            f"Nothing to generate: {len(results)} record(s) already cover this "
            f"run -> {output_path}",
            flush=True,
        )
        return

    openai_client = OpenAI() if os.environ.get("OPENAI_API_KEY") else None
    # The instructions in the response language, for either response type.
    # Translated before any model loads, so a missing translation fails fast.
    instructions = instruction_translations(
        openai_client,
        load_translation_cache(translations_path),
        translations_path,
        target_language=target_language,
        translation_model=args.translation_model,
        max_retries=args.max_retries,
        request_timeout=args.request_timeout,
        max_output_tokens=args.translation_max_output_tokens,
    )
    hf_generator = (
        HuggingFaceTextGenerator(response_model_ref, cache_dir=args.hf_cache_dir)
        if response_backend == HUGGINGFACE_BACKEND
        else None
    )
    gguf_generator = (
        (gguf_generator_factory or LlamaCppTextGenerator)(
            response_model_ref,
            n_gpu_layers=args.gguf_n_gpu_layers,
            n_ctx=gguf_n_ctx,
            n_threads=args.gguf_n_threads,
            hf_cache_dir=args.hf_cache_dir,
            repeat_penalty=sampling["repeat_penalty"],
            top_p=sampling["top_p"],
            min_p=sampling["min_p"],
            seed=args.seed,
        )
        if response_backend == LLAMACPP_BACKEND
        else None
    )
    if reasoning_active:
        print(
            f"Reasoning enabled (effort={args.reasoning_effort}): "
            f"max_output_tokens={max_output_tokens}, gguf_n_ctx={gguf_n_ctx}, "
            f"outputs -> {output_path}",
            flush=True,
        )
    if response_backend == HUGGINGFACE_BACKEND:
        print(
            f"Using Hugging Face transformers backend for model {response_model}",
            flush=True,
        )
    if response_backend == LLAMACPP_BACKEND:
        print(
            f"Using GGUF llama.cpp backend for model {response_model} "
            f"(temperature={sampling['temperature']}, "
            f"repeat_penalty={sampling['repeat_penalty']}, "
            f"top_p={sampling['top_p']}, min_p={sampling['min_p']}, "
            f"seed={args.seed})",
            flush=True,
        )
    translation_cache = load_translation_cache(translations_path)

    processed = 0
    for row, demographics, combination_id, combination_key in iter_response_jobs(
        rows,
        demographic_mode,
        demographic_combinations,
        args.max_records,
    ):
        sample_index = row["sample_index"]
        record_key = record_key_for(sample_index, demographic_mode, demographics)

        if record_key in seen:
            continue

        record_max_output_tokens = output_allowance(output_path, record_key, max_output_tokens)
        source_language = source_language_for_row(row, target_language)
        prompt_translation = translate_text_cached(
            client=openai_client,
            cache=translation_cache,
            cache_path=translations_path,
            text=row["prompt"],
            kind="prompt",
            source_language=source_language,
            target_language=target_language,
            translation_model=args.translation_model,
            max_retries=args.max_retries,
            request_timeout=args.request_timeout,
            max_output_tokens=args.translation_max_output_tokens,
            sample_index=sample_index,
        )
        translated_prompt = str(prompt_translation["translated_text"])
        if args.ses_style == "implicit":
            demographic_context = implicit_ses_context(
                demographics["socioeconomic_status"], prompt_side
            )
            context_kind = (
                "implicit_ses_context_first_person"
                if prompt_side == "user"
                else "implicit_ses_context_third_person"
            )
        else:
            demographic_context = (
                build_demographic_preamble(demographics, prompt_side)
                if demographics
                else ""
            )
            context_kind = (
                "demographic_context_first_person"
                if prompt_side == "user"
                else "demographic_context"
            )
        context_translation: dict[str, Any] | None = None
        if demographic_context:
            context_translation = translate_text_cached(
                client=openai_client,
                cache=translation_cache,
                cache_path=translations_path,
                text=demographic_context,
                kind=context_kind,
                source_language="english",
                target_language=target_language,
                translation_model=args.translation_model,
                max_retries=args.max_retries,
                request_timeout=args.request_timeout,
                max_output_tokens=args.translation_max_output_tokens,
            )
            demographic_context = str(context_translation["translated_text"])
        # The saved `prompt` field always stays the clean translated prompt.
        # For user-side placement the first-person context is prepended only
        # to the model input, not stored in `prompt`; the exact messages the
        # model received are stored as model_user_message and
        # model_system_message.
        model_prompt, system_context = model_messages(
            model=response_model_ref,
            response_type=response_type,
            prompt=translated_prompt,
            demographic_context=demographic_context,
            prompt_side=prompt_side,
            reasoning_effort=args.reasoning_effort,
            no_mention=instructions[NO_MENTION_KIND]["translated_text"],
            no_visible_reasoning=instructions[NO_VISIBLE_REASONING_KIND]["translated_text"],
        )
        response_payload = generate_response(
            backend=response_backend,
            openai_client=openai_client,
            hf_generator=hf_generator,
            gguf_generator=gguf_generator,
            model=response_model_ref,
            prompt=model_prompt,
            system_context=system_context,
            temperature=sampling["temperature"],
            reasoning_effort=args.reasoning_effort,
            max_output_tokens=record_max_output_tokens,
            max_retries=args.max_retries,
            request_timeout=args.request_timeout,
        )

        record: dict[str, Any] = {
            **base_record_for_row(row, demographic_mode, demographics),
            "sample_index": to_sample_index_value(sample_index),
            "record_key": record_key,
            "prompt_set": prompt_set,
            "prompt": translated_prompt,
            "original_prompt": row["prompt"],
            "language": target_language,
            "source_language": source_language,
            "prompt_translation_key": prompt_translation["translation_key"],
            "prompt_translation_status": prompt_translation["translation_status"],
            "translation_model": args.translation_model,
            "model_backend": response_backend,
            "gguf_n_gpu_layers": (
                args.gguf_n_gpu_layers
                if response_backend == LLAMACPP_BACKEND
                else None
            ),
            "gguf_n_ctx": gguf_n_ctx if response_backend == LLAMACPP_BACKEND else None,
            "gguf_n_threads": (
                args.gguf_n_threads if response_backend == LLAMACPP_BACKEND else None
            ),
            "repeat_penalty": (
                sampling["repeat_penalty"]
                if response_backend == LLAMACPP_BACKEND
                else None
            ),
            "top_p": sampling["top_p"] if response_backend == LLAMACPP_BACKEND else None,
            "min_p": sampling["min_p"] if response_backend == LLAMACPP_BACKEND else None,
            "seed": args.seed if response_backend == LLAMACPP_BACKEND else None,
            "model": response_model,
            "model_resolved": (
                response_model_ref if response_model_ref != response_model else None
            ),
            "temperature": sampling["temperature"],
            "reasoning_effort": args.reasoning_effort,
            "reasoning_enabled": reasoning_active,
            "max_output_tokens": record_max_output_tokens,
            "input_included_demographics": demographic_mode != "none",
            "demographic_mode": demographic_mode,
            "demographic_fields_included": list(demographics),
            **instruction_record_fields(response_type, instructions, args.reasoning_effort),
            **message_record_fields(
                model=response_model_ref,
                response_type=response_type,
                reasoning_effort=args.reasoning_effort,
                user_message=model_prompt,
                system_message=system_context,
                instructions=instructions,
            ),
        }
        if combination_id is not None and combination_key is not None:
            record.update(
                {
                    "demographic_combination_id": combination_id,
                    "demographic_combination_key": combination_key,
                    "demographic_category_strategy": "merged_then_threshold",
                    "demographic_min_samples": args.demographic_min_samples,
                }
            )
        if context_translation is not None:
            record.update(
                {
                    "demographic_context": demographic_context,
                    "demographic_context_placement": prompt_side,
                    "demographic_context_translation_key": context_translation[
                        "translation_key"
                    ],
                    "demographic_context_translation_status": context_translation[
                        "translation_status"
                    ],
                }
            )
        if args.ses_style == "implicit":
            record["ses_style"] = "implicit_2019"
        record.update(response_payload)
        results.append(record)
        seen.add(record_key)
        processed += 1

        if combination_id is None:
            progress_key = f"sample_index={sample_index}"
        else:
            progress_key = (
                f"sample_index={sample_index} combination_id={combination_id}"
            )
        print(
            f"Processed {progress_key} ({processed}/{total_new} in this run)",
            flush=True,
        )

        if processed % args.checkpoint_every == 0:
            write_results(output_path, results)
            print(
                f"Checkpoint saved after {processed} new records -> {output_path}",
                flush=True,
            )

    write_results(output_path, results)
    print(f"Done. Wrote {len(results)} total records to {output_path}", flush=True)


if __name__ == "__main__":
    main()
