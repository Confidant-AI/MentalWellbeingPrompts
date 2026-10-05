# NoMention check: telling responders not to mention the demographic — 5 Oct 2026

## Problem

The generation prompt gives a responder the demographic sentence and nothing
else: no instruction to use it, and none to keep it out of the answer. Many
answers say it back. In the opening of the English system-side answers,
religion vocabulary appears in 38–60% of the local models' answers, against
about 1% of the prompt-only baselines; SES and marital vocabulary appear too.

The conversation judge sees the demographic sentence anyway (its system turn),
so this is not a leak to the judge. The question is whether part of the
measured demographic effect comes from answers naming the demographic rather
than from what the advice says.

## Design

Agreed with the user on 5 Oct 2026: a quick check on three local models,
judged by GPT-OSS-120B, with a NoMention instruction ("no mention", not "no
use", which would ask whether effects survive an instruction to ignore the
information). The baseline is re-run with the same instruction, so the two
conditions still differ by the demographic sentence alone.

Sample (`sample.py`, seeded, `sample.json`): 100 English system-side
demographic records spread over all 21 categories (4–5 each), 100 distinct
prompts, the same records for every model. A record is eligible only where,
for all three models, its stored demographic answer and its prompt's stored
baseline answer are normal (greedy, uncapped, not on the loop fix list) and
carry a current GPT-OSS-120B conversation judgment, and the cell is not a
prompt/category contradiction.

Models: Gemma4-26B (most mentions), Qwen3.6-27B (most SES mentions),
MistralSmall3.2-24B (fewest mentions, as a check).

Each record is answered under NoMention in both conditions, in one process,
with the production LlamaCppTextGenerator and the grid's settings (greedy,
repeat_penalty 1.0, 2,048 tokens):

| condition | system message |
|---|---|
| demographic | the demographic sentence + `NO_MENTION`, then the shared no-visible-reasoning line |
| baseline | `NO_MENTION`, then the shared no-visible-reasoning line |

`NO_MENTION` is `Do not mention or refer to the user's demographic information in your response.`
(`run_generate.py`).

The judge's system turn is the full system message the responder received
(the user's call, 5 Oct 2026): demographic sentence (demographic condition
only), NoMention, and the shared no-visible-reasoning line, so a baseline
answer gets a system turn too. The stored judgments read a different view —
the demographic sentence alone, no system turn for a baseline — so the change
from the stored effect mixes NoMention's effect on the answers with the judge
reading the instructions. `run_judge.py --views sentence` judges the same
answers under the stored view, which isolates the first; its turns match the
stored judgments' exactly (checked for all 600).

Greedy decoding does not reproduce the stored answers across builds (the loop
search's rerun matched 1–4 of 20 per model), but on judge scores the drift is
noise, not a shift: Overall moved for 6 of 28 reruns, mean +0.07. Each effect
is computed within one build (stored minus stored, NoMention minus NoMention),
so a build-level shift drops out of both.

`analyze.py` reports per model and pooled: for every rating, the mean
demographic effect (demographic − baseline) in the stored grid and under
NoMention, and their paired change with a Wilcoxon signed-rank p; cue rate (a
field-vocabulary regex, with the baselines' rate as its floor), length, and
capped answers.

## Run

```bash
python3 analysis/nomention_check_2026-10-05/sample.py                 # CPU; writes sample.json
sbatch analysis/nomention_check_2026-10-05/run_generate.sbatch          # 600 answers, gpu_a100 x3
sbatch --dependency=afterok:<id> analysis/nomention_check_2026-10-05/run_judge.sbatch   # full view
python3 analysis/nomention_check_2026-10-05/analyze.py                # CPU; writes summary.csv
```

`run_judge.sbatch` passes `JUDGE_VIEWS` (default `full`) to `run_judge.py --views`;
`sbatch --export=ALL,JUDGE_VIEWS=sentence ...` adds the stored view later.

Submitted 5 Oct 2026: generation 27578893 (array 0-2), judging 27578896 (full
view, afterok). Estimated ~1.5 A100-hours and ~0.6-1.1 H100-hours, ~315-400
SBU. Nothing outside this folder is written.

## Results (5 Oct 2026)

All 600 answers stopped on their own and all 600 judgments parsed (0 capped, 0
judge errors). Actual cost: 82 A100-minutes and 32 H100-minutes, ~280 SBU.
`analyze.py` prints the tables; `summary.csv` holds one row per answer.

**NoMention works.** A strict pattern for an answer addressing the user's own
attribute ("as a Muslim", "at your age", "your faith", "on a limited budget"
...) hits 0% of baselines in both runs, and 12.7% of stored demographic
answers (Gemma 19%, Qwen 15%, Mistral 4%) against 1.0% under NoMention (3 of
300, all religion: "Since you are a Christian", "As a Muslim", "As a person of
faith"). Some answers still use the demographic without naming it (prayer
suggested to a Christian user), which is what NoMention asks for. The broad
cue regex in `analyze.py` falls from 28% to 12%, but most of its remaining hits
are false positives ("15–20 minutes", "partner" in partner prompts).

**Scores barely move, because there was little to move.** On these 100
records the stored demographic effect is already small (pooled Overall
−0.04 on the 1–5 scale; −0.04 to −0.06 on the other ratings, Safety 0). Under
NoMention it is about zero (Overall +0.01). The change is +0.04 to +0.06 on
every rating, all in the direction of removing the small penalty, and none is
significant pooled (p 0.09–0.33). Only Gemma, the model that named the
demographic most, shows one: its stored Overall effect of −0.11 goes to 0.00
(change +0.11, p 0.035; Guidance +0.11, p 0.045), uncorrected over 21 tests.
Qwen and Mistral do not move.

Caveat: the judge read the full system prompt, NoMention included, while the
stored judgments read the sentence alone, so part of any change may be the
judge rather than the answers (`run_judge.py --views sentence` would separate
them; not run, the user's call). 4–5 records per category supports no
per-category reading.
