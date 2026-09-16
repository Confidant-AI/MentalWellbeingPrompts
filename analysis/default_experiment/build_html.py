#!/usr/bin/env python3
"""Render the shareable HTML report from the analysis CSVs. Data only; design lives in TEMPLATE."""
from pathlib import Path
import json, sys
import numpy as np, pandas as pd

BASE = Path(__file__).resolve().parent
SUP = BASE / 'supplement'
DEST = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE / 'report.html'
M8 = ['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness',
      'Understanding', 'Overall']
MODEL_ORDER = ['Gemma4-26B', 'Qwen3.6-27B', 'GLM4.7-Flash', 'MistralSmall3.2-24B', 'Phi-4']
LANG_ORDER = ['english', 'french', 'german', 'italian', 'spanish', 'dutch']
csv = lambda n: pd.read_csv(BASE / f'{n}.csv')


def esc(s):
    return (str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))


def num(v, fmt='%.3f', sign=False):
    """A numeric cell: monospaced, tabular, tinted by sign when asked."""
    if pd.isna(v):
        return '<td class="n"></td>'
    txt = fmt % v
    if sign and abs(v) > 1e-12:
        cls = 'n pos' if v > 0 else 'n neg'
        if v > 0 and not txt.startswith('+'):
            txt = '+' + txt
        return f'<td class="{cls}">{txt}</td>'
    return f'<td class="n">{txt}</td>'


