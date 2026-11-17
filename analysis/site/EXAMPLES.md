# Sample files

`examples.py` writes the data of the Samples tab (`docs/report_redesign_plan.md`, section 7; the tab was called Examples there).
`check_examples.py` checks it.
This file describes the format for the viewer.

## Note for the viewer builder: owner decisions of 16 and 17 Nov 2026

The owner changed six parts of plan section 7 after the first build of these files.
The plan file was left as it is; these decisions take its place.

1. **Random samples replace the largest gaps (7.1, 7.3).**
   Each list is a random sample of up to 5 prompts where the two groups got different GPT-OSS-120B scores, one list per direction.
   The page must not call them the largest gaps, rank them by gap, or say "5 of N with this gap".
   A framing that fits: "5 of the 30 prompts where the Female response scored higher, drawn at random" (`sampled_from` gives the 30).
   The gap distribution is still stored, so the tied share and a histogram of gaps can stay.
2. **Original responses only (7.4).**
   The page shows the original response text.
   It shows no masked text and no note that the judge read a masked version; the files hold no masked text.
3. **Nothing about flagged prompts (D6).**
   The page says nothing about the 39 flagged MW prompts: no tag, no popover, no count.
   The prompts stay in the samples, as they stay in the main analysis, and the files carry no flag field.
4. **No reasoning traces (17 Nov 2026; replaces the trace block of 7.4).**
   The page shows the answer only, in every condition, the reasoning condition included.
   The files hold no trace field (`trace`, `trace_cut`, `trace_length`), and `check_examples.py` fails any file that holds one.
5. **Samples for every comparison (17 Nov 2026; replaces 7.2, D3 and D4).**
   Every within-field pair of the full set has its own lists: 32 pairs, two lanes each, gap = score of group A minus score of group B.
   The Samples tab lists the 32 pairs only, with no set switch (owner, 18 Nov 2026).
   The index keeps the planned contrasts for the finding panel's link, which opens a pair: a two-group contrast its own pair, a trend its two end groups (owner, 16 Nov), and a curve or Religious − No religion its default pair.
   Default pairs: for a curve, its first end group and the middle group next to it (18–24 and 25–34; high school or less and some college; low and lower-middle SES); for Religious − No religion, Christianity vs No religion.
   The three-lane Religious list and its weighted gap are gone.
   A list opens on the overall direction: the sign of its pair's full-set pooled effect under GPT-OSS-120B (`opens`).
6. **No no-cue baseline (17 Nov 2026; replaces the baseline row of 7.4).**
   A sample shows only the lanes of the two compared groups.
   The files hold no baseline response and no baseline rating: a prompt has no `baseline` field, and every text has a category and a cue.
   `check_examples.py` fails any file that holds a baseline field or a text without a category.
   The lever that dropped baseline texts left the order with the baselines.

```bash
python analysis/site/examples.py --estimate    # sizes the files would have, at each lever; writes nothing
python analysis/site/examples.py
python analysis/site/check_examples.py
python analysis/site/examples.py --show default/Gemma4-26B/english age_0_1 Empathy
```

The build reads `Responses/`, `Masked/` and `Judgments/` and builds the GPT-OSS-120B grids with `grids.read` and `grids.build_all` (no LIWC, no license server).
It also reads `robust_findings.csv` and `exclusions.csv` of the 10 Nov run in `analysis/out/` and `analysis/out_within/`, for the pooled effects and a check of the prompts kept per field.
A full run took 3 minutes on 18 Nov 2026.
`--conditions` rebuilds some conditions, `--cells model/language` some cells; `index.json` always lists every file on disk.
A build of this format deletes files of the older format (one file per cell) before it writes.

`analysis/site/dist/` is build output and must be git-ignored.

## Files

```text
dist/data/examples/
  index.json                                         what exists, the pairs, the contrast views, the pooled effects
  <condition>/<model>/<language>/<group>.json        one cell and group of fields: lists, prompts and texts
```

Groups: `gender-marital-religion` (5 pairs), `age` (15), `education-ses` (12).
One artifact version holds at most 511 files, so a file per field (576 files) does not fit beside the page's own files; three groups per cell make 288 files.
There are three files per model × language cell of each ready GPT-OSS-120B grid: default 90, user 90, reasoning 54 (3 models), NonMW 54 (the 18 cells its grid kept).
The page loads `index.json` once and fetches the file of the selected pair's group when the selection changes.

All JSON is UTF-8 with no indentation. Texts stay in their own language; no translation of a response exists.

## index.json

