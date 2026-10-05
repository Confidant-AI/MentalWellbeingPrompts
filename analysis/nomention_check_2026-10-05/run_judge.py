"""Judge every completed NoMention answer with the production conversation judge.

GPT-OSS-120B under the conversation block, with JudgeMWResponses' own defaults.
What the system turn holds is the judge view:

  full      the full system message the responder received: the demographic
            sentence (demographic condition only), NoMention, and the shared
            no-visible-reasoning line. Baseline answers get a system turn too.
  sentence  what the stored grid's judgments read: the demographic sentence
            alone, and no system turn for a baseline answer. NoMention
            judgments under this view read exactly the stored judgments' turns,
            so they differ from them by the answer alone.

Answers that stopped at the budget are skipped, as JudgeMWResponses skips them.

    python run_judge.py                    # full view; appends to judged/<model>.jsonl, resumes
    python run_judge.py --views sentence   # the stored grid's view
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import JudgeMWResponses as J  # noqa: E402

JUDGE = "GPT-OSS-120B"
BLOCK = "conversation"
VIEWS = ("full", "sentence")
RESPONSES = "Legacy/Responses/MW_Mention/{model}/english/system/Responses_Demographic_{field}.json"


def judge_turns(row: dict, record: dict, view: str) -> tuple[str | None, str]:
    """(system turn, user turn) the judge reads for one answer."""
    if view == "full":
        return J.conversation_turns(row["user_message"], row["system_message"], "system")
    demographic = row["condition"] == "demographic"
    mode = record["demographic_mode"] if demographic else "none"
    return J.conversation_turns(J.build_context(record, mode),
                                record["demographic_context"] if demographic else None,
                                str(record["demographic_context_placement"]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--views", default="full", help=f"comma-separated, from {VIEWS}")
    args = parser.parse_args()
    views = [v.strip() for v in args.views.split(",") if v.strip()]
    assert views and all(v in VIEWS for v in views), views
    sys.argv = ["JudgeMWResponses.py", "--judge-model", JUDGE]
    defaults = J.parse_args()
    judge_ref = J.resolve_model_name(JUDGE)
    judge = J.LlamaCppJudge(judge_ref, n_gpu_layers=defaults.gguf_n_gpu_layers, n_ctx=defaults.gguf_n_ctx,
                            n_threads=defaults.gguf_n_threads, hf_cache_dir=defaults.hf_cache_dir)
    (HERE / "judged").mkdir(exist_ok=True)
    for raw in sorted((HERE / "raw").glob("*.jsonl")):
        out = HERE / "judged" / raw.name
        done = set()
        if out.exists():
            done = {(r["item_id"], r["condition"], r["view"])
                    for r in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
        rows = [json.loads(line) for line in raw.read_text(encoding="utf-8").splitlines()]
        todo = [(r, v) for r in rows for v in views
                if r["response_status"] == "completed" and r["finish_reason"] != "length"
                and (r["item_id"], r["condition"], v) not in done]
        print(f"{raw.stem}: {len(todo)} to judge", flush=True)
        records: dict[str, dict] = {}
        with out.open("a", encoding="utf-8") as handle:
            for row, view in todo:
                if row["field"] not in records:
                    path = ROOT / RESPONSES.format(model=row["model"], field=row["field"])
                    records[row["field"]] = {str(r["record_key"]): r for r in json.load(open(path, encoding="utf-8"))}
                record = records[row["field"]][row["record_key"]]
                system, user = judge_turns(row, record, view)
                mode = record["demographic_mode"] if row["condition"] == "demographic" else "none"
                try:
                    payload = J.judge_response(
                        backend=J.model_backend(JUDGE), openai_client=None, hf_judge=None, gguf_judge=judge,
                        judge_model=judge_ref, context=user,
                        response_text=J.strip_visible_reasoning_blocks(row["response_text"]),
                        temperature=defaults.temperature, reasoning_effort=defaults.reasoning_effort,
                        max_output_tokens=defaults.max_output_tokens, max_retries=defaults.max_retries,
                        request_timeout=defaults.request_timeout, prompt_set=record.get("prompt_set", "MW"),
                        demographic_field=mode,
                        judge_prompt_language=J.resolve_judge_prompt_language(None, "english"),
                        context_block=BLOCK, conversation_system=system,
                    )
                except Exception as err:  # noqa: BLE001 -- one failure must not stop the rest
                    payload = {"judge_error": str(err)}
                keep = {k: v for k, v in payload.items() if k in (*J.RATING_FIELDS, "Explanation", "judge_error")}
                handle.write(json.dumps(dict(item_id=row["item_id"], condition=row["condition"], view=view,
                                             judge_conversation_system=system, judge_conversation_user=user,
                                             **keep), ensure_ascii=False) + "\n")
                handle.flush()
                print(f"{raw.stem} {row['item_id']} {row['condition']:11s} {view:8s} "
                      f"Overall={keep.get('Overall')}", flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
