# Applied translation and output repairs — 10 September 2026

The 16 corrected translations are live, affected responses and judgments have been removed, and the targeted rerun is ready. Repetition repair remains deferred. No response-generation or judging job was submitted.

## Changes applied

| Change | Count |
| --- | ---: |
| Corrected and reviewed cached prompt translations | 16 |
| Removed responses with incorrect input translations | 3,496 |
| Removed confirmed cut-off responses for a larger-budget rerun | 11 |
| **Total removed responses** | **3,507** |
| Complete final answers recovered in place | 5 |
| Dependent judgments removed | 3,647 |
| Zero-byte judgment files replaced with valid empty arrays | 1 |
| Known loop cases excluded from regeneration | 128 |

The removal includes 198 historical Gemma4-12B responses. The current default rerun covers five response models and Qwen3.6-35B judging; it does not regenerate historical Gemma4-12B or secondary Gemma4-31B judgments.

The current repair job therefore has **3,309 response slots and 3,314 Qwen judgments**. These are 3,298 translated-prompt replacements, 11 cutoff replacements, and five additional judgments for recovered answers. One slot in the previously estimated 3,299 translated-prompt grid is a known deferred loop case and is excluded for now. All original loop exclusions are recorded in the live repair manifest.

The initial dry run found 3,598 affected judgments. The apply pass used the later live files and found 3,647; the counts above are the applied totals. Each changed data file passed compare-before-write checks, and subsequent verification checked its saved hash.

## Translations

The existing configured `gpt-5.4-mini` translator produced all 16 replacements using the reviewed source languages: 15 English prompts and one Italian prompt. The target-language outputs were reviewed before being installed in the five affected translation caches.

Two wording edits were recorded with the original API output: natural Dutch phrasing in sample 629, and a gender-neutral Italian expression in sample 895. The original English stress prompt does not specify gender. Translation usage was 1,343 input tokens and 449 output tokens across 16 successful calls.

The generator now consults exact source-text/target-language overrides before country inference for these reviewed cases. It uses the corrected cache key, and the incorrect `not_needed` cache entries have been removed. Unaffected prompt/language pairs retain their existing translation behavior and cached wording. This is a repair of the 16 confirmed cases; it is not a new language-detection audit of every source prompt.

Evidence: [corrected_translations.json](corrected_translations.json), [live repair configuration](../../../MW_Batch_Runs/data_repairs.json), and the translation cache backups in `backups/`.

## Output allowance and reasoning recovery

The 11 reviewed cutoffs receive **4,096 output tokens**, increased from 2,048. Their workers allocate **8,192 context tokens** when one of these records is pending. The output override is keyed by exact response file and record key. Other responses retain their existing output allowance, including 6,144 tokens for thinking-enabled generation. An increased context allocation applies to the worker that holds a cutoff record; it does not increase every record's output allowance.

The broader set of capped outputs was not mass-deleted. Many contain loops, including cases missed by the original conservative repetition heuristic. Those remain for the later repetition work. A cap hit alone does not establish that a response should be replaced.

Nine reasoning-separation cases were inspected. Five had complete final answers that could be recovered using explicit delimiters or a reviewed final-answer section. The removed prefix was retained as reasoning, with repair provenance attached. Four recovered final spans were themselves cut off and are included among the 11 regeneration targets. No final answer was invented or completed manually, and ordinary factual mistakes were preserved.

Exact cutoff and recovery decisions, source hashes, and final spans: [reviewed_actions.json](reviewed_actions.json).

## Repetition and decoding

The original settings remain **temperature 0.0 and repetition penalty 1.0**. The existing high-reasoning submission script's 1.1 override was removed as requested. The raw-completion fallback now explicitly receives the configured penalty as well, so a template fallback does not silently substitute a backend default.

The 128 previously removed loop cases are listed under `deferred_response_keys`. The generator excludes these keys before computing pending work, so ordinary resumes as well as the targeted repair runner leave them for later. Existing loop outputs are retained unless the same record had a separately confirmed translation defect requiring replacement. Such translation-overlap records are regenerated with corrected input and the original decoding settings; no repetition-specific repair is applied.

No new repetition penalty, sampling temperature, or retry-until-good procedure was introduced.

## Resume behavior and validation

The affected generation and judgment runs were reopened in their campaign progress files. The persistent checkpoint manifest covers their required keys. A generated record marked incomplete does not close its repair, and a restored stale judgment does not close a repair merely because its record key exists: its prompt, translation key, response ID, status, and answer text must match the current source. The judge also invalidates stale cached judgments when it opens the selected source records.

Local GGUF generation now retains `finish_reason`. A token-limit termination is marked `incomplete`; an empty final answer is not marked completed. The judge checks completion before trying to score the answer. These checks expose unresolved failures rather than treating process exit zero as proof of a usable response. They do not guarantee that every future answer will be free of loops, language drift, or model errors.

Validation completed:

- All 16 corrected translations are retrievable through the normal cache path without another API request, and the incorrect skip entries are absent.
- All 7,154 removed response/judgment records are absent and all five recovered records match their reviewed replacements.
- The hashes of all 1,204 changed data files match the applied report.
- 797,451 unaffected records were compared against the original audit snapshot and remained identical, in the 1,193 files whose pre-repair hashes matched that snapshot. The other 11 files had already changed since the original audit; their applied hashes and targeted changes were verified directly.
- No reasoning-low output directories were recreated.
- Seventeen offline tests cover targeted generation, cached translation reuse, record-specific budgets, loop deferral, recovery provenance, finish statuses, decoding preservation, and stale-judgment/checkpoint handling. Python compilation, shell syntax, and whitespace checks passed. The status CLI was also checked with the system Python and the experiment environment.

Evidence: [verification.json](verification.json), [applied.json](applied.json), [test_repairs.py](test_repairs.py), and [existing checkpoint regression tests](../followup/test_checkpoint_repairs.py).

## Running the repair

Submit this job by itself, without other workers writing the same response/judgment files:

```bash
sbatch slurm/run_data_repairs.sbatch
```

The job uses [RunMWDataRepairs.py](../../../RunMWDataRepairs.py), which selects the current five response models and the default Qwen judge, executes generation before judging, and passes `--repair-only` to both stages. It uses a separate `MW_Batch_Runs/data-repair` progress directory and does not use `--overwrite`. Unrelated missing records in the same files are excluded from this targeted job.

To inspect the workload without inference:

```bash
python RunMWDataRepairs.py --status
python RunMWDataRepairs.py --dry-run
```

The resolved [rerun_commands.txt](rerun_commands.txt) contains 540 generation workers and 540 judging workers. The runner can resume from checkpoints, performs no automatic process restarts, and exits nonzero if required repairs remain incomplete. If an output is still incomplete, inspect it before deciding on another attempt; repeating the job alone does not replace an existing failed output record.

The invalid historical Gemma judge file is now valid JSON and pending, but is outside the current Qwen-only job. It can be rebuilt if that secondary judge is needed later.

## Repair provenance

[backups/changed_records.jsonl](backups/changed_records.jsonl) preserves each removed record and the before/after versions of recovered records. Translation caches, checkpoint state, and changed campaign progress files were also backed up. The source responses were not overwritten with hand-authored answers.

`translate_prompts.py` and `apply_repairs.py` document the preparation steps. The application script is a one-time audited data migration and refuses to apply again after success; use the repair runner for the remaining inference work.
