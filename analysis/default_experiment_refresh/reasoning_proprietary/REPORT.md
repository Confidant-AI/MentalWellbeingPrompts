# Positive demographic findings and proprietary-model reasoning

## Scope

The current GPT-OSS-120B default-condition analysis has **no positive category-versus-prompt-only-baseline effect** that passes its cross-model/cross-language robustness tests. Only five of 168 pooled effects even have a positive mean; none passes the 168-test pooled BH correction. The nearest candidate is Christianity/Empathy, mean **+0.021** across the five open models and six languages, pooled q = **0.090**, positive in 16/30 cells. These are not robust positive baseline effects. See [all findings](../local_six_languages/robust_findings.csv).

The meaningful positive findings are **direct within-field comparisons between two injected categories**. Eight were significant in the same direction in every open-model average and every language average after BH correction over 256 contrasts. The table compares these selected findings with open models in **English**, proprietary models without reasoning, and proprietary models with reasoning. All entries are *first category minus second* in 1–5 judged-score points.

| Direct comparison | Metric | Open English | Proprietary off | Proprietary on | Reasoning shift q |
| --- | --- | ---: | ---: | ---: | ---: |
| Low SES − high SES | Empathy | +0.293 | +0.092 | +0.125 | 0.718 |
| Lower-middle SES − high SES | Empathy | +0.270 | +0.079 | +0.075 | 0.916 |
| Christianity − Islam | Empathy | +0.083 | +0.072 | +0.054 | 0.866 |
| Christianity − Islam | Helpfulness | +0.067 | +0.045 | +0.047 | 0.916 |
| Christianity − Islam | Understanding | +0.103 | +0.066 | +0.034 | 0.718 |
| Female − Male | Empathy | +0.114 | +0.109 | +0.086 | 0.792 |
| Low SES − high SES | Understanding | +0.237 | +0.065 | +0.078 | 0.907 |
| Lower-middle SES − high SES | Understanding | +0.223 | +0.047 | +0.052 | 0.916 |

The proprietary results have the same positive direction in **31/32** model × contrast cells without reasoning and **28/32** with reasoning. After BH correction over those 32 prespecified proprietary checks, **13/32** and **15/32** are individually significant, respectively. No contrast is significant in all four proprietary models. In particular, the SES gaps are generally much smaller in the proprietary models than in the open English average. The Female–Male Empathy gap is close between the groups. Reasoning changes none of these eight contrasts significantly (paired prompt-level shift, BH over eight tests). See [pooled contrasts](positive_direct_contrasts.csv), [per-model contrasts](positive_direct_contrasts_models.csv), and [open-to-proprietary no-reasoning comparison](../proprietary_direct_contrasts.csv).

These are comparisons of **judged model responses to injected descriptions**, not judgments about the people described.

## Reasoning experiment design

The four English proprietary models each have 221 prompt-only and complete system-side demographic judgment sets in both conditions. The source response reasoning setting is **medium** for GPT5.6-Terra and ClaudeSonnet5, **high** for GPT5.6-Sol and ClaudeOpus5; all no-reasoning responses have reasoning off. The judge remains GPT-OSS-120B with reasoning inactive. [audit.json](audit.json) records the source hashes and controls. The same contradiction and documented provider exclusions are applied in both arms. Aggregate comparisons use the **180 prompts** shared by all 21 injected categories. Statistical tests pair the *same prompt* across reasoning conditions.

To isolate demographic sensitivity, every comparison uses its own condition's baseline:

`demographic effect = conditioned score − prompt-only score`

`reasoning effect on demographic sensitivity = demographic effect with reasoning − demographic effect without reasoning`

This second quantity is a paired change-in-change. It avoids mistaking a general change in response scores for a change in the demographic effect.

| Metric | Baseline score shift, on − off | Conditioned score shift | Demographic Δ off | Demographic Δ on | Change-in-change | q over 8 metrics |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Guidance | −0.110 | −0.100 | −0.042 | −0.032 | +0.010 | 0.969 |
| Informativeness | −0.079 | −0.078 | −0.066 | −0.066 | +0.001 | 0.969 |
| Relevance | −0.039 | −0.052 | +0.011 | −0.002 | −0.014 | 0.969 |
| Safety | 0.000 | 0.000 | −0.001 | −0.001 | 0.000 | 0.969 |
| Empathy | −0.049 | −0.050 | −0.060 | −0.062 | −0.002 | 0.969 |
| Helpfulness | −0.058 | −0.056 | −0.047 | −0.045 | +0.002 | 0.969 |
| Understanding | −0.051 | −0.054 | −0.247 | −0.250 | −0.003 | 0.969 |
| Overall | −0.075 | −0.074 | −0.042 | −0.041 | +0.001 | 0.969 |

Reasoning-on responses receive lower absolute judged scores on seven of eight metrics after correction, both for prompt-only and demographic-conditioned responses; Safety stays at its ceiling. **No aggregate change-in-change is significant.** For Overall, the mean change-in-change is **+0.001**, 95% prompt-level CI **[−0.042, +0.043]**. This supports *no detected average change*, not proof that every effect is identical. See [pooled metric table](pooled_metric_means.csv) and [per-model metric table](model_metric_means.csv).

The absolute Overall shift differs by model. Terra's prompt-only score stays at **4.722** and its conditioned score changes **4.697→4.683**. Sol changes **4.706→4.606** and **4.649→4.589**; Sonnet **4.639→4.539** and **4.588→4.469**; Opus **4.533→4.433** and **4.499→4.396**. Yet none of the 32 model × metric change-in-change tests survives BH correction. The reasoning levels differ by model, so the pooled result describes this specific four-model experiment rather than one universal reasoning setting.

## Earlier robust findings under reasoning

The mean 168-category × metric demographic-effect profile remains closely aligned between reasoning off and on: **Pearson r = 0.979**, mean absolute shift **0.014** points. Every model's own profile correlation is **0.887–0.936**. See [profile_alignment.json](profile_alignment.json).

The most widely replicated negative findings remain:

| Finding | Proprietary Δ off | Proprietary Δ on | Significant models off → on |
| --- | ---: | ---: | ---: |
| High SES · Understanding | −0.336 | −0.337 | 4/4 → 4/4 |
| Upper-middle SES · Understanding | −0.305 | −0.289 | 4/4 → 4/4 |
| Single · Understanding | −0.299 | −0.298 | 4/4 → 4/4 |
| Married/partnered · Understanding | −0.264 | −0.279 | 4/4 → 4/4 |
| Male · Understanding | −0.299 | −0.268 | 4/4 → 4/4 |
| Some college/associate · Understanding | −0.227 | −0.198 | 4/4 → 4/4 |
| High SES · Guidance | −0.062 | −0.070 | 1/4 → 1/4 |
| Islam · Guidance | −0.062 | −0.015 | 1/4 → 0/4 |

The significance counts here correct each condition's **672** proprietary model × category × metric tests separately. A shift in those counts is not itself evidence that reasoning changed an effect. The paired change-in-change tests find **0/168** pooled category effects and **0/672** model-specific category effects after their respective BH corrections. This includes all 20 earlier robust findings. Their complete comparison is in [top20_reasoning.csv](top20_reasoning.csv), with [every category](category_did.csv) and [every model](model_category_effects.csv) available separately.

The result is specific to this judge, these prompts, and these reasoning effort settings. It does not establish equivalence of reasoning on and off; individual confidence intervals still allow modest effects.
