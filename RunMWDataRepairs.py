#!/usr/bin/env python3
"""Run only the reviewed response/judgment repair keys; no overwrite or loop retries."""
import argparse
from pathlib import Path
import sys

from MWDataRepairs import WORKSPACE, repair_manifest, spec_for_output
from MWModelAliases import DEFAULT_RESPONSE_MODELS, DEFAULT_JUDGE_MODELS
import RunMWBatch as batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', choices=['generate', 'judge', 'both'], default='both')
    parser.add_argument('--languages', default='all')
    parser.add_argument('--prompt-set', default='all',
                        help="Comma-separated prompt sets (MW, NonMW), or 'all'. The two "
                             'corpora write separate trees, so splitting on this lets one '
                             'host repair NonMW while another repairs MW.')
    parser.add_argument('--python-bin', default=sys.executable)
    parser.add_argument('--batch-dir', default='MW_Batch_Runs/data-repair')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--status', action='store_true')
    args = parser.parse_args()
    languages = None if args.languages == 'all' else set(args.languages.split(','))
    prompt_sets = None if args.prompt_set == 'all' else set(args.prompt_set.split(','))
    manifest = repair_manifest()
    if not manifest:
        parser.error('No applied MW_Batch_Runs/data_repairs.json manifest.')
    specs = []
    for section in ['response_targets', 'judgment_targets']:
        for path in sorted(manifest.get(section, {})):
            spec = spec_for_output(path, args.python_bin)
            if spec.model not in DEFAULT_RESPONSE_MODELS:
                continue
            if spec.task == 'judge' and spec.effective_judge not in DEFAULT_JUDGE_MODELS:
                continue
            if args.task != 'both' and spec.task != args.task:
                continue
            if languages is not None and spec.language not in languages:
                continue
            if prompt_sets is not None and spec.prompt_set not in prompt_sets:
                continue
            specs.append(spec)
    if not specs:
        parser.error('No repair runs match these arguments.')
    directory = WORKSPACE / args.batch_dir
    if args.dry_run:
        batch.print_dry_run(specs)
        return
    if args.status:
        batch.print_status(specs, directory)
        return
    batch.run_batch(specs, directory, max_restarts=0)
    progress = batch.load_progress(directory)
    unresolved = [s.run_id for s in specs if not batch.is_complete(s, progress.get(s.run_id, {}))]
    if unresolved:
        print(f'{len(unresolved)} repair runs remain incomplete; inspect --status and logs.')
        raise SystemExit(2)


if __name__ == '__main__':
    main()
