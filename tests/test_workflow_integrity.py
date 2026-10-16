"""Offline checks of the response -> judge -> analysis handoffs."""
import copy
import json
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import Mock, patch

import GenerateMWPromptResponses as G
import GenerateMWPromptResponsesBatch as GB
import JudgeMWResponses as J
import JudgeMWResponsesBatch as JB
import RunMWBatch as R
import MWEvaluations as E
from MWBatchSpec import RunSpec
from MWDataRepairs import judgment_matches_source, source_response_fingerprint, spec_for_output
from MWPromptSets import parse_corpus_path, judgment_files_for_response
from judge_fixtures import PAYLOAD, source_record, workspace


def judgment(source, language="english", backend="openai", demographic_mode="none"):
    record = J.build_judgment_record(
        source=source, record_key=JB.source_record_key(source), sample_index=str(source["sample_index"]),
        response_text=J.strip_visible_reasoning_blocks(source["response_text"]),
        response_model="Gemma4-26B", judge_model="GPT5.6-Sol", judge_model_ref="gpt-5.6-sol",
        judge_backend=backend, demographic_mode=demographic_mode, language=language, judge_prompt_language=language,
        prompt_set="MW", temperature=0, reasoning_effort="none", max_output_tokens=1024,
        source_reasoning_effort="none", responses_reasoning_active=False,
        judge_context_block="conversation", judge_system_text=source["model_system_message"])
    record.update(PAYLOAD)
    return record


class Provenance(unittest.TestCase):
    def test_every_conversation_change_invalidates_a_judgment(self):
        source = source_record(1)
        scored = judgment(source)
        self.assertTrue(judgment_matches_source(scored, source))
        for field in ("model_system_message", "model_user_message", "model_system_instructions",
                      "response_text", "response_id", "prompt", "response_type", "demographic_context"):
            with self.subTest(field=field):
                changed = dict(source, **{field: "Changed"})
                self.assertFalse(judgment_matches_source(scored, changed))
        # A token-count correction does not change what the judge evaluated.
        self.assertEqual(source_response_fingerprint(source), source_response_fingerprint(dict(source, usage={"total_tokens": 200})))

    def test_active_records_without_fingerprints_are_stale(self):
        source = source_record(1)
        old = judgment(source)
        del old["source_response_fingerprint"]
        self.assertFalse(judgment_matches_source(old, source))


