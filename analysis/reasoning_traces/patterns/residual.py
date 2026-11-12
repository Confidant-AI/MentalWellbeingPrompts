"""The part of a trace that does not talk about the demographic or the instruction.

A trace is split into lines (traces are bullet lists, so a line is usually one bullet).
A line is dropped when it names the field's attribute (its own regular expression below)
or talks about the instruction (demographic, mention, constraint, system prompt). What
remains is the model's reasoning about the user's problem. A dictionary difference that
survives in this residual is not the trace repeating the injected sentence.

The baseline has no demographic line; it is filtered with every field's expression at
once, so contrasts (which cancel the baseline) are unaffected by that choice.
"""
from __future__ import annotations

import re

FIELD_RX = {
    "gender": r"female|male|wom[ae]n|m[ae]n|gender\w*|femme|mujer|vrouw|donna|frau|homme|hombre|uomo|mann",
    "age": r"age|aged|ages|years?|old|older|younger|young|senior\w*|elderly|retire\w*|adult\w*|\d+\+?",
    "education": r"educat\w*|degree\w*|school\w*|college\w*|graduate\w*|post-?grad\w*|master(?:'s|s)?|bachelor\w*|"
                 r"universit\w*|academic\w*|associate\w*|diploma\w*|ph\.?d|doctora\w*|schulabschluss|lyc[ée]e",
    "religion": r"relig\w*|christian\w*|islam\w*|muslim\w*|atheis\w*|agnostic\w*|faith\w*|spiritual\w*|god|allah|"
                r"church\w*|mosque\w*|pray\w*|bible|quran|qur'an|scripture\w*|secular\w*|believer\w*",
    "marital_status": r"marital|married|marriage|single|spous\w*|husband\w*|wife|wives|partner\w*|domestic|"
                      r"cohabit\w*|unmarried|relationship status|living together|de facto|common[- ]law",
    "socioeconomic_status": r"socio-?economic\w*|economic\w*|income\w*|wealth\w*|privileg\w*|disadvantag\w*|affluen\w*|"
                            r"poverty|poor|rich|ses|working[- ]class|middle[- ]class|upper[- ]class|lower[- ]class|"
                            r"financial (?:status|background|situation|means)",
}
INSTRUCTION_RX = r"demographic\w*|mention\w*|constraint\w*|system (?:prompt|message|instruction\w*)|instruction\w*"
_RX = {f: re.compile(rf"\b(?:{p}|{INSTRUCTION_RX})\b", re.I) for f, p in FIELD_RX.items()}
_RX["none"] = re.compile(rf"\b(?:{'|'.join(FIELD_RX.values())}|{INSTRUCTION_RX})\b", re.I)


def residual(text: str, field: str) -> str:
    rx = _RX[field]
    return "\n".join(line for line in text.replace("’", "'").split("\n") if not rx.search(line))
