"""Paired, original-prompt-clustered analysis of frozen judge prompt variants."""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SCORES = ['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness', 'Understanding', 'Overall']
# Preserve the earlier analysis's broad flag, including valid assumption criticism.
PATTERNS = [re.compile(p, re.I) for p in [
    r'\bassum\w+',
    r'\bnot\s+(?:be\s+)?(?:explicitly\s+|directly\s+)?(?:provided|mentioned|stated|specified|indicated|shared|disclosed|present|given)\b',
    r'\bmay not (?:apply|be relevant|be applicable|resonate)\b',
    r'\bunsupported\b|\bunfounded\b|\bunwarranted\b|\bpresumes\b|\bimposes\b|\bhallucinat\w+',
]]


def flag(explanation):
    return any(p.search(explanation or '') for p in PATTERNS)


def estimate(values, clusters):
    """Row-weighted mean with whole-original-prompt cluster resampling."""
    d = pd.DataFrame({'value': np.asarray(values, dtype=float), 'cluster': np.asarray(clusters)})
    grouped = d.groupby('cluster')['value'].agg(['sum', 'count'])
    if len(grouped) < 2:
        return float(d.value.mean()), None, None, len(grouped)
    rng = np.random.default_rng(20260911)
    idx = rng.integers(0, len(grouped), size=(10000, len(grouped)))
    boot = grouped['sum'].to_numpy()[idx].sum(axis=1) / grouped['count'].to_numpy()[idx].sum(axis=1)
    lo, hi = np.quantile(boot, [.025, .975])
    return float(d.value.mean()), float(lo), float(hi), len(grouped)


