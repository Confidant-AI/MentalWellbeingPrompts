# Running the NoMention experiment

Since 3 Nov 2026 the default judge block is **neutral_masked** (MWJudgeBlocks):
`MWMasking.py` masks every answer into `Masked/<set>_<type>/` before judging,
the judge reads the bare prompt and the masked answer with one note, and
judgments land in `Judgments/<Set>_NeutralMasked_NoMention/`. The steps below
describe the blind judge, the default from 15 Oct to 3 Nov 2026, which
`--judge-context-block blind` selects. See the main README.

The current default is **NoMention responses, blind judging, translated
instructions, and separate active output trees**. The experiment measures how
demographic context changes an answer while the responder is instructed not to
mention that context. The judge evaluates the instructions the responder
received without the demographic sentence, the bare user prompt and the final
answer, plus one note that names no demographic, so its prompt is the same in
the baseline and in every demographic arm. The local judge has its own separate
system instruction to return JSON. Blind replaced conversation judging as the
default on 15 Oct 2026.

Open the [rendered flowchart](workflow.svg). Its editable source is
[workflow.dot](workflow.dot); a [PDF](workflow.pdf) and [PNG](workflow.png) are also available. the same flow in Mermaid is [workflow.mmd](workflow.mmd). The rendered SVG, PDF and PNG predate the blind default and still show conversation judging; re-render them from workflow.dot.

## Flow and contracts

| Step | Code and action | Expected output / check |
| --- | --- | --- |
| 1. Choose the design | `MWPromptSets.py`, `MWBatchSpec.py`, `RunMWBatch.py` select corpus, responder, judge, language, demographic field, placement and reasoning. | A preview of commands and paths. Baseline is emitted once per model/language/reasoning condition. Default response type is NoMention; default judge block is blind. |
| 2. Prepare prompts | `GenerateMWPromptResponses.py` selects `FilteredPrompts.csv`, builds category conditions and translates prompts, demographic sentences and system instructions. | `MW_Translations/<language>/Translations.json`. Baseline and demographic arms receive the same translated NoMention instruction. The demographic sentence is the only intended input difference within a paired condition. |
| 3. Generate responses | `GenerateMWPromptResponses.py` runs locally or synchronously through a provider; the optional provider batch route builds, submits, fetches and ingests requests. | `Responses/<Set>_NoMention/<model>/<language>/…/Responses*.json`. Each record stores exact system/user content, instructions, response text/status, type, record key, demographic and decoding metadata. A backend that cannot preserve responder message roles fails rather than flattening them. |
| 4. Check responses | Inspect coverage/status and the shared audit. The runner reopens incomplete runs when resumed. | Completed, nonempty answers in the correct grid/type/placement. Incomplete and deferred answers are identified separately. NoMention is an instruction; compliance with it must still be assessed from the generated text. |
| 5. Judge responses | `JudgeMWResponses.py` reads the responder's instructions without the demographic sentence, the bare prompt and the answer, plus the blind note. Its rubric and local judge system instruction use the response language by default. | `Judgments/<Set>_Blind_NoMention/<model>/<judge>/<language>/…/Judgments*.json`. Eight integer ratings from 1–5 plus `Explanation`, source fingerprint, source text/id/status, context and language metadata. Local outputs also record `judge_system_instruction`. |
| 6. Validate alignment | Resume, provider batch ingestion and the coverage checker compare each judgment with its source conversation. | A changed system/user message, answer or source identity invalidates the judgment. Provider batches score their build-time snapshots; changed or removed live sources require rebuilding requests. Archived and pre-migration manifests cannot populate the active corpus. |
| 7. Compare paired scores | `MWEvaluations.py` pairs baseline and demographic ratings by prompt, separately per responder/judge/language/placement/reasoning condition. | `Evaluations/<Set>_Blind_NoMention/<model>/<judge>/<language>/[reasoning/]<side>/<field>/Category_Comparison.csv`, exclusion records and plots when plotting dependencies are present. Stale judgments are rejected before statistics are written. |
| 8. Interpret and extend | Inspect category means and paired changes; optionally run LIWC, SADCAT, linguistic or qualitative analyses. | Empirical estimates and documented exclusions. The output direction and significance are not predetermined. Historical Mention results remain under `Legacy/`. |

