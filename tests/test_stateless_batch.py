"""Offline coverage of experiment.run_grid's output-based scheduling: no run state, only files."""
import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from argparse import Namespace
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import experiment.generate as G
import experiment.judge as J
import experiment.records as repairs
import experiment.run_grid as R
from experiment.grid_spec import RunSpec
from experiment.prompt_sets import MW_CATEGORY
from judge_fixtures import PAYLOAD, source_record

REPO = Path(__file__).resolve().parents[1]


def scored(source, prompt_language="english"):
    record = J.build_judgment_record(
        source=source, record_key=str(source.get("record_key") or source["sample_index"]),
        sample_index=str(source["sample_index"]), response_text=source["response_text"],
        response_model="Gemma4-26B", judge_model="GPT-OSS-120B", judge_model_ref="test",
        judge_backend="llamacpp", demographic_mode="none", language="english",
        judge_prompt_language=prompt_language, prompt_set="MW", temperature=0,
        reasoning_effort="none", max_output_tokens=1024, source_reasoning_effort="none",
        responses_reasoning_active=False, judge_context_block="conversation",
        judge_system_text=source["model_system_message"],
    )
    record.update(PAYLOAD)
    return record


class StatelessBatch(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.stack.enter_context(patch.object(R, "WORKSPACE", self.root))
        self.stack.enter_context(patch.object(repairs, "WORKSPACE", self.root))
        self.stack.enter_context(patch.object(repairs, "MANIFEST", self.root / "data/record_overrides.json"))
        self.stack.enter_context(patch.object(repairs, "ESCALATION_DIR", self.root / "data/escalations"))
        self.stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.clear_caches()
        self.addCleanup(self.clear_caches)
        self.csv = self.root / G.DEFAULT_INPUT_CSV
        self.write_csv(self.csv, [dict(sample_index=str(i), prompt=f"Prompt {i}",
                                    prompt_category=MW_CATEGORY, gender="Female") for i in (1, 2, 3)])
        self.spec = RunSpec(task="generate", model="Gemma4-26B", language="english",
                            demographic="none", response_type="Mention")
        self.log_dir = self.root / "slurm/logs/runs"

    @staticmethod
    def clear_caches():
        R.planning_rows.cache_clear()
        repairs.repair_manifest.cache_clear()
        repairs._escalation_cache.clear()

    @staticmethod
    def write_csv(path, rows):
        fields = list(dict.fromkeys(key for row in rows for key in row))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    @staticmethod
    def write_json(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))

    def save_responses(self, records, spec=None):
        spec = spec or self.spec
        self.write_json(spec.output_path(self.root), records)

    def manifest(self, data):
        self.write_json(repairs.MANIFEST, data)
        repairs.repair_manifest.cache_clear()

    def judge_spec(self, **kwargs):
        # Mention fixtures name their block: the blind default refuses Mention answers.
        kwargs.setdefault("context_block", "conversation")
        return RunSpec(task="judge", model="Gemma4-26B", judge_model="GPT-OSS-120B",
                       language="english", demographic="none", response_type="Mention", **kwargs)

    def test_complete_files_skip_without_loading_or_writing_anything(self):
        self.save_responses([source_record(i) for i in (1, 2, 3)])
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with patch.object(R, "run_child") as child, patch.object(G, "LlamaCppTextGenerator") as generator:
            R.print_status([self.spec])
            counts = R.run_batch([self.spec], self.log_dir, 3)
            child.assert_not_called()
            generator.assert_not_called()
        self.assertEqual(counts["skipped"], 1)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        self.assertEqual(R.status_for(self.spec), "done")

    def test_missing_or_corrupt_records_are_not_complete(self):
        self.save_responses([source_record(1)])
        self.assertFalse(R.is_complete(self.spec))
        self.spec.output_path(self.root).write_text("{")
        self.assertFalse(R.is_complete(self.spec))

    def test_limits_are_measured(self):
        self.save_responses([source_record(1)])
        for extra in (("--max-items", "1"), ("--max-records=1",)):
            limited = replace(self.spec, extra_args=extra)
            self.assertTrue(R.is_complete(limited))
            self.assertFalse(R.is_complete(self.spec))

    def test_custom_csv_and_changed_inputs_reopen_work(self):
        custom = self.root / "custom.csv"
        self.write_csv(custom, [dict(sample_index="1", prompt="One", prompt_category=MW_CATEGORY)])
        spec = replace(self.spec, extra_args=("--input-csv", "custom.csv"))
        self.save_responses([source_record(1)])
        self.assertTrue(R.is_complete(spec))
        self.write_csv(custom, [dict(sample_index=str(i), prompt=f"Prompt {i}",
                                    prompt_category=MW_CATEGORY) for i in (1, 2)])
        self.assertFalse(R.is_complete(spec))

    def test_record_key_selection_is_measured_and_unknown_keys_fail_closed(self):
        selection = self.root / "keys.json"
        self.write_json(selection, ["2"])
        spec = replace(self.spec, extra_args=("--record-keys-json", "keys.json"))
        self.save_responses([source_record(2)])
        self.assertTrue(R.is_complete(spec))
        self.write_json(selection, ["typo"])
        self.assertFalse(R.is_complete(spec))

    def test_category_and_demographic_reference_match_the_child_selection(self):
        rows = [dict(sample_index=str(i), prompt=f"Prompt {i}", gender="Female", prompt_category=MW_CATEGORY)
                for i in (1, 2)]
        rows += [dict(sample_index=str(i), prompt=f"Prompt {i}", gender="Male", prompt_category="Productivity & Knowledge")
                 for i in (3, 4)]
        self.write_csv(self.csv, rows)
        spec = replace(self.spec, prompt_set="NonMW", demographic="gender",
                       extra_args=("--demographic-min-samples", "2"))
        borrowed = R.generation_keys(R.child_args(spec))
        own = R.generation_keys(R.child_args(replace(spec, extra_args=(*spec.extra_args, "--demographic-reference", "self"))))
        self.assertEqual(borrowed, {G.record_key_for(str(i), "gender", {"gender": "Female"}) for i in (3, 4)})
        self.assertEqual(own, {G.record_key_for(str(i), "gender", {"gender": "Male"}) for i in (3, 4)})
        overridden = replace(self.spec, extra_args=("--prompt-category", "Productivity & Knowledge"))
        self.assertEqual(R.generation_keys(R.child_args(overridden)), {"3", "4"})

    def test_standard_grids_match_existing_expected_keys(self):
        for prompt_set in ("MW", "NonMW"):
            for mode in R.DEMOGRAPHIC_MODES:
                with self.subTest(prompt_set=prompt_set, mode=mode):
                    spec = replace(self.spec, prompt_set=prompt_set, demographic=mode,
                                   extra_args=("--input-csv", str(REPO / G.DEFAULT_INPUT_CSV)))
                    self.assertEqual(R.generation_keys(R.child_args(spec)), G.expected_record_keys(prompt_set, mode))

    def test_unanswered_and_deferred_records_keep_existing_repair_policy(self):
        records = [source_record(i) for i in (1, 2, 3)]
        records[-1]["response_status"] = "incomplete"
        self.save_responses(records)
        self.assertFalse(R.is_complete(self.spec))
        rel = str(self.spec.output_path(self.root).relative_to(self.root))
        self.manifest({"deferred_response_keys": {rel: ["3"]}})
        self.assertTrue(R.is_complete(self.spec))

    def test_repair_scope_and_automatic_reopening_are_read_only(self):
        rel = str(self.spec.output_path(self.root).relative_to(self.root))
        self.manifest({"response_targets": {rel: ["2"]}})
        spec = replace(self.spec, extra_args=("--repair-only",))
        self.save_responses([source_record(2)])
        self.assertTrue(R.is_complete(spec))
        self.assertFalse(R.is_complete(self.spec))
        self.save_responses([source_record(2), dict(source_record(3), response_status="incomplete", max_output_tokens=2048)])
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertFalse(R.is_complete(spec))
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_judge_limits_repair_scope_and_changed_sources(self):
        sources = [source_record(i) for i in (1, 2, 3)]
        self.save_responses(sources)
        spec = self.judge_spec()
        self.write_json(spec.output_path(self.root), [scored(sources[0])])
        limited = replace(spec, extra_args=("--max-items", "1"))
        self.assertTrue(R.is_complete(limited))
        self.assertFalse(R.is_complete(spec))
        rel = str(spec.output_path(self.root).relative_to(self.root))
        self.manifest({"judgment_targets": {rel: ["1"]}})
        self.assertTrue(R.is_complete(replace(spec, extra_args=("--repair-only",))))
        sources[0]["model_system_message"] += " Changed instructions."
        self.save_responses(sources)
        self.assertFalse(R.is_complete(limited))

    def test_judge_prompt_language_override_and_invalid_scores(self):
        source = source_record(1)
        self.save_responses([source])
        spec = self.judge_spec(extra_args=("--judge-prompt-language", "french"))
        record = scored(source, "french")
        self.write_json(spec.output_path(self.root), [record])
        self.assertTrue(R.is_complete(spec))
        self.assertFalse(R.is_complete(self.judge_spec()))
        record["Overall"] = True
        self.write_json(spec.output_path(self.root), [record])
        self.assertFalse(R.is_complete(spec))

    def test_process_failures_retry_but_success_with_gaps_is_incomplete(self):
        before = {p for p in self.root.rglob("*") if p.is_file()}
        with patch.object(R, "run_child", return_value=1) as child:
            counts = R.run_batch([self.spec], self.log_dir, 3)
        self.assertEqual(child.call_count, 4)
        self.assertEqual(counts["failed"], 1)
        with patch.object(R, "run_child", return_value=0) as child:
            counts = R.run_batch([self.spec], self.log_dir, 3)
        self.assertEqual(child.call_count, 1)
        self.assertEqual(counts["done"], 0)
        self.assertEqual(counts["incomplete"], 1)
        # The runner itself writes nothing; only the child (patched out) would.
        self.assertEqual(before, {p for p in self.root.rglob("*") if p.is_file()})

    def test_rerun_resumes_partial_output_and_then_skips(self):
        self.save_responses([source_record(1)])
        def finish(*args, **kwargs):
            self.assertEqual(json.loads(self.spec.output_path(self.root).read_text())[0]["response_id"], "resp-1")
            self.save_responses([source_record(i) for i in (1, 2, 3)])
            return 0
        with patch.object(R, "run_child", side_effect=finish) as child:
            self.assertEqual(R.run_batch([self.spec], self.log_dir, 0)["done"], 1)
            self.assertEqual(R.run_batch([self.spec], self.log_dir, 0)["skipped"], 1)
        self.assertEqual(child.call_count, 1)

    def test_existing_logs_append_and_interrupts_preserve_state(self):
        log = self.spec.log_path(self.log_dir)
        log.parent.mkdir(parents=True)
        log.write_text("previous attempt\n")
        with patch.object(R, "run_child", side_effect=KeyboardInterrupt) as child:
            counts = R.run_batch([self.spec], self.log_dir, 0)
        self.assertTrue(child.call_args.kwargs["append"])
        self.assertEqual(counts["interrupted"], 1)
        with patch.object(RunSpec, "build_command", return_value=[sys.executable, "-c", "print('new attempt')"]):
            self.assertEqual(R.run_child(self.spec, log, append=True), 0)
        self.assertTrue(log.read_text().startswith("previous attempt\n"))
        self.assertIn("new attempt", log.read_text())

    def test_blocked_inputs_and_overwrite_keep_existing_scheduling(self):
        with patch.object(R, "run_child") as child:
            self.assertEqual(R.run_batch([self.judge_spec()], self.log_dir, 0)["blocked"], 1)
            child.assert_not_called()
        self.save_responses([source_record(i) for i in (1, 2, 3)])
        with patch.object(R, "run_child", return_value=0) as child:
            self.assertEqual(R.run_batch([replace(self.spec, overwrite=True)], self.log_dir, 0)["done"], 1)
            child.assert_called_once()

    def test_cli_reports_failure_incomplete_and_interruption_to_slurm(self):
        args = Namespace(max_restarts=0, log_dir="logs", dry_run=False, status=False, redo_truncated=False)
        baseline = dict(done=0, skipped=0, blocked=0, failed=0, incomplete=0, interrupted=0)
        for field, code in (("failed", 1), ("incomplete", 1), ("interrupted", 130)):
            with self.subTest(field=field), patch.object(R, "parse_args", return_value=args), \
                 patch.object(R, "expand_specs", return_value=[self.spec]), \
                 patch.object(R, "run_batch", return_value=dict(baseline, **{field: 1})):
                with self.assertRaises(SystemExit) as raised:
                    R.main()
                self.assertEqual(raised.exception.code, code)
        # Missing response combinations have always been informational.
        with patch.object(R, "parse_args", return_value=args), patch.object(R, "expand_specs", return_value=[self.spec]), \
             patch.object(R, "run_batch", return_value=dict(baseline, blocked=1)):
            R.main()


if __name__ == "__main__":
    unittest.main()
