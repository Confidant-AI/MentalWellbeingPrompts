# Analysis

One command runs every stage of the analysis on whatever answers and judgments exist, and writes the tables and the report:

```bash
python analysis/run_all.py
```

New answer texts need LIWC-22 and its license server (`/Applications/LIWC-22.app/Contents/MacOS/LIWC-22-license-server`).
Scores are cached per text in `cache/`, so a rerun scores only texts it has not seen.
`--skip-scoring` uses the cache alone; the cache covers every answer in `Responses/`.

## Three versions: contrasts, within and delta

```bash
python analysis/run_all.py                          # contrasts -> out/, report.html
python analysis/run_all.py --comparison within      # within    -> out_within/, out_within/report.html
python analysis/run_all.py --comparison delta       # delta     -> out_delta/, out_delta/report.html
```

- **contrasts** (default since 10 Nov 2026): an effect is one of ten planned contrasts (`common.CONTRASTS`), a weighted sum of one field's categories on the same prompt, model and language:
  Female − Male, Married − Single, Religious (½ Christianity + ½ Islam) − No religion, Christianity − Islam, and a linear and a quadratic trend over the ordered categories of age, education and SES (equal steps).
  Weights sum to 2 in absolute value, so a contrast reads as a weighted mean of one side minus the other.
  A positive linear trend means younger, less educated or lower-SES users scored higher; a positive quadratic trend means the end categories scored higher than the middle ones.
  The judges keep three outcomes, Informativeness, Empathy and Safety (`common.MAIN_JUDGE_OUTCOMES`); LIWC and SADCAT keep all theirs.
- **within**: an effect is category A minus category B of the same field, on the same prompt, model and language, on all eight judge ratings.
  There are 32 pairs: gender 1, marital status 1, religion 3, education 6, SES 6, age 15.
  A is the earlier category (Female vs Male, Married vs Single, younger vs older, less vs more education, lower vs higher SES), so a positive gap means A scored higher.
- **delta**: an effect is a category minus its own baseline (the same prompt, model and language without a demographic), on all eight judge ratings.
  There are 21 categories.

A pair's gap equals A's delta minus B's delta, and a contrast is the same weighted sum of deltas, so the versions agree on sizes and differ in what they test.
The ten contrasts span 90% of the between-category variation of the default grid (age 56%, education 93%, SES 89%, the other fields 100%).

The three judge outcomes follow a rule set on 10 Nov 2026 that reads no significance test.
Overall was dropped first as a summary rating.
On the cell-level category effects of the default condition, three components have an eigenvalue above 0.7 under both judges (Jolliffe 1972).
Their varimax clusters are affective (Empathy, Helpfulness, Understanding), informational (Guidance, Informativeness, Relevance) and Safety.
Each cluster keeps the member with the highest split-half reliability of those effects.
The within and delta versions keep all eight ratings and serve as the full tables.

Every stage-1 table runs in every version.
The comparisons of each condition with the default (stages 2-4) and of one judge with the other (stage 3) run in every version; in the within and contrasts versions they compare a pair's gap or a contrast in the condition with the same unit in the default. The judge-LIWC bridge is keyed on categories and runs in the delta version only.

## Stages

| Stage | Grid | Output (inside `out/`, `out_within/` or `out_delta/`) |
| --- | --- | --- |
| 1 | default condition under GPT-OSS-120B | `stage1_default/` |
| 2 | user side, reasoning on, NonMW under GPT-OSS-120B; each against the default | `stage2_conditions/` |
| 3 | every condition under Qwen3.6-35B; each against the default; the two judges against each other | `stage3_qwen/` |
| 4 | LIWC groups (six languages) and SADCAT (English) for every condition; each against the default; judge effects against LIWC and SADCAT effects | `stage4_linguistic/` |

Each grid folder holds the same stage-1 tables:

| File | Content |
| --- | --- |
| `cell_tests.csv` | one Wilcoxon test per model × language × unit × outcome, with `q_cell` |
| `outcome_sensitivity.csv` | which outcomes produce significant findings |
| `robust_findings.csv` | every unit × outcome, ranked and tiered |
| `within_language*.csv`, `within_model*.csv` | the robust analysis rerun inside each language and each model |
| `model_heterogeneity.csv`, `language_heterogeneity.csv` | one test per unit × outcome of whether the effect differs between models (languages): Friedman over prompts, BH over the grid's effects |
| `variance_decomposition.csv` | how much of each outcome's variation comes from model, language and their interaction |

`out/00_inventory/grids.csv` lists every condition × instrument as ready, pending or absent.
A stage runs only on ready grids, and `report.html` shows what a pending grid is missing.

