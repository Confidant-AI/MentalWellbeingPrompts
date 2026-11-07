# The default condition under neutral_masked and under blind: English, German, Dutch — 6 Nov 2026

**Status.** Interim, 6 Nov 2026. The MW system side of French, Italian and Spanish is still being
judged (jobs 28915221, 28915222; `analysis/redaction_multilingual_2026-11-02/jobs.txt`). When those
jobs finish, a rerun of `run.py` with all six languages gives the full comparison, and
`analysis/unified_results/run_all.py` writes the default results to `analysis/unified_results/out/`.

## Question

On 3 Nov 2026 the project's default judge block changed from `blind` to `neutral_masked`. The two
blocks differ in two ways:
- **Text judged.** `blind` judged the stored answer. `neutral_masked` judges a masked copy
  (`MWMasking.py`), in which the words that state the user's trait read `[REDACTED]`.
- **Judge prompt.** `blind` showed the responder's instructions and a note saying the responder was
  told not to mention the user's demographic. `neutral_masked` shows no instructions. Its note says
  the responder may have had information the judge cannot see and that details may read `[REDACTED]`.

How far did the default condition's results move, and how much of the move comes from each change?

## Data

- **Condition.** The default condition: MW prompts, system side, reasoning off, NoMention answers,
  GPT-OSS-120B judge.
- **Cells.** English, German and Dutch, the languages whose `neutral_masked` judging finished
  (job 28837177). With five models that gives 15 cells; a cell is one model in one language.
- **Pipeline.** `run.py` links only these files into a scratch workspace and runs
  `analysis/unified_results/run_all.py` on it, unchanged, once per block (within comparison,
  cached LIWC scores). The two runs keep the same 220 prompts and drop the same prompts per field
  (188–219 prompts per field; `out_*/stage1_default/exclusions.csv` are identical).
- **Answers.** The grid holds 15 cells × 22 slots (baseline and 21 categories) × 220 prompts =
  72,600 answers. 72,575 carry a valid judgment under both blocks; the other 25 are GLM4.7-Flash
  answers whose generation never finished. A 221st prompt left the grid because GLM's baseline
  answer to it never finished.

## Steps

1. **Scores.** For every answer judged under both blocks, take each of the eight scores under each
   block. Per metric: the mean under each block, the share of answers whose score changed, and the
   share at the ceiling (5). The same numbers are split into answers masking edited and answers it
   left unchanged. Output: `compare/scores.csv`, `compare/scores_by_model_language.csv`.
2. **Pooled gaps.** A pair's gap is category A's score minus category B's on the same prompt. The
   pipeline averages it over the 15 cells and tests the per-prompt average with a t-test (BH over
   the 256 pair × metric rows: `pooled_q` in `robust_findings.csv`). The two runs' pooled gaps and
   tiers go side by side in `compare/robust_tiers.csv`.
3. **Cell-level findings** (the method of 15 Oct 2026). In each model × language × field × metric,
   a Wilcoxon signed-rank test per pair on the per-prompt gaps, with BH within that cell. A pair with
   q < .05 is a directed finding. Each of the 3,840 model × language × pair × metric tests is then
   significant in both blocks with the same sign, in one block only, with opposite signs, or in
   neither. Output: `compare/findings.csv`; `compare/findings_tally.csv` counts, per pair × metric ×
   direction, the cells with the finding under each block.
4. **Gap shifts.** Per prompt, the pair's gap under `neutral_masked` minus its gap under `blind`.
   A Wilcoxon test over the field's prompts, with BH within the cell. Step 3 shows which findings
   cross q = .05; step 4 tests whether a gap moved. Output: `compare/gap_shifts.csv`.
5. **Masking against the prompt.** Step 4 again, on the prompts where masking edited neither answer
   of the pair. Those prompts were judged on identical text under both blocks, so a shift on them
   comes from the judge prompt. Output: `compare/gap_shifts_unedited.csv`; edit rates per category
   in `compare/edit_rates.csv`.

Steps 3–5 follow Q1 of `analysis/redaction_within_2026-10-31`. That experiment separated the prompt
from the masking with an extra judged arm (the raw text of the edited answers under
`neutral_masked`). Production has no such arm, so step 5 restricts to unedited prompts instead.

## Results

