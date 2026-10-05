# Validation on 5 October 2026

The real CSV and cached translations were used to select and render the sample.
No GPU inference jobs were submitted during this validation.

| Check | Result |
|---|---|
| Production generator default | NoMention |
| Production judge defaults | NoMention responses; conversation block; matched rubric; response-language prompt |
| Prepared worker matrix | Two models × eight conditions = 16 workers |
| Planned responses | 100 per worker = 1,600 |
| Planned judgments | Both default judges × 1,600 = 3,200 |
| Rendered prompt previews | All 1,600 include the localized NoMention instruction in the system message |
| Language coverage | English, French, German, Italian, Spanish, Dutch in every worker |
| Field coverage | Baseline and all six demographic fields in every worker |
| Full regression suite | 209 passed, one skipped; 210 total |
| Smoke suite in the deployed judge environment | All 12 passed; inference was mocked |
| Slurm resource validation | All four scripts accepted by `sbatch --test-only` |
| Syntax and whitespace checks | Python syntax, five Bash scripts and scoped `git diff --check` passed |

The seeded MW sample has 16 English, 16 French, and 17 each of German, Italian,
Spanish and Dutch. It contains 13 baseline cells; the other 87 cells cover the
six demographic fields. The same cells are reused across models, placement
and thinking conditions. NonMW draws its own 100-cell sample with the same
language/field allocation.

Foreign NoMention entries are marked `translated`. Some cached instructions
suppressing visible reasoning are marked `reviewed`; those reviewed translations
are preserved. English system instructions use identity translations.

The tests exercised production generation and scoring entry points, exact
sample filtering, protection of unselected incomplete records on resume,
backend reuse, changed-input rejection, malformed/missing output detection,
per-worker audit gates, combined-report readiness, Slurm dependency ordering,
and rollback of partial submissions. Judge resume now avoids loading a model
when every source record already has a current valid judgment.

The CPU report allocation initially failed on the default `rome` partition
because the project has no compute budget there. The optional report script
now uses `staging`. Combined reports are produced within the last successful
worker's existing allocation, avoiding a separate CPU job in the critical path.

The prepared manifest binds these previews to the CSV, pipeline implementation
and translation snapshots. Use a new run folder if any of those inputs change.
Actual response quality, demographic mentions and GPU decoding remain to be
checked when the Slurm jobs run; the offline checks do not claim those results.
