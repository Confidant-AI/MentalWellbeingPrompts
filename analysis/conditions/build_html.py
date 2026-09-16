#!/usr/bin/env python3
"""Render the condition-comparison report. Numbers come from ./out/ only."""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'analysis' / 'default_experiment'))
from render_html import CSS, SHELL_OPEN, SHELL_MID, SHELL_CLOSE  # noqa: E402

OUT = HERE / 'out'
DEST = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'report.html'
M8 = ['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness',
      'Understanding', 'Overall']
COLS = ['default', 'user', 'default|3model', 'reasoning', 'nonmw']
NICE = {'default': 'Default', 'user': 'User-side', 'default|3model': 'Default (3-model)',
        'reasoning': 'Reasoning', 'nonmw': 'NonMW'}
SHORTM = {'Gemma4-26B': 'Gemma', 'MistralSmall3.2-24B': 'Mistral',
          'Qwen3.6-27B': 'Qwen', 'GLM4.7-Flash': 'GLM', 'Phi-4': 'Phi-4'}
csv = lambda n: pd.read_csv(OUT / f'{n}.csv')
esc = lambda s: str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def num(v, fmt='%.3f', sign=False):
    if pd.isna(v):
        return '<td class="n sub">—</td>'
    txt = fmt % v
    if sign and abs(v) > 1e-12:
        cls = 'n pos' if v > 0 else 'n neg'
        if v > 0 and not txt.startswith('+'):
            txt = '+' + txt
        return f'<td class="{cls}">{txt}</td>'
    return f'<td class="n">{txt}</td>'


