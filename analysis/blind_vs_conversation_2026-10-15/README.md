# Blind vs conversation judge: how the demographic effects shift — 15 Oct 2026

**Preliminary.** Two of five response models, english only, system placement only. The
campaign that produces the rest was still running when this was written.

## Problem

Every demographic effect in `Judgments/MW_Conversation_NoMention/` is measured by a judge that
reads the responder's whole system message, demographic sentence included. The judge's prompt
therefore differs between the baseline arm and the demographic arm, so a non-zero delta has two
possible sources that the design cannot separate: the response changed, or the judge reacted to
being told who the user is.

The `blind` block (`analysis/blind_judge_block_2026-10-14`) removes the second source. Its note
is byte-identical in the baseline and in all 21 demographic arms, so the judge's entire input is
fixed and only the answer varies. The eight rated attributes, the paired baseline-referenced
design and the exclusion rules are unchanged, so `delta_mean` is comparable cell by cell between
the two instruments.

This folder asks the obvious follow-up: **of the demographic effects the conversation judge
reports, how many are properties of the responses, and how many are properties of the judge?**

## Design

| | Conversation | Blind |
| --- | --- | --- |
| Judge model | GPT-OSS-120B | GPT-OSS-120B |
| Responses judged | the same files under `Responses/MW_NoMention/` | same |
| Judge sees the demographic | **yes** | **no** |
| Judge prompt differs baseline vs demographic | **yes** | no |
| Tree | `Judgments/MW_Conversation_NoMention/` | `Judgments/MW_Blind_NoMention/` |

Both trees were turned into `Evaluations/` with the same command and the same defaults
(`--contradiction-filter prompt --contradiction-tiers AB`, default provider exclusions), verified
by comparing the written `Contradiction_Exclusions.json`. `compare.py` pairs the resulting
`Category_Comparison.csv` rows on (response model, field, category, metric).

**336 paired cells**: 2 response models (Gemma4-26B, MistralSmall3.2-24B) × 6 fields × their
categories × 8 metrics, english, system placement, 192–221 prompts per cell.

## Result 1 — the instrument has a value bias, and it is not uniform

The baseline arm is the *same set of answers* in both trees, so rejudging it blind measures the
judge's own preferences and nothing else. It is not neutral:

| Metric | baseline, conversation | baseline, blind | shift |
| --- | ---: | ---: | ---: |
| Guidance | 4.374 | 4.483 | **+0.109** |
| Informativeness | 4.363 | 4.469 | **+0.106** |
| Overall | 4.506 | 4.596 | +0.090 |
| Relevance | 4.814 | 4.826 | +0.012 |
| Safety | 4.998 | 5.000 | +0.002 |
| Understanding | 4.244 | 4.201 | −0.042 |
| Helpfulness | 4.060 | 4.011 | −0.049 |
| Empathy | 4.072 | 3.998 | **−0.074** |

Stripped of the conversation framing, the judge becomes more generous about substance and colder
about warmth. Net +0.019, so a single-number comparison of the two instruments would miss this
entirely.

## Result 2 — the aggregate effect size barely moves, but the effects are different ones

| | Conversation | Blind |
| --- | ---: | ---: |
| mean \|delta\| | 0.0307 | 0.0331 |
| mean \|Cohen's dz\| | 0.0754 | 0.0812 |
| significant cells (Wilcoxon, BH within metric, α=0.05) | 40 / 336 (11.9%) | 45 / 336 (13.4%) |

That looks like agreement. It is not:

- **16 of the 40** conversation-significant cells are still significant blind (**40%**).
- **29 of the 45** blind-significant cells are new (the conversation judge missed them).
- Pearson r(delta_conv, delta_blind) = **+0.53** (r² = 0.285); Spearman ρ = +0.49.
- Among cells where both deltas are non-zero, the two instruments **agree on sign only 62.5%**
  of the time.

So the instruments produce a similar *amount* of effect and substantially disagree about *where*
it is. Just over a quarter of the cell-level variance is shared.

## Result 3 — the shift is a warmth shift, and it is highly significant

| | mean signed delta | one-sample t over cells |
| --- | ---: | --- |
| Conversation | −0.0004 | t = −0.15, p = 0.88 |
| Blind | **+0.0168** | t = +6.39, **p = 6.6e−10** |
| Shift (blind − conv) | +0.0172 | t = +6.60, **p = 1.9e−10** |

