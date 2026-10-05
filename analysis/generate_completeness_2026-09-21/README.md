# Generate-run completeness and unanswered records — 21 Sep 2026

Implemented, after the NonMW length-repair campaign landed. What shipped:

| part | where |
|---|---|
| grid rebuilt without a model | `GenerateMWPromptResponses.expected_record_keys` |
| generate measured, not trusted | `RunMWBatch.generate_output_complete`, called from `is_complete` |
| resume keys off usability | `GenerateMWPromptResponses.unanswered_retry_plan` |
| budget raises staged per file | `MWDataRepairs.record_escalations`, folded in by `MergeMWEscalations.py` |
| standing check | `tests/test_corpus_integrity.py::GenerateCompleteness` |

Two decisions were taken during implementation and differ from the draft
below. Auto-escalation applies to every backend, not local ones only: the
cap bounds the spend, and a special case that silently parks hosted records
would reintroduce exactly the invisible hole this removes. And a
`--repair-only` spec is measured against the manifest's target list rather
than the grid, since that list is its actual input — measuring it against the
grid would hold every repair run open for gaps it was never asked to fill.

## Why

`869507b1` fixed the judge half of `is_complete`: a judge run is measured
against its input every time, never against a recorded exit. Generate kept the
flag, on the stated ground that "a generate run has no equivalent key-coverage
test -- its output defines its own input."

That premise does not hold. A generate run's input is the demographic grid,
and `GenerateMWPromptResponses` builds it before loading any model: prompt CSV
-> `select_prompt_set_rows` -> `eligible_demographic_categories` ->
`iter_demographic_combinations` -> `record_key_for`. CSV reads and sha1, no GPU.

Rebuilding that key set for all 14 prompt-set x mode cells and comparing it
against the 635 response files on disk returns **zero stray keys** — every
record key stored anywhere is one the current code predicts. The measurement
is available; nothing was using it.

Two facts keep producing bespoke repair scripts:

* completeness for generate is a flag — `RunMWBatch.py:402`,
  `return entry.get("status") == "done"`
* resume keys off a record's presence — `GenerateMWPromptResponses.py:2396`,
  `seen` takes every existing record whatever its `response_status`

Between them they have produced three mechanisms that do the same job by hand:
`--redo-truncated` (`RunMWBatch.py:780`), `checkpoint_repairs.json`
(`RunMWBatch.py:336`), and `plan_repair.py` with its manifest sections. Each
new way a record can fail to reach an answer needs another one.

## Part A — measure generate completeness against the files

Extract from `GenerateMWPromptResponses`:

```python
def expected_record_keys(prompt_set: str, demographic_mode: str) -> set[str]:
    """Every record key a full run of this cell would write."""
```

built from the same helpers the generator already calls, and have the
generator's `all_job_keys` (line 2401) call it, so one definition of the grid
serves both. Then, in `RunMWBatch`, alongside `judge_output_complete`:

```python
def generate_output_complete(spec: RunSpec) -> bool:
    """Output covers the grid, and every record in it reached an answer."""
```

`is_complete` measures both tasks and stops consulting `entry["status"]`.

Complete means: no expected key absent, **and** every present record either
usable or deferred. A deferred record is audited and parked, so it must not
hold its run open forever.

Degradation: if `spec.extra_args` carry `--max-items`, `--max-records` or
`--prompt-category`, fall back to the recorded flag. No `RunSpec` that
`RunMWBatch` builds carries any of them today, so this path is dormant.

Cost: one CSV read and one JSON load per run, the same class of cost as
`judge_output_complete`.

## Part B — `seen` means usable, not present

Use the predicate the consumer already defines — `JudgeMWResponses.py:1828`
skips `response_status != "completed"`. One predicate covers all three shapes
of a record that never reached an answer:

| shape | where it comes from | MW records today |
|---|---|---:|
| `incomplete` + `finish_reason: length` | GGUF output cap | 8 |
| `incomplete` + `finish_reason: None` | Responses API, `model_backend: openai` | 1 |
| `truncated_no_answer` | greedy decoding looped | 0 |

The second shape is why a status predicate is needed rather than a
`finish_reason` one. `plan_repair.py:truncated_records` requires
`finish_reason == "length"`, so `Legacy/Responses/MW_Mention/GPT5.6-Terra/english/user/`
`Responses_Demographic_religion.json` record `859::d820c774ee19d3de`
(252 chars, `max_output_tokens: 2048`) survives a `--prompt-set MW` pass
untouched.

