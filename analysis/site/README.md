# Results site

A static page plus JSON that replaces the server-rendered report (`analysis/report.py`).
The brief is `docs/report_redesign_plan.md`; this file is the data contract and the build and publish steps.

```bash
python analysis/site/build.py     # out/, out_within/, out_rubric*/, Results/  ->  dist/
python analysis/site/check.py     # every number in dist/data against its CSV; exits 1 on a failure
```

Both take `--dist PATH` to write or check a build in another folder; the default is `analysis/site/dist/`, the folder the local preview serves.

```bash
python analysis/site/build.py --dist /path/to/scratch && python analysis/site/check.py --dist /path/to/scratch
```

`build.py` copies numbers. It runs no test. The only arithmetic it does is the list of plan section 4.4:

| Value | Rule |
| --- | --- |
| side means of a planned contrast | `mean_a`, `mean_b` of the `level = all` rows of `Results/<Set>_NeutralMasked_NoMention/Results.csv` |
| side means of a pair (full set) | the mean of the leaf files' `mean_a`, `mean_b` over the grid's cells |
| prompt split | `n_up`, `n_tie`, `n_down` of `cell_tests.csv` summed over the cells of one comparison × metric |

Two display values are derived as well, and neither is a statistic: `manifest.color_domain`, the colour range of each set × instrument (the largest |pooled effect| over the four conditions, rounded up to a round number), and the same for cell effects.

## Folders

```text
analysis/site/
  build.py, check.py, README.md
  examples.py          written by the Examples session (phase 4); writes dist/data/examples/
  page/                index.html (shell and CSS, with an <!--INLINE-DATA--> marker), components.js, method.js, app.js
  dist/                build output, git-ignored
    index.html         the page wrapped in a full HTML document, for the local server
    artifact.html      the same page without document wrappers, for the Artifact publish
    components.js, method.js, app.js
    data/              the JSON files below
```

`build.py` clears `dist/data/` on each run, except `dist/data/examples/`, which it neither deletes nor lists in the manifest.

## Data files

Sets: `reduced` reads `analysis/out/` (10 planned contrasts; judges cut to Informativeness, Empathy, Safety).
`full` reads `analysis/out_within/` (32 group pairs; all 8 judge ratings).
Instruments: `gptoss`, `qwen`, `liwc`, `sadcat`, `sadcat_facets`. Conditions: `default`, `user`, `reasoning`, `nonmw`.
The folder of each set × instrument × condition is `run_all.grid_dir`.

