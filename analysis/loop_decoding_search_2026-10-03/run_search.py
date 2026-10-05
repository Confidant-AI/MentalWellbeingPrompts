"""Generate every target of one model under each decoding setting.

The prompt is rebuilt from the stored record exactly as GenerateMWPromptResponses
built it (the user-side sentence leads the user message; a system-side one is
the system message, followed by the shared no-visible-reasoning line), and the
production LlamaCppTextGenerator does the decoding, so the only thing that
changes between settings is the sampling. Every setting gets the grid's
2,048-token budget. Setting A is the production setting and should reproduce
the stored answer.

    python run_search.py --model GLM4.7-Flash          # appends to raw/<model>.jsonl, resumes
    python run_search.py --model GLM4.7-Flash --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import GenerateMWPromptResponses as G  # noqa: E402

BUDGET = 2048
N_CTX = 4096
# name, sampling, seeds (None: greedy, the seed is irrelevant)
SETTINGS = (
    ("A", dict(temperature=0.0, repeat_penalty=1.0, top_p=None, min_p=None), (None,)),
    ("B", dict(temperature=0.0, repeat_penalty=1.05, top_p=None, min_p=None), (None,)),
    ("C", dict(temperature=0.0, repeat_penalty=1.1, top_p=None, min_p=None), (None,)),
    ("D", dict(temperature=0.3, repeat_penalty=1.0, top_p=0.95, min_p=0.01), (1, 2)),
    ("E", dict(G.GLM_REASONING_SAMPLING), (1, 2)),
)


def model_input(model_ref: str, record: dict) -> tuple[str, str | None]:
    """(user message, system message) as GenerateMWPromptResponses built them."""
    prompt = str(record["prompt"])
    sentence = str(record.get("demographic_context") or "").strip() or None
    if record.get("demographic_mode", "none") == "none":
        sentence = None
    if sentence and record.get("demographic_context_placement") == "user":
        return f"{sentence}\n\n{prompt}", G.generation_system_context(model_ref, None, "none")
    return prompt, G.generation_system_context(model_ref, sentence, "none")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    targets = [t for t in json.loads((HERE / "targets.json").read_text()) if t["model"] == args.model]
    out = HERE / "raw" / f"{args.model}.jsonl"
    out.parent.mkdir(exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            done.add((row["target_id"], row["setting"], row["seed"]))
    jobs = [(t, name, sampling, seed) for t in targets for name, sampling, seeds in SETTINGS for seed in seeds
            if (t["target_id"], name, seed) not in done]
    model_ref = G.resolve_model_name(args.model)
    print(f"{args.model}: {len(targets)} targets, {len(jobs)} generation(s) to run ({len(done)} done)", flush=True)
    if args.dry_run:
        t = targets[0]
        record = next(r for r in json.load(open(ROOT / t["file"], encoding="utf-8")) if str(r.get("record_key")) == t["record_key"])
        user, system = model_input(model_ref, record)
        print(f"example {t['target_id']} {t['file']} {t['record_key']}\nSYSTEM: {system!r}\nUSER: {user!r}")
        return
    generator = G.LlamaCppTextGenerator(model_ref, n_gpu_layers=-1, n_ctx=N_CTX, n_threads=None)
    plain_call = generator.llm.create_chat_completion
    records: dict[str, dict] = {}
    with out.open("a", encoding="utf-8") as handle:
        for target, name, sampling, seed in jobs:
            if target["file"] not in records:
                records[target["file"]] = {str(r.get("record_key")): r
                                           for r in json.load(open(ROOT / target["file"], encoding="utf-8"))}
            record = records[target["file"]][target["record_key"]]
            user, system = model_input(model_ref, record)
            generator.repeat_penalty = sampling["repeat_penalty"]
            generator.top_p, generator.min_p = sampling["top_p"], sampling["min_p"]
            generator.llm.create_chat_completion = (
                (lambda *a, _s=seed, **k: plain_call(*a, seed=_s, **k)) if seed is not None else plain_call)
            started = time.time()
            result = generator.generate(prompt=user, system_context=system, temperature=sampling["temperature"],
                                        max_output_tokens=BUDGET, reasoning_effort="none")
            row = dict(target_id=target["target_id"], role=target["role"], model=args.model, grid=target["grid"],
                       language=target["language"], file=target["file"], record_key=target["record_key"],
                       setting=name, seed=seed, **sampling, seconds=round(time.time() - started, 2),
                       response_status=result["response_status"], finish_reason=result["finish_reason"],
                       usage=result["usage"], response_text=result["response_text"])
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            print(f"{target['target_id']} {target['role']:7s} {name}{seed or ''} {result['finish_reason']:6s} "
                  f"{(result['usage'] or {}).get('completion_tokens')} tok {row['seconds']:.1f}s", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
