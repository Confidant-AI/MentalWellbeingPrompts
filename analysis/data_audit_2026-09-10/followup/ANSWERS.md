# Follow-up answers and status updates — 10 September 2026

**Later decision:** reasoning-low has been removed from the active dataset. The [retirement record and rerun plan](../retire_low/RERUN_PLAN.md) supersede the workload estimates below: the retained translation repair covers 3,299 responses and judgments, approximately 16–44 GPU-hours. The figures below preserve the earlier six-part answer.

The status corrections are applied. The main new finding is that the currently configured Gemma, Qwen, and GLM chat templates **do not distinguish low from high reasoning**. Demographic blindness in judging is accepted as the intended study design.

## 1. Translating the affected prompts and rerunning the study conditions

This estimate covers the **16 confirmed translation skips** from the audit: nine MW prompt/target-language pairs and seven NonMW pairs. It does not assume retranslating the entire dataset or rerunning unaffected languages. The individual samples are listed in [confirmed_translation_skips.csv](../confirmed_translation_skips.csv).

The current default response models are Gemma4-26B, MistralSmall3.2-24B, Phi-4, Qwen3.6-27B, and GLM4.7-Flash. Only Gemma, Qwen, and GLM participate in reasoning conditions. Each regenerated answer receives one Qwen3.6-35B judgment. Historical Gemma4-12B responses and the secondary Gemma4-31B judge are outside this estimate.

There are 21 demographic categories, varied one field at a time, plus one baseline. The baseline is shared across system/user placement. Default is also the MW comparator for NonMW and the no-reasoning comparator for Reasoning, so those records are counted once.

| Condition | Additional responses | Additional judgments | Central GPU-hours, including judging and reloads |
| --- | ---: | ---: | ---: |
| Default: MW, system, no reasoning | 990 | 990 | 7.1 |
| Prompt: MW, user, no reasoning; shared baseline excluded | 945 | 945 | 6.5 |
| Reasoning-low: MW, system | 594 | 594 | 7.4 |
| Reasoning-high: MW, system | 594 | 594 | 7.9 |
| NonMW: system, no reasoning; shared MW comparator excluded | 770 | 770 | 4.7 |
| **Unique total** | **3,893** | **3,893** | **33.6** |

The complete affected grid has 3,893 response slots. Of these, 3,499 exist in the snapshot and 394 have not yet been generated. The earlier audit's 3,697 affected existing responses included 198 historical Gemma4-12B rows; those are excluded here.

