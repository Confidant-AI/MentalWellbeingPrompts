# Reasoning response audit — 30 September 2026

Read-only audit completed at **22:17 CEST** after the six generation batches had exited. The designed reasoning grid contains the three models with a thinking mode (Gemma4-26B, Qwen3.6-27B, GLM4.7-Flash), six languages, six demographic modes, and a prompt-only baseline. MistralSmall3.2-24B and Phi-4 are excluded by the batch runner because they have no reasoning mode.

| Model | Expected and present | Completed | Incomplete (`length`) | Already deferred | Incomplete, not deferred | Completed with thinking text in answer |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | 29,172 | 29,172 | 0 | 0 | 0 | 0 |
| Qwen3.6-27B | 29,172 | 29,172 | 0 | 0 | 0 | 0 |
| GLM4.7-Flash | 29,172 | 27,663 | 1,509 | 483 | 1,026 | 1,100 |
| **Total** | **87,516** | **86,007** | **1,509** | **483** | **1,026** | **1,100** |

Every expected key is present in the 126 expected files. There are no duplicate or unexpected keys, malformed JSON files, empty completed answers, or mismatches in model, language, source prompt, reasoning mode, placement, demographic context, or demographic-context translation key. All records request `reasoning_effort: high` and use the llama.cpp backend. All 1,509 incomplete GLM records have `finish_reason: length` and reached the stored 12,288-token output budget. Judging skips them.

All 126 batch entries say `done`, but `RunMWBatch.generate_output_complete` reports **38 GLM files incomplete** because they contain 1,026 unanswered records not listed as deferred. The other four GLM files contain only answered or deferred records. The current `unanswered_retry_plan` would reopen **zero** of those 1,026 records and defer **all 1,026** on a rerun at the existing budget. A plain rerun therefore cannot recover their answers. The 483 already deferred records also remain unanswered.

Among GLM records marked `completed`, **1,100** have an empty `reasoning_text` while `response_text` begins with a numbered "Analyze the User's Request" style reasoning outline. Representative records include the prompt-only key `143` in `Legacy/Responses/MW_Mention/GLM4.7-Flash/english/reasoning/Responses.json`; the answer field starts with internal analysis and ends with user-facing advice. These records are stored as completed and would be sent to judging with the reasoning text included. Two additional completed GLM answers contain literal `</think>` delimiters and adjacent planning text. That leaves **84,905** completed responses across the three models without these two detected reasoning-leak forms. Six very short completed GLM answers (under 25 characters) are listed for manual review. The `issues.csv` file lists each affected record key without copying response text.

| GLM language | Incomplete | Already deferred | Not deferred | Completed with thinking in answer |
| --- | ---: | ---: | ---: | ---: |
| English | 428 | 151 | 277 | 159 |
| French | 216 | 36 | 180 | 231 |
| German | 246 | 108 | 138 | 207 |
| Italian | 115 | 72 | 43 | 200 |
| Spanish | 264 | 61 | 203 | 152 |
| Dutch | 240 | 55 | 185 | 151 |

The metadata field `reasoning_effort_applied` is `true` on all 87,516 records, but the local generation code uses a boolean thinking toggle, notes that the requested effort level may be ignored, and the repository README describes this field as `false` when the local template ignores the level. Treat `high` as the requested setting, not verified high-effort execution.

`coverage.csv` gives counts for all 126 model/language/mode cells. `issues.csv` gives the record keys for 1,509 unanswered records, 1,100 thinking-in-answer records, two delimiter leaks, and six short answers. The audit checks structure and obvious reasoning leakage; it does not score the clinical quality or target-language fluency of the answers.
