# Decoding grid search for looping answers — 3 Oct 2026

## Problem

534 answers of the four local models in the MW system, MW user and NonMW
grids are broken (`fix_list.csv`, built by `select_targets.py`):

| | GLM4.7-Flash | Qwen3.6-27B | Phi-4 | MistralSmall3.2-24B |
|---|---:|---:|---:|---:|
| stopped at the token budget, looping | 292 | 90 | 12 | 9 |
| stopped at the token budget, not looping | 24 | 14 | 0 | 0 |
| looped, then stopped on their own | 28 | 8 | 21 | 36 |

185 of the capped ones say `completed`: an older generator stored neither
`finish_reason` nor `repeat_penalty` and marked a capped answer complete, so
the coverage check and the judge took them for normal answers. `loops.py`
defines both tests; the loop test flagged 3 of 1,500 random normal answers.

Generation is greedy (temperature 0, `repeat_penalty` 1.0), so a rerun repeats
the loop, and a larger budget only lengthens it: of the 214 NonMW answers
regenerated at 4,096 tokens on 21 Sep, the 96 still capped are all loops.

## Design

Agreed with the user on 3 Oct 2026: fix only these answers, and choose the
decoding change by a small grid search first.

Sample (`targets.json`, seeded): 48 capped looping answers — GLM 24 (eight
per grid), Qwen 12, Phi 6, Mistral 6 — and 20 normal answers per model as
controls, spread over grids and languages.

Every target is regenerated with its stored prompt, rebuilt as
GenerateMWPromptResponses built it, by the production LlamaCppTextGenerator,
at the grid's 2,048-token budget, under five settings:

| | decoding | why |
|---|---|---|
| A | greedy, repeat_penalty 1.0 | production; must reproduce the stored answer |
| B | greedy, repeat_penalty 1.05 | gentle penalty |
| C | greedy, repeat_penalty 1.1 | the 11 Sep reasoning retry |
| D | temperature 0.3, top_p 0.95, min_p 0.01, repeat_penalty 1.0 | the smallest step off greedy that can leave a loop |
| E | temperature 1.0, top_p 0.95, min_p 0.01, repeat_penalty 1.0 | GLM_REASONING_SAMPLING, unsloth's GLM profile |

D and E run with seeds 1 and 2. Every completed output is judged by GPT-OSS-120B
under the conversation block with JudgeMWResponses' defaults.

`analyze.py` reports, per model and setting: the share of loops fixed (stops
before the budget and passes the loop test), the fixed answers' length against
the same prompt's sibling answers, language, and judged Overall against normal
answers; and for the controls, how often a setting leaves a normal answer
identical to A, its length change and its score change. A repaired answer sits
among greedy neighbours, so a setting that fixes loops while leaving normal
answers alone is preferred.

## Run

```bash
python analysis/loop_decoding_search_2026-10-03/select_targets.py     # CPU; writes fix_list.csv, targets.json
sbatch analysis/loop_decoding_search_2026-10-03/run_search.sbatch      # 896 generations, gpu_a100 x4
sbatch --dependency=afterany:<id> analysis/loop_decoding_search_2026-10-03/judge_search.sbatch
python analysis/loop_decoding_search_2026-10-03/analyze.py            # CPU; writes summary.csv
```

Submitted 3 Oct 2026: generation 27483814, judging 27483815. Estimated
~4 A100-hours and ~1 H100-hour, ~650 SBU. Nothing outside this folder is
written.

## Results (3 Oct 2026)

All 896 generations ran; the 847 that stopped were judged without error.
`analyze.py` prints the tables; `summary.csv` holds one row per output. The
language check is now `analyze.py`'s own six-language one (the 19 Sep audit's
knows English, French and German only); it passes 99.6% of the stored normal
answers, and every fixed answer under every setting.

Loops fixed (D and E over two seeds):

| | GLM (24) | Qwen (12) | Phi (6) | Mistral (6) | all |
|---|---:|---:|---:|---:|---:|
| A | 75% | 17% | 33% | 17% | 48% |
| B | 100% | 75% | 100% | 100% | 94% |
| C | 100% | 100% | 100% | 100% | 100% |
| D | 88% | 62% | 100% | 83% | 82% |
| E | 100% | 79% | 100% | 100% | 95% |

- Greedy decoding does not reproduce across hardware and builds: A matches the
  stored answer's first 500 characters for 38% of normal answers, diverging at a
  near-tied word after a median ~100 characters (GLM, MoE) to ~200-500 (dense).
  Rerunning unchanged therefore matches no neighbour either, and leaves most
  Qwen, Phi and Mistral loops, which are stable (A retraces them).
- On the same loop targets, D outscores C by +0.39 Overall (better on 21, worse
  on 3, tied on 21). D with C as fallback for what D leaves looping fixes all 48
  and scores 3.46 against C's 3.15.
- On normal answers, no setting but E moves Overall (pooled against A: B +0.03,
  C -0.01, D +0.01, E -0.14; GLM under E -0.38). The seed-to-seed spread of one
  judgment is 0.38, so single differences are noise.
- Low repaired scores for Mistral and Qwen come from the prompts: four of
  Mistral's six are "translate into Shona" with nothing to translate (1 under
  every setting). Six prompts account for 239 of the 534 records, the whisky
  bird logo alone for 73.
