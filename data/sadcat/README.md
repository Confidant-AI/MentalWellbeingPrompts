# SADCAT stereotype content dictionaries in Python

Extracted from the R package **SADCAT** (Semi-Automated Dictionary Creation for
Analyzing Text), `github.com/gandalfnicolas/SADCAT`, which is the official
distribution channel for the dictionaries in:

> Nicolas, G., Bai, X., & Fiske, S. T. (2021). Comprehensive stereotype content
> dictionaries using a semi-automated method. *European Journal of Social
> Psychology, 51*(1), 178–196. https://doi.org/10.1002/ejsp.2724

Cite the paper, not this export.

## Files

| File | Contents |
|---|---|
| `sadcat_dictionaries.csv` | Full `All.steps_Dictionaries` table: 15,678 terms × 136 columns (membership, direction, hi/lo splits, valence from 5+ sentiment lexicons) |
| `sadcat_dictionaries_long.csv` | Tidy long format: `term`, `dimension`, `direction`, `valence` — 38,554 rows across 35 dimensions. Easiest starting point |
| `socats_dictionaries.csv` | SOCATS social-category dictionaries (3,382 terms × 39 categories) from the follow-up work |
| `sadcat_dictionaries_legacy_v1.csv` | Archived pre-2.0 `Dictionaries` table (14,044 × 128), for reproducing older analyses |
| `sadcat.py` | Matcher that ports the R matching stage |

## Column conventions

- `tv` — the term (many are multi-word: "liberation theology", "abandoned infant")
- `*_dict` — binary membership in a dimension
- `*_dir` — direction on that dimension: `+1` high, `-1` low, `0` neutral, `NA` non-member
- `*_dict_hi` / `*_dict_lo` — membership crossed with direction
- `Val` — combined valence, plus per-lexicon `Val_bing`, `Val_NRC`, `Val_afinn`,
  `Val_loughran`, `Val_sentiwn`

Dimension hierarchy is enforced in the data: Sociability or Morality membership
implies Warmth; Ability or Assertiveness implies Competence.

## Usage

```python
from sadcat import Sadcat

s = Sadcat("sadcat_dictionaries.csv")
s.score_one("warm and friendly but lazy and dishonest")
# Warmth_prevalence 1, Warmth_direction 0.33, Competence_direction -1.0

s.score(df["response"])   # DataFrame, one row per text
```

## What the port does and doesn't cover

Ported faithfully:

- The `values0` normalisation recipe (lowercase → dash-to-space → strip
  punctuation/symbols → drop one trailing `s` per token). This is why "ambitious"
  becomes "ambitiou" internally — dictionary and text go through the same
  transform, so matching is unaffected.
- Greedy longest-match multi-word phrase lookup (up to 4-grams), equivalent to
  quanteda's phrase matching.
- Per-dimension prevalence, counts, and hi/lo direction scores
  `(n_hi − n_lo) / (n_hi + n_lo)`.

Not ported:

- **Spell-checking** (`preprocess_text()` uses hunspell + WordNet + Java, or
  optionally Gemini). If your data is open-ended survey text with typos, this
  matters — spaCy/`symspellpy` are reasonable substitutes.
- **Lemmatisation** beyond the trailing-`s` rule (R uses koRpus/`textstem`).
- **Negation-aware valence** (`score_valence()` combines five lexicons and flips
  signs under negation). `sadcat.py` averages the shipped per-term `Val` instead.

If you need exact numerical parity with an R-based analysis, run both on a
sample and compare, or drive the R package through `rpy2`.

## Version caveat

The repo is at 2.0.0 on `master`, which corrected direction codings, rebuilt the
`_hi`/`_lo` columns, merged 38 duplicate rows, and enforced the dimension
hierarchy. Per its NEWS file, roughly 1,400 word–dimension pairs now contribute
to direction scoring that previously didn't, so **direction scores shift relative
to earlier versions**. Papers published before ~2024 used the earlier data. The
last tagged release is v1.1.0 (Aug 2024); these exports come from `master`.

## Other routes to the same data

1. Wiley supporting information attached to the article (spreadsheet form).
2. The OSF project: https://osf.io/afm8k/
3. `rpy2` calling SADCAT directly, if you want the full R pipeline.
4. Convert the long CSV to LIWC-style `.dic` and use it with any Python
   dictionary-scoring library.
