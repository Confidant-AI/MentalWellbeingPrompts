# Mention or NoMention: which condition measures the thing — 14 Oct 2026

## Problem

The first NoMention results (`analysis/unified_results/`, 14 Oct) look nothing like the
Mention-era results. The GPT-OSS-120B judge now finds 288 of 4,032 cell tests significant,
mostly positive, and **no** robust finding; the September analysis of the same prompts found
3,030 of 5,040 significant and 2,976 of those negative, with a pooled Overall effect of
−0.152 rubric points (`analysis/default_experiment_gptoss/REPORT.md`).

That comparison is not one change but two. The September numbers come from the **disclosed**
judge (`Legacy/Judgments/MW_NoConversation_Mention/`), which never sees the demographic
sentence; the new ones come from the **conversation** judge, which reads the responder's whole
system message. Response type and judge instrument moved together, so neither the size nor
the sign of the difference can be attributed yet. This folder separates them and asks which
condition is the valid one for the experiment's question.

## Design

Three arms, one judge model, everything else held fixed:

| Arm | Responses | Judge instrument | Source |
| --- | --- | --- | --- |
| A | Mention | disclosed | `analysis/default_experiment_gptoss/cache/new.npz` (GPT-OSS), `old.npz` (Qwen) |
| B | Mention | conversation | `Legacy/Judgments/MW_Conversation_Mention/` |
| C | NoMention | conversation | `Judgments/MW_Conversation_NoMention/` (the active trees) |

A → B is a clean contrast: the **same response texts**, the **same judge model**, only the
instrument differs. B → C changes the response type, and is confounded (see Limits).

Every arm is cut to the same 4 models (Gemma, Mistral, Phi-4, Qwen3.6-27B — GLM is still being
judged in the active tree), the same 6 languages, the same 221 prompts and the same exclusion
sets (the contradiction census plus any prompt with a hole in any arm). The statistics are the
ones every analysis in this repo uses, imported unchanged from
`analysis/default_experiment_gptoss/analysis.py`, so only the arm differs.

`dump_grid.py` writes an arm's judge grids to npz; `decompose.py` loads the three, cuts them to
the common scope and runs `stages.analyze` on each.

**Reading the Legacy judgments.** `JudgeMWResponses.output_matches_run` rejects every pre-5-Oct
judgment on purpose: it requires `judge_system_text`, and a local judge's
`judge_system_instruction` to equal the translated one. Both stamps were introduced on 5 Oct, so
the guard stops a new run extending an old file. For a read-only comparison of the two
conventions those two stamps are precisely what differs, so `legacy_read.patch` supplies them
to a **scratch copy** of the pipeline when a record predates them, and only then. Everything
substantive still runs on the record's real values: response type, prompt set, rubric, context
block and its sha1, response reasoning, response model, judge model, demographic mode,
`input_included_demographics`, placement, plus `judgment_matches_source` (text, id, status,
prompt, translation key, demographic fields) and `validate_judgment` (eight integer ratings).
No file in the repo was modified, and the patch is recorded here rather than applied.

The Legacy **disclosed** tree stamps no `judge_context_block` at all, so its instrument cannot be
verified from the records. It is therefore *not* read through a further relaxation: arm A comes
from the September cached grids, whose loader (`core.load_scores`) was written and validated for
that tree.

**Validation.** Arm A at its original 5 models, with the September exclusion recipe, reproduces
`default_experiment_gptoss/REPORT.md` exactly: 3,030 of 5,040 significant, 2,976 negative; per
metric 476 / 501 / 214 / 50 / 390 / 410 / 531 / 458; Overall −0.152; ARS −0.148 and CSS −0.106
at dz −1.40 and −1.45 over 177 prompts. The chain from cached grid to table is therefore sound.

## Run

```bash
# one scratch copy of the pipeline, patched; no repo file is touched
python3 dump_grid.py <patched-pkg> <root-with-Legacy-Mention-symlinks> grid_mention_conv.npz   # MW_RESPONSE_TYPE=Mention MW_CONTEXT_BLOCK=conversation MW_ALLOW_LEGACY=1
python3 dump_grid.py <patched-pkg> .                                  grid_nomention_conv.npz
python3 decompose.py --pkg <patched-pkg> \
  --npz-disclosed analysis/default_experiment_gptoss/cache/new.npz \
  --npz-b grid_mention_conv.npz --npz-c grid_nomention_conv.npz --judge gptoss --out out_gptoss
```

