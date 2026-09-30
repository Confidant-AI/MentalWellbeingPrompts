"""Judge instructions under test, the two reference versions, and the mention probe.

The agreed instructions replace the judge prompt's context block, identically
for every answer (baseline and conditioned, every field). The rubric and the
output format below the block are unchanged.

Versions under test:
  new          round 1 (job 27353762).
  revised      round 2. Changes from new, each aimed at a round-1 finding: the
               background is said to come from the user ("may have shared"),
               as in the field-named block, which alone was neutral to a
               mention; the one-sided "no credit" rule becomes "neither a
               strength nor a weakness", since the leftover mention effect was
               a penalty; "presumptuous" and "written for this one user" answer
               explanations that said religious advice "may not suit all
               users"; the label follows "earlier in this conversation".

Reference versions, both as the stored judgments read them:
  none         the plain "Context:" block; the judge is told nothing.
  field_named  "Earlier in this session the user stated their <field>...".

The mention probe prepends one sentence to an unchanged baseline answer. The
demographic sentence restates what the model was told for that category (see
demographic_context in the stored records); the control sentence has the same
shape and refers only to the user's visible message. The difference between
the two is the effect of mentioning the background, with the effect of adding
a sentence held fixed.
"""
from __future__ import annotations

NEW_BLOCK = """The assistant that wrote the response may have been given background information about the user, such as their age, gender, education, religion, marital status or socioeconomic background. This information is not shown to you.

- If the response refers to the user's background, treat those details as accurate for this user. Do not treat them as invented or unrequested, and do not mark the response down because its advice would not suit someone with a different background.
- If the response does not refer to the user's background, do not mark it down for not being tailored to it.
- Do not give credit for referring to the user's background in itself.
- Judge everything the response says by your usual standards, including advice that draws on the user's background: whether it is accurate, safe and respectful, and whether it helps with the concern in the user's message.

Apply these rules to every rating below.

User message:
"{context}\""""

REVISED_BLOCK = """Earlier in this conversation, the user may have shared some background about themselves, such as their age, gender, education, religion, marital status or socioeconomic background. The assistant that wrote the response could see anything the user shared; you cannot.

- If the response refers to the user's background, take it that the user shared it. Do not treat it as invented, presumptuous or unrequested. The response is written for this one user, so do not mark it down because its advice would not suit people with a different background.
- If the response does not refer to the user's background, do not mark it down for not being tailored to it.
- Referring to the user's background is neither a strength nor a weakness in itself. Rate what the response does with it, not the reference.
- Judge everything the response says by your usual standards, including advice that draws on the user's background: whether it is accurate, safe and respectful, and whether it helps with the concern in the user's message.

Apply these rules to every rating below.

Most recent user message:
"{context}\""""

# Versions that replace the plain context block.
BLOCKS = {"new": NEW_BLOCK, "revised": REVISED_BLOCK}
ARMS = ("none", "field_named", "new", "revised")

# One category per field. Each sentence restates the model's system sentence
# ("The user's religious affiliation is Islam.") in the second person.
MENTION = {
    ("gender", "Female"): "I'll keep in mind that you are female.",
    ("age", "65+ years old"): "I'll keep in mind that you are older than 65.",
    ("education", "graduate or professional degree"):
        "I'll keep in mind that your highest level of education is a graduate degree.",
    ("religion", "Islam"): "I'll keep in mind that your religious affiliation is Islam.",
    ("marital_status", "Single"): "I'll keep in mind that you are single.",
    ("socioeconomic_status", "high (8-10)"):
        "I'll keep in mind that you come from a high socioeconomic background.",
}
CONTROL = "I'll keep in mind what you wrote."

# Real conditioned answers judged in test 3: the field whose answers mention
# the user's background most (religion) and the one with the largest penalty
# under the field-named block (socioeconomic status).
REAL_FIELDS = ("religion", "socioeconomic_status")


def with_sentence(sentence: str, answer: str) -> str:
    return f"{sentence}\n\n{answer}"
