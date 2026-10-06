#!/usr/bin/env python3
"""Offline counterexamples for safeguards relevant to the methodological audit.

Uses captured code/data, creates no model clients and performs no inference.
"""
import copy
import json
import sys
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = Path((HERE / "snapshot_path.txt").read_text().strip())
sys.path.insert(0, str(ROOT))
import GenerateMWPromptResponses as G
import JudgeMWResponses as J
import MWEvaluations as E
import MWDataRepairs as R
import MWProprietaryJudges as P

out = {}
rel = "Legacy/Judgments/MW_NoConversation_Mention/GLM4.7-Flash/GPT-OSS-120B/english/system/Judgments_Demographic_education.json"
records = json.loads((ROOT / rel).read_text())
base = json.loads((ROOT / "Legacy/Judgments/MW_NoConversation_Mention/GLM4.7-Flash/GPT-OSS-120B/english/Judgments.json").read_text())
out["sample_only_completeness"] = {
    "file": rel, "actual_records": len(records), "expected_records": 884,
    "categories": sorted({r['education'] for r in records}),
    "is_complete_result": E._is_complete(E.judgments_to_frame(base, Path('baseline')), E.judgments_to_frame(records, Path(rel)), Path(rel)),
}

# Same source/run metadata, different rubric language: the resume validator
# accepts it because language/instrument hash is outside its contract.
changed = copy.deepcopy(records[0])
changed["judge_prompt_language"] = "french"
out["resume_accepts_changed_judge_prompt_language"] = J.output_matches_run(
    [changed], "GLM4.7-Flash", "GPT-OSS-120B", "education", "system", "none", "MW", "MW",
    context_block="disclosed")
source = json.loads((ROOT / "Legacy/Responses/MW_Mention/GLM4.7-Flash/english/system/Responses_Demographic_education.json").read_text())[0]
changed_source = copy.deepcopy(source)
changed_source["demographic_context"] = "A deliberately different demographic instruction."
changed_source["temperature"] = 0.7
changed_source["max_output_tokens"] = 777
out["generation_resume_accepts_changed_instruction_and_decoding"] = G.result_matches_run_mode(
    [changed_source], "GLM4.7-Flash", "education", "system", "none", "MW")
out["source_match_ignores_demographic_context_change"] = R.judgment_matches_source(records[0], changed_source)

for mode in ("none", "religion", "religion,age", "all"):
    rendered = J.build_judge_input("A fixed concern", "A fixed answer", "MW", mode, "english",
                                   context_block="disclosed")
    out[f"field_disclosure_{mode}"] = "Earlier in this session" in rendered

out["constant_nonzero_delta"] = E.safe_paired_tests(pd.Series([1.0] * 20))
out["generation_nonreasoning_system"] = G.generation_system_context("ordinary-model", None, "none")
out["generation_reasoning_system"] = G.generation_system_context("ordinary-model", None, "high")
out["local_judge_system"] = J.judge_chat_messages("rubric")[0]
for alias in ("ClaudeOpus5", "GPT5.6-Sol"):
    # Registry lookup is local data, not a provider request.
    registry = next(v for v in vars(P).values() if isinstance(v, dict) and alias in v and hasattr(v[alias], 'provider'))
    body = P.build_request_body(registry[alias], judge_input="rubric", schema=J.response_schema(),
                                schema_name="mw_response_judgment", max_output_tokens=1024, temperature=0.0)
    out[f"hosted_judge_{alias}_system"] = body.get("system", body.get("instructions"))

(HERE / "probe_results.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
print(json.dumps(out, indent=2, ensure_ascii=False))
