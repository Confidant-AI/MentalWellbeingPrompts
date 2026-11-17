# Proprietary data files

Data of the Proprietary sub-tab (plan sections 4.3, 4.7 and 6.4). Written by `build_proprietary.py`; `build.py` does not call it yet.

```bash
python analysis/run_all.py --model-group proprietary --comparison all --skip-scoring
python analysis/site/build_proprietary.py --dist /path/to/build
```

The first command writes `analysis/out_proprietary/` (reduced set, contrasts) and `analysis/out_proprietary_within/` (full set, pairs). It reads the open models too, and takes about as long as the read of the main run.
The second writes into `<dist>/data/` only and ends with a count check. `--dist` is required, so the script never rewrites `analysis/site/dist/` by accident.

## The model group

- The models are the aliases of `API_RESPONSE_MODEL_ALIASES` (`experiment/model_aliases.py`) with at least one response file under `Responses/<Set>_NoMention/`. The run finds them on disk.
- Grids follow the rules of the main run: 99% of a model × language cell's records hold a value, the largest complete block of models × languages, the per-field prompt exclusions.
- A condition with responses and no judgment file is `pending` with the note `no judgments yet`. A condition with no response file is `absent`.
- LIWC and SADCAT values are in SDs of the open models' default-condition baselines in the same language (D15). `scale.csv` of a proprietary grid therefore equals the open default grid's.
- `open_matched/<instrument>/<condition>/` holds the open models' grid of the same condition and instrument, cut to the languages of the proprietary grid. Its cells, prompts and exclusions are the main run's.
- No test compares the two groups (D14).

## Files

| File | Holds |
| --- | --- |
| `proprietary_status.json` | the status of the group; always written |
| `<set>/proprietary/<instrument>/<condition>.json` | a ready grid of the group; written only for ready grids |
| `<set>/proprietary/open_matched/<instrument>/<condition>.json` | the open models on that grid's languages |

`--diag` also writes a `.diag.json` beside each grid file, in the format of `build.py`'s diag files. It is off by default: plan 4.3 lists the grid files only, and a grid of one language has no variance lines.
Size: a stand-in test with every grid ready (one model × six languages, all four conditions) gave 80 grid files and the status file, 11.7 MB in all, without `--diag`. With English-only proprietary grids the files are smaller, but each ready grid adds two files per set to the 250-file budget of the page.

Grid files have the format of `build.grid_file` (`README.md`, Data files), with three changes:

- `mean_a`, `mean_b` and `side_means_source` are null. No `Results/` table covers these grids.
- `model_group` is `proprietary` or `open`; `single_cell` is true for a grid of one model × language cell.
- A one-cell grid has `pooled: null`, `within_model: null` and `within_language: null`, and every diagnostic table is null. `stages.analyze` runs no pooled test on one cell. The cell tests are there.
- LIWC and SADCAT files of the group carry `reference_scale`, a sentence naming the reference.
- An `open_matched` file carries `matched_to`: the languages, the proprietary models and the proprietary grid's common prompt count.

### `proprietary_status.json`

| Key | Holds |
| --- | --- |
| `models` | one entry per proprietary model: `key`, `provider`, `api_model`, `reasoning_off_by` (from the Responders table of `docs/hosted_models.md`), `reasoning` (whether the model has a reasoning condition) |
| `open_models` | the open models of the matched grids |
| `conditions`, `languages`, `judges`, `fields` | the design lists, from `common.py` |
| `reference_scale` | the LIWC and SADCAT reference in words |
| `runs` | per set: `run.json` facts (`generated`, `commit`, `models`, `ready`, `open_matched`, `prompts_design`, `unscored_texts`, `responses`) |
| `status` | one row per condition × model × language (`00_inventory/status.csv`), columns below |
| `grid_status` | per set: one row per condition × instrument (`00_inventory/grids.csv`): `status` (ready, pending, absent), `note`, design and included cells, models, languages, common prompts |
| `cells` | one row per condition × instrument × model × language (`00_inventory/cells.csv` of the reduced set): records expected, records with a value, coverage, holes by reason, `included` and `reason`. This is what a pending panel lists as missing. |
| `open_matched` | per set: `open_matched/index.csv`: one row per ready proprietary grid, with the open side's models, cells and common prompts beside the proprietary side's |
| `files` | the grid files this build wrote |

Columns of `status`:

| Column | Meaning |
| --- | --- |
| `prompts` | prompts of the condition's set, as the open models answered them (MW 221, NonMW 130 on 17 Nov 2026) |
| `design` | records of the design: (1 baseline + 21 categories) × `prompts`; 4,862 for MW |
| `files_design`, `response_files` | response files expected (7: the baseline and six fields) and present |
| `response_records` | records in those files |
| `responses` | completed responses that belong to the cell, the rule of the grids |
| `masked_files`, `masked` | masked files present; masked records whose masking status is `masked` and whose source fingerprint matches the response |
| `judgment_files_<judge>`, `judgments_<judge>` | judgment files present; valid judgments (`00_inventory/judgments.csv` has every judgment status) |

The user side reads the default condition's baseline file. Its baseline records are therefore those of the default condition.

`unscored_texts` counts the distinct texts of completed responses with no cached score: `liwc_<language>` and `sadcat_english`, per condition and over all (`all`). With `--skip-scoring` those grids stay pending.

## Checks

`build_proprietary.py` ends with plan 10.1's status check: for every row, `response_records` equals the records in the response files on disk, and `responses` is at most the completed records there and at most the design. It exits 1 on a failure.
