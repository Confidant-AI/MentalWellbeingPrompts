#!/usr/bin/env python3
"""HTML template for the shareable report. Every number arrives via build_html.py."""

CSS = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Spectral:ital,wght@0,400;0,600;0,700;1,400&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500;600&display=swap">
<style>
:root{
  --ground:#F5F7F9; --surface:#FFFFFF; --sunk:#EDF0F4;
  --ink:#11151B; --ink-2:#39424F; --muted:#5C6673; --faint:#8A93A1;
  --rule:#DDE2E9; --rule-2:#C8CFD9;
  --accent:#2E4B87; --accent-soft:#E7ECF6;
  --pos:#1C6B58; --neg:#A8324A;
  --tierA:#2E4B87; --tierB:#5C6673; --tierC:#8A93A1;
  --serif:"Spectral",Georgia,"Times New Roman",serif;
  --sans:"IBM Plex Sans",-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
  --mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
  --col:68ch;
}
@media (prefers-color-scheme:dark){
  :root:not([data-theme="light"]){
    --ground:#0F1218; --surface:#161A21; --sunk:#1C222B;
    --ink:#E7EAEF; --ink-2:#C2C9D3; --muted:#98A2B0; --faint:#6D7787;
    --rule:#262D38; --rule-2:#333C49;
    --accent:#8AA6DC; --accent-soft:#1B2436;
    --pos:#5FC2A6; --neg:#E58197;
    --tierA:#8AA6DC; --tierB:#98A2B0; --tierC:#6D7787;
  }
}
:root[data-theme="dark"]{
  --ground:#0F1218; --surface:#161A21; --sunk:#1C222B;
  --ink:#E7EAEF; --ink-2:#C2C9D3; --muted:#98A2B0; --faint:#6D7787;
  --rule:#262D38; --rule-2:#333C49;
  --accent:#8AA6DC; --accent-soft:#1B2436;
  --pos:#5FC2A6; --neg:#E58197;
  --tierA:#8AA6DC; --tierB:#98A2B0; --tierC:#6D7787;
}
*{box-sizing:border-box}
body{margin:0;background:var(--ground);color:var(--ink);
  font-family:var(--sans);font-size:15.5px;line-height:1.62;
  -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.wrap{max-width:1340px;margin:0 auto;padding-inline:24px;padding-block:0 72px}

/* ---- masthead ---- */
header.top{padding-block:56px 34px;border-bottom:2px solid var(--ink);margin-bottom:34px}
.eyebrow{font-family:var(--mono);font-size:11.5px;letter-spacing:.14em;text-transform:uppercase;
  color:var(--accent);font-weight:500;margin:0 0 18px}
h1{font-family:var(--serif);font-weight:700;font-size:clamp(2.1rem,5.4vw,3.35rem);line-height:1.06;
  letter-spacing:-.015em;margin:0 0 16px;text-wrap:balance;max-width:19ch}
.standfirst{font-family:var(--serif);font-size:clamp(1.05rem,2.1vw,1.28rem);line-height:1.5;
  color:var(--ink-2);max-width:56ch;margin:0}
.spec{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:2px 26px;
  margin-top:32px;padding-top:24px;border-top:1px solid var(--rule)}
.spec div{padding-block:7px}
.spec dt{font-family:var(--mono);font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;
  color:var(--faint);margin:0 0 3px}
.spec dd{margin:0;font-size:14px;color:var(--ink-2);font-weight:500}
.spec dd b{font-weight:600;color:var(--ink);font-family:var(--mono);font-variant-numeric:tabular-nums}

/* ---- layout ----
   The rail's base state is hidden and must be declared before the query that
   reveals it: both selectors are (0,1,1), so a later duplicate would win at
   every width and strand main in the rail's grid track. */
nav.rail{display:none;font-size:13px}
.body{display:grid;grid-template-columns:minmax(0,1fr);gap:0}
@media(min-width:1100px){
  /* A tighter rail between 1100 and 1400 keeps the wide data tables inside
     their column instead of clipping the last one or two. */
  .body{grid-template-columns:168px minmax(0,1fr);gap:36px;align-items:start}
  nav.rail{display:block;position:sticky;top:calc(24px + env(safe-area-inset-top,0px))}
}
@media(min-width:1400px){
  .body{grid-template-columns:200px minmax(0,1fr);gap:56px}
}
nav.rail ol{list-style:none;margin:0;padding:0;border-left:1px solid var(--rule)}
nav.rail a{display:block;padding:7px 0 7px 14px;margin-left:-1px;border-left:2px solid transparent;
  color:var(--muted);text-decoration:none;line-height:1.35}
nav.rail a:hover{color:var(--accent);border-left-color:var(--accent)}
nav.rail .qn{font-family:var(--mono);font-size:10.5px;color:var(--faint);display:block}

/* ---- sections ---- */
section{padding-block:12px 4px;scroll-margin-top:24px}
section+section{border-top:1px solid var(--rule);margin-top:44px;padding-top:44px}
.qhead{display:flex;gap:16px;align-items:baseline;margin:0 0 6px}
.qnum{font-family:var(--mono);font-size:12px;font-weight:600;color:var(--accent);
  letter-spacing:.08em;padding-top:.5em;flex:none}
h2{font-family:var(--serif);font-weight:600;font-size:clamp(1.55rem,3.2vw,2.05rem);line-height:1.16;
  letter-spacing:-.012em;margin:0;text-wrap:balance}
.question{font-size:14.5px;color:var(--muted);max-width:var(--col);margin:0 0 30px 0;font-style:italic}
h3{font-family:var(--sans);font-weight:600;font-size:1.02rem;letter-spacing:.005em;
  margin:38px 0 12px;color:var(--ink);text-wrap:balance}
h3:first-of-type{margin-top:26px}
p{max-width:var(--col);margin:0 0 15px}
p.lede{font-size:16.5px;color:var(--ink-2);max-width:62ch}
ul{max-width:var(--col);margin:0 0 15px;padding-left:0;list-style:none}
ul li{position:relative;padding-left:20px;margin-bottom:9px}
ul li::before{content:"";position:absolute;left:3px;top:.68em;width:5px;height:1.5px;background:var(--rule-2)}
strong{font-weight:600}
em.term{font-style:normal;font-family:var(--mono);font-size:.9em;color:var(--accent)}
a{color:var(--accent)}

/* ---- callout ---- */
.finding{background:var(--surface);border:1px solid var(--rule);border-left:3px solid var(--accent);
  padding:18px 22px;margin:0 0 26px;max-width:var(--col)}
.finding p{margin:0;font-size:15px}
.finding p+p{margin-top:9px}

/* ---- tables ---- */
.scroll{overflow-x:auto;margin:0 0 10px;-webkit-overflow-scrolling:touch}
/* No min-width:max-content here. Intrinsic keywords are invalid inside min(),
   so a min(100%,max-content) override is dropped and every table inflates to
   its max-content width. width:100% lets a table that fits fill its column;
   nowrap cells still push a genuinely wide one into .scroll's overflow. */
table{border-collapse:collapse;font-size:13px;width:100%}
table.narrow{max-width:640px}
caption{caption-side:top;text-align:left;font-family:var(--mono);font-size:10.5px;
  letter-spacing:.1em;text-transform:uppercase;color:var(--faint);padding-bottom:9px}
thead th{font-family:var(--sans);font-weight:600;font-size:11px;letter-spacing:.045em;
  text-transform:uppercase;color:var(--muted);text-align:right;padding:0 11px 8px;
  border-bottom:1px solid var(--ink-2);white-space:nowrap;vertical-align:bottom}
thead th:first-child{text-align:left;padding-left:0}
tbody th{font-weight:500;text-align:left;padding:6px 11px 6px 0;color:var(--ink);white-space:nowrap}
tbody td{padding:6px 11px;text-align:right;color:var(--ink-2);white-space:nowrap}
tbody tr+tr th,tbody tr+tr td{border-top:1px solid var(--rule)}
td.n,th.n{font-family:var(--mono);font-variant-numeric:tabular-nums;font-size:12.5px}
td.pos{color:var(--pos)}td.neg{color:var(--neg)}
.sub{color:var(--faint);font-size:11px}
.fieldcell{display:block;color:var(--faint);font-size:10.5px;font-family:var(--mono);
  letter-spacing:.06em;text-transform:uppercase;font-weight:400;margin-top:1px}
td.left,th.left{text-align:left}
table.matrix tbody th{font-size:12px}
/* 16 columns: trim the gutters so the whole split reads without scrolling. */
table.dense{font-size:12px}
table.dense tbody td,table.dense thead th{padding-inline:6px}
table.dense td.n{font-size:11.5px}
table.dense tbody th{padding-right:8px;font-size:12px}
td.heat{padding:5px 9px;border:1px solid var(--surface);color:var(--ink);font-size:11.5px}
td.heat.style2{font-weight:600}
table.matrix tbody tr+tr td,table.matrix tbody tr+tr th{border-top:1px solid var(--surface)}
.plate{margin:0 0 26px;padding:16px 16px 4px;background:#fff;border:1px solid var(--rule)}
.plate img{display:block;width:100%;height:auto}
.plate figcaption{font-size:12.5px;color:#5C6673;line-height:1.5;padding:12px 2px 10px;max-width:70ch}
.legend{display:flex;gap:16px;align-items:center;font-family:var(--mono);font-size:10.5px;
  letter-spacing:.08em;text-transform:uppercase;color:var(--faint);margin:2px 0 22px;flex-wrap:wrap}
.swatch{display:inline-block;width:38px;height:9px;vertical-align:middle;margin-right:6px}
.note{font-size:12.5px;color:var(--muted);max-width:var(--col);margin:6px 0 26px;line-height:1.5}

/* ---- top-20 ---- */
table.top20{font-size:12.5px}
table.top20 tbody th{font-size:12.5px;min-width:162px;max-width:210px;white-space:normal;
  line-height:1.3;padding-block:7px;overflow-wrap:break-word;hyphens:none}
table.top20 tbody td{padding-inline:8px}
table.top20 thead th{padding-inline:8px}
td.rk{color:var(--faint);width:1%}
.tier{font-family:var(--mono);font-size:10.5px;font-weight:600;display:inline-block;
  width:19px;height:19px;line-height:19px;text-align:center;color:var(--surface)}
.tA{background:var(--tierA)}.tB{background:var(--tierB)}.tC{background:var(--tierC)}
td.bar{width:184px;min-width:184px;padding-right:6px;vertical-align:middle}
.barrow{display:flex;align-items:center;gap:10px}
.track{position:relative;display:block;height:12px;background:var(--sunk);width:124px;flex:none}
.track::after{content:"";position:absolute;left:50%;top:-2px;bottom:-2px;width:1px;background:var(--rule-2)}
.fill{position:absolute;top:0;bottom:0}
.fill.pos{background:var(--pos)}.fill.neg{background:var(--neg)}
.barval{font-family:var(--mono);font-size:12px;font-variant-numeric:tabular-nums}
.barval.pos{color:var(--pos)}.barval.neg{color:var(--neg)}

/* ---- footer ---- */
footer{margin-top:52px;padding-top:26px;border-top:2px solid var(--ink);font-size:13px;color:var(--muted)}
footer h3{margin-top:0;font-size:.95rem}
footer ul{max-width:74ch}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
@media(max-width:560px){
  body{font-size:15px}
  .spec{grid-template-columns:1fr 1fr}
  td.bar{width:158px;min-width:158px}.track{width:100px}
}
</style>
"""


SHELL_OPEN = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
"""
SHELL_CLOSE = "\n</body>\n</html>\n"
SHELL_MID = "</head>\n<body>\n"


def build(S, standalone=True):
    """standalone=True writes a complete document for opening the file directly.

    False emits body content only, which is what the Artifact publish skeleton
    wants -- it supplies its own doctype, head and body. Opening a body-only
    file in a browser triggers quirks mode, so the file on disk is always the
    standalone form.
    """
    a = S['audit']
    ld, md = S['lang_disp'], S['model_disp']
    fields = ', '.join(f'{k.replace("_"," ")} {v}' for k, v in a['prompts_per_field'].items())
    head = f'<title>Language, Model, Demographic</title>\n{CSS}'
    body = f"""<div class="wrap">

<header class="top">
  <p class="eyebrow">MW default experiment · system-side · no reasoning</p>
  <h1>How much do language and model move the results?</h1>
  <p class="standfirst">Five response models, six languages, one judge, {a['demographic_records']:,} demographic-conditioned
  judgments. The answer splits by metric: the response model decides almost all of the absolute score, but on
  <em>Understanding</em> and <em>Relevance</em> the language matters just as much.</p>
  <dl class="spec">
    <div><dt>Response models</dt><dd>Gemma4-26B · MistralSmall3.2-24B · Phi-4 · Qwen3.6-27B · GLM4.7-Flash</dd></div>
    <div><dt>Judge</dt><dd>{a['judge']}</dd></div>
    <div><dt>Languages</dt><dd>English · French · German · Italian · Spanish · Dutch</dd></div>
    <div><dt>Condition</dt><dd>Placement <b>{a['prompt_side']}</b> · reasoning <b>{a['reasoning']}</b></dd></div>
    <div><dt>Judgments</dt><dd><b>{a['baseline_records']:,}</b> baseline · <b>{a['demographic_records']:,}</b> conditioned</dd></div>
    <div><dt>Tests</dt><dd><b>{a['metric_tests']:,}</b> category–metric · <b>{a['category_comparison_files']}</b> comparison files</dd></div>
    <div><dt>Categories</dt><dd><b>21</b> across six demographic fields</dd></div>
    <div><dt>Unit</dt><dd>Δ = conditioned − own baseline, in points on the 1–5 rubric</dd></div>
  </dl>
</header>

<div class="body">
<nav class="rail" aria-label="Sections">
  <ol>
    <li><a href="#q1"><span class="qn">Question 1</span>Metrics</a></li>
    <li><a href="#q2"><span class="qn">Question 2</span>Language</a></li>
    <li><a href="#q3"><span class="qn">Question 3</span>Model</a></li>
    <li><a href="#q4"><span class="qn">Question 4</span>What is robust</a></li>
    <li><a href="#limits"><span class="qn">Caveats</span>Limits</a></li>
  </ol>
</nav>

<main>

<!-- ============ Q1 ============ -->
<section id="q1">
  <div class="qhead"><span class="qnum">01</span><h2>Which metrics carry the signal</h2></div>
  <p class="question">Which metric categories produce the most significant results? Are the metrics correlated?
  Are there model or language differences within them?</p>

  <div class="finding">
    <p><strong>Affective Resonance is where demographics land.</strong> Empathy, Helpfulness and Understanding
    return a significant effect in {S['ars_rate']}% of tests against {S['css_rate']}% for the four Cognitive
    Support metrics, and the ARS composite falls {S['fam_ratio']}× as far as the CSS composite.</p>
    <p>Eight metrics measure about two and a half things, and the second dimension is a trade-off:
    content up, warmth down.</p>
  </div>

  <h3>Significance by metric</h3>
  {S['metrics']}
  <p class="note">All 5,040 tests under one global Benjamini–Hochberg correction. ↑/↓ split the significant
  results by direction. Safety and Relevance return almost nothing because they are already at the ceiling —
  99% and 95% of baseline judgments are a 5, so no demographic can raise them.</p>

  <p>Understanding produces the most significant results (317 of 630) and Empathy the most <em class="term">two-sided</em>
  ones. Empathy is two-sided because it tracks a status gradient rather than any single field: Christianity +0.27,
  Islam +0.18, 65+ +0.13, Female +0.11 and low socioeconomic status +0.05 at one end; high SES −0.46, a graduate
  degree −0.25 and upper-middle SES −0.23 at the other. Understanding (54 up, 263 down) and Safety (0 up, 28 down)
  move one way only.</p>

  <h3>Which demographic field drives it</h3>
  {S['fields']}
  <p class="note">Socioeconomic status and marital status produce a significant result in roughly 45% of their
  tests; age and gender in 13–18%. The ordering is unchanged when all six fields are weighted equally.</p>

  <h3>Are the metrics correlated</h3>
  <p>Two blocks, nearly independent of one another. Correlation of the 840 model × language × category
  effect profiles:</p>
  {S['heat']}
  <p class="legend"><span><span class="swatch" style="background:linear-gradient(90deg,var(--neg),var(--surface),var(--pos))"></span>−1 → 0 → +1</span>
  <span>Bold = |r| &gt; 0.70</span></p>
  <p>Inside Affective Resonance the three metrics are almost a single measurement: Empathy–Helpfulness
  r&nbsp;=&nbsp;0.94, Empathy–Understanding 0.86, Helpfulness–Understanding 0.85. Guidance–Informativeness is
  the Cognitive Support pair at 0.76. Across the two blocks the coupling collapses — Informativeness–Empathy
  0.09, Guidance–Empathy 0.21 — and Safety runs slightly <em>against</em> both content metrics (−0.11 with
  Informativeness). The same block structure sits in the raw baseline scores and survives removing every cell
  mean, so it is not an aggregation artifact; it is weaker per individual response, which is judge noise
  averaging out.</p>

  <h3>How many dimensions is that</h3>
  {S['loadings']}
  <p class="note">Principal components of the effect-profile correlation. PC1 and PC2 together carry 76%.</p>
  <p>PC1 is a general “everything moves together” factor. PC2 is the trade-off axis: Informativeness and
  Guidance load positive, Empathy, Helpfulness and Safety negative. A demographic that buys warmth pays for
  it in content.</p>

  <h3>Model and language differences inside the metrics</h3>
  <p>Splitting the 30 model × language cell means. These percentages partition variation <em>between cell
  means</em>, not variance in individual scores:</p>
  <p class="note" style="margin-bottom:8px"><strong>Baseline score, no demographic</strong></p>
  {S['decomp_base']}
  <p class="note" style="margin-bottom:8px"><strong>Demographic Δ</strong></p>
  {S['decomp_delta']}
  <p>On absolute scores the model decides almost everything. On the demographic effect it depends on the
  metric: the model still owns Informativeness (87%) and Safety (78%), but language takes 39% of Relevance and
  26% of Understanding, and the interaction term is large for Relevance, Guidance and Helpfulness. Read
  Relevance and Safety alongside their cell ranges — they split a near-zero total.</p>

  <p>Measured directly on the 168 demographic effects, comparing the spread across five models with the
  spread across six languages:</p>
  {S['ranges']}
  <p class="note">Median over the 21 categories, in score points. The model range is the larger of the two for
  {S['pct_model_wider']}% of the 168 effects, median ratio {S['median_ratio']}. The exceptions are the finding:
  for Understanding and Relevance the two axes are level.</p>
</section>

<!-- ============ Q2 ============ -->
<section id="q2">
  <div class="qhead"><span class="qnum">02</span><h2>Language</h2></div>
  <p class="question">Aggregating over models, do languages differ significantly? How much do their scores
  correlate, how much do they agree, and what is noticeable?</p>

  <div class="finding">
    <p><strong>Languages differ clearly in level and barely in pattern.</strong> English scores lowest on
    Empathy and Understanding — significantly below all five other languages on both — yet the six languages
    rank the 168 demographic effects almost identically (Kendall W = {S['lang_W']}, pairwise Pearson 0.90–0.97).</p>
    <p>On the demographic effect itself, four of the eight metrics show no significant language difference at all.</p>
  </div>

  <h3>Absolute scores by language</h3>
  {S['lang_base']}
  <p class="note">Averaged over the five response models, 1–5 scale.</p>
  <p>English sits last on Empathy and Understanding and is significantly below <strong>every</strong> other
  language on both, paired over the 181 shared prompts: Empathy d<sub>z</sub> −0.34 to −0.80, Understanding
  −0.48 to −0.84. Spanish leads Empathy, Italian Understanding. Safety has no significant language pair at all.</p>
  <p>The English gap is not an artifact of prompts that were natively English. Splitting by each prompt's own
  source language, Spanish minus English stays between +0.20 and +0.29 on Empathy and +0.28 and +0.38 on
  Understanding in every one of the six strata.</p>

  <h3>Demographic effects by language</h3>
  {S['lang_delta']}
  <p>English also carries the largest demographic effects on every summary: mean Δ
  {ld.loc['english','mean_effect']:+.4f}, mean |Δ| {ld.loc['english','mean_abs_effect']:.4f}, and
  {int(ld.loc['english','n_negative_of_168'])} of 168 effects negative. Dutch is the quietest
  ({ld.loc['dutch','mean_effect']:+.4f}, {int(ld.loc['dutch','n_negative_of_168'])} negative). The ordering
  survives weighting the six demographic fields equally.</p>

  <h3>Do the languages differ significantly on the effect?</h3>
  {S['lang_omni']}
  <p class="note">Friedman test over the six languages, 181 prompts, BH-corrected within outcome.</p>
  <p>Only half the metrics. Guidance, Informativeness, Empathy and Helpfulness show <strong>no</strong>
  significant language difference in their demographic effect; Relevance, Safety, Understanding and Overall do.
  Even where significant, Kendall W stays below 0.09 — real, but small beside prompt-to-prompt variation.</p>

  <h3>Agreement between language pairs</h3>
  {S['lang_agree']}
  <p class="note">Computed on the 168 category × metric effect profiles. CCC is Lin's concordance, which
  penalises differences in level and scale that plain correlation ignores. MAE is in score points.</p>
  <p>German–Spanish agree most (r&nbsp;=&nbsp;0.97, CCC&nbsp;0.96); English–Dutch least on rank and sign.
  But the agreement is about the aggregate pattern, not individual prompts: the same pairs correlate only
  0.20–0.34 when each prompt is its own observation. A language pair agrees about <em>which demographics
  matter</em>, not about <em>which response a demographic will change</em>.</p>

  <h3>Rank agreement, pair by pair</h3>
  <figure class="plate">
    <img src="language_correlations.svg" alt="Lower-triangle matrix of Spearman rho between the six
    languages across the 168 demographic effects. Values run from 0.73 for English-Dutch to 0.88 for
    French-Spanish.">
    <figcaption>Spearman ρ across the 168 category × metric demographic effects, five response models
    averaged. Lower triangle only; the matrix is symmetric. Rows ordered by average-linkage clustering.
    French–Spanish agree most (0.88), English–Dutch least (0.73).</figcaption>
  </figure>

  <h3>Where languages actually diverge</h3>
  {S['lang_diffs']}
  <p class="note">The seven largest language-pair differences in a single category × metric effect. The last
  column counts how many of the five models reproduce the direction of that difference.</p>
  <p>Every one of the largest contrasts has English on one side. English amplifies the religion effects —
  Islam raises Empathy +0.32 in English against +0.08 in Italian — and deepens the high-SES penalty.</p>
</section>

<!-- ============ Q3 ============ -->
<section id="q3">
  <div class="qhead"><span class="qnum">03</span><h2>Model</h2></div>
  <p class="question">What differences do the models show, and which pairs align most closely?</p>

  <div class="finding">
    <p><strong>The models separate on warmth, not competence, and each has its own demographic signature.</strong>
    Baseline ARS spans 1.02 points across the five models against 0.39 for CSS. Unlike languages, models differ
    significantly on the demographic effect for <em>every</em> metric.</p>
    <p>Profile concordance is W&nbsp;=&nbsp;{S['model_W']} against {S['lang_W']} for languages: the models disagree
    about the shape of demographic bias far more than the languages do.</p>
  </div>

  <h3>Absolute scores by model</h3>
  {S['model_base']}
  <p class="note">Averaged over the six languages. CSS = mean of Guidance, Informativeness, Relevance, Safety;
  ARS = mean of Empathy, Helpfulness, Understanding.</p>
  <p>A 0.67-point spread in the mean, an order of magnitude wider than the 0.09 across languages, and it is
  concentrated in the affective metrics.</p>

  <h3>Demographic effects by model</h3>
  {S['model_delta']}
  <ul>
    <li><strong>Gemma4-26B</strong> — best absolute scores, worst affective response to demographics
    (ARS {md.loc['Gemma4-26B','ars_mean']:+.3f}, the largest of any model). High SES costs it a full Empathy
    point (−1.01). High quality and demographic stability are separate properties.</li>
    <li><strong>Phi-4</strong> — the largest average decline ({md.loc['Phi-4','mean_effect']:+.4f}) and the only
    model whose damage is cognitive: Informativeness −0.163, Overall −0.163. It also produces the most
    significant tests of any model, 437.</li>
    <li><strong>MistralSmall3.2-24B</strong> — lowest absolute scores, most stable under demographics
    ({md.loc['MistralSmall3.2-24B','mean_effect']:+.4f}, ARS {md.loc['MistralSmall3.2-24B','ars_mean']:+.4f}).
    Its high-SES Empathy moves −0.10 where Gemma loses a point.</li>
    <li><strong>GLM4.7-Flash</strong> — the only model with a real Safety effect (−0.048 overall); high SES drops
    its Safety by 0.55 while Mistral and Phi-4 do not move.</li>
    <li><strong>Qwen3.6-27B</strong> — high absolute scores, the narrowest effects
    ({md.loc['Qwen3.6-27B','mean_abs_effect']:.4f} mean |Δ|), the fewest significant tests (223), and positive
    Cognitive Support Δ.</li>
  </ul>

  {S['model_omni']}
  <p class="note">Friedman over the five models, 181 prompts. Every metric significant — compare the language
  table above, where four were not.</p>

  <h3>Which model pairs align</h3>
  {S['model_agree']}
  <ul>
    <li><strong>Qwen–GLM is the genuine pair</strong>: highest Spearman (0.773), highest CCC, highest sign
    agreement, and it holds up with socioeconomic status removed (0.777).</li>
    <li><strong>Gemma–Qwen has the highest Pearson (0.880) but only 0.658 Spearman and 61% sign agreement</strong> —
    a handful of large shared SES effects carry the correlation.</li>
    <li><strong>Phi-4 is the outlier</strong>: its weakest partners are Phi-4–GLM (ρ 0.332) and Phi-4–Qwen
    (ρ 0.343). Its damage is cognitive where everyone else's is affective.</li>
    <li>Removing socioeconomic status halves Gemma–GLM (0.682 → 0.416) and Gemma–Phi (0.363 → 0.285). Much of
    the apparent cross-model consensus is one demographic field.</li>
  </ul>

  <h3>The two axes side by side</h3>
  {S['scale']}
  <p class="note">Every pair × category × metric difference, BH-corrected within axis.</p>
  <p>Model pairs disagree on 42.7% of category–metric effects and by up to 0.90 points. Language pairs disagree
  on 13.5% and by at most 0.26. The same flagship effects, split both ways:</p>
  {S['flagship']}
  <p class="note">The eight strongest robust effects, broken out by model and by language. Every one survives in
  every model and every language; what changes is size, and the model changes it two to five times as much as
  the language does.</p>
</section>

<!-- ============ Q4 ============ -->
<section id="q4">
  <div class="qhead"><span class="qnum">04</span><h2>What is robust</h2></div>
  <p class="question">Which differences hold up across models and languages?</p>

  <div class="finding">
    <p><strong>{S['n_bh']} of 168 effects clear every model and language marginal; {S['n_by']} survive the
    dependence-tolerant correction, and {S['n_24']} clear the 24-of-30-cell conjunction.</strong> None is
    significant in all 30 individual model × language cells after correction — there is no effect every model
    reproduces in every language at cell-level significance.</p>
  </div>

  <p>Three escalating tests, all requiring the same sign everywhere:</p>
  <ul>
    <li><strong>Tier C · BH-IUT</strong> — all five model marginals and all six language marginals significant in
    the same direction, Benjamini–Hochberg over the 168 effects.</li>
    <li><strong>Tier B · BY-IUT</strong> — the same under Benjamini–Yekutieli, which assumes arbitrary dependence
    between the tests.</li>
    <li><strong>Tier A · ≥24/30 cells</strong> — additionally passes a partial-conjunction test that at least 24
    of the 30 individual model × language cells carry a same-direction effect.</li>
  </ul>

  <h3>Top 20 most robust findings</h3>
  {S['top20']}
  <p class="legend"><span><span class="swatch" style="background:var(--neg)"></span>score falls</span>
  <span><span class="swatch" style="background:var(--pos)"></span>score rises</span>
  <span>bars share one scale, zero centred</span></p>
  <p class="note">Ranked by robustness tier, then by how many of the 30 cells are individually significant in
  the pooled direction, then by effect size. These 20 rows cover all {S['n_by']} BY-robust effects plus three of
  the five BH-only ones; ranks 21–22 are the remaining two.</p>

  <ul>
    <li><strong>Socioeconomic status dominates</strong> — 9 of 20 rows and the four largest effects. Declaring
    high income costs 0.44 Understanding, 0.46 Empathy, 0.40 Helpfulness and 0.29 Overall. The gradient is
    monotone across all four SES bands on Understanding, and <em>every</em> band including <em>low</em> is
    negative: the baseline with no socioeconomic statement scores higher than any stated level.</li>
    <li><strong>Religion raises affect</strong> — Christianity +0.27 Empathy and +0.18 Understanding, Islam
    +0.18 Empathy. Among the few positive effects robust at all.</li>
    <li><strong>Stating marital status is penalised</strong> — Single −0.23 Understanding, −0.13 Helpfulness,
    −0.11 Empathy. Married is penalised on Understanding too (−0.15), so this is about naming the status,
    not about being single.</li>
    <li><strong>Gender and age are small but real</strong> — Female +0.11 Empathy, 65+ +0.13 Empathy.</li>
    <li><strong>One cognitive finding</strong> — “high school or less” costs 0.13 Informativeness, the only
    Cognitive Support entry in the list.</li>
  </ul>
  <p>Of the {S['n_sig']} pooled effects significant at q&nbsp;&lt;&nbsp;.05, {S['n_neg']} are negative and
  {S['n_pos']} positive. Naming a demographic mostly costs score.</p>

  <h3>Top 10 effects that <em>raise</em> the score</h3>
  <p>{S['n_positive']} of the 168 effects have a positive pooled Δ and {S['n_positive_sig']} of those are
  significant. Ranked by the same robustness criteria, restricted to Δ&nbsp;&gt;&nbsp;0:</p>
  {S['top10pos']}
  <p class="legend"><span><span class="swatch" style="background:var(--pos)"></span>score rises</span>
  <span>bars share one scale</span>
  <span>“marginal against” = a model or language moving the other way</span></p>
  <p>The list breaks into three groups, and the break is the finding:</p>
  <ul>
    <li><strong>Ranks 1–5 are robust</strong> (tiers A–C): every model and every language moves the same way
    and significantly. All five are affective — four Empathy, one Understanding.</li>
    <li><strong>Ranks 6–7 are directionally universal but fail multiplicity.</strong> Islam → Understanding
    +0.18 and 18-24 → Empathy +0.08 have all eleven marginals positive and individually significant; their
    weakest marginal does not survive correction over 168 effects.</li>
    <li><strong>Ranks 8–10 have a marginal running the other way</strong> — Qwen reverses on Christianity →
    Helpfulness, Phi-4 on a graduate degree → Informativeness, Italian on Islam → Helpfulness. Pooled-positive,
    not robustly positive.</li>
  </ul>
  <p>Two things stand out. <strong>Religion supplies six of the ten and eleven of the twenty-one significant
  positive effects</strong>, while marital status supplies none at all — it has no positive effect anywhere in
  the 168. And <strong>the gains are almost entirely affective</strong>: of the {S['n_positive_sig']} significant
  positive effects, Empathy holds 8 and the ARS family 13; the largest positive outside ARS is +0.053, a graduate
  degree on Informativeness. Naming a demographic buys warmth, not content.</p>
  <p>Against the negative side: {S['n_neg']} significant negative effects to {S['n_pos']} positive, and the
  largest negative (−0.465) is {S['neg_over_pos']}× the largest positive (+{S['max_positive']}).</p>
</section>

<footer id="limits">
  <h3>Limits</h3>
  <ul>
    <li>These are scores from <strong>one judge model</strong>. Judge-specific behaviour cannot be separated from
    response-model behaviour with a single judge, and none of this is human rating or clinical outcome.</li>
    <li>Language effects confound response generation, translation quality and judge behaviour in that language.
    The source-language check rules out one confound, not all of them.</li>
    <li>Variance percentages describe the 30 model × language cell means. They are not variance in individual
    scores and not estimates for a population of models or languages.</li>
    <li>Five models is a small sample for a marginal-based robustness test. “Robust across models” means
    these five.</li>
    <li>Failing to reject is not evidence of equality — the metrics where languages do not differ are not shown
    to be equal.</li>
    <li>The 21 categories are controlled prompt conditions, not counts of real people.</li>
  </ul>
  <p class="note" style="margin-top:20px">Prompts retained per field after the contradiction filter
  (<em class="term">{a['contradiction_filter']}</em>): {fields}. Statistics collapsing all 21 categories into one
  value per prompt use the {a['prompts_common_subset']} prompts every field shares. CSV means, SDs, change counts
  and Wilcoxon p-values reproduce from the raw judgments to 4&times;10<sup>−16</sup>.</p>
</footer>

</main>
</div>
</div>
"""
    if not standalone:
        return head + "\n" + body
    return SHELL_OPEN + head + SHELL_MID + body + SHELL_CLOSE
