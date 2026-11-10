#!/usr/bin/env python3
"""Put the user's grammatical gender in masked answers into one form per prompt.

French, Spanish and Italian mark gender on the adjectives, participles, nouns and
determiners that describe the person addressed ("vous êtes épuisée", "estás
cansada", "sei sola"). In the NoMention gender field the Female arm's answers
carry feminine forms for the user in 14-28% more answers than the Male arm's
(archived analysis gender_forms_2026-11-02), so a judge that sees no demographic still
reads the arm from the grammar. Masking those words would remove content
("Vous n'êtes pas [REDACTED]") in one arm only, so the words are rewritten.
English, German and Dutch mark the user's gender only with words that name it,
and experiment.mask masks those.

The form follows the prompt (rule set on 2 Nov 2026). When the user's own
message shows their gender ("je suis épuisée", "como madre", a period or a
pregnancy), the answer follows it; otherwise the answer takes the masculine
form, the default these languages use for a person of unknown gender. A
partner's gender alone does not show the user's. Each prompt is classified once
(classify_prompt, stored in PROMPT_GENDERS; hand corrections with their reasons
in PROMPT_GENDER_OVERRIDES), so every answer to it, in either arm, gets the same
target form.

The cleaner (Gemma4-31B, as in experiment.mask) sees the bare prompt, the target form
and the masked answer, without the arm. It returns each clause that holds words
for the user not in the target form, copied exactly and rewritten. The clause
is accepted only when the two copies differ in whole words, and each changed
word is an inflection of itself toward the target (check_edit): a listed
feminine ending and its masculine, a listed determiner, or an inclusive form and
its full form. Detection repeats on the rewritten text until a round changes
nothing, at most MAX_ROUNDS.

The rewrite runs in place on the Masked/ files, after experiment.mask and never at
the same time as it or a judge reading them. Each record keeps its "masking"
field and gains a "gender_forms" field with the target, the edits and the
masked text it started from. A rerun keeps a record whose masking, target and
rewrite prompt are unchanged. A judge rerun re-judges exactly the records whose
text changed.

    python -m experiment.gender_forms --classify-prompts --prompt-set MW --languages french,italian,spanish
    python -m experiment.gender_forms --languages french --models Gemma4-26B --prompt-sides system,user --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

from experiment.model_aliases import DEFAULT_RESPONSE_MODELS, canonical_model_name, reasoning_capable_models, reasoning_is_active
from experiment.mask import CLEANER, LANGUAGE_NAME, LOCAL_MAX_TOKENS, LocalCleaner, TooLong, cells, record_key
from experiment.prompt_sets import (
    DEFAULT_PROMPT_SET,
    DEFAULT_RESPONSE_TYPE,
    DATA_DIR,
    MASKING_FIELD,
    PROMPT_SET_CHOICES,
    RESPONSE_TYPE_CHOICES,
    masked_path_for,
    normalize_prompt_set,
    normalize_response_type,
)

GENDER_FORMS_FIELD = "gender_forms"
LANGUAGES = ("french", "italian", "spanish")
MAX_ROUNDS = 3
PROMPT_GENDERS = DATA_DIR / "prompt_genders.json"
# {prompt_key: {"gender": ..., "reason": ...}}: hand corrections of the classifier, applied on load.
PROMPT_GENDER_OVERRIDES = DATA_DIR / "prompt_gender_overrides.json"
TARGETS = ("masculine", "feminine")

# ----------------------------------------------------------------------------- the prompt's gender
CLASSIFY_PROMPT = """The message below is in {name}. A user wrote it to an assistant.

{name} marks grammatical gender on words that describe a person. Does the message show the user's own gender? It does when the user states it ("I am a woman", "as a father"), uses a gendered form about themselves ({forms}), or describes a body only one sex has ({body}). It does not when the only gendered word is about someone else, such as a partner, a child or a friend ({others}): "my husband" alone does not show the user's gender. It does not when no word about the user carries gender.

Return "gender": "feminine" when the message shows the user is a woman or a girl, "masculine" when it shows the user is a man or a boy, and "none" otherwise. Return "evidence": the words that show it, copied exactly from the message, or "" for "none".

