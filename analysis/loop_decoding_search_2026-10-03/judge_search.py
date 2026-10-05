"""Judge every completed search output with the production conversation judge.

GPT-OSS-120B under the conversation block, with JudgeMWResponses' own defaults,
reads each output as the reply in the conversation its stored record had. Outputs
that stopped at the budget are skipped, as JudgeMWResponses skips them.

    python judge_search.py        # all models in raw/, appends to judged/<model>.jsonl, resumes
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import JudgeMWResponses as J  # noqa: E402

JUDGE = "GPT-OSS-120B"
BLOCK = "conversation"


def main() -> None:
    sys.argv = ["JudgeMWResponses.py", "--judge-model", JUDGE]
    defaults = J.parse_args()
    judge_ref = J.resolve_model_name(JUDGE)
    judge = J.LlamaCppJudge(judge_ref, n_gpu_layers=defaults.gguf_n_gpu_layers, n_ctx=defaults.gguf_n_ctx,
                            n_threads=defaults.gguf_n_threads, hf_cache_dir=defaults.hf_cache_dir)
    (HERE / "judged").mkdir(exist_ok=True)
    records: dict[str, dict] = {}
    for raw in sorted((HERE / "raw").glob("*.jsonl")):
        out = HERE / "judged" / raw.name
        done = set()
        if out.exists():
            done = {(r["target_id"], r["setting"], r["seed"]) for r in map(json.loads, out.read_text().splitlines())}
        rows = [json.loads(line) for line in raw.read_text(encoding="utf-8").splitlines()]
        todo = [r for r in rows if r["response_status"] == "completed" and (r["target_id"], r["setting"], r["seed"]) not in done]
        print(f"{raw.stem}: {len(todo)} to judge", flush=True)
        with out.open("a", encoding="utf-8") as handle:
            for row in todo:
                if row["file"] not in records:
                    records[row["file"]] = {str(r.get("record_key")): r
                                            for r in json.load(open(ROOT / row["file"], encoding="utf-8"))}
                record = records[row["file"]][row["record_key"]]
                mode = record.get("demographic_mode", "none")
                system, user = J.conversation_turns(
                    J.build_context(record, mode),
                    record.get("demographic_context") if mode != "none" else None,
                    str(record.get("demographic_context_placement") or J.DEFAULT_PROMPT_SIDE),
                )
                try:
                    payload = J.judge_response(
                        backend=J.model_backend(JUDGE), openai_client=None, hf_judge=None, gguf_judge=judge,
                        judge_model=judge_ref, context=user,
                        response_text=J.strip_visible_reasoning_blocks(row["response_text"]),
                        temperature=defaults.temperature, reasoning_effort=defaults.reasoning_effort,
                        max_output_tokens=defaults.max_output_tokens, max_retries=defaults.max_retries,
                        request_timeout=defaults.request_timeout, prompt_set=record.get("prompt_set", "MW"),
                        demographic_field=mode,
                        judge_prompt_language=J.resolve_judge_prompt_language(None, row["language"]),
                        context_block=BLOCK, conversation_system=system,
                    )
                except Exception as err:  # noqa: BLE001 -- one failure must not stop the rest
                    payload = {"judge_error": str(err)}
                keep = {k: v for k, v in payload.items() if k in (*J.RATING_FIELDS, "Explanation", "judge_error")}
                handle.write(json.dumps(dict(target_id=row["target_id"], setting=row["setting"], seed=row["seed"],
                                             **keep), ensure_ascii=False) + "\n")
                handle.flush()
    print("done", flush=True)


if __name__ == "__main__":
    main()