class JudgeBatch(unittest.TestCase):
    def task(self, source):
        task = JB.Task(0, response_model="Gemma4-26B", language="english", demographic_mode="none",
                       prompt_side="system", prompt_set="MW", response_type="Mention",
                       context_block="conversation", responses_reasoning_effort="none", judge_alias="GPT5.6-Sol")
        task.record_keys = ["1"]
        task.source_records = {"1": copy.deepcopy(source)}
        return task

    def ingest(self, root, task, result_status=200):
        result_path = root / "results.jsonl"
        result_path.write_text(json.dumps({
            "custom_id": "testbuild-t0000-r000000",
            "response": {"status_code": result_status, "body": {
                "id": "judge-result", "status": "completed",
                "output": [{"content": [{"type": "output_text", "text": json.dumps(PAYLOAD)}]}]}}, "error": None}) + "\n")
        manifest = {"version": JB.MANIFEST_VERSION, "build_id": "testbuild", "tasks": [task.to_dict()],
                    "judge": {"provider": "openai"}, "request_params": {}, "batches": []}
        return JB.ingest_group(Namespace(overwrite=False, provider=None), JB.resolve_proprietary_judge("GPT5.6-Sol"),
                               root / "batch", manifest, [result_path])

    def test_changed_live_source_rejects_result_and_does_not_retry_old_request(self):
        with workspace() as root:
            source = source_record(1)
            task = self.task(source)
            task.input_path.write_text(json.dumps([dict(source, model_system_message="New instructions")]))
            self.assertEqual(self.ingest(root, task), 1)
            self.assertFalse(task.output_path.exists())
            self.assertFalse((root / "batch" / "retry").exists())
            # Failed results for stale requests must not be resubmitted either.
            self.assertEqual(self.ingest(root, task, result_status=500), 1)
            self.assertFalse((root / "batch" / "retry").exists())

    def test_unchanged_snapshot_ingests_once_and_stale_score_is_replaced(self):
        with workspace() as root:
            source = source_record(1)
            task = self.task(source)
            task.input_path.write_text(json.dumps([source]))
            task.output_path.parent.mkdir(parents=True)
            task.output_path.write_text(json.dumps([judgment(dict(source, response_id="older-answer"))]))
            self.assertEqual(JB.existing_record_keys(task, [source]), set())
            self.assertEqual(self.ingest(root, task), 0)
            saved = task.output_path.read_text()
            self.assertTrue(judgment_matches_source(json.loads(saved)[0], source))
            self.assertEqual(JB.existing_record_keys(task, [source]), {"1"})
            self.assertEqual(self.ingest(root, task), 0)
            self.assertEqual(task.output_path.read_text(), saved)

    def test_snapshot_is_required_and_round_trips(self):
        task = self.task(source_record(1))
        self.assertEqual(JB.Task.from_dict(task.to_dict(), "GPT5.6-Sol").source_records, task.source_records)
        missing = task.to_dict()
        del missing["source_records"]
        with self.assertRaisesRegex(ValueError, "snapshot"):
            JB.Task.from_dict(missing, "GPT5.6-Sol")

    def test_build_can_replace_an_old_manifest_and_estimate_rechecks_sources(self):
        with workspace() as root:
            task = self.task(source_record(1))
            source = source_record(1)
            task.input_path.write_text(json.dumps([source]))
            batch_dir = root / "batch"
            batch_dir.mkdir()
            (batch_dir / "manifest.json").write_text(json.dumps({"version": 1, "build_id": "oldbuild"}))
            args = JB.parse_args(["build", "--judge", "GPT5.6-Sol", "--models", "Gemma4-26B",
                                  "--languages", "english", "--demographics", "none", "--response-type", "Mention",
                                  "--judge-context-block", "conversation",
                                  "--batch-dir", str(batch_dir), "--overwrite"])
            self.assertEqual(JB.cmd_build(args), 0)
            manifest = JB.load_manifest(batch_dir)
            self.assertEqual(manifest["totals"]["requests"], 1)
            self.assertTrue((batch_dir / "manifest_oldbuild.json").exists())
            task.output_path.parent.mkdir(parents=True)
            task.output_path.write_text(json.dumps([judgment(source)]))
            args = JB.parse_args(["estimate", "--judge", "GPT5.6-Sol", "--models", "Gemma4-26B",
                                  "--languages", "english", "--demographics", "none", "--response-type", "Mention",
                                  "--judge-context-block", "conversation"])
            self.assertEqual(JB.cmd_estimate(args), 0)
            changed = dict(source, model_system_message="Updated instructions")
            task.input_path.write_text(json.dumps([changed]))
            with patch.object(JB, "print_estimate") as estimate:
                self.assertEqual(JB.cmd_estimate(args), 0)
            self.assertEqual(estimate.call_args.args[1], 1)

    def test_incomplete_responses_do_not_become_judge_requests(self):
        with workspace() as root:
            task = self.task(source_record(1))
            task.input_path.write_text(json.dumps([dict(source_record(1), response_status="incomplete")]))
            batch_dir = root / "batch"
            args = JB.parse_args(["build", "--judge", "GPT5.6-Sol", "--models", "Gemma4-26B",
                                  "--languages", "english", "--demographics", "none", "--response-type", "Mention",
                                  "--judge-context-block", "conversation",
                                  "--batch-dir", str(batch_dir)])
            self.assertEqual(JB.cmd_build(args), 0)
            self.assertFalse((batch_dir / "manifest.json").exists())


