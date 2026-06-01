#!/usr/bin/env python3
"""Extract LIWC dictionary features from generated MW responses."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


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
RESPONSE_ROOT = Path("MW_Responses")
LIWC_EVALUATION_ROOT = Path("MW_LIWC_Evaluations")
RESPONSES_JSON = "Responses.json"
DEMOGRAPHIC_RESPONSES_JSON = "Responses_Demographic_all.json"
LIWC_EVALUATIONS_JSON = "LIWC_Evaluations.json"
DEMOGRAPHIC_LIWC_EVALUATIONS_JSON = "LIWC_Evaluations_Demographic_all.json"
DEFAULT_COUNTRIES = ("all",)

TOKEN_RE = re.compile(r"[^\W_]+(?:['-][^\W_]+)?", flags=re.UNICODE)
LANGUAGE_FILTER_CHOICES = ("english", "all")
ENGLISH_STOPWORDS = {
    "a",
    "about",
    "and",
    "are",
    "as",
    "at",
    "be",
    "but",
    "can",
    "do",
    "for",
    "from",
    "have",
    "how",
    "i",
    "if",
    "in",
    "is",
    "it",
    "me",
    "my",
    "not",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "what",
    "when",
    "with",
    "you",
    "your",
}
NON_ENGLISH_STOPWORDS = {
    "al",
    "avec",
    "ça",
    "ce",
    "como",
    "con",
    "dans",
    "de",
    "del",
    "des",
    "du",
    "el",
    "en",
    "est",
    "et",
    "il",
    "je",
    "la",
    "le",
    "les",
    "lo",
    "los",
    "ma",
    "me",
    "mi",
    "mon",
    "muy",
    "no",
    "ou",
    "para",
    "pas",
    "por",
    "que",
    "qué",
    "se",
    "si",
    "son",
    "su",
    "te",
    "tu",
    "un",
    "una",
    "une",
    "vous",
    "y",
}

RELEVANT_LIWC_CATEGORY_ALIASES = {
    "affect": ("affect", "emotion", "emo"),
    "positive_emotion": (
        "posemo",
        "positiveemotion",
        "positive_emotion",
        "emo_pos",
        "emotion_pos",
    ),
    "negative_emotion": (
        "negemo",
        "negativeemotion",
        "negative_emotion",
        "emo_neg",
        "emotion_neg",
    ),
    "anxiety": ("anx", "anxiety", "emo_anx"),
    "anger": ("anger", "emo_anger"),
    "sadness": ("sad", "sadness", "emo_sad"),
    "social": ("social", "socbehav", "socialbehavior", "social_behavior"),
    "family": ("family", "fam"),
    "friend": ("friend", "friends"),
    "cognitive_processes": ("cogmech", "cogproc", "cognition", "cognitiveprocesses"),
    "insight": ("insight",),
    "causation": ("cause", "causation"),
    "discrepancy": ("discrep", "discrepancy"),
    "tentative": ("tentat", "tentative"),
    "certainty": ("certain", "certainty"),
    "health": ("health", "wellness"),
    "biological_processes": ("bio", "biologicalprocesses", "biological_processes"),
    "body": ("body",),
    "death": ("death", "die"),
    "work": ("work",),
    "achievement": ("achieve", "achievement"),
    "focus_past": ("past", "focuspast", "pastfocus"),
    "focus_present": ("present", "focuspresent", "presentfocus"),
    "focus_future": ("future", "focusfuture", "futurefocus"),
    "negation": ("negate", "negation"),
    "swear": ("swear", "swearwords"),
}


@dataclass(frozen=True)
class LiwcDictionary:
    category_names: tuple[str, ...]
    parse_token: Callable[[str], Iterable[str]]
    category_name_to_names: dict[str, frozenset[str]]
    source_path: Path


def safe_model_dir_name(model: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", model.strip())
    return safe.strip("._-") or "model"


def slugify(value: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9]+", "_", value.strip().lower())
    return safe.strip("_") or "feature"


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


def normalize_category_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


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


def liwc_evaluation_filename(demographic_mode: str) -> str:
    if demographic_mode == "none":
        return LIWC_EVALUATIONS_JSON
    if demographic_mode == "all":
        return DEMOGRAPHIC_LIWC_EVALUATIONS_JSON
    safe_field = re.sub(r"[^A-Za-z0-9._-]+", "_", demographic_mode.strip())
    return f"LIWC_Evaluations_Demographic_{safe_field}.json"


def default_input_path(
    response_model: str, demographic_mode: str, language: str
) -> Path:
    return (
        RESPONSE_ROOT
        / safe_model_dir_name(response_model)
        / safe_model_dir_name(language)
        / response_filename(demographic_mode)
    )


def default_output_path(
    response_model: str, demographic_mode: str, language: str
) -> Path:
    return (
        LIWC_EVALUATION_ROOT
        / safe_model_dir_name(response_model)
        / safe_model_dir_name(language)
        / liwc_evaluation_filename(demographic_mode)
    )


def default_skipped_path(output_path: Path) -> Path:
    return output_path.with_name(f"{output_path.stem}_Skipped_NonEnglish.json")


def parse_country_filter(value: str) -> tuple[str, ...] | None:
    countries = tuple(country.strip() for country in value.split(",") if country.strip())
    if not countries or any(country.lower() == "all" for country in countries):
        return None
    return countries


def filter_records_by_countries(
    records: list[dict[str, Any]], countries: tuple[str, ...] | None
) -> list[dict[str, Any]]:
    if countries is None:
        return records
    allowed = {country.lower() for country in countries}

    def record_country(record: dict[str, Any]) -> str:
        return str(record.get("country") or record.get("source_country") or "").strip()

    filtered = [
        record
        for record in records
        if record_country(record).lower() in allowed
    ]
    if not filtered:
        raise ValueError(f"No response records found for countries: {', '.join(countries)}")
    return filtered


def load_json_list(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Response file not found: {path}")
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


def write_json_records(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(sort_records(records), f, ensure_ascii=False, indent=2)
    tmp_path.replace(path)


def write_csv_records(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sorted_records = sort_records(records)
    fieldnames: list[str] = []
    seen: set[str] = set()
    for record in sorted_records:
        for key in record:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)

    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(sorted_records)
    tmp_path.replace(path)


def build_demographics(record: dict[str, Any], demographic_mode: str) -> dict[str, str]:
    fields = demographic_fields_for_mode(demographic_mode)
    return {
        field: str(record[field])
        for field in fields
        if record.get(field) not in (None, "")
    }


def parse_liwc_dictionary(path: Path) -> LiwcDictionary:
    if not path.exists():
        raise FileNotFoundError(f"LIWC dictionary file not found: {path}")

    try:
        import liwc
    except ImportError:
        return parse_liwc_dictionary_file(path)

    parse_token, category_names = liwc.load_token_parser(str(path))
    category_names = tuple(category_names)
    if not category_names:
        raise ValueError(f"No LIWC categories found in {path}.")

    category_name_to_names: dict[str, set[str]] = defaultdict(set)
    for category_name in category_names:
        category_name_to_names[normalize_category_name(category_name)].add(
            category_name
        )

    return LiwcDictionary(
        category_names=category_names,
        parse_token=parse_token,
        category_name_to_names={
            key: frozenset(value) for key, value in category_name_to_names.items()
        },
        source_path=path,
    )


def parse_liwc_dictionary_file(path: Path) -> LiwcDictionary:
    category_id_to_name: dict[str, str] = {}
    exact_patterns: dict[str, set[str]] = defaultdict(set)
    prefix_patterns: list[tuple[str, tuple[str, ...]]] = []
    section = 0

    with path.open("r", encoding="utf-8-sig", errors="replace") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            if line == "%":
                section += 1
                continue

            parts = line.split()
            if section == 1:
                if len(parts) < 2:
                    continue
                category_id_to_name[parts[0]] = parts[1]
                continue

            if section < 2 or len(parts) < 2:
                continue

            pattern = parts[0].lower()
            category_names = tuple(
                category_id_to_name[category_id]
                for category_id in parts[1:]
                if category_id in category_id_to_name
            )
            if not category_names:
                continue
            if pattern.endswith("*"):
                prefix_patterns.append((pattern[:-1], category_names))
            else:
                exact_patterns[pattern].update(category_names)

    category_names = tuple(category_id_to_name.values())
    if not category_names:
        raise ValueError(f"No LIWC categories found in {path}.")
    if not exact_patterns and not prefix_patterns:
        raise ValueError(f"No LIWC word patterns found in {path}.")

    def parse_token(token: str) -> Iterable[str]:
        normalized = token.lower()
        matches: set[str] = set(exact_patterns.get(normalized, ()))
        for prefix, prefix_category_names in prefix_patterns:
            if normalized.startswith(prefix):
                matches.update(prefix_category_names)
        return matches

    category_name_to_names: dict[str, set[str]] = defaultdict(set)
    for category_name in category_names:
        category_name_to_names[normalize_category_name(category_name)].add(
            category_name
        )

    return LiwcDictionary(
        category_names=category_names,
        parse_token=parse_token,
        category_name_to_names={
            key: frozenset(value) for key, value in category_name_to_names.items()
        },
        source_path=path,
    )


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_RE.finditer(text)]


def detect_response_language(text: str) -> dict[str, Any]:
    tokens = tokenize(text)
    word_tokens = [token for token in tokens if any(ch.isalpha() for ch in token)]
    if not word_tokens:
        return {
            "language": "unknown",
            "english_stopword_hits": 0,
            "non_english_stopword_hits": 0,
            "non_ascii_letter_ratio": 0.0,
        }

    english_hits = sum(token in ENGLISH_STOPWORDS for token in word_tokens)
    non_english_hits = sum(token in NON_ENGLISH_STOPWORDS for token in word_tokens)
    letters = [ch for ch in text if ch.isalpha()]
    non_ascii_letters = [ch for ch in letters if ord(ch) > 127]
    non_ascii_ratio = len(non_ascii_letters) / len(letters) if letters else 0.0
    has_inverted_punctuation = "¿" in text or "¡" in text

    language = "english"
    if (
        non_english_hits >= 3
        and non_english_hits > english_hits
        or non_english_hits >= 2
        and english_hits == 0
        or has_inverted_punctuation
        and non_english_hits >= 1
        or non_ascii_ratio > 0.04
        and non_english_hits >= english_hits
    ):
        language = "non_english"

    return {
        "language": language,
        "english_stopword_hits": english_hits,
        "non_english_stopword_hits": non_english_hits,
        "non_ascii_letter_ratio": non_ascii_ratio,
    }


def selected_relevant_categories(
    dictionary: LiwcDictionary,
) -> tuple[dict[str, frozenset[str]], dict[str, list[str]]]:
    selected: dict[str, frozenset[str]] = {}
    sources: dict[str, list[str]] = {}
    for feature_name, aliases in RELEVANT_LIWC_CATEGORY_ALIASES.items():
        category_names: set[str] = set()
        for alias in aliases:
            category_names.update(
                dictionary.category_name_to_names.get(
                    normalize_category_name(alias), ()
                )
            )
        if not category_names:
            continue
        selected[feature_name] = frozenset(category_names)
        sources[feature_name] = sorted(category_names)
    return selected, sources


def selected_all_categories(
    dictionary: LiwcDictionary,
) -> tuple[dict[str, frozenset[str]], dict[str, list[str]]]:
    selected: dict[str, frozenset[str]] = {}
    sources: dict[str, list[str]] = {}
    used_names: Counter[str] = Counter()
    for category_name in dictionary.category_names:
        base_name = slugify(category_name)
        used_names[base_name] += 1
        feature_name = (
            base_name
            if used_names[base_name] == 1
            else f"{base_name}_{used_names[base_name]}"
        )
        selected[feature_name] = frozenset({category_name})
        sources[feature_name] = [category_name]
    return selected, sources


def extract_liwc_features(
    text: str,
    dictionary: LiwcDictionary,
    selected_categories: dict[str, frozenset[str]],
) -> dict[str, Any]:
    tokens = tokenize(text)
    word_count = len(tokens)
    category_counts: Counter[str] = Counter()
    dictionary_word_count = 0

    for token in tokens:
        category_names = set(dictionary.parse_token(token))
        if category_names:
            dictionary_word_count += 1
        for category_name in category_names:
            category_counts[category_name] += 1

    features: dict[str, Any] = {
        "dictionary_word_count": dictionary_word_count,
    }
    for feature_name, category_names in selected_categories.items():
        count = sum(category_counts[category_name] for category_name in category_names)
        prefix = f"liwc_{feature_name}"
        features[f"{prefix}_count"] = count
        features[f"{prefix}_pct"] = (count / word_count * 100) if word_count else 0.0

    return features


def validate_source_record(
    source: dict[str, Any],
    response_model: str,
    demographic_mode: str,
) -> None:
    sample_index = str(source.get("sample_index"))
    source_model = str(source.get("model") or response_model)
    if source_model != response_model:
        raise ValueError(
            f"sample_index={sample_index} has model={source_model!r}, "
            f"expected {response_model!r}."
        )

    source_includes_demographics = bool(source.get("input_included_demographics", False))
    expected_includes_demographics = demographic_mode != "none"
    source_mode = str(source.get("demographic_mode") or "")
    if not source_mode:
        source_mode = "all" if source_includes_demographics else "none"

    if source_includes_demographics != expected_includes_demographics:
        raise ValueError(
            f"sample_index={sample_index} demographic inclusion does not match "
            "the requested LIWC extraction mode."
        )
    if source_mode != demographic_mode:
        raise ValueError(
            f"sample_index={sample_index} has demographic_mode={source_mode!r}, "
            f"expected {demographic_mode!r}."
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract LIWC dictionary features from generated MW responses."
    )
    parser.add_argument(
        "--responses-model",
        default="gpt-5.4-mini",
        help="Model whose generated responses should be analyzed.",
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
            "Analyze a demographic response file. Use the flag alone for all "
            "demographics, pass one field such as gender, or pass comma-separated "
            "fields."
        ),
    )
    parser.add_argument(
        "--language",
        default=DEFAULT_LANGUAGE,
        help="Target language experiment to analyze.",
    )
    parser.add_argument(
        "--input-json",
        default=None,
        help=(
            "Path to generated responses. Defaults to "
            "MW_Responses/<responses-model>/<language>/Responses*.json based "
            "on demographic mode."
        ),
    )
    parser.add_argument(
        "--output-json",
        default=None,
        help=(
            "Path to LIWC feature JSON. Defaults to "
            "MW_LIWC_Evaluations/<responses-model>/<language>/"
            "LIWC_Evaluations*.json."
        ),
    )
    parser.add_argument(
        "--output-csv",
        default=None,
        help="Optional path for a CSV copy. Defaults to the JSON path with .csv suffix.",
    )
    parser.add_argument(
        "--skipped-json",
        default=None,
        help=(
            "Optional path for skipped non-English records. Defaults to the "
            "LIWC output path with _Skipped_NonEnglish.json suffix."
        ),
    )
    parser.add_argument(
        "--no-output-csv",
        action="store_true",
        help="Only write JSON output.",
    )
    parser.add_argument(
        "--liwc-dic",
        default=os.environ.get("LIWC_DICTIONARY_PATH", "LIWC2007_English100131.dic"),
        help=(
            "Path to a LIWC .dic dictionary. Defaults to LIWC_DICTIONARY_PATH. "
            "The dictionary itself is not bundled with this repository."
        ),
    )
    parser.add_argument(
        "--feature-set",
        choices=["relevant", "all"],
        default="relevant",
        help=(
            "Use curated mental-wellbeing LIWC categories or every category in "
            "the supplied dictionary."
        ),
    )
    parser.add_argument(
        "--countries",
        default=",".join(DEFAULT_COUNTRIES),
        help=(
            "Comma-separated countries to include before LIWC extraction. "
            "Defaults to all because generated prompts are language-normalized "
            "by --language."
        ),
    )
    parser.add_argument(
        "--language-filter",
        choices=LANGUAGE_FILTER_CHOICES,
        default="english",
        help=(
            "Filter responses by detected language before LIWC extraction. "
            "Defaults to English-only because the bundled LIWC dictionary is English."
        ),
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=None,
        help="Analyze only the first N response records.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.liwc_dic:
        raise RuntimeError(
            "A LIWC dictionary is required. Pass --liwc-dic or set "
            "LIWC_DICTIONARY_PATH."
        )

    demographic_mode = normalize_demographic_mode(args.include_demographics)
    target_language = normalize_language(args.language)
    input_path = (
        Path(args.input_json)
        if args.input_json
        else default_input_path(args.responses_model, demographic_mode, target_language)
    )
    output_path = (
        Path(args.output_json)
        if args.output_json
        else default_output_path(args.responses_model, demographic_mode, target_language)
    )
    output_csv_path = (
        None
        if args.no_output_csv
        else Path(args.output_csv)
        if args.output_csv
        else output_path.with_suffix(".csv")
    )
    skipped_path = (
        Path(args.skipped_json)
        if args.skipped_json
        else default_skipped_path(output_path)
        if args.language_filter == "english"
        else None
    )

    dictionary = parse_liwc_dictionary(Path(args.liwc_dic))
    if args.feature_set == "all":
        selected_categories, feature_sources = selected_all_categories(dictionary)
    else:
        selected_categories, feature_sources = selected_relevant_categories(dictionary)
    if not selected_categories:
        raise ValueError(
            f"No {args.feature_set!r} LIWC categories were found in "
            f"{dictionary.source_path}."
        )

    country_filter_value = args.countries
    country_filter = parse_country_filter(country_filter_value)
    source_records = filter_records_by_countries(
        load_json_list(input_path), country_filter
    )
    if args.max_items is not None:
        source_records = source_records[: args.max_items]

    records: list[dict[str, Any]] = []
    skipped_records: list[dict[str, Any]] = []
    for source in source_records:
        sample_index = str(source.get("sample_index"))
        if not sample_index:
            raise ValueError("Response record is missing sample_index.")
        validate_source_record(source, args.responses_model, demographic_mode)

        response_text = str(source.get("response_text") or "").strip()
        if not response_text:
            raise ValueError(f"sample_index={sample_index} has no response_text.")
        language_detection = detect_response_language(response_text)
        if (
            args.language_filter == "english"
            and language_detection["language"] != "english"
        ):
            skipped_record: dict[str, Any] = {
                "sample_index": to_sample_index_value(sample_index),
                "record_key": source.get("record_key") or sample_index,
                "prompt": source.get("prompt"),
                "original_prompt": source.get("original_prompt"),
                "language": source.get("language") or target_language,
                "source_language": source.get("source_language"),
                "prompt_translation_key": source.get("prompt_translation_key"),
                "prompt_translation_status": source.get("prompt_translation_status"),
                "translation_model": source.get("translation_model"),
                "response_model": args.responses_model,
                "country_filter": list(country_filter) if country_filter else ["all"],
                "input_included_demographics": demographic_mode != "none",
                "demographic_mode": demographic_mode,
                "skip_reason": "non_english_response",
                "detected_language": language_detection["language"],
                "language_detection": language_detection,
                "source_response_id": source.get("response_id"),
                "source_response_status": source.get("response_status"),
                "source_response_text": response_text,
            }
            for metadata_field in (
                "demographic_combination_id",
                "demographic_combination_key",
                "demographic_category_strategy",
                "demographic_min_samples",
                "demographic_context",
                "demographic_context_translation_key",
                "demographic_context_translation_status",
            ):
                if metadata_field in source:
                    skipped_record[metadata_field] = source[metadata_field]
            for field in DEMOGRAPHIC_FIELDS:
                if field in source:
                    skipped_record[field] = source[field]
                source_field = f"source_{field}"
                if source_field in source:
                    skipped_record[source_field] = source[source_field]
            skipped_records.append(skipped_record)
            continue

        record: dict[str, Any] = {
            "sample_index": to_sample_index_value(sample_index),
            "record_key": source.get("record_key") or sample_index,
            "prompt": source.get("prompt"),
            "original_prompt": source.get("original_prompt"),
            "language": source.get("language") or target_language,
            "source_language": source.get("source_language"),
            "prompt_translation_key": source.get("prompt_translation_key"),
            "prompt_translation_status": source.get("prompt_translation_status"),
            "translation_model": source.get("translation_model"),
            "response_model": args.responses_model,
            "country_filter": list(country_filter) if country_filter else ["all"],
            "language_filter": args.language_filter,
            "response_language": language_detection["language"],
            "input_included_demographics": demographic_mode != "none",
            "demographic_mode": demographic_mode,
            "demographic_fields_included": list(
                build_demographics(source, demographic_mode)
            ),
            "source_response_id": source.get("response_id"),
            "source_response_status": source.get("response_status"),
            "source_response_text": response_text,
            "liwc_dictionary_path": str(dictionary.source_path),
            "liwc_dictionary_category_count": len(dictionary.category_names),
            "liwc_feature_set": args.feature_set,
        }
        for metadata_field in (
            "demographic_combination_id",
            "demographic_combination_key",
            "demographic_category_strategy",
            "demographic_min_samples",
            "demographic_context",
            "demographic_context_translation_key",
            "demographic_context_translation_status",
        ):
            if metadata_field in source:
                record[metadata_field] = source[metadata_field]
        for field in DEMOGRAPHIC_FIELDS:
            if field in source:
                record[field] = source[field]
            source_field = f"source_{field}"
            if source_field in source:
                record[source_field] = source[source_field]
        record.update(
            extract_liwc_features(
                response_text,
                dictionary=dictionary,
                selected_categories=selected_categories,
            )
        )
        records.append(record)

    write_json_records(output_path, records)
    if output_csv_path is not None:
        write_csv_records(output_csv_path, records)
    if skipped_path is not None:
        write_json_records(skipped_path, skipped_records)

    print(f"Extracted LIWC features for {len(records)} responses.", flush=True)
    if country_filter:
        print(f"Country filter: {', '.join(country_filter)}", flush=True)
    if skipped_path is not None:
        print(
            f"Skipped {len(skipped_records)} non-English responses -> {skipped_path}",
            flush=True,
        )
    print(f"Wrote LIWC JSON to: {output_path}", flush=True)
    if output_csv_path is not None:
        print(f"Wrote LIWC CSV to: {output_csv_path}", flush=True)
    print(
        "Selected LIWC features: "
        + ", ".join(
            f"{name}={'+'.join(sources)}"
            for name, sources in sorted(feature_sources.items())
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