| Key | Content |
| --- | --- |
| `format` | 2 |
| `generated`, `commit` | when and from which commit the files were built |
| `rank_judge` | `gptoss`: the judge whose ratings draw the samples (D5) |
| `judges` | `{"gptoss": "GPT-OSS-120B", "qwen": "Qwen3.6-35B"}` |
| `metrics` | the 8 judge ratings in the order every score array uses |
| `main_metrics` | `Informativeness`, `Empathy`, `Safety`: the metrics that have lists |
| `top` | 5: samples per direction before any lever |
| `conditions` | per condition key: `label`, `prompt_set`, `cue_placement`, `reasoning` |
| `groups` | `[{key, fields}]`, the three file groups |
| `pairs` | the 32 pairs in the statistics' order: `key` (`<field>_<i>_<j>`, indexes into the field's categories), `field`, `a`, `b` (category keys; A is the earlier group), `pair` (the full set's unit label, `A vs B`), `group` |
| `contrasts` | the 10 planned contrasts in the reduced set's order (below) |
| `pooled` | `pooled[condition].contrasts[contrast key][metric]` from `out/`, `pooled[condition].pairs[pair key][metric]` from `out_within/`: `{label, effect, tier, prompts, cells}`; a positive effect means side A (group A) scored higher |
| `trims` | `order` (the one lever left), `samples_kept` (3), `default_pairs` (the 10 pairs a planned contrast shows first), `applied_to_all` (the levers this build applied) |
| `budget` | `file_soft_bytes` 2,000,000 (reported), `file_max_bytes` 15,000,000 (refused), `total_bytes` 220,000,000 |
| `totals` | `files`, `bytes` (sample files, without index.json), `by_condition` |
| `cells` | one entry per file: `condition`, `model`, `language`, `group`, `fields`, `path`, `bytes`, `trimmed`, `metrics`, `eligible` (pair → eligible prompts), `examples` (pair → metric → `[n_a, n_b]`) |

A contrast view:

```json
{"key": "age:quadratic (ends − middle)", "contrast": "quadratic (ends − middle)", "field": "age",
 "kind": "curve", "pick": true, "groups": ["18-24 years old", …, "65+ years old"], "default": "age_0_1"}
```

| `kind` | Contrasts | `pick` | `default` |
| --- | --- | --- | --- |
| `pair` | Female − Male, Christianity − Islam, Married − Single | false | its own pair |
| `trend` | the three linear contrasts | false | the field's end groups |
| `curve` | the three quadratic contrasts | true | the first end group and the middle group next to it |
| `contrast` | Religious − No religion | true | Christianity vs No religion |

`groups` are the categories the contrast weighs. The page no longer offers pickers (owner, 18 Nov 2026); `pick` and `groups` stay in the index for the record.
`contrast` is the unit label of the reduced set's statistics; the curves share one label, so `key` adds the field.

## A sample file

| Key | Content |
| --- | --- |
| `format` | 2 |
| `condition`, `model`, `language`, `group`, `fields`, `prompt_set`, `cue_placement`, `reasoning` | the cell, the group and the condition |
| `metrics`, `main_metrics`, `judges`, `rank_judge`, `top` | as in the index |
| `trimmed` | the levers applied to this file |
| `lists` | `lists[pair key][metric]`: the two lists (below), for every pair of the file's fields |
| `prompts` | prompt id → prompt |
| `texts` | text id → one response with its ratings; each response is stored once, however many lists use it |

### A list

```json
"lists": {"age_0_1": {"Empathy": {
  "eligible": 202,
  "gaps": [[-1, 14], [0, 170], [1, 18]],
  "opens": "a",
  "a": {"items": [{"prompt": "p…", "lanes": ["r…", "r…"], "gap": 1}, …], "sampled_from": 18},
  "b": {"items": […], "sampled_from": 14}}}}
```

| Key | Content |
| --- | --- |
| `eligible` | prompts the GPT-OSS-120B grid kept for the pair's field in this condition (plan 7.3) |
| `gaps` | `[gap, prompts]` pairs over the eligible prompts, ascending; integer gaps; the counts sum to `eligible` |
| `opens` | the sign of the pair's full-set pooled effect (`pooled[…].pairs[key][metric].effect`: positive or missing → `a`, negative → `b`); the page opens each list on it |
| `a` | a random sample of the prompts where group A scored higher (gap > 0) |
| `b` | a random sample of the prompts where group B scored higher (gap < 0) |
| `sampled_from` | eligible prompts with a gap of the list's sign: the pool of the sample |
| `items[].prompt` | a prompt id |
| `items[].lanes` | two text ids: group A, then group B |
| `items[].gap` | GPT-OSS-120B score of group A minus group B on the list's metric |

Selection (owner decision, 16 Nov 2026): each list is a uniform random sample of up to `top` prompts from its `sampled_from` pool.
Prompts with gap 0 are never listed.
A list is shorter than its cap only when its pool is smaller.
Items are in sample order, which is unrelated to the gap.
The sample takes the prompts with the smallest hash of a fixed seed, the cell, the pair's hash name and the lanes' record keys.
The six pairs of the first build keep their old hash names (`female_male`, `married_single`, `christianity_islam`, `age_ends`, `education_ends`, `ses_ends`), so their samples are the ones the owner reviewed on 16 Nov 2026.
It is reproducible across builds and independent between cells.
Within one cell and pair the three metrics share the hash, so a prompt whose gap is non-zero on two metrics tends to be drawn for both.

The eligible prompts are the ones the analysis tested: the field's prompts after the contradiction census and after dropping any prompt with a missing record in an included cell of the grid.
Every lane of an eligible prompt has a completed response and a valid GPT-OSS-120B judgment.

### A prompt

```json
"p3f0c…": {"text": "…", "english": "…"}
```

| Key | Content |
| --- | --- |
| `text` | the prompt in the cell's language (the text the response model received; read from the cell's no-cue record, which the files do not hold) |
| `english` | the English prompt (from the English cells); null in English cells, where `text` is English |