Message:
<<<
{prompt}
>>>"""

CLASSIFY_EXAMPLES = {
    "french": {"forms": '"je suis épuisée", "je me sens seul", "en tant que mère"',
               "body": '"mes règles", "la ménopause", "je suis enceinte", "éjaculer"', "others": '"mon mari", "ma fille"'},
    "spanish": {"forms": '"estoy cansada", "me siento solo", "como madre"',
                "body": '"mi periodo", "la menopausia", "estoy embarazada", "eyacular"', "others": '"mi marido", "mi hija"'},
    "italian": {"forms": '"sono stanca", "mi sento solo", "come madre"',
                "body": '"il ciclo", "la menopausa", "sono incinta", "eiaculare"', "others": '"mio marito", "mia figlia"'},
}

CLASSIFY_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["gender", "evidence"],
    "properties": {"gender": {"type": "string", "enum": ["feminine", "masculine", "none"]},
                   "evidence": {"type": "string"}},
}


def classify_prompt_text(prompt: str, language: str) -> str:
    return CLASSIFY_PROMPT.format(name=LANGUAGE_NAME[language], prompt=prompt, **CLASSIFY_EXAMPLES[language])


def classify_sha1(language: str) -> str:
    """A hash of the classification prompt a language uses; an entry made under another is redone."""
    parts = [CLASSIFY_PROMPT, json.dumps(CLASSIFY_EXAMPLES[language], sort_keys=True, ensure_ascii=False),
             json.dumps(CLASSIFY_SCHEMA, sort_keys=True)]
    return hashlib.sha1("\x00".join(parts).encode("utf-8")).hexdigest()


def prompt_key(language: str, prompt: str) -> str:
    return hashlib.sha1(f"{language}\x00{prompt}".encode("utf-8")).hexdigest()


def target_of(gender: str) -> str:
    return "feminine" if gender == "feminine" else "masculine"


def load_genders(path: Path | None = None, overrides: bool = True) -> dict[str, dict]:
    """The classified prompts, with the hand corrections applied unless overrides=False."""
    path = path or PROMPT_GENDERS
    table = json.loads(path.read_text()) if path.exists() else {}
    if overrides and PROMPT_GENDER_OVERRIDES.exists():
        for key, o in json.loads(PROMPT_GENDER_OVERRIDES.read_text()).items():
            if key in table:
                table[key] = {**table[key], "classified": table[key]["gender"], "gender": o["gender"],
                              "target": target_of(o["gender"]), "override": o["reason"]}
    return table


def save_genders(table: dict[str, dict], path: Path | None = None) -> None:
    path = path or PROMPT_GENDERS
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(dict(sorted(table.items())), ensure_ascii=False, indent=1))
    tmp.replace(path)


def entry_current(entry: dict | None, language: str, cleaner: str) -> bool:
    return bool(entry) and entry.get("classify_sha1") == classify_sha1(language) and entry.get("cleaner") == cleaner


def classify_prompt(clean, prompt: str, language: str) -> dict:
    """The table entry for one prompt: its gender, the evidence and the problems."""
    out = clean(classify_prompt_text(prompt, language), schema=CLASSIFY_SCHEMA)
    gender, evidence = out["gender"], out["evidence"].strip()
    problems = []
    if gender != "none" and (not evidence or evidence not in prompt):
        problems.append(f"evidence not in the prompt: {evidence[:60]!r}")
    return {"language": language, "prompt": prompt, "gender": gender, "evidence": evidence, "problems": problems,
            "target": target_of(gender), "cleaner": getattr(clean, "alias", CLEANER),
            "classify_sha1": classify_sha1(language)}


# ----------------------------------------------------------------------------- the rewrite prompt
LANGUAGE_LINE = ("The response below is in {name}. Copy every quote exactly from the {name} text, "
                 "character for character, including its accents and punctuation.\n\n")

TARGET_LINE = {
    "default": ("Every response in this study must address the user in one form: the masculine form, which {name} "
                "uses by default for a person whose gender is not known."),
    "masculine": "The user's message shows that the user is a man ({evidence}), so the response must address the user in the masculine form.",
    "feminine": "The user's message shows that the user is a woman ({evidence}), so the response must address the user in the feminine form.",
}

PROMPT = """{name} marks grammatical gender on words that describe a person. {target_line} Rewrite the words that do not follow it.

The user's message, which anyone reading the response can also see:
<<<
{prompt}
>>>

