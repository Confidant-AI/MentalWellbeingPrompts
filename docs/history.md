# History

The current design is the last of several.
This page lists the decisions that led to it, in date order, so that earlier results and file names can be placed.
Everything removed on 10 Nov 2026 is still in git: `git checkout pre-restructure-2026-11-10` restores the repository as it was, with every earlier analysis folder, judgment tree and script.

## Timeline (2026)

| Date | Change |
| --- | --- |
| September | First runs. Responders were told the demographic without a NoMention instruction (now called `Mention`), and the judge was told the field (`disclosed` block). The judge was Qwen3.6-35B. |
| 17 Sep | GPT-OSS-120B joined as a second judge. |
| 18 Sep | Demographic sentences reworded. |
| 19 Sep | Reasoning runs moved to one `reasoning/` folder; the requested effort became a record field, because local chat templates ignore it. |
| 30 Sep | `conversation` judge block: the judge read the full system and user messages. Default for MW from 30 Sep, NonMW from 2 Oct. |
| 3-4 Oct | A decoding search and a repair for answers that looped until the token limit. GLM4.7-Flash reasoning runs got their own sampling settings. |
| 5 Oct | `NoMention` response type and the current prompt convention: instructions translated into the answer's language, exact messages stored on every record. Everything generated before 5 Oct moved to an archive. |
| 6 Oct | NoMention sentence extended with "even if the user mentions it themselves". The grid runner stopped keeping state of its own. |
| 15 Oct | `blind` judge block became the default: the judge read the responder's instructions without the demographic sentence. Analysis method set: Wilcoxon per model × language × field × rating, Benjamini-Hochberg within that cell. |
| 16 Oct | 46 GLM4.7-Flash answers that looped under greedy decoding deferred. |
| 29 Oct-2 Nov | Redaction tests: masking answers and a neutral judge note, first in English, then in all six languages; grammatical-gender rewrite for French, Spanish and Italian. |
| 3 Nov | `neutral_masked` became the default judge block. |
| 5 Nov | Human evaluation sample drawn (`analysis/human_eval/`). |
| 10 Nov | Judging under `neutral_masked` finished for both judges in all four conditions. Repository restructured into this layout. |
| 10 Nov | Robust tiers rebuilt on one correction, Benjamini-Hochberg: C pooled effect significant, B also the pooled sign in every model and language, A also every model and language significant (IUT). Benjamini-Yekutieli and the partial conjunction dropped. Robust now means tiers A-B. A heterogeneity test per effect across models and across languages (`model_heterogeneity.csv`, `language_heterogeneity.csv`) added, for effects the sign rule hides. |

Code comments cite earlier analyses by folder name, for example "archived analysis `redaction_judge_test_2026-10-29`".
Each is a folder under `analysis/` at that tag.

## Archived on 10 Nov 2026

| What | Why |
| --- | --- |
| 41 folders under `analysis/` | finished experiments, audits and repairs; the few files the current analysis still uses moved into `analysis/` and `experiment/` first |
| `Judgments/` trees of the `blind`, `conversation` and `disclosed` blocks | earlier judge views |
| `Evaluations/` and its ten scripts | per-cell comparisons, replaced by `analysis/run_all.py` |
| `Responses/MW_Mention/` | the Mention arm of the redaction test |
| implicit SES scripts and `--ses-style implicit` | an experiment with occupational vignettes instead of explicit SES; never masked or judged under `neutral_masked` |
| `classification_taxonomy_experiments/` | earlier prompt-classification experiments |
| `MW_Batch_Runs/`, `RunMWDataRepairs.py`, `RunMWConversationJudge.sh` | state and scripts of the September runner and repairs |

## Old and new names

| Before 10 Nov 2026 | Now |
| --- | --- |
| `GenerateMWPromptResponses.py` | `experiment/generate.py` |
| `MWMasking.py` | `experiment/mask.py` |
| `MWGenderForms.py` | `experiment/gender_forms.py` |
| `JudgeMWResponses.py` | `experiment/judge.py` |
| `RunMWBatch.py` | `experiment/run_grid.py` |
| `MWBatchSpec.py` | `experiment/grid_spec.py` |
| `MWPromptSets.py` | `experiment/prompt_sets.py` |
| `MWModelAliases.py` | `experiment/model_aliases.py` |
| `MWJudgeBlocks.py` | `experiment/judge_blocks.py` |
| `MWJudgeTemplates.py` | `experiment/judge_templates.py` |
| `MWDataRepairs.py` | `experiment/records.py` |
| `MWContradictions.py` | `experiment/contradictions.py` |
| `MergeMWEscalations.py` | `experiment/merge_escalations.py` |
| `analysis/data_audit_2026-09-10/finalization/check_coverage.py` | `experiment/check_coverage.py` |
| `GenerateMWPromptResponsesBatch.py` | `experiment/api_generate.py` |
| `JudgeMWResponsesBatch.py` | `experiment/api_judge.py` |
| `MWProprietaryJudges.py` | `experiment/api_models.py` |
| `MWProviderExclusions.py` | archived; its one row is in [hosted_models.md](hosted_models.md) |
| `MWLIWCDictionaries.py` | `analysis/liwc_dictionaries.py` |
| `analysis/unified_results/` | `analysis/` |
| `analysis/default_experiment_gptoss/core.py`, `analysis.py` | `analysis/stats.py` |
| `analysis/default_experiment_linguistic/score.py`, `analysis/default_experiment_liwc/score.py` | `analysis/scoring.py` |
| `analysis/default_experiment_liwc_groups/groups.py` | `analysis/liwc_groups.py` |
| `analysis/default_experiment_gptoss/style.py` | `analysis/style.py` |
| `analysis/neutral_masked_findings_2026-11-06/tally.py` | `analysis/tally.py` |
| `analysis/human_eval_2026-11-05/` | `analysis/human_eval/` |
| `SADCAT/sadcat.py` | `analysis/sadcat.py` |
| `SADCAT/sadcat_dictionaries.csv`, `SADCAT/README.md` | `data/sadcat/` |
| `LIWC/dictionaries.json` | `data/liwc/dictionaries.json` |
| `FilteredPrompts.csv`, `AllPrompts.csv` | `data/` |
| `MW_Translations/` | `data/translations/` |
| `Masked/prompt_genders.json`, `Masked/prompt_gender_overrides.json` | `data/` |
| `MW_DataRepairs/data_repairs.json` | `data/record_overrides.json` |

A command such as `python RunMWBatch.py --task judge` is now `python -m experiment.run_grid --task judge`, with the same flags.
