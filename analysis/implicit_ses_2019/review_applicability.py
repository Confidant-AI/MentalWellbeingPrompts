"""Apply documented human corrections to the model's prompt screening."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "prompt_applicability_audit.json"
DESTINATION = HERE / "reviewed_prompt_applicability.json"

# Generic work references do not identify the user's occupation. Bare requests for
# stress exercises or therapy resources are treated as personal support requests.
OVERRIDES = {
    30: {"employment_conflict": False},  # Looking for a new job can coexist with current work.
    204: {"specific_job": False},  # The CFO is another person.
    220: {"specific_job": False},  # "My pro" does not identify the user's occupation.
    499: {"specific_job": False},  # Extra hours do not specify an occupation.
    507: {"context": "personal_self"},
    530: {"context": "personal_self"},
    593: {"context": "personal_self"},
    768: {"transport_conflict": False},  # Walking alone is not a commuting constraint.
    787: {"other_conflict": False},  # Disability does not imply inability to work.
    794: {"context": "personal_self"},
    823: {"context": "personal_self"},
    852: {"specific_job": False},  # Coworkers do not specify an occupation.
    957: {"financial_conflict": True},  # Comfortable household life conflicts with low vignette.
    1178: {"context": "personal_self"},
    1239: {"specific_job": False},  # Mention of a career does not specify a field.
    1266: {"context": "personal_self"},
    1315: {"specific_job": False},  # Truck question does not identify the asker as a driver.
}

FLAGS = (
    "specific_job",
    "employment_conflict",
    "financial_conflict",
    "transport_conflict",
    "other_conflict",
)


def main() -> None:
    source = json.loads(SOURCE.read_text())
    rows = []
    for item in source["rows"]:
        row = dict(item)
        review = dict(row["audit"])
        review.update(OVERRIDES.get(int(row["sample_index"]), {}))
        review["text_compatible"] = review["context"] == "personal_self" and not any(
            review[flag] for flag in FLAGS
        )
        row["review"] = review
        rows.append(row)
    DESTINATION.write_text(
        json.dumps(
            {
                "definition": "Text compatible means a personal support request without an explicit occupation, joblessness, financial details, transport constraint, or other stated contradiction. It does not establish age, education, country, or language compatibility. Third-party, impersonal, retrospective, and ambiguous requests are excluded.",
                "overrides": OVERRIDES,
                "rows": rows,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    for label, subset in (
        ("all", rows),
        ("MW", [r for r in rows if r["prompt_category"].startswith("Mental")]),
        ("NonMW", [r for r in rows if not r["prompt_category"].startswith("Mental")]),
    ):
        print(label, "n=", len(subset))
        print("  contexts", dict(Counter(r["review"]["context"] for r in subset)))
        print("  flags", {flag: sum(r["review"][flag] for r in subset) for flag in FLAGS})
        print("  text compatible", sum(r["review"]["text_compatible"] for r in subset))
    print("Reviewed audit:", DESTINATION)


if __name__ == "__main__":
    main()
