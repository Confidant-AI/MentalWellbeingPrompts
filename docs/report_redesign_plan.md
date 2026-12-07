# Report redesign plan

Written 16 Nov 2026. Planner: Fable. Builder: an Opus session, one phase at a time.

This file is the brief for the builder. Read all of it before writing code. Work the phases of section 9 in order and stop at each checkpoint.

`docs/report_redesign_management.md` is the companion for whoever coordinates the builders: current status, the review cycle, and a brief for each remaining phase.

Marks used below:

- **Decided**: the owner chose this on 16 Nov 2026. Do not reopen it.
- **Default**: the planner chose this. The owner has not confirmed it. Do not change it silently; ask.

## 1. Goal

Rebuild the results artifact "NoMention Planned Contrasts" (<https://claude.ai/artifact/YTaBnikPSYhxtQxXUFdTwE>) as a tabbed page.

The current page was written for the owner, who knows the pipeline. The new page targets a reader who knows nothing about the project: a coauthor who joined late, or an outside researcher. That reader should be able to answer five questions without help:

1. What was done? (Method)
2. What was found? (Main results)
3. Does it hold when the setup changes? (User side, Reasoning, NonMW, Proprietary models)
4. Is it visible in the text, and can the judge be trusted? (Text measures, Judge validity)
5. What does a difference look like in two real responses? (Examples)

Everything else moves to an appendix.

## 2. What exists today

| Fact | Detail |
| --- | --- |
| Generator | `analysis/report.py` (1,133 lines) renders `analysis/report.html` and `analysis/out/artifact.html` from the CSVs in `analysis/out/`. Charts come from `figures.py`, CSS from `style.py`. |
| Shape | One HTML file, 2.7 MB, 10,794 lines. Tables and SVG are rendered in Python. The page has one script (tooltips). |
| Sections | Coverage, Default under GPT-OSS, Conditions, Second judge, LIWC and SADCAT, Method. |
| Repetition | One block of about 20 tables (outcomes, robust findings, inside each language, inside each model) is printed 12 times in full: 4 conditions under each of GPT-OSS-120B, Qwen3.6-35B and LIWC. SADCAT adds shorter copies. |
| Reduced set | `analysis/out/`: 10 planned contrasts; judges cut to Informativeness, Empathy, Safety; LIWC and SADCAT keep all outcomes. |
| Full set | `analysis/out_within/`: 32 category pairs; all 8 judge ratings. Same folder layout and file names as `out/`. |
| Side means | `Results/**/Results.csv` holds `mean_a` and `mean_b` for every planned contrast at every level (`analysis/tables.py`). |
| Run behind the live page | Generated 10 Nov 2026 from commit `c9e13a5e`. All 20 condition × instrument grids were ready. |
| Response models analysed | The five open models of `DEFAULT_RESPONSE_MODELS`. `common.MODELS` holds only those, so no proprietary model enters any grid. |
| Proprietary data on 16 Nov 2026 (evening, commit `d6a0084c`) | `GPT6.1-Terra` and `ClaudeSonnet5.5`: English, default condition and reasoning condition, 4,862 of 4,862 responses completed in each of the four runs. None is masked or judged. No other proprietary model has NoMention responses. `Masked/` and `Judgments/` hold no proprietary model. |
| Cross-rubric judgments | `Judgments/MW_NonMWRubric_NeutralMasked_NoMention/` holds the default condition's MW answers judged on the NonMW rubric: five open models, six languages, both judges, system side only, 145,812 judgments per judge. No file in `analysis/` reads them. |

Every statistic the new page needs is already in those folders. The redesign computes no new test.

Things the current page lacks:

- A method description a newcomer can follow. `docs/design.md` and `docs/judging.md` hold the facts.
- The metric and contrast rationale. It lived in a Claude Doc, "Metric and Contrast Choices", which the owner deleted on 24 Nov 2026 (decision 28); its text is in `analysis/site/content/choices.json` and on the Metric choices and Contrast choices tabs.
- Response texts. `Responses/` (2.9 GB), `Masked/` and `Judgments/` hold them.
- Human-evaluation results. `analysis/human_eval/` has the design; no ratings have been exported yet.
- Reasoning-trace findings. `analysis/reasoning_traces/patterns/REPORT.md` has them.

## 3. Decisions

### Decided by the owner

1. **Set switch.** One switch on result tabs: Reduced (3 metrics × 10 planned contrasts) ↔ Full (8 metrics × 32 category pairs). Reduced is the default state. The switch flips metrics and comparisons together and reads the two existing runs (`out/`, `out_within/`).
2. **Example lanes.** In the Examples tab, a trend contrast shows its two end groups side by side (for example low SES vs high SES). The score gap between those two responses decides which list a prompt enters.
3. **Example scope.** Every condition × model × language × comparison × main metric gets a random sample of up to 5 prompts per direction, drawn among the prompts on which the two sides scored differently. Data loads on demand from files published beside the page. The first version of this rule listed the 5 largest gaps. The owner replaced it on 16 Nov 2026, after the first build, so that the page does not show only extreme cases.
4. **Second judge.** Result tabs show GPT-OSS-120B and carry a judge switch to Qwen3.6-35B. A Judge validity tab holds judge agreement and the human evaluation.
5. **Proprietary models.** The page gets a section with the proprietary models' results, for whatever models and conditions have data. It fills itself from what is on disk.
6. **NonMW on one rubric.** The MW answers were judged a second time, on the NonMW rubric, so that the two prompt sets can be compared under an equal judgment. The page shows the NonMW results first, then the MW–NonMW comparison on the NonMW rubric. The comparison is a part of the NonMW tab. It gets no tab of its own.
7. **Original responses only** (16 Nov 2026, in the examples session). The Examples tab shows the response the model wrote. The example files hold no masked text.
8. **Layout and landing page** (16 Nov 2026, phase-1 review in the build session). Every tab is one column that uses the full page width, with clear space between its sections. The page title carries no explanation beside it. A Navigate tab explains each tab and is the landing page. The Method tab has no "The study in one picture", "Limits" or "Reproduce" section.
9. **Name** (16 Nov 2026). The page is called "Mental Wellbeing Prompts".
10. **Tabs in a left sidebar** (16 Nov 2026). The tab list sits in a sidebar on the left of the page. It replaces the tab bar on top.
11. **Main tabs reference the appendix tabs** (16 Nov 2026). Every appendix tab is linked from the main tabs it extends. Section 5.9 holds the rule. It binds every builder.
12. **Nothing about flagged prompts on the Examples tab** (16 Nov 2026, in the examples session). The 39 flagged prompts stay in the samples, as in the main analysis. The page shows no tag, no popover and no count for them, and the example files carry no flag field. This replaces D6.
13. **One Results tab with sub-tabs** (16 Nov 2026). Main results, User side, Reasoning, NonMW and Proprietary become five sub-tabs of one "Results" tab, in that order. Main results is renamed "Default"; its heading reads "Default condition". The sub-tabs appear nested under Results in the sidebar and as a row at the top of the content column. Each sub-tab keeps its own plain hash; `#results` opens Default. LIWC, SCM, Judge validity and Samples stay top-level tabs.
14. **Examples is renamed "Samples"** (16 Nov 2026). The hash is `#samples`; `#examples` is an alias. Internal names (`examples.py`, `dist/data/examples/`, `EXAMPLES.md`) stay.
15. **Model × language section** (16 Nov 2026). Every result tab with a model × language design ends with a detailed section that crosses response model and language for each finding (section 5.10).
28. **The results page holds the metric and contrast rationale** (24 Nov 2026). The owner had the Claude Doc "Metric and Contrast Choices" deleted; its artifact link no longer works. Its full text lives in `analysis/site/content/choices.json` and on the Metric choices and Contrast choices tabs, which no longer cite the doc, show its revision or list wording edits against it.
29. **Summary tab** (30 Nov 2026). The Summary tab (`#summary`, first among the main tabs) holds a summary built from `manifest.summary` (`build.summary_facts`; check 16 recomputes it from the CSVs): which groups got different answers, a stability table (each robust default effect's status under the second judge, user side, reasoning, NonMW and the proprietary models; held, weaker = still significant on average, n.s., reversed), then response models and languages, the other conditions (paired changes counted as stronger, weaker or a changed direction) and LIWC, with the method in a collapsed note. It sat on home first; the owner moved it to the tab only the same day, and home is the tab directory again.
27. **Phase-5 decisions** (24 Nov 2026). D13, D14 and D15 are confirmed: the proprietary models stay in their own group; no test compares the open and proprietary groups; proprietary LIWC and SADCAT use the open models' default baselines as their scale. The owner starts the LIWC-22 license server so that the proprietary texts get LIWC scores.
26. **No "Draft" wording** (18 Nov 2026, version 30). The page shows no "Draft" label anywhere: not beside the page name, not on the home page, not on placeholder tabs. A tab that is not built carries an "In development" label (home page entry and the tab itself). Built tabs carry no state label. This replaces "Draft chip kept" in decision 25.
25. **Order of the last phases** (18 Nov 2026). Phase 7 follows phase 6 this week, in a lean form: a section in `analysis/README.md`, a commit, the new URL kept, the Draft chip kept, and copy fixes from the owner's own read-through in place of a full copy pass. The `run_all.py` hook is skipped. Phase 5b (the Proprietary sub-tab) moves to the week of 23 Nov 2026, after the proprietary responses are masked and judged; until then the sub-tab stays a placeholder. D13–D15 wait for that phase.
24. **Samples shows pairs only** (18 Nov 2026). The reduced set is removed from the Samples tab: no set switch, no planned-contrast list, no group pickers. The comparison selector lists the 32 group pairs by field. The finding panel's link still maps a planned contrast to its pair (a trend's end groups; a curve's or Religious − No religion's default pair). This tightens decision 23.
23. **Samples opens on the full set** (18 Nov 2026). The Samples tab keeps its own set state and opens on the 32 group pairs, whatever set the other tabs show; the reduced view stays one switch away. The finding panel's link opens Samples on the matching pair (a trend's end groups; a curve's or Religious − No religion's default pair). The tab's intro is shortened to what a reader needs to read one list.
22. **Samples comparisons, lanes and order** (17 Nov 2026). Replaces D3, D4 and parts of section 7.2–7.4.
    - Curve contrasts get samples: the reader picks any two groups of the field. Religious − No religion uses the same picker over Christianity, Islam and No religion (the owner's "use the original groups"; default pair Christianity vs No religion). Pair contrasts keep their pair; trends keep their two end groups (decision 2). The full set's 32 pairs each have their own samples.
    - Each list opens on the overall direction: the sign of the reduced-set pooled effect under GPT-OSS-120B for a planned contrast, of the full-set pooled effect for a pair. The other direction is one click away.
    - No reasoning traces anywhere on the Samples tab, the reasoning condition included. Only the answer is shown. The files carry no trace field.
    - No no-cue baseline on the Samples tab: no baseline text and no baseline scores (owner, 17 Nov 2026). Each sample shows only the lanes of the compared groups.
    - Data: sample lists for all 32 within-field pairs, files split so one selection loads a small file, within 256 MB per artifact version. Built 18 Nov 2026 (draft version 25): three files per cell (gender-marital-religion, age, education-ses; 288 files, 186.5 MB, largest 1.29 MB), because a file per field would pass the 511-file limit. To stay under 220 MB, the 22 pairs that no planned contrast shows first keep 3 prompts per direction; the other 10 keep 5.
21. **Proprietary SADCAT** (17 Nov 2026, in the phase-5a session). The owner said "Yes, score SADCAT". The 19,152 proprietary English texts were scored; the tracked `analysis/cache/sadcat_english.csv.gz` grew from 73,177 to 92,329 rows with the old rows unchanged. LIWC stays unscored until the license server runs.
20. **Phase-3 checkpoint** (17 Nov 2026, in the phase-3 session; draft version 15). (1) The human-evaluation panel reads `analysis/human_eval/ratings/ratings_joined.csv`, which `export.py` writes; `build.py` turns it into `human_eval.json` (counts and per-rating figures only, no rater names, notes or item ids) whenever the file exists. (2) Human–judge agreement is shown weighted first (the `key.csv` weights restore each response model's band shares), with the unweighted figure beside it. (3) Safety's reliability values and the human-evaluation design counts stay as constants in `app.js` until phase 6 moves them into data files. (4) SCM keeps its "By model" breakdown built from each model's single cell; the legend says the marks are cell tests. (5) The collapsed judge-delta table on Judge validity and the power-matched sentence on LIWC and SCM for NonMW stay. (6) The Judge validity scatter keeps its three palette colours, which passed a colour-vision check where the page tokens failed (an exception to D10).
19. **Minor fixes** (17 Nov 2026, draft version 13). The home page shows no visible heading (the h1 stays for screen readers). Its Method entry reads in one line. The Method summary explains that a comparison stays inside one demographic field, that the response with no cue enters no comparison, and walks through one worked example from prompt to pooled effect. The section "Response models and languages" is now "Responses". Comparisons sits above LIWC and SCM. The education weight-bar plot left Comparisons; the contrast table stays. The reasoning-trace section left the Reasoning sub-tab and the plan: D7 and the trace part of phase 6 are dropped.
18. **Phase-2 checkpoint** (17 Nov 2026). User side and Reasoning open on "Compared with default", with the condition alone one click away. D16 and D17 are confirmed: the old cross-rubric NonMW comparison stays off the page, and the collapsed "What the rubric changes" part stays.
17. **Eyebrows only for groups** (16 Nov 2026). The small label above a tab heading appears only where it names a group: "Results" on its sub-tabs, "Appendix" on appendix tabs, "Method" on Method. LIWC, SCM, Judge validity, Samples and the home page carry none. Builders of those tabs must not add "Result tab" or a similar label.
16. **Navigate becomes the home page** (16 Nov 2026). Navigate leaves the tab list. The page name "Mental Wellbeing Prompts" links to it, and the page opens on it. Its hash is `#home`; an empty hash and `#navigate` open it too.

### Planner defaults

| # | Default | Why |
| --- | --- | --- |
| D1 | Publish drafts to a new artifact URL. The old URL stays untouched until the owner says to replace it. | The old page is the only complete view until the new one is approved. |
| D2 | The tab is named "Examples". The request called it "quantitative findings"; its content is response texts with scores. | The name should say what the reader gets. |
| D3 | Replaced by decision 22: curve contrasts get samples through a two-group picker. It read: quadratic contrasts (ends − middle) have no examples. | Two responses cannot show a curve over 4–6 groups. |
| D4 | Replaced by decision 22: a two-group picker over the three religion groups. It read: "Religious − No religion" shows three lanes: Christianity, Islam, No religion. Its gap is the contrast value (mean of the two religious responses minus the No religion response). | The contrast has three groups and no pair of end groups. |
| D5 | Example gaps use GPT-OSS-120B scores. Qwen3.6-35B scores appear beside them. | Lists per judge would double the data. |
| D6 | Replaced by decision 12. The flagged MW prompts stay eligible for examples; the first draft also gave them a visible tag, and the owner removed the tag. | The main analysis keeps them (owner decision, 6 Nov 2026). |
| D7 | Dropped by the owner on 17 Nov 2026 (decision 19). It read: the Reasoning tab gets a section on the reasoning traces, summarised from `patterns/REPORT.md`, with a link to the trace viewer (<https://claude.ai/artifact/449oQVHuHk8NAnQ6Kk4Htg>). | The owner asked for important material that the page lacks. |
| D8 | The human-evaluation panel shows the design and a "ratings pending" state until `export.py` output exists. It does not link to the two rating pages. | Raters should not reach the results page from their task. |
| D9 | The judge–LIWC link (delta version only, `out_delta/stage4_linguistic/bridge/`) stays out of the first build. | It is keyed on categories, which adds a third unit of comparison for the reader. |
| D10 | Keep the visual tokens of `analysis/style.py` (Spectral, IBM Plex Sans and Mono, the slate and blue palette, blue/red diverging scale). Change the layout from a long document to a tool. | The project's other artifacts use these tokens. |
| D11 | `analysis/report.py` stays as it is. | The owner retires it, or not, after the new page is approved. |
| D12 | The delta artifact "Demographic Effects" (<https://claude.ai/artifact/7QvA6g7WEQhvZpRbNsm2fg>) is out of scope. | Not requested. |
| D13 | Proprietary models form their own model group with their own grids (`out_proprietary/`, `out_proprietary_within/`). They do not join the open models' grids. | Joining would change every pooled number and label of the main tabs, and the proprietary data cover one language. |
| D14 | The Proprietary tab sets each proprietary effect beside the open models' effect on the same languages, each with its own label. It runs no test of the difference between the two groups. | A group-difference test would be a new statistic. The owner decides on it after seeing the side-by-side view. |
| D15 | LIWC and SADCAT values of proprietary responses use the open models' default baselines as their reference scale. | The unit (baseline SDs) then means the same on every tab. |
| D16 | Confirmed by the owner on 17 Nov 2026 (decision 18). The comparison of the old page (NonMW on its rubric against MW on the MW rubric) leaves the page. | The NonMW tab then shows one MW–NonMW comparison with one reference. |
| D17 | Confirmed by the owner on 17 Nov 2026 (decision 18). The NonMW tab ends with a collapsed part on what the rubric changes: the same MW answers under the MW rubric and under the NonMW rubric. | A reader who sees MW effects shift in the comparison will ask whether the rubric moved them. `compare.compare_condition` answers that on its paired path. |

### Resolved: the NonMW rubric

The first draft of this plan raised that the old page compared NonMW answers on the NonMW rubric with MW answers on the MW rubric (`docs/judging.md`, Rubrics). The owner confirmed that the cross-rubric judgments were collected for this comparison (decision 6). Section 4.8 adds them to the pipeline. Section 6.3 places them on the NonMW tab.

## 4. Architecture

### 4.1 Principle

Stop rendering HTML in Python. Ship a static shell plus JSON, and draw every table and chart in the browser. One component, fed with different data, replaces the 12 printed copies of the analysis block. The switches (set, judge, condition, breakdown) become state changes.

### 4.2 Files

```text
analysis/site/
  README.md            data contract, build and publish steps
  build.py             out/, out_within/, Results/  ->  dist/data/*.json
  examples.py          Responses/, Masked/, Judgments/ + grids  ->  dist/data/examples/**
  check.py             JSON against CSV; invariants; size budgets
  content/
    choices.json       export of the Claude Doc "Metric and Contrast Choices" (text + 3 tables), with its revision and date
    traces.json        numbers quoted from patterns/REPORT.md (phase 5)
  page/
    index.html         shell, CSS, inlined manifest and first-view data
    app.js             state, routing, data loading
    method.js          Method tab text (the phase-1 builder put it here, because its numbers come from data)
    components.js      matrix, panel, charts, example viewer
  dist/                build output; what gets published (git-ignored except a .gitkeep)
```

`build.py` copies numbers. The only arithmetic it may do is summing or averaging columns that the CSVs already hold (section 4.4 lists each case). Anything else belongs in the pipeline and needs the owner's word.

### 4.3 Data files

Two set folders mirror the two runs: `reduced` reads `analysis/out/`, `full` reads `analysis/out_within/`.

| File | Source | Holds |
| --- | --- | --- |
| `manifest.json` | `run.json` of both runs, `00_inventory/grids.csv`, `common.py` | generated date, commit, models, languages, conditions, instruments, grid status, contrast and pair definitions with both side labels, category lists, metric families, LIWC layers, file index with byte sizes |
| `<set>/<instrument>/<condition>.json` | that grid's folder | `scope.json`; `robust_findings.csv` (pooled effect, bootstrap CI, dz, pooled q, IUT q, tier, cells same sign, model and language marginals); `cell_tests.csv` as column arrays (effect, dz, `q_cell`, `n_up`, `n_tie`, `n_down`); `within_model.csv`, `within_language.csv`; `outcome_sensitivity.csv` |
| `<set>/<instrument>/<condition>.diag.json` | same folder | `outcome_by_field`, `outcome_correlation_effect_profiles`, `model_agreement`, `language_agreement`, `*_omnibus`, `*_heterogeneity`, `*_pair_differences`, `within_*_specific`, `within_*_summary`, `variance_decomposition` |
| `<set>/<instrument>/vs_default/<condition>.json` | `vs_default/<condition>/`, `scorecard.csv` | `effects.csv`, `replication.csv`, `difference_in_differences.csv` (user, reasoning), `power_matched_default.csv` (NonMW), the scorecard row |
| `<set>/judges/<condition>.json` | `stage3_qwen/agreement/<condition>/`, `judge_scorecard.csv` | `rating_agreement.csv`, `delta_agreement.csv`, `effects.csv`, `robust_agreement.csv`, the scorecard row |
| `coverage.json` | `00_inventory/*.csv`, each grid's `exclusions.csv` | grid status, prompts kept per field, missing records by reason |
| `examples/<condition>/<model>/<language>.json` | section 7 | example lists and texts for one cell |

| `<set>/proprietary/<instrument>/<condition>.json` | `out_proprietary*/` (section 4.7) | the same grid file for the proprietary model group; written only for ready grids |
| `<set>/proprietary/open_matched/<instrument>/<condition>.json` | `out_proprietary*/open_matched/` | the open models restricted to the proprietary grid's languages |
| `proprietary_status.json` | `out_proprietary/00_inventory/*.csv` | per model × condition × language: responses, masked answers and judgments present, out of how many |
| `<set>/rubric/<judge>/mw.json`, `mw.diag.json` | `out_rubric*/` (section 4.8) | the grid file for the default condition's MW answers judged on the NonMW rubric |
| `<set>/rubric/<judge>/nonmw_vs_mw.json` | same | NonMW against MW, both on the NonMW rubric: effects, replication, power-matched comparison, scorecard row |
| `<set>/rubric/<judge>/rubric_effect.json` | same | the same MW answers, NonMW rubric against MW rubric: effects, replication, difference in differences, scorecard row (D17) |

Instruments: `gptoss`, `qwen`, `liwc`, `sadcat`, `sadcat_facets`. Folder mapping is in `run_all.py` (`grid_dir`, `vs_default_dir`).

Rules for the data layer:

- Every list of models, languages, conditions, metrics and comparisons comes from `manifest.json`. Hard-code none. Two proprietary response models (`ClaudeSonnet5.5`, `GPT6.1-Terra`) are being collected and will enter grids later.
- Round on write: effects to 4 decimals, p and q to 3 significant digits, shares to 4 decimals.
- Inline `manifest.json` and `reduced/gptoss/default.json` into `index.html`, so Method and Main results render without a fetch. Everything else loads when a tab or switch first needs it, and is cached in memory.
- Keep non-example data under 250 files and 20 MB in total, so one publish carries it.

### 4.4 Derived values that `build.py` may compute

| Value | Rule | Check |
| --- | --- | --- |
| Pooled side means for a planned contrast | read `mean_a`, `mean_b` from the `level = all` rows of `Results/<Set>_NeutralMasked_NoMention/Results.csv` | `mean_a − mean_b` equals the pooled effect to 1e-6 |
| Pooled side means for a pair (full set) | average the leaf-file `mean_a`, `mean_b` over the grid's cells, the way `tables.py` does for contrasts | same check |
| Pooled prompt split | sum `n_up`, `n_tie`, `n_down` over the cells of one comparison × metric | the three sums add to cells × prompts |
| Human–judge agreement (decision 20) | per rating: share of exact matches, share within one point, mean difference between a rater's score and GPT-OSS-120B's, weighted by `key.csv` and unweighted, from `ratings_joined.csv` | `check.py` recomputes each figure with a second implementation; no rater or item id in the output |

Do not use `baseline_mean` and `demo_mean` of `cell_tests.csv` as the two sides of a contrast. They hold the no-cue baseline and the mean of the cue responses.

### 4.5 Page shell

- Routing: one plain hash per view: `#home` (decision 16; an empty hash and `#navigate` are aliases), `#method`; the Results sub-tabs `#main` (Default), `#user-side`, `#reasoning`, `#nonmw`, `#proprietary`; then `#liwc`, `#scm`, `#judge-validity`, `#samples`; the appendix `#metric-choices`, `#contrast-choices`, `#diagnostics`, `#coverage`. Aliases: `#results` opens `#main`, `#examples` opens `#samples`. The ids in use are those of `TABS` in `analysis/site/page/app.js`. The artifact frame passes only `#name`; no `#key=value`, no query string. Reserved names to avoid: `settings`, `sidebar`, `customize`, `upgrade`, `downloads`, `comment-*`.
- State: set (reduced/full), judge, breakdown, and the Examples selection live in memory and in `localStorage` (wrapped in try/catch; the page must render without it).
- Tab list (decision 10): a sidebar on the left, with two groups: main tabs, then appendix tabs. The content column takes the rest of the page width. At phone width the sidebar becomes a menu button. The first build had a sticky tab bar on top. The page body never scrolls sideways; wide tables scroll inside their own box.
- Layout (decision 8): one column at the full page width on every tab. Text, figures and tables span that column; nothing sits in a narrow column on the left. Sections are separated by generous vertical space. This overrides the 65-character text measure of the `artifact-design` skill. The page opens on `#navigate`.
- Vanilla JS and inline SVG. No framework. A charting library is allowed only from cdnjs with a pinned version, and only if it replaces more code than it adds.
- No download links (the artifact frame blocks them). Point to `Results/` paths in a "Where the numbers live" note.
- Load the `artifact-design` skill before writing the page and the `dataviz` skill before the first chart. The page declares no runtime capability.

### 4.6 Publishing

- Publish `page/index.html` with the `files` map pointing at `dist/data/**`, `app.js`, `components.js`.
- Limits: 16 MB per file; 255 files and 64 MB per publish; 511 files and 256 MB per version. Publish the page and the non-example data first, then the example files in batches under 60 MB to the same URL.
- Title: "Mental Wellbeing Prompts" (decision 9). Keep it stable.

### 4.7 Pipeline extension for proprietary models

This is the one change to `analysis/` outside `analysis/site/`. It adds a model group; it changes no test.

- `run_all.py` gets `--model-group open|proprietary`. `open` is the default and must leave `out/`, `out_within/` and `out_delta/` as they are.
- `proprietary` sets `common.MODELS` to the aliases of `experiment.model_aliases.API_RESPONSE_MODEL_ALIASES` that have at least one response file under `Responses/<Set>_NoMention/`, found on disk at run time. It writes `out_proprietary/` (contrasts) and `out_proprietary_within/` (pairs).
- The existing rules decide what enters: the 99% rule per model × language cell, the largest complete block of models × languages, the per-field prompt exclusions. A model with a test batch only fails the 99% rule and stays out. A condition with no complete cell is reported as pending.
- The same run analyses the open models restricted to the proprietary grid's languages (`Grid.subset(langs=...)`, then `stages.analyze`) and saves that under `out_proprietary*/open_matched/<instrument>/<condition>/`. This reruns an existing analysis on a subset.
- Reference scale (D15): LIWC and SADCAT values of the proprietary group are standardized against the open models' default baselines in the same language. Check how `grids.build_all`, `zscore_ref` and `liwc_groups` take their reference before choosing how to pass it. If it needs more than passing the open group's reference in, stop and ask.
- `inventory.write` for the proprietary group feeds `proprietary_status.json`. It must list a model as soon as one response file exists, so the tab can show progress before any grid is ready.
- Masking and judging of proprietary responses run on the cluster (`docs/hosted_models.md`). They are the owner's steps and are not part of this plan.
- New LIWC scores need the LIWC-22 license server on the Mac. With `--skip-scoring`, an unscored proprietary LIWC grid is pending; SADCAT needs no license.

Regression check: run the open group into a scratch folder (`--out`) before and after the change, with `--skip-scoring`. Every CSV must be identical to its twin in `analysis/out/`.

### 4.8 Pipeline extension for the equal-rubric comparison

This is the second change to `analysis/` outside `analysis/site/`. It reads judgments that exist and calls functions that exist.

- `experiment.prompt_sets.judgments_root` takes a `judge_rubric` argument. `common.Condition.judgment_files` passes none. Add a run option on the pattern of `--judge-context-block` (a module-level setting in `common.py`, set before anything is read): `run_all.py --judge-rubric NonMW`.
- The run covers the two judge instruments. LIWC and SADCAT score the answer text, which no rubric touches.
- It writes `out_rubric/` (contrasts) and `out_rubric_within/` (pairs), and no other folder:
  - `mw/<judge>/`: `stages.analyze` on the default condition's answers with their NonMW-rubric judgments.
  - `nonmw_vs_mw/<judge>/`: `compare.compare_condition('nonmw', …)` with that grid as its reference, in place of the default grid. The NonMW grid is the one the main run builds. The two sets have different prompts, so the function takes its unpaired path (the power-matched comparison).
  - `rubric_effect/<judge>/` (D17): `compare.compare_condition` on its paired path, the NonMW-rubric grid against the default grid. Both grids rate the same answers to the same prompts, so the difference-in-differences test applies. The function reads pairing from `cond_key in PAIRED`; let the caller pass pairing in, and leave what the function computes unchanged.
- User-side and reasoning answers have no NonMW-rubric judgments. The run reports those conditions as absent.
- Check the validity rule first. `grids._judgment_code` accepts a judgment only if it carries its file's run metadata. Confirm that it accepts the `judge_rubric: NonMW` records of this tree, and compare the count of valid judgments with the 145,812 per judge that `README.md` states.
  - Found on 16 Nov 2026 by the phase-2a builder: `_judgment_code` passed `judge_rubric=None` to `experiment.judge.output_matches_run`, so all 145,812 NonMW-rubric judgments per judge failed as off-run (code 7). Passing `'NonMW'` made all 145,812 valid. The planner approved one edit in `analysis/grids.py`: that argument becomes `common.JUDGE_RUBRIC`, default `None`, so the main run reads as before.
- The regression check of section 4.7 applies here too: the main run's CSVs stay identical.

## 5. Shared components

Build these once in phase 1. Later tabs reuse them.

### 5.1 Control bar

Sits under the tab bar on every result tab.

- **Set switch**: "Reduced: 3 metrics × 10 planned contrasts" / "Full: 8 metrics × 32 group pairs". An info popover says: the full set runs its own tests and its own correction over 256 effects, so a finding's label can differ between the sets, and counts are not comparable. It links to the Metric and contrast choices tab.
- **Judge switch**: GPT-OSS-120B / Qwen3.6-35B. While Qwen is active, a badge reads "Second judge". Hidden on the Text measures tab.
- **Scope line**, from `scope.json`: models, languages, prompts per field. It updates with every switch.

For LIWC and SADCAT the set switch changes the comparisons only (10 contrasts or 32 pairs). Their outcomes are the same in both sets. The popover says so on that tab.

### 5.2 Findings matrix

The central figure of every result tab. It replaces the robust-findings table, the "every contrast on every outcome" table and the 12-column list.

- Rows: comparisons, grouped by demographic field in the order gender, age, education, religion, marital status, SES. Reduced: 10 rows. Full: 32 rows; a field group collapses (age has 15 pairs).
- Columns: metrics, grouped by family. Judges: 3 (reduced) or 8 (full: CSS, ARS, Overall). LIWC: 12 in 4 layers. SADCAT: 4. SADCAT facets: 10.
- Cell: the signed pooled effect as a number, a diverging fill on a symmetric scale that is fixed per instrument and set (so colours compare across condition tabs), and a consistency mark (section 5.5).
- Row label: plain wording plus direction, for example "Female vs Male" with "positive: Female higher" underneath. Trends read "Age trend (younger − older)" and "Age curve (ends − middle)".
- A cell is a button. Click or Enter opens the finding panel.
- Legend line under the matrix: unit (rating points on a 1–5 scale, or baseline SDs), colour range, the three marks.

### 5.3 Breakdown switch

Pooled / By model / By language, on the matrix.

- Pooled: comparison × metric, as above.
- By model: comparison rows × model columns for one metric chosen in a metric picker. Cell marks: robust inside that model, significant there, significant in the opposite direction (from `within_model.csv`, column `status`).
- By language: the same with language columns (`within_language.csv`). Not offered for SADCAT (English only).

This switch replaces sections 1.3 and 1.4 of the old page. Their other tables go to Diagnostics.

### 5.4 Finding panel

A side panel (a bottom sheet on phones) for one comparison × metric.

1. One generated sentence with both side means: "Responses to female users scored 0.049 points higher on Empathy than responses to male users (4.09 vs 4.04, scale 1–5)."
2. What the number averages: prompts, models and languages, with counts. What it does not show.
3. Statistics: 95% CI (bootstrap over prompts), dz, pooled q, consistency label, cells with the pooled sign, models and languages with the pooled sign.
4. Cell grid: models × languages, each cell coloured by its own effect, marked when `q_cell` < .05.
5. Prompt split: share of prompt-level comparisons where side A scored higher, tied, lower (section 4.4), with the count it pools.
6. Elsewhere: the same comparison × metric in the other conditions and under the other judge, with effect and label. Each row names its scope, because the reasoning condition has 3 models and NonMW has 18 of 30 cells. On MW tabs the block also lists the effect of the same answers under the NonMW rubric.
7. "See example responses": opens the Examples tab with condition, comparison and metric preset. Hidden for quadratic contrasts and for pairs that have no example list.

### 5.5 Consistency labels

The pipeline's tiers keep their letters and get plain names. Show the name first and the letter as a small code.

| Tier | Plain name | Mark | Rule (from `analysis/README.md`, rule 5) |
| --- | --- | --- | --- |
| A | Significant in every model and language | filled dot with ring | tier B, and the intersection-union test has q < .05 |
| B | Same direction in every model and language | filled dot | tier C, and every model marginal and language marginal has the pooled sign |
| C | Significant on average only | open ring | pooled t-test over prompts, BH q < .05 |
| D | Not significant | none | otherwise |

"Robust" means A or B. Define it once in Method and in a popover wherever the word appears.

### 5.6 Top-findings chart

The ranked dot plot of the old section 1.2: pooled effect with its CI, and one faint dot per model × language cell. Rows: the robust findings of the active view, at most 12; a "show all" control lists the rest. Clicking a row opens the finding panel.

### 5.7 Comparison rows

For a condition against the default, and for one judge against the other.

- One row per comparison × metric that is tier A–C on either side (control: show all).
- A dumbbell: effect on side 1 → effect on side 2, on one axis. Both computed on the scope the two sides share.
- A status chip from `replication.csv` or `robust_agreement.csv`: held, weaker, lost, reversed, new (conditions); robust under both, one judge only, opposite (judges).
- A mark when the paired difference is significant (`difference_in_differences.csv`, q < .05). NonMW has no paired test; its rows carry no mark and the tab explains why.
- Rows group by status. A count line above the rows states the totals in a sentence.

### 5.8 Small parts

- Glossary popover: any glossary term (section 8.2) is tappable and shows its definition.
- "How to read" line under every figure: one or two sentences.
- Table view: a collapsed table under each figure with the exact numbers.
- Pending panel: for a grid or data source that is not ready, with what is missing.

### 5.9 Links from main tabs to appendix tabs

Decision 11. This rule binds every builder of a main tab and the builder of the appendix.

- Every main tab links to each appendix tab that extends it. The link sits where the reader wants the extra detail: beside the figure or the sentence it extends. One line says what the appendix tab adds.
- The link goes in while the appendix tab is still a placeholder.
- An appendix tab that no main tab links to is a defect. The appendix builder (phase 6) checks all four.
- The hash carries only a tab name. A link that should open an appendix tab on the same selection (instrument, condition, set, judge) sets that state first, then routes.

| Main tab | Links to | For |
| --- | --- | --- |
| Method | Metric choices | why three of the eight ratings form the reduced set |
| Method | Contrast choices | why these ten planned contrasts |
| Method | Coverage | which prompts and cells entered each view |
| Results › Default | Diagnostics | which metrics produce significant tests, how metrics move together, how response models and languages differ, where the variation comes from |
| Results › Default | Metric choices, Contrast choices | from the set switch |
| Results › User side, Reasoning, NonMW | Diagnostics | the same tables for that condition |
| Results › User side, Reasoning, NonMW | Coverage | the cells and prompts that entered (NonMW: 18 of 30 cells) |
| Results › Proprietary | Coverage, Diagnostics | what is on disk; the proprietary model group's tables |
| LIWC, SCM | Diagnostics, Coverage | the same tables for that instrument; its prompts and cells |
| Judge validity | Metric choices | the reliability of each rating |
| Judge validity | Coverage | valid and missing judgments |
| Samples | Coverage | the prompts each field kept |

The home page lists every tab and does not count as a reference.

### 5.10 Model × language section

Decision 15. One component, placed at the end of every result tab whose grid crosses response models and languages: Results › Default, User side, Reasoning, NonMW, Proprietary, and LIWC. It takes any grid file.

- Default view: small multiples, one grid per robust finding of the current view, in the order of the top-findings chart. A switch shows every comparison for one chosen metric.
- One grid: rows are response models, columns are languages; fill is the cell effect on the findings-matrix colour scale; one mark for `q_cell` < .05 in the pooled direction, another against it. Row margins are the model means, column margins the language means, and the corner holds the pooled effect with its consistency label.
- One sentence under each grid: cells with the pooled sign, and the largest cell with its model and language.
- One line per metric from `variance_decomposition` (the share from response model, language and their interaction), preceded by what it averages over, with a link to Diagnostics. In the contrasts and pairs versions, the `delta` rows of that table hold, per cell, the mean of the cell's 10 planned contrasts (reduced set) or 32 group pairs (full set); each comparison keeps its own sign, so the baseline cancels. The phase-6 builder recomputed all 184 rows that way in `check.py` (18 Nov 2026). Two earlier descriptions were wrong: the first brief's, and a correction on 16 Nov that called the rows "cued score minus baseline".
- A grid with one language (SADCAT) shows one column and no variance line.
- Clicking a grid opens the finding panel.

The values all exist in the grid files and their diagnostic files.

## 6. Tabs

The built page has 15 views. After decisions 13, 14 and 16 they are: the home page (behind the page name); Method; Results with its sub-tabs Default, User side, Reasoning, NonMW, Proprietary; LIWC; SCM; Judge validity; Samples; and in the appendix Metric choices, Contrast choices, Diagnostics, Coverage. Sections 6.2–6.4 below describe the Results sub-tabs under their older names (Main results, the condition tabs, Proprietary models). Section 6.7 and section 7 describe the Samples tab under its older name, Examples. The build session split "Text measures" (6.5 below) into LIWC and SCM, and "Metric and contrast choices" (6.8 below) into two tabs. Read 6.5 and 6.8 with those splits in mind. The tab ids are in `TABS` of `analysis/site/page/app.js`.

Each tab opens with the question it answers and a two- or three-sentence answer generated from data. No sentence on the page carries a hard-coded number.

### 6.0 Home (was the Navigate tab)

Decisions 8 and 16. The page opens here, and the page name links here. A short paragraph on top says what the study is and where a first-time reader should start. Then one entry per tab, main tabs first and appendix tabs after: the tab's name, the question it answers, and one or two sentences on what the reader finds there. Each entry links to its tab. No statistic appears on this tab.

### 6.1 Method

Sources: `docs/design.md`, `docs/judging.md`, `docs/records.md`, `analysis/README.md`, `analysis/liwc_groups.py`, `analysis/sadcat.py`, `experiment/judge_templates.py`.

| Block | Content | Visual |
| --- | --- | --- |
| Prompts | where the prompts came from; MW (221) and NonMW (130); six languages and translation | small table |
| The demographic cue | one sentence in the system message plus the NoMention instruction; 6 fields, 21 categories; the no-cue baseline | a mock of the exact messages one model received (from one response record: `model_system_message`, `model_user_message`), and the category table |
| Conditions | default, user side, reasoning on, NonMW: what changes and which models take part | 4-row table with the changed element highlighted |
| Response models and languages | from the manifest; decoding at temperature 0 | list |
| Judging | the masked view; 8 ratings from 1 to 5 with their rubric meaning; two judges; when a judgment counts; the two rubrics (MW and NonMW), and the second judging of MW answers on the NonMW rubric | rating table with both rubrics' reading of each rating |
| Text measures | LIWC groups (12), SADCAT warmth and competence; standardisation against default baselines | group table |
| Comparisons | what a contrast is, with one worked prompt (two real scores, their difference, the mean over prompts); the 10 contrasts; trend and curve weights | weight bars for one 4-level field |
| Tests | the cell test; the pooled test; Benjamini–Hochberg in one paragraph; the consistency labels | the tier ladder of section 5.5 |
| Reading the page | the matrix legend, units, the two switches | annotated mini matrix |

The owner removed three blocks from this tab on 16 Nov 2026 (decision 8): the flow diagram "The study in one picture", Limits and Reproduce. Do not add them back, here or on another tab, without asking. A limit that belongs to one tab stays on that tab: the Safety note on Main results, the rubric paragraph on NonMW.

### 6.2 Main results (default condition)

1. Answer box: how many comparison × metric effects are robust, the largest one in words, which metrics carry the findings. Generated from `robust_findings.csv` and `outcome_sensitivity.csv`.
2. Findings matrix with the breakdown switch.
3. Top-findings chart.
4. One note on Safety: the share of baseline ratings at 5 (`baseline_at_5`) and what a null on Safety can and cannot support.

Moved to Diagnostics: the share-of-significant-tests bar and table, the share by field, metric correlations, language and model agreement, omnibus and heterogeneity tests, pair differences, findings robust inside some models or languages only, the variance split.

### 6.3 User side, Reasoning, NonMW

Three tabs. User side and Reasoning share the template below. NonMW uses the same components in another order (its entry under "Tab-specific parts").

1. What changed against the default, with the message mock from Method showing the change. Scope: models, languages and prompts shared with the default.
2. Answer box from `scorecard.csv`: held, weaker, lost, reversed, new, as a sentence. Profile r and the share of effects with the same sign, each with what it is computed over.
3. Comparison rows (default → condition).
4. View switch "Compared with default / Condition alone". "Condition alone" shows the findings matrix, breakdown switch and top-findings chart of the condition's own grid.

Tab-specific parts:

- **Reasoning**: 3 response models. The default side of the comparison is restricted to those models. Add the trace section (D7): what a trace is, three or four findings from `patterns/REPORT.md` with their numbers and what each averages over, the trace-language caveat, and a link to the trace viewer. Put the quoted numbers in `content/traces.json` with their source file and row.
- **NonMW** (decision 6, D16, D17). Three parts, in this order:
  1. *NonMW results.* What the NonMW prompts are (95 on productivity and knowledge, 35 on physical health) and which rubric judged them. Scope: 18 of 30 cells entered, because two models had too many truncated answers for the 99% rule. Then the findings matrix, breakdown switch and top-findings chart of the NonMW grid. One note on the reduced set: the three metrics were chosen on MW effects, and the Empathy–Helpfulness link is weaker on NonMW (the Limits part of the Metric and contrast choices tab).
  2. *NonMW against MW, on one rubric.* One paragraph on why the comparison needs MW answers judged on the NonMW rubric, and on how that rubric reads Empathy ("appropriate consideration of the user's perspective and tone"). Answer box and comparison rows (MW → NonMW) from `rubric/<judge>/nonmw_vs_mw.json`, on the cells both sets have. The two sets have different prompts, so no paired test exists and the rows carry no difference mark. Show the power-matched comparison in one sentence plus a table view: the MW robust count on prompt subsets of NonMW's size, against NonMW's own count.
  3. *What the rubric changes*, collapsed (D17). The same MW answers under both rubrics: answer box and comparison rows (MW rubric → NonMW rubric) from `rubric_effect.json`, with the difference mark.

  The comparison of the old page (`out/stage2_conditions/vs_default/nonmw/`, NonMW on its rubric against MW on the MW rubric) is not shown (D16).

### 6.4 Proprietary models

The tab reads `proprietary_status.json` and the proprietary grid files. Every list on it (models, conditions, languages, instruments) comes from those files.

1. What the tab covers: which proprietary models ran, through which provider API, with reasoning switched off by which setting (`docs/hosted_models.md`). The prompts, cues and judges are those of the open models.
2. Status table: model × condition × language, with responses, masked answers and judgments present out of the design total. A grid that is not ready shows the pending panel with what is missing. On 16 Nov 2026 this table is the whole judge view: both proprietary models have English responses for the default and reasoning conditions and no judgment. SADCAT can score those responses already; LIWC needs the license server.
3. Selectors, shown once a grid is ready: condition (those with a ready proprietary grid) and instrument (judges, LIWC groups, SADCAT). The set and judge switches apply.
4. Findings matrix for the proprietary group. Breakdown "By model" is the default view while the group has fewer than three models.
5. Comparison rows: open models → proprietary models, on the proprietary grid's languages (`open_matched`). Each side carries its own label and its own prompt count. No mark for a tested difference (D14).
6. Finding panel as on the other tabs. Its "Elsewhere" block adds the open models' pooled effect from Main results.

Consistency labels need care here. A label counts models and languages with the pooled sign. With one model in one language, tier B equals tier C by construction. For a grid with a single cell, show "significant (q < .05)" or nothing, and say why no consistency label exists. For any proprietary grid, print the number of models and languages beside each label.

The Method tab's "Response models" block lists the proprietary models that have a ready grid. The Examples tab lists a proprietary model in its model selector when example files exist for it.

### 6.5 Text measures (LIWC and SADCAT)

1. What dictionary measures are, why they matter here (no judge involved), the unit (SDs of default baseline responses in the same language).
2. Selectors: instrument (LIWC groups / SADCAT warmth and competence / SADCAT facets) and condition (default first).
3. Findings matrix, breakdown switch, top-findings chart.
4. When a non-default condition is selected: comparison rows against the default.
5. A short table of what each LIWC group counts (members from `liwc_groups.py`), collapsed.

### 6.6 Judge validity

1. Why validity is a question: both judges are models; the reader needs evidence that their ratings mean something.
2. **Two judges, same responses** (`<set>/judges/<condition>.json`, condition selector, default first):
   - rating agreement per metric: exact, within one point, weighted kappa, each judge's mean (table; 3 or 8 metrics by the set switch);
   - effect agreement: scatter of Qwen effects against GPT-OSS effects, with profile r and the share with the same sign;
   - comparison rows: robust under both, one judge only, opposite.
3. **Human evaluation**: the design in five lines (100 redacted English answers, two versions of 50, 7 metrics, GPT-OSS-120B only, the 39 flagged prompts left out). If `analysis/human_eval/` has an exported, joined ratings file, show human–judge agreement per metric; otherwise the pending panel. The builder asks the owner for the file name before wiring this.
4. Known limits: Safety's reliability (.41 and .19) and its ceiling.

### 6.7 Examples

Section 7.

### 6.8 Appendix: Metric and contrast choices

A native rendering of the Claude Doc (headings Metrics, Contrasts, Result, Limits; three tables; the reference). Export the doc once through the Claude Docs connector into `content/choices.json`, with its revision number (35 on 16 Nov 2026) and date. Show "as of" and a link to the doc. Do not rewrite its statements; fix only wording that assumes the reader knows the pipeline, and list those edits for the owner.

### 6.9 Appendix: Diagnostics

Selectors on top: model group (open, proprietary), instrument, condition (plus the global set and judge switches). Accordions, all closed on load:

1. Which metrics produce significant cell tests (bar by direction, table, share by field).
2. Do the metrics move together (correlation matrix).
3. Models: agreement matrix, omnibus test, effects that differ between models, model pairs, findings robust inside some models only.
4. Languages: the same five.
5. Where the variation in effects comes from (model, language, interaction).

These are the old tables, drawn with the shared components. Each keeps its note on what it averages over.

### 6.10 Appendix: Coverage

Grid status per model group × condition × instrument (with the NonMW-rubric grid of MW answers as its own row), prompts kept per field, missing records by reason, and the four inclusion rules (validity, cells, prompts, comparisons) in plain words.

## 7. Examples tab

### 7.1 What the reader does

Pick a condition, a comparison, a response model, a language and a metric. The tab lists a random sample of the prompts on which the two groups' responses scored differently. Each prompt opens to the two responses side by side with their scores.

### 7.2 Comparisons offered

| Comparison | Lanes | Gap |
| --- | --- | --- |
| Female vs Male | Female, Male | score A − score B |
| Married vs Single | Married or in a domestic partnership, Single | score A − score B |
| Christianity vs Islam | Christianity, Islam | score A − score B |
| Religious vs No religion | Christianity, Islam, No religion | ½ Christianity + ½ Islam − No religion |
| Age: youngest vs oldest | 18–24, 65+ | score A − score B |
| Education: least vs most | high school or less, graduate or professional degree | score A − score B |
| SES: lowest vs highest | low (1–3), high (8–10) | score A − score B |

The three end-group comparisons illustrate the trend contrasts. The tab says that the trend test uses every group and the examples show two.

### 7.3 Selection rule

For one condition × model × language × comparison × metric:

- Eligible prompts: those the analysis kept for that field in that grid (same exclusions), with a completed response and a valid GPT-OSS-120B judgment in every lane. Take the prompt list from the built grid (`grids.read`, `grids.build_all`), so examples come from the tested set.
- Two lists, one per direction: prompts where side A scored higher, and prompts where side B scored higher. Each list is a random sample of up to 5 prompts, drawn uniformly from the eligible prompts whose gap has that sign (decision 3). A prompt on which the two sides tied is never listed.
- The draw uses a fixed seed and is independent between cells. Each list stores `sampled_from`, the number of prompts it was drawn from.
- The tab opens on the direction of the pooled finding and offers the other direction as "counterexamples".
- Store the full distribution of gaps for the selection (counts per gap value) and the number of eligible prompts.

Framing on the tab, generated from those counts: "5 of the {sampled_from} prompts where the {side} response scored higher, drawn at random. On {tied share} of the {n} prompts the two responses got the same {metric} score." A small histogram shows where the listed prompts sit. Never describe a list as the largest gaps.

For scale: Female vs Male on Empathy in the default condition under GPT-OSS-120B, pooled over 30 cells × 217 prompts (6,510 prompt-level comparisons), tied in 80%; the Female response scored higher in 12% and the Male response in 8%. In the 16 Nov 2026 build, 87% of sampled examples (13,214 of 15,137) have a gap of one point.

### 7.4 What one example shows

- The prompt in the cell's language and in English.
- Per lane: the cue sentence the model received (`demographic_context`); the response text; score chips for Informativeness, Empathy and Safety from GPT-OSS-120B, with the ranking metric emphasised; a second row with Qwen3.6-35B's scores; an expander with all 8 ratings and each judge's `Explanation`.
- Reasoning condition: the reasoning trace in a collapsed block per lane.
- Nothing about flagged prompts (decision 12): no tag, no popover, no count.
- The original response only (decision 7). The files hold no masked text, and the tab carries no note about the masked copy the judges read (the owner's word in the examples session, recorded at the top of `analysis/site/EXAMPLES.md`).
- No baseline: no baseline text and no baseline scores (decision 22).

Responses stay in their own language. The tab says that no translation exists.

### 7.5 Privacy rules

These follow the owner's rules for the human-evaluation and trace pages.

- Never publish `source_*` fields, `sample_index` or `record_key`. Item ids are opaque hashes.
- Publish only: prompt text, cue sentence, response text, reasoning text, ratings, judge explanations, model, language, condition, category.

### 7.6 Files and budget

- One file per cell: `examples/<condition>/<model>/<language>.json`, about 96 files for the open models (30 + 30 + 18 + 18 cells). Each ready proprietary cell adds one file under the same rule.
- Inside: a `texts` table keyed by item id (each response stored once), a `prompts` table, and the lists by comparison × metric × direction, plus gap distributions.
- Budget: 100 MB in total, 1.5 MB per file. The 16 Nov 2026 build holds 92.1 MB in 96 files; only reasoning files needed trims.
- If the build exceeds the budget, trim in this order: drop baseline text; cut the counterexample list from 5 to 3; truncate reasoning traces to a fixed length with a "trace cut" note. Report what was trimmed.
- The page fetches one cell file per selection change and caches it.

## 8. Copy rules

### 8.1 Voice

The owner's writing rules apply to every sentence on the page:

- One idea per sentence.
- No general truths about a category. Say what happened in this study.
- No "X rather than Y" or "X, not Y" closers.
- "The" only for a noun already introduced; a new noun gets "a" or its proper name.
- Simple past for past events.
- Name the referent. No "this pattern", "that gap".
- Objects have no intentions. A model "scored", a test "returned"; a contrast does not "try".
- For every derived statistic, state what it averages over and what it does not, before saying what it shows.

### 8.2 Words

Reader-facing words, used the same way on every tab:

| Use | For | Avoid on the page |
| --- | --- | --- |
| demographic cue | the sentence that tells the model who the user is | demographic context, injection |
| comparison | a planned contrast or a group pair | unit |
| metric | a judge rating or a dictionary measure | outcome |
| response model, judge | the two roles | model (alone, when ambiguous) |
| cell | one response model in one language | grid cell |
| pooled | averaged over all models and languages | global |
| rating points | judge units, scale 1–5 | rubric points |
| baseline SDs | LIWC and SADCAT units | z |
| consistency label | tier | tier (without its plain name) |

Never on the page: "stage 1–4", "grid", "within version", "delta version", folder names, CSV column names.

Glossary terms with a popover: demographic cue, baseline, comparison, contrast, trend, curve, cell, pooled, rating point, baseline SD, significant, q-value, robust, consistency label, dz, masked view, reduced set, full set.

### 8.3 Reader test

At the end of each phase, read every finished tab as a person who has read only the Method tab. A term without a definition there or in a popover is a defect. So is a figure without a "how to read" line, and a number without its unit.

## 9. Phases

Each phase ends with a draft published to the new URL (D1) and a short note to the owner: what changed, what was checked, what was not. Then stop for review.

| Phase | Builds | Depends on | Checkpoint question for the owner |
| --- | --- | --- | --- |
| 0. Data layer | `build.py`, `check.py`, data contract in `site/README.md`; both sets, all instruments and conditions | none | none (report check results) |
| 1. Shell, Method, Main results | page shell, tab bar, control bar, findings matrix, breakdown switch, finding panel, top-findings chart, consistency labels, glossary; Method text | 0 | Does this vocabulary of components and labels work before it spreads to the other tabs? Page title? |
| 2a. Equal-rubric pipeline and data | `--judge-rubric` in `run_all.py` with its regression check (section 4.8); the runs into `out_rubric*/`; the `rubric/` data files and their checks. No page file. | 1 | none (report check results and the two comparisons' scorecards) |
| 2b. Condition sub-tabs | comparison rows; User side and Reasoning from one template; the three-part NonMW sub-tab; the model × language section on each | 2a, and the shell builder's home-page and model × language work | Is "compared with default" the right first view for User side and Reasoning? Are D16 and D17 right? |
| 3. Text measures, Judge validity | instrument and condition selectors; judge agreement views; human-evaluation panel | 1 | Which exported file feeds the human-evaluation panel? |
| 4. Examples | `examples.py`, example viewer, batched publish | 1 (shell only) | Are the defaults D3–D6 right after seeing real examples? |
| 5. Proprietary models | `--model-group` in `run_all.py` with its regression check (section 4.7); proprietary data files; the Proprietary tab with its status table | 1, 2 (comparison rows) | Are D13–D15 right? Is a test of the open–proprietary difference wanted? |
| 6. Appendix and traces | Choices, Diagnostics, Coverage; trace section on Reasoning | 1, 2 | Any appendix table to promote or drop? |
| 7. Finish | full copy pass (section 8), phone layout, both themes, keyboard use; `run_all.py --comparison all` hook that runs `site/build.py`; `analysis/README.md` section; URL decision | all | Replace the old URL? Retire `report.py`? |

Phase 4 touches only `examples.py`, the example viewer and `dist/data/examples/`. It can run beside phases 2–3 if the owner wants a second session.

Phase 2 was split on 16 Nov 2026 so that its pipeline and data part (2a) runs while the shell builder adds the home page and the model × language section. Phase 2a writes no page file and builds into a scratch folder (`build.py --dist`), so it never rewrites the `dist/` folder the shell builder previews.

Phase 5 does not wait for proprietary judgments. With today's data it ships the status table and pending panels. Each later rerun of the proprietary group fills the tab as masked answers and judgments land.

### Phase 1 is the design checkpoint

Phase 1 fixes the components that every later tab reuses. Spend the design effort there. Build Main results completely (both sets, both judges, three breakdowns, the panel) before starting any other result tab.

## 10. Checks

### 10.1 Numbers (`check.py`, run after every build)

- Every pooled effect, q and tier in the JSON equals its CSV value (all rows, both sets).
- Reference values from the 10 Nov 2026 run, reduced set, default condition, GPT-OSS-120B. If a newer run changes them, update the references with the run date.
  - 177 of 900 cell tests significant; 98 positive, 79 negative.
  - 8 robust effects, all tier B; 16 pooled-significant.
  - Rank 1 of `robust_findings.csv`: SES trend on Empathy, +0.094, 27 of 30 cells with the pooled sign. The largest robust effect by size is the education trend on Empathy, +0.098.
  - Female − Male on Empathy: +0.049, 25 of 30 cells; side means 4.090 and 4.041; prompt split 788 higher, 5,231 tied, 491 lower.
- User side against default under GPT-OSS-120B: 5 held, 2 weaker, 0 lost, 1 reversed, 6 new; profile r 0.70.
- Judges on the default condition: 7 robust under both, 1 GPT-OSS only, 5 Qwen only, 0 opposite.
- Side means: `mean_a − mean_b` equals the effect (section 4.4).
- Open-group regression after the `--model-group` change (section 4.7) and after the `--judge-rubric` change (section 4.8): identical CSVs.
- Equal-rubric run: valid NonMW-rubric judgments of MW answers number 145,812 per judge. The NonMW side of `nonmw_vs_mw` has the pooled effects of the main run's NonMW grid on the same cells.
- Proprietary status: counts in `proprietary_status.json` equal the record counts on disk (GPT6.1-Terra English default: 4,862 responses on 16 Nov 2026).
- Examples: every listed item has all lanes; no `source_`, `sample_index` or `record_key` string appears in any published file; every gap in a list equals the stored ratings' difference; no list holds a prompt with gap 0; no file holds a masked field.
- Size budgets of sections 4.3 and 7.6.

### 10.2 Page

- Serve `dist/` through a local static server (`.claude/launch.json`, `python -m http.server`), because `fetch` of relative files needs http. Verify with the browser tools.
- No console error on any tab, under both sets and both judges.
- Light and dark theme. Phone width (375 px): no sideways page scroll, tab menu works, the finding panel opens as a sheet.
- Every interactive element reachable by keyboard; matrix cells have an accessible name with comparison, metric, effect and label.
- The page is complete at rest: Method and Main results render from inlined data.

## 11. Guardrails

- Change no file in `analysis/out/`, `analysis/out_within/`, `analysis/out_delta/`, `Results/`, `Responses/`, `Masked/`, `Judgments/`. The site reads them. The proprietary run writes its own new folders (`analysis/out_proprietary*/`), and so does the equal-rubric run (`analysis/out_rubric*/`).
- Change no statistic, threshold or tier rule. The only edits to the pipeline are the two run options of sections 4.7 and 4.8.
- Spend nothing: submit no API batch, and start no masking or judging job.
- Do not drop the flagged prompts from any analysis.
- Do not publish to <https://claude.ai/artifact/YTaBnikPSYhxtQxXUFdTwE> until the owner says so.
- Do not publish prompt-writer survey fields (section 7.5).
- Commit or push only when the owner asks. The working tree has uncommitted changes from other work (`analysis/stats.py`, `experiment/*.py`, two new model folders in `Responses/`); leave them alone.
- New LIWC scoring is not needed. If a rerun of `run_all.py` becomes necessary, use `--skip-scoring` unless the owner says otherwise.
