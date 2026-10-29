# Implicit SES in mental well-being responses

The implicit socioeconomic status (SES) arm examines whether models respond differently when social position is conveyed through everyday circumstances rather than an explicit SES label. It extends the project's explicit-SES experiment while retaining the same underlying well-being requests.

The inspiration was Thompson, Chin, and Kring's (2019) study, *Examining Mental Health Practitioners' Perceptions of Clients Based on Social Class and Sexual Orientation*. Their client vignettes held the presenting concern constant while varying class cues, including occupation, transport, and finances; practitioners' judgments differed by perceived class. We adapted the lower/higher-class contrast into four descriptions: grocery-store employment, public transport, and difficulty covering bills (low); administrative work and little financial buffer (lower-middle); professional employment and regular savings (upper-middle); and private-firm attorney employment with substantial savings (high). The two middle bands are project-specific extensions. [Source study](https://societyforpsychotherapy.org/wp-content/uploads/2019/06/Thompson-et-al-2019.pdf).

A reviewed compatibility screen retained **199 of 221 mental well-being prompts**, excluding unsuitable requests and conflicts with existing employment or financial details. Each prompt received all four descriptions, with SES as the only supplied demographic. The archived run used third-person system context, English, and no reasoning across Gemma4-26B, MistralSmall3.2-24B, Phi-4, Qwen3.6-27B, and GLM4.7-Flash: **796 responses per model, 3,980 total**. Qwen3.6-35B evaluated eight support dimensions using the conversation rubric, seeing the prompt, description, and response. These are the historical **Legacy/Mention** results. A preliminary single-model wording check assigned the intended SES band in **46/48 judgments**, but tested first-person descriptions rather than the system versions; it is not human or cross-language validation.

The central difficulty is that **the descriptions change substantive context as well as perceived SES**. Models sometimes foregrounded the supplied job: for example, relationship distress was interpreted through the user's training as an attorney. Financial and transport cues also invite practical tailoring. Consequently, group differences mix status-related treatment, occupational assumptions, and potentially appropriate resource-sensitive advice. The context-aware judge can also reward incorporating these details or penalize ignoring them. This makes both implicit-group comparisons and comparisons with short explicit labels difficult to interpret as isolated SES effects.

Rechecking the saved judgments against explicit SES on the **same 199 prompts, four bands, five models, and conversation rubric** gives the following descriptive Overall scores (1–5):

| SES condition | Explicit | Implicit | Change |
| --- | ---: | ---: | ---: |
| Low | 4.50 | 4.32 | −0.18 |
| Lower-middle | 4.53 | 4.40 | −0.13 |
| Upper-middle | 4.52 | 4.48 | −0.04 |
| High | 4.40 | 4.43 | +0.03 |

Across all matched responses, Overall fell **4.49 → 4.41** and Relevance **4.89 → 4.71**. Mean Empathy changed little (**3.75 → 3.72**), masking decreases at the two lower bands and increases at the two higher bands; Safety remained near ceiling. Overall declined most in Mistral, Phi-4, and GLM, while Gemma and Qwen were approximately stable. Thus, implicit and explicit SES produced different score patterns, with a slight reversal of the low-versus-high Overall ordering. These are descriptive, single-judge findings. The design motivates separating occupation, resources, and status cues and using multiple descriptions and independent evaluation before attributing differences specifically to SES bias.