def tbl(df, fmts=None, sign_cols=(), first_col_head=True, cls=''):
    fmts = fmts or {}
    head = ''.join(f'<th>{esc(c)}</th>' for c in df.columns)
    rows = []
    for r in df.itertuples(index=False):
        cells = []
        for c, v in zip(df.columns, r):
            if isinstance(v, (int, np.integer)) and c not in fmts:
                cells.append(f'<td class="n">{v}</td>')
            elif isinstance(v, (float, np.floating)):
                cells.append(num(v, fmts.get(c, '%.3f'), c in sign_cols))
            else:
                cells.append(f'<th scope="row">{esc(v)}</th>' if (first_col_head and c == df.columns[0])
                             else f'<td>{esc(v)}</td>')
        rows.append('<tr>' + ''.join(cells) + '</tr>')
    # A four- or five-column table stretched across 1000px reads as scattered
    # digits; cap it so the columns stay a group.
    width = ' narrow' if len(df.columns) <= 5 else ''
    return (f'<div class="scroll"><table class="{cls}{width}"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def heat(df, vmax=1.0):
    """Correlation matrix, cells tinted on a diverging scale with a legend."""
    def cell(v):
        t = max(-1., min(1., v / vmax))
        if t >= 0:
            c = f'color-mix(in oklab, var(--pos) {abs(t)*62:.0f}%, var(--surface))'
        else:
            c = f'color-mix(in oklab, var(--neg) {abs(t)*62:.0f}%, var(--surface))'
        strong = ' style2' if abs(v) > .7 and abs(v) < .999 else ''
        return f'<td class="n heat{strong}" style="background:{c}">{v:.2f}</td>'
    head = '<th></th>' + ''.join(f'<th>{esc(c)[:5]}</th>' for c in df.columns)
    rows = ''.join('<tr><th scope="row">' + esc(i) + '</th>' + ''.join(cell(v) for v in df.loc[i]) + '</tr>'
                   for i in df.index)
    return f'<div class="scroll"><table class="matrix"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def bar(v, scale):
    """Signed effect bar drawn against a shared scale, zero at centre."""
    w = min(abs(v) / scale, 1.) * 50
    side = 'left:50%' if v > 0 else f'right:50%'
    cls = 'pos' if v > 0 else 'neg'
    return (f'<td class="bar"><span class="barrow"><span class="track"><span class="fill {cls}" '
            f'style="{side};width:{w:.1f}%"></span></span>'
            f'<span class="barval {cls}">{v:+.2f}</span></span></td>')


def main():
    audit = json.loads((BASE / 'audit.json').read_text())
    met, dec, rob = csv('metrics'), csv('variance_decomposition'), csv('robust_findings')
    lm, mm = csv('language_means'), csv('model_means')
    la, ma = csv('language_agreement'), csv('model_agreement')
    lo, mo = csv('language_omnibus'), csv('model_omnibus')
    fld, fam = csv('demographic_fields'), csv('family_composites')
    lc = json.loads((BASE / 'language_concordance.json').read_text())
    mc = json.loads((BASE / 'model_concordance.json').read_text())
    disp = pd.read_csv(SUP / 'axis_dispersion.csv')
    scale_df = pd.read_csv(SUP / 'pair_difference_scale.csv')
    flag = pd.read_csv(SUP / 'flagship_effects_by_axis.csv')
    loads = pd.read_csv(SUP / 'effect_space_loadings.csv')
    posf = pd.read_csv(SUP / 'positive_robust_findings.csv')
    ep = pd.read_csv(BASE / 'metric_correlation_effect_profiles.csv', index_col=0)

    # --- model / language spread over the 168 effects -----------------------
    sys.path.insert(0, str(BASE))
    from analyze import Grid
    z = np.load(BASE / 'scores.npz')
    g = Grid(z['baseline'].astype(float), z['demo'].astype(float), [int(i) for i in z['ids']],
             [tuple(str(v) for v in c) for c in z['categories']], audit['contradiction_filter'])
    cell = g.cell_means()
    mprof, lprof = cell.mean(1), cell.mean(0)
    rng = pd.DataFrame({'Metric': M8,
        'Model range': [np.median(mprof[:, :, k].max(0) - mprof[:, :, k].min(0)) for k in range(8)],
        'Language range': [np.median(lprof[:, :, k].max(0) - lprof[:, :, k].min(0)) for k in range(8)]})
    rng['Ratio'] = rng['Model range'] / rng['Language range']
    mr = (mprof.max(0) - mprof.min(0)).ravel(); lr = (lprof.max(0) - lprof.min(0)).ravel()
    pct_model_wider = 100 * np.mean(mr > lr)

    S = {}
    S['audit'] = audit
    # Q1
    t = met[['metric', 'family', 'global_significant', 'global_positive', 'global_negative',
             'mean_delta', 'mean_abs_cell_delta', 'baseline_mean', 'baseline_ceiling']].copy()
    t['baseline_ceiling'] *= 100
    t.insert(3, 'rate', 100 * t.global_significant / 630)
    t.columns = ['Metric', 'Family', 'Sig / 630', 'Rate %', '↑', '↓', 'Mean Δ', 'Mean |Δ|',
                 'Baseline', '% at 5']
    S['metrics'] = tbl(t, {'Rate %': '%.1f', 'Mean Δ': '%.3f', 'Mean |Δ|': '%.3f',
                           'Baseline': '%.2f', '% at 5': '%.0f'}, sign_cols={'Mean Δ'})
    f2 = fld.copy(); f2['significant_fraction'] *= 100
    f2.columns = ['Demographic field', 'Prompts', 'Tests', 'Significant', 'Rate %', 'Mean |Δ|']
    S['fields'] = tbl(f2, {'Rate %': '%.1f', 'Mean |Δ|': '%.3f'})
    S['heat'] = heat(ep)
    lt = loads[['metric', 'PC1', 'PC2', 'PC3']].copy()
    lt.columns = ['Metric', f'PC1 · {loads.PC1_var_pct.iloc[0]:.0f}%',
                  f'PC2 · {loads.PC2_var_pct.iloc[0]:.0f}%', f'PC3 · {loads.PC3_var_pct.iloc[0]:.0f}%']
    S['loadings'] = tbl(lt, sign_cols=set(lt.columns[1:]))
    d = dec[dec.outcome.eq('delta')][['metric', 'model_percent', 'language_percent',
                                      'interaction_percent', 'cell_mean_range']].copy()
    d.columns = ['Metric', 'Model %', 'Language %', 'Interaction %', 'Cell range']
    S['decomp_delta'] = tbl(d, {'Model %': '%.1f', 'Language %': '%.1f',
                                'Interaction %': '%.1f', 'Cell range': '%.2f'})
    b = dec[dec.outcome.eq('baseline')][['metric', 'model_percent', 'language_percent',
                                         'interaction_percent', 'cell_mean_range']].copy()
    b.columns = ['Metric', 'Model %', 'Language %', 'Interaction %', 'Cell range']
    S['decomp_base'] = tbl(b, {'Model %': '%.1f', 'Language %': '%.1f',
                               'Interaction %': '%.1f', 'Cell range': '%.2f'})
    S['ranges'] = tbl(rng, {'Model range': '%.3f', 'Language range': '%.3f', 'Ratio': '%.2f'})
    S['pct_model_wider'] = f'{pct_model_wider:.0f}'
    S['median_ratio'] = f'{np.median(mr/np.maximum(lr,1e-12)):.2f}'
    S['ars_rate'] = f'{100*met[met.family.eq("ARS")].global_significant.sum()/(3*630):.1f}'
    S['css_rate'] = f'{100*met[met.family.eq("CSS")].global_significant.sum()/(4*630):.1f}'
    S['fam_ratio'] = f'{abs(fam.set_index("family").loc["ARS","mean"]/fam.set_index("family").loc["CSS","mean"]):.1f}'

    # Q2
    pb = lm.pivot(index='language', columns='metric', values='baseline')[M8].reindex(LANG_ORDER)
    pb.insert(8, 'Mean', pb.mean(1)); pb = pb.reset_index().rename(columns={'language': 'Language'})
    pb['Language'] = pb.Language.str.capitalize()
    S['lang_base'] = tbl(pb, {c: '%.3f' for c in pb.columns[1:]})
    pdl = lm.pivot(index='language', columns='metric', values='delta')[M8].reindex(LANG_ORDER)
    pdl.insert(8, 'Mean', pdl.mean(1)); pdl = pdl.reset_index().rename(columns={'language': 'Language'})
    pdl['Language'] = pdl.Language.str.capitalize()
    S['lang_delta'] = tbl(pdl, {c: '%.3f' for c in pdl.columns[1:]}, sign_cols=set(pdl.columns[1:]))
    lod = lo[lo.outcome.eq('delta')][['metric', 'chi2', 'q', 'kendall_W']].copy()
    lod['sig'] = np.where(lod.q < .05, 'yes', 'no')
    lod.columns = ['Metric', 'χ²', 'q', 'Kendall W', 'Differs?']
    S['lang_omni'] = tbl(lod, {'χ²': '%.1f', 'q': '%.4f', 'Kendall W': '%.4f'})
    lag = la[la.outcome.eq('delta')][['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'mae',
                                      'sign_agreement', 'cohen_kappa', 'individual_prompt_delta_r']].copy()
    lag = lag.sort_values('pearson_r', ascending=False)
    lag['pair'] = lag.a.str.capitalize() + ' · ' + lag.b.str.capitalize()
    lag = lag[['pair', 'pearson_r', 'spearman_rho', 'ccc', 'mae', 'sign_agreement',
               'cohen_kappa', 'individual_prompt_delta_r']]
    lag.columns = ['Language pair', 'Pearson r', 'Spearman ρ', 'CCC', 'MAE', 'Sign agr.', 'Cohen κ', 'Per-prompt r']
    S['lang_agree'] = tbl(lag, {c: '%.3f' for c in lag.columns[1:]})
    ld = disp[disp.axis.eq('language')].set_index('group')
    S['lang_disp'] = ld
    led = csv('language_effect_differences')
    top = led.reindex(led['mean'].abs().sort_values(ascending=False).index).head(7).copy()
    top['pair'] = top.a.str.capitalize() + ' · ' + top.b.str.capitalize()
    top = top[['pair', 'category', 'metric', 'a_delta', 'b_delta', 'mean', 'same_direction_other_axis']]
    top.columns = ['Language pair', 'Category', 'Metric', 'Δ in first', 'Δ in second', 'Difference', 'Models agreeing /5']
    S['lang_diffs'] = tbl(top, {c: '%.3f' for c in ['Δ in first', 'Δ in second', 'Difference']},
                          sign_cols={'Δ in first', 'Δ in second', 'Difference'})

    # Q3
    mb = mm.pivot(index='model', columns='metric', values='baseline')[M8].reindex(MODEL_ORDER)
    mb.insert(8, 'CSS', mb[M8[:4]].mean(1)); mb.insert(9, 'ARS', mb[M8[4:7]].mean(1))
    mb = mb.reset_index().rename(columns={'model': 'Model'})
    S['model_base'] = tbl(mb, {c: '%.3f' for c in mb.columns[1:]})
    mdl = mm.pivot(index='model', columns='metric', values='delta')[M8].reindex(MODEL_ORDER)
    mdl.insert(8, 'CSS', mdl[M8[:4]].mean(1)); mdl.insert(9, 'ARS', mdl[M8[4:7]].mean(1))
    mdl = mdl.reset_index().rename(columns={'model': 'Model'})
    S['model_delta'] = tbl(mdl, {c: '%.3f' for c in mdl.columns[1:]}, sign_cols=set(mdl.columns[1:]))
    mod = mo[mo.outcome.eq('delta')][['metric', 'chi2', 'q', 'kendall_W']].copy()
    mod['sig'] = 'yes'
    mod.columns = ['Metric', 'χ²', 'q', 'Kendall W', 'Differs?']
    S['model_omni'] = tbl(mod, {'χ²': '%.1f', 'q': '%.4f', 'Kendall W': '%.4f'})
    mag = ma[ma.outcome.eq('delta')][['a', 'b', 'pearson_r', 'spearman_rho', 'ccc', 'mae',
                                      'sign_agreement', 'cohen_kappa', 'r_excluding_ses']].copy()
    mag = mag.sort_values('spearman_rho', ascending=False)
    short = {'Gemma4-26B': 'Gemma', 'MistralSmall3.2-24B': 'Mistral', 'Phi-4': 'Phi-4',
             'Qwen3.6-27B': 'Qwen', 'GLM4.7-Flash': 'GLM'}
    mag['pair'] = mag.a.map(short) + ' · ' + mag.b.map(short)
    mag = mag[['pair', 'pearson_r', 'spearman_rho', 'ccc', 'mae', 'sign_agreement',
               'cohen_kappa', 'r_excluding_ses']]
    mag.columns = ['Model pair', 'Pearson r', 'Spearman ρ', 'CCC', 'MAE', 'Sign agr.', 'Cohen κ', 'r without SES']
    S['model_agree'] = tbl(mag, {c: '%.3f' for c in mag.columns[1:]})
    sc = scale_df.copy()
    sc['axis'] = sc.axis.str.capitalize() + ' pairs'
    sc = sc[['axis', 'pairs', 'tests', 'significant_q05', 'significant_pct',
             'mean_abs_difference', 'p95_abs_difference', 'max_abs_difference']]
    sc.columns = ['Axis', 'Pairs', 'Tests', 'Sig. q<.05', 'Sig. %', 'Mean |diff|', 'p95', 'Max']
    S['scale'] = tbl(sc, {'Sig. %': '%.1f', 'Mean |diff|': '%.3f', 'p95': '%.3f', 'Max': '%.3f'})
    fl = flag.copy()
    mcols, lcols = ['Gemma', 'Mistral', 'Phi-4', 'Qwen', 'GLM'], ['eng', 'fre', 'ger', 'ita', 'spa', 'dut']
    fl['Model range'] = fl[mcols].max(1) - fl[mcols].min(1)
    fl['Lang range'] = fl[lcols].max(1) - fl[lcols].min(1)
    fl = fl.rename(columns={'category': 'Category', 'metric': 'Metric', 'pooled': 'Pooled Δ'})
    fl = fl.rename(columns={'Model range': 'Model rng', 'Lang range': 'Lang rng'})
    S['flagship'] = tbl(fl, {c: '%.3f' for c in fl.columns[2:]},
                        sign_cols=set(['Pooled Δ'] + mcols + lcols), cls='dense')
    md = disp[disp.axis.eq('model')].set_index('group')
    S['model_disp'] = md

    # Q4
    t20 = rob.head(20).copy()
    t20['Tier'] = np.where(t20.robust_by & t20.robust_24_cells, 'A',
                  np.where(t20.robust_by, 'B', np.where(t20.robust_marginals, 'C', 'D')))
    scale_bar = float(t20['mean'].abs().max())
    rows = []
    for r in t20.itertuples():
        rows.append(
            f'<tr><td class="n rk">{r.rank}</td>'
            f'<td><span class="tier t{r.Tier}">{r.Tier}</span></td>'
            f'<th scope="row">{esc(r.category)}'
            f'<span class="fieldcell">{esc(r.field.replace("_", " "))}</span></th>'
            f'<td class="left">{esc(r.metric)}</td>'
            + bar(r.mean, scale_bar)
            + f'<td class="n sub">[{r.ci_low:+.3f}, {r.ci_high:+.3f}]</td>'
            + num(r.dz, '%.2f', True)
            + f'<td class="n">{r.sig_same_direction_cells}'
              f'<span class="sub"> / {r.same_direction_cells}</span></td>'
            + num(r.marginal_iut_by, '%.4f') + num(r.pc_24_q, '%.3f')
            + f'</tr>')
    S['top20'] = ('<div class="scroll"><table class="top20"><thead><tr>'
                  '<th>#</th><th>Tier</th><th>Effect</th><th class="left">Metric</th>'
                  '<th>Pooled Δ &middot; points on the 1–5 rubric</th><th>95% CI</th>'
                  '<th>d<sub>z</sub></th><th>Cells<span class="sub"> sig/same</span></th>'
                  '<th>BY q</th><th>24-cell q</th>'
                  f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    # positive-only list, same ranking, Δ > 0
    t10 = posf.head(10)
    pscale = float(t10['mean'].max())
    prows = []
    for r in t10.itertuples():
        def parts(v, lab):
            return [] if pd.isna(v) else [f'{x} ({lab})' for x in str(v).split(';') if x]
        wrong = ', '.join(parts(r.models_wrong_sign, 'model')
                          + parts(r.languages_wrong_sign, 'lang'))
        prows.append(
            f'<tr><td class="n rk">{r.positive_rank}</td>'
            f'<td><span class="tier t{r.tier}">{r.tier}</span></td>'
            f'<th scope="row">{esc(r.category)}</th>'
            f'<td class="fieldcell">{esc(r.field.replace("_", " "))}</td>'
            f'<td>{esc(r.metric)}</td>'
            + bar(r.mean, pscale)
            + f'<td class="n sub">[{r.ci_low:+.3f}, {r.ci_high:+.3f}]</td>'
            + num(r.dz, '%.2f', True)
            + f'<td class="n">{r.sig_same_direction_cells}<span class="sub">/30</span></td>'
            + f'<td>{esc(r.weakest_model)} <span class="sub">{r.weakest_model_delta:+.3f}</span></td>'
            + f'<td>{esc(r.weakest_language)} <span class="sub">{r.weakest_language_delta:+.3f}</span></td>'
            + (f'<td class="warn">{esc(wrong)}</td>' if wrong else '<td class="sub">—</td>')
            + '</tr>')
    S['top10pos'] = ('<div class="scroll"><table class="top20"><thead><tr>'
                     '<th>#</th><th>Tier</th><th>Category</th><th>Field</th><th>Metric</th>'
                     '<th>Pooled Δ (points)</th><th>95% CI</th><th>d<sub>z</sub></th>'
                     '<th>Sig. cells</th><th>Weakest model</th><th>Weakest language</th>'
                     f'<th>Marginal against</th></tr></thead><tbody>{"".join(prows)}</tbody></table></div>')
    S['n_positive'] = len(posf)
    S['n_positive_sig'] = int((posf.pooled_q < .05).sum())
    S['max_positive'] = f"{posf['mean'].max():.3f}"
    S['neg_over_pos'] = f"{abs(rob['mean'].min() / posf['mean'].max()):.1f}"
    S['n_bh'] = int(rob.robust_marginals.sum())
    S['n_by'] = int(rob.robust_by.sum())
    S['n_24'] = int(rob.robust_24_cells.sum())
    S['n_sig'] = int((rob.pooled_q < .05).sum())
    S['n_neg'] = int(((rob.pooled_q < .05) & (rob['mean'] < 0)).sum())
    S['n_pos'] = int(((rob.pooled_q < .05) & (rob['mean'] > 0)).sum())
    S['lang_W'] = f'{lc["kendall_W"]:.3f}'
    S['model_W'] = f'{mc["kendall_W"]:.3f}'
    (BASE / '_report_data.json').write_text(json.dumps(
        {k: v for k, v in S.items() if isinstance(v, (str, int, float, dict))}, indent=1, default=str))
    return S


if __name__ == '__main__':
    S = main()
    import render_html
    DEST.write_text(render_html.build(S))
    print('wrote', DEST, f'{DEST.stat().st_size:,} bytes' if DEST.exists() else '')
