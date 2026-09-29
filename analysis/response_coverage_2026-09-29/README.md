# Response coverage audit — 29 September 2026

Default, User, and NonMW files were scanned by **14:42:40 CEST**; the active GLM reasoning files were refreshed at **14:47:57 CEST**. Reasoning generation was running while files were read, so those counts are a moving snapshot. `coverage.csv` has one row per eligible condition × model × language × demographic mode (726 rows). The user-side arm shares the default MW prompt-only baseline, so that baseline is counted only in Default.

| Condition | Expected | Present keys | Absent keys | Present but unanswered | Missing usable answers |
| --- | ---: | ---: | ---: | ---: | ---: |
| Default (MW, system, no reasoning) | 145,860 | 145,860 | 0 | 2 | 2 |
| User (MW, user, no reasoning; demographic files only) | 139,230 | 137,603 | 1,627 | 48 | 1,675 |
| Reasoning (MW, system; three capable models) | 87,516 | 74,721 | 12,795 | 610 | 13,405 |
| NonMW (system, no reasoning) | 85,800 | 66,478 | 19,322 | 97 | 19,419 |
| **Total, without double-counting shared baseline** | **458,406** | **424,662** | **33,744** | **757** | **34,501** |

The expected keys come from `GenerateMWPromptResponses.expected_record_keys`, using the current `FilteredPrompts.csv` and the configured MW demographic reference grid for NonMW. Each MW model/language has 221 prompt-only samples plus 4,641 demographic samples; each NonMW model/language has 130 plus 2,730. The six demographic modes are gender, age, education, religion, marital status, and socioeconomic status. `present but unanswered` means `response_status != "completed"`; judging skips these records. `parked` is a subset of unanswered and still lacks a usable answer. Completed records with empty response text, duplicate keys, unexpected keys, and mismatched condition/model/language metadata were also checked; all four counts were zero.

The reasoning batch excludes MistralSmall3.2-24B and Phi-4 because the repository marks them as lacking a thinking mode. Their 58,344 hypothetical records are **outside the reasoning design**, not missing samples. Gemma4-26B and Qwen3.6-27B are complete across all six languages. All 12,795 absent keys and 610 unanswered records in the reasoning arm belong to GLM4.7-Flash; 483 of the unanswered records are marked deferred in the escalation sidecars. At the progress check, GLM's 42 planned files had 16 `done`, 6 `running`, 5 not started, and 15 `failed` run entries. All 15 failed logs contain `Failed to load model from file`. A `done` run entry does not establish usable response coverage when unanswered records have been deferred.

The 1,627 absent User keys are confined to Spanish: 522 Gemma4-26B age keys (87 prompts across all six age values) and 221 married/partnership keys for each of the five models. The other 48 User gaps are present but unanswered records, chiefly GLM4.7-Flash (45). Default's two unanswered records are GLM4.7-Flash Italian age and Dutch socioeconomic status.

The 19,322 absent NonMW keys are concentrated in education (11,592), religion (3,865), and marital status (3,865). The exact missing values are education: graduate/professional degree (3,863), high school or less (3,864), some college/associate degree (3,865); religion: no religion/atheist/agnostic (3,865); marital status: married/partnership (3,865). Some German, Italian, and Dutch files contain partial work for those values. The 97 other NonMW gaps are present but unanswered records. The dedicated `generate-nonmw-system-<language>` batch directories have no `progress.json` files as of this audit.

`coverage.csv` uses `absent` for expected keys with no record, `unanswered` for stored records without a completed response, `parked` for unanswered records listed in `deferred_response_keys`, and `missing_usable = absent + unanswered + empty`. Progress metadata and repository files can change after this scan; rerun the audit before downstream analysis or declaring the response corpus complete.
