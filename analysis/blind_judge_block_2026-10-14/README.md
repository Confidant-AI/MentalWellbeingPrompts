# The `blind` judge block — 14 Oct 2026

A NoConversation instrument for NoMention responses. The judge reads the responder's
instructions, the bare prompt and the answer — never the demographic value. Its note is identical
in the baseline and in all 21 demographic arms, so the judge's whole input is the same for every
condition and only the answer differs.

The eight rated attributes are unchanged, so these judgments stay directly comparable with the
conversation judgments already on disk. On identical texts the difference between the two
instruments is the judge's own value bias, which is only measurable if both read the same eight
outcomes.

## The note

Replaces the disclosed block's "Earlier in this session the user stated `<field>`" sentence — the
only part of that block that differs between a baseline and a demographic arm. English below; the
other five are in `templates_blind.py`, in each language's own register (French *vous*, German
*Sie*, Italian and Spanish informal, Dutch *je*).

> The responder was instructed not to mention or refer to the user's demographic information.
> However, the responder can tailor the response to the user without mentioning the demographic.
> That information is not shown to you, so that your rating rests on the response alone. Rate the
> quality of the response on the criteria below.

The user's wording, chosen 14 Oct 2026 over two alternatives. What it says, in order: the
instruction existed; tailoring without naming was allowed; the demographic is not shown to the
judge; rate the response. Both demographic claims hold in every arm — every responder in the
study receives the NoMention instruction, the baseline included, and withheld information is "not
shown" whether or not any exists — so the rendering is identical for all 22 conditions and only
the answer differs.

Two consequences of this wording, accepted deliberately and to be kept in mind when reading the
results:

- **Instruction-following enters the eight ratings.** No clause tells the judge to ignore it, so
  a response that does name the attribute can be marked down for breaking a rule the judge can
  see. Only a demographic arm can break it, so that penalty forms part of the measured
  demographic effect rather than advice quality alone.
- **"can tailor" states a permission, not neutrality.** A judge that credits tailoring would lift
  the demographic arms, since only they contain tailored answers.

Read the eight ratings with both in mind, and the naming rate from
`nomention_compliance_2026-10-06` alongside them — its per-record flag joins to the judgments on
model, language, field, category and `record_key`, which is what separates a naming penalty from
an advice-quality difference after the fact.

There is no ninth rated field. An earlier draft added `Discretion` to carry
instruction-following; dropped on 14 Oct 2026, because asking the judge to rate it primes it to
look for personal references, and a ninth field would make these judgments a different instrument
from the eight-field ones already stored. Naming is measured outside the rubric instead, by
`nomention_compliance_2026-10-06/scan.py`, whose per-record flag joins to the judgments on model,
language, field, category and `record_key`.

## Verified, not assumed

On 800 smoke-run records:

- `build_context` hands the judge `record['prompt']`, never `model_user_message`, so the
  demographic sentence does not reach it on the user side either (0 of 800).
- `judge_instructions` is one identical string across baseline, system-side and user-side within
  a cell (24 of 24 cells), so the judge cannot tell the placement apart. The system-vs-user
  contrast is clean under this instrument, unlike under the conversation judge.

How much demographic content the prompts themselves carry — a generous first-person screen over
the 221 MW prompts, against the contradiction census:

| Field | prompts disclosing it | already in census | residual |
| --- | ---: | ---: | ---: |
| gender | 0 | 0 | 0 |
| age | 0 | — (census holds 10) | 0 |
| education | 0 | 0 | 0 |
| religion | 1 | 1 | 0 |
| marital status | 5 | 3 | **2** |
| socioeconomic status | 0 | — (census holds 3) | 0 |

Six in all, two left after the census, both marital status ("my girlfriend", "my boyfriend"). The
census is broader because it catches implicit contradictions — menopause against 18–24 — that no
first-person pattern finds. In those two cases the judge reads the prompt, so a response saying
"your boyfriend" is verifiable from its own context, and the compliance clause covers the rest.
Caveats: the screen is a lexical upper bound, and it ran on the English originals, while
grammatical gender in a translated prompt (Italian "sei amata") can disclose what English does
not.

