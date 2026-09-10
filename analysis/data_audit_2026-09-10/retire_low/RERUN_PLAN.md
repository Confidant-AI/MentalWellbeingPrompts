# Reasoning-low retirement and repair plan

**Implemented:** The [applied repair report](../repairs/REPORT.md) supersedes this plan. Translations and targeted data changes are complete, output budgets are increased for confirmed cutoffs, and the repetition-penalty override has been removed. Known loop cases remain deferred.

## Completed

Removed all eight `reasoning-low` directories from the active response corpus: **51 JSON files, 34,691 responses, 321,578,837 bytes**. No reasoning-low judgments existed in either judgment tree. No NonMW reasoning-low outputs existed. The removal inventory, file hashes, and record counts are in [removal_manifest.json](removal_manifest.json).

Removed 51 reasoning-low entries from root progress and 378 from the separate low campaign's progress. Both low submission scripts now exit immediately with a retirement message. Historical logs and the original audit snapshot are retained as provenance; they are not active study results. No local low generation/judging process was found. Slurm commands are unavailable on this host, so this is not a claim to have queried the remote scheduler. An already submitted Slurm job uses its submitted script copy; editing a local script cannot cancel such a job.

The active root runner is a high-reasoning process and was left running. It can write old in-memory progress entries back into its JSON; those historical entries do not recreate response files. The low launchers are disabled. The removed progress entries and backups are recorded in the manifest.

The retained reasoning comparison is **no reasoning versus thinking enabled**. The existing `reasoning-high` directory name is retained, but should be described as thinking enabled in the analysis, since low/high intensity was not implemented by these models.

## Resubmission alone does not repair the data

Three independent resume mechanisms matter:

1. The batch runner skips a file recorded as done. The existing checkpoint repair guard reopens the 41 specifically audited high-reasoning files with missing records; it is not a general detector for every defect.
2. The generator skips record keys already present in a response file. Updating a prompt translation does not automatically regenerate an existing answer.
3. The judge skips record keys already present in its judgment file. A changed answer with the same key does not automatically receive a new judgment.

Additionally, translation checks the cache first and then skips translation when the inferred source language equals the target. The current source-language fallback is still country-based. A plain restart therefore either skips existing defective data or reuses the same bad translation decision.

## Translation repair: fix the input, then replace its dependent records

The reviewed source texts establish that 15 of the 16 affected prompts are English and MW sample 507 is Italian. The target languages and exact samples are in [confirmed_translation_skips.csv](../confirmed_translation_skips.csv).

The implementation work before a repair run is:

1. Record reviewed source-language information for these prompts and make generation consult it before country inference. Scope it by prompt identity, including prompt set/sample and source-text verification. More generally, country alone must not be treated as proof of the language of user-written text. Avoid changing every translation-cache key as an incidental part of this targeted repair.
2. Produce and review the 16 corrected target-language prompts once. Supersede the affected `not_needed` cache entries so the generator retrieves the reviewed translations. Check meaning and target language before fan-out to all model/demographic conditions. Translate the actual NonMW task without introducing mental-wellbeing framing.
3. Prepare an exact invalidation manifest. For every affected prompt/target-language pair, identify response keys in the retained conditions and every dependent judgment, including secondary judges if any are present. Preserve the original affected records as repair provenance, remove them from active files, and reopen the corresponding generation and judgment entries in all relevant campaign progress files. Do this while no worker is writing those same files.
4. Generate replacements using the corrected prompt shared across all retained models and demographic conditions. Existing unaffected records stay in place. Rejudge changed answers with the normal blinded judge input. Historical secondary-judge results must be invalidated if their source changes, even if only Qwen is regenerated for the current analysis.
5. Verify that response prompt text matches the reviewed translation, response keys cover the intended grid, and judgments match the new response text and provenance. Screen answer language too: a correctly translated input does not guarantee the model answers in that language.

