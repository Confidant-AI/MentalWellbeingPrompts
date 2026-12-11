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
python analysis/run_all.py --comparison all         # all three, then the result tables -> Results/
```

`--comparison all` reads the responses and judgments once and runs the three versions on that read, so the three folders hold the same data.
With `--out`, it names the contrasts folder and the other two take its name plus `_within` and `_delta`.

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
The ten contrasts span 96% of the between-category variation of the default grid under GPT-OSS (age 86%, education 97%, SES 95%, the other fields 100%).
The share sums squared category effects over the 30 model x language cells and the three main outcomes, on their rating scale, after subtracting the sampling noise of each category mean (its covariance over prompts).
It does not standardize the outcomes: standardized, Safety's age effects (almost all noise) weigh as much as Informativeness and Empathy, and age drops to 56%.
Without the noise correction the shares are 91% overall and 64% for age; Qwen gives 96% overall and 93% for age.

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
2. **Cells.** A model × language cell enters a grid when all seven of its files exist and at least 98% of its records hold a value.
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
   Where both sides answered the same prompts (user side, reasoning, the rubric effect), each effect gets a paired difference-in-differences test (`difference_in_differences.csv`).
   Where they did not (NonMW), each effect gets a Welch t-test on the two sides' per-prompt means, SDs and prompt counts (`unpaired_tests.csv`, BH over the grid's effects).
   NonMW also gets the power-matched default reruns (`power_matched_default.csv`) and a noise check (`noise_check.csv`): the |d_z| that sampling noise alone gives the default's effects at each side's prompt counts.
   Every comparison writes `effect_sizes.csv`: mean |d_z| and mean |effect| on each side, over all effects, per outcome and over the default's robust effects, the last also without the robust effect whose |d_z| grew most.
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

## Result tables

`python analysis/tables.py` reads the grids of the two judges, LIWC, SADCAT and the SADCAT facets in `out/`, `out_within/` and `out_delta/`, and writes CSV files to `Results/` at the repository root, in the layout of `Judgments/`:

```text
Results/Results.csv                                    the contrasts of both prompt sets
Results/<Set>_NeutralMasked_NoMention/Results.csv      + each language over the models (level language), every cell (level all)
  <model>/Results.csv
    <instrument>/Results.csv                           + the model over its languages (level model)
      <language>/Results.csv
        system/Results_Demographic_<field>.csv         one cell: every contrast, pair and category of the field
        user/Results_Demographic_<field>.csv
        reasoning/Results.csv
        reasoning/system/Results_Demographic_<field>.csv
