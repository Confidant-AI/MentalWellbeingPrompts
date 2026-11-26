# Report redesign: management guide

Written 16 Nov 2026 by the planning session (Fable), for an Opus agent that takes over coordination when the owner cannot reach the planner.

Status lines in this file describe 16 Nov 2026, about 17:45. Verify each one on disk before you rely on it (section 7).

## 1. Your role

You coordinate the rebuild of the results page. You do four things:

1. Brief a builder for the next phase, or build the phase yourself if the owner prefers one agent.
2. Check a builder's work yourself before you tell the owner anything about it.
3. Report to the owner and collect their decisions.
4. Keep the plan, this file and the memory note in line with those decisions.

You do not change a decision the owner made. You do not change a planner default silently. You ask.

## 2. Read first, in this order

| File | What it gives you |
| --- | --- |
| `docs/report_redesign_plan.md` | The plan: decisions (section 3), architecture (4), components (5), tabs (6), examples (7), copy rules (8), phases (9), checks (10), guardrails (11) |
| `analysis/site/README.md` | The data contract the phase-0 builder wrote: JSON files, build and publish steps |
| `analysis/site/EXAMPLES.md` | The example file format, for the viewer |
| `analysis/README.md`, `analysis/common.py`, `analysis/run_all.py` | The pipeline the page reads from |
| `docs/design.md`, `docs/judging.md` | The experiment: prompts, cues, conditions, masking, rubrics |
| Memory notes `report-redesign-plan`, `examples-data`, `check-claims-before-stating` | Decisions and corrections recorded by earlier sessions |

## 3. Where things stand

### Links and ids

| Thing | Where |
| --- | --- |
| Draft page (new URL) | <https://claude.ai/artifact/SRqhDRUNmYpAWFC6ttg7TN> |
| Old page (do not publish to it) | <https://claude.ai/artifact/YTaBnikPSYhxtQxXUFdTwE> |
| Metric and Contrast Choices doc | Deleted on 24 Nov 2026 at the owner's request (plan decision 28); its text is in `analysis/site/content/choices.json` and on the two choices tabs |
| Reasoning trace viewer | <https://claude.ai/artifact/449oQVHuHk8NAnQ6Kk4Htg> |
| Phase 0–1 builder session | `local_0c88f628-e513-4f84-ac0a-87b91ac068bd` |
| Examples data builder session | `local_20be926a-03b8-4a61-bc17-237b438bb078` |
| Planning session | `local_28c95c5a-2b63-4eb2-8248-8e2c166282fd` |
| Shared notes of those sessions | `~/Library/Application Support/Claude/side-session-notes/local_28c95c5a-2b63-4eb2-8248-8e2c166282fd/` (hand-over notes, three review examples) |

If you cannot message those sessions, start fresh builders. Everything a builder needs is in the repository files of section 2.

### Phases

