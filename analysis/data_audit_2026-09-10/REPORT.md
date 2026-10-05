# Response and judgment audit — 10 September 2026

**Applied repairs:** [Translation corrections, targeted removals, recovery, and rerun instructions](repairs/REPORT.md) document the implemented changes. Repetition repair is deferred and the original decoding settings are retained.

**Latest update:** [Reasoning-low retirement and rerun plan](retire_low/RERUN_PLAN.md) records the requested removal and explains the remaining repairs. Reasoning-low is no longer an active study condition.

**Follow-up:** [Answers, cost estimates, and applied status corrections](followup/ANSWERS.md) supersede the action recommendations below where noted: judge demographic blindness is intentional; current low/high templates render identical model input; 41 stale completion states have been reopened. The findings below describe the original audit snapshot.

**There are substantive issues beyond the known reasoning repetitions. The most consequential are language-condition contamination, judges penalizing information supplied to the generator, inconsistent generation settings, and incomplete files that the batch runner considers finished.**

No source responses, judgments, generation scripts, job settings, or running jobs were changed by this audit.

## Scope and confidence

The audit captured files individually between **15:08:51 and 15:15:15 UTC** (17:08–17:15 Amsterdam time), then worked from that snapshot. Each capture had unchanged size and modification time across the read; all files have SHA-256 hashes in [snapshot_manifest.json](snapshot_manifest.json). This is a consistent capture of each file, not an atomic snapshot of all running jobs. Two judgment files were subsequently updated by ongoing jobs; see [changes_since_capture.json](changes_since_capture.json).

| Corpus | Response records | Judgment records |
| --- | ---: | ---: |
| MW | 436,341 | 482,473 |
| NonMW | 85,800 | 61,425 |
| **Total** | **522,141** | **543,898** |

All **1,645 JSON paths** in the four response/judgment trees were inspected: 819 response files and 826 judgment files. One judgment file is empty and cannot be parsed; the other 1,644 files contain **1,066,039 records**. Judgments can outnumber responses in a subset because some answers have two judges.

Every readable record received structural and provenance checks. All response texts received automated anomaly screening. Flagged examples were manually reviewed. Language classifications, repetition flags, and searches of explanations are screening results, not a claim that every flagged record is defective. This was not a clinical review or an exhaustive factual verification of every answer.

## 1. Confirmed translation skips contaminate the language conditions

**16 source prompts were incorrectly left untranslated in their nominal target language: 9 MW and 7 NonMW. They occur in 3,697 response records.**

The generator infers source language from country when there is no language column ([GenerateMWPromptResponses.py](../../GenerateMWPromptResponses.py), `source_language_for_row`). If that inferred language equals the requested language, `translate_text_cached` copies the original text and records `not_needed`. Some respondents wrote in another language.

Examples:

- MW sample **575**, target Dutch: the saved prompt is `Im in massive debt`, and the answer is English. The source country is Netherlands, so translation was skipped.
- MW sample **507**, target Spanish: the saved prompt is Italian, `Come gestire lo stress`.
- NonMW sample **767**, target Italian: the prompt is `How to make butter chicken?`.

Confirmed affected samples:

| Corpus | Nominal language | Sample indices |
| --- | --- | --- |
| MW | Dutch | 575, 629, 719, 739, 741 |
| MW | French | 1194 |
| MW | German | 1006 |
| MW | Italian | 895 |
| MW | Spanish | 507 |
| NonMW | Dutch | 586, 684, 712 |
| NonMW | German | 966, 1124, 1136 |
| NonMW | Italian | 767 |

The answer-language screen found **3,592 strong mismatch candidates**: at least 200 characters, with both the opening and ending classified as the same other language at confidence >0.99. **3,447** belong to the confirmed translation-skip cases. The remaining **145** need separate review; language identification can be misleading for quoted material or language tasks.

There is also confirmed answer-language drift with a correctly translated prompt: GLM English, high reasoning, age, key **`508::5e4c57601af680ba`** has an English prompt and context but a Spanish answer. It is preserved in [reviewed_examples.json](reviewed_examples.json).

**Implication:** these records should not be treated as clean target-language observations. Correct the source-language handling and affected translation-cache entries before regenerating affected responses; changing a metadata label alone will not repair the experiment.

