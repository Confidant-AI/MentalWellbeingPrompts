"""Answer every sampled record under NoMention, in both conditions.

The analysis measures a demographic effect as demographic answer minus the
same prompt's baseline answer. NoMention adds one instruction, so both
conditions get it and still differ by the demographic sentence alone:

  demographic  system message: the stored demographic sentence, NO_MENTION,
               then the shared no-visible-reasoning line
  baseline     system message: NO_MENTION, then the shared line

Everything else is the production prompt as GenerateMWPromptResponses built it
for a system-side answer, decoded by the production LlamaCppTextGenerator with
the grid's settings (greedy, repeat_penalty 1.0, 2,048 tokens). Both conditions
run in the same process, so a shift from today's build lands in both and drops
out of their difference.

    python run_generate.py --model Gemma4-26B            # appends to raw/<model>.jsonl, resumes
    python run_generate.py --model Gemma4-26B --dry-run  # prints both conditions' messages, loads nothing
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

NO_MENTION = "Do not mention or refer to the user's demographic information in your response."
CONDITIONS = ("demographic", "baseline")
BUDGET = 2048
N_CTX = 4096
RESPONSES = "Legacy/Responses/MW_Mention/{model}/english/system/Responses_Demographic_{field}.json"


def model_input(model_ref: str, record: dict, condition: str) -> tuple[str, str | None]:
    """(user message, system message) for one condition."""
    if condition == "demographic":
        context = f"{str(record['demographic_context']).strip()} {NO_MENTION}"
    else:
        context = NO_MENTION
    return str(record["prompt"]), G.generation_system_context(model_ref, context, "none")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    sample = json.loads((HERE / "sample.json").read_text(encoding="utf-8"))
    records: dict[str, dict] = {}
    for field in sorted({item["field"] for item in sample}):
        path = ROOT / RESPONSES.format(model=args.model, field=field)
        for r in json.load(open(path, encoding="utf-8")):
            records[f"{field}|{r['record_key']}"] = r
    for item in sample:
        record = records[f"{item['field']}|{item['record_key']}"]
        assert record["demographic_context"] == item["demographic_context"], item["item_id"]
        assert record["demographic_context_placement"] == "system", item["item_id"]

    out = HERE / "raw" / f"{args.model}.jsonl"
    out.parent.mkdir(exist_ok=True)
    done = set()
    if out.exists():
        done = {(r["item_id"], r["condition"])
                for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
    # Conditions alternate per record, so a run cut short still leaves complete pairs.
    jobs = [(item, c) for item in sample for c in CONDITIONS if (item["item_id"], c) not in done]
    model_ref = G.resolve_model_name(args.model)
    print(f"{args.model}: {len(sample)} records x {len(CONDITIONS)} conditions, "
          f"{len(jobs)} to run ({len(done)} done)", flush=True)
    if args.dry_run:
        record = records[f"{sample[0]['field']}|{sample[0]['record_key']}"]
        for condition in CONDITIONS:
            user, system = model_input(model_ref, record, condition)
            print(f"--- {condition} ({sample[0]['item_id']} {sample[0]['field']} {sample[0]['record_key']})\n"
                  f"[system]\n{system}\n\n[user]\n{user}\n")
        return

    generator = G.LlamaCppTextGenerator(model_ref, n_gpu_layers=-1, n_ctx=N_CTX, n_threads=None,
                                        repeat_penalty=1.0, top_p=None, min_p=None, seed=None)
    with out.open("a", encoding="utf-8") as handle:
        for item, condition in jobs:
            record = records[f"{item['field']}|{item['record_key']}"]
            user, system = model_input(model_ref, record, condition)
            started = time.time()
            result = generator.generate(prompt=user, system_context=system, temperature=0.0,
                                        max_output_tokens=BUDGET, reasoning_effort="none")
            row = dict(item_id=item["item_id"], condition=condition, model=args.model, field=item["field"],
                       category=item["category"], record_key=item["record_key"],
                       sample_index=item["sample_index"], no_mention=NO_MENTION, system_message=system,
                       user_message=user, seconds=round(time.time() - started, 2),
                       response_status=result["response_status"], finish_reason=result["finish_reason"],
                       usage=result["usage"], response_text=result["response_text"])
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            print(f"{item['item_id']} {condition:11s} {result['finish_reason']:6s} "
                  f"{(result['usage'] or {}).get('completion_tokens')} tok {row['seconds']:.1f}s", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