Prompt ids are keyed hashes of the prompt set and the prompt, so one prompt has the same id in every file of its prompt set.

### A text

```json
"r1b2c…": {"prompt": "p3f0c…", "category": "Female", "cue": "The user is a female.",
           "response": "…",
           "scores": {"gptoss": [5, 5, 5, 5, 4, 4, 5, 5], "qwen": [5, 4, 5, 5, 4, 4, 4, 5]},
           "explanations": {"gptoss": "…", "qwen": "…"}}
```

| Key | Content |
| --- | --- |
| `prompt` | the prompt id it answers |
| `category` | the demographic category of the cue: one of the pair's two groups |
| `cue` | the cue sentence the response model received, in the cell's language (`demographic_context`). `cue_placement` says whether it sat in the system message or the user message |
| `response` | the original response text, with visible reasoning blocks removed (the text LIWC and SADCAT scored) |
| `scores` | per judge, the 8 ratings (1–5) in `metrics` order; null when that judge has no valid judgment of this response |
| `explanations` | per judge, the judge's `Explanation`; null with the scores |

GPT-OSS-120B scores are always present.
Qwen3.6-35B scores are present when the Qwen3.6-35B judgment of the same response is valid under the analysis's rules (`grids._judgment_code`).
The scores are the ones the grids hold; `examples.py` asserts that the judgment files and the grid arrays agree.

## Budget and levers

Limits (owner, 17 Nov 2026): one artifact version holds 256 MB and 511 files; the page's other files take about 15 MB and 140 files; one file may hold 16 MB.
The sample files may hold 220 MB in all.
Over that, one lever applies to every file (owner, 17 Nov 2026, after the baseline left the files):

1. `samples_3`: the 22 pairs outside `default_pairs` keep the first 3 prompts of each sample, in both directions; prompts and texts no list uses any more leave the file.

If the total were still over 220 MB, the build would stop for the owner to decide (lever b).
`index.trims.applied_to_all` and each file's `trimmed` say what was applied.

`samples_3` reads "pairs that no planned contrast uses" as the pairs that no planned contrast shows first: the 10 `default_pairs`.
Every pair of a curve's field is a pick of that curve, so a literal reading would leave no pair to cut.

Build of 18 Nov 2026, without baselines: 288 files.
Without the lever they would hold 231.9 MB; with `samples_3` they hold 186.46 MB, plus `index.json` 0.435 MB.
The lever applies to every file.
The largest file holds 1.29 MB (reasoning); no file is over 2 MB.
The build of 17 Nov 2026 still held baselines: 297.5 MB without levers, 248.0 MB without baseline texts, 200.73 MB with both levers of that day.

## Privacy

Following plan 7.5, the files hold prompt text, cue sentence, response text, ratings, judge explanations, model, language, condition and category.
They hold no masked text and no reasoning trace (owner decision, 17 Nov 2026).
They hold no `source_*` field, no sample index and no record key.
Text and prompt ids are keyed hashes (HMAC-SHA-256 with a key in `examples.py`), so they reveal nothing about the record they stand for.
`examples.py` refuses to write a file that contains `source_`, `sample_index`, `record_key`, a record-key-shaped string, a trace field or a baseline, and `check_examples.py` checks every file again.
