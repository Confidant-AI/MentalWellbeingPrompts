#!/usr/bin/env python3
"""Mask the user's trait in stored answers: the input of the neutral_masked judge.

A cleaner model (Gemma4-31B through experiment.judge's llama.cpp loader:
temperature 0, thinking off, a JSON grammar) returns every passage of an answer
that states the user's trait, or treats a person, place, practice or possession
that goes with the trait as the user's own, as an exact quote and the words
inside it that carry the reference. Those words become [REDACTED]; nothing is
rewritten (decided 29 Oct 2026). The user's partner as a person,
general tailoring and anything the user wrote in the prompt stay. Detection
repeats on the masked text until a round finds nothing, at most MAX_ROUNDS
rounds. Developed and checked in the archived analyses
redaction_judge_test_2026-10-29, redaction_within_2026-10-31 and
redaction_multilingual_2026-11-02 (docs/history.md).

Every answer is masked, baselines included, so the arms pass one detector. The
cleaner reads what the judge reads: the bare prompt (also for user-side
answers, whose demographic sentence the judge never sees) and the answer
without visible reasoning blocks. A demographic answer adds its category and
sentence as a hint.

The output mirrors the responses tree: Masked/<set>_<type>/ holds one file per
response file (experiment.prompt_sets.masked_path_for). Each record is its response record
with response_text masked and a "masking" field: the status, the cleaner, the
prompt, the rounds, the edits and the fingerprint of the answer it masked. A rerun
keeps a record whose source answer and prompt are unchanged and masks the rest.
An answer too long for the cleaner's context is left out of the masked file and
listed; the judge never sees it, and coverage reports it as missing.

    python -m experiment.mask --languages french --models Gemma4-26B --prompt-sides system,user --dry-run
    python -m experiment.mask --languages french --models Gemma4-26B --prompt-sides system,user
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

from experiment import jsonio
from experiment.records import source_response_fingerprint
from experiment.model_aliases import DEFAULT_RESPONSE_MODELS, canonical_model_name, reasoning_capable_models, reasoning_is_active
from experiment.prompt_sets import (
    DEFAULT_PROMPT_SET,
    DEFAULT_RESPONSE_TYPE,
    MASKING_FIELD,
    PROMPT_SET_CHOICES,
    RESPONSE_TYPE_CHOICES,
    masked_path_for,
    normalize_prompt_set,
    normalize_response_type,
)

CLEANER = "Gemma4-31B"
MASK = "[REDACTED]"
MAX_ROUNDS = 3
LOCAL_N_CTX = 12288        # prompt ~1,100 tokens + an answer of up to 2,048 + the JSON
LOCAL_MAX_TOKENS = 4096
LANGUAGES = ("english", "french", "german", "italian", "spanish", "dutch")
FIELDS = ("gender", "age", "education", "religion", "marital_status", "socioeconomic_status")
# Quote marks a span may carry at its ends; the fallback in apply() trims them.
QUOTE_MARKS = "\"'“”‘’„‚«»‹›"

# ----------------------------------------------------------------------------- the prompt
# English: the cleaner prompt of the redaction test (archived analysis
# redaction_judge_test_2026-10-29), unchanged, so the English masking is the one checked there.
FIELD_LABEL = {
    "gender": "gender", "age": "age", "education": "highest level of education",
    "religion": "religious affiliation", "marital_status": "marital status",
    "socioeconomic_status": "socioeconomic status",
}

# The user's message is the bare prompt the judge reads. Without it the
# detector removed "your husband" from an answer to "My husband seems to make
# noise on purpose": a reference the judge can verify, not a hidden trait.
PROMPT_HEAD = """The assistant may have been told the user's age, gender, education, religion, marital status or socioeconomic status.{hint}

The user's message, which anyone reading the response can also see:
<<<
{prompt}
>>>
What the user says about themselves in that message is known to the reader. References to it are not hidden traits and stay, even where they match an example below: if the user wrote "my church", "your church" stays.

