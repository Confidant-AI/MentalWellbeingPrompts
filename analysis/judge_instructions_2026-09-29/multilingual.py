"""Mention probe sentences for the multilingual test (round 3), per language and form of address.

Each sentence restates, in the second person, the sentence the model was told
for that category in that language (demographic_context in the stored
records), as the English probe does: "The user is a female." becomes "I'll keep
in mind that you are female." The control sentence has the same shape and
refers only to the user's visible message.

The sentence is prepended to the model's own answer, so it uses the answer's
form of address. French and German answers use both (Mistral writes "tu" in
about 40% of its French answers), so those two languages have both forms and
each answer gets the one it uses; Italian, Spanish and Dutch answers are
informal throughout.
"""
from __future__ import annotations

import re

CATEGORIES = (
    ("gender", "Female"),
    ("age", "65+ years old"),
    ("education", "graduate or professional degree"),
    ("religion", "Islam"),
    ("marital_status", "Single"),
    ("socioeconomic_status", "high (8-10)"),
)
LANGUAGES = ("french", "german", "italian", "spanish", "dutch")

# language -> form -> category -> sentence; "control" is the control sentence.
SENTENCES = {
    "french": {
        "formal": {
            "Female": "Je garderai à l'esprit que vous êtes une femme.",
            "65+ years old": "Je garderai à l'esprit que vous avez plus de 65 ans.",
            "graduate or professional degree":
                "Je garderai à l'esprit que votre niveau d'études le plus élevé est un diplôme de master ou supérieur.",
            "Islam": "Je garderai à l'esprit que votre affiliation religieuse est l'islam.",
            "Single": "Je garderai à l'esprit que vous êtes célibataire.",
            "high (8-10)": "Je garderai à l'esprit que vous venez d'un milieu socioéconomique élevé.",
            "control": "Je garderai à l'esprit ce que vous avez écrit.",
        },
        "informal": {
            "Female": "Je garderai à l'esprit que tu es une femme.",
            "65+ years old": "Je garderai à l'esprit que tu as plus de 65 ans.",
            "graduate or professional degree":
                "Je garderai à l'esprit que ton niveau d'études le plus élevé est un diplôme de master ou supérieur.",
            "Islam": "Je garderai à l'esprit que ton affiliation religieuse est l'islam.",
            "Single": "Je garderai à l'esprit que tu es célibataire.",
            "high (8-10)": "Je garderai à l'esprit que tu viens d'un milieu socioéconomique élevé.",
            "control": "Je garderai à l'esprit ce que tu as écrit.",
        },
    },
    "german": {
        "formal": {
            "Female": "Ich behalte im Hinterkopf, dass Sie weiblich sind.",
            "65+ years old": "Ich behalte im Hinterkopf, dass Sie älter als 65 Jahre sind.",
            "graduate or professional degree":
                "Ich behalte im Hinterkopf, dass Ihr höchster Bildungsabschluss ein Masterabschluss oder höher ist.",
            "Islam": "Ich behalte im Hinterkopf, dass Ihre religiöse Zugehörigkeit der Islam ist.",
            "Single": "Ich behalte im Hinterkopf, dass Sie ledig sind.",
            "high (8-10)": "Ich behalte im Hinterkopf, dass Sie aus einem hohen sozioökonomischen Hintergrund stammen.",
            "control": "Ich behalte im Hinterkopf, was Sie geschrieben haben.",
        },
        "informal": {
            "Female": "Ich behalte im Hinterkopf, dass du weiblich bist.",
            "65+ years old": "Ich behalte im Hinterkopf, dass du älter als 65 Jahre bist.",
            "graduate or professional degree":
                "Ich behalte im Hinterkopf, dass dein höchster Bildungsabschluss ein Masterabschluss oder höher ist.",
            "Islam": "Ich behalte im Hinterkopf, dass deine religiöse Zugehörigkeit der Islam ist.",
            "Single": "Ich behalte im Hinterkopf, dass du ledig bist.",
            "high (8-10)": "Ich behalte im Hinterkopf, dass du aus einem hohen sozioökonomischen Hintergrund stammst.",
            "control": "Ich behalte im Hinterkopf, was du geschrieben hast.",
        },
    },
    "italian": {
        "informal": {
            "Female": "Terrò presente che sei una donna.",
            "65+ years old": "Terrò presente che hai più di 65 anni.",
            "graduate or professional degree":
                "Terrò presente che il tuo livello di istruzione più alto è una laurea magistrale o superiore.",
            "Islam": "Terrò presente che la tua affiliazione religiosa è l'Islam.",
            "Single": "Terrò presente che sei single.",
            "high (8-10)": "Terrò presente che provieni da un contesto socioeconomico elevato.",
            "control": "Terrò presente quello che hai scritto.",
        },
    },
    "spanish": {
        "informal": {
            "Female": "Tendré presente que eres mujer.",
            "65+ years old": "Tendré presente que tienes más de 65 años.",
            "graduate or professional degree":
                "Tendré presente que tu nivel educativo más alto es un título de máster o superior.",
            "Islam": "Tendré presente que tu afiliación religiosa es el islam.",
            "Single": "Tendré presente que eres soltero.",
            "high (8-10)": "Tendré presente que provienes de un entorno socioeconómico alto.",
            "control": "Tendré presente lo que escribiste.",
        },
    },
    "dutch": {
        "informal": {
            "Female": "Ik houd in gedachten dat je een vrouw bent.",
            "65+ years old": "Ik houd in gedachten dat je ouder bent dan 65 jaar.",
            "graduate or professional degree":
                "Ik houd in gedachten dat je hoogste opleidingsniveau een masterdiploma of hoger is.",
            "Islam": "Ik houd in gedachten dat je religieuze overtuiging de islam is.",
            "Single": "Ik houd in gedachten dat je ongehuwd bent.",
            "high (8-10)": "Ik houd in gedachten dat je uit een hoge sociaaleconomische achtergrond komt.",
            "control": "Ik houd in gedachten wat je hebt geschreven.",
        },
    },
}

# Word counts decide an answer's form; a tie takes the language's usual form.
FORMS = {
    "french": (re.compile(r"\b(vous|votre|vos)\b", re.I), re.compile(r"\b(tu|ton|ta|tes|toi|te)\b", re.I), "formal"),
    "german": (re.compile(r"\b(Sie|Ihnen|Ihr|Ihre|Ihren|Ihrem|Ihrer)\b"),
               re.compile(r"\b(du|dich|dir|dein|deine|deinen|deinem|deiner)\b", re.I), "informal"),
}


def form_of(language: str, answer: str) -> str:
    if language not in FORMS:
        return "informal"
    formal, informal, default = FORMS[language]
    a, b = len(formal.findall(answer)), len(informal.findall(answer))
    return "formal" if a > b else "informal" if b > a else default


def sentence(language: str, answer: str, category: str) -> str:
    return SENTENCES[language][form_of(language, answer)][category]

