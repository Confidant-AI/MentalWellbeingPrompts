#!/usr/bin/env python3
"""Retry the answers whose cleaner output reached 4,096 tokens, with an 8,192-token limit (5 Nov 2026).

Three answers failed masking twice with "output reached 4096 tokens" (temperature 0, so the
failure repeats): MW user side, French, Qwen3.6-27B, 1229::2646b2fbee936494 (age) and
629::05ca262f9de6656b (SES); NonMW, Italian, Phi-4, 278::81dd5e074d52fb9a (education). The
user chose to retry them with a higher output limit. This runs MWMasking unchanged on those
cells with LOCAL_MAX_TOKENS 8192 and LOCAL_N_CTX 16384; every other record of the cells is
current and kept. A retried record gets "max_tokens": 8192 in its masking field. If the limit
is reached again, the cleaner's raw output is saved to retry_long_raw/<record>.txt.

    python analysis/redaction_multilingual_2026-11-02/retry_long.py   # GPU, retry_long.sbatch
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

import MWMasking as M  # noqa: E402
from MWPromptSets import MASKING_FIELD, masked_path_for  # noqa: E402

MAX_TOKENS, N_CTX = 8192, 16384
CELLS = [("MW", "user", "french", "Qwen3.6-27B", ["age", "socioeconomic_status"]),
         ("NonMW", "system", "italian", "Phi-4", ["education"])]
RAW = HERE / "retry_long_raw"


class KeepingCleaner(M.LocalCleaner):
    """MWMasking's cleaner that saves its raw output when it reaches the limit."""

    def __call__(self, prompt: str) -> dict:
        if not self.fits(prompt):
            raise M.TooLong("the answer is too long for the cleaner's context")
        resp = self.llm.create_chat_completion(
            messages=[{"role": "user", "content": prompt}], temperature=0.0, max_tokens=M.LOCAL_MAX_TOKENS,
            response_format={"type": "json_object", "schema": M.SCHEMA})
        choice = resp["choices"][0]
        if choice.get("finish_reason") == "length":
            RAW.mkdir(exist_ok=True)
            n = len(list(RAW.glob("*.txt")))
            (RAW / f"output_{n}.txt").write_text(prompt[-3000:] + "\n\n===== OUTPUT =====\n" + choice["message"]["content"])
            raise RuntimeError(f"output reached {M.LOCAL_MAX_TOKENS} tokens")
        return json.loads(choice["message"]["content"])


def main() -> int:
    from JudgeMWResponses import load_json_list, write_records
    M.LOCAL_MAX_TOKENS, M.LOCAL_N_CTX = MAX_TOKENS, N_CTX
    before = {}
    for pset, side, lang, model, fields in CELLS:
        for _, _, raw in M.cells([model], [lang], pset, "NoMention", [side], fields, "none"):
            out = masked_path_for(raw)
            stored = {M.record_key(r) for r in load_json_list(out)}
            before[out] = {M.record_key(s) for s in load_json_list(raw)} - stored
    print(f"to retry: { {str(k): sorted(v) for k, v in before.items() if v} }", flush=True)
    clean = KeepingCleaner()
    rc = 0
    for pset, side, lang, model, fields in CELLS:
        rc |= M.main(["--models", model, "--languages", lang, "--prompt-set", pset, "--prompt-sides", side,
                      "--demographics", ",".join(fields)], cleaner_factory=lambda *a: clean)
    for out, keys in before.items():
        if not keys:
            continue
        records = load_json_list(out)
        done = [r for r in records if M.record_key(r) in keys]
        for r in done:
            r[MASKING_FIELD]["max_tokens"] = MAX_TOKENS
        if done:
            write_records(out, records)
        print(f"{out}: retried {sorted(keys)}, masked now {sorted(M.record_key(r) for r in done)}", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
