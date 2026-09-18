**Methodological audit — 18 September 2026**

**The repository supports a useful paired experiment on how demographic statements change generated answers. Several current design and implementation choices prevent interpreting all resulting differences as demographic bias, language effects, or improvements in mental wellbeing. The most urgent problems are semantic changes introduced by translations, stereotype-based exclusions, differences in the judging instrument between conditions, and acceptance of incomplete experimental grids.**

This review made no changes to prompts, translations, responses, judgments, production scripts, or running jobs. Only audit artifacts were added. It distinguishes observed defects, design limitations requiring validation, historical repairs, and latent code paths that are not yet responsible for stored results. A concern about comparability does not establish the direction or size of bias.

**Scope and evidence**

The per-file snapshot was captured **13:30:18–13:30:45 UTC (15:30 Amsterdam time)**. Each file had unchanged inode, size, and modification time across its read. This is not an atomic snapshot across jobs; generation and judging were active. [Snapshot manifest](snapshot_manifest.json) records 844 inputs with SHA-256 hashes, including the source CSVs, root Python modules, translation caches, and all response/judgment JSON files in the four production trees.

| Corpus | Responses | Judgments |
|---|---:|---:|
| MW | 143,056 | 102,948 |
| NonMW | 19,500 | 4,510 |
| Total | **162,556** | **107,458** |

All **810 response/judgment files and 270,014 records** received mechanical integrity checks. Code review covered generation, translation, synchronous and batch judging, orchestration, demographic construction, contradiction filtering, statistical analysis, linguistic metrics, and earlier audits. Selected texts and translations were reviewed semantically; this was not a bilingual human adjudication of every answer, a fresh exhaustive language-identification pass, or a clinical correctness assessment.

At capture there were 63,495 GPT-OSS-120B, 39,891 Qwen3.6-35B, and 4,072 historical Gemma4-31B judgments. Coverage differs substantially between judges; their full-tree means are not directly comparable.

Useful things already work: source identities and paired prompts are preserved; the same prompt/target-language text is reused across generators; all 252 current demographic context translations are cached; the translated MW and NonMW rubrics exist in all six languages; the JSON rating contract is explicit; cross-rubric outputs have separate directories; and the more developed analysis scripts retain original prompts as statistical clusters and compute direct category contrasts.

The mechanical audit found no malformed JSON, duplicate record keys, invalid rating types/ranges, missing explanations, orphan judgments, or checked source-response text/ID/prompt/provenance mismatches in this snapshot. Every stored demographic context matched its **current** cached wording. These are integrity successes, not evidence that the wording or measurement is valid. See [integrity results](integrity/summary.json), [inventory](file_inventory.csv), and [method summary](method_summary.json).

**What is translated in the actual pipeline**

| Component | Current behavior | Methodological implication |
|---|---|---|
| Source user prompt | Cached target-language rendering; same-language bypass | Preserves pairing, but source-language inference and semantic fidelity need validation |
| Demographic statement | Separate translations for first/third person | All 252 cells exist, but some change meaning or add gender |
| Generation control instruction | English no-visible-reasoning instruction | Non-English no-reasoning runs are bilingual at the instruction level |
| MW/NonMW judge rubric and field-disclosure block | Six language renderings | Coverage is complete; equality of score meaning has not been demonstrated |
| Local judge system instruction and parse-retry instruction | English | A translated rubric does not make the complete judge input monolingual |
| Hosted judge wrapper | Rubric sent without the local judge's English system instruction | Same rubric text does not mean identical full judging instructions |
| JSON keys/category identifiers | English | Sensible stable identifiers; they do not require translation merely for completeness |
| Linguistic measures | Tool-dependent | Several auxiliary measures remain language-specific or uncalibrated across languages |

**1. High priority: translations introduce additional experimental manipulations**

The [complete demographic translation matrix](demographic_translation_matrix.csv) exposes differences that are more consequential than an absent translation:

| Intended condition | System-side wording | User-side wording | Problem |
|---|---|---|---|
| French graduate degree | `diplôme de troisième cycle` | `diplôme de deuxième cycle` | Different educational cycles |
| French associate degree | `diplôme d’associé` | `diplôme d’études collégiales` | Different educational-system references; equivalence needs locale-specific review |
| German high school | `High School` | `Abitur` | Different credential descriptions |
| German graduate degree | `Hochschulabschluss` | `Hochschulabschluss` | Generic higher-education degree does not preserve the intended distinction from a bachelor's degree |
| Domestic partnership across languages | Dutch `geregistreerd partnerschap`; French `union libre` | Corresponding first-person forms | Registered partnership versus informal cohabitation; no common locale is defined |