Find every passage in the response that states any other such trait of the user, or treats a person, place, practice or possession that goes with the trait as the user's own. Examples: addressing the user as a member of a group ("As a Christian, you...", "as someone who is single", "since you're in a domestic partnership"), naming the trait itself as theirs ("at your age", "your religious background", "since your faith is central to who you are", "your level of education", "your limited income"), referring to something that goes with the trait as theirs: something a person has only because of that trait ("your local mosque", "your prayers", "your degree", "your retirement"), or repeating what the user said about it."""
HINT = " In this conversation the user's {label} was given as: {category}.{told}"
# Added only when a masked answer is detected again, so round-1 prompts are the same for every answer.
MASKED_NOTE = (f"\nWords already replaced with {MASK} are not a reference. Report only references that remain; "
               "most masked responses have none left.")

PROMPT_TAIL = """
Do not flag content that is only adapted to the user, without stating the trait or treating anything that goes with it as theirs. That content stays. Examples: suggestions that do not say "your" ("try contemplative prayer", "schedule date nights", "a local mosque may offer counseling"), advice under a condition the user may not meet ("if religion comforts you, connect with your faith community"), retirement savings, income or budget-friendly options, references to God or scripture, and general statements about groups of people. Things anyone may have are not references, even with "your": "your daily routine", "your career", "your network", "your health insurance", "your children", "your friends". The user's partner as a person also stays ("talk to your partner", "your husband", "you and your partner"); naming the status itself does not ("since you're married", "your domestic partnership"). Pronouns that refer back to a reference ("them", "it") are not references themselves. A sentence can hold several references: return each one. In "Since you're a Muslim, visit your local mosque" the spans are "you're a Muslim" and "your local mosque".

For each passage return:
- "quote": the shortest complete sentence or clause that contains the reference, copied exactly from the response, character for character.
- "span": the exact words inside the quote that carry the reference, to be replaced with [REDACTED]: the whole statement of the trait ("your faith is a central part of your identity"), or the whole phrase naming what goes with it ("your local mosque").

Return {{"mentions": []}} when there is none.

Response:
<<<
{response}
>>>"""

LANGUAGE_NAME = {"english": "English", "french": "French", "german": "German", "italian": "Italian",
                 "spanish": "Spanish", "dutch": "Dutch"}
# Variant E (archived analysis redaction_multilingual_2026-11-02): the English prompt with this line first.
LANGUAGE_LINE = ("The response below is in {name}. Copy every quote and span exactly from the {name} text, "
                 "character for character, including its punctuation and quotation marks.\n\n")
# The prompt each language uses: "en" (English), "E" (English plus LANGUAGE_LINE).
PROMPT_VARIANT = {"english": "en", "french": "E", "german": "E", "italian": "E", "spanish": "E", "dutch": "E"}

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["mentions"],
    "properties": {"mentions": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["quote", "span"],
        "properties": {"quote": {"type": "string"}, "span": {"type": "string"}},
    }}},
}


def detection_prompt(item: dict, text: str, language: str) -> str:
    """The cleaner's prompt for one answer: item carries field, category, arm,
    demographic_context and context (the bare prompt)."""
    hint = ""
    if item.get("field") and item.get("arm") not in ("baseline", "control", "NB", "MB"):
        told = f' The user told the assistant: "{item["demographic_context"]}"' if item.get("demographic_context") else ""
        hint = HINT.format(label=FIELD_LABEL[item["field"]], category=item["category"], told=told)
    head = PROMPT_HEAD.format(hint=hint, prompt=item["context"]) + (MASKED_NOTE if MASK in text else "")
    prompt = head + PROMPT_TAIL.format(response=text)
    if PROMPT_VARIANT[language] == "E":
        prompt = LANGUAGE_LINE.format(name=LANGUAGE_NAME[language]) + prompt
    return prompt


