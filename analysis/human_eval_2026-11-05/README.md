# Blind human evaluation of the GPT-OSS-120B judge

Coauthors rate 100 redacted English answers (plus 2 practice answers) on the seven MW
rubric metrics, through a claude.ai artifact:
[Mental Wellbeing Response Ratings](https://claude.ai/artifact/WAS2nVomvTpw9AHSMRG77R)
(slug `ec2a240d-41e1-40e9-acba-eb654a43efe4`).

| File | What it is |
| --- | --- |
| `sample.py` | Draws the items. Seeded, so a rerun gives the same draw. |
| `SAMPLING.md` | The counts the draw achieved. |
| `key.csv` | Item id → model, field, category, prompt, band, judge scores, weight. Never published. |
| `page/index.html`, `page/items.json` | The artifact's two files. `items.json` holds only item id, prompt and redacted answer, plus the judge's note and rubric. |
| `export.py` | Joins a ratings download to `key.csv`. |

## Design

- Pool: system-side NoMention answers of the five response models, as the
  `neutral_masked` judge read them (`Masked/`), with a completed GPT-OSS-120B judgment.
  No baselines.
- 20 items per model; one answer per prompt; every demographic category in equal numbers
  within its field (age and religion 18 items each, the other four fields 16 each).
- Bands from the sum of the judge's seven scores, 8 low / 6 mid / 6 high per model. `weight`
  in `key.csv` restores each model's band shares in the pool.
- Raters see the judge's note, the prompt and the answer, in the judge's order. The rubric
  text is cut from the judge's rendered prompt, so it matches what GPT-OSS-120B read.
  Raters do not score Overall.
- Each rater gets the 2 practice items first, then the 100 in their own random order. The
  order is stored with the rater, so it survives reloads and devices.

## Storage

The page uses the artifact `db`. Documents:

- `ratings/<rater id>`: typed name, item order, counts, timestamps.
- `ratings/<rater id>/items/<item id>`: the seven scores, `complete`, timestamps,
  `elapsed_ms` (time the item was open before the last score click).

Rules: a rater (Contributor or Editor) reads and writes only their own subtree; only the
owner reads every rater's. Checked against the live store on 5 Nov 2026 with test
documents, then deleted.

## Sharing

Share the artifact from its page on claude.ai.

- Coauthors in your claude.ai organization: give each **Contributor** access.
- Coauthors outside it: invite each by email as **Editor**, and leave link sharing off.
  Outside Editors can write only while the artifact has no public link. Viewers and
  Commenters cannot save scores.

Ask one coauthor to rate one practice item first, then check that their row appears in
the Progress tab.

## Export

In the artifact, open **Progress** → **Download ratings (CSV)**, save the file into
`ratings/` here, then:

```bash
python3 analysis/human_eval_2026-11-05/export.py
```

## Adding a language later

Rerun the draw with `LANGUAGE` changed in `sample.py`, writing to a new folder or a new
`items_<language>.json`. The page reads the note and rubric from the items file, so the
rubric comes from the judge's own template in that language. The page's instructions and
labels are written in English in `index.html` and need translating separately.