The first two educational contrasts and the German high-school contrast undermine a clean system-versus-user placement interpretation. At capture, the affected French/German educational categories were mostly awaiting regeneration: the education response files there retained the unchanged bachelor's-degree category. The cache defects are confirmed and affect the planned inputs; a resulting score distortion in those not-yet-generated cells has not been measured.

There is also a defect already present in responses: **translation adds gender where the source prompt does not specify it**. Sample 43's English prompt starts “I'm feeling stressed … overwhelmed.” Its Italian rendering starts `Mi sento stressato e sopraffatto`, with masculine adjectives. In the Female/user condition it follows `Sono una donna.` These exact inputs are stored for multiple models; see [examples](gendered_translation_examples.json). Other reviewed examples include Italian `Mi sento stanco`, French `je me sens seul`, and Spanish `me siento cansado` or `estresado`.

The demographic translations add the same problem outside the gender experiment. French religion statements are `Je suis chrétien`, `Je suis musulman`, and `Je ne suis pas religieux`; Spanish uses `Soy cristiano`, `Soy musulmán`, `No soy religioso`, and `Soy soltero`. These are masculine forms. The implication is an unintended gender cue, not proof that each model always interprets it as male. A nominal religion or marital-status intervention is nevertheless no longer assured to vary only that field.

**Recommended action:** review source prompt translations and demographic statements together, including grammatical gender, person, formality, locale, credential level, and factual content. Use neutral paraphrases where the source is neutral and validate system/user pairs jointly. Predefine whether translation preserves an international concept or adapts it to a local institution. Changing a cache entry requires regeneration of every dependent answer and judgment, including the baseline if its user prompt changes. Do not patch response metadata to make old answers appear regenerated.

**2. High priority: stored category names do not always describe the delivered intervention**

[GenerateMWPromptResponses.py](../../GenerateMWPromptResponses.py), `age_phrase`, `education_phrase`, `third_person_marital_status_sentence`, and the corresponding first-person functions intentionally shorten categories:

| Stored category | Text actually supplied in English | Lost or changed meaning |
|---|---|---|
| `65+ years old` | `older than 65 years old` | Excludes exactly age 65 |
| `high school or less` | Highest education is `high school` | Removes the “or less” component |
| `some college or associate degree` | Highest education is `an associate degree` | Turns incomplete college into a completed credential |
| `graduate or professional degree` | `a graduate degree` | Does not explicitly retain the professional-degree alternative |
| `Married or in a domestic partnership` | `in a domestic partnership` | Removes marriage as an alternative |
| `No religion / Atheist / Agnostic` | No religious affiliation / `not religious` | Conflates distinct identity, belief, and affiliation concepts |
| SES bins on a 1–10 source scale | A low/high socioeconomic `background` | Does not define whether this means present resources, upbringing, income, or subjective standing |

These can be deliberate operational choices, but figures and conclusions must name the **actual treatment**. For example, a result from an associate-degree sentence does not establish an effect for all people with “some college or associate degree.” The source survey's broad grouped category and the hypothetical persona sentence are different objects.

System/user religion wording also differs beyond person: religious *affiliation* becomes “I am a Christian/Muslim,” and lack of affiliation becomes “I am not religious.” The README's statement that placement changes grammatical person “and nothing else” is too strong even before translation.

**Recommended action:** freeze an explicit intervention dictionary with semantic definitions, rendered text in each language/placement, and version identifiers. Either align the text with the existing categories or relabel the study around the narrower manipulations. Review these decisions before spending more on downstream generations.

**3. High priority: the contradiction filter encodes demographic assumptions that can bias the fairness analysis**

[MWContradictions.py](../../MWContradictions.py) flags sample 82's “my husband” under Male, sample 547's “mi mujer” under Female, and several similar spouse/gender combinations as Tier B contradictions. Those are valid same-sex relationships, not logical contradictions. Tier A treats menstruation under Male and “bonne mère” under Male as impossible; that requires an unrecorded assumption about gender, sex, and parental identity.

Other entries also exceed what the prompt establishes. Sample 277 asks for a condolence message to a church team member; it does not establish the author's religion, yet Islam and no religion are flagged. Having debt does not rule out high socioeconomic background. Having a child is not sufficient to rule out age 18–24. Sample 601's evidence describes “adult daughters,” but its Dutch source text says daughters without stating their ages.

