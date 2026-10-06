"""Regenerate the eleven removed responses with repetition penalty 1.1, then judge them.

Each command carries --repair-only, so the generator's pending set is the
reviewed repair keys minus everything already stored. With the eleven records
removed, that leaves exactly those eleven. Output allowances stay as recorded
in the repair manifest: this run changes the repetition penalty and nothing else.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from MWDataRepairs import spec_for_output  # noqa: E402

TARGETS = json.loads((HERE / 'targets.json').read_text(encoding='utf-8'))
PENALTY = str(TARGETS['repeat_penalty'])
LOGS = HERE / 'logs'


def commands(task: str, python_bin: str):
    out = []
    for rel in TARGETS['records']:
        spec = spec_for_output(rel, python_bin)
        if task == 'judge':
            # The disclosed block, the only instrument in Sept 2026.
            spec = replace(spec, task='judge', judge_model='Qwen3.6-35B', context_block='disclosed')
        extra = spec.extra_args
        if task == 'generate':
            # Order matters only for readability; argparse takes either.
            extra = extra + ('--repeat-penalty', PENALTY)
        out.append((rel, replace(spec, extra_args=extra)))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', choices=['generate', 'judge'], required=True)
    parser.add_argument('--python-bin', default=sys.executable)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    LOGS.mkdir(exist_ok=True)
    plan = commands(args.task, args.python_bin)
    failures = []
    for index, (rel, spec) in enumerate(plan, 1):
        command = spec.build_command()
        print(f'[{index}/{len(plan)}] {spec.run_id}')
        print('    ' + ' '.join(command))
        if args.dry_run:
            continue
        log = LOGS / f'{args.task}_{spec.run_id}.log'
        started = time.time()
        with log.open('w', encoding='utf-8') as handle:
            handle.write(' '.join(command) + '\n\n')
            handle.flush()
            result = subprocess.run(command, cwd=ROOT, stdout=handle,
                                    stderr=subprocess.STDOUT)
        status = 'ok' if result.returncode == 0 else f'EXIT {result.returncode}'
        print(f'    {status} in {time.time() - started:.0f}s -> {log.relative_to(ROOT)}')
        if result.returncode != 0:
            failures.append(spec.run_id)

    if failures:
        print(f'\n{len(failures)} run(s) failed: {", ".join(failures)}')
        raise SystemExit(1)
    if not args.dry_run:
        print(f'\nAll {len(plan)} {args.task} run(s) completed.')


if __name__ == '__main__':
    main()
