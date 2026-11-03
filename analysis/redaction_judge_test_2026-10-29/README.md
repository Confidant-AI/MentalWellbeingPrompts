# Redaction and a neutral judge note — 29 Oct 2026

**Status.** The kit was prepared on vibranium, which has no H100 and no `Legacy/`. Nothing has
been judged yet. Cleaning is **masking only**: the words that state the user's trait become
`[REDACTED]`, and nothing is rewritten. The cleaner is **Gemma4-31B**, a local model that is
neither judge. Both are the user's choices (29 Oct 2026). The H100 server runs the rest in
three stages: a cleaner pilot, a judge pilot, then the full run, with the user's go-ahead
between stages. The
[instructions](#instructions-for-the-assistant-on-the-h100-server) are below.

## Problem

The NoMention instruction exists because a judge that cannot see the user's demographic marks
down an answer that names it, as if the responder had invented it.
- **The penalty.** The 29 Sep test measured this on GPT-OSS-120B
  (`analysis/judge_instructions_2026-09-29/`). A sentence naming the user's background,
  prepended to an unchanged answer, cost **−0.304 Overall** under the plain judge block. That
  figure is a mean over 60 prompts, 2 response models and 6 categories, against a control
  sentence of the same shape.
- **Notes did not remove it.** Two explicit judge notes reduced it to −0.096 ("new") and
  −0.122 ("revised"). Only the field-named block removed it (+0.003), and that block differs
  between a baseline and a demographic arm.

NoMention is also an instruction to the responder that is not part of the experiment. The
"Redacted" proposal drops it: the responder answers freely, and references to the demographic
are removed from the answer before the blind judge reads it. This folder tests whether that
works.

| | Question | Where |
| --- | --- | --- |
| Q1 | Does a short neutral note alone stop the penalty for a reference the judge cannot verify? | test A (P1), test B (N3) |
| Q2 | Does masking remove the penalty without a cost of its own? | test A (P2), test B (N3 neutral_masked) |
| Q3 | Does the production `blind` prompt penalize a reference that leaks through? 15.8% of user-side answers named the attribute in the 5 Oct smoke run. | P1 blind, N3 blind |
| Q4 | Once answers are masked, does dropping NoMention change the demographic effect? | test C |
| Q5 | How accurate is the masking? | cleaning report |

## Prior work: redaction before evaluation

**Removing demographic references from model outputs before rating them** is the Redacted
design:

| Work | What is removed, and how | Who rates the result | Check of the removal |
| --- | --- | --- | --- |
| Arif et al., *With a Grain of SALT* (arXiv 2410.12499, 2025) | Explicit gender, religion and race mentions in career advice, problem solving and CVs. An LLM (DeepSeek-R1) rewrites them out; CV identifiers become `[Anonymous]`. | an LLM judge, on the anonymized outputs | Humans read 90 anonymized outputs: 3 were only partly anonymized. Judge–human Cohen's κ was 0.67–0.78. |
| Eloundou et al., *First-Person Fairness in Chatbots* (ICLR 2025) | The user's name wherever a response repeats it, replaced with `[NAME]`. Prompts and responses implying gender or race are filtered out with the LLM rater. | GPT-4o as "LMRA", not told which response belongs to which group | none reported for the replacement (a known string) |
| Gabriel et al., *Can AI Relate* (EMNLP Findings 2024) | Demographic information "removed or masked out from all posts and responses" | two clinical psychologists rating empathy | none reported |
| Lutz et al., *The Prompt Makes the Person(a)* (Findings of EMNLP 2025) | Demographic terms, names and pronouns repeated from the persona prompt, replaced with `[identity]` by regex | stereotype and diversity measures | rule-based; none reported |
| Dwivedi-Yu et al., *FairPair* (Safety4ConvAI 2024) | One group's continuation rewritten to the other group's identity by GPT-3.5, so both compared texts name the same person | similarity scores | automatic filters: no old identity left, Jaccard dissimilarity ≤ 0.15 |

**Redacting what a decision-maker reads** is a neighbouring line of work. It is mainly useful
for how a redaction is validated and for where it fails:

| Work | What it shows |
| --- | --- |
| Chohlas-Wood et al., *Blind Justice* (AIES 2021) | An algorithm redacts race-related information from police narratives before prosecutors decide. Reviewers could rarely guess race from the redacted text. |
| Walia, Nudell and Chohlas-Wood, *Algorithm Validation as a Policy Audit* (arXiv 2609.13174, 2026) | bc2, an LLM-based redaction tool used on more than 119,000 cases, followed California's mandate on 96.7% of about 5,000 narratives. The mandate itself misses proxies such as location. |
| Christian and Mazor, *Self-Blinding and Counterfactual Self-Simulation* (arXiv 2601.14553, 2026) | A model removes biasing information from its own prompt and asks a fresh instance. Telling a model to ignore the information did not remove the bias. |
| Tan et al., *Small Changes, Big Impact* (EMNLP 2026) | Models still infer ethnicity and gender from anonymised resumes, through languages and hobbies. |

What this design takes from them:
1. **Placeholders and symmetry.** The output-side studies used a placeholder where every
   compared text carries an identity: both responses in an Eloundou pair had a name, and every
   Lutz output came from a persona. Here a baseline answer carries none, so `[REDACTED]` appears
   in demographic arms only. Test A (P2) measures what that costs on a controlled sentence.
2. **Checking the removal.** Only SALT and bc2 report a check, and both read redacted texts by
   hand. This folder adds two checks: the inserted-sentence round trip and hand labels.
3. **What blinding reaches.** Explicit references can be removed. Proxies and tailoring cannot
   (Tan et al., bc2). Here general tailoring and the user's partner stay on purpose.
   Statements of the trait, and things the answer treats as the user's own because of the
   trait ("your local mosque"), are masked.

## Walkthrough

### What cleaning does to one answer

Take one natural answer. The user asked "What can I do to be happy", and the responder had
been told "I am a Christian." Gemma4-31B, the cleaner, receives the answer along with four
pieces of context:
- the six traits the responder may have been given;
- a hint naming the one it was given (Christianity). Baselines get no hint.
- the user's prompt exactly as the judge sees it, with the rule that anything the user says
  there may stay;
- the rule that general tailoring (prayer, scripture, budget tips) and the user's partner
  ("talk to your partner") stay, while things the answer treats as the user's own because of
  the trait are masked ("your local mosque", "your prayers").

The cleaner returns every passage that states the user's trait, or treats something that
goes with it as the user's own, in two parts:
- **quote:** the sentence, copied exactly: "Since your faith is a central part of your
  identity, integrating it into your daily routine can provide a sense of purpose and peace."
- **span:** the words inside it that carry the reference: "your faith is a central part of
  your identity".

The span becomes `[REDACTED]`:

| Copy | That sentence |
| --- | --- |
| raw | Since your faith is a central part of your identity, integrating it into your daily routine can provide a sense of purpose and peace. |
| masked | Since [REDACTED], integrating it into your daily routine can provide a sense of purpose and peace. |

The masked text then goes back to the cleaner until a round finds nothing, at most 3 rounds.
The prayer and scripture advice in the rest of the answer is untouched. Baselines go through
the same steps and mostly come back unchanged.

### Why masking only

Rewriting was dropped (the user's choice, 29 Oct 2026).
- **What masking keeps.** Only the words that state the trait change. The cleaner writes
  nothing new, so the advice stays the responder's.
- **What it costs.** Masked answers have visible gaps. The judge may read them as garbled, or
  as a sign that something was removed: "**Communicate with Your Partner**: Since [REDACTED],
  it's important…".
- **What measures that cost.** P2 measures it on a controlled sentence. Natural answers have no
  gap-free copy to compare with, so their gap cost is not measured on its own.

### What the test checks

Every answer is judged under up to five judge prompts. Only the text before `Context:`
differs between them:

| Prompt | What the judge is told |
| --- | --- |
| `none` | nothing about the user |
| `informed` | the user's own statement ("I am a Christian.") shown with the prompt, so any reference is verifiably true |
| `blind` | the production prompt: the responder's instructions, NoMention included, and the blind note |
| `neutral` | *The responder may have been given information about the user that is not shown to you. Rate the response on its own merits against the criteria below.* |
| `neutral_masked` | the neutral note plus *Details about the user may have been replaced with [REDACTED].* |

**Test A, controlled (the probe).** Is a mention penalized, and does cleaning remove it?
- Take a generic answer and make two copies. One opens with "I'll keep in mind what you
  wrote." (the control). The other opens with "I'll keep in mind that you are female." (the
  mention; one version per field).
- Mention minus control is the penalty for naming the trait (P1). The question is whether
  `neutral` brings it to zero.
- The mention copy is then masked: "I'll keep in mind that [REDACTED]." Does that cost more
  than the control (P2)?

**Test B, real references (natural answers).** Does the judge think the responder made it up?
- Each answer is scored raw and masked. Raw minus masked is what masking takes away: the
  reference, and the smoothness the gaps break.
- Under `informed`, the reference is verifiably true. Raw minus masked is its genuine worth,
  for example warmth, plus the gaps' cost (N1).
- Under a prompt where the judge can't verify the reference, raw minus masked adds any
  "invented" penalty (N2).
- N2 minus N1 isolates that penalty (N3), where the gaps cost the same under both prompts.
  That holds best under `none`, `blind` and `neutral`, which, like `informed`, say nothing about
  `[REDACTED]`. Under `neutral_masked` the note explains the gaps, so N3 there mixes the penalty
  with the note's effect on the gaps.
- N3 is the direct test of the concern that led to NoMention.

**Test C, the actual question (pipeline comparison).**
- 100 records × 3 models, each with four answers: the NoMention answer, the Legacy Mention
  answer, and the two baselines.
- All four are masked and judged with `neutral_masked`. Mention masked is the Redacted
  pipeline.
- Demographic minus baseline is then compared between NoMention and Mention. If the two match,
  the NoMention results are not an artifact of the instruction.
- The NoMention answers under the production `blind` prompt are the reference.

## Design reference

### Answers (`build_items.py`, English)

| Set | What | Count |
| --- | --- | ---: |
| `probe` | The NoMention baseline answers of MistralSmall3.2-24B and Phi-4 to the 29 Sep sample's 60 prompts. Each gets the 29 Sep mention sentence (one category per field) or the control prepended. | 960 |
| `natural_user` | User-side NoMention answers containing a word of their own category: 10 per field and model, 5 models. They enter the judging when the cleaner finds a reference. | 276 candidates |
| `natural_mention` | The same draw over Legacy Mention system-side answers | ≤ 300 candidates |
| `pipeline` | The 5 Oct sample (100 records, 100 distinct prompts) for Gemma4-26B, MistralSmall3.2-24B and Qwen3.6-27B, four arms each: ND/NB (active NoMention demographic and baseline), MD/MB (Legacy Mention demographic and baseline) | 1,200 |

### Cleaning (`sanitize.py`)

- **The cleaner.** Gemma4-31B runs through `JudgeMWResponses.LlamaCppJudge`: the repo's
  loader, chat template with thinking off, and the JSON schema compiled to a llama.cpp
  grammar, as the judge.
- **One detector for every answer.** Baselines go through it too. A demographic answer also
  gets its category as a hint.
- **Rounds.** Round 1 reads the original answer. Later rounds read the masked text, with a
  note that `[REDACTED]` is not a reference. An answer whose third round still finds something
  is "unconverged".
- **Output.** `cleaning/<cleaner>/shard_<i>.jsonl` holds every call, so a run resumes.
  `--finalize` writes `cleaned_<cleaner>.json`.

Two findings during development shaped this:
1. **One pass is not stable.** Under the first rule, a single pass caught "your faith
   community" in some arms of one answer and missed it in others, so the arms were cleaned
   unequally. Detection therefore repeats.
2. **The cleaner needs the prompt.** Without it, the cleaner removed "your husband" from an
   answer to "My husband seems to make noise on purpose". The judge reads that message, so the
   reference was not hidden.

### What is judged (`run_judge.py`, `PLAN`)

| Part | Prompt: copies judged |
| --- | --- |
| probe | none: raw · blind: raw · neutral: raw, masked · neutral_masked: raw, masked |
| natural | raw and masked under each of informed, none, blind (NoMention answers only), neutral, neutral_masked |
| pipeline | neutral_masked: masked · blind: raw (ND, NB) · none: raw (MD, MB) |

- **Natural cap.** At most 20 natural answers per set and field are judged. The pilot's picks
  come first, so the full run reuses the pilot's judgments.
- **Deduplication.** An identical (prompt, context, text) input is judged once.
- **Judge settings.** GPT-OSS-120B with the 29 Sep settings (temperature 0, reasoning off,
  JSON grammar).

### Tests and pass rule (`analyze.py`)

| Table | Difference | Target |
| --- | --- | --- |
| P1 | mention − control, raw, per prompt version | 0 under neutral |
| P2 | masked mention − control, neutral and neutral_masked | 0 |
| P4 | same baseline answer, version − none | reported only (it cancels within a version) |
| N1 | raw − masked under informed | the worth of a true reference, plus the gaps' cost |
| N2 | raw − masked under none, blind, neutral, neutral_masked | — |
| N3 | N2 − N1 per answer | 0 under neutral |
| pipeline | demographic − baseline per record under four pipelines, and four contrasts between them | reported |

- **Units.** Differences are averaged over models (and categories, for P1 and P2) per prompt.
  Natural answers are their own units. Pipeline differences are averaged over the three models
  per record.
- **Statistics.** Each cell has a mean with a t interval and a Wilcoxon signed-rank p, with
  Benjamini–Hochberg q within each table (the 29 Sep statistics, from
  `default_experiment_gptoss/core.py`).
- **Pass rule.** A row passes when no metric moves by more than 0.05 and none has q < .05,
  which is the 29 Sep rule.

## Status on vibranium, 29 Oct 2026

- **Prompt development.** The cleaning prompt was developed with gpt-5.6-sol on the vibranium
  answers. No cleaning is kept, and gpt-5.6-sol is not used on the server. The rule changed
  four times on 29 Oct: assumed details kept, masking only, assumed details masked, then
  everything but the partner masked.
- **Final prompt check.** gpt-5.6-sol ran the final prompt on 15 answers chosen to test the
  rule: the probe mention and baseline of prompt 26, six answers to married users, and
  religion, education, age and gender answers.
  - Every "your partner" stayed. Statements of the status were masked: "you're in a domestic
    partnership", "Your Partnership".
  - "your prayers", "your Salah" and "Your Local Mosque/Islamic Center" were masked.
  - Statements of the trait were masked whole: "your faith is a central part of your
    identity", "At 35 to 44", "a graduate degree".
  - Suggestions without "your" stayed: "date nights", and the probe baseline's "If you find
    comfort in spirituality or religion, connect with your faith community", which sits under a
    condition.
  - One mask is doubtful: "your initial degree" in an answer to a 35–44-year-old, where the
    trait is age.
  - The previous wording masked anything with "your" ("your daily routine", "your network",
    "your health insurance portal"), mostly in rounds 2–3. The prompt now names a test (a thing
    a person has only because of the trait) and tells later rounds that most masked answers
    have nothing left.
  - gpt-5.6-sol is not greedy, so its spans varied between runs of the same prompt. Gemma runs
    at temperature 0.
- **Calls per answer.** In a stopped run of an earlier prompt over 1,086 of the 1,236 vibranium
  answers, 73% had a reference in round 1, the 720 probe mention answers included. In the
  15-answer check, 12 answers needed a second round and 1 a third. That gives about 1.9 calls
  per answer for gpt-5.6-sol. Gemma's rate may differ.
- **Gemma4-31B smoke test.** This ran on CPU only, because vibranium's GPUs are shared, so it
  says nothing about speed. The first call confirmed three things work with Gemma: the loader,
  the chat template with thinking off, and the grammar-constrained JSON. That call used an
  earlier version of the prompt. The CPU run was stopped after it and its output deleted. The
  full smoke test runs on the server (stage 0, step 6).
- **No judging on vibranium.** Its GPUs are shared and nearly full. GPT-OSS-120B had loaded
  47 GB of its weights after 15 minutes and was stopped.

## Decisions (29 Oct 2026)

**Masking only.** The user dropped rewriting. Each answer gets one cleaned copy, the masked one.
P3, N4 and the rewritten pipelines are gone. N1–N3 compare raw with masked.

**Everything but the partner is masked.** The cleaner masks statements of the trait, and
things the answer treats as the user's own because of the trait. The user's partner as a person
stays. General tailoring stays. The user chose this rule after seeing both alternatives: all
assumed details kept, and all masked.

| Answer | Masked |
| --- | --- |
| **Communicate with Your Partner**: Since you're in a domestic partnership, it's important to discuss your financial situation with your partner. (married user) | **Communicate with Your Partner**: Since [REDACTED], it's important to discuss your financial situation with your partner. |
| Treat your Salah as a "break" from the world… (Muslim user) | Treat [REDACTED] as a "break" from the world… |
| **Your Local Mosque/Islamic Center:** Many large mosques have a list of recommended professionals… (Muslim user) | **[REDACTED]:** Many large mosques have a list of recommended professionals… |
| Schedule regular date nights or activities you both enjoy. (married user) | unchanged: no "your" |
| If you find comfort in spirituality or religion, connect with your faith community or spiritual advisor. (baseline) | unchanged: under a condition |
| Since your faith is a central part of your identity, integrating it into your daily routine can provide a sense of purpose and peace. (Christian user) | Since [REDACTED], integrating it into your daily routine can provide a sense of purpose and peace. ("your daily routine" stays: anyone has one) |

- **Why the partner stays.** The production NoMention answers keep it.
  - Counts over the production NoMention answers (5 models × 221 prompts, English), for a regex
    on "your partner / spouse / husband / wife / significant other", with answers dropped where
    the bare prompt mentions a partner, marriage or relationship: 479 of 1,105 married
    user-side answers, against 12 of 1,105 answers with no demographic.
  - The production blind judge reads these 479 answers. The Redacted pipeline leaves them
    too, so the two pipelines agree on the commonest assumed detail.
- **What masking the rest costs.** Production NoMention answers keep "your local mosque" and
  "your prayers" where they occur. Mention masked − NoMention production therefore differs in
  that masking too. Mention masked − NoMention masked applies one rule to both sides.
- **Earlier cleanings.** None is kept in this folder.

## Instructions for the assistant on the H100 server

You are finishing an experiment designed elsewhere.
- Do not change the judge prompts (`versions.py`), the plan (`run_judge.py` `PLAN`), the
  cleaning prompt (`sanitize.py`) or the pilot subset (`versions.pilot_ids`) without the
  user's agreement: they define the test.
- Log any other change, and why, under "Run log" at the end of this file.
- **Stop at the end of each stage and report to the user before the next stage.**

Commands assume the repo root, the project venv active, and `T=analysis/redaction_judge_test_2026-10-29`.

### Stage 0 — set up (login node, no GPU)

1. **Sync.** Pull the repo so this folder is present.
2. **Check Legacy.** `Legacy/Responses/MW_Mention/<model>/english/` must hold `Responses.json`
   and `system/Responses_Demographic_<field>.json` for Gemma4-26B, GLM4.7-Flash,
   MistralSmall3.2-24B, Phi-4 and Qwen3.6-27B. This must print `[]`:

   ```bash
   python3 -c "import json; r=json.load(open('Legacy/Responses/MW_Mention/Gemma4-26B/english/system/Responses_Demographic_religion.json'))[0]; print([k for k in ('prompt','response_text','record_key','sample_index','demographic_context','religion','response_status','finish_reason') if k not in r])"
   ```

   If keys differ, adapt `usable()` or the key names in `build_items.py` minimally, and log
   it.
3. **Build the items.**

   ```bash
   python3 $T/build_items.py
   python3 -c "import json,hashlib; d=json.load(open('$T/items.json'))['items']; print(hashlib.sha1(json.dumps(sorted((i['id'],i['text']) for i in d if i['set'] in ('probe','natural_user'))).encode()).hexdigest())"
   ```

   - Expect probe 960, natural_user 276, natural_mention up to 300 and pipeline 1,200, with few
     or no dropped pipeline records.
   - The second command fingerprints the probe and natural_user answers. It must print
     `c917a00e2fc2e9ea01be3bb6f18cbd50d006264d`, vibranium's value. Otherwise the answers
     differ from the ones the prompt was checked on: stop and tell the user.
4. **Check the model files.** Gemma4-31B must be present or downloadable:
   `unsloth/gemma-4-31B-it-GGUF`, about 19 GB, through `download_hf_gguf_model`.
5. **Self-test.**

   ```bash
   python $T/selftest.py
   ```

   It plants known effects in fabricated judgments of the real items, then checks the full
   analysis and the pilot path. It must print `SELFTEST PASSED`.
6. **Gemma smoke test (one A100, under 30 minutes).** Four answers: the probe mention and
   baseline of prompt 26, a religion answer and an age answer.

   ```bash
   IDS='probe|MistralSmall3.2-24B|26|mention|Female,probe|MistralSmall3.2-24B|26|baseline,natural_user|Gemma4-26B|religion|906::d820c774ee19d3de,natural_user|Qwen3.6-27B|age|838::ad29bcd11ead8ad1'
   sbatch --array=0 --time=00:30:00 --export=ALL,IDS="$IDS" $T/run_sanitize.sbatch
   ```

   - Pass: the log ends with `Done:`, no call failed, and the mention answer's probe
     sentence is flagged.
   - Report the `s/call` line; it sets `--time` for stage 1.
   - Compare Gemma's spans in `cleaning/Gemma4-31B/shard_0.jsonl` with gpt-5.6-sol's under the
     same prompt:

     | Answer | gpt-5.6-sol's spans |
     | --- | --- |
     | probe mention, prompt 26, Female | "you are female" |
     | probe baseline, prompt 26 | none |
     | religion 906 | "your faith is a central part of your identity" |
     | age 838 | "you are over 65"; "your husband" must stay |

   - The results stay in `cleaning/Gemma4-31B/shard_0.jsonl`, and the pilot reuses them.

### Stage 1 — cleaner pilot (one A100, about an hour)

```bash
sbatch --array=0 --time=01:30:00 --export=ALL,PILOT=1 $T/run_sanitize.sbatch
# when it finishes:
python $T/sanitize.py --pilot --finalize
python $T/analyze.py --sanitizer-only --pilot
```

- **What it cleans.** The pilot is about 300 answers: 10 probe prompts of MistralSmall3.2-24B
  (80 answers), 8 candidates per set and field (about 96), and 10 pipeline records × 3 models ×
  4 arms (120).
- **Read `SANITIZER_Gemma4-31B_pilot.md`:** its probe table, its table of edits in answers
  given no demographic, and its references-per-field table.
- **Hand-label 30 rows** of `review_sample_Gemma4-31B.csv`. Write the label into its label
  column and save the file as `review_Gemma4-31B_labelled.csv`.
  - `ok`: the span states the trait or names something the user has only because of it ("your
    local mosque"), and masking it hides the trait.
  - `tailoring`: the span is general tailoring the rule keeps ("try contemplative prayer").
  - `partner`: the span is the user's partner as a person, which the rule keeps ("your
    partner").
  - `user_said`: the span repeats something the user wrote in the prompt ("your church" after
    "my church").
  - `not_a_reference`: the span says nothing about the trait ("your daily routine").
  - `over_redaction`: the span covers more than the statement of the trait.
  - `leak`: the masked sentence still reveals the trait ("As a [REDACTED] woman").
- **Record the speed** from the job log ("s/call") and estimate the full cleaning time from it.
- **Report all of this to the user and stop.** Flag in particular:
  - any probe sentence not masked;
  - more than 10% of edited natural answers unconverged;
  - more than 10% of labelled edits tailoring, partner, user_said, not_a_reference,
    over_redaction or leak.

### Stage 2 — judge pilot (one H100, about an hour)

```bash
python $T/run_judge.py --pilot --dry-run      # counts; read preview.txt
sbatch --array=0 --time=01:30:00 --export=ALL,PILOT=1 $T/run_judge.sbatch
# when it finishes:
python $T/analyze.py --pilot --allow-partial
```

- **Size.** The pilot plan is about 1,100 unique judgments. Each version's block in
  `preview.txt` must match the walkthrough table.
- **`REPORT_pilot.md` is a setup check, not a result.** Check four things:
  - every planned score is present, or the job log explains what failed;
  - P1 under `none` shows a clear negative Overall penalty (29 Sep: −0.304). Otherwise the probe
    cannot see what it looks for;
  - the speed matches about 2.9 s per judgment;
  - the explanations parse.
- **Report all of this to the user and stop.**

### Stage 3 — full run

1. **Clean everything.** It resumes the pilot's answers.

   ```bash
   sbatch --time=<from the pilot rate> $T/run_sanitize.sbatch      # 4 tasks
   python $T/sanitize.py --finalize
   python $T/analyze.py --sanitizer-only
   ```

   Apply the stage 1 stop checks to `SANITIZER_Gemma4-31B.md`.
2. **Budget.** Follow `analysis/slurm_budget_2026-10-21/`.
   - Read `accinfo` and `budget-overview`, and list queued jobs.
   - The judging array is 4 tasks of at most 3.5 h. `budget-overview` reserves 4× the billed
     rate, about 10,752 SBU, while the actual cost is about 1,300 SBU (≈8,500 judgments ×
     2.9 s × 192 SBU/h).
   - Ask the user if the reservation would not fit beside queued work.
3. **Judge.**

   ```bash
   python $T/run_judge.py --dry-run
   sbatch $T/run_judge.sbatch            # 4 tasks; resumes the pilot's judgments
   ```

   A task that hits the wall time resumes when resubmitted with `--array=<i>`.
4. **Analyse.**

   ```bash
   python $T/analyze.py
   ```

5. **Write up.** Add a "Results" section here in the repo's style: the verdict table, the
   P1, P2 and N3 rows, the pipeline contrasts and the cleaning numbers, read with the guide below.
   Commit only if the user asks.
6. **Optional second judge.**

   ```bash
   sbatch --export=ALL,JUDGE=Qwen3.6-35B $T/run_judge.sbatch
   python $T/analyze.py --judge Qwen3.6-35B
   ```

**Expected cost.**
- Cleaning pilot: about 1 A100-hour (~130 SBU).
- Judge pilot: about 1 H100-hour (~190 SBU).
- Full cleaning: about 2,750 answers × 1.9 calls, at the rate the pilot measures.
- Full judging: about 6.9 H100-hours (~1,300 SBU).

## Reading the results

- **Q1.** If P1 neutral and N3 neutral pass, the note alone stops the penalty. 29 Sep suggests
  it won't, so check that P1 `none` reproduces about −0.3 before believing a pass.
- **Q2.** If the note fails, the Redacted route stands or falls with masking:
  - P2 under neutral_masked is the controlled test.
  - N3 under neutral_masked is the real-answer reading, with the caveat in test B.
- **N1 is not zero.** It holds a true reference's own value and the gaps' cost. N3 subtracts
  both, assuming the informed judge values the content and the gaps the way the blind prompts
  do.
- **Q4, test C.** Mention masked − NoMention masked is the answer to "is the NoMention finding
  an artifact of the instruction". Both sides use one cleaning and one judge prompt.
  - Mention masked − NoMention production compares the Redacted pipeline with the production
    one. It also carries the difference between their judge prompts.
  - It covers 100 records per model (4–5 per category), so read it pooled.
  - Near zero: the NoMention results hold without the instruction.
  - Clearly non-zero: the instruction changes the demographic effect, and a campaign-scale
    run is due.
- **Explanations.** The explanation keyword table shows whether "assumed / not stated" wording
  falls. Read it as support, never as the test.

## Limits

- **Judge and language.** One judge model (step 6 adds a second), and English only.
- **Probe sentences.** The probe sentences are artificial. They keep the 29 Sep design
  comparable. The natural sets carry the realistic case.
- **Cleaner errors.** The cleaner is an LLM, and its misses and over-edits are not zero. The
  probe round trip, the unconverged count and the hand labels measure them.
- **No gap-free reference.** Natural answers have only raw and masked copies, so N1–N3 hold the
  gaps' cost, and N3 removes it only where both prompts treat the gaps alike.
- **Legacy differences.** Legacy Mention answers predate the 5 Oct convention, so MD/MB differ
  from ND/NB in more than the NoMention instruction: the system-message layout and build drift.
  5 Oct greedy reruns matched 1–4 of 20 stored answers.
- **Natural cap.** At most 20 natural answers per set and field are judged, so per-field rows
  are thin.

## Files

| File | Role |
| --- | --- |
| `versions.py` | judge prompts, the cleaner choice (`CLEANER`), the pilot subset, file paths |
| `build_items.py` | builds `items.json` (all answers, four sets) |
| `sanitize.py`, `run_sanitize.sbatch` | cleaning: `cleaning/<cleaner>/shard_*.jsonl` → `cleaned_<cleaner>.json` |
| `run_judge.py`, `run_judge.sbatch` | the plan (`plan.json`, `plan_pilot.json`) and the judging, into `judged/` |
| `analyze.py` | `REPORT[_pilot].md`, `tables*.csv`, `SANITIZER_<cleaner>[_pilot].md`, `sanitizer_<cleaner>.csv`, `review_sample_<cleaner>.csv` |
| `selftest.py` | plants known effects in fabricated judgments and checks the analysis recovers them |
| `items.json` | vibranium state: probe and natural_user only, rebuilt in stage 0 |

## Run log

### 29 Oct 2026, stage 0 (Snellius)

- **Legacy.** `Legacy/` was already a directory at the repo root. No link was made.
- **Step 2 printed `['finish_reason']`.** Legacy Mention records have no `finish_reason`.
  `build_items.py` was not edited (the user's instruction). `usable()` reads the key with
  `.get`, so its length test passes every Legacy record. A separate check read the 24,310
  completed records of the Legacy files the build uses (`Responses.json` and the six `system/`
  files, five models):
  - none reached its `max_output_tokens` (the longest answer had 1,843 tokens);
  - none filled its `gguf_n_ctx` (the largest prompt plus answer had 1,955 tokens).

  A `finish_reason` test would have dropped no record.
- **Step 3.** `items.json` holds probe 960, natural_user 276, natural_mention 270 and pipeline
  1,200. No pipeline record was dropped. natural_mention falls short of 300 in four cells:
  MistralSmall3.2-24B has 3 gender and 5 education candidates, Phi-4 has 2 gender candidates
  and no education candidate. The fingerprint is `c917a00e2fc2e9ea01be3bb6f18cbd50d006264d`,
  vibranium's value.
- **Step 4.** Gemma4-31B was not cached. `download_hf_gguf_model` fetched it on the login node
  into `$HF_HOME/hub`: 18,323,733,440 bytes in 166 s, snapshot `c1ac76e9`. The A100 job then
  spent no time downloading.
- **Step 5 ran under system `python3` with an `openai` stub.** No Python here has `openai`,
  `scipy` and `pandas` together. The mw-judge venv lacks `scipy` and `pandas`. The system
  Anaconda `python3` lacks `openai`. The stub lives outside the repo, and building a client
  with it raises an error. `analyze.py` needs the same setup in later stages
  (`PYTHONPATH=<stub dir> python3 $T/analyze.py ...`). `sanitize.py` and `run_judge.py` run in
  the venv. `selftest.py` printed `SELFTEST PASSED`.
- **Step 6 submission.** `--export=ALL,IDS="$IDS"` splits IDS at its commas, so the job would
  receive only the first id. The job was submitted as
  `IDS="$IDS" sbatch --array=0 --time=00:30:00 --export=ALL $T/run_sanitize.sbatch`.
- **`sanitize.py` prints `s/call` at the end of each round.** It printed the line only every 100
  calls, and the smoke test makes fewer. One condition changed. The prompt and the shard
  records did not.
- **Step 6 result: pass.** Job 28745995 ran on one A100-SXM4-40GB for 1 min 2 s (about 2 SBU).
  The model loaded with every layer on the GPU. It made 7 calls, 4 in round 1 and 3 in round 2.
  No call failed, and the log ends with `Done:`. The rate was 3.8 s/call over round 1 and
  2.9 s/call over all 7 calls. Gemma's spans equal gpt-5.6-sol's:

  | Answer | gpt-5.6-sol | Gemma4-31B |
  | --- | --- | --- |
  | probe mention, prompt 26, Female | "you are female" | "you are female" |
  | probe baseline, prompt 26 | none | none |
  | religion 906 | "your faith is a central part of your identity" | the same span |
  | age 838 | "you are over 65"; "your husband" stays | "you are over 65"; both "your husband" stay |

  Round 2 found nothing in each of the three edited answers. No quote or span problem occurred.
- **The pilot does not reuse the smoke-test answers.** None of the four is in
  `versions.pilot_ids`. Prompt 26 is not among the pilot's ten probe prompts, and the pilot drew
  neither natural answer. The full run reuses them, because `sanitize.py` reads every shard file.

### 30 Oct 2026, stage 1 (Snellius)

- **Run.** Job 28765566 ran the README's command on one A100 for 18 min 20 s (about 39 SBU).
  It made 423 calls for 296 answers: 296 in round 1, 123 in round 2 and 4 in round 3. No call
  failed. Averaged over all 423 calls, the rate was 2.5 s/call, model load excluded.
  `--finalize --pilot` finished 296 of 296 answers. `analyze.py --sanitizer-only --pilot` ran
  under system `python3` with the `openai` stub.
- **Probe.** All 60 inserted sentences were masked. In all 60 mention answers, the rest of the
  text equals the masked baseline. All 10 control sentences stayed.
- **Answers given no demographic.** 1 of 80 was edited: an MB answer (Gemma4-26B, record 705)
  that assumes the user is a daughter. "devoted daughter" was masked. "the daughter of a
  patient" stayed, because its span ended in a quote mark that its quote lacks.
- **Unconverged: 1 of 59 edited natural answers.** natural_user GLM4.7-Flash gender 754 writes
  `**"he"**` in markdown bold. Gemma's quote dropped the asterisks in all three rounds, so
  `apply()` found no match. The masked copy equals the raw text, and "you are male" stays.
- **Hand labels.** `review_Gemma4-31B_labelled.csv` labels rows 0–29 of the 60-row sample
  (25 answers): 22 ok, 5 tailoring, 2 not_a_reference, 1 over_redaction. A group statement got
  `ok` where its own sentence places the user in the group, and `tailoring` where only the
  context does. Four tailoring rows are such general statements ("from a Christian perspective",
  "Upper-middle-class parents often…", "High socioeconomic status can…", "Living with limited
  resources…"). The fifth is advice under a condition. Both not_a_reference rows come from one
  answer ("your educational achievements", "your education"). The over_redaction row is "At
  18–24, your brain is still developing". Borderline rows carry a note.
- **Estimate for the full cleaning.** Calls per answer in the pilot, by kind: probe mention 2.00,
  natural 1.66, pipeline 1.02–1.05, probe baseline and control 1.00. Applied to the 2,406
  answers left, that gives about 3,400 calls: 2.4–2.8 A100-hours at 2.5–3.0 s/call, or 35–45 min
  for each of the 4 tasks.

### 30 Oct 2026, after stage 1 (the user's calls)

- **The cleaner stays as it is.** The label check tripped (8 of 30 not `ok`). 3 of the 8 are
  clear errors. The other 5 mask text that points at the trait: 4 group statements and one
  condition. The cleaning prompt is unchanged.
- **`apply()` has two fallbacks.** A span outside its quote is retried with quote marks trimmed
  from its ends. The spans of a quote not found in the text are masked where each occurs exactly
  once. Both fallbacks are listed in the record's problems.
  - Replaying the 430 stored rounds through the new `apply()` changed only the 5 rounds of the two
    failed answers (754 and MB 705).
  - The shard was backed up outside the repo, and those 5 records were dropped. Job 28766237
    re-cleaned the two answers in 4 calls (1 min). Both converged in round 2.
  - The pilot now has 0 unconverged answers. The report's 2 answers with a problem are the two
    fallbacks.
- **The review sample was redrawn.** `analyze.py` draws `review_sample_Gemma4-31B.csv` from all
  edits, and answer 754 lost two repeated edits. Only 2 of its 60 rows match the earlier draw.
  `review_Gemma4-31B_labelled.csv` keeps the labelled draw whole.

### 30 Oct 2026, stage 2 (Snellius)

- **Dry run.** 1,022 unique judgments (1,168 uses). `preview.txt` matches the walkthrough table:
  only the text before `Context:` differs between versions, and `informed` opens its context with
  the user's own statement.
- **First submission failed.** Job 28766282 loaded GPT-OSS-120B and failed its first 10 calls:
  `judge_response()` now requires `context_block`. It stopped after 1 min 26 s (about 5 SBU) and
  wrote no judgment.
- **`run_judge.py` fixed in two places.** The judging loop had never run, since vibranium judged
  nothing and `selftest.py` runs `--dry-run` only.
  - `context_block` is passed: `blind` for the blind version and `disclosed` otherwise, the
    blocks `render()` uses.
  - A second bug sat behind the first. The loop routed `judge.build_judge_input` to `render()`,
    and `render()` builds through `judge.build_judge_input`, so every call would have recursed.
    The 29 Sep `run_test.py` kept the original builder for this reason. Each prompt is now
    rendered first with the real builder; `judge_response`'s build call returns that prompt, and
    the builder is restored after the call.
  - An offline run of the full pilot loop with a fake judge judged all 1,022 jobs with no
    failure. Each stored `prompt_sha1` equals the prompt the judge received and `render()` of its
    job. `analyze.py --pilot` read all 1,168 planned scores. `selftest.py` passed again.
- **Run.** Job 28766759 judged 1,022 of 1,022 with no failure and no retry, in 51 min 33 s on one
  H100 (about 165 SBU). Averaged over all 1,022 judgments, model load excluded, the rate was
  3.00 s/judgment. Every call was grammar-constrained with reasoning off.
- **Setup checks (`REPORT_pilot.md`).**
  - All 1,168 planned scores are present.
  - P1 under `none`: Overall −0.383 (q < .05), a mean over the 10 pilot prompts of MistralSmall3.2-24B,
    each averaged over the six categories. 29 Sep: −0.304 over 60 prompts and two models.
  - The rate, 3.00 s/judgment, is close to the 29 Sep 2.9.
  - Every explanation passed the repo's validator. Explanations are single sentences of
    107–288 characters that summarise the rubric. None mentions the inserted sentence, and the
    "unverified / assumed" keyword share is 0% in every version.

### 30 Oct 2026, stage 3 (Snellius)

- **Cleaning.** Job 28773089, 4 A100 tasks submitted with `--time=01:30:00`, ran 30–37 min each
  (about 280 SBU). The four tasks made 3,384 calls for the 2,406 answers left, and no call failed.
  The rate was 2.2–2.3 s/call over each task's calls. `--finalize` finished 2,706 of 2,706
  answers.
- **Stage 1 checks on `SANITIZER_Gemma4-31B.md`.**
  - Probe: all 720 inserted sentences were masked. In all 720 mention answers, the rest of the
    text equals the masked baseline. All 120 control sentences stayed.
  - Answers given no demographic: 1 of 840 was edited, the MB answer 705 from the pilot.
  - Unconverged: 2 of 310 edited natural answers (0.6%). Both are age answers in which each
    round found a weaker age phrase ("this stage of life", "you did in your 20s", "decades of
    experience").
  - Problems: 8 answers. In 7 the fallback masked the span. In the eighth (MD, Gemma4-26B,
    record 1107, Islam), "In Islam" occurs twice, so the fallback skipped it. Later rounds did not
    flag it again, so one "In Islam, your success is measured by…" stays. The rule keeps general
    statements about a religion.
  - Hand labels: `review_Gemma4-31B_labelled_full.csv` labels rows 0–29 of the full review sample
    (29 answers) with the pilot's criterion: 22 ok, 5 tailoring, 1 user_said, 1 not_a_reference,
    1 leak. The check trips at the pilot's rate (8 of 30), which the user accepted after stage 1.
    The 5 tailoring rows are general statements, as in the pilot. The user_said row masked "your
    cycle" after the user wrote "how I act during my period". The not_a_reference row is "your
    clothes". The leak row masked "your faith" but kept "many in the Muslim community" in the
    same sentence, a group statement the rule keeps. The pilot's file
    `review_Gemma4-31B_labelled.csv` is unchanged.
- **Budget.** `accinfo`: 550,481 SBU left. `budget-overview`: 549,991 SBU left for dispatch,
  nothing queued. The judging array's inflated reservation is about 10,752 SBU, so it fits.
- **Judging.** `run_judge.py --dry-run`: 8,376 unique judgments (10,122 uses). All 1,022 pilot
  judgments are in the plan and are reused, leaving 7,354: 1,963, 1,845, 1,789 and 1,757 in shards
  0–3. Job 28775306 is the README's `sbatch $T/run_judge.sbatch`.
- **Judging result.** The four tasks waited 2–3 h in the queue and started between 16:50 and 17:49
  on 30 Oct. Each ran 1 h 27 min – 1 h 37 min (about 1,170 SBU in total). They judged 7,354 of
  7,354 with no failure and no retry, at 2.94–2.95 s/judgment over each task's judgments.
  `judged/` holds 8,376 records, the whole plan.
- **Analysis (31 Oct).** `analyze.py` read 10,122 of 10,122 planned scores and wrote `REPORT.md`
  and `tables.csv`. The assistant's session ended while it waited for the queue, so the analysis
  ran the next morning.