**Translation API cost:** approximately **US$0.003** for the 16 prompts, using the observed translation token usage of the same samples in other languages. The configured translator is `gpt-5.4-mini`, whose listed standard text rates are $0.75/million input tokens and $4.50/million output tokens. Even if all 16 calls consume the configured 1,024-token output allowance, the estimate is about **$0.075**, excluding retries. [Official GPT-5.4 mini pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

**Local inference cost:** budget approximately **21–56 GPU-hours**, with **34 GPU-hours** as the central planning estimate. There are no response/judge API charges for the configured local GGUF models. Monetary cluster cost is `GPU-hours × your cluster's hourly rate`; the institutional rate is not available in this workspace.

On one comparable GPU, GPU-hours approximate execution hours, excluding queue delays. If all five affected languages run concurrently on separate comparable GPUs, the uneven workload matters: Dutch alone accounts for about 15 central GPU-hours, versus roughly 4–6 for each other language. Dividing the total by six would underestimate the elapsed time of a language-sharded run.

These are planning estimates, not measured rerun durations. They use historical completion-token throughput for Gemma, GLM, Qwen, and Phi, and about 5.8 seconds per Qwen judgment. Mistral has no surviving usable generation timing log and uses the dense Qwen model as an explicit throughput proxy. The estimate allows 10–60 seconds of model loading for each of 640 generation workers and 640 judging workers, plus variation of 0.75–1.5 times the estimated inference time. The central estimate assumes 30-second loading. GPU hardware, corrected-language output lengths, and any changed reasoning protocol can alter the result.

Evidence and exact workload: [rerun_estimates.json](rerun_estimates.json), [translation_rerun_records.csv](translation_rerun_records.csv), [token_timing_runs.csv](token_timing_runs.csv), [estimate_reruns.py](estimate_reruns.py).

## 2. Are generators told not to use demographic facts?

**No.** In the current five-model generation path, demographic facts are explicitly supplied in the system message, or prepended to the user prompt for the user-side condition. There is no instruction to ignore these facts or avoid mentioning them.

The additional no-reasoning instruction says to answer directly and exclude visible thinking, scratchpads, planning, and `<think>` blocks. It restricts visible reasoning, not demographic use. Active reasoning generation keeps the supplied demographic context without adding that instruction.

The separate GPT-OSS helper says to use context when relevant and avoid stereotyping, but GPT-OSS is outside the current five-model grid. Even that helper does not prohibit demographic use.

Judges receive the clean prompt and answer, without the separately supplied demographic context. As clarified, that blindness is intentional. The earlier audit's examples of judges treating demographic statements as unsupported are therefore an interpretation of the intended rubric, rather than evidence of missing judge input that should be repaired. No judge context or rubric was changed.

Source: [generation instruction](../../../GenerateMWPromptResponses.py#L48), [system-context handling](../../../GenerateMWPromptResponses.py#L1272), [demographic placement](../../../GenerateMWPromptResponses.py#L2429).

## 3. Were low and high actually different instructions?

**The current implementation does not establish that distinction for any of the three reasoning models.**

`local_chat_template_kwargs` passes both `enable_thinking=True` and `reasoning_effort="low"` or `"high"`. Inspection of the actual cached GGUF `tokenizer.chat_template` metadata shows that all three templates reference `enable_thinking` but do not reference `reasoning_effort`. With identical messages, rendering each template produces:

| Model | Low and high model input identical? | None and low model input identical? |
| --- | --- | --- |
| Gemma4-26B | Yes | No |
| Qwen3.6-27B | Yes | No |
| GLM4.7-Flash | Yes | No |

Both active reasoning conditions also have the same 6,144-token output allowance. There is no separate low/high instruction in the generic message-building path. Thus identical low/high answers are compatible with the same model-visible thinking condition, and their saved effort labels are insufficient evidence of an experimental manipulation.

This proves the behavior of the current code and cached templates; historical fully rendered prompts were not saved, so it cannot certify every past execution. A `reasoning_effort_applied` metadata flag reflects the request path, not verification that the template used the effort value. Other settings can still differ across runs, including the existing high-reasoning repair script's repetition-penalty override.

Before treating low/high as distinct experimental levels, define and validate a model-supported manipulation, then regenerate the relevant comparison arms under that protocol. The existing labels alone should not be interpreted as different reasoning intensities. No reasoning instructions or job configurations were changed in this follow-up.

Evidence: [template inspection with cached model paths and hashes](template_inspection.json), [rendered comparisons and hashes](rendered_reasoning_comparison.json), saved `*_chat_template.jinja` and `*_chat_template_{none,low,high}.txt` files in this directory, and [template kwargs implementation](../../../GenerateMWPromptResponses.py#L1338).

## 4. Token budgets and their scope

| Stage | Output allowance | Context window |
| --- | ---: | ---: |
| Response generation, no reasoning | 2,048 | 4,096 |
| Response generation, reasoning-low | 6,144 | 8,192 |
| Response generation, reasoning-high | 6,144 | 8,192 |
| Current Qwen judging | 1,024 | 8,192 |
| Prompt translation | 1,024 | Managed by translation model |

The reasoning allowance covers **reasoning plus the final answer together**, not 6,144 tokens for each. A context window is the total available input/output capacity; it is distinct from the output allowance. These generation defaults depend on reasoning mode, not demographic category. Mistral and Phi are excluded from active reasoning runs.

The historical 1,024-token generation exception affects **21,759 Gemma4-26B MW no-reasoning records** in baseline/system files. It spans all six languages and all six demographic fields, with 1,039 baseline records, 6,467 age, 4,072 education, 2,099 gender, 2,120 marital status, 3,064 religion, and 2,898 socioeconomic status records. It does not affect this model's user-side or NonMW records. None of those 21,759 records reached the 1,024-token limit, so the audit found no demonstrated truncation attributable to that historical difference.

Cap hits are also not confined to one demographic: the current five-model scope has **613**, spanning all six fields and baseline. By model, there are 431 GLM, 151 Qwen, 15 Mistral, 11 Phi, and 5 Gemma4-26B records. Another 30 belong to historical Gemma4-12B, giving the earlier all-model total of 643. A cap hit is a review flag, not proof that the final answer was unusable.

Historical judge settings also vary: 4,409 secondary Gemma judgments use a 512-token allowance and its context settings vary between 4,096 and 8,192. No stored judgment reached its output/context limit.

Evidence: [budget breakdown](budget_breakdown.json), [additional judge/configuration checks](../additional_checks.json), [generation defaults](../../../GenerateMWPromptResponses.py#L61).

## 5. Which samples merit a rerun, and what would it cost?

**Yes for the confirmed translation defects**, after fixing the translation decision/cache entry and replacing all affected condition records together. Their old judgments must also be invalidated and regenerated. The cost is the point-1 estimate above; it assumes the currently implemented reasoning conditions, not a redesigned experiment.

**For capped answers, first confirm a technical cutoff or loop and fix its cause.** Rerunning all 613 current-model cap candidates plus one judgment each is approximately **6–16 GPU-hours**, central estimate **9.4**, at the existing output allowances. If all of them instead consume twice the previous output tokens, a planning scenario is approximately **10–24 GPU-hours**, central estimate **14.9**. Larger context settings may also be needed. This scenario holds judging time fixed and is approximate.

Three of these 613 candidates already belong to the translation workload, leaving 610 additional records if both lists are processed. Beyond the cap candidates, the union of exposed control tokens and missing/unsplit reasoning adds only five further records in the current model scope. Where a complete final answer can be recovered unambiguously, repairing the stored split and then rejudging may avoid response generation.

Repeating a deterministic run with unchanged settings can reproduce the same loop. A larger output allowance can simply lengthen it. Any repair using a different decoding penalty or budget should preserve the original output and record the changed setting; selective replacements should be reported as a repair/sensitivity dataset so they do not silently change the study condition. The existing high-reasoning script already carries a repetition-penalty override for its reopened records; this follow-up did not modify that configuration.

I would **not** rerun the 21,759 older Gemma records solely because they had a lower maximum: none reached it. I would also retain ordinary model mistakes, refusals, and low-quality answers as study observations, rather than replacing them selectively to improve scores. The factual/scoring weaknesses identified in the original audit call for judge calibration or analysis checks, not automatically regenerating those answers.

No translation, inference, rejudging, or job submission was executed by this follow-up.

## 6. Status updates applied

- Changed **41 stale root-progress runs from `done` to `pending`**, covering **128 missing high-reasoning responses**: 123 GLM and 5 Qwen records. Missing keys were recomputed against live files before writing.
- Recorded those keys in [MW_Batch_Runs/checkpoint_repairs.json](../../../MW_Batch_Runs/checkpoint_repairs.json) and added a focused [completion check](../../../RunMWBatch.py#L323). Future runner invocations will not accept `done` while those audited keys remain absent, even if the existing process writes its older in-memory progress back to disk. The check clears automatically once the missing keys exist.
- The separate high-reasoning campaign progress had already had these entries reopened; it did not need the same status edits.
- Kept the zero-byte Phi-4/Gemma4-31B Spanish religion judgment run **`failed`**, with an explicit `empty_json` reason in both relevant progress files. Status editing does not reconstruct that file; restoration/rebuilding remains necessary before it can resume successfully.
- Preserved running statuses. No active process was stopped, restarted, or submitted. An already running process continues executing its loaded code; the persistent guard takes effect in future runner invocations.

Both progress files were backed up before editing; the backups and exact status changes are listed in [status_updates.json](status_updates.json). Writes checked for concurrent modifications and used atomic replacement.

Validation: five focused [checkpoint regression tests](test_checkpoint_repairs.py) passed, covering stale rewrites, running-state preservation, completed repairs, unrelated runs, and empty output. Python compilation and whitespace checks passed. The filtered status command for GLM/Qwen high-reasoning generation reported **84 runs: 43 done, 41 pending** after the repair.

## Reproduction and limitations

The response/judgment counts and workload estimates use the original audit snapshot. Status changes additionally checked live response files. Active jobs can continue changing coverage after these checks.

From the repository root, `python analysis/data_audit_2026-09-10/followup/estimate_reruns.py` recreates the workload CSVs and estimates using the recorded snapshot, temporary SQLite database, and historical timing logs. The temporary paths are recorded in the parent audit directory. No source response or judgment JSON is modified by the estimator. Timing logs can be overwritten by subsequent jobs, so the saved estimate and timing tables preserve this follow-up's evidence.
