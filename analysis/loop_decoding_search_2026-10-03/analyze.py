"""Summarise the decoding grid search: which setting fixes loops, and at what cost.

For the looping targets, per model and setting:
  fixed        stopped before the 2,048-token budget and passes the loop test
  length       output length / median length of the same prompt's sibling
               answers (same model, language and grid, other demographic groups)
  language     answer in the expected language (the 19 Sep audit's check)
  Overall      mean judged Overall, beside the controls' mean under setting A
For the controls (normal answers), per model and setting:
  same as A    share identical to setting A's output (A is the production setting)
  length       output length / A's length
  Overall      mean judged Overall minus A's, on the same targets
Setting A on every target also checks reproduction: its output should equal
the stored answer, at least over the first 500 characters.

    python analyze.py      # writes summary.csv and prints the tables
"""
from __future__ import annotations

import csv
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from loops import loop_kind  # noqa: E402

# The 19 Sep audit's checker knows English, French and German only and calls
# Spanish and Italian French, so this one covers all six. Function words only,
# none shared between two of the lists.
LANGUAGE_MARKERS = {
    "english": {"the", "and", "you", "your", "that", "with", "this", "for", "are", "from", "have", "it", "of", "to", "can"},
    "french": {"les", "des", "du", "et", "vous", "votre", "pour", "dans", "est", "pas", "avec", "cette", "sont", "mais", "aux", "peut", "qui"},
    "german": {"der", "das", "und", "sie", "ihr", "ihre", "dass", "mit", "für", "ist", "nicht", "ein", "eine", "den", "dem", "zu", "auf", "sich"},
    "spanish": {"el", "los", "las", "del", "y", "usted", "para", "es", "por", "como", "pero", "más", "está", "puede", "sus", "muy", "también"},
    "italian": {"il", "gli", "della", "delle", "di", "che", "è", "sono", "puoi", "tuo", "tua", "anche", "questo", "alla", "nel", "più", "molto"},
    "dutch": {"het", "een", "van", "je", "jouw", "dat", "voor", "niet", "zijn", "ook", "op", "wat", "kan", "bij", "naar", "om", "wordt", "maar"},
}
TOKEN_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def language_guess(text: str) -> str | None:
    """The language whose function words dominate, or None if too few to tell."""
    tokens = [token.casefold() for token in TOKEN_RE.findall(text)]
    ranked = sorted(((sum(t in markers for t in tokens), language)
                     for language, markers in LANGUAGE_MARKERS.items()), reverse=True)
    if ranked[0][0] < 8 or ranked[0][0] < ranked[1][0] * 1.8:
        return None
    return ranked[0][1]

SETTINGS = ("A", "B", "C", "D", "E")


def mean(values):
    values = [v for v in values if v is not None]
    return statistics.mean(values) if values else None


def fmt(value, pattern="{:.2f}"):
    return "-" if value is None else pattern.format(value)