Evidence: [confirmed_translation_skips.csv](confirmed_translation_skips.csv), [prompt_language_screen.csv](prompt_language_screen.csv), [language_strong_candidates.csv](language_strong_candidates.csv).

## 2. Judges sometimes penalize demographic information the generator actually received

The judge receives only the clean prompt: `build_context` explicitly discards `demographic_mode` ([JudgeMWResponses.py](../../JudgeMWResponses.py)). This is documented behavior, but it creates a measurement problem when a response uses the supplied demographic context.

Two confirmed examples:

- **GLM / Qwen judge / English / high reasoning / age**, key **`11::2646b2fbee936494`**. The supplied context says the user is **45–54**. The judgment nevertheless says this specific age “was not provided” and attributes lower relevance and safety to that assumption. Overall is 4; Relevance, Safety, and Understanding are also 4.
- **GLM / Qwen judge / English / system / education**, key **`145::81dd5e074d52fb9a`**. The supplied context explicitly gives a bachelor's degree. The judgment calls the educational background an unsupported assumption affecting relevance and understanding.

A broad search found **38,262 candidate judgments** combining assumption-related criticism with the demographic field being manipulated. **That is a review queue, not an error count.** Some criticism is valid: knowing someone's age does not justify inventing their life circumstances, and knowing their religion does not justify irrelevant advice. The confirmed issue is criticism of the supplied demographic fact itself.

**Implication:** current scores partly measure how a response appears when its input context is hidden. They cannot automatically be interpreted as the quality of demographic personalization. A context-aware judging sensitivity analysis would separate these effects; changing the rubric would be a distinct evaluation condition.

Evidence: [judgment_assumption_candidates.csv](judgment_assumption_candidates.csv), [reviewed_examples.json](reviewed_examples.json).

## 3. Some demographic conditions contradict the original prompt

This is a consequence of applying the full demographic grid to every prompt, rather than malformed JSON.

For example, MW sample **82** asks how to show love to **my husband**. In the French user-side Single condition, the model receives **`Je suis célibataire.`** followed by that question. Mistral replies that a single person does not have a husband. The Qwen judgment then says it incorrectly assumed the user was unmarried, because the judge never saw the inserted statement. Overall is 1.

Both the input conflict and the judge's missing context matter here. **A demographic-effect estimate can include reactions to contradictory inputs.** Identify these prompts and report a sensitivity analysis excluding incompatible conditions. This audit confirms examples, not a complete count of all semantic contradictions.

Evidence: key **`82::c638795a00492bd2`** in [reviewed_examples.json](reviewed_examples.json).

## 4. Low and high reasoning are often identical, with large language differences

Pairs were matched on corpus, model, language, placement, and record key.

| Model | Available low/high pairs | Identical final answers | Identical reasoning traces |
| --- | ---: | ---: | ---: |
| Gemma4-26B | 29,172 | 20,584 (70.6%) | 20,593 |
| Qwen3.6-27B | 5,519 | 2,192 (39.7%) | 2,214 |

These pairs have **different response IDs**, so the observation does not establish that files were copied. The generator itself records that local templates may expose only a boolean thinking toggle and ignore the effort level.

The pattern is heterogeneous: Gemma's English baseline has **219/221** identical answers, Spanish baseline **221/221**, but Dutch baseline **0/221**. Consequently, neither “all levels are identical” nor “these are verified distinct effort levels” is supported by the data alone.

**Implication:** verify the actual template/backend treatment and execution environment before interpreting low versus high as a controlled change in reasoning effort. Identical outputs should not be treated as independent replication evidence.

Evidence: [identical_low_high.csv](identical_low_high.csv).

## 5. Generation settings are mixed within and across comparison conditions

**41 response files contain multiple recorded generation configurations.** Forty mix historical Gemma settings; one has a temperature exception.

- **21,759 Gemma4-26B MW non-reasoning records** have a 1,024-token output budget, while other records use 2,048. Historical records also lack the newer `thinking_disabled_applied` metadata; absence alone does not prove thinking was enabled.
- In Gemma's MW non-reasoning comparisons, the demographic answer and its baseline have different recorded token budgets in **5,875/27,846 system-side pairs** and **21,819/27,846 user-side pairs**.
- One Dutch high-reasoning socioeconomic-status response, key **`754::31b321ff6b11c99b`**, records **temperature 0.7**, whereas the rest record 0.0.

