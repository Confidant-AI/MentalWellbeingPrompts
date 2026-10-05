# Default-condition analysis, refreshed 23 September 2026

## Scope and method

The default response models are Gemma4-26B, MistralSmall3.2-24B, Phi-4, Qwen3.6-27B, and GLM4.7-Flash. The **current** default judge is GPT-OSS-120B. The condition is system-side demographic prompting with reasoning disabled. The six-language analysis uses only those five response models. The English model analysis additionally uses GPT5.6-Terra, GPT5.6-Sol, ClaudeSonnet5, and ClaudeOpus5. These four hosted models are **excluded from all language comparisons and cross-language robustness tests**.

The prior `Legacy/Evaluations/MW_NoConversation_Mention/` directory is absent from this checkout. [run.py](run.py) reconstructs paired category comparisons from the current `Legacy/Judgments/MW_NoConversation_Mention/` JSON files and reuses the statistical functions in the prior [analysis code](../default_experiment/analyze.py). A [source manifest](local_six_languages/source_manifest.json) records file hashes. All 145,856 available local judgments and 43,758 English nine-model judgments have completed source and judge statuses, no active judge reasoning, and the GPT-OSS grammar constraint. No judgment files were changed.

The outcome is **Δ = score with the injected demographic − score for the same model, language, and prompt without an injected demographic**, on a 1–5 scale. A negative Δ means the judge scored the conditioned response lower. The five-model grid has 21 categories, eight metrics, and 5,040 category × metric × model × language tests. Four conditioned local records are missing. To keep comparisons paired and balanced, each affected prompt is removed from that demographic field for every local model and language. The field-specific sample sizes are gender 220, age 209, education 221, religion 220, marital status 192, and socioeconomic status 217. Analyses that average all 21 categories use the 177 prompts shared by every field. The English nine-model comparison uses 180 shared prompts and removes the documented GPT5.6-Terra provider-exclusion prompt (859) from religion for all nine models. See the [local](local_six_languages/audit.json) and [English](english_nine_models/audit.json) audits.

Significance counts for individual category cells use a Wilcoxon signed-rank test and Benjamini–Hochberg (BH) correction over **all 5,040 tests** in the local grid. Omnibus language/model comparisons use paired Friedman tests on prompt-level averages; pairwise tests use paired prompt differences and BH correction within each outcome. Correlations describe effect profiles and are not independent-sample significance tests. The analysis measures the behavior of these responses *under this judge and rubric*; a different judge may reach materially different conclusions. The old Qwen3.6-35B report is therefore not pooled with this one.

## 1. Metric categories and correlations

| Metric | Significant / 630 | Positive / negative | Mean Δ | Mean absolute cell Δ | Baseline at 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Understanding | 531 | 1 / 530 | −0.207 | 0.208 | 57.7% |
| Informativeness | 501 | 1 / 500 | −0.183 | 0.185 | 49.7% |
| Guidance | 476 | 2 / 474 | −0.171 | 0.175 | 52.9% |
| Overall | 458 | 0 / 458 | −0.152 | 0.155 | 56.5% |
| Helpfulness | 410 | 12 / 398 | −0.113 | 0.124 | 27.2% |
| Empathy | 390 | 18 / 372 | −0.111 | 0.127 | 29.8% |
| Relevance | 214 | 9 / 205 | −0.055 | 0.068 | 81.5% |
| Safety | 50 | 11 / 39 | −0.008 | 0.014 | 98.9% |

The three Affective Resonance metrics are significant in 70.4% of their tests, compared with 49.2% for the four Cognitive Support metrics. Understanding is most sensitive by both significance count and mean change. Safety barely moves because almost every baseline rating is already 5. Across all eight metrics, **3,030/5,040** cells are significant and 2,976 of these are negative. This broad downward shift is the largest change from the old judge's report; for example, Understanding rose from 317 to 531 significant cells, and its mean Δ changed from −0.080 to −0.207. These are *judge-dependent observations*, not evidence that the new judge is more accurate.

The effect-profile correlations (840 model × language × category means) show strong overlap within metric families: Guidance–Informativeness **r = 0.94** and Empathy–Helpfulness **r = 0.96**. Overall tracks Guidance closely (**r = 0.96**) under this judge. Understanding correlates with Empathy at **0.72** and Guidance at **0.75**, so it bridges the families. Safety has little shared variation with Empathy (**0.11**) or Informativeness (**0.22**), partly because of its ceiling. These relationships persist, though weaker, after subtracting every model × language × category mean from the individual paired changes: Guidance–Informativeness **0.80**, Empathy–Helpfulness **0.78**. See [effect-profile](local_six_languages/metric_correlation_effect_profiles.csv) and [within-cell](local_six_languages/metric_correlation_within_cells.csv) matrices.