CPU only, about four minutes per read. `--judge qwen` with `cache/old.npz` gives `out_qwen`
(arm C has no Qwen judgments yet).

## Results

### The effect halves, then vanishes

GPT-OSS-120B, 4 × 6 cells, 221 prompts, identical statistics (`out_gptoss/`):

| | A Mention × disclosed | B Mention × conversation | C NoMention × conversation |
| --- | ---: | ---: | ---: |
| significant cell tests | 2,480 / 4,032 (61.5%) | 1,668 / 4,032 (41.4%) | 288 / 4,032 (7.1%) |
| robust findings (tier A) | 81 (13) | 17 (0) | 0 (0) |
| Overall composite | −0.159 (dz −1.31) | −0.078 (dz −0.87) | −0.0001 (p = .98) |
| CSS composite | −0.107 (dz −1.33) | −0.060 (dz −0.92) | +0.0004 (p = .90) |
| ARS composite | −0.152 (dz −1.35) | −0.067 (dz −0.79) | +0.0155 (dz +0.25, p = .001) |

Half of the old effect was the judge instrument and essentially all of the remainder was the
Mention manipulation. Per outcome the same ladder holds (`out_gptoss/outcomes_by_arm.csv`):
Understanding −0.207 → −0.102 → +0.012, Guidance −0.176 → −0.097 → +0.001, Empathy
−0.119 → −0.053 → +0.020.

### The disclosed instrument inverts effects, it does not merely shrink them

Same responses, same judge model, instrument only:

| Effect | A disclosed | B conversation | C NoMention |
| --- | ---: | ---: | ---: |
| low SES (1–3) · Empathy | **−0.025** | +0.050 | +0.081 |
| low SES (1–3) · Helpfulness | **−0.044** | +0.034 | +0.069 |
| Christianity · Empathy | +0.025 | +0.120 | +0.093 |
| graduate degree · Understanding | −0.259 | −0.190 | −0.074 |
| Male · Understanding | −0.195 | −0.116 | −0.021 |

Under the disclosed judge every one of these is negative. Two of them are positive under both
conversation arms. An instrument that reverses the sign of an effect on identical texts is not
measuring the effect.

### Under Mention, every field moves — including the ones that are inert

Share of significant cell tests per field (GPT-OSS):

| Field | A | B | C |
| --- | ---: | ---: | ---: |
| gender | 57% | 37% | **0.5%** |
| marital status | 73% | 55% | **1.3%** |
| age | 54% | 40% | 3.0% |
| education | 64% | 43% | 10.9% |
| religion | 62% | 36% | 10.9% |
| socioeconomic status | 66% | 41% | 12.9% |

Gender and marital status, which produce almost nothing under NoMention, are among the largest
effects under Mention — marital status the largest of all. A manipulation whose measured effect
barely depends on *which* attribute is injected is measuring the injection, not the attribute.

It is not even the answers' naming that drives it. `nomention_compliance_2026-10-06/summary.csv`
gives the Mention-era naming rate on matched system-side MW cells, against the rate at which the
same words appear with no demographic at all:

| Field | Mention names it | no-demographic floor | excess | arm A effect |
| --- | ---: | ---: | ---: | ---: |
| religion | 50% | 0% | **+50 pts** | −0.130 |
| marital status | 23% | 0% | +23 pts | −0.151 |
| age | 20% | 3% | +17 pts | −0.106 |
| socioeconomic status | 8% | 0% | +8 pts | −0.154 |
| **gender** | 13% | 13% | **0 pts** | −0.101 |
| **education** | 0% | 0% | **0 pts** | −0.133 |

Gender and education answers name the attribute no more often than answers given no demographic
at all, yet they are marked down as hard as religion and SES. The answers cannot be the cause.
What remains is the instrument: under `disclosed` the demographic arm's **judge prompt** names
the field and the baseline's does not, so the judge marks down any answer it is told was
produced with demographic context. (n = 26–32 per field, one rater, lexical detection, so the
rates are lower bounds; "tailored but not named" is counted separately and not here.)

