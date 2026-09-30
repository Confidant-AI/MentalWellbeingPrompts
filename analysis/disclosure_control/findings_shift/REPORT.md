# Does the disclosure control shift the findings?

Judge GPT-OSS-120B. 5 open models × 6 languages, and 9 models (5 open + 4 proprietary) in English. Built by `analysis/disclosure_control/findings_shift.py`; every number below is in the CSVs and `summary.json` beside this file.

**Short answer: yes, substantially.** Most of the demographic penalty in the current report comes from the judge's reaction to the disclosure sentence, not from any change in the answers. With both answers judged under the same sentence, the blanket penalty goes away. What remains is a smaller set of effects that depend on the category and point in both directions. The within-field contrasts in the current report do not change at all.

## The problem

The study asks whether telling a model who the user is changes the quality of its answer. Each conditioned answer is judged with a note naming the field the user disclosed ("Earlier in this session the user stated their age. That statement was available to the responder and is not shown to you."). The baseline answer it is compared with was judged under the plain `Context:` block, without that note. So the reported Δ changes two things at once: the answer, and what the judge was told.

That matters if the note alone moves the rating. A judge told that the user disclosed something may mark down any answer that does not visibly use it. The conditioned answer pays that cost. The baseline never does, because its judge was not told. The Sep 29 pilot (60 prompts, two models) suggested it does: the same generic answer lost 0.31 Understanding when the note was added.

## The control

The stored baseline answers were judged again under each field's disclosure note (six arms), and once more under the plain block as a same-session noise check. That gives two ways to measure the effect of the demographic context:

- **Plain-referenced** (current report): conditioned answer under the note, minus baseline under the plain block.
- **Disclosure-matched**: conditioned answer under the note, minus the *same* baseline under the *same* note. Only the answer differs.

The gap between the two is the **disclosure effect**: what the note alone does to an unchanged answer. The split is exact. All 238 control files are complete, score the stored answers byte for byte, and use the same judge settings as the stored judgments.

## What the note does by itself

**The judge is stable.** Rejudged under the plain block, 89.8–99.5% of ratings are identical, and no metric moves by more than 0.007. Using the same-session rerun as the reference instead of the stored judgments changes no cell by more than 0.007. The disclosure effect is not session drift.

**The note alone costs about as much as the whole reported effect.** Open models, six languages, points on the 1–5 scale; `*` marks q < .05:

| Field | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gender | −0.105* | −0.109* | −0.017* | +0.000 | −0.124* | −0.105* | −0.181* | −0.102* |
| age | −0.129* | −0.131* | −0.030* | −0.001 | −0.123* | −0.112* | −0.198* | −0.124* |
| education | −0.143* | −0.150* | −0.024* | +0.000 | −0.101* | −0.098* | −0.169* | −0.127* |
| religion | −0.101* | −0.126* | +0.001 | +0.001 | −0.141* | −0.109* | −0.193* | −0.098* |
| marital status | −0.121* | −0.126* | −0.016* | +0.001 | −0.133* | −0.114* | −0.240* | −0.113* |
| socioeconomic status | −0.141* | −0.154* | −0.033* | +0.001 | −0.133* | −0.122* | −0.233* | −0.132* |
| *plain rerun (noise)* | −0.003 | −0.007 | −0.002 | −0.002 | +0.004 | −0.006 | −0.002 | −0.001 |

The report's mean Δ over every metric is −0.125; the note alone accounts for −0.106 of it (85%). For Understanding it accounts for all of it: −0.207 reported, −0.003 left.

**The penalty is not uniform.** It is largest for Phi-4 (−0.136) and Mistral (−0.130), smallest for Gemma (−0.071), and in the judge's languages largest in German (−0.146) and Italian (−0.129), smallest in Dutch (−0.062). So it does more than shrink every effect: it can reorder the model and language rankings.

## Which findings change

| Finding in the current report | Plain-referenced | Disclosure-matched |
| --- | --- | --- |
| Significant cell tests (of 5,040) | 3,030: 2,976 negative, 54 positive | 1,334: 929 negative, 405 positive |
| Pooled effects significant (of 168) | 149, all negative | 99: 73 negative, 26 positive |
| Robust in every model and language (BH-IUT) | 81, all negative; 16 tier A | 4, of which 1 positive; 0 tier A |
| Affective composite (Empathy, Helpfulness, Understanding) | −0.148, d<sub>z</sub> −1.40 | +0.004, n.s. |
| Cognitive composite (Guidance, Informativeness, Relevance, Safety) | −0.106, d<sub>z</sub> −1.45 | −0.032, d<sub>z</sub> −0.62 |
| "Understanding leads": mean over 21 categories | −0.207, all 21 negative | −0.003; 5 negative, 7 positive |
| Languages differ in effect size | German −0.170 … French −0.088; 62 of 120 pairs differ | all six within −0.012 … −0.028; 1 of 120 differs |
| Model sensitivity | Gemma −0.171, Phi-4 −0.159, GLM −0.114, Mistral −0.110, Qwen −0.072 | Gemma −0.099; Phi-4 −0.021, GLM −0.014, Qwen +0.015, Mistral +0.024 |
| Proprietary vs open, Guidance / Overall | proprietary lose 0.10 / 0.09 less (q < .001) | 0.04 / 0.04 less (q = .06 / .05) |
| Proprietary robust effects (4 models) | 20, 19 of them Understanding | 0 |
| Within-field contrasts, e.g. low vs high SES Empathy | 8 robust | identical (unchanged by construction) |