| File | Holds |
| --- | --- |
| `manifest.json` | `summary`: the facts of the Summary tab (`build.summary_facts`: counts, look-ups and orderings from the reduced set's grid, comparison, judge and proprietary files, GPT-OSS-120B first; `app.js` writes every number of the summary from it; check 16 recomputes it from the CSVs); build time; both `run.json` files (generated, commit, judge view, ready grids, response counts); models, languages, conditions, judges, instruments, fields with categories; per set: comparisons (in `scope.units` order, with reader label, direction line, kind, both sides with their categories and weights), metrics and families per instrument; metric info (rubric definitions from `experiment/judge_templates.py`, LIWC members, SADCAT dimension); colour domains; grid status; prompt counts; the Method tab's message mock, worked prompt and prompt exclusions per field (default condition, GPT-OSS-120B, from `00_inventory/exclusions.csv`); `files`, every data file but the manifest with its size in bytes |
| `<set>/<instrument>/<condition>.json` | one grid: `scope` (models, languages, metrics, families, cells, prompts per field, count of excluded prompts per field, units); `pooled`; `cells`; `within_model`; `within_language`; `outcome_sensitivity` |
| `<set>/<instrument>/<condition>.diag.json` | the grid's diagnostic tables: `outcome_by_field`, `outcome_correlation_effect_profiles` (labels + matrix), `model_agreement`, `language_agreement`, `*_omnibus`, `*_heterogeneity`, `*_pair_differences`, `within_*_specific`, `within_*_summary`, `variance_decomposition` |
| `<set>/<instrument>/vs_default/<condition>.json` | `effects`, `replication`, `difference_in_differences` (user, reasoning), `power_matched_default` (NonMW), `scorecard` (the instrument's row of `scorecard.csv`), `paired` |
| `<set>/judges/<condition>.json` | `rating_agreement`, `delta_agreement`, `effects`, `robust_agreement`, `scorecard` (the row of `judge_scorecard.csv`) |
| `<set>/rubric/<judge>/mw.json`, `mw.diag.json` | the grid of the default condition's MW answers judged on the NonMW rubric, in the format of a grid file, plus `judge_rubric: "NonMW"`; `condition` is `default` |
| `<set>/rubric/<judge>/nonmw_vs_mw.json` | NonMW against MW, both on the NonMW rubric: `effects`, `replication`, `power_matched_default`, `scorecard`, `paired: false`, `condition_side`, `reference_side` |
| `<set>/rubric/<judge>/rubric_effect.json` | the same MW answers, NonMW rubric against MW rubric: `effects`, `replication`, `difference_in_differences`, `scorecard`, `paired: true`, `condition_side`, `reference_side` |
| `coverage.json` | `00_inventory/grids.csv`, `exclusions.csv`, `cells.csv`, `judgments.csv` of the main run (both sets hold byte-identical copies), plus `rubric_grids` and `rubric_judgments`, the `00_inventory/grids.csv` and `judgments.csv` of the NonMW-rubric run (`out_rubric/`) |
| `proprietary_status.json`, `<set>/proprietary/<instrument>/<condition>.json`, `<set>/proprietary/open_matched/<instrument>/<condition>.json` | the proprietary model group (phase 5b): written by `build_proprietary.collect()` from `analysis/out_proprietary*/`; format in `PROPRIETARY.md`. `manifest.proprietary` holds its models, ready grids and languages for the Method tab. No proprietary `.diag.json` is written (artifact file limit) |
| `choices.json` | `content/choices.json` copied as it is: the text of the Metric choices and Contrast choices tabs. Since 24 Nov 2026 it is the page's own text; the wording edits that the page once applied on load are part of it. Fields `about`, `markup`, `sections`. Sections `intro`, `metrics`, `contrasts`, `result`, `limits`, `reference`; blocks `p`, `ol`, `ul`, `table` (ids `reliability`, `variation_kept`, `result_effects`); `**` marks bold, `_` italic, `[[key|text]]` a glossary term. Read by Metric choices, Contrast choices and Judge validity (the reliability table) |

Every table is stored as column arrays: `{column: [values]}`.

- `pooled` keeps the columns of `robust_findings.csv` under their CSV names (`mean` is the pooled effect, `pooled_q`, `tier`, `bootstrap_low`/`high`, `same_direction_cells`, `models_same_direction`, `languages_same_direction`, `delta_<model>` model marginals, ...), with `field`, `category`, `metric` replaced by the indexes `u` (into `scope.units`) and `k` (into `scope.metrics`). It adds `mean_a`, `mean_b` (side means, 6 decimals) and `prompts_higher`, `prompts_tied`, `prompts_lower` (the prompt split).
- `cells` holds one row per cell test: `m`, `l`, `u`, `k` (indexes into `scope.models`, `scope.languages`, `scope.units`, `scope.metrics`), `n`, `effect` (`delta_mean`), `dz`, `q_cell`, `n_up`, `n_tie`, `n_down`.
- `within_model` and `within_language` hold `a` (index into `scope.models` or `scope.languages`), `u`, `k`, `mean`, `bootstrap_low`/`high`, `dz`, `pooled_q`, `tier`, `status` (`robust`, `robust, opposite`, `significant`, `opposite`, `not significant`), cell and marginal counts. SADCAT has neither (one language).
- Rounding: p and q to 3 significant digits; other floats to 4 decimals; side means to 6 decimals.

### NonMW-rubric files

`python analysis/run_all.py --judge-rubric NonMW --comparison all --skip-scoring` writes their sources: `analysis/out_rubric/` (reduced set, contrasts) and `analysis/out_rubric_within/` (full set, pairs).
`<judge>` is `gptoss` or `qwen`; the rubric run has no LIWC or SADCAT, which score the text.

| File | Source folder | Condition side (`*_condition` columns) | Reference side (`*_default` columns) |
| --- | --- | --- | --- |
| `mw.json`, `mw.diag.json` | `mw/<judge>/` | | |
| `nonmw_vs_mw.json` | `nonmw_vs_mw/<judge>/`, row of `nonmw_vs_mw/scorecard.csv` | NonMW answers, NonMW rubric: the main run's NonMW grid | MW answers, NonMW rubric, on the NonMW grid's cells |
| `rubric_effect.json` | `rubric_effect/<judge>/`, row of `rubric_effect/scorecard.csv` | MW answers, NonMW rubric | MW answers, MW rubric: the main run's default grid |

- The comparison files keep the column names of `compare.compare_condition`: `default` names the reference side, `condition` the other side, and `difference` in `difference_in_differences` is the condition side minus the reference side. `condition_side` and `reference_side` say in words what each side holds.
- `nonmw_vs_mw` compares different prompts, so it has no paired test (`difference_in_differences` is null). `power_matched_default` holds the MW grid's robust count on 40 random subsets of the NonMW prompt count.
- `rubric_effect` rates the same answers to the same prompts, so it has the paired test and no power-matched draws.
- `mw.json` has no side means: `mean_a`, `mean_b` and `side_means_source` are null, because `Results/` holds no table for this grid. The prompt split is filled as in other grid files.
- `manifest.rubric` holds the rubric runs' `run.json` facts (`valid_NonMW_rubric_judgments` per judge, `absent` conditions), their `00_inventory/grids.csv` rows (the default condition on the NonMW rubric, user side and reasoning absent, NonMW on its own rubric), and `effect_max`, the largest |pooled| and |cell| effect of each `mw.json`. `manifest.color_domain` stays computed over the four main conditions.
- Prompt ids, `source_*` fields, `sample_index` and `record_key` are never written. The grid scope keeps only the count of excluded prompts per field.

### Phase-6 additions (appendix)

- `manifest.human_eval.design`: the human-evaluation design as counts only, from `analysis/human_eval/key.csv` (`items`, `versions`, `items_per_version`, `models`, `items_per_model`, `bands`, `items_per_band`, `items_per_model_band`, `fields` (items per field and category), `languages` (from the language folder of each item's masked file), `baseline_items`) and `flagged_prompts`, the number of prompts in `FLAGGED_PROMPTS` of `analysis/human_eval/sample.py`, read with `ast` so nothing of `sample.py` runs. No item id, prompt, record or rater detail. Judge validity reads it in place of the old `HUMAN_EVAL` constant; the reliability values come from `choices.json` in place of `RELIABILITY`.
- Each `*_pair_differences` table of a `.diag.json` has `largest_field`: the field of the `*_effect_differences.csv` row that the pipeline named as the pair's largest difference (a lookup on pair, label, metric and value), because the curve label “quadratic (ends − middle)” is the same in three fields.
- The `delta` rows of `variance_decomposition` split, per cell, the mean of the cell's comparison effects (10 planned contrasts or 32 group pairs, each averaged over its field's prompts). In a grid of contrasts or pairs the pipeline's per-prompt value is the comparison itself, so the baseline does not enter. The page says so on Diagnostics and in the model × language section; check 13 recomputes the split that way.
- Page state: `state.diag` (`ik`, `ck`) and `state.cov` (`ck`, `ik`) hold the Diagnostics and Coverage selections. An appendix link (`appxLink(tab, text, ck, ik, sec)` in `app.js`) stores `state.appx`, copies it into those selections (`applyAppx`), and may name an element id (`sec`) to scroll to once the tab renders.

`index.html` and `artifact.html` inline `manifest.json` and `reduced/gptoss/default.json` as `<script type="application/json" id="data:<name>">`, so Method and Main results render without a fetch.
Every other file loads on first use (`fetch('data/<path>')`) and stays cached in memory.

## Checks (`check.py`, plan section 10.1)

1. Every pooled effect, q and tier equals `robust_findings.csv`; every cell effect and `q_cell` equals `cell_tests.csv`; within-model and within-language effects, tiers and status equal their CSVs (both sets, every instrument and condition).
2. Side means: `mean_a − mean_b` equals the pooled effect to 1e-6 in the source values; the stored side means agree to the same bound plus rounding.
3. Prompt split: higher + tied + lower = cells × prompts.
4. Reference values of the 10 Nov 2026 run (reduced set, default condition, GPT-OSS-120B). The plan's "largest robust" effect (SES trend on Empathy, +0.094) is rank 1 of `robust_findings.csv`, which ranks by the intersection-union p; the largest robust effect by size is the education trend on Empathy (+0.098). The check tests rank 1.
5. Scorecards of the comparison files equal their CSV rows.
6. Budgets: non-example data under 250 files and 20 MB; no file over 16 MB; the manifest's file index matches the files on disk; the inlined data equal their files.
7. No published file outside `data/examples/` contains `source_`, `sample_index` or `record_key`.
8. NonMW-rubric files, both sets and both judges: each `mw.json` passes check 1 and the prompt split of check 3, with empty side means. Each comparison file's scorecard, effects (both sides' effect, q and tier), replication status, difference in differences (`rubric_effect`) or power-matched draws (`nonmw_vs_mw`) equal their CSVs. The count of `rubric_effect` differences with q < .05 equals `did_significant`. Valid NonMW-rubric judgments number 145,812 per judge in `00_inventory/judgments.csv`, `run.json` and the manifest. The NonMW side of `nonmw_vs_mw` covers the NonMW grid's own cells and prompts, and its pooled effects, q and tiers equal the main run's NonMW `robust_findings.csv` (to 1e-12) and `<set>/<judge>/nonmw.json`.

9. Human evaluation: `human_eval.json` exists exactly when `ratings_joined.csv` exists, and its figures equal a recomputation from the CSV (phase 3).
10. `choices.json` equals `content/choices.json`, is in the manifest, and carries no source metadata and no reference to an outside document; its result table equals the reduced default grid under GPT-OSS-120B (values to 3 decimals, bold = tier B, “(C)” = tier C); the text's Overall–Guidance r (.91 over 960 pair effects per cell), Empathy–Helpfulness r on NonMW (.31 and .40) and its 630 category effects equal the data.
11. `manifest.human_eval.design` equals a pandas recount of `key.csv` and the `EXCLUDED` set of the imported `sample.py`; the manifest holds no item id of `key.csv`.
12. Every `largest_field` names a largest |difference| of its pair in `*_effect_differences.csv` (six pairs tie at the CSV's precision).
13. Every `variance_decomposition.csv` delta row equals a split of `cell_means.npy` averaged over the grid's comparisons.
14. `coverage.json` equals the inventory CSVs, both sets' inventories are identical, and the NonMW-rubric rows equal their inventory.
15. Proprietary group: every ready grid of `out_proprietary*/` and its `open_matched` twin has its file; each passes checks 1 and 3 with empty side means; units and metrics equal the manifest's; the status file equals `status.csv`, `grids.csv` and `open_matched/index.csv`; its counts equal the response records on disk; `manifest.proprietary` equals the status file.
16. Summary tab: every fact of `manifest.summary` equals a recomputation from the CSVs (the robust effects it names are exactly the robust ones, with sign, size and tier; status, heterogeneity and power-matched counts; the proprietary and LIWC effects; the stability table's status of each robust default effect in five other settings, by `compare.replication` or `replication.csv`), so a rerun that changes a result fails here.

## Local preview

`.claude/launch.json` has a `report-site` entry: `python3 -m http.server 8767 --directory analysis/site/dist`.
The page needs http for `fetch` of the data files.

## Publish

Drafts go to a new artifact URL (plan D1). Never publish to the old report's URL (`YTaBnikPSYhxtQxXUFdTwE`) until the owner says so.

1. `python analysis/site/build.py && python analysis/site/check.py`
2. Publish `analysis/site/dist/artifact.html` with `root` = `analysis/site/dist` and `files` listing `components.js`, `method.js`, `app.js` and every path of `manifest.files` under `data/` (`data/choices.json` among them since phase 6), plus `data/manifest.json`.
   Republish to the same URL for every later draft.
3. Example files (phase 4) go up in later publishes to the same URL, in batches under 60 MB.
