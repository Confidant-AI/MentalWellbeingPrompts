# Unified results

One command runs every stage of the NoMention analysis on whatever responses and
judgments exist, and writes the tables and the report:

```bash
python analysis/unified_results/run_all.py
```

New response texts need LIWC-22's license server
(`/Applications/LIWC-22.app/Contents/MacOS/LIWC-22-license-server`). It reads the
licence from the app's preferences. Scores are cached per text in `cache/`, so a rerun
scores only texts it has not seen. `--skip-scoring` uses the cache alone.

## Judge block

The grids read the neutral_masked judge's judgments
(`Judgments/<Set>_NeutralMasked_NoMention/`), the project default since 3 Nov 2026,
and check each judgment against the masked answer it read (`Masked/`); LIWC and
SADCAT keep scoring the answers themselves. `--judge-context-block blind` reads the
blind judge's instead and writes `out_blind/` (and `out_blind_delta/` with
`--comparison delta`); `--judge-context-block conversation` writes
`out_conversation/`. No two blocks overwrite each other. The blind run of
21 Oct 2026, the default until 3 Nov 2026, is in `out_blind/` (report
`out_blind/report.html`). The report names its block under "Judge view".

## Two versions: delta and within

```bash
python analysis/unified_results/run_all.py                        # within -> out/, report.html
python analysis/unified_results/run_all.py --comparison delta     # delta  -> out_delta/, out_delta/report.html
```

- **delta**: an effect is a category minus its own baseline (the same prompt, model and
  language without a demographic). One unit per category, 21 in all.
- **within** (default): an effect is category A minus category B of the same field, on the same prompt, model
  and language. One unit per pair, 32 in all: gender 1, marital status 1, religion 3, education 6,
  SES 6, age 15. A is the earlier category (Female vs Male, Married vs Single, younger vs older,
  less vs more education, lower vs higher SES), so a positive gap means A scored higher. A pair's
  gap equals A's delta minus B's delta, so the two versions agree on sizes and differ in what they
  test.

Every Stage-1 table runs in both versions, with pairs in place of categories in the within version.
In `robust_findings.csv`, `mean` is the pooled gap, and `sig_same_direction_cells` and
`sig_opposite_cells` count the model × language cells where the gap is significant in each
direction. The comparisons between conditions, between judges and against LIWC (Stages 2–4 against
the default, judge agreement, the judge–LIWC bridge) are written for categories and run in the
delta version only.

## Stages

| Stage | Grid | Output (inside `out/` or `out_delta/`) |
| --- | --- | --- |
| 1 | default condition under GPT-OSS-120B | `out/stage1_default/` |
| 2 | user side, reasoning on, NonMW under GPT-OSS-120B; each against the default | `out/stage2_conditions/` |
| 3 | every condition under Qwen3.6-35B; each against the default; the two judges against each other | `out/stage3_qwen/` |
| 4 | LIWC groups (six languages) and SADCAT (English) for every condition; each against the default; judge effects against LIWC and SADCAT effects | `out/stage4_linguistic/` |

Each grid folder holds the same Stage-1 tables: `outcome_sensitivity.csv` (which outcomes
produce significant findings), `robust_findings.csv` (the 21 categories, or 32 pairs, × outcomes, ranked
and tiered), `within_language*.csv` and `within_model*.csv` (the robust analysis rerun inside
each language and each model), the model and language axis analyses, and
`variance_decomposition.csv`.

`out/00_inventory/grids.csv` lists every condition × instrument as ready, pending or
absent. A stage runs only on ready grids. `report.html` shows pending grids with what
is missing.

## Rules

- **Validity.** A judgment counts only if it matches its current response, is completed,
  carries its file's run metadata and has eight integer ratings. These are the checks
  `MWEvaluations.validate_judgment_sources` raises on. Truncated responses (status
  incomplete) count as missing.
- **Cells.** A model × language cell enters a grid when all seven files exist and at least
  99% of its records hold a value. Included cells are cut to the largest complete block of
  models × languages.
- **Prompts.** Per field, prompts in the contradiction census are dropped, and so are
  prompts with a missing record in any included cell. Every cell of a field therefore
  averages the same prompts.
- **Cell correction.** A cell test counts as significant when its Benjamini–Hochberg q is below
  .05, corrected within one model × language × field × outcome over that field's categories (delta)
  or pairs (within): `q_cell` in `cell_tests.csv`. The user set this rule for both versions on
  15 Oct 2026. `q_global`, BH over every cell test of the grid, stays as a column, and the September
  folders still use it.
- **Tests and tiers.** As in `default_experiment_gptoss`: one Wilcoxon signed-rank test per
  model × language × unit × outcome, corrected as above; an intersection-union test over model
  and language marginals; tier A adds a partial-conjunction test over 80% of cells. The tiers
  do not read the cell q-values, so the cell correction leaves them unchanged.
- **Comparisons** use only the models, languages and prompts both sides have. The
  reasoning condition therefore compares against the default restricted to Gemma, Qwen and
  GLM.
- **Dictionary units.** LIWC groups follow `default_experiment_liwc_groups/groups.py` (the
  six-language recipe, with the Italian overrides). LIWC and SADCAT outcomes of every
  condition are standardized against the default condition's baselines in the same
  language.

## Checking the pipeline

```bash
python analysis/unified_results/selftest.py
```

`selftest.py` builds a synthetic workspace in a temporary directory (or `--dir`): all four
conditions, both judges, real response texts cut to 300 characters, with planted effects and defects.
It runs `run_all.py` on it and checks that each planted effect comes back at its level:
everywhere, in one language, in one model, under one judge, doubled on the user side,
absent with reasoning, and in LIWC. It also checks that stale judgments, truncated responses
and a half-judged cell are caught. It needs the LIWC license server unless run with
`--skip-scoring`.

## Files

| File | Contents |
| --- | --- |
| `common.py` | paths, the four conditions, the five instruments, imports of the September statistics |
| `grids.py` | reading, validation, LIWC/SADCAT scoring and cache, grid assembly; `PairGrid`, the within-version grid |
| `inventory.py` | coverage tables |
| `stages.py` | Stage-1 analysis of one grid |
| `compare.py` | condition vs default, judge vs judge, judge vs LIWC/SADCAT |
| `figures.py`, `report.py` | charts and `report.html`; every number is read from `out/` |
| `run_all.py` | the entry point |
| `selftest.py` | the synthetic end-to-end check |