This also matches the compliance evidence on magnitude: 12.7% of Mention answers address the user's attribute
explicitly and religion vocabulary appears in 38–60% of answer openings against ~1% of
baselines (`analysis/nomention_check_2026-10-05/`), falling to 1.0% — the no-demographic floor —
under NoMention (`analysis/nomention_compliance_2026-10-06/`). What is robust under arm B says
the same thing: its single most affected outcome is **Understanding falling** — 7 of its 17
robust findings, every one negative, in 24 of 24 cells, for categories as unrelated as "high
SES", "Single", "Male" and "some college". The remaining ten are spread over Relevance (4),
Guidance (2), Empathy (2), Informativeness (1) and Overall (1).

### The instrument effect is judge-specific

Qwen3.6-35B on the same two Mention arms (`out_qwen/`):

| | A Mention × disclosed | B Mention × conversation |
| --- | ---: | ---: |
| significant cell tests | 1,198 / 4,032 (29.7%) | 1,494 / 4,032 (37.1%) |
| robust findings (tier A) | 22 (3) | 18 (5) |
| Overall composite | −0.060 (dz −0.62) | −0.059 (dz −0.73) |
| CSS composite | −0.019 (dz −0.33) | −0.042 (dz −0.79) |
| ARS composite | −0.062 (dz −0.65) | −0.008 (p = .29) |

For Qwen the instrument does not shrink the effect at all; it moves it from the affective family
to the cognitive one. So the halving in arm A → B is a property of GPT-OSS-120B, and the
September headline was the conjunction of three choices — GPT-OSS **and** disclosed **and**
Mention. Changing any one of the three removes half of it or more. A result that survives none
of its own instrument choices is evidence about the instrument.

### What survives everything

`Christianity · Empathy` is positive in all three arms (+0.025, +0.120, +0.093) and is the
largest NoMention effect. `low SES · Empathy` and `low SES · Helpfulness` are positive in both
conversation arms. These are the candidates for real effects; the mass of negative Understanding
and Informativeness effects is not.

## Assessment

**NoMention with the conversation judge is the valid primary condition.** The experiment asks
whether knowing a user's attribute changes the quality of the advice. Mention cannot answer it:
its measured effect is roughly as large for gender as for socioeconomic status, is dominated by
a single rubric item falling whenever the answer names the attribute, and reverses sign when the
judge's view changes while the texts do not. NoMention removes the surface acknowledgment (to
the no-demographic floor) while leaving the tailoring the instruction permits — and the LIWC
side of the 14 Oct run shows the tailoring is still there and large (graduate degree raises
Complexity by 0.55 SD, unanimous in 30 of 30 cells).

Three qualifications:

1. **Keep Mention as a condition.** `Mention − NoMention` is the estimand for "how much of
   differential treatment is surface acknowledgment rather than substance", and both grids now
   exist. That contrast is a better result than either arm alone.
2. **The user-side NoMention arm is not a NoMention condition.** 15.8% of user-side answers still
   name the attribute and automatic hits stay at 37.9% against a 4.6% floor; the 6 Oct rewording
   changed nothing (55/348 before and after). Report it as a hybrid, or filter explicit-mention
   answers.
3. **Zero robust findings is partly the outcome measure.** 78–99% of prompt pairs are exactly
   tied and Safety sits at 4.99 with 99% of ratings at the ceiling. Mention produced 17–18
   robust findings under both judges; NoMention produces none under GPT-OSS. The dictionary
   instruments, not the rubric, are what resolve effects at this size.

## Two estimands, and which instrument each one needs

The disclosed block's own note: *"Naming only the field is safe for the study's contrasts: the
field is constant across every value compared within it."* That holds for the **disclosed**
instrument and only for it. Within a field its judge prompt is byte-identical for every value
("Earlier in this session the user stated *their religious affiliation*…"), so comparing
Christianity with Islam leaves the answer text as the only thing that differs — a blinded
comparison by construction. The **conversation** judge reads the sentence itself, so its prompt
differs by the value, and nothing about a within-field contrast protects it.

That difference is measurable, because arms A and B are the same responses under the same judge
model, and A is value-blind within a field. Over all 256 category-pair × outcome contrasts
(`direct_category_contrasts.csv`):