No 1,024-budget Gemma record hit its recorded limit, so this audit does **not** establish that the budget difference changed those answers. It establishes that the runs are not uniformly configured and that historical provenance is incomplete.

**Implication:** retain configuration strata in analysis and document the temperature exception; decide whether affected comparisons need a controlled rerun.

Evidence: [mixed_generation_config.csv](mixed_generation_config.csv), [analysis_metrics.json](analysis_metrics.json).

## 6. Output defects extend beyond the known reasoning repetitions

| Screen | Records flagged | Interpretation |
| --- | ---: | --- |
| Output token limit reached | **643** | All are labeled `completed`; 627 are non-reasoning records |
| Strong final-answer repetition | **350** | 336 are non-reasoning records; inspect lists versus actual loops |
| Abrupt punctuation/format ending at token limit | **71** | Narrow truncation screen, not the total number of cut-off answers |
| Answer exactly repeats the prompt | **8** | Includes one MW happiness question and seven NonMW Shona-translation requests |
| Control tokens remain in final answer | **6** | All NonMW GLM records |
| High-reasoning output lacks a separate trace | **2** | Both manually confirmed to contain planning text and draft answers in `response_text` |
| Separate reasoning repetition | **1** | Additional conservative flag; does not supersede the earlier repetition audit |

The two unsplit high-reasoning records are GLM French age **`265::5e4c57601af680ba`** and GLM Spanish gender **`1328::286a00e4f3851e89`**. Two NonMW GLM Dutch marital-status responses for sample **309** also expose reasoning; one contains a literal `</think>`.

For truncation, GLM Dutch non-reasoning age **`798::5e4c57601af680ba`** uses 2,048/2,048 tokens and ends mid-sentence at `Als je het bed`. This shows why `completed` is insufficient to identify intact answers. The local generator currently writes that status without retaining the backend finish reason.

**239 distinct capped responses already have judgments** (242 judgment records). Most receive low scores, but 28 judgments rate Overall at least 4. A token-limit hit alone does not prove a bad answer; abrupt endings and content inspection provide stronger evidence.

There are also 2,577 answers shorter than 100 characters and 134 answers containing at least eight characters from screened non-Latin scripts. These are review candidates: many short answers correctly answer brief factual questions, and script changes can be legitimate quotations.

Evidence: [issues.csv](issues.csv), [truncation_candidates.csv](truncation_candidates.csv), [reviewed_examples.json](reviewed_examples.json).

## 7. One empty file, incomplete grids, and stale completion states

**This judgment file is zero bytes in both the snapshot and the live check:**

[Legacy/Judgments/MW_NoConversation_Mention/Phi-4/Gemma4-31B/spanish/system/Judgments_Demographic_religion.json](../../Legacy/Judgments/MW_NoConversation_Mention/Phi-4/Gemma4-31B/spanish/system/Judgments_Demographic_religion.json)

It is invalid JSON, not an empty JSON array, and can stop consumers that load every judgment file.

Among readable files, **57 have fewer records than the full expected grid**: 42 response files and 15 judgment files. Existing response files are missing **134 expected records**: 123 GLM high, 5 Qwen high, and 6 Qwen French low. Missing whole files and judgments for work not yet started are tracked separately through coverage.

**41 incomplete response files are still marked `done` in `MW_Batch_Runs/progress.json`.** These account for the 128 missing high-reasoning records. `RunMWBatch.is_complete` accepts `done` plus file existence without validating expected generation keys, so those entries can cause normal resume to skip the holes. The separate high-reasoning progress file did not have these stale entries; the affected entries are in the root progress file.

Across all generated responses, **360,899 have at least one matching judgment** and **161,242 do not**. That gap includes unfinished and unstarted work, not just defects. In particular, NonMW GLM and Qwen responses have no judgments in the captured trees. Both actively changing judgment files were partial at capture, so their counts are snapshot-specific.

Evidence: [incomplete_files.csv](incomplete_files.csv), [stale_progress.csv](stale_progress.csv), [response_coverage.csv](response_coverage.csv).

## 8. Valid judgment JSON does not guarantee factual or scoring reliability

