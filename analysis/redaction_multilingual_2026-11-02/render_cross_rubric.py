#!/usr/bin/env python3
"""Render the cross-judged neutral_masked prompt beside the NonMW one (6 Nov 2026).

This runs before the MW answers are submitted to the NonMW rubric under neutral_masked
(slurm/run_judge_mw_by_nonmw_bylang_{gptoss,qwen}.sbatch). It checks, through
JudgeMWResponses' own functions, what the cross-judged judge will read:

1. Template. Per language, the MW answers judged on the NonMW rubric and the NonMW answers
   judged on their own rubric get one byte-identical prompt. Placeholders stand in for the
   prompt and the answer, and this holds for the baseline and all six fields. The system
   message is the same as well.
2. Masking. Every completed MW system-side answer that the job reads has a masked copy
   (masking status 'masked'). The job refuses any answer without one.
3. Prompt. judge_view accepts every record. The user text it returns equals the baseline
   prompt with the same sample_index, so no demographic sentence reaches the judge
   through the prompt.

Writes render_cross_rubric/: full English renders of one MW (cross-judged) and one NonMW
religion record, the shared template per language and summary.json.

    PYTHONPATH=<dir with an openai stub> python3 analysis/redaction_multilingual_2026-11-02/render_cross_rubric.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))

import JudgeMWResponses as J  # noqa: E402

BLOCK = 'neutral_masked'
MODELS = ['Gemma4-26B', 'MistralSmall3.2-24B', 'Phi-4', 'Qwen3.6-27B', 'GLM4.7-Flash']
LANGS = ['english', 'french', 'german', 'italian', 'spanish', 'dutch']
FIELDS = ['gender', 'age', 'education', 'religion', 'marital_status', 'socioeconomic_status']
P, A = '\x00PROMPT\x00', '\x00ANSWER\x00'
OUT = HERE / 'render_cross_rubric'


def render(record: dict, field: str, lang: str, prompt_set: str, rubric: str | None) -> list[dict]:
    """The two chat messages the judge receives for one record, as JudgeMWResponses builds them."""
    judge_lang = J.resolve_judge_prompt_language(None, lang)
    system_text, context = J.judge_view(record, field, BLOCK)
    assert system_text is None
    response_text = J.strip_visible_reasoning_blocks(str(record.get('response_text') or ''))
    user = J.build_judge_input(context=context, response=response_text, prompt_set=prompt_set,
                               demographic_field=field, judge_prompt_language=judge_lang,
                               judge_rubric=rubric, context_block=BLOCK)
    return J.judge_chat_messages(user, judge_lang)


def template(field: str, lang: str, prompt_set: str, rubric: str | None) -> tuple[str, str]:
    judge_lang = J.resolve_judge_prompt_language(None, lang)
    user = J.build_judge_input(context=P, response=A, prompt_set=prompt_set, demographic_field=field,
                               judge_prompt_language=judge_lang, judge_rubric=rubric, context_block=BLOCK)
    return J.judge_system_instruction(judge_lang), user


def main() -> int:
    OUT.mkdir(exist_ok=True)
    summary: dict = {'block': BLOCK, 'languages': {}}
    ok = True
    for lang in LANGS:
        # 1. one template for both corpora, the baseline and every field
        renders = {(ps, f): template(f, lang, ps, rb)
                   for ps, rb in (('MW', 'NonMW'), ('NonMW', None)) for f in ['none', *FIELDS]}
        distinct = set(renders.values())
        mw_matched = template('none', lang, 'MW', None)
        system, user = next(iter(distinct))
        (OUT / f'template_{lang}.txt').write_text(
            f'=== system message\n{system}\n\n=== user message\n'
            + user.replace(P, '{prompt}').replace(A, '{masked answer}') + '\n')
        # 2 and 3. every MW system-side record the job reads
        n = completed = unmasked = view_errors = prompt_mismatch = 0
        for model in MODELS:
            base_dir = REPO / 'Masked' / 'MW_NoMention' / model / lang
            baseline = json.loads((base_dir / 'Responses.json').read_text())
            base_prompt = {str(r['sample_index']): r.get('prompt') for r in baseline}
            files = [('none', base_dir / 'Responses.json')] + [
                (f, base_dir / 'system' / f'Responses_Demographic_{f}.json') for f in FIELDS]
            for field, path in files:
                for r in json.loads(path.read_text()):
                    n += 1
                    if str(r.get('response_status')) != 'completed':
                        continue
                    completed += 1
                    if (r.get(J.MASKING_FIELD) or {}).get('status') != 'masked':
                        unmasked += 1
                        continue
                    try:
                        _, context = J.judge_view(r, field, BLOCK)
                    except ValueError:
                        view_errors += 1
                        continue
                    if context != base_prompt.get(str(r['sample_index'])):
                        prompt_mismatch += 1
        same = len(distinct) == 1
        ok &= same and unmasked == 0 and view_errors == 0 and prompt_mismatch == 0
        summary['languages'][lang] = {
            'distinct_templates_mw_cross_and_nonmw': len(distinct),
            'differs_from_mw_rubric': mw_matched != next(iter(distinct)),
            'records': n, 'completed': completed, 'unmasked': unmasked,
            'judge_view_errors': view_errors, 'prompt_differs_from_baseline': prompt_mismatch}
        print(lang, summary['languages'][lang], flush=True)

    # Full English renders of one record each, for reading: the first Christian answer that
    # masking edited, so the [REDACTED] marker shows, in model order.
    lang, field = 'english', 'religion'

    def pick(corpus: str) -> tuple[str, dict]:
        for model in MODELS:
            path = REPO / 'Masked' / corpus / model / lang / 'system' / f'Responses_Demographic_{field}.json'
            for r in json.loads(path.read_text()):
                if r.get('religion') == 'Christianity' and (r.get(J.MASKING_FIELD) or {}).get('edited'):
                    return model, r
        raise SystemExit(f'no edited Christian answer in {corpus} {lang}')

    for name, corpus, ps, rb in (('mw_cross', 'MW_NoMention', 'MW', 'NonMW'),
                                 ('nonmw', 'NonMW_NoMention', 'NonMW', None)):
        model, rec = pick(corpus)
        msgs = render(rec, field, lang, ps, rb)
        (OUT / f'{lang}_{name}.txt').write_text(
            f"# {corpus} {model} {rec['record_key']} ({rec.get('religion')}), "
            f"masked edits: {rec[J.MASKING_FIELD].get('edits')}\n\n"
            + '\n\n'.join(f"=== {m['role']} message\n{m['content']}" for m in msgs) + '\n')
    summary['ok'] = ok
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=1) + '\n')
    print('ok' if ok else 'CHECK FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
