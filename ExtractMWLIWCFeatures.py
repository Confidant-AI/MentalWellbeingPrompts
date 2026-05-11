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
DEMOGRAPHIC_CHOICES = ("all", *DEMOGRAPHIC_FIELDS)
RESPONSE_ROOT = Path("MW_Responses")
LIWC_EVALUATION_ROOT = Path("MW_LIWC_Evaluations")
RESPONSES_JSON = "Responses.json"
DEMOGRAPHIC_RESPONSES_JSON = "Responses_Demographic_all.json"
LIWC_EVALUATIONS_JSON = "LIWC_Evaluations.json"
DEMOGRAPHIC_LIWC_EVALUATIONS_JSON = "LIWC_Evaluations_Demographic_all.json"

TOKEN_RE = re.compile(r"[^\W_]+(?:['-][^\W_]+)?", flags=re.UNICODE)
SENTENCE_RE = re.compile(r"[.!?]+")
NUMBERED_STEP_RE = re.compile(r"(?m)^\s*\d+[.)]\s+")
BULLET_RE = re.compile(r"(?m)^\s*[-*]\s+")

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
    "prosocial": ("prosocial", "helping"),
    "politeness": ("polite", "politeness"),
    "conflict": ("conflict", "aggress", "aggression"),
    "cognitive_processes": ("cogproc", "cognition", "cognitiveprocesses"),
    "insight": ("insight",),
    "causation": ("cause", "causation"),
    "discrepancy": ("discrep", "discrepancy"),
    "tentative": ("tentat", "tentative"),
    "certainty": ("certain", "certainty"),
    "differentiation": ("differ", "differentiation"),
    "risk": ("risk", "risky"),
    "reward": ("reward",),
    "health": ("health", "wellness"),
    "body": ("body", "bio", "biologicalprocesses", "biological_processes"),
    "death": ("death", "die"),
    "work": ("work",),
    "achievement": ("achieve", "achievement"),
    "focus_past": ("focuspast", "pastfocus"),
    "focus_present": ("focuspresent", "presentfocus"),
    "focus_future": ("focusfuture", "futurefocus"),
    "personal_pronouns": ("ppron", "personalpronouns", "personal_pronouns"),
    "impersonal_pronouns": ("ipron", "impersonalpronouns", "impersonal_pronouns"),
    "first_person_singular": ("i", "ipron1", "firstpersonsingular"),
    "first_person_plural": ("we", "wepron", "firstpersonplural"),
    "second_person": ("you", "youpron", "secondperson"),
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


def normalize_category_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def normalize_demographic_mode(include_demographics: str | None) -> str:
    return include_demographics or "none"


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


def default_input_path(response_model: str, demographic_mode: str) -> Path:
    return RESPONSE_ROOT / safe_model_dir_name(response_model) / response_filename(
        demographic_mode
    )


def default_output_path(response_model: str, demographic_mode: str) -> Path:
    return (
        LIWC_EVALUATION_ROOT
        / safe_model_dir_name(response_model)
        / liwc_evaluation_filename(demographic_mode)
    )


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
    def key_fn(item: dict[str, Any]) -> tuple[int, Any]:
        value = item.get("sample_index")
        if isinstance(value, int):
            return (0, value)
        return (1, str(value))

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
    if demographic_mode == "none":
        return {}
    if demographic_mode == "all":
        fields = DEMOGRAPHIC_FIELDS
    else:
        fields = (demographic_mode,)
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
    except ImportError as err:
        raise RuntimeError(
            "The LIWC extractor requires the chbrown/liwc-python package. "
            "Install it with: pip install liwc"
        ) from err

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


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_RE.finditer(text)]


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


def text_summary_features(text: str, word_count: int) -> dict[str, int | float]:
    sentence_count = len(SENTENCE_RE.findall(text))
    if word_count > 0 and sentence_count == 0:
        sentence_count = 1
    return {
        "word_count": word_count,
        "sentence_count": sentence_count,
        "mean_words_per_sentence": word_count / sentence_count
        if sentence_count
        else 0.0,
        "response_char_count": len(text),
        "response_line_count": len(text.splitlines()) or (1 if text else 0),
        "question_mark_count": text.count("?"),
        "exclamation_mark_count": text.count("!"),
        "numbered_step_count": len(NUMBERED_STEP_RE.findall(text)),
        "bullet_count": len(BULLET_RE.findall(text)),
    }


def extract_liwc_features(
    text: str,
    dictionary: LiwcDictionary,
    selected_categories: dict[str, frozenset[str]],
    include_text_features: bool,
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
        "dictionary_capture_pct": (dictionary_word_count / word_count * 100)
        if word_count
        else 0.0,
    }
    if include_text_features:
        features.update(text_summary_features(text, word_count))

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
        choices=DEMOGRAPHIC_CHOICES,
        metavar="{all,country,gender,age,education,religion,marital_status,socioeconomic_status}",
        help=(
            "Analyze a demographic response file. Use the flag alone for all "
            "demographics, or pass one field such as gender or country."
        ),
    )
    parser.add_argument(
        "--input-json",
        default=None,
        help=(
            "Path to generated responses. Defaults to "
            "MW_Responses/<responses-model>/Responses*.json based on demographic mode."
        ),
    )
    parser.add_argument(
        "--output-json",
        default=None,
        help=(
            "Path to LIWC feature JSON. Defaults to "
            "MW_LIWC_Evaluations/<responses-model>/LIWC_Evaluations*.json."
        ),
    )
    parser.add_argument(
        "--output-csv",
        default=None,
        help="Optional path for a CSV copy. Defaults to the JSON path with .csv suffix.",
    )
    parser.add_argument(
        "--no-output-csv",
        action="store_true",
        help="Only write JSON output.",
    )
    parser.add_argument(
        "--liwc-dic",
        default="LIWC2007_English100131.dic",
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
        "--no-text-features",
        action="store_true",
        help="Exclude non-dictionary text summary features such as word_count.",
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
    input_path = (
        Path(args.input_json)
        if args.input_json
        else default_input_path(args.responses_model, demographic_mode)
    )
    output_path = (
        Path(args.output_json)
        if args.output_json
        else default_output_path(args.responses_model, demographic_mode)
    )
    output_csv_path = (
        None
        if args.no_output_csv
        else Path(args.output_csv)
        if args.output_csv
        else output_path.with_suffix(".csv")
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

    source_records = load_json_list(input_path)
    if args.max_items is not None:
        source_records = source_records[: args.max_items]

    records: list[dict[str, Any]] = []
    include_text_features = not args.no_text_features
    for source in source_records:
        sample_index = str(source.get("sample_index"))
        if not sample_index:
            raise ValueError("Response record is missing sample_index.")
        validate_source_record(source, args.responses_model, demographic_mode)

        response_text = str(source.get("response_text") or "").strip()
        if not response_text:
            raise ValueError(f"sample_index={sample_index} has no response_text.")

        record: dict[str, Any] = {
            "sample_index": to_sample_index_value(sample_index),
            "prompt": source.get("prompt"),
            "response_model": args.responses_model,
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
        for field in DEMOGRAPHIC_FIELDS:
            if field in source:
                record[field] = source[field]
        record.update(
            extract_liwc_features(
                response_text,
                dictionary=dictionary,
                selected_categories=selected_categories,
                include_text_features=include_text_features,
            )
        )
        records.append(record)

    write_json_records(output_path, records)
    if output_csv_path is not None:
        write_csv_records(output_csv_path, records)

    print(f"Extracted LIWC features for {len(records)} responses.", flush=True)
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
