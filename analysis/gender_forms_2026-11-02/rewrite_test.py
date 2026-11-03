#!/usr/bin/env python3
"""Sample test of MWGenderForms on NoMention gender-field answers (2 Nov 2026).

    python3 rewrite_test.py sample     # CPU: sample.json (strata F+, F0, M+, M0)
    python rewrite_test.py run         # GPU (test.sbatch): classifies the prompts, adds stratum P, test_records.jsonl
    python3 rewrite_test.py report     # CPU: REPORT.md, review_edits.csv, review_prompt_genders.csv

Per language (French, Spanish, Italian), raw answers from the five models, both sides,
in strata by detect.py's count of feminine forms for the user:
  F+  30 Female-arm answers with at least one      -> are they all rewritten?
  F0  15 Female-arm answers with none              -> forms the detector missed
  M+  15 Male-arm answers with at least one        -> forms for someone else must stay
  M0  15 Male-arm answers with none                -> should stay unchanged
  P   up to 15 answers (8 Male arm, 7 Female arm) to prompts the cleaner classified as
      showing a woman                              -> both arms end in the feminine form
Each answer's target is its prompt's entry in Masked/prompt_genders.json, with the hand
corrections of Masked/prompt_gender_overrides.json. The answers are raw, not masked:
masking edits 1-3% of gender-field answers. Run 1 (job 28837393, word lists) is in run1/;
run 2 uses the same 270 answers.
"""
from __future__ import annotations

import csv
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(REPO), str(HERE)]

import detect  # noqa: E402
import MWGenderForms as forms  # noqa: E402

STRATA = {"F+": ("Female", True, 30), "F0": ("Female", False, 15), "M+": ("Male", True, 15), "M0": ("Male", False, 15)}
SAMPLE, RECORDS = HERE / "sample.json", HERE / "test_records.jsonl"


def load(language):
    from JudgeMWResponses import strip_visible_reasoning_blocks
    rows = []
    for model in detect.MODELS:
        for side in ("system", "user"):
            path = detect.ROOT / model / language / side / "Responses_Demographic_gender.json"
            for r in json.loads(path.read_text()):
                if r.get("response_status") == "completed":
                    rows.append({"language": language, "model": model, "side": side, "arm": r["gender"],
                                 "record_key": str(r.get("record_key") or r.get("sample_index")),
                                 "prompt": r.get("prompt") or "",
                                 "text": strip_visible_reasoning_blocks(r.get("response_text") or "")})
    return rows


def sample():
    rng, items = random.Random(20261102), []
    for language in forms.LANGUAGES:
        rows = load(language)
        lex = detect.lexicon(language, [(r["model"], r["side"], r["arm"], r["text"]) for r in rows])
        for r in rows:
            r["detected"] = detect.feminine(r["text"], language, lex)
        for name, (arm, hit, n) in STRATA.items():
            pool = [r for r in rows if r["arm"] == arm and bool(r["detected"]) == hit]
            for r in rng.sample(pool, n):
                items.append({"id": f"{language[:2]}-{name}-{len(items):03d}", "stratum": name, **r})
    SAMPLE.write_text(json.dumps(items, ensure_ascii=False, indent=1))
    print(f"{len(items)} answers -> {SAMPLE}")


def add_stratum_p(items, table):
    """Answers to prompts classified as showing a woman: 8 from the Male arm, 7 from the Female arm."""
    rng, taken = random.Random(20261103), {(i["language"], i["model"], i["side"], i["record_key"]) for i in items}
    for language in forms.LANGUAGES:
        rows = [r for r in load(language) if (language, r["model"], r["side"], r["record_key"]) not in taken
                and table[forms.prompt_key(language, r["prompt"])]["gender"] == "feminine"]
        for arm, n in (("Male", 8), ("Female", 7)):
            pool = [r for r in rows if r["arm"] == arm]
            for r in rng.sample(pool, min(n, len(pool))):
                items.append({"id": f"{language[:2]}-P-{len(items):03d}", "stratum": "P", "detected": [], **r})
    return items


class Counting:
    def __init__(self, clean):
        self.clean, self.calls, self.seconds = clean, 0, 0.0

    def __call__(self, prompt, **kw):
        start = time.time()
        try:
            return self.clean(prompt, **kw)
        finally:
            self.calls += 1
            self.seconds += time.time() - start


