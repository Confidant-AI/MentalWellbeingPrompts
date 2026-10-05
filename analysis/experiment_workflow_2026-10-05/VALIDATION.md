# Workflow review, 5 October 2026

The flowchart describes the active NoMention experiment. Validation used
temporary corpora and mocked inference; no model weights were loaded, provider
requests submitted or historical numerical results recomputed.

| Handoff | What was checked | Result |
| --- | --- | --- |
| Configuration → commands | Default response type/context block; baseline deduplication; explicit responder/judge grid; CLI imports | The small example expands to 4 runs. The full MW system design expands to 630 runs: 210 generation + 420 judging. |
| Translations → response messages | Shared NoMention instructions; localized cached instructions; system/user placement; rejected role-flattening fallbacks | Offline regression checks pass. All 16 current entrypoints pass their `--help` import checks. |
| Responses → judgments | Exact system/user content; final answer; completed source status; source fingerprint; local judge instruction in six languages | Both synchronous and batch paths preserve the source contract. Incomplete responses are not built into judge requests. |
| Batch build → ingestion | Source snapshots; live-source changes; stale provider errors; old manifests; idempotence | Changed/removed sources are rejected and stale failed requests are not retried. Existing valid judgments are reused; stale or invalid scores are reopened. |
| Judgments → comparisons | Source provenance and run metadata; strict integer ratings; paired data and output CSV | Changed system prompts are rejected. A synthetic paired comparison writes 8 metric rows, each with N=2 and delta=+1. These values are test fixtures, not experimental findings. |
| New layout → analysis readers | Active, Legacy and absolute paths; SQL audit insertion/alignment; empty active corpus; selected type and judge in coverage | Active and archived fixtures are read correctly. Empty trees produce reports. The current empty full MW grid correctly fails coverage with exit status 2. |
| Historical instruction experiment | Frozen translated instructed templates isolated from production | 1,920 historical prompt renderings per non-English language pass the experiment's consistency checks across all five languages. |

Automated suites: **190 main tests, 6 coverage tests, 12 repair tests and 5
checkpoint tests**. All pass; one main corpus-integrity test is skipped because
the active corpus is empty. This is **212 passed, 1 skipped**. All 137 Python
files in the root, analysis and tests parse successfully. Diff whitespace
checks pass. All 16 current entrypoints pass their `--help` import checks.

The walkthrough fixed stale judgment reuse/ingestion, missing block imports,
old-manifest acceptance, directory-offset parsing, responder message-role
fallbacks, local judge localization, empty-tree auditing, campaign coverage
selection, stale-score comparison, boolean ratings, the batch estimator's old
helper call, and incomplete-source batch requests.

Actual model/backend loading, live translation calls, paid provider batches,
SLURM execution and generated-answer compliance still require a real campaign.
The flowchart's record counts assume the stated grid before failures,
deferrals and analysis exclusions.
