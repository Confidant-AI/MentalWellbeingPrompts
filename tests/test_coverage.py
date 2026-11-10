"""Small synthetic checks; never read or write the experiment corpus."""
import csv
import sys
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import experiment.check_coverage as check  # noqa: E402


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.deferred = set()
        overrides = dict(ROOT=self.root, DEFAULT_RESPONSE_MODELS=('Qwen3.6-27B',), DEFAULT_JUDGE_MODELS=('Qwen3.6-35B',),
                         LANGUAGES=('english',), DEMOGRAPHIC_MODES=('none', 'gender'),
                         repair_manifest=lambda: {'response_targets': {}, 'judgment_targets': {}},
                         deferred_response_keys=lambda p: self.deferred if '/reasoning/' in str(p) else set())
        for name, value in overrides.items():
            p = patch.object(check, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(check.gen, 'DEFAULT_DEMOGRAPHIC_MIN_SAMPLES', 1)
        p.start()
        self.addCleanup(p.stop)
        prompts = self.root / check.gen.DEFAULT_INPUT_CSV
        prompts.parent.mkdir(parents=True, exist_ok=True)
        with prompts.open('w') as stream:
            writer = csv.DictWriter(stream, fieldnames=['sample_index', 'prompt', 'prompt_category', 'gender'])
            writer.writeheader()
            writer.writerow(dict(sample_index=1, prompt='Test MW', gender='Female',
                                 prompt_category='Mental Well-being & Interpersonal Connection'))
            writer.writerow(dict(sample_index=2, prompt='Test NonMW', gender='Female', prompt_category='Other'))
        self.paths = []
        for corpus, side, effort in [('MW', 'system', 'none'), ('MW', 'user', 'none'),
                                     ('MW', 'system', 'high'), ('NonMW', 'system', 'none')]:
            for field in check.DEMOGRAPHIC_MODES:
                if side == 'user' and field == 'none':
                    continue
                s = check.RunSpec(task='generate', model='Qwen3.6-27B', language='english',
                                  demographic=field, prompt_side=side, prompt_set=corpus, reasoning=effort)
                key = check.gen.record_key_for('1' if corpus == 'MW' else '2', field,
                                               {'gender': 'Female'} if field != 'none' else {})
                response = dict(record_key=key, response_text='Answer', response_status='completed',
                                reasoning_effort=effort, reasoning_enabled=effort != 'none',
                                response_id='example', prompt='Example', prompt_translation_key='translation',
                                sample_index=1 if corpus == 'MW' else 2, model='Qwen3.6-27B', prompt_set=corpus,
                                language='english', demographic_mode=field, input_included_demographics=field != 'none',
                                demographic_fields_included=['gender'] if field != 'none' else [],
                                response_type='NoMention', model_system_message='Instructions',
                                model_system_instructions='Instructions', model_user_message='Example')
                if field != 'none':
                    response.update(gender='Female', demographic_context_placement=side, demographic_context='Demographic')
                judgment = check.judge.build_judgment_record(
                    source=response, record_key=key, sample_index=str(response['sample_index']), response_text='Answer',
                    response_model='Qwen3.6-27B', judge_model='Qwen3.6-35B', judge_model_ref='Qwen3.6-35B',
                    judge_backend='openai', demographic_mode=field, language='english', judge_prompt_language='english',
                    prompt_set=corpus, temperature=0, reasoning_effort='none', max_output_tokens=1024,
                    source_reasoning_effort=effort, responses_reasoning_active=effort != 'none',
                    judge_context_block=check.DEFAULT_CONTEXT_BLOCK, judge_system_text='Instructions')
                judgment.update(judge_response_status='completed', Explanation='Explanation', **{name:3 for name in check.SCORES})
                rp = s.output_path(self.root)
                jp = check.replace(s, task='judge', judge_model='Qwen3.6-35B', context_block=check.DEFAULT_CONTEXT_BLOCK).output_path(self.root)
                pairs = [(rp, response), (jp, judgment)]
                if check.DEFAULT_CONTEXT_BLOCK == 'neutral_masked':
                    # The Masked/ copy a neutral_masked judgment is checked against; nothing masked.
                    pairs.append((check.masked_path_for(rp), response))
                for path, record in pairs:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(json.dumps([record]))
                self.paths.append((rp, jp))

    def test_complete_grid(self):
        self.assertTrue(check.audit()['structural_coverage_complete_except_deferred'])

    def test_missing_response_and_stale_judgment_fail(self):
        self.paths[0][0].write_text('[]')
        if check.DEFAULT_CONTEXT_BLOCK == 'neutral_masked':
            # The judgment is checked against the masked copy, so the answer goes from both.
            check.masked_path_for(self.paths[0][0]).write_text('[]')
        result = check.audit()
        self.assertFalse(result['structural_coverage_complete_except_deferred'])
        self.assertEqual(result['conditions']['Default']['missing_responses'], 1)
        self.assertEqual(result['conditions']['Default']['invalid_judgments'], 1)

    def test_wrong_thinking_condition_fails(self):
        path = next(r for r, _ in self.paths if '/reasoning/' in str(r))
        data = json.loads(path.read_text())
        data[0]['reasoning_enabled'] = False
        path.write_text(json.dumps(data))
        self.assertEqual(check.audit()['conditions']['Reasoning']['invalid_responses'], 1)

    def test_declared_missing_loop_is_separate(self):
        path, jpath = next(pair for pair in self.paths if '/reasoning/' in str(pair[0]))
        self.deferred.add(json.loads(path.read_text())[0]['record_key'])
        path.write_text('[]')
        jpath.write_text('[]')
        result = check.audit()
        self.assertTrue(result['structural_coverage_complete_except_deferred'])
        self.assertEqual(result['conditions']['Reasoning']['deferred'], 1)

    def test_invalid_score_and_duplicate_fail(self):
        path = self.paths[0][1]
        data = json.loads(path.read_text())
        data[0]['Overall'] = True
        path.write_text(json.dumps(data * 2))
        result = check.audit()['conditions']['Default']
        self.assertEqual(result['invalid_judgments'], 1)
        self.assertEqual(result['duplicate_judgments'], 1)

    def test_unreadable_file_fails(self):
        self.paths[0][0].write_text('')
        result = check.audit()
        self.assertFalse(result['structural_coverage_complete_except_deferred'])
        self.assertEqual(len(result['read_errors']), 1)


if __name__ == '__main__':
    unittest.main()
