# Analysis after the October layout change

The active experiment reads `Responses/`, `Judgments/` and `Evaluations/`.
Historical analyses and their saved results read the corresponding trees under
`Legacy/`. Saved numerical reports have not been recomputed as NoMention results.

See the [experiment workflow](experiment_workflow_2026-10-05/WORKFLOW.md) and
[flowchart](experiment_workflow_2026-10-05/workflow.svg) for current commands,
file contracts and expected output counts.

The [real-sample smoke test](smoke_test_2026-10-05/README.md) provides Slurm
scripts for 100 sampled cells per model/condition, two local responders, all
six languages and all eight MW/NonMW, system/user and thinking combinations.
Generation is audited before either default judge starts. Its outputs are
isolated in the smoke run folder.

The shared integrity audit can read either corpus. These commands write reports
only to the output directory supplied:

```bash
python analysis/data_audit_2026-09-10/audit.py . /tmp/mw-active-audit \
  --corpus active --response-type NoMention --judge-context-block conversation
python analysis/data_audit_2026-09-10/audit.py . /tmp/mw-legacy-audit \
  --corpus legacy --response-type Mention --judge-context-block disclosed
```

The coverage checker uses the current grid and has a selectable judge. Check
each judge separately; an incomplete or invalid grid exits with status 2:

```bash
python analysis/data_audit_2026-09-10/finalization/check_coverage.py \
  --corpus active --response-type NoMention --judge-model GPT-OSS-120B \
  --condition Default --check --output /tmp/mw-active-coverage.json
```

`--corpus legacy` defaults to Mention and the disclosed instrument. Archived
deferrals are read from `Legacy/MW_Batch_Runs/data_repairs.json`.

Readers use `MWPromptSets.parse_corpus_path` to locate the model, judge,
language, reasoning condition and placement. It supports relative, absolute
and Legacy paths. `judgment_files_for_response` locates related judgments
without crossing response types or mixing archived and active data. Reasoning
is stored under `reasoning/`; its requested level is record metadata.

The old repair campaigns describe archived targets. Their inspection helpers
can read the new Legacy layout, but generation and apply paths reject archived
targets. Create a current repair plan under `MW_Batch_Runs/` for active data.
The removed instructed judge block survives only as a frozen template inside
the September judge-instructions experiment; it is not a production option.

The workflow review uses temporary synthetic data and mocked inference. It
does not generate experiment responses, submit jobs or replace historical
results.