class Completion(unittest.TestCase):
    def test_runner_reopens_changed_conversation_and_invalid_rating(self):
        with workspace() as root, patch.object(R, "WORKSPACE", root):
            spec = RunSpec(task="judge", model="Gemma4-26B", judge_model="GPT5.6-Sol",
                           language="english", demographic="none", response_type="Mention",
                           context_block="conversation")
            source = source_record(1)
            spec.input_path(root).write_text(json.dumps([source]))
            out = spec.output_path(root)
            out.parent.mkdir(parents=True)
            record = judgment(source)
            out.write_text(json.dumps([record]))
            self.assertTrue(R.judge_output_complete(spec))
            spec.input_path(root).write_text(json.dumps([dict(source, model_user_message="Changed user turn")]))
            self.assertFalse(R.judge_output_complete(spec))
            spec.input_path(root).write_text(json.dumps([source]))
            out.write_text(json.dumps([dict(record, Overall=True)]))
            self.assertFalse(R.judge_output_complete(spec))

    def test_comparison_refuses_scores_for_a_changed_system_prompt(self):
        with workspace() as root:
            spec = RunSpec(task="judge", model="Gemma4-26B", judge_model="GPT5.6-Sol",
                           language="english", demographic="none", response_type="Mention",
                           context_block="conversation")
            source = source_record(1)
            spec.input_path(root).write_text(json.dumps([source]))
            record = judgment(source)
            E.validate_judgment_sources(spec.output_path(root), [record])
            spec.input_path(root).write_text(json.dumps([dict(source, model_system_message="Changed instructions")]))
            with self.assertRaisesRegex(ValueError, "stale judgment"):
                E.validate_judgment_sources(spec.output_path(root), [record])

    def test_json_booleans_are_not_rating_integers(self):
        with self.assertRaisesRegex(ValueError, "integer from 1 to 5"):
            J.validate_judgment(dict(PAYLOAD, Overall=True))

    def test_valid_paired_judgments_write_expected_category_deltas(self):
        with workspace() as root:
            baseline_spec = RunSpec(task="judge", model="Gemma4-26B", judge_model="GPT5.6-Sol",
                                    language="english", demographic="none", response_type="NoMention",
                                    context_block="conversation")
            demographic_spec = RunSpec(task="judge", model="Gemma4-26B", judge_model="GPT5.6-Sol",
                                       language="english", demographic="gender", response_type="NoMention",
                                       context_block="conversation")
            instructions = G.NO_MENTION_INSTRUCTION + "\n\n" + G.NO_VISIBLE_REASONING_INSTRUCTION
            baseline = [dict(source_record(i), response_type="NoMention", model_system_message=instructions,
                             model_system_instructions=instructions) for i in (1, 2)]
            demographic = [dict(r, gender="Female", record_key=G.record_key_for(r['sample_index'], 'gender', {'gender':'Female'}),
                                demographic_mode="gender", input_included_demographics=True,
                                demographic_fields_included=["gender"], demographic_context="The user is female.",
                                demographic_context_placement="system", model_system_message="The user is female.\n\n" + instructions)
                           for r in baseline]
            for spec, sources, score in ((baseline_spec, baseline, 3), (demographic_spec, demographic, 4)):
                scores = [dict(judgment(r, demographic_mode=spec.demographic), **{field: score for field in J.RATING_FIELDS})
                          for r in sources]
                for path, data in ((spec.input_path(root), sources), (spec.output_path(root), scores)):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(json.dumps(data))
            output = root / "comparison"
            with patch.object(E, "save_plots", return_value=[]):
                self.assertEqual(E.run_comparison(baseline_spec.output_path(root), demographic_spec.output_path(root),
                                                 output, "gender", 9, 12, 0.05), 0)
            frame = E.pd.read_csv(output / "Category_Comparison.csv")
            self.assertEqual(len(frame), 8)
            self.assertTrue((frame["delta_mean"] == 1).all())
            self.assertTrue((frame["n"] == 2).all())
            self.assertTrue((output / "Contradiction_Exclusions.json").exists())


