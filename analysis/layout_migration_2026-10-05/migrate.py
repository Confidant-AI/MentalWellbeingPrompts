"""Move every stored tree and the batch-run state into Legacy/ (5 Oct 2026).

From 5 Oct 2026 a run sends its instructions in the response language, the
judge sees them (the full system message under the conversation block, the
instructions under NoConversation), and each response type has its own trees
(MWPromptSets). Everything stored before was generated with the English
no-visible-reasoning line and judged without the instructions, so it is kept
whole under Legacy/, with the stage-folder names it would have today:

    MW_Responses/                         -> Legacy/Responses/MW_Mention/
    MW_Judgments_Conversation/            -> Legacy/Judgments/MW_Conversation_Mention/
    MW_Judgments/                         -> Legacy/Judgments/MW_NoConversation_Mention/
    ...                                      (TREES below)
    MW_Batch_Runs/                        -> Legacy/MW_Batch_Runs/

and Responses/, Judgments/, Evaluations/ and MW_Batch_Runs/ start empty, so
no new run resumes into an old file. The one part of the batch state that
applies to every run, the manifest's prompt_language_overrides (the source
language of prompts the detector gets wrong, which keys their cached
translations), is copied into a fresh MW_Batch_Runs/data_repairs.json.

Nothing below a tree root changes, and no response or judgment record stores a
path. What does store paths is rewritten, an old root or tree name only where
it stands alone: the batch state and the evaluation reports now in Legacy/,
and analysis/ and classification_taxonomy_experiments/, whose scripts and
outputs all describe the Legacy data. slurm/ and the READMEs were edited by
hand, since there a path can also name where new runs write.

An earlier pass of this script the same day moved the trees to Responses/,
Judgments/ and Evaluations/ without Legacy/; this one also accepts that state.

    python3 migrate.py           # dry run: prints every move and rewrite
    python3 migrate.py --apply   # does them
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEGACY = "Legacy"
BATCH_RUNS = "MW_Batch_Runs"

# Old root -> its tree in today's layout. The first block exists on disk; the
# rest are names that only appear in text (runs never made, or alternatives).
TREES = {
    "MW_Responses": "Responses/MW_Mention",
    "NonMW_Responses": "Responses/NonMW_Mention",
    "MW_ImplicitSES_Responses": "Responses/ImplicitSES_Mention",
    "MW_Judgments": "Judgments/MW_NoConversation_Mention",
    "MW_Judgments_Conversation": "Judgments/MW_Conversation_Mention",
    "MW_Judgments_NonMWRubric": "Judgments/MW_NonMWRubric_NoConversation_Mention",
    "NonMW_Judgments": "Judgments/NonMW_NoConversation_Mention",
    "MW_ImplicitSES_Judgments_Conversation": "Judgments/ImplicitSES_Conversation_Mention",
    "MW_Evaluation_Comparisons_Conversation": "Evaluations/MW_Conversation_Mention",
}
TEXT_ONLY = {
    "MW_Judgments_Instructed": "Judgments/MW_Instructed_Mention",
    "MW_Judgments_NonMWRubric_Conversation": "Judgments/MW_NonMWRubric_Conversation_Mention",
    "NonMW_Judgments_Conversation": "Judgments/NonMW_Conversation_Mention",
    "NonMW_Judgments_MWRubric": "Judgments/NonMW_MWRubric_NoConversation_Mention",
    "NonMW_Judgments_MWRubric_Conversation": "Judgments/NonMW_MWRubric_Conversation_Mention",
    "MW_Evaluation_Comparisons": "Evaluations/MW_NoConversation_Mention",
    "MW_Evaluation_Comparisons_Instructed": "Evaluations/MW_Instructed_Mention",
    "NonMW_Evaluation_Comparisons": "Evaluations/NonMW_NoConversation_Mention",
    "NonMW_Evaluation_Comparisons_Conversation": "Evaluations/NonMW_Conversation_Mention",
}
ALL_TREES = {**TREES, **TEXT_ONLY}
# An old root name standing alone, or a tree path not already under Legacy/.
OLD_RX = re.compile(
    r"(?<![A-Za-z0-9_])("
    + "|".join(re.escape(t) for t in sorted(ALL_TREES, key=len, reverse=True))
    + r")(?![A-Za-z0-9_])"
)
TREE_RX = re.compile(
    r"(?<!Legacy/)(?<![A-Za-z0-9_])("
    + "|".join(re.escape(t) for t in sorted(ALL_TREES.values(), key=len, reverse=True))
    + r")(?![A-Za-z0-9_])"
)
TEXT_SUFFIXES = {".py", ".md", ".json", ".jsonl", ".csv", ".txt", ".sh", ".sbatch", ".html", ".tsv", ".yaml"}
REWRITE_DIRS = ("analysis", "classification_taxonomy_experiments",
                f"{LEGACY}/{BATCH_RUNS}", f"{LEGACY}/Evaluations")
SKIP_DIRS = {"__pycache__", "layout_migration_2026-10-05", "logs"}


def legacy(tree: str) -> str:
    return f"{LEGACY}/{tree}"


def rewrite(text: str) -> tuple[str, int]:
    text, old = OLD_RX.subn(lambda m: legacy(ALL_TREES[m.group(1)]), text)
    text, new = TREE_RX.subn(lambda m: legacy(m.group(1)), text)
    return text, old + new


def text_files() -> list[Path]:
    files = []
    for name in REWRITE_DIRS:
        base = ROOT / name
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or SKIP_DIRS & set(path.relative_to(ROOT).parts):
                continue
            # data_repairs.json.bak-<stamp> holds a manifest too.
            if path.suffix in TEXT_SUFFIXES or ".json.bak" in path.name:
                files.append(path)
    return sorted(files)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    running = subprocess.run(["squeue", "--me", "-h"], capture_output=True, text=True).stdout.strip()
    if running and args.apply:
        raise SystemExit(f"Jobs are running; they read these paths:\n{running}")

    moves = []
    for old, tree in TREES.items():
        source = next((ROOT / p for p in (old, tree) if (ROOT / p).is_dir()), None)
        if source is None:
            raise SystemExit(f"neither {old}/ nor {tree}/ exists")
        moves.append((source, ROOT / legacy(tree)))
    moves.append((ROOT / BATCH_RUNS, ROOT / LEGACY / BATCH_RUNS))
    for _, target in moves:
        if target.exists():
            raise SystemExit(f"{target.relative_to(ROOT)}/ already exists")
    manifest = json.loads((ROOT / BATCH_RUNS / "data_repairs.json").read_text(encoding="utf-8"))
    overrides = manifest.get("prompt_language_overrides", [])

    for source, target in moves:
        print(f"move    {source.relative_to(ROOT)}/ -> {target.relative_to(ROOT)}/")
        if args.apply:
            target.parent.mkdir(parents=True, exist_ok=True)
            source.rename(target)
    if args.apply:
        for stage in ("Responses", "Judgments", "Evaluations"):
            stage_dir = ROOT / stage
            if stage_dir.is_dir() and not any(stage_dir.iterdir()):
                stage_dir.rmdir()
        (ROOT / BATCH_RUNS).mkdir()
        fresh = {
            "deferred_response_keys": {},
            "judgment_targets": {},
            "output_allowances": {},
            "prompt_language_overrides": overrides,
            "response_targets": {},
            "updated_at": manifest.get("updated_at"),
        }
        (ROOT / BATCH_RUNS / "data_repairs.json").write_text(
            json.dumps(fresh, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"keep    {len(overrides)} prompt_language_overrides in a fresh {BATCH_RUNS}/data_repairs.json")

    total = 0
    files = text_files() if args.apply else sorted(
        {p for p in text_files()}
        | {p for d in ("analysis", "classification_taxonomy_experiments", BATCH_RUNS, "Evaluations")
           if (ROOT / d).is_dir() for p in (ROOT / d).rglob("*") if p.is_file()
           and (p.suffix in TEXT_SUFFIXES or ".json.bak" in p.name)
           and not SKIP_DIRS & set(p.relative_to(ROOT).parts)}
    )
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        new_text, count = rewrite(text)
        if count:
            total += count
            print(f"rewrite {path.relative_to(ROOT)}: {count}")
            if args.apply:
                path.write_text(new_text, encoding="utf-8")
    print(f"{'applied' if args.apply else 'dry run'}: {len(moves)} moves, {total} path rewrites")


if __name__ == "__main__":
    main()