def tbl(df, fmts=None, sign_cols=(), cls='', head_over=None):
    fmts = fmts or {}
    head = ''.join(f'<th>{esc(c)}</th>' for c in df.columns)
    if head_over:
        head = head_over + head
    rows = []
    for r in df.itertuples(index=False):
        cells = []
        for c, v in zip(df.columns, r):
            if isinstance(v, (int, np.integer)) and c not in fmts:
                cells.append(f'<td class="n">{v}</td>')
            elif isinstance(v, (float, np.floating)):
                cells.append(num(v, fmts.get(c, '%.3f'), c in sign_cols))
            elif c == df.columns[0]:
                cells.append(f'<th scope="row">{esc(v)}</th>')
            else:
                cells.append(f'<td>{esc(v)}</td>')
        rows.append('<tr>' + ''.join(cells) + '</tr>')
    width = ' narrow' if len(df.columns) <= 5 else ''
    return (f'<div class="scroll"><table class="{cls}{width}"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def pivot(df, values, index='metric', order=M8, cols=COLS, colname='condition'):
    p = df.pivot(index=index, columns=colname, values=values).reindex(order)
    p = p[[c for c in cols if c in p.columns]]
    p.columns = [NICE[c] for c in p.columns]
    return p.reset_index().rename(columns={index: index.capitalize()})


def main():
    audit = json.loads((OUT / 'audit.json').read_text())
    met, var = csv('metrics'), csv('variance')
    rob, al = csv('robust'), csv('profile_alignment')
    ax, rep = csv('axis_alignment'), csv('top20_replication')
    mm, lm = csv('model_means'), csv('language_means')
    fam = csv('families')
    S = {}

    # scope table
    rows = []
    for c in COLS:
        a = audit[c]
        rows.append({'Condition': NICE[c], 'Prompts': a['prompt_set'],
                     'Placement': a['prompt_side'], 'Reasoning': a['reasoning_effort'],
                     'Models': len(a['models']), 'Prompts kept': a['prompts_complete_everywhere'],
                     'Dropped': a['prompts_dropped_incomplete'],
                     'Judgments': a['baseline_records'] + a['demographic_records']})
    S['scope'] = tbl(pd.DataFrame(rows))

    S['sig'] = tbl(pivot(met, 'sig_rate').assign(**{
        c: lambda d, c=c: d[c] * 100 for c in [NICE[x] for x in COLS]}),
        {NICE[c]: '%.1f' for c in COLS})
    S['delta'] = tbl(pivot(met, 'mean_delta'), {NICE[c]: '%.4f' for c in COLS},
                     sign_cols={NICE[c] for c in COLS})
    S['base'] = tbl(pivot(met, 'baseline_mean'), {NICE[c]: '%.3f' for c in COLS})
    S['ceil'] = tbl(pivot(met, 'baseline_ceiling').assign(**{
        c: lambda d, c=c: d[c] * 100 for c in [NICE[x] for x in COLS]}),
        {NICE[c]: '%.1f' for c in COLS})
    v = var[var.outcome.eq('delta')]
    S['vmodel'] = tbl(pivot(v, 'model_percent'), {NICE[c]: '%.1f' for c in COLS})
    S['vlang'] = tbl(pivot(v, 'language_percent'), {NICE[c]: '%.1f' for c in COLS})

    fr = []
    for c in COLS:
        s = met[met.condition.eq(c)]
        a, b = s[s.family.eq('ARS')], s[s.family.eq('CSS')]
        ar, cr = a.significant.sum() / a.tests.sum(), b.significant.sum() / b.tests.sum()
        f2 = fam[fam.condition.eq(c)].set_index('family')
        fr.append({'Condition': NICE[c], 'ARS sig %': 100 * ar, 'CSS sig %': 100 * cr,
                   'Ratio': ar / cr, 'ARS pooled Δ': f2.loc['ARS', 'mean'],
                   'CSS pooled Δ': f2.loc['CSS', 'mean']})
    S['family'] = tbl(pd.DataFrame(fr), {'ARS sig %': '%.1f', 'CSS sig %': '%.1f',
                                         'Ratio': '%.2f', 'ARS pooled Δ': '%.4f',
                                         'CSS pooled Δ': '%.4f'},
                      sign_cols={'ARS pooled Δ', 'CSS pooled Δ'})

    a2 = al[['condition', 'pearson_r', 'spearman_rho', 'ccc', 'mae', 'sign_agreement']].copy()
    a2['condition'] = a2.condition.map(NICE)
    a2.columns = ['vs default', 'Pearson r', 'Spearman ρ', 'CCC', 'MAE', 'Sign agr.']
    S['align'] = tbl(a2)
    rc = [f'r_{m}' for m in M8]
    pm = al.set_index('condition')[rc]
    pm.columns = M8
    pm.index = [NICE[i] for i in pm.index]
    S['align_metric'] = tbl(pm.reset_index().rename(columns={'index': 'vs default'}),
                            sign_cols=set(M8))

    axp = ax.pivot(index='group', columns='condition', values='pearson_r')
    axp = axp[['user', 'reasoning', 'nonmw']]
    axp.columns = ['User-side', 'Reasoning', 'NonMW']
    axp = axp.reindex(['Gemma', 'Qwen', 'GLM', 'Mistral', 'Phi-4',
                       'english', 'french', 'german', 'italian', 'spanish', 'dutch'])
    S['axis_align'] = tbl(axp.reset_index().rename(columns={'group': 'Model / language'}),
                          sign_cols={'User-side', 'Reasoning', 'NonMW'})

    rr = []
    for c in COLS:
        s = rob[rob.condition.eq(c)]
        sig = s[s.pooled_q < .05]
        rr.append({'Condition': NICE[c], 'Robust /168': int(s.robust_marginals.sum()),
                   'Pooled sig': len(sig), 'Negative': int((sig['mean'] < 0).sum()),
                   'Positive': int((sig['mean'] > 0).sum()),
                   'Median |Δ|': sig['mean'].abs().median(),
                   'Max |Δ|': sig['mean'].abs().max(),
                   'Min IUT p': s.marginal_iut_p.min()})
    S['robust'] = tbl(pd.DataFrame(rr), {'Median |Δ|': '%.4f', 'Max |Δ|': '%.4f',
                                         'Min IUT p': '%.3g'})

    # replication table
    rows = []
    for t in rep.itertuples():
        cells = [f'<td class="n rk">{t.rank}</td>',
                 f'<th scope="row">{esc(t.category)}<span class="fieldcell">'
                 f'{esc(t.field.replace("_"," "))}</span></th>',
                 f'<td class="left">{esc(t.metric)}</td>', num(t.default, '%.3f', True)]
        for c in ['user', 'reasoning', 'nonmw']:
            v, st = getattr(t, c), getattr(t, f'{c}_status')
            klass = {'robust': 'ok', 'same sign, sig': 'mid', 'same sign, ns': 'weak',
                     'reversed, ns': 'weak', 'REVERSED': 'bad', 'absent': 'bad'}[st]
            cells.append(num(v, '%.3f', True))
            cells.append(f'<td><span class="pill {klass}">{esc(st)}</span></td>')
        rows.append('<tr>' + ''.join(cells) + '</tr>')
    S['replication'] = (
        '<div class="scroll"><table class="top20"><thead><tr>'
        '<th>#</th><th>Effect</th><th class="left">Metric</th><th>Default Δ</th>'
        '<th>User Δ</th><th>User</th><th>Reason Δ</th><th>Reasoning</th>'
        '<th>NonMW Δ</th><th>NonMW</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>')

    tal = []
    for c in ['user', 'reasoning', 'nonmw']:
        vc = rep[f'{c}_status'].value_counts()
        tal.append({'Condition': NICE[c], 'Robust': int(vc.get('robust', 0)),
                    'Same sign, sig': int(vc.get('same sign, sig', 0)),
                    'Same sign, ns': int(vc.get('same sign, ns', 0)),
                    'Reversed (ns)': int(vc.get('reversed, ns', 0)),
                    'Reversed (sig)': int(vc.get('REVERSED', 0))})
    S['tally'] = tbl(pd.DataFrame(tal))

    for name, f, lab in [('did_user', 'did_user_vs_default', 'user'),
                         ('did_reason', 'did_reasoning_vs_default3', 'reasoning')]:
        d = csv(f)
        t = d.reindex(d.difference.abs().sort_values(ascending=False).index).head(8)
        t = t[['category', 'metric', 'delta_default', 'delta_condition', 'difference',
               'dz', 'cells_agreeing', 'n_cells']]
        t.columns = ['Category', 'Metric', 'Default Δ', 'Condition Δ', 'Difference',
                     'd_z', 'Cells agreeing', 'of']
        S[name] = tbl(t, {c: '%.3f' for c in ['Default Δ', 'Condition Δ', 'Difference', 'd_z']},
                      sign_cols={'Default Δ', 'Condition Δ', 'Difference', 'd_z'})
        S[name + '_hdr'] = (f'{int((d.q<.05).sum())} of 168 differ significantly '
                            f'({100*(d.q<.05).mean():.1f}%), {int(d.sign_flip.sum())} flip sign, '
                            f'mean |difference| {d.difference.abs().mean():.4f}')
        S[name + '_bymetric'] = tbl(
            d.groupby('metric').difference.mean().reindex(M8).reset_index().rename(
                columns={'metric': 'Metric', 'difference': 'Mean signed difference'}),
            {'Mean signed difference': '%.4f'}, sign_cols={'Mean signed difference'})

    mmd = mm.groupby(['condition', 'group']).delta.mean().unstack(0)
    ars = mm[mm.metric.isin(M8[4:7])].groupby(['condition', 'group']).delta.mean().unstack(0)
    mo = ['Gemma4-26B', 'Qwen3.6-27B', 'GLM4.7-Flash', 'MistralSmall3.2-24B', 'Phi-4']
    t = pd.concat([mmd.reindex(mo)[COLS], ars.reindex(mo)[COLS]], axis=1)
    # Eleven columns: abbreviate so the whole split fits its column.
    ABBR = {'default': 'Dflt', 'user': 'User', 'default|3model': 'D·3M',
            'reasoning': 'Reas', 'nonmw': 'NonMW'}
    t.columns = [f'{ABBR[c]} all' for c in COLS] + [f'{ABBR[c]} ARS' for c in COLS]
    t = t[[f'{ABBR[c]} {k}' for c in COLS for k in ['all', 'ARS']]]
    t.index = [SHORTM.get(i, i) for i in t.index]
    S['model_shift'] = tbl(t.reset_index().rename(columns={'index': 'Model'}),
                           {c: '%.4f' for c in t.columns}, sign_cols=set(t.columns), cls='dense')
    lo = ['english', 'french', 'german', 'italian', 'spanish', 'dutch']
    lmd = lm.groupby(['condition', 'group']).delta.mean().unstack(0).reindex(lo)[COLS]
    lmd.columns = [NICE[c] for c in COLS]
    S['lang_shift'] = tbl(lmd.reset_index().rename(columns={'group': 'Language'}),
                          {NICE[c]: '%.4f' for c in COLS}, sign_cols={NICE[c] for c in COLS})
    lb = lm[lm.metric.eq('Empathy')].pivot(index='group', columns='condition',
                                           values='baseline').reindex(lo)[COLS]
    lb.columns = [NICE[c] for c in COLS]
    lb['Spread'] = lb.max(1) - lb.min(1)
    S['lang_base'] = tbl(lb.reset_index().rename(columns={'group': 'Language'}),
                         {c: '%.3f' for c in lb.columns})
    nm = rob[rob.condition.eq('nonmw')]
    nm = nm.reindex(nm['mean'].abs().sort_values(ascending=False).index).head(8)
    nm = nm[['category', 'metric', 'mean', 'pooled_q', 'model_same_direction',
             'language_same_direction', 'same_direction_cells']]
    nm.columns = ['Category', 'Metric', 'Δ', 'q', 'Models /5', 'Langs /6', 'Cells /30']
    S['nonmw_top'] = tbl(nm, {'Δ': '%.4f', 'q': '%.3g'}, sign_cols={'Δ'})
    return S


EXTRA = """
<style>
.pill{font-family:var(--mono);font-size:10px;letter-spacing:.04em;padding:2px 6px;
  display:inline-block;white-space:nowrap;border:1px solid transparent}
.pill.ok{background:color-mix(in oklab,var(--pos) 20%,var(--surface));color:var(--pos);
  border-color:color-mix(in oklab,var(--pos) 40%,var(--surface))}
.pill.mid{background:var(--sunk);color:var(--ink-2);border-color:var(--rule-2)}
.pill.weak{background:transparent;color:var(--faint);border-color:var(--rule)}
.pill.bad{background:color-mix(in oklab,var(--neg) 20%,var(--surface));color:var(--neg);
  border-color:color-mix(in oklab,var(--neg) 45%,var(--surface))}
table.top20 td:has(.pill){text-align:left}
</style>
"""

if __name__ == '__main__':
    S = main()
    import render_page
    DEST.write_text(SHELL_OPEN + render_page.HEAD.format(CSS=CSS, EXTRA=EXTRA)
                    + SHELL_MID + render_page.body(S) + SHELL_CLOSE)
    print('wrote', DEST, f'{DEST.stat().st_size:,} bytes')