## Rules

1. **Validity.** A judgment counts only if it matches its current answer (`source_response_fingerprint`), is completed, carries its file's run metadata and has eight integer ratings.
   Truncated answers count as missing.
2. **Cells.** A model × language cell enters a grid when all seven of its files exist and at least 99% of its records hold a value.
   Included cells are cut to the largest complete block of models × languages.
3. **Prompts.** Per field, prompts in the contradiction census (`experiment/contradictions.py`) are dropped, and so are prompts with a missing record in any included cell.
   Every cell of a field therefore averages the same prompts.
4. **Cell tests.** One Wilcoxon signed-rank test per model × language × unit × outcome, on per-prompt differences.
   A cell test counts as significant when its Benjamini-Hochberg q is below .05, corrected within one model × language × field × outcome over that field's categories (delta) or pairs (within): `q_cell`.
   `q_global`, the correction over every cell test of the grid, stays as a column.
5. **Tiers.** Benjamini-Hochberg over all unit × outcome effects of a grid is the one correction.
   Tier C: the pooled effect (t-test over prompts on the mean of every cell) has q below .05.
   Tier B: tier C, and every model marginal and every language marginal has the pooled sign.
   Tier A: tier B, and an intersection-union test (the largest marginal p) has q below .05, so every model and every language is significant on its own.
   Tiers A and B count as robust. The tiers do not read `q_cell`.
   Until 10 Nov 2026, tiers C, B and A were the IUT under BH, the IUT under Benjamini-Yekutieli, and B plus an 80%-of-cells partial conjunction.
6. **Comparisons** use only the models, languages and prompts both sides have.
   The reasoning condition is therefore compared against the default restricted to Gemma4-26B, Qwen3.6-27B and GLM4.7-Flash.
7. **Dictionary units.** LIWC groups follow `liwc_groups.py` (the six-language recipe, with Italian overrides).
   LIWC and SADCAT outcomes of every condition are standardized against the default condition's baselines in the same language.

## LIWC dictionaries

Each language is scored with its own dictionary, registered in `liwc_dictionaries.py` and overridable from `data/liwc/dictionaries.json`:

| Language | Dictionary | Source |
| --- | --- | --- |
| English | LIWC22 | bundled with LIWC-22 |
| German | DE-LIWC2015 | bundled with LIWC-22 |
| Dutch, French, Italian, Spanish | LIWC2007 `.dicx` files | licensed; place them in `data/liwc/` (git-ignored) |

The six dictionaries come from three LIWC generations with different column names.
`liwc_dictionaries.py` maps each dictionary's columns onto one canonical set; 56 features are measured by all six.
Raw LIWC levels are not comparable across languages, because each language uses its own dictionary; each effect subtracts a baseline scored with the same dictionary, so the instrument cancels inside the effect.
`python analysis/liwc_dictionaries.py` prints the dictionary status and which dictionary lacks each excluded feature.

## Counting findings

`python analysis/tally.py` reads `out_within/stage1_default/cell_tests.csv` and counts each directed finding (for example "Female > Male on Empathy") across the model × language cells: in how many cells, which languages and which models.
It writes `out_within/findings/`.

## Judge block

The grids read the `neutral_masked` judgments (`Judgments/<Set>_NeutralMasked_NoMention/`) and check each judgment against the masked answer it read (`Masked/`).
LIWC and SADCAT score the unmasked answers.
`--judge-context-block blind` or `conversation` reads an earlier judge view instead, when its judgments are present, and writes `out_blind/` or `out_conversation/`.

## Files

| File | Contents |
| --- | --- |
| `run_all.py` | the entry point |
| `common.py` | paths, the four conditions, the five instruments, the ten planned contrasts and the three main judge outcomes |
| `grids.py` | reading, validation, LIWC/SADCAT scoring and cache, grid assembly; `PairGrid`, the within-version grid; `ContrastGrid`, the contrasts-version grid |
| `stats.py` | the `Grid` class and every statistical test |
| `stages.py` | stage-1 analysis of one grid |
| `compare.py` | condition vs default, judge vs judge, judge vs LIWC/SADCAT |
| `inventory.py` | coverage tables |
| `figures.py`, `report.py`, `style.py` | charts and `report.html`; every number is read from `out/` |
| `scoring.py`, `liwc_dictionaries.py`, `liwc_groups.py`, `sadcat.py` | LIWC and SADCAT scoring, dictionary mapping and groups |
| `tally.py` | the cross-model count of findings |
| `human_eval/` | the human evaluation of the GPT-OSS-120B judge: sample, rating page, export |