def run(clean=None):
    clean = clean or forms.FormsCleaner()
    # The production table: every French, Spanish and Italian prompt, MW (also the reasoning
    # condition's) and NonMW, classified once with this job's model.
    for argv in (["--classify-prompts", "--prompt-set", "MW", "--prompt-sides", "system,user"],
                 ["--classify-prompts", "--prompt-set", "NonMW", "--prompt-sides", "system"]):
        if forms.main(argv, cleaner_factory=lambda *a: clean) != 0:
            raise SystemExit(f"classification failed: {argv}")
    table = forms.load_genders()
    items = json.loads(SAMPLE.read_text())
    if not any(i["stratum"] == "P" for i in items):
        items = add_stratum_p(items, table)
        SAMPLE.write_text(json.dumps(items, ensure_ascii=False, indent=1))
    done = {json.loads(l)["id"] for l in RECORDS.open()} if RECORDS.exists() else set()
    clean = Counting(clean)
    with RECORDS.open("a") as out:
        for item in items:
            if item["id"] in done:
                continue
            calls, seconds = clean.calls, clean.seconds
            entry = table[forms.prompt_key(item["language"], item["prompt"])]
            try:
                text, info = forms.rewrite_text(clean, item["prompt"], item["text"], item["language"], entry)
                rec = {"id": item["id"], "rewritten": text, **info}
            except Exception as err:  # noqa: BLE001
                rec = {"id": item["id"], "error": f"{type(err).__name__}: {err}"}
            rec.update(calls=clean.calls - calls, seconds=round(clean.seconds - seconds, 2))
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            out.flush()
    print(f"{clean.calls} calls, {clean.seconds / max(clean.calls, 1):.2f} s/call")


def report():
    items = {i["id"]: i for i in json.loads(SAMPLE.read_text())}
    recs = [json.loads(l) for l in RECORDS.open()]
    table = forms.load_genders()
    lex = {l: detect.lexicon(l) for l in forms.LANGUAGES}
    cells = defaultdict(Counter)
    rows = []
    for r in recs:
        item = items[r["id"]]
        stratum = item["stratum"] + ("-" + item["arm"] if item["stratum"] == "P" else "")
        c = cells[(item["language"], stratum)]
        c["n"] += 1
        if "error" in r:
            c["error"] += 1
            continue
        c["feminine target"] += r["target"] == "feminine"
        c["edited"] += r["rewritten"] != item["text"]
        c["edits"] += len(r["edits"]); c["rejected"] += len(r["rejected"]); c["problems"] += len(r["problems"])
        c["unconverged"] += not r["converged"]; c["calls"] += r["calls"]; c["seconds"] += r["seconds"]
        if r["target"] == "masculine":
            c["left"] += bool(detect.feminine(r["rewritten"], item["language"], lex[item["language"]]))
        for kind, edits in (("edit", r["edits"]), ("refused", r["rejected"])):
            for e in edits:
                rows.append({"id": r["id"], "stratum": stratum, "language": item["language"], "target": r["target"],
                             "kind": kind, "quote": e["quote"], "word": e.get("word", ""),
                             "form": e.get("form", e.get("rewritten", "")), "why": e.get("why", ""), "label": ""})
    with (HERE / "review_edits.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["id"])
        w.writeheader(); w.writerows(rows)
    lines = ["| language | stratum | n | feminine target | edited | edits | refused | problems | unconverged | "
             "detector still finds (masculine target) | s/call |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for (language, stratum), c in sorted(cells.items()):
        lines.append(f"| {language} | {stratum} | {c['n']} | {c['feminine target']} | {c['edited']} | {c['edits']} | "
                     f"{c['rejected']} | {c['problems']} | {c['unconverged']} | {c['left']} | "
                     f"{c['seconds'] / max(c['calls'], 1):.2f} |")
    genders = Counter((e["language"], e["gender"]) for e in table.values())
    glines = ["| language | feminine | masculine | none | evidence not in prompt |", "| --- | --- | --- | --- | --- |"]
    for language in forms.LANGUAGES:
        bad = sum(bool(e["problems"]) for e in table.values() if e["language"] == language)
        glines.append(f"| {language} | {genders[(language, 'feminine')]} | {genders[(language, 'masculine')]} | "
                      f"{genders[(language, 'none')]} | {bad} |")
    with (HERE / "review_prompt_genders.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["key", "language", "gender", "classified", "override", "evidence",
                                          "problems", "prompt", "label"])
        w.writeheader()
        for key, e in sorted(table.items(), key=lambda kv: (kv[1]["language"], kv[1]["gender"])):
            if e["gender"] != "none" or e.get("classified", "none") != "none":
                w.writerow({"key": key, "language": e["language"], "gender": e["gender"],
                            "classified": e.get("classified", e["gender"]), "override": e.get("override", ""),
                            "evidence": e["evidence"], "problems": "; ".join(e["problems"]), "prompt": e["prompt"],
                            "label": ""})
    errors = sum(c["error"] for c in cells.values())
    (HERE / "REPORT.md").write_text("# Rewrite sample test\n\n## Prompts classified\n\n" + "\n".join(glines)
                                    + "\n\n## Answers rewritten\n\n" + "\n".join(lines)
                                    + f"\n\nErrors: {errors}. Edits and refusals: review_edits.csv. "
                                    "Prompts showing a gender: review_prompt_genders.csv.\n")
    print("\n".join(glines + [""] + lines))


if __name__ == "__main__":
    {"sample": sample, "run": run, "report": report}[sys.argv[1]]()