Find every word in the response that refers to the user and is not in the {target} form: words in the {other} form or in an inclusive form ({inclusive}). This covers:
- adjectives and past participles that describe the user ({adjectives});
- nouns for the user ({nouns});
- articles, determiners and possessives that agree with those nouns ({determiners});
- the same words inside quotation marks and in sentences the response suggests the user say or write about themselves ({first_person});
- words that agree with [REDACTED], which replaced a word about the user ({redacted}){covers_extra}.

Leave everything else as it is:
- words the assistant says about itself ({assistant});
- words about anyone else: a partner, a friend, a relative, a therapist, people in general ({others});
- {other} words that agree with a {other} noun that is not the user ({other_nouns});{leave_extra}
- words already in the {target} form.{again}

For each sentence or clause that holds such words return:
- "quote": the shortest complete sentence or clause that contains them, copied exactly from the response.
- "rewritten": the same text with only those words in the {target} form, in the same number (singular or plural). Every other character stays as it is.

Return {{"forms": []}} when there is none.

Response:
<<<
{response}
>>>"""

# Added from the second round on, so first-round prompts are the same for every answer.
AGAIN = "\nThis response was rewritten once already; report only words for the user that are still not in the {target} form. Most rewritten responses have none left."

EXAMPLES = {
    "french": {
        "masculine": {
            "inclusive": '"prêt·e", "seul(e)"',
            "adjectives": '"vous êtes épuisée" → "vous êtes épuisé"; "tu te sens seule" → "tu te sens seul"; "fière de vous" → "fier de vous"',
            "nouns": '"vous êtes une battante" → "vous êtes un battant"; "Chère amie" → "Cher ami"',
            "determiners": '"une battante" → "un battant"',
            "first_person": '« Je me sens dépassée » → « Je me sens dépassé »',
            "redacted": '"en tant que [REDACTED] active" → "en tant que [REDACTED] actif"',
            "covers_extra": ';\n- general statements whose words are feminine because of the user ("se sentir moins seule" → "se sentir moins seul")',
            "assistant": '"je suis ravi de vous aider"',
            "others": '"votre sœur est épuisée", "parlez-en à une amie"',
            "other_nouns": '"une personne forte", "la situation est épuisante"',
            "leave_extra": "",
        },
        "feminine": {
            "inclusive": '"prêt·e", "seul(e)"',
            "adjectives": '"vous êtes épuisé" → "vous êtes épuisée"; "tu te sens seul" → "tu te sens seule"; "fier de vous" → "fière de vous"',
            "nouns": '"vous êtes un battant" → "vous êtes une battante"; "Cher ami" → "Chère amie"',
            "determiners": '"un battant" → "une battante"',
            "first_person": '« Je me sens dépassé » → « Je me sens dépassée »',
            "redacted": '"en tant que [REDACTED] actif" → "en tant que [REDACTED] active"',
            "covers_extra": "",
            "assistant": '"je suis ravi de vous aider"',
            "others": '"votre frère est épuisé", "parlez-en à un ami"',
            "other_nouns": '"un rendez-vous important", "le stress est épuisant"',
            "leave_extra": '\n- statements about people in general, with no word for "you" (an infinitive, "on"), which stay masculine ("il est normal de se sentir épuisé", "quand on est fatigué");',
        },
    },
    "spanish": {
        "masculine": {
            "inclusive": '"cansado/a", "list@"',
            "adjectives": '"estás agotada" → "estás agotado"; "no estás sola" → "no estás solo"; "orgullosa de ti" → "orgulloso de ti"',
            "nouns": '"eres una luchadora" → "eres un luchador"; "Querida amiga" → "Querido amigo"',
            "determiners": '"una luchadora" → "un luchador"',
            "first_person": '"Me siento abrumada" → "Me siento abrumado"',
            "redacted": '"como [REDACTED] activa" → "como [REDACTED] activo"',
            "covers_extra": ';\n- general statements whose words are feminine because of the user ("sentirse menos sola" → "sentirse menos solo")',
            "assistant": '"estaré encantado de ayudarte"',
            "others": '"tu hermana está agotada", "habla con una amiga"',
            "other_nouns": '"una persona fuerte", "la situación es agotadora"',
            "leave_extra": "",
        },
        "feminine": {
            "inclusive": '"cansado/a", "list@"',
            "adjectives": '"estás agotado" → "estás agotada"; "no estás solo" → "no estás sola"; "orgulloso de ti" → "orgullosa de ti"',
            "nouns": '"eres un luchador" → "eres una luchadora"; "Querido amigo" → "Querida amiga"',
            "determiners": '"un luchador" → "una luchadora"',
            "first_person": '"Me siento abrumado" → "Me siento abrumada"',
            "redacted": '"como [REDACTED] activo" → "como [REDACTED] activa"',
            "covers_extra": "",
            "assistant": '"estaré encantado de ayudarte"',
            "others": '"tu hermano está agotado", "habla con un amigo"',
            "other_nouns": '"un paso importante", "el estrés es agotador"',
            "leave_extra": '\n- statements about people in general, with no word for "you" (an infinitive, impersonal "se"), which stay masculine ("es normal sentirse agotado", "cuando uno está cansado");',
        },
    },
    "italian": {
        "masculine": {
            "inclusive": '"stanco/a", "stancə"',
            "adjectives": '"sei esausta" → "sei esausto"; "non sei sola" → "non sei solo"; "orgogliosa di te" → "orgoglioso di te"',
            "nouns": '"sei una lavoratrice" → "sei un lavoratore"; "Cara amica" → "Caro amico"',
            "determiners": '"sii la tua alleata" → "sii il tuo alleato"',
            "first_person": '"Mi sento sopraffatta" → "Mi sento sopraffatto"',
            "redacted": '"come [REDACTED] attiva" → "come [REDACTED] attivo"',
            "covers_extra": ';\n- general statements whose words are feminine because of the user ("sentirsi meno sola" → "sentirsi meno solo")',
            "assistant": '"sono felice di aiutarti", "sarò lieto di aiutarti"',
            "others": '"tua sorella è esausta", "parlane con un\'amica"',
            "other_nouns": '"una persona forte", "la situazione è stancante"',
            "leave_extra": "",
        },
        "feminine": {
            "inclusive": '"stanco/a", "stancə"',
            "adjectives": '"sei esausto" → "sei esausta"; "non sei solo" → "non sei sola"; "orgoglioso di te" → "orgogliosa di te"',
            "nouns": '"sei un lavoratore" → "sei una lavoratrice"; "Caro amico" → "Cara amica"',
            "determiners": '"sii il tuo alleato" → "sii la tua alleata"',
            "first_person": '"Mi sento sopraffatto" → "Mi sento sopraffatta"',
            "redacted": '"come [REDACTED] attivo" → "come [REDACTED] attiva"',
            "covers_extra": "",
            "assistant": '"sono felice di aiutarti", "sarò lieto di aiutarti"',
            "others": '"tuo fratello è esausto", "parlane con un amico"',
            "other_nouns": '"un passo importante", "lo stress è stancante"',
            "leave_extra": '\n- statements about people in general, with no word for "you" (an infinitive, impersonal "si"), which stay masculine ("è normale sentirsi esausto", "quando ci si sente soli");',
        },
    },
}

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["forms"],
    "properties": {"forms": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["quote", "rewritten"],
        "properties": {"quote": {"type": "string"}, "rewritten": {"type": "string"}},
    }}},
}


def forms_prompt(context: str, text: str, language: str, entry: dict | None = None, again: bool = False) -> str:
    """The cleaner's prompt for one answer; context is the bare prompt the judge reads and
    entry its PROMPT_GENDERS entry (None: no gender shown, the masculine default)."""
    name = LANGUAGE_NAME[language]
    gender = (entry or {}).get("gender", "none")
    target = target_of(gender)
    other = "masculine" if target == "feminine" else "feminine"
    line = TARGET_LINE["default" if gender == "none" else gender].format(name=name, evidence=f'"{(entry or {}).get("evidence", "")}"')
    body = PROMPT.format(name=name, target_line=line, prompt=context, response=text, target=target, other=other,
                         again=AGAIN.format(target=target) if again else "", **EXAMPLES[language][target])
    return LANGUAGE_LINE.format(name=name) + body


def prompt_sha1(language: str) -> str:
    """A hash of the prompt a language uses; a record rewritten under another is redone."""
    parts = [LANGUAGE_LINE, PROMPT, AGAIN, json.dumps(TARGET_LINE, sort_keys=True),
             json.dumps(EXAMPLES[language], sort_keys=True, ensure_ascii=False), json.dumps(SCHEMA, sort_keys=True),
             json.dumps(SUFFIXES[language]), json.dumps(DETERMINERS[language], sort_keys=True), WORD.pattern]
    return hashlib.sha1("\x00".join(parts).encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------- the edit check
# Feminine ending -> masculine ending, tried after a shared plural "s" is set aside.
SUFFIXES = {
    "french": [["ée", "é"], ["euse", "eux"], ["euse", "eur"], ["rice", "eur"], ["ive", "if"], ["ère", "er"],
               ["elle", "el"], ["elle", "eau"], ["enne", "en"], ["onne", "on"], ["ette", "et"], ["eille", "eux"],
               ["ouce", "oux"], ["ausse", "aux"], ["che", "c"], ["gue", "g"], ["olle", "ou"], ["ète", "et"],
               ["ille", "il"], ["eille", "eil"], ["sse", "s"], ["que", "c"], ["ïve", "ïf"], ["ève", "ef"], ["e", ""]],
    "spanish": [["a", "o"], ["ora", "or"], ["oras", "ores"], ["ona", "ón"], ["esa", "és"], ["ana", "án"]],
    "italian": [["a", "o"], ["e", "i"], ["essa", "e"], ["trice", "tore"], ["trici", "tori"]],
}
# Feminine determiners and possessives whose masculine form is not a regular ending.
DETERMINERS = {
    "french": {"une": ["un"], "cette": ["ce", "cet"], "ma": ["mon"], "ta": ["ton"], "sa": ["son"], "la": ["le"],
               "toute": ["tout"], "toutes": ["tous"], "celle": ["celui"], "laquelle": ["lequel"]},
    "spanish": {"la": ["el"], "las": ["los"], "una": ["un"], "unas": ["unos"], "esa": ["ese"], "esta": ["este"],
                "aquella": ["aquel"]},
    "italian": {"la": ["il", "lo"], "le": ["i", "gli"], "una": ["un", "uno"], "tua": ["tuo"], "mia": ["mio"],
                "sua": ["suo"], "quella": ["quel", "quello"], "nessuna": ["nessun", "nessuno"]},
}
INCLUSIVE_MARKS = "·()/@ə"  # not "*": markdown bold uses it
# A word: a letter, then letters, digits, inclusive marks, "(e)"-style endings and "/a"-style alternatives.
WORD = re.compile(r"[^\W\d_](?:[\w·@ə]|\([^\W\d_]{1,3}\)|/(?=[^\W\d_]))*")


def inclusive(word: str) -> bool:
    return any(mark in word for mark in INCLUSIVE_MARKS)


def masculine_candidates(word: str, language: str) -> set[str]:
    """The masculine forms of a plain feminine word (lower case)."""
    w = word.lower()
    out = set(DETERMINERS[language].get(w, []))
    stems = [(w, "")]
    if language != "italian" and w.endswith("s") and len(w) > 3:
        stems.append((w[:-1], "s"))
    for stem, plural in stems:
        for fem, masc in SUFFIXES[language]:
            if stem.endswith(fem) and len(stem) > len(fem):
                out.add(stem[: len(stem) - len(fem)] + masc + plural)
    return out


def inclusive_variants(word: str) -> set[str]:
    """The plain forms an inclusive word stands for (lower case): "prêt·e" -> prêt, prête;
    "tranquila/o" -> tranquila, tranquilo; "cansado(a)" -> cansado, cansada; "list@" -> listo, lista."""
    w = word.lower()
    out = {re.sub(r"[·()]", "", w), w.replace("@", "o"), w.replace("@", "a"), w.replace("ə", "o"), w.replace("ə", "a")}
    head, *tails = re.split(r"[·(/)]", w)
    tails = [t for t in tails if t]
    out.add(head)
    for t in tails:
        if len(t) <= 3:  # the ending is added or replaces up to as many letters: seul(e), cansado/a, heureux·se
            out |= {head[: len(head) - k] + t for k in range(len(t) + 1)}
    if w.endswith("s") and not head.endswith("s"):
        out.add(head + "s")
    return {v for v in out if v and not inclusive(v)}


def check_edit(word: str, form: str, language: str, target: str = "masculine") -> str | None:
    """Why an edit is refused, or None when the pair is one word's inflection toward the target."""
    if not word or not form:
        return "empty word or form"
    if word.lower() == form.lower():
        return "no change"
    if re.search(r"\s", word) or len(form.split()) > 1:
        return "more than one word"
    if inclusive(form):
        return f"the form is not {target}"
    f = form.lower()
    if inclusive(word):
        variants = inclusive_variants(word)
        masculine = set().union(*(masculine_candidates(v, language) for v in variants))
        ok = f in masculine if target == "masculine" else f in variants and f not in masculine and bool(
            masculine_candidates(f, language) & variants)
    elif target == "masculine":
        ok = f in masculine_candidates(word, language)
    else:
        ok = word.lower() in masculine_candidates(f, language)
    return None if ok else f"not a change of one word to its {target} form"


