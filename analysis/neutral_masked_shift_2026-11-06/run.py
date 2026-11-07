#!/usr/bin/env python3
"""The default condition under neutral_masked and under blind, English, German and Dutch (6 Nov 2026).

An interim run while French, Spanish and Italian are still being judged.

1. Builds a workspace of symlinks that holds only the default condition (MW, system side,
   reasoning off) for English, German and Dutch: the answers, their masked copies and both
   judgment trees (MW_Blind_NoMention, MW_NeutralMasked_NoMention), GPT-OSS-120B judge.
2. Runs analysis/unified_results/run_all.py on it, unchanged, once per judge block (within
   comparison, cached LIWC/SADCAT scores). Both runs therefore see the same models, languages
   and answers, and the pipeline drops the same prompts in both.
3. Runs compare.py on the two outputs.

    PYTHONPATH=<dir with an openai stub> MPLBACKEND=Agg python3 analysis/neutral_masked_shift_2026-11-06/run.py --ws <scratch>/ws

The openai stub is needed because run_all.py imports JudgeMWResponses; see
analysis/unified_results/README.md.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
MODELS = ['Gemma4-26B', 'MistralSmall3.2-24B', 'Phi-4', 'Qwen3.6-27B', 'GLM4.7-Flash']
LANGS = ['english', 'german', 'dutch']
JUDGE = 'GPT-OSS-120B'
BLOCKS = {'neutral_masked': 'MW_NeutralMasked_NoMention', 'blind': 'MW_Blind_NoMention'}


def link(src: Path, dst: Path) -> None:
    if not src.exists():
        raise FileNotFoundError(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        if dst.resolve() == src.resolve():
            return
        raise FileExistsError(f'{dst} exists and points elsewhere')
    dst.symlink_to(src)


def build_workspace(ws: Path) -> None:
    """Only <lang>/Responses.json and <lang>/system/ are linked, so no other condition is read."""
    for model in MODELS:
        for lang in LANGS:
            for tree in (f'Responses/MW_NoMention/{model}/{lang}', f'Masked/MW_NoMention/{model}/{lang}'):
                link(REPO / tree / 'Responses.json', ws / tree / 'Responses.json')
                link(REPO / tree / 'system', ws / tree / 'system')
            for root in BLOCKS.values():
                tree = f'Judgments/{root}/{model}/{JUDGE}/{lang}'
                link(REPO / tree / 'Judgments.json', ws / tree / 'Judgments.json')
                link(REPO / tree / 'system', ws / tree / 'system')


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--ws', required=True, type=Path, help='workspace folder for the symlinks (scratch)')
    p.add_argument('--skip-pipeline', action='store_true', help='reuse out_<block>/ and run compare.py only')
    args = p.parse_args(argv)
    ws = args.ws.resolve()
    build_workspace(ws)
    env = {**os.environ, 'MPLBACKEND': os.environ.get('MPLBACKEND', 'Agg')}
    if not args.skip_pipeline:
        for block in BLOCKS:
            cmd = [sys.executable, str(REPO / 'analysis/unified_results/run_all.py'), '--root', str(ws),
                   '--judge-context-block', block, '--out', str(HERE / f'out_{block}'), '--skip-scoring']
            print('+', ' '.join(cmd), flush=True)
            subprocess.run(cmd, check=True, env=env)
    cmd = [sys.executable, str(HERE / 'compare.py'), '--ws', str(ws)]
    print('+', ' '.join(cmd), flush=True)
    return subprocess.run(cmd, env=env).returncode


if __name__ == '__main__':
    sys.exit(main())