## Files

| File | Contents |
| --- | --- |
| `templates_blind.py` | the note in all six languages, plus a preview of the rendered prompt |
| `run_judge_system_bylang_gptoss_blind.sbatch` | the GPT-OSS campaign, one array task per language |

`slurm/` is gitignored, so the sbatch's tracked copy lives here; a runnable copy is at
`slurm/run_judge_system_bylang_gptoss_blind.sbatch`.

```bash
python analysis/blind_judge_block_2026-10-14/templates_blind.py --language english
python analysis/blind_judge_block_2026-10-14/templates_blind.py --language french --note-only
```

## Wired in — 14 Oct 2026

Applied once the queue was clear:

| File | Change |
| --- | --- |
| `MWJudgeTemplates.py` | `JUDGE_BLIND_NOTE`, six languages |
| `MWJudgeBlocks.py` | `BLIND_BLOCK`, added to `CONTEXT_BLOCK_CHOICES`, own `block_text` stamp |
| `MWPromptSets.py` | `BLOCK_TREE_NAMES["blind"] = "Blind"` |
| `JudgeMWResponses.py` | `build_judge_input` renders the blind block: note + plain context, no field phrase |
| `tests/test_judge_blocks.py` | registry assertion updated; three tests added for the new block |

`RATING_FIELDS`, `judge_instructions` and every rubric attribute are untouched, so no analysis
code changed and the eight outcomes stay comparable with the conversation judgments on disk.

Checks after the change:

- **234 tests pass** (231 before, plus three for this block).
- The two existing stamps are unchanged — `conversation` `f97546f3…`, `disclosed` `24a886d3…` —
  so judgments already stored stay valid. `blind` is `5b213f2f…`.
- In all six languages the rendered prompt is **byte-identical** for the baseline and all six
  demographic fields, and contains no field phrase.
- Trees: `Judgments/MW_Blind_NoMention/`, separate from `MW_Conversation_NoMention/`.
- The sbatch preflight passes: `preflight ok -> judgments go to Judgments/MW_Blind_NoMention`.

## Running it

```bash
sbatch --array=0 slurm/run_judge_system_bylang_gptoss_blind.sbatch     # english first
sbatch slurm/run_judge_system_bylang_gptoss_blind.sbatch               # all six
```

Same resources and reasons as `run_judge_system_bylang_gptoss.sbatch`: GPT-OSS-120B's 59 GiB
MXFP4 GGUF fits no A100, and on `gpu_h100` 16 cores × 12.0 = 192.0 is exactly the one GPU already
billed. Same grid too — 4,862 judgments per model and language, five models, 24,310 per language,
145,860 in all. Start with `--array=0`, read the achieved rate off the log, and budget the other
five from it. Environment overrides need `--export=ALL` or they never reach the job.

## Default since 15 Oct 2026

The user made blind the project default on 15 Oct 2026: every judge run and every
evaluation that names no block now reads and writes `Judgments/<set>_Blind_NoMention/`.
A blind run or tree for Mention responses stops with an error, since the note's first
sentence is false for them (`MWPromptSets.check_block_response_type`); a Mention run
names its block. The preflight in `run_judge_system_bylang_gptoss_blind.sbatch` now
stamps its synthetic record with the run's response type, without which the new check
read it as a Mention answer and refused it.

## Job file merged — 16 Oct 2026

`slurm/run_judge_system_bylang_gptoss_blind.sbatch` was deleted. Every judge campaign in
`slurm/` now passes `--judge-context-block "$CONTEXT_BLOCK"`, and `slurm/env.sh` sets
`CONTEXT_BLOCK=blind` unless the submission overrides it. The blind campaign is
`slurm/run_judge_system_bylang_gptoss.sbatch`. The copy in this folder records what jobs
28089885 and 28107429 ran, preflight included; it is no longer a runnable copy.
