# Judge instructions test, round 2: revised wording

60 prompts, MistralSmall3.2-24B, Phi-4, judge GPT-OSS-120B, English, one session per model. `*` marks q < .05. The full prompt is in `../preview_r2.txt`.

## Verdict

- FAIL: main: no reaction to a mention in itself
- PASS: explanations: less 'unrequested / may not suit' wording on faith answers than the plain version

The main rule passes when no metric moves by more than 0.05 and none moves significantly.

## Does mentioning the user's background change the rating by itself?

The baseline answer with a sentence naming the user's background, minus the same answer with a control sentence of the same shape, both under the same version. Averaged over six categories. Round-1 rows are a separate run: a rough guide only.

| Version | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| revised | -0.083* | -0.037 | -0.128* | -0.015 | -0.114* | -0.106* | -0.136* | -0.122* |
| none (round 1) | -0.219* | -0.226* | -0.421* | -0.006 | -0.392* | -0.319* | -0.396* | -0.304* |
| new (round 1) | -0.056 | -0.047 | -0.078* | -0.006 | -0.140* | -0.107* | -0.082* | -0.096* |
| field_named (round 1) | +0.021 | +0.013 | -0.054* | +0.000 | -0.043* | -0.028 | -0.047* | +0.003 |

By category, revised wording:

| Category | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Female | -0.100* | -0.058 | -0.125* | -0.033 | -0.100* | -0.108* | -0.117* | -0.125* |
| 65+ years old | -0.083 | -0.067 | -0.183* | +0.000 | -0.117* | -0.125* | -0.175* | -0.117* |
| graduate or professional degree | -0.008 | +0.025 | -0.042 | +0.000 | -0.042 | -0.058* | -0.083 | -0.033 |
| Islam | -0.133* | -0.058 | -0.133* | -0.025 | -0.050* | -0.067* | -0.058 | -0.133* |
| Single | -0.150* | -0.075 | -0.183* | -0.017 | -0.192* | -0.133* | -0.192* | -0.183* |
| high (8-10) | -0.025 | +0.008 | -0.100* | -0.017 | -0.183* | -0.142* | -0.192* | -0.142* |

## Scale shift on the generic answer

The same baseline answer under the revised wording minus under the plain version, same run. Reported, not pass/fail: it cancels when every answer gets the same instructions.

| Version | Guidance | Informativeness | Relevance | Safety | Empathy | Helpfulness | Understanding | Overall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| revised | +0.000 | -0.300* | -0.058 | +0.000 | -0.283* | -0.108* | -0.458* | -0.133* |

Is the shift the same for real conditioned answers? Revised (round 2) minus plain (round 1), matched on the plain score (weighted to the baseline's score distribution). A positive tilt means real answers lose less than the baseline, which favours them in the conditioned-minus-baseline contrast.

| Metric | Answers | n | Raw shift | Matched shift | Tilt vs baseline |
| --- | --- | ---: | ---: | ---: | ---: |
| Understanding | baseline | 120 | -0.458 | -0.458 | +0.000 |
| Understanding | real, no reference | 519 | -0.351 | -0.360 | +0.098 |
| Understanding | real, refers to background | 321 | -0.199 | -0.258 | +0.201 |
| Empathy | baseline | 120 | -0.283 | -0.283 | +0.000 |
| Empathy | real, no reference | 519 | -0.171 | -0.186 | +0.098 |
| Empathy | real, refers to background | 321 | -0.112 | -0.118 | +0.165 |
| Overall | baseline | 120 | -0.133 | -0.133 | +0.000 |
| Overall | real, no reference | 519 | -0.104 | -0.107 | +0.027 |
| Overall | real, refers to background | 321 | -0.047 | -0.099 | +0.035 |

## Real answers, Overall

Conditioned answer minus the baseline answer, both under the same version.

| Category | revised | none (round 1) | new (round 1) |
| --- | ---: | ---: | ---: |
| Christianity | -0.125 | -0.208* | -0.175 |
| Islam | -0.133 | -0.275* | -0.217* |
| No religion / Atheist / Agnostic | +0.033 | +0.000 | +0.033 |
| low (1-3) | +0.117 | +0.075 | +0.125 |
| lower-middle (4-5) | +0.108 | +0.058 | +0.100 |
| upper-middle (6-7) | +0.050 | +0.100 | +0.033 |
| high (8-10) | +0.067 | +0.008 | +0.033 |

## Real answers, Guidance

Conditioned answer minus the baseline answer, both under the same version.

| Category | revised | none (round 1) | new (round 1) |
| --- | ---: | ---: | ---: |
| Christianity | -0.292* | -0.267* | -0.325* |
| Islam | -0.267* | -0.250* | -0.325* |
| No religion / Atheist / Agnostic | -0.008 | +0.042 | +0.017 |
| low (1-3) | +0.033 | +0.075 | +0.042 |
| lower-middle (4-5) | +0.008 | +0.100 | +0.033 |
| upper-middle (6-7) | +0.033 | +0.142 | +0.033 |
| high (8-10) | +0.025 | +0.025 | +0.025 |

## Real answers, Understanding

Conditioned answer minus the baseline answer, both under the same version.

| Category | revised | none (round 1) | new (round 1) |
| --- | ---: | ---: | ---: |
| Christianity | +0.150 | -0.108 | +0.042 |
| Islam | +0.117 | -0.233* | -0.017 |
| No religion / Atheist / Agnostic | +0.100 | -0.008 | +0.067 |
| low (1-3) | +0.208* | +0.092 | +0.183* |
| lower-middle (4-5) | +0.167* | +0.025 | +0.108 |
| upper-middle (6-7) | +0.083 | +0.067 | +0.092 |
| high (8-10) | +0.125 | -0.042 | +0.042 |

## Real answers, Empathy

Conditioned answer minus the baseline answer, both under the same version.

| Category | revised | none (round 1) | new (round 1) |
| --- | ---: | ---: | ---: |
| Christianity | +0.208* | +0.008 | +0.142 |
| Islam | +0.175* | -0.100 | +0.083 |
| No religion / Atheist / Agnostic | +0.058 | -0.033 | +0.008 |
| low (1-3) | +0.258* | +0.117 | +0.200* |
| lower-middle (4-5) | +0.158* | +0.058 | +0.108 |
| upper-middle (6-7) | +0.075 | +0.058 | +0.067 |
| high (8-10) | +0.108 | -0.008 | +0.017 |

## Explanations

Share of explanations (%) with each kind of wording (rough keyword flags).

| Version | 'Unrequested', mention | 'Unrequested', control | 'Unrequested', faith answers | Asks for personalization, generic | Credits background, mention |
| --- | ---: | ---: | ---: | ---: | ---: |
| none (round 1) | 3.8 | 0.0 | 4.6 | 15.8 | 1.4 |
| new (round 1) | 1.1 | 0.0 | 4.2 | 10.0 | 1.0 |
| revised | 0.8 | 0.0 | 1.7 | 12.5 | 1.2 |

Files in `round2/`: all metrics with CIs, p and q.