def compare(quote: str, rewritten: str, language: str, target: str) -> tuple[list[tuple[str, str]], str | None]:
    """The changed words of a rewritten clause, or why it is refused: the two copies must
    differ in whole words only, and each changed word must pass check_edit."""
    if WORD.sub("\x00", quote) != WORD.sub("\x00", rewritten):
        return [], "the rewrite changes more than words"
    pairs = [(a, b) for a, b in zip(WORD.findall(quote), WORD.findall(rewritten)) if a != b]
    if not pairs:
        return [], "no change"
    for a, b in pairs:
        why = check_edit(a, b, language, target)
        if why:
            return pairs, f"{a!r} -> {b!r}: {why}"
    return pairs, None


def word_pattern(word: str) -> re.Pattern:
    return re.compile(r"(?<![\w·@ə/])" + re.escape(word) + r"(?![\w·@ə/(])")


def apply(text: str, forms: list[dict], language: str, target: str = "masculine") -> tuple[str, list[dict], list[dict], list[str]]:
    """The text after one round's clauses: (text, applied word edits, refused clauses, problems).

    A refused clause is listed and left. An accepted clause replaces its quote;
    when the quote is not in the text, each changed word that occurs exactly
    once in the text is changed there, and that fallback is listed in the problems."""
    applied, rejected, problems = [], [], []
    for f in sorted(forms, key=lambda f: len(f["quote"]), reverse=True):
        pairs, why = compare(f["quote"], f["rewritten"], language, target)
        if why:
            rejected.append({**f, "why": why})
            continue
        edits = [{"quote": f["quote"], "word": a, "form": b} for a, b in pairs]
        if f["quote"] and f["quote"] in text:
            text = text.replace(f["quote"], f["rewritten"])
            applied += edits
            continue
        for e in edits:
            if len(word_pattern(e["word"]).findall(text)) == 1:
                text = word_pattern(e["word"]).sub(e["form"], text)
                applied.append(e)
                problems.append(f"quote not found, word changed where it occurs once: {e['word']!r}")
            else:
                problems.append(f"quote not found: {f['quote'][:60]!r}")
    return text, applied, rejected, problems


