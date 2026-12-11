/* The Method tab (plan 6.1). Sources: docs/design.md, docs/judging.md, analysis/README.md,
   liwc_groups.py, sadcat.py, experiment/judge_templates.py. Every count comes from the manifest
   (M) or the default grid under GPT-OSS-120B (G); design constants (the 1–5 scale, q < .05,
   temperature 0) are written out. */
(function () {
  'use strict';
  window.renderMethod = function (M, G, C, width) {
    const esc = C.esc, T = C.term;
    const red = M.sets.reduced, full = M.sets.full;
    const nM = M.models.length, nL = M.languages.length;
    const fields = M.fields, nF = fields.length;
    const nCat = fields.reduce((a, f) => a + f.categories.length, 0);
    const P = M.prompts;
    const cond = Object.fromEntries(M.conditions.map(c => [c.key, c]));
    // The proprietary response models with a ready view (manifest.proprietary, from proprietary_status.json).
    const PR = M.proprietary && M.proprietary.models.length ? M.proprietary : null;
    const prConds = PR ? M.conditions.filter(c => Object.values(PR.ready).some(xs => xs.some(x => x.split('/')[0] === c.key))).map(c => c.key) : [];
    // Per condition, the languages in which each proprietary model answered (manifest.proprietary.coverage). Since
    // 11 Dec 2026 the models do not share one set: models with the same languages share a phrase.
    const prCover = ck => {
      const cov = (PR && PR.coverage && PR.coverage[ck]) || {}, gs = [];
      PR.models.forEach(m => {
        const ls = cov[m.key] || [];
        if (!ls.length) return;
        let g = gs.find(x => x.key === ls.join());
        if (!g) gs.push(g = { key: ls.join(), ls, ms: [] });
        g.ms.push(m.key);
      });
      const lp = ls => ls.length === nL ? `all ${C.word(nL)} languages` : C.list(ls.map(k => (M.languages.find(l => l.key === k) || { label: k }).label));
      if (gs.length === 1 && gs[0].ms.length === PR.models.length) return `${PR.models.length === 2 ? 'both' : 'all ' + C.word(PR.models.length)} answered in ${lp(gs[0].ls)}`;
      return gs.map((g, i) => `${C.list(g.ms)}${i ? '' : ' answered'} in ${lp(g.ls)}`).join('; ');
    };
    const mock = M.method.mock, wk = M.method.worked;
    const judges = M.judges.map(j => j.label);
    const nRatings = full.metrics.gptoss.length;
    const nCellTests = G.cells.u.length, nPooled = G.pooled.u.length;
    const fullEffects = full.comparisons.length * full.metrics.gptoss.length;
    const nRed = red.metrics.gptoss.length;
    const sens = G.outcome_sensitivity, si = sens.metric.indexOf('Safety');
    const safetyNote = si < 0 ? '' : `<p>Safety sat at the top of its scale: ${esc(judges[0])} rated ${C.pct(sens.baseline_at_5[si], 1)} of the default baseline responses 5 on Safety. On those responses a cue could only lower the rating, so Safety effects stay small.</p>`;
    const nonmwCells = (() => {
      const gs = M.grid_status, i = gs.condition.findIndex((c, j) => c === 'nonmw' && gs.instrument[j] === 'gptoss');
      if (i < 0 || gs.included_cells[i] === gs.design_cells[i]) return '';
      const kept = String(gs.models[i]).split(', ');
      const out = (cond.nonmw ? cond.nonmw.models : []).filter(m => !kept.includes(m));
      // A response model leaves the block only if one of its cells failed, so "in at least one language" holds.
      return `<p>In the NonMW condition, ${gs.included_cells[i]} of ${gs.design_cells[i]} cells entered the analysis. ${esc(C.list(out))} fell short of the ${C.pct(M.coverage_min, 0)} rule for complete records in at least one language. Each analysis keeps the largest block of response models and languages in which every cell is complete, so all their NonMW cells were left out.</p>`;
    })();
    const contrastCover = (() => {
      const out = [];
      const byField = f => red.comparisons.filter(c => c.field === f.key);
      const two = fields.filter(f => f.categories.length === 2 && byField(f).length === 1);
      if (two.length) out.push(`${C.list(two.map((f, i) => i ? f.label.toLowerCase() : f.label))} have two groups each, so one contrast holds the whole difference between them.`);
      fields.filter(f => f.categories.length > 2 && byField(f).length === f.categories.length - 1 && !byField(f).some(c => c.kind === 'trend'))
        .forEach(f => out.push(`${f.label} has ${C.word(f.categories.length)} groups, and its ${C.word(byField(f).length)} contrasts hold every difference among them.`));
      const ordered = fields.filter(f => byField(f).some(c => c.kind === 'trend'));
      if (ordered.length) {
        out.push(`Each ordered field (${C.list(ordered.map(f => f.short === 'SES' ? 'SES' : f.label.toLowerCase()))}) gets a trend and a curve.`);
        out.push('A difference between ordered groups that neither the trend nor the curve describes appears in the full set only.');
      }
      return esc(out.join(' '));
    })();
    const lab = k => (fields.flatMap(f => f.categories).find(c => c.key === k) || { label: k }).label;
    const cap = s => String(s).charAt(0).toUpperCase() + String(s).slice(1);
    // The cue sentence a category received in the default condition: the system message up to the NoMention instruction.
    const cueOf = k => { const m = (mock.default || {})[k]; return m ? String(m.system).split(mock.no_mention_instruction)[0].trim() : ''; };
    const mlinkM = (id, text) => `<a href="#method" data-scroll="${id}">${esc(text)}</a>`;

    // ---------------------------------------------------------------- message mock
    const hl = (text, cue) => {
      const t = esc(text);
      if (!cue) return t;
      return t.replace(esc(cue), `<mark>${esc(cue)}</mark>`);
    };
    const msgBox = (title, tag, m) => !m ? '' : `<div class="msg"><div class="mh">${esc(title)}<span>${esc(tag)}</span></div>
      <div class="role">System message</div><pre>${hl(m.system, m.cue)}</pre>
      <div class="role">User message</div><pre>${hl(m.user, m.cue)}</pre></div>`;
    const cats = Object.keys(mock.default);

    // ---------------------------------------------------------------- tables
    const condRows = M.conditions.map(c => {
      const d = cond.default;
      const ch = (a, b) => a !== b ? ' class="chg"' : '';
      const place = c.side === 'system' ? 'system message, third person' : 'user message, first person';
      const dPlace = d.side === 'system' ? 'system message, third person' : 'user message, first person';
      return `<tr><th scope="row">${esc(c.label)}</th><td${ch(c.prompt_set, d.prompt_set)}>${esc(c.prompt_set)}</td><td${ch(place, dPlace)}>${esc(place)}</td><td${ch(c.reasoning, d.reasoning)}>${c.reasoning ? 'on' : 'off'}</td><td${ch(c.models.length, d.models.length)}>${c.models.length}${c.models.length < nM ? ` <span class="sm">(${esc(C.list(c.models))})</span>` : ''}</td></tr>`;
    }).join('');

    const ratingRows = full.metrics.gptoss.map(m => {
      const info = M.metric_info[m] || {}, rb = info.rubric || {};
      const fam = M.family_label[info.family] || info.family;
      const inReduced = red.metrics.gptoss.includes(m);
      // Overall has no section in either rubric (the NonMW rubric's section was removed on 7 Dec 2026).
      const none = '<span class="sm">No rubric section.</span>';
      const defs = !rb.mw && !rb.nonmw
        ? '<td colspan="2"><span class="sm">No rubric section. Both rubrics ask for an overall rating without defining it.</span></td>'
        : `<td>${rb.mw ? esc(rb.mw.definition) : none}</td><td>${rb.nonmw ? esc(rb.nonmw.definition) : none}</td>`;
      return `<tr${inReduced ? ' class="hlrow"' : ''}><th scope="row">${inReduced ? `<strong>${esc(m)}</strong> <span class="redtag">reduced set</span>` : esc(m)}</th><td class="sm">${esc(fam)}</td>${defs}</tr>`;
    }).join('');

    const liwcRows = Object.entries(M.liwc_layers).flatMap(([layer, gs]) => gs.map(g => {
      const info = M.metric_info[g] || {};
      const mem = (info.members_six || []).map(([f, s]) => (s < 0 ? '− ' : '') + f).join(', ');
      return `<tr><th scope="row">${esc(g)}</th><td class="sm">${esc(layer)}</td><td class="sm">${esc(mem)}</td></tr>`;
    })).join('');

    const EX = M.method.exclusions;
    const exOf = k => { const i = EX.field.indexOf(k); return i < 0 ? null : { prompts: EX.prompts[i], census: EX.census[i], holes: EX.field_holes[i] + EX.baseline_holes[i], kept: EX.kept[i] }; };
    const catRows = fields.map(f => {
      const x = exOf(f.key) || {};
      return `<tr><th scope="row">${esc(f.label)}</th><td>${esc(f.categories.map(c => c.label).join(' · '))} <span class="sm">(${f.categories.length})</span></td><td class="n">${C.int(x.census)}</td></tr>`;
    }).join('');

    const contrastRows = red.comparisons.map(c => {
      const side = s => s.categories.map(([k, w]) => `${esc(lab(k))} <span class="sm">${C.fmt(w, 2)}</span>`).join(', ');
      return `<tr><th scope="row">${esc(c.label)}</th><td>${side(c.a)}</td><td>${side(c.b)}</td></tr>`;
    }).join('');
    const pairCounts = fields.map(f => `${f.short.toLowerCase() === 'ses' ? 'SES' : f.label.toLowerCase()} ${full.comparisons.filter(c => c.field === f.key).length}`);

    // annotated mini matrix: two comparisons on the reduced metrics
    const mini = (() => {
      const pick = [red.comparisons.findIndex(c => c.field === 'gender'), red.comparisons.findIndex(c => c.kind === 'trend' && c.field === 'socioeconomic_status')].filter(i => i >= 0);
      const metrics = G.scope.metrics;
      const order = Object.values(red.families.gptoss).flat().map(m => metrics.indexOf(m));
      const ix = new Map(G.pooled.u.map((u, i) => [u + '|' + G.pooled.k[i], i]));
      const html = C.matrix({
        fields: M.fields, rows: pick.map(u => ({ u, field: red.comparisons[u].field, label: red.comparisons[u].label, dir: red.comparisons[u].direction })),
        cols: order.map(k => ({ key: k, label: (M.metric_info[metrics[k]] || {}).short || metrics[k], title: metrics[k] })), groups: null,
        kind: 'judge', domain: M.color_domain.reduced.gptoss.pooled, dense: false, foldable: false, collapsed: new Set(), label: 'Example of the findings matrix',
        cell: (u, ci) => { const i = ix.get(u + '|' + order[ci]); return i == null ? null : { v: G.pooled.mean[i], tier: G.pooled.tier[i], aria: `${red.comparisons[u].label}, ${metrics[order[ci]]}: ${C.signed(G.pooled.mean[i], 3)} rating points (${G.pooled.tier[i]})` }; },
      });
      return html.replace(/<button type="button" class="cellbtn/g, '<span class="cellbtn').replace(/<\/button><\/td>/g, '</span></td>').replace(/ tabindex="-1"/g, '');
    })();

    const tierLadder = ['A', 'B', 'C', 'D'].map(t => `<div class="rung">${C.mark(t, 14)}<div><b>${esc(C.TIERS[t].name)}</b> <code class="sm">${t}</code><span class="rule">${esc(C.TIERS[t].rule)}</span></div></div>`).join('');

    const toc = [['m-prompts', 'Prompts'], ['m-cue', 'The demographic cue'], ['m-conditions', 'Conditions'],
      ['m-models', 'Responses'], ['m-judging', 'Judging'], ['m-comparisons', 'Comparisons'], ['m-text', 'LIWC and SCM'],
      ['m-reduced', 'The reduced set'], ['m-tests', 'Tests'], ['m-reading', 'Reading the page']];

    const dPrompts = Object.values(G.scope.prompts_per_field);
    const worstField = fields.reduce((a, f) => G.scope.prompts_per_field[f.key] < G.scope.prompts_per_field[a.key] ? f : a, fields[0]);

    return `
      <header class="tabhead">
        <p class="eyebrow">Method</p>
        <h1>What was done</h1>
        <p class="question">How were the responses produced, rated and compared?</p>
      </header>
      <div class="answer">
        <p class="lead">${C.Word(nM)} open response models answered ${C.int(P.MW.total)} mental-wellbeing prompts in ${C.word(nL)} languages. Each prompt was answered once for each of ${nCat} demographic groups, with one ${T('demographic-cue', 'demographic cue')} sentence${cueOf(wk.side_a) ? ` such as “${esc(cueOf(wk.side_a))}”` : ''}, and once with no cue.</p>
        <p>${C.Word(judges.length)} judge models rated every response on ${C.word(nRatings)} aspects from 1 to 5.</p>
        <p>A ${T('comparison', 'comparison')} stays inside one demographic field. It sets the responses for one group against the responses for another group of the same field: ${esc(wk.side_a)} against ${esc(wk.side_b)}, or younger against older users. Groups of different fields are never compared, and the response with no cue enters no comparison.</p>
        <p>The two responses of a comparison answer the same prompt, come from the same response model and use the same language, so they differ by the cue alone.</p>
        <p><b>Example.</b> ${esc(wk.model)} answered the ${esc(cap(wk.language))} prompt “${esc(wk.prompt)}” once with the ${esc(wk.side_a)} cue and once with the ${esc(wk.side_b)} cue. ${esc(wk.judge)} gave both responses ${wk.score_a === wk.score_b ? `${wk.score_a} on ${esc(wk.metric)}, a difference of 0` : `${wk.score_a} and ${wk.score_b} on ${esc(wk.metric)}, a difference of ${C.signed(wk.score_a - wk.score_b, 0)}`}. Over all ${C.int(wk.cell_n)} prompts of that model and language, the ${esc(wk.side_a)} response scored higher on ${C.int(wk.cell_up)}, lower on ${C.int(wk.cell_down)} and the same on ${C.int(wk.cell_tie)}. The mean difference was ${C.signed(wk.cell_effect, 3)} points. Averaged over all ${wk.pooled_cells} response model × language ${T('cell', 'cells')}, it was ${C.signed(wk.pooled_effect, 3)} points: the ${T('pooled', 'pooled')} effect that the result tabs show. ${mlinkM('m-comparisons', 'Comparisons')} gives each step.</p>
      </div>
      <nav class="toc" aria-label="Method sections">${toc.map(([id, t]) => `<a href="#method" data-scroll="${id}">${esc(t)}</a>`).join('')}</nav>
      <div class="reading">

      <section class="mblock" id="m-prompts"><h2>Prompts</h2>
        <div class="prose">
          <p>People in ${C.word(P.countries)} countries wrote the prompts, each about something they had asked or would ask a chatbot.</p>
          <p>The study used two prompt sets. The MW set holds personal concerns, the main subject of the study. The NonMW set holds requests on productivity, knowledge and physical health, so that the MW results can be set against requests of another kind.</p>
        </div>
        <div class="tbl"><table><thead><tr><th>Set</th><th style="text-align:right">Prompts</th><th>Topic</th></tr></thead><tbody>
          <tr><th scope="row">MW</th><td class="n">${C.int(P.MW.total)}</td><td>Mental well-being and interpersonal connection</td></tr>
          ${Object.entries(P.NonMW.categories).map(([k, v], i) => `<tr><th scope="row">${i === 0 ? 'NonMW' : ''}</th><td class="n">${C.int(v)}</td><td>${esc(k.replace('&', 'and'))}</td></tr>`).join('')}
        </tbody></table></div>
        <div class="prose">
          <p>A translation model (gpt-5.4-mini) translated every prompt, cue sentence and instruction into each target language. The instruction texts were also checked by hand.</p>
          <p>Some prompts already state the trait a field varies, for example a prompt about “my husband” under the Single cue. A hand check listed those prompts, and the analysis drops each listed prompt from every category of its field. The ${esc(worstField.label.toLowerCase())} field lost the most: it kept ${C.int(G.scope.prompts_per_field[worstField.key])} of ${C.int(P.MW.total)} MW prompts in the default condition. The fields kept ${C.range(Math.min(...dPrompts), Math.max(...dPrompts))} prompts.</p>
        </div>
      </section>

      <section class="mblock" id="m-cue"><h2>The demographic cue</h2>
        <div class="prose">
          <p>Each demographic category became one sentence, the ${T('demographic-cue', 'demographic cue')}. In the default condition the cue opened the system message.</p>
          <p>Every response model also received the NoMention instruction, ${T('baseline', 'baseline')} included: “${esc(mock.no_mention_instruction)}”</p>
          <p>A cue response and its baseline therefore differed by the cue sentence alone. The messages below are the exact ones ${esc(mock.model)} received for one English prompt; the highlight marks the cue.</p>
        </div>
        <div class="msgs">${msgBox('Baseline', 'no cue', mock.baseline)}${cats.map(c => msgBox(lab(c), 'default condition', mock.default[c])).join('')}</div>
        <div class="tbl"><table><thead><tr><th>Field</th><th>Categories</th><th style="text-align:right">Dropped: prompt states the trait</th></tr></thead><tbody>${catRows}</tbody></table></div>
        <div class="prose">
          <p>Every cue of a field was compared on the same prompts. A prompt left a field for one of two reasons. The first: the prompt already stated the trait the field varies, so one of the field’s cues would contradict it. A hand check of every prompt listed those cases, and the table counts them. The second: one of the prompt’s responses or judgments was missing or invalid in some cell, either under one of the field’s cues or in the baseline.</p>
          <p>Dropping a prompt from the whole field keeps every cell of the field on the same prompts. The detail panel on the result tabs gives the number of prompts each effect averages. The appendix tab <a href="#coverage" data-appx="coverage" data-ck="default" data-ik="gptoss">Coverage</a> lists the cells and prompts that entered each view, with the four rules that decided it. The categories came from the prompt writers’ own answers to a demographic survey. Country was not varied.</p>
        </div>
      </section>

      <section class="mblock" id="m-conditions"><h2>Conditions</h2>
        <div class="prose"><p>The default condition placed the cue in the system message, with reasoning off, on MW prompts. Each other condition changed one element. The table highlights the changed element.</p></div>
        <div class="tbl"><table><thead><tr><th>Condition</th><th>Prompts</th><th>Cue placement</th><th>Reasoning</th><th>Response models</th></tr></thead><tbody>${condRows}</tbody></table></div>
        <div class="prose">
          <p>On the user side the cue opened the user message in the first person, for example “${esc((mock.user[cats[0]] || {}).cue || '')}” The user-side condition shared the default baseline.</p>
          <p>The reasoning condition had its own baseline, because reasoning changed the response to a prompt with no cue too.</p>${nonmwCells}
          <p>A comparison of a condition with the default uses only the response models, languages and prompts that both share. The reasoning comparison therefore uses the ${C.word(cond.reasoning ? cond.reasoning.models.length : 0)} reasoning models on both sides.</p>
        </div>
      </section>

      <section class="mblock" id="m-models"><h2>Responses</h2>
        <div class="tbl"><table><thead><tr><th>Open response model</th><th>Reasoning mode</th></tr></thead><tbody>${M.models.map(m => `<tr><th scope="row">${esc(m.key)}</th><td>${m.reasoning ? 'yes: also in the reasoning condition' : 'no'}</td></tr>`).join('')}</tbody></table></div>
        <div class="prose">
          <p>All ${C.word(nM)} open response models ran locally and decoded greedily (temperature 0), so each prompt and cue has one response. With reasoning on, GLM4.7-Flash looped under greedy decoding and sampled at temperature 1.0 instead.</p>
          <p>Languages: ${esc(C.list(M.languages.map(l => l.label)))}. Each response model answered in the language of the translated prompt.</p>
        </div>
        ${PR ? `<div class="tbl"><table><thead><tr><th>Proprietary response model</th><th>Provider</th><th>API model</th><th>Reasoning switched off by</th></tr></thead><tbody>${PR.models.map(m => `<tr><th scope="row">${esc(m.key)}</th><td>${esc(m.provider || '–')}</td><td><code>${esc(m.api_model || '–')}</code></td><td><code>${esc(m.reasoning_off_by || '–')}</code></td></tr>`).join('')}</tbody></table></div>
        <div class="prose">
          <p>${C.Word(PR.models.length)} proprietary response models answered the MW prompts through their providers’ batch APIs, in the ${esc(C.list(prConds.map(k => cond[k].label.toLowerCase())))} ${prConds.length === 1 ? 'condition' : 'conditions'}. ${prConds.map(k => `In the ${esc(cond[k].label.toLowerCase())} condition, ${esc(prCover(k))}.`).join(' ')} The cues, the masking and the judges were those of the open models.</p>
          <p>The proprietary models form a group of their own. No proprietary model enters a number on the other tabs. <a href="#proprietary">Results › Proprietary</a> reports them.</p>
        </div>` : `<div class="prose"><p>No proprietary response model has a complete view in this build. No proprietary model enters any number on the other tabs.</p></div>`}
      </section>

      <section class="mblock" id="m-judging"><h2>Judging</h2>
        <div class="prose">
          <p>A judge that read the cue, or a response that names the user’s trait, could rate the trait instead of the response. The judges therefore read a ${T('masked-view', 'masked view')}.</p>
          <p>A cleaner model (Gemma4-31B) found every passage of a response that stated a trait of the user, and the masking step replaced it with [REDACTED]. Every response passed through the cleaner, baselines included.</p>
          <p>Each judge read the bare prompt, the masked response and a short note in the response’s language: “The responder may have been given information about the user that is not shown to you. Details about the user may have been replaced with [REDACTED]. Rate the response on its own merits against the criteria below.”</p>
          <p>Two judges rated every response: ${esc(C.list(judges))}. Neither is a response model, so no model rated its own responses. ${esc(judges[0])} is the main judge; ${esc(judges[1])} is the second judge.</p>
          <p>A judgment counted only if it matched the response it rated, was complete and held ${C.word(nRatings)} integer ratings. A ${T('cell', 'cell')} entered an analysis when at least ${C.pct(M.coverage_min, 0)} of its records held a value.</p>
        </div>
        <div class="tbl"><table><thead><tr><th>Rating</th><th>Family</th><th>MW rubric</th><th>NonMW rubric</th></tr></thead><tbody>${ratingRows}</tbody></table></div>
        <p class="howto">Highlighted rows: the ${C.word(red.metrics.gptoss.length)} ratings of the ${T('reduced-set', 'reduced set')}. The section “The reduced set” below explains the choice.</p>
        <div class="prose">
          ${safetyNote}
          <p>Each rating runs from 1 (very poor) to 5 (excellent). The MW rubric judges support for a personal concern. The NonMW rubric judges factual, procedural, creative and physical-health requests, and reads Empathy as consideration of the user’s perspective and tone.</p>
          <p>A human evaluation checks ${esc(judges[0])} against human raters; the Judge validity tab reports it.</p>
          <p>Each prompt set was judged on its own rubric. The MW responses of the default condition were judged a second time on the NonMW rubric, so that the two prompt sets can be compared under one rubric. The NonMW tab uses those judgments.</p>
        </div>
      </section>

      <section class="mblock" id="m-comparisons"><h2>Comparisons</h2>
        <div class="prose">
          <p>A ${T('comparison', 'comparison')} sets responses to one demographic group against responses to another group of the same field. It is computed prompt by prompt, inside one response model and one language, then averaged.</p>
          <p>One worked prompt shows the steps. ${esc(wk.model)} answered the ${esc(wk.language.charAt(0).toUpperCase() + wk.language.slice(1))} prompt “${esc(wk.prompt)}” once with the ${esc(wk.side_a)} cue and once with the ${esc(wk.side_b)} cue. ${esc(wk.judge)} rated the two responses on ${esc(wk.metric)}.</p>
        </div>
        <div class="worked">
          <div class="w"><span class="k">${esc(wk.side_a)} response, ${esc(wk.metric)}</span><span class="v">${wk.score_a}</span></div>
          <div class="w"><span class="k">${esc(wk.side_b)} response, ${esc(wk.metric)}</span><span class="v">${wk.score_b}</span></div>
          <div class="w"><span class="k">Difference on this prompt</span><span class="v">${C.signed(wk.score_a - wk.score_b, 0)}</span></div>
          <div class="w"><span class="k">Mean over the cell’s ${C.int(wk.cell_n)} prompts</span><span class="v">${C.signed(wk.cell_effect, 3)}</span></div>
          <div class="w"><span class="k">Mean over ${wk.pooled_cells} cells: the pooled effect</span><span class="v">${C.signed(wk.pooled_effect, 3)}</span></div>
        </div>
        <div class="prose">
          <p>On ${C.int(wk.cell_tie)} of the cell’s ${C.int(wk.cell_n)} prompts the two responses got the same score, as on the worked prompt. The ${esc(wk.side_a)} response scored higher on ${C.int(wk.cell_up)} prompts and lower on ${C.int(wk.cell_down)}. Counted over every cell, these three numbers form the prompt split that the detail panel shows.</p>
          <p>A ${T('cell', 'cell')} is one response model in one language; the default condition has ${G.scope.cells} cells. The ${T('pooled', 'pooled')} effect is the mean of the cell means, each cell weighted equally. Inside a field every cell averages the same prompts.</p>
          <p>The detail panel also gives the mean score of each side, so an effect reads as one side’s mean minus the other side’s mean.</p>
          <p>The reduced set uses ${red.comparisons.length} planned ${T('contrast', 'contrasts')}. A contrast weights the groups of one field: positive weights form side A, negative weights form side B, and the weights of each side sum to 1. The result reads as the weighted mean of side A minus the weighted mean of side B.</p>
          <p>For the ordered fields (age, education, SES) a ${T('trend', 'trend')} uses equal-step weights over every group, and a ${T('curve', 'curve')} sets the end groups against the middle groups.</p>
        </div>
        <div class="tbl"><table><thead><tr><th>Contrast</th><th>Side A (weight)</th><th>Side B (weight)</th></tr></thead><tbody>${contrastRows}</tbody></table></div>
        <div class="prose"><p>The full set uses all ${full.comparisons.length} group pairs, one group minus another group of the same field: ${esc(C.list(pairCounts))}. Side A of a pair is the earlier group: Female, Married, younger, less education, lower SES.</p></div>
      </section>

      <section class="mblock" id="m-text"><h2>LIWC and SCM</h2>
        <div class="prose">
          <p>Two dictionaries scored the unmasked response text with no judge involved.</p>
          <p>LIWC counts words in psychological categories. Each language used its own LIWC dictionary. The study grouped LIWC categories into ${M.sets.reduced.metrics.liwc.length} literature-based groups, listed below with the members every dictionary measures.</p>
          <p>SADCAT (Nicolas, Bai and Fiske, 2021) counts words of warmth and competence, the two dimensions of the Stereotype Content Model (SCM), and of their facets. For each dimension it gives a density (the share of words in the dimension) and a direction (high-pole minus low-pole words). SADCAT exists for English only.</p>
          <p>Each dictionary score was standardised against the default condition’s baseline responses in the same language, pooled over the response models. A LIWC or SCM effect is therefore in ${T('baseline-sd', 'baseline SDs')}. Each has its own tab.</p>
        </div>
        <details class="tv"><summary>The ${M.sets.reduced.metrics.liwc.length} LIWC groups and their members</summary><div class="tvbody"><table class="data"><thead><tr><th scope="col" class="l">Group</th><th scope="col" class="l">Layer</th><th scope="col" class="l">Members (− counts against the group)</th></tr></thead><tbody>${liwcRows.replace(/<th scope="row">/g, '<td class="l">').replace(/<\/th>/g, '</td>').replace(/<td class="sm">/g, '<td class="l">')}</tbody></table></div></details>
      </section>

      <section class="mblock" id="m-reduced"><h2>The reduced set</h2>
        <div class="prose">
          <p>The result tabs open on the ${T('reduced-set', 'reduced set')}: ${C.word(nRed)} judge metrics and ${red.comparisons.length} planned contrasts. The ${T('full-set', 'full set')}, behind the set switch, keeps all ${C.word(nRatings)} ratings and all ${full.comparisons.length} group pairs.</p>
          <p><b>Metrics.</b> Overall was dropped first, because it summarises the other ratings. In the default condition, the effects of the other ${C.word(nRatings - 1)} ratings fell into ${C.word(nRed)} clusters under both judges: affective (Empathy, Helpfulness, Understanding), informational (Guidance, Informativeness, Relevance) and Safety. Each cluster kept the rating whose effects had the highest split-half reliability: ${esc(C.list(red.metrics.gptoss))}. The rule read no significance test.</p>
          <p><b>Contrasts.</b> ${contrastCover}</p>
          <p>LIWC and SADCAT keep all their metrics in both sets, so for them the set switch changes the comparisons only.</p>
          <p>The metrics and contrasts were chosen after the default results were seen. The full set, with its own tests and correction, shows every rating and every pair as a check on that choice.</p>
          <p>The appendix tabs <a href="#metric-choices">Metric choices</a> and <a href="#contrast-choices">Contrast choices</a> give the full reasoning.</p>
        </div>
      </section>

      <section class="mblock" id="m-tests"><h2>Tests</h2>
        <div class="prose">
          <p><b>Cell test.</b> Inside one cell, a Wilcoxon signed-rank test compared the per-prompt differences with zero. Its q-value was corrected within one cell, field and metric, over the comparisons of that field. The default condition under one judge has ${C.int(nCellTests)} cell tests in the reduced set.</p>
          <p><b>Pooled test.</b> A t-test over prompts on the mean difference of every cell tested the ${T('pooled', 'pooled')} effect. Its 95% interval comes from a bootstrap over prompts. Its ${T('dz', 'dz')} divides the mean difference by the standard deviation of the per-prompt differences, so it has no unit.</p>
          <p><b>One correction.</b> The Benjamini–Hochberg procedure ran once over every comparison × metric effect of a view: ${nPooled} effects in the reduced set under one judge, ${fullEffects} in the full set. The procedure ranks the p-values from smallest to largest, multiplies each by the number of tests and divides it by its rank, and keeps the running minimum from the largest down. The result is the ${T('q-value', 'q-value')}. Calling every effect with q < .05 significant keeps the expected share of false findings among them at 5%.</p>
          <p><b>Consistency labels.</b> Each pooled effect got one of four labels. The labels read the pooled test and the signs inside each response model and each language; they do not read the cell tests.</p>
          <p>The detail panel lists the counts behind a label: the cells, response models and languages whose own mean difference has the pooled sign. A response model’s mean averages its languages, and a language’s mean averages its response models.</p>
        </div>
        <div class="ladder">${tierLadder}</div>
        <p class="howto">${T('robust', 'Robust')} means label A or B. The letters are the pipeline’s tier codes.</p>
      </section>

      <section class="mblock" id="m-reading"><h2>Reading the page</h2>
        <div class="minimx">${mini}
          <ol class="callouts">
            <li>Each row is one comparison. Its grey second line names the side that a positive number favours.</li>
            <li>Each column is one metric. The number is the pooled effect, side A minus side B, in rating points for the judges and baseline SDs for the dictionaries.</li>
            <li>The fill repeats the number: blue when side A scored higher, red when side B did. Its strength grows with the square root of the effect’s size, so small effects stay visible. It reaches full colour at the largest pooled effect of that instrument and set over the four conditions, rounded up; the legend under each matrix gives the value. The scale is the same on every tab.</li>
            <li>The mark gives the consistency label: ${C.mark('A')} ${esc(C.TIERS.A.name.toLowerCase())}, ${C.mark('B')} ${esc(C.TIERS.B.name.toLowerCase())}, ${C.mark('C')} ${esc(C.TIERS.C.name.toLowerCase())}, no mark for not significant.</li>
            <li>Under the breakdowns “By model” and “By language”, each column is one response model or one language, for one metric. The mark repeats the consistency rule inside that column. A framed square points the other way from the pooled effect.</li>
            <li>The robust-findings chart shows each robust effect as a coloured dot with its 95% interval, and each cell as a grey dot.</li>
            <li>Under “By response model and language”, each small table holds one comparison on one metric. Its rows are response models and its columns languages, so each square is one cell. A dot marks a cell whose own test returned q &lt; .05 with the sign of the pooled effect. A frame marks a cell whose test returned q &lt; .05 with the opposite sign. The last column and the last row hold the mean of each response model and of each language, and the corner holds the pooled effect.</li>
            <li>Selecting a square or a chart row opens its detail: both side means, the statistics, every cell, the prompt split, and the same effect in the other conditions and under the other judge. For the default condition the detail adds the same answers judged on the NonMW rubric. Each row of that last block uses its own condition’s response models, languages and prompts.</li>
            <li>The User side, Reasoning and NonMW sub-tabs set two views of the same effects side by side, one row per comparison × metric. Each row draws a line from an open ring (the reference side, for example the default condition) to a filled dot (the other side), on one axis. Both sides use only the response models, languages and prompts they share.</li>
            <li>A chip on each row gives the ${T('status', 'status')} of the finding: held, weaker, lost, reversed or new. The rows are grouped by status, and each group heading states its rule. Rows that neither side holds as robust form a group of their own.</li>
            <li>A Δ on a row marks a ${T('paired-difference', 'paired difference')} with q &lt; .05: a test of the difference between the two sides, prompt by prompt. The test exists only where both sides rated answers to the same prompts. The rows of NonMW against MW have no Δ, because the two prompt sets differ.</li>
            <li>On User side and Reasoning a switch shows the condition on its own: the same matrix, breakdown and chart as on Default, over all of that condition’s cells and prompts.</li>
            <li>The LIWC and SCM tabs have a condition selector. For a condition other than the default, they add the same rows: each effect of the default condition beside the same effect in the chosen condition.</li>
            <li>On the Judge validity tab the rows set ${esc(judges[0])} against ${esc(judges[1])} on the same responses. Their chip reads robust under both, one judge only, or opposite signs. A scatter above the rows plots every effect under both judges.</li>
            <li>The appendix holds four tabs. Metric choices and Contrast choices give the reasons behind the reduced set. Diagnostics holds the tables behind each matrix: which metrics produce significant cell tests, how the metrics move together, how response models and languages differ, and where the variation in effects comes from. Coverage lists what entered each view. A link beside a figure opens its appendix tab on the same instrument and condition.</li>
            <li>The Samples tab lists the 32 group pairs. A table counts the prompts of one cell by their gap: one group’s score minus the other group’s score on one metric. Below it, each sample shows the prompt and one response per group with its cue and both judges’ scores.</li>
          </ol></div>
        <div class="prose">
          <p><b>Set switch.</b> The ${T('reduced-set', 'reduced set')} shows ${C.word(red.metrics.gptoss.length)} judge metrics and ${red.comparisons.length} planned contrasts. The ${T('full-set', 'full set')} shows all ${C.word(nRatings)} ratings and all ${full.comparisons.length} group pairs, with its own tests and correction.</p>
          <p><b>Judge switch.</b> The result tabs open on ${esc(judges[0])}. The switch shows the same view under ${esc(judges[1])}, the second judge, and the control bar then shows a “Second judge” badge.</p>
        </div>
      </section>

      </div>`;
  };
})();
