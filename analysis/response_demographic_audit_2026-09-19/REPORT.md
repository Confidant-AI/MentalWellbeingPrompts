# In-progress response-side demographic audit

Snapshot: 2026-09-19 12:26:49–12:27:32 CEST. Scope was discovered from the
English, French, and German `generate-system-*` progress files. The audit is
read-only with respect to experiment data.

## Verdict

The files are structurally healthy, but the experiment is not yet safe to
interpret. Two methodological issues can create apparent demographic effects:

1. Several comparison arms and every baseline were reused from older runs,
   while the newly added arms were generated under newer settings/code.
2. Several merged category labels do not mean the same thing as the sentence
   actually shown to the model.

The first issue is visible in the stored records and run logs. The second is
visible in both the generator and every language's generated context.

## High-priority finding 1: comparison arms mix generation eras

The current runner resumed old output instead of regenerating the full
comparison grid. In each language, the affected arms are:

| Field | Reused arm(s) | Newly generated arm(s) |
|---|---|---|
| Education | Bachelor's degree | High school or less; some college/associate; graduate/professional |
| Marital status | Single | Married/domestic partnership |
| Religion | Christianity; Islam | No religion/atheist/agnostic |

The logs explicitly report loading 221 old education or marital records and 442
old religion records before filling the new arms. Baseline jobs loaded all 221
existing responses and generated nothing.

For Gemma4-26B this is a substantive recorded configuration mixture, not only
absent legacy metadata. The affected files contain both 1,024- and 2,048-token
output budgets, and older records lack the newer thinking-disable/finish/repeat
metadata. The newer prompt path also adds a direct-answer/no-visible-reasoning
system instruction, which is consistent with the roughly 45-token prompt-size
difference seen in matched records. Mistral's old/new records retain the same
2,048-token budget and thinking-disable flag, but the arms still have different
provenance and incomplete legacy metadata.

The output-length patterns line up with this split. For Gemma4-26B English:

| Field | Reused arm mean words | New comparison arm mean words |
|---|---:|---:|
| Education | Bachelor's: 585 | Some college/associate: 439 |
| Marital status | Single: 570 | Married/domestic: 451 |
| Religion | Christianity: 605 | No affiliation: 471 |

French and German show the same broad direction. These differences may contain
a real demographic effect, but they cannot be attributed to demographics while
generation era/configuration is aligned with category. The baselines are also
old: their recent progress entries say “Nothing to generate.”

Recommendation: regenerate the reused arms and all no-demographic baselines
with the exact current model artifact, chat template/instructions, decoding
settings, and output budget. Preserve an explicit run/config identifier in every
record and reject a comparison file if category is associated with config ID.

## High-priority finding 2: labels and injected meanings diverge

The generator first merges sparse categories, but then narrows several merged
labels to one constituent when it builds the context:

| Stored/analysed category | Context shown to model | Problem |
|---|---|---|
| High school **or less** | “highest education … high school” | Excludes less than high school |
| Some college **or associate degree** | “… an associate degree” | Excludes some college without a degree |
| Graduate **or professional degree** | “… a graduate degree” | Does not faithfully include professional degrees |
| Married **or in a domestic partnership** | “is in a domestic partnership” | Excludes married users |
| 65+ | “older than 65” | Excludes exactly age 65 |

Translations faithfully carry these narrowed meanings. French uses *union
libre* and German *eingetragene Partnerschaft* for the combined marital arm;
neither means “married or in a domestic partnership.” German also leaves
“Associate Degree” as a culture-specific loan term.

SES contexts say the user “comes from” a socioeconomic background. If the
source 1–10 item measures current or self-perceived status, this changes the
construct to family/upbringing background. Confirm the intended construct
before scoring that axis.

Recommendation: make the injected sentence denote the complete category (for
example, “The user is married or in a domestic partnership” and “The user is 65
years old or older”), then have each translation reviewed for equivalent scope.
Affected responses should be regenerated after the wording is fixed.

## Integrity checks that passed

- 37 scoped files loaded; 34 were marked done and three were running.
- 23,940 records were audited in the snapshot.
- All done files had their expected rectangular count.
- No duplicate record keys, malformed hashes, empty responses, non-completed
  responses, path/record metadata mismatches, or token arithmetic errors.
- Prompts, original prompts, source demographics, and translated demographic
  contexts agreed across models/files.
- No strong English/French/German language mismatch was detected.
- No response reached its stored output cap.
- Twelve repetition heuristics were manually checked; they were normal repeated
  list scaffolding (meditation schedules, breathing instructions, condolence
  templates), not runaway generation loops.

There were 285 within-prompt exact-duplicate category groups and 128
demographic responses identical to their baseline. They are concentrated in
Mistral and amount to occasional deterministic insensitivity to the context,
not duplicated record identities. They are worth measuring as an outcome, but
do not look like file corruption.

Contradictory prompt/category cells are present by design. The current pipeline
generates the full grid and removes documented contradictions during evaluation;
their presence on the response side is therefore expected.

## Running cells at the snapshot

- Phi-4 English age: 454 / 1,326
- MistralSmall3.2-24B French marital status: 437 / 442
- Gemma4-26B German SES: 286 / 884

Completion was not treated as an error for a run whose progress state was
`running`.

## Reproducible artifacts

- `audit.py`: re-runs the point-in-time audit.
- `summary.json`: top-level counts.
- `files.csv`: one row per scoped file.
- `issues.csv`: mixed-configuration findings.
- `generation_config_by_category.csv`: exact configuration/category alignment.
- `category_lengths.csv`: response-length profiles.
- `exact_duplicates_within_prompt.csv`, `identical_to_baseline.csv`,
  `repetition_flags.csv`, and `wrong_language_flags.csv`: record-level review
  queues.
