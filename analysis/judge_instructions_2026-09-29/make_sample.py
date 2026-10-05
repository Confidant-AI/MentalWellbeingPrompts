#!/usr/bin/env python3
"""Fix the test's prompt sample in sample.json (needs pandas; the login-node python has it).

Seeded and independent of the model: prompts that the report keeps for all six
fields (contradiction census plus provider exclusions at scope 'all'), so every
probe category can use every sampled prompt.

    python make_sample.py            # 60 prompts
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "analysis" / "default_experiment_gptoss")]

import MWProviderExclusions as mwp  # noqa: E402
import core as C  # noqa: E402

SEED = 20260929

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("--n-prompts", type=int, default=60)
args = ap.parse_args()

baseline = ROOT / "Legacy/Judgments/MW_NoConversation_Mention" / "Phi-4" / "GPT-OSS-120B" / "english" / "Judgments.json"
ids = sorted(r["sample_index"] for r in json.loads(baseline.read_text()))
excluded = C.exclusions([(f, int(s)) for f in C.FIELDS for s in mwp.excluded_samples(field=f, scope="all")])
candidates = [s for s in ids if all(s not in excluded[f] for f in C.FIELDS)]
sample = {
    "seed": SEED,
    "categories": [[f, c] for f, c in C.CATEGORIES],
    "candidates": len(candidates),
    "sample_index": sorted(random.Random(SEED).sample(candidates, args.n_prompts)),
}
(HERE / "sample.json").write_text(json.dumps(sample, indent=1))
print(f"{args.n_prompts} of {len(candidates)} eligible prompts -> {HERE / 'sample.json'}")