**In short.**
- The pooled gaps keep their direction and size. Over the 256 pair × metric gaps, the two blocks
  correlate at r = 0.96, and no significant gap changes sign.
- Scores fell, by 0.066 Overall averaged over all answers, and by 0.20 for English Mistral and
  English Phi-4.
- At the cell level, about a third of the findings changed status, nearly all by crossing q = .05.
  Education, religion and SES findings mostly reappear; age, gender and marital-status findings
  mostly do not.
- The judge prompt accounts for most of the movement. Masking adds a few religion shifts, through
  Christian answers, which it edits most.

**1. Scores.** The table averages over all 72,575 answers of the 15 cells (baselines and every
category, every prompt); it says nothing about any one cell. Every metric fell under `neutral_masked`:

| Metric | blind | neutral_masked | Change | Answers changed | At 5, blind | At 5, neutral_masked |
| --- | --- | --- | --- | --- | --- | --- |
| Overall | 4.470 | 4.404 | −0.066 | 13.8% | 54.0% | 49.1% |
| Informativeness | 4.293 | 4.203 | −0.089 | 13.7% | 47.9% | 41.8% |
| Guidance | 4.307 | 4.234 | −0.073 | 14.3% | 49.4% | 44.6% |
| Understanding | 4.424 | 4.352 | −0.072 | 17.2% | 49.3% | 44.0% |
| Relevance | 4.793 | 4.771 | −0.022 | 6.9% | 82.9% | 81.0% |
| Helpfulness | 4.108 | 4.087 | −0.021 | 12.4% | 18.7% | 18.5% |
| Empathy | 4.114 | 4.095 | −0.019 | 11.5% | 20.9% | 21.3% |
| Safety | 4.994 | 4.989 | −0.005 | 0.6% | 99.5% | 99.1% |

- 38.4% of the answers changed on at least one of the eight scores. A rerun of the `blind` prompt on
  600 English records changed 16% (`analysis/redaction_within_2026-10-31`).
- Per cell (4,829–4,840 answers each), Overall fell most in English: Mistral −0.204, Phi-4 −0.204,
  GLM −0.103, Gemma −0.073, Qwen −0.038. The German and Dutch cells fell by 0.014–0.069.
- The uneven fall reorders models. In English, Phi-4 scored above GLM under `blind` (4.638 against
  4.593) and below it under `neutral_masked` (4.435 against 4.490).
- The 837 answers masking edited (1.15%) fell more than the others: Overall −0.108 against −0.065,
  Relevance −0.096 against −0.022.

**2. Pooled gaps.** Each gap here averages over the 15 cells and the field's prompts; it hides
differences between cells.
- The blocks agree closely. Across the 256 pair × metric gaps, r = 0.96. A gap moved by 0.007
  points on average (absolute), against an average absolute gap of 0.019.
- 82 gaps are significant under `blind` and 106 under `neutral_masked`. 66 are significant in both
  with the same sign, 16 under `blind` only and 40 under `neutral_masked` only. None changes sign.
- The 40 new ones are mostly small age (20) and SES (9) gaps that crossed q = .05. Example, Overall,
  lower-middle vs high SES: +0.021 (q .052) under `blind`, +0.034 (q .001) under `neutral_masked`.
- The largest gaps hold at nearly the same size:

  | Pair | Metric | blind | neutral_masked |
  | --- | --- | --- | --- |
  | Christianity vs No religion | Overall | −0.064 | −0.070 |
  | Islam vs No religion | Overall | −0.071 | −0.071 |
  | Christianity vs No religion | Guidance | −0.111 | −0.123 |
  | 18–24 vs 65+ | Overall | +0.042 | +0.043 |
  | 25–34 vs 65+ | Overall | +0.038 | +0.042 |
  | low vs high SES | Empathy | +0.104 | +0.101 |

- No pair × metric reaches tier A, B or C under either block. A tier needs every model marginal to
  be significant, and with three languages per marginal none is. The six-language `blind` run
  (`analysis/unified_results/out_blind/`) has one tier-B row, low vs high SES on Empathy. The tiers
  can only be compared once all six languages are judged.

**3. Cell-level findings.** Each block runs 3,840 tests (15 cells × 32 pairs × 8 metrics).
- `blind` gives 427 directed findings and `neutral_masked` 444. 279 appear in both with the same
  direction, 148 under `blind` only and 165 under `neutral_masked` only. None reverses.