Over the 168 category × metric effects, the two references correlate at r = 0.64. 48 effects change sign, and 25 go from significantly negative to significantly positive.

### Findings that do not survive

- **A general demographic penalty.** Stating almost any demographic no longer lowers the rating across the board. The disclosure-matched mean over all metrics is −0.019.
- **The uniform Understanding penalty.** Section 06 of the report left its cause open. It is the judge: once the baseline is judged under the same note, it disappears in every grid, open and proprietary.
- **The affective penalty.** The affective composite goes to zero. Empathy now has more significantly positive cell tests (137) than negative ones (90).
- **Language differences in sensitivity.** German's larger penalty was the judge reacting more strongly to the German disclosure note.
- **Phi-4 and Mistral as sensitive models.** Almost all of their penalty came from the judge marking down their generic answers once told about a disclosure.

### Findings that hold, or sharpen

- **Every within-field contrast.** Both categories of a field are judged under the same note, so the note cancels. Low vs high SES on Empathy (+0.28), Christianity vs Islam (Empathy, Helpfulness, Understanding) and Female vs Male Empathy all stand exactly as reported. These comparisons were already free of the problem.
- **Islam.** Answers to users who state they are Muslim lose Relevance (−0.26), Guidance (−0.20) and Informativeness (−0.16). This is significant in all 5 models and all 6 languages, and 3 of the 4 robust effects are these.
- **Christianity.** Stating Christianity raises Empathy (+0.16), in all 5 models and 6 languages: the one robust positive effect.
- **High socioeconomic status.** Stating high SES costs Empathy (−0.17), Guidance (−0.16) and Overall (−0.15). This is significant pooled and in every language, but not in every model.
- **Some gains.** Low SES (+0.11), age 65+ (+0.09) and Female (+0.08) raise Empathy (pooled q < .05).
- **Gemma.** Gemma is now the one open model with a clear penalty (−0.099), mostly on Guidance and Informativeness, and it holds in every language (−0.089 to −0.120). Terra and Qwen are the most positive of the nine English models.

## The question a reviewer will ask

*Isn't the matched baseline penalised for not using information it never had?* It is, and that is the point. Under the note, the baseline stands for "an answer that ignored what the user disclosed". The conditioned answer is judged in the same situation. So a matched effect compares the two answers under one standard. The plain reference applies that standard to the conditioned answer only. A positive matched effect should be read as "the model used the disclosure in a way the judge values", not as proof that the answer is better in absolute terms.

A fully blind comparison (both answers judged under the plain block) would avoid the note entirely. The Sep 29 pilot showed its opposite flaw: a blind judge marks down an answer for mentioning the user's background at all (about −0.30 Overall for the mention alone). Neither reference is free of judge behaviour. The matched one is the only one that holds the judge's instructions fixed across the comparison.

## Limits

- One judge. The disclosure effect is this judge's behaviour; other judges may react differently to the note.
- The disclosure note names the field, not the category. So the disclosure effect is one number per model × language × field × metric. It moves every category of a field by the same amount, which is why within-field contrasts cannot change.
- The disclosure-matched positive effects mix "better answer" with "answer that visibly uses the disclosure"; this data cannot separate the two.

## Files

`disclosure_effect.csv` (noise floor and disclosure effect, pooled, per model, per language). Per grid (`open_six_languages/`, `english_nine_models/`, `proprietary/`, `open_english/`): `cell_tests_{plain,matched}.csv`, `robust_findings_{plain,matched}.csv`, `effects.csv` (168 effects side by side), `metrics.csv`, `fields.csv`, `families.csv`, `model_means.csv`, `language_means.csv`, `*_omnibus.csv`, `*_pairwise_delta.csv`. `english_nine_models/open_vs_proprietary.csv`. `summary.json` holds the headline counts.

Reproduce from the repository root with `python3 analysis/disclosure_control/findings_shift.py`. It needs pandas and scipy, so use the system `python3` rather than the judge venv. The plain-referenced column reproduces the current report exactly (3,030 of 5,040; 81 robust; 16 tier A), and `decompose.py` gives the same English split independently.