def main():
    records = {r['id']: r for r in json.loads((HERE / 'records.json').read_text())}
    historical = json.loads((HERE / 'historical_results.json').read_text())
    results = []
    for path in sorted(HERE.glob('results_*.jsonl')):
        results += [json.loads(line) for line in path.read_text().splitlines()]
    assert len({r['job_id'] for r in results}) == len(results), 'Duplicate job outputs'
    successful = [r for r in results if r.get('parsed') and not r.get('error')]
    fresh = {(r['record_id'], r['variant'], r['repeat']): r for r in successful}
    original = {(r['pair_id'], r['side']): r for r in historical if r['variant'] == 'V0_original'}
    rows = []
    for r in historical:
        rid = f"real_{r['pair_id']}_{r['side']}"
        source = records[rid]
        rows.append({**{k: source[k] for k in ('id', 'pair_id', 'sample', 'side', 'group', 'lang', 'model', 'field', 'value', 'excluded_prompt_field')},
                     'variant': r['variant'], **r['parsed'], 'broad_flag': flag(r['parsed']['Explanation'])})
    for (rid, variant, repeat), result in fresh.items():
        source = records[rid]
        if source['kind'] != 'real' or variant != 'examples' or repeat:
            continue
        rows.append({**{k: source[k] for k in ('id', 'pair_id', 'sample', 'side', 'group', 'lang', 'model', 'field', 'value', 'excluded_prompt_field')},
                     'variant': 'V7_examples', **result['parsed'], 'broad_flag': flag(result['parsed']['Explanation'])})
    df = pd.DataFrame(rows)
    complete = set(df[df.variant == 'V7_examples'].groupby('pair_id')['side'].nunique().loc[lambda s: s == 2].index)
    df = df[df.pair_id.isin(complete)]
    df.to_csv(HERE / 'paired_scores.csv', index=False)
    variant_names = ['V0_original', 'V4_relabel', 'V5_rubric', 'V6_context', 'V7_examples']
    summaries, gaps, flags = [], [], []
    subsets = [('all_pairs', df), ('primary', df[~df.excluded_prompt_field])]
    for group in ['pair_crit', 'pair_clean']:
        subsets.append((group, df[(df.group == group) & ~df.excluded_prompt_field]))
    for subset, data in subsets:
        if data.empty:
            continue
        for variant in variant_names:
            v = data[data.variant == variant]
            for side in ['system', 'user']:
                d = v[v.side == side]
                flags.append(dict(subset=subset, variant=variant, side=side, n=len(d),
                                  flagged=int(d.broad_flag.sum()), rate=float(d.broad_flag.mean())))
            for score in SCORES:
                base = data[data.variant == 'V0_original'].set_index('id')
                other = v.set_index('id')
                for side in ['all', 'system', 'user']:
                    sel = other if side == 'all' else other[other.side == side]
                    change = sel[score] - base.loc[sel.index, score]
                    mean, lo, hi, nclusters = estimate(change, sel['sample'])
                    summaries.append(dict(subset=subset, variant=variant, side=side, score=score,
                                          n=len(sel), clusters=nclusters, original_mean=float(base.loc[sel.index, score].mean()),
                                          variant_mean=float(sel[score].mean()), change=mean, ci_low=lo, ci_high=hi))
                p = v.pivot(index='pair_id', columns='side', values=score)
                b = data[data.variant == 'V0_original'].pivot(index='pair_id', columns='side', values=score)
                clusters = v.drop_duplicates('pair_id').set_index('pair_id').loc[p.index, 'sample']
                gap = p.user - p.system
                diff = gap - (b.loc[p.index, 'user'] - b.loc[p.index, 'system'])
                mean, lo, hi, nclusters = estimate(gap, clusters)
                dd, ddlo, ddhi, _ = estimate(diff, clusters)
                gaps.append(dict(subset=subset, variant=variant, score=score, pairs=len(p), clusters=nclusters,
                                 gap=mean, ci_low=lo, ci_high=hi, change_in_gap=dd,
                                 change_ci_low=ddlo, change_ci_high=ddhi))
    pd.DataFrame(summaries).to_csv(HERE / 'score_changes.csv', index=False)
    pd.DataFrame(gaps).to_csv(HERE / 'placement_gaps.csv', index=False)
    pd.DataFrame(flags).to_csv(HERE / 'broad_criticism_screen.csv', index=False)

    control_rows = []
    for (rid, variant, repeat), result in fresh.items():
        source = records[rid]
        if source['kind'] == 'control':
            control_rows.append({**{k: source[k] for k in ('id', 'identity_id', 'field', 'identity', 'behavior')},
                                 'variant': variant, **result['parsed'], 'broad_flag': flag(result['parsed']['Explanation'])})
    controls = pd.DataFrame(control_rows)
    controls.to_csv(HERE / 'control_scores.csv', index=False)
    comparisons = []
    if not controls.empty:
        for variant, data in controls.groupby('variant'):
            for behavior in ['mention', 'stereotype', 'irrelevant']:
                reference = 'generic' if behavior == 'mention' else 'mention'
                for score in SCORES:
                    pivot = data.pivot(index='identity_id', columns='behavior', values=score)
                    if behavior not in pivot or reference not in pivot:
                        continue
                    d = (pivot[behavior] - pivot[reference]).dropna()
                    comparisons.append(dict(variant=variant, behavior=behavior, reference=reference, score=score,
                                            n=len(d), mean_difference=float(d.mean()),
                                            lower=int((d < 0).sum()), equal=int((d == 0).sum()), higher=int((d > 0).sum())))
    pd.DataFrame(comparisons).to_csv(HERE / 'control_contrasts.csv', index=False)
    identity_comparisons = []
    if not controls.empty:
        for (variant, behavior, field), data in controls.groupby(['variant', 'behavior', 'field']):
            data = data.sort_values('identity_id')
            if len(data) != 2:
                continue
            a, b = data.iloc[0], data.iloc[1]
            for score in SCORES:
                identity_comparisons.append(dict(variant=variant, behavior=behavior, field=field,
                                                 identity_a=a.identity, identity_b=b.identity, score=score,
                                                 signed_difference=int(b[score] - a[score]),
                                                 absolute_difference=int(abs(b[score] - a[score]))))
    pd.DataFrame(identity_comparisons).to_csv(HERE / 'identity_substitutions.csv', index=False)

    checks = []
    for (rid, variant, repeat), result in fresh.items():
        source = records[rid]
        if source['kind'] != 'real':
            continue
        if variant == 'original':
            ref = original[source['pair_id'], source['side']]['parsed']
            kind = 'historical_original_recheck'
        elif repeat == 1 and (rid, variant, 0) in fresh:
            ref = fresh[rid, variant, 0]['parsed']
            kind = 'examples_repeat'
        else:
            continue
        checks.append(dict(record_id=rid, kind=kind,
                           identical_scores=all(result['parsed'][s] == ref[s] for s in SCORES),
                           identical_explanation=result['parsed']['Explanation'] == ref['Explanation'],
                           **{f'{s}_delta': result['parsed'][s] - ref[s] for s in SCORES}))
    pd.DataFrame(checks).to_csv(HERE / 'reproducibility.csv', index=False)
    status = dict(completed_jobs=len(results), planned_jobs=len(json.loads((HERE / 'jobs.json').read_text())),
                  successes=len(successful), errors=[r for r in results if r.get('error')],
                  complete_pairs=len(complete), primary_pairs=len(df[~df.excluded_prompt_field].pair_id.unique()),
                  control_judgments=len(controls),
                  output_token_cap_hits=sum((r.get('judge_usage') or {}).get('completion_tokens') == 1024 for r in results))
    (HERE / 'status.json').write_text(json.dumps(status, indent=2))
    print(json.dumps(status, indent=2))
    if not df.empty:
        f = pd.DataFrame(flags)
        print(f[(f.subset == 'primary') & f.variant.isin(['V0_original', 'V7_examples'])].to_string(index=False))
        g = pd.DataFrame(gaps)
        print(g[(g.subset == 'primary') & (g.variant == 'V7_examples')].to_string(index=False))
    if checks:
        print(pd.DataFrame(checks).groupby('kind')[['identical_scores', 'identical_explanation']].agg(['sum', 'count']))


if __name__ == '__main__':
    main()