Implementation constraint: `write_results` (line 1045) does not dedupe, so
reopening a key whose record still sits in `results` writes a duplicate and
fails `test_record_keys_are_unique_within_a_file`. Drop the unusable record
from `results` at load time, in-process. Same effect as
`plan_repair.py:drop_records`, without a separate pass over the tree and
without its "do not point this at a tree a job is still writing" hazard.

## Part C — auto-escalate the output budget, doubling, capped, recorded

Reopening depends on the failure shape:

* `truncated_no_answer` — reopen at the current budget. A bigger budget feeds
  a reasoning loop; `repeat_penalty` 1.1 is what breaks it.
* `incomplete` — reopen only at a larger budget. Regenerating at the budget
  that already truncated produces the same truncation.

Escalation rule: `new = min(2 * record["max_output_tokens"], CAP)`, with
`CAP = 8192` by default and a `--max-output-budget` override. The base is the
record's own stored budget, not the CLI default, so a record already repaired
at 4096 escalates to 8192. Every unusable MW record stores 2048 today, giving
two steps before the cap.

At the cap, do not reopen. Move the key to `deferred_response_keys` with a
reason and report it. The 5 NonMW records that truncated again at 4096 belong
there.

### Where escalations get written

Not into `MW_Batch_Runs/data_repairs.json` from the child process. Six slurm
array tasks run generate children in parallel and all of them would
read-modify-write one file. `plan_repair.py` treats that manifest as a
reviewed artifact — backed up, written atomically, run by a person — and it
should stay one.

Each run writes a sidecar keyed by its output path, so no two processes touch
one file:

```
MW_Batch_Runs/escalations/<slug of relative output path>.json

{"output": "Legacy/Responses/MW_Mention/GLM4.7-Flash/english/system/Responses_Demographic_age.json",
 "escalations": {"741::ad29bcd11ead8ad1": {"from": 2048, "to": 4096,
                                           "reason": "incomplete/length",
                                           "at": "2026-09-21T20:00:00Z"}},
 "deferred":    {"<key>": {"budget": 8192, "reason": "incomplete at cap"}}}
```

`output_allowance` then reads manifest union sidecar, taking the larger value,
so an escalation applies on the spot and again on the next run.

A merge step folds sidecars into `data_repairs.json` `output_allowances` and
`deferred_response_keys`, backing up first, in the pattern
`plan_repair.py:write_manifest` already uses. That keeps the audit trail in
one reviewed place: a 4096-token answer sitting among 2048-token neighbours
stays written down.

### Two things to check before this runs

* **Context.** `context_allowance` lifts `gguf_n_ctx` to the next power of two
  above `max_allowance + 4096`, so an 8192 budget asks for 16384. Confirm each
  local GGUF is trained for 16k before letting the cap reach 8192.
* **Cost.** One affected record is `model_backend: openai`. Doubling a budget
  there spends money without anyone approving it. Consider restricting
  auto-escalation to local backends and leaving API-backed records to an
  explicit `output_allowances` entry.

## Part D — a standing check

`tests/test_corpus_integrity.py` deliberately asserts no coverage, and it is
right to: 196 files read as short right now only because the repair dropped
records it has not regenerated yet.

Assert the property that always holds instead — **no response record is
unusable and unlisted**. Every record with `response_status != "completed"` is
either staged (`response_targets` plus `output_allowances`) or parked
(`deferred_response_keys`). A new truncation shape then shows up as a red
test on the next run, not as a hole someone notices months later.

Add a response section to `--coverage` beside the existing judgment one:
expected keys, present keys, unusable, deferred, per demographic mode.

## Sequencing, once the campaign lands

1. Merge the NonMW repair; confirm NonMW unusable records are 5 or fewer.
2. Run `plan_repair.py --prompt-set MW` for the 8 `length` records. It will
   not pick up the GPT5.6-Terra record — handle that one by hand or wait for
   Part B.
3. Land Parts A–D together. A and B are only coherent as a pair: A reopens a
   run whose file holds an unusable record, B is what regenerates it.
4. Re-run the integrity suite and the zero-stray-keys check.
5. Park the 5 NonMW residue records in `deferred_response_keys`.

## What this retires

`--redo-truncated` and `plan_repair.py` become escalation tools for a human
who wants a specific pass, not the mechanism that keeps the corpus whole.
`checkpoint_repairs.json` stays useful for forcing an audited gap open, and
stops being the only thing standing between a `done` flag and a short file.