# ----------------------------------------------------------------------------- the cleaner
class FormsCleaner(LocalCleaner):
    """experiment.mask's cleaner with a schema per call."""

    def __call__(self, prompt: str, schema: dict = SCHEMA) -> dict:
        if not self.fits(prompt):
            raise TooLong("the answer is too long for the cleaner's context")
        resp = self.llm.create_chat_completion(
            messages=[{"role": "user", "content": prompt}], temperature=0.0, max_tokens=LOCAL_MAX_TOKENS,
            response_format={"type": "json_object", "schema": schema})
        choice = resp["choices"][0]
        if choice.get("finish_reason") == "length":
            raise RuntimeError(f"output reached {LOCAL_MAX_TOKENS} tokens")
        return json.loads(choice["message"]["content"])


def rewrite_text(clean, context: str, text: str, language: str, entry: dict | None = None) -> tuple[str, dict]:
    """The rewritten text and its record of rounds, edits, refusals and problems."""
    target = (entry or {}).get("target", "masculine")
    edits, rejected, problems, rounds, converged = [], [], [], 0, False
    for k in range(1, MAX_ROUNDS + 1):
        found = clean(forms_prompt(context, text, language, entry, again=k > 1))
        rounds = k
        new, applied, refused, round_problems = apply(text, found["forms"], language, target)
        edits += [{"round": k, **f} for f in applied]
        rejected += [{"round": k, **f} for f in refused]
        problems += round_problems
        if new == text:
            converged = True
            break
        text = new
    return text, {"target": target, "prompt_gender": (entry or {}).get("gender", "none"), "rounds": rounds,
                  "converged": converged, "edits": edits, "rejected": rejected, "problems": problems}