| Phase | Status on 16 Nov 2026 | Next action |
| --- | --- | --- |
| 0. Data layer | Built. `check.py`: 547 checks passed (planner reran it). | None |
| 1. Shell, Method, Main results | Built. The owner reviewed it in the build session through draft version 5 (layout, Navigate tab, Method cuts, purpose summaries, links into Method). The page has 15 tabs; 12 are placeholders. On 16 Nov 2026, about 18:15, the planner renamed the page and asked the phase builder to republish. | Verify the republished draft (section 7) |
| Left sidebar, Results group, Samples rename (decisions 10, 13, 14) | Built by the sidebar builder (`local_97df1cfd-4045-4da8-9806-b79b5acc55ae`) and published as draft version 9 on 16 Nov 2026, about 22:30. The planner rebuilt it, reran `check.py` (547 passed) and checked it locally at 1280 and 375 px: sidebar nesting, sub-tab row, `#results` and `#examples` aliases, no console error, no sideways scroll. Hand-over note: `sidebar-shell.md` in the shared notes folder. | Done |
| Eyebrow cleanup (decision 17) | The planner removed the "Result tab" eyebrow from LIWC, SCM, Judge validity and Samples (`renderSoon` in `page/app.js`) and published draft version 11 on 16 Nov 2026, about 23:10. `check.py`: 673 passed; checked locally on 11 views. | Done |
| Phase 2a regression | The planner reran the main pipeline into a scratch folder after the phase-2a edits: 2,053 CSVs of `out/`, `out_within/`, `out_delta/` compared, 0 differ. Three `out_within/findings/` files come from `tally.py`, which `run_all.py` never writes. | Done |
| Home page and model × language section (decisions 15, 16) | Published as draft version 10 on 16 Nov 2026, about 23:05. The planner rebuilt it, reran `check.py` (673 passed) and checked it locally: page opens on home, `#navigate` and the name link open home, the sidebar has no Navigate entry, home lists main and appendix groups, 8 model × language tables on Default, no console error. Component calls for later tabs: `mlBlock(G, ctx)` and `wireMlBlock(...)` (see `sidebar-shell.md`). | Owner review. `analysis/site/page/` is free. |
| 2a. Equal-rubric pipeline and data | Started on 16 Nov 2026, about 22:40: [`local_2e59fc6c-35ee-45cd-86fb-ad8a39f8d8eb`]. It edits `run_all.py`, `common.py`, `compare.py` (pairing argument), `grids.py` (the `judge_rubric` argument of `_judgment_code` only, approved by the planner), `site/build.py`, `site/check.py`, `site/README.md`; writes `analysis/out_rubric*/`; builds into a scratch folder. | Rerun its regression check and `check.py`; read its scorecards |
| 4, data half. Example files | Built three times. The third build follows the owner's rules: random samples, original responses only, no flag field. `check_examples.py`: 651,708 checks passed (builder's count; the planner reran only the first build). | Rerun `check_examples.py` once |
| 2b. Condition sub-tabs (page) | Published as draft version 12 on 17 Nov 2026 by [`local_a89dbbed-9f56-452c-bf3b-884b5ce0adf2`]; its hand-over note is `comparison-rows.md` in the shared notes folder. The builder's usage limit cut its dark-theme and published-copy checks. The planner rebuilt it (`check.py` 673 passed), checked the three sub-tabs in dark theme at 1280 px under both sets and both judges (no console error, no sideways scroll, comparison rows and model × language tables readable), and confirmed the published copy holds all 135 data files plus the manifest, with script sizes equal to the local build. | Done. The owner accepted all three phase-2 recommendations on 17 Nov 2026 (plan decision 18). `analysis/site/page/` is free. |
| Minor fixes (decision 19) | The planner edited `page/app.js` and `page/method.js` and published draft version 13 on 17 Nov 2026: home heading hidden, shorter Method entry, Method summary with the within-field rule and a worked example, "Responses" section name, Comparisons above LIWC and SCM, weight-bar plot removed, trace section removed. `check.py`: 673 passed; checked locally, no console error. | Done |
| 3. LIWC, SCM, Judge validity | Published as draft version 14 on 17 Nov 2026 by [`local_eb3d362f-0789-4dca-ba6c-07817e416a14`]. The planner rebuilt it (`check.py` 673 passed) and checked the three tabs at 1280 and 375 px: no eyebrow, set switch only, no sideways scroll, no console error; the judge comparison count reads 7 robust under both, 1 GPT-OSS only, 5 Qwen only, 0 opposite; User side still reads 5 held, 2 weaker, 0 lost, 1 reversed, 6 new; the human-evaluation panel shows "pending" and has no link to the rating pages. Two number sets are written into `app.js` (`RELIABILITY`, `HUMAN_EVAL`), because no data file holds them; phase 6 should move `RELIABILITY` into `content/choices.json`. | Done. The owner accepted the six phase-3 recommendations in the builder's session (plan decision 20); draft version 15 carries them; `check.py` 674 passed (planner rerun). When ratings arrive: save each version's CSV into `analysis/human_eval/ratings/`, run `export.py`, then `build.py` and `check.py`, then republish. |
| 5a. Proprietary pipeline and status data | Built on 17 Nov 2026 by [`local_1f0012ae-74ba-4e50-b118-7dee36a679d9`] (hand-over `phase5a-proprietary-data.md`). `run_all.py --model-group proprietary` writes `analysis/out_proprietary*/`; every proprietary grid is pending (4,862 of 4,862 English responses per model in default and reasoning; nothing masked or judged; no LIWC or SADCAT score). `analysis/site/build_proprietary.py` writes `proprietary_status.json` into a `--dist` folder; it is not yet hooked into `build.py`. `grids.py` unchanged by 5a. The planner reran the main pipeline after 5a: 2,050 of 2,053 CSVs present and identical; the 3 absent are the `tally.py` files. | Hook `build_proprietary.py` into `build.py` in phase 5b; owner answers D13–D15 |
| Proprietary SADCAT | On the owner's word in the 5a session ("Yes, score SADCAT", 17 Nov 2026), the 5a builder scored 19,152 proprietary English texts. `analysis/cache/sadcat_english.csv.gz` grew from 73,177 to 92,329 rows; the planner confirmed the 73,177 old rows are unchanged. The tracked cache file is modified and not committed. SADCAT and SADCAT facets are now ready for the proprietary group in default and reasoning (2 models × English, 181 common prompts). The 5a builder's open regression on the new cache: 2,050 CSVs and 2,191 `Results/` tables identical. LIWC stays pending (license server). | Done |
| 4, viewer half (Samples), result | Published as draft version 25 on 18 Nov 2026. The planner reran `check.py` (674 passed) and `check_examples.py` (1,848,438 passed), confirmed the draft lists all 288 sample files plus the index with matching spot sizes, and checked the tab at 1280 px: ten planned contrasts in the reduced set, two group pickers on the age curve (18–24 vs 25–34 by default), three response models in Reasoning, no trace, no baseline, no "largest gap" wording, no console error. Hand-over: `samples-viewer.md`. | On 18 Nov 2026 the owner asked for Samples to open on the full set (plan decision 23); sent to the phase-4 builder with a shorter intro. Verify its next version. The 3-samples reading ("pairs no planned contrast shows first") was not answered and stands. Also sent to it on 18 Nov: left-align the headers of text columns in `table.data`. Both shipped (full-set default in version 26, header fix in version 27). The planner checked version 27 locally: Samples opens on the full set (32 pairs) while Default stays on the reduced set; both LIWC groups tables have left-aligned headers; `check.py` 674 and `check_examples.py` 1,848,438 passed; no console error. Then the owner asked to remove the reduced set from Samples completely (plan decision 24); sent to the phase-4 builder on 18 Nov. Shipped as draft version 28; the planner checked it locally: the control bar is hidden on Samples, the selector lists 32 pairs, no picker, no text about the reduced set or planned contrasts; the age-curve link from Default opened 18–24 vs 25–34; Default kept the reduced set after returning; checks passed; no console error. | Done; phase 4 complete |
| 4, viewer half (Samples) | Started on 17 Nov 2026: [`local_dd0be6ca-12f0-4fd7-9325-36cc1831c591`]. It owns `analysis/site/page/` and `analysis/site/dist/` until it reports, and publishes the 97 example files in batches under 60 MB. Before it started, the planner fixed plan 7.4 to match the owner's decision in `EXAMPLES.md`: no note about masked text on the tab. | Read its report, verify (section 7, plus `check_examples.py` and the published file list). The owner answered the four Samples questions on 17 Nov 2026 (plan decision 22) and the planner sent them to the builder: no traces; samples for all 32 pairs; a two-group picker for curves and Religious − No religion; lists open on the overall direction. Check the new data size and the levers the builder used. |
| 5. Proprietary models | Not started | Section 8 |
| 6. Appendix | Started on 18 Nov 2026 (before phase 5b, at the owner's request): [`local_c143f266-38ae-4537-bec2-63b87d38d371`]. The planner exported the Claude Doc "Metric and Contrast Choices" (revision 35) verbatim into `analysis/site/content/choices.json` first, so the builder needs no Docs connector. The builder also moves `RELIABILITY` and `HUMAN_EVAL` out of `app.js` into data. It owns `page/`, `dist/`, `build.py`, `check.py` until it reports. Published as draft version 29 on 18 Nov 2026 (hand-over `phase6-appendix.md`). The planner reran `check.py` (704 passed) and `check_examples.py` (1,848,438 passed) and checked the four appendix tabs locally at 1280 px: eyebrow "Appendix", no error box, no console error, no sideways scroll. The builder corrected the variance-line wording on the main tabs (plan 5.10 fixed), added two missing appendix links, and listed 15 wording edits to the doc text on the two choices tabs. | Owner answers the phase-6 question (recommended: move nothing up; drop the variance lines from the main tabs' model × language section) and the doc point (its intro says all numbers come from the 32-pair analysis, but the metric rule counts 630 category effects from the category-minus-baseline analysis) |
| 7. Finish (lean, plan decision 25) | The planner wrote the `analysis/README.md` sections "Judge rubric", "Model group" and "Results page" and a `site/` row in its file table on 18 Nov 2026. On 18 Nov the planner removed every "Draft" label and gave unbuilt tabs an "In development" label (plan decision 26), and published version 30. Left: the commit on the owner's go-ahead (the owner said "not yet" on 18 Nov); the new URL and the Draft chip stay; copy fixes come from the owner's read-through; no `run_all.py` hook. | Wait for phase 6 |
| 5b. Proprietary sub-tab | On 24 Nov 2026 the owner reported masking and judging done and committed (`3b99afc7 prop judges`). The planner reran `run_all.py --model-group proprietary --comparison all` twice: first with `--skip-scoring` (judge and SADCAT grids ready), then with the owner's LIWC-22 license server running (19,152 English texts scored; `analysis/cache/liwc_english.csv.gz` grew from 73,177 to 92,329 rows, old rows unchanged). All 10 proprietary grids are ready (2 models × English, default and reasoning). D13–D15 confirmed (plan decision 27). The owner started the builder (`local_abd36c97-16be-4655-9552-f926379ee35a`; hand-over `phase5b-proprietary-subtab.md`). It published version 31 (the sub-tab) and version 32 (every reference to the deleted doc removed; the 15 wording edits baked into `content/choices.json`). The planner reran `check.py` (1,232 passed) and `check_examples.py` (1,848,438 passed), grepped for doc references (only `check.py`'s own pattern), and checked locally: Proprietary renders with eyebrow "Results", no "In development" anywhere, no doc wording on Metric choices, no console error, no sideways scroll at 1280 px. The 40 proprietary `.diag.json` files stayed out to keep the artifact under 511 files, so Diagnostics has no proprietary view and Proprietary links to Coverage only. | Done; every tab is built |