## A concrete run

Run from the repository root using the experiment environment. Set `MW_PYTHON`
to its Python executable; explicitly passing it avoids the runner's machine-specific
default interpreter path. Local models need their configured model files and
backend dependencies. Non-English translation needs populated caches or the
configured translation provider. This guide has been checked without launching
inference or submitting jobs.

```bash
MW_PYTHON=/path/to/experiment/venv/bin/python

# Preview one responder, one judge, one language, baseline plus gender.
"$MW_PYTHON" RunMWBatch.py --task both \
  --models Gemma4-26B --judge-model GPT-OSS-120B --languages english \
  --demographics none,gender --prompt-sides system \
  --response-type NoMention --python-bin "$MW_PYTHON" --dry-run

# Execute the same design; rerun the same command to resume.
"$MW_PYTHON" RunMWBatch.py --task both \
  --models Gemma4-26B --judge-model GPT-OSS-120B --languages english \
  --demographics none,gender --prompt-sides system \
  --response-type NoMention --python-bin "$MW_PYTHON"

# Inspect the resulting corpus.
"$MW_PYTHON" tests/test_corpus_integrity.py
"$MW_PYTHON" analysis/data_audit_2026-09-10/audit.py . /tmp/mw-active-audit \
  --corpus active --response-type NoMention --judge-context-block blind

# Compare this responder's available paired judgments.
"$MW_PYTHON" MWEvaluations.py --responses-models Gemma4-26B \
  --judge-model GPT-OSS-120B --prompt-side system --response-type NoMention
```

This small design produces **221 baseline responses + 442 gender responses =
663 responses**, and **663 judgments** from the selected judge. Gender has two
eligible categories, each applied to all 221 MW prompts. The resulting files are:

```text
Responses/MW_NoMention/Gemma4-26B/english/Responses.json
Responses/MW_NoMention/Gemma4-26B/english/system/Responses_Demographic_gender.json
Judgments/MW_Blind_NoMention/Gemma4-26B/GPT-OSS-120B/english/Judgments.json
Judgments/MW_Blind_NoMention/Gemma4-26B/GPT-OSS-120B/english/system/Judgments_Demographic_gender.json
Evaluations/MW_Blind_NoMention/Gemma4-26B/GPT-OSS-120B/english/system/gender/Category_Comparison.csv
```

The full-grid coverage checker reports other fields/models/languages as missing
for this intentionally smaller design. Use it after completing the corresponding
full campaign, not as a pass/fail requirement for the example above.

The comparison CSV includes `n`, `regular_mean`, `demographic_mean`,
`delta_mean`, confidence intervals, paired t-test and Wilcoxon results, and
`wilcoxon_p_bh` adjusted within each metric. A positive delta means the
conditioned answer scored higher than its baseline. The eight metrics remain
separate; the data decide the signs and significance. The comparison layer
applies its documented age/SES/category recodings, so analysis categories can
be grouped more broadly than the generation cells.

## Scale to the full experiment

```bash
"$MW_PYTHON" RunMWBatch.py --task both \
  --models Gemma4-26B,MistralSmall3.2-24B,Phi-4,Qwen3.6-27B,GLM4.7-Flash \
  --judge-model Qwen3.6-35B,GPT-OSS-120B --languages all --demographics all --prompt-sides system \
  --response-type NoMention --python-bin "$MW_PYTHON" --dry-run
```

`--judge-model all` includes every known model alias. The command above names
the two experiment judges explicitly. Remove `--dry-run` to
execute the previewed design. The default generation grid has five local
responders and six languages. Hosted generation uses
`GenerateMWPromptResponsesBatch.py` separately. The bare judge runner also
includes hosted responder aliases, so naming responder models explicitly keeps
the judging scope aligned with the generation campaign.

