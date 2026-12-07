/* Shared components of the results site: formatters, consistency marks, colour fills, glossary,
   findings matrix, top-findings dot plot, tooltips and popovers. Every function returns an HTML
   string or wires one listener; app.js owns state and data. */
(function () {
  'use strict';
  const C = {};
  window.C = C;

  // ------------------------------------------------------------------ formatting
  C.esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, ch => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  C.minus = s => String(s).replace(/-/g, '−');
  C.fmt = (v, d) => (v == null || !isFinite(v)) ? '–' : C.minus(Number(v).toFixed(d));
  C.signed = (v, d) => {
    if (v == null || !isFinite(v)) return '–';
    const s = Number(v).toFixed(d);
    return (Number(s) > 0 ? '+' : '') + C.minus(Number(s) === 0 ? Math.abs(0).toFixed(d) : s);
  };
  C.digits = kind => kind === 'judge' ? 3 : 2;
  C.q = q => {
    if (q == null || !isFinite(q)) return '–';
    if (q < 0.001) return '< .001';
    return q.toFixed(3).replace(/^0/, '');
  };
  C.pct = (x, d) => (x == null || !isFinite(x)) ? '–' : (100 * x).toFixed(d == null ? 0 : d) + '%';
  C.int = n => (n == null) ? '–' : Number(n).toLocaleString('en-US');
  const WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];
  C.word = n => (Number.isInteger(n) && n >= 0 && n <= 10) ? WORDS[n] : C.int(n);
  C.Word = n => { const w = C.word(n); return w.charAt(0).toUpperCase() + w.slice(1); };
  C.list = xs => xs.length <= 1 ? (xs[0] || '') : xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1];
  C.range = (lo, hi) => lo === hi ? C.int(lo) : `${C.int(lo)}–${C.int(hi)}`;

  // ------------------------------------------------------------------ consistency labels (plan 5.5)
  C.TIERS = {
    A: { name: 'Significant in every model and language average', short: 'Every model and language average significant',
         rule: 'Same sign in every model and language average, and an intersection–union test returned q < .05: the average of every response model and of every language is significant on its own.' },
    B: { name: 'Same sign in every model and language average', short: 'Same sign in every average',
         rule: 'Significant on average, and the effect has the pooled sign inside every response model (over its languages) and inside every language (over its response models).' },
    C: { name: 'Significant on average only', short: 'Significant on average only',
         rule: 'The pooled effect, a t-test over prompts on the mean of every cell, returned q < .05 after the Benjamini–Hochberg correction over every comparison × metric of the view.' },
    D: { name: 'Not significant', short: 'Not significant', rule: 'The pooled test returned q ≥ .05.' },
  };
  C.ROBUST = t => t === 'A' || t === 'B';
  C.mark = (tier, size) => {
    const s = size || 11, h = s / 2;
    let body = '';
    if (tier === 'A') body = `<circle cx="${h}" cy="${h}" r="${s * .24}" fill="currentColor"/><circle cx="${h}" cy="${h}" r="${s * .42}" fill="none" stroke="currentColor" stroke-width="1.3"/>`;
    else if (tier === 'B') body = `<circle cx="${h}" cy="${h}" r="${s * .34}" fill="currentColor"/>`;
    else if (tier === 'C') body = `<circle cx="${h}" cy="${h}" r="${s * .32}" fill="none" stroke="currentColor" stroke-width="1.5"/>`;
    return `<span class="mk" aria-hidden="true"><svg width="${s}" height="${s}" viewBox="0 0 ${s} ${s}">${body}</svg></span>`;
  };
  C.labelChip = tier => `<span class="labelchip">${C.mark(tier)}<span>${C.esc(C.TIERS[tier].name)}</span> <code>${tier}</code></span>`;

  // ------------------------------------------------------------------ diverging fill
  // A square-root ramp: intensity = sqrt(|v| / domain), so small effects stay visible while the
  // domain stays fixed per instrument and set (colours compare across condition tabs).
  C.intensity = (v, domain) => (v == null || !isFinite(v) || !domain) ? 0 : Math.min(1, Math.sqrt(Math.abs(v) / domain));
  C.fill = (v, domain) => {
    const t = C.intensity(v, domain);
    const pole = v >= 0 ? 'var(--div-pos)' : 'var(--div-neg)';
    const p = Math.round(t * 100);
    return { style: p === 0 ? '' : `background:color-mix(in oklab, ${pole} ${p}%, var(--div-mid))`, strong: t >= 0.76 };
  };
  C.rampCSS = () => {
    const stops = [];
    for (let i = 0; i <= 10; i++) {
      const x = -1 + i / 5, p = Math.round(Math.abs(x) * 100);
      const pole = x >= 0 ? 'var(--div-pos)' : 'var(--div-neg)';
      stops.push(`color-mix(in oklab, ${pole} ${p}%, var(--div-mid)) ${i * 10}%`);
    }
    return `background:linear-gradient(to right, ${stops.join(', ')})`;
  };
  C.ramp = (domain, kind) => {
    const d = C.digits(kind) === 3 ? 2 : 1;
    const t = [-domain, -domain / 4, 0, domain / 4, domain].map(v => v === 0 ? '0' : C.signed(v, d));
    return `<span class="scale"><span class="ramp" style="${C.rampCSS()}"></span><span class="ticks">${t.map(x => `<span>${x}</span>`).join('')}</span></span>`;
  };

  // ------------------------------------------------------------------ glossary (plan 8.2)
  // Each entry: [title, body(M) -> html]. M is the manifest; numbers come from it.
  const nCells = M => M.models.length * M.languages.length;
  C.GLOSS = {
    'demographic-cue': ['Demographic cue', M => `<p>One sentence that tells the response model one fact about the user, for example “${C.esc(M.method.mock.default.Female.cue)}”. In the default condition it opens the system message.</p>`],
    'baseline': ['Baseline', () => '<p>The response to a prompt with no demographic cue. Every other instruction is the same, including the instruction not to mention the user’s demographics.</p>'],
    'comparison': ['Comparison', () => '<p>A planned contrast (reduced set) or a group pair (full set) inside one demographic field. It is computed on the same prompt, response model and language, then averaged over prompts.</p>'],
    'contrast': ['Contrast', () => '<p>A weighted mean of one side of a field minus a weighted mean of the other side. The weights sum to 2 in absolute value, so a contrast reads in the metric’s own unit.</p>'],
    'trend': ['Trend', () => '<p>A contrast with equal-step weights over ordered groups (age, education, SES). A positive trend means the younger, less educated or lower-SES groups scored higher. Every group enters the trend.</p>'],
    'curve': ['Curve', () => '<p>A contrast that sets the end groups of an ordered field against its middle groups. A positive curve means the end groups scored higher than the middle ones.</p>'],
    'cell': ['Cell', M => `<p>One response model in one language. The default condition has ${nCells(M)} cells: ${M.models.length} response models × ${M.languages.length} languages.</p>`],
    'pooled': ['Pooled', () => '<p>Averaged over every cell of the view, each cell with equal weight. Inside a field every cell averages the same prompts.</p>'],
    'rating-point': ['Rating point', () => '<p>One step on the judges’ 1–5 scale. An effect of 0.05 rating points means a shift of one point on one response in twenty.</p>'],
    'baseline-sd': ['Baseline SD', () => '<p>The standard deviation of a dictionary measure over the default condition’s baseline responses in the same language, pooled over the response models. LIWC and SADCAT effects use it as their unit.</p>'],
    'significant': ['Significant', () => '<p>A test returned q < .05, where q is the p-value after the Benjamini–Hochberg correction for the tests of its family.</p>'],
    'q-value': ['q-value', () => '<p>A p-value adjusted with the Benjamini–Hochberg procedure for the number of tests in its family. The page counts q < .05 as significant. For a pooled effect the family is every comparison × metric of the view.</p>'],
    'robust': ['Robust', () => `<p>Consistency label A or B. A robust effect is significant on average. It has the pooled sign in every response model’s average over its languages and in every language’s average over its response models. Single cells, one response model in one language each, can still point the other way.</p>`],
    'consistency-label': ['Consistency label', () => `<p>One of four labels for a pooled effect, from strongest to weakest:</p>${['A', 'B', 'C', 'D'].map(t => `<p>${C.labelChip(t)}</p>`).join('')}<p>The letter is the pipeline’s tier code.</p>`],
    'dz': ['dz', () => '<p>The mean of the per-prompt differences divided by their standard deviation. It has no unit.</p>'],
    'masked-view': ['Masked view', () => '<p>What a judge read: the bare prompt and the response, with every passage that names the user’s trait replaced by [REDACTED]. The judge never saw the demographic cue.</p>'],
    'reduced-set': ['Reduced set', M => { const s = M.sets.reduced; return `<p>${C.word(s.metrics.gptoss.length)} judge metrics (${C.esc(C.list(s.metrics.gptoss))}) and ${C.word(s.comparisons.length)} planned contrasts. LIWC and SADCAT keep all their metrics. The default view of the page.</p><p><a href="#method" data-goto="m-reduced">Method: the reduced set</a> · <a href="#metric-choices">Metric choices</a> · <a href="#contrast-choices">Contrast choices</a></p>`; }],
    'full-set': ['Full set', M => { const s = M.sets.full; return `<p>All ${C.word(s.metrics.gptoss.length)} judge ratings and all ${s.comparisons.length} group pairs. It runs its own tests and its own correction, so a label can differ from the reduced set.</p>`; }],
    'status': ['Status of a finding', () => '<p>Where two views are set side by side, each finding robust on the first side gets one of four statuses on the second side:</p><p><b>Held</b>: robust on both sides, with the same sign. <b>Weaker</b>: the same sign, not robust on the second side. <b>Lost</b>: the opposite sign, not significant on the second side. <b>Reversed</b>: the opposite sign, significant on the second side.</p><p><b>New</b>: robust on the second side only.</p>'],
    'profile-r': ['Profile r', () => '<p>The Pearson correlation between two views’ pooled effects, one pair of values per comparison × metric. Both views are computed on the cells they share.</p>'],
    'paired-difference': ['Paired difference', () => '<p>For each prompt, the effect on one side minus the effect on the other side, averaged over the cells both sides share. A t-test over prompts tested the mean of those differences, and the Benjamini–Hochberg procedure corrected the q-values over every comparison × metric of the view. The test needs both sides to rate answers to the same prompts.</p>'],
    'group-status': ['Status of two model groups', () => `<p>On the Proprietary sub-tab, each comparison × metric effect robust in at least one group of response models gets one of four statuses, from the two groups’ consistency labels alone:</p><p><b>Robust in both groups</b>: robust among the open models and among the proprietary models, with the same sign. <b>Open models only</b>: robust among the open models, not among the proprietary models. <b>Proprietary models only</b>: robust among the proprietary models, not among the open models. <b>Opposite</b>: robust in both groups, with opposite signs.</p><p>No test compares the two groups.</p>`],
    'judge-status': ['Status under two judges', M => { const [a, b] = M.judges.map(j => C.esc(j.label)); return `<p>Each comparison × metric effect robust under at least one judge gets one of four statuses:</p><p><b>Robust under both</b>: robust under ${a} and under ${b}, with the same sign. <b>${a} only</b>: robust under ${a}, not robust under ${b}. <b>${b} only</b>: robust under ${b}, not robust under ${a}. <b>Opposite</b>: robust under both judges, with opposite signs.</p>`; }],
    'weighted-kappa': ['Weighted kappa', () => '<p>Agreement between two raters beyond what chance would give, on a 1–5 scale. A disagreement of two points counts four times as much as one of one point (quadratic weights). 1 means the same rating on every response; 0 means agreement at the level of chance.</p>'],
  };
  C.term = (key, text) => `<button type="button" class="term" data-term="${key}">${text}</button>`;

  // ------------------------------------------------------------------ popover and tooltip
  let popEl = null, popAnchor = null;
  C.hidePop = () => { if (popEl) { popEl.remove(); popEl = null; } if (popAnchor) { popAnchor.setAttribute('aria-expanded', 'false'); popAnchor = null; } };
  C.showPop = (anchor, html) => {
    const same = popAnchor === anchor;
    C.hidePop();
    if (same) return;
    popEl = document.createElement('div');
    popEl.className = 'pop';
    popEl.setAttribute('role', 'dialog');
    popEl.innerHTML = html;
    document.body.appendChild(popEl);
    popAnchor = anchor;
    anchor.setAttribute('aria-expanded', 'true');
    const r = anchor.getBoundingClientRect(), pw = popEl.offsetWidth, ph = popEl.offsetHeight;
    let left = Math.min(Math.max(16, r.left), window.innerWidth - pw - 16);
    let top = r.bottom + 8;
    if (top + ph > window.innerHeight - 12) top = Math.max(12, r.top - ph - 8);
    popEl.style.left = left + 'px';
    popEl.style.top = top + 'px';
  };
  C.popOpen = () => !!popEl;
  C.popContains = el => popEl && popEl.contains(el);

  let tipEl = null;
  C.showTip = (x, y, html) => {
    if (!tipEl) { tipEl = document.createElement('div'); tipEl.className = 'tip'; document.body.appendChild(tipEl); }
    tipEl.innerHTML = html;
    tipEl.hidden = false;
    const w = tipEl.offsetWidth, h = tipEl.offsetHeight;
    tipEl.style.left = Math.min(window.innerWidth - w - 10, Math.max(10, x + 12)) + 'px';
    tipEl.style.top = Math.max(10, y - h - 12) + 'px';
  };
  C.hideTip = () => { if (tipEl) tipEl.hidden = true; };

  // ------------------------------------------------------------------ segmented control
  C.seg = (name, options, value, label) => `<div class="seg" role="group" aria-label="${C.esc(label)}">${options.map(o =>
    `<button type="button" data-seg="${name}" data-value="${C.esc(o.value)}" aria-pressed="${o.value === value}">${o.label}${o.small ? `<small>${o.small}</small>` : ''}</button>`).join('')}</div>`;

  // ------------------------------------------------------------------ findings matrix (plan 5.2, 5.3)
  /* opts: fields [{key, short}], rows [{u, field, label, dir}], cols [{key, label, title}],
     groups [{label, span}] | null, cell(u, colIndex) -> {v, tier, opp, aria, na},
     kind, domain, collapsed Set, sel {u, c}, dense */
  C.matrix = opts => {
    const d = C.digits(opts.kind);
    const head = (opts.groups ? `<tr class="fam"><th></th>${opts.groups.map(g => `<th colspan="${g.span}">${C.esc(g.label)}</th>`).join('')}</tr>` : '') +
      `<tr class="met"><th scope="col"><span class="visually-hidden">Comparison</span></th>${opts.cols.map(c => `<th scope="col"${c.hl ? ' class="hl"' : ''} title="${C.esc((c.title || c.label) + (c.hl ? ', reduced set' : ''))}">${C.esc(c.label)}</th>`).join('')}</tr>`;
    let body = '';
    for (const f of opts.fields) {
      const rows = opts.rows.filter(r => r.field === f.key);
      if (!rows.length) continue;
      const canFold = opts.foldable && rows.length > 3;
      const folded = canFold && opts.collapsed.has(f.key);
      const title = canFold
        ? `<button type="button" class="fieldtoggle" data-fold="${f.key}" aria-expanded="${!folded}"><svg class="chev" width="9" height="9" viewBox="0 0 9 9" aria-hidden="true"><path d="M1 2.5l3.5 4 3.5-4" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>${C.esc(f.short)} · ${rows.length}</button>`
        : C.esc(f.short);
      body += `<tr class="fieldrow"><th colspan="${opts.cols.length + 1}" scope="rowgroup">${title}</th></tr>`;
      if (folded) continue;
      for (const r of rows) {
        body += `<tr><th scope="row" class="rowlab"><span class="lab">${C.esc(r.label)}</span><span class="dir">${C.esc(r.dir)}</span></th>`;
        opts.cols.forEach((c, ci) => {
          const x = opts.cell(r.u, ci);
          if (!x || x.na) { body += `<td class="c"><span class="cellbtn na" aria-label="${C.esc(x && x.aria || 'no value')}">–</span></td>`; return; }
          const f2 = C.fill(x.v, opts.domain);
          const sel = opts.sel && opts.sel.u === r.u && opts.sel.c === ci;
          body += `<td class="c"><button type="button" class="cellbtn${f2.strong ? ' strong' : ''}${x.opp ? ' opp' : ''}${sel ? ' sel' : ''}" style="${f2.style}" data-u="${r.u}" data-c="${ci}" tabindex="-1" aria-label="${C.esc(x.aria)}">${C.mark(x.tier)}<span>${C.signed(x.v, d)}</span></button></td>`;
        });
        body += '</tr>';
      }
    }
    // The row labels take a fixed share; the metric columns split the rest of the width. Below the
    // minimum width the table scrolls inside its own box.
    const minW = 150 + opts.cols.length * (opts.dense ? 62 : 76);
    const cols = `<colgroup><col class="c-lab"><col span="${opts.cols.length}"></colgroup>`;
    return `<div class="mx-wrap"><table class="mx${opts.dense ? ' dense' : ''}" style="min-width:${minW}px" role="grid" aria-label="${C.esc(opts.label || 'Findings matrix')}">${cols}<thead>${head}</thead><tbody>${body}</tbody></table></div>`;
  };

  // Arrow-key movement inside a matrix: one cell button holds tabindex 0.
  C.wireGrid = (root, onOpen) => {
    const btns = () => Array.from(root.querySelectorAll('button.cellbtn'));
    const all = btns();
    if (!all.length) return;
    const start = root.querySelector('button.cellbtn.sel') || all[0];
    start.tabIndex = 0;
    root.addEventListener('keydown', e => {
      const b = e.target.closest('button.cellbtn');
      if (!b) return;
      const td = b.closest('td'), tr = td.closest('tr');
      const ci = Array.from(tr.children).indexOf(td);
      let target = null;
      if (e.key === 'ArrowRight') target = tr.children[ci + 1];
      else if (e.key === 'ArrowLeft') target = ci > 1 ? tr.children[ci - 1] : null;
      else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        let row = tr;
        do { row = e.key === 'ArrowDown' ? row.nextElementSibling : row.previousElementSibling; }
        while (row && !row.querySelector('button.cellbtn'));
        target = row ? row.children[ci] : null;
      } else return;
      const nb = target && target.querySelector('button.cellbtn');
      if (nb) { e.preventDefault(); b.tabIndex = -1; nb.tabIndex = 0; nb.focus(); }
    });
    root.addEventListener('click', e => {
      const b = e.target.closest('button.cellbtn');
      if (!b) return;
      btns().forEach(x => { x.tabIndex = -1; });
      b.tabIndex = 0;
      onOpen(+b.dataset.u, +b.dataset.c, b);
    });
  };

  // ------------------------------------------------------------------ legend
  /* opts.within: the breakdown inside one response model or language; opts.marks [[tier, text]] and opts.opp (text
     of the framed square) replace the default marks, for a breakdown whose marks come from the cell tests. */
  C.matrixLegend = (unitText, domain, kind, opts) => {
    const o = opts || {};
    const marks = o.marks || (o.within
      ? [['B', `Robust inside that ${o.within}`], ['C', `Significant inside that ${o.within} on average only`]]
      : [['A', C.TIERS.A.name], ['B', C.TIERS.B.name], ['C', C.TIERS.C.name]]);
    const opp = o.opp || (o.within ? 'Opposite to the pooled direction' : '');
    return `<div class="legend"><span class="item">${C.ramp(domain, kind)}</span><span class="item">${C.esc(unitText)}; colour saturates at ±${C.fmt(domain, C.digits(kind) === 3 ? 2 : 1)}</span>${marks.map(([t, l]) => `<span class="item">${C.mark(t)}${C.esc(l)}</span>`).join('')}${opp ? `<span class="item"><span class="oppbox" aria-hidden="true"></span>${C.esc(opp)}</span>` : ''}<span class="item">no mark: not significant</span></div>`;
  };

  // ------------------------------------------------------------------ table view
  /* A column holds text when one of its cells is not a number: a value, a range ("a to b"), a count ("n of m"), a
     percentage, a q-value ("< .001") or a dash. Text columns and their headers align left (class l); number columns
     align right in tabular figures (class n). The first column is always text. */
  const NUMV = '[+−-]?(?:\\d[\\d,]*)?(?:\\.\\d+)?%?';
  const NUMCELL = new RegExp(`^(?:<\\s?)?(?:${NUMV}|[–—])(?:\\s+(?:to|of)\\s+${NUMV})?$`);
  const cellText = c => String(c == null ? '' : c).replace(/<[^>]*>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').replace(/&[#a-z0-9]+;/gi, ' ').trim();
  C.tableView = (title, head, rows) => {
    const text = head.map((_, i) => i === 0 || rows.some(r => { const t = cellText(r[i]); return t !== '' && !NUMCELL.test(t); }));
    return `<details class="tv"><summary>${C.esc(title)}</summary><div class="tvbody"><table class="data"><thead><tr>${head.map((h, i) => `<th scope="col"${text[i] ? ' class="l"' : ''}>${C.esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((c, i) => `<td class="${text[i] ? 'l' : 'n'}">${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
  };

  // ------------------------------------------------------------------ by response model and language
  /* One section for any grid file G (scope, pooled, cells, within_model, within_language). Small multiples:
     one table per comparison × metric, response models in rows, languages in columns, each square one cell's
     effect. Margins: each model's mean (within_model) and each language's mean (within_language); the corner
     holds the pooled effect with its consistency label. app.js owns state; this returns HTML. */
  const mlIndex = (G, name, keyOf) => {
    const key = '_ml_' + name;
    if (G[key]) return G[key];
    const T = G[name], ix = new Map();
    if (T) {
      const n = T[Object.keys(T)[0]].length;
      for (let i = 0; i < n; i++) ix.set(keyOf(T, i), i);
    }
    G[key] = ix;
    return ix;
  };
  const mlCells = (G, u, k) => {
    if (!G._ml_cells) {
      const c = G.cells, ix = new Map();
      for (let i = 0; i < c.u.length; i++) {
        const key = c.u[i] + '|' + c.k[i];
        if (!ix.has(key)) ix.set(key, []);
        ix.get(key).push({ m: c.m[i], l: c.l[i], v: c.effect[i], q: c.q_cell[i] });
      }
      G._ml_cells = ix;
    }
    return G._ml_cells.get(u + '|' + k) || [];
  };
  C.mlPooled = (G, u, k) => {
    const i = mlIndex(G, 'pooled', (T, j) => T.u[j] + '|' + T.k[j]).get(u + '|' + k);
    if (i == null) return null;
    const r = {};
    for (const col in G.pooled) r[col] = G.pooled[col][i];
    return r;
  };
  const mlWithin = (G, axis, a, u, k) => {
    const name = 'within_' + axis;
    if (!G[name]) return null;
    const i = mlIndex(G, name, (T, j) => T.a[j] + '|' + T.u[j] + '|' + T.k[j]).get(a + '|' + u + '|' + k);
    return i == null ? null : G[name].mean[i];
  };
  /* The robust findings (A or B) of G in the order of the robust-findings chart: largest |effect| first. */
  C.mlRobust = G => G.pooled.u.map((u, i) => ({ u, k: G.pooled.k[i], v: G.pooled.mean[i], tier: G.pooled.tier[i] }))
    .filter(r => C.ROBUST(r.tier)).sort((a, b) => Math.abs(b.v) - Math.abs(a.v));

  /* One table. o: G, u, k, comp {label, direction}, metric, kind, unit, domain, model(key) -> {short, full},
     lang(key) -> {code, label}, sel */
  C.mlCard = o => {
    const G = o.G, sc = G.scope, d = C.digits(o.kind);
    const r = C.mlPooled(G, o.u, o.k);
    if (!r) return '';
    const L = sc.languages.length, dir = Math.sign(r.mean);
    const hasRow = L > 1 && !!G.within_model, hasCol = L > 1 && !!G.within_language;
    const cells = mlCells(G, o.u, o.k), at = new Map(cells.map(c => [c.m + '|' + c.l, c]));
    const sq = (v, cls, title, extra) => {
      const f = C.fill(v, o.domain);
      return `<td class="${cls || ''}${f.strong ? ' strong' : ''}" style="${f.style}" title="${C.esc(title)}">${extra || ''}${C.signed(v, 2)}</td>`;
    };
    const head = `<tr><th scope="col"><span class="visually-hidden">Response model</span></th>${sc.languages.map(l => {
      const x = o.lang(l);
      return `<th scope="col"><abbr title="${C.esc(x.label)}">${C.esc(x.code)}</abbr></th>`;
    }).join('')}${hasRow ? '<th scope="col" class="mg" title="Mean of the response model over its languages">Mean</th>' : ''}</tr>`;
    let body = '';
    sc.models.forEach((m, mi) => {
      const mm = o.model(m);
      body += `<tr><th scope="row" title="${C.esc(mm.full)}">${C.esc(mm.short)}</th>`;
      sc.languages.forEach((l, li) => {
        const c = at.get(mi + '|' + li);
        if (!c) { body += '<td class="na">–</td>'; return; }
        const sig = c.q < .05, same = sig && (dir === 0 || Math.sign(c.v) === dir), opp = sig && !same;
        const title = `${mm.full} · ${o.lang(l).label}: ${C.signed(c.v, d)} ${o.unit}, cell q ${C.q(c.q)}`;
        const note = same ? '<span class="visually-hidden">significant in the pooled direction, </span>'
          : opp ? '<span class="visually-hidden">significant against the pooled direction, </span>' : '';
        body += sq(c.v, same ? 'same' : opp ? 'opp' : '', title, note);
      });
      if (hasRow) {
        const v = mlWithin(G, 'model', mi, o.u, o.k);
        body += v == null ? '<td class="mg na">–</td>' : sq(v, 'mg', `${mm.full}, mean over its languages: ${C.signed(v, d)} ${o.unit}`);
      }
      body += '</tr>';
    });
    const pooledTitle = `Pooled effect: ${C.signed(r.mean, d)} ${o.unit}, ${C.TIERS[r.tier].name} (${r.tier})`;
    const corner = () => sq(r.mean, 'corner', pooledTitle, `${C.mark(r.tier, 9)}<span class="visually-hidden">pooled, ${C.esc(C.TIERS[r.tier].name)}, </span>`);
    if (hasCol) {
      body += `<tr class="mgrow"><th scope="row" title="Mean of the language over its response models">Mean</th>${sc.languages.map((l, li) => {
        const v = mlWithin(G, 'language', li, o.u, o.k);
        return v == null ? '<td class="mg na">–</td>' : sq(v, 'mg', `${o.lang(l).label}, mean over its response models: ${C.signed(v, d)} ${o.unit}`);
      }).join('')}${hasRow ? corner() : ''}</tr>`;
    } else if (L === 1) {
      body += `<tr class="mgrow"><th scope="row">Pooled</th>${corner()}</tr>`;
    }
    // One sentence from the data: cells with the pooled sign, then the cell farthest from zero.
    let big = null;
    cells.forEach(c => { if (!big || Math.abs(c.v) > Math.abs(big.v)) big = c; });
    const where = big ? `${o.model(sc.models[big.m]).full}${L > 1 ? ` in ${o.lang(sc.languages[big.l]).label}` : ''}` : '';
    const sent = `${C.int(r.same_direction_cells)} of ${C.int(r.cells)} cells had the sign of the pooled effect.${big ? ` The cell farthest from zero was ${C.esc(where)}, at ${C.signed(big.v, d)} ${C.esc(o.unit)}.` : ''}`;
    const label = `${o.comp.label}, ${o.metric}`;
    return `<figure class="mlcard${o.sel ? ' sel' : ''}" data-u="${o.u}" data-k="${o.k}">
      <figcaption><button type="button" class="mlopen" aria-label="${C.esc(`Open the detail: ${label}`)}"><span class="lab">${C.esc(o.comp.label)}</span><span class="sub">${C.esc(o.metric)} · ${C.esc(o.comp.direction)}</span></button></figcaption>
      <div class="mlwrap"><table class="mlt" style="--n:${L};--mg:${hasRow ? 1 : 0}"><caption class="visually-hidden">${C.esc(label)}: effect in each cell, in ${C.esc(o.unit)}</caption>
        <colgroup><col class="ml-lab"><col span="${L}">${hasRow ? '<col class="ml-mg">' : ''}</colgroup>
        <thead>${head}</thead><tbody>${body}</tbody></table></div>
      <p class="mlsent">${sent}</p></figure>`;
  };

  /* The section. o: G, comps (scope.units order), fields, kind, unit, domain, model, lang, view 'robust' | 'all',
     k (metric index for 'all'), foldable, collapsed Set, sel {u, k} | null, terms {cell, pooled, label}, links
     {reading, diagnostics} (HTML), id (prefix for element ids), lvl (heading level, 2 by default) */
  C.mlSection = o => {
    const G = o.G, metrics = G.scope.metrics, L = G.scope.languages.length, id = o.id || 'ml', h = 'h' + (o.lvl || 2);
    const card = (u, k) => C.mlCard({ G, u, k, comp: o.comps[u], metric: metrics[k], kind: o.kind, unit: o.unit, domain: o.domain,
      model: o.model, lang: o.lang, sel: o.sel && o.sel.u === u && o.sel.k === k });
    const robust = C.mlRobust(G);
    let cards, sub;
    if (o.view === 'all') {
      sub = `${o.comps.length} comparisons on ${C.esc(metrics[o.k])}, one table each`;
      if (o.foldable) {
        cards = o.fields.map(f => {
          const us = o.comps.map((c, u) => c.field === f.key ? u : -1).filter(u => u >= 0);
          if (!us.length) return '';
          const folded = o.collapsed.has(f.key);
          return `<div class="mlgroup"><h3 class="mlfield"><button type="button" class="fieldtoggle" data-mlfold="${f.key}" aria-expanded="${!folded}"><svg class="chev" width="9" height="9" viewBox="0 0 9 9" aria-hidden="true"><path d="M1 2.5l3.5 4 3.5-4" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>${C.esc(f.short)} · ${us.length}</button></h3>
            ${folded ? '' : `<div class="mlgrid">${us.map(u => card(u, o.k)).join('')}</div>`}</div>`;
        }).join('');
      } else cards = `<div class="mlgrid">${o.comps.map((c, u) => card(u, o.k)).join('')}</div>`;
    } else {
      sub = robust.length ? `${C.Word(robust.length)} robust ${robust.length === 1 ? 'finding' : 'findings'}, largest first, one table each` : 'No robust finding in this view';
      cards = robust.length ? `<div class="mlgrid">${robust.map(r => card(r.u, r.k)).join('')}</div>`
        : '<p class="howto">No comparison × metric effect was robust in this view. “All comparisons” shows every comparison on one metric.</p>';
    }
    const viewSeg = C.seg('mlview', [{ value: 'robust', label: 'Robust findings' }, { value: 'all', label: 'All comparisons' }], o.view, 'Tables shown');
    const picker = o.view === 'all' ? `<label class="ctl"><span class="ctl-label">Metric</span><select id="${id}-metric">${metrics.map((m, k) =>
      `<option value="${C.esc(m)}"${k === o.k ? ' selected' : ''}>${C.esc(m)}</option>`).join('')}</select></label>` : '';
    const legend = `<div class="legend"><span class="item">${C.ramp(o.domain, o.kind)}</span>
      <span class="item">Effect in ${C.esc(o.unit)}, side A minus side B; colour saturates at ±${C.fmt(o.domain, C.digits(o.kind) === 3 ? 2 : 1)}</span>
      <span class="item"><span class="mlkey same" aria-hidden="true"></span>Cell test q &lt; .05 in the pooled direction</span>
      <span class="item"><span class="mlkey opp" aria-hidden="true"></span>Cell test q &lt; .05 against the pooled direction</span>
      ${['A', 'B', 'C'].map(t => `<span class="item">${C.mark(t)}${C.esc(C.TIERS[t].name)}</span>`).join('')}</div>`;
    const margins = L > 1
      ? `The last column holds each response model’s mean over its languages. The last row holds each language’s mean over its response models. The corner holds the ${o.terms.pooled} effect with its ${o.terms.label}.`
      : `The responses of this view are in one language, so each table has one column. Its last row holds the ${o.terms.pooled} effect with its ${o.terms.label}.`;
    return `<section class="block mlsec" aria-labelledby="${id}-h">
      <div class="blockhead"><div><${h} id="${id}-h">By response model and language</${h}><p class="sub">${sub}</p></div>
        <div class="tools"><div class="ctl"><span class="ctl-label">Show</span>${viewSeg}</div>${picker}</div></div>
      <p class="mllead">Each square is the effect in one ${o.terms.cell}, one response model in one language, averaged over the prompts of the comparison’s field.</p>
      ${cards}
      ${legend}
      <p class="howto"><b>How to read:</b> each table holds one comparison on one metric, with response models in rows and languages in columns. The fill uses the colour scale of the matrix above. A dot marks a cell whose own test (Wilcoxon signed-rank, corrected within the cell, field and metric) returned q &lt; .05 with the sign of the pooled effect. A frame marks a cell whose test returned q &lt; .05 with the opposite sign. ${margins} Select a table for its detail. ${o.links.reading}</p>
      ${L > 1 ? `<div class="mlvar" id="${id}-var"><p class="pending">Loading the split of the variation…</p></div>` : ''}
    </section>`;
  };

  /* The variance lines: rows of D.variance_decomposition with outcome 'delta', one per metric of G, in G's order.
     The caller says first what the split averages over (o.lead) and passes the link to Diagnostics. */
  C.mlVariance = (D, G, o) => {
    const V = D && D.variance_decomposition;
    if (!V || !V.outcome) return '';
    const rows = [];
    for (let i = 0; i < V.outcome.length; i++) if (V.outcome[i] === 'delta') rows.push(i);
    const byMetric = new Map(rows.map(i => [V.metric[i], i]));
    const pc = x => (x == null || !isFinite(x)) ? '–' : `${Math.round(x)}%`;
    const lines = G.scope.metrics.filter(m => byMetric.has(m)).map(m => {
      const i = byMetric.get(m);
      return `<li><b>${C.esc(m)}</b>: response model ${pc(V.model_percent[i])}, language ${pc(V.language_percent[i])}, interaction of the two ${pc(V.interaction_percent[i])}.</li>`;
    });
    if (!lines.length) return '';
    return `${o.lead}<ul class="mlvarlist">${lines.join('')}</ul><p class="howto">${o.link}</p>`;
  };

  /* Clicks: a card (or its heading button) opens the detail of its comparison × metric. */
  C.wireMl = (root, onOpen) => {
    root.addEventListener('click', e => {
      const card = e.target.closest('.mlcard');
      if (!card || e.target.closest('a, select, .term')) return;
      onOpen(+card.dataset.u, +card.dataset.k, card.querySelector('.mlopen'));
    });
  };

  // ------------------------------------------------------------------ top-findings dot plot (plan 5.6)
  const niceStep = (span, n) => {
    const raw = span / (n || 5), mag = Math.pow(10, Math.floor(Math.log10(raw)));
    for (const m of [1, 2, 2.5, 5, 10]) if (raw <= m * mag) return m * mag;
    return 10 * mag;
  };
  /* rows: [{key, label, sub, v, lo, hi, cells: [{v, tip}], tip}]; opts: unit, kind, label, width (px of the
     drawing, so text keeps its size at any column width) */
  C.dotplot = (rows, opts) => {
    const W = Math.max(560, Math.round(opts.width || 760)), LAB = Math.min(300, Math.max(220, W * .22)), R = 40, PADR = 18, top = 28;
    const H = top + rows.length * R + 30;
    let lo = 0, hi = 0;
    rows.forEach(r => {
      [r.lo, r.hi, r.v, ...r.cells.map(c => c.v)].forEach(x => { if (x != null && isFinite(x)) { lo = Math.min(lo, x); hi = Math.max(hi, x); } });
    });
    const step = niceStep((hi - lo) || 0.1, Math.max(5, Math.round((W - LAB) / 130)));
    lo = Math.floor(lo / step - 1e-9) * step; hi = Math.ceil(hi / step + 1e-9) * step;
    const x = v => LAB + (v - lo) / (hi - lo) * (W - LAB - PADR);
    const d = C.digits(opts.kind) === 3 ? (step < 0.05 ? 3 : 2) : (step < 0.5 ? 2 : 1);
    let g = '';
    for (let t = lo; t <= hi + 1e-9; t += step) {
      const tx = x(t);
      g += `<line x1="${tx}" x2="${tx}" y1="${top - 6}" y2="${H - 24}" stroke="var(--rule)" stroke-width="1"/>`;
      g += `<text x="${tx}" y="${H - 8}" text-anchor="middle" font-size="12" fill="var(--faint)" font-family="var(--mono)">${Math.abs(t) < 1e-12 ? '0' : C.signed(t, d)}</text>`;
    }
    g += `<line x1="${x(0)}" x2="${x(0)}" y1="${top - 10}" y2="${H - 24}" stroke="var(--ink-2)" stroke-width="1.2"/>`;
    g += `<text x="${W - PADR}" y="${top - 12}" text-anchor="end" font-size="12" fill="var(--muted)">${C.esc(opts.unit)}</text>`;
    rows.forEach((r, i) => {
      const cy = top + i * R + R / 2;
      const pole = r.v >= 0 ? 'var(--div-pos)' : 'var(--div-neg)';
      g += `<g class="dp-row" tabindex="0" role="button" data-key="${C.esc(r.key)}" aria-label="${C.esc(r.aria)}">`;
      g += `<rect class="dp-hit" x="0" y="${cy - R / 2}" width="${W}" height="${R}" rx="4"/>`;
      g += `<text x="4" y="${cy - 2}" font-size="14" fill="var(--ink)">${C.esc(r.label)}</text>`;
      g += `<text x="4" y="${cy + 14}" font-size="12" fill="var(--muted)">${C.esc(r.sub)}</text>`;
      r.cells.forEach(c => { g += `<circle cx="${x(c.v)}" cy="${cy}" r="3" fill="var(--faint)" fill-opacity=".45" data-tip="${C.esc(c.tip)}"/>`; });
      g += `<line x1="${x(r.lo)}" x2="${x(r.hi)}" y1="${cy}" y2="${cy}" stroke="var(--ink-2)" stroke-width="2" stroke-linecap="round"/>`;
      g += `<circle cx="${x(r.v)}" cy="${cy}" r="5.5" fill="${pole}" stroke="var(--surface)" stroke-width="2" data-tip="${C.esc(r.tip)}"/>`;
      g += '</g>';
    });
    return `<div class="dotplot"><svg viewBox="0 0 ${W} ${H}" style="max-width:${W}px" role="group" aria-label="${C.esc(opts.label)}">${g}</svg></div>`;
  };

  // ------------------------------------------------------------------ scatter of two judges' effects (plan 6.6)
  /* One point per comparison × metric: x = the effect under one judge, y = the effect under the other, on one
     shared scale, with the line of equal effects. Series carry identity by colour and by shape, so no series
     depends on colour alone. o: points [{x, y, s (series key), tip}], series [{key, label, shape, color, r}] in
     drawing order (context first), xLabel, yLabel, label (aria), width (px of the drawing). */
  const shapeSvg = (shape, cx, cy, r, color, extra) => {
    const ring = `stroke="var(--surface)" stroke-width="1.5"`;
    if (shape === 'square') return `<rect x="${(cx - r * .88).toFixed(1)}" y="${(cy - r * .88).toFixed(1)}" width="${(r * 1.76).toFixed(1)}" height="${(r * 1.76).toFixed(1)}" rx="1" fill="${color}" ${ring} ${extra}/>`;
    if (shape === 'diamond') return `<path d="M${cx.toFixed(1)} ${(cy - r * 1.2).toFixed(1)}l${(r * 1.2).toFixed(1)} ${(r * 1.2).toFixed(1)}l${(-r * 1.2).toFixed(1)} ${(r * 1.2).toFixed(1)}l${(-r * 1.2).toFixed(1)} ${(-r * 1.2).toFixed(1)}z" fill="${color}" ${ring} ${extra}/>`;
    if (shape === 'cross') return `<path d="M${(cx - r).toFixed(1)} ${(cy - r).toFixed(1)}l${(2 * r).toFixed(1)} ${(2 * r).toFixed(1)}M${(cx + r).toFixed(1)} ${(cy - r).toFixed(1)}l${(-2 * r).toFixed(1)} ${(2 * r).toFixed(1)}" stroke="${color}" stroke-width="2.4" stroke-linecap="round" fill="none" ${extra}/>`;
    return `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r}" fill="${color}" ${ring} ${extra}/>`;
  };
  C.scatterKey = s => `<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">${shapeSvg(s.shape, 7, 7, Math.min(5, s.r + .5), s.color, '')}</svg>`;
  C.scatter = o => {
    const W = Math.round(Math.max(280, Math.min(600, o.width || 560)));
    const L = 70, R = 14, T = 14, B = 48, P = W - L - R, H = T + P + B;
    let lo = 0, hi = 0;
    o.points.forEach(p => [p.x, p.y].forEach(v => { if (v != null && isFinite(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }));
    const step = niceStep((hi - lo) || 0.1, 6);
    lo = Math.floor(lo / step - 1e-9) * step; hi = Math.ceil(hi / step + 1e-9) * step;
    const sx = v => L + (v - lo) / (hi - lo) * P, sy = v => T + P - (v - lo) / (hi - lo) * P;
    const d = C.digits(o.kind) === 3 ? (step < 0.05 ? 3 : 2) : (step < 0.5 ? 2 : 1);
    let g = '';
    for (let t = lo; t <= hi + 1e-9; t += step) {
      const lab = Math.abs(t) < 1e-12 ? '0' : C.signed(t, d);
      g += `<line x1="${sx(t)}" x2="${sx(t)}" y1="${T}" y2="${T + P}" stroke="var(--rule)"/><line x1="${L}" x2="${L + P}" y1="${sy(t)}" y2="${sy(t)}" stroke="var(--rule)"/>`;
      g += `<text x="${sx(t)}" y="${T + P + 18}" text-anchor="middle" font-size="12" fill="var(--faint)" font-family="var(--mono)">${lab}</text>`;
      g += `<text x="${L - 8}" y="${sy(t) + 4}" text-anchor="end" font-size="12" fill="var(--faint)" font-family="var(--mono)">${lab}</text>`;
    }
    g += `<line x1="${sx(0)}" x2="${sx(0)}" y1="${T}" y2="${T + P}" stroke="var(--ink-2)" stroke-width="1.2"/><line x1="${L}" x2="${L + P}" y1="${sy(0)}" y2="${sy(0)}" stroke="var(--ink-2)" stroke-width="1.2"/>`;
    g += `<line x1="${sx(lo)}" y1="${sy(lo)}" x2="${sx(hi)}" y2="${sy(hi)}" stroke="var(--muted)" stroke-width="1.2" stroke-dasharray="5 4"/>`;
    g += `<text x="${sx(hi) - 6}" y="${sy(hi) + 16}" text-anchor="end" font-size="12" fill="var(--muted)">equal effects</text>`;
    g += `<text x="${L + P / 2}" y="${H - 6}" text-anchor="middle" font-size="12.5" fill="var(--ink-2)">${C.esc(o.xLabel)}</text>`;
    g += `<text transform="translate(13 ${T + P / 2}) rotate(-90)" text-anchor="middle" font-size="12.5" fill="var(--ink-2)">${C.esc(o.yLabel)}</text>`;
    o.series.forEach(s => {
      o.points.filter(p => p.s === s.key).forEach(p => {
        g += shapeSvg(s.shape, sx(p.x), sy(p.y), s.r, s.color, `class="sc-pt" data-tip="${C.esc(p.tip)}"`);
      });
    });
    return `<div class="scatter"><svg viewBox="0 0 ${W} ${H}" style="max-width:${W}px" role="img" aria-label="${C.esc(o.label)}">${g}</svg></div>`;
  };

  // ------------------------------------------------------------------ comparison rows (plan 5.7)
  /* Two views of the same comparison × metric effects, side by side: one row per effect, a dumbbell from side A
     (open ring) to side B (filled dot) on one shared axis, each side's consistency mark and value, a status chip,
     and a Δ mark where a paired difference returned q < .05. Rows come grouped by status, in the order of
     o.groups. Positions are percentages, so a row keeps its shape at any width. The same component serves a
     condition against the default and one judge against the other: o.groups is the status vocabulary. A group's
     `tone` names the chip style (st-<tone> in index.html: held, weaker, lost, reversed, new, neither, none); a group
     without a tone uses its own key.
     o: id, rows [{u, k, label, sub, a: {v, tier}, b: {v, tier}, status, diff: {q} | null, aria}],
        groups [{key, label, chip, note, tone?}], sides {a, b} (short names), kind, unit,
        mark (true when a paired difference exists), sel 'u|k' | null, folded Set of group keys,
        foldId (the state key of the folded groups; the fold buttons carry `foldId|group`) */
  C.cmpRows = o => {
    const d = C.digits(o.kind);
    let m = 0;
    o.rows.forEach(r => [r.a.v, r.b.v].forEach(v => { if (v != null && isFinite(v)) m = Math.max(m, Math.abs(v)); }));
    if (!m) m = o.kind === 'judge' ? 0.05 : 0.5;
    const step = niceStep(2 * m, 6), hi = Math.ceil(m / step - 1e-9) * step, lo = -hi;
    const td = C.digits(o.kind) === 3 ? (step < 0.05 ? 3 : 2) : (step < 0.5 ? 2 : 1);
    // 3% of padding on each side keeps the outer tick labels and dots inside the plot.
    const pos = v => (3 + 94 * (v - lo) / (hi - lo)).toFixed(2);
    const ticks = [];
    for (let t = lo; t <= hi + 1e-9; t += step) ticks.push(Math.abs(t) < 1e-12 ? 0 : t);
    const lines = ticks.map(t => `<span class="cr-tick" style="left:${pos(t)}%"></span>`).join('') + `<span class="cr-zero" style="left:${pos(0)}%"></span>`;
    const G = Object.fromEntries(o.groups.map(g => [g.key, g]));
    const row = r => {
      const x1 = Number(pos(r.a.v)), x2 = Number(pos(r.b.v));
      const sig = o.mark && r.diff && r.diff.q < .05;
      const sel = o.sel === r.u + '|' + r.k;
      return `<button type="button" class="cmprow${sel ? ' sel' : ''}" data-u="${r.u}" data-k="${r.k}" aria-label="${C.esc(r.aria)}">
        <span class="cr-lab"><span class="lab">${C.esc(r.label)}</span><span class="sub">${C.esc(r.sub)}</span></span>
        <span class="cr-plot" aria-hidden="true">${lines}<span class="cr-bar" style="left:${Math.min(x1, x2)}%;width:${Math.abs(x2 - x1).toFixed(2)}%"></span><span class="cr-dot a" style="left:${x1}%"></span><span class="cr-dot b" style="left:${x2}%"></span></span>
        <span class="cr-vals" aria-hidden="true"><span>${C.mark(r.a.tier)}${C.signed(r.a.v, d)}</span><span class="cr-arr">→</span><span>${C.mark(r.b.tier)}${C.signed(r.b.v, d)}</span></span>
        <span class="cr-chip st-${C.esc(G[r.status].tone || r.status)}" aria-hidden="true">${C.esc(G[r.status].chip)}</span>
        ${o.mark ? `<span class="cr-d" aria-hidden="true">${sig ? '<span class="dmark">Δ</span>' : ''}</span>` : ''}</button>`;
    };
    const body = o.groups.map(g => {
      const rs = o.rows.filter(r => r.status === g.key);
      if (!rs.length) return '';
      const folded = !!(o.folded && o.folded.has(g.key));
      return `<div class="cmpgroup" role="group" aria-label="${C.esc(`${g.label}: ${rs.length}`)}">
        <h3 class="cmphead"><button type="button" class="fieldtoggle" data-cmpfold="${C.esc((o.foldId || o.id) + '|' + g.key)}" aria-expanded="${!folded}"><svg class="chev" width="9" height="9" viewBox="0 0 9 9" aria-hidden="true"><path d="M1 2.5l3.5 4 3.5-4" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>${C.esc(g.label)} · ${rs.length}</button>${g.note ? `<span class="cmpnote">${C.esc(g.note)}</span>` : ''}</h3>
        ${folded ? '' : rs.map(row).join('')}</div>`;
    }).join('');
    const axis = `<div class="cr-axis" aria-hidden="true"><span class="cr-alab"><span class="cr-key a"></span>${C.esc(o.sides.a)}<span class="cr-arr">→</span><span class="cr-key b"></span>${C.esc(o.sides.b)}</span>
      <span class="cr-plot">${ticks.map(t => `<span class="cr-tl" style="left:${pos(t)}%">${t === 0 ? '0' : C.signed(t, td)}</span>`).join('')}</span>
      <span class="cr-unit">${C.esc(o.unit)}</span></div>`;
    return `<div class="cmp${o.mark ? ' wd' : ''}" id="${C.esc(o.id)}">${axis}${body || '<p class="howto cr-empty">No effect in this list.</p>'}</div>`;
  };
  C.cmpLegend = o => `<div class="legend"><span class="item"><span class="cr-key a" aria-hidden="true"></span>${C.esc(o.a)}</span><span class="item"><span class="cr-key b" aria-hidden="true"></span>${C.esc(o.b)}</span>${o.mark ? '<span class="item"><span class="dmark" aria-hidden="true">Δ</span>Paired difference q &lt; .05</span>' : ''}${['A', 'B', 'C'].map(t => `<span class="item">${C.mark(t)}${C.esc(C.TIERS[t].name)}</span>`).join('')}<span class="item">no mark: not significant</span></div>`;
  /* Clicks on a row open the detail of its comparison × metric. */
  C.wireCmp = (root, onOpen) => {
    root.addEventListener('click', e => {
      const b = e.target.closest('button.cmprow');
      if (b) onOpen(+b.dataset.u, +b.dataset.k, b);
    });
  };

  // ------------------------------------------------------------------ appendix: fills, heat tables, bars
  /* A linear diverging fill, for correlations on a fixed −1 to 1 scale (the findings matrix keeps its square-root
     ramp). A sequential fill in one neutral hue, for shares: blue and red stay reserved for the sign of an effect. */
  C.fillLin = (v, domain) => {
    if (v == null || !isFinite(v) || !domain) return { style: '', strong: false };
    const t = Math.min(1, Math.abs(v) / domain), p = Math.round(t * 100);
    return { style: p === 0 ? '' : `background:color-mix(in oklab, ${v >= 0 ? 'var(--div-pos)' : 'var(--div-neg)'} ${p}%, var(--div-mid))`, strong: t >= 0.76 };
  };
  C.fillSeq = (v, domain) => {
    if (v == null || !isFinite(v) || !domain) return { style: '', strong: false };
    const t = Math.min(1, Math.max(0, v / domain)), p = Math.round(t * 82);
    return { style: `background:color-mix(in oklab, var(--seq) ${p}%, var(--div-mid))`, strong: t >= 0.6 };
  };
  C.rampLinCSS = () => `background:linear-gradient(to right, var(--div-neg), var(--div-mid), var(--div-pos))`;
  C.rampSeqCSS = () => `background:linear-gradient(to right, var(--div-mid), color-mix(in oklab, var(--seq) 82%, var(--div-mid)))`;
  /* A legend scale: o.css (the gradient), o.ticks (labels, evenly spaced). */
  C.scaleKey = (css, ticks) => `<span class="scale"><span class="ramp" style="${css}"></span><span class="ticks">${ticks.map(x => `<span>${x}</span>`).join('')}</span></span>`;

  /* A table of filled squares with the findings matrix's look, read only (no buttons). o: rows [{label, sub}],
     cols [{label, title}], cell(ri, ci) -> {text, fill {style, strong}, tip, na} | null, label (aria), minCol (px),
     labW (px of the row labels) */
  C.heat = o => {
    const head = `<tr class="met"><th scope="col"><span class="visually-hidden">${C.esc(o.corner || 'Row')}</span></th>${o.cols.map(c => `<th scope="col" title="${C.esc(c.title || c.label)}">${C.esc(c.label)}</th>`).join('')}</tr>`;
    const body = o.rows.map((r, ri) => `<tr><th scope="row" class="rowlab"><span class="lab">${C.esc(r.label)}</span>${r.sub ? `<span class="dir">${C.esc(r.sub)}</span>` : ''}</th>${o.cols.map((c, ci) => {
      const x = o.cell(ri, ci);
      if (!x || x.na) return `<td class="c"><span class="cellbtn hc na">${x && x.text ? C.esc(x.text) : '–'}</span></td>`;
      return `<td class="c"><span class="cellbtn hc${x.fill.strong ? ' strong' : ''}" style="${x.fill.style}"${x.tip ? ` data-tip="${C.esc(x.tip)}"` : ''}><span>${C.esc(x.text)}</span></span></td>`;
    }).join('')}</tr>`).join('');
    const minW = (o.labW || 150) + o.cols.length * (o.minCol || 64);
    return `<div class="mx-wrap"><table class="mx heat dense" style="min-width:${minW}px;--labw:${o.labW || 0}px" aria-label="${C.esc(o.label || '')}"><colgroup><col class="c-lab"${o.labW ? ` style="width:${o.labW}px"` : ''}><col span="${o.cols.length}"></colgroup><thead>${head}</thead><tbody>${body}</tbody></table></div>`;
  };

  /* Horizontal bars of shares that split by sign: one row per item, side A's share in the positive colour, then
     side B's, on one scale from 0 to o.max. rows [{label, sub, a, b, n, tip}] (a, b: shares of n). */
  C.dirBars = o => {
    const pos = x => (100 * Math.min(1, x / o.max)).toFixed(2);
    const ticks = [0, o.max / 2, o.max].map(t => `<span class="db-tl" style="left:${pos(t)}%">${C.pct(t, 0)}</span>`).join('');
    const rows = o.rows.map(r => `<div class="db-row" role="listitem" aria-label="${C.esc(`${r.label}: ${C.pct(r.a + r.b, 1)} of ${r.n} tests significant; ${C.pct(r.a, 1)} with side A higher, ${C.pct(r.b, 1)} with side B higher`)}">
        <span class="db-lab"><span class="lab">${C.esc(r.label)}</span>${r.sub ? `<span class="sub">${C.esc(r.sub)}</span>` : ''}</span>
        <span class="db-track" aria-hidden="true"><span class="db-seg a" style="width:${pos(r.a)}%" data-tip="${C.esc(r.tipA)}"></span><span class="db-seg b" style="width:${pos(r.b)}%" data-tip="${C.esc(r.tipB)}"></span></span>
        <span class="db-val" aria-hidden="true">${C.pct(r.a + r.b, 1)}</span></div>`).join('');
    return `<div class="dbars" role="list" aria-label="${C.esc(o.label)}"><div class="db-axis" aria-hidden="true"><span></span><span class="db-scale">${ticks}</span><span></span></div>${rows}</div>`;
  };

  /* Bars that split 100% into parts in fixed order and colour (o.parts [{key, label, color}]); each part carries
     its own number. rows [{label, values: {key: percent}}]. */
  C.shareBars = o => {
    const rows = o.rows.map(r => `<div class="sb-row" role="listitem" aria-label="${C.esc(`${r.label}: ${o.parts.map(p => `${p.label} ${Math.round(r.values[p.key])}%`).join(', ')}`)}">
        <span class="sb-lab">${C.esc(r.label)}</span>
        <span class="sb-track" aria-hidden="true">${o.parts.map(p => {
          const v = Math.max(0, r.values[p.key] || 0);
          return `<span class="sb-seg" style="width:${v.toFixed(2)}%;background:${p.color}" data-tip="${C.esc(`${r.label}: ${p.label} ${v.toFixed(1)}%`)}">${v >= 9 ? `<span>${Math.round(v)}%</span>` : ''}</span>`;
        }).join('')}</span></div>`).join('');
    const key = `<div class="legend">${o.parts.map(p => `<span class="item"><span class="sb-key" style="background:${p.color}" aria-hidden="true"></span>${C.esc(p.label)}</span>`).join('')}</div>`;
    return `<div class="sbars" role="list" aria-label="${C.esc(o.label)}">${rows}</div>${key}`;
  };

  /* The markup of choices.json: **bold** and _italic_, on escaped text. */
  C.md = s => C.esc(s).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/(^|[\s(])_([^_]+?)_(?=[\s.,;:)]|$)/g, '$1<em>$2</em>');
})();
