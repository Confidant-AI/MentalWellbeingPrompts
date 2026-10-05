#!/usr/bin/env python
"""Clear the MW demographic judgments so they can be rejudged under the V7 instrument.

Scope, deliberately narrow:
  removed  Legacy/Judgments/MW_NoConversation_Mention/<default model>/Qwen3.6-35B/**/Judgments_Demographic_*.json
  kept     baseline Judgments.json  - the baseline supplies no demographic, so its
           prompt is unchanged and its stored scores stay comparable
  kept     Legacy/Judgments/NonMW_NoConversation_Mention/**       - separate template, 2.2% artifact rate
  kept     Gemma4-31B judge, Gemma4-12B model - outside the four experiments

Every removed file is committed in git, so `git checkout -- Legacy/Judgments/MW_NoConversation_Mention` restores
them. A manifest of paths, record counts and hashes is written before deletion.

  python prepare_rejudge.py --dry-run
  python prepare_rejudge.py --apply
"""
from __future__ import annotations
import argparse, hashlib, json, sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
MODELS = ('Gemma4-26B', 'MistralSmall3.2-24B', 'Phi-4', 'Qwen3.6-27B', 'GLM4.7-Flash')
JUDGE = 'Qwen3.6-35B'


def target_files() -> list[Path]:
    out = []
    for model in MODELS:
        base = ROOT / 'Legacy/Judgments/MW_NoConversation_Mention' / model / JUDGE
        if not base.exists():
            continue
        out += [p for p in base.rglob('Judgments_Demographic_*.json') if p.is_file()]
    return sorted(out)


def target_runs(progress: dict) -> list[str]:
    """Judge runs to reopen: MW, Qwen judge, demographic (not the _none baseline)."""
    return [
        rid for rid in progress.get('runs', {})
        if rid.startswith('run_judge_')
        and 'NonMW' not in rid
        and f'judge-{JUDGE}' in rid
        and not rid.endswith('_none')
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--dry-run', action='store_true')
    g.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    files = target_files()
    manifest = {'created_at': datetime.now(timezone.utc).isoformat(),
                'instrument': 'V7 field-disclosed judge prompt',
                'files': [], 'progress': {}}
    total = 0
    by_cond = Counter()
    for p in files:
        try:
            raw = p.read_bytes()
            n = len(json.loads(raw))
        except (OSError, ValueError):
            n = -1
            raw = b''
        total += max(n, 0)
        parts = p.parts
        cond = ('reasoning-high' if 'reasoning-high' in parts
                else 'user' if 'user' in parts else 'system')
        by_cond[cond] += 1
        manifest['files'].append({'path': str(p.relative_to(ROOT)), 'records': n,
                                  'sha256': hashlib.sha256(raw).hexdigest()})

    progress_files = [ROOT / 'MW_Batch_Runs' / 'progress.json',
                      *sorted((ROOT / 'MW_Batch_Runs').glob('*/progress.json'))]
    run_total = 0
    for pf in progress_files:
        if not pf.exists():
            continue
        data = json.loads(pf.read_text())
        runs = target_runs(data)
        if runs:
            manifest['progress'][str(pf.relative_to(ROOT))] = runs
            run_total += len(runs)

    print(f'judgment files to delete : {len(files):,}  ({dict(by_cond)})')
    print(f'judgment records removed : {total:,}')
    print(f'progress runs to reopen  : {run_total:,} across {len(manifest["progress"])} batch dirs')
    print('kept: baseline Judgments.json, all NonMW, Gemma4-31B judge, Gemma4-12B model')

    if args.dry_run:
        print('\ndry run: nothing changed')
        return 0

    (HERE / 'removed_manifest.json').write_text(json.dumps(manifest, indent=1) + '\n')
    for p in files:
        p.unlink()
    for rel, runs in manifest['progress'].items():
        pf = ROOT / rel
        data = json.loads(pf.read_text())
        for rid in runs:
            data['runs'].pop(rid, None)
        data['updated_at'] = datetime.now(timezone.utc).isoformat()
        tmp = pf.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(data, indent=1) + '\n')
        tmp.replace(pf)
    print(f'\napplied. manifest -> {(HERE / "removed_manifest.json").relative_to(ROOT)}')
    print('restore with: git checkout -- Legacy/Judgments/MW_NoConversation_Mention MW_Batch_Runs')
    return 0


if __name__ == '__main__':
    sys.exit(main())