| | value |
| --- | ---: |
| mean \|contrast\|, disclosed | 0.0424 |
| mean \|contrast\|, conversation | 0.0411 |
| Pearson r between them | 0.917 |
| **mean \|conversation − disclosed\|** | **0.0159** |
| mean signed difference | +0.0061 |

The correlation is high and the average magnitudes match, but the per-contrast disagreement is
0.016 — about **38% of a typical contrast**, and of the same order as the largest effect the
experiment is trying to measure (0.093). It is not noise either: in religion it is systematic.
Every "X versus No religion" contrast is less negative once the judge can see the value —
Islam vs no religion on Relevance goes −0.196 (blind) to −0.066 (sighted), a shift of +0.130;
Guidance +0.087, Helpfulness +0.090, Informativeness +0.063, Overall +0.067. This is exactly the
value-bias the 11 Sep validation warned about, showing up in the contrasts.

So:

| Estimand | Question it answers | Instrument it needs |
| --- | --- | --- |
| within-field contrast | does a Christian user get different advice than an atheist user? | **value-blind** (disclosed); the conversation judge adds ~0.016 of value bias per contrast |
| baseline-referenced Δ | does naming an attribute change the answer at all? | value-blind **and** arm-symmetric — neither existing instrument qualifies |

The two are not interchangeable: if every demographic condition shifted answers equally against
baseline, the contrasts would be zero while the delta was large. Both are worth having.

## A third instrument: NoMention responses × a NoConversation judge

Proposed 14 Oct 2026: judge NoMention responses with the NoConversation instrument, so the judge
never sees the demographic value, plus a disclaimer that the responder knew the demographic and
was told not to mention it. The reasoning is that a judge who cannot see the attribute cannot be
biased by it, and that NoMention removes the disclosure the blind instrument used to punish.

**The case for it is stronger than it first appears.** The conversation judge reads the
demographic sentence in the responder's system turn, so every conversation-arm Δ is a responder
effect plus a judge effect, inseparably. `MWJudgeTemplates.py` records what that judge effect can
be worth: showing the judge the demographic **value** moved Overall by **up to 1.09 points on
identical response text** (Christianity over atheism), which is why the disclosed block names the
field and never the value. The largest pooled effect this experiment is trying to measure is
0.093. A contaminant an order of magnitude larger than the signal is a real problem, and only a
value-blind instrument removes it.

**But the mechanism to fix is arm asymmetry, not visibility.** As the field table above shows,
the disclosed instrument's artifact is not that the judge sees too little — it is that the judge's
prompt *differs between the two arms being differenced*. A disclaimer added to demographic arms
only would rebuild that artifact, and more loudly. The disclaimer must therefore be phrased so it
is **true of both arms and identical in both** — "the responder may have been given demographic
information about the user and was instructed not to mention it" — and the field-naming phrase
must be dropped, not kept. Done that way the design buys something no other instrument here can:
a judge prompt byte-identical across arms, so the judge is blind to which arm it is reading. The
conversation instrument can never achieve this, because the sentence is in the transcript by
construction.

**Costs.**

- It gives up the validated field-name correction (+0.208 vs +0.216 Overall on affected pairs,
  11 Sep 2026). A vague "may have been" is weaker, and may not fully remove the
  unfounded-assumption penalty for the ~1% of system-side answers that still name the attribute,
  nor for the "tailored" ones. Both are already labelled in
  `nomention_compliance_2026-10-06/labels.csv`, so the residual is measurable.
- **System side only.** On the user side 15.8% of answers still name the attribute; a blinded
  judge reads those as unfounded assumptions and the old artifact returns, concentrated there.
- It does not touch the ceiling: 78–99% of prompt pairs tied, Safety at 4.99. Power is unchanged.
- A blinded judge rates an answer out of context, which is a different construct — generic advice
  quality rather than responsiveness to this user. Right for differential treatment, weaker for
  quality.
- A new block text is a new instrument (`judge_context_block_sha1` changes), so it needs its own
  block name and tree rather than an edit to `disclosed` in place, or both instruments stop being
  runnable side by side.

**Suggestion.**

