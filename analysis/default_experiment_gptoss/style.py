"""Page style, carried over from analysis/default_experiment/render_html.py (Sep 16)."""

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
td.heat{padding:5px 6px;border:1px solid var(--surface);color:var(--ink);font-size:11px}
/* Prose cells (sentences, evidence) wrap; numeric cells stay on one line. */
tbody td.left{white-space:normal;min-width:9ch;max-width:46ch;text-align:left}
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