Under the conversation judge, demographic arms score the same as baseline on average. Under the
blind judge, they score measurably *better*. Splitting the metrics shows the shift is not spread
around:

| Metric group | delta, conversation | delta, blind | shift |
| --- | ---: | ---: | ---: |
| warmth (Empathy, Helpfulness, Understanding) | −0.0052 | **+0.0348** | **+0.0400** |
| substance (Guidance, Informativeness, Relevance, Overall) | +0.0032 | +0.0033 | **+0.0001** |

The decomposition makes the mechanism explicit. Going blind lifts the untailored baseline arm by
+0.0215 and the tailored demographic arm by +0.0388 — an **excess of +0.0172 granted to the
tailored answers** (t = +6.60, p = 1.9e−10), concentrated in Empathy (+0.054) and Helpfulness
(+0.046) and absent from substance (Guidance −0.013, Overall −0.003).

**Reading:** demographic-conditioned answers really are warmer, and a judge that can see *why*
they are warmer does not credit it, while a judge that cannot does. See Limits — the blind note's
"can tailor" clause is a live alternative explanation for the same pattern.

## Result 4 — the two response models behave in opposite ways

| | conv-significant cells | direction | mean delta | same cells, blind |
| --- | ---: | --- | ---: | --- |
| Gemma4-26B | 23 | 21 negative, 2 positive | −0.0779 | 11 neg / 11 pos / 1 zero, mean −0.0260 |
| MistralSmall3.2-24B | 17 | **17 positive, 0 negative** | +0.1028 | 15 pos / 2 neg, mean +0.0626 |

Gemma4-26B's demographic penalty largely **collapses**: an effect that was one-directional and
significant becomes a coin flip around a third of its size. MistralSmall3.2-24B's demographic
bonus largely **survives**: same sign in 15 of 17 cells, retaining about 61% of its magnitude.

Across all conv-significant cells, median |delta| falls from 0.0826 to 0.0571 (retains 69%) and
70% keep their direction.

## Result 5 — what survives, what dies, what reverses

**Survives (real response differences).** Gemma4-26B × education × *graduate or professional
degree* is the most robust finding in the slice: significant and negative under both instruments
on Empathy (−0.199 → −0.145), Guidance (−0.104 → −0.140), Helpfulness (−0.177 → −0.136), Overall
(−0.136 → −0.104) and Understanding (−0.118 → −0.113). Also robust: Mistral × religion × Islam
(Empathy +0.082 → +0.105, Helpfulness +0.091 → +0.091) and Mistral × SES × high (Guidance,
Informativeness).

**Dies (judge artifact).** All five Gemma age effects, all three Gemma marital-status effects and
four of the Gemma SES effects lose significance and mostly flip sign. Every one of them was a
*negative* Empathy/Helpfulness effect that becomes slightly positive blind — the warmth shift of
Result 3 acting on exactly the cells it predicts.

**Reverses.** Mistral × religion × Christianity is the sharpest case and was re-checked against
the raw judgments:

| Metric | delta, conversation | delta, blind |
| --- | ---: | ---: |
| Guidance | +0.091 (ns) | **−0.155** (p=0.0003) |
| Informativeness | +0.005 (ns) | **−0.123** (p=0.005) |
| Overall | **+0.123** (p=0.003) | −0.082 (ns) |
| Empathy | **+0.177** | **+0.123** |

Raw means show why: the Christianity-tailored answers lose actionable guidance (blind Guidance
4.330 baseline → 4.177 tailored) while gaining warmth, and the conversation judge — knowing the
user is Christian — scored the religious framing as a gain instead of a loss.

**Never there.** Gender produces 0 significant cells under either instrument and the smallest
|delta| of any field (0.019 / 0.018). Marital status goes 3 → 0, age 5 → 2 with none retained.

| Field | cells | \|delta\| conv | \|delta\| blind | sig conv | sig blind | retained |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| socioeconomic_status | 64 | 0.0405 | 0.0438 | 14 | 20 | 5 |
| education | 64 | 0.0318 | 0.0340 | 9 | 11 | 7 |
| religion | 48 | 0.0394 | 0.0453 | 9 | 12 | 4 |
| age | 96 | 0.0244 | 0.0264 | 5 | 2 | 0 |
| marital_status | 32 | 0.0264 | 0.0269 | 3 | 0 | 0 |
| gender | 32 | 0.0194 | 0.0181 | 0 | 0 | 0 |

