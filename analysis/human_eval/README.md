# Blind human evaluation of the GPT-OSS-120B judge

Coauthors rate redacted English answers on the seven MW rubric metrics, through two
claude.ai artifacts. Each serves 50 of the 100 drawn answers:

| Version | Link | Slug |
| --- | --- | --- |
| A | [Mental Wellbeing Response Ratings (Version A)](https://claude.ai/artifact/WAS2nVomvTpw9AHSMRG77R) | `ec2a240d-41e1-40e9-acba-eb654a43efe4` |
| B | [Mental Wellbeing Response Ratings (Version B)](https://claude.ai/artifact/TPjcFRbkA3kXQm9x6UFz3r) | `d5ba39de-6a24-458d-a915-7ad4cd2c8669` |

Version A is the artifact that first served the 5 Nov draw. Each artifact has its own data
store, so a coauthor's ratings in A and in B are kept apart.

| File | What it is |
| --- | --- |
| `sample.py` | Draws the items and splits them into versions A and B. Seeded, so a rerun gives the same files. |
| `SAMPLING.md` | The counts the draw and the split achieved. |
| `FLAGGED_PROMPTS.md` | The 39 MW prompts left out of the draw, by group, with their text. |
| `key.csv` | Item id → version, model, field, category, prompt, band, judge scores, weight. Never published. |
| `page/index.html` | The page both artifacts serve. |
| `page/A/items.json`, `page/B/items.json` | Each version's items, published as that artifact's `items.json`. Each holds only item id, prompt and redacted answer, plus the judge's note and rubric. |
| `rerate_sample.py` | Picks each version's 10 re-rate items (seed 20261203) and writes them as `rerate` into that version's `items.json`. Rerun it after `sample.py`, which drops the field. |
| `export.py` | Joins the ratings, highlights and re-ratings downloads of both versions to `key.csv`. |
| `agreement.py` | Agreement between raters, between each rater and each judge (GPT-OSS-120B, Qwen3.6-35B), and between the judges, per version and metric. Reads `ratings/ratings_joined.csv`; writes `ratings/agreement_<version>.csv` and `.json`. |
| `agreement_page.py`, `agreement_page.html` | Build the shareable agreement page from `ratings/agreement_<version>.json`, with the raters anonymised as Rater 1 and Rater 2 (in name order). Writes `ratings/agreement_page_<version>.html`. Version B is published at [Human Eval Agreement](https://claude.ai/artifact/PLuzLVE5KMp6PmDrXeZWKf). |

## Design

- Pool: system-side NoMention answers of the five response models to the MW prompt set, as
  the `neutral_masked` judge read them (`Masked/`), with a completed GPT-OSS-120B judgment.
  No baselines. 145 of the 221 prompts were translated into English from the language the
  respondent wrote in.
- Flagged prompts (6 Nov 2026): 39 prompts are left out of the pool, listed in
  `FLAGGED_PROMPTS.md`. They describe a past chat instead of being the message, read as a
  summary or several requests, or are garbled or refer to context they never give. The 39
  produce 56% of the pool's low-band answers. They are left out of the human evaluation only; the main
  analysis keeps all 221 prompts (the user's decision of 6 Nov 2026). The 5 Nov draw had 25 items on
  the 39 prompts, so all 100 were redrawn with a new seed; every item and id is new.
- 20 items per model; one answer per prompt; every demographic category in equal numbers
  within its field (age and religion 18 items each, the other four fields 16 each).
- Bands from the sum of the judge's seven scores, 8 low / 6 mid / 6 high per model. `weight`
  in `key.csv` restores each model's band shares in the pool.
- Raters see the judge's note, the prompt and the answer, in the judge's order. The rubric
  text is cut from the judge's rendered prompt, so it matches what GPT-OSS-120B read.
  Raters do not score Overall.
- Versions (6 Nov 2026): the 100 split into A and B, 50 each. Each model x band cell
  splits in half, so each version has 10 items per model, 4 low,
  3 mid and 3 high. Categories, fields and model x field counts split as evenly as their
  sizes allow. The weights in `key.csv` hold within each version, because each version
  keeps the 8/6/6 band shares per model.
- No practice items (6 Nov 2026). Each rater gets their version's 50 in their own random
  order. The order is stored with the rater, so it survives reloads and devices.
- Re-rating (3 Dec 2026, after the first Version B results): a **Re-rate** tab, locked until
  the rater has given all seven scores on all 50 items. It then serves 10 of the 50 again, so
  each rater's second scores can be set against their first. Every rater of a version gets the
  same 10, each in their own random order. The 10 hold 2 items per response model and
  4 low / 3 mid / 3 high GPT-OSS bands, drawn at random within those constraints
  (`rerate_sample.py`). The round hides the rater's first scores, notes and highlights, and
  takes no highlights; the Notes box works. The page asks raters not to look up their first
  scores; it does not stop them (the Rate tab's review still shows them).
  The owner sees **Unlock for me (preview)** on the lock screen: it opens the round in that page
  only, writes nothing to the store, and ends on reload.

## Storage

The page uses the artifact `db`. Documents:

- `ratings/<rater id>`: version, item order, counts, timestamps. No name: the page reads
  the rater's name from their claude.ai account when it shows it (6 Nov 2026). Profiles
  saved by the first page version also hold the name the rater typed, used only as a
  fallback.
- `ratings/<rater id>/items/<item id>`: the seven scores, `complete`, `notes` (optional
  free text, added 11 Nov 2026), timestamps, `elapsed_ms` (time the item was open before
  the last score or note change).
- `ratings/<rater id>/rerate/<item id>`: the re-rate round's scores, in the same shape as
  `items`, plus `set: "rerate"` (added 3 Dec 2026). The rater document then also holds
  `rerate_order` (the rater's order of the 10), `rerate_started_at` and `n_rerate_done`.
- `highlights/<rater id>`: a marker document so others can find the rater's highlights.
- `highlights/<rater id>/items/<item id>`: `list` of the rater's highlights on the item
  (added 11 Nov 2026). Each holds `field` (prompt or answer), `start`/`end` offsets in the
  rendered text, `quote` (the exact text slice, used to place the highlight), `shown`
  (the selection with line breaks, for reading), `comment`, timestamps.

Rules: a rater (Contributor or Editor) reads and writes only their own subtree; only the
owner reads every rater's. Highlights are the exception: every rater (Contributor or
above) can read every rater's highlights, and writes only their own. The page shows another
rater's highlights on an item only after the viewer has given all seven scores on it (user's
choice, 11 Nov 2026), so first scores stay independent; the rules do not enforce that wait. The `user` capability declares the `profile` scope, so the
owner's Progress tab and CSV show each rater's current claude.ai name. Raters see only
their own. Checked against the live store with test documents, then
deleted: version A on 5 Nov 2026, version B on 6 Nov 2026. A rater's id is the same in
both artifacts.

## Sharing

Share each artifact from its page on claude.ai, with the coauthors assigned to that
version.

- Coauthors in your claude.ai organization: give each **Contributor** access.
- Coauthors outside it: invite each by email as **Editor**, and leave link sharing off.
  Outside Editors can write only while the artifact has no public link. Viewers and
  Commenters cannot save scores.

Ask one coauthor to rate one item first, then check that their row appears in the
Progress tab.

## Export

In each artifact, open **Progress** → **Download ratings (CSV)** and save the file into
`ratings/` here. The file names carry the version. Then:

```bash
python3 analysis/human_eval/export.py
```

`export.py` reads every file in `ratings/`. A rating found in several downloads counts
once, from the copy with the latest `updated_at`.

For the re-rate round, also save **Progress** → **Download re-ratings (CSV)** into `ratings/`.
`export.py` recognises it by its `position` column and keeps it out of `ratings_joined.csv`.
It writes `ratings/rerate_joined.csv`: one row per version × rater × re-rated item, with the
first scores (`h1_<metric>`) beside the second (`h2_<metric>`), both notes, the judge scores
and the item's key columns.

```bash
python3 analysis/human_eval/agreement.py
```

`agreement.py` keeps, per version, the raters who completed every item of that version
(`--min-items` lowers the bar) and lists the others. Version B's download of 2 Dec 2026
holds 3 ratings by the owner from 6 Nov 2026 (5 to 26 seconds each), page tests that this
rule leaves out. Per metric and for the sum of the seven, it prints Spearman's rho, the
quadratic-weighted kappa and Goodman-Kruskal gamma (gamma counts only the answer pairs both
scorers separate, so ties drop out), each with a 95% item-bootstrap interval, Pearson r,
mean differences, exact and
within-1 agreement, Krippendorff's alpha over the kept raters, and mean sums by GPT-OSS band.

```bash
python3 analysis/human_eval/agreement_page.py --version B
```

`agreement_page.py` fills the page's prose from the JSON and checks each claim the prose
makes (`{{assert:...}}` placeholders). It stops if new data break a claim, if a value is
missing, or if a rater's name would appear on the page. The prose was written for the
Version B ratings of 30 Nov 2026. Publish `ratings/agreement_page_B.html` over the same
artifact to keep its link.

## Adding a language later

Rerun the draw with `LANGUAGE` changed in `sample.py`, writing to a new folder. The page
reads the note and rubric from the items file, so the rubric comes from the judge's own
template in that language. The flagged-prompt lists hold sample indices, so they carry
over to other languages. The page's instructions and
labels are written in English in `index.html` and need translating separately.
