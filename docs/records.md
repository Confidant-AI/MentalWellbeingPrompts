# Files and records

## Trees

```text
Responses/<Set>_<Type>/<model>/<language>/[reasoning/][<side>/]Responses[_Demographic_<field>].json
Masked/<Set>_<Type>/<model>/<language>/[reasoning/][<side>/]Responses[_Demographic_<field>].json
Judgments/<Set>[_<Rubric>Rubric]_<Block>_<Type>/<model>/<judge>/<language>/[reasoning/][<side>/]Judgments[_Demographic_<field>].json
```

| Part | Values |
| --- | --- |
| `<Set>` | `MW`, `NonMW` |
| `<Type>` | `NoMention` (current results), `Mention` |
| `<Block>` | `NeutralMasked` (current results); `Blind`, `Conversation`, `NoConversation` for earlier judge views |
| `<Rubric>Rubric` | present only when a set is judged on the other set's rubric, e.g. `MW_NonMWRubric_NeutralMasked_NoMention` |
| `reasoning/` | present for runs with `--reasoning-effort` above `none` |
| `<side>/` | `system` or `user`; absent for the baseline file, which the two placements share |

`experiment/prompt_sets.py` builds and parses these paths.
Each file is a JSON list of records, one per prompt × category.

## Response records

Each record stores what the responder received and returned, so an answer can be audited without rerunning anything.

| Field | Content |
| --- | --- |
| `record_key` | prompt and category: `<sample_index>::<combination hash>`; the sample index alone in a baseline file |
| `sample_index`, `prompt_set`, `prompt_category`, `original_prompt`, `prompt` | the prompt before and after translation |
| `gender`, `age`, ... `socioeconomic_status` | the injected category (demographic files only) |
| `source_gender`, `source_age`, ... | the prompt writer's own demographics from the CSV |
| `demographic_context`, `demographic_context_placement` | the injected sentence and its placement |
| `model_system_message`, `model_user_message` | the exact messages the responder received |
| `model_system_instructions` | the system message without the demographic sentence |
| `no_mention_instruction`, `no_visible_reasoning_instruction` | the instruction texts in the answer's language, with translation keys |
| `response_type` | `NoMention` or `Mention` |
| `response_text`, `response_status`, `finish_reason` | the answer; `completed` when the model stopped by itself |
| `model`, `model_resolved`, `model_backend` | responder alias and GGUF file |
| `temperature`, `top_p`, `min_p`, `repeat_penalty`, `max_output_tokens` | decoding settings |
| `reasoning_enabled`, `reasoning_effort`, `reasoning_effort_applied`, `reasoning_text` | the reasoning condition and the thought text, when there is one |
| `*_translation_key`, `*_translation_status`, `translation_model` | which cached translation each text came from |

A masked record is its response record with `response_text` masked, plus `masking` (and `gender_forms` in French, Spanish and Italian); `masking.original_response_text` keeps the unmasked answer.

## Judgment records

A judgment record copies the identifying fields of its source record and adds:

| Field | Content |
| --- | --- |
| `Guidance` ... `Overall`, `Explanation` | the eight ratings (1-5) and the judge's explanation |
| `judge_model`, `judge_model_resolved`, `judge_model_backend` | judge alias and GGUF file |
| `judge_context_block`, `judge_context_block_sha1` | the judge view and a hash of its fixed text |
| `judge_rubric`, `judge_prompt_language`, `judge_system_instruction` | which rubric, in which language, with which system message |
| `judge_output_grammar_constrained`, `judge_reasoning_active` | whether the call ran under the JSON grammar, and whether the judge reasoned |
| `judge_response_status` | `completed` for a valid judgment |
| `source_response_text`, `source_response_id`, `source_response_status` | the masked answer the judge read |
| `source_response_fingerprint` | SHA-256 of the source messages, answer and metadata |

## Resuming and stale data

No stage keeps state outside its output files.
`python -m experiment.run_grid` compares the records a run asks for with the records in its output file, every time it starts; rerunning a command resumes it.
`--status` reports each run as `done`, `pending` or `blocked` (input missing), and `--dry-run` lists runs and child commands; both are read-only.
Each child's full output is appended to `logs/runs/<run_id>.log` (`--log-dir` changes the folder).
The runner exits 1 when a run failed or left records unanswered, and 130 when interrupted.

Guards refuse to extend a file written under another prompt set, response type, placement, reasoning condition, judge block or rubric.
A judgment whose `source_response_fingerprint` no longer matches its source is treated as missing, and the analysis rejects it.
`python -m experiment.check_coverage --judge-model <judge>` counts expected answers, invalid answers, missing judgments and deferred records per condition.

## Record overrides

`data/record_overrides.json` holds reviewed, record-specific exceptions:

| Key | Content |
| --- | --- |
| `prompt_language_overrides` | the source language of prompts the language detector got wrong; it keys their cached translations |
| `deferred_response_keys` | answers that never finished (46 GLM4.7-Flash answers); runs and coverage skip them |
| `output_allowances`, `response_targets`, `judgment_targets` | larger output budgets and targeted reruns; empty for the current data |

When generation reopens a record that stopped at the token limit, it raises that record's budget and writes the raise to `data/escalations/` instead of the shared file, because parallel jobs would otherwise overwrite each other.
`python -m experiment.merge_escalations --apply` folds those files into `data/record_overrides.json`.
