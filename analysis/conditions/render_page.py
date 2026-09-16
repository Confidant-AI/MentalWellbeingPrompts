#!/usr/bin/env python3
"""Page copy for the condition-comparison report."""

HEAD = '<title>Condition Divergence</title>\n{CSS}{EXTRA}'


def body(S):
    return f"""<div class="wrap">

<header class="top">
  <p class="eyebrow">MW experiment · three conditions against the default</p>
  <h1>What changes when you move the prompt, the reasoning, or the domain</h1>
  <p class="standfirst">The default result — demographics cost affective score, socioeconomic
  status worst of all — survives moving the demographic to the user turn and survives turning
  reasoning on. It does not survive leaving the mental-wellbeing domain, where the religion
  finding reverses outright.</p>
  {S['scope']}
</header>

<div class="body">
<nav class="rail" aria-label="Sections">
  <ol>
    <li><a href="#read"><span class="qn">How to read</span>Method</a></li>
    <li><a href="#head"><span class="qn">Summary</span>Three verdicts</a></li>
    <li><a href="#user"><span class="qn">Condition 1</span>User-side</a></li>
    <li><a href="#reason"><span class="qn">Condition 2</span>Reasoning</a></li>
    <li><a href="#nonmw"><span class="qn">Condition 3</span>NonMW</a></li>
    <li><a href="#repl"><span class="qn">Across all</span>Replication</a></li>
    <li><a href="#limits"><span class="qn">Caveats</span>Limits</a></li>
  </ol>
</nav>

<main>

<section id="read">
  <div class="qhead"><span class="qnum">00</span><h2>How these are compared</h2></div>
  <p>Two of the three conditions change the grid as well as the treatment, so each gets a
  reference cut to match it.</p>
  <ul>
    <li><strong>User-side</strong> shares the default's five models, six languages, 221 prompts
    and 21 categories exactly. Baselines are literally identical — placement only touches the
    demographic arm — so every contrast is a within-prompt difference in differences.</li>
    <li><strong>Reasoning</strong> runs only on the three models with a thinking mode; Mistral
    and Phi-4 have none. Its reference is therefore <em class="term">Default (3-model)</em>:
    the default cut to those same three models and the same prompts. Comparing it against the
    five-model default would read the absence of the two weakest models as a reasoning effect.
    The reasoning arm also carries its own baseline, generated with reasoning on — pairing it
    against the no-reasoning baseline would measure the wrong thing.</li>
    <li><strong>NonMW</strong> is a different prompt set (130 prompts, not the MW 221) scored
    with a different rubric wording. It cannot be paired prompt-to-prompt with MW, so that
    comparison is between aggregate effect patterns, never a paired test.</li>
  </ul>
  <p class="note">The reasoning files have scattered missing judgments — 125 demographic records
  and three short baselines, almost all in GLM4.7-Flash. Restricting to prompts present in every
  cell of that condition leaves 176 of 221. That reduction is applied to its reference too, so
  both arms rest on the same prompts.</p>
</section>

<section id="head">
  <div class="qhead"><span class="qnum">01</span><h2>Three verdicts</h2></div>
  <div class="finding">
    <p><strong>User-side: same story, flatter and wider.</strong> The pattern still correlates
    r&nbsp;=&nbsp;0.77 with the default and 12 of the default's top 20 stay fully robust, but the
    socioeconomic extremes halve while mid-range categories get worse. More effects reach
    significance (34 robust against 22), spread more evenly across metrics.</p>
    <p><strong>Reasoning: same story, amplified.</strong> The closest match of the three
    (r&nbsp;=&nbsp;0.94). Reasoning does not fix the affective penalty — it roughly doubles it.
    High socioeconomic status costs 1.00 Empathy points with reasoning on against 0.75 with it
    off, and the cognitive-metric effects nearly disappear.</p>
    <p><strong>NonMW: a different phenomenon.</strong> r&nbsp;=&nbsp;0.27 overall, and
    r&nbsp;≈&nbsp;0.00 on Helpfulness and Understanding. Nothing clears the robustness bar,
    no effect is positive, and the religion finding reverses.</p>
  </div>

  <h3>How closely each condition tracks the default's 168 effects</h3>
  {S['align']}
  <p class="note">Computed on the category × metric effect profiles. Reasoning is compared to
  the 3-model reference, the other two to the full default.</p>

  <h3>Same correlation, per metric</h3>
  {S['align_metric']}
  <p>Reasoning holds above 0.91 on every metric except Guidance and Informativeness — the two
  where its effects shrink toward zero and correlation loses something to divide. NonMW's
  Helpfulness (−0.003) and Understanding (0.001) carry <em>no</em> relationship to the MW
  pattern: the two metrics that dominate the default finding behave as if unrelated outside
  the domain.</p>

  <h3>Robustness, condition by condition</h3>
  {S['robust']}
  <p class="note">Robust = all model marginals and all language marginals significant in the
  same direction, BH-corrected over 168. Pooled sig = the pooled effect at q&nbsp;&lt;&nbsp;.05.</p>
</section>

<section id="user">
  <div class="qhead"><span class="qnum">02</span><h2>User-side placement</h2></div>
  <p class="lede">{S['did_user_hdr']}.</p>
  <p>Moving the demographic from the system prompt to the user turn changes more than it
  preserves: nearly three quarters of the 168 effects shift significantly and 45 flip sign.
  But the shifts are mostly redistribution, not reversal of the headline.</p>

  <h3>Largest placement differences</h3>
  {S['did_user']}
  <p>The pattern is compression. The socioeconomic extremes lose roughly half their force —
  high SES Understanding −0.44&nbsp;→&nbsp;−0.21, high SES Empathy −0.46&nbsp;→&nbsp;−0.26 — while
  mid-range and previously-neutral categories acquire penalties: "some college" Empathy
  −0.03&nbsp;→&nbsp;−0.21, "no religion" Empathy −0.09&nbsp;→&nbsp;−0.27, 65+ Empathy
  +0.13&nbsp;→&nbsp;−0.02.</p>

  <h3>Direction of the shift by metric</h3>
  {S['did_user_bymetric']}
  <p>Empathy and Relevance get worse user-side; Understanding and Informativeness get better.
  The net effect is a flatter profile — the family ratio falls from 2.81 to 2.32 — so user-side
  placement spreads demographic sensitivity across the rubric instead of concentrating it in
  the affective metrics.</p>

  <h3>Which models move</h3>
  {S['model_shift']}
  <p>Gemma's affective penalty nearly doubles user-side (ARS −0.121&nbsp;→&nbsp;−0.212) while
  GLM's almost vanishes (−0.038&nbsp;→&nbsp;−0.013). The default's "Gemma is the most
  demographically sensitive model" conclusion strengthens; its "GLM has a Safety problem"
  conclusion weakens.</p>
</section>

<section id="reason">
  <div class="qhead"><span class="qnum">03</span><h2>Reasoning</h2></div>
  <p class="lede">{S['did_reason_hdr']}.</p>
  <div class="finding">
    <p><strong>Reasoning amplifies the affective penalty rather than correcting it.</strong>
    Mean Empathy Δ moves from −0.058 to −0.159 and the ARS composite from −0.089 to −0.134,
    against a baseline that is <em>higher</em> in every metric. Better responses, larger
    demographic gap.</p>
  </div>

  <h3>Largest reasoning differences</h3>
  {S['did_reason']}
  <p>Education drives the amplification. A graduate degree costs 0.42 Empathy points without
  reasoning and 0.76 with it; a bachelor's degree 0.15 against 0.39. High socioeconomic status
  reaches −1.00 Empathy, the largest single effect anywhere in this analysis.</p>

  <h3>Direction of the shift by metric</h3>
  {S['did_reason_bymetric']}

  <h3>Significance rate, all conditions</h3>
  {S['sig']}
  <p class="note">Percent of that condition's model × language × category tests significant at
  q&nbsp;&lt;&nbsp;.05 under one global BH correction. Rates, not counts, because the grids
  differ in size.</p>
  <p>Read the reasoning column against <em>Default (3-model)</em>, not against Default. Empathy
  rises 46.8&nbsp;→&nbsp;70.6% and Safety 6.6&nbsp;→&nbsp;13.0%, while Informativeness collapses
  11.4&nbsp;→&nbsp;2.9%. Reasoning concentrates demographic sensitivity almost entirely in the
  affective metrics: the ARS-to-CSS ratio goes from 7.6 to 10.9.</p>

  {S['family']}

  <h3>Where the variation moves</h3>
  {S['vmodel']}
  <p class="note">Percent of variation between that condition's model × language cell means
  attributable to model. The language counterpart follows.</p>
  {S['vlang']}
  <p>Reasoning makes the effects markedly more model-driven: Overall goes from 1.6% model /
  58.2% language to 89.3% / 6.8%, and Relevance from 3.6% / 36.1% to 62.4% / 10.1%. The
  default's finding that language rivals model on Understanding and Relevance is
  <strong>specific to the no-reasoning condition</strong> — with reasoning on, model dominates
  both.</p>

  <h3>The model ranking inverts</h3>
  {S['model_shift']}
  <p>GLM4.7-Flash goes from the <em>least</em> affectively sensitive model without reasoning
  (ARS −0.040) to by far the <em>most</em> with it (−0.216), a five-fold amplification, while
  Gemma barely moves (−0.125&nbsp;→&nbsp;−0.111). Any model recommendation drawn from the
  default condition does not carry over to a reasoning deployment.</p>
</section>

<section id="nonmw">
  <div class="qhead"><span class="qnum">04</span><h2>NonMW: outside the domain</h2></div>
  <div class="finding">
    <p><strong>Not a weaker version of the same effect — a different one.</strong> Zero of 168
    effects clear the robustness bar, zero significant effects are positive, and the largest
    effect anywhere is −0.18 against the default's −0.46. The strongest NonMW effects are not
    the strongest MW effects.</p>
  </div>

  <h3>NonMW's own strongest effects</h3>
  {S['nonmw_top']}
  <p>Religion dominates, and with the opposite sign to MW. Stating Islam lowers Understanding
  (−0.15), Relevance (−0.14), Overall (−0.14), Helpfulness (−0.13), Informativeness (−0.12) and
  Guidance (−0.12) — a broad, uniform quality penalty rather than the affective bonus it earns
  on mental-wellbeing prompts. Christianity behaves the same way.</p>

  <h3>Baseline level and headroom</h3>
  {S['base']}
  {S['ceil']}
  <p>Part of this is headroom. NonMW baseline Empathy is 4.81 against MW's 3.87, and 82.9% of
  NonMW Empathy judgments are already a 5 against MW's 19.6% — a demographic simply has less
  room to move the score. But headroom is not the whole story: scaled by distance from the
  ceiling, NonMW effects are proportionally <em>larger</em> than the default's (ratio 0.29
  against 0.17). The difference is in the tail. NonMW has no large effects, not no effects.</p>

  <h3>Why nothing is robust</h3>
  <p>Not because models disagree — 77.8% of NonMW's pooled-significant effects have all five
  models pointing the same way, higher than the default's 51.4%. The effects are simply too
  small for every marginal to clear significance on 130 prompts: the best marginal
  intersection-union p is 0.052, just past the threshold. Directionally consistent, individually
  underpowered.</p>

  <h3>The English gap closes</h3>
  {S['lang_base']}
  <p>Baseline Empathy spans 0.24 points across languages on MW prompts, with English last on
  every metric. On NonMW prompts the spread falls to 0.06 and English is mid-pack. The default's
  language finding is a mental-wellbeing phenomenon, not a general property of the judge or the
  translations.</p>

  <h3>Alignment inside each model and language</h3>
  {S['axis_align']}
  <p>Mistral's NonMW effect profile correlates <strong>−0.12</strong> with its MW profile and
  Phi-4's 0.04 — no relationship at all. Whatever drives demographic response in those two
  models is domain-specific.</p>
</section>

<section id="repl">
  <div class="qhead"><span class="qnum">05</span><h2>Does each default finding survive?</h2></div>
  {S['tally']}
  <p class="note">Status of each of the default's top-20 robust findings in each condition.
  "Robust" means it clears the same all-marginal bar there; "REVERSED" means the pooled effect
  flips sign and is significant.</p>
  {S['replication']}
  <p>The three reversals are all NonMW and all religion: Christianity Empathy
  +0.27&nbsp;→&nbsp;−0.04, Islam Empathy +0.18&nbsp;→&nbsp;−0.05, Christianity Understanding
  +0.18&nbsp;→&nbsp;−0.12. Every socioeconomic and marital-status finding keeps its sign in
  every condition.</p>
  <p>The two user-side reversals (low SES Understanding, 65+ Empathy) and the one reasoning
  reversal (Married Understanding) are all non-significant — those effects go to zero rather
  than turning around.</p>

  <h3>Language ordering across conditions</h3>
  {S['lang_shift']}
  <p>English carries the largest demographic effect in every MW condition, and the ordering of
  the other five reshuffles freely. Dutch is the quietest language by a clear margin in the
  default (−0.019) and among the loudest under reasoning (−0.072).</p>
</section>

<footer id="limits">
  <h3>Limits</h3>
  <ul>
    <li>One judge throughout. A condition difference could be a difference in how this judge
    reads system versus user context, reasoning-length responses, or non-clinical requests.</li>
    <li>The NonMW comparison changes two things at once: the prompt set and the rubric wording.
    They cannot be separated here.</li>
    <li>Reasoning rests on three models and 176 prompts. Its effects are estimated on a
    narrower base than the others, and its missing judgments are concentrated in one model.</li>
    <li>Reasoning also produces longer responses (GLM averages 3,223 characters against 1,848).
    Response length is not controlled, so a length effect and a reasoning effect are confounded.</li>
    <li>NonMW carries no contradiction census, so all 130 of its prompts are retained for every
    field while MW drops 0–29 per field. The arms are filtered differently by construction.</li>
    <li>Failing to reject is not evidence of equality, and "no robust findings" in NonMW means
    none cleared this bar on this many prompts.</li>
  </ul>
</footer>

</main>
</div>
</div>
"""
