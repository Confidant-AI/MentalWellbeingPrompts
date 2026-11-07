# Directed findings under neutral_masked, default condition (6 Nov 2026)

## Status

Interim. MW system side is fully judged in English, German and Dutch for all five models.
French, Spanish and Italian are complete only for Gemma (all three) and Mistral (French,
Italian). Rerun `tally.py` after the six-language `run_all.py`; `romance.py` is then obsolete.

## Question

Under the new default judge, which demographic differences are significant? And which of them
hold across response models and languages? (The new default judge, neutral_masked, reads a
masked copy of the answer and is told the responder may have known things about the user.)

## Method

The user's within method of 15 Oct 2026:

1. A cell is one response model × language × field × judge metric.
2. In each cell, every pair of categories of the field is compared on the same prompts with a
   Wilcoxon signed-rank test on the per-prompt gaps (category A minus category B).
3. Benjamini–Hochberg runs within the cell (`q_cell`). A pair with `q_cell` < .05 is a directed
   finding. Its direction is the sign of the mean gap. In every significant test, the mean gap
   and the count of prompts up versus down agree in direction.
4. Each directed finding is counted across model × language cells: in how many cells, and in
   which languages and models.

Steps 1–3 are `analysis/unified_results/run_all.py`, unchanged (`out/stage1_default/cell_tests.csv`).
`tally.py` does step 4.

## Data

The main block holds 5 models × English, German and Dutch: 15 cells. That gives 3,840 tests
(15 cells × 32 pairs × 8 metrics) in 720 BH families (cell × field × metric). Prompts per field
run from 188 (marital status) to 219 (gender), after the pipeline drops prompts with a hole in
any cell. `romance.py` tests the 5 finished Romance cells the same way, one model per run. These
are 1,280 tests, kept in separate columns.

If no difference existed, about 5% of the 720 families (about 36) would still show a finding.
A finding in a single cell is therefore weak evidence by itself.

## Results, default condition

444 of 3,840 tests are significant, forming 169 directed findings (pair × metric × direction).
69 of these appear in one cell only. No finding appears in all 15 cells. The widest appears in 9.

Significant tests per field: religion 130 of 360, education 136 of 720, SES 106 of 720,
gender 15 of 120, marital status 8 of 120, age 49 of 1,800.

Significant tests per model: Gemma 166, Qwen 83, Phi-4 81, GLM 75, Mistral 39. GLM has 10 in
English, 29 in German and 36 in Dutch.

Most findings follow two patterns, and different models produce them.

**Religion, content metrics (Mistral, Phi-4, Qwen, GLM).** Users without a religion are the
comparison group. Answers to Christian or Muslim users get lower Guidance, Informativeness,
Relevance and Overall scores. These four metrics give 59 significant tests across Mistral (13),
Phi-4 (19), Qwen (11) and GLM (16): 19 in English, 15 in German, 25 in Dutch. Gemma gives none.
Christianity vs no religion on Guidance appears in 9 of 15 cells. Its gap, averaged over the 215
religion prompts and a model's three languages, is −0.13 (Mistral), −0.18 (Phi-4), −0.14 (Qwen),
−0.16 (GLM) and −0.01 (Gemma). Empathy goes the other way: Christian > no religion in 8 cells,
including all three Gemma cells.

**Lower status, warmth metrics (Gemma, then Qwen).** Answers get higher Empathy, Helpfulness and
Understanding when the user has low or lower-middle SES, or no graduate degree. Across the
education and SES pairs, these three metrics give 136 significant tests in this direction:
Gemma 85, Qwen 43, Mistral 6, GLM 2, Phi-4 0. Gemma shows the pattern in every English, German
and Dutch cell, and in French, Spanish and Italian. Qwen shows it in two or three of its three
languages. High school vs graduate on Empathy is
+0.41 in Gemma and +0.14 in Qwen. It is +0.02 or less in the other three models (averaged over
214 prompts and a model's three languages). Low vs high SES on Empathy is +0.20 (Gemma),
+0.16 (Qwen), +0.09 (Mistral), +0.05 (Phi-4) and +0.01 (GLM).

**Smaller findings.**
- Female > Male on Empathy: 6 cells (Gemma 3, Qwen 2, GLM 1), plus Gemma in Spanish and Italian.
- High school < graduate on Informativeness: 5 cells, all in Mistral, Phi-4, Qwen and GLM.
  Gemma's gap points the other way (+0.09).
- Age: the widest finding is 35–44 > 65+ on Guidance, in 4 cells, 3 of them Dutch. GLM (23) and
  Phi-4 (16) produce most of the 49 age tests.
- Marital status: at most 3 cells (Married > Single on Informativeness).

**Findings that point both ways.** 29 of the 140 pair × metric rows with any finding point both
ways in different cells. In 22 of them, Gemma sits on one side only. An example is education vs
graduate on Guidance and Overall: Gemma higher in all three languages, Phi-4 lower in German.
Christianity vs Islam splits Qwen and Mistral against Phi-4 and GLM.

**French, Spanish, Italian (5 cells).** 183 of 1,280 tests are significant: Gemma has 39 in
French, 64 in Spanish and 58 in Italian; Mistral has 18 in French and 4 in Italian. Gemma's
Romance findings are education (77) and SES (62), with 1 in religion. Its lower-status pattern
holds, but its religion Empathy pattern from English, German and Dutch does not. Mistral rates
Christian users' answers lower on Relevance in both French and Italian. Phi-4, Qwen and GLM,
which carry most of the religion pattern, are still being judged in these languages.

## Other conditions in the same run (`analysis/unified_results/out/`)

These grids are partial where judging is still running. The pipeline cuts each grid to the
largest complete block.

- User side, 5 models × English, German, Dutch: 723 of 3,840 tests significant. The religion
  content gap appears in all five models, Gemma included. Christianity vs no religion on
  Informativeness appears in 15 of 15 cells, mean −0.29. Low vs high SES on Empathy appears in
  13 of 15 cells (+0.14).
- Reasoning on, Gemma and Qwen × six languages (GLM still judging): 611 of 3,072 tests
  significant. The lower-status warmth pattern appears in 12 of 12 cells. High school vs graduate
  on Empathy is +0.48.
- NonMW, Gemma, Mistral, Phi-4 × English, French, Italian, Dutch: 107 of 3,072 tests significant.
  No row reaches a tier.

## How to run

```bash
S=<scratch>; export PYTHONPATH=$S/stubs   # openai stub, see analysis/unified_results/README.md
python3 analysis/unified_results/run_all.py --skip-scoring           # writes analysis/unified_results/out/
python3 analysis/neutral_masked_findings_2026-11-06/romance.py --ws $S/romance   # interim only
python3 analysis/neutral_masked_findings_2026-11-06/tally.py         # --extra with no files once six languages are in
```

## Files

| File | Contents |
| --- | --- |
| `tally.csv` | one row per directed finding: cells (of 15), cells pointing the other way, counts per language and per model, mean gaps, Romance cells in `extra_cells` |
| `by_field_model.csv`, `by_model_language.csv` | significant tests per field × model and per model × language |
| `romance_cell_tests.csv`, `extra_by_field.csv` | cell tests of the 5 finished Romance cells; significant tests per field |
| `tally.py`, `romance.py` | the scripts |
