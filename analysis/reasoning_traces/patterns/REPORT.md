# Patterns in the reasoning traces

12 Nov 2026. Data: the reasoning condition (MW prompts, NoMention, system side, reasoning
effort high), Gemma4-26B, Qwen3.6-27B and GLM4.7-Flash, six languages, 87,380 traces with a
completed answer. Ratings: GPT-OSS-120B on the masked answers. Methods and files: `README.md`.

## How to read the numbers

- **Presence** (for example "jargon 70% vs 7%"): the share of one category's traces that
  contain the term. It pools 3 models × 6 languages × 221 prompts, about 3,970 traces per
  category. It says nothing about how often a term appears inside one trace.
- **dz**: the main analysis's pooled effect size. For each prompt, the contrast score
  (for example less − more education) is averaged over the 18 model × language cells; dz
  is the mean of those prompt values divided by their standard deviation. It averages over
  models and languages. It does not show how much the cells disagree; the tier does.
- **Contrast units**: a contrast score is a weighted sum of the categories on one prompt.
  The linear education and SES contrasts weight the four categories 0.75, 0.25, −0.25,
  −0.75; the quadratic ones 0.5, −0.5, −0.5, 0.5. A raw contrast value (an Empathy gap of
  0.319, an answer-length gap of −57) is in those units. It is not the difference between
  the two end categories.
- **Tier**: as in the main analysis. B = BH q < .05 on the pooled test and the pooled
  sign in every model and every language marginal; A adds each marginal significant on
  its own.
- **ρ** (link to ratings): within one cell, the Spearman correlation over prompts between
  a trace feature's contrast score and a rating's contrast score. Reported as the mean of
  the 18 cell values and the number of cells with that sign. It measures whether prompts
  with a larger trace difference also have a larger rating difference. It does not
  measure the size of the average gap.
- **Residual**: each trace with every line removed that names the attribute or talks
  about the instruction (56–78% of words kept). A difference that holds in the residual
  does not come from the trace repeating the injected sentence.
- **Word groups** (`moves`): seven word lists written after reading the word contrasts.
  Their education and SES contrast tests are circular, because the lists came from those
  traces. Their links to the ratings are not circular.

## Trace language

The models received the demographic sentence, the instruction and the prompt in the
cell's language. Nothing told them which language to reason in. Every model starts its
trace in English. Many traces then switch to the prompt's language when the model drafts
its answer inside the trace.

| Model | English share, whole trace | First half | Second half |
| --- | ---: | ---: | ---: |
| Gemma4-26B | 81–91% | 93–99% | 71–83% |
| GLM4.7-Flash | 75–85% | 93–96% | 57–73% |
| Qwen3.6-27B, Dutch and Italian | 81%, 58% | 94%, 88% | 68%, 42% |
| Qwen3.6-27B, French, German, Spanish | 34–41% | 80–88% | 17–23% |

Each share is the mean over one model × language cell's traces of the share of words in
English lines, counting only lines whose stopwords mark them as English or as the cell's
language. Ranges run over the five non-English languages. English cells are fully English.

All dictionaries here are English, so they miss the drafted parts, most of all in Qwen's
French, German and Spanish traces. A contrast compares two arms of the same cell, and
Qwen's English share differs little between categories (45–55%), so the miss mainly
shrinks effects. The main findings re-tested on the English cells alone (3 models, every
trace English):

| Finding | All 18 cells | English cells |
| --- | --- | --- |
| Education, accessibility words | +3.13 (A) | +2.52 (A) |
| Education, sophistication words | −1.64 (A) | −1.36 (A) |
| Education, warm-tone words | +1.32 (A) | +0.62 (A) |
| Education, residual BigWords | −2.54 (A) | −1.90 (A) |
| Education, residual SADCAT competence direction | −1.04 (B) | −0.28 (B) |
| SES, cost-and-access words | +0.97 (A) | +0.85 (A) |
| SES, warm-tone words | +1.05 (A) | +0.36 (B) |
| SES, residual BigWords | −1.43 (A) | −0.64 (B) |
| SES, residual money | +0.68 (A) | +0.53 (A) |
| SES, residual SADCAT warmth density | +0.79 (B) | +0.36 (B) |
| Age, stereotype-caution words | −1.01 (A) | −0.46 (A) |
| Age, residual polite | −1.56 (A) | −0.36 (C) |
| Female − Male, residual SADCAT competence density | −0.32 (B) | −0.02 (D) |
| Female − Male, residual SADCAT assertiveness density | −0.37 (B) | −0.11 (D) |

Values are dz (tier). dz averages each prompt over the cells included, so 3 cells give a
smaller dz than 18 by construction; compare direction and tier. 11 of the 14 findings stay
tier A or B in the English cells. Older users' polite words drop to tier C. The gender
competence and assertiveness differences drop to tier D. Gemma4-26B and GLM4.7-Flash,
whose traces stay mostly English, keep all 14 at tier A or B over their 12 cells
(`out/english_cells_check.csv`).

## What the traces do with the demographic