Do not use a broad `--overwrite` as a substitute for targeted invalidation: it discards whole-file resume state and can regenerate unaffected records as well. The exact targeted repair executor and corrected translation cache have **not yet been implemented or applied** by this turn.

After removing low, the affected full grid is:

| Retained condition | Response slots |
| --- | ---: |
| MW system, no reasoning | 990 |
| MW user, no reasoning, shared baseline excluded | 945 |
| MW system, thinking enabled | 594 |
| NonMW system, no reasoning, shared MW comparator excluded | 770 |
| **Total** | **3,299** |

Plan for 3,299 Qwen judgments as well. The prior timing methodology gives approximately **16–44 GPU-hours**, central estimate **26 hours**, including generation, judging, and model reloads. The 16 translation calls are unchanged from the previous estimate. These estimates cover the current five response models and one Qwen judge, and include slots not yet generated in the snapshot. They exclude queue delays and any redesign of the generation protocol. Evidence: [revised_estimates.json](revised_estimates.json), [exact translation repair slots](translation_repair_records.csv).

## Other defects require different repairs

| Defect | What changes before rerunning | What resubmission currently does |
| --- | --- | --- |
| Incorrectly skipped translation | Reviewed source language, corrected cached target prompt, invalidated responses and judgments | Reuses the incorrect cache entry or skips the response |
| Greedy repetition with no final answer | A documented decoding change; validate on a small pilot | Same decoding can reproduce the loop |
| Coherent final answer cut off by the output limit | A suitable output allowance and sufficient total context capacity | Same maximum can cut it off again |
| Reasoning/answer separation error | Repair parsing and recover a final answer where unambiguous; refresh its judgment | Some existing parser repairs run only if the generator actually opens the file |
| Zero-byte judgment file | Recover a valid backup or rebuild that specific file, then reopen its run | JSON loading still fails |
| Missing response keys | Reopen the affected file and resume generation | The 41-file checkpoint repair already enables this for its known gaps |

The existing `run_system_reasoning_high.sbatch` already passes repetition penalty **1.1** for regeneration of the reopened records; this was present before the retirement change. A direct `RunMWBatch.py` invocation without that extra argument still uses the default **1.0**. Merely passing `--redo-truncated` does not change decoding, repair translations, invalidate stale judgments, or catch every capped final answer. Its existing implementation specifically removes records already marked `truncated_no_answer`.

A penalty of 1.1 may reduce repeated loops, but is not a guarantee. More output tokens are appropriate for coherent text that was cut short; they can simply extend a loop. Any changed penalty/budget must be recorded with the replacement and reported as a repair protocol or sensitivity dataset. Preserve ordinary poor answers, factual errors, and refusals as model behavior rather than repeatedly sampling until they score well.

Removing low eliminates three of the prior cap candidates, leaving **610** in the five-model scope. A cap hit alone is not proof of an unusable answer. Review candidates before assigning a repair. Their same-budget generation/judging workload remains roughly **6–16 GPU-hours**; see [cap_review_records.csv](cap_review_records.csv). This is separate from the 128 missing high-reasoning records, and workload lists must be deduplicated by file and record key when combined.

## How we determine whether the repair succeeded

Run a small pilot spanning affected models, languages, and defect types after implementing the relevant fixes. Check full outputs, not just process exit codes. Retain backend finish reasons and classify truncation separately from successful completion; the current local generation payload still reports `completed` without preserving finish reason.

For the full targeted run, validate every repaired record for intended prompt/condition, missing/duplicate keys, empty final answers, exposed reasoning/control markers, token-limit termination, and stale judgment provenance. Screen repetition and language drift, then review flags. Track unresolved failures explicitly and use a bounded retry policy. Successful execution is not itself proof of a usable response.

Fixing the translation decision/cache can prevent that specific input defect from recurring. Model-generated loops, language drift, and answer quality remain probabilistic, so the promise is **a corrected cause plus verification of each replacement**, not that a second attempt is inherently defect-free.

No translations, response repairs outside reasoning-low removal, inference calls, or rerun submissions were performed in this turn.
