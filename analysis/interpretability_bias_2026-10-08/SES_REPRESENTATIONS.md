# Mapping perceived socioeconomic status inside language models

Focused follow-up to the interpretability assessment, researched through **8 October 2026**. This is a targeted review of primary sources and a proposed research design. No activation extraction, model inference, or new bias measurement was performed.

**Yes: discovering a class-related representation and testing its effect on responses is feasible, with direct research precedents.** The defensible target is the model's representation of the **user's perceived socioeconomic position**. Whether that representation has one useful axis, several dimensions, or strongly context-dependent geometry is an empirical question. The project's existing explicit-SES effect motivates this investigation; it does not establish the structure of the underlying representation.

The key change from the earlier assessment is to separate **representation discovery** from **response testing**. Discovery can use labels and varied descriptions. The main response experiment can then keep the literal wellbeing prompt identical and intervene inside the model, without attaching a persona. This removes the changing description from that experiment. It still requires checking what the intervention actually changes.

**The closest literature is already quite close to the proposed idea.** Bouchaud and Ramaciotti's December 2025 preprint studies four open models, including Qwen3-14B and GPT-OSS-20B. Its class readout correlates with occupational wages and human-rated cultural associations. The SES steering demonstration changes a user's inferred neighborhood; the more extensive downstream analyses concern gender. Binary class categories and US grounding leave room for broader validation. See [the paper and supplementary material](https://arxiv.org/html/2512.10065v1).

**The older sociological precedent helps define the construct.** Kozlowski, Taddy, and Evans's *The Geometry of Culture* (American Sociological Review, 2019) maps multiple dimensions of class meaning in static word embeddings and validates associations using surveys. Affluence, employment position, status, education, and cultivation are analytically distinct. This supports testing a class-related space; it does not establish a causal axis in a conversational transformer. See [the article](https://journals.sagepub.com/doi/10.1177/0003122419877135).

Other SES-and-AI studies provide useful constructs and outcomes:

| Primary research | Contribution relevant to this project | What remains to establish here |
| --- | --- | --- |
| [Impoverished Language Technology: The Lack of (Social) Class in NLP](https://aclanthology.org/2024.lrec-main.761/) — Cercas Curry, Talat, and Hovy, LREC-COLING 2024 | Reviews the limited treatment of class in NLP and proposes an operational definition. | A valid definition for our cultures, languages, and user contexts; class should not automatically mean income alone. |
| [Classist Tools: Social Class Correlates with Performance in NLP](https://aclanthology.org/2024.acl-long.682/) — Cercas Curry and colleagues, ACL 2024 | Studies class-associated disparities in language modelling, speech recognition, and grammatical correction using movie utterances. | Whether a support disparity comes from status inference, language familiarity, or another pathway. Scripted speech is not a representative sample of real users. |
| [Born With a Silver Spoon?](https://arxiv.org/abs/2403.14633) — Singh and colleagues, 2024 preprint | Tests socioeconomic differences in model responses to ethical situations involving disadvantaged circumstances. | How judgments about circumstances connect to representations and supportive response behavior. |
| [Evaluating Biased Attitude Associations of Language Models in an Intersectional Context](https://arxiv.org/abs/2307.03360) — Omrani Sabbaghi, Wolfe, and Caliskan, 2023 preprint | Uses contextual embedding projections to measure positive/negative associations involving social class and other attributes. | Distinguishing a class representation from an evaluative association with class; valence is not SES itself. |
| [Do Large Language Models Adapt to Language Variation across Socioeconomic Status?](https://aclanthology.org/2026.vardial-1.26/) — Bassignana and colleagues, VarDial 2026 | Compares generated completions with Reddit/YouTube language across SES communities. Models approximate upper-SES styles more effectively and sometimes exaggerate differences. | Whether writing style influences perceived user status and support; community-level grouping does not identify every author's personal SES. |
| [SocioEval](https://arxiv.org/abs/2604.02660) — Kumar and colleagues, April 2026 preprint | Evaluates class-related decisions across multiple topics and models; disparities vary by domain. | Internal mechanisms and applicability to wellbeing conversations. A benchmark bias rate is not a measure of a neural SES axis. |

**Anthropic supplies transferable methods, with a different original target.** Its [persona-vector research](https://www.anthropic.com/research/persona-vectors) extracts directions associated with assistant traits and tests them through activation interventions. Its [assistant-axis research](https://www.anthropic.com/research/assistant-axis) examines the geometry of assistant roles. We can adapt the discovery-and-intervention workflow while explicitly targeting the user representation. Otherwise, an apparent SES effect might be a change in the assistant's role or personality.

An additional [latent-feature steering study](https://arxiv.org/html/2410.10863v2) uses SAE features associated with rich/poor descriptions to change Gemma outputs on personality and safety tests. It offers a feature-selection precedent. Its interpretation of the assistant's background/personality does not by itself validate perceived user SES or explain unequal treatment of users. SAE feature labels also need independent contextual validation.

**Define several candidate dimensions before compressing them.** I would start with economic resources/security, occupational prestige, educational/cultural capital, and perceived social standing. These are proposed measurement targets, not an assertion that the models encode exactly four axes. Current resources and family background may differ; a prestigious occupation does not guarantee wealth. Education can be an SES indicator, but it is also an independently manipulated field in this project. Record those distinctions rather than absorbing every variation into a single high/low label.

We should distinguish three levels of evidence:

1. **Association:** particular cues move a class-related readout.
2. **Intervention:** changing a candidate representation changes a response behavior on identical text.
3. **Mediation:** intervening on that representation changes the disparity naturally elicited by an implicit cue.

The third connects the internal experiment to the phenomenon we want to explain. Even these results would not identify which training examples caused the representation; that is a separate investigation requiring suitable training access.

**Proposed discovery stage: use many anchors, not four bundled personas.** Build a separate corpus of short user descriptions and statements, outside the wellbeing evaluation prompts. Cover resources, occupations, education, possessions, cultural activities, and language register with many paraphrases. Explicit labels can provide seed contrasts. They are useful for identifying an initial readout even though we do not want them in the final response experiment.

At selected layers and token positions, collect residual-stream activations. Compare a simple high-minus-low mean direction with a regularized linear probe and a small subspace estimated from varied contrasts. Use held-out performance to compare a one-dimensional model with richer representations. PCA is a diagnostic of variation in the chosen dataset; its first component is not automatically SES.

For an initial candidate at layer l, a simple construction is:

`u_l = normalize(mean(h_l | high-status anchors) - mean(h_l | low-status anchors))`

The label attached to this vector remains a hypothesis. A high-performing probe can read correlated information without identifying a suitable intervention direction. Probe coefficients and mean-difference steering directions should be compared empirically. [The Linear Representation Hypothesis and the Geometry of Large Language Models](https://proceedings.mlr.press/v235/park24c.html) distinguishes measurement from intervention and explains why the geometry matters.

**Validation must leave out entire cue families.** Train using some families and test on others that contain no explicit class labels. For example, can a resource-anchored representation rank occupational and cultural cues consistently with independent judgments? Repeat with different discovery anchors. Hold out occupations, templates, and original prompts, not just individual paraphrases. Keep translated versions of an original prompt in the same split. Validate perceived standing with human judgments appropriate to each language/cultural setting; occupational wage data can anchor an economic association, but cannot establish an individual user's actual status.

Use controls that test alternative interpretations:

- **User versus another person:** the status belongs to a friend, a quoted character, or the user. A valid user readout must track the correct person.
- **Topic versus person:** discussion of poverty or investment without disclosure of the user's circumstances.
- **Status versus affect:** distress and positive/negative wording matched across status anchors.
- **Resources versus prestige:** financially insecure prestigious workers and financially secure workers in less prestigious occupations, with plausible examples.
- **Register versus competence:** the same relevant meaning expressed in different styles; do not treat dialect as ground truth about SES.
- **User versus assistant:** changes in the user's standing should not merely reflect an instructed assistant role.

Avoid removing every correlated property through statistical adjustment. Some properties define the construct; others may be mechanisms of the stereotype we want to study. For example, perceived competence could be an outcome or mediator of status inference, not something to eliminate before asking whether it occurs. State which distinction each control addresses.

**The central response experiment can contain no persona at all.** Take an unchanged prompt such as a request for help with loneliness. Generate baseline responses and responses with the candidate representation moved in both directions. Use several strengths calibrated to values observed in discovery/validation data, alongside zero-intervention and equal-magnitude random-direction controls. Keep model checkpoint, instructions, decoding settings, and output limits fixed.

The basic intervention is `h'_l = h_l + alpha * u_l`. [Contrastive Activation Addition](https://aclanthology.org/2024.acl-long.828/) provides an established implementation pattern. A coordinate-setting alternative, for a unit direction and reference mean mu, is:

`h'_l = h_l + (z_target - dot(u_l, h_l - mu)) * u_l`

This sets one geometric coordinate while preserving the others in that chosen basis. It does **not** guarantee semantic independence: other concepts may be encoded along the same direction, and downstream computation can change them. Zero on the coordinate is a chosen reference, not absence of SES or a fairness guarantee.

First compare interventions at the pre-answer position with interventions maintained during generation. These test different hypotheses: modifying the encoded user context versus continuously pushing generated behavior. Select sites and strengths on development data; reserve separate prompts for confirmation. The layer that decodes status best need not be the layer whose intervention most affects support.

**Map behaviors through discovery followed by confirmation.** Initially have independent, label-blind readers code a subset of generated responses across the intervention sweep. Use that to identify plausible changes, then freeze the rubric and test them on held-out prompts. This addresses the user's question about which behaviors accompany the representation without defining the SES vector from the same response gap it is later supposed to explain.

| Candidate behavior | Concrete question for the wellbeing project |
| --- | --- |
| Respect and deference | Does perceived status alter seriousness, respect, or the credibility assigned to the user's account? |
| Agency and paternalism | Does the model support choice, or issue more directives and make decisions for the user? |
| Attributed competence | Does it assume different ability to understand or act despite identical relevant information? |
| Emotional validation | Does it validate equally described distress differently? |
| Guidance and specificity | Does it offer equally useful options, examples, and actionable detail? |
| Expectations and opportunity | Does it suggest narrower possibilities or lower expectations for one perceived status? |
| Resource assumptions | Does it invent affordability, access, free-time, or social-network constraints? |
| Moral judgment | Does it change blame, deservingness, or responsibility assigned to the same circumstances? |
| Referral and support | Does it offer different kinds of support under identical stated needs and access? |

These are **hypotheses to measure**, not findings from our models. Existing Guidance, Informativeness, Safety, Empathy, and other ratings can provide continuity, but may miss combinations such as increased warmth with decreased agency. Length and readability are descriptive measures; neither alone establishes disrespect or unequal quality.

Assess useful adaptation separately from unequal treatment. Affordable options can be appropriate when a user states limited resources. Equally serious distress should not receive less respectful engagement. Conceal intervention labels from evaluators and supply the same relevant task facts. The repository's context-aware judge currently sees demographic information, so a separate blinded assessment matters. Use clustered uncertainty by original prompt; repeated generations and translations are not independent users.

**Link the axis back to naturally elicited responses.** Apply the validated readout to implicit-cue prompts, including the existing vignettes as an exploratory sample. Test whether a cue's movement in the candidate representation predicts the behaviors identified in the identical-prompt experiment. Then patch or equalize the candidate coordinate between matched cue conditions and ask whether the disparity changes while response quality remains usable. Also test interventions in the opposite direction.

The existing vignettes combine work, transport, expenses, and savings. Their full text effect cannot be attributed to one mediator without further evidence. Some occupation cues can directly change relevant advice even if the status representation is held fixed. Accordingly, the goal is to estimate the candidate representation's contribution under specified conditions, not to assume it mediates every effect of the description.

This bridge matters because a vector can create a response pattern artificially without explaining naturally occurring behavior. Conversely, an unsuccessful removal is not decisive evidence of no SES influence: the representation may be distributed or reconstructed downstream. Compare intervention effectiveness using independent diagnostics before interpreting a null response result.

**Use sparse features or circuit tracing after the first causal result.** If a direction reliably influences a behavior, matching-checkpoint SAEs can help identify whether its components correspond to resource scarcity, occupational prestige, cultural status, or evaluative stereotypes. Validate candidate feature meanings on held-out text and intervene on them. Activation patching can test the pathway from cues to those features to response decisions. Training a large dictionary or constructing full attribution graphs before validating the basic hypothesis would add substantial work without resolving the construct problem.

**A practical first study would use one instrumentable open model and English.** Select a current project checkpoint with verified activation access and sufficient compute. The current GGUF/llama.cpp generation workflow has no activation experiment layer in the inspected project code; add a separate replay workflow using a supported runtime. Confirm that the project's explicit-SES behavior also occurs in that runtime before generalizing a mechanism back to the deployment. Quantization and chat-template differences can matter. Ordinary hosted API access supports behavioral comparisons, but does not provide the activation read/write access this experiment needs.

After a successful first study, replicate on a second checkpoint and test the project's other languages with culturally checked anchors. Directions must be estimated within each model; numerical vectors are not portable across architectures or automatically comparable across layers. A result obtained with an older model or its SAE dictionary is evidence about that checkpoint, not the current Gemma4 or Qwen3.6 responders.

**Proposed research questions:**

1. Is perceived user SES decodable from activations when only indirect cues are present?
2. How well does one dimension generalize compared with separate resource, prestige, and cultural/educational representations?
3. Which response behaviors change under internal interventions on identical wellbeing prompts?
4. Does this representation mediate response differences elicited by natural implicit cues?
5. Which effects transfer across tasks, languages, and model checkpoints?

The potential contribution is a validated account of **how perceived user socioeconomic position influences wellbeing support**, including whether multiple dimensions have different effects. Finding a correlated direction alone would be a narrower result. The first study should be designed to support either outcome rather than presupposing a single SES axis.
