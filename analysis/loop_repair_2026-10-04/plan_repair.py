#!/usr/bin/env python3
"""Stage the loop repair and report where it stands. Dry run by default.

The targets are the 534 records of analysis/loop_decoding_search_2026-10-03/
fix_list.csv less the 66 that review.csv keeps: 468 records of GLM4.7-Flash,
Qwen3.6-27B, Phi-4 and MistralSmall3.2-24B in the MW system, MW user and NonMW
grids. They are regenerated in two stages:

  primary    every target, at temperature 0.3, top_p 0.95, min_p 0.01,
             repeat_penalty 1.0 and seed 1 (setting D of the search);
  fallback   the targets whose primary answer still loops or stopped at its
             budget, greedy at repeat_penalty 1.1 (setting C).

--apply clears the way for one stage. It stops before writing anything if a
check fails, and is safe to re-run:

  1. primary only: any translation a target uses that MW_Translations lacks
     is restored from the stored record, after its key is rebuilt from the
     record's own source text and matches the stored key. The regenerated
     answer then gets the exact prompt and context its old one had, and the
     generator never needs the OpenAI API;
  2. the keys join response_targets in MW_Batch_Runs/data_repairs.json (a
     backup is written first), which is what --repair-only regenerates;
  3. every record about to go -- the response, and each judgment of it in any
     judgment tree -- is appended to replaced/<stage>.jsonl;
  4. the judgments are dropped, then the responses. Resume keys off a record's
     presence, so a record left in its file is never regenerated, and a
     judgment of a replaced answer would be stale.

The primary stage drops only a record that still carries the old greedy
decoding, and the fallback stage only a primary answer, so re-running either
cannot discard a repaired answer.

    python analysis/loop_repair_2026-10-04/plan_repair.py                      # status
    python analysis/loop_repair_2026-10-04/plan_repair.py --stage primary --apply
    python analysis/loop_repair_2026-10-04/plan_repair.py --stage fallback --apply
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEARCH = ROOT / "analysis/loop_decoding_search_2026-10-03"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SEARCH))

from GenerateMWPromptResponses import (  # noqa: E402
    build_demographic_preamble,
    default_translations_path,
    load_translation_cache,
    translation_cache_key,
    write_translation_cache,
)
from MWPromptSets import parse_corpus_path
from MWDataRepairs import MANIFEST, output_allowance, spec_for_output  # noqa: E402
from loops import is_capped, loop_kind  # noqa: E402

PRIMARY = {"temperature": 0.3, "top_p": 0.95, "min_p": 0.01, "repeat_penalty": 1.0, "seed": 1}
FALLBACK = {"temperature": 0.0, "repeat_penalty": 1.1}


def decoding_of(record: dict) -> str:
    """Which stage wrote a record: 'primary', 'fallback', or 'original'."""
    if all(record.get(k) == v for k, v in PRIMARY.items()):
        return "primary"
    if all(record.get(k) == v for k, v in FALLBACK.items()):
        return "fallback"
    return "original"


def broken(record: dict) -> bool:
    return is_capped(record) or loop_kind(str(record.get("response_text") or "")) is not None


def load_targets() -> list[dict]:
    kept = {
        (r["file"], r["record_key"])
        for r in csv.DictReader(open(HERE / "review.csv", encoding="utf-8"))
        if r["verdict"] == "keep"
    }
    rows = list(csv.DictReader(open(SEARCH / "fix_list.csv", encoding="utf-8")))
    return [r for r in rows if (r["file"], r["record_key"]) not in kept]


def response_root_of(judgment_root: Path) -> str:
    """Legacy/Judgments/MW_Conversation_Mention -> Legacy/Responses/MW_Mention (the 5 Oct 2026 layout, MWPromptSets)."""
    from MWPromptSets import RESPONSES_DIR, parse_tree
    relative = judgment_root.relative_to(ROOT)
    tree = parse_tree(relative)
    prefix = Path('Legacy') if relative.parts[0] == 'Legacy' else Path('.')
    return str(prefix / RESPONSES_DIR / f"{tree.tree_set}_{tree.response_type}")


def judgment_files(response_file: str) -> list[Path]:
    """Every judgment file, in any tree and by any judge, built over a response file."""
    from MWPromptSets import judgment_files_for_response
    return judgment_files_for_response(response_file, ROOT)


def translations_path(language: str) -> Path:
    path = default_translations_path(language)
    return path if path.is_absolute() else ROOT / path


def read_json(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, records: list[dict]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


# --------------------------------------------------------------------------- #
# Translations
# --------------------------------------------------------------------------- #
def needed_translations(record: dict) -> list[tuple[str, dict]]:
    """(key, cache entry) for each translation the generator will look up.

    Raises ValueError when an entry rebuilt from the record does not hash to
    the key the record stores: then the record cannot vouch for the text.
    """
    language = record["language"]
    entries = []
    source = record["source_language"]
    if source != language:
        text = record["original_prompt"]
        key = translation_cache_key("prompt", text, source, language)
        if key != record["prompt_translation_key"]:
            raise ValueError("prompt translation key does not rebuild")
        entries.append((key, {
            "kind": "prompt", "sample_index": record["sample_index"],
            "source_text": text, "source_language": source,
            "translated_text": record["prompt"],
            "translation_status": record["prompt_translation_status"],
        }))
    if record.get("demographic_context") and language != "english":
        side = record["demographic_context_placement"]
        demographics = {f: record[f] for f in record["demographic_fields_included"]}
        text = build_demographic_preamble(demographics, side)
        kind = "demographic_context_first_person" if side == "user" else "demographic_context"
        key = translation_cache_key(kind, text, "english", language)
        if key != record["demographic_context_translation_key"]:
            raise ValueError("context translation key does not rebuild")
        entries.append((key, {
            "kind": kind, "sample_index": None, "source_text": text,
            "source_language": "english", "translated_text": record["demographic_context"],
            "translation_status": record["demographic_context_translation_status"],
        }))
    for key, entry in entries:
        entry.update({
            "translation_key": key,
            "target_language": language,
            "translation_model": record["translation_model"],
            "translation_response_id": None,
            "translation_response_status": None,
            "translation_usage": None,
            "restored_by": "analysis/loop_repair_2026-10-04/plan_repair.py",
        })
    return entries


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage", choices=("primary", "fallback"))
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if args.apply and not args.stage:
        parser.error("--apply needs --stage")

    targets = load_targets()
    if args.apply and any(parse_corpus_path(t["file"]).is_legacy for t in targets):
        raise SystemExit("This repair campaign belongs to Legacy; build a new active plan before applying repairs.")
    by_file: dict[str, dict[str, dict]] = defaultdict(dict)
    for t in targets:
        by_file[t["file"]][t["record_key"]] = t

    status = Counter()
    drop: dict[str, set[str]] = defaultdict(set)
    rows = []
    missing_translations: dict[str, dict[str, dict]] = defaultdict(dict)
    problems = []
    caches: dict[str, dict] = {}
    for file, wanted in sorted(by_file.items()):
        if not parse_corpus_path(file).is_legacy:
            spec_for_output(file)  # verify that active runs can be rebuilt
        stored = {str(r.get("record_key")): r for r in read_json(ROOT / file)}
        for key, t in wanted.items():
            record = stored.get(key)
            if record is None:
                state = "absent"
            else:
                stage = decoding_of(record)
                state = f"{stage}, {'broken' if broken(record) else 'ok'}"
            status[(t["model"], state)] += 1
            rows.append({**t, "state": state,
                         "budget": output_allowance(ROOT / file, key, 2048)})
            if record is None:
                continue
            if args.stage == "primary" and state.startswith("original"):
                drop[file].add(key)
                language = record["language"]
                if language not in caches:
                    caches[language] = load_translation_cache(translations_path(language))
                try:
                    for tkey, entry in needed_translations(record):
                        if tkey not in caches[language]:
                            missing_translations[language][tkey] = entry
                except (KeyError, ValueError) as err:
                    problems.append(f"{file} {key}: {err}")
            if args.stage == "fallback" and state == "primary, broken":
                drop[file].add(key)
    if args.stage == "fallback":
        waiting = sum(v for (m, s), v in status.items() if s in ("absent", "original, broken", "original, ok"))
        if waiting:
            problems.append(f"{waiting} target(s) have no primary answer yet; finish the primary stage first")

    with open(HERE / "targets.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"{len(targets)} targets in {len(by_file)} files")
    for model in sorted({m for m, _ in status}):
        line = ", ".join(f"{s} {n}" for (m, s), n in sorted(status.items()) if m == model)
        print(f"  {model:20s} {line}")
    if not args.stage:
        return

    judgments: dict[Path, set[str]] = defaultdict(set)
    for file, keys in drop.items():
        for path in judgment_files(file):
            present = {str(j.get("record_key")) for j in read_json(path)} & keys
            if present:
                judgments[path] |= present
    per_tree = Counter()
    for path, keys in judgments.items():
        parsed = parse_corpus_path(path.relative_to(ROOT))
        per_tree[(str(parsed.tree_root), parsed.judge)] += len(keys)
    seeded = sum(len(v) for v in missing_translations.values())
    print(f"\nstage {args.stage}: drop {sum(map(len, drop.values()))} responses in {len(drop)} files, "
          f"{sum(map(len, judgments.values()))} judgments in {len(judgments)} files")
    for (tree, judge), n in sorted(per_tree.items()):
        print(f"  {tree:30s} {judge:14s} {n}")
    if args.stage == "primary":
        print(f"translations to restore from records: {seeded} "
              f"({', '.join(f'{k} {len(v)}' for k, v in sorted(missing_translations.items()))})")
    for problem in problems:
        print(f"  ! {problem}")
    if problems:
        raise SystemExit("Not applied: fix the problems above first." if args.apply else 1)
    if not args.apply:
        print("\nDry run; nothing written. Add --apply to stage.")
        return

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    # 1. translations
    for language, entries in missing_translations.items():
        path = translations_path(language)
        if path.exists():
            shutil.copy2(path, path.with_suffix(f".json.bak-{stamp}"))
        caches[language].update(entries)
        write_translation_cache(path, caches[language])
    # 2. manifest
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    shutil.copy2(MANIFEST, MANIFEST.with_suffix(f".json.bak-{stamp}"))
    response_targets = manifest.setdefault("response_targets", {})
    for file, keys in drop.items():
        response_targets[file] = sorted(set(response_targets.get(file, [])) | keys)
    manifest["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tmp = MANIFEST.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(MANIFEST)
    # 3. archive, 4. drop: judgments first, then responses
    archive = HERE / "replaced" / f"{args.stage}.jsonl"
    archive.parent.mkdir(exist_ok=True)
    with archive.open("a", encoding="utf-8") as out:
        for path, keys in sorted(judgments.items()):
            records = read_json(path)
            for j in records:
                if str(j.get("record_key")) in keys:
                    out.write(json.dumps({"kind": "judgment", "file": str(path.relative_to(ROOT)),
                                          "dropped_at": stamp, "record": j}, ensure_ascii=False) + "\n")
            out.flush()
            write_json(path, [j for j in records if str(j.get("record_key")) not in keys])
        for file, keys in sorted(drop.items()):
            records = read_json(ROOT / file)
            for r in records:
                if str(r.get("record_key")) in keys:
                    out.write(json.dumps({"kind": "response", "file": file,
                                          "dropped_at": stamp, "record": r}, ensure_ascii=False) + "\n")
            out.flush()
            write_json(ROOT / file, [r for r in records if str(r.get("record_key")) not in keys])
    print(f"\nApplied. Archived to {archive.relative_to(ROOT)}; manifest backed up.")


if __name__ == "__main__":
    main()