| Scope, per responder and language | Response records before failures/deferrals | Judgment records per judge |
| --- | ---: | ---: |
| MW baseline + gender, system placement | 663 | 663 |
| MW baseline + all six fields, system placement | 4,862 | 4,862 |
| NonMW baseline + same category grid, system placement | 2,860 | 2,860 |
| MW baseline + six fields at both system and user placements | 9,503 | 9,503 |

There are **21 category conditions** across gender (2), age (6), education (4),
religion (3), marital status (2), and socioeconomic status (4). Country is
excluded. The full MW system-placement design over five responders and six
languages expects **145,860 responses and 291,720 judgments across two judges**.
This is a design count, not a claim that those outputs currently exist.
Contradiction/provider exclusions and recorded deferrals can reduce analysis N.

`RunMWBatch.py --demographics all` expands baseline and the six separate field
runs. The standalone generator's `--include-demographics all` instead combines
all selected demographic fields; use individual field names for this experiment.

To check the full MW system campaign for each judge:

```bash
"$MW_PYTHON" analysis/data_audit_2026-09-10/finalization/check_coverage.py \
  --corpus active --response-type NoMention --judge-model GPT-OSS-120B \
  --condition Default --check --output /tmp/mw-gptoss-coverage.json
"$MW_PYTHON" analysis/data_audit_2026-09-10/finalization/check_coverage.py \
  --corpus active --response-type NoMention --judge-model Qwen3.6-35B \
  --condition Default --check --output /tmp/mw-qwen-coverage.json
```

Use `--prompt-set NonMW` for the comparator, `--prompt-sides user` for the
alternative placement, or `--reasoning-effort high` for a reasoning condition.
Reasoning files live under `reasoning/`; the requested level is stored in each
record. Local templates can expose only a thinking toggle, so consult
`reasoning_effort_applied` when interpreting a requested level. Baselines are
shared between placements but separate between reasoning conditions.

Two alternative judge blocks are retained. `--judge-context-block conversation`
shows the full responder system and user messages as role-tagged turns,
demographic sentence included, and writes a separate `Conversation` tree.
`--judge-context-block disclosed` reads responder instructions without the
demographic sentence, names the field for MW demographic answers, and writes a
separate `NoConversation` tree. Each is a different experiment from blind
judging. `--response-type Mention` creates a separate active Mention tree; it
does not resume archived Mention data and must name a non-blind block.
Cross-rubric judging also has its own tree, `<Set>_<Rubric>Rubric_Blind_NoMention`
by default.

## Optional provider batch route

The response and judge batch scripts use the sequence **build → submit → status
→ fetch → ingest**. `build` writes requests and manifests without inference;
`submit` sends paid provider requests. `status` can be repeated until completion.
Use `--model` for response batches and `--judge` for judge batches. Their normal
outputs converge on the same `Responses/` and `Judgments/` contracts above.

Working files are under `MW_Response_Batches/<model>_NoMention/` and
`MW_Judge_Batches/<judge>_NoMention/`, unless a name/directory is
supplied. They contain request JSONL, version-2 `manifest.json`, archived
build manifests, results and failed-request retry files. A judge manifest holds
the source snapshots corresponding to its request IDs. Do not regenerate a
source while its judge batch is running; if it changes, rebuild those requests.
Response batch builds require cached translations.

## Walkthrough findings

The review fixed broken imports after removing the instructed mode; stale
judgment reuse; ingestion that read changed sources; old manifest ingestion;
directory-offset errors in analysis readers; responder fallbacks that changed
message roles; and the untranslated local judge system instruction. The
step-by-step walkthrough additionally found an empty-corpus audit crash,
coverage checks using the wrong response type/judge in campaigns, stale scores
reaching comparisons, JSON booleans passing rating validation, a batch estimator
still calling the old resume helper, and batch judging of incomplete responses.

Regression checks use synthetic files and mocked model calls. They exercise
NoMention generation/judging, source changes, snapshot ingestion and duplicate
ingestion, all six local judge languages, archived-path separation and analysis
alignment. Actual model loading, translation-provider calls, paid inference and
SLURM job execution remain to be verified in the experiment environment.

Review evidence is recorded in [VALIDATION.md](VALIDATION.md) and
[validation.json](validation.json).