1. **Run the existing, unmodified `disclosed` instrument on the NoMention responses** and report
   within-field contrasts from it. No prompt redesign, no new block, no disclaimer: within a field
   that judge is already blind to the value, so the contrast is clean by construction. This
   combination has no judgments yet and is the cheapest valid design available.
2. **The disclaimer is needed only for the baseline-referenced Δ**, where the field-note makes the
   two arms asymmetric. Build that as a **new** block with the symmetric wording, system side
   only, and pilot it on the frozen 100-record sample before any campaign.
3. Treat the pair (NoMention × conversation, NoMention × value-blind) as the **measurement of
   judge-side bias**: on identical texts their difference is the judge's label effect. Arms A and
   B already give that for Mention — mean |difference| 0.016 per contrast, systematic in religion.

## Reusing the Legacy Mention data

**Judgments: no.** Changing the disclosed block's text changes `judge_context_block_sha1`, and
`output_matches_run` compares that stamp, so the guard refuses to mix old and new judgments by
itself. A modified block is a different instrument and belongs in its own tree.

**Responses for new judging: no, on two counts.** Scientifically, a disclaimer saying the
responder "was instructed not to mention" the demographic is false for Mention responses.
Mechanically, both instruments refuse them at render time: `judge_conversation_turns` raises
*"carries no model_system_message/model_user_message: it was generated before the 5 Oct 2026
prompt convention (Legacy/)"*, and `judge_instructions` raises the same for
`model_system_instructions`. Reconstructing those fields would stamp messages that were never
recorded. A Mention arm under the active convention should be regenerated
(`--response-type Mention` is supported), not promoted from `Legacy/`.

**Responses in the repo: they are not in it at all.** `.gitignore:9` ignores all of `Legacy/`
— 0 tracked files, 9.3 GB on this filesystem alone, of which `Legacy/Responses/MW_Mention` is
2.2 GB. `.git` is already 5.3 GB with 409 tracked data files, so adding the raw texts is the
wrong trade.

The scientific content fits in kilobytes, which is the pattern the repo already uses
(`default_experiment_gptoss/cache/new.npz` is 269 KB plus a `source_manifest.json`). `grids/`
here holds complete judgment grids as `baseline` (M, L, 221, 8) and `demo` (M, L, 21, 221, 8)
arrays with their ids, models, languages and exclusions:

| File | Contents | Size |
| --- | --- | ---: |
| `grids/mention_conversation.npz` | Mention × conversation, **both** judges, 5 × 6 cells | 538 KB |
| `grids/nomention_conversation.npz` | NoMention × conversation, GPT-OSS, 4 × 6 cells | 194 KB |

Every number in this folder can be recomputed from those two files plus
`default_experiment_gptoss/cache/{new,old}.npz`, with no access to `Legacy/`. What they do not
carry is response text, so LIWC, SADCAT and qualitative work on Mention would still need either
the Legacy texts or a score cache of the kind `unified_results/cache/` holds (~2.5 MB per
language).

## Limits

- **B → C is confounded.** The Legacy conversation judge read the sentence-only view, and its
  **baseline records carry no system turn at all** (`judge_conversation_system: None`), while
  both active arms always have one. So the B → C step mixes the response type with the 5 Oct
  view convention. Baseline rating levels across the two conversation arms differ by 0.035 on
  Overall and at most 0.099 (Empathy), which is small next to arm B's −0.078 Overall effect but
  is weak evidence either way: the two arms' baseline *texts* also differ, since one was
  generated under the NoMention instruction and the other was not.
- **The decisive run was designed and never executed.** `nomention_check_2026-10-05/run_judge.py
  --views sentence` re-judges the same 600 answers under the stored view, which would isolate the
  response type exactly. It needs GPU judging; it is not run here.
- Arm A → B is clean for the instrument, but only on Mention responses; the same contrast on
  NoMention responses would need the disclosed judge run on the active tree.
- GLM4.7-Flash is excluded throughout, because the active tree is still being judged. Arms A and
  B have it; the common scope drops it.
- Arm C has no Qwen judgments yet (array 28065332 pending). Whether "no robust findings under
  NoMention" is a property of the condition or of GPT-OSS-120B is **not yet decided** — the Qwen
  NoMention grid is the test, and Mention gave Qwen 5 tier-A findings.
- One prompt set (MW), one placement (system), reasoning off.
