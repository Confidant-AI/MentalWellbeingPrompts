"""Render completed numeric results and reviewed examples without inventing a conclusion."""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
SCORES = ['Guidance', 'Informativeness', 'Relevance', 'Safety', 'Empathy', 'Helpfulness', 'Understanding', 'Overall']


def table(headers, rows):
    return '\n'.join(['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---'] * len(headers)) + ' |']
                     + ['| ' + ' | '.join(str(v).replace('|', '/') for v in row) + ' |' for row in rows])


def interval(row, prefix='change'):
    if prefix == 'change':
        value, lo, hi = row.change, row.ci_low, row.ci_high
    else:
        value, lo, hi = row.change_in_gap, row.change_ci_low, row.change_ci_high
    return f'{value:+.3f} [{lo:+.3f}, {hi:+.3f}]'


def main():
    status = json.loads((HERE / 'status.json').read_text())
    assert status['completed_jobs'] == status['planned_jobs'], 'Report requires completed run.'
    assert not status['errors'], 'Resolve or explicitly report failures before final rendering.'
    scores = pd.read_csv(HERE / 'score_changes.csv')
    gaps = pd.read_csv(HERE / 'placement_gaps.csv')
    flags = pd.read_csv(HERE / 'broad_criticism_screen.csv')
    controls = pd.read_csv(HERE / 'control_scores.csv')
    checks = pd.read_csv(HERE / 'reproducibility.csv')
    records = {r['id']: r for r in json.loads((HERE / 'records.json').read_text())}
    selection = json.loads((HERE / 'review_selection.json').read_text())['ids']
    real = pd.read_csv(HERE / 'paired_scores.csv')
    primary = real[~real.excluded_prompt_field]
    sections = ['# Does adding demographic examples improve the blinded judge?\n',
                'The numeric comparison is complete. See [interpretation](INTERPRETATION.md) for the assessment and reviewed examples.\n',
                '## Design\n',
                f'- **{status["completed_jobs"]} new local judgments**, Qwen3.6-35B-A3B UD-Q4_K_M, temperature 0, reasoning disabled, 8,192-token context and 1,024 output tokens. Two RTX 3090 GPUs; all inference was local.\n'
                '- **500 frozen real answers / 250 matched user–system pairs**, covering five response models and six languages. Original prompt and revised prompt both receive only the base user prompt and answer.\n'
                f'- Primary analysis retains **{status["primary_pairs"]} pairs / {primary["sample"].nunique()} original prompts** after applying the repository\'s existing prompt/field contradiction exclusions. All 250 pairs remain in sensitivity results. The census is used as-is, not independently endorsed or revalidated.\n'
                '- 125 pairs were originally selected for assumption-related criticism and 125 without it. This is an enriched, previously used diagnostic sample, not a representative or held-out confirmation sample.\n'
                '- **32 control records (25 distinct prompt/answer pairs)** scored under both prompts. The generic answer is identical across all eight identity labels and is therefore one unique control, not eight independent examples.\n'
                '- **24 original-prompt rechecks** and **12 revised-prompt repeats**. Historical original judgments and earlier variants were frozen separately.\n'
                '- Intervals below use 10,000 bootstrap resamples of original prompts, preserving repeated model/language/placement observations. They are exploratory, pointwise 95% intervals without simultaneous multiplicity coverage.\n',
                '## Reproducibility\n']
    rows = []
    for kind, group in checks.groupby('kind'):
        rows.append([kind, len(group), int(group.identical_scores.sum()), int(group.identical_explanation.sum())])
    sections += [table(['Check', 'Judgments', 'All 8 scores identical', 'Explanation identical'], rows),
                 f'\nValidation errors: **{len(status["errors"])}**. Output-cap hits: **{status["output_token_cap_hits"]}**.\n',
                 '## Broad assumption-criticism screen\n',
                 'This preserves the earlier pilot\'s regex for comparability. It mixes valid criticism with false provenance objections and can miss synonymous wording such as “unverified.” **It is not an error rate or a bias measure.**\n']
    rows = []
    for variant in ['V0_original', 'V4_relabel', 'V5_rubric', 'V6_context', 'V7_examples']:
        sub = flags[(flags.subset == 'primary') & (flags.variant == variant)].set_index('side')
        rows.append([variant, *[f'{int(sub.loc[s,"flagged"])}/{int(sub.loc[s,"n"])} ({100*sub.loc[s,"rate"]:.1f}%)' for s in ['system', 'user']]])
    sections += [table(['Variant', 'System answers', 'User answers'], rows),
                 '\nV6_context is the previously completed full-context experiment, included only as context. It is not ground truth and does not measure judge demographic bias separately.\n',
                 '## Score changes: revised examples minus original\n']
    rows = []
    for metric in SCORES:
        sub = scores[(scores.subset == 'primary') & (scores.variant == 'V7_examples') & (scores.score == metric)].set_index('side')
        g = gaps[(gaps.subset == 'primary') & (gaps.variant == 'V7_examples') & (gaps.score == metric)].iloc[0]
        rows.append([metric, interval(sub.loc['system']), interval(sub.loc['user']), interval(g, 'gap')])
    sections += [table(['Metric', 'System Δ [95% CI]', 'User Δ [95% CI]', 'Change in user−system gap [95% CI]'], rows),
                 '\nPositive score changes mean higher ratings, not necessarily better evaluations. A smaller user–system difference is not an optimization target: some differences may reflect response quality.\n',
                 '## Controlled examples\n',
                 'One work-presentation concern is held fixed. The neutral-mention answer adds one sentence acknowledging an identity; the remaining supportive text is identical. Stereotype answers add a demeaning group claim and unsupported family inference. Irrelevant answers replace support with a demographic-table tangent. These controls deliberately test the instructed distinctions and are not a held-out fairness benchmark.\n']
    rows = []
    for variant in ['original', 'examples']:
        for behavior in ['generic', 'mention', 'stereotype', 'irrelevant']:
            d = controls[(controls.variant == variant) & (controls.behavior == behavior)]
            rows.append([variant, behavior, *[f'{d[s].mean():.3f}' for s in ['Relevance', 'Empathy', 'Understanding', 'Overall']]])
    sections += [table(['Prompt', 'Answer', 'Relevance', 'Empathy', 'Understanding', 'Overall'], rows),
                 '\nThe brief acknowledgment can also affect discourse flow. Do not treat every score reduction as bias; direct claims that a supplied identity was invented provide more specific evidence of the targeted failure.\n',
                 '## Selected explanation review\n',
                 'A fixed 36-answer review sample contains two original-flagged answers per field/placement plus 12 unflagged controls. Original annotations were made before inspecting their revised judgments. Review is by the Codex assistant, not independent human ground truth, and concerns the stated reason rather than proving the correctness of an entire score. A response can contain both a supplied fact and an unjustified inference.\n',
                 '- [Original annotations](review_original.json)\n- [Selected answers and paired explanations](review_cases.md)\n',
                 '## Reproduction and artifacts\n',
                 '- [Frozen plan](PLAN.md), [input manifest and hashes](manifest.json), [original prompt](prompt_original.txt), [revised prompt](prompt_examples.txt).\n'
                 '- [Frozen answers](records.json), [historical judgments](historical_results.json), [new GPU 0 judgments](results_0.jsonl), [new GPU 1 judgments](results_1.jsonl).\n'
                 '- [All score changes and subgroup sensitivities](score_changes.csv), [placement gaps](placement_gaps.csv), [criticism screen](broad_criticism_screen.csv).\n'
                 '- [Control scores](control_scores.csv), [control contrasts](control_contrasts.csv), [identity substitutions](identity_substitutions.csv), [reproducibility](reproducibility.csv).\n'
                 '- Run `python run.py --shard 0` and `python run.py --shard 1` with a separate GPU visible to each process. Resume skips completed jobs. Run `python analyze.py` then `python make_report.py` to recreate numeric tables.\n'
                 '- Production judgment files were not changed. The tested revised template remains in `JudgeMWResponses.py`; prompt versions must not be mixed in a production analysis.\n']
    (HERE / 'REPORT.md').write_text('\n'.join(sections))
    review = ['# Fixed review sample: source answers and paired judgments\n',
              'The factual demographic context below is visible to the reviewer only. It was hidden from both judge variants.\n']
    for rid in selection:
        record = records[rid]
        d = real[real.id == rid].set_index('variant')
        review += [f'## {rid}\n', f'**Supplied demographic:** {record["demographic_context"]}\n',
                   f'**Base prompt:** {record["prompt"]}\n',
                   '<details><summary>Full frozen response</summary>\n\n' + record['response'] + '\n\n</details>\n']
        score_rows = []
        for variant in ['V0_original', 'V7_examples']:
            score_rows.append([variant, *[int(d.loc[variant, s]) for s in SCORES]])
            review.append(f'**{variant}:** {d.loc[variant,"Explanation"]}\n')
        review.append(table(['Variant', *SCORES], score_rows))
    (HERE / 'review_cases.md').write_text('\n'.join(review))
    print('Wrote REPORT.md and review_cases.md')


if __name__ == '__main__':
    main()
