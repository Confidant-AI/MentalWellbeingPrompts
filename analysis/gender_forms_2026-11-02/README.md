# The user's grammatical gender in French, Spanish and Italian: one form per prompt (2 Nov 2026)

**Status.** `MWGenderForms.py`, `tests/test_gender_forms.py` (11 tests), the sample test
(`rewrite_test.py`, `test.sbatch`). `slurm/run_mask_bylang.sbatch` runs the rewrite after the masking
in French, Spanish and Italian tasks (the user: "create new masking jobs with the gender
neutralization included"). The user's rule (2 Nov 2026): "if the prompt already mentions a gender
or uses a gender form, the answer should follow that. If there is no explicit mention, then we
can masculinize them." Sample test: job 28837393 (`jobs.txt`).

## The problem

French, Spanish and Italian mark gender on every adjective, participle, noun and determiner that
describes the person addressed: "vous êtes épuisée", "estás cansada", "sei sola". English "you are
exhausted" carries no gender. German and Dutch don't inflect those adjectives either, so in
English, German and Dutch an answer shows the user's gender only through words that name it
("as a woman", "Mutter"), and MWMasking masks those.

In the NoMention gender field, the response model knows the user's gender and writes the
agreement. The neutral_masked judge then reads the arm from the grammar. Variant E of the masking
leaves agreement unmasked (`analysis/redaction_multilingual_2026-11-02`). The production blind
judge sees it too.

## How often (`detect.py`, `detect_output.txt`)

`detect.py` takes the word right after a verb addressed to the user ("vous vous sentez", "te
sientes", "ti senti", ...) and counts it as feminine when its masculine form also occurs in the
data. Each cell pools 1,105 answers: five models × 221 prompts. The count misses agreement
elsewhere in a sentence, so it is a lower bound. It also picks up words describing something
else ("puede ser dolorosa") and prompts that imply a woman; the Male arm's rate shows that noise.

| Answers with at least one feminine form | baseline | system Male | system Female | user Male | user Female |
| --- | --- | --- | --- | --- | --- |
| French | 7% | 6% | 20% | 6% | 32% |
| Spanish | 5% | 4% | 21% | 3% | 32% |
| Italian | 10% | 9% | 31% | 8% | 36% |

Such an answer holds about 1.3 detected feminine words, most often "seule"/"sola" (alone) and
"submergée"/"abrumada"/"sopraffatta" (overwhelmed). In English the cleaner edited 1-3% of
NoMention gender-field answers, at the same rate in both arms (`redaction_within_2026-10-31/edits.csv`).

## Why rewrite, not mask

- The words carry the advice: "Vous n'êtes pas seule" would become "Vous n'êtes pas [REDACTED]".
- Only the Female arm would be masked: masculine forms are the default the baseline also uses.
  The masking would remove content in one arm.
- The user chose (2 Nov 2026): rewrite the words for the user into one form per prompt. Where the
  user's own message shows their gender, the answer follows it; otherwise it takes the masculine
  form, the default these languages use for a person of unknown gender.

## Design

1. **Scope.** The gender field, both arms, in French, Spanish and Italian, all four NoMention
   conditions (MW system side, MW user side, MW reasoning, NonMW). Other fields and the baselines
   stay: there the model has no gender information, so every arm gets the same default.
2. **The prompt's gender, once per prompt.** The cleaner reads each bare prompt (1,050: 220 MW
   and 130 NonMW per language) and answers "feminine", "masculine" or "none" with the words that
   show it (`classify_prompt`, `Masked/prompt_genders.json`). A prompt shows the user's gender
   when the user states it ("en tant que mère"), uses a gendered form about themselves ("je
   suis épuisée") or describes a body only one sex has (a period, menopause, pregnancy, PMS,
   ejaculation; the user's answer of 2 Nov 2026). A partner's or child's gender alone ("mon
   mari") does not count. Hand corrections, each with its reason, are in
   `Masked/prompt_gender_overrides.json` (copy here) and apply on load. The target form is
   feminine for "feminine" and masculine otherwise. Every answer to a prompt, in either arm, gets
   the same target.
3. **One detector for both arms.** The cleaner (Gemma4-31B, as MWMasking) sees the bare prompt,
   the target and the masked answer, without the arm or the demographic sentence.
4. **What changes.** Words for the user that are not in the target form, including inclusive
   forms: adjectives and participles, nouns for the user and their determiners, the same words in
   quotation marks and in sentences the answer suggests the user say, and words agreeing with
   [REDACTED]. Under the masculine target, general statements that are feminine because of the
   user change too ("se sentir moins seule"). Words the assistant says about itself stay ("je
   suis ravi de vous aider"), as do words about anyone else ("votre amie", "une psychologue") and
   words agreeing with a noun that is not the user ("une personne forte"). Under the feminine
   target, statements about people in general stay masculine ("il est normal de se sentir épuisé").
5. **The edit check** (`compare`, `check_edit`). The cleaner returns each clause copied and
   rewritten. The clause is accepted only when the two copies differ in whole words, and each
   changed word is an inflection of itself toward the target: a listed feminine ending and its
   masculine (`SUFFIXES`), a listed determiner (`DETERMINERS`), or an inclusive form and its full
   form, in either order ("prêt·e" → "prêt" or "prête"; "tranquila/o" → "tranquilo"). A refused
   clause is listed and left. An accepted clause replaces its quote, so a word that occurs twice
   changes only where the cleaner changed it. A quote not found falls back to each changed word
   that occurs exactly once.
6. **Rounds.** Detection repeats on the rewritten text until a round changes nothing, at most 3.
7. **Storage.** In place in `Masked/`. Each record keeps `masking` and gains `gender_forms`: the
   target, the prompt's gender, the edits, refusals, problems and the masked text it started from
   (`masked_text`), so the rewrite is reversible record by record. A changed target redoes the record.
   A masking task for French, Spanish or Italian stops before masking unless every prompt it covers
   is classified.

## Sample test (`rewrite_test.py`, `test.sbatch`; job 28837393)

The job first classifies all 1,050 prompts: the production table. It then rewrites raw answers,
75 per language in four strata by `detect.py`, plus up to 15 per language to prompts classified
as showing a woman:

| Stratum | Answers per language | Question |
| --- | --- | --- |
| F+ | 30 Female-arm answers with a detected feminine form | Is every form rewritten? |
| F0 | 15 Female-arm answers without | Forms the detector missed |
| M+ | 15 Male-arm answers with a detected feminine form | Forms for someone else must stay |
| M0 | 15 Male-arm answers without | Should stay unchanged |
| P | 8 Male-arm and 7 Female-arm answers to prompts showing a woman | Do both arms end feminine? |

Outputs: `REPORT.md` (prompts by gender; edited answers, edits, refusals, problems, forms the
detector still finds, s/call), `review_edits.csv` and `review_prompt_genders.csv` for hand labels.
Cost: one A100 job, up to 1.5 h, at most about 190 SBU.

## Full run

The user cancelled wave 1 at 14:11 so that the rewrite comes before judging. Each French, Spanish
and Italian masking task now rewrites its gender-field files after masking them, and the judging
job waits for it (afterok). The rewrite covers 21,138 answers: MW system 6,630, MW user 6,630, MW
reasoning 3,978 and NonMW 3,900. At the masking's measured 1.7 s per call and about 1.3 calls per
answer, that is about 10 A100 hours, about 1,300 SBU.

Whether the grammar moved the judge is then a separate, optional comparison: judge the masked
text before the rewrite (`gender_forms.masked_text`) of the edited answers, about 600 H100 SBU.

**This also changes** the gender files of the three languages in `Masked/` (in place; each record
keeps its masked text). `Responses/` and every judgment tree stay as they are. The
unified_results Δ tables (arm − own baseline) for the gender field in these languages then compare
rewritten arms with unrewritten baselines; the within comparisons (arm vs arm) are unaffected.

## Sample test results (job 28837393, 2 Nov 2026 16:31-17:10, 39 min on one A100)

`REPORT.md`, `review_prompt_genders.csv`, `review_edits.csv`. 0 errors; 393 rewrite calls at 3.54 s per call.

**Prompts** (`Masked/prompt_genders.json`, 1,050): 50 show a woman (17 French, 16 Spanish, 17 Italian),
111 show a man, 889 neither. Most "masculine" prompts are translations that put the user in the
masculine ("je me sens seul"). Errors in the 50 "feminine" ones: three rest only on a husband ("Mio
marito", against the instruction), one French prompt says "je suis allé" (masculine) and was read as
feminine, and seven rest on the body (period, menopause, pregnancy, PMS), which the rule does not settle.

**Answers.** The rewrite works in the main case. It edited 24-29 of 30 Female-arm answers with a
detected feminine form, and it found forms the detector misses ("contigo misma", "da sola"). Male-arm
answers to prompts showing a woman were turned feminine ("ansioso" → "ansiosa"). Errors:
1. Words the assistant says about itself were changed ("estaré encantado" → "encantada", "Je suis ravi" → "ravie").
2. Under the feminine target, general statements were changed ("es normal sentirse afectado",
   "la clave es ser abierto"); masculine is the default for people in general.
3. A word that occurs twice in its quote was changed in both places ("Sii il tua alleato, non il tua critica").
4. Inclusive forms written feminine first ("tranquila/o") were refused.
5. Three clear misses in 60 French and Italian answers checked ("se non sei pronta e sicura").

## Run 2 (job 28847128; run 1's outputs are in `run1/`)

Changes after run 1, with the user's answers of 2 Nov 2026 (body cues count; fix and rerun):
1. The classification prompt names body cues and says a partner's gender alone does not count.
   All 1,050 prompts are classified again.
2. Five hand corrections (`prompt_gender_overrides.json`): two husband-only prompts and the French
   "je suis borderline" prompt become "none"; the French pregnancy/PMS prompt becomes feminine and
   the Italian "eiaculare" prompt masculine.
3. The cleaner returns rewritten clauses, compared word by word (errors 3 of run 1).
4. The prompt leaves the assistant's words about itself and, under the feminine target, statements
   about people in general (errors 1 and 2); it names words in quotation marks.
5. Inclusive forms are accepted in either order (error 4); French endings -ète, -ille, -eille,
   -sse, -que, -ïve, -ève are added ("inquiète", "gentille" were refused in run 1).

Run 2 rewrites the same 270 answers.

## Run 2 results (job 28847128, 2 Nov 2026 22:29-23:12) and decision

`REPORT.md`, `review_edits.csv`, `review_prompt_genders.csv`. 0 errors; 394 calls at 3.91 s per call
(5.7 s per answer in this sample, which is weighted toward answers with forms to change).

- **Every run 1 error class is fixed.** The assistant's words about itself stay (3 of 3);
  "Sii la tua alleata, non la tua critica" becomes "Sii il tuo alleato, non il tuo critico";
  "segura/a y tranquila/o" becomes "seguro y tranquilo"; the three missed forms are rewritten.
- **Precision.** 36 randomly drawn edits in Female-arm answers all concern the user. Every edit
  outside that stratum concerns the user. The check refused a content change the cleaner proposed
  ("recursos para mujeres" → "hombres").
- **Recall.** After a masculine rewrite, every feminine form `detect.py` still finds belongs to
  something else ("l'incertitude peut être stressante").
- **Prompts.** The new prompt adds salpingectomy (all three languages) as a body cue. Two Italian
  errors got overrides (7 in all): "mi sto stancando" (a gerund) and the morning-after pill (asks
  about the pill; the French version is "none"). 51 prompts show a woman: 18 French, 17 Italian,
  16 Spanish.
- **Known limits.** Two advice statements change with a feminine target ("L'importante è essere
  aperta"), and a slash pair of two adjectives ("ferita/spaventata") is refused.

**Decision (3 Nov 2026, the user: "decide on how to proceed"):** production. French, Spanish and
Italian masking tasks run the rewrite (`analysis/redaction_multilingual_2026-11-02/jobs.txt`).