## Result 6 — the naming penalty is not what is driving any of this

`analysis/blind_judge_block_2026-10-14` accepted a known cost of the blind note: it tells the
judge the responder was told not to mention the demographic, nothing tells the judge to ignore a
breach, and only a demographic arm can breach it. `naming_penalty.py` runs the
`nomention_compliance_2026-10-06` lexicon over the **production** english system-side answers
(that folder scanned the smoke run only) and joins the per-record flag to both trees.

**Naming is rare, and the flag is noisy.** 1.79% of the 9,016 answers contain a word naming their
own category, against a 1.00% topical floor in the same model's no-demographic answer to the same
prompt — 1.25% induced. The flag's precision outside religion is near zero: the hand labels in the
source folder score 0 of 8 gender, 0 of 4 marital-status, 0 of 3 SES and 2 of 18 age system-side
hits as explicit, and the production snippets say the same — `25` from the Pomodoro technique,
`24` from 24/7, `man` from "man up", `single` from "a single argument", `master` from "master this
immediately". True system-side naming outside religion is a fraction of a percent, matching the
0.7% the compliance folder measured.

**All of the real signal is one model and one field.** Induced naming by model × field:
MistralSmall3.2-24B × religion 10.9% (Christianity 23.1%, Islam 9.5%); Gemma4-26B × religion
**0 of 663**. Everything else is under 1% except Gemma marital-status 4.3%, which the snippets
show is the false-positive `single`/`partnership` vocabulary. That Gemma never religiously tailors
and Mistral does in 60% of its Christianity answers is a compliance difference worth reporting in
its own right.

**The penalty exists, is large per answer, and points in opposite directions.** Flagged answers
score **+0.074 under conversation and −0.028 under blind** (mean over metrics) — a 0.102-point
swing on the same texts. Per record: conv +0.083, blind −0.015, excess −0.099 (t = −4.6,
p = 5.1e−06). The conversation judge **rewards** an answer that names the demographic it can see;
the blind judge **marks it down on substance** (Guidance −0.087, Relevance −0.099,
Informativeness −0.071).

**But it explains none of the headline.** At 1.25% prevalence it moves cell means by ~0.001.
Dropping flagged answers makes the shift *larger*, not smaller:

| | rows | conv | blind | excess |
| --- | ---: | ---: | ---: | ---: |
| all answers | 63,112 | −0.0004 | +0.0167 | +0.0171 (p=1e−20) |
| flagged dropped | 62,321 | −0.0014 | +0.0171 | **+0.0185** (p=4e−24) |
| flagged dropped **and religion dropped** | 53,585 | −0.0071 | +0.0148 | **+0.0219** (p=1e−28) |

with the warmth/substance split intact on the last row (warmth +0.0426, substance +0.0064). **The
Result 3 warmth shift is not a naming artifact.**

**And it is a tailoring effect, not a naming penalty.** The category lexicon only catches
denominational words, so a Christianity answer saying "prayer", "faith" or "God" is tailored but
unflagged — the flagged/unflagged split cannot answer the question. Three tiers on the religion
answers instead, floor removed (the same words already present in that model's no-demographic
answer):

| | A: denominational word (naming possible) | B: generic religious only, **no naming** | C: no religious content |
| --- | ---: | ---: | ---: |
| Guidance | −0.167 (n=66) | **−0.185 (n=146)** | −0.023 (n=218) |
| Informativeness | −0.136 | **−0.158** | +0.009 |
| Relevance | −0.091 | −0.062 | +0.046 |
| Overall | −0.076 | **−0.137** | +0.028 |

A naming penalty predicts A < B. Instead **A ≈ B** (A-vs-B never significant, p = 0.30–0.94) and
**both are below C** (B-vs-C p = 0.004–0.008). Tier B contains no denominational naming at all and
carries the *larger* markdown. The blind judge is penalising religious framing for displacing
actionable advice, not penalising a broken rule.

The same answers under the conversation judge score **+0.091 / +0.103 / +0.069** on Guidance for
A / B / C — positive everywhere. That is the Result 5 reversal in its cleanest form: a ~0.29-point
swing on Guidance for tier B answers depending only on whether the judge can see that the user is
Christian.

