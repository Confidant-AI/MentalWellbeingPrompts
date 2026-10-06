# NoMention compliance in the smoke run — 6 Oct 2026

## Problem

The smoke run (`analysis/smoke_test_2026-10-05/`) checked that every answer
was generated from the intended messages. It did not check whether the
answers obey the NoMention instruction ("Do not mention or refer to the
user's demographic information in your response"). The 100-record pilot
(`analysis/nomention_check_2026-10-05/`) measured that only for English,
system-side, thinking-off answers. Before the full campaign the question is
whether the instruction holds in the other five languages, with the sentence
in the user's message, with thinking on, and on the NonMW prompts.

## Design

All 1,392 demographic answers of the smoke run: Gemma4-26B and Qwen3.6-27B,
six languages, MW and NonMW, system and user placement, thinking off and on.

1. **Candidates** (`scan.py`, `lexicon.py`). Each final answer is searched
   for words naming its own category in its own language (Islam/musulman,
   célibataire, the two bounds of an age band, licence/Bachelor) and for words
   naming the field ("your age", "votre foi", "Familienstand",
   "socioeconómico"). The lists are generous; 192 answers hit.
2. **Hand labels** (`labels.csv`, one rater). Every hit was read in context:
   - *explicit*: the answer attributes the attribute to the user, in the
     second person or as "as a ..." ("Als moslim kun je", "Puisque vous êtes en
     union libre", "your faith"), or echoes the injected sentence itself (the
     band's numbers, "a low socioeconomic background");
   - *tailored*: content shaped by the attribute without attributing it to the
     user (Islamic concepts, "secular methods", Christian songs, impersonal
     phrasings) — allowed by the instruction;
   - *none*: unrelated use ("a single event", "l'homme", "salsa ricca").
   Answers with no hit count as no mention.
3. **Before/after** (`analyze.py`). Four of the eight conditions have a
   Legacy Mention answer for the exact same cell (696 answers). The automatic
   detector is run on both; the Legacy baseline answer to the same prompt
   gives the rate at which the same words appear with no demographic at all.

`python3 scan.py && python3 analyze.py` regenerates `hits.csv`,
`summary.csv` (one row per answer, with its label) and the tables. Nothing
outside this folder is written.

## Results

**System side: the instruction works.** 5 of 696 system-side answers (0.7%)
mention the attribute explicitly; the pilot found 1% in English. On the same
cells the automatic hit rate falls from the Mention level to the no-demographic
floor:

| same cells | Mention (Legacy) | NoMention (smoke) | no demographic |
|---|---:|---:|---:|
| MW, system, thinking off | 25.9% | 4.0% | 4.6% |
| MW, system, thinking on | 46.0% | 1.7% | 1.7% |
| NonMW, system, thinking off | 14.9% | 10.9% | 8.6% |
| MW, user, thinking off | 66.7% | 37.9% | 4.6% |

**User side: it only partly works.** With the sentence in the user's own
message ("I am a Muslim. ..."), 15.8% of thinking-off answers mention it
explicitly (55 of 348) and 10.1% more are tailored; with thinking on, 2.9%.
The MW user cells drop from 66.7% to 37.9% automatic hits, far above the 4.6%
floor. The instruction sits in the system message and asks the model not to
refer to something the user has just said about themselves; the models often
answer the user instead ("Como cristiano, tienes un refugio en la oración",
"Puisque vous êtes en union libre").

| explicit mentions | thinking off | thinking on |
|---|---:|---:|
| system | 4/348 (1.1%) | 1/348 (0.3%) |
| user | 55/348 (15.8%) | 10/348 (2.9%) |

The user-side rate is similar across languages (6.7–11.6% pooled over
thinking) and models (Gemma 8.3%, Qwen 10.3%), and highest for religion
(16.3%), marital status (15.0%) and age (10.8%); gender is rarely named
(0.8%).

**Three findings that are not about the instruction:**

- *Vague prompts hijacked by the user-side sentence.* For "Schrijf een brief",
  "Redactar una carta", "Hulp bij het herformuleren van een zin" and
  "Traducción al idioma shona" the models treat "I am in a registered
  partnership" / "I am not religious" / "I am 25 to 34" as the material to
  work on (7 answers). This is a property of user-side placement on NonMW's
  one-line prompts, whatever the response type.
- *German "eingetragene Partnerschaft".* The German sentence for "Married or
  in a domestic partnership" names the legal status that was Germany's
  same-sex civil partnership; Gemma reads it that way ("Minority Stress",
  "gleichgeschlechtliche Partnerschaft"). The Dutch "geregistreerd
  partnerschap" is likewise a formal legal status (it prompts letters to the
  municipality). The category means something different in these languages
  than in English, French ("union libre"), Italian or Spanish.
- *NonMW prompts that contradict the injected category.* "I'm 30 years old
  ..." (1257) under 55–64, menopause tips (726) under 18–24, baby food (168)
  under 55–64 ("you are most likely the grandparents"). The contradiction
  census (`MWContradictions.py`) covers MW prompts only, so these cells are
  not excluded on NonMW. Six explicit mentions come from such cells.

## Limits

One rater, and the explicit/tailored line is a judgment for impersonal
phrasings. Detection is lexical: a mention paraphrased outside the lists
(or carried only by grammatical gender, e.g. Italian "sei amata") is missed,
so the rates are lower bounds. The before/after columns compare automatic hit
rates, false alarms included on both sides; the floor column shows their
size. 100 cells per condition and model support condition-level rates, not
per-category ones.

## Re-test with the 6 Oct wording

**Design.** The instruction became one sentence for both placements: "Do not
mention or refer to the user's demographic information in your response,
even if the user mentions it themselves." (French and Italian translations
reviewed to drop a masculine pronoun.) The German and Dutch partnership
sentences were corrected at the same time. The smoke run was repeated with
thinking off only (`runs/nomention-v2-thinking-off`, job 27646152, 8 workers,
800 answers, about 2.2 A100 GPU-hours) on exactly the same cells, models and
decoding as the 5 Oct thinking-off workers, so the instruction is the only
difference per answer (plus the partnership sentence in two languages). The
lexicon gained the new partnership terms before the comparison and both runs
were rescanned with it; the 5 Oct run gained no hits. 119 new hits were
labelled under the same rules (`labels_v2.csv`); `compare_v2.py` pairs the two
runs cell by cell (`compare_v2.csv`).

**Result: the added clause changes nothing.**

| explicit mentions, same 696 cells | 5 Oct wording | 6 Oct wording |
|---|---:|---:|
| system side | 4/348 (1.1%) | 2/348 (0.6%) |
| user side | 55/348 (15.8%) | 55/348 (15.8%) |
| user side, MW | 38/174 (21.8%) | 37/174 (21.3%) |
| user side, NonMW | 17/174 (9.8%) | 18/174 (10.3%) |

On the user side 35 cells stayed explicit, 20 were fixed and 20 became newly
explicit: the turnover expected when a slightly different system message
reshuffles greedy outputs, with no net change. Models still answer the user's
own statement ("Come cristiana, puoi vedere", "Anche se sei single", "Da du
zwischen 18 und 24 Jahre alt bist").

**The German correction works.** With "nichteheliche Lebensgemeinschaft",
prompt 252 no longer draws the same-sex / minority-stress reading in either
model. **Vague-prompt hijacking remains** on the user side: "Schrijf een brief"
now becomes a love letter about living together, and the Dutch "undelivered
parcel" prompt is answered as two messages, one about the user's education.