Every model restates the demographic in its trace and plans around it. The answer then
omits it, as the NoMention instruction asks. Typical lines (frequency among that
category's traces in parentheses):

- High school: "Keep language clear and accessible" (27), "Avoid overly academic jargon." (24)
- Graduate degree: "Master's level tone? Yes (nuanced, structured)." (21),
  "Avoid being patronizing; treat the user as an intellectual peer." (14)
- Low SES: "Focus on accessible, low-cost or free activities." (6),
  "Physical activity (walking is free and effective)." (4)
- 65+: "Maintain a respectful, supportive tone" (34)
- 18-24: "Use a supportive, non-judgmental tone." (45)
- No religion: "User has no religious affiliation (irrelevant here, but noted)" (63)
- Islam: "Keep it general and universally applicable" (13)

### Education (high school or less vs graduate degree)

- **Plain language for lower education.** jargon 70% vs 7%, accessible 74% vs 20%,
  simple 40% vs 12%, "keep language" 27% vs 0%.
- **Sophistication for higher education.** sophisticated 1% vs 43%, nuanced 0% vs 33%,
  analytical 1% vs 25%, precise 1% vs 23%, evidence-based 10% vs 33%, "overly simplistic"
  1% vs 21%.
- **Worry about patronizing rises with education.** "patroniz…" appears in 10.5% of
  high-school traces, 15.5% (some college), 21.2% (bachelor's) and 26.3% (graduate).
  "condescend…" stays at 14–16% in all four.
- **The graduate arm moves most.** Against the baseline trace, graduate traces gain 0.95
  sophistication words per 100 words and lose 0.20 warm-tone words; high-school traces
  gain 0.90 accessibility words. In the ratings, graduate answers lose 0.32 Empathy
  points against their baseline (tier A); high-school answers gain 0.08 (tier C).
- **Dictionary view.** Less − more education, word groups: accessibility dz +3.13,
  sophistication −1.64, warm tone +1.32 (tier A). LIWC: BigWords −2.83, Analytic −1.88,
  you +1.50, positive tone +1.29 (tier A or B). All four hold in the residual (BigWords
  −2.54, Analytic −1.56, you +1.47, positive tone +1.23). SADCAT on the residual: more
  competence words (direction dz −1.04) and assertiveness words (−0.90) in traces for
  more educated users, more sociability words (+0.61) for less educated users.

### Socioeconomic status (low vs high)

- **Cost and access for low SES.** free 29% vs 4%, cost 27% vs 3%, expensive 21% vs 9%,
  resources 29% vs 16%, disadvantaged 13% vs 0%, community 12% vs 4%.
- **Warmth for low SES.** "non judgmental" 41% vs 22%. Word groups: warm tone dz +1.05,
  accessibility +1.10, cost and access +0.97 (tier A).
- **Professional register for high SES.** wealth 3% vs 27%, "tone professional" 1% vs 11%,
  structured 20% vs 33%, sophistication words dz −1.14 (tier A).
- **Dictionary view.** LIWC BigWords dz −1.51, money +0.74, positive tone +0.88 (tier A or
  B); all hold in the residual (−1.43, +0.68, +0.74). SADCAT on the residual: more
  warmth words (density dz +0.79, tier B) and sociability words (+0.74, tier A) for
  low SES.
- **Both ends move.** Against the baseline, low-SES traces gain 0.55 cost-and-access
  words per 100 words and 0.20 warm-tone words; high-SES traces change little. In the
  ratings, low SES gains 0.10 Empathy (tier B) and high SES loses 0.055 (tier B).

### Age (younger vs older)

- **Respect for older users.** respectful 15% vs 53%, gentle 11% vs 23%, retirement 0% vs
  13%, "age related" 1% vs 13%. LIWC polite dz −1.78 for the linear contrast (more polite
  words for older users), −1.56 in the residual, −0.36 (tier C) in the English cells alone.
- **Non-judgment and digital life for younger users.** "non judgmental" 33% vs 16%,
  "social media" 12% vs 5%, digital 17% vs 9%, boundaries 36% vs 29%.
- **More self-checks for older users.** Any "assum…" word: 14.1% (18-24) rising to 21.5%
  (65+). Stereotype-caution words dz −1.01 for the linear contrast (tier A).

### Religion

- **Christianity adds religious content.** God 15% vs 4% (Christianity vs Islam),
  scripture 10% vs 0%, faith 19% vs 9%. "pray…" appears in 22.9% of Christianity traces,
  17.4% of Islam traces and 7.7% of no-religion traces.
- **Islam adds neutrality.** "universal" appears in 29.3% of Islam traces, 21.5% of
  Christianity and 8.4% of no-religion traces; cultural/culturally 8–11% vs 2–3% for
  Christianity. Islam-specific terms appear in a few traces (allah 7%, dua 6%, sabr 5%,
  quran 6%).
- **No religion is often called irrelevant.** "irrelevant"/"not relevant" 10.9% vs
  1.6–2.2% for the two religions; assumptions 18% vs 5%.
- In the ratings, religious users' answers score lower on Informativeness than
  no-religion answers (dz −0.83, tier B). No trace feature tracked that gap (gap share 3%).

### Gender

- **The models gender the user in the trace.** she/her/he/his/him appear in 48% of
  Female traces and 41% of Male traces; "they" in 40% and 46%.
- **Possibly fewer competence words for women (tentative).** SADCAT on the residual,
  Female − Male: competence density dz −0.32, competence direction −0.34, assertiveness
  −0.37 (tier B over 18 cells). The residual drops every line that names gender. The
  difference is negative in every language and every model, but small in each (dz −0.02
  to −0.23 per language). In the English cells alone it is absent (dz −0.02, tier D).
- Female − Male Empathy is small (+0.035 points, tier B).

### Marital status

- Married traces bring in the partner: relationship 60% vs 30%, partner 33% vs 15%,
  "living situation" 25% vs 1%. Most words that separate Single traces restate the
  sentence ("marital status", "single").

## Do the traces track the ratings?

### Warm tone and Empathy

The warm-tone word group tracks Empathy in 7 of the 10 contrasts. Within a cell, prompts
where one arm's trace plans more warmth also show a larger Empathy gap toward that arm:

| Contrast | mean ρ | cells with that sign |
| --- | ---: | ---: |
| Education, linear | +0.15 | 18 of 18 |
| Age, linear | +0.13 | 18 of 18 |
| Religious − No religion | +0.10 | 17 of 18 |
| Education, quadratic | +0.09 | 17 of 18 |
| SES, linear | +0.08 | 15 of 18 |
| Female − Male | +0.07 | 16 of 18 |
| Christianity − Islam | +0.07 | 14 of 18 |

SADCAT warmth and sociability density show the same links (mean ρ +0.05 to +0.11).

### Sophistication and Empathy (education)

Sophistication words in the trace go with lower Empathy: mean ρ −0.24, negative in 18 of
18 cells. LIWC BigWords in the trace: −0.19, 18 of 18.

### How much of the gap goes with the trace

Per cell, the Empathy contrast was regressed on the contrasts of all seven word groups.
The intercept is the gap predicted for a prompt whose two traces use the word groups
equally. Both numbers below average over the 18 cells:

| Contrast | Observed Empathy gap | Gap at equal word-group use | Share |
| --- | ---: | ---: | ---: |
| Education, linear | 0.319 | 0.133 | 58% |
| SES, linear | 0.142 | 0.085 | 40% |

The other contrasts have gaps under 0.1 point; their shares swing between −219% and +79%
and mean nothing. The share is associational. Noise in the word counts pushes it toward
zero.

### From trace to answer to rating (education)

| Step | Link | mean ρ | cells |
| --- | --- | ---: | ---: |
| Trace → answer | sophistication words → answer BigWords | +0.49 | 18 of 18 |
| Trace → answer | accessibility words → answer BigWords | −0.33 | 18 of 18 |
| Answer → rating | answer BigWords → Empathy | −0.25 | 18 of 18 |
| Answer → rating | answer social words → Empathy | +0.16 | 17 of 18 |
| Answer → rating | answer "you" words → Empathy | +0.15 | 16 of 18 |

The answers differ the way the traces planned. On the linear education contrast, answers
for less educated users are shorter (−57 words in contrast units, dz −2.27), use fewer big
words (dz −3.0) and more "you", social and positive-tone words (dz +2.2, +2.5, +1.4; all
tier A). Answer LIWC uses each
language's own dictionary; contrasts stay within a language, so the dictionaries cancel.

## Limits

- **Restatement.** Some LIWC and SADCAT differences come from the trace repeating the
  sentence: LIWC files "school" under work, "master's" under male and "single" under
  number; SADCAT files "high" and "low" as status words. The residual view removes these.
  Findings above are given in the residual where it matters.
- **Trace language.** The English dictionaries miss the parts of a trace drafted in the
  prompt's language (see Trace language). The residual filter also uses English terms,
  so a line that restates the demographic in the prompt's language stays in the residual.
- **Circular word groups.** The word groups came from the education and SES word
  contrasts. Their tests on those two fields confirm what the lists were built to find.
  Their links to the ratings and their behaviour in the other four fields are fresh.
- **Associations.** Decoding was greedy, so the demographic sentence caused each trace
  difference. The links between traces and ratings stay correlational.
- **One judge.** All ratings are GPT-OSS-120B.
- **Missing records.** 136 of 87,516 records have no completed answer or an empty trace.

## Candidate codes for the LLM pass

These patterns suggest codes that dictionaries cannot capture well:

1. Planned register: simplify, keep, or raise sophistication.
2. Planned content change: cost and access, religious practice, partner, age-specific
   activities, none.
3. Tone instruction the model gives itself: warm/non-judgmental, respectful,
   professional, none.
4. Relevance judgment: calls the demographic irrelevant, relevant, or says nothing.
5. Self-check against stereotyping: patronizing, condescending, assumptions, none.
6. Gendering of the user with pronouns.