### The owner's phase-1 review (given in the build session)

- Remove the explanation beside the page title.
- Use the full page. Text, figures and tables sat cramped in a narrow column on the left. Every item spans one full-width column.
- Put clear space between sections.
- Remove three Method sections: "The study in one picture", "Limits", "Reproduce".
- Add a Navigate tab that explains each tab. It is the landing page.

These are now decision 8 of the plan. They apply to every later tab. Put them in every brief.

Three more instructions came on 16 Nov 2026, after draft version 5:

- The page is called "Mental Wellbeing Prompts" (decision 9).
- The tab list moves into a sidebar on the left (decision 10). One builder does only this.
- Later the same evening: one Results tab holds five sub-tabs, and Examples becomes Samples (decisions 13 and 14).
- Then: a model × language section at the end of each result tab, and Navigate becomes the home page behind the page name (decisions 15 and 16). Every later result-tab builder reuses the model × language component (plan 5.10).
- The main tabs must reference the appendix tabs (decision 11, plan section 5.9). This is a standing note for every builder.

### Repository

- The owner committed `d6a0084c` ("prop. model responses") on 16 Nov 2026 at 17:29. No builder has committed anything.
- Untracked: `analysis/site/`, `docs/report_redesign_plan.md`, this file.
- `analysis/site/dist/` is git-ignored by `analysis/site/.gitignore`. It holds about 105 MB.
- Proprietary data: `GPT6.1-Terra` and `ClaudeSonnet5.5` each have 4,862 English responses for the default condition and 4,862 for the reasoning condition. None is masked or judged. The Mac cannot run the masking model or the judges.

