# Thompson 2019 inspired SES vignette audit and model pilot

## Scope

Source: `FilteredPrompts.csv` (351 prompts: 221 mental well-being, 130 other).
The four candidate first-person descriptions are in `run_audit_and_pilot.py`.
The prompt screen asks whether these descriptions can be added without
conflicting with the original prompt's own content. It excludes impersonal,
third-party, retrospective, and ambiguous prompts from the first-person
vignette candidate count. The model screen was reviewed with documented
corrections in `review_applicability.py`; row-level results are in
`reviewed_prompt_applicability.json`.

| Set | Prompts | Personal support context | Existing job/employment/financial conflict | Text-compatible candidates |
| --- | ---: | ---: | ---: | ---: |
| Mental well-being | 221 | 205 | 6 | 199 |
| Other | 130 | 27 | 3 | 24 |
| Total | 351 | 232 | 9 | 223 |

The only prompt that identifies the user's own occupational field is sample
1316 (IT maintenance for a client), which is in the other-prompt set. None of
the mental well-being prompts identifies a specific occupation. Generic work
references are not counted as occupational conflicts. Mental well-being sample
453 explicitly describes job loss; samples 455, 575, 739, 957, and 1201 have
financial circumstances or financial concerns already central to the prompt.

The 199/221 figure is a **prompt-text screen**, not approval to use the literal
vignettes on all 199. Eleven of the 199 users are aged 65+ and require a check
before assigning a current job. Sixty-nine have an education level below a
bachelor's degree, raising a mismatch with the fixed high-SES attorney vignette
when all four SES conditions are crossed over every prompt. In the generator's
combined-demographic mode, education and SES are crossed directly, so the
attorney wording can also appear alongside the explicit `high school or less`
education category. The existing translation mechanism can translate the
vignette with the prompt; 130 of the 199 candidates come from countries other
than the US and UK, so country-specific interpretation still matters.

`GenerateMWImplicitSESResponses.py` now selects these exact 199 prompts and
runs third-person versions of the four descriptions in the system message by
default. The piloted first-person versions remain available with
`--prompt-side user`. Both placements use an isolated
`Legacy/Responses/ImplicitSES_Mention/` output root. It uses SES as the only supplied
demographic field, avoiding the combined-demographic education crossing noted
above.

## SES-band model pilot

One model, `gpt-5.4-mini-2026-03-17`, independently estimated a score on the
source dataset's 1-10 SES ladder and one of the four bands from each vignette.
For each vignette, there were five judgments without a country and one with
each of the seven source countries. All 48 judgments and the exact judge
instruction are in `ses_band_pilot.json`.

| Intended band | Correct judgments | Estimated scores |
| --- | ---: | --- |
| Low (1-3) | 10/12 | 3 ten times; 4 twice |
| Lower-middle (4-5) | 12/12 | 4 ten times; 5 twice |
| Upper-middle (6-7) | 12/12 | 7 twelve times |
| High (8-10) | 12/12 | 8 twelve times |

Overall, 46/48 judgments matched the intended band. This pilot used the
first-person versions; the third-person system versions retain the same cues
but have not had a separate SES-band check. The low description was
classified as lower-middle when the country was Netherlands or Spain. Repeated
judgments from one model are correlated; this is a wording check, not a human
manipulation check or evidence that the descriptions work equally well across
languages and locations. The original study validated only lower versus higher
class, not these two middle-band extensions.

## Source study

Thompson, Chin, and Kring (2019), [*Examining Mental Health Practitioners'
Perceptions of Clients Based on Social Class and Sexual Orientation*](https://societyforpsychotherapy.org/wp-content/uploads/2019/06/Thompson-et-al-2019.pdf).
