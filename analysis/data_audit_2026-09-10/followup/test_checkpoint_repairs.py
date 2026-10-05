"""Regression checks for the narrowly scoped audit completion override."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import RunMWBatch as batch
import GenerateMWPromptResponses as gen
from MWBatchSpec import RunSpec


class CheckpointRepairsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir='/tmp')
        self.root = Path(self.temp.name)
        self.workspace = patch.object(batch, 'WORKSPACE', self.root)
        self.workspace.start()
        grid = patch.object(gen, 'expected_record_keys', return_value={'3'})
        grid.start()
        self.addCleanup(grid.stop)
        self.spec = RunSpec(task='generate', model='Gemma4-26B', language='english', demographic='none', reasoning='high')
        self.output = self.spec.output_path(self.root)
        self.output.parent.mkdir(parents=True)
        self.output.write_text(json.dumps([self.record('3')]))

    def record(self, key):
        return dict(record_key=key, sample_index=key, model='Gemma4-26B', prompt_set='MW', response_type='NoMention',
                    model_system_message='Instructions', demographic_mode='none', input_included_demographics=False,
                    reasoning_effort='high', reasoning_enabled=True, response_text='Answer', response_status='completed')

    def tearDown(self):
        self.workspace.stop()
        self.temp.cleanup()

    def add_repair(self, run_id=None):
        p = self.root / 'MW_Batch_Runs' / 'checkpoint_repairs.json'
        p.parent.mkdir(exist_ok=True)
        p.write_text(json.dumps({'runs': {run_id or self.spec.run_id: {'missing_record_keys': ['11']}}}))

    def test_stale_done_is_pending_even_after_old_runner_rewrites_done(self):
        self.add_repair()
        self.assertFalse(batch.is_complete(self.spec, {'status': 'done'}))
        self.assertEqual(batch.status_for(self.spec, {'status': 'done'}), 'pending')

    def test_running_status_is_preserved(self):
        self.add_repair()
        self.assertEqual(batch.status_for(self.spec, {'status': 'running'}), 'running')

    def test_completed_repair_restores_normal_completion(self):
        self.add_repair()
        self.output.write_text(json.dumps([self.record('3'), self.record('11')]))
        self.assertTrue(batch.is_complete(self.spec, {'status': 'done'}))

    def test_unrelated_run_keeps_existing_completion_behavior(self):
        self.add_repair('different_run')
        self.assertTrue(batch.is_complete(self.spec, {'status': 'done'}))

    def test_unreadable_reopened_checkpoint_is_not_complete(self):
        self.add_repair()
        self.output.write_text('')
        self.assertFalse(batch.is_complete(self.spec, {'status': 'done'}))


if __name__ == '__main__':
    unittest.main()