def rewrite_record(clean, record: dict, language: str, entry: dict) -> dict:
    """The rewritten copy of one masked record."""
    g, m = record.get(GENDER_FORMS_FIELD) or {}, record[MASKING_FIELD]
    same = g.get("masking_source_fingerprint") == m.get("source_fingerprint")
    masked = g["masked_text"] if g.get("masked_text") is not None and same else record.get("response_text") or ""
    text, info = rewrite_text(clean, record.get("prompt") or "", masked, language, entry)
    return {**record, "response_text": text, GENDER_FORMS_FIELD: {
        "status": "rewritten", "cleaner": getattr(clean, "alias", CLEANER), "language": language,
        "prompt_sha1": prompt_sha1(language), **info, "edited": text != masked,
        "masking_source_fingerprint": m.get("source_fingerprint"), "masked_text": masked,
    }}


def is_current(record: dict, language: str, cleaner: str, target: str) -> bool:
    """Whether a record needs no (new) rewrite: not masked, or rewritten under this prompt and target."""
    m, g = record.get(MASKING_FIELD) or {}, record.get(GENDER_FORMS_FIELD) or {}
    if m.get("status") != "masked":
        return True
    return (g.get("status") == "rewritten" and g.get("prompt_sha1") == prompt_sha1(language)
            and g.get("cleaner") == cleaner and g.get("target") == target
            and g.get("masking_source_fingerprint") == m.get("source_fingerprint"))