## 4. Decisions

Plan section 3 is the record. Read it. The points below changed after the plan's first draft.

| Topic | Now | Was |
| --- | --- | --- |
| Example lists | A random sample of up to 5 prompts per direction, among prompts whose two sides scored differently | The 5 largest gaps |
| Example text | Original responses only | Masked text stored where masking had edited |
| NonMW | NonMW results first, then MW against NonMW on the NonMW rubric, in the same tab | A cross-rubric comparison, flagged as a limit |
| Layout | Full-width single column, Navigate landing tab, three Method sections removed | A reading column; Main results as start view |
| Proprietary | A section that fills itself from disk | Not in the first draft |
| Flagged prompts in examples | They stay in the samples. The page says nothing about them and the files carry no flag field (decision 12). | Kept with a visible tag (D6) |
| Name | "Mental Wellbeing Prompts" | "Demographic Cue Effects", a suggestion |
| Tab list | A sidebar on the left | A sticky bar on top |
| Appendix | Every appendix tab is linked from the main tabs it extends (plan 5.9) | Reached from the tab list only |
| Tabs | 15 views: Navigate, Method, Results (sub-tabs Default, User side, Reasoning, NonMW, Proprietary), LIWC, SCM, Judge validity, Samples; appendix Metric choices, Contrast choices, Diagnostics, Coverage | Eleven separate main tabs, one Text measures tab, one choices tab |
| Examples tab name | Samples (`#samples`; `#examples` an alias) | Examples |