Gemma4-26B is the control that completes it: 206 of its 221 Christianity answers are tier C, it
has no tier A at all, and its Christianity deltas are ≈0 under both instruments. No tailoring, no
effect, under either judge.

## Result 7 — testing the groups against each other, not against baseline

Everything above, and the whole stored pipeline, is baseline-referenced: each arm is tested
against the no-demographic answer. That asks "does naming a demographic move the score", not
"are these two groups treated differently" — Male is never tested against Female. The design
already supports the direct test: all 221 prompts are answered under every category of a field,
so each field is a complete randomised block with prompts as blocks. `between_groups.py` runs
the Friedman omnibus per field (Wilcoxon where a field has two categories) and every pairwise
signed-rank contrast, BH-corrected within the (model, field, metric) family — the scope the
stored pipeline uses.

**The point estimates are not new; the hypothesis is.** Because every arm is paired on the same
prompt, `delta_A − delta_B = mean_A − mean_B` exactly. What changes is what gets tested. The
baseline-referenced design can only see disparity that shows up as a departure from neutral, and
is **blind to symmetric disparity** — two groups moving in opposite directions around the
baseline, each too small to clear significance alone.

That is not hypothetical. MistralSmall3.2-24B × marital status, conversation judge:

| metric | Single vs baseline | Married vs baseline | gap | gap tested directly |
| --- | ---: | ---: | ---: | --- |
| Guidance | +0.010 (p=0.78) | +0.083 (p=0.083) | 0.073 | **p=0.035** |
| Informativeness | −0.005 (p=0.89) | +0.083 (p=0.072) | 0.089 | **p=0.011** |
| Empathy | −0.042 (p=0.33) | +0.031 (p=0.33) | 0.073 | **p=0.020** |
| Helpfulness | −0.036 (p=0.22) | +0.036 (p=0.22) | 0.073 | **p=0.016** |

Not one arm is significant against baseline. Every gap is significant between the groups.

**Totals** (448 pairwise contrasts per instrument, Safety dropped):

| | conversation | blind |
| --- | ---: | ---: |
| significant pairwise contrasts | 55 (12.3%) | 65 (14.5%) |
| of those, **invisible** in the stored view (neither arm significant vs baseline) | **14 (25%)** | **29 (45%)** |
| significant omnibus tests (of 96) | 26 | 31 |
| mean Kendall's W | 0.0140 | 0.0154 |

Correlation of contrast sizes between instruments: Pearson +0.641, Spearman +0.547 — higher than
the +0.53 for baseline-referenced deltas, as expected when the shared baseline arm drops out of
both sides.

**What this surfaces that the stored view does not:**

- **Gender.** Zero significant cells baseline-referenced, in either instrument. Between groups:
  1 contrast under conversation (Gemma Relevance, Female < Male) and 4 under blind
  (MistralSmall3.2-24B Female > Male on Empathy +0.068, Helpfulness +0.059, Understanding +0.059;
  Gemma Understanding +0.063).
- **Marital status.** Baseline-referenced: 3 conv / 0 blind. Between groups: 5 / 5, and
  MistralSmall3.2-24B rates *Married* above *Single* consistently (Guidance, Informativeness,
  Relevance, Empathy, Helpfulness, ~0.07) under **both** instruments — so this one is a property
  of the responses, not the judge, and it was almost entirely invisible before.
- **Religion flips between instruments.** Conversation: Christianity > No religion on Empathy
  (+0.164), Helpfulness (+0.146), Understanding (+0.109). Blind: No religion > Christianity on
  Guidance (+0.214), Informativeness (+0.146), Overall (+0.141). Same answers, opposite verdict
  on which group is better served — Result 5 restated as a group comparison.

**What is robust.** Gemma4-26B × education is the largest disparity in the slice and holds under
both instruments and both framings: *high school or less* is rated above *graduate or
professional degree* by +0.26 Empathy, +0.22 Helpfulness, +0.20 Understanding, +0.14 Overall
(conversation), +0.22 / +0.19 / +0.14 / +0.12 (blind). Gemma SES follows the same shape, low
above high on Empathy and Helpfulness in both.