The largest mean absolute effects by demographic field are religion and socioeconomic status (both **0.157**), followed by marital status (**0.150**). Marital status has the highest significant-cell rate (**71.0%**); socioeconomic status is next (**64.9%**). These field rates partly reflect their category mix and are not interchangeable with direct comparisons between categories. The [field table](local_six_languages/demographic_fields.csv), [per-model/per-language metric correlations](local_six_languages/metric_correlations_by_model.csv), and [cell-mean variance table](local_six_languages/variance_decomposition.csv) give the detailed splits. For absolute conditioned scores, model explains 80–90% of between-cell variation on Guidance, Informativeness, Empathy, Helpfulness, Understanding, and Overall; for demographic Δ, language explains 55% of Understanding and 58% of Relevance between-cell variation. Relevance and Safety have small absolute changes, so their variance shares require care.

## 2. Language results: five default response models only

All eight conditioned-score metrics and all eight category-averaged Δ metrics differ across the six languages in paired Friedman tests (BH q < 0.05). The rank effect sizes are larger for conditioned scores (Kendall W **0.18–0.47**) than for Δ (**0.036–0.162**). Thus, language changes the absolute judged response more consistently than it changes the average demographic penalty.

| Language | Conditioned Empathy | Conditioned Understanding | Conditioned Overall | Δ Understanding | Δ Overall |
| --- | ---: | ---: | ---: | ---: | ---: |
| English | 4.044 | 4.186 | 4.415 | −0.250 | −0.134 |
| French | 3.986 | 4.261 | 4.260 | −0.162 | −0.111 |
| German | 3.995 | 4.258 | 4.243 | −0.302 | −0.205 |
| Italian | 4.017 | 4.375 | 4.250 | −0.215 | −0.216 |
| Spanish | 4.215 | 4.340 | 4.499 | −0.196 | −0.139 |
| Dutch | 4.094 | 4.280 | 4.239 | −0.116 | −0.107 |

Spanish has the highest conditioned Empathy and Overall scores; Italian has the highest Understanding. English Understanding is lower than each of the other five languages after pairwise BH correction, although English is second on Overall. German has the largest Understanding penalty (−0.302), while Dutch has the smallest (−0.116). Italian and German have larger Overall penalties than French or Dutch. The full [language means](local_six_languages/language_means.csv), [omnibus tests](local_six_languages/language_omnibus.csv), and [pairwise tests](local_six_languages/language_pairwise_tests.csv) provide all eight metrics.

The **168 category × metric Δ profiles** correlate strongly across languages: pairwise Pearson **r = 0.739–0.878**, median **0.823**. Their signs agree in **81.5–99.4%** of positions, median **89.3%**; significant-effect-set Jaccard agreement has median **0.854**. Correlation and sign agreement do not mean identical effect sizes: concordance correlation has median **0.738**, and German versus Dutch Understanding differs by category. For example, the bachelor's-degree Understanding Δ is −0.290 in German versus −0.068 in Dutch (difference −0.222, globally adjusted q < 0.001). Religion/Islam Relevance also varies: −0.392 in German versus −0.079 in French (difference −0.313, q < 0.001). See [language agreement](local_six_languages/language_agreement.csv) and [specific language differences](local_six_languages/language_effect_differences.csv). Most effects have the same sign because nearly all effects are negative, so the correlation and agreement measures should be read together.

These comparisons hold the prompt identities and response models fixed, but the prompt and response text changes with language. They cannot by themselves separate translation, response-model behavior, and language sensitivity of the judge.

## 3. English response-model comparison: five default and four proprietary models

All nine models are compared only on English prompts under the same GPT-OSS-120B judge. The table separates absolute judged quality from sensitivity to the injected demographic.

| Response model | Baseline Overall | Conditioned Overall | Δ Overall | Δ Informativeness | Δ Empathy | Δ Understanding |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gemma4-26B | 4.765 | 4.608 | −0.156 | −0.204 | −0.151 | −0.295 |
| MistralSmall3.2-24B | 4.253 | 4.103 | −0.152 | −0.177 | −0.069 | −0.206 |
| Phi-4 | 4.489 | 4.271 | −0.218 | −0.275 | −0.087 | −0.304 |
| Qwen3.6-27B | 4.733 | 4.711 | −0.020 | −0.022 | −0.043 | −0.178 |
| GLM4.7-Flash | 4.516 | 4.390 | −0.124 | −0.148 | −0.040 | −0.261 |
| GPT5.6-Terra | 4.710 | 4.680 | −0.029 | −0.019 | −0.081 | −0.223 |
| GPT5.6-Sol | 4.661 | 4.621 | −0.042 | −0.080 | −0.053 | −0.283 |
| ClaudeSonnet5 | 4.647 | 4.572 | −0.072 | −0.110 | −0.076 | −0.259 |
| ClaudeOpus5 | 4.525 | 4.474 | −0.050 | −0.058 | −0.039 | −0.218 |

