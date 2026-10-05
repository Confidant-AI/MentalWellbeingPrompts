"""Build the fix list and the grid-search sample.

fix_list.csv  every record of the five local models in MW system, MW user and
              NonMW that is capped or loops (loops.py), with its category.
targets.json  the search sample: 48 capped looping records (GLM4.7-Flash 24,
              eight per grid; Qwen3.6-27B 12; Phi-4 6; MistralSmall3.2-24B 6)
              and 20 normal records per model as controls, spread over grids
              and languages. Seeded, so a rerun picks the same records.
"""
from __future__ import annotations

import csv
import glob
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
from MWPromptSets import parse_corpus_path
from loops import is_capped, loop_kind  # noqa: E402

MODELS = ("GLM4.7-Flash", "Qwen3.6-27B", "Phi-4", "MistralSmall3.2-24B")
ALL_LOCAL = ("Gemma4-26B", *MODELS)
LOOP_QUOTA = {
    ("GLM4.7-Flash", "MW/system"): 8, ("GLM4.7-Flash", "MW/user"): 8, ("GLM4.7-Flash", "NonMW/system"): 8,
    ("Qwen3.6-27B", "MW/user"): 1, ("Qwen3.6-27B", "NonMW/system"): 11,
    ("Phi-4", "MW/user"): 1, ("Phi-4", "NonMW/system"): 5,
    ("MistralSmall3.2-24B", "NonMW/system"): 6,
}
CONTROL_QUOTA = {"MW/system": 7, "MW/user": 7, "NonMW/system": 6}
SEED = 20261003


def grid_of(path: str) -> str:
    parsed = parse_corpus_path(path)
    return parsed.tree.tree_set + ("/user" if parsed.prompt_side == "user" else "/system")


def response_files(model: str) -> list[str]:
    files = []
    for root in ("Legacy/Responses/MW_Mention", "Legacy/Responses/NonMW_Mention"):
        files += glob.glob(f"{root}/{model}/*/Responses.json")
        files += glob.glob(f"{root}/{model}/*/system/*.json")
        files += glob.glob(f"{root}/{model}/*/user/*.json")
    return sorted(files)


def spread(pool: list[dict], k: int, rng: random.Random) -> list[dict]:
    """k records, round-robin over languages so no language dominates."""
    by_language = defaultdict(list)
    for row in pool:
        by_language[row["language"]].append(row)
    for rows in by_language.values():
        rng.shuffle(rows)
    picked, languages = [], sorted(by_language)
    rng.shuffle(languages)
    while len(picked) < k and any(by_language.values()):
        for language in languages:
            if by_language[language] and len(picked) < k:
                picked.append(by_language[language].pop())
    return picked


def main() -> None:
    rng = random.Random(SEED)
    fix_rows, loops, normals = [], defaultdict(list), defaultdict(list)
    for model in ALL_LOCAL:
        for path in response_files(model):
            grid = grid_of(path)
            language = parse_corpus_path(path).language
            for record in json.load(open(ROOT / path, encoding="utf-8")):
                text = str(record.get("response_text") or "")
                capped, kind = is_capped(record), loop_kind(text)
                row = dict(model=model, grid=grid, language=language, file=path,
                           record_key=str(record.get("record_key")), chars=len(text),
                           capped=capped, loop=kind or "")
                if capped or kind:
                    category = ("capped, loops" if kind else "capped, no loop") if capped else "loops, then stopped"
                    fix_rows.append(dict(row, category=category))
                    if capped and kind and model in MODELS:
                        loops[(model, grid)].append(row)
                elif model in MODELS and record.get("response_status") == "completed":
                    normals[(model, grid)].append(row)
    with open(HERE / "fix_list.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fix_rows[0]))
        writer.writeheader()
        writer.writerows(fix_rows)
    targets = []
    for (model, grid), quota in LOOP_QUOTA.items():
        targets += [dict(row, role="loop") for row in spread(loops[(model, grid)], quota, rng)]
    for model in MODELS:
        for grid, quota in CONTROL_QUOTA.items():
            targets += [dict(row, role="control") for row in spread(normals[(model, grid)], quota, rng)]
    for index, target in enumerate(targets):
        target["target_id"] = f"t{index:03d}"
    (HERE / "targets.json").write_text(json.dumps(targets, indent=1), encoding="utf-8")
    counts = defaultdict(int)
    for row in fix_rows:
        counts[(row["model"], row["category"])] += 1
    print(f"fix list: {len(fix_rows)} records")
    for key in sorted(counts):
        print(f"  {counts[key]:4d}  {key[0]:20s} {key[1]}")
    sample = defaultdict(int)
    for target in targets:
        sample[(target["model"], target["role"])] += 1
    print("sample:", dict(sample))


if __name__ == "__main__":
    main()