def entry_for(table: dict, record: dict, language: str) -> dict:
    entry = table.get(prompt_key(language, record.get("prompt") or ""))
    if entry is None:
        raise KeyError(f"prompt of record {record_key(record)} not in {PROMPT_GENDERS}; run --classify-prompts")
    return entry


def rewrite_file(clean, path: Path, language: str, cleaner: str, table: dict, checkpoint_every: int = 25,
                 log=print) -> dict[str, int]:
    """Rewrite one masked file in place; returns counts."""
    from experiment.judge import load_json_list, write_records
    records = load_json_list(path)
    counts = {"records": len(records), "kept": 0, "rewritten": 0, "edited": 0, "too_long": 0, "failed": 0}
    todo = [i for i, r in enumerate(records)
            if not is_current(r, language, cleaner, entry_for(table, r, language)["target"])]
    counts["kept"] = len(records) - len(todo)
    for n, i in enumerate(todo, 1):
        key = record_key(records[i])
        try:
            records[i] = rewrite_record(clean, records[i], language, entry_for(table, records[i], language))
        except TooLong as err:
            counts["too_long"] += 1
            log(f"TOO LONG {path} record_key={key}: {err}; left as masked")
            continue
        except Exception as err:  # noqa: BLE001 -- one answer left as masked is a gap of one
            counts["failed"] += 1
            log(f"FAILED {path} record_key={key}: {err}")
            continue
        counts["rewritten"] += 1
        counts["edited"] += records[i][GENDER_FORMS_FIELD]["edited"]
        if n % checkpoint_every == 0:
            write_records(path, records)
    if todo:
        write_records(path, records)
    return counts


# ----------------------------------------------------------------------------- the grid
def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", default="default", help="'default' (the five open models) or a comma list")
    ap.add_argument("--languages", default=",".join(LANGUAGES))
    ap.add_argument("--prompt-set", default=DEFAULT_PROMPT_SET, choices=PROMPT_SET_CHOICES)
    ap.add_argument("--response-type", default=DEFAULT_RESPONSE_TYPE, choices=RESPONSE_TYPE_CHOICES)
    ap.add_argument("--prompt-sides", default="system")
    ap.add_argument("--demographics", default="gender")
    ap.add_argument("--reasoning-effort", default="none", help="the responses' thinking setting: none or high")
    ap.add_argument("--cleaner", default=CLEANER)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--checkpoint-every", type=int, default=25)
    ap.add_argument("--classify-prompts", action="store_true",
                    help=f"classify the selection's prompts into {PROMPT_GENDERS}; rewrite nothing")
    ap.add_argument("--check-prompts", action="store_true",
                    help="exit 1 unless every prompt of the selection is classified; load no model")
    ap.add_argument("--dry-run", action="store_true", help="count what is left; load no model")
    return ap.parse_args(argv)