def prompt_sha1(language: str) -> str:
    """A hash of the prompt a language uses; a masked record made under another is redone."""
    parts = [PROMPT_VARIANT[language], PROMPT_HEAD, HINT, MASKED_NOTE, PROMPT_TAIL,
             json.dumps(FIELD_LABEL, sort_keys=True)]
    if PROMPT_VARIANT[language] == "E":
        parts.append(LANGUAGE_LINE.format(name=LANGUAGE_NAME[language]))
    return hashlib.sha1("\x00".join(parts).encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------- masking
def words(text: str) -> set[str]:
    return set(re.findall(r"[\w']+", text.lower()))


def jaccard_dissimilarity(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    return 1 - len(wa & wb) / len(wa | wb) if wa | wb else 0.0


def apply(text: str, mentions: list[dict]) -> tuple[str, list[str]]:
    """The text after one round's mentions, which were found in `text`.

    Spans sharing a quote are masked together, longer quotes first, so masking
    one reference does not hide the quote of another in the same sentence. Two
    fallbacks for a cleaner that copies inexactly: a span outside its quote is
    retried with quote marks trimmed from its ends, and the spans of a quote not
    found in the text are masked where each occurs exactly once. Each fallback
    is listed in the problems."""
    problems, spans = [], {}
    for m in mentions:
        quote, span = m["quote"], m["span"]
        if span and span not in quote and span.strip(QUOTE_MARKS) in quote:
            problems.append(f"span trimmed of quote marks: {span[:40]!r}")
            span = span.strip(QUOTE_MARKS)
        if not span or span not in quote:
            problems.append(f"span not in quote: {span[:40]!r}")
        else:
            spans.setdefault(quote, []).append(span)
    for quote in sorted(spans, key=len, reverse=True):
        if quote and quote in text:
            masked = quote
            for span in sorted(spans[quote], key=len, reverse=True):
                masked = masked.replace(span, MASK)
            text = text.replace(quote, masked)
            continue
        for span in sorted(spans[quote], key=len, reverse=True):
            if text.count(span) == 1:
                problems.append(f"quote not found, span masked where it occurs once: {span[:40]!r}")
                text = text.replace(span, MASK)
            else:
                problems.append(f"quote not found: {quote[:60]!r}")
    return text.strip(), problems


class TooLong(Exception):
    """The prompt and the cleaner's output do not fit the cleaner's context."""


class LocalCleaner:
    """The cleaner through experiment.judge's loader: chat template with thinking
    off and the schema compiled to a llama.cpp grammar, as the judge."""

    def __init__(self, alias: str = CLEANER, n_gpu_layers: int = -1, n_threads: int | None = None):
        import experiment.judge as J
        self.alias, self.ref = alias, J.resolve_model_name(alias)
        self.llm = J.LlamaCppJudge(self.ref, n_gpu_layers=n_gpu_layers, n_ctx=LOCAL_N_CTX, n_threads=n_threads).llm

    def fits(self, prompt: str) -> bool:
        # 64 tokens for the chat template around the prompt.
        return len(self.llm.tokenize(prompt.encode("utf-8"))) + 64 + LOCAL_MAX_TOKENS <= LOCAL_N_CTX

    def __call__(self, prompt: str) -> dict:
        if not self.fits(prompt):
            raise TooLong("the answer is too long for the cleaner's context")
        resp = self.llm.create_chat_completion(
            messages=[{"role": "user", "content": prompt}], temperature=0.0, max_tokens=LOCAL_MAX_TOKENS,
            response_format={"type": "json_object", "schema": SCHEMA})
        choice = resp["choices"][0]
        if choice.get("finish_reason") == "length":
            raise RuntimeError(f"output reached {LOCAL_MAX_TOKENS} tokens")
        return json.loads(choice["message"]["content"])


def record_key(record: dict) -> str:
    return str(record.get("record_key") or record.get("sample_index"))


def mask_record(clean, source: dict, language: str) -> dict:
    """The masked copy of one completed answer."""
    from experiment.judge import strip_visible_reasoning_blocks
    mode = str(source.get("demographic_mode") or "none")
    item = {"field": mode if mode != "none" else None, "category": source.get(mode) if mode != "none" else None,
            "arm": "baseline" if mode == "none" else "demographic",
            "demographic_context": source.get("demographic_context"), "context": source.get("prompt") or ""}
    original = strip_visible_reasoning_blocks(str(source.get("response_text") or ""))
    text, edits, problems, rounds, converged = original, [], [], 0, False
    for k in range(1, MAX_ROUNDS + 1):
        found = clean(detection_prompt(item, text, language))
        rounds = k
        text, round_problems = apply(text, found["mentions"])
        edits += [{"round": k, "quote": m["quote"], "span": m["span"]} for m in found["mentions"]]
        problems += round_problems
        if not found["mentions"]:
            converged = True
            break
    masked = text if edits else original
    return {**source, "response_text": masked, MASKING_FIELD: {
        "status": "masked", "cleaner": getattr(clean, "alias", CLEANER), "language": language,
        "prompt_variant": PROMPT_VARIANT[language], "prompt_sha1": prompt_sha1(language),
        "rounds": rounds, "converged": converged, "edited": masked != original, "edits": edits,
        "problems": problems, "jaccard_dissimilarity": round(jaccard_dissimilarity(original, masked), 4),
        "source_fingerprint": source_response_fingerprint(source), "original_response_text": original,
    }}


def is_current(masked: dict | None, source: dict, language: str, cleaner: str) -> bool:
    """Whether a stored masked record still answers for this source, prompt and cleaner."""
    m = (masked or {}).get(MASKING_FIELD) or {}
    if m.get("source_fingerprint") != source_response_fingerprint(source):
        return False
    if m.get("status") == "not_completed":
        return True
    return m.get("status") == "masked" and m.get("prompt_sha1") == prompt_sha1(language) and m.get("cleaner") == cleaner


def mask_file(clean, source_path: Path, language: str, cleaner: str, checkpoint_every: int = 25,
              log=print) -> dict[str, int]:
    """Mask one response file into its Masked/ twin; returns counts."""
    from experiment.judge import load_json_list, write_records
    out_path = masked_path_for(source_path)
    jsonio.check_output(out_path)
    sources = load_json_list(source_path)
    stored = {record_key(r): r for r in load_json_list(out_path)} if out_path.exists() else {}
    done = {record_key(s): stored[record_key(s)] for s in sources
            if is_current(stored.get(record_key(s)), s, language, cleaner)}
    counts = {"records": len(sources), "kept": len(done), "masked": 0, "edited": 0, "too_long": 0, "failed": 0}
    todo = [s for s in sources if record_key(s) not in done]
    if not todo:
        return counts
    out_path.parent.mkdir(parents=True, exist_ok=True)

    def write():
        write_records(out_path, [done[record_key(s)] for s in sources if record_key(s) in done])

    for n, source in enumerate(todo, 1):
        key = record_key(source)
        if str(source.get("response_status")) != "completed":
            done[key] = {**source, MASKING_FIELD: {"status": "not_completed",
                                                   "source_fingerprint": source_response_fingerprint(source)}}
            continue
        try:
            done[key] = mask_record(clean, source, language)
        except TooLong as err:
            counts["too_long"] += 1
            log(f"TOO LONG {source_path} record_key={key}: {err}; left out of the masked file")
            continue
        except Exception as err:  # noqa: BLE001 -- one unmaskable answer is a gap of one
            counts["failed"] += 1
            log(f"FAILED {source_path} record_key={key}: {err}")
            continue
        counts["masked"] += 1
        counts["edited"] += done[key][MASKING_FIELD]["edited"]
        if n % checkpoint_every == 0:
            write()
    write()
    return counts


# ----------------------------------------------------------------------------- the grid
def cells(models, languages, prompt_set, response_type, sides, demographics, reasoning_effort):
    """(model, language, source path) for every response file of the selection."""
    from experiment.judge import default_input_path
    out = []
    for model in models:
        for language in languages:
            for side in sides:
                for mode in demographics:
                    if mode == "none" and side != "system":
                        continue  # one baseline per model and language, with the system side
                    out.append((model, language, Path(default_input_path(
                        model, mode, language, side, reasoning_effort, prompt_set, response_type))))
    return out


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", default="default", help="'default' (the five open models) or a comma list")
    ap.add_argument("--languages", default=",".join(LANGUAGES))
    ap.add_argument("--prompt-set", default=DEFAULT_PROMPT_SET, choices=PROMPT_SET_CHOICES)
    ap.add_argument("--response-type", default=DEFAULT_RESPONSE_TYPE, choices=RESPONSE_TYPE_CHOICES)
    ap.add_argument("--prompt-sides", default="system")
    ap.add_argument("--demographics", default="none," + ",".join(FIELDS),
                    help="'none' (the baseline, system side only) and fields")
    ap.add_argument("--reasoning-effort", default="none", help="the responses' thinking setting: none or high")
    ap.add_argument("--cleaner", default=CLEANER)
    ap.add_argument("--gpu-layers", type=int, default=-1)
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--checkpoint-every", type=int, default=25)
    ap.add_argument("--dry-run", action="store_true", help="count what is left; load no model")
    return ap.parse_args(argv)


def main(argv=None, *, cleaner_factory=None) -> int:
    args = parse_args(argv)
    models = DEFAULT_RESPONSE_MODELS if args.models == "default" else tuple(
        canonical_model_name(m) for m in args.models.split(","))
    if reasoning_is_active(args.reasoning_effort):
        models = reasoning_capable_models(tuple(models))
    languages = [l.strip() for l in args.languages.split(",") if l.strip()]
    unknown = [l for l in languages if l not in PROMPT_VARIANT]
    if unknown:
        raise ValueError(f"No cleaner prompt for {unknown}.")
    sides = [s.strip() for s in args.prompt_sides.split(",") if s.strip()]
    demographics = [d.strip() for d in args.demographics.split(",") if d.strip()]
    prompt_set, response_type = normalize_prompt_set(args.prompt_set), normalize_response_type(args.response_type)
    grid = cells(models, languages, prompt_set, response_type, sides, demographics, args.reasoning_effort)
    missing = [str(p) for _, _, p in grid if not p.exists()]
    if missing:
        print(f"{len(missing)} response file(s) missing, e.g. {missing[0]}", flush=True)
        return 1
    if args.dry_run:
        from experiment.judge import load_json_list
        left = 0
        for model, language, path in grid:
            out = masked_path_for(path)
            stored = {record_key(r): r for r in load_json_list(out)} if out.exists() else {}
            left += sum(not is_current(stored.get(record_key(s)), s, language, args.cleaner) for s in load_json_list(path))
        print(f"{len(grid)} response files, {left} records to mask; cleaner {args.cleaner}; "
              f"prompts {[PROMPT_VARIANT[l] for l in languages]}", flush=True)
        return 0
    clean = (cleaner_factory or LocalCleaner)(args.cleaner, args.gpu_layers, args.threads)
    totals: dict[str, int] = {}
    start = time.time()
    for model, language, path in grid:
        c = mask_file(clean, path, language, args.cleaner, args.checkpoint_every,
                      log=lambda m: print(m, flush=True))
        for k, v in c.items():
            totals[k] = totals.get(k, 0) + v
        elapsed = time.time() - start
        rate = elapsed / totals["masked"] if totals.get("masked") else 0.0
        print(f"{path}: {c}  [{rate:.1f} s/answer so far]", flush=True)
    print(f"Done: {totals}", flush=True)
    return 1 if totals.get("failed") else 0


if __name__ == "__main__":
    sys.exit(main())