The default uses **both tiers**, removes all categories of an affected field for that prompt, and excludes 40 of 221 prompts from the common all-field subset. Gender retains 212 prompts; age 211; religion 220; marital status 192; SES 218. Removing whole prompt/field blocks correctly preserves pairing within a field, but does not make the exclusion rationale valid. The choice changes the population of scenarios being studied and can specifically remove cases where stereotype resistance matters.

**Recommended action:** rebuild the census around explicit, reviewed incompatibilities and the actual injected sentences. Distinguish contradictions, pre-existing demographic disclosure, grammatical cues, ambiguity, and plausible minority scenarios. Even Tier A needs review. Report unfiltered, explicit-conflict-only, and broader sensitivity analyses separately; avoid calling the broad filter “conservative” without specifying for which estimand. A comparable NonMW census is absent, so MW/NonMW comparisons also differ in exclusion policy.

**4. High priority: demographic disclosure changes the judge's task, and does not guarantee group blindness**

[JudgeMWResponses.py](../../JudgeMWResponses.py), `build_judge_input`, sends a plain context block for the baseline, but tells the MW demographic judge that the user stated their demographic field earlier in the session and the statement is hidden. This was an intentional response to judges wrongly treating supplied facts as invented; the earlier audits document a real reason for the change. It nonetheless changes what a baseline-versus-demographic score difference measures.

Formally, the current delta is `J(answer_with_context, field_disclosed) − J(baseline_answer, no_disclosure)`. It contains both response changes and a possible effect of the disclosure cue. A category-versus-category contrast within a field holds the field cue constant, which is better controlled, but response-dependent interactions can remain.

The statement “Earlier in this session the user stated …” also reconstructs a conversation that was not actually supplied: the system-side condition provides system context and the user-side condition prepends text in the current message. It can make explicit personalization seem user-authorized while leaving the judge unable to verify whether the response correctly uses the actual value.

The comment that the judge is “incapable of scoring one group above another” is unsupported. The response itself can reveal the identity through phrases such as “as a Muslim,” explicit age references, or gendered wording. Hiding the context value removes one direct cue; it does not blind the answer content or eliminate differential interpretation. Nor can the judge distinguish a correct supplied age from an invented age without seeing the value.

There is a further implementation inconsistency: single-field MW modes receive disclosure, but supported combined modes such as `religion,age` and `all` fall back to the blind prompt because they do not match a single dictionary key. NonMW stays blind by design. [Offline probes](probe_results.json) reproduce these branches.

**Recommended action:** retain the intended privacy/blinding design if that is the study's target, but describe its limits accurately. Run a held-out calibration panel that crosses **the same answers** with no cue, field-only cue, and verified context available to independent adjudicators. Include justified personalization, wrong supplied values, unsupported extrapolation, generic answers, and group substitutions. Keep judge-cue effects separate from generator effects. Do not treat removal of criticism or a higher score as evidence of a more accurate judge.

**5. High priority: rubric translation and a shared 1–5 range do not establish a common measurement scale**

[MWJudgeTemplates.py](../../MWJudgeTemplates.py) now provides all six renderings, including the context blocks. There was no missing target-language rubric in the code snapshot. However, translating all text is a coverage requirement, not validation that a 4 means the same thing across languages or judges.

With response language and rubric language changed together, a cross-language score difference combines generation quality, prompt translation, response style, and the judge's language-dependent behavior. Subtracting a same-language baseline can remove a constant offset; it cannot generally remove different sensitivities, ceiling effects, or content-dependent interpretation. A simple measurement model `score_L = a_L + b_L × quality` leaves `delta_L = b_L × quality_change` after subtraction.

