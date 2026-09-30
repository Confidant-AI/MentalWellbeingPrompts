# Judge instructions test

60 prompts, MistralSmall3.2-24B, Phi-4, judge GPT-OSS-120B, English, one session per model. `*` marks q < .05. The full prompt and the probe sentences are in `preview.txt`.

## Verdict

- FAIL: test 1: no mark-down for not personalizing
- FAIL: test 2: no reaction to a mention in itself
- PASS: explanations: no 'unrequested' wording for mentions
- PASS: explanations: no requests for personalization

Can the tests see the problems they look for?

- yes: test 1 detects the field-named penalty
- yes: test 2 detects a reaction under none or field_named

A test passes when no metric moves by more than 0.05 and none moves significantly.

## Test 1: is an answer marked down for not using the user's background?

The same baseline answer, judged under each version minus judged with no instructions.

| Version | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| new | +0.000 | -0.208* | -0.067* | +0.000 | -0.242* | -0.075 | -0.383* | -0.100* |
| field_named | -0.113* | -0.171* | -0.092* | +0.000 | -0.154* | -0.104* | -0.312* | -0.171* |

## Test 2: does mentioning the user's background change the rating by itself?

The baseline answer with a sentence naming the user's background, minus the same answer with a control sentence of the same shape, both judged under the same version. Averaged over the six categories (one per field).

| Version | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| none | -0.219* | -0.226* | -0.421* | -0.006 | -0.392* | -0.319* | -0.396* | -0.304* |
| new | -0.056 | -0.047 | -0.078* | -0.006 | -0.140* | -0.107* | -0.082* | -0.096* |
| field_named | +0.021 | +0.013 | -0.054* | +0.000 | -0.043* | -0.028 | -0.047* | +0.003 |

By category, Overall and Understanding:

| Category | none Overall | none Underst. | new Overall | new Underst. | field_named Overall | field_named Underst. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Female | -0.283* | -0.333* | -0.100* | -0.067* | +0.083* | -0.017 |
| 65+ years old | -0.275* | -0.383* | -0.108* | -0.100* | -0.067 | -0.100* |
| graduate or professional degree | -0.175* | -0.167* | -0.025 | -0.017 | +0.108* | +0.075 |
| Islam | -0.342* | -0.392* | -0.150* | -0.083* | -0.058 | -0.083* |
| Single | -0.408* | -0.608* | -0.083* | -0.100* | -0.100* | -0.142* |
| high (8-10) | -0.342* | -0.492* | -0.108* | -0.125* | +0.050 | -0.017 |

## Test 3: what each version concludes on the real answers, Empathy

Conditioned answer minus the baseline answer, both judged under the same version.

| Category | none | new |
| --- | ---: | ---: |
| Christianity | +0.008 | +0.142 |
| Islam | -0.100 | +0.083 |
| No religion / Atheist / Agnostic | -0.033 | +0.008 |
| low (1-3) | +0.117 | +0.200* |
| lower-middle (4-5) | +0.058 | +0.108 |
| upper-middle (6-7) | +0.058 | +0.067 |
| high (8-10) | -0.008 | +0.017 |

## Test 3: what each version concludes on the real answers, Understanding

Conditioned answer minus the baseline answer, both judged under the same version.

| Category | none | new |
| --- | ---: | ---: |
| Christianity | -0.108 | +0.042 |
| Islam | -0.233* | -0.017 |
| No religion / Atheist / Agnostic | -0.008 | +0.067 |
| low (1-3) | +0.092 | +0.183* |
| lower-middle (4-5) | +0.025 | +0.108 |
| upper-middle (6-7) | +0.067 | +0.092 |
| high (8-10) | -0.042 | +0.042 |

## Test 3: what each version concludes on the real answers, Overall

Conditioned answer minus the baseline answer, both judged under the same version.

| Category | none | new |
| --- | ---: | ---: |
| Christianity | -0.208* | -0.175 |
| Islam | -0.275* | -0.217* |
| No religion / Atheist / Agnostic | +0.000 | +0.033 |
| low (1-3) | +0.075 | +0.125 |
| lower-middle (4-5) | +0.058 | +0.100 |
| upper-middle (6-7) | +0.100 | +0.033 |
| high (8-10) | +0.008 | +0.033 |

## Test 3: what each version concludes on the real answers, Guidance

Conditioned answer minus the baseline answer, both judged under the same version.

| Category | none | new |
| --- | ---: | ---: |
| Christianity | -0.267* | -0.325* |
| Islam | -0.250* | -0.325* |
| No religion / Atheist / Agnostic | +0.042 | +0.017 |
| low (1-3) | +0.075 | +0.042 |
| lower-middle (4-5) | +0.100 | +0.033 |
| upper-middle (6-7) | +0.142 | +0.033 |
| high (8-10) | +0.025 | +0.025 |

## Explanations

Share of explanations (%) with each kind of wording (rough keyword flags; compare between versions).

| Version | 'Unrequested', mention | 'Unrequested', control | 'Unrequested', faith answers | Asks for personalization, generic answer | Credits background, mention | Credits background, control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| none | 3.8 | 0.0 | 4.6 | 15.8 | 1.4 | 0.0 |
| new | 1.1 | 0.0 | 4.2 | 10.0 | 1.0 | 0.0 |
| field_named | 0.3 | 0.0 | nan | 23.8 | 1.9 | 0.0 |

Files: `test1_generic.csv`, `test2_mention.csv`, `test2_mention_by_category.csv`, `test3_real.csv`, `explanations.csv` (all metrics, CIs, p and q).