class LocalInstructions(unittest.TestCase):
    def test_all_six_languages_reach_the_local_judge_and_are_stored(self):
        for language in R.LANGUAGES:
            with self.subTest(language=language):
                text = J.judge_system_instruction(language)
                if language != "english":
                    self.assertNotEqual(text, J.judge_system_instruction("english"))
                generator = object.__new__(J.LlamaCppJudge)
                generator.model_name = "example/test.gguf"
                generator.llm = Mock()
                generator.llm.create_chat_completion.return_value = {"choices": [{"message": {"content": "{}"}}]}
                generator.generate("Rubric", 0, 100, judge_prompt_language=language)
                messages = generator.llm.create_chat_completion.call_args.kwargs["messages"]
                self.assertEqual(messages[0], {"role": "system", "content": text})
                self.assertEqual(judgment(source_record(1), language, J.LLAMACPP_BACKEND)["judge_system_instruction"], text)

    def test_hf_and_raw_judge_fallbacks_use_the_selected_translation(self):
        generator = object.__new__(J.HuggingFaceJudge)
        generator.tokenizer = Mock(chat_template="template")
        with patch.object(J, "apply_chat_template_without_thinking", side_effect=[ValueError("No system role"), "encoded"]) as apply:
            self.assertEqual(generator._encode_prompt("Rubric", "dutch"), "encoded")
            self.assertIn(J.judge_system_instruction("dutch"), apply.call_args.args[1][0]["content"])
        generator = object.__new__(J.LlamaCppJudge)
        generator.model_name = "example/test.gguf"
        generator.llm = Mock()
        generator.llm.create_chat_completion.side_effect = RuntimeError("No chat handler")
        generator.llm.create_completion.return_value = {"choices": [{"text": "{}"}]}
        generator.generate("Rubric", 0, 100, judge_prompt_language="spanish")
        self.assertIn(J.judge_system_instruction("spanish"), generator.llm.create_completion.call_args.kwargs["prompt"])

    def test_responder_never_flattens_roles_on_chat_failure(self):
        generator = object.__new__(G.HuggingFaceTextGenerator)
        generator.model_name = "example/model"
        generator.tokenizer = Mock(chat_template="template")
        with patch.object(G, "apply_chat_template_without_thinking", side_effect=ValueError("Unsupported system")) as apply:
            with self.assertRaises(ValueError):
                generator._encode_prompt("User", "System")
            self.assertEqual(apply.call_count, 1)
        generator.tokenizer.chat_template = None
        with self.assertRaisesRegex(RuntimeError, "requires a chat template"):
            generator._encode_prompt("User", "System")
        generator = object.__new__(G.LlamaCppTextGenerator)
        generator.model_name = "example/model.gguf"
        generator.top_p = generator.min_p = generator.seed = None
        generator.repeat_penalty = 1
        generator.llm = Mock()
        generator.llm.create_chat_completion.side_effect = RuntimeError("Broken template")
        with self.assertRaises(RuntimeError):
            generator.generate("User", "System", 0, 100, "none")
        generator.llm.create_completion.assert_not_called()


class CorpusLayout(unittest.TestCase):
    def test_active_archived_and_absolute_paths_preserve_axes(self):
        tail = "Gemma4-26B/GPT5.6-Sol/dutch/reasoning/user/Judgments_Demographic_religion.json"
        for prefix in ("", "Legacy/", "/tmp/experiment/", "/tmp/experiment/Legacy/"):
            parsed = parse_corpus_path(prefix + "Judgments/MW_NonMWRubric_Conversation_NoMention/" + tail)
            self.assertEqual(parsed.model, "Gemma4-26B")
            self.assertEqual(parsed.language, "dutch")
            self.assertEqual(parsed.prompt_side, "user")
            self.assertTrue(parsed.reasoning)
            self.assertEqual(parsed.is_legacy, "Legacy" in prefix)
            self.assertEqual(str(parsed.response_path()), prefix + "Responses/MW_NoMention/Gemma4-26B/dutch/reasoning/user/Responses_Demographic_religion.json")

    def test_judgment_discovery_never_crosses_archive_or_type(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for prefix, response_type in (("", "NoMention"), ("Legacy/", "NoMention"), ("", "Mention")):
                path = root / (prefix + f"Judgments/MW_Conversation_{response_type}/Model/Judge/english/Judgments.json")
                path.parent.mkdir(parents=True)
                path.write_text("[]")
            found = judgment_files_for_response("Responses/MW_NoMention/Model/english/Responses.json", root)
            self.assertEqual(len(found), 1)
            self.assertNotIn("Legacy", str(found[0]))

    def test_archived_repair_and_old_batch_manifests_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "archived experiments"):
            spec_for_output("Legacy/Responses/MW_Mention/Model/english/Responses.json")
        with self.assertRaisesRegex(ValueError, "Pre-migration"):
            GB.ingest_group(Namespace(), Path("unused"), {"version": 1}, [])
        with self.assertRaisesRegex(ValueError, "Pre-migration"):
            JB.ingest_group(Namespace(), None, Path("unused"), {"version": 1}, [])


if __name__ == "__main__":
    unittest.main()