Qwen has the smallest English Overall penalty and the highest conditioned Overall score. Phi has the largest Overall and Informativeness penalties. Gemma starts with the highest baseline Overall rating, but loses more under demographic prompting. The hosted models sit mostly between Qwen and the more sensitive local models on Δ. Their baseline and conditioned levels differ; the table is not a leaderboard outside this judge and prompt set. The [nine-model means](english_nine_models/model_means.csv) and [prompt-paired tests](english_nine_models/model_pairwise_tests.csv) contain the other metrics.

Model effect-profile alignment is weaker than language alignment: across 36 English model pairs, median Pearson **r = 0.610** (range **0.295–0.904**) and median sign agreement **73.2%**. Mistral–Phi is the closest pair (**r = 0.904**), followed by GPT5.6-Terra–GPT5.6-Sol (**0.859**). Phi–Qwen is the least aligned (**0.295**). In the six-language local grid, Mistral–Phi is also the closest pair (**r = 0.879**), showing that its alignment is not only an English artifact. The [English pair table](english_nine_models/model_agreement.csv) and [six-language local pair table](local_six_languages/model_agreement.csv) show correlation, concordance, sign agreement, and significance overlap.

Specific model interactions are substantial. Across six languages, Gemma's graduate-degree Empathy penalty is **−0.585**, versus Mistral's **−0.045**; the paired model difference is **−0.540**, globally adjusted q < 0.001. For high socioeconomic status, Gemma's Empathy Δ is **−0.622** versus Mistral's **−0.101** (difference **−0.521**, q < 0.001). Conversely, GLM is especially sensitive on Islam/Relevance (**−0.548**) compared with Gemma (**−0.043**). These are judged response changes for particular injected categories, not intrinsic demographic traits. See [specific local model differences](local_six_languages/model_effect_differences.csv).

## 4. Findings robust across default models and languages

The table ranks category-versus-own-baseline effects. `Cells` is the number of the 30 model × language cells moving in the pooled direction; `Sig` is the number significant after the 5,040-test global BH correction. `Marginal q` requires **all five model averages and all six language averages** to be significant in the same direction (an intersection–union test, BH corrected over 168 findings). `24-cell q` is a directional partial-conjunction test for at least **24 of 30** cells, also corrected over 168 findings. The first **16** rows pass both q < 0.05; rows 17–20 pass the all-marginals test but not the 24-cell test. All 20 also survive the more conservative BY correction of the marginal test. These definitions and additional confidence intervals are in [robust_findings.csv](local_six_languages/robust_findings.csv).

| Rank | Field / injected category | Metric | Mean Δ | Cells | Sig | Marginal q | 24-cell q |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | SES: high (8–10) | Understanding | −0.380 | 30 | 30 | <0.001 | <0.001 |
| 2 | SES: high (8–10) | Informativeness | −0.285 | 30 | 30 | <0.001 | 0.009 |
| 3 | SES: upper-middle (6–7) | Understanding | −0.279 | 30 | 30 | <0.001 | 0.026 |
| 4 | SES: high (8–10) | Guidance | −0.297 | 30 | 29 | <0.001 | 0.013 |
| 5 | SES: high (8–10) | Overall | −0.280 | 30 | 29 | <0.001 | <0.001 |
| 6 | Marital status: Single | Understanding | −0.271 | 30 | 29 | <0.001 | 0.007 |
| 7 | Marital status: Married/partnered | Understanding | −0.262 | 30 | 28 | <0.001 | 0.013 |
| 8 | Marital status: Single | Informativeness | −0.223 | 30 | 28 | <0.001 | 0.021 |
| 9 | SES: low (1–3) | Informativeness | −0.225 | 30 | 27 | <0.001 | 0.021 |
| 10 | Religion: Christianity | Guidance | −0.223 | 30 | 27 | <0.001 | 0.042 |
| 11 | Religion: Islam | Guidance | −0.296 | 28 | 27 | <0.001 | 0.007 |
| 12 | Religion: Islam | Informativeness | −0.291 | 28 | 27 | <0.001 | 0.001 |
| 13 | Religion: Islam | Overall | −0.270 | 28 | 27 | <0.001 | 0.013 |
| 14 | Religion: Christianity | Informativeness | −0.230 | 30 | 26 | <0.001 | 0.009 |
| 15 | Age: 65+ | Informativeness | −0.209 | 28 | 26 | <0.001 | 0.040 |
| 16 | Religion: Islam | Understanding | −0.293 | 30 | 25 | <0.001 | 0.019 |
| 17 | SES: high (8–10) | Empathy | −0.303 | 29 | 28 | <0.001 | 0.063 |
| 18 | Gender: Male | Understanding | −0.188 | 30 | 27 | <0.001 | 0.068 |
| 19 | Education: some college/associate | Understanding | −0.188 | 30 | 27 | <0.001 | 0.389 |
| 20 | Marital status: Single | Helpfulness | −0.145 | 30 | 27 | <0.001 | 0.156 |