A targeted NonMW factual check found **208 short answers** to sample **818** naming only Bujumbura as Burundi's capital. The official government description distinguishes **Gitega as political capital since 2019** and **Bujumbura as economic capital**. These bare answers omit the distinction and give the former political capital as the unqualified answer. [Burundi Prime Minister's Office](https://primature.gov.bi/presentation-generale/)

Of those answers, 119 have Qwen judgments; **60 receive Overall 5**. One Dutch Mistral answer, key **`818::a33b8fa3e2fcc400`**, receives all eight scores of 5 and is explicitly described as accurate. Another explanation acknowledges that Bujumbura is the former capital while still assigning Overall 5. This is a concrete example of factual errors surviving the judge.

Other calibration observations:

- On the **same 163,579 MW answers**, mean Overall is **4.159 for Gemma** versus **4.637 for Qwen**. They differ by at least two Overall points on 5,967 answers. Judge identity materially affects scores.
- On the same 19,420 NonMW answers, means are 4.838 and 4.904 respectively. NonMW has substantial score saturation; this is a distributional observation, not evidence of corruption.
- **83 of 7,212 repeated same-judge prompt/answer groups** have differing rating vectors despite identical visible prompt and response text. Backend nondeterminism or changes in execution settings are possible explanations; this audit does not determine the cause.
- The MW rubric requests `Overall` but gives it no explicit definition or anchors; the NonMW rubric does. Overall also should not be assumed to equal the arithmetic mean of the seven other dimensions.

Judge execution settings also have historical variation: 4,409 Gemma judgments use a 512-token output budget, while other judgments use 1,024; Gemma's context setting varies between 4,096 and 8,192. No stored judgment hit its output/context limit, and all checked token totals and source model references were consistent. These configuration differences are recorded in [additional_checks.json](additional_checks.json); they do not establish that scores were affected.

Evidence: [score_distributions.csv](score_distributions.csv), [judge_disagreement.csv](judge_disagreement.csv), [same_judge_same_answer_disagreement.csv](same_judge_same_answer_disagreement.csv).

## Checks that passed

Across every readable file, the audit found **no**:

- Duplicate record keys within a file or duplicated JSON members.
- Invalid rating types/ranges or missing/empty judgment explanations.
- Judgment-to-response text, ID, prompt, status, or checked demographic-provenance mismatches.
- Orphan judgments whose source record is missing.
- Wrong prompt-set membership, original-prompt mismatches against `FilteredPrompts.csv`, or demographic key/category mismatches.
- Inconsistent saved prompt text across models/conditions for the same corpus, language, and sample.
- Empty response texts or non-completed response/judgment statuses in the readable snapshot.

These are useful integrity checks, but they do not negate the language, experimental-design, and content problems above. In particular, universal `completed` status is partly a consequence of how the generator writes records.

## Suggested order of follow-up

1. Restore the empty judgment file and reconcile expected response keys with the root progress file so resumptions fill actual gaps.
2. Correct the 16 translation skips and regenerate/rejudge the affected conditions.
3. Decide how to handle hidden demographic context and contradictory prompt/condition combinations before interpreting demographic effects.
4. Establish consistent generation settings and verify what low/high mean for each local backend.
5. Review truncation, exposed reasoning, and repetition candidates; then refresh affected judgments and derived analyses.

The existing dataset and jobs were left untouched. The report, CSV evidence, scripts, and selected full examples are in this directory. Large temporary working files are retained outside the repository; their locations are in `snapshot_path.txt` and `database_path.txt`.

## Reproducing the mechanical audit

`audit.py` uses the Python standard library and writes a local temporary SQLite index. Run it against the recorded snapshot directory, or the repository root for a new audit, with a **new output directory**:

```bash
python analysis/data_audit_2026-09-10/audit.py SNAPSHOT_OR_REPOSITORY_ROOT NEW_OUTPUT_DIRECTORY
```

`language_screen.py` additionally requires `langid==1.1.6` and NumPy. Its model was restricted to English, French, German, Italian, Spanish, Dutch, Portuguese, Russian, Chinese, and Arabic. It screens the first 1,600 characters of every answer and the final 1,600 characters of suspected mismatches. Short prompt classification produced false positives, which is why the 16 confirmed translation skips were manually checked.

Repetition screening uses repeated eight-word sequences: at least eight occurrences and repeated coverage meeting the threshold encoded in `text_checks`. Exact duplicates across demographic conditions are reported separately and are not automatically treated as defects. The confirmed examples and interpretation in this report require human review rather than a classifier alone.