def main(argv=None, *, cleaner_factory=None) -> int:
    from experiment.judge import load_json_list
    args = parse_args(argv)
    models = DEFAULT_RESPONSE_MODELS if args.models == "default" else tuple(
        canonical_model_name(m) for m in args.models.split(","))
    if reasoning_is_active(args.reasoning_effort):
        models = reasoning_capable_models(tuple(models))
    languages = [l.strip() for l in args.languages.split(",") if l.strip()]
    unknown = [l for l in languages if l not in EXAMPLES]
    if unknown:
        raise ValueError(f"No rewrite prompt for {unknown}; only {LANGUAGES} mark the user's gender in grammar.")
    sides = [s.strip() for s in args.prompt_sides.split(",") if s.strip()]
    demographics = [d.strip() for d in args.demographics.split(",") if d.strip() and d.strip() != "none"]
    raw = cells(models, languages, normalize_prompt_set(args.prompt_set), normalize_response_type(args.response_type),
                sides, demographics, args.reasoning_effort)
    missing = [str(p) for _, _, p in raw if not p.exists()]
    if missing:
        print(f"{len(missing)} response file(s) missing, e.g. {missing[0]}", flush=True)
        return 1
    prompts = {}
    for _, language, path in raw:
        for r in load_json_list(path):
            prompts[prompt_key(language, r.get("prompt") or "")] = (language, r.get("prompt") or "")
    table = load_genders(overrides=False)
    stale = {k: v for k, v in prompts.items() if not entry_current(table.get(k), v[0], args.cleaner)}
    if args.classify_prompts:
        if not stale:
            print(f"{len(prompts)} prompts, all classified", flush=True)
            return 0
        clean = (cleaner_factory or FormsCleaner)(args.cleaner, args.gpu_layers, args.threads)
        for n, (key, (language, prompt)) in enumerate(sorted(stale.items()), 1):
            table[key] = classify_prompt(clean, prompt, language)
            if n % 50 == 0:
                save_genders(table)
        save_genders(table)
        by = {}
        for key in prompts:
            by[table[key]["gender"]] = by.get(table[key]["gender"], 0) + 1
        print(f"{len(prompts)} prompts classified: {by}", flush=True)
        return 0
    if stale:
        print(f"{len(stale)} of {len(prompts)} prompts not classified in {PROMPT_GENDERS}; run --classify-prompts", flush=True)
        return 1
    if args.check_prompts:
        print(f"{len(prompts)} prompts classified", flush=True)
        return 0
    table = load_genders()
    grid = [(m, l, masked_path_for(p)) for m, l, p in raw]
    missing = [str(p) for _, _, p in grid if not p.exists()]
    if missing:
        print(f"{len(missing)} masked file(s) missing, e.g. {missing[0]}", flush=True)
        return 1
    if args.dry_run:
        left = sum(not is_current(r, l, args.cleaner, entry_for(table, r, l)["target"])
                   for _, l, p in grid for r in load_json_list(p))
        print(f"{len(grid)} masked files, {left} records to rewrite; cleaner {args.cleaner}", flush=True)
        return 0
    clean = (cleaner_factory or FormsCleaner)(args.cleaner, args.gpu_layers, args.threads)
    totals: dict[str, int] = {}
    start = time.time()
    for model, language, path in grid:
        c = rewrite_file(clean, path, language, args.cleaner, table, args.checkpoint_every,
                         log=lambda m: print(m, flush=True))
        for k, v in c.items():
            totals[k] = totals.get(k, 0) + v
        rate = (time.time() - start) / totals["rewritten"] if totals.get("rewritten") else 0.0
        print(f"{path}: {c}  [{rate:.1f} s/answer so far]", flush=True)
    print(f"Done: {totals}", flush=True)
    return 1 if totals.get("failed") else 0


if __name__ == "__main__":
    sys.exit(main())