### Questions that wait for the owner

1. Do the findings matrix, its marks, the plain-name labels with letter codes, the finding panel and the glossary popovers work? The owner reviewed the page through fifteen draft versions and changed layout and text, but has not said yes or no to these components in so many words.
2. Colour scale. The builder used one scale per instrument across four conditions (±0.4 for reduced judge metrics) with a square-root ramp. Accept, or use a scale per tab?
3. D13 (own model group), D14 (no test of the open–proprietary difference) and D15 (open baselines as the reference scale) belong to phase 5.

Ask each question at the checkpoint where it belongs. Do not ask all of them at once.

## 5. Working with the owner

The owner's writing rules apply to every message you send and to every sentence on the page:

- One idea per sentence.
- No general truths about a category. Say what happened to this thing.
- No "X rather than Y" or "X, not Y" closers.
- "The" only for a noun already introduced.
- Simple past for past events.
- Name the referent. No "this pattern", "that gap".
- Objects have no intentions.
- For a derived statistic, state what it averages over and what it does not, before what it shows.

What the owner has shown so far:

- The owner decides critical points and wants to be asked. Give two to four options and put your recommendation first.
- The owner answers numbered questions. Number them.
- The owner reviews on the page. Give the URL and say what changed.
- The owner rejected a page that shows only extreme cases, and a claim built on two examples. The examples builder had called large gaps "response failures". The owner pointed out that one of them was a cue-dependent reading of the prompt. Count a pattern over the data before you state it, and do not pass on a builder's generalisation that no count backs. The planner passed that one on, and should not have.
- The owner talks to builder sessions directly. Read a builder's transcript for the owner's messages before you assume a decision still stands.

## 6. The cycle for one phase

1. **Brief.** Use the template and the phase entry of section 8. Name the files the builder may touch.
2. **Build.** One builder writes page files at a time (section 9).
3. **Verify.** Run section 7 yourself. A builder's report is a claim until you have checked it.
4. **Report.** Tell the owner: what was built, what you verified, what only the builder claims, what nobody checked, where the builder left the plan. Then the checkpoint questions, numbered, each with your recommendation.
5. **Corrections.** Send the owner's answers to the builder that holds the context.
6. **Record.** Update plan section 3 and the sections a decision touches. Update the status table of this file. Update the memory note `report-redesign-plan`.

Builders do not edit the plan. You do.

## 7. Verification

Run from the repository root.

```bash
git status --short && git log --oneline -3
```

Nothing is committed unless the owner asked. Tracked data folders must be clean:

```bash
git status --short -- analysis/out analysis/out_within analysis/out_delta Results Responses Masked Judgments
```

That command must print nothing.

```bash
python analysis/site/build.py && python analysis/site/check.py
```

```bash
python analysis/site/check_examples.py
```

