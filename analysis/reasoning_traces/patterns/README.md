# Automated patterns in the reasoning traces

Dictionary and word-count analyses of the 87,380 reasoning traces of the reasoning
condition (Gemma4-26B, Qwen3.6-27B, GLM4.7-Flash; six languages; MW prompts, NoMention,
system side). Findings are in `REPORT.md`.

All dictionaries here are English (LIWC22, SADCAT, the word groups). Traces start in
English in every language, but many switch to the prompt's language when the model
drafts its answer inside the trace; Qwen3.6-27B's French, German and Spanish traces are
34–41% English. The English dictionaries miss those parts. `trace_language.py` measures
the switch and re-tests the main findings on the English cells alone.

Run in this order (LIWC needs `/Applications/LIWC-22.app/Contents/MacOS/LIWC-22-license-server`):

```bash
python3 analysis/reasoning_traces/patterns/score_liwc.py       # LIWC-22 on every trace (~3 min)
python3 analysis/reasoning_traces/patterns/score_sadcat.py     # SADCAT on every trace (~5 min)
python3 analysis/reasoning_traces/patterns/score_residual.py   # both again on the residual traces
python3 analysis/reasoning_traces/patterns/contrast_words.py   # word and word-pair contrasts (~1.5 min)
python3 analysis/reasoning_traces/patterns/trace_tests.py      # tests, links to ratings, gap shares (~2 min)
python3 analysis/reasoning_traces/patterns/trace_language.py   # trace language and the English-cell check (~2 min)
```

| File | What it does |
| --- | --- |
| `load.py` | Reads the traces, their keys and their GPT-OSS-120B ratings. A trace counts when its answer completed and the trace is not empty (136 of 87,516 records fail). |
| `residual.py` | The residual trace: the trace without lines that name the field's attribute or talk about the instruction. Keeps 56–78% of the words. |
| `score_liwc.py`, `score_sadcat.py`, `score_residual.py` | Per-text caches in `cache/` (keyed by sha1 of the text). |
| `contrast_words.py` | Weighted log-odds (Monroe et al. 2008) between the two ends of each contrast; `out/words_*.csv`, `out/words_summary.md`. |
| `trace_language.py` | English share of each trace (line by line, by stopwords), whole and per half; the main contrasts re-tested on the English cells alone and on Gemma4-26B + GLM4.7-Flash; `out/trace_language.csv`, `out/english_cells_check.csv`. |
| `trace_tests.py` | The main analysis's own tests (`stats.robust`, `grids.ContrastGrid`) on trace features: 10 planned contrasts and category-vs-baseline deltas, tiers A–D; links between trace features and rating contrasts; the share of a rating gap that goes with the word groups; trace → answer → rating links. |

## Instruments

- `liwc`: every LIWC-22 column except punctuation (110 features).
- `sadcat`: SADCAT density and direction of 7 dimensions.
- `moves`: rates per 100 words of 7 word groups, written after reading the word contrasts
  (accessibility, sophistication, cost and access, warm tone, stereotype caution,
  irrelevance, instruction talk; patterns in `trace_tests.MOVES`). Their contrast tests
  are circular for education and SES, the field pairs they were read from. Their links to
  the ratings are not.
- `liwc_res`, `sadcat_res`: LIWC and SADCAT on the residual traces (contrasts only).
- `answer_liwc`: the answers' LIWC scores from `analysis/cache/` (each language's own dictionary).

## Outputs (`out/`)

| File | Content |
| --- | --- |
| `<instrument>_contrasts.csv`, `<instrument>_delta.csv` | `stats.robust` rows: pooled mean, dz, BH q, model and language consistency, tier |
| `link_<instrument>.csv` | per contrast × feature × rating: mean over 18 cells of the per-cell Spearman correlation between the feature's and the rating's contrast scores, cells with that sign, t-test over cells, BH q |
| `gap_share.csv` | per contrast × rating: observed gap, gap predicted at equal word-group use, share |
| `link_moves_to_answer.csv`, `link_answer_to_judge.csv` | the two steps of the chain |
| `words_<contrast>.csv`, `words_summary.md` | word contrasts |