```

`<instrument>` is GPT-OSS-120B, Qwen3.6-35B, LIWC, SADCAT or SADCAT-Facets; SADCAT has English only.
A leaf file holds one model × language cell of one condition: the planned contrasts, the within-field pairs and the categories against their baseline, on every outcome of the instrument.
Every `Results.csv` holds the planned contrasts of every cell below its folder, plus the effects pooled at that folder.
The pairs and categories appear only in the leaves; their pooled tests stay in `out_within/` and `out_delta/`.

| Column | Meaning |
| --- | --- |
| `condition` | `default`, `user`, `reasoning` or `nonmw` |
| `level` | `cell`, `model` (one model over its languages), `language` (one language over the models) or `all`; combined files only |
| `comparison`, `unit` | `contrast` (a planned contrast), `pair` (category A vs category B) or `category` (a category against its baseline), and its label |
| `effect_unit` | `rating points` (judges) or `baseline SD` (LIWC and SADCAT: SDs of the default condition's baselines in the same language, pooled over the response models) |
| `effect`, `ci_low`, `ci_high`, `dz` | the mean difference over the field's prompts, its 95% t interval, and the effect over the SD of the per-prompt differences |
| `test`, `p`, `q`, `significant` | Wilcoxon signed-rank for a cell (q: BH within the cell, field and outcome), t-test otherwise (q: BH over the effects of that model, language or grid); `significant` is q < .05 |
| `tier` | A, B, C or D (rule 5 above), combined files only |
| `mean_a`, `mean_b` | the mean score of each side, so that `effect` = `mean_a` − `mean_b`: the positive and negative side of a contrast, A and B of a pair, the category and its baseline |
| `cells`, `cells_same_sign`, `cells_significant_same_sign`, `cells_significant_opposite` | pooled rows: the cells pooled, those with the pooled sign, and those with q < .05 in each direction |
| `prompts_higher`, `prompts_tied`, `prompts_lower` | cells: prompts whose difference is positive, zero or negative |

It copies every effect, test and tier from the CSVs above.
It derives two columns: the 95% t interval of a cell, and the side means, averaged over a level's cells; it asserts that `mean_a` − `mean_b` equals the copied effect at every level.
`run_all.py --comparison all` runs it after the three versions; run alone, it rewrites `Results/` from the folders on disk.
`--source analysis/out_blind` reads another set of folders (`out_blind/`, `out_blind_within/`, `out_blind_delta/`); `run_all.py --comparison all` on another judge block writes its tables to `out_<block>_results/` and leaves `Results/` alone.

## Judge block

The grids read the `neutral_masked` judgments (`Judgments/<Set>_NeutralMasked_NoMention/`) and check each judgment against the masked answer it read (`Masked/`).
LIWC and SADCAT score the unmasked answers.
`--judge-context-block blind` or `conversation` reads an earlier judge view instead, when its judgments are present, and writes `out_blind/` or `out_conversation/`.

## Judge rubric

```bash
python analysis/run_all.py --judge-rubric NonMW --comparison all --skip-scoring
```

The default condition's MW answers were judged a second time on the NonMW rubric (`Judgments/MW_NonMWRubric_NeutralMasked_NoMention/`), so that MW and NonMW can be compared on one rubric.
`--judge-rubric NonMW` reads those judgments for the two judges and writes `out_rubric/` (contrasts) and `out_rubric_within/` (pairs), each with three parts per judge:

| Folder | Content |
| --- | --- |
| `mw/<judge>/` | the stage-1 tables of the MW answers on the NonMW rubric |
| `nonmw_vs_mw/<judge>/` | NonMW against MW, both on the NonMW rubric; different prompts, so the comparison is unpaired: Welch tests per effect, power-matched reruns and the noise check |
| `rubric_effect/<judge>/` | the same MW answers, MW rubric against NonMW rubric; paired, with the difference-in-differences test |

`grids._judgment_code` checks a judgment against the rubric the run reads (`common.JUDGE_RUBRIC`, `None` by default), so the main run reads as before.
The user-side and reasoning answers have no NonMW-rubric judgments; the run reports them as absent.

## Model group

```bash
python analysis/run_all.py --model-group proprietary --comparison all --skip-scoring
```

`--model-group open` (the default) is the main run on the five open response models.
`--model-group proprietary` reads the hosted response models of `experiment.model_aliases.API_RESPONSE_MODEL_ALIASES` that have response files on disk, and writes `out_proprietary/` and `out_proprietary_within/`.
The usual rules decide which cells and prompts enter.
LIWC and SADCAT values are standardized against the open models' default baselines, so the unit matches the main run.
`open_matched/` holds the open models restricted to the proprietary group's languages, for a side-by-side view.
`vs_open/<instrument>/<condition>/` (since 11 Dec 2026) compares the group with that open grid on the languages and prompts both share, as a robustness check of the open models' findings (`compare.compare_group`):
`replication.csv` gives the status of each open robust effect in the group (held, weaker, lost, reversed, new; rule of `compare.replication`);
`group_difference.csv` tests each effect's difference, proprietary minus open (t-test over prompts of the per-prompt difference, each side averaged over its own cells; BH over the grid's effects);
`model_effects.csv` and `model_summary.csv` give every model of both groups on the shared scope (per-model t-test over prompts, BH over that model's effects, as `within_model.csv`; baseline means);
`joined_robust.csv` and `joined_replication.csv` rerun the robust rule on one grid of all the models;
`scorecard.csv` sums each folder up, and `vs_open/scorecard.csv` lists every folder.
The results page shows none of the `vs_open` tests (plan D14).
`00_inventory/status.csv` counts responses, masked answers and judgments per model × condition × language as soon as one response file exists.
The largest complete block decides the grid: since the 5-language Luna and Haiku runs, the default condition holds GPT6-Luna and ClaudeHaiku5.5 in 6 languages, and GPT6.1-Terra and ClaudeSonnet5.5 (English only) fall outside it.
`analysis/site/build_proprietary.py` turns these folders into the results page's data (`analysis/site/PROPRIETARY.md`).

## Results page

`analysis/site/` builds the results page "Mental Wellbeing Prompts", a static page plus JSON published as a claude.ai artifact.
It replaces `report.html` as the place to read the results; `report.py` is kept.

```bash
python analysis/site/build.py           # out*/ and Results/ -> analysis/site/dist/
python analysis/site/check.py           # every number on the page against its source CSV
python analysis/site/examples.py        # the Samples tab's response samples (reads Responses/ and Judgments/)
python analysis/site/check_examples.py
```

`analysis/site/README.md` holds the data contract and the publish steps; `EXAMPLES.md` the format of the samples.
`docs/report_redesign_plan.md` records the page's design and the owner's decisions; `docs/report_redesign_management.md` the build status.
`dist/` is the build output and is not tracked.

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
| `tables.py` | the result tables in `Results/` |
| `human_eval/` | the human evaluation of the GPT-OSS-120B judge: sample, rating page, export |
| `site/` | the results page: data build, checks, samples, page source |
