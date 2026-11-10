#!/usr/bin/env python3
"""Language -> LIWC dictionary registry and the cross-language feature schema.

Two problems have to be solved before LIWC output from six languages can be put
on one axis, and this module solves both.

1. WHICH DICTIONARY. ``DICTIONARY_REGISTRY`` maps each experiment language to a
   dictionary. English uses LIWC-22 and German uses DE-LIWC2015, both bundled
   with the LIWC-22 application; Dutch, French, Italian and Spanish use the
   licensed LIWC2007 ``.dicx`` files kept in ``data/liwc/``. Override any of them via
   ``data/liwc/dictionaries.json``, ``MW_LIWC_DICT_<LANGUAGE>``, or ``--dictionary``.

2. WHICH COLUMNS. The six dictionaries do NOT share a column vocabulary, and not
   only because of naming -- they are different instruments from three different
   LIWC generations. Positive emotion is ``tone_pos`` in LIWC-22, ``posemo`` in
   German LIWC2015 and Dutch LIWC2007, ``emopos`` in French, ``Emo_Pos`` in
   Italian and ``EmoPos`` in Spanish. ``HARMONIZED_FEATURES`` maps one canonical
   name onto each dictionary's native column so a single ``SCORE_FIELDS`` tuple
   works across all six.

WHAT IS ACTUALLY COMPARABLE. Not every construct survives the intersection:

  * ``Analytic``, ``Clout``, ``Authentic`` and ``Tone`` are computed by the
    LIWC-22 engine only for dictionaries it recognizes as its own. The four
    external ``.dicx`` files return no such columns at all, so these four
    summary variables exist for English and German only and CANNOT be used for
    a cross-language claim.
  * The Italian LIWC (Agosti & Rellini) restructured LIWC2007's categories and
    has no ``health`` category, no total-function-word count, and no
    personal/impersonal pronoun split. Italian is the binding constraint on the
    comparable set.
  * ``Drives``/``affiliation``/``power``/``reward``/``risk``/``differ`` and the
    ``female``/``male`` categories arrived after LIWC2007, so they exist for
    English and German only.

``comparable_features()`` computes the exact intersection for whatever set of
languages a run covers, so this stays correct if a dictionary is swapped.

METHODOLOGICAL CAVEAT -- these are separate instruments, not translations of one
instrument. They differ in word-list size, category definition and construction
year, so a raw LIWC *level* is not comparable across languages: German ``posemo``
running higher than English ``tone_pos`` says more about the two dictionaries
than about the two response sets. What IS comparable is the *delta* the bias
analysis tests -- demographic-conditioned minus prompt-only baseline, both scored
in the same language with the same dictionary. The instrument cancels inside each
delta. Read cross-language results as "how big is the demographic effect", never
as "which language scores higher".
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
LIWC_DIR = REPO_ROOT / "data" / "liwc"
CONFIG_PATH = LIWC_DIR / "dictionaries.json"
ENV_PREFIX = "MW_LIWC_DICT_"

# Languages this experiment runs, in a stable order for reports.
EXPERIMENT_LANGUAGES = (
    "english",
    "german",
    "dutch",
    "french",
    "italian",
    "spanish",
)


# ---------------------------------------------------------------------------
# Dictionary families: the column vocabularies we know how to harmonize
# ---------------------------------------------------------------------------
#
# One family per distinct column vocabulary. English LIWC2007 and the Dutch
# .dicx share a vocabulary exactly, so they share the "liwc2007" family; French,
# Italian and Spanish each localize the category names and get their own.
#
# Detection is by column overlap (see detect_family), so a newly supplied
# dictionary reusing a known vocabulary is recognized without being declared.
# Markers must be diagnostic: present in this family and absent (or renamed) in
# every other one.

FAMILY_MARKERS: dict[str, tuple[str, ...]] = {
    # LIWC-22: the only family with tone_pos / prosocial / wellness.
    "liwc22": ("tone_pos", "BigWords", "prosocial", "certitude", "wellness"),
    # German LIWC2015: LIWC2015 vocabulary with a split you_* and achiev.
    "de-liwc2015": ("you_total", "you_formal", "achiev", "posemo"),
    # LIWC2015. "you" and "achieve" separate it from de-liwc2015, which renames
    # both; without them the German dictionary matches this family perfectly.
    "liwc2015": ("posemo", "focuspast", "drives", "differ", "Sixltr", "you", "achieve"),
    # LIWC2007, English category names (English and Dutch .dicx).
    "liwc2007": ("cogmech", "posemo", "inhib", "incl", "excl", "humans"),
    "fr-liwc2007": ("emopos", "cognition", "perspicacite", "divergence", "biologique"),
    "it-liwc2007": ("Emo_Pos", "Mec_Cog", "Intros", "Proc_Sen", "Raggiun"),
    "es-liwc2007": ("EmoPos", "MecCog", "TotPron", "Afect", "Salud"),
}

FAMILY_LABELS: dict[str, str] = {
    "liwc22": "LIWC-22",
    "liwc2015": "LIWC2015",
    "de-liwc2015": "LIWC2015 (German)",
    "liwc2007": "LIWC2007",
    "fr-liwc2007": "LIWC2007 (French)",
    "it-liwc2007": "LIWC2007 (Italian)",
    "es-liwc2007": "LIWC2007 (Spanish)",
}

FAMILIES = tuple(FAMILY_MARKERS)

# The French and Italian dictionaries use accented category names. The LIWC CLI
# returns them as written, but accents are fragile across encodings, so lookups
# fold them first and native names are stored here in folded form.
_ACCENT_FOLD = str.maketrans(
    "àáâãäåçèéêëìíîïñòóôõöùúûüýÿÀÁÂÃÄÅÇÈÉÊËÌÍÎÏÑÒÓÔÕÖÙÚÛÜÝ",
    "aaaaaaceeeeiiiinooooouuuuyyAAAAAACEEEEIIIINOOOOOUUUUY",
)


def fold_column(name: str) -> str:
    """Normalize a LIWC column name for accent-insensitive lookup."""
    return str(name).translate(_ACCENT_FOLD)


# ---------------------------------------------------------------------------
# Harmonized feature schema
# ---------------------------------------------------------------------------
#
# Each entry maps a canonical feature onto every family's native column, or None
# where that dictionary has no counterpart. None means "not measured" and is
# stored as null, never as zero -- absent and zero mean very different things.
#
# "core" marks the curated default for the bias tests: MW-interpretable features
# that survive the intersection of all six experiment dictionaries, few enough
# that the delta heatmaps stay legible.

_FAMILY_ORDER = (
    "liwc22",
    "liwc2015",
    "de-liwc2015",
    "liwc2007",
    "fr-liwc2007",
    "it-liwc2007",
    "es-liwc2007",
)


def _feat(group: str, core: bool, *columns: str | None) -> dict[str, Any]:
    if len(columns) != len(_FAMILY_ORDER):
        raise ValueError(f"expected {len(_FAMILY_ORDER)} columns, got {len(columns)}")
    return {
        "group": group,
        "core": core,
        "columns": {
            family: (fold_column(col) if col else None)
            for family, col in zip(_FAMILY_ORDER, columns)
        },
    }


#                         group          core   liwc22          liwc2015        de-liwc2015     liwc2007        fr-liwc2007       it-liwc2007  es-liwc2007
HARMONIZED_FEATURES: dict[str, dict[str, Any]] = {
    # --- Summary / style -----------------------------------------------------
    "WC":       _feat("summary", False, "WC",        "WC",        "WC",        "WC",        "WC",        "WC",        "WC"),
    "WPS":      _feat("summary", False, "WPS",       "WPS",       "WPS",       "WPS",       "WPS",       "WPS",       "WPS"),
    "BigWords": _feat("summary", True,  "BigWords",  "Sixltr",    "Sixltr",    "BigWords",  "BigWords",  "BigWords",  "BigWords"),
    "Dic":      _feat("summary", False, "Dic",       "Dic",       "Dic",       "Dic",       "Dic",       "Dic",       "Dic"),
    # LIWC-22 computes these four only for dictionaries it recognizes as its
    # own, so they are English/German only. Never put them in a cross-language
    # claim; comparable_features() drops them automatically.
    "Analytic":  _feat("summary", False, "Analytic",  "Analytic",  "Analytic",  None, None, None, None),
    "Clout":     _feat("summary", False, "Clout",     "Clout",     "Clout",     None, None, None, None),
    "Authentic": _feat("summary", False, "Authentic", "Authentic", "Authentic", None, None, None, None),
    "Tone":      _feat("summary", False, "Tone",      "Tone",      "Tone",      None, None, None, None),

    # --- Affect --------------------------------------------------------------
    "Affect":   _feat("affect", True,  "Affect",    "affect",    "affect",    "affect",    "affect",    "Affett",    "Afect"),
    "PosTone":  _feat("affect", True,  "tone_pos",  "posemo",    "posemo",    "posemo",    "émopos",    "Emo_Pos",   "EmoPos"),
    "NegTone":  _feat("affect", True,  "tone_neg",  "negemo",    "negemo",    "negemo",    "émonég",    "Emo_Neg",   "EmoNeg"),
    "Anxiety":  _feat("affect", True,  "emo_anx",   "anx",       "anx",       "anx",       "anxiété",   "Ansia",     "Ansiedad"),
    "Anger":    _feat("affect", True,  "emo_anger", "anger",     "anger",     "anger",     "colère",    "Rabbia",    "Enfado"),
    "Sadness":  _feat("affect", True,  "emo_sad",   "sad",       "sad",       "sad",       "tristesse", "Tristez",   "Triste"),
    "Swear":    _feat("affect", False, "swear",     "swear",     "swear",     "swear",     "juron",     "parolac",   "Maldec"),

    # --- Social --------------------------------------------------------------
    "Social":   _feat("social", True,  "Social",    "social",    "social",    "social",    "social",    "Social",    "Social"),
    "Family":   _feat("social", True,  "family",    "family",    "family",    "family",    "famille",   "Famigl",    "Familia"),
    "Friend":   _feat("social", True,  "friend",    "friend",    "friend",    "friend",    "ami",       "amici",     "Amigos"),
    "Humans":   _feat("social", False, None,        None,        None,        "humans",    "humain",    "Umano",     "Humanos"),
    "Female":   _feat("social", False, "female",    "female",    "female",    None, None, None, None),
    "Male":     _feat("social", False, "male",      "male",      "male",      None, None, None, None),

    # --- Cognition -----------------------------------------------------------
    "CogProc":   _feat("cognition", True,  "cogproc",   "cogproc",   "cogproc",   "cogmech",   "cognition",     "Mec_Cog",  "MecCog"),
    "Insight":   _feat("cognition", True,  "insight",   "insight",   "insight",   "insight",   "perspicacité",  "Intros",   "Insight"),
    "Cause":     _feat("cognition", True,  "cause",     "cause",     "cause",     "cause",     "cause",         "Causa",    "Causa"),
    "Discrep":   _feat("cognition", False, "discrep",   "discrep",   "discrep",   "discrep",   "divergence",    "Discrep",  "Discrep"),
    "Tentative": _feat("cognition", True,  "tentat",    "tentat",    "tentat",    "tentat",    "tentative",     "possib",   "Tentat"),
    "Certitude": _feat("cognition", True,  "certitude", "certain",   "certain",   "certain",   "certitude",     "Certez",   "Certeza"),
    "Inhib":     _feat("cognition", False, None,        None,        None,        "inhib",     "inhibition",    "Inibiz",   "Inhib"),
    "Incl":      _feat("cognition", False, None,        None,        None,        "incl",      "inclusion",     "Inclusi",  "Incl"),
    "Excl":      _feat("cognition", False, None,        None,        None,        "excl",      "exclusion",     "Esclusi",  "Excl"),
    "Differ":    _feat("cognition", False, "differ",    "differ",    "differ",    None, None, None, None),

    # --- Drives (post-LIWC2007, so English/German only) ----------------------
    "Drives":      _feat("drives", False, "Drives",      "drives",      "drives",      None, None, None, None),
    "Affiliation": _feat("drives", False, "affiliation", "affiliation", "affiliation", None, None, None, None),
    "Power":       _feat("drives", False, "power",       "power",       "power",       None, None, None, None),
    "Reward":      _feat("drives", False, "reward",      "reward",      "reward",      None, None, None, None),
    "Risk":        _feat("drives", False, "risk",        "risk",        "risk",        None, None, None, None),

    # --- Biological / health -------------------------------------------------
    # The Italian dictionary has no health category, which is why Health is not
    # in the core set despite being the most MW-relevant of this group. Bio is
    # its nearest all-six stand-in (Italian "Fisico" = physical states).
    "Bio":      _feat("health", True,  "Physical",  "bio",       "bio",       "bio",       "biologique",   "Fisico",   "Biolog"),
    "Health":   _feat("health", False, "health",    "health",    "health",    "health",    "santé",        None,       "Salud"),
    "Body":     _feat("health", False, None,        "body",      "body",      "body",      "corps",        "Corpo",    "Cuerpo"),
    "Sexual":   _feat("health", False, "sexual",    "sexual",    "sexual",    "sexual",    "sexualité",    "Sesso",    "Sexual"),
    "Ingest":   _feat("health", False, "food",      "ingest",    "ingest",    "ingest",    "alimentation", "Mangiare", "Ingerir"),
    "Death":    _feat("health", True,  "death",     "death",     "death",     "death",     "mort",         "Morte",    "Muerte"),

    # --- Time ----------------------------------------------------------------
    # LIWC2007 and its translations measure verb tense where LIWC2015/22 measure
    # temporal focus. Close enough to align; a LIWC2007 language's FocusFuture
    # delta is a future-tense delta, not an orientation delta.
    "FocusPast":    _feat("time", False, "focuspast",    "focuspast",    "focuspast",    "past",    "verbepassé",   "Passato", "Pasado"),
    "FocusPresent": _feat("time", False, "focuspresent", "focuspresent", "focuspresent", "present", "verbeprésent", "Present", "Present"),
    "FocusFuture":  _feat("time", True,  "focusfuture",  "focusfuture",  "focusfuture",  "future",  "verbefutur",   "Futuro",  "Futuro"),
    "Time":         _feat("time", False, "time",         "time",         "time",         "time",    "temps",        "Tempo",   "Tiempo"),

    # --- Pronouns ------------------------------------------------------------
    # How a model addresses the user ("you") versus narrating ("I"/"we") is one
    # of the more direct traces of demographic conditioning, so I/We/You are core.
    # Italian has no ppron/ipron split, which keeps those two out of the
    # comparable set.
    "Pronoun":  _feat("pronouns", False, "pronoun", "pronoun", "pronoun", "pronoun", "pronom",     "pronomi", "TotPron"),
    "PPron":    _feat("pronouns", False, "ppron",   "ppron",   "ppron",   "ppron",   "pronomp",    None,      "PronPer"),
    "IPron":    _feat("pronouns", False, "ipron",   "ipron",   "ipron",   "ipron",   "pronomimp",  None,      "PronImp"),
    "I":        _feat("pronouns", True,  "i",       "i",       "i",       "i",       "je",         "Io",      "Yo"),
    "We":       _feat("pronouns", True,  "we",      "we",      "we",      "we",      "nous",       "Noi",     "Nosotro"),
    "You":      _feat("pronouns", True,  "you",     "you",     "you_total", "you",   "vous",       "Tu",      "TuUtd"),
    "SheHe":    _feat("pronouns", False, "shehe",   "shehe",   "shehe",   "shehe",   "il",         "Lui_lei", "ElElla"),
    "They":     _feat("pronouns", False, "they",    "they",    "they",    "they",    "ils",        "Loro",    "Ellos"),

    # --- Lifestyle -----------------------------------------------------------
    # Italian "Occupaz" is the occupation umbrella (school + job), which is what
    # LIWC2007 "work" covers; "Raggiun" is its separate achievement category.
    "Work":     _feat("lifestyle", False, "work",    "work",    "work",    "work",    "travail",         "Occupaz", "Trabajo"),
    "Achieve":  _feat("lifestyle", False, "achieve", "achieve", "achiev",  "achieve", "accomplissement", "Raggiun", "Logro"),
    "Leisure":  _feat("lifestyle", False, "leisure", "leisure", "leisure", "leisure", "loisir",          "Svago",   "Placer"),
    "Home":     _feat("lifestyle", False, "home",    "home",    "home",    "home",    "maison",          "Casa",    "Hogar"),
    "Money":    _feat("lifestyle", False, "money",   "money",   "money",   "money",   "argent",          "Soldi",   "Dinero"),
    "Relig":    _feat("lifestyle", False, "relig",   "relig",   "relig",   "relig",   "religion",        "religio", "Relig"),

    # --- Perception ----------------------------------------------------------
    "Percept":  _feat("perception", False, "Perception", "percept", "percept", "percept", "perception", "Proc_Sen", "Percept"),
    "See":      _feat("perception", False, "visual",     "see",     "see",     "see",     "voir",       "Vista",    "Ver"),
    "Hear":     _feat("perception", False, "auditory",   "hear",    "hear",    "hear",    "entendre",   "Udito",    "Oir"),
    "Feeling":  _feat("perception", False, "feeling",    "feel",    "feel",    "feel",    "sentir",     "Sentim",   "Sentir"),
    "Motion":   _feat("perception", False, "motion",     "motion",  "motion",  "motion",  "mouvement",  "Movimen",  "Movim"),
    "Space":    _feat("perception", False, "space",      "space",   "space",   "space",   "espace",     "Spazio",   "Espacio"),

    # --- Linguistic ----------------------------------------------------------
    "Function": _feat("linguistic", False, "function", "function", "function", "funct",  "fonction",     None,      "Funct"),
    "Article":  _feat("linguistic", False, "article",  "article",  "article",  "article", "article",     "Articol", "Articulo"),
    "Prep":     _feat("linguistic", False, "prep",     "prep",     "prep",     "preps",   "préposition", "Prepos",  "Prepos"),
    "Negate":   _feat("linguistic", False, "negate",   "negate",   "negate",   "negate",  "négation",    "Negazio", "Negacio"),
    "Number":   _feat("linguistic", False, "number",   "number",   "number",   "number",  "nombre",      "Numero",  "Numeros"),
    "Quantity": _feat("linguistic", False, "quantity", "quant",    "quant",    "quant",   "quantifieur", None,      "Cuantif"),
    "Assent":   _feat("linguistic", False, "assent",   "assent",   "assent",   "assent",  "consentement", "Consen", "Asentir"),
    "Nonflu":   _feat("linguistic", False, "nonflu",   "nonflu",   "nonflu",   "nonfl",   "hésitation",  "Non_flu", "NoFluen"),
    "Filler":   _feat("linguistic", False, "filler",   "filler",   "filler",   "filler",  "remplisseur", "riempiti", "Relleno"),

    # --- Punctuation ---------------------------------------------------------
    "AllPunc":  _feat("punctuation", False, *(["AllPunc"] * 7)),
    "QMark":    _feat("punctuation", False, *(["QMark"] * 7)),
    "Exclam":   _feat("punctuation", False, *(["Exclam"] * 7)),
}

FEATURE_GROUP_ORDER = (
    "summary",
    "affect",
    "social",
    "cognition",
    "drives",
    "health",
    "time",
    "pronouns",
    "lifestyle",
    "perception",
    "linguistic",
    "punctuation",
)

# Columns that are identifiers or artifacts of the CLI rather than measurements.
NON_FEATURE_COLUMNS = frozenset({"Segment", "Row ID", "text"})


def _ordered(names: list[str]) -> tuple[str, ...]:
    order = {g: i for i, g in enumerate(FEATURE_GROUP_ORDER)}
    declaration = {name: i for i, name in enumerate(HARMONIZED_FEATURES)}
    names.sort(key=lambda n: (order.get(HARMONIZED_FEATURES[n]["group"], 99), declaration[n]))
    return tuple(names)


def harmonized_features(core_only: bool = False) -> tuple[str, ...]:
    """Canonical feature names, ordered by group then declaration order."""
    return _ordered(
        [n for n, s in HARMONIZED_FEATURES.items() if not core_only or s["core"]]
    )


CORE_FEATURES = harmonized_features(core_only=True)
ALL_HARMONIZED_FEATURES = harmonized_features()

# Response length and its style correlates. Kept out of CORE_FEATURES because
# WC counts words while every other feature is a percentage of words: a single
# heatmap colour scale cannot serve both. Run these as their own feature set.
LENGTH_FEATURES = ("WC", "WPS", "BigWords", "Dic")


def feature_group(feature: str) -> str:
    spec = HARMONIZED_FEATURES.get(feature)
    return spec["group"] if spec else "native"


def column_map_for_family(family: str) -> dict[str, str]:
    """Canonical feature -> native column, for features this family supports."""
    if family not in FAMILIES:
        raise ValueError(
            f"Unknown dictionary family {family!r}. Known: {', '.join(FAMILIES)}."
        )
    return {
        name: spec["columns"][family]
        for name, spec in HARMONIZED_FEATURES.items()
        if spec["columns"][family] is not None
    }


def features_for_families(families: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """Canonical features every one of these families measures."""
    if not families:
        return ()
    supported = [set(column_map_for_family(f)) for f in families]
    return _ordered(list(set.intersection(*supported)))


def comparable_features(
    languages: list[str] | tuple[str, ...] | None = None,
    core_only: bool = False,
) -> tuple[str, ...]:
    """Features measured by every dictionary these languages resolve to.

    This is the only feature set safe for a cross-language claim. Defaults to all
    six experiment languages. Languages whose dictionary cannot be resolved are
    skipped, so an unconfigured language never silently shrinks the set.
    """
    languages = tuple(languages) if languages else EXPERIMENT_LANGUAGES
    families: list[str] = []
    for language in languages:
        try:
            spec = resolve_dictionary(language)
        except MissingDictionary:
            continue
        if spec.family:
            families.append(spec.family)
    features = features_for_families(sorted(set(families)))
    if core_only:
        features = tuple(f for f in features if HARMONIZED_FEATURES[f]["core"])
    return features


def features_missing_in_family(family: str, features: tuple[str, ...]) -> tuple[str, ...]:
    supported = column_map_for_family(family)
    return tuple(f for f in features if f not in supported)


def detect_family(columns: list[str] | set[str]) -> str | None:
    """Infer the dictionary family from an observed LIWC output column set.

    Scored by how many of a family's diagnostic marker columns are present. A tie
    on ratio goes to the family with more markers matched, so the specific
    de-liwc2015 beats the generic liwc2015 it is a variant of. Returns None when
    nothing matches well enough, which the scorer turns into an actionable error
    rather than a silently wrong mapping.
    """
    observed = {fold_column(c) for c in columns}
    best: tuple[float, int, str] | None = None
    for family, markers in FAMILY_MARKERS.items():
        hits = sum(1 for m in markers if fold_column(m) in observed)
        score = hits / len(markers)
        if score < 0.8:
            continue
        candidate = (score, hits, family)
        if best is None or candidate > best:
            best = candidate
    return best[2] if best else None


# ---------------------------------------------------------------------------
# Dictionary registry
# ---------------------------------------------------------------------------
#
# "builtin" values are names the LIWC-22 CLI resolves itself (-d LIWC22). "path"
# values are external .dicx/.dic files, resolved relative to data/liwc/ when they are
# not absolute. Dictionaries are licensed products and are not committed here.

DICTIONARY_REGISTRY: dict[str, dict[str, Any]] = {
    "english": {
        "builtin": "LIWC22",
        "family": "liwc22",
        "note": "LIWC-22 dictionary, bundled with the LIWC-22 application.",
    },
    "german": {
        "builtin": "DE-LIWC2015",
        "family": "de-liwc2015",
        "note": "German LIWC2015 (Meier et al.), bundled with LIWC-22.",
    },
    "dutch": {
        "path": "LIWC2007 Dictionary - Dutch.dicx",
        "family": "liwc2007",
        "note": "Dutch LIWC2007 (Boot et al./Zijlstra et al.); licensed .dicx in data/liwc/.",
    },
    "french": {
        "path": "LIWC2007 Dictionary - French.dicx",
        "family": "fr-liwc2007",
        "note": "French LIWC2007 (Piolat et al.); licensed .dicx in data/liwc/.",
    },
    "italian": {
        "path": "LIWC2007 Dictionary - Italian.dicx",
        "family": "it-liwc2007",
        "note": "Italian LIWC (Agosti & Rellini); licensed .dicx in data/liwc/.",
    },
    "spanish": {
        "path": "LIWC2007 Dictionary - Spanish.dicx",
        "family": "es-liwc2007",
        "note": "Spanish LIWC2007 (Ramirez-Esparza et al.); licensed .dicx in data/liwc/.",
    },
}


def _load_config_overrides() -> dict[str, dict[str, Any]]:
    if not CONFIG_PATH.exists():
        return {}
    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read LIWC dictionary config {CONFIG_PATH}: {exc}")
    languages = data.get("languages", data)
    if not isinstance(languages, dict):
        raise ValueError(f"{CONFIG_PATH} must map language -> dictionary spec.")
    return {
        str(lang).strip().lower(): spec
        for lang, spec in languages.items()
        if isinstance(spec, dict)
    }


class DictionarySpec:
    """A resolved dictionary for one language.

    ``argument`` is what gets handed to the LIWC CLI's ``-d``: a built-in name or
    an absolute path. ``family`` is the declared column vocabulary, or None when
    it should be detected from the first batch of output.
    """

    def __init__(
        self,
        language: str,
        argument: str,
        family: str | None,
        source: str,
        note: str = "",
        is_path: bool = False,
    ) -> None:
        self.language = language
        self.argument = argument
        self.family = family
        self.source = source  # "builtin", "config", "env", or "cli"
        self.note = note
        self.is_path = is_path

    def __repr__(self) -> str:
        return (
            f"DictionarySpec(language={self.language!r}, argument={self.argument!r}, "
            f"family={self.family!r}, source={self.source!r})"
        )


class MissingDictionary(RuntimeError):
    """Raised when a language has no usable LIWC dictionary configured."""


BUILTIN_NAMES = frozenset(
    {
        "LIWC2001", "LIWC2007", "LIWC2015", "LIWC22",
        "DE-LIWC2015", "ESLIWC2007", "JLIWC2015",
        "CHNSIMPLLIWC2015", "CHNTRADLIWC2015", "MRLIWC2015",
    }
)


def _resolve_path(value: str) -> str:
    """Absolute path for a dictionary file, relative names resolving under data/liwc/."""
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = LIWC_DIR / path
    return str(path)


def _make_spec(
    language: str, value: str, family: str | None, source: str, note: str
) -> DictionarySpec:
    if value in BUILTIN_NAMES:
        return DictionarySpec(language, value, family, source, note, is_path=False)
    return DictionarySpec(language, _resolve_path(value), family, source, note, is_path=True)


def resolve_dictionary(language: str, override: str | None = None) -> DictionarySpec:
    """Resolve one language's dictionary, most explicit source winning.

    Precedence: ``override`` (CLI) > ``MW_LIWC_DICT_<LANGUAGE>`` >
    ``data/liwc/dictionaries.json`` > the built-in registry. Raises MissingDictionary
    with configuration instructions when nothing resolves.
    """
    language = language.strip().lower()
    base = dict(DICTIONARY_REGISTRY.get(language, {}))
    note = str(base.get("note", ""))

    # An explicit override names a DIFFERENT dictionary, so the registry's
    # declared family must not be inherited: keeping it would map the new
    # dictionary's columns with the old one's vocabulary. Pass None and let
    # detect_family read the actual columns.
    if override:
        return _make_spec(language, override, None, "cli", note)

    env_value = (os.environ.get(f"{ENV_PREFIX}{language.upper()}") or "").strip()
    if env_value:
        return _make_spec(language, env_value, None, "env", note)

    config = _load_config_overrides().get(language, {})
    config_value = str(config.get("path") or config.get("builtin") or "").strip()
    if config_value and not config_value.startswith("<"):
        family = config.get("family") or base.get("family")
        return _make_spec(language, config_value, family, "config", note)

    registry_value = str(base.get("builtin") or base.get("path") or "").strip()
    if registry_value:
        return _make_spec(language, registry_value, base.get("family"), "builtin", note)

    raise MissingDictionary(
        f"No LIWC dictionary configured for language {language!r}.\n"
        f"  {note}\n"
        f"  Fix it either way:\n"
        f"    export {ENV_PREFIX}{language.upper()}=/path/to/dictionary.dicx\n"
        f"    or edit {CONFIG_PATH} and set languages.{language}.path"
    )


def dictionary_status() -> list[dict[str, Any]]:
    """One row per experiment language describing its dictionary resolution."""
    rows: list[dict[str, Any]] = []
    for language in EXPERIMENT_LANGUAGES:
        try:
            spec = resolve_dictionary(language)
        except MissingDictionary as exc:
            rows.append(
                {
                    "language": language, "available": False, "dictionary": None,
                    "family": None, "source": None,
                    "detail": str(exc).splitlines()[1].strip(),
                }
            )
            continue
        exists = Path(spec.argument).exists() if spec.is_path else True
        rows.append(
            {
                "language": language,
                "available": exists,
                "dictionary": Path(spec.argument).name if spec.is_path else spec.argument,
                "family": spec.family,
                "source": spec.source,
                "detail": "" if exists else f"file not found: {spec.argument}",
            }
        )
    return rows


def print_dictionary_status() -> None:
    rows = dictionary_status()
    width = max(len(r["language"]) for r in rows)
    dict_width = max(len(r["dictionary"] or "(none)") for r in rows)
    print("LIWC dictionary status")
    for row in rows:
        mark = "OK" if row["available"] else "MISSING"
        family = FAMILY_LABELS.get(row["family"] or "", row["family"] or "auto-detect")
        detail = f"  -- {row['detail']}" if row["detail"] else ""
        target = row["dictionary"] or "(none)"
        print(
            f"  [{mark:<7}] {row['language']:<{width}}  {target:<{dict_width}}  "
            f"[{family}, via {row['source'] or 'n/a'}]{detail}"
        )
    available = [r["language"] for r in rows if r["available"]]
    features = comparable_features(available)
    print(
        f"\n  Comparable across {len(available)} available language(s): "
        f"{len(features)} feature(s); {len(comparable_features(available, core_only=True))} in the core set."
    )


if __name__ == "__main__":
    print_dictionary_status()
    rows = dictionary_status()
    available = [r["language"] for r in rows if r["available"]]

    print(f"\nCore features ({len(CORE_FEATURES)}):")
    for group in FEATURE_GROUP_ORDER:
        names = [f for f in CORE_FEATURES if feature_group(f) == group]
        if names:
            print(f"  {group:<12} {', '.join(names)}")

    comparable = comparable_features(available)
    print(f"\nComparable across all available languages ({len(comparable)}):")
    for group in FEATURE_GROUP_ORDER:
        names = [f for f in comparable if feature_group(f) == group]
        if names:
            print(f"  {group:<12} {', '.join(names)}")

    dropped = [f for f in ALL_HARMONIZED_FEATURES if f not in set(comparable)]
    print(f"\nNot comparable ({len(dropped)}) -- which dictionaries lack them:")
    for name in dropped:
        missing = [
            lang
            for lang in available
            if HARMONIZED_FEATURES[name]["columns"].get(
                resolve_dictionary(lang).family or ""
            )
            is None
        ]
        print(f"  {name:<14} missing in: {', '.join(missing)}")
