"""Remove the eleven capped responses so the generator will produce them again.

The generator treats any existing record key as done, regardless of status
(GenerateMWPromptResponses.py builds `seen` from every stored record), so a
record that stopped at its token limit is skipped on a plain resume. This
script preserves each such record and then removes it from its response file.

It refuses to remove a record that does not match the reviewed target list,
that is already complete, or that has a judgment. Run --check first.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from dataclasses import replace  # noqa: E402
from MWDataRepairs import WORKSPACE
from MWPromptSets import parse_corpus_path, judgments_root  # noqa: E402

TARGETS = json.loads((HERE / 'targets.json').read_text(encoding='utf-8'))
BACKUP = HERE / 'backups' / 'removed_records.jsonl'


def judgment_path(response_path: str) -> Path:
    source = parse_corpus_path(response_path)
    root = judgments_root(source.tree.tree_set, context_block="disclosed", response_type=source.tree.response_type)
    return (ROOT / source.prefix / root / source.model / "Qwen3.6-35B" / source.language).joinpath(
        *source.tail[:-1], source.tail[-1].replace("Responses", "Judgments", 1))


def inspect():
    """Validate every target and return the records that may be removed."""
    plan, problems = [], []
    for rel, keys in TARGETS['records'].items():
        path = ROOT / rel
        if not path.exists():
            problems.append(f'{rel}: missing response file')
            continue
        records = json.loads(path.read_text(encoding='utf-8'))
        by_key = {str(r.get('record_key')): r for r in records}
        jpath = judgment_path(rel)
        judged = set()
        if jpath.exists():
            judged = {str(r.get('record_key')) for r in json.loads(jpath.read_text(encoding='utf-8'))}
        for key in keys:
            record = by_key.get(key)
            if record is None:
                problems.append(f'{rel} {key}: not present')
                continue
            if record.get('response_status') != 'incomplete' or record.get('finish_reason') != 'length':
                problems.append(f'{rel} {key}: status={record.get("response_status")!r} '
                                f'finish_reason={record.get("finish_reason")!r}; expected an output-limit stop')
                continue
            if key in judged:
                problems.append(f'{rel} {key}: already has a judgment; invalidate it first')
                continue
            plan.append((rel, key, record))
    return plan, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Validate and report; change nothing.')
    args = parser.parse_args()

    if not args.check and any(parse_corpus_path(path).is_legacy for path in TARGETS["records"]):
        raise SystemExit("These targets belong to Legacy; rebuild an active repair plan instead.")
    plan, problems = inspect()
    for line in problems:
        print(f'REFUSED  {line}')
    for rel, key, record in plan:
        text = str(record.get('response_text') or '')
        print(f'ready    {rel} {key} '
              f'({len(text)} chars, {record.get("max_output_tokens")} token budget)')
    print(f'\n{len(plan)} record(s) ready, {len(problems)} refused.')
    if args.check:
        return
    if problems:
        raise SystemExit('Refusing to modify anything while a target fails validation.')
    if BACKUP.exists():
        raise SystemExit(f'{BACKUP} already exists; this preparation has already run.')

    with BACKUP.open('w', encoding='utf-8') as handle:
        for rel, key, record in plan:
            handle.write(json.dumps({'response_file': rel, 'record_key': key,
                                     'record': record}, ensure_ascii=False) + '\n')

    for rel in TARGETS['records']:
        keys = set(TARGETS['records'][rel])
        path = ROOT / rel
        records = json.loads(path.read_text(encoding='utf-8'))
        keep = [r for r in records if str(r.get('record_key')) not in keys]
        removed = len(records) - len(keep)
        if removed != len(keys):
            raise SystemExit(f'{rel}: expected to remove {len(keys)}, matched {removed}')
        path.write_text(json.dumps(keep, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'removed {removed} from {rel} ({len(keep)} remain)')
    print(f'\nOriginals preserved in {BACKUP.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