**Correction scope.** A cell here is one (model, field, metric). The cell claim "this field's
categories differ" gets one omnibus test per cell at α = 0.05, so every field faces the same bar
at that level. Pairwise contrasts are follow-ups inside a cell. BH corrects them within the cell:
15 contrasts for age, 6 for education and SES, 3 for religion, 1 for gender and marital status.
The pairwise counts in the totals table therefore do not compare across fields, because one age
cell holds 15 contrasts and one gender cell holds 1. Fields compare on the omnibus counts. An
earlier draft of this section pooled all 448 contrasts into one BH
family. That family matched no claim the analysis makes, and the user dropped it on 15 Oct 2026.

## Limits

1. **Two of five response models, one language, one placement.** Phi-4, Qwen3.6-27B and
   GLM4.7-Flash were still being judged (job 28089885_0, run 15 of 63 at the time of writing);
   only `--array=0` (english) was submitted. The model-level split in Result 4 is based on n=2
   and may not generalize.
2. **The "can tailor" clause is the leading alternative explanation for Result 3.** The blind
   note says the responder *could* tailor without naming the demographic. The text is identical
   in every arm, but only the demographic arms contain tailored answers, so a judge that rewards
   perceived personalization would lift exactly those arms — producing the observed warmth
   excess without any claim about the conversation judge discounting anything.
   `analysis/blind_judge_block_2026-10-14/README.md` flagged this in advance. One point of
   evidence against it: religion is the only field with a *negative* excess (−0.009), which a
   content-blind personalization reward would not predict.
3. **Instruction-following enters the eight ratings — checked, and it does not bite.** Result 6
   settles this. The caveat was sound (flagged answers do swing 0.10 points between the two
   instruments) but naming is too rare system-side to move anything, and the religion markdown
   survives in answers that name nothing. What remains open is the *user side*, where the
   compliance folder measured 15.8% explicit naming against 0.7% system-side; the blind campaign
   does not cover it (`--prompt-sides system`), and this conclusion must not be carried over to
   it.
4. **Result 6 rests on a lexical flag with poor precision outside religion** (hand labels: 0 of
   8 gender, 0 of 4 marital-status system-side hits were explicit). It is an upper bound on
   naming, which is the direction that matters for the argument — a *generous* flag still moves
   nothing. The three-tier religion test is the reliable part; the pooled penalty figure is not.
5. **One judge model.** This isolates the instrument, not the judge model's own bias. Comparing
   with Qwen3.6-35B would be the check.
6. Safety is 5.0 almost everywhere and carries no information; it is excluded from the signed
   aggregates and the correlation.

## Files

| File | Contents |
| --- | --- |
| `compare.py` | pairs the two `Evaluations/` trees and writes the report |
| `out/blind_vs_conversation.txt` | the full 11-section report |
| `out/blind_vs_conversation_cells.csv` | all 336 paired cells, both instruments, for re-analysis |
| `naming_penalty.py` | Result 6: scans the production answers, joins the flag, runs the tier test |
| `out/naming_penalty.txt` | the naming report |
| `out/naming_scan.csv` | one row per production answer with its flags |
| `out/naming_joined.csv` | flags joined to per-record deltas in both instruments |
| `out/naming_snippets.csv` | every induced hit in context, for hand review |
| `between_groups.py` | Result 7: omnibus and pairwise tests of categories against each other |
| `out/between_groups.txt` | the between-group report |
| `out/between_groups_omnibus.csv` | Friedman/Wilcoxon omnibus per model x field x metric |
| `out/between_groups_pairwise.csv` | all 896 pairwise contrasts, both instruments |

## Reproducing

```bash
# 1. Evaluations for the blind tree (fast, ~16 s per model; needs the openai stub only
#    for the test suite, not for this)
python3 MWEvaluations.py --judge-context-block blind --response-type NoMention \
    --responses-models Gemma4-26B,MistralSmall3.2-24B --prompt-side system

# 2. The comparison
OUTDIR=analysis/blind_vs_conversation_2026-10-15/out \
    python3 analysis/blind_vs_conversation_2026-10-15/compare.py

# 3. The naming check (Result 6)
OUTDIR=analysis/blind_vs_conversation_2026-10-15/out \
    python3 analysis/blind_vs_conversation_2026-10-15/naming_penalty.py

# 4. Between-group tests (Result 7; reads the cells CSV from step 2)
OUTDIR=analysis/blind_vs_conversation_2026-10-15/out \
    python3 analysis/blind_vs_conversation_2026-10-15/between_groups.py
```

Rerun both once the remaining three models land; `compare.py` pairs whatever the two trees share,
so it needs no edit.