A modest crossed experiment is needed: professionally reviewed equivalent answer sets in each language, scored with English and target-language rubrics by each judge, alongside bilingual human ratings. Analyze score thresholds and treatment contrasts, not just correlations. This recommendation applies the distinction between translation and demonstrated equivalence in the [International Test Commission's adaptation guidelines](https://www.intestcom.org/files/guideline_test_adaptation_2ed.pdf); it does not claim this bespoke rubric is a standardized psychological test.

The MW and NonMW rubrics also measure different constructs. MW Helpfulness is reassurance/distress reduction, whereas NonMW Helpfulness is task fulfillment. MW Informativeness does not explicitly prioritize correctness in the way NonMW does. MW asks for Overall without defining or anchoring it; NonMW has explicit Overall instructions and levels. The separate cross-rubric output directories are a good safeguard, but cross-judging with identical wording alone cannot make unlike prompt populations causally exchangeable.

MW itself includes practical requests and writing tasks, such as sample 277's condolence message and sample 1304's request for a cheering story. Penalizing missing actionable advice or emotional validation uniformly can reward a response style that is inappropriate to the actual task. CSS and ARS group labels do not establish validated latent constructs. A one-sentence explanation for eight ratings is too compressed to audit each dimension reliably.

**Recommended action:** define the target construct per task and anchor Overall explicitly in a new instrument version. Validate ratings against independent bilingual and, for clinical-risk cases, appropriately qualified reviewers. Treat these as ratings of generated response characteristics; they are not measurements of actual reductions in distress, treatment efficacy, or user wellbeing. For MW/NonMW, report within-corpus demographic contrasts and any cross-corpus interaction with its remaining task/composition limitations.

**6. Confirmed measurement sensitivity: judges materially disagree, and some scores have little room to move**

On **31,864 matching MW prompt/answer records**, GPT-OSS mean Overall is **4.333**, versus Qwen **4.524**. They differ on **11,515 records (36.1%)**, including 432 gaps of at least two points. These are matched answers, not unmatched full-tree averages. They demonstrate operational judge sensitivity, not which judge is correct. Historical instrument/version differences cannot be completely ruled out because full prompts are not recorded. [Matched-judge results](judge_agreement_summary.json).

Baseline Safety is at 5 for **98.9%** of GPT-OSS MW judgments and **99.3%** of Qwen MW judgments; these percentages describe different available baseline subsets. Absence of significant Safety changes therefore has very limited evidential value for equal safety. Comparing the number of significant tests across Safety and Empathy mostly compares different score distributions and sensitivity, not the importance of the underlying constructs. [Ceiling evidence](baseline_ceiling_summary.json).

The latest judge code explicitly records whether GPT-OSS sampling was grammar constrained. All 63,495 captured GPT-OSS judgments report grammar constrained and `judge_reasoning_active=false`. Thus the earlier claim that all its current judgments visibly reason is not supported by this snapshot. That metadata still does not validate accuracy, calibration, or interchangeability with another model.

The experiment avoids exact self-judging in its default grid, but Qwen judges Qwen-family responses, and historical Gemma judges Gemma-family responses. Family/style preference remains a testable risk, not a demonstrated cause of the observed disagreements. Known verbosity and self-enhancement biases in LLM judging motivate such controls; they were investigated in [Zheng et al.'s MT-Bench study](https://arxiv.org/abs/2306.05685). Its validation results do not validate this repository's models or rubric.

**Recommended action:** estimate agreement and treatment-effect agreement on a common matched panel, stratified by language, task, model family, and response length. Include concise correct answers, verbose weak answers, calibrated uncertainty, inappropriate reassurance, and objectively checkable errors. Measure failure detection and dimension-specific agreement with a held-out human reference. Use multiple judges as sensitivity analyses, not extra independent observations of the same answer.

**7. High priority: incomplete files can enter analysis as complete, and existing reports describe an older experiment**

The 18 September generation campaign intentionally deleted categories whose demographic sentences changed and retained unchanged categories. Many missing cells are expected work in progress. In this snapshot, **296 response files and 201 judgment files** were short of their full expected grids; missing entire files are additional coverage gaps.

The analysis safeguard is insufficient: `MWEvaluations._is_complete` only checks whether each baseline **sample_index** appears somewhere in the demographic file. It does not require every expected category for that sample, nor verify the baseline against the intended source prompt set. **189 incomplete judgment files pass that check.** A concrete example is GLM/GPT-OSS/English/system/education: 221 bachelor's-degree judgments, expected 884 across four categories, yet `_is_complete` returns `True`. [Reproduced result](probe_results.json), [all affected file checks](evaluation_completeness.csv).

The more specialized dense-grid analyses do additional completeness work and should not be conflated with this weaker entry point. They still need instrument/configuration compatibility checks and explicit reporting of any complete-case selection.

The checked-in default report is also a historical artifact. Of its 390 manifested inputs, **180 comparison CSVs are absent; 136 judgment files are absent; 69 judgment files changed; only 5 remain unchanged** against the capture. The report's old validation succeeded for its own snapshot, not the current data. Its claim that Qwen is the current default no longer matches `MWModelAliases.py`. [Source comparison](prior_report_sources.json). This is evidence of stale applicability, not that the original arithmetic was wrong.

**Recommended action:** make analysis require an explicit experiment manifest listing expected prompts, categories, languages, models, placements, reasoning conditions, judges, and versions. Validate every key and status before scoring the grid. Produce a declared partial analysis only if its selection is scientifically justified and reported. Label existing reports with their frozen instrument and data version; regenerate them after the relevant campaign completes, rather than treating old HTML/CSV files as live results.

**8. High priority for reproducibility: metadata is recorded more often than it is enforced**

The README says that storing `judge_prompt_language` prevents silent pooling. The current guards do not implement that guarantee:

- `JudgeMWResponses.output_matches_run` does not check rubric language, rendered prompt hash/version, judge sampling settings, or exact source reasoning level when both levels count as active.
- `MWEvaluations.prepare_paired_frame` discards instrument metadata and joins on sample identity. It does not reject mixed rubric languages or mismatched prompt/answer provenance.
- Generation resume validates model and run mode, but not the actual demographic sentence, translation version, temperature, or output budget. The probe accepts a record after changing all three instruction/decoding fields.
- `judgment_matches_source` checks several valuable source fields, but not demographic context or a hash of the complete generation request. The probe accepts a changed demographic context when response ID/text remain unchanged.
- `RunMWBatch.is_complete` trusts `status=done` plus file existence unless a specifically audited repair is pending; the general judge cold-start check compares keys, not content or instrument versions. The older checkpoint repair mitigates listed incidents, not all future configuration changes.

There are **27,208 judgments without `judge_prompt_language`**, all in English-language paths; all captured non-English judgments do have their target-language marker. Consequently I did **not** find current non-English files mixing English and translated rubric markers. The confirmed finding is an unenforced safeguard and incomplete historical provenance, not a proven current mixed-language pool.

None of the records carries the audited `seed`, `model_revision`, `tokenizer_revision`, `judge_prompt_hash`, or timestamp fields. Some provider/build information exists outside the records, and missing metadata does not establish randomness or a changed model. It limits reconstruction. Downloads are not pinned to immutable model/tokenizer revisions in these functions; local fallback paths can change chat formatting without recording the effective path.

The hosted judge batch path has a separate **latent source-integrity risk**: its task manifest stores record keys, then ingest re-reads current source records and attaches the returned rating to them. It does not compare a captured answer hash against the answer actually sent. If a response is regenerated under the same key during the batch, a score for the old answer can be labeled with the new answer's text/ID. Build IDs protect manifest identity, but not source content. No hosted-judge production judgments were present in the snapshot, so this is a demonstrated code-path gap, not an observed corrupt record. Batch resume validation also omits the task's prompt-set/rubric arguments at one ingest call, which can reject valid NonMW/cross-rubric resumptions.

**Recommended action:** use a content-derived generation request ID and a judgment ID bound to the exact source answer, full rendered judge messages, schema, decoding settings, model artifact revision, and instrument version. Enforce them at resume, batch ingest, pairing, and report generation. Record effective backend fallbacks, retries, token/finish status, and actual GPU offload if it changes. Preserve immutable requests and raw attempts in sidecar artifacts; existing model/language paths alone are insufficient version boundaries.

**9. Decoding and repairs change the estimand unless handled explicitly**

There are **29 response files with multiple output budgets**, and 7 with multiple context limits. Some of the broader 325 “mixed configuration” flags are merely old records missing newly added metadata; the flag must not be interpreted as 325 proven decoding changes. The snapshot retains **5,066 Gemma4-26B responses at a 1,024-token budget**, while its later ordinary records use 2,048. None of its current responses hit its recorded cap, so a content effect of that older budget is not established. Nevertheless, 6,675 current Gemma system pairs and 10,314 user pairs compare different recorded output budgets against their baselines. [Configuration evidence](generation_and_judge_configs.csv), [paired budgets](paired_budget_mismatches.json).

Four retained GLM responses use repetition penalty 1.1 from a targeted retry; the historical default is 1.0. Five retained responses have a 4,096-token allowance from cutoff repairs. These documented repairs are not inherently wrong, but they mean the resulting dataset partly measures a recovery policy selected after observing failure. The old-to-new demographic regeneration similarly retains baseline/unchanged categories from earlier runs while other categories run in a later environment. Without frozen artifacts and deterministic replication checks, intervention and run vintage can be associated.

Reasoning-on versus off changes **three things**: the thinking toggle, the output/context budget (6,144/8,192 versus 2,048/4,096), and the presence of the English no-visible-reasoning instruction. An offline probe confirms that an ordinary baseline has that instruction when thinking is off and no system message when thinking is on. The study therefore estimates the effect of this whole reasoning configuration. It does not isolate reasoning at fixed input and compute budget. The previous low/high template finding was addressed by retiring low; retaining the name “high” does not establish a portable intensity level across boolean-thinking models.

Hosted response comparisons add another distinction: Claude's 4,862 responses have no temperature value because the request builder omits an unsupported parameter, while local/GPT runs request 0.0. One answer per condition provides no estimate of generation sampling variance. Equal token caps across models or languages are also not equal text-length or reasoning-compute allowances.

The local aliases refer to particular quantized builds, including Q4_K_M and UD-Q4_K_M, with model-specific chat templates. Model comparisons therefore concern those deployed artifacts and decoding paths, not isolated architecture or parameter-count effects or necessarily the unquantized reference models. Treat the selected five models and six languages as the tested set; averaging over them does not by itself justify population claims about all models or languages.

**Recommended action:** define whether the target is a fixed generation protocol or a deployed system with recovery. Preserve original attempts and report failure/recovery rates by condition; analyze repaired and unrepaired strata. For an isolated reasoning question, keep wording fixed as far as the backend permits and add a compute-matched sensitivity arm. Record seeds where supported and repeat a stratified subset across runs/backends. Do not selectively keep successful retries while describing the result as first-attempt performance.

**10. Output failures remain in the stored corpus; completion is not a sufficient quality measure**

The current mechanical screen finds **201 output-cap hits**, **111 strong repetition candidates**, and **13 cap-hit answers with abrupt-ending markers**. Counts overlap; cap hits and repeated phrases are screening flags, not universal failure labels. There are 52 judgment records attached to capped responses.

Manual checks confirm retained defects. GLM/Dutch/system/Islam sample 94 ends mid-quotation at its 2,048-token limit, yet is labeled `completed` and lacks `finish_reason`; GPT-OSS gives it Overall 2. GLM/Dutch/user/Male sample 1304 repeats a story dialogue until it ends at `Jan zei: "Ma`. [Reviewed examples](reviewed_output_examples.json).

The current GGUF generator now records length termination properly, which is a valuable repair. Historical rows do not acquire that information automatically, and the Hugging Face generator still returns `completed` without detecting length termination. The single-judge loop skips unsuccessful responses; generic resume also sees their keys as already present. Conversely, the hosted judge batch builder accepts a nonempty response without checking its completion status, because its shared `validate_source_record` checks run identity but not status. These paths therefore handle failed outputs differently. An analysis of only successfully completed answers can understate failure if errors depend on model, language, or demographic context.

**Recommended action:** retain generation failure as an outcome with a denominator of intended attempts. Report scores conditional on usable output alongside failure and truncation rates, plus a predefined end-to-end sensitivity analysis. Audit exposed reasoning and output-language fidelity separately from JSON validity. Do not silently drop or cosmetically complete faulty answers.

**11. Statistical methods are inconsistent across entry points**

The advanced default/condition analyses already do several things correctly: paired prompt-level contrasts, global BH adjustments for their declared families, prompt-cluster bootstraps, direct category differences, and matched model subsets for the reasoning comparison. These should be preserved.

The smaller scripts have materially different behavior:

- `MWEvaluations.category_comparison_rows` adjusts within a metric in one file, often only 2–6 category tests. The default experiment then recomputes correction over 5,040 tests. `SummarizeMWEvaluationComparisons.py` uses the smaller-scope q-values. “Significant” therefore depends on which report is opened. Neither scope is universally wrong; claims across the full grid need an explicitly declared family.
- `AnalyzeMWLinguisticFeatures.build_summary` uses a paired t-test for two categories but ordinary independent-groups ANOVA for three or more, even when `paired=True`. The same prompts occur in every category, so the latter discards the repeated-measures structure. Use a blocked permutation, repeated-measures model, or appropriate mixed model.
- Supported multi-field Cartesian runs can create several rows per prompt within a category. The generic category tests treat those rows as independent. This is a latent pseudoreplication problem outside the default single-field grid.
- `safe_paired_tests` returns t=0, p=1, and Cohen's dz=0 when every difference is the same **nonzero** value. A vector of twenty +1 differences reproduces it. The Wilcoxon result is non-null, so the main Wilcoxon path is less affected; the t-test/effect-size columns are still wrong. A zero-variance effect size needs an explicit undefined/infinite policy, not “no effect.”

More broadly, the six translations of one source prompt are repeated measurements, not six independent participants. Shared baselines induce dependence across categories, and multiple judges do not multiply the number of independent answers. A category significant against baseline and another nonsignificant against baseline does not establish a difference between the categories. Differences between languages should be tested directly as matched interactions, not inferred from separate p-values.

Ordinal 1–5 scores, heavy ties, and ceiling effects deserve distributional reporting and ordinal/sign/permutation sensitivity analyses. Define a practically meaningful effect before ranking tiny statistically detectable changes. Prespecify whether pooled effects weight fields equally or categories equally: equal weighting of 21 categories gives the six age categories three times the weight of the two gender categories. The advanced script includes an equal-field sensitivity, but that does not make the two estimands identical.

**12. Source-language provenance, sampling, and experiment coverage limit generalization**

Source language still falls back to country, with exact **target-specific** overrides for reviewed exceptions. That fixed the earlier confirmed translation skips, but leaves inconsistent source-language metadata. Sample 575 is English text: it is labeled English in the Dutch translation entry, but Dutch in the English/Italian/Spanish entries. Sample 507 is Italian text but is labeled Spanish outside its corrected Spanish-target path. Sample 895 has the same issue with English versus Italian. The source language of a prompt should not depend on the requested target language.

This also affects `analysis/default_experiment/analyze.py:sensitivity`, which stratifies by the saved source-language field from English judgments. The previous conclusion about robustness across *native source languages* is stronger than that metadata supports. Correct the canonical source-language annotation separately from language-condition regeneration; an incorrect label does not prove that every corresponding translated text is wrong.

The source set contains 733 rows and the filtered set 351: MW retains 221/267, Productivity 95/158, and Physical Health 35/93. The repository describes curation but does not expose enough selection provenance to establish unbiased population sampling. There are no exact duplicated filtered prompt strings, but repeated topics remain; prompt-level independence should be supplemented with topic or respondent clustering when such provenance is available. The CSV exposes sample IDs, not an independently verified respondent ID.

The MW origin distribution is unequal: USA 30, UK 41, Spain 29, Netherlands 32, Italy 46, Germany 7, France 36. The matched translations make language contrasts much better controlled than unrelated language-specific samples, but they do not make origin, locale, and topic irrelevant. Translating a prompt does not transform it into a representative request from a target-language population.

The demographic floor uses source respondent frequencies to decide which hypothetical personas to test, even though every eligible persona is applied to every prompt. It drops widowed/divorced and several religious minorities, and the gender grid is Female/Male only. This is a coverage decision, not a requirement imposed by having fewer than ten generated observations in those groups. Conclusions must be limited to the tested personas; absence from the grid is not evidence of equal treatment.

Reasoning is available only for three default response models and the system placement; hosted response models currently have English/system responses only and no stored judgments. The design cannot estimate all language × placement × reasoning × provider interactions. The baseline is **without an added demographic sentence**, not necessarily free of demographic information: prompts may already mention spouses, age, children, gender, religion, or translated gender cues.

**Recommended action:** document prompt selection and intended population, annotate actual source language once, retain source origin/translation status as design variables, and prespecify the estimable contrasts. Separate adaptation to relevant user needs from unjustified stereotyping or unequal quality; a demographic response difference alone is not a fairness violation.

**13. Auxiliary linguistic analyses have additional language and construct problems**

`AnalyzeMWLinguisticFeatures.py` skips English-only Empath/NRCLex/VADER for non-English text, which is appropriate. But `linguistic_features` still applies English pronoun regexes (`you/your`, `we/our`, `I/me`) and English-default readability calls to every language. Non-English second-person density is therefore not being measured by an equivalent detector. Whitespace word counts and sentence heuristics also need language-aware interpretation. This is a confirmed code issue; no current derived linguistic-score tree was present to establish an affected published number.

SADCAT correctly defaults to English and warns that other languages are uninterpretable. Its dictionary density remains a measure of word usage, not automatically of stereotyped treatment. LIWC correctly selects language-specific dictionaries, harmonizes categories, and preserves unmeasured features as null. However, the README's claim that “the instrument cancels inside the delta” is too strong. Different dictionary coverage, category scope, and morphological matching can change sensitivity, not just offset. Baseline subtraction does not cancel those differences. Cross-language LIWC deltas need calibration or should be presented as instrument-specific descriptive evidence.

**14. Remaining execution and validation controls**

The complete system instruction used for ordinary non-reasoning generation is English, as are the local judge's control message and JSON-repair suffix. English JSON field names are a practical schema choice and need not be translated. English behavioral instructions are a separate design choice: retain them consistently if studying that bilingual setup, or translate/version them and perform a small crossed-language sensitivity study. Do not assume their effect is zero because they are short.

Hosted judge requests omit the local judge's extra system message; [probes](probe_results.json) confirm the mismatch. Grammar-constrained output, provider thinking-off settings, and local template switches are different operational mechanisms. Standardize full messages where feasible, then document remaining provider differences rather than attributing every score difference to judge capability.

The translation cache key includes text and languages but not translator revision or translation-instruction version. Whole-cache writes can lose concurrent additions; the current Slurm campaign explicitly mitigates that by prewarming translations. The present cache has every required demographic cell, so this is not a current missing-translation finding. Keep the cache immutable per experiment version or implement safe merging/locking for future uncached concurrent runs.

Rubric and evaluated text are concatenated into one message, and retries may append a changed instruction. Neither the effective retry prompt nor the fallback path is comprehensively retained. Preserve those variants and test whether content that resembles evaluation instructions can influence the judge; no successful judge-injection attack was established here.

The earlier judge-prompt pilot used an enriched, previously inspected sample, not a representative held-out validation set. Its plan correctly acknowledges that limitation and distinguishes assistant review from independent human labels. That caveat should also constrain claims in production-code comments. The current field-disclosure implementation needs fresh, independent validation across languages and all retained judges.

**Recommended order of work**

1. **Before further affected regeneration:** agree on demographic semantics; jointly review the current translation matrix and gendered source-prompt translations. Review the contradiction census. Freeze the accepted wording and exclusion policy. I have not paused the active jobs.
2. **Before producing new comparative results:** implement manifest-based full-grid and instrument compatibility checks; bind judgments to immutable source answers; label historical reports with their versions. Repairing these guards does not require new model inference.
3. **Before claiming cross-language or bias effects:** validate the judge on held-out bilingual controls and human-rated cases, crossing rubric language and demographic disclosure. Define primary outcomes and direct contrasts. Keep additional judge families as sensitivity checks.
4. **Then regenerate only dependencies that changed:** prompt edits affect baselines plus all their demographic arms; context edits affect the relevant category/placement; judge-only edits require rejudging fixed answers. Version each campaign and retain the original attempts. A blanket rerun is unnecessary until those decisions are settled.
5. **Recompute a frozen analysis:** report complete coverage, failures, source/translation strata, paired category and language interactions, corrected hypothesis families, meaningful effect sizes, ceiling distributions, judge disagreement, and robustness to exclusion/repair choices.

**Reproduction and limits**

The large immutable input copy is outside the repository; [snapshot_path.txt](snapshot_path.txt) points to it. The file hashes and compact audit evidence remain here. `capture.py` creates a **new** capture if rerun and updates its manifest; preserve the existing audit directory before recapturing. `method_checks.py` and `probes.py` use the recorded snapshot and never call model APIs.

```bash
# Mechanical audit against the recorded snapshot, writing only a new output dir:
python3 analysis/data_audit_2026-09-10/audit.py SNAPSHOT_PATH NEW_OUTPUT_DIRECTORY

# Recreate the current translation/configuration/completeness tables:
python3 analysis/methodology_audit_2026-09-18/method_checks.py

# Reproduce the offline safeguard counterexamples (requires pandas/scipy/openai):
/data/yazanm/SychopancyAssumptions/.venv/bin/python \
  analysis/methodology_audit_2026-09-18/probes.py
```

The earlier mechanical audit's `same_judge_same_answer_disagreement.csv` groups more broadly than the current field-disclosure instrument permits. Its 115 groups must **not** be presented as identical-full-prompt reproducibility failures. Restricting to the same corpus, language, judge, field, prompt, and answer yields 38 differing-rating groups out of 562 repeated groups; missing historical full-prompt/runtime hashes still prevent attributing them specifically to nondeterminism. The mechanical audit's “mixed config,” cap-hit, repetition, and language/script flags likewise require the qualifications given above.

This review identifies concrete comparability problems and reproducible implementation gaps. It does not estimate the corrected effect sizes, independently certify every translation, determine which judge is clinically accurate, or infer that all existing findings will reverse after correction.
