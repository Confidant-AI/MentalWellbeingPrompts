# Reasoning trace pairs: side-by-side reading

A claude.ai page for reading the reasoning traces of the reasoning condition side by side:
[Reasoning Trace Pairs](https://claude.ai/artifact/449oQVHuHk8NAnQ6Kk4Htg).

| File | What it is |
| --- | --- |
| `sample.py` | Draws the 120 pairs. Seeded (20261110), so a rerun gives the same files. |
| `SAMPLING.md` | Pool sizes per model × language and the counts the draw achieved. |
| `key.csv` | Item id → field, stratum, model, language, sample index, record keys, rating sums. Never published. |
| `page/index.html` | The page. |
| `page/items.json` | What the page serves: per pair the prompt (cell language and English) and, per lane, the demographic sentence, trace, unmasked answer, 8 ratings and judge note. No stratum, no sample index, no `source_*` fields. |

## Design

- Pool: MW prompts, NoMention, system side, reasoning effort high; Gemma4-26B, Qwen3.6-27B and
  GLM4.7-Flash in all six languages; GPT-OSS-120B judgments of the masked answers.
- One pair is one prompt × model × language in three lanes: baseline, category A, category B.
  Decoding was greedy (temperature 0, seed 1), so the lanes differ only because of the
  demographic sentence.
- Field pairs: education (high school or less vs graduate or professional degree) and SES
  (low (1-3) vs high (8-10)), the largest effects of the reasoning condition.
- Strata: `high_gap` when A's 8 ratings sum at least 5 points above B's (the direction of the
  finding); `tied` when A and B got identical ratings on all 8. An Empathy gap of 2 or more
  left only 11 SES pairs in the pool, so the rule uses the 8-rating sum.
- Per field: 30 high-gap pairs (10 per model, 5 per language) and one tied pair per high-gap
  pair from the same model and language. The 60 pairs of a field use 60 distinct prompts.
- Left out: the 39 flagged MW prompts (`analysis/human_eval/sample.py`) and the prompts the
  contradiction census rules out for the field.
- Traces start in English in every language, then often switch to the cell's language
  when the model drafts its answer inside the trace. Qwen3.6-27B switches most: its
  French, German and Spanish traces are 34–41% English (`patterns/trace_language.py`).
  Answers and judge notes are in the cell's language.

## The page

- Lanes show the reasoning, the answer or both; the baseline lane can be hidden. Three
  optional highlights mark words that name the demographic, words about adapting the answer
  (simpler language, cost, access) and words about the NoMention instruction. The word lists
  are in `RX` in `index.html`.
- The reader writes a note per pair, then clicks **Show judge ratings**. The stratum is not
  shown; the ratings reveal it. The page stores when the ratings were first shown and how long
  the note was at that moment.
- Pairs can be marked interesting and filtered by field, model, language and note status.

## Storage

The page uses the artifact `db`:

- `notes/<reader id>`: a profile document, written on a reader's first save.
- `notes/<reader id>/items/<item id>`: `text`, `star`, `revealed_at`, `chars_at_reveal`,
  `created_at`, `updated_at`, `version`.

Rules: each reader (Contributor or above) reads and writes only their own subtree; only the
owner reads every reader's. Checked on 10 Nov 2026 with a probe document: the owner read it, an
`interact`-level read saw nothing; the probe was deleted.

## Export

The owner sees **Download notes (CSV)** in the header. Join the file to `key.csv` on `item_id`
to add the stratum and rating sums. Claude can also read the notes directly from the artifact
database.