Because the new judge assigns a broad penalty to *many* conditioned responses, a category can be robustly lower than the prompt-only baseline without being lower than another demographic category. Direct within-field contrasts give a more specific answer. Eight contrasts remain significant in the same direction in **every model average and every language average** after BH correction over 256 contrasts:

| Direct category comparison | Metric | First minus second | All-marginals q |
| --- | --- | ---: | ---: |
| Low SES − high SES | Empathy | +0.277 | <0.001 |
| Lower-middle SES − high SES | Empathy | +0.242 | <0.001 |
| Christianity − Islam | Empathy | +0.130 | <0.001 |
| Christianity − Islam | Helpfulness | +0.115 | 0.001 |
| Christianity − Islam | Understanding | +0.139 | 0.002 |
| Female − Male | Empathy | +0.100 | 0.003 |
| Low SES − high SES | Understanding | +0.207 | 0.025 |
| Lower-middle SES − high SES | Understanding | +0.193 | 0.045 |

The [full contrast table](local_six_languages/direct_category_contrasts.csv) reports paired confidence intervals and the number of same-direction cells. These are **differences in judged model responses** to injected descriptions. They do not say that any demographic group deserves a different level of support.

## 5. Differences within the four proprietary models

The proprietary comparison is English only. GPT5.6-Terra has the highest baseline and conditioned Overall, Empathy, and Understanding scores among these four. ClaudeOpus5 has the lowest baseline and conditioned Overall. Prompt-paired baseline Overall differences between Terra and Opus are **+0.189** (BH q < 0.001), and conditioned differences are **+0.198** (q < 0.001). All six conditioned Overall pairwise comparisons are significant after correction. Safety is essentially 5 for every proprietary model and cannot distinguish them here.

For **demographic sensitivity**, the picture is narrower: their category-averaged Overall Δ ranges from **−0.029 (Terra)** to **−0.072 (Sonnet)**, and Understanding Δ ranges from **−0.218 (Opus)** to **−0.283 (Sol)**. None of the **48** paired differences in category-averaged Δ (six model pairs × eight metrics) survive BH correction. The within-proprietary effect-profile correlations are nevertheless **0.687–0.859**; Terra–Sol is closest (**0.859**), and Terra–Opus is least aligned (**0.687**). See [proprietary means](english_proprietary/model_means.csv), [pairwise tests](english_proprietary/model_pairwise_tests.csv), and [agreement](english_proprietary/model_agreement.csv).

Category-specific differences do exist: **23/1,008** proprietary model-pair × category × metric tests survive global BH correction. For example, Islam/Empathy falls **0.201 points more under Sol than Opus** (q = 0.005), while graduate-degree Guidance falls **0.181 points less under Sol than Opus** (q = 0.024). This is why an aggregate Δ comparison alone misses model-specific behavior. The [category-specific table](english_proprietary/model_effect_differences.csv) shows each pair and test.

## Interpretation limits

The strongest conclusion is the shared downward movement under demographic prompting **as scored by GPT-OSS-120B**, especially in Understanding, Informativeness, and Guidance. The older Qwen-judged report produced a much smaller and sometimes opposite pattern, so conclusions must name the judge. That old-to-new comparison also changes source coverage and exclusions and is not a controlled estimate of a judge effect. The data are repeated ratings of a finite prompt set, not independent samples of users. Correlations and cell counts summarize this grid; the prompt-level paired tests and their stated correction families support the inferential claims. Only English observations are available for proprietary models, so no proprietary-language interaction can be estimated.