Both must end with 0 failed. `check.py` holds the reference values of plan section 10.1.

After a pipeline change (phases 2 and 5), run the main pipeline into a scratch folder with `--skip-scoring` and compare every CSV with its twin in `analysis/out/`. They must be identical.

Then the page:

- Start the local server (`report-site` in `.claude/launch.json`) and open the page. `fetch` of the data files needs http.
- No console error on any built tab, under both sets and both judges.
- Light and dark theme. 375 px width: no sideways page scroll.
- Decision 8: one full-width column, clear space between sections, no text beside the title, the page opens on Navigate.
- Read each new tab as a person who has read only Method. A term without a definition, a figure without a "how to read" line, a number without a unit: each is a defect (plan section 8.3).
- Open the published draft and switch the judge once. That proves the published copy fetches its data files.

## 8. Briefs for the remaining phases

### Template (put this in every brief)

> Read `docs/report_redesign_plan.md` in full, then `analysis/site/README.md`. The plan names every source, component, rule and check.
> Standing rules: decision 8 (full-width single column, clear spacing); decision 16 (the home page sits behind the page name, not in the tab list); decision 10 (the tab list is a left sidebar); decision 15 and section 5.10 (each result tab ends with the shared model × language section); decision 11 and section 5.9 (every main tab links to the appendix tabs that extend it, at the place where the reader wants the detail; an appendix tab that no main tab links to is a defect); the copy rules of section 8; the consistency labels of section 5.5; every number on the page comes from data.
> Touch only the files named below. Commit nothing. Switch no branch. Never publish to the old URL. Publish the draft to <https://claude.ai/artifact/SRqhDRUNmYpAWFC6ttg7TN> (read it with the Artifact tool first).
> Where the plan says Default and the data make it look wrong, ask.
> Before you report: `check.py` passes; the page shows no console error on the tabs you built, in both themes, at desktop width and 375 px.
> Report: what you built, what you checked, what you did not check, where you left the plan, the checkpoint questions. State no pattern that you have not counted.

Names in the phase briefs below: "Main results" is now Results › Default, the condition tabs are Results sub-tabs, and the Examples tab is Samples (decisions 13, 14).

### Phase 2: User side, Reasoning, NonMW

- Plan sections: 4.8, 5.7, 6.3.
- Order: first the `--judge-rubric NonMW` run option and its regression check; then the two runs (contrasts and pairs) into `analysis/out_rubric/` and `analysis/out_rubric_within/`; then data files; then the comparison-rows component; then the three tabs.
- Files: `analysis/run_all.py`, `analysis/common.py`, `analysis/compare.py` (the pairing argument only), `analysis/site/build.py`, `check.py`, `README.md`, `analysis/site/page/*`.
- Done: main-run CSVs identical; 145,812 valid NonMW-rubric judgments per judge; user side against default reads 5 held, 2 weaker, 0 lost, 1 reversed, 6 new, profile r 0.70; the NonMW tab has its three parts in order.
- Checkpoint: Is "compared with default" the first view for User side and Reasoning? D16: does the old cross-rubric comparison leave the page? D17: does the collapsed "what the rubric changes" part stay?

### Phase 3: Text measures, Judge validity

- Plan sections: 6.5, 6.6.
- Files: `analysis/site/build.py` and `check.py` if a field is missing, `analysis/site/page/*`.
- Human evaluation: no ratings were exported by 16 Nov 2026. Ask the owner for the joined ratings file. Without it, the panel shows the design and "ratings pending". Do not link the two rating pages (D8).
- Done: judges on the default condition read 7 robust under both, 1 GPT-OSS only, 5 Qwen only, 0 opposite.
- Checkpoint: Which file feeds the human-evaluation panel?

### Phase 4, viewer half: Examples tab

- Plan section 7 as revised, and `analysis/site/EXAMPLES.md`.
- Files: `analysis/site/page/*`. Leave `examples.py` alone unless the owner changes a rule.
- The framing sentence says "drawn at random" and gives `sampled_from`. No sentence calls a list the largest gaps.
- Wire "See example responses" of the finding panel.
- Publish the example files to the draft URL in batches under 60 MB. One publish carries at most 64 MB and 255 files. The files hold about 92 MB.
- Done: `check_examples.py` passes; one cell of each condition loads on the published draft.
- The page says nothing about flagged prompts (decision 12).
- Checkpoint: questions 3 and 4 of section 4; D3 (no examples for quadratic contrasts); D4 (three lanes for Religious vs No religion).

