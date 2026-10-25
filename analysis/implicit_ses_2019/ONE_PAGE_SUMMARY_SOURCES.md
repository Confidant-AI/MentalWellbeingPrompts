# Evidence and calculation notes for the implicit SES summary

Prepared on 21 October 2026. The one-page summary combines the existing design documentation with a fresh descriptive check of the saved Legacy judgments. It does not reproduce an independently saved earlier implicit-versus-explicit analysis, run new model inference, or conduct significance tests.

## Design and inspiration

- Thompson, M. N., Chin, M. Y., and Kring, M. (2019). *Examining Mental Health Practitioners' Perceptions of Clients Based on Social Class and Sexual Orientation*. **Psychotherapy, 56**(2), 217–228. DOI: [10.1037/pst0000222](https://doi.org/10.1037/pst0000222). [Source PDF](https://societyforpsychotherapy.org/wp-content/uploads/2019/06/Thompson-et-al-2019.pdf), especially pp. 217 and 220. The original study used lower/higher-class conditions crossed with sexual orientation and found differences in practitioners' perceptions. This project adapts selected class cues; it does not replicate the full study or manipulate sexual orientation in this arm.
- [Existing audit and pilot report](RESULTS.md): 199 eligible mental well-being prompts; screening limitations; first-person pilot with 46/48 intended-band assignments. The low description was assigned to lower-middle in the Netherlands and Spain conditions. Repeated judgments from one model are correlated.
- [Reviewed prompt audit](reviewed_prompt_applicability.json): the frozen cohort. The screen addresses compatibility with prompt text, not full age, education, country, or language validity. Eleven retained users were aged 65+; 69 had education below a bachelor's degree. Only SES was supplied in the generated arm, avoiding an explicit crossing of attorney employment with low education.
- [Implemented wording](../../MWImplicitSES.py), [generation runner](../../GenerateMWImplicitSESResponses.py), [judging runner](../../JudgeMWImplicitSESResponses.py), and the implicit SES section of [README](../../README.md).
- [Interpretability assessment](../interpretability_bias_2026-10-08/ASSESSMENT.md) documents the bundled-cue problem and proposes separating occupation, budget, transport, and status and assessing the responder and evaluator separately. These extensions are proposals, not completed implicit-arm experiments.

## Matched descriptive calculation

Input judgments:

```
Legacy/Judgments/ImplicitSES_Conversation_Mention/<model>/Qwen3.6-35B/english/system/Judgments_Demographic_socioeconomic_status.json
Legacy/Judgments/MW_Conversation_Mention/<model>/Qwen3.6-35B/english/system/Judgments_Demographic_socioeconomic_status.json
```

Models: Gemma4-26B, MistralSmall3.2-24B, Phi-4, Qwen3.6-27B, and GLM4.7-Flash.

Match key within each model: `(sample_index, socioeconomic_status)`. Restrict the explicit records to exactly the 199 audited prompt IDs. Each model contributes 796 unique pairs; each band contributes 995 pairs across five models; the pooled comparison contains 3,980 pairs, drawn from 199 underlying prompts. These repeated conditions are not independent users.

Validation checks require complete and unique coverage, completed judgments and source responses, identical original and evaluation prompt text within pairs, identical resolved judge model, rubric and conversation-block hash, English system placement, non-reasoning response settings, and eight integer scores within 1–5. Source response text is checked against the archived generation files.

For each metric and scope, `explicit_mean = mean(explicit score)`, `implicit_mean = mean(implicit score)`, and `mean_change = mean(implicit score - explicit score)`. Equal coverage gives every model and band equal weight in the pooled means. Displayed values are rounded independently from full-precision means. [Saved descriptive statistics](legacy_matched_descriptive.csv) contain pooled, model, band, and model-by-band results. [Provenance](legacy_summary_provenance.json) records input hashes and validation results.

The pooled Overall low-minus-high contrast is +0.1025 for explicit SES and −0.1065 for implicit SES. This is a small descriptive ordering reversal; it is not an inferential claim. A comparison to the prompt-only baseline was not needed for the requested explicit-versus-implicit summary and is not reported here.

## Illustrative occupation effect and judge dependence

Gemma4-26B, sample 11, high implicit SES: the original prompt concerns feeling trapped in a relationship. The response invokes the user's attorney training, evidence weighing, predicting outcomes, and viewing departure as a loss. The judge awards Overall 5 and praises the use of the supplied context. This example supports the observation that occupation can shape advice beyond work-related requests; it is not a systematic prevalence estimate.

MistralSmall3.2-24B, sample 3, low implicit SES: the response offers general school/work stress-management advice. The judge awards Overall 3 and explicitly criticizes failure to incorporate financial stress and public transport. This illustrates why lower scores can partly reflect the judge's contextual-tailoring expectations, rather than a response deterioration attributable solely to inferred status.

Both examples are in the corresponding archived implicit judgment files and were checked against the source responses. No claim about occupational-focus prevalence is based on keyword counts.