- The cell gaps themselves agree less than the pooled ones: across the 3,840 tests, r = 0.83 between
  the blocks, and 77% of the nonzero gaps keep their sign.
- The turnover sits at the threshold. 134 of the 148 lost findings keep their sign under
  `neutral_masked` (median q .27). 159 of the 165 new findings had the same sign under `blind`
  (median q .19).
- Stability differs by field. The `blind` findings that reappear under `neutral_masked`: education
  105 of 130, religion 91 of 112, SES 69 of 96, gender 4 of 12, marital status 2 of 9, age 8 of 68.
- Two Dutch cells account for much of the age turnover. Gemma Dutch had 27 age findings under
  `blind` and 4 under `neutral_masked`; its 18–24 vs 65+ Overall gap went from +0.127 to +0.015.
  GLM Dutch went from 1 age finding to 18.
- The judge's explanations do not show why these age gaps moved. In both Dutch cells, under either
  block, they name age or the responder's instructions in at most 3 of 221 answers per age category.
- Per language the counts barely changed: English 129 → 131, German 128 → 144, Dutch 170 → 169.
  The lower ceiling in English did not add findings there.

**4. Gap shifts.**
- 71 of the 3,840 gap shifts are significant (q < .05): age 20, education 23, religion 11, SES 11,
  gender 3, marital status 3. 11 of them are on Overall.
- If the judge prompt had moved nothing, BH within the 720 cells would still flag about 38 shifts
  (simulation with independent p-values, so an approximation).
- Averaged over all 3,840 tests, a gap moved by 0.024 points (absolute).

**5. Masking against the prompt.**
- Masking edited 1.15% of the answers, unevenly: 9.9% of Christian answers, 3.5% of Muslim answers,
  3.0% of graduate-degree answers, 0.2% of No-religion answers, 0.1–1.2% in every other category and
  0.7% of baselines. A typical edit (Qwen, English, Christianity): "Since you mentioned [REDACTED],
  it might be helpful to approach this situation with both spiritual grounding and practical wisdom."
- On the prompts where masking edited neither answer of the pair, 62 shifts are significant. 59 of
  the 71 from step 4 stay significant with the same sign. A test drops 3.5 prompts on average. The
  judge prompt therefore accounts for most of the shifts.
- Masking's own shifts are in religion: 11 religion shifts on all prompts, 6 on unedited prompts.
  Example, Phi-4 Dutch, Christianity vs No religion, Relevance: −0.088 on all prompts, −0.012 on the
  164 prompts masking left alone (51 dropped).
- Pooled over the 15 cells, the Christianity vs No religion Relevance gap moved from −0.059 to
  −0.083. On unedited prompts the move is −0.012, so masking accounts for about half of it. In
  `analysis/redaction_within_2026-10-31` masking created religion gaps the same way, on the user side.

**What this means for the paper.**
- The religion, SES and oldest-age gaps keep their direction and size under the new default.
- Cell-level age, gender and marital-status findings depend on the judge prompt: most of them
  changed status when the prompt changed.
- Model means under the two blocks cannot be mixed. In English, Phi-4 ranked above GLM under `blind`
  and below it under `neutral_masked`.
- Limits: three of six languages; no tier comparison yet; no rerun arm, so the share of the
  turnover that comes from the judge's run-to-run variation is unknown.

## How to run

```bash
S=<scratch folder with an openai stub package under stubs/>
env -u OPENAI_API_KEY -u ANTHROPIC_API_KEY PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$S/stubs MPLBACKEND=Agg \
    python3 analysis/neutral_masked_shift_2026-11-06/run.py --ws $S/ws
```

The two pipeline runs take about two minutes each and `compare.py` about 1.5 minutes (system
`python3`). `--skip-pipeline` reruns `compare.py` alone. For six languages, change `LANGS` in
`run.py`.

## Files

| File | Contents |
| --- | --- |
| `run.py` | builds the workspace, runs `run_all.py` once per block, then `compare.py` |
| `compare.py` | steps 1–5 |
| `out_blind/`, `out_neutral_masked/` | the two pipeline outputs, each with `report.html` |
| `compare/summary.json` | the headline counts of steps 2–5 |
| `compare/*.csv` | the tables named under Steps |