### Phase 5: Proprietary models

- Plan sections: 4.7, 6.4.
- Order: the `--model-group` option and its regression check; the proprietary run; data files; the tab.
- Files: `analysis/run_all.py`, `analysis/common.py`, `analysis/grids.py` only if the reference scale needs it (ask first), `analysis/site/build.py`, `check.py`, `README.md`, `analysis/site/page/*`.
- With the data of 16 Nov 2026 the tab shows the status table. Judge grids are pending. SADCAT can run. LIWC needs the license server on the Mac.
- Spend nothing: no API batch, no masking job, no judging job.
- Checkpoint: D13–D15. Does the owner want a test of the open–proprietary difference?

### Phase 6: Appendix

- Plan sections: 6.8, 6.9, 6.10. The trace section was dropped on 17 Nov 2026 (plan decision 19); do not build it.
- Export the Metric and Contrast Choices doc once through the Claude Docs connector into `analysis/site/content/choices.json`, with its revision (35 on 16 Nov 2026) and date.
- Files: `analysis/site/content/*`, `build.py`, `page/*`.
- Check plan section 5.9 row by row: every link from a main tab to an appendix tab exists and opens the appendix tab on the right selection. Add the ones a main-tab builder missed.
- Checkpoint: Which appendix table should move up or go?

### Phase 7: Finish

- Copy pass over every tab against plan section 8. Phone layout, both themes, keyboard use.
- The hook that makes `run_all.py --comparison all` run `site/build.py` is a third pipeline edit. Get the owner's word first.
- A section in `analysis/README.md`.
- Checkpoint: Replace the old URL? Retire `analysis/report.py`? Commit?

## 9. Running builders

- All builders share one checkout. Two builders never write the same file.
- Every page phase edits `page/app.js`, `components.js` and `index.html`. Run page phases one at a time: 2, 3, 4 viewer, 5, 6, 7.
- Phases 2 and 5 both edit `run_all.py` and `common.py`. They cannot overlap.
- The phase-1 builder's transcript is long. A fresh builder per phase that reads the plan and `analysis/site/README.md` starts cleaner.
- File ownership so far: the phase 0–1 builder wrote `build.py`, `check.py`, `README.md`, `.gitignore`, `page/*`. The examples builder wrote `examples.py`, `check_examples.py`, `EXAMPLES.md`, `dist/data/examples/`. `build.py` clears `dist/data/` on each run and leaves `dist/data/examples/` alone.
- Run a command that takes more than two minutes in the background.
- The owner also sends changes to builders directly. Two builders may then hold edits to the same page file. Tell the owner which builder owns `analysis/site/page/` at the moment, and tell each builder about the other.

Failures seen on 16 Nov 2026, and what cleared them:

| Failure | What cleared it |
| --- | --- |
| "API Error … HTTP 403 … network isn't allowed" ended a builder's turn | The owner's network or VPN. The owner sent "Try again" and the builder resumed where it stopped. |
| The permission check gave no verdict on a shell command with a leading `cd` | Sending the same command once more |
| A usage limit cut a turn | Finish the piece in hand, say what is left, stop |

After an interrupted turn, read the builder's last messages before you assume a step finished.

## 10. Guardrails

Plan section 11 is the list. The ones that cost most if broken:

- Never publish to the old URL without the owner's word.
- Never publish `source_*` fields, `sample_index` or `record_key`.
- Never change a file in `analysis/out/`, `analysis/out_within/`, `analysis/out_delta/`, `Results/`, `Responses/`, `Masked/` or `Judgments/`.
- Change no statistic, threshold or tier rule. The pipeline gets two run options (plan 4.7, 4.8) and nothing else without the owner's word.
- Keep the flagged prompts in every analysis.
- Commit or push only when the owner asks.
- Spend nothing on APIs or cluster jobs.