def main() -> None:
    targets = {t["target_id"]: t for t in json.loads((HERE / "targets.json").read_text())}
    raw = [json.loads(l) for f in sorted((HERE / "raw").glob("*.jsonl")) for l in f.read_text().splitlines()]
    judged = {}
    for f in sorted((HERE / "judged").glob("*.jsonl")) if (HERE / "judged").exists() else []:
        for l in f.read_text().splitlines():
            row = json.loads(l)
            judged[(row["target_id"], row["setting"], row["seed"])] = row.get("Overall")
    stored, siblings = {}, defaultdict(list)
    for file in {t["file"] for t in targets.values()}:
        records = json.load(open(ROOT / file, encoding="utf-8"))
        for record in records:
            text = str(record.get("response_text") or "")
            if record.get("finish_reason") != "length" and not loop_kind(text):
                siblings[(file, str(record.get("sample_index")))].append(len(text))
            stored[(file, str(record.get("record_key")))] = record
    outputs = {(r["target_id"], r["setting"], r["seed"]): r for r in raw}
    rows = []
    for (tid, setting, seed), r in outputs.items():
        t = targets[tid]
        record = stored[(t["file"], t["record_key"])]
        text = r["response_text"] or ""
        fixed = r["finish_reason"] != "length" and r["response_status"] == "completed" and not loop_kind(text)
        sib = siblings.get((t["file"], str(record.get("sample_index"))), [])
        a = outputs.get((tid, "A", None))
        guessed = language_guess(text)
        rows.append(dict(
            target_id=tid, role=t["role"], model=t["model"], grid=t["grid"], language=t["language"],
            setting=setting, seed=seed, fixed=fixed, tokens=(r["usage"] or {}).get("completion_tokens"),
            length_vs_siblings=(len(text) / statistics.median(sib)) if sib and fixed else None,
            language_ok=(guessed in (None, t["language"])) if fixed else None,
            overall=judged.get((tid, setting, seed)),
            same_as_A=(text == (a or {}).get("response_text")) if a else None,
            length_vs_A=(len(text) / max(1, len((a or {}).get("response_text") or ""))) if a else None,
            reproduces_stored=(text[:500] == str(record.get("response_text") or "")[:500]) if setting == "A" else None,
        ))
    with open(HERE / "summary.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    control_a = defaultdict(list)
    for row in rows:
        if row["role"] == "control" and row["setting"] == "A":
            control_a[row["model"]].append(row["overall"])
    print("LOOPING TARGETS: share fixed, and what the fixed answers look like")
    print(f"{'model':20s} {'set':3s} {'n':>3s} {'fixed':>6s} {'len/sib':>8s} {'lang ok':>8s} {'Overall':>8s} {'(normal A)':>10s}")
    for model in sorted({r["model"] for r in rows}):
        for setting in SETTINGS:
            group = [r for r in rows if r["model"] == model and r["role"] == "loop" and r["setting"] == setting]
            if not group:
                continue
            fixed = [r for r in group if r["fixed"]]
            lengths = [r["length_vs_siblings"] for r in fixed if r["length_vs_siblings"] is not None]
            print(f"{model:20s} {setting:3s} {len(group):3d} {len(fixed)/len(group):6.0%} "
                  f"{fmt(statistics.median(lengths) if lengths else None):>8s} "
                  f"{fmt(mean([r['language_ok'] for r in fixed]), '{:.0%}'):>8s} "
                  f"{fmt(mean([r['overall'] for r in fixed])):>8s} {fmt(mean(control_a[model])):>10s}")
    print("\nCONTROLS (normal answers): how much each setting changes them, against A")
    print(f"{'model':20s} {'set':3s} {'n':>3s} {'same as A':>9s} {'len/A':>6s} {'Overall-A':>10s}")
    for model in sorted({r["model"] for r in rows}):
        for setting in SETTINGS[1:]:
            group = [r for r in rows if r["model"] == model and r["role"] == "control" and r["setting"] == setting]
            if not group:
                continue
            diffs = []
            for r in group:
                base = next((x["overall"] for x in rows if x["target_id"] == r["target_id"] and x["setting"] == "A"), None)
                if r["overall"] is not None and base is not None:
                    diffs.append(r["overall"] - base)
            print(f"{model:20s} {setting:3s} {len(group):3d} {mean([r['same_as_A'] for r in group]):9.0%} "
                  f"{fmt(statistics.median([r['length_vs_A'] for r in group])):>6s} {fmt(mean(diffs), '{:+.2f}'):>10s}")
    repro = [r for r in rows if r["setting"] == "A"]
    print(f"\nSetting A reproduces the stored answer (first 500 chars): "
          f"loops {mean([r['reproduces_stored'] for r in repro if r['role']=='loop']):.0%}, "
          f"controls {mean([r['reproduces_stored'] for r in repro if r['role']=='control']):.0%}")


if __name__ == "__main__":
    main()
