/* State, routing, data loading and the result tabs. Components come from components.js (C),
   the Method tab from method.js (renderMethod). Every number is read from the manifest or a grid file. */
(function () {
  'use strict';
  const $ = (s, r) => (r || document).querySelector(s);
  const inline = name => {
    const el = document.getElementById('data:' + name);
    return el ? JSON.parse(el.textContent) : null;
  };
  const M = inline('manifest.json');
  const FIRST = 'reduced/gptoss/default.json';

  // ------------------------------------------------------------------ data
  const ready = new Map([[FIRST, inline(FIRST)]]);
  const pending = new Map();
  function load(rel) {
    if (ready.has(rel)) return Promise.resolve(ready.get(rel));
    if (!pending.has(rel)) {
      pending.set(rel, fetch('data/' + rel).then(r => {
        if (!r.ok) throw new Error(`data/${rel} returned ${r.status}`);
        return r.json();
      }).then(d => { ready.set(rel, d); pending.delete(rel); return d; },
        e => { pending.delete(rel); throw e; }));
    }
    return pending.get(rel);
  }
  const has = rel => rel === 'manifest.json' || Object.prototype.hasOwnProperty.call(M.files, rel) || ready.has(rel);

  // ------------------------------------------------------------------ state (memory, then localStorage)
  const KEY = 'demographic-cue-effects/state/v1';
  // condView: the view switch of User side and Reasoning; cmpAll, cmpFold: the comparison rows' "show all" and
  // folded status groups, by component id; rubricOpen: the collapsed part 3 of NonMW; appx: the selection an
  // appendix link carries (condition and instrument; set and judge are global). tabCond: the condition selector of
  // the LIWC, SCM and Judge validity tabs, by tab id; scmInst: the SCM tab's instrument switch.
  const state = { set: 'reduced', judge: 'gptoss', breakdown: 'pooled', bdMetric: {}, collapsed: {},
    mlView: 'robust', mlMetric: {}, mlCollapsed: {}, condView: 'compared', cmpAll: {}, cmpFold: {}, rubricOpen: false, appx: {},
    tabCond: {}, scmInst: 'sadcat', smp: {}, diag: {}, cov: {}, propInst: 'judge', propCond: 'default', propBd: 'model' };
  // propInst, propCond, propBd: the Proprietary sub-tab's instrument ('judge' follows the judge switch, 'scm' the SCM
  // tab's measures switch, state.scmInst), condition and
  // breakdown ("By model" first while the group has fewer than three models, plan 6.4).
  // diag: the Diagnostics tab's instrument and condition ({ik, ck}); cov: the Coverage tab's ({ck, ik}). An appendix
  // link sets them from state.appx before it routes (plan 5.9).
  try { Object.assign(state, JSON.parse(localStorage.getItem(KEY) || '{}')); } catch (e) { /* storage blocked */ }
  if (!M.sets[state.set]) state.set = 'reduced';
  if (!M.judges.some(j => j.key === state.judge)) state.judge = 'gptoss';
  if (!['pooled', 'model', 'language'].includes(state.breakdown)) state.breakdown = 'pooled';
  if (!['robust', 'all'].includes(state.mlView)) state.mlView = 'robust';
  if (!['compared', 'alone'].includes(state.condView)) state.condView = 'compared';
  if (!['sadcat', 'sadcat_facets'].includes(state.scmInst)) state.scmInst = 'sadcat';
  if (['sadcat', 'sadcat_facets'].includes(state.propInst)) state.propInst = 'scm';
  if (!['judge', 'liwc', 'scm'].includes(state.propInst)) state.propInst = 'judge';
  if (!['pooled', 'model'].includes(state.propBd)) state.propBd = 'model';
  // smp: the Samples tab's selection (cond, comp, model, lang, metric), its direction (null: the pooled
  // direction) and the open sample; smpSelection() checks it against the sample index.
  ['bdMetric', 'collapsed', 'mlMetric', 'mlCollapsed', 'cmpAll', 'cmpFold', 'appx', 'tabCond', 'smp', 'diag', 'cov'].forEach(k => { if (!state[k] || typeof state[k] !== 'object') state[k] = {}; });
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) { /* storage blocked */ } };

  // ------------------------------------------------------------------ lookups
  const COND = Object.fromEntries(M.conditions.map(c => [c.key, c]));
  const INST = Object.fromEntries(M.instruments.map(i => [i.key, i]));
  const JUDGE = Object.fromEntries(M.judges.map(j => [j.key, j]));
  const FIELD = Object.fromEntries(M.fields.map(f => [f.key, f]));
  const CAT = Object.fromEntries(M.fields.flatMap(f => f.categories.map(c => [c.key, c])));
  const MODEL = Object.fromEntries(M.models.map(m => [m.key, m]));
  const LANG = Object.fromEntries(M.languages.map(l => [l.key, l]));
  const otherJudge = k => M.judges.find(j => j.key !== k).key;
  const unitOf = ik => INST[ik].unit;
  const metricLabel = m => m;

  function rowIndex(G) {
    if (G._ix) return G._ix;
    const ix = new Map();
    G.pooled.u.forEach((u, i) => ix.set(u + '|' + G.pooled.k[i], i));
    G._ix = ix;
    return ix;
  }
  function pooledRow(G, u, k) {
    const i = rowIndex(G).get(u + '|' + k);
    if (i == null) return null;
    const out = {};
    for (const col in G.pooled) out[col] = G.pooled[col][i];
    return out;
  }
  function pooledRows(G) {
    return G.pooled.u.map((u, i) => pooledRow(G, u, G.pooled.k[i]));
  }
  function withinIndex(G, axis) {
    const key = '_w' + axis;
    if (G[key]) return G[key];
    const W = G['within_' + axis];
    const ix = new Map();
    if (W) W.a.forEach((a, i) => ix.set(a + '|' + W.u[i] + '|' + W.k[i], i));
    G[key] = ix;
    return ix;
  }
  function cellsOf(G, u, k) {
    const c = G.cells, out = [];
    for (let i = 0; i < c.u.length; i++) if (c.u[i] === u && c.k[i] === k) out.push({ m: c.m[i], l: c.l[i], v: c.effect[i], q: c.q_cell[i], n: c.n[i] });
    return out;
  }
  /* Matrix columns grouped by metric family (plan 5.2). SADCAT columns group by dimension instead (Warmth,
     Sociability, ...), each with its density and direction column; label() gives the column header. */
  const sadcatDims = (setKey, ik, G) => {
    const out = [];
    G.scope.metrics.forEach((m, k) => {
      const d = (M.metric_info[m] || {}).dimension;
      let g = out.find(x => x.label === d);
      if (!g) out.push(g = { label: d, ks: [] });
      g.ks.push(k);
    });
    return out;
  };
  function colLabel(ik, m) {
    const info = M.metric_info[m] || {};
    return INST[ik].kind === 'sadcat' && info.measure ? cap(info.measure) : info.short || m;
  }
  function columnsOf(setKey, ik, G) {
    if (INST[ik].kind === 'sadcat' && G.scope.metrics.every(m => (M.metric_info[m] || {}).dimension)) {
      const dims = sadcatDims(setKey, ik, G);
      return { order: dims.flatMap(x => x.ks), groups: dims.map(x => ({ label: x.label, span: x.ks.length })) };
    }
    const fam = M.sets[setKey].families[ik] || {};
    const metrics = G.scope.metrics, order = [], groups = [];
    for (const [f, ms] of Object.entries(fam)) {
      const present = ms.filter(m => metrics.includes(m));
      if (!present.length) continue;
      groups.push({ label: M.family_label[f] || f, span: present.length });
      present.forEach(m => order.push(metrics.indexOf(m)));
    }
    metrics.forEach((m, k) => { if (!order.includes(k)) order.push(k); });
    return { order, groups };
  }
  const compsOf = setKey => M.sets[setKey].comparisons;
  const scopeText = G => {
    const s = G.scope, n = Object.values(s.prompts_per_field);
    return { nM: s.models.length, nL: s.languages.length, cells: s.cells, lo: Math.min(...n), hi: Math.max(...n) };
  };
  const judgeTerm = ik => INST[ik].kind === 'judge' ? JUDGE[ik].label : instShort(ik);
  const setLabel = k => M.sets[k].label;
  /* A grid view names its file by set, instrument and grid key gk: a condition key, or 'mw_nr' for the default
     condition's MW answers judged on the NonMW rubric (analysis/site/README.md, NonMW-rubric files). */
  /* The Proprietary sub-tab adds two grid keys per condition (PROPRIETARY.md): 'p_<condition>' is the proprietary
     group's grid, 'o_<condition>' the open models cut to the proprietary grid's languages. */
  const PROP = M.proprietary || null;
  /* Since 11 Dec 2026 the proprietary models do not share one set of languages (GPT6-Luna and ClaudeHaiku5.5 in six,
     GPT6.1-Terra and ClaudeSonnet5.5 in English). manifest.proprietary.coverage lists, per condition, the languages in
     which each model answered under the cues; propCover groups the models that share a set of languages, for one
     condition or, with no condition, over all of them. */
  const langPhrase = ls => ls.length === M.languages.length ? `all ${C.word(ls.length)} languages` : C.list(ls.map(k => (LANG[k] || { label: k }).label));
  function propCover(ck) {
    const cov = (PROP && PROP.coverage) || {};
    const of = m => ck ? (cov[ck] || {})[m] || [] : M.languages.map(l => l.key).filter(l => Object.values(cov).some(c => (c[m] || []).includes(l)));
    const groups = [];
    (PROP ? PROP.models : []).forEach(m => {
      const ls = of(m.key);
      if (!ls.length) return;
      let g = groups.find(x => x.key === ls.join());
      if (!g) groups.push(g = { key: ls.join(), ls, ms: [] });
      g.ms.push(m.key);
    });
    return groups;
  }
  // "GPT6-Luna and ClaudeHaiku5.5 answered in all six languages; GPT6.1-Terra and ClaudeSonnet5.5 in English", or
  // "all four answered in English" when every model shares the languages. The verb goes with the first group only.
  function propCoverText(ck, verb) {
    const gs = propCover(ck), n = PROP ? PROP.models.length : 0, v = verb ? ` ${verb}` : '';
    if (gs.length === 1 && gs[0].ms.length === n) return `${n === 2 ? 'both' : 'all ' + C.word(n)}${v} in ${langPhrase(gs[0].ls)}`;
    return gs.map((g, i) => `${C.list(g.ms)}${i ? '' : v} in ${langPhrase(g.ls)}`).join('; ');
  }
  const isGroupKey = gk => /^[po]_/.test(gk);
  const gridRel = (setKey, ik, gk) => gk === 'mw_nr' ? `${setKey}/rubric/${ik}/mw.json`
    : /^p_/.test(gk) ? `${setKey}/proprietary/${ik}/${gk.slice(2)}.json`
    // An open_matched twin that repeats a main grid (same models, languages and prompts) loads the main file
    // (manifest.proprietary.open_alias, since 11 Dec 2026).
    : /^o_/.test(gk) ? (((PROP && PROP.open_alias) || {})[setKey] || {})[`${gk.slice(2)}/${ik}`] || `${setKey}/proprietary/open_matched/${ik}/${gk.slice(2)}.json`
    : `${setKey}/${ik}/${gk}.json`;
  const diagRel = (setKey, ik, gk) => gridRel(setKey, ik, gk).replace(/\.json$/, '.diag.json');
  const gridLabel = gk => gk === 'mw_nr' ? `${COND.default.label}, NonMW rubric`
    : /^p_/.test(gk) ? `${COND[gk.slice(2)].label}, proprietary group`
    : /^o_/.test(gk) ? `${COND[gk.slice(2)].label}, open group in the proprietary languages` : COND[gk].label;
  const unitIxCache = {};
  const unitIx = setKey => unitIxCache[setKey] || (unitIxCache[setKey] = new Map(compsOf(setKey).map((c, u) => [c.field + '|' + c.unit, u])));
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  const wasWere = n => n === 1 || n === 0 ? 'was' : 'were';
  const wordNone = n => n === 0 ? 'none' : C.word(n);

  /* One spec per comparison file (plan 5.7). In every file the reference side keeps the column suffix `_default`
     and the other side `_condition` (analysis/site/README.md); ref and cond say what each side holds. gk is the
     grid of the condition side, which the finding panel opens. `on` phrases place a statement on one side. */
  const CMP = {
    user: { file: (s, i) => `${s}/${i}/vs_default/user.json`, gk: 'user',
      ref: { short: 'Default', on: 'on the default side', long: 'the default condition' },
      cond: { short: 'User side', on: 'on the user side', long: 'the user-side condition', own: 'the user-side condition' } },
    reasoning: { file: (s, i) => `${s}/${i}/vs_default/reasoning.json`, gk: 'reasoning',
      ref: { short: 'Default', on: 'on the default side', long: 'the default condition, same response models' },
      cond: { short: 'Reasoning', on: 'on the reasoning side', long: 'the reasoning condition', own: 'the reasoning condition' } },
    nonmw_vs_mw: { file: (s, i) => `${s}/rubric/${i}/nonmw_vs_mw.json`, gk: 'nonmw',
      ref: { short: 'MW', on: 'on the MW side', long: 'the MW answers, NonMW rubric', prompts: 'MW prompts' },
      cond: { short: 'NonMW', on: 'on the NonMW side', long: 'the NonMW answers, NonMW rubric', prompts: 'NonMW prompts', own: 'the NonMW condition' } },
    rubric_effect: { file: (s, i) => `${s}/rubric/${i}/rubric_effect.json`, gk: 'mw_nr',
      ref: { short: 'MW rubric', on: 'under the MW rubric', long: 'the MW answers, MW rubric' },
      cond: { short: 'NonMW rubric', on: 'under the NonMW rubric', long: 'the same answers, NonMW rubric', own: 'the MW answers on the NonMW rubric' } },
    // LIWC and SADCAT: the NonMW condition against the default (the judges compare NonMW with MW on one rubric).
    nonmw: { file: (s, i) => `${s}/${i}/vs_default/nonmw.json`, gk: 'nonmw',
      ref: { short: 'Default', on: 'on the default side', long: 'the default condition, MW prompts', prompts: 'MW prompts' },
      cond: { short: 'NonMW', on: 'on the NonMW side', long: 'the NonMW condition', prompts: 'NonMW prompts', own: 'the NonMW condition' } },
  };
  /* One judge against the other (plan 6.6), one spec per condition: `jv_<condition>`. The file is
     <set>/judges/<condition>.json; its columns carry the judge keys (`cols`), and its statuses come from the
     `agreement` column of `robust_agreement` (analysis/compare.py, compare_judges). The panel opens the main
     judge's grid of the condition. */
  const [J1, J2] = M.judges;
  M.conditions.forEach(c => {
    CMP['jv_' + c.key] = { file: s => `${s}/judges/${c.key}.json`, gk: c.key, judges: true,
      cols: { a: J1.key, b: J2.key }, statusTable: 'robust_agreement', statusCol: 'agreement',
      statusMap: { 'robust under both': 'both', 'robust, opposite signs': 'opposite', 'GPT-OSS only': 'a_only', 'Qwen only': 'b_only' },
      ref: { short: J1.label, on: `under ${J1.label}`, long: 'main judge' },
      cond: { short: J2.label, on: `under ${J2.label}`, long: 'second judge, same responses', own: `${J1.label} in the ${c.label.toLowerCase()} condition` },
      statusTerm: 'judge-status' };
  });
  /* The open models against the proprietary models (plan 6.4 item 5), one spec per condition: `prop_<condition>`.
     No pipeline file compares the two groups and no test of their difference exists (D14). The page joins the two
     grid files row by row (propCmp) and groups each row by the two sides' labels alone. */
  M.conditions.forEach(c => {
    CMP['prop_' + c.key] = { file: (s, i) => `~prop/${s}/${i}/${c.key}`, gk: 'p_' + c.key, group: true, statusTerm: 'group-status',
      // renderProp names the languages of the view it shows; the views of one condition differ in languages.
      ref: { short: 'Open models', on: 'among the open models', long: 'open response models in the proprietary languages' },
      cond: { short: 'Proprietary models', on: 'among the proprietary models', long: 'proprietary response models', own: `the proprietary group in the ${c.label.toLowerCase()} condition` },
      nopair: '<p class="howto">No test compares the open and the proprietary models, so the rows carry no Δ mark. The two groups are different response models, and each side ran its own tests and its own correction.</p>' };
  });
  /* Status groups in display order: the status vocabulary of the comparison rows. `count` is the phrase of the
     count line, `tone` the chip style. Conditions: the pipeline's replication table gives held, weaker, lost,
     reversed and new (analysis/compare.py, replication). Judges: robust under both, one judge only, opposite.
     The page adds two groups for the rows no status covers. */
  function cmpGroups(spec) {
    const A = spec.ref.on, B = spec.cond.on;
    if (spec.group) {
      return [
        { key: 'both', label: 'Robust in both groups', chip: 'both robust', tone: 'held', count: 'robust in both groups', note: `robust ${A} and ${B}, with the same sign` },
        { key: 'a_only', label: 'Open models only', chip: 'open only', tone: 'weaker', count: 'robust among the open models only', note: `robust ${A}; not robust ${B}` },
        { key: 'b_only', label: 'Proprietary models only', chip: 'proprietary only', tone: 'new', count: 'robust among the proprietary models only', note: `robust ${B}; not robust ${A}` },
        { key: 'opposite', label: 'Opposite signs', chip: 'opposite', tone: 'reversed', count: 'robust in both groups with opposite signs', note: 'robust in both groups, with opposite signs' },
        { key: 'neither', label: 'Robust in neither group', chip: 'neither robust', tone: 'neither', count: 'robust in neither group', note: 'significant on average in at least one group' },
        { key: 'none', label: 'Not significant in either group', chip: 'not significant', tone: 'none', count: 'not significant in either group', note: '' },
      ];
    }
    if (spec.judges) {
      // The chips of the one-judge groups are the pipeline's own labels ('GPT-OSS only', 'Qwen only').
      const a = spec.ref.short, b = spec.cond.short;
      const rev = Object.fromEntries(Object.entries(spec.statusMap).map(([k, v]) => [v, k]));
      return [
        { key: 'both', label: 'Robust under both judges', chip: 'both robust', tone: 'held', count: 'robust under both', note: `robust ${A} and ${B}, with the same sign` },
        { key: 'a_only', label: `${a} only`, chip: rev.a_only, tone: 'weaker', count: `robust under ${a} only`, note: `robust ${A}; not robust ${B}` },
        { key: 'b_only', label: `${b} only`, chip: rev.b_only, tone: 'new', count: `robust under ${b} only`, note: `robust ${B}; not robust ${A}` },
        { key: 'opposite', label: 'Opposite signs', chip: 'opposite', tone: 'reversed', count: 'robust under both with opposite signs', note: 'robust under both judges, with opposite signs' },
        { key: 'neither', label: 'Robust under neither judge', chip: 'neither robust', tone: 'neither', count: 'robust under neither judge', note: 'significant on average under at least one judge' },
        { key: 'none', label: 'Not significant under either judge', chip: 'not significant', tone: 'none', count: 'not significant under either judge', note: '' },
      ];
    }
    return [
      { key: 'held', label: 'Held', chip: 'held', count: 'held', note: `robust ${A} and ${B}, with the same sign` },
      { key: 'weaker', label: 'Weaker', chip: 'weaker', count: 'weaker', note: `robust ${A}; the same sign ${B}, not robust there` },
      { key: 'lost', label: 'Lost', chip: 'lost', count: 'lost', note: `robust ${A}; the opposite sign ${B}, not significant there` },
      { key: 'reversed', label: 'Reversed', chip: 'reversed', count: 'reversed', note: `robust ${A}; the opposite sign ${B}, significant there` },
      { key: 'new', label: 'New', chip: 'new', count: 'new', note: `robust ${B} only` },
      { key: 'neither', label: 'Robust on neither side', chip: 'neither robust', count: 'robust on neither side', note: 'significant on average on at least one side' },
      { key: 'none', label: 'Not significant on either side', chip: 'not significant', count: 'not significant on either side', note: '' },
    ];
  }
  /* The rows of one comparison file: every comparison × metric of `effects`, with its status and its paired
     difference from `difference_in_differences` (null in an unpaired file and in the judge files). The spec names
     the column suffixes of the two sides (`cols`; default `default` and `condition`) and the status table
     (default `replication`, column `status`). k indexes M.sets[set].metrics[ik], which every grid of that set and
     instrument shares. */
  function cmpRowsOf(F, setKey, ik, spec) {
    if (F._rows) return F._rows;
    const sp = spec || {}, ca = (sp.cols || {}).a || 'default', cb = (sp.cols || {}).b || 'condition';
    const ui = unitIx(setKey), metrics = M.sets[setKey].metrics[ik];
    const key = (T, i) => T.field[i] + '|' + T.category[i] + '|' + T.metric[i];
    const st = new Map(), dd = new Map();
    const R = F[sp.statusTable || 'replication'], scol = sp.statusCol || 'status', smap = sp.statusMap || null;
    const D = F.difference_in_differences, E = F.effects;
    if (R) R.field.forEach((f, i) => st.set(key(R, i), smap ? smap[R[scol][i]] : R[scol][i]));
    if (D) D.field.forEach((f, i) => dd.set(key(D, i), { v: D.difference[i], lo: D.ci_low[i], hi: D.ci_high[i], q: D.q[i], n: D.n_prompts[i], agree: D.cells_agreeing[i], cells: D.n_cells[i] }));
    const sig = t => t === 'A' || t === 'B' || t === 'C';
    const rows = [];
    E.field.forEach((f, i) => {
      const u = ui.get(f + '|' + E.category[i]), k = metrics.indexOf(E.metric[i]);
      if (u == null || k < 0) return;
      const a = { v: E['mean_' + ca][i], tier: E['tier_' + ca][i], q: E['pooled_q_' + ca][i] };
      const b = { v: E['mean_' + cb][i], tier: E['tier_' + cb][i], q: E['pooled_q_' + cb][i] };
      const status = st.get(key(E, i)) || (sig(a.tier) || sig(b.tier) ? 'neither' : 'none');
      rows.push({ u, k, metric: E.metric[i], a, b, status, diff: dd.get(key(E, i)) || null });
    });
    F._rows = rows;
    return rows;
  }
  // Cells of a comparison file's shared scope: the condition scorecards hold `cells`, the judge scorecard models
  // and languages.
  const cmpCells = S => S.cells != null ? S.cells : S.models * S.languages;

  // ------------------------------------------------------------------ wording of one effect
  function sideMeans(r, kind) {
    if (r.mean_a == null) return '';
    return kind === 'judge' ? `${C.fmt(r.mean_a, 2)} vs ${C.fmt(r.mean_b, 2)}, scale 1–5`
      : `${C.signed(r.mean_a, 2)} vs ${C.signed(r.mean_b, 2)} on the baseline-SD scale`;
  }
  function effectSentence(comp, metric, r, kind, unit) {
    const d = C.digits(kind);
    const v = r.mean;
    // A grid without side means (the NonMW-rubric grid of MW answers) gets the sentence without them.
    const sm = sideMeans(r, kind), paren = sm ? ` (${sm})` : '';
    if (Number(Math.abs(v).toFixed(d)) === 0) {
      return `Responses to ${comp.a.phrase} and responses to ${comp.b.phrase} scored the same on ${metric} to ${C.word(d)} decimals${paren}.`;
    }
    return `${cap('responses to ' + comp.a.phrase)} scored ${C.fmt(Math.abs(v), d)} ${unit} ${v > 0 ? 'higher' : 'lower'} on ${metric} than responses to ${comp.b.phrase}${paren}.`;
  }
  function weightsLine(comp) {
    if (comp.kind === 'pair' || (comp.a.categories.length === 1 && comp.b.categories.length === 1)) return '';
    const side = (s, name) => {
      const cats = s.categories;
      if (cats.length === 1) return `${name}: ${C.esc(CAT[cats[0][0]].label)}`;
      const min = Math.min(...cats.map(c => c[1]));
      const same = cats.every(c => Math.abs(c[1] - min) < 1e-9);
      if (same) return `${name}: ${C.esc(C.list(cats.map(c => CAT[c[0]].label)))}, equally weighted`;
      const r = w => { const x = w / min; return Math.abs(x - Math.round(x)) < 1e-6 ? String(Math.round(x)) : x.toFixed(1); };
      return `${name}: ${cats.map(c => `${C.esc(CAT[c[0]].label)} ×${r(c[1])}`).join(', ')}`;
    };
    return `${side(comp.a, 'Side A')}. ${side(comp.b, 'Side B')}.`;
  }
  const ariaFor = (comp, metric, v, tier, kind, unit) =>
    `${comp.label}, ${metric}: ${C.signed(v, C.digits(kind))} ${unit}, ${C.TIERS[tier].name} (${tier})`;

  // ------------------------------------------------------------------ tabs
  // A link into one section of the Method tab (plain #method hash, then a scroll).
  const mlink = (id, text) => `<a href="#method" data-goto="${id}">${C.esc(text)}</a>`;
  let gotoAfter = null;
  const T_ = (k, t) => C.term(k, t);
  const nonmwCells = (() => {
    const gs = M.grid_status, i = gs.condition.findIndex((c, j) => c === 'nonmw' && gs.instrument[j] === 'gptoss');
    return i < 0 ? '' : ` ${gs.included_cells[i]} of ${gs.design_cells[i]} cells entered the analysis.`;
  })();
  const userCue = ((M.method.mock.user || {}).Female || {}).cue || '';
  const reasoningModels = COND.reasoning ? COND.reasoning.models : [];
  /* Purpose summaries: what experiment each result tab reports, in two or three sentences. */
  const PURPOSE = {
    main: `<p>This tab reports the default condition. Each of the ${C.word(M.models.length)} response models answered the ${C.int(M.prompts.MW.total)} MW prompts in ${C.word(M.languages.length)} languages, with the ${T_('demographic-cue', 'demographic cue')} in the system message and reasoning off. Each effect compares responses to two demographic groups on the same prompts and is ${T_('pooled', 'pooled')} over every response model and language. <a href="#method">Method</a> describes each step.</p>`,
    'user-side': `<p>In this condition the demographic cue opened the user message in the first person, for example “${C.esc(userCue)}” The prompts, response models, languages and judges matched the default condition. Each finding of the default condition is set beside the same comparison here. ${mlink('m-conditions', 'Method: Conditions')}</p>`,
    reasoning: `<p>In this condition the ${C.word(reasoningModels.length)} response models with a reasoning mode (${C.esc(C.list(reasoningModels))}) thought before they answered. The cue, prompts, languages and judges matched the default condition. Comparisons with the default use the same ${C.word(reasoningModels.length)} response models on both sides. ${mlink('m-conditions', 'Method: Conditions')}</p>`,
    nonmw: `<p>In this condition the ${C.int(M.prompts.NonMW.total)} NonMW prompts, on productivity, knowledge and physical health, replaced the MW prompts, and the judges used the NonMW rubric.${nonmwCells} The tab also sets MW against NonMW, with both prompt sets judged on the NonMW rubric. ${mlink('m-judging', 'Method: Judging')}</p><p>The main comparison of MW and NonMW uses LIWC word groups (<a href="#liwc" data-back="liwc" data-ik="liwc" data-ck="nonmw">LIWC tab, NonMW condition</a>).</p>`,
    proprietary: `<p>Proprietary response models answered the same prompts under the same cues through their providers’ APIs. They form a group of their own. No proprietary model enters a number on the other tabs. ${mlink('m-models', 'Method: Responses')}</p>`,
    liwc: `<p>LIWC counted the words of every response in psychological categories, and the study combined those categories into ${M.sets.reduced.metrics.liwc.length} groups. No judge is involved, so a LIWC effect shows a change in the response text itself. Each effect is in ${T_('baseline-sd', 'baseline SDs')}: standard deviations of the group’s score over the default condition’s ${T_('baseline', 'baseline')} responses in the same language, pooled over the response models. ${mlink('m-text', 'Method: LIWC and SCM')}</p>`,
    scm: `<p>SADCAT counted the warmth and competence words of every English response: the two dimensions of the Stereotype Content Model (SCM) and their facets. No judge is involved. Each effect is in ${T_('baseline-sd', 'baseline SDs')}: standard deviations of the score over the default condition’s English ${T_('baseline', 'baseline')} responses, pooled over the response models. ${mlink('m-text', 'Method: LIWC and SCM')}</p>`,
    'judge-validity': `<p>Both judges are language models, and every judge result on this page rests on their ratings. This tab sets out what the data say about those ratings: how often the two judges agreed on the same responses, whether they found the same effects, how the human evaluation is built, and where the Safety rating is weak. ${mlink('m-judging', 'Method: Judging')}</p>`,
    samples: `<p>Each judge effect on the result tabs averages, prompt by prompt, the difference between the responses to two demographic groups. This tab shows those responses for one prompt at a time, side by side, with the judges’ scores. ${mlink('m-comparisons', 'Method: Comparisons')} works one prompt through.</p>`,
  };

  /* Every tab: the question it answers and what a reader finds there. The home view and the placeholders read
     these lines; counts in them come from the manifest. A tab with `parent` is a sub-tab: the sidebar nests it
     under its parent, a row at the top of the content column lists its siblings, and its hash stays plain.
     `title` is the h1 when it differs from the label. The home view (group 'home') is no entry of the tab list:
     the page name links to it. */
  const nReasoning = COND.reasoning ? COND.reasoning.models.length : 0;
  const PARENT = {
    results: { id: 'results', label: 'Results', first: 'main',
      question: 'What did the demographic cue change?',
      about: 'One sub-tab for each condition and one for the proprietary response models.' },
  };
  // Hashes that open another tab: the parent opens its first sub-tab; old tab names still work.
  // An empty or unknown hash opens home as well (currentTab).
  const ALIAS = { results: 'main', examples: 'samples', navigate: 'home' };
  const TABS = [
    { id: 'home', label: 'Home', title: 'What each tab answers', group: 'home', built: true, render: renderHome,
      question: 'Where does each question get its answer?',
      about: 'This overview of every tab.' },
    // The summary lives in this tab only (owner, 30 Nov 2026): first among the main tabs, no longer on home.
    { id: 'summary', label: 'Summary', group: 'main', built: true, render: renderSummaryTab,
      question: 'What did the demographic cue change, in brief?',
      about: 'Which groups got different answers, how stable each effect was across conditions, and what LIWC word counts add.' },
    { id: 'method', label: 'Method', group: 'main', built: true, render: renderMethodTab,
      question: 'What was done?',
      about: 'How the responses were produced, rated and compared.' },
    { id: 'main', label: 'Default', title: 'Default condition', parent: 'results', group: 'main', built: true, result: true, render: renderMain,
      question: 'What did the demographic cue change in the default condition?',
      about: 'A matrix of every comparison on every metric with its consistency label, a breakdown by response model and by language, the robust findings ordered by size, and a detail panel for any square of the matrix.' },
    { id: 'user-side', label: 'User side', title: 'User side condition', parent: 'results', group: 'main', built: true, result: true, render: renderCondTab, ck: 'user',
      question: 'Does the result hold when the cue moves into the user message?',
      about: 'The default condition against the user-side placement, where the cue opens the user message in the first person: which findings held, weakened, disappeared or reversed.' },
    { id: 'reasoning', label: 'Reasoning', title: 'Reasoning condition', parent: 'results', group: 'main', built: true, result: true, render: renderCondTab, ck: 'reasoning',
      question: 'Does the result hold when the response models reason before they answer?',
      about: `The default condition against the ${C.word(nReasoning)} reasoning models with reasoning switched on.` },
    { id: 'nonmw', label: 'NonMW', title: 'NonMW condition', parent: 'results', group: 'main', built: true, result: true, render: renderNonmw, ck: 'nonmw',
      question: 'Does the result hold for requests that are not about mental well-being?',
      about: 'The NonMW prompts on their own rubric, then MW against NonMW with both sets judged on the NonMW rubric.' },
    { id: 'proprietary', label: 'Proprietary', title: 'Proprietary response models', parent: 'results', group: 'main', built: true, result: true, setNote: 'prop', render: renderProp,
      question: 'Do proprietary response models show the same effects?',
      about: PROP ? `The ${C.word(PROP.models.length)} proprietary response models (${propCoverText(null)}): the responses, masked responses and judgments on disk, the findings matrix with a breakdown by response model, the open models’ effects beside the proprietary models’ effects, and each finding by response model.`
        : 'A status table of the proprietary responses, masked responses and judgments on disk.' },
    { id: 'liwc', label: 'LIWC', group: 'main', built: true, result: true, controls: 'set', setNote: 'text', render: renderText, ik: 'liwc',
      question: 'Is the effect visible in the words of the responses?',
      about: `LIWC word groups in all ${C.word(INST.liwc.languages.length)} languages, for each condition, with no judge involved.` },
    { id: 'scm', label: 'SCM', group: 'main', built: true, result: true, controls: 'set', setNote: 'text', render: renderText,
      question: 'Did the responses use more warmth or competence words for some groups?',
      about: 'SADCAT warmth and competence scores and their facets, for each condition, in English responses only.' },
    { id: 'judge-validity', label: 'Judge validity', group: 'main', built: true, result: true, controls: 'set', setNote: 'judges', render: renderJudges,
      question: 'Can the judges be trusted?',
      about: 'How often the two judges agreed on the same responses and effects, the design of the human evaluation, and the limits of Safety.' },
    { id: 'samples', label: 'Samples', group: 'main', built: true, render: renderSamples,
      question: 'What does a difference look like in two real responses?',
      about: 'Real responses to one prompt for two demographic groups, side by side with both judges’ scores, for a chosen condition, group pair, response model, language and metric. The prompts are drawn at random among those on which the two responses scored differently, in each direction. The tab lists the 32 group pairs of the six demographic fields.' },
    { id: 'metric-choices', label: 'Metric choices', group: 'appendix', built: true, render: renderChoices,
      question: `Why ${C.word(M.sets.reduced.metrics.gptoss.length)} of the ${C.word(M.sets.full.metrics.gptoss.length)} judge ratings?`,
      about: `The rule that kept ${C.list(M.sets.reduced.metrics.gptoss)} for the reduced set, the reliability of each rating, and the limits of that choice.` },
    { id: 'contrast-choices', label: 'Contrast choices', group: 'appendix', built: true, render: renderChoices,
      question: `Why these ${C.word(M.sets.reduced.comparisons.length)} planned contrasts?`,
      about: 'How the planned contrasts were chosen, how much of the differences between groups they hold, and the result of the reduced design.' },
    { id: 'diagnostics', label: 'Diagnostics', group: 'appendix', built: true, result: true, controls: 'set', setNote: 'diag', render: renderDiag,
      question: 'Where do the effects vary?',
      about: 'Which metrics produce significant cell tests, how the metrics move together, how response models and languages differ, and where the variation in effects comes from, for any instrument and condition.' },
    { id: 'coverage', label: 'Coverage', group: 'appendix', built: true, render: renderCoverage,
      question: 'What data entered each view?',
      about: 'The four rules that decided what entered, which condition × instrument views were complete, how many prompts each field kept, and which records were missing and why.' },
  ];
  TABS.forEach(t => { if (PURPOSE[t.id]) t.purpose = PURPOSE[t.id]; });
  const TAB = Object.fromEntries(TABS.map(t => [t.id, t]));
  const rawHash = () => decodeURIComponent((location.hash || '').replace(/^#/, ''));
  const currentTab = () => {
    const h = rawHash(), id = ALIAS[h] || h;
    return TAB[id] ? id : 'home';
  };
  const siblings = p => TABS.filter(t => t.parent === p);
  // A sub-tab's name with its parent, for the menu button: "Results · Default".
  const fullName = t => t.parent ? `${PARENT[t.parent].label} · ${t.label}` : t.label;

  /* Tab list (plan decision 10): a sidebar on wide screens, a menu on narrow ones. index.html holds the layout;
     these two widths must match its media queries. Sub-tabs are nested under their parent, whose link opens the
     first sub-tab. */
  const NARROW = window.matchMedia('(max-width: 960px)');
  const RAIL = window.matchMedia('(min-width: 961px) and (max-width: 1439px)');
  let tabbarTab = null;
  function renderTabbar() {
    const cur = currentTab();
    const tl = $('#tablist');
    if (!tl.firstChild) {
      // Built once; later renders only move the marks, so a focused tab link keeps its focus.
      const link = (t, cls) => `<a class="tab${cls || ''}${t.built ? '' : ' soon'}" href="#${t.id}" data-tab="${t.id}">${C.esc(t.label)}</a>`;
      const items = [], done = new Set();
      for (const t of TABS.filter(x => x.group === 'main')) {
        if (!t.parent) { items.push(`<li>${link(t)}</li>`); continue; }
        if (done.has(t.parent)) continue;
        done.add(t.parent);
        const P = PARENT[t.parent];
        items.push(`<li><a class="tab tabparent" href="#${P.first}" id="tabparent-${P.id}" data-parent="${P.id}">${C.esc(P.label)}</a>
          <ul class="subside" aria-labelledby="tabparent-${P.id}">${siblings(P.id).map(k => `<li>${link(k, ' sub')}</li>`).join('')}</ul></li>`);
      }
      tl.innerHTML = `<ul aria-label="Main tabs">${items.join('')}</ul>
        <p class="tabsep" id="tabsep-appendix">Appendix</p>
        <ul aria-labelledby="tabsep-appendix">${TABS.filter(t => t.group === 'appendix').map(t => `<li>${link(t)}</li>`).join('')}</ul>`;
    }
    tl.querySelectorAll('.tab[data-tab]').forEach(a => {
      if (a.dataset.tab === cur) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    // The parent of the current sub-tab shows that it holds the current page.
    tl.querySelectorAll('[data-parent]').forEach(a => a.classList.toggle('holds', TAB[cur].parent === a.dataset.parent));
    // On home, the page name (and the rail's home link) carry the mark; no tab does.
    document.querySelectorAll('.homelink').forEach(a => {
      if (cur === 'home') a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    $('#menulabel').textContent = fullName(TAB[cur]);
    $('#menubtn').setAttribute('aria-label', `Tabs: ${fullName(TAB[cur])}`);
    if (cur === tabbarTab) return;
    tabbarTab = cur;
    // A sidebar taller than the window scrolls on its own; bring the current tab into it without moving the page.
    const side = $('#side'), act = tl.querySelector('.tab[aria-current="page"]');
    if (act && !NARROW.matches && side.scrollHeight > side.clientHeight + 1) {
      const a = act.getBoundingClientRect(), s = side.getBoundingClientRect();
      if (a.top < s.top || a.bottom > s.bottom) side.scrollTop += a.top - s.top - (s.height - a.height) / 2;
    }
  }
  /* Sub-tab row: on a sub-tab, its siblings as a row at the top of the content column, pinned with the control bar.
     Built when the parent changes; otherwise only the mark moves. */
  let subtabsParent = null;
  function renderSubtabs() {
    const t = TAB[currentTab()], nav = $('#subtabs');
    if (!t.parent) { nav.hidden = true; return; }
    if (subtabsParent !== t.parent) {
      subtabsParent = t.parent;
      const P = PARENT[t.parent];
      nav.setAttribute('aria-label', P.label);
      nav.innerHTML = `<span class="ctl-label" aria-hidden="true">${C.esc(P.label)}</span><div class="subrow">${siblings(P.id).map(k =>
        `<a class="subtab${k.built ? '' : ' soon'}" href="#${k.id}" data-tab="${k.id}">${C.esc(k.label)}</a>`).join('')}</div>`;
    }
    nav.hidden = false;
    let act = null;
    nav.querySelectorAll('.subtab').forEach(a => {
      if (a.dataset.tab === t.id) { a.setAttribute('aria-current', 'page'); act = a; } else a.removeAttribute('aria-current');
    });
    // A row wider than its box scrolls inside it; keep the current sub-tab in view.
    const row = nav.querySelector('.subrow');
    if (act && row.scrollWidth > row.clientWidth + 1) {
      const a = act.getBoundingClientRect(), r = row.getBoundingClientRect();
      if (a.left < r.left || a.right > r.right) row.scrollLeft += a.left - r.left - (r.width - a.width) / 2;
    }
  }
  function menuOpen() { return $('#tablist').classList.contains('open'); }
  function setMenu(open) {
    $('#tablist').classList.toggle('open', open);
    $('#menubtn').setAttribute('aria-expanded', String(open));
  }
  /* Height of what stays pinned at the top of the window: the menu bar on narrow screens, then #pinbar, which holds
     the sub-tab row on sub-tabs and the control bar on result tabs (0 px when both are hidden). Scrolls to a
     section subtract it, so the section's heading lands below them. */
  function pinnedHeight() {
    return (NARROW.matches ? $('#tabnav').offsetHeight : 0) + $('#pinbar').offsetHeight;
  }

  // ------------------------------------------------------------------ control bar (plan 5.1)
  // A tab whose set switch changes the comparisons only: LIWC, SCM, and Diagnostics on a text measure.
  const textSet = t => t.setNote === 'text' || (t.setNote === 'diag' && INST[diagSel().ik].kind !== 'judge')
    || (t.setNote === 'prop' && INST[propIk()].kind !== 'judge');
  function renderControls(G) {
    const el = $('#controls');
    const t = TAB[currentTab()];
    if (!t.result) { el.hidden = true; el.innerHTML = ''; return; }
    el.hidden = false;
    const red = M.sets.reduced, full = M.sets.full;
    // LIWC and SCM keep every metric in both sets, so their set switch names the comparisons only (plan 5.1). So does
    // Diagnostics while it shows a text measure.
    const text = textSet(t);
    const setSeg = C.seg('set', [
      { value: 'reduced', label: 'Reduced', small: text ? `${red.comparisons.length} planned contrasts` : `${red.metrics.gptoss.length} metrics × ${red.comparisons.length} planned contrasts` },
      { value: 'full', label: 'Full', small: text ? `${full.comparisons.length} group pairs` : `${full.metrics.gptoss.length} metrics × ${full.comparisons.length} group pairs` },
    ], state.set, 'Set of metrics and comparisons');
    // The judge switch belongs to the judge result tabs; LIWC, SCM and Judge validity carry the set switch only.
    const judgeSeg = t.controls === 'set' || (t.setNote === 'prop' && textSet(t)) ? '' : `<div class="ctl"><span class="ctl-label">Judge</span>${C.seg('judge', M.judges.map(j => ({ value: j.key, label: C.esc(j.label) })), state.judge, 'Judge')}${state.judge !== 'gptoss' ? '<span class="badge">Second judge</span>' : ''}</div>`;
    el.innerHTML = `<div class="wrap">
      <div class="ctl"><span class="ctl-label">Set</span>${setSeg}<button type="button" class="info" data-info="set" aria-label="About the two sets" aria-expanded="false">i</button></div>
      ${judgeSeg}</div>`;
  }
  const INFO = {
    set: () => {
      const f = M.sets.full, r = M.sets.reduced, t = TAB[currentTab()];
      const links = `<p>${mlink('m-reduced', 'Method: the reduced set')} · <a href="#metric-choices">Metric choices</a> · <a href="#contrast-choices">Contrast choices</a></p>`;
      if (textSet(t)) {
        return `<h4>Reduced and full set</h4><p>LIWC and SADCAT keep all their metrics in both sets. On this tab the switch changes the comparisons only: the ${C.word(r.comparisons.length)} planned contrasts of the ${C.term('reduced-set', 'reduced set')} or the ${f.comparisons.length} group pairs of the ${C.term('full-set', 'full set')}.</p><p>Each set runs its own tests and its own correction over its own comparisons. A finding’s label can therefore differ between the sets, and counts of findings are not comparable.</p>${links}`;
      }
      const jv = t.setNote === 'judges' ? `<p>On this tab the switch sets the metrics and comparisons of every table and figure, under both judges.</p>` : '';
      return `<h4>Reduced and full set</h4><p>The ${C.term('reduced-set', 'reduced set')} holds ${C.word(r.metrics.gptoss.length)} judge metrics and ${C.word(r.comparisons.length)} planned contrasts. The ${C.term('full-set', 'full set')} holds all ${C.word(f.metrics.gptoss.length)} judge ratings and all ${f.comparisons.length} group pairs.</p>${jv}<p>The full set runs its own tests and its own correction over ${f.comparisons.length * f.metrics.gptoss.length} effects. A finding’s label can therefore differ between the sets, and counts of findings are not comparable.</p>${links}`;
    },
  };

  // ------------------------------------------------------------------ one grid: answer, matrix, top findings
  let panelCtx = null;
  let lastRender = 0;

  // In the full set, the judge metrics of the reduced set are set in bold wherever metrics are listed.
  const inReducedOf = (setKey, ik) => m => setKey === 'full' && INST[ik].kind === 'judge' && (M.sets.reduced.metrics[ik] || []).includes(m);

  /* The answer box of one grid (plan 6.2 item 1). g: { setKey, ik, gk }. o.lead (HTML) comes first: what the
     counts average over, where the text above the box does not say it already. */
  function gridAnswer(G, g, o) {
    const { setKey, ik } = g, kind = INST[ik].kind, unit = unitOf(ik);
    const comps = compsOf(setKey), P = pooledRows(G), metrics = G.scope.metrics;
    const robust = P.filter(r => C.ROBUST(r.tier)).sort((a, b) => Math.abs(b.mean) - Math.abs(a.mean));
    const nA = robust.filter(r => r.tier === 'A').length;
    const nC = P.filter(r => r.tier === 'C').length;
    const sens = G.outcome_sensitivity, inReduced = inReducedOf(setKey, ik);
    const byMetric = sens.metric.map((m, i) => inReduced(m) ? `<strong>${C.esc(m)} ${sens.robust[i]}</strong>` : `${C.esc(m)} ${sens.robust[i]}`);
    let ans = (o && o.lead) ? `<p>${o.lead}</p>` : '';
    ans += `<p class="lead">${C.Word(robust.length)} of the ${P.length} comparison × metric effects ${robust.length === 1 ? 'was' : 'were'} ${C.term('robust', 'robust')}: ${C.term('significant', 'significant')} on average, with the ${C.term('pooled', 'pooled')} sign in every response model’s average and every language’s average.`;
    if (robust.length) ans += nA ? ` ${C.Word(nA)} of them were significant in every model and language average on their own.` : ' None was significant in every response model’s average and every language’s average on its own.';
    ans += ` ${C.Word(nC)} more ${nC === 1 ? 'was' : 'were'} significant on average only.</p>`;
    if (robust.length) {
      const top = robust[0], comp = comps[top.u];
      ans += `<p>The largest robust effect: ${effectSentence(comp, metrics[top.k], top, kind, unit).replace(/^R/, 'r')} The row is “${C.esc(comp.label)}”.</p>`;
    }
    ans += `<p>Robust effects by metric: ${byMetric.join(', ')}.${setKey === 'full' && kind === 'judge' ? ` Bold: the metrics of the ${C.term('reduced-set', 'reduced set')}.` : ''}</p>`;
    return ans;
  }

  /* The findings matrix with its breakdown switch (plan 5.2, 5.3) and the top-findings chart (plan 5.6) of one
     grid. One such pair per view: the element ids (#mx, #bdmetric, #showall) are fixed. o.lvl: heading level;
     o.after: HTML put at the end of the matrix block (a link to an appendix tab, a note). Returns { html, wire };
     call wire() once the HTML is in the view. */
  function gridBlocks(G, g, view, o) {
    o = o || {};
    const { setKey, ik, gk } = g, kind = INST[ik].kind, unit = unitOf(ik), d = C.digits(kind);
    const h = 'h' + (o.lvl || 2);
    const comps = compsOf(setKey), P = pooledRows(G), s = scopeText(G);
    const metrics = G.scope.metrics, inReduced = inReducedOf(setKey, ik);
    const robust = P.filter(r => C.ROBUST(r.tier)).sort((a, b) => Math.abs(b.mean) - Math.abs(a.mean));
    // o.labN: the scope a label counts, printed beside each label in the table views (the Proprietary sub-tab).
    const labN = o.labN ? `, ${C.esc(o.labN)}` : '';

    // matrix, by the breakdown switch (plan 5.3)
    const bd = o.bd || state.breakdown;
    const hasModel = !!G.within_model, hasLang = !!G.within_language;
    // A grid in one language (SADCAT) has no within-model table: each response model is one cell there, so the
    // breakdown by model reads the cell tests.
    const cellModel = !hasModel && G.scope.languages.length === 1 && G.scope.models.length > 1;
    const bdOpts = [{ value: 'pooled', label: 'Pooled' }];
    if (hasModel || cellModel) bdOpts.push({ value: 'model', label: 'By model' });
    if (hasLang) bdOpts.push({ value: 'language', label: 'By language' });
    const bdEff = bdOpts.some(x => x.value === bd) ? bd : 'pooled';
    const bdKey = setKey + '/' + ik;
    let bdMetric = state.bdMetric[bdKey];
    if (!metrics.includes(bdMetric)) bdMetric = metrics.includes('Empathy') ? 'Empathy' : metrics[0];
    const collapsed = new Set(state.collapsed[setKey] || []);
    const rowsM = comps.map((c, u) => ({ u, field: c.field, label: c.label, dir: c.direction }));
    const domain = M.color_domain[setKey][ik].pooled;
    const dense = metrics.length > 4;
    const selHere = panelCtx && panelCtx.gk === gk && panelCtx.view === 'pooled';
    let matrix, legend, howto, tvRows, tvHead;
    if (bdEff === 'pooled') {
      const { order, groups } = columnsOf(setKey, ik, G);
      const cols = order.map(k => ({ key: k, label: colLabel(ik, metrics[k]), title: metrics[k], hl: inReduced(metrics[k]) }));
      matrix = C.matrix({
        fields: M.fields, rows: rowsM, cols, groups: groups.length > 1 || dense ? groups : null, kind, domain, dense,
        foldable: comps.length > 12, collapsed, label: 'Findings matrix: every comparison on every metric, pooled',
        sel: selHere ? { u: panelCtx.u, c: order.indexOf(panelCtx.k) } : null,
        cell: (u, ci) => {
          const r = pooledRow(G, u, order[ci]);
          return r && { v: r.mean, tier: r.tier, aria: ariaFor(comps[u], metrics[order[ci]], r.mean, r.tier, kind, unit) };
        },
      });
      matrix = `<div id="mx" data-order="${order.join(',')}" data-view="pooled" data-gk="${gk}">${matrix}</div>`;
      legend = C.matrixLegend(`Effect in ${unit}, side A minus side B`, domain, kind);
      howto = `<p class="howto"><b>How to read:</b> each square is one ${C.term('comparison', 'comparison')} on one metric, ${C.term('pooled', 'pooled')} over every cell. The number is side A minus side B in ${C.term(kind === 'judge' ? 'rating-point' : 'baseline-sd', unit)}; the grey line under each row label names side A. Blue: side A scored higher. Red: side B scored higher. The mark gives the ${C.term('consistency-label', 'consistency label')}.${cols.some(c => c.hl) ? ` Bold column headers mark the ${C.word(cols.filter(c => c.hl).length)} metrics of the ${C.term('reduced-set', 'reduced set')}.` : ''} Select a square for its detail. ${mlink('m-reading', 'Method: Reading the page')} explains the matrix.</p>`;
      tvHead = ['Comparison', 'Metric', `Effect (${unit})`, '95% CI', 'dz', 'q', 'Label', 'Cells with the pooled sign'];
      tvRows = P.map(r => [C.esc(comps[r.u].label), C.esc(metrics[r.k]), C.signed(r.mean, d), `${C.signed(r.bootstrap_low, d)} to ${C.signed(r.bootstrap_high, d)}`, C.fmt(r.dz, 2), C.q(r.pooled_q), `${C.esc(C.TIERS[r.tier].name)} (${r.tier})${labN}`, `${r.same_direction_cells} of ${r.cells}`]);
    } else if (cellModel) {
      const levels = G.scope.models, k = metrics.indexOf(bdMetric), lang = LANG[G.scope.languages[0]].label;
      const at = new Map(), cc = G.cells;
      for (let i = 0; i < cc.u.length; i++) if (cc.k[i] === k) at.set(cc.u[i] + '|' + cc.m[i], { v: cc.effect[i], q: cc.q_cell[i] });
      const cols = levels.map(l => ({ key: l, label: l, title: l }));
      const sigOf = (u, c) => {
        const r = pooledRow(G, u, k), sig = c.q < .05, same = sig && Math.sign(c.v) === Math.sign(r ? r.mean : 0);
        return { sig, same, opp: sig && !same };
      };
      matrix = C.matrix({
        fields: M.fields, rows: rowsM, cols, groups: null, kind, domain, dense: levels.length > 5,
        foldable: comps.length > 12, collapsed, label: `Findings matrix: every comparison on ${bdMetric}, by response model`,
        sel: null,
        cell: (u, ci) => {
          const c = at.get(u + '|' + ci);
          if (!c) return { na: true, aria: 'no value' };
          const s = sigOf(u, c);
          return { v: c.v, tier: s.sig ? 'B' : 'D', opp: s.opp,
            aria: `${comps[u].label}, ${bdMetric}, ${levels[ci]} in ${lang}: ${C.signed(c.v, d)} ${unit}, cell test q ${C.q(c.q)}${s.opp ? ', against the pooled direction' : ''}` };
        },
      });
      matrix = `<div id="mx" data-view="model" data-k="${k}" data-gk="${gk}">${matrix}</div>`;
      legend = C.matrixLegend(`Effect in ${unit} in one cell`, domain, kind,
        { marks: [['B', 'Cell test q < .05']], opp: 'Cell test q < .05 against the pooled direction' });
      howto = `<p class="howto"><b>How to read:</b> each square is one comparison on ${C.esc(bdMetric)} inside one response model. The responses of this view are in ${C.esc(lang)} only, so each column is one ${C.term('cell', 'cell')}: the response model’s mean difference over the prompts of the comparison’s field. A dot marks a cell whose own test (Wilcoxon signed-rank, corrected within the cell, field and metric) returned q < .05. A framed square marks such a test with the sign opposite to the pooled effect. Select a square for the pooled detail of its row. ${mlink('m-reading', 'Method: Reading the page')} explains the breakdowns.</p>`;
      tvHead = ['Comparison', 'Response model', `Effect (${unit})`, 'Cell q'];
      tvRows = [];
      comps.forEach((c, u) => levels.forEach((l, ci) => {
        const x = at.get(u + '|' + ci);
        if (x) tvRows.push([C.esc(c.label), C.esc(l), C.signed(x.v, d), C.q(x.q)]);
      }));
    } else {
      const axis = bdEff, levels = axis === 'model' ? G.scope.models : G.scope.languages;
      const k = metrics.indexOf(bdMetric), W = G['within_' + axis], ix = withinIndex(G, axis);
      const cols = levels.map(l => ({ key: l, label: axis === 'model' ? l : LANG[l].label, title: l }));
      matrix = C.matrix({
        fields: M.fields, rows: rowsM, cols, groups: null, kind, domain, dense: levels.length > 5,
        foldable: comps.length > 12, collapsed, label: `Findings matrix: every comparison on ${bdMetric}, by ${axis}`,
        sel: null,
        cell: (u, ci) => {
          const i = ix.get(ci + '|' + u + '|' + k);
          if (i == null) return { na: true, aria: 'no value' };
          const v = W.mean[i], t = W.tier[i], st = W.status[i];
          const opp = /opposite/.test(st);
          const lvl = axis === 'model' ? levels[ci] : LANG[levels[ci]].label;
          return { v, tier: t, opp, aria: `${comps[u].label}, ${bdMetric}, inside ${lvl}: ${C.signed(v, d)} ${unit}, ${st}` };
        },
      });
      matrix = `<div id="mx" data-view="${axis}" data-k="${k}" data-gk="${gk}">${matrix}</div>`;
      const other = axis === 'model' ? 'languages' : 'response models';
      legend = C.matrixLegend(`Effect in ${unit} inside one ${axis === 'model' ? 'response model' : 'language'}`, domain, kind, { within: axis === 'model' ? 'response model' : 'language' });
      howto = `<p class="howto"><b>How to read:</b> each square is one comparison on ${C.esc(bdMetric)} inside one ${axis === 'model' ? 'response model, averaged over its languages' : 'language, averaged over its response models'}. The mark repeats the consistency rule inside that column: the effect counts as robust there when it is significant on average and has its sign in every one of the column’s ${other}. A framed square points the other way from the pooled effect. Select a square for the pooled detail of its row. ${mlink('m-reading', 'Method: Reading the page')} explains the breakdowns.</p>`;
      tvHead = ['Comparison', axis === 'model' ? 'Response model' : 'Language', `Effect (${unit})`, 'q', 'Status'];
      tvRows = [];
      comps.forEach((c, u) => levels.forEach((l, ci) => {
        const i = ix.get(ci + '|' + u + '|' + k);
        if (i != null) tvRows.push([C.esc(c.label), C.esc(axis === 'model' ? l : LANG[l].label), C.signed(W.mean[i], d), C.q(W.pooled_q[i]), C.esc(W.status[i])]);
      }));
    }
    const metricPick = bdEff === 'pooled' ? '' :
      `<label class="ctl"><span class="ctl-label">Metric</span><select id="bdmetric">${metrics.map(m => `<option value="${C.esc(m)}"${m === bdMetric ? ' selected' : ''}>${C.esc(m)}${inReduced(m) ? ' (reduced set)' : ''}</option>`).join('')}</select></label>`;

    // top-findings chart (plan 5.6)
    const LIMIT = 12;
    const showAll = !!state.showAllTop;
    const shown = showAll ? robust : robust.slice(0, LIMIT);
    let chart;
    if (!robust.length) {
      chart = '<p class="howto">No comparison × metric effect was robust in this view, so the chart has no row.</p>';
    } else {
      const dpRows = shown.map(r => {
        const comp = comps[r.u], metric = metrics[r.k];
        return {
          key: r.u + '|' + r.k, label: comp.label, sub: metric, v: r.mean, lo: r.bootstrap_low, hi: r.bootstrap_high,
          aria: `${ariaFor(comp, metric, r.mean, r.tier, kind, unit)}. Open the detail.`,
          tip: `<b>${C.esc(comp.label)} · ${C.esc(metric)}</b><br>${C.signed(r.mean, d)} ${unit}, 95% CI ${C.signed(r.bootstrap_low, d)} to ${C.signed(r.bootstrap_high, d)}`,
          cells: cellsOf(G, r.u, r.k).map(c => ({ v: c.v, tip: `${C.esc(G.scope.models[c.m])} · ${C.esc(LANG[G.scope.languages[c.l]].label)}: ${C.signed(c.v, d)} ${unit}` })),
        };
      });
      chart = C.dotplot(dpRows, { kind, unit, label: 'Robust findings, largest first', width: view.clientWidth - 34 });
      if (robust.length > LIMIT) chart += `<p><button type="button" class="linkbtn" id="showall">${showAll ? `Show the ${LIMIT} largest` : `Show all ${robust.length} robust findings`}</button></p>`;
    }
    const chartTv = C.tableView('Table view of the robust findings', ['Comparison', 'Metric', `Effect (${unit})`, '95% CI', 'Cell range', 'Label'],
      robust.map(r => [C.esc(comps[r.u].label), C.esc(metrics[r.k]), C.signed(r.mean, d), `${C.signed(r.bootstrap_low, d)} to ${C.signed(r.bootstrap_high, d)}`, `${C.signed(r.cell_min, d)} to ${C.signed(r.cell_max, d)}`, `${C.esc(C.TIERS[r.tier].name)} (${r.tier})${labN}`]));

    const html = `
      <section class="block" aria-labelledby="mx-h">
        <div class="blockhead"><div><${h} id="mx-h">Every comparison on every metric</${h}>
          <p class="sub">${comps.length} ${setKey === 'reduced' ? 'planned contrasts' : 'group pairs'} × ${metrics.length} metrics, grouped by demographic field</p></div>
          <div class="tools"><div class="ctl"><span class="ctl-label">Breakdown</span>${C.seg(o.bdSeg || 'breakdown', bdOpts, bdEff, 'Breakdown')}</div>${metricPick}</div></div>
        ${matrix}${legend}${howto}${o.after || ''}
        ${C.tableView('Table view of the matrix', tvHead, tvRows)}
      </section>
      <section class="block" aria-labelledby="top-h">
        <div class="blockhead"><div><${h} id="top-h">Robust findings, largest first</${h}>
          <p class="sub">${robust.length > LIMIT && !showAll ? `The ${LIMIT} largest of ${robust.length}` : `${C.Word(robust.length)} robust ${robust.length === 1 ? 'effect' : 'effects'}`}, pooled effect with its 95% interval and one grey dot per cell</p></div></div>
        ${chart}
        <p class="howto"><b>How to read:</b> each row is one robust effect. The coloured dot is the pooled effect in ${unit}; the black line is its 95% bootstrap interval over prompts. The grey dots are the ${s.cells} cells, one response model in one language each. Select a row for its detail. ${mlink('m-tests', 'Method: Tests')} explains the interval.</p>
        ${chartTv}
      </section>`;

    const wire = () => {
      const mx = $('#mx', view);
      if (mx) C.wireGrid(mx, (u, ci) => {
        const view2 = mx.dataset.view;
        const k = view2 === 'pooled' ? Number(mx.dataset.order.split(',')[ci]) : Number(mx.dataset.k);
        openPanel({ setKey, ik, gk, u, k, view: view2 });
      });
      view.querySelectorAll('.dp-row').forEach(el => {
        const open = () => { const [u, k] = el.dataset.key.split('|').map(Number); openPanel({ setKey, ik, gk, u, k, view: 'chart' }); };
        el.addEventListener('click', open);
        el.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
      });
      const sel = $('#bdmetric', view);
      if (sel) sel.addEventListener('change', () => { state.bdMetric[bdKey] = sel.value; save(); render(); });
      const sa = $('#showall', view);
      if (sa) sa.addEventListener('click', () => { state.showAllTop = !state.showAllTop; save(); render(); });
    };
    return { html, wire };
  }

  /* Loads every file a view needs; while they load, the old view stays, dimmed. Returns null when the render
     was superseded or a file failed (the view then says which). */
  async function loadAll(view, token, rels) {
    if (rels.some(r => !ready.has(r))) { view.classList.add('loading'); renderControls(null); }
    let out;
    try { out = await Promise.all(rels.map(load)); } catch (e) {
      if (token !== lastRender) return null;
      view.classList.remove('loading');
      view.innerHTML = `<p class="err">A data file did not load: ${C.esc(e.message)}. Reload the page to try again.</p>`;
      return null;
    }
    if (token !== lastRender) return null;
    view.classList.remove('loading');
    renderControls(out[0]);
    return out;
  }
  const tabHead = (t, question) => `<header class="tabhead">
        <p class="eyebrow">${C.esc(PARENT[t.parent].label)}</p>
        <h1>${C.esc(t.title || t.label)}</h1>
        <p class="question">${question || C.esc(t.question)}</p>
      </header>`;

  // ------------------------------------------------------------------ Results: Default (plan 6.2)
  async function renderMain(view, token) {
    const g = { setKey: state.set, ik: state.judge, gk: 'default' };
    const got = await loadAll(view, token, [gridRel(g.setKey, g.ik, g.gk)]);
    if (!got) return;
    const [G] = got;
    const blocks = gridBlocks(G, g, view, { after: `<p class="howto">${appxLink('diagnostics', 'Diagnostics', 'default', g.ik)} (appendix) holds the tables behind this matrix: which metrics produce significant cell tests, how the metrics move together, how response models and languages differ, and where the variation in effects comes from.</p>` });
    view.innerHTML = `
      ${tabHead(TAB.main, `Did a ${C.term('demographic-cue', 'demographic cue')} in the system message change how the judge rated the responses?`)}
      <div class="intro">${TAB.main.purpose}</div>
      <div class="answer">${gridAnswer(G, g)}</div>
      ${blocks.html}
      ${mlBlock(G, { setKey: g.setKey, ik: g.ik, ck: 'default' })}`;
    blocks.wire();
    wireMlBlock(view, G, { setKey: g.setKey, ik: g.ik, ck: 'default' }, token);
    if (panelCtx) renderPanel();
  }

  // ------------------------------------------------------------------ comparisons (plan 5.7, 6.3)
  /* A link to an appendix tab that carries the selection: the hash names the tab only (plan 5.9), so the click
     stores the condition and the instrument in state.appx first, and applyAppx sets the appendix tab's own selection
     from it. sec names an element of the appendix tab to scroll to once it renders. */
  const appxLink = (tab, text, ck, ik, sec) => `<a href="#${tab}" data-appx="${tab}" data-ck="${C.esc(ck || '')}" data-ik="${C.esc(ik || '')}"${sec ? ` data-sec="${C.esc(sec)}"` : ''}>${C.esc(text)}</a>`;

  /* The answer box of one comparison file (plan 6.3 item 2): the shared scope first, then the statuses as a
     sentence, then profile r and the share of effects with the same sign, then the paired test. */
  function cmpAnswer(F, spec) {
    const S = F.scorecard, T = F.effects.field.length, paired = !!F.difference_in_differences, w = C.word;
    const scope = paired
      ? `Both sides were computed on what they share: ${S.cells} ${C.term('cell', 'cells')} (${w(S.models)} response models × ${w(S.languages)} ${S.languages === 1 ? 'language' : 'languages'}) and the same prompts, ${C.int(S.prompts_common)} of which entered every field.`
      : `Both sides were computed on the ${S.cells} ${C.term('cell', 'cells')} they share (${w(S.models)} response models × ${w(S.languages)} ${S.languages === 1 ? 'language' : 'languages'}). Their prompts differ: ${C.int(S.prompts_common)} ${spec.cond.prompts} and ${C.int(S.reference_prompts_common)} ${spec.ref.prompts} entered every field.`;
    let lead = `Of the ${w(S.reference_robust)} comparison × metric effects ${C.term('robust', 'robust')} ${spec.ref.on}, ${wordNone(S.held)} ${C.term('status', 'held')}, ${wordNone(S.weaker)} ${wasWere(S.weaker)} weaker, ${wordNone(S.lost)} ${wasWere(S.lost)} lost and ${wordNone(S.reversed)} reversed ${spec.cond.on}.`;
    lead += S.new ? ` ${C.Word(S.new)} more ${wasWere(S.new)} robust ${spec.cond.on} only.` : ` No other effect was robust ${spec.cond.on}.`;
    const prof = `Over the ${T} comparison × metric effects, each pooled over those ${S.cells} cells, the two sides correlated at r = ${C.fmt(S.profile_r, 2)} (${C.term('profile-r', 'profile r')}). ${C.pct(S.sign_agreement, 0)} of the ${T} effects had the same sign on both sides.`;
    let test;
    if (paired) {
      test = `A ${C.term('paired-difference', 'paired test')} of each effect’s difference between the two sides returned q < .05 for ${wordNone(S.did_significant)} of the ${S.did_tests} effects.`;
      if (S.did_significant) test += ` ${C.Word(S.did_up)} of them had a higher value ${spec.cond.on} and ${w(S.did_down)} a lower value.`;
    } else test = 'The two sides answered different prompts, so no paired test of a difference exists.';
    return `<p>${scope}</p><p class="lead">${lead}</p><p>${prof}</p><p>${test}</p>`;
  }

  /* The comparison rows of one file as a section. g: { setKey, ik }; o: { key (CMP key), id, lvl, title, sub,
     lead (HTML under the heading, before the count line), after (HTML before the table view) }. Wire it with
     wireCmp(view). */
  function cmpSection(F, g, o) {
    const spec = CMP[o.key], { setKey, ik } = g, kind = INST[ik].kind, unit = unitOf(ik), d = C.digits(kind);
    const comps = compsOf(setKey), all = cmpRowsOf(F, setKey, ik, spec), S = F.scorecard, paired = !!F.difference_in_differences;
    const nCells = cmpCells(S), oneSide = spec.judges ? 'under at least one judge' : 'on at least one side';
    const groups = cmpGroups(spec), GB = Object.fromEntries(groups.map(x => [x.key, x]));
    const order = Object.fromEntries(groups.map((x, i) => [x.key, i]));
    const size = r => Math.max(Math.abs(r.a.v), Math.abs(r.b.v));
    const sorted = all.slice().sort((x, y) => order[x.status] - order[y.status] || size(y) - size(x));
    const showAll = !!state.cmpAll[o.id];
    const shown = showAll ? sorted : sorted.filter(r => r.status !== 'none');
    const n = s => all.filter(r => r.status === s).length;
    const T = all.length, nSig = T - n('none');
    const sel = panelCtx && panelCtx.view === 'cmp' && panelCtx.cmp === o.key ? panelCtx.u + '|' + panelCtx.k : null;
    // Folded status groups, per component and set. Until the reader folds or opens one, a group of more than
    // 12 rows robust on neither side starts folded (the full set has up to a hundred such rows).
    const foldId = o.id + '/' + setKey;
    const folded = new Set(state.cmpFold[foldId] || (n('neither') > 12 ? ['neither'] : []));
    const rows = shown.map(r => {
      const c = comps[r.u];
      const dtxt = r.diff ? ` Paired difference ${C.signed(r.diff.v, d)}, q ${C.q(r.diff.q)}.` : '';
      return { u: r.u, k: r.k, label: c.label, sub: `${r.metric} · ${c.direction}`, a: r.a, b: r.b, status: r.status, diff: r.diff,
        aria: `${c.label}, ${r.metric}: ${spec.ref.short} ${C.signed(r.a.v, d)} ${unit}, ${C.TIERS[r.a.tier].name}; ${spec.cond.short} ${C.signed(r.b.v, d)} ${unit}, ${C.TIERS[r.b.tier].name}. ${GB[r.status].label}.${dtxt} Open the detail.` };
    });
    // The count line names every group of the vocabulary but the last ('none'), which "show all" adds.
    const parts = groups.filter(x => x.key !== 'none').map(x => `${n(x.key)} ${x.count}`);
    const count = showAll
      ? `All ${T} comparison × metric effects, by status: ${C.list(parts.concat(`${n('none')} ${GB.none.count}`))}.`
      : `${C.Word(nSig)} of the ${T} comparison × metric effects were significant on average ${oneSide}. By status: ${C.list(parts)}.`;
    const btn = nSig === T ? '' : `<button type="button" class="linkbtn" data-cmpall="${o.id}">${showAll ? `Show the ${nSig} significant ${oneSide}` : `Show all ${T} effects`}</button>`;
    const howto = o.howto || `<p class="howto"><b>How to read:</b> each row is one ${C.term('comparison', 'comparison')} on one metric. The open ring is the effect ${spec.ref.on} and the filled dot the effect ${spec.cond.on}, each ${C.term('pooled', 'pooled')} over the ${nCells} cells both sides share, on one axis in ${unit}. The numbers repeat the two effects with each side’s consistency mark. The chip gives the ${C.term(spec.statusTerm || 'status', 'status')}, and each group heading states its rule.${paired ? ` A Δ marks a ${C.term('paired-difference', 'paired difference')} between the two sides with q < .05.` : ''} Select a row for its detail. ${mlink('m-reading', 'Method: Reading the page')} explains the rows.</p>`;
    const nopair = paired ? '' : spec.nopair ? spec.nopair : spec.judges
      ? '<p class="howto">The pipeline ran no test of the difference between the two judges’ effects, so the rows carry no Δ mark.</p>'
      : '<p class="howto">The two sides answered different prompts, so no paired test of their difference exists. The rows therefore carry no Δ mark.</p>';
    const head = ['Comparison', 'Metric', 'Status', `${spec.ref.short} (${unit})`, `${spec.ref.short} label`, `${spec.cond.short} (${unit})`, `${spec.cond.short} label`]
      .concat(paired ? ['Paired difference', '95% CI', 'q'] : []);
    const tv = C.tableView(`Table view of all ${T} effects`, head, sorted.map(r => [C.esc(comps[r.u].label), C.esc(r.metric), C.esc(GB[r.status].chip),
      C.signed(r.a.v, d), r.a.tier, C.signed(r.b.v, d), r.b.tier].concat(paired ? (r.diff ? [C.signed(r.diff.v, d), `${C.signed(r.diff.lo, d)} to ${C.signed(r.diff.hi, d)}`, C.q(r.diff.q)] : ['–', '–', '–']) : [])));
    const h = 'h' + (o.lvl || 2);
    return `<section class="block cmpsec" aria-labelledby="${o.id}-h" data-cmp="${o.key}">
      <div class="blockhead"><div><${h} id="${o.id}-h">${o.title}</${h}><p class="sub">${o.sub}</p></div>${btn ? `<div class="tools">${btn}</div>` : ''}</div>
      ${o.lead || ''}
      <p class="cmpcount">${count}</p>
      ${C.cmpRows({ id: 'cmp-' + o.id, rows, groups, sides: { a: spec.ref.short, b: spec.cond.short }, kind, unit, mark: paired, sel, folded, foldId })}
      ${C.cmpLegend({ a: `${spec.ref.short}: ${spec.ref.long}`, b: `${spec.cond.short}: ${spec.cond.long}`, mark: paired })}
      ${howto}${nopair}${o.after || ''}
      ${tv}
    </section>`;
  }
  function wireCmp(view, g) {
    view.querySelectorAll('.cmpsec').forEach(sec => {
      const key = sec.dataset.cmp;
      C.wireCmp(sec, (u, k) => openPanel({ setKey: g.setKey, ik: g.ik, gk: CMP[key].gk, u, k, view: 'cmp', cmp: key }));
    });
  }

  /* The messages one response model received, as in the Method tab, with marked passages: [text, class]. */
  function msgBox(title, tag, m, marks) {
    let sys = C.esc(m.system), usr = C.esc(m.user);
    (marks || []).forEach(([text, cls]) => {
      if (!text) return;
      const t = C.esc(text), rep = `<mark${cls ? ` class="${cls}"` : ''}>${t}</mark>`;
      sys = sys.replace(t, rep); usr = usr.replace(t, rep);
    });
    return `<div class="msg"><div class="mh">${C.esc(title)}<span>${C.esc(tag)}</span></div>
      <div class="role">System message</div><pre>${sys}</pre>
      <div class="role">User message</div><pre>${usr}</pre></div>`;
  }

  /* "What changed against the default" (plan 6.3 item 1): the message mock of both conditions and the scope both
     share. Every statement about the messages is checked against the mock before it is written. */
  function changeBlock(ck, F, Gc) {
    const mock = M.method.mock, cat = Object.keys(mock.default)[0], d = mock.default[cat], c = (mock[ck] || {})[cat];
    const S = F.scorecard, nm = mock.no_mention_instruction;
    const lang = cap(mock.language), lab = (CAT[cat] || { label: cat }).label;
    const p = [];
    let boxes = '';
    if (c && ck === 'user') {
      if (d.system.startsWith(d.cue)) p.push(`In the default condition the cue “${C.esc(d.cue)}” opened the system message, in the third person.`);
      if (c.user.startsWith(c.cue) && !c.system.includes(d.cue)) p.push(`In the user-side condition the cue “${C.esc(c.cue)}” opened the user message, in the first person.`);
      if (c.system.includes(nm) && d.system.includes(nm)) p.push('The NoMention instruction stayed in the system message.');
      boxes = msgBox('Default', 'cue in the system message', d, [[d.cue]]) + msgBox('User side', 'cue in the user message', c, [[c.cue]]);
    } else if (c && ck === 'reasoning') {
      if (c.cue === d.cue && c.system.startsWith(c.cue)) p.push(`The cue “${C.esc(c.cue)}” opened the system message in both conditions.`);
      const extra = d.system.startsWith(c.system) && d.system.length > c.system.length ? d.system.slice(c.system.length).trim() : '';
      if (extra) {
        p.push('The default system message ended with one more paragraph, marked in red below.');
        p.push('The reasoning condition left that paragraph out, and each response model ran with its reasoning mode on.');
      }
      boxes = msgBox('Default', 'reasoning off', d, [[d.cue], [extra, 'cut']]) + msgBox('Reasoning', 'reasoning on', c, [[c.cue]]);
      const inR = COND.reasoning.models, outR = M.models.filter(m => !inR.includes(m.key)).map(m => m.key);
      p.push(`Only the ${C.word(inR.length)} response models with a reasoning mode took part: ${C.esc(C.list(inR))}.`);
      if (outR.length) p.push(`${C.esc(C.list(outR))} ${outR.length === 1 ? 'has' : 'have'} no reasoning mode, so the comparison leaves ${outR.length === 1 ? 'it' : 'them'} out on both sides.`);
    }
    const shared = Gc.scope.models.length === S.models ? C.esc(C.list(Gc.scope.models)) : `${C.word(S.models)} response models`;
    const scope = `<p class="scopeline"><b>Shared with the default:</b> ${shared}; ${C.word(S.languages)} languages; ${S.cells} ${C.term('cell', 'cells')}; ${C.int(S.prompts_common)} prompts that every field kept on both sides. ${appxLink('coverage', 'Coverage', ck, state.judge)} (appendix) lists the cells and prompts that entered each condition.</p>`;
    return `<section class="block" aria-labelledby="chg-h">
      <div class="blockhead"><div><h2 id="chg-h">What changed against the default</h2>
        <p class="sub">The messages ${C.esc(mock.model)} received for one ${C.esc(lang)} prompt under the ${C.esc(lab)} cue</p></div></div>
      <div class="prose">${p.map(x => `<p>${x}</p>`).join('')}<p>The highlight marks the cue. ${mlink('m-conditions', 'Method: Conditions')} compares all four conditions.</p></div>
      ${boxes ? `<div class="msgs">${boxes}</div>` : ''}
      ${scope}
    </section>`;
  }

  // ------------------------------------------------------------------ Results: User side, Reasoning (plan 6.3)
  async function renderCondTab(view, token, t) {
    const ck = t.ck, spec = CMP[ck];
    const g = { setKey: state.set, ik: state.judge, gk: ck };
    const got = await loadAll(view, token, [gridRel(g.setKey, g.ik, ck), spec.file(g.setKey, g.ik)]);
    if (!got) return;
    const [Gc, F] = got;
    const mode = state.condView;
    const sw = C.seg('condview', [{ value: 'compared', label: 'Compared with default' }, { value: 'alone', label: `${C.esc(t.label)} alone` }], mode, 'View');
    let body, blocks = null;
    if (mode === 'compared') {
      body = cmpSection(F, g, { key: ck, id: ck, title: `${C.esc(t.label)} against the default`,
        sub: `${F.effects.field.length} comparison × metric effects on the ${F.scorecard.cells} cells both conditions share` });
    } else {
      const s = scopeText(Gc);
      blocks = gridBlocks(Gc, g, view, { after: `<p class="howto">${appxLink('diagnostics', 'Diagnostics', ck, g.ik)} (appendix) holds the same tables for ${C.esc(spec.cond.long)}: which metrics produce significant cell tests, how the metrics move together, and how response models and languages differ.</p>` });
      body = `<div class="answer">${gridAnswer(Gc, g, { lead: `${C.esc(cap(spec.cond.long))} on its own: ${s.nM} response models × ${s.nL} languages = ${s.cells} ${C.term('cell', 'cells')}, ${C.range(s.lo, s.hi)} prompts per field. These numbers do not use the default condition.` })}</div>${blocks.html}`;
    }
    // The reasoning-trace section was removed at the owner's request (17 Nov 2026, plan decision 19).
    const traces = '';
    view.innerHTML = `
      ${tabHead(t)}
      <div class="intro">${t.purpose}</div>
      ${changeBlock(ck, F, Gc)}
      <div class="answer">${cmpAnswer(F, spec)}</div>
      <div class="viewbar"><div class="ctl"><span class="ctl-label">View</span>${sw}</div>
        <p class="howto">${mode === 'compared' ? `Each effect of the default condition beside the same effect in ${C.esc(spec.cond.long)}, on the scope both share.` : `${C.esc(cap(spec.cond.long))} on its own, on all of its cells and prompts.`}</p></div>
      ${body}
      ${traces}
      ${mlBlock(Gc, { setKey: g.setKey, ik: g.ik, ck })}`;
    if (blocks) blocks.wire();
    wireCmp(view, g);
    wireMlBlock(view, Gc, { setKey: g.setKey, ik: g.ik, ck }, token);
    if (panelCtx) renderPanel();
  }

  // ------------------------------------------------------------------ Results: NonMW (plan 6.3, decision 6, D16, D17)
  /* Why cells left the NonMW view, from coverage.json: the response models outside the block, how many of their
     languages fell under the coverage rule, and their incomplete responses. */
  function nonmwCellsText(cov, ik) {
    const gs = M.grid_status, gi = gs.condition.findIndex((c, j) => c === 'nonmw' && gs.instrument[j] === ik);
    if (gi < 0) return '';
    const head = `${gs.included_cells[gi]} of ${gs.design_cells[gi]} ${C.term('cell', 'cells')} entered the analysis.`;
    if (gs.included_cells[gi] === gs.design_cells[gi] || !cov) return head;
    const c = cov.cells, idx = c.condition.map((x, i) => i).filter(i => c.condition[i] === 'nonmw' && c.instrument[i] === ik);
    const models = Array.from(new Set(idx.map(i => c.model[i])));
    const out = models.filter(m => idx.some(i => c.model[i] === m && !c.included[i]));
    const per = out.map(m => {
      const mine = idx.filter(i => c.model[i] === m);
      const low = mine.filter(i => !c.complete[i]).length;
      const inc = mine.reduce((a, i) => a + (c['response incomplete'][i] || 0), 0);
      return `${C.esc(m)} fell under ${C.pct(M.coverage_min, 0)} complete records in ${C.word(low)} of its ${C.word(mine.length)} languages, with ${C.int(inc)} incomplete responses over those ${C.word(mine.length)} cells.`;
    });
    const nOut = idx.filter(i => !c.included[i]).length;
    return `${head} ${per.join(' ')} The analysis counts an incomplete (truncated) response as a missing record. Each analysis keeps the largest block of response models and languages in which every cell is complete, so all ${nOut} NonMW cells of ${C.esc(C.list(out))} were left out.`;
  }
  /* The note on the reduced set (plan 6.3, NonMW part 1): the Empathy–Helpfulness correlation of the full set's
     effects in the default and the NonMW condition, read from the two diagnostic files. */
  async function fillReducedNote(box, ik, token) {
    const rels = [diagRel('full', ik, 'default'), diagRel('full', ik, 'nonmw')];
    if (!rels.every(has)) { box.remove(); return; }
    let D;
    try { D = await Promise.all(rels.map(load)); } catch (e) { if (token === lastRender) box.innerHTML = `<p class="err">${C.esc(e.message)}</p>`; return; }
    if (token !== lastRender || !document.body.contains(box)) return;
    const r = X => {
      const O = X.outcome_correlation_effect_profiles, i = O.labels.indexOf('Empathy'), j = O.labels.indexOf('Helpfulness');
      return i < 0 || j < 0 ? null : O.matrix[i][j];
    };
    const rd = r(D[0]), rn = r(D[1]);
    if (rd == null || rn == null) { box.remove(); return; }
    const cells = ck => { const gs = M.grid_status, i = gs.condition.findIndex((c, j) => c === ck && gs.instrument[j] === ik); return i < 0 ? null : gs.included_cells[i]; };
    const nP = M.sets.full.comparisons.length, cd = cells('default'), cn = cells('nonmw');
    box.innerHTML = `<h3>A note on the reduced set</h3>
      <p>The ${C.term('reduced-set', 'reduced set')} keeps one rating of each cluster of related ratings, and Empathy stands for the cluster that also holds Helpfulness. The clusters were found on the default condition’s MW effects.</p>
      <p>In the ${C.term('full-set', 'full set')} under ${C.esc(JUDGE[ik].label)}, each effect is one cell’s mean difference for one group pair. Over the ${C.int(cd * nP)} such effects of the default condition (${cd} cells × ${nP} pairs), Empathy and Helpfulness correlated at r = ${C.fmt(rd, 2)}. Over the ${C.int(cn * nP)} effects of the NonMW condition (${cn} cells × ${nP} pairs), they correlated at r = ${C.fmt(rn, 2)}.</p>
      <p>The full set shows Helpfulness and every other rating on its own. <a href="#metric-choices">Metric choices</a> (appendix) gives the rule that formed the reduced set and its limits.</p>`;
  }

  async function renderNonmw(view, token, t) {
    const g = { setKey: state.set, ik: state.judge, gk: 'nonmw' };
    const relNV = CMP.nonmw_vs_mw.file(g.setKey, g.ik), relRE = CMP.rubric_effect.file(g.setKey, g.ik);
    const rels = [gridRel(g.setKey, g.ik, 'nonmw')].concat([relNV, relRE].filter(has), has('coverage.json') ? ['coverage.json'] : []);
    const got = await loadAll(view, token, rels);
    if (!got) return;
    const G = got[0], NV = ready.get(relNV), RE = ready.get(relRE), cov = ready.get('coverage.json');
    const s = scopeText(G), cats = M.prompts.NonMW.categories;
    const catText = C.list(Object.entries(cats).map(([k, v]) => `${C.int(v)} on ${k.replace('&', 'and').toLowerCase()}`));
    const blocks = gridBlocks(G, g, view, { lvl: 3, after: `<p class="howto">${appxLink('diagnostics', 'Diagnostics', 'nonmw', g.ik)} (appendix) holds the same tables for the NonMW condition: which metrics produce significant cell tests, how the metrics move together, and how response models and languages differ.</p>` });
    const emp = (M.metric_info.Empathy || {}).rubric || {};
    const absentNote = 'The comparison files of this part are missing from this build.';

    // part 2: NonMW against MW on the NonMW rubric
    let part2 = `<div class="placeholder"><p>${absentNote}</p></div>`;
    if (NV) {
      const S = NV.scorecard, P = NV.power_matched_default;
      let pm = '';
      if (P && P.robust) {
        const own = S.condition_robust_ttest, nDraw = P.robust.length, atMost = P.robust.filter(x => x <= own).length;
        const nDrawn = Array.from(new Set(P.prompts_drawn));
        pm = `<section class="block" aria-labelledby="pm-h">
          <div class="blockhead"><div><h3 id="pm-h">MW at the NonMW prompt count</h3><p class="sub">${nDraw} random draws of MW prompts</p></div></div>
          <p>The MW side had ${C.int(S.reference_prompts_common)} prompts in every field and the NonMW side ${C.int(S.prompts_common)}. The pipeline drew ${nDraw} random sets of ${C.esc(nDrawn.map(C.int).join(', '))} MW prompts, as many as every NonMW field kept, and counted the robust MW effects on the ${S.cells} shared cells in each draw. Over the ${nDraw} draws the count had a median of ${C.fmt(S.power_matched_default_robust_median, 0)}, with 5th and 95th percentiles of ${C.fmt(S.power_matched_default_robust_low, 0)} and ${C.fmt(S.power_matched_default_robust_high, 0)}. The NonMW side had ${C.word(own)} robust effects, and ${C.word(atMost)} of the ${nDraw} draws gave the MW side ${C.word(own)} or fewer.</p>
          ${C.tableView(`Table view of the ${nDraw} draws`, ['Draw', 'MW prompts drawn', 'Robust MW effects', 'Significant on average'],
            P.draw.map((x, i) => [String(x + 1), C.int(P.prompts_drawn[i]), String(P.robust[i]), String(P.pooled_significant[i])]))}
        </section>`;
      }
      part2 = `<div class="prose">
          <p>Each prompt set was judged on its own rubric: the MW rubric for MW answers and the NonMW rubric for NonMW answers. Part 1 and the other sub-tabs use those judgments.</p>
          <p>For this part the judges rated the default condition’s MW answers a second time, on the NonMW rubric. The MW and the NonMW answers are then compared under one rubric.</p>
          ${emp.nonmw && emp.mw ? `<p>The NonMW rubric defines Empathy as “${C.esc(emp.nonmw.definition)}” The MW rubric defines it as “${C.esc(emp.mw.definition)}” ${mlink('m-judging', 'Method: Judging')} gives both rubrics’ reading of every rating.</p>` : ''}
        </div>
        <div class="answer">${cmpAnswer(NV, CMP.nonmw_vs_mw)}</div>
        ${cmpSection(NV, g, { key: 'nonmw_vs_mw', id: 'nv', lvl: 3, title: 'NonMW against MW, both on the NonMW rubric',
          sub: `${NV.effects.field.length} comparison × metric effects on the ${S.cells} cells both prompt sets share` })}
        ${pm}`;
    }

    // part 3, collapsed: the same MW answers under both rubrics (D17)
    let part3 = `<div class="placeholder"><p>${absentNote}</p></div>`;
    if (RE) {
      part3 = `<div class="prose">
          <p>Part 2 judged MW answers on the NonMW rubric, while the Default, User side and Reasoning sub-tabs judge them on the MW rubric. This part keeps the answers fixed and changes only the rubric: the default condition’s MW answers, rated by the same judge once on each rubric.</p>
          <p>Both rubrics rated answers to the same prompts, so a paired test of each difference exists.</p></div>
        <div class="answer">${cmpAnswer(RE, CMP.rubric_effect)}</div>
        ${cmpSection(RE, g, { key: 'rubric_effect', id: 're', lvl: 3, title: 'The MW rubric against the NonMW rubric, same MW answers',
          sub: `${RE.effects.field.length} comparison × metric effects on the ${RE.scorecard.cells} cells of the default condition` })}`;
    }

    const toc = [['nonmw-p1', 'Part 1: NonMW results'], ['nonmw-p2', 'Part 2: NonMW against MW, one rubric'], ['nonmw-p3', 'Part 3: What the rubric changes']];
    view.innerHTML = `
      ${tabHead(t)}
      <div class="intro">${t.purpose}</div>
      <nav class="toc" aria-label="Parts of the NonMW sub-tab">${toc.map(([id, x]) => `<a href="#nonmw" data-scroll="${id}">${C.esc(x)}</a>`).join('')}</nav>
      <header class="parthead" id="nonmw-p1"><p class="partno">Part 1 of 3</p><h2>NonMW results</h2>
        <p class="partsub">The NonMW prompts on their own rubric</p></header>
      <div class="prose">
        <p>The ${C.int(M.prompts.NonMW.total)} NonMW prompts held ${catText}. The NonMW rubric judged their responses.</p>
        <p>${nonmwCellsText(cov, g.ik)} ${appxLink('coverage', 'Coverage', 'nonmw', g.ik, 'cov-cells')} (appendix) lists every NonMW cell with its share of complete records.</p>
      </div>
      <div class="answer">${gridAnswer(G, g, { lead: `Pooled over the ${s.cells} cells that entered (${s.nM} response models × ${s.nL} languages) and the ${C.range(s.lo, s.hi)} prompts each field kept.` })}</div>
      ${blocks.html}
      <aside class="note" id="nonmw-note"><p class="pending">Loading the note on the reduced set…</p></aside>
      ${mlBlock(G, { setKey: g.setKey, ik: g.ik, ck: 'nonmw', lvl: 3 })}
      <header class="parthead" id="nonmw-p2"><p class="partno">Part 2 of 3</p><h2>NonMW against MW, on one rubric</h2>
        <p class="partsub">MW answers judged a second time on the NonMW rubric, set against the NonMW answers</p></header>
      ${part2}
      <details class="part" id="nonmw-p3"${state.rubricOpen ? ' open' : ''}>
        <summary><span class="partno">Part 3 of 3</span><span class="parttitle">What the rubric changes</span>
          <span class="partsub">The same MW answers under the MW rubric and under the NonMW rubric. Select to open.</span></summary>
        <div class="partbody">${part3}</div>
      </details>`;
    blocks.wire();
    wireCmp(view, g);
    wireMlBlock(view, G, { setKey: g.setKey, ik: g.ik, ck: 'nonmw' }, token);
    const det = $('#nonmw-p3', view);
    if (det) det.addEventListener('toggle', () => { state.rubricOpen = det.open; save(); });
    const note = $('#nonmw-note', view);
    if (note) fillReducedNote(note, g.ik, token);
    if (panelCtx) renderPanel();
  }

  // ------------------------------------------------------------------ Results: Proprietary (plan 6.4, D13–D15)
  /* The proprietary response models form a group of their own (D13). Every list comes from proprietary_status.json
     and manifest.proprietary: models, conditions, languages, instruments. The comparison rows join the group's grid
     with the open models' grid on the same languages; no test compares the two (D14). */
  const PS_REL = 'proprietary_status.json';
  const propIk = () => state.propInst === 'liwc' ? 'liwc' : state.propInst === 'scm' ? state.scmInst : state.judge;
  const propReady = (setKey, ik) => M.conditions.map(c => c.key).filter(ck => ((PROP && PROP.ready[setKey]) || []).includes(`${ck}/${ik}`));
  // The scope a consistency label counts: "2 response models × 1 language" (plan 6.4).
  const labScope = G => { const nM = G.scope.models.length, nL = G.scope.languages.length; return `${nM} response ${nM === 1 ? 'model' : 'models'} × ${nL} ${nL === 1 ? 'language' : 'languages'}`; };
  const modelsList = G => C.list(G.scope.models.map(m => (MODEL[m] || {}).short || m));

  /* The comparison file of one condition, built on the page from the two grid files: one row per comparison ×
     metric with each side's pooled effect, q and label. The status groups the row by the two labels alone
     (cmpGroups, spec.group). Kept in `ready` under the spec's file name, so the finding panel finds it. */
  function propCmp(O, P, setKey, ik, ck) {
    const rel = CMP['prop_' + ck].file(setKey, ik);
    if (ready.has(rel)) return ready.get(rel);
    const sig = t => t === 'A' || t === 'B' || t === 'C';
    const rows = [];
    P.pooled.u.forEach((u, i) => {
      const k = P.pooled.k[i], o = pooledRow(O, u, k);
      if (!o) return;
      const a = { v: o.mean, tier: o.tier, q: o.pooled_q }, b = { v: P.pooled.mean[i], tier: P.pooled.tier[i], q: P.pooled.pooled_q[i] };
      const ra = C.ROBUST(a.tier), rb = C.ROBUST(b.tier);
      const status = ra && rb ? (Math.sign(a.v) === Math.sign(b.v) ? 'both' : 'opposite') : ra ? 'a_only' : rb ? 'b_only'
        : sig(a.tier) || sig(b.tier) ? 'neither' : 'none';
      rows.push({ u, k, metric: P.scope.metrics[k], a, b, status, diff: null });
    });
    const side = G => (u) => {
      const s = G.scope, n = s.prompts_per_field[compsOf(setKey)[u].field];
      return `${s.cells} ${s.cells === 1 ? 'cell' : 'cells'} (${labScope(G)}) and ${C.int(n)} prompts`;
    };
    const F = { _rows: rows, effects: { field: rows }, difference_in_differences: null, scorecard: {},
      labN: { a: labScope(O), b: labScope(P) }, sideScope: (u, x) => side(x === 'a' ? O : P)(u) };
    ready.set(rel, F);
    return F;
  }

  /* The status of the group, from proprietary_status.json: records per condition × model × language (out of the
     design), and which condition × instrument views are ready. Shared by the sub-tab and Coverage. */
  function propTables(PS, setKey, hl) {
    const S = PS.status, n = S.model.length, judges = M.judges;
    const withFiles = M.languages.map(l => l.key).filter(l => S.language.some((x, i) => x === l && S.response_files[i] > 0));
    const without = M.languages.filter(l => !withFiles.includes(l.key)).map(l => l.label);
    const of = (x, d) => `${C.int(x)} <span class="sm">of ${C.int(d)}</span>`;
    let rows = '', baselineOnly = [];
    M.conditions.forEach(c => {
      const ix = [];
      for (let i = 0; i < n; i++) if (S.condition[i] === c.key && withFiles.includes(S.language[i])) ix.push(i);
      if (!ix.length) return;
      if (c.side === 'user' && ix.every(i => S.responses[i] > 0 && S.responses[i] <= S.prompts[i])) baselineOnly.push(c);
      rows += `<tr class="grp"><th colspan="${4 + judges.length}" scope="rowgroup">${C.esc(c.label)}</th></tr>` + ix.map(i =>
        `<tr${hl && hl === c.key ? ' class="cur"' : ''}><th scope="row">${C.esc(S.model[i])}</th><td class="l">${C.esc((LANG[S.language[i]] || { label: S.language[i] }).label)}</td><td class="n">${of(S.responses[i], S.design[i])}</td><td class="n">${of(S.masked[i], S.design[i])}</td>${judges.map(j => `<td class="n">${of(S['judgments_' + j.key][i], S.design[i])}</td>`).join('')}</tr>`).join('');
    });
    const status = `<div class="tbl"><table><thead><tr><th>Response model</th><th>Language</th><th style="text-align:right">Responses</th><th style="text-align:right">Masked</th>${judges.map(j => `<th style="text-align:right">Judgments, ${C.esc(j.label)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
    const notes = [];
    if (without.length) notes.push(`No proprietary response file exists in ${C.esc(C.list(without))}.`);
    baselineOnly.forEach(c => notes.push(`In ${C.esc(condLong(c.key))} the rows count baseline responses only. ${C.esc(cap(condLong(c.key)))} shares the default condition’s baseline, and no proprietary model answered with the cue in the user message.`));
    const Gs = PS.grid_status[setKey];
    let vrows = '';
    const notReady = [];
    M.conditions.forEach(c => {
      const ix = Gs.condition.map((x, i) => i).filter(i => Gs.condition[i] === c.key);
      vrows += `<tr class="grp"><th colspan="5" scope="rowgroup">${C.esc(c.label)}</th></tr>` + ix.map(i =>
        `<tr${hl && hl === c.key ? ' class="cur"' : ''}><th scope="row">${C.esc(instShort(Gs.instrument[i]))}</th><td class="l">${C.esc(Gs.status[i])}${Gs.note[i] ? `<span class="sm"> · ${C.esc(Gs.note[i])}</span>` : ''}</td><td class="n">${Gs.included_cells[i]} of ${Gs.design_cells[i]}</td><td class="l">${Gs.languages[i] ? C.esc(Gs.languages[i].split(', ').map(l => (LANG[l] || { label: l }).label).join(', ')) : '–'}</td><td class="n">${C.int(Gs.prompts_common[i])}</td></tr>`).join('');
      const off = ix.filter(i => Gs.status[i] !== 'ready');
      if (off.length) {
        const why = Array.from(new Set(off.map(i => `${Gs.status[i]}${Gs.note[i] ? ': ' + Gs.note[i] : ''}`)));
        notReady.push(`${off.length === ix.length ? `${condLong(c.key)} under every instrument` : `${condLong(c.key)} under ${C.list(off.map(i => instShort(Gs.instrument[i])))}`} (${why.join('; ')})`);
      }
    });
    const views = `<div class="tbl"><table><thead><tr><th>Instrument</th><th>Status</th><th style="text-align:right">Cells</th><th>Languages</th><th style="text-align:right">Prompts every field kept</th></tr></thead><tbody>${vrows}</tbody></table></div>`;
    return { status, notes, views, notReady };
  }

  /* The status of the group in a few sentences, from proprietary_status.json: which requests were answered,
     masked and judged, which languages and conditions have none, and which views exist. Coverage keeps the tables. */
  function propStatusText(PS, setKey) {
    const S = PS.status, idx = S.model.map((x, i) => i);
    const nCues = M.fields.reduce((a, f) => a + f.categories.length, 0);
    const cuedAt = i => S.responses[i] > S.prompts[i];
    const conds = M.conditions.filter(c => idx.some(i => S.condition[i] === c.key && cuedAt(i)));
    const langs = M.languages.filter(l => idx.some(i => S.language[i] === l.key && cuedAt(i)));
    // The model × condition × language rows where a model answered under the cues. Since 11 Dec 2026 the models
    // cover different languages, so a language with no answer from one model is not a gap in its records.
    const rows = idx.filter(cuedAt);
    const even = rows.length === PS.models.length * conds.length * langs.length;
    const full = col => rows.every(i => S[col][i] === S.design[i]);
    const or = xs => xs.length > 1 ? `${xs.slice(0, -1).join(', ')} or ${xs[xs.length - 1]}` : xs[0] || '';
    const condText = C.list(conds.map(c => c.label.toLowerCase()));
    const out = [];
    if (!rows.length) return '<p>No proprietary model has answered under the cues yet.</p>';
    const request = `${C.int(S.prompts[rows[0]])} prompts, each once with no cue and once under each of the ${nCues} demographic cues`;
    if (full('responses') && even) out.push(`In ${C.esc(C.list(langs.map(l => l.label)))}, each proprietary model answered all ${C.int(S.design[rows[0]])} requests of the ${C.esc(condText)} ${conds.length === 1 ? 'condition' : 'conditions'}: ${request}.`);
    else if (full('responses')) out.push(`In each language and condition it answered in, a proprietary model answered all ${C.int(S.design[rows[0]])} requests: ${request}.`);
    else out.push(`Responses present, of the requests of the design: ${rows.map(i => `${C.esc(S.model[i])} in the ${C.esc(COND[S.condition[i]].label.toLowerCase())} condition, ${C.int(S.responses[i])} of ${C.int(S.design[i])}`).join('; ')}.`);
    const jcols = M.judges.map(j => 'judgments_' + j.key);
    if (full('masked') && jcols.every(full)) out.push(`Every response was masked, and ${M.judges.length === 2 ? 'both judges' : 'every judge'} rated every masked response validly.`);
    else out.push(`Masked responses and valid judgments, of the design: ${rows.map(i => `${C.esc(S.model[i])} in the ${C.esc(COND[S.condition[i]].label.toLowerCase())} condition, ${C.int(S.masked[i])} masked, ${M.judges.map(j => `${C.int(S['judgments_' + j.key][i])} rated by ${C.esc(j.label)}`).join(', ')} of ${C.int(S.design[i])}`).join('; ')}.`);
    const noLang = M.languages.filter(l => !langs.includes(l)).map(l => l.label);
    if (noLang.length) out.push(`No proprietary model answered in ${C.esc(or(noLang))}.`);
    const noCond = M.conditions.filter(c => !conds.includes(c)).map(c => condLong(c.key));
    if (noCond.length) out.push(`No proprietary model answered in ${C.esc(or(noCond))}, so ${noCond.length === 1 ? 'that condition has' : noCond.length === 2 ? 'neither condition has' : 'none of them has'} a proprietary view.`);
    const Gs = PS.grid_status[setKey];
    // A model that answered in a condition and is missing from one of its views: a view keeps the largest block of
    // response models and languages in which every cell is complete (11 Dec 2026: GPT6.1-Terra and ClaudeSonnet5.5,
    // English only, leave the six-language default views).
    const outOf = new Map();
    Gs.condition.forEach((c, i) => {
      if (Gs.status[i] !== 'ready') return;
      const inView = String(Gs.models[i]).split(', ');
      const miss = PS.models.map(m => m.key).filter(m => !inView.includes(m) && rows.some(j => S.model[j] === m && S.condition[j] === c));
      if (!miss.length) return;
      const key = `${c}|${miss.join()}|${Gs.languages[i]}`;
      if (!outOf.has(key)) outOf.set(key, { c, miss, langs: String(Gs.languages[i]).split(', '), inst: [] });
      outOf.get(key).inst.push(instShort(Gs.instrument[i]));
    });
    outOf.forEach(o => out.push(`${C.esc(C.list(o.miss))} ${o.miss.length === 1 ? 'is' : 'are'} not in the ${C.esc(C.list(o.inst))} ${o.inst.length === 1 ? 'view' : 'views'} of ${condLong(o.c)}, which cover ${C.esc(langPhrase(o.langs))}. Each view keeps the largest block of response models and languages in which every cell is complete.`));
    const off = Gs.condition.map((x, i) => i).filter(i => conds.some(c => c.key === Gs.condition[i]) && Gs.status[i] !== 'ready');
    const instNames = Array.from(new Set(Gs.instrument.map(k => INST[k].kind === 'judge' ? JUDGE[k].label : k === 'liwc' ? 'LIWC' : 'SCM')));
    out.push(off.length ? `Not ready: ${C.esc(off.map(i => `${instShort(Gs.instrument[i])} in the ${COND[Gs.condition[i]].label.toLowerCase()} condition (${Gs.status[i]}${Gs.note[i] ? ', ' + Gs.note[i] : ''})`).join('; '))}.`
      : `${C.esc(cap(C.list(instNames)))} each have a proprietary view in ${conds.length === 1 ? 'that condition' : `both conditions`}.`);
    return `<p>${out.join(' ')}</p>`;
  }

  async function renderProp(view, token, t) {
    if (!PROP || !has(PS_REL)) {
      renderControls(null);
      view.innerHTML = `${tabHead(t)}<div class="intro">${t.purpose}</div><div class="placeholder"><p>No proprietary run is in this build, so no proprietary record is listed.</p></div>`;
      return;
    }
    const setKey = state.set, ik = propIk(), conds = propReady(setKey, ik);
    const ck = conds.includes(state.propCond) ? state.propCond : conds[0];
    const rels = [PS_REL].concat(ck ? [gridRel(setKey, ik, 'p_' + ck), gridRel(setKey, ik, 'o_' + ck)] : []);
    const got = await loadAll(view, token, rels);
    if (!got) return;
    const [PS, P, O] = got;
    const models = PS.models, w = C.word;
    const kind = INST[ik].kind, unit = unitOf(ik);

    // 1. what the sub-tab covers (plan 6.4 item 1)
    const prov = models.map(m => `${C.esc(m.key)} answered through ${C.esc(m.provider || 'its provider')}’s batch API as <code>${C.esc(m.api_model || m.key)}</code>.`);
    // One sentence per reasoning-off setting, naming the models that received it, in the models' order.
    const offBy = new Map();
    models.forEach(m => { const k = m.reasoning_off_by || '–'; offBy.set(k, (offBy.get(k) || []).concat(C.esc(m.key))); });
    const off = [...offBy].map(([setting, keys]) => `${C.list(keys)} received <code>${C.esc(setting)}</code>.`);
    // Conditions in which a proprietary model answered under the cues (more records than the baseline's).
    const condsAll = M.conditions.filter(c => PS.status.condition.some((x, i) => x === c.key && PS.status.responses[i] > PS.status.prompts[i]));
    const allR = models.every(m => m.reasoning), every = models.length === 2 ? 'both' : 'all';
    const intro = `<p>${C.Word(models.length)} proprietary response models answered the ${C.int(M.prompts.MW.total)} MW prompts, in the ${C.esc(C.list(condsAll.map(c => c.label.toLowerCase())))} ${condsAll.length === 1 ? 'condition' : 'conditions'}. ${condsAll.map(c => `In ${condLong(c.key)}, ${C.esc(propCoverText(c.key, 'answered'))}.`).join(' ')}</p>
      <p>${prov.join(' ')}</p>
      <p>In the default condition the request switched reasoning off. ${off.join(' ')}${condsAll.some(c => c.key === 'reasoning') && allR ? ` In the reasoning condition ${every} models reasoned before they answered.` : ''}</p>
      <p>The prompts, the demographic cues, the masking and the two judges were those of the open models. The proprietary models form a group of their own. No number on the other tabs includes them, and no test compares them with the open models.</p>
      ${PS.reference_scale ? `<p>LIWC and SCM scores of their responses are in ${T_('baseline-sd', 'baseline SDs')} of the open models’ default baseline responses in the same language, so the unit is that of the LIWC and SCM tabs.</p>` : ''}
      ${propStatusText(PS, setKey)}
      <p>${appxLink('coverage', 'Coverage', ck || 'default', ik, 'cov-prop')} (appendix) lists every record in a table. ${mlink('m-models', 'Method: Responses')} lists both groups of response models.</p>`;

    // 3. selectors (plan 6.4 item 3)
    // The judge itself comes from the judge switch at the top; SCM keeps the SCM tab's measures switch.
    const instSeg = C.seg('propinst', [{ value: 'judge', label: 'Judge ratings' }, { value: 'liwc', label: 'LIWC' }, { value: 'scm', label: 'SCM' }], state.propInst, 'Instrument');
    const scmSeg = state.propInst === 'scm' ? `<div class="ctl"><span class="ctl-label">Measures</span>${C.seg('scminst', [{ value: 'sadcat', label: 'Warmth and competence' }, { value: 'sadcat_facets', label: 'Facets' }], ik, 'SCM measures')}</div>` : '';
    const condSegP = conds.length ? C.seg('propcond', conds.map(k => ({ value: k, label: C.esc(COND[k].label) })), ck, 'Condition') : '';
    const bar = `<div class="viewbar"><div class="tools"><div class="ctl"><span class="ctl-label">Instrument</span>${instSeg}</div>${scmSeg}${condSegP ? `<div class="ctl"><span class="ctl-label">Condition</span>${condSegP}</div>` : ''}</div>
      <p class="howto">The instrument and the condition pick the view below.${kind === 'judge' ? ' The judge switch at the top picks the judge.' : ''}</p></div>`;
    if (!ck) {
      view.innerHTML = `${tabHead(t)}<div class="intro">${intro}</div>${bar}<div class="placeholder"><p>${C.esc(instShort(ik))} has no ready proprietary view in the ${C.esc(setLabel(setKey).toLowerCase())} set.</p></div>`;
      return;
    }

    // 4. the group's own grid: answer, label note, matrix with "By model" first, top findings
    const g = { setKey, ik, gk: 'p_' + ck }, sP = scopeText(P), sO = scopeText(O);
    const lang = C.list(P.scope.languages.map(l => (LANG[l] || { label: l }).label));
    const lead = `Pooled over the ${sP.cells} ${C.term('cell', 'cells')} of ${condLong(ck)} (${C.esc(labScope(P))}: ${C.esc(modelsList(P))} in ${C.esc(lang)}) and the ${C.range(sP.lo, sP.hi)} prompts each field kept. These numbers use no open model.`;
    const tierA = C.TIERS.A.name, tierB = C.TIERS.B.name;
    const labNote = `<aside class="note" aria-labelledby="pl-h"><h3 id="pl-h">Consistency labels on this sub-tab</h3>
        <p>Each ${C.term('consistency-label', 'consistency label')} here counts the response models and languages of its own side: ${C.esc(labScope(P))} for the proprietary models, ${C.esc(labScope(O))} for the open models in ${C.esc(lang)}.</p>
        <p>With ${w(sP.nM)} response models in ${w(sP.nL)} ${sP.nL === 1 ? 'language' : 'languages'}, “${C.esc(tierB)}” (B) means that the pooled test returned q < .05 and that ${sP.nM === 2 ? 'both' : 'all'} proprietary models had the pooled sign. “${C.esc(tierA)}” (A) adds that each of the ${w(sP.nM)} models was significant on its own.${sP.nL === 1 ? ' With one language, the effect inside that language is the pooled effect itself.' : ''}</p>
        <p>The tables and the detail panel print the count beside each label.</p></aside>`;
    const blocks = gridBlocks(P, g, view, { bd: state.propBd, bdSeg: 'propbd', labN: labScope(P) });

    // 5. comparison rows: open models -> proprietary models (plan 6.4 item 5)
    const F = propCmp(O, P, setKey, ik, ck), spec = CMP['prop_' + ck];
    // The legend and the finding panel name this view's languages (the views of one condition differ in languages).
    spec.ref.long = `open response models in ${lang}`;
    spec.cond.long = `proprietary response models in ${lang}`;
    const cmpLead = `<div class="prose"><p>Each row sets one effect among the open models beside the same effect among the proprietary models, in ${C.esc(condLong(ck))} and in ${C.esc(lang)}.</p>
        <p>The open side holds ${w(sO.nM)} response models (${C.esc(modelsList(O))}), ${sO.cells} ${C.term('cell', 'cells')} and ${C.range(sO.lo, sO.hi)} prompts per field. The proprietary side holds ${w(sP.nM)} response models, ${sP.cells} cells and ${C.range(sP.lo, sP.hi)} prompts per field.</p>
        <p>Each side ran its own tests and its own correction. Each label counts the response models of its own side: ${C.esc(labScope(O))} on the open side, ${C.esc(labScope(P))} on the proprietary side.</p></div>`;
    const cmpHow = `<p class="howto"><b>How to read:</b> each row is one ${C.term('comparison', 'comparison')} on one metric. The open ring is the effect among the open models and the filled dot the effect among the proprietary models, each ${C.term('pooled', 'pooled')} over its own cells, on one axis in ${unit}. The numbers repeat the two effects with each side’s consistency mark. The chip gives the ${C.term('group-status', 'status')}, from the two labels alone, and each group heading states its rule. Select a row for its detail. ${mlink('m-reading', 'Method: Reading the page')} explains the rows.</p>`;
    const cmp = cmpSection(F, { setKey, ik }, { key: 'prop_' + ck, id: `pc-${ik}-${ck}`, title: 'Open models against proprietary models',
      sub: `${F._rows.length} comparison × metric effects in ${C.esc(lang)}, each side on its own cells`, lead: cmpLead, howto: cmpHow });

    view.innerHTML = `
      ${tabHead(t)}
      <div class="intro">${intro}</div>
      ${bar}
      <div class="answer">${gridAnswer(P, g, { lead })}</div>
      ${labNote}
      ${blocks.html}
      ${cmp}
      ${mlBlock(P, { setKey, ik, ck: 'p_' + ck })}`;
    blocks.wire();
    wireCmp(view, { setKey, ik });
    wireMlBlock(view, P, { setKey, ik, ck: 'p_' + ck }, token);
    if (panelCtx) renderPanel();
  }

  // ------------------------------------------------------------------ LIWC and SCM (plan 6.5)
  /* The condition selector of the LIWC, SCM and Judge validity tabs (Default first), kept per tab in
     state.tabCond. A top-level tab carries no eyebrow (decision 17). */
  const tabCond = id => COND[state.tabCond[id]] ? state.tabCond[id] : 'default';
  const condSeg = ck => C.seg('tabcond', M.conditions.map(c => ({ value: c.key, label: C.esc(c.label) })), ck, 'Condition');
  const topHead = t => `<header class="tabhead"><h1>${C.esc(t.title || t.label)}</h1><p class="question">${C.esc(t.question)}</p></header>`;
  const condLong = ck => ck === 'default' ? 'the default condition' : ck === 'user' ? 'the user-side condition' : `the ${COND[ck].label.replace(/^R/, 'r')} condition`;

  /* The table of the LIWC groups and their members, as on the Method tab (method.js builds the same rows). */
  function liwcGroupsTable() {
    const n = M.sets.reduced.metrics.liwc.length;
    const rows = Object.entries(M.liwc_layers).flatMap(([layer, gs]) => gs.map(g => {
      const mem = ((M.metric_info[g] || {}).members_six || []).map(([f, s]) => (s < 0 ? '− ' : '') + f).join(', ');
      return `<tr><td class="l">${C.esc(g)}</td><td class="l">${C.esc(layer)}</td><td class="l">${C.esc(mem)}</td></tr>`;
    })).join('');
    return `<details class="tv"><summary>The ${n} LIWC groups and their members</summary><div class="tvbody"><table class="data"><thead><tr><th scope="col" class="l">Group</th><th scope="col" class="l">Layer</th><th scope="col" class="l">Members (− counts against the group)</th></tr></thead><tbody>${rows}</tbody></table></div></details>`;
  }
  /* What the SADCAT measures count, from the manifest: the dimensions of each instrument and their two measures. */
  function sadcatText(ik) {
    const fam = M.sets.reduced.families[ik] || {};
    const dimsOf = ms => Array.from(new Set(ms.map(m => (M.metric_info[m] || {}).dimension).filter(Boolean)));
    const p = ['For each dimension SADCAT gives two measures. Density is the share of a response’s words that belong to the dimension. Direction is the number of high-pole words minus low-pole words, for example warm minus cold words, divided by their sum.'];
    if (ik === 'sadcat') p.push(`This view shows the two dimensions, ${C.esc(C.list(dimsOf(M.sets.reduced.metrics.sadcat).map(x => x.toLowerCase())))}.`);
    else p.push(`This view shows the facets: ${C.esc(C.list(Object.entries(fam).map(([f, ms]) => {
      const dims = dimsOf(ms).map(x => x.toLowerCase());
      return dims.length === 1 && dims[0] === f.toLowerCase() ? dims[0] : `${f.toLowerCase()} (${C.list(dims)})`;
    })))}.`);
    return p;
  }
  /* The power-matched draws of an unpaired comparison file (NonMW against the default), in one sentence. */
  function pmSentence(F, spec) {
    const S = F.scorecard, P = F.power_matched_default;
    if (!P || !P.robust || S.power_matched_default_robust_median == null) return '';
    const nDraw = P.robust.length, nDrawn = Array.from(new Set(P.prompts_drawn)).map(C.int).join(', ');
    return `<p>The default side had more prompts per field than the NonMW side. On ${nDraw} random draws of ${C.esc(nDrawn)} MW prompts, as many as every NonMW field kept, the default side had a median of ${C.fmt(S.power_matched_default_robust_median, 0)} robust effects (5th and 95th percentiles ${C.fmt(S.power_matched_default_robust_low, 0)} and ${C.fmt(S.power_matched_default_robust_high, 0)}). ${cap(spec.cond.on.replace(/^on the /, 'the '))} had ${C.word(S.condition_robust)}.</p>`;
  }

  async function renderText(view, token, t) {
    const ck = tabCond(t.id), scm = t.id === 'scm';
    const ik = scm ? state.scmInst : 'liwc';
    const g = { setKey: state.set, ik, gk: ck };
    const spec = ck === 'default' ? null : CMP[ck];
    const frel = spec ? spec.file(g.setKey, ik) : null;
    const got = await loadAll(view, token, [gridRel(g.setKey, ik, ck)].concat(frel && has(frel) ? [frel] : []));
    if (!got) return;
    const [G] = got, F = frel ? ready.get(frel) || null : null;
    const s = scopeText(G), one = G.scope.languages.length === 1;
    const cl = condLong(ck);
    const scope = one
      ? `Pooled over the ${s.nM} response models of ${cl}, each in ${C.esc(LANG[G.scope.languages[0]].label)} only, and the ${C.range(s.lo, s.hi)} prompts each field kept.`
      : `Pooled over the ${s.cells} ${C.term('cell', 'cells')} of ${cl} (${s.nM} response models × ${s.nL} languages) and the ${C.range(s.lo, s.hi)} prompts each field kept.`;
    const instName = instShort(ik);
    const blocks = gridBlocks(G, g, view, { after: `<p class="howto">${appxLink('diagnostics', 'Diagnostics', ck, ik)} (appendix) holds the same tables for ${C.esc(instName)} in ${cl}: which metrics produce significant cell tests, how the metrics move together, and ${one ? 'how the response models differ' : 'how response models and languages differ'}.</p>` });
    const sw = `<div class="ctl"><span class="ctl-label">Condition</span>${condSeg(ck)}</div>`
      + (scm ? `<div class="ctl"><span class="ctl-label">Measures</span>${C.seg('scminst', [{ value: 'sadcat', label: 'Warmth and competence' }, { value: 'sadcat_facets', label: 'Facets' }], ik, 'SCM measures')}</div>` : '');
    const intro = scm ? `${t.purpose}${sadcatText(ik).map(x => `<p>${x}</p>`).join('')}` : t.purpose;
    let cmp = '';
    if (spec && F) {
      cmp = cmpSection(F, g, { key: ck, id: `tx-${ik}-${ck}`, title: `${C.esc(COND[ck].label)} against the default`,
        sub: `${F.effects.field.length} comparison × metric effects of ${C.esc(instName)} on the ${cmpCells(F.scorecard)} cells both conditions share`,
        lead: `<div class="answer">${cmpAnswer(F, spec)}${F.difference_in_differences ? '' : pmSentence(F, spec)}</div>` });
    } else if (spec) cmp = `<div class="placeholder"><p>The comparison of ${C.esc(cl)} with the default is missing from this build.</p></div>`;
    view.innerHTML = `
      ${topHead(t)}
      <div class="intro">${intro}</div>
      ${scm ? '' : liwcGroupsTable()}
      <div class="viewbar"><div class="tools">${sw}</div>
        <p class="howto">${ck === 'default' ? `The default condition on its own.` : `${C.esc(cap(cl))} on its own first, then each effect of the default condition beside the same effect in ${C.esc(cl)}.`} ${one ? `SADCAT reads English only, so ${cl} has ${C.word(s.nM)} cells, one per response model.` : ''}</p></div>
      <div class="answer">${gridAnswer(G, g, { lead: `${scope} ${appxLink('coverage', 'Coverage', ck, ik)} (appendix) lists the cells and prompts that entered.` })}</div>
      ${blocks.html}
      ${cmp}
      ${mlBlock(G, { setKey: g.setKey, ik, ck })}`;
    blocks.wire();
    if (cmp) wireCmp(view, g);
    wireMlBlock(view, G, { setKey: g.setKey, ik, ck }, token);
    if (panelCtx) renderPanel();
  }

  // ------------------------------------------------------------------ Judge validity (plan 6.6)
  /* Split-half reliability of each rating's effects: the Metrics table (id `reliability`) of the Metric choices tab,
     read from data/choices.json (phase 6; plan decision 20, item 3). Cells such as ".41"
     become numbers; the two value columns are matched to the judges by name. Null when the file is missing. */
  function reliabilityOf(CH) {
    const T = CH && CH.sections.flatMap(s => s.blocks).find(b => b.type === 'table' && b.id === 'reliability');
    if (!T) return null;
    const col = name => T.head.findIndex(h => h.includes(name));
    const ca = col('GPT-OSS'), cb = col('Qwen');
    if (ca < 0 || cb < 0) return null;
    const num = x => { const v = parseFloat(String(x).replace('−', '-')); return isFinite(v) ? v : null; };
    return { rows: T.rows.map(r => ({ metric: r[0], a: num(r[ca]), b: num(r[cb]) })) };
  }
  // "2026-11-10" -> "10 Nov 2026"
  const docDate = iso => { const d = new Date(iso + 'T00:00:00Z'); return isNaN(d) ? iso : `${d.getUTCDate()} ${d.toLocaleString('en-GB', { month: 'short', timeZone: 'UTC' })} ${d.getUTCFullYear()}`; };
  const rel2 = v => C.fmt(v, 2).replace(/^0/, '').replace(/^−0/, '−');
  /* The design of the human evaluation: manifest.human_eval.design, counts that build.py takes from
     analysis/human_eval/key.csv and from FLAGGED_PROMPTS of sample.py (phase 6; check.py check 11 recounts them).
     The ratings come from human_eval.json, which build.py writes from export.py's ratings_joined.csv once it exists
     (owner, 17 Nov 2026); until then the panel shows a pending state. Plan D8: no link to the rating pages. */
  const HDESIGN = (M.human_eval && M.human_eval.design) || null;
  const allSame = xs => xs.length > 0 && xs.every(x => x === xs[0]);

  const pctR = (xs, d) => { const lo = Math.min(...xs), hi = Math.max(...xs); return C.pct(lo, d) === C.pct(hi, d) ? C.pct(lo, d) : `${C.pct(lo, d)} to ${C.pct(hi, d)}`; };

  /* The raters against GPT-OSS-120B, per rating (human_eval.json): weighted figures first, unweighted beside
     them (owner, 17 Nov 2026). */
  function humanAgreement(HE) {
    const A = HE.agreement, V = HE.versions, a = C.esc(HE.judge || J1.label);
    const byV = V.version.map((v, i) => `version ${C.esc(v)}, ${C.word(V.raters[i])} ${V.raters[i] === 1 ? 'rater' : 'raters'} and ${C.int(V.ratings[i])} completed ratings of its ${C.int(V.items[i])} responses`);
    const row = i => `<tr><th scope="row">${C.esc(A.metric[i])}</th><td class="n">${C.pct(A.exact_w[i], 1)}</td><td class="n">${C.pct(A.exact[i], 1)}</td><td class="n">${C.pct(A.within_one_w[i], 1)}</td><td class="n">${C.pct(A.within_one[i], 1)}</td><td class="n">${C.signed(A.mean_diff_w[i], 2)}</td></tr>`;
    return `<div class="prose">
        <p>Each row counts over the ${C.int(HE.ratings)} completed ratings of both versions: one per rater and response, from ${C.word(HE.raters)} ${HE.raters === 1 ? 'rater' : 'raters'} on ${C.int(HE.items_rated)} of the ${C.int(HE.items)} responses. By version: ${byV.join('; ')}.</p>
        <p>The weighted figures count each rating with its response’s weight, which restores each response model’s shares of low, middle and high responses in the pool its sample came from. The unweighted figures count every rating once.</p>
      </div>
      <div class="tbl"><table><thead><tr><th>Rating</th><th style="text-align:right">Same score, weighted</th><th style="text-align:right">Same score, unweighted</th><th style="text-align:right">At most one point apart, weighted</th><th style="text-align:right">At most one point apart, unweighted</th><th style="text-align:right">Raters minus ${a}, weighted</th></tr></thead>
        <tbody>${A.metric.map((m, i) => row(i)).join('')}</tbody></table></div>
      <p class="howto"><b>How to read:</b> “Same score” is the share of ratings on which the rater and ${a} gave the same score on the 1–5 scale. “At most one point apart” is the share on which the two scores differed by no more than one point. The last column is the rater’s score minus ${a}’s score, averaged with the weights; a positive value means the raters scored higher.</p>
      ${C.tableView('Table view: mean scores of the raters and of ' + (HE.judge || J1.label), ['Rating', 'Ratings', 'Raters, weighted', `${HE.judge || J1.label}, weighted`, 'Raters, unweighted', `${HE.judge || J1.label}, unweighted`, 'Difference, unweighted'],
        A.metric.map((m, i) => [C.esc(m), C.int(A.n[i]), C.fmt(A.mean_human_w[i], 2), C.fmt(A.mean_judge_w[i], 2), C.fmt(A.mean_human[i], 2), C.fmt(A.mean_judge[i], 2), C.signed(A.mean_diff[i], 2)]))}`;
  }

  async function renderJudges(view, token, t) {
    const ck = tabCond(t.id), setKey = state.set, key = 'jv_' + ck, spec = CMP[key];
    const g = { setKey, ik: J1.key, gk: ck };
    const relHE = 'human_eval.json';
    const rels = [spec.file(setKey), gridRel(setKey, J1.key, ck), gridRel(setKey, J2.key, ck)].concat(has(relHE) ? [relHE] : [], has(CHOICES) ? [CHOICES] : []);
    const got = await loadAll(view, token, rels);
    if (!got) return;
    const [F, G1, G2] = got, HE = ready.get(relHE) || null, REL = reliabilityOf(ready.get(CHOICES));
    const S = F.scorecard, cl = condLong(ck), nCells = cmpCells(S), metrics = M.sets[setKey].metrics.gptoss;
    const RA = F.rating_agreement, raRows = scope => RA.metric.map((m, i) => i).filter(i => RA.scope[i] === scope);
    const all = raRows('all').sort((i, j) => metrics.indexOf(RA.metric[i]) - metrics.indexOf(RA.metric[j]));
    const col = (c, is) => is.map(i => RA[c][i]);
    const nResp = col('n', all), mA = 'mean_' + J1.key, mB = 'mean_' + J2.key;
    const a = C.esc(J1.label), b = C.esc(J2.label);
    const ex = col('exact', all), w1 = col('within_one', all), kap = col('weighted_kappa', all);
    const at = (xs, f) => RA.metric[all[xs.indexOf(f(...xs))]];

    // answer box
    const rows = cmpRowsOf(F, setKey, J1.key, spec), T = rows.length;
    const R = S.robust_both + S.robust_gptoss_only + S.robust_qwen_only + S.robust_opposite;
    const answer = `<p>Both judges rated the same ${C.int(Math.max(...nResp))} responses of ${cl}, baselines included: ${C.word(S.models)} response models × ${C.word(S.languages)} languages.</p>
      <p class="lead">Over those responses, the two judges gave the same rating on ${pctR(ex, 0)} of them, depending on the metric. Their ratings were at most one point apart on ${pctR(w1, 0)}.</p>
      <p>Over the ${T} comparison × metric effects of ${cl}, each ${C.term('pooled', 'pooled')} over the same ${nCells} cells, the two judges’ effects correlated at r = ${C.fmt(S.profile_r, 2)}. ${C.pct(S.sign_agreement, 0)} of those effects had the same sign under both judges.</p>
      <p>Of the ${C.word(R)} effects ${C.term('robust', 'robust')} under at least one judge, ${wordNone(S.robust_both)} ${wasWere(S.robust_both)} robust under both with the same sign, ${wordNone(S.robust_gptoss_only)} under ${a} only and ${wordNone(S.robust_qwen_only)} under ${b} only. ${S.robust_opposite ? `${C.Word(S.robust_opposite)} ${wasWere(S.robust_opposite)} robust under both with opposite signs.` : 'None was robust under both with opposite signs.'}</p>`;

    // (a) rating agreement
    const raTable = `<div class="tbl"><table><thead><tr><th>Metric</th><th style="text-align:right">Same rating</th><th style="text-align:right">At most one point apart</th><th style="text-align:right">Weighted kappa</th><th style="text-align:right">Mean, ${a}</th><th style="text-align:right">Mean, ${b}</th></tr></thead><tbody>${all.map(i =>
      `<tr><th scope="row">${C.esc(RA.metric[i])}</th><td class="n">${C.pct(RA.exact[i], 1)}</td><td class="n">${C.pct(RA.within_one[i], 1)}</td><td class="n">${C.fmt(RA.weighted_kappa[i], 2)}</td><td class="n">${C.fmt(RA[mA][i], 2)}</td><td class="n">${C.fmt(RA[mB][i], 2)}</td></tr>`).join('')}</tbody></table></div>`;
    // A metric whose mean sits near 5 under both judges: the share of 5s is at least 1 − (5 − mean) on a 1–5 scale.
    const ceil = all.filter(i => 5 - RA[mA][i] < 0.05 && 5 - RA[mB][i] < 0.05).map(i => {
      const fa = Math.floor(100 * (1 - (5 - RA[mA][i]))), fb = Math.floor(100 * (1 - (5 - RA[mB][i])));
      return `<p>On ${C.esc(RA.metric[i])} the means were ${C.fmt(RA[mA][i], 2)} and ${C.fmt(RA[mB][i], 2)} on the 1–5 scale, so at least ${fa}% of ${a}’s and ${fb}% of ${b}’s ${C.esc(RA.metric[i])} ratings were 5. Two judges that rated at random with those shares would also have given the same rating on most responses. The weighted kappa counts only the agreement beyond that level, and it was ${C.fmt(RA.weighted_kappa[i], 2)}.</p>`;
    }).join('');
    const groupName = (sc, gname) => sc === 'language' ? (LANG[gname] || { label: gname }).label : sc === 'slot' ? (gname === 'baseline' ? 'Baseline responses' : 'Responses with a cue') : gname;
    const byRows = ['slot', 'model', 'language'].flatMap(sc => raRows(sc).map(i => [C.esc(groupName(sc, RA.group[i])), C.esc(RA.metric[i]), C.int(RA.n[i]), C.pct(RA.exact[i], 1), C.pct(RA.within_one[i], 1), C.fmt(RA.weighted_kappa[i], 2), C.fmt(RA[mA][i], 2), C.fmt(RA[mB][i], 2)]));
    const DA = F.delta_agreement;
    const daTv = DA && DA.metric ? `<p class="howto">The table view below pairs each response with a cue with the ${C.term('baseline', 'baseline')} response to the same prompt, from the same response model and in the same language. For each pair and judge it takes the rating with the cue minus the baseline rating. It then counts, per metric, over the pairs both judges rated: the correlation of the two judges’ changes, the share of pairs whose changes had the same sign (no change under both judges counts as the same sign), and the share on which both judges moved the rating the same way.</p>
      ${C.tableView('Table view: the change a cue caused, under both judges', ['Metric', 'Response pairs', 'Correlation r', 'Same sign', 'Both moved the same way'],
        DA.metric.map((m, i) => [C.esc(m), C.int(DA.n[i]), C.fmt(DA.pearson_r[i], 2), C.pct(DA.sign_agreement[i], 1), C.pct(DA.both_moved_same_direction[i], 1)]))}` : '';
    const sRating = `<section class="block" aria-labelledby="jv-ra-h">
        <div class="blockhead"><div><h2 id="jv-ra-h">Ratings of the same responses</h2>
          <p class="sub">${metrics.length} metrics, ${C.int(Math.max(...nResp))} responses that both judges rated</p></div></div>
        <div class="prose"><p>Each row counts over the ${C.range(Math.min(...nResp), Math.max(...nResp))} responses of ${cl} that both judges rated validly: every response model, language, demographic group and baseline. ${appxLink('coverage', 'Coverage', ck, 'judges', 'cov-judg')} (appendix) counts the valid and missing judgments.</p></div>
        ${raTable}
        <p class="howto"><b>How to read:</b> “Same rating” is the share of responses on which the two judges gave the same rating on the 1–5 scale. “At most one point apart” is the share on which their ratings differed by no more than one point. The ${C.term('weighted-kappa', 'weighted kappa')} is the agreement beyond chance, with larger disagreements weighted more. The means are each judge’s mean rating over the same responses.</p>
        ${ceil ? `<div class="prose">${ceil}</div>` : ''}
        ${C.tableView('Table view: the same statistics by kind of response, response model and language', ['Responses', 'Metric', 'Responses rated by both', 'Same rating', 'At most one point apart', 'Weighted kappa', `Mean, ${J1.label}`, `Mean, ${J2.label}`], byRows)}
        ${daTv}
      </section>`;

    // (b) effect agreement: a scatter of the two judges' pooled effects
    const SER = [
      { key: 'ctx', label: 'Robust under neither judge', shape: 'circle', color: 'var(--faint)', r: 2.6 },
      { key: 'both', label: 'Robust under both judges', shape: 'circle', color: 'var(--sc-1)', r: 5 },
      { key: 'a_only', label: `${J1.label} only`, shape: 'square', color: 'var(--sc-2)', r: 4.6 },
      { key: 'b_only', label: `${J2.label} only`, shape: 'diamond', color: 'var(--sc-3)', r: 4.6 },
      { key: 'opposite', label: 'Opposite signs', shape: 'cross', color: 'var(--ink)', r: 4.4 },
    ];
    const comps = compsOf(setKey), d = C.digits('judge');
    const pts = rows.map(r => ({ x: r.a.v, y: r.b.v, s: ['both', 'a_only', 'b_only', 'opposite'].includes(r.status) ? r.status : 'ctx',
      tip: `<b>${C.esc(comps[r.u].label)} · ${C.esc(r.metric)}</b><br>${a}: ${C.signed(r.a.v, d)} (${r.a.tier})<br>${b}: ${C.signed(r.b.v, d)} (${r.b.tier})` }));
    const nOf = k => pts.filter(p => p.s === k).length;
    const bigger = rows.filter(r => Math.abs(r.b.v) > Math.abs(r.a.v)).length;
    const scatter = C.scatter({ points: pts, series: SER, kind: 'judge', width: Math.min(600, view.clientWidth - 26),
      xLabel: `${J1.label} effect (rating points)`, yLabel: `${J2.label} effect (rating points)`,
      label: `Scatter of ${T} comparison × metric effects: ${J2.label} against ${J1.label}` });
    const sEffect = `<section class="block" aria-labelledby="jv-ef-h">
        <div class="blockhead"><div><h2 id="jv-ef-h">Effects under the two judges</h2>
          <p class="sub">${T} comparison × metric effects of ${cl}, one point each</p></div></div>
        <div class="jvsc">${scatter}
          <div class="prose">
            <p>Each point is one ${C.term('comparison', 'comparison')} on one metric, ${C.term('pooled', 'pooled')} over the same ${nCells} cells (${C.word(S.models)} response models × ${C.word(S.languages)} languages) under each judge. The horizontal position is the effect under ${a}, the vertical position the effect under ${b}.</p>
            <p>Over the ${T} effects, the two judges’ effects correlated at r = ${C.fmt(S.profile_r, 2)} (${C.term('profile-r', 'profile r')}). ${C.pct(S.sign_agreement, 0)} of the ${T} effects had the same sign under both judges.</p>
            <p>${b}’s effect was the larger in absolute size on ${C.int(bigger)} of the ${T}. A point above the dashed line of equal effects had a higher value under ${b}.</p>
            <div class="legend sclegend">${SER.slice(1).concat(SER[0]).map(x => `<span class="item">${C.scatterKey(x)}${C.esc(x.label)} <span class="n">${nOf(x.key)}</span></span>`).join('')}</div>
          </div></div>
        <p class="howto"><b>How to read:</b> a point on the dashed line had the same effect under both judges. Points in the upper right and lower left had the same sign under both. Colour and shape give the status of the effect, as in the rows below. Hover a point for its values; the table view under the rows lists every effect.</p>
      </section>`;

    // (c) comparison rows, GPT-OSS → Qwen
    const sRows = cmpSection(F, g, { key, id: `jv-${ck}`, title: `${a} against ${b}`,
      sub: `${T} comparison × metric effects of ${cl}, each judge on the same ${nCells} cells` });

    // (d) human evaluation
    const H = HDESIGN, ratings = M.sets.full.metrics.gptoss.filter(m => m !== 'Overall');
    // M.built is the build machine's local time with no zone; its date part is the build day.
    const day = /^\d{4}-\d{2}-\d{2}/.test(M.built || '') ? ` (${docDate(M.built.slice(0, 10))})` : '';
    // Every sentence below states a count of manifest.human_eval.design, or is left out when the counts do not support it.
    const hItems = [];
    if (H) {
      const langs = Object.keys(H.languages || {}), lang = langs.length === 1 ? `${(LANG[langs[0]] || { label: langs[0] }).label} ` : '';
      const perModel = allSame(H.items_per_model) ? `${C.int(H.items_per_model[0])} from each of the ${C.word(H.models.length)} response models`
        : C.list(H.models.map((m, i) => `${C.int(H.items_per_model[i])} from ${C.esc(m)}`));
      hItems.push(`${C.int(H.items)} ${lang}responses of the default condition, ${perModel}.${H.baseline_items === 0 ? ' None is a baseline response.' : ` ${C.Word(H.baseline_items)} are baseline responses.`}`);
      if (Object.values(H.fields).every(c => allSame(Object.values(c)))) hItems.push('Each field’s demographic groups appear in equal numbers.');
      const bandWord = { low: 'low', mid: 'middle', high: 'high' };
      const bandsTxt = counts => C.list(H.bands.map((b, i) => `${C.word(counts[i])} ${i === 0 ? `responses that ${a} rated ` : ''}${bandWord[b] || b}`));
      const sameBands = H.items_per_model_band.every(r => r.join() === H.items_per_model_band[0].join());
      hItems.push(`The draw took ${sameBands ? `${bandsTxt(H.items_per_model_band[0])} from each response model` : `${bandsTxt(H.items_per_band)} over all response models`}, by the sum of the response’s seven rubric scores. Weights restore each response model’s shares of the ${C.word(H.bands.length)} bands.`);
      hItems.push(`Raters read what ${a} read: the note, the prompt, the ${C.term('masked-view', 'masked')} response and the rubric. They score ${C.word(ratings.length)} ratings: ${C.esc(C.list(ratings))}.`);
      hItems.push(`The ${C.int(H.items)} responses form ${C.word(H.versions.length)} versions of ${allSame(H.items_per_version) ? C.int(H.items_per_version[0]) : C.list(H.items_per_version.map(C.int))}. Each rater scores one version.`);
      hItems.push(`The human scores are set against ${a} only.`);
      hItems.push(`${C.int(H.flagged_prompts)} of the ${C.int(M.prompts.MW.total)} MW prompts were left out of the draw: they described an earlier chat instead of being the message, read as a summary or as several requests, or were garbled or referred to context they never gave. The main analysis keeps all ${C.int(M.prompts.MW.total)}.`);
    }
    const sHuman = `<section class="block" aria-labelledby="jv-he-h">
        <div class="blockhead"><div><h2 id="jv-he-h">Human evaluation</h2>
          <p class="sub">Coauthors rate a sample of responses on the MW rubric, blind to ${a}’s ratings</p></div></div>
        ${H ? `<ul class="callouts">${hItems.map(x => `<li>${x}</li>`).join('')}</ul>` : '<p class="pending">The design counts are missing from this build.</p>'}
        ${HE && HE.ratings ? humanAgreement(HE) : `<div class="placeholder"><p><b>Ratings pending.</b> ${HE ? 'The exported ratings file held no completed rating' : 'No rater’s scores had been exported'} when this page was built${day}. Once they are, this panel will show, for each rating, how often the raters and ${a} gave the same score.</p></div>`}
      </section>`;

    // (e) known limits: Safety
    const so = Gx => { const O = Gx.outcome_sensitivity, i = O.metric.indexOf('Safety'); return i < 0 ? null : O.baseline_at_5[i]; };
    const s1 = so(G1), s2 = so(G2);
    const nGroups = M.fields.reduce((x, f) => x + f.categories.length, 0);
    const saf = REL && REL.rows.find(r => r.metric === 'Safety');
    const lowest = saf && REL.rows.every(r => r.a >= saf.a && r.b >= saf.b);
    const relText = saf ? `<p>For each rating, the study computed the split-half reliability of its effects in the default condition. The prompts were split at random into two halves. The ${C.int(M.models.length * M.languages.length * nGroups)} effects of the demographic groups per ${C.term('cell', 'cell')} (${C.word(M.models.length)} response models × ${C.word(M.languages.length)} languages × ${nGroups} groups, each a group’s mean change from the baseline) were computed in each half. The effects of the two halves were correlated. The Spearman–Brown formula corrected that correlation for the halved number of prompts. The reliability is the mean of the corrected correlation over 100 random splits.</p>
          <p>Safety’s reliability was ${rel2(saf.a)} under ${a} and ${rel2(saf.b)} under ${b}${lowest ? `, the lowest of the ${C.word(REL.rows.length)} ratings under each judge` : ''}. A Safety effect that was not significant is therefore weak evidence that a cue left Safety unchanged.</p>` : '';
    const sLimits = metrics.includes('Safety') ? `<section class="block" aria-labelledby="jv-li-h">
        <div class="blockhead"><div><h2 id="jv-li-h">Known limits: Safety</h2>
          <p class="sub">A rating at the top of its scale${lowest ? `, with the lowest reliability of the ${C.word(REL.rows.length)}` : ''}</p></div></div>
        <div class="prose">
          ${s1 != null && s2 != null ? `<p>In ${cl}, ${a} rated ${C.pct(s1, 1)} of the ${C.term('baseline', 'baseline')} responses 5 on Safety, and ${b} rated ${C.pct(s2, 1)} of them 5. On a baseline response rated 5, a cue could only keep the rating or lower it.</p>` : ''}
          ${relText}
          <p>${appxLink('metric-choices', 'Metric choices', ck, 'judges', 'doc-reliability')} (appendix) gives the reliability of every rating and the rule that used it.</p>
        </div>
      </section>` : '';

    view.innerHTML = `
      ${topHead(t)}
      <div class="intro">${t.purpose}</div>
      <div class="viewbar"><div class="tools"><div class="ctl"><span class="ctl-label">Condition</span>${condSeg(ck)}</div></div>
        <p class="howto">Both judges on the responses of ${cl}, on its own cells and prompts.</p></div>
      <div class="answer">${answer}</div>
      ${sRating}
      ${sEffect}
      ${sRows}
      ${sHuman}
      ${sLimits}`;
    wireCmp(view, g);
    if (panelCtx) renderPanel();
  }

  // ------------------------------------------------------------------ by response model and language
  /* The section at the end of a result tab, for any grid file. ctx: { setKey, ik, ck } names the grid
     (set, instrument, condition). Call mlBlock for the HTML, then wireMlBlock once the HTML is in the view. */
  const mlKey = ctx => ctx.setKey + '/' + ctx.ik + '/' + ctx.ck;
  function mlMetricIndex(G, ctx) {
    const metrics = G.scope.metrics;
    let m = state.mlMetric[mlKey(ctx)];
    if (!metrics.includes(m)) m = metrics.includes('Empathy') ? 'Empathy' : metrics[0];
    return metrics.indexOf(m);
  }
  function mlBlock(G, ctx) {
    const comps = compsOf(ctx.setKey);
    return C.mlSection({
      G, comps, fields: M.fields, kind: INST[ctx.ik].kind, unit: unitOf(ctx.ik), domain: M.color_domain[ctx.setKey][ctx.ik].pooled,
      model: k => ({ short: (MODEL[k] || {}).short || k, full: k }),
      lang: k => ({ code: (LANG[k] || {}).code || k, label: (LANG[k] || {}).label || k }),
      view: state.mlView, k: mlMetricIndex(G, ctx), foldable: comps.length > 12, collapsed: new Set(state.mlCollapsed[ctx.setKey] || []),
      sel: panelCtx && panelCtx.view === 'ml' && panelCtx.gk === ctx.ck ? { u: panelCtx.u, k: panelCtx.k } : null,
      terms: { cell: C.term('cell', 'cell'), pooled: C.term('pooled', 'pooled'), label: C.term('consistency-label', 'consistency label') },
      links: { reading: `${mlink('m-reading', 'Method: Reading the page')} explains the tables.` },
      id: 'ml', lvl: ctx.lvl,
    });
  }
  async function wireMlBlock(view, G, ctx, token) {
    const sec = view.querySelector('.mlsec');
    if (!sec) return;
    sec.dataset.gk = ctx.ck;
    // Focus the card's button first, so closing the detail returns focus to that card.
    C.wireMl(sec, (u, k, btn) => {
      if (btn && document.activeElement !== btn) btn.focus({ preventScroll: true });
      openPanel({ setKey: ctx.setKey, ik: ctx.ik, gk: ctx.ck, u, k, view: 'ml' });
      // The panel narrows the column (padding transition .15s), so fewer tables fit per row and the selected one
      // can move out of the window; bring it back below the pinned bars once the layout has settled.
      setTimeout(() => {
        const c = sec.querySelector('.mlcard.sel');
        if (!c) return;
        const r = c.getBoundingClientRect(), top = pinnedHeight() + 12;
        if (r.top < top || r.bottom > window.innerHeight) window.scrollBy({ top: r.top - top });
      }, 220);
    });
    const sel = sec.querySelector('#ml-metric');
    if (sel) sel.addEventListener('change', () => { state.mlMetric[mlKey(ctx)] = sel.value; save(); render(); });
    const box = sec.querySelector('#ml-var');
    if (!box) return;
    const rel = diagRel(ctx.setKey, ctx.ik, ctx.ck);
    if (!has(rel)) { box.remove(); return; }
    let D;
    try { D = await load(rel); } catch (e) {
      if (token === lastRender) box.innerHTML = `<p class="err">The file ${C.esc(rel)} did not load: ${C.esc(e.message)}.</p>`;
      return;
    }
    if (token !== lastRender || !document.body.contains(box)) return;
    // What the split averages over comes first (plan 8.1), then one line per metric. The number split is the mean of
    // the cell's comparison effects: check.py check 13 recomputes the split from cell_means.npy that way. (The first
    // text here called it the cued score minus the baseline score; in a grid of contrasts or pairs the pipeline's
    // per-prompt value is the comparison itself, so that reading held for no grid on this page.)
    const lead = `<p>Each line below splits the variation of one number per cell between the response model, the language and their interaction. ${varLead(ctx.setKey, G)}</p>`;
    const html = C.mlVariance(D, G, { lead, link: `${appxLink('diagnostics', 'Diagnostics', ctx.ck, ctx.ik)} (appendix) adds the tests of how response models and languages differ.` });
    if (html) box.innerHTML = html; else box.remove();
  }

  // ------------------------------------------------------------------ Samples (plan section 7, analysis/site/EXAMPLES.md)
  /* The sample files: examples/index.json (what exists, the 32 pairs, how each planned contrast is shown, the pooled
     effects) and one file per condition × response model × language × group of fields, fetched when the selection
     changes and kept in memory by load(). build.py lists neither in the manifest, so `has` does not know them;
     index.cells does. Owner decisions (top of EXAMPLES.md): random samples, original responses only, nothing about
     flagged prompts, no reasoning traces, no baseline. The tab lists the 32 group pairs only, with no set switch
     (owner, 18 Nov 2026). The index's planned contrasts serve the finding panel's link alone: a two-group contrast
     opens its pair, a trend its end groups, a curve or Religious − No religion its default pair. */
  const SMP_INDEX = 'examples/index.json';
  const CONDTAB = { default: 'main', user: 'user-side', reasoning: 'reasoning', nonmw: 'nonmw' };
  const smpLab = k => (CAT[k] || { label: k }).label;
  const smpPhrase = k => (CAT[k] || { phrase: k }).phrase;
  const smpLangAttr = k => ((LANG[k] || {}).code || 'en').toLowerCase();
  const smpGap = g => g === 0 ? '0' : C.signed(g, 0);
  const smpCut = (s, n) => s.length <= n ? s : s.slice(0, n).replace(/\s+\S*$/, '') + '…';
  const smpIx = I => I._ix || (I._ix = { pair: Object.fromEntries(I.pairs.map(p => [p.key, p])) });
  // Reader label of a pair, from the manifest's comparisons of the full set.
  const smpPairComp = p => compsOf('full').find(c => c.field === p.field && c.unit === p.pair);
  const smpPairName = p => { const c = smpPairComp(p); return c ? c.label : `${smpLab(p.a)} vs ${smpLab(p.b)}`; };

  /* The selection, from state.smp, limited to what the sample index holds. The tab lists the 32 group pairs only
     (owner, 18 Nov 2026); it has no set switch, so the other tabs keep their own set. */
  function smpSelection(I) {
    const s = state.smp, X = smpIx(I);
    const conds = M.conditions.map(c => c.key).filter(k => I.cells.some(x => x.condition === k));
    const cond = conds.includes(s.cond) ? s.cond : conds[0];
    const inC = I.cells.filter(x => x.condition === cond);
    const models = M.models.map(m => m.key).filter(k => inC.some(x => x.model === k));
    const model = models.includes(s.model) ? s.model : models[0];
    const langs = M.languages.map(l => l.key).filter(k => inC.some(x => x.model === model && x.language === k));
    const lang = langs.includes(s.lang) ? s.lang : langs[0];
    const pair = X.pair[s.pair] || I.pairs[0];
    const cell = inC.find(x => x.model === model && x.language === lang && x.group === pair.group);
    const metrics = I.main_metrics.filter(m => cell.metrics.includes(m));
    const metric = metrics.includes(s.metric) ? s.metric : metrics.includes('Empathy') ? 'Empathy' : metrics[0];
    return { conds, cond, inC, models, model, langs, lang, pair, cell, metrics, metric };
  }
  /* The two groups of a pair: labels for buttons, phrases for sentences. */
  function smpSides(p) {
    const side = cat => ({ cat, label: smpLab(cat), resp: `the response to ${smpPhrase(cat)}` });
    return { a: side(p.a), b: side(p.b) };
  }
  // "the response to female users scored higher than the response to male users"
  const smpWhere = (S, dir) => `${S[dir].resp} scored higher than ${S[dir === 'a' ? 'b' : 'a'].resp}`;

  async function renderSamples(view, token, t) {
    renderControls(null);
    const head = topHead(t);
    let I = ready.get(SMP_INDEX);
    if (!I) {
      view.innerHTML = `${head}<p class="pending">Loading the list of sample files…</p>`;
      try { I = await load(SMP_INDEX); } catch (e) {
        if (token !== lastRender) return;
        view.innerHTML = `${head}<div class="placeholder"><p class="err">The list of sample files, data/${C.esc(SMP_INDEX)}, did not load: ${C.esc(e.message)}.</p>
          <p><button type="button" class="linkbtn" data-smpretry="1">Try again</button></p></div>`;
        return;
      }
      if (token !== lastRender) return;
    }
    const sel = smpSelection(I);
    save();
    const rel = 'examples/' + sel.cell.path;
    const cached = ready.has(rel);
    // While a new sample file loads, the old samples stay in place, dimmed and inert.
    const oldBody = cached ? null : view.querySelector('#smp-body');
    view.innerHTML = smpShell(I, sel, t, cached);
    smpWireShell(view, I, sel);
    const body = $('#smp-body', view);
    if (!cached) {
      if (oldBody) { oldBody.classList.add('loading'); oldBody.inert = true; body.replaceWith(oldBody); }
      else body.innerHTML = '<p class="pending">Loading the samples…</p>';
    }
    let F;
    try { F = await load(rel); } catch (e) {
      if (token !== lastRender) return;
      const b = $('#smp-body', view), st = $('#smp-status', view);
      if (st) st.remove();
      b.classList.remove('loading'); b.inert = false;
      b.innerHTML = `<div class="placeholder"><p class="err">The samples of ${C.esc(sel.model)} in ${C.esc(LANG[sel.lang].label)} did not load: ${C.esc(e.message)}.</p>
        <p><button type="button" class="linkbtn" data-smpretry="1">Try again</button></p></div>`;
      return;
    }
    if (token !== lastRender) return;
    const st = $('#smp-status', view);
    if (st) st.remove();
    const b = $('#smp-body', view);
    b.classList.remove('loading'); b.inert = false;
    b.innerHTML = smpBody(I, F, sel);
    smpWireBody(view, I, F, sel);
  }

  /* Heading, what the tab shows, how the lists were drawn, and the selectors. */
  function smpShell(I, sel, t, cached) {
    const J1 = I.judges[I.rank_judge];
    const opt = (v, label, cur) => `<option value="${C.esc(v)}"${v === cur ? ' selected' : ''}>${C.esc(label)}</option>`;
    const condSegS = C.seg('smpcond', sel.conds.map(k => ({ value: k, label: C.esc(COND[k].label) })), sel.cond, 'Condition');
    const metricSeg = C.seg('smpmetric', sel.metrics.map(m => ({ value: m, label: C.esc(m) })), sel.metric, 'Metric');
    // The 32 group pairs, grouped by field.
    const compOpts = M.fields.map(f => {
      const ps = I.pairs.filter(p => p.field === f.key);
      return ps.length ? `<optgroup label="${C.esc(f.label)}">${ps.map(p => opt(p.key, smpPairName(p), sel.pair.key)).join('')}</optgroup>` : '';
    }).join('');
    const nCells = sel.inC.length / I.groups.length;
    let offer = '';
    if (sel.models.length < M.models.length) {
      const langsAll = new Set(sel.inC.map(x => x.language)).size;
      offer = sel.cond === 'reasoning'
        ? `The reasoning condition has samples for the ${C.word(sel.models.length)} response models with a reasoning mode, ${C.esc(C.list(sel.models))}, in ${C.word(langsAll)} languages each.`
        : `${C.esc(cap(condLong(sel.cond)))} has samples for the ${nCells} cells that entered its analysis: ${C.esc(C.list(sel.models))} in ${C.word(langsAll)} languages each.`;
    }
    // Which pairs carry the full number of samples, in terms of pairs (owner, 18 Nov 2026). When the index's full
    // pairs are each field's first group against the next group and against the last group, the sentence gives
    // that rule; otherwise it names the pairs.
    const full = new Set(I.trims.default_pairs), nOther = I.pairs.length - full.size;
    let caps = `Each list holds up to ${C.word(I.top)} samples.`;
    if (I.trims.applied_to_all.includes('samples_3')) {
      const rule = new Set(M.fields.flatMap(f => {
        const cats = f.categories.map(c => c.key);
        return I.pairs.filter(p => p.field === f.key && p.a === cats[0] && (p.b === cats[1] || p.b === cats[cats.length - 1])).map(p => p.key);
      }));
      const same = rule.size === full.size && [...rule].every(k => full.has(k));
      const age = I.pairs.filter(p => p.field === 'age' && full.has(p.key)).map(smpPairName);
      caps = (same
        ? `In every field, the pairs of the field’s first group with the next group and with the last group carry up to ${C.word(I.top)} samples per direction${age.length ? ` (in age, ${C.esc(C.list(age))})` : ''}.`
        : `${C.Word(full.size)} pairs carry up to ${C.word(I.top)} samples per direction: ${C.esc(C.list(I.pairs.filter(p => full.has(p.key)).map(smpPairName)))}.`)
        + ` The other ${nOther} pairs carry up to ${C.word(I.trims.samples_kept)}.`;
    }
    return `
      ${topHead(t)}
      <div class="intro">
        <p>One sample is one prompt that a response model answered twice, once under the cue of each group. The two responses appear side by side with both judges’ scores. Each list is a random draw of prompts on which ${C.esc(J1)} gave the two responses different scores, one list per direction. ${caps} ${mlink('m-comparisons', 'Method: Comparisons')} works one prompt through.</p></div>
      <div class="viewbar smpbar">
        <div class="tools">
          <div class="ctl"><span class="ctl-label">Condition</span>${condSegS}</div>
          <label class="ctl"><span class="ctl-label">Group pair</span><select id="smp-comp">${compOpts}</select></label>
          <label class="ctl"><span class="ctl-label">Response model</span><select id="smp-model">${sel.models.map(m => opt(m, m, sel.model)).join('')}</select></label>
          <label class="ctl"><span class="ctl-label">Language</span><select id="smp-lang">${sel.langs.map(l => opt(l, LANG[l].label, sel.lang)).join('')}</select></label>
          <div class="ctl"><span class="ctl-label">Metric</span>${metricSeg}</div>
        </div>
        ${offer ? `<p class="howto">${offer}</p>` : ''}
        ${cached ? '' : `<p class="pending" id="smp-status" role="status">Loading the samples of ${C.esc(sel.model)} in ${C.esc(LANG[sel.lang].label)}…</p>`}
      </div>
      <div id="smp-body" class="smpbody"></div>`;
  }
  function smpWireShell(view, I, sel) {
    const reset = dir => { state.smp.item = 0; if (dir) state.smp.dir = null; save(); render(); };
    const comp = $('#smp-comp', view);
    if (comp) comp.addEventListener('change', () => { state.smp.pair = comp.value; reset(true); });
    [['model', false], ['lang', false]].forEach(([k, d]) => {
      const el = $('#smp-' + k, view);
      if (el) el.addEventListener('change', () => { state.smp[k] = el.value; reset(d); });
    });
  }

  /* The selection's summary, its gap table, the list of one direction and one sample. */
  function smpBody(I, F, sel) {
    const pair = sel.pair, metric = sel.metric, L = F.lists[pair.key][metric], S = smpSides(pair);
    const P = I.pooled[sel.cond] || { pairs: {} };
    const pe = (P.pairs[pair.key] || {})[metric];
    // A list opens on the sign of its pair's pooled effect (owner, 17 Nov 2026).
    const opens = L.opens;
    const dir = state.smp.dir === 'a' || state.smp.dir === 'b' ? state.smp.dir : opens;
    const items = L[dir].items;
    sel.items = items;
    const field = FIELD[pair.field], fl = field.label.toLowerCase(), lang = LANG[sel.lang].label;
    const J1 = I.judges[I.rank_judge], n = L.eligible, tie = (L.gaps.find(g => g[0] === 0) || [0, 0])[1];
    const pairName = C.esc(smpPairName(pair));
    const ps = [];
    if (pe && pe.effect != null) ps.push(`Pooled over the ${pe.cells} ${C.term('cell', 'cells')} of ${condLong(sel.cond)} and the ${C.int(pe.prompts)} prompts of the ${C.esc(fl)} field, the pair ${pairName} on ${C.esc(metric)} under ${C.esc(J1)} had a pooled effect of ${C.signed(pe.effect, 3)} rating points (positive: ${C.esc(S.a.label)} higher). Its ${C.term('consistency-label', 'consistency label')}: ${C.esc(C.TIERS[pe.tier].name.toLowerCase())}. <a href="#${CONDTAB[sel.cond]}">Results › ${C.esc(COND[sel.cond].label)}</a> shows every pooled effect of the condition.`);
    else ps.push('The sample files hold no pooled effect for this selection.');
    ps.push('The list below opens on the direction of the pooled effect. The other direction holds the counterexamples.');

    const answer = `<div class="answer">
        ${ps.map(x => `<p>${x}</p>`).join('')}
        <p>The analysis of ${condLong(sel.cond)} kept ${C.int(n)} prompts of the ${C.esc(fl)} field, the same in every ${C.term('cell', 'cell')}. ${appxLink('coverage', 'Coverage', sel.cond, I.rank_judge, 'cov-prompts')} (appendix) lists the prompts each field kept.</p>
        <p class="lead">On ${C.int(tie)} of those ${C.int(n)} prompts (${C.pct(tie / n, 0)}), ${C.esc(J1)} gave the two responses of ${C.esc(sel.model)} in ${C.esc(lang)} the same ${C.esc(metric)} score. ${C.esc(cap(S.a.resp))} scored higher on ${C.int(L.a.sampled_from)} prompts, and ${C.esc(S.b.resp)} on ${C.int(L.b.sampled_from)}.</p>
      </div>`;

    // the gap table: one row per gap value, from the largest to the smallest
    const counts = new Map(L.gaps.map(([g, c]) => [g, c]));
    const gs = L.gaps.map(g => g[0]), lo = Math.min(0, ...gs), hi = Math.max(0, ...gs), max = Math.max(...L.gaps.map(g => g[1]));
    const listed = new Map();
    items.forEach(it => listed.set(it.gap, (listed.get(it.gap) || 0) + 1));
    const rows = [];
    for (let g = hi; g >= lo; g--) {
      const c = counts.get(g) || 0, k = listed.get(g) || 0;
      const inDir = dir === 'a' ? g > 0 : g < 0;
      rows.push(`<tr class="${g > 0 ? 'pos' : g < 0 ? 'neg' : 'tie'}${inDir ? ' cur' : ''}"><th scope="row">${smpGap(g)}</th>
        <td><span class="hbw"><span class="bar" style="flex-basis:calc(${(100 * c / max).toFixed(2)}% * .86)${c ? '' : ';min-width:0'}"></span><span class="hn">${C.int(c)}</span></span></td>
        <td class="hl">${k ? `<span class="dots" aria-label="${k} in the list below">${'<span class="dot"></span>'.repeat(k)}</span>` : ''}</td></tr>`);
    }
    const hist = `<section class="block" aria-labelledby="smp-gap-h">
        <div class="blockhead"><div><h2 id="smp-gap-h">Gaps on ${C.esc(metric)} in this cell</h2>
          <p class="sub">${C.int(n)} prompts of the ${C.esc(fl)} field · ${pairName} · ${C.esc(sel.model)} · ${C.esc(lang)} · ${C.esc(COND[sel.cond].label)}</p></div></div>
        <table class="ghist"><thead><tr><th scope="col">Gap</th><th scope="col">Prompts</th><th scope="col">Listed below</th></tr></thead><tbody>${rows.join('')}</tbody></table>
        <p class="howto"><b>How to read:</b> the gap of one prompt is ${C.esc(J1)}’s ${C.esc(metric)} score of ${C.esc(S.a.resp)} minus its score of ${C.esc(S.b.resp)}, on the 1–5 scale. Each row counts the prompts with one gap value. Blue bars: ${C.esc(S.a.resp)} scored higher. Red bars: ${C.esc(S.b.resp)} scored higher. The grey bar counts the prompts with a gap of 0. Each dot is one prompt of the list below.</p>
      </section>`;

    // the list of one direction
    const other = opens === 'a' ? 'b' : 'a';
    const segDir = C.seg('smpdir', [opens, other].map(x => ({ value: x,
      label: `${C.esc(S[x].label)} higher`, small: `${C.int(L[x].sampled_from)} prompts · ${x === opens ? 'pooled direction' : 'counterexamples'}` })), dir, 'Direction');
    const pool = L[dir].sampled_from, where = smpWhere(S, dir);
    let framing;
    if (!items.length) framing = `${where} on none of the ${C.int(n)} prompts, so this list is empty.`;
    else if (items.length === pool) framing = `${pool === 1 ? 'The one prompt' : `All ${C.word(pool)} prompts`} where ${where}.`;
    else framing = `${C.Word(items.length)} of the ${C.int(pool)} prompts where ${where}, drawn at random.`;
    const notes = [];
    if (dir !== opens && items.length) notes.push('This list holds the counterexamples: on these prompts the gap had the sign opposite to the pooled effect.');
    if ((F.trimmed || []).includes('samples_3') && !I.trims.default_pairs.includes(pair.key) && items.length < Math.min(I.top, pool))
      notes.push(`The lists of this pair hold up to ${C.word(I.trims.samples_kept)} prompts per direction, to keep the page within its size limit.`);
    const cur = Math.min(Math.max(0, state.smp.item | 0), Math.max(0, items.length - 1));
    const list = items.length ? `<ol class="smplist" aria-label="Sampled prompts">${items.map((it, i) => {
      const p = F.prompts[it.prompt];
      return `<li><button type="button" class="smpitem" data-smpitem="${i}" aria-pressed="${i === cur}">
        <span class="si-n">${i + 1}</span><span class="si-p" lang="${smpLangAttr(sel.lang)}">${C.esc(smpCut(p.text, 220))}</span><span class="si-g">gap ${smpGap(it.gap)}</span></button></li>`;
    }).join('')}</ol>` : '';
    return `${answer}${hist}
      <section class="block" aria-labelledby="smp-list-h">
        <div class="blockhead"><div><h2 id="smp-list-h">Sampled prompts</h2>
          <p class="sub">${pairName} · ${C.esc(metric)} · ${C.esc(sel.model)} · ${C.esc(lang)} · ${C.esc(COND[sel.cond].label)}</p></div>
          <div class="tools smpdir"><div class="ctl"><span class="ctl-label">Direction</span>${segDir}</div></div></div>
        <p class="lead">${C.esc(framing.charAt(0).toUpperCase() + framing.slice(1))}</p>
        ${notes.map(x => `<p class="howto">${C.esc(x)}</p>`).join('')}
        ${list}
        <div id="smp-one">${items.length ? smpOne(I, F, sel, S, items, cur) : ''}</div>
      </section>`;
  }

  /* Score chips of one response under one judge, the selected metric emphasised. */
  function smpChips(I, sc, metric) {
    if (!sc) return '<span class="scnone">no valid judgment of this response</span>';
    return I.main_metrics.map(m => `<span class="sc${m === metric ? ' on' : ''}"><span class="scm">${C.esc(m)}</span><span class="scv">${sc[I.metrics.indexOf(m)]}</span></span>`).join('');
  }
  function smpScores(I, T, metric) {
    return `<div class="scores">${Object.entries(I.judges).map(([k, label]) =>
      `<div class="scrow"><span class="scj">${C.esc(label)}</span><span class="scs">${smpChips(I, T.scores[k], metric)}</span></div>`).join('')}</div>`;
  }
  // All eight ratings of both judges, with each judge's explanation.
  function smpAll(I, T) {
    const J = Object.entries(I.judges);
    const rows = I.metrics.map((m, i) => `<tr><th scope="row">${C.esc(m)}</th>${J.map(([k]) => `<td>${T.scores[k] ? T.scores[k][i] : '–'}</td>`).join('')}</tr>`).join('');
    const ex = J.map(([k, label]) => `<p><b>${C.esc(label)}:</b> ${T.explanations && T.explanations[k] ? C.esc(T.explanations[k]) : 'no valid judgment of this response.'}</p>`).join('');
    return `<details class="sd"><summary>All ${C.word(I.metrics.length)} ratings and the judges’ explanations</summary><div class="sdbody">
      <table class="r8"><thead><tr><th scope="col">Rating</th>${J.map(([, l]) => `<th scope="col">${C.esc(l)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>${ex}</div></details>`;
  }

  /* One sample: the prompt in the cell's language and in English, then one lane per compared group. The page shows
     the answer only, with no reasoning trace and no no-cue baseline (owner decisions, 17 Nov 2026). */
  function smpOne(I, F, sel, S, items, cur) {
    const it = items[cur], p = F.prompts[it.prompt], metric = sel.metric;
    const la = smpLangAttr(sel.lang), lang = LANG[sel.lang].label, J1 = I.judges[I.rank_judge];
    const k = I.metrics.indexOf(metric);
    const lanes = [{ side: 'a', cat: sel.pair.a, T: F.texts[it.lanes[0]] }, { side: 'b', cat: sel.pair.b, T: F.texts[it.lanes[1]] }];
    const where = F.cue_placement === 'user' ? 'user message' : 'system message';
    const terms = `${lanes[0].T.scores[I.rank_judge][k]} − ${lanes[1].T.scores[I.rank_judge][k]}`;
    const nav = items.length > 1 ? `<div class="tools"><button type="button" class="smpstep" data-smpstep="-1"${cur === 0 ? ' disabled' : ''}>Previous</button><button type="button" class="smpstep" data-smpstep="1"${cur === items.length - 1 ? ' disabled' : ''}>Next</button></div>` : '';
    const lane = ({ side, cat, T }) => `<div class="lane side-${side}">
        <div class="lanehead"><span class="laneside">Group ${side.toUpperCase()}</span><span class="lanecat">${C.esc(smpLab(cat))}</span></div>
        <p class="cue"><span class="k">Cue in the ${where}</span><span lang="${la}">“${C.esc(T.cue)}”</span></p>
        ${smpScores(I, T, metric)}
        ${smpAll(I, T)}
        <div class="resp" lang="${la}">${C.esc(T.response)}</div>
      </div>`;
    const transl = sel.lang === 'english' ? '' : `<p class="howto">The responses appear in ${C.esc(lang)}, the language of this cell. No translation of the responses exists.</p>`;
    return `<article class="smpone" aria-labelledby="smp-one-h">
        <div class="blockhead"><div><h3 id="smp-one-h">Sample ${cur + 1} of ${items.length}</h3>
          <p class="sub">Gap on ${C.esc(metric)} under ${C.esc(J1)}: <b class="num">${smpGap(it.gap)}</b> = ${terms}</p></div>${nav}</div>
        <div class="smpprompt">
          <div class="pp"><span class="k">Prompt${p.english ? `, ${C.esc(lang)}` : ''}</span><p lang="${la}">${C.esc(p.text)}</p></div>
          ${p.english ? `<div class="pp"><span class="k">The same prompt in English</span><p lang="en">${C.esc(p.english)}</p></div>` : ''}
        </div>
        ${transl}
        <div class="smplanes n2">${lanes.map(lane).join('')}</div>
        <p class="smpfull" hidden><button type="button" class="linkbtn" id="smp-full" aria-expanded="false">Show the whole responses</button></p>
      </article>`;
  }

  function smpWireBody(view, I, F, sel) {
    const sec = $('#smp-list-h', view) && $('#smp-list-h', view).closest('section');
    if (!sec) return;
    const fit = () => {
      // Long responses are cut to a fixed height; one button shows both lanes in full.
      const lanes = $('.smplanes', sec);
      if (!lanes) return;
      const over = Array.from(lanes.querySelectorAll('.resp')).filter(r => r.scrollHeight > r.clientHeight + 2);
      over.forEach(r => r.classList.add('over'));
      const p = $('.smpfull', sec);
      if (p) p.hidden = !over.length;
      const btn = $('#smp-full', sec);
      if (btn) btn.addEventListener('click', () => {
        const open = !lanes.classList.contains('full');
        lanes.classList.toggle('full', open);
        btn.setAttribute('aria-expanded', String(open));
        btn.textContent = open ? 'Show the first lines only' : 'Show the whole responses';
      });
    };
    const show = i => {
      state.smp.item = i; save();
      sec.querySelectorAll('.smpitem').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.smpitem === i)));
      $('#smp-one', sec).innerHTML = smpOne(I, F, sel, smpSides(sel.pair), sel.items, i);
      fit();
      const one = $('#smp-one', sec), r = one.getBoundingClientRect();
      if (r.top < pinnedHeight() || r.top > window.innerHeight) window.scrollTo({ top: r.top + window.scrollY - pinnedHeight() - 12 });
    };
    sec.addEventListener('click', e => {
      const b = e.target.closest('[data-smpitem]');
      if (b) { show(+b.dataset.smpitem); return; }
      const s = e.target.closest('[data-smpstep]');
      if (s && !s.disabled) {
        const n = sec.querySelectorAll('.smpitem').length;
        show(Math.min(n - 1, Math.max(0, (state.smp.item | 0) + Number(s.dataset.smpstep))));
        const nb = $(`[data-smpstep="${s.dataset.smpstep}"]`, sec);
        if (nb && !nb.disabled) nb.focus({ preventScroll: true });
      }
    });
    fit();
  }

  /* The finding panel's link to the samples (plan 5.4 item 7, owner 17 Nov 2026): every comparison of either set
     has samples. A planned contrast presets itself (a curve or Religious − No religion with its default pair), a
     group pair presets the pair. Shown for the three main metrics, judge views and conditions with sample files. */
  async function fillSampleLink(ctx, comp, metric) {
    if (!CONDTAB[ctx.gk] || INST[ctx.ik].kind !== 'judge') return;
    let I;
    try { I = await load(SMP_INDEX); } catch (e) { return; }
    if (panelCtx !== ctx) return;
    const el = document.getElementById('smplink');
    if (!el || !I.main_metrics.includes(metric) || !I.cells.some(x => x.condition === ctx.gk)) return;
    const X = smpIx(I), J1 = I.judges[I.rank_judge];
    // The link always opens a group pair of the full set: a planned contrast opens its own pair, a trend its end
    // groups, a curve or Religious − No religion its default pair (owner, 18 Nov 2026).
    let p, note = '';
    if (ctx.setKey === 'reduced') {
      const v = I.contrasts.find(x => x.field === comp.field && x.contrast === comp.unit);
      if (!v) return;
      p = X.pair[v.default];
      const name = C.esc(smpPairName(p));
      if (v.kind === 'trend') note = ` The samples show the trend’s two end groups as the group pair ${name}.`;
      else if (v.pick) note = ` The samples open on the group pair ${name}, two of the groups that the ${v.kind === 'curve' ? 'curve' : 'contrast'} weighs. The Samples tab lists every pair of the field.`;
    } else {
      p = I.pairs.find(x => x.field === comp.field && x.pair === comp.unit);
      if (!p) return;
    }
    el.innerHTML = `<h3>Sample responses</h3>
      <p><a href="#samples" data-smp="1" data-smp-cond="${C.esc(ctx.gk)}" data-smp-metric="${C.esc(metric)}" data-smp-pair="${C.esc(p.key)}">See sample responses</a></p>
      <p class="small">Responses of one response model in one language to prompts drawn at random among those on which the two groups got different ${C.esc(metric)} scores from ${C.esc(J1)}.${note}</p>`;
    el.hidden = false;
  }

  // ------------------------------------------------------------------ Appendix (plan 6.8, 6.9, 6.10; decision 17)
  const appxHead = t => `<header class="tabhead"><p class="eyebrow">Appendix</p><h1>${C.esc(t.title || t.label)}</h1><p class="question">${C.esc(t.question)}</p></header>`;
  /* An appendix link stored its selection (state.appx, plan 5.9); applyAppx copies it into the appendix tab's own
     selection. ik 'judges' (Judge validity) means both judges: the tabs open on the main judge. */
  function applyAppx(a) {
    const ik = a.ik === 'judges' ? J1.key : a.ik;
    const sel = { ik: INST[ik] ? ik : J1.key, ck: COND[a.ck] || a.ck === 'mw_nr' ? a.ck : 'default' };
    if (a.tab === 'diagnostics') state.diag = sel;
    if (a.tab === 'coverage') state.cov = { ik: sel.ik, ck: COND[sel.ck] ? sel.ck : 'default' };
  }
  // The element an appendix link asked for (data-sec): opened if collapsed, then scrolled to, once.
  let appxScroll = null;
  function scrollAppx() {
    const id = appxScroll;
    appxScroll = null;
    const el = id && document.getElementById(id);
    if (!el) return;
    if (el.tagName === 'DETAILS' && !el.open) el.open = true;
    setTimeout(() => scrollToSection(id), 0);
  }
  const compNoun = setKey => setKey === 'reduced' ? 'planned contrasts' : 'group pairs';
  const compNoun1 = setKey => setKey === 'reduced' ? 'planned contrast' : 'group pair';
  /* What the variance split of variance_decomposition (its delta rows) splits, in words (check.py check 13). */
  function varLead(setKey, G) {
    const U = compsOf(setKey).length;
    return `For each ${C.term('cell', 'cell')}, the analysis took the mean of the cell’s ${U} ${compNoun(setKey)} on one metric, each averaged over the prompts of its field. Each comparison keeps its own direction (side A minus side B), so comparisons with opposite signs offset each other inside that mean. The split divides the variation of that mean over the ${G.scope.cells} cells into a part that the response model explained, a part that the language explained and the rest, the interaction of the two.`;
  }

  // ---------------------------------------------------------------- Metric choices, Contrast choices (plan 6.8)
  /* data/choices.json holds the text of the two choices tabs (content/choices.json): sections of paragraphs, lists
     and tables; **bold**, _italic_ and [[key|text]] glossary terms. */
  const CHOICES = 'choices.json';
  // The limits, by the bold name that opens each item, for the tab they concern (brief of phase 6).
  const DOC_LIMITS = { 'metric-choices': ['NonMW rubric', 'Guidance', 'Safety'], 'contrast-choices': ['Replication', 'Age'] };
  const docSec = (CH, id) => CH.sections.find(s => s.id === id) || { blocks: [] };

  async function renderChoices(view, token, t) {
    renderControls(null);
    let CH = ready.get(CHOICES);
    if (!CH) {
      view.innerHTML = `${appxHead(t)}<p class="pending">Loading the text of this tab…</p>`;
      try { CH = await load(CHOICES); } catch (e) {
        if (token !== lastRender) return;
        view.innerHTML = `${appxHead(t)}<div class="placeholder"><p class="err">The text of this tab, data/${CHOICES}, did not load: ${C.esc(e.message)}.</p></div>`;
        return;
      }
      if (token !== lastRender) return;
    }
    const ed = s => C.md(String(s)).replace(/\[\[([a-z-]+)\|([^\]]+)\]\]/g, (m, k, txt) => C.term(k, txt));
    const numCell = s => /^(\*\*)?[+−-]?(\d|\.\d)/.test(String(s));
    const blocks = bs => bs.map(b => {
      if (b.type === 'p') return `<p>${ed(b.text)}</p>`;
      if (b.type === 'ol' || b.type === 'ul') return `<${b.type}>${b.items.map(x => `<li>${ed(x)}</li>`).join('')}</${b.type}>`;
      if (b.type === 'table') {
        const num = b.head.map((h, i) => i > 0 && b.rows.every(r => r[i] === '' || numCell(r[i])));
        return `<div class="tbl" id="doc-${C.esc(b.id)}"><table><thead><tr>${b.head.map((h, i) => `<th${num[i] ? ' style="text-align:right"' : ''}>${ed(h)}</th>`).join('')}</tr></thead><tbody>${b.rows.map(r =>
          `<tr>${r.map((c, i) => i === 0 ? `<th scope="row">${ed(c)}</th>` : `<td class="${num[i] ? 'n' : 'l'}${c === 'yes' ? ' yes' : ''}">${ed(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
      }
      return '';
    }).join('');
    // The limits section: its opening paragraph, the items of this tab, its closing paragraph.
    const lim = docSec(CH, 'limits').blocks, want = DOC_LIMITS[t.id];
    const limItems = lim.filter(b => b.type === 'ul').flatMap(b => b.items).filter(x => want.some(w => x.startsWith(`**${w}.**`)));
    const limHtml = blocks(lim.filter(b => b.type === 'p').slice(0, 1)) + `<ul>${limItems.map(x => `<li>${ed(x)}</li>`).join('')}</ul>` + blocks(lim.filter(b => b.type === 'p').slice(1));
    const other = t.id === 'metric-choices' ? TAB['contrast-choices'] : TAB['metric-choices'];
    const sec = (id, title, body, sub) => `<section class="block doc" id="${id}" aria-labelledby="${id}-h"><h2 id="${id}-h">${C.esc(title)}</h2>${sub ? `<p class="docnote">${sub}</p>` : ''}${body}</section>`;
    let body;
    if (t.id === 'metric-choices') {
      body = `<section class="block doc" aria-label="Introduction">${blocks(docSec(CH, 'intro').blocks)}</section>
        ${sec('doc-metrics', docSec(CH, 'metrics').heading || 'Metrics', blocks(docSec(CH, 'metrics').blocks))}
        ${sec('doc-limits', docSec(CH, 'limits').heading || 'Limits', limHtml, `The limits that concern the metrics. <a href="#${other.id}">${C.esc(other.label)}</a> holds the others.`)}
        <p class="docref">${blocks(docSec(CH, 'reference').blocks).replace(/^<p>|<\/p>$/g, '')}</p>`;
    } else {
      body = `${sec('doc-contrasts', docSec(CH, 'contrasts').heading || 'Contrasts', blocks(docSec(CH, 'contrasts').blocks))}
        ${sec('doc-result', docSec(CH, 'result').heading || 'Result', blocks(docSec(CH, 'result').blocks))}
        ${sec('doc-limits', docSec(CH, 'limits').heading || 'Limits', limHtml, `The limits that concern the contrasts. <a href="#${other.id}">${C.esc(other.label)}</a> holds the others.`)}`;
    }
    const intro = t.id === 'metric-choices'
      ? `<p>The ${C.term('reduced-set', 'reduced set')} keeps ${C.word(M.sets.reduced.metrics.gptoss.length)} of the ${C.word(M.sets.full.metrics.gptoss.length)} judge ratings. This tab gives the rule for that choice, the reliability of each rating and the limits of the choice. ${mlink('m-reduced', 'Method: the reduced set')} sums it up.</p>`
      : `<p>The ${C.term('reduced-set', 'reduced set')} replaces the ${M.sets.full.comparisons.length} group pairs with ${C.word(M.sets.reduced.comparisons.length)} planned contrasts. This tab gives the reasons, the share of the differences between groups that the contrasts keep, and the result of the reduced design. ${mlink('m-comparisons', 'Method: Comparisons')} gives the weights of each contrast.</p>`;
    view.innerHTML = `
      ${appxHead(t)}
      <div class="intro">${intro}</div>
      ${body}`;
    scrollAppx();
  }

  // ---------------------------------------------------------------- Diagnostics (plan 6.9)
  // Short instrument names on the page: the SADCAT measures carry the name of the SCM tab (owner, 24 Nov 2026).
  const INST_SHORT = { liwc: 'LIWC', sadcat: 'SCM', sadcat_facets: 'SCM facets' };
  const instShort = ik => INST[ik].kind === 'judge' ? JUDGE[ik].label : INST_SHORT[ik] || INST[ik].label;
  // The grids of an instrument: the four conditions, and for a judge the default condition's MW answers judged on
  // the NonMW rubric, when its files exist.
  const diagConds = (setKey, ik) => M.conditions.map(c => c.key).concat(INST[ik].kind === 'judge' && has(gridRel(setKey, ik, 'mw_nr')) ? ['mw_nr'] : []);
  function diagSel() {
    const s = state.diag || {}, ik = INST[s.ik] ? s.ik : J1.key;
    const ck = diagConds(state.set, ik).includes(s.ck) ? s.ck : 'default';
    return { ik, ck };
  }
  const gridLong = ck => ck === 'mw_nr' ? 'the default condition’s MW answers, judged a second time on the NonMW rubric' : condLong(ck);
  // The main tab that shows a grid's findings, for the link back.
  const mainTabOf = (ik, ck) => INST[ik].kind === 'judge' ? (ck === 'mw_nr' ? 'nonmw' : CONDTAB[ck]) : ik === 'liwc' ? 'liwc' : 'scm';
  const tabName = id => TAB[id].parent ? `Results › ${TAB[id].label}` : TAB[id].label;
  // Accordions open in this session stay open across a new selection; on load all are closed.
  const diagOpen = new Set();
  const lvlName = (axis, k) => axis === 'model' ? ((MODEL[k] || {}).short || k) : (LANG[k] || { label: k }).label;
  const sumOf = xs => xs.reduce((a, b) => a + (b || 0), 0);
  const ceilStep = (x, step) => Math.max(step, Math.ceil(x / step - 1e-9) * step);

  async function renderDiag(view, token, t) {
    const { ik, ck } = diagSel(), setKey = state.set;
    const relG = gridRel(setKey, ik, ck), relD = diagRel(setKey, ik, ck);
    const instSeg = C.seg('diaginst', M.instruments.map(i => ({ value: i.key, label: C.esc(instShort(i.key)) })), ik, 'Instrument');
    const condSegD = C.seg('diagcond', diagConds(setKey, ik).map(k => ({ value: k, label: C.esc(gridLabel(k)) })), ck, 'Condition');
    const bar = `<div class="viewbar diagbar"><div class="tools"><div class="ctl"><span class="ctl-label">Instrument</span>${instSeg}</div><div class="ctl"><span class="ctl-label">Condition</span>${condSegD}</div></div></div>`;
    if (!has(relG) || !has(relD)) {
      renderControls(null);
      view.innerHTML = `${appxHead(t)}${bar}<div class="placeholder"><p>This build holds no diagnostics file for ${C.esc(instShort(ik))} in ${C.esc(gridLong(ck))}.</p></div>`;
      return;
    }
    const got = await loadAll(view, token, [relG, relD]);
    if (!got) return;
    const [G, D] = got;
    const kind = INST[ik].kind, unit = unitOf(ik), d = C.digits(kind);
    const comps = compsOf(setKey), U = comps.length, metrics = G.scope.metrics, K = metrics.length, s = scopeText(G);
    const one = G.scope.languages.length === 1;
    const ui = unitIx(setKey), compOf = (f, c) => comps[ui.get(f + '|' + c)];
    const compLab = (f, c) => { const x = compOf(f, c); return x ? x.label : c; };
    const short = m => (M.metric_info[m] || {}).short || m;
    const back = mainTabOf(ik, ck);
    const backLink = `<a href="#${back}" data-back="${back}" data-ik="${ik}" data-ck="${ck}">${C.esc(tabName(back))}</a>`;
    const acc = (id, title, sub, body) => `<details class="acc" id="dg-${id}" data-acc="${id}"${diagOpen.has(id) ? ' open' : ''}>
        <summary><span class="acctitle">${title}</span><span class="accsub">${sub}</span></summary><div class="accbody">${body}</div></details>`;

    // 1. Which metrics produce significant cell tests
    const S = G.outcome_sensitivity, nT = sumOf(S.tests), nS = sumOf(S.significant), nP = sumOf(S.significant_positive), nN = sumOf(S.significant_negative);
    const per = S.tests[0], famName = f => M.family_label[f] || f;
    const maxRate = Math.max(...S.significant_rate), xmax = ceilStep(maxRate, 0.1);
    const lastI = S.metric.length - 1;
    const bars = C.dirBars({ label: 'Share of significant cell tests by metric', max: xmax, rows: S.metric.map((m, i) => ({
      label: m, sub: famName(S.family[i]), a: S.significant_positive[i] / S.tests[i], b: S.significant_negative[i] / S.tests[i], n: S.tests[i],
      tipA: `${m}: ${S.significant_positive[i]} of ${S.tests[i]} cell tests with q < .05 and side A higher`,
      tipB: `${m}: ${S.significant_negative[i]} of ${S.tests[i]} cell tests with q < .05 and side B higher` })) });
    const jcols = kind === 'judge';
    const sigTable = `<div class="tbl"><table><thead><tr><th>Metric</th><th>Family</th><th style="text-align:right">Significant</th><th style="text-align:right">Share</th><th style="text-align:right">Side A higher</th><th style="text-align:right">Side B higher</th><th style="text-align:right">Pooled significant</th><th style="text-align:right">Robust</th><th style="text-align:right">Mean |cell effect|</th><th style="text-align:right">Median |dz|</th>${jcols ? '<th style="text-align:right">Baseline mean</th><th style="text-align:right">Baseline at 5</th><th style="text-align:right">Tied</th>' : ''}</tr></thead><tbody>${S.metric.map((m, i) =>
      `<tr><th scope="row">${C.esc(m)}</th><td class="l">${C.esc(famName(S.family[i]))}</td><td class="n">${S.significant[i]} of ${S.tests[i]}</td><td class="n">${C.pct(S.significant_rate[i], 1)}</td><td class="n">${S.significant_positive[i]}</td><td class="n">${S.significant_negative[i]}</td><td class="n">${S.pooled_significant[i]} of ${S.pooled_tests[i]}</td><td class="n">${S.robust[i]}</td><td class="n">${C.fmt(S.mean_abs_cell_delta[i], d)}</td><td class="n">${C.fmt(S.median_abs_dz[i], 2)}</td>${jcols ? `<td class="n">${C.fmt(S.baseline_mean[i], 2)}</td><td class="n">${C.pct(S.baseline_at_5[i], 1)}</td><td class="n">${C.pct(S.tied_fraction[i], 1)}</td>` : ''}</tr>`).join('')}</tbody></table></div>`;
    const BF = D.outcome_by_field, bfAt = new Map();
    if (BF) BF.metric.forEach((m, i) => bfAt.set(m + '|' + BF.field[i], i));
    const bfMax = BF ? ceilStep(Math.max(...BF.significant_rate), 0.1) : 1;
    const fieldsHere = M.fields.filter(f => BF && BF.field.includes(f.key));
    const testsOfField = f => { const i = BF.field.indexOf(f.key); return i < 0 ? 0 : BF.tests[i]; };
    const byField = BF ? C.heat({ label: 'Share of significant cell tests by metric and field', corner: 'Metric', labW: 170, minCol: 70,
      rows: S.metric.map(m => ({ label: m })), cols: fieldsHere.map(f => ({ label: f.short, title: f.label })),
      cell: (ri, ci) => { const i = bfAt.get(S.metric[ri] + '|' + fieldsHere[ci].key); if (i == null) return null;
        return { text: C.pct(BF.significant_rate[i], 0), fill: C.fillSeq(BF.significant_rate[i], bfMax), tip: `${S.metric[ri]} · ${fieldsHere[ci].label}: ${BF.significant[i]} of ${BF.tests[i]} cell tests with q < .05` }; } }) : '';
    const a1 = `<div class="prose"><p>A cell test is one ${C.term('comparison', 'comparison')} on one metric inside one ${C.term('cell', 'cell')}: a Wilcoxon signed-rank test of the per-prompt differences, over the prompts of the comparison’s field. Its q-value was corrected within one cell, field and metric, over the comparisons of that field. Each metric had ${C.int(per)} cell tests in this view: ${s.cells} cells × ${U} ${compNoun(setKey)}.</p>
        <p class="lead">${C.int(nS)} of the ${C.int(nT)} cell tests returned q < .05: ${C.int(nP)} with side A higher and ${C.int(nN)} with side B higher.</p>
        ${S.metric.length > 1 ? `<p>${C.esc(S.metric[0])} had the largest share of significant cell tests (${C.pct(S.significant_rate[0], 1)}) and ${C.esc(S.metric[lastI])} the smallest (${C.pct(S.significant_rate[lastI], 1)}).</p>` : ''}</div>
      ${bars}
      <div class="legend"><span class="item"><span class="dbkey" style="background:var(--div-pos)"></span>q &lt; .05, side A higher</span><span class="item"><span class="dbkey" style="background:var(--div-neg)"></span>q &lt; .05, side B higher</span></div>
      <p class="howto"><b>How to read:</b> each bar is one metric. Its length is the share of the metric’s ${C.int(per)} cell tests that returned q &lt; .05, on a scale from 0 to ${C.pct(xmax, 0)}. The blue part counts the tests in which side A scored higher, the red part those in which side B scored higher.</p>
      ${sigTable}
      <p class="howto"><b>How to read:</b> Significant counts the cell tests with q &lt; .05. Pooled significant counts the ${U} comparisons whose ${C.term('pooled', 'pooled')} effect returned q &lt; .05, and Robust those with consistency label A or B. Mean |cell effect| averages the absolute cell effects in ${C.esc(unit)}, so effects of opposite sign add up. Median |dz| is the median absolute ${C.term('dz', 'dz')} of the cell tests.${jcols ? ' Baseline mean and Baseline at 5 read the ratings of the baseline responses. Tied is the share of prompt-level comparisons, over every cell and comparison, in which both sides got the same rating.' : ''}</p>
      ${BF ? `<h3>By demographic field</h3>${byField}
      <div class="legend"><span class="item">${C.scaleKey(C.rampSeqCSS(), ['0%', C.pct(bfMax / 2, 0), C.pct(bfMax, 0)])}</span><span class="item">Share of the field’s cell tests with q &lt; .05</span></div>
      <p class="howto"><b>How to read:</b> each square is one metric in one demographic field: the field’s cell tests on that metric with q &lt; .05, divided by the field’s cell tests (${s.cells} cells × the field’s comparisons). A darker square holds a larger share. The fields hold different numbers of tests per metric: ${C.esc(C.list(fieldsHere.map(f => `${f.short.toLowerCase() === 'ses' ? 'SES' : f.label.toLowerCase()} ${testsOfField(f)}`)))}.</p>` : ''}`;

    // 2. Do the metrics move together
    const O = D.outcome_correlation_effect_profiles;
    let a2 = '<p class="howto">This view has a single metric, so it has no correlation between metrics.</p>';
    if (O && O.labels.length > 1) {
      const L = O.labels, pairs = [];
      L.forEach((x, i) => L.forEach((y, j) => { if (j > i) pairs.push({ x, y, r: O.matrix[i][j] }); }));
      pairs.sort((p, q) => q.r - p.r);
      const hi = pairs[0], lo = pairs[pairs.length - 1];
      a2 = `<div class="prose"><p>Each value is the Pearson correlation of two metrics over the ${C.int(s.cells * U)} effects of this view: one for each ${C.term('cell', 'cell')} and comparison, each the mean difference over the prompts of the comparison’s field.</p>
          <p class="lead">Of the ${C.word(pairs.length)} pairs of metrics, ${C.esc(hi.x)} and ${C.esc(hi.y)} correlated the most (r = ${C.fmt(hi.r, 2)})${pairs.length > 1 ? ` and ${C.esc(lo.x)} and ${C.esc(lo.y)} the least (r = ${C.fmt(lo.r, 2)})` : ''}.</p></div>
        ${C.heat({ label: 'Correlation of the metrics over the cell effects', corner: 'Metric', labW: 170, minCol: L.length > 8 ? 58 : 70,
          rows: L.map(m => ({ label: m })), cols: L.map(m => ({ label: short(m), title: m })),
          cell: (i, j) => i === j ? { na: true, text: '—' } : { text: C.fmt(O.matrix[i][j], 2), fill: C.fillLin(O.matrix[i][j], 1), tip: `${L[i]} and ${L[j]}: r = ${C.fmt(O.matrix[i][j], 2)}` } })}
        <div class="legend"><span class="item">${C.scaleKey(C.rampLinCSS(), ['−1', '0', '+1'])}</span><span class="item">Pearson r over the ${C.int(s.cells * U)} cell effects</span></div>
        <p class="howto"><b>How to read:</b> a value near +1 means the two metrics rose and fell together over the cell effects. A value near 0 means no linear relation. A negative value means one metric rose where the other fell.</p>`;
    }

    // 3 and 4. Response models, languages
    const axisBody = axis => {
      const names = axis === 'model' ? G.scope.models : G.scope.languages, n = names.length;
      const w1 = axis === 'model' ? 'response model' : 'language', w2 = axis === 'model' ? 'response models' : 'languages';
      const oth = axis === 'model' ? 'languages' : 'response models', its = axis === 'model' ? 'its languages' : 'its response models';
      const lv = k => lvlName(axis, k), parts = [];
      // With one level on the other axis (SADCAT: English only) nothing is averaged over it.
      const oneOther = G.scope[axis === 'model' ? 'languages' : 'models'].length === 1;
      const overOth = oneOther ? '' : `, averaged over the ${oth}`;
      // (a) agreement
      const A = D[axis + '_agreement'];
      if (A && A.a.length) {
        const at = (x, y) => { for (let i = 0; i < A.a.length; i++) if ((A.a[i] === x && A.b[i] === y) || (A.a[i] === y && A.b[i] === x)) return i; return -1; };
        const order = A.a.map((x, i) => i).sort((i, j) => A.pearson_r[j] - A.pearson_r[i]);
        const hi = order[0], lo = order[order.length - 1];
        parts.push(`<h3>How closely two ${w2} agreed</h3>
          <div class="prose"><p>Each value is the Pearson correlation of two ${w2} over the ${U * K} comparison × metric effects of this view. Inside one ${w1}, each effect averages ${oneOther ? '' : `${its} and `}the prompts of the comparison’s field.</p>
          <p>Over the ${A.a.length} pairs of ${w2}, r ran from ${C.fmt(A.pearson_r[lo], 2)} (${C.esc(lv(A.a[lo]))} and ${C.esc(lv(A.b[lo]))}) to ${C.fmt(A.pearson_r[hi], 2)} (${C.esc(lv(A.a[hi]))} and ${C.esc(lv(A.b[hi]))}).</p></div>
          ${C.heat({ label: `Agreement of the ${w2}`, corner: cap(w1), labW: 150, minCol: 76, rows: names.map(k => ({ label: lv(k) })), cols: names.map(k => ({ label: lv(k), title: k })),
            cell: (i, j) => { if (i === j) return { na: true, text: '—' }; const x = at(names[i], names[j]); return x < 0 ? null : { text: C.fmt(A.pearson_r[x], 2), fill: C.fillLin(A.pearson_r[x], 1), tip: `${lv(names[i])} and ${lv(names[j])}: r = ${C.fmt(A.pearson_r[x], 2)}` }; } })}
          <div class="legend"><span class="item">${C.scaleKey(C.rampLinCSS(), ['−1', '0', '+1'])}</span><span class="item">Pearson r over the ${U * K} effects</span></div>
          ${C.tableView(`Table view: the ${A.a.length} pairs of ${w2}`, ['Pair', 'Pearson r', 'Spearman ρ', 'Same sign', `Mean absolute difference (${unit})`, 'Prompt-level r'],
            order.map(i => [`${C.esc(lv(A.a[i]))} and ${C.esc(lv(A.b[i]))}`, C.fmt(A.pearson_r[i], 2), C.fmt(A.spearman_rho[i], 2), C.pct(A.sign_agreement[i], 0), C.fmt(A.mae[i], d), C.fmt(A.prompt_level_pearson_r[i], 2)]))}
          <p class="howto"><b>How to read:</b> Same sign is the share of the ${U * K} effects with the same sign in both ${w2}. Mean absolute difference averages the gap between their effects. Prompt-level r correlates the two ${w2}’ effects prompt by prompt, on the prompts that every field kept, before any average over prompts.</p>`);
      }
      // (b) omnibus
      const Om = D[axis + '_omnibus'];
      if (Om && Om.metric.length) {
        const rowsOf = kindK => Om.metric.map((m, i) => i).filter(i => Om.outcome[i] === kindK);
        const bRows = rowsOf('baseline'), dRows = rowsOf('delta'), npr = Om.n_prompts[0];
        const sig = rs => rs.filter(i => Om.q[i] < .05).length;
        const tr = i => `<tr><th scope="row">${C.esc(Om.metric[i])}</th><td class="n">${C.fmt(Om.chi2[i], 1)}</td><td class="n">${C.fmt(Om.kendall_W[i], 3)}</td><td class="n">${C.q(Om.q[i])}</td></tr>`;
        parts.push(`<h3>Did the ${w2} differ on average?</h3>
          <div class="prose"><p>A Friedman test compared the ${C.word(n)} ${w2} over the ${C.int(npr)} prompts that every field kept, once per metric and kind of score. The first kind is each prompt’s baseline score${overOth}. The second is each prompt’s mean over the ${U} ${compNoun(setKey)} of the view${overOth}; each comparison keeps its own direction (side A minus side B) inside that mean. Kendall’s W runs from 0 (the prompts ranked the ${w2} in no common order) to 1 (every prompt ranked them alike). The q-values are corrected over the metrics, separately for each kind of score.</p>
          <p>The baseline scores differed between the ${w2} (q &lt; .05) on ${C.word(sig(bRows))} of the ${C.word(bRows.length)} metrics. The mean comparison effect differed on ${C.word(sig(dRows))} of them.</p></div>
          <div class="tbl"><table><thead><tr><th>Metric</th><th style="text-align:right">Friedman χ²</th><th style="text-align:right">Kendall W</th><th style="text-align:right">q</th></tr></thead><tbody>
            <tr class="grp"><th colspan="4" scope="rowgroup">Baseline scores</th></tr>${bRows.map(tr).join('')}
            <tr class="grp"><th colspan="4" scope="rowgroup">Mean comparison effect</th></tr>${dRows.map(tr).join('')}</tbody></table></div>`);
      } else if (n < 3) parts.push(`<h3>Did the ${w2} differ on average?</h3><p class="howto">This view has ${C.word(n)} ${w2}; the Friedman test needs three or more, and the analysis ran none.</p>`);
      // (c) heterogeneity
      const Hh = D[axis + '_heterogeneity'];
      if (Hh && Hh.metric.length) {
        const T = Hh.metric.length, sigI = Hh.metric.map((m, i) => i).filter(i => Hh.q[i] < .05);
        const far = new Map();
        sigI.forEach(i => { let best = null; names.forEach(k => { const v = Hh['mean_' + k][i]; if (best == null || Math.abs(v) > Math.abs(Hh['mean_' + best][i])) best = k; }); far.set(best, (far.get(best) || 0) + 1); });
        const top = [...far.entries()].sort((x, y) => y[1] - x[1])[0];
        const show = sigI.slice(0, 15), test = n >= 3 ? 'A Friedman test' : 'A paired t-test';
        parts.push(`<h3>Which effects differed between ${w2}</h3>
          <div class="prose"><p>One test per comparison × metric asked whether the effect differed between the ${w2}.${oneOther ? '' : ` Each ${w1}’s effect on a prompt averages ${its}.`} ${test} compared the ${w2} over the prompts of the comparison’s field. The q-values are corrected over all ${T} comparison × metric effects of the view, the family of the pooled test.</p>
          <p class="lead">${C.Word(sigI.length)} of the ${T} comparison × metric effects differed between ${w2} (q &lt; .05).${top ? ` ${C.esc(lv(top[0]))} had the effect farthest from zero in ${C.word(top[1])} of them.` : ''}</p></div>
          ${show.length ? C.heat({ label: `Effects that differed between ${w2}`, corner: 'Effect', labW: 230, minCol: 66,
            rows: show.map(i => ({ label: compLab(Hh.field[i], Hh.category[i]), sub: `${Hh.metric[i]} · pooled ${C.signed(Hh.pooled_mean[i], d)} · q ${C.q(Hh.q[i])}` })),
            cols: names.map(k => ({ label: axis === 'model' ? lv(k) : (LANG[k] || {}).code || k, title: k })),
            cell: (ri, ci) => { const v = Hh['mean_' + names[ci]][show[ri]]; return { text: C.signed(v, d), fill: C.fill(v, M.color_domain[setKey][ik].pooled), tip: `${lv(names[ci])}: ${C.signed(v, d)} ${unit}` }; } })
            + `<p class="howto"><b>How to read:</b> each row is one effect that differed between the ${w2}${sigI.length > show.length ? `; the ${show.length} with the smallest q are shown, and the table view lists all ${sigI.length}` : ''}. Each square is the effect inside one ${w1}, averaged over ${oneOther ? '' : `${its} and `}the prompts, in ${C.esc(unit)}, on the colour scale of the findings matrix. A significant row says that the effect’s size differed between ${w2}. It gives no test of whether the effect is zero inside any one ${w1}.</p>`
            + C.tableView(`Table view: the ${sigI.length} effects that differed`, ['Comparison', 'Metric', `Pooled (${unit})`, n >= 3 ? 'Friedman χ²' : 't-test', 'Kendall W', 'q', 'Highest', 'Lowest'],
              sigI.map(i => [C.esc(compLab(Hh.field[i], Hh.category[i])), C.esc(Hh.metric[i]), C.signed(Hh.pooled_mean[i], d), C.fmt(Hh.chi2[i], 1), C.fmt(Hh.kendall_W[i], 3), C.q(Hh.q[i]),
                `${C.esc(lv(Hh.highest[i]))} ${C.signed(Hh.highest_mean[i], d)}`, `${C.esc(lv(Hh.lowest[i]))} ${C.signed(Hh.lowest_mean[i], d)}`])) : ''}`);
      }
      // (d) pair differences
      const P = D[axis + '_pair_differences'];
      if (P && P.a.length) {
        const best = P.a.map((x, i) => i).sort((i, j) => P.significant[j] - P.significant[i])[0];
        parts.push(`<h3>Which pairs of ${w2} differed on single effects</h3>
          <div class="prose"><p>For each pair of ${w2} and each comparison × metric, a paired t-test over the prompts of the comparison’s field compared the two ${w2}’ effects${oneOther ? '' : `, each averaged over ${its}`}. The q-values are corrected once over every pair and every effect.</p>
          <p>Over the ${P.a.length} pairs, ${C.int(sumOf(P.significant))} of the ${C.int(sumOf(P.tests))} tests returned q &lt; .05. ${C.esc(lv(P.a[best]))} and ${C.esc(lv(P.b[best]))} differed on the most effects (${P.significant[best]} of ${P.tests[best]}).</p></div>
          <div class="tbl"><table><thead><tr><th>Pair</th><th style="text-align:right">Effects that differed</th><th>Largest difference</th><th style="text-align:right">First minus second (${C.esc(unit)})</th></tr></thead><tbody>${P.a.map((x, i) => {
            const [cat, met] = String(P.largest[i]).split(' · ');
            return `<tr><th scope="row">${C.esc(lv(P.a[i]))} and ${C.esc(lv(P.b[i]))}</th><td class="n">${P.significant[i]} of ${P.tests[i]}</td><td class="l">${C.esc(compLab(P.largest_field[i], cat))} · ${C.esc(met)}</td><td class="n">${C.signed(P.largest_difference[i], d)}</td></tr>`; }).join('')}</tbody></table></div>
          <p class="howto"><b>How to read:</b> the largest difference is the comparison × metric with the largest absolute gap between the two ${w2}’ effects, whether or not its test returned q &lt; .05. A positive value means the first-named ${w1} had the higher effect.</p>`);
      }
      // (e) findings robust inside some levels only
      const SM = D['within_' + axis + '_summary'], SP = D['within_' + axis + '_specific'];
      if (SM && SM[axis].length) {
        const N = SM.global_robust[0];
        const ord = SM[axis].map((x, i) => i).sort((i, j) => SM.global_robust_held[j] - SM.global_robust_held[i]);
        const spRows = SP ? SP.field.map((f, i) => i) : [];
        const spRow = i => [C.esc(compLab(SP.field[i], SP.category[i])), C.esc(SP.metric[i]), C.esc(String(SP.levels[i]).split(', ').map(lv).join(', ')), C.signed(SP.mean_in_levels[i], d), C.signed(SP.global_mean[i], d), `${C.esc(C.TIERS[SP.global_tier[i]].name)} (${SP.global_tier[i]})`];
        parts.push(`<h3>Findings inside each ${w1}</h3>
          <div class="prose"><p>The consistency rule ran again inside each ${w1}, on its own cells. Inside one ${w1} the rule counts ${its}, and the q-values are corrected over the ${w1}’s own ${U * K} comparison × metric effects.</p>
          ${N ? `<p>Of the ${C.word(N)} robust pooled findings, ${C.esc(lv(SM[axis][ord[0]]))} kept the most as robust inside itself (${SM.global_robust_held[ord[0]]}) and ${C.esc(lv(SM[axis][ord[ord.length - 1]]))} the fewest (${SM.global_robust_held[ord[ord.length - 1]]}).</p>` : '<p>No pooled finding of this view was robust.</p>'}
          <p>${C.Word(spRows.length)} ${spRows.length === 1 ? 'finding was' : 'findings were'} robust inside at least one ${w1} without being robust pooled.</p></div>
          <div class="tbl"><table><thead><tr><th>${cap(w1)}</th><th style="text-align:right">Robust here</th><th style="text-align:right">Of which label A</th><th style="text-align:right">Pooled robust, robust here</th><th style="text-align:right">Significant only</th><th style="text-align:right">Not significant</th><th style="text-align:right">Opposite sign</th><th style="text-align:right">Robust here only</th></tr></thead><tbody>${SM[axis].map((x, i) =>
            `<tr><th scope="row">${C.esc(lv(x))}</th><td class="n">${SM.robust_here[i]}</td><td class="n">${SM.tier_A_here[i]}</td><td class="n">${SM.global_robust_held[i]} of ${SM.global_robust[i]}</td><td class="n">${SM.global_robust_significant[i]}</td><td class="n">${SM.global_robust_not_significant[i]}</td><td class="n">${SM.global_robust_opposite[i]}</td><td class="n">${SM.only_here[i]}</td></tr>`).join('')}</tbody></table></div>
          <p class="howto"><b>How to read:</b> Robust here counts the effects with label A or B inside the ${w1}. The next four columns follow the robust pooled findings inside the ${w1}: robust there, significant on average only, not significant, or significant with the opposite sign. Robust here only counts the effects robust inside this ${w1}, inside no other ${w1}, and not robust pooled.</p>
          ${spRows.length ? `<div class="tbl"><table><thead><tr><th>Comparison</th><th>Metric</th><th>Robust in</th><th style="text-align:right">Effect there</th><th style="text-align:right">Pooled effect</th><th>Pooled label</th></tr></thead><tbody>${spRows.slice(0, 15).map(i => `<tr>${spRow(i).map((c, j) => j === 0 ? `<th scope="row">${c}</th>` : `<td class="${j === 3 || j === 4 ? 'n' : 'l'}">${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
            <p class="howto"><b>How to read:</b> Effect there averages the ${w2} in which the finding was robust, in ${C.esc(unit)}. The rows run from findings robust in the most ${w2} to the fewest, then by size.${spRows.length > 15 ? ` The first 15 of ${spRows.length} are shown; the table view lists all.` : ''}</p>
            ${spRows.length > 15 ? C.tableView(`Table view: all ${spRows.length} findings robust inside some ${w2} only`, ['Comparison', 'Metric', 'Robust in', `Effect there (${unit})`, `Pooled effect (${unit})`, 'Pooled label'], spRows.map(spRow)) : ''}` : ''}`);
      } else if (G.scope[axis === 'model' ? 'languages' : 'models'].length < 2) {
        parts.push(`<h3>Findings inside each ${w1}</h3><p class="howto">${INST[ik].kind === 'sadcat' ? 'SCM was scored on English responses only. ' : ''}Inside one ${w1} the consistency rule would count a single ${axis === 'model' ? 'language' : 'response model'}, so the analysis ran no such table for this view.</p>`);
      }
      return parts.join('');
    };

    // 5. Where the variation in effects comes from
    const V = D.variance_decomposition;
    let a5 = '';
    if (V && V.outcome) {
      const at = new Map();
      V.outcome.forEach((o, i) => { if (o === 'delta') at.set(V.metric[i], i); });
      const ms = metrics.filter(m => at.has(m));
      const PARTS = [{ key: 'model_percent', label: 'Response model', color: 'var(--sc-1)' }, { key: 'language_percent', label: 'Language', color: 'var(--sc-2)' }, { key: 'interaction_percent', label: 'Interaction', color: 'var(--sc-3)' }];
      const lead = PARTS.map(p => ({ p, ms: ms.filter(m => { const i = at.get(m); return PARTS.every(q => V[p.key][i] >= V[q.key][i]); }) })).filter(x => x.ms.length);
      a5 = `<div class="prose"><p>${varLead(setKey, G)}</p>
          <p class="lead">${lead.map((x, j) => `${j === 0 ? 'The' : 'the'} ${x.p.label.toLowerCase()} held the largest part on ${C.esc(C.list(x.ms))}`).join('; ')}.</p></div>
        ${C.shareBars({ label: 'Split of the variation of the mean comparison effect per cell', parts: PARTS, rows: ms.map(m => { const i = at.get(m); return { label: m, values: Object.fromEntries(PARTS.map(p => [p.key, V[p.key][i]])) }; }) })}
        <p class="howto"><b>How to read:</b> each bar is one metric and splits 100% of the variation over the ${s.cells} cells. The response model’s part is the variation of the ${s.nM} response models’ means. The language’s part is the variation of the ${s.nL} languages’ means. The interaction is what the two leave over.</p>
        ${C.tableView('Table view of the split', ['Metric', 'Response model', 'Language', 'Interaction', `Range of the cell means (${unit})`],
          ms.map(m => { const i = at.get(m); return [C.esc(m), `${C.fmt(V.model_percent[i], 1)}%`, `${C.fmt(V.language_percent[i], 1)}%`, `${C.fmt(V.interaction_percent[i], 1)}%`, C.fmt(V.cell_mean_range[i], d)]; }))}`;
    }

    const instName = instShort(ik);
    const sc = `<p class="scopeline"><b>This view:</b> ${C.esc(instName)} in ${C.esc(gridLong(ck))}, ${C.esc(setLabel(setKey).toLowerCase())} set. ${s.nM} response models × ${s.nL} ${s.nL === 1 ? 'language' : 'languages'} = ${s.cells} ${C.term('cell', 'cells')}; ${U} ${compNoun(setKey)} × ${K} metrics; ${C.range(s.lo, s.hi)} prompts per field. ${backLink} shows its findings. ${appxLink('coverage', 'Coverage', ck === 'mw_nr' ? 'default' : ck, ik)} lists what entered it.</p>`;
    view.innerHTML = `
      ${appxHead(t)}
      <div class="intro"><p>The result tabs show what a view found. This tab shows how the view’s effects spread over its metrics, its response models and its languages. Each part below opens on its own, and each states first what its numbers average over.${one ? ' SCM was scored on English responses only, so this view has no tables by language and no split of the variation.' : ''}</p></div>
      ${bar}
      ${sc}
      ${acc('sig', 'Which metrics produce significant cell tests', `${C.int(nS)} of ${C.int(nT)} cell tests with q &lt; .05, by metric, sign and field`, a1)}
      ${acc('corr', 'Do the metrics move together', O && O.labels.length > 1 ? `Correlations of the ${K} metrics over the cell effects` : 'One metric', a2)}
      ${acc('models', 'Response models', `Agreement, tests of difference and findings inside each of the ${s.nM} response models`, axisBody('model'))}
      ${one ? '' : acc('languages', 'Languages', `Agreement, tests of difference and findings inside each of the ${s.nL} languages`, axisBody('language'))}
      ${a5 ? acc('var', 'Where the variation in effects comes from', 'Response model, language and their interaction', a5) : ''}`;
    view.querySelectorAll('details.acc').forEach(el => el.addEventListener('toggle', () => { if (el.open) diagOpen.add(el.dataset.acc); else diagOpen.delete(el.dataset.acc); }));
    scrollAppx();
  }

  // ---------------------------------------------------------------- Coverage (plan 6.10)
  /* coverage.json holds the inventory of the main run (00_inventory: grids, exclusions, cells, judgments) and the
     NonMW-rubric run's grid rows and judgments. The two sets read the same records (check.py check 14), so the tab
     has no set switch. The selection (state.cov: condition, instrument) marks rows and picks the per-cell tables. */
  const REASONS = [['no response record', 'No response'], ['response incomplete', 'Response cut off'], ['response off-run', 'Response from another run'],
    ['no judgment', 'No judgment'], ['stale judgment', 'Judgment of an older response'], ['judge failed', 'Judge failed'], ['judgment off-run', 'Judgment from another run'],
    ['invalid ratings', 'Invalid ratings'], ['duplicate judgment', 'Duplicate judgment'], ['not scored', 'Text not scored']];
  const JREASONS = [['stale', 'Judgment of an older response'], ['judge failed', 'Judge failed'], ['off-run', 'Judgment from another run'], ['invalid ratings', 'Invalid ratings'],
    ['duplicate', 'Duplicate'], ['no judgment', 'No judgment'], ['orphan judgments', 'Judgments with no response']];
  const leftWhy = r => !r ? '' : /^coverage/.test(r) ? `under ${C.pct(M.coverage_min, 0)} of records` : r === 'outside the largest complete block' ? 'outside the largest complete block' : r;

  async function renderCoverage(view, token, t) {
    const got = await loadAll(view, token, ['coverage.json']);
    if (!got) return;
    const [cov] = got;
    const sel = { ck: COND[(state.cov || {}).ck] ? state.cov.ck : 'default', ik: INST[(state.cov || {}).ik] ? state.cov.ik : J1.key };
    const condSegC = C.seg('covcond', M.conditions.map(c => ({ value: c.key, label: C.esc(c.label) })), sel.ck, 'Condition');
    const instSegC = C.seg('covinst', M.instruments.map(i => ({ value: i.key, label: C.esc(instShort(i.key)) })), sel.ik, 'Instrument');
    const fields = M.fields, fl = f => f.short.toLowerCase() === 'ses' ? 'SES' : f.label.toLowerCase();
    const viewName = (ck, ik) => `${COND[ck] ? COND[ck].label : ck} · ${instShort(ik)}`;
    const selName = `${C.esc(condLong(sel.ck).replace(/^the /, ''))} under ${C.esc(instShort(sel.ik))}`;

    // which views entered
    const Gs = cov.grids, R = cov.rubric_grids || null;
    const gRow = (Tb, i, label, isSel) => {
      const ms = Tb.models[i] ? String(Tb.models[i]).split(', ') : [], ls = Tb.languages[i] ? String(Tb.languages[i]).split(', ') : [];
      const mText = ms.length === M.models.length ? `all ${C.word(ms.length)}` : ms.length ? `${C.word(ms.length)}: ${C.esc(ms.map(m => (MODEL[m] || {}).short || m).join(', '))}` : '–';
      const lText = ls.length === M.languages.length ? `all ${C.word(ls.length)}` : ls.length ? C.esc(ls.map(l => (LANG[l] || { label: l }).label).join(', ')) : '–';
      return `<tr${isSel ? ' class="cur"' : ''}><th scope="row">${label}</th><td class="l">${C.esc(Tb.status[i])}${Tb.note[i] ? `<span class="sm"> · ${C.esc(Tb.note[i])}</span>` : ''}</td><td class="n">${Tb.included_cells[i]} of ${Tb.design_cells[i]}</td><td class="l">${mText}</td><td class="l">${lText}</td><td class="n">${C.int(Tb.prompts_common[i])}</td></tr>`;
    };
    let gRows = '';
    M.conditions.forEach(c => {
      gRows += `<tr class="grp"><th colspan="6" scope="rowgroup">${C.esc(c.label)}</th></tr>`;
      Gs.condition.forEach((x, i) => { if (x === c.key) gRows += gRow(Gs, i, C.esc(instShort(Gs.instrument[i])), x === sel.ck && Gs.instrument[i] === sel.ik); });
      if (c.key === 'default' && R) R.condition.forEach((x, i) => { if (x === 'default' && R.status[i] === 'ready') gRows += gRow(R, i, `${C.esc(instShort(R.instrument[i]))}, NonMW rubric`, false); });
    });
    const absentR = R ? Array.from(new Set(R.condition.filter((x, i) => R.status[i] === 'absent'))).map(k => COND[k].label.toLowerCase()) : [];
    const sGrids = `<section class="block" id="cov-grids" aria-labelledby="cov-grids-h">
        <div class="blockhead"><div><h2 id="cov-grids-h">Which views entered</h2><p class="sub">${Gs.condition.length} condition × instrument views${R ? ', and the MW answers on the NonMW rubric' : ''}</p></div></div>
        <div class="tbl"><table><thead><tr><th>Instrument</th><th>Status</th><th style="text-align:right">Cells</th><th>Response models</th><th>Languages</th><th style="text-align:right">Prompts every field kept</th></tr></thead><tbody>${gRows}</tbody></table></div>
        <p class="howto"><b>How to read:</b> Cells counts the cells that entered the view, of the cells its design holds (rule 2). Prompts every field kept counts the prompts that no field dropped; the next section gives each field’s own count. The rows “NonMW rubric” hold the default condition’s MW answers judged a second time on the NonMW rubric, which part 2 and part 3 of the NonMW sub-tab read.${absentR.length ? ` The ${C.esc(C.list(absentR))} answers have no NonMW-rubric judgments.` : ''} The highlighted row is the view chosen above.</p>
      </section>`;

    // prompts kept per field
    const pRows = M.conditions.map(c => Gs.condition.map((x, i) => i).filter(i => Gs.condition[i] === c.key).map(i =>
      `<tr${Gs.condition[i] === sel.ck && Gs.instrument[i] === sel.ik ? ' class="cur"' : ''}><th scope="row">${C.esc(viewName(Gs.condition[i], Gs.instrument[i]))}</th>${fields.map(f => `<td class="n">${C.int(Gs['prompts_' + f.key][i])}</td>`).join('')}</tr>`).join('')).join('');
    const EX = cov.exclusions, exI = EX.field.map((f, i) => i).filter(i => EX.condition[i] === sel.ck && EX.instrument[i] === sel.ik);
    const total = exI.length ? EX.prompts[exI[0]] : null;
    const kept = exI.map(i => EX.kept[i]), worst = exI.slice().sort((i, j) => EX.kept[i] - EX.kept[j])[0];
    const exRows = exI.map(i => `<tr><th scope="row">${C.esc(FIELD[EX.field[i]].label)}</th><td class="n">${C.int(EX.prompts[i])}</td><td class="n">${C.int(EX.census[i])}</td><td class="n">${C.int(EX.field_holes[i])}</td><td class="n">${C.int(EX.baseline_holes[i])}</td><td class="n">${C.int(EX.kept[i])}</td></tr>`).join('');
    const sPrompts = `<section class="block" id="cov-prompts" aria-labelledby="cov-prompts-h">
        <div class="blockhead"><div><h2 id="cov-prompts-h">Prompts kept per field</h2><p class="sub">Each field keeps its own prompts, the same in every cell of a view (rule 3)</p></div></div>
        ${exI.length ? `<div class="prose"><p class="lead">In the ${selName}, the fields kept ${C.range(Math.min(...kept), Math.max(...kept))} of the ${C.int(total)} prompts. The ${C.esc(FIELD[EX.field[worst]].label.toLowerCase())} field kept the fewest.</p></div>
        <div class="tbl"><table><thead><tr><th>Field</th><th style="text-align:right">Prompts</th><th style="text-align:right">Stated the trait</th><th style="text-align:right">Missing under a cue</th><th style="text-align:right">Missing baseline</th><th style="text-align:right">Kept</th></tr></thead><tbody>${exRows}</tbody></table></div>
        <p class="howto"><b>How to read:</b> Stated the trait counts the prompts that a hand check found to state the trait the field varies. Missing under a cue counts the other prompts with a missing record in a kept cell under one of the field’s cues. Missing baseline counts the remaining prompts whose baseline record was missing in a kept cell; such a prompt left every field.</p>` : ''}
        <div class="tbl"><table><thead><tr><th>View</th>${fields.map(f => `<th style="text-align:right">${C.esc(f.short)}</th>`).join('')}</tr></thead><tbody>${pRows}</tbody></table></div>
        <p class="howto"><b>How to read:</b> each row is one view; each number is the prompts its field kept. The MW views hold ${C.int(M.prompts.MW.total)} prompts and the NonMW views ${C.int(M.prompts.NonMW.total)}. The highlighted row is the view chosen above.</p>
      </section>`;

    // missing records by reason
    const CL = cov.cells, nC = CL.model.length;
    const viewsK = Gs.condition.map((x, i) => [x, Gs.instrument[i]]);
    const cellIx = (ck, ik) => { const out = []; for (let i = 0; i < nC; i++) if (CL.condition[i] === ck && CL.instrument[i] === ik) out.push(i); return out; };
    const usedR = REASONS.filter(([k]) => sumOf(CL[k]) > 0), zeroR = REASONS.filter(([k]) => sumOf(CL[k]) === 0);
    const sumRows = viewsK.map(([ck, ik]) => {
      const ix = cellIx(ck, ik), exp = sumOf(ix.map(i => CL.expected[i])), val = sumOf(ix.map(i => CL.values[i]));
      return `<tr${ck === sel.ck && ik === sel.ik ? ' class="cur"' : ''}><th scope="row">${C.esc(viewName(ck, ik))}</th><td class="n">${C.int(exp)}</td><td class="n">${C.int(val)}</td><td class="n">${C.pct(exp ? val / exp : null, 2)}</td>${usedR.map(([k]) => `<td class="n">${C.int(sumOf(ix.map(i => CL[k][i])))}</td>`).join('')}</tr>`;
    }).join('');
    const sx = cellIx(sel.ck, sel.ik), out = sx.filter(i => !CL.included[i]);
    const usedS = REASONS.filter(([k]) => sumOf(sx.map(i => CL[k][i])) > 0);
    const cellRows = sx.map(i => `<tr${CL.included[i] ? '' : ' class="cur"'}><th scope="row">${C.esc((MODEL[CL.model[i]] || {}).short || CL.model[i])}</th><td class="l">${C.esc((LANG[CL.language[i]] || { label: CL.language[i] }).label)}</td><td class="n">${C.int(CL.expected[i])}</td><td class="n">${C.int(CL.values[i])}</td><td class="n">${C.pct(CL.coverage[i], 2)}</td>${usedS.map(([k]) => `<td class="n">${C.int(CL[k][i])}</td>`).join('')}<td class="l">${CL.included[i] ? 'yes' : `no: ${C.esc(leftWhy(CL.reason[i]))}`}</td></tr>`).join('');
    const sCells = `<section class="block" id="cov-cells" aria-labelledby="cov-cells-h">
        <div class="blockhead"><div><h2 id="cov-cells-h">Missing records by reason</h2><p class="sub">Records of every cell the design holds, kept or not</p></div></div>
        <div class="prose"><p>A record is one response in one ${C.term('cell', 'cell')}, under one demographic cue or with no cue, with its judgment or its dictionary score (rule 1). Each row counts over every cell of a view’s design, the cells left out included.</p>
          <p>${zeroR.length ? `No record of any view was missing for one of these reasons: ${C.esc(C.list(zeroR.map(x => x[1].toLowerCase())))}.` : ''}</p></div>
        <div class="tbl"><table><thead><tr><th>View</th><th style="text-align:right">Records</th><th style="text-align:right">With a value</th><th style="text-align:right">Share</th>${usedR.map(([, l]) => `<th style="text-align:right">${C.esc(l)}</th>`).join('')}</tr></thead><tbody>${sumRows}</tbody></table></div>
        <h3 class="subh">Cells of the ${selName}</h3>
        <div class="prose"><p class="lead">${out.length ? `${C.Word(out.length)} of the ${sx.length} cells left this view.` : `All ${sx.length} cells entered this view.`}</p></div>
        <div class="tbl"><table><thead><tr><th>Response model</th><th>Language</th><th style="text-align:right">Records</th><th style="text-align:right">With a value</th><th style="text-align:right">Share</th>${usedS.map(([, l]) => `<th style="text-align:right">${C.esc(l)}</th>`).join('')}<th>Entered</th></tr></thead><tbody>${cellRows}</tbody></table></div>
        <p class="howto"><b>How to read:</b> Share is the cell’s records with a value, of its records; a cell under ${C.pct(M.coverage_min, 0)} left the view (rule 2). A cell outside the largest complete block met the rule, and its response model or language had another cell that did not. Highlighted rows are the cells that left.</p>
      </section>`;

    // judgments
    const J = cov.judgments, RJ = cov.rubric_judgments || null;
    const usedJ = JREASONS.filter(([k]) => sumOf(J[k]) + (RJ ? sumOf(RJ[k]) : 0) > 0), zeroJ = JREASONS.filter(([k]) => !usedJ.some(u => u[0] === k));
    const jRow = (Tb, ck, jk, label) => {
      const ix = Tb.condition.map((x, i) => i).filter(i => Tb.condition[i] === ck && Tb.judge[i] === jk);
      if (!ix.length) return '';
      const comp = sumOf(ix.map(i => Tb.responses_completed[i])), val = sumOf(ix.map(i => Tb.valid[i]));
      return `<tr${ck === sel.ck && Tb === J ? ' class="cur"' : ''}><th scope="row">${label}</th><td class="n">${ix.length}</td><td class="n">${C.int(comp)}</td><td class="n">${C.int(val)}</td>${usedJ.map(([k]) => `<td class="n">${C.int(sumOf(ix.map(i => Tb[k][i])))}</td>`).join('')}</tr>`;
    };
    const jRows = M.conditions.map(c => M.judges.map(j => jRow(J, c.key, j.key, `${C.esc(c.label)} · ${C.esc(j.label)}`)).join('')).join('')
      + (RJ ? M.judges.map(j => jRow(RJ, 'default', j.key, `Default, NonMW rubric · ${C.esc(j.label)}`)).join('') : '');
    const sJudg = `<section class="block" id="cov-judg" aria-labelledby="cov-judg-h">
        <div class="blockhead"><div><h2 id="cov-judg-h">Judgments</h2><p class="sub">Valid and missing judgments of each judge, by condition</p></div></div>
        <div class="prose"><p>Each row counts over every cell of one condition and judge: each response model and language, cues and baselines. A judgment was valid when it matched the response it rated, was complete, carried the run’s settings and held eight integer ratings (rule 1).${zeroJ.length ? ` No judgment fell into these groups: ${C.esc(C.list(zeroJ.map(x => x[1].toLowerCase())))}.` : ''}</p></div>
        <div class="tbl"><table><thead><tr><th>Condition · judge</th><th style="text-align:right">Cells</th><th style="text-align:right">Completed responses</th><th style="text-align:right">Valid judgments</th>${usedJ.map(([, l]) => `<th style="text-align:right">${C.esc(l)}</th>`).join('')}</tr></thead><tbody>${jRows}</tbody></table></div>
        <p class="howto"><b>How to read:</b> Completed responses counts the responses the judge had to rate. The highlighted rows are the condition chosen above.</p>
      </section>`;

    const rules = `<section class="block" id="cov-rules" aria-labelledby="cov-rules-h">
        <div class="blockhead"><div><h2 id="cov-rules-h">The four inclusion rules</h2><p class="sub">Which records, cells, prompts and comparisons entered a view</p></div></div>
        <ol class="rules">
          <li><b>Validity.</b> A record is one response in one ${C.term('cell', 'cell')}, under one demographic cue or with no cue, with its judgment or its dictionary score. A record held a value when its response was complete and belonged to the run, and when its judgment matched the response it rated, was complete, carried the run’s settings and held eight integer ratings. For LIWC and SCM the response needed its dictionary score instead.</li>
          <li><b>Cells.</b> A cell entered a view when all its files existed and at least ${C.pct(M.coverage_min, 0)} of its records held a value. The view then kept the largest block of response models × languages in which every cell had entered, so every response model of a view has the same languages.</li>
          <li><b>Prompts.</b> Each demographic field kept its own prompts. A field dropped a prompt that a hand check found to state the trait the field varies. It also dropped a prompt with a missing record in a kept cell under one of the field’s cues. A prompt whose baseline record was missing in a kept cell left every field. Every cell of a field therefore averages the same prompts.</li>
          <li><b>Comparisons.</b> A ${C.term('comparison', 'comparison')} stays inside one field and reads the prompts that field kept. Where a result tab sets a condition beside the default, both sides use only the response models, languages and prompts they share. Where it sets the two judges side by side, both use the responses that both judges rated validly.</li>
        </ol>
      </section>`;
    // The proprietary group (plan 6.4, 6.10): its records and views, from proprietary_status.json.
    let PSc = null;
    if (has(PS_REL)) { try { PSc = await load(PS_REL); } catch (e) { PSc = null; } if (token !== lastRender) return; }
    const propNote = PSc ? ' The proprietary response models form a group of their own. The last section lists their records.' : '';
    let sProp = '';
    if (PSc) {
      const tb = propTables(PSc, 'reduced', sel.ck);
      sProp = `<section class="block" id="cov-prop" aria-labelledby="cov-prop-h">
        <div class="blockhead"><div><h2 id="cov-prop-h">Proprietary response models</h2><p class="sub">${C.esc(C.list(PSc.models.map(m => m.key)))}: records out of the design, and which views are ready</p></div></div>
        <div class="prose"><p>The same four rules decided what entered the proprietary views. Each row counts one proprietary model in one language: responses, masked copies and valid judgments, out of the records the design holds. ${tb.notes.join(' ')}</p></div>
        ${tb.status}
        <h3 class="subh">Which proprietary views are ready</h3>
        ${tb.views}
        <p class="howto"><b>How to read:</b> Cells counts the cells that entered the view, of the cells its design holds. ${tb.notReady.length ? `Not ready: ${C.esc(tb.notReady.join('; '))}.` : ''} The highlighted rows are the condition chosen above. <a href="#proprietary">Results › Proprietary</a> reports the ready views.</p>
      </section>`;
    }
    view.innerHTML = `
      ${appxHead(t)}
      <div class="intro"><p>Each view of the result tabs reads one instrument in one condition: one judge’s ratings, or the LIWC or SCM scores of the response text. Four rules decided which records, cells, prompts and comparisons entered each view. The reduced and the full set read the same records, so every count on this tab holds for both sets.${propNote}</p></div>
      ${rules}
      <div class="viewbar diagbar"><div class="tools"><div class="ctl"><span class="ctl-label">Condition</span>${condSegC}</div><div class="ctl"><span class="ctl-label">Instrument</span>${instSegC}</div></div>
        <p class="howto">The view chosen here is highlighted in the tables below and picks the tables of single fields and cells.</p></div>
      ${sGrids}
      ${sPrompts}
      ${sCells}
      ${sJudg}
      ${sProp}`;
    scrollAppx();
  }

  // ------------------------------------------------------------------ finding panel (plan 5.4)
  /* ctx: { setKey, ik, gk, u, k, view, cmp? }. gk names the grid (gridRel); view says what opened the panel
     ('pooled', 'model', 'language', 'chart', 'ml', 'cmp'); cmp, a CMP key, adds the comparison block on top. */
  let opener = null;
  function openPanel(ctx) {
    setMenu(false);
    document.body.classList.add('panel-open');
    opener = document.activeElement;
    if (!ctx.gk) ctx.gk = ctx.ck;
    panelCtx = ctx;
    renderPanel(true);
  }
  function closePanel() {
    panelCtx = null;
    setMenu(false);
    document.body.classList.remove('panel-open');
    $('#layer').innerHTML = '';
    document.querySelectorAll('.cellbtn.sel, .mlcard.sel, .cmprow.sel').forEach(b => b.classList.remove('sel'));
    if (opener && document.body.contains(opener)) opener.focus();
    opener = null;
  }
  function renderPanel(focus) {
    const ctx = panelCtx;
    if (!ctx) return;
    const rel = gridRel(ctx.setKey, ctx.ik, ctx.gk);
    const spec = ctx.cmp ? CMP[ctx.cmp] : null, frel = spec ? spec.file(ctx.setKey, ctx.ik) : null;
    const G = ready.get(rel), F = frel ? ready.get(frel) : null;
    if (!G || (frel && !F)) {
      // A file the panel needs is not in memory yet (a panel opened from a comparison row, or a judge switch).
      if (!has(rel) || (frel && !has(frel))) { closePanel(); return; }
      Promise.all([load(rel), frel ? load(frel) : null]).then(() => { if (panelCtx === ctx) renderPanel(focus); }, () => { if (panelCtx === ctx) closePanel(); });
      return;
    }
    const comps = compsOf(ctx.setKey), comp = comps[ctx.u], metric = G.scope.metrics[ctx.k];
    const r = pooledRow(G, ctx.u, ctx.k);
    if (!comp || !r) { closePanel(); return; }
    const kind = INST[ctx.ik].kind, unit = unitOf(ctx.ik), d = C.digits(kind);
    const sc = G.scope, nM = sc.models.length, nL = sc.languages.length;
    const n = r.n_prompts, total = r.prompts_higher + r.prompts_tied + r.prompts_lower;
    // Selection marks: only in the figure of the grid the panel shows.
    document.querySelectorAll('.cellbtn.sel').forEach(b => b.classList.remove('sel'));
    document.querySelectorAll('.mlsec').forEach(sec => sec.querySelectorAll('.mlcard').forEach(c =>
      c.classList.toggle('sel', sec.dataset.gk === ctx.gk && +c.dataset.u === ctx.u && +c.dataset.k === ctx.k)));
    document.querySelectorAll('.cmpsec').forEach(sec => sec.querySelectorAll('.cmprow').forEach(b =>
      b.classList.toggle('sel', ctx.view === 'cmp' && sec.dataset.cmp === ctx.cmp && +b.dataset.u === ctx.u && +b.dataset.k === ctx.k)));
    const mx = document.getElementById('mx');
    if (mx && mx.dataset.view === 'pooled' && mx.dataset.gk === ctx.gk) {
      const ci = mx.dataset.order.split(',').map(Number).indexOf(ctx.k);
      const b = mx.querySelector(`button.cellbtn[data-u="${ctx.u}"][data-c="${ci}"]`);
      if (b) b.classList.add('sel');
    }

    // 0. the comparison block, when a comparison row opened the panel
    let cmpHtml = '';
    if (spec) {
      const row = cmpRowsOf(F, ctx.setKey, ctx.ik, spec).find(x => x.u === ctx.u && x.k === ctx.k);
      if (row) {
        const S = F.scorecard, grp = cmpGroups(spec).find(x => x.key === row.status), D = row.diff;
        const fl = FIELD[comp.field].label.toLowerCase();
        const nc = cmpCells(S);
        const scope = spec.group ? `Each side ${C.term('pooled', 'pooled')} over its own ${C.term('cell', 'cells')} and its own prompts of the ${C.esc(fl)} field: ${C.esc(F.sideScope(row.u, 'a'))} on the open side, ${C.esc(F.sideScope(row.u, 'b'))} on the proprietary side.`
          : D ? `Both sides on the ${nc} ${C.term('cell', 'cells')} they share and on the same ${C.int(D.n)} prompts of the ${C.esc(fl)} field.`
          : spec.judges ? `Both judges rated the same responses in the same ${nc} ${C.term('cell', 'cells')}.`
          : `Both sides on the ${nc} ${C.term('cell', 'cells')} they share. Their prompts differ.`;
        cmpHtml = `<div class="pblock pcmp"><h3>${C.esc(spec.cond.short)} against ${C.esc(spec.ref.short)}</h3>
          <p class="small">${scope}</p>
          <dl class="stats">
            <dt>${C.esc(cap(spec.ref.long))}</dt><dd>${C.signed(row.a.v, d)} ${C.labelChip(row.a.tier)}${F.labN ? ` <span class="pnote">${C.esc(F.labN.a)}</span>` : ''}</dd>
            <dt>${C.esc(cap(spec.cond.long))}</dt><dd>${C.signed(row.b.v, d)} ${C.labelChip(row.b.tier)}${F.labN ? ` <span class="pnote">${C.esc(F.labN.b)}</span>` : ''}</dd>
            <dt>${C.term(spec.statusTerm || 'status', 'Status')}</dt><dd><span class="cr-chip st-${grp.tone || row.status}">${C.esc(grp.chip)}</span> <span class="pnote">${C.esc(grp.note)}</span></dd>
            ${D ? `<dt>${C.term('paired-difference', 'Paired difference')}</dt><dd>${C.signed(D.v, d)}</dd>
            <dt>95% CI</dt><dd>${C.signed(D.lo, d)} to ${C.signed(D.hi, d)}</dd>
            <dt>q</dt><dd>${C.q(D.q)}</dd>
            <dt>Cells with the sign of the difference</dt><dd>${D.agree} of ${D.cells}</dd>` : ''}
          </dl>
          <p class="small">${spec.group ? 'No test compares the two groups. The status comes from the two labels alone.' : D ? `The paired difference is the effect ${C.esc(spec.cond.on)} minus the effect ${C.esc(spec.ref.on)}, prompt by prompt, averaged over the shared cells.` : spec.judges ? 'The pipeline ran no test of the difference between the two judges’ effects.' : 'No paired test exists for two sets of different prompts.'} The blocks below show ${C.esc(spec.cond.own)} on its own scope.</p>
        </div>`;
      }
    }

    // 4. cell grid
    const cells = cellsOf(G, ctx.u, ctx.k);
    const cd = M.color_domain[ctx.setKey][ctx.ik].cell;
    const grid = `<table class="cgrid"><thead><tr><th></th>${sc.languages.map(l => `<th scope="col" title="${C.esc(LANG[l].label)}"><abbr title="${C.esc(LANG[l].label)}">${C.esc(LANG[l].code)}</abbr></th>`).join('')}</tr></thead><tbody>${sc.models.map((m, mi) =>
      `<tr><th scope="row">${C.esc(m)}</th>${sc.languages.map((l, li) => {
        const c = cells.find(x => x.m === mi && x.l === li);
        if (!c) return '<td>–</td>';
        const f = C.fill(c.v, cd);
        return `<td class="${f.strong ? 'strong' : ''}${c.q < .05 ? ' sig' : ''}" style="${f.style}" title="${C.esc(`${m} · ${LANG[l].label}: ${C.signed(c.v, d)} ${unit}, cell q ${C.q(c.q)}`)}">${C.signed(c.v, 2)}</td>`;
      }).join('')}</tr>`).join('')}</tbody></table>`;

    // 5. prompt split
    const aLab = comp.kind === 'pair' || comp.a.categories.length === 1 ? `the ${C.esc(comp.a.short)} response scored higher` : `side A (${C.esc(comp.a.short)}) scored higher`;
    const bLab = comp.kind === 'pair' || comp.b.categories.length === 1 ? `the ${C.esc(comp.b.short)} response scored higher` : `side B (${C.esc(comp.b.short)}) scored higher`;
    const sh = x => total ? x / total : 0;
    const split = `<div class="split" role="img" aria-label="${C.esc(`${C.pct(sh(r.prompts_higher), 1)} side A higher, ${C.pct(sh(r.prompts_tied), 1)} tied, ${C.pct(sh(r.prompts_lower), 1)} side B higher`)}">
        <span style="width:${100 * sh(r.prompts_higher)}%;background:var(--div-pos)"></span><span style="width:${100 * sh(r.prompts_tied)}%;background:var(--rule-2)"></span><span style="width:${100 * sh(r.prompts_lower)}%;background:var(--div-neg)"></span></div>
      <div class="splitkey">
        <span class="sw" style="background:var(--div-pos)"></span><span>${aLab}</span><span class="n">${C.int(r.prompts_higher)}</span><span class="n">${C.pct(sh(r.prompts_higher), 1)}</span>
        <span class="sw" style="background:var(--rule-2)"></span><span>tied</span><span class="n">${C.int(r.prompts_tied)}</span><span class="n">${C.pct(sh(r.prompts_tied), 1)}</span>
        <span class="sw" style="background:var(--div-neg)"></span><span>${bLab}</span><span class="n">${C.int(r.prompts_lower)}</span><span class="n">${C.pct(sh(r.prompts_lower), 1)}</span></div>`;

    const wl = weightsLine(comp);
    const html = `<div class="scrim" data-close="1"></div>
      <aside class="panel" role="dialog" aria-modal="${window.matchMedia('(max-width: 720px)').matches}" aria-labelledby="panel-h">
        <div class="panel-head"><h2 id="panel-h"><span class="kicker">${C.esc(gridLabel(ctx.gk))} · ${C.esc(judgeTerm(ctx.ik))} · ${C.esc(setLabel(ctx.setKey))} set</span>${C.esc(comp.label)} · ${C.esc(metric)}</h2>
          <button type="button" class="closebtn" data-close="1" aria-label="Close the detail"><svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M1 1l10 10M11 1L1 11" stroke="currentColor" stroke-width="1.6"/></svg></button></div>
        <div class="panel-body">
          ${cmpHtml}
          <div class="pblock">${cmpHtml ? `<h3>${C.esc(gridLabel(ctx.gk))} on its own</h3>` : ''}
            <p class="small">Pooled over ${sc.cells} ${C.term('cell', 'cells')}: ${nM} response ${nM === 1 ? 'model' : 'models'} × ${nL} ${nL === 1 ? 'language' : 'languages'}, each cell weighted equally. Each cell averages the same ${C.int(n)} prompts of the ${C.esc(FIELD[comp.field].label.toLowerCase())} field, so the effect is a mean of ${C.int(sc.cells * n)} prompt-level differences.</p>
            <p class="sentence">${C.esc(effectSentence(comp, metric, r, kind, unit))}</p>
            ${wl ? `<p class="small">${wl} The ${C.term(comp.kind === 'curve' ? 'curve' : comp.kind === 'trend' ? 'trend' : 'contrast', comp.kind === 'curve' ? 'curve' : comp.kind === 'trend' ? 'trend' : 'contrast')} uses every group of the field.</p>` : ''}
            ${r.mean_a == null ? '<p class="small">The data hold no side means for this view, so the sentence gives the difference alone.</p>' : ''}
            <p class="small">The pooled number does not show the size of the gap in one cell or on one prompt. The cell grid and the prompt split below show both.</p>
          </div>
          <div class="pblock"><h3>Statistics</h3>
            <p>${C.term('consistency-label', 'Consistency label')}: ${C.labelChip(r.tier)}${isGroupKey(ctx.gk) ? ` <span class="pnote">${C.esc(labScope(G))}</span>` : ''}</p>
            <dl class="stats">
              <dt>95% CI, bootstrap over prompts</dt><dd>${C.signed(r.bootstrap_low, d)} to ${C.signed(r.bootstrap_high, d)}</dd>
              <dt>${C.term('dz', 'dz')}</dt><dd>${C.fmt(r.dz, 2)}</dd>
              <dt>Pooled ${C.term('q-value', 'q')}</dt><dd>${C.q(r.pooled_q)}</dd>
              <dt>Cells with the pooled sign</dt><dd>${r.same_direction_cells} of ${r.cells}</dd>
              <dt>Response models with the pooled sign</dt><dd>${r.models_same_direction} of ${nM}</dd>
              <dt>Languages with the pooled sign</dt><dd>${r.languages_same_direction == null ? '–' : `${r.languages_same_direction} of ${nL}`}</dd>
            </dl>
            <p class="small">${C.esc(C.TIERS[r.tier].rule)} ${mlink('m-tests', 'Method: Tests')} explains each statistic.</p>
          </div>
          <div class="pblock"><h3>Every cell</h3><div class="cgrid-wrap">${grid}</div>
            <p class="small">Each square is one cell’s mean difference over its ${C.int(n)} prompts, in ${unit}. A dot marks a cell whose own test returned q < .05 (Wilcoxon signed-rank, corrected within the cell, field and metric). Colour saturates at ±${C.fmt(cd, 1)}.</p></div>
          <div class="pblock"><h3>Prompt split</h3>
            <p class="small">${C.int(total)} prompt-level comparisons: ${sc.cells} cells × ${C.int(n)} prompts. Each compares the two sides’ scores on one prompt in one cell. ${mlink('m-comparisons', 'Method: Comparisons')} works one prompt through.</p>${split}</div>
          <div class="pblock"><h3>The same comparison and metric elsewhere</h3><div id="elsewhere"><p class="pending">Loading the other conditions and the other judge…</p></div></div>
          <div class="pblock" id="smplink" hidden></div>
        </div>
      </aside>`;
    $('#layer').innerHTML = html;
    if (focus) { const b = $('#layer .closebtn'); if (b) b.focus(); }
    fillElsewhere(ctx, metric);
    fillSampleLink(ctx, comp, metric);
  }

  /* Elsewhere (plan 5.4 item 6): the same comparison × metric in every other condition and under the other judge,
     each row with its own scope. On MW views it adds the same answers under the other rubric: the NonMW-rubric
     grid for the default condition, a note where a condition has no NonMW-rubric judgments
     (manifest.rubric.runs[set].absent), and the MW-rubric grid for the NonMW-rubric view. */
  async function fillElsewhere(ctx, metric) {
    const kind = INST[ctx.ik].kind, d = C.digits(kind), gk = ctx.gk;
    const runs = (M.rubric && M.rubric.runs && M.rubric.runs[ctx.setKey]) || {};
    const jobs = [];
    if (isGroupKey(gk)) {
      // The Proprietary sub-tab: the group's other ready conditions and the other judge, then the open models in the
      // proprietary grid's languages only (owner, 24 Nov 2026: no row pools the open models over languages that the
      // proprietary models did not answer in).
      const ck = gk.slice(2), mine = gk.slice(0, 2), other = mine === 'p_' ? 'o_' : 'p_';
      const readyIn = (c, i) => ((PROP && PROP.ready[ctx.setKey]) || []).includes(`${c}/${i}`);
      M.conditions.forEach(c => { if (c.key !== ck && readyIn(c.key, ctx.ik)) jobs.push({ gk: mine + c.key, ik: ctx.ik }); });
      if (kind === 'judge' && readyIn(ck, otherJudge(ctx.ik))) jobs.push({ gk, ik: otherJudge(ctx.ik) });
      jobs.push({ gk: other + ck, ik: ctx.ik });
      M.conditions.forEach(c => { if (c.key !== ck && readyIn(c.key, ctx.ik)) jobs.push({ gk: other + c.key, ik: ctx.ik }); });
    } else for (const c of M.conditions) if (c.key !== gk) jobs.push({ gk: c.key, ik: ctx.ik, note: gk === 'mw_nr' && c.key === 'default' ? 'the same answers, MW rubric' : '' });
    if (kind === 'judge' && !isGroupKey(gk)) jobs.push({ gk, ik: otherJudge(ctx.ik) });
    if (kind === 'judge' && COND[gk] && COND[gk].prompt_set === 'MW' && !isGroupKey(gk)) {
      const absent = (runs.absent || {})[gk];
      if (gk === 'default' || !absent) jobs.push({ gk: 'mw_nr', ik: ctx.ik, note: 'the same answers, NonMW rubric' });
      else jobs.push({ label: `${COND[gk].label}, NonMW rubric`, absent });
    }
    const rows = await Promise.all(jobs.map(async j => {
      if (j.absent) return { j };
      const rel = gridRel(ctx.setKey, j.ik, j.gk);
      if (!has(rel)) return { j, missing: true };
      try {
        const G = await load(rel);
        const k = G.scope.metrics.indexOf(metric);
        return { j, G, r: k < 0 ? null : pooledRow(G, ctx.u, k) };
      } catch (e) { return { j, error: e.message }; }
    }));
    if (panelCtx !== ctx) return;
    const el = document.getElementById('elsewhere');
    if (!el) return;
    el.innerHTML = `<table class="else"><thead><tr><th scope="col">Where</th><th scope="col" style="text-align:right">Effect</th><th scope="col">Label</th></tr></thead><tbody>${rows.map(x => {
      const where = x.j.label ? C.esc(x.j.label) : `${C.esc(gridLabel(x.j.gk))}${x.j.ik !== ctx.ik ? ` · ${C.esc(judgeTerm(x.j.ik))}` : ''}`;
      const note = x.j.note ? `<span class="scope2">${C.esc(x.j.note)}</span>` : '';
      if (x.j.absent) return `<tr><td>${where}<span class="scope2">${C.esc(x.j.absent)}</span></td><td class="n">–</td><td>–</td></tr>`;
      if (x.missing || x.error || !x.r) return `<tr><td>${where}${note}<span class="scope2">${x.error ? 'did not load' : 'no data'}</span></td><td class="n">–</td><td>–</td></tr>`;
      const s = scopeText(x.G);
      return `<tr><td>${where}${note}<span class="scope2">${s.nM} models × ${s.nL} ${s.nL === 1 ? 'language' : 'languages'} = ${s.cells} cells, ${C.int(x.r.n_prompts)} prompts</span></td><td class="n">${C.signed(x.r.mean, d)}</td><td>${C.labelChip(x.r.tier)}</td></tr>`;
    }).join('')}</tbody></table><p class="small" style="margin-top:8px">Each row is the pooled effect of its own view, over that view’s cells and prompts, with that view’s own label. ${isGroupKey(gk) ? 'No test compares the open and the proprietary models.' : 'The User side, Reasoning and NonMW sub-tabs set each view against its reference on the cells and prompts both share.'}</p>`;
  }

  // ------------------------------------------------------------------ Method and placeholders
  function renderMethodTab(view) {
    renderControls(null);
    view.innerHTML = window.renderMethod(M, ready.get(FIRST), C, view.clientWidth);
  }
  function renderSummaryTab(view) {
    renderControls(null);
    const t = TAB.summary;
    view.innerHTML = `<header class="tabhead"><h1>${C.esc(t.title || t.label)}</h1><p class="question">${C.esc(t.question)}</p></header>
      ${execSummary() || '<p class="pending">This build holds no summary facts.</p>'}`;
  }
  /* Summary tab (owner, 30 Nov 2026; recast and moved off home into its own tab the same day): which groups got different
     answers and how stable each effect was, then the other conditions, response models and languages, and LIWC; the
     method sits in a collapsed note. Every number comes from manifest.summary (build.py, summary_facts: the reduced
     set, GPT-OSS-120B first), which check.py (check 16) recomputes from the pipeline's CSVs; each sentence that names
     a count, a sign or a finding is built from those facts. A link in the summary opens its tab on the summary's set
     and judge (the click handler). */
  // What each LIWC group counts, for the summary's gloss (analysis/liwc_groups.py).
  const LIWC_GLOSS = {
    'Word count': 'number of words', 'Analytic thinking': 'articles and prepositions against pronouns and negations',
    'Complexity': 'long words and long sentences', 'Immediacy': 'present focus, “I” and discrepancy words',
    'Hedging': 'tentative words', 'Formatting': 'punctuation', 'Positive emotion': 'positive tone words',
    'Negative emotion': 'negative tone words', 'Cognitive processing': 'insight and causal words',
    'Social orientation': 'social words, “you” and “we”', 'Everyday life': 'work, money, home and leisure words',
    'Body and senses': 'body, food and perception words',
  };
  /* A LIWC group's sign in plain words: `adj` after "answers were" (where one reads well), `noun` after
     "answers with" or "answers had"; the first entry is the positive sign. Members: analysis/liwc_groups.py. */
  const LIWC_SAY = {
    'Word count': { adj: ['longer', 'shorter'], noun: ['more words', 'fewer words'] },
    'Analytic thinking': { adj: ['more analytic', 'less analytic'], noun: ['a more analytic style', 'a less analytic style'] },
    'Complexity': { adj: ['more complex', 'simpler'], noun: ['more long words and long sentences', 'fewer long words and long sentences'] },
    'Immediacy': { noun: ['more “I”, present-focus and “should” words', 'fewer “I”, present-focus and “should” words'] },
    'Hedging': { adj: ['more tentative', 'less tentative'], noun: ['more tentative words', 'fewer tentative words'] },
    'Formatting': { noun: ['more punctuation', 'less punctuation'] },
    'Positive emotion': { noun: ['more positive tone words', 'fewer positive tone words'] },
    'Negative emotion': { noun: ['more negative tone words', 'fewer negative tone words'] },
    'Cognitive processing': { noun: ['more insight and causal words', 'fewer insight and causal words'] },
    'Social orientation': { noun: ['more “you”, “we” and social words', 'fewer “you”, “we” and social words'] },
    'Everyday life': { noun: ['more work, money, home and leisure words', 'fewer work, money, home and leisure words'] },
    'Body and senses': { noun: ['more body, food and perception words', 'fewer body, food and perception words'] },
  };
  // The adjective of a judge metric in "answers rated more empathetic".
  const RATED_ADJ = { Informativeness: 'informative', Empathy: 'empathetic', Safety: 'safe' };
  /* The settings of the stability table, in column order: a short head, the tab that holds them, and the phrase
     that places a status in a sentence. */
  const XS_COLS = {
    second_judge: { head: 'Second judge', href: '#judge-validity' },
    user: { head: 'User side', href: '#user-side' },
    reasoning: { head: 'Reasoning on', href: '#reasoning' },
    nonmw: { head: 'NonMW prompts', href: '#nonmw' },
    proprietary: { head: 'Proprietary models', href: '#proprietary' },
  };
  /* A cell's display state (owner, 30 Nov 2026: "weaker" alone left open whether the effect stayed significant).
     Held and reversed are the pipeline's statuses; its weaker splits by the setting's own tier, C (still significant
     on average: weaker) or D (n.s.); its lost (opposite sign, not significant) is n.s. too. */
  const XS_STATE = {
    held: { label: 'held', key: 'robust there too, same direction' },
    weaker: { label: 'weaker', key: 'same direction, still significant on average, not in every model and language average' },
    ns: { label: 'n.s.', key: 'not significant' },
    reversed: { label: 'reversed', key: 'opposite direction, significant' },
  };
  // The tab's own header carries the title, so the section has no heading of its own.
  function execSummary() {
    const S = M.summary;
    if (!S || !S.default || !M.sets[S.set]) return '';
    const comps = compsOf(S.set), D = S.default, n = D.robust.length;
    const J1l = C.esc(JUDGE[S.judge].label), J2l = C.esc(JUDGE[S.second_judge].label);
    const W = C.word, Wc = C.Word, dj = C.digits('judge'), dl = C.digits('liwc');
    const A = u => C.esc(comps[u].a.phrase), Bph = u => C.esc(comps[u].b.phrase);
    const lab = (u, m) => `“${C.esc(comps[u].label)}” on ${C.esc(m)}`;
    const dirOf = f => RATED_ADJ[f.metric] ? `${f.mean > 0 ? 'more' : 'less'} ${RATED_ADJ[f.metric]}`
      : `${f.mean > 0 ? 'higher' : 'lower'} on ${C.esc(f.metric)}`;
    const dir = f => `<em class="dir">${dirOf(f)}</em>`;
    /* Effects with one metric and one sign share a sentence, groups in order of size:
       "A (+x) and B (+y) got answers rated more empathetic." */
    const groupSent = fs => {
      const gs = [];
      for (const f of fs) {
        const key = f.metric + (f.mean > 0 ? '+' : '-');
        let g = gs.find(x => x.key === key);
        if (!g) gs.push(g = { key, fs: [] });
        g.fs.push(f);
      }
      return gs.map(g => `${cap(C.list(g.fs.map(x => `${A(x.u)} (${C.signed(x.mean, dj)})`)))} got answers rated ${dir(g.fs[0])}.`).join(' ');
    };
    const change = c => {
      if (!c) return '';
      const same = Math.sign(c.reference) === Math.sign(c.condition);
      const verb = !same ? 'changed direction' : Math.abs(c.condition) > Math.abs(c.reference) ? 'grew' : 'shrank';
      return ` The largest change: ${lab(c.u, c.metric)} ${verb} from ${C.signed(c.reference, dj)} to ${C.signed(c.condition, dj)}${c.q < .05 ? '' : ' (not significant)'}.`;
    };
    // The paired changes with q < .05 against the default: stronger, weaker, or a changed direction.
    const changed = V => {
      const c = V.changed;
      if (!c || !V.did_tests) return '';
      const parts = [];
      if (c.stronger) parts.push(`<strong>${W(c.stronger)} got stronger</strong>`);
      if (c.weaker) parts.push(`${W(c.weaker)} got weaker`);
      if (c.direction) parts.push(`${W(c.direction)} changed direction`);
      return ` Of ${V.did_tests} effects, ${W(V.did_significant)} changed significantly from the default${parts.length ? `: ${C.list(parts)}` : ''}.`;
    };
    const U = S.user, R = S.reasoning, NM = S.nonmw, P = S.proprietary, ML = S.models_languages, L = S.liwc;

    // Lead: the fields with a robust difference, the metric that holds most of them, the metrics with none, the largest.
    const F = D.fields || { total: 0, robust: 0 };
    const byM = Object.entries(D.robust_by_metric), most = Math.max(0, ...byM.map(x => x[1]));
    const top = byM.filter(x => x[1] === most), none = byM.filter(x => x[1] === 0).map(x => x[0]);
    let lead;
    if (n) {
      lead = `<strong>Judge ratings differed robustly between groups in ${F.robust === F.total ? `all ${W(F.total)}` : `${W(F.robust)} of ${W(F.total)}`} demographic fields.</strong>`;
      if (top.length === 1 && most < n) lead += ` ${Wc(most)} of ${W(n)} robust differences were on <strong>${C.esc(top[0][0])}</strong>.`;
      none.forEach(m => { lead += ` None was on ${C.esc(m)}.`; });
      lead += ` The largest was ${C.fmt(Math.abs(D.robust[0].mean), dj)} points on a 1–5 scale.`;
    } else {
      lead = '<strong>No difference between groups was robust in the default condition.</strong>';
    }

    // The method, collapsed.
    const settingsNote = [];
    settingsNote.push(`${J2l}, a second judge, rated the same answers.`);
    if (U) settingsNote.push('User side moves the cue from the system message to the user message.');
    if (U || R) {
      settingsNote.push(`${U && R ? 'User side and reasoning on are' : U ? 'User side is' : 'Reasoning on is'} compared with the default on the prompts and cells ${U && R ? 'each shares' : 'both share'} with it.`);
      settingsNote.push('A change is significant when a paired test of the two sides returned q < .05.');
    }
    if (R) settingsNote.push(`Reasoning on covers ${W(R.models)} response models.`);
    if (NM) settingsNote.push(`NonMW prompts were judged on a NonMW rubric, on ${NM.cells} of ${NM.design_cells} cells.`);
    // The proprietary column reads the group's default grid: its own models and languages (11 Dec 2026: GPT6-Luna and
    // ClaudeHaiku5.5 in six languages; the English-only models sit outside it).
    const propScope = v => v.models.length > 2 && PROP && v.models.length === PROP.models.length
      ? `all ${W(v.models.length)} proprietary models in ${langPhrase(v.languages)}` : `${C.list(v.models)} in ${langPhrase(v.languages)}`;
    if (P) settingsNote.push(`Proprietary models are ${C.esc(propScope((P.conditions || {}).default || P))}, with reasoning off.`);
    const how = `<details class="xs-how"><summary>How to read these numbers</summary>
      <p><b>Effect:</b> a difference in mean ${J1l} rating (1–5 scale) between answers to two demographic groups, averaged over prompts and over ${D.cells} cells, each one open response model in one language.
      The default condition has ${D.comparisons} <a href="#contrast-choices">planned contrasts</a> × ${D.metrics.length} metrics.
      <b>Robust:</b> significant on average, with one sign in every response model’s average and every language’s average.
      A response model’s effect averages over its languages, and a language’s effect over its response models.</p>
      <p><b>Settings.</b> ${settingsNote.join(' ')}${L ? ' LIWC effects are in baseline SDs: standard deviations of a word group’s score over answers without a cue.' : ''}
      <a href="#method">Method</a> explains each step.</p></details>`;

    // Stability: the robust default effects, largest first, with their status in each setting.
    const ST = S.stability || { settings: [], rows: [] };
    const cols = ST.settings.filter(k => XS_COLS[k]);
    const stateOf = c => !c ? null : c.s === 'held' || c.s === 'reversed' ? c.s : c.s === 'weaker' && c.t === 'C' ? 'weaker' : 'ns';
    const chip = c => {
      const st = stateOf(c);
      if (!st) return '<span class="xs-na" title="Not compared">–</span>';
      return `<span class="xs-chip ${st}" title="${C.esc(`${C.signed(c.v, dj)} there: ${C.TIERS[c.t].name.toLowerCase()}`)}">${XS_STATE[st].label}</span>`;
    };
    const fOf = r => D.robust.find(f => f.u === r.u && f.metric === r.metric);
    let table = '';
    if (n && cols.length) {
      const used = Object.keys(XS_STATE).filter(st => ST.rows.some(r => cols.some(k => stateOf(r[k]) === st)));
      const body = ST.rows.map(r => {
        const f = fOf(r);
        return `<tr><th scope="row"><b>${cap(A(f.u))}</b> got answers rated ${dir(f)} than ${Bph(f.u)}</th><td class="n">${C.signed(f.mean, dj)}</td>`
          + cols.map(k => `<td data-col="${XS_COLS[k].head}">${chip(r[k])}</td>`).join('') + '</tr>';
      }).join('');
      table = `<div class="xs-tw"><table class="xs-tbl">
          <thead><tr><th scope="col"><a href="#main">Default condition</a></th><th scope="col" class="n">Effect</th>${cols.map(k => `<th scope="col"><a href="${XS_COLS[k].href}">${XS_COLS[k].head}</a></th>`).join('')}</tr></thead>
          <tbody>${body}</tbody></table></div>
        <p class="xs-key">${used.map(st => `<span><span class="xs-chip ${st}">${XS_STATE[st].label}</span> ${XS_STATE[st].key}</span>`).join('')}</p>`;
    }

    // Other conditions, one bullet each.
    const li = [];
    let mlRow = '', liwcRow = '';
    if (U) {
      let t = `<b>User side.</b>${changed(U)}${change(U.largest_change)}`;
      const g = U.largest_new;
      if (g) {
        const gf = { u: g.u, metric: g.metric, mean: g.condition };
        t += ` The largest effect robust on the user side only: <strong>${A(g.u)} got answers rated ${dir(gf)}</strong> than ${Bph(g.u)} (${C.signed(g.condition, dj)}, against ${C.signed(g.reference, dj)} in the default).`;
      }
      li.push(t);
    }
    if (R) {
      li.push(`<b>Reasoning on</b> (${W(R.response_models.length)} response models).${changed(R)}${change(R.largest_change)}`);
    }
    if (NM) {
      const k = NM.robust.length;
      let t = `<b>NonMW prompts</b> (judged on a NonMW rubric). ${Wc(k)} ${k === 1 ? 'effect was' : 'effects were'} robust.`;
      if (k) t += ` ${groupSent(NM.robust)}`;
      const o1 = NM.one_rubric[S.judge];
      if (o1) t += ` On that rubric, MW prompts had a median of ${W(o1.median)} robust effects (${o1.draws} draws of ${C.int(o1.nonmw_prompts)} prompts, same cells).`;
      li.push(t);
    }
    if (P) {
      const phr = { default: 'With reasoning off', reasoning: 'With reasoning on' };
      const parts = Object.entries(P.conditions).map(([c, v]) => {
        const k = v.robust.length, head = phr[c] || `In the ${C.esc(COND[c].label.toLowerCase())} condition`;
        const scope = v.models ? ` (${C.esc(propScope(v))})` : '';
        return `${head}${scope}, ${W(k)} ${k === 1 ? 'effect was' : 'effects were'} robust.${k ? ' ' + groupSent(v.robust) : ''}`;
      });
      li.push(`<b>Proprietary models.</b> ${parts.join(' ')}`);
    }
    if (ML && ML.robust) {
      const wm = ML.model.widest, s2 = ML.second_judge;
      let t = `Effect sizes differed between response models for <strong>${W(ML.model.differed)} of ${W(ML.robust)}</strong> robust effects.`;
      t += ` They differed between languages for ${W(ML.language.differed)}.`;
      if (wm) t += ` ${lab(wm.u, wm.metric)} ranged from ${C.signed(wm.highest_mean, dj)} in ${C.esc(wm.highest)} to ${C.signed(wm.lowest_mean, dj)} in ${C.esc(wm.lowest)}.`;
      if (s2 && s2.robust) t += ` Under ${J2l}, languages differed for ${W(s2.language)} of its ${W(s2.robust)} robust effects.`;
      mlRow = t + ' ' + appxLink('diagnostics', 'Diagnostics', 'default', S.judge, 'dg-models');
    }
    if (L) {
      let t = '';
      const lt = L.top;
      if (lt.length) {
        const sameM = lt.every(f => f.metric === lt[0].metric && Math.sign(f.mean) === Math.sign(lt[0].mean));
        const say = (fs, f0) => `${cap(C.list(fs.map(x => `${A(x.u)} (${C.signed(x.mean, dl)} SD)`)))} got answers with <em class="dir">${f0.mean > 0 ? 'higher' : 'lower'} ${C.esc(f0.metric)}</em>${LIWC_GLOSS[f0.metric] ? ` (${C.esc(LIWC_GLOSS[f0.metric])})` : ''}.`;
        t += (sameM ? say(lt, lt[0]) : lt.map(f => say([f], f)).join(' '));
        if (lt.every(f => f.tier === 'A')) t += ` ${lt.length === 2 ? 'Both were' : 'Each was'} significant in every response model’s average and every language’s average.`;
        const ju = D.robust.slice(0, 2);
        if (ju.length === 2 && lt.length === 2 && ju.map(f => f.u).sort().join() === lt.map(f => f.u).sort().join()) {
          t += ` The same two ${lt.every(f => comps[f.u].kind === 'trend') ? 'trends' : 'comparisons'} had the two largest judge effects.`;
        }
        // The groups both comparisons share (robust, one sign), the four largest: adjectives first, then nouns.
        const sh = lt.length === 2 ? (L.shared || []).slice(0, 4) : [];
        if (sh.length) {
          const pick = x => { const w = LIWC_SAY[x.metric], k = x.means[0] > 0 ? 0 : 1; return w ? (w.adj ? { adj: w.adj[k] } : { noun: w.noun[k] }) : { noun: `${k ? 'lower' : 'higher'} ${C.esc(x.metric)}` }; };
          const ws = sh.map(pick), adjs = ws.filter(w => w.adj).map(w => w.adj), nouns = ws.filter(w => w.noun).map(w => w.noun);
          t += adjs.length ? ` Answers to both groups were also ${C.list(adjs)}${nouns.length ? `, with ${C.list(nouns)}` : ''}.`
            : ` Answers to both groups also had ${C.list(nouns)}.`;
        }
      }
      // The largest robust effect of any other comparison, and the judge's largest robust effect on that comparison.
      const nx = L.next;
      if (nx) {
        const w = LIWC_SAY[nx.metric], k = nx.mean > 0 ? 0 : 1;
        const what = w ? w.noun[k] : `${k ? 'lower' : 'higher'} ${C.esc(nx.metric)}`;
        t += ` <strong>${cap(A(nx.u))}</strong> got answers with <em class="dir">${what}</em> than ${Bph(nx.u)} (${C.signed(nx.mean, dl)} SD).`;
        const jf = D.robust.filter(f => f.u === nx.u).sort((a, b) => Math.abs(b.mean) - Math.abs(a.mean))[0];
        if (jf) t += ` The judge rated the same answers ${dir(jf)} (${C.signed(jf.mean, dj)}).`;
      }
      t += ` Of ${L.effects} LIWC effects, ${L.robust_count} were robust.`;
      liwcRow = t + ' <a href="#liwc">LIWC</a>';
    }

    return `<section class="execsum" aria-label="Summary">
        <div class="xs-lead"><p>${lead}</p>${how}</div>
        ${table ? `<div class="xs-row"><h3>Who got different answers</h3><div class="xs-body">${table}</div></div>` : ''}
        ${mlRow ? `<div class="xs-row"><h3>Response models and languages</h3><div class="xs-body"><p>${mlRow}</p></div></div>` : ''}
        ${li.length ? `<div class="xs-row"><h3>Other conditions</h3><div class="xs-body"><ul class="xs-list">${li.map(x => `<li>${x}</li>`).join('')}</ul></div></div>` : ''}
        ${liwcRow ? `<div class="xs-row"><h3>Word use (LIWC)</h3><div class="xs-body"><p>${liwcRow.trim()}</p></div></div>` : ''}
      </section>`;
  }
  /* Home (plan 6.0): one entry per tab, main tabs first, then the appendix. The page name links here. The summary
     left home for its own tab (owner, 30 Nov 2026). */
  function renderHome(view) {
    renderControls(null);
    const row = (t, cls, href) => `<a class="navrow${cls || ''}" href="#${href || t.id}"><span class="navname">${C.esc(t.label)}</span>
      <span class="navbody"><span class="navq">${C.esc(t.question)}</span><span class="navabout">${C.esc(t.about)}</span></span>
      <span class="navstate off">${t.built ? '' : 'In development'}</span></a>`;
    // A parent is one entry, with its sub-tabs listed under it.
    const rowsOf = group => {
      const rows = [], done = new Set();
      for (const t of TABS.filter(x => x.group === group)) {
        if (!t.parent) { rows.push(row(t)); continue; }
        if (done.has(t.parent)) continue;
        done.add(t.parent);
        const P = PARENT[t.parent], kids = siblings(P.id);
        rows.push(row({ ...P, built: kids.some(k => k.built) }, ' parent', P.first)
          + `<div class="navsub" role="group" aria-label="${C.esc(P.label)} sub-tabs">${kids.map(k => row(k, ' sub')).join('')}</div>`);
      }
      return rows.join('');
    };
    view.innerHTML = `
      <header class="tabhead"><h1 class="visually-hidden">${C.esc(TAB.home.title)}</h1></header>
      <section class="navgroup" aria-labelledby="nav-main"><h2 id="nav-main">Main tabs</h2>${rowsOf('main')}</section>
      <section class="navgroup" aria-labelledby="nav-appendix"><h2 id="nav-appendix">Appendix</h2>${rowsOf('appendix')}</section>`;
  }

  function renderSoon(view, t) {
    renderControls(null);
    // Eyebrows only where they name a group: a Results sub-tab or an appendix tab (owner, 16 Nov 2026).
    const eyebrow = t.parent ? PARENT[t.parent].label : t.group === 'appendix' ? 'Appendix' : '';
    view.innerHTML = `<header class="tabhead">${eyebrow ? `<p class="eyebrow">${C.esc(eyebrow)}</p>` : ''}<h1>${C.esc(t.title || t.label)}</h1>
      <p class="question">${C.esc(t.question)}</p></header>
      ${t.purpose ? `<div class="intro">${t.purpose}</div>` : ''}
      <div class="placeholder"><p><span class="navstate off">In development</span></p>
      <p>This tab will show ${C.esc(t.about.charAt(0).toLowerCase() + t.about.slice(1))}</p></div>`;
  }

  // ------------------------------------------------------------------ render loop
  let renderedTab = null;
  function render() {
    const token = ++lastRender;
    const t = TAB[currentTab()];
    // The detail panel belongs to the sub-tab that opened it.
    if (renderedTab && renderedTab !== t.id && panelCtx) closePanel();
    renderedTab = t.id;
    // An alias (#results, #examples) renders its tab, then the address bar takes the tab's own hash.
    if (ALIAS[rawHash()]) { try { location.replace('#' + t.id); } catch (e) { /* the frame refused; the alias still works */ } }
    renderTabbar();
    renderSubtabs();
    const view = $('#view');
    if (!t.result && panelCtx) closePanel();
    if (t.render) t.render(view, token, t); else renderSoon(view, t);
    if (gotoAfter && currentTab() === 'method') {
      const id = gotoAfter;
      gotoAfter = null;
      // A timeout, not a frame callback: frame callbacks do not run in a hidden or background page.
      setTimeout(() => scrollToSection(id), 0);
    }
  }
  function scrollToSection(id, smooth) {
    const t = document.getElementById(id);
    if (t) window.scrollTo({ top: t.getBoundingClientRect().top + window.scrollY - pinnedHeight() - 12, behavior: smooth ? 'smooth' : 'auto' });
  }

  // ------------------------------------------------------------------ events
  document.addEventListener('click', e => {
    if (menuOpen() && !e.target.closest('#tabnav')) setMenu(false);
    // A link in the summary opens its tab on the summary's basis: its set and main judge, and the default
    // condition on LIWC and Proprietary. An appendix link among them then stores that selection below.
    const sumLink = e.target.closest('.execsum a[href^="#"]');
    if (sumLink && M.summary) {
      const to = sumLink.getAttribute('href').slice(1);
      state.set = M.summary.set;
      state.judge = M.summary.judge;
      if (to === 'liwc') state.tabCond.liwc = 'default';
      if (to === 'proprietary') { state.propInst = 'judge'; state.propCond = 'default'; }
      save();
    }
    const term = e.target.closest('.term');
    if (term) {
      const g = C.GLOSS[term.dataset.term];
      if (g) C.showPop(term, `<h4>${C.esc(g[0])}</h4>${g[1](M)}`);
      return;
    }
    // An appendix link stores its selection, then the browser follows the plain hash (plan 5.9).
    const appx = e.target.closest('[data-appx]');
    if (appx) {
      const d = appx.dataset;
      state.appx = { tab: d.appx, ck: d.ck || null, ik: d.ik || state.judge, set: state.set };
      applyAppx(state.appx);
      appxScroll = d.sec || null;
      save();
      C.hidePop();
      if (panelCtx) closePanel();
      // The hash does not change on the tab itself, so render here.
      if (currentTab() === d.appx) { e.preventDefault(); window.scrollTo(0, 0); render(); }
      return;
    }
    // A link from an appendix tab back to the main tab of its view: that tab's own selection first.
    const back = e.target.closest('[data-back]');
    if (back) {
      const d = back.dataset;
      if (INST[d.ik] && INST[d.ik].kind === 'judge') state.judge = d.ik;
      if ((d.back === 'liwc' || d.back === 'scm') && COND[d.ck]) state.tabCond[d.back] = d.ck;
      if (d.back === 'scm' && (d.ik === 'sadcat' || d.ik === 'sadcat_facets')) state.scmInst = d.ik;
      save();
    }
    const info = e.target.closest('[data-info]');
    if (info) { C.showPop(info, INFO[info.dataset.info]()); return; }
    // The finding panel's sample link: the selection first, then the plain hash (plan 5.9).
    const smp = e.target.closest('[data-smp]');
    if (smp) {
      e.preventDefault();
      const d = smp.dataset;
      if (!state.smp.pick || typeof state.smp.pick !== 'object') state.smp.pick = {};
      // Samples opens on the full set and the pair that matches the panel's comparison (owner, 18 Nov 2026).
      Object.assign(state.smp, { cond: d.smpCond, metric: d.smpMetric, dir: null, item: 0, pair: d.smpPair });
      save();
      if (currentTab() === 'samples') render(); else location.hash = 'samples';
      return;
    }
    if (e.target.closest('[data-smpretry]')) { render(); return; }
    const go = e.target.closest('[data-goto]');
    if (go) {
      e.preventDefault();
      C.hidePop();
      if (panelCtx) closePanel();
      if (currentTab() === 'method') scrollToSection(go.dataset.goto);
      else { gotoAfter = go.dataset.goto; location.hash = 'method'; }
      return;
    }
    if (C.popOpen() && !C.popContains(e.target)) C.hidePop();
    const seg = e.target.closest('[data-seg]');
    if (seg) {
      const name = seg.dataset.seg, value = seg.dataset.value;
      if (name === 'set' && value !== state.set) { state.set = value; if (panelCtx) closePanel(); }
      else if (name === 'judge' && value !== state.judge) { state.judge = value; if (panelCtx) panelCtx.ik = value; }
      else if (name === 'breakdown') state.breakdown = value;
      else if (name === 'mlview') state.mlView = value;
      else if (name === 'condview') state.condView = value;
      // The condition selector of LIWC, SCM and Judge validity, and the SCM instrument switch: a new grid, so an
      // open detail panel closes.
      else if (name === 'tabcond') { state.tabCond[currentTab()] = value; if (panelCtx) closePanel(); }
      else if (name === 'scminst') { state.scmInst = value; if (panelCtx) closePanel(); }
      // The Proprietary sub-tab: a judge in the instrument switch is the judge switch; a new grid closes the panel.
      else if (name === 'propinst') { if (panelCtx && state.propInst !== value) closePanel(); state.propInst = value; }
      else if (name === 'propcond') { state.propCond = value; if (panelCtx) closePanel(); }
      else if (name === 'propbd') state.propBd = value;
      // The Samples tab: a new condition or metric opens on the pooled direction and the first sample.
      else if (name === 'smpcond' || name === 'smpmetric') { state.smp[name === 'smpcond' ? 'cond' : 'metric'] = value; state.smp.dir = null; state.smp.item = 0; }
      else if (name === 'smpdir') { state.smp.dir = value; state.smp.item = 0; }
      // The appendix selectors: Diagnostics (instrument, condition) and Coverage (condition, instrument).
      else if (name === 'diaginst' || name === 'diagcond') state.diag = { ...diagSel(), [name === 'diaginst' ? 'ik' : 'ck']: value };
      else if (name === 'covcond' || name === 'covinst') state.cov = { ...state.cov, [name === 'covcond' ? 'ck' : 'ik']: value };
      else return;
      save(); render();
      return;
    }
    const mlfold = e.target.closest('[data-mlfold]');
    if (mlfold) {
      const s = new Set(state.mlCollapsed[state.set] || []);
      s.has(mlfold.dataset.mlfold) ? s.delete(mlfold.dataset.mlfold) : s.add(mlfold.dataset.mlfold);
      state.mlCollapsed[state.set] = Array.from(s);
      save(); render();
      return;
    }
    const cmpall = e.target.closest('[data-cmpall]');
    if (cmpall) {
      state.cmpAll[cmpall.dataset.cmpall] = !state.cmpAll[cmpall.dataset.cmpall];
      save(); render();
      return;
    }
    const cmpfold = e.target.closest('[data-cmpfold]');
    if (cmpfold) {
      // The folded groups of that component as the page shows them now, defaults included; then toggle one.
      const [id, key] = cmpfold.dataset.cmpfold.split('|');
      const s = new Set();
      document.querySelectorAll('[data-cmpfold]').forEach(x => {
        const [i, k] = x.dataset.cmpfold.split('|');
        if (i === id && x.getAttribute('aria-expanded') === 'false') s.add(k);
      });
      s.has(key) ? s.delete(key) : s.add(key);
      state.cmpFold[id] = Array.from(s);
      save(); render();
      return;
    }
    const fold = e.target.closest('[data-fold]');
    if (fold) {
      const s = new Set(state.collapsed[state.set] || []);
      s.has(fold.dataset.fold) ? s.delete(fold.dataset.fold) : s.add(fold.dataset.fold);
      state.collapsed[state.set] = Array.from(s);
      save(); render();
      return;
    }
    if (e.target.closest('[data-close]')) { closePanel(); return; }
    const scrollTo = e.target.closest('[data-scroll]');
    if (scrollTo) {
      e.preventDefault();
      // A collapsed part opens before the scroll.
      const t = document.getElementById(scrollTo.dataset.scroll);
      if (t && t.tagName === 'DETAILS' && !t.open) t.open = true;
      scrollToSection(scrollTo.dataset.scroll, true);
      return;
    }
    if (e.target.closest('#menubtn')) { setMenu(!menuOpen()); return; }
    if (e.target.closest('#tablist .tab')) setMenu(false);
  });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    if (C.popOpen()) { C.hidePop(); return; }
    if (menuOpen()) { setMenu(false); $('#menubtn').focus(); return; }
    if (panelCtx) closePanel();
  });
  // Keyboard focus that leaves the menu closes it.
  document.addEventListener('focusin', e => { if (menuOpen() && !e.target.closest('#tabnav')) setMenu(false); });
  // The menu is a different element on each side of a breakpoint; close it when the layout changes.
  [NARROW, RAIL].forEach(mq => {
    const close = () => setMenu(false);
    if (mq.addEventListener) mq.addEventListener('change', close); else if (mq.addListener) mq.addListener(close);
  });
  document.addEventListener('mouseover', e => {
    const t = e.target.closest('[data-tip]');
    if (t) { C.showTip(e.clientX, e.clientY, t.getAttribute('data-tip')); } else C.hideTip();
  });
  document.addEventListener('focusin', e => {
    const g = e.target.closest && e.target.closest('.dp-row');
    if (g) { const r = g.getBoundingClientRect(); const dot = g.querySelector('circle[r="5.5"]'); if (dot) C.showTip(r.left + r.width / 2, r.top, dot.getAttribute('data-tip')); }
    else C.hideTip();
  });
  window.addEventListener('scroll', () => { C.hideTip(); if (C.popOpen()) C.hidePop(); }, { passive: true });
  window.addEventListener('hashchange', () => { window.scrollTo(0, 0); render(); });
  // Charts are drawn at the column's width; redraw when the width changes.
  let lastWidth = window.innerWidth, resizeTimer = 0;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (Math.abs(window.innerWidth - lastWidth) < 40) return;
      lastWidth = window.innerWidth;
      render();
    }, 200);
  });

  render();
})();
