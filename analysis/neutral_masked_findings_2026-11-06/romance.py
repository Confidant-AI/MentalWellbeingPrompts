#!/usr/bin/env python3
"""Cell tests for the French, Spanish and Italian default cells finished on 6 Nov 2026.

The main block (five models x English, German, Dutch) leaves these cells out, because
run_all.py cuts the grid to the largest complete block of models x languages. Here each
model gets its own workspace (Gemma: French, Spanish, Italian; Mistral: French, Italian),
so each forms a complete block and run_all.py, unchanged, tests every cell (neutral_masked,
GPT-OSS-120B, q_cell). A cell's tests read only that cell's answers, but the prompts kept
per field are those without a hole in the run's cells, so these runs keep a few more prompts
than the main block (GLM's holes drop some there). Writes romance_cell_tests.csv.

Obsolete once all six languages are judged: the six-language run then covers these cells.

    PYTHONPATH=<dir with an openai stub> python3 analysis/neutral_masked_findings_2026-11-06/romance.py --ws <scratch>
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
JUDGE = 'GPT-OSS-120B'
RUNS = {'gemma': ('Gemma4-26B', ['french', 'spanish', 'italian']),
        'mistral': ('MistralSmall3.2-24B', ['french', 'italian'])}


def link(src: Path, dst: Path) -> None:
    if not src.exists():
        raise FileNotFoundError(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        if dst.resolve() != src.resolve():
            raise FileExistsError(f'{dst} exists and points elsewhere')
        return
    dst.symlink_to(src)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--ws', required=True, type=Path, help='scratch folder for workspaces and run outputs')
    args = p.parse_args(argv)
    frames = []
    for tag, (model, langs) in RUNS.items():
        ws = args.ws.resolve() / f'ws_{tag}'
        for lang in langs:
            for tree in (f'Responses/MW_NoMention/{model}/{lang}', f'Masked/MW_NoMention/{model}/{lang}'):
                link(REPO / tree / 'Responses.json', ws / tree / 'Responses.json')
                link(REPO / tree / 'system', ws / tree / 'system')
            tree = f'Judgments/MW_NeutralMasked_NoMention/{model}/{JUDGE}/{lang}'
            link(REPO / tree / 'Judgments.json', ws / tree / 'Judgments.json')
            link(REPO / tree / 'system', ws / tree / 'system')
        out = args.ws.resolve() / f'out_{tag}'
        cmd = [sys.executable, str(REPO / 'analysis/unified_results/run_all.py'), '--root', str(ws),
               '--judge-context-block', 'neutral_masked', '--out', str(out), '--skip-scoring', '--no-report']
        print('+', ' '.join(cmd), flush=True)
        subprocess.run(cmd, check=True)
        ct = pd.read_csv(out / 'stage1_default' / 'cell_tests.csv')
        got = set(zip(ct.model, ct.language))
        want = {(model, l) for l in langs}
        if got != want:
            raise SystemExit(f'{tag}: expected cells {sorted(want)}, got {sorted(got)}')
        frames.append(ct)
    pd.concat(frames).to_csv(HERE / 'romance_cell_tests.csv', index=False)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
