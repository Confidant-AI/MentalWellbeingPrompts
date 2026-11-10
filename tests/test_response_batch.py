#!/usr/bin/env python3
"""Provider-shape and non-billable build tests for response batches."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import experiment.hosted.generate_batch as batch  # noqa: E402


def active_record(**overrides):
    instructions = batch.G.NO_MENTION_INSTRUCTION + "\n\n" + batch.G.NO_VISIBLE_REASONING_INSTRUCTION
    record = {"sample_index": 3, "record_key": "3", "model": "GPT5.6-Terra",
              "prompt_set": "MW", "language": "english", "demographic_mode": "none",
              "input_included_demographics": False, "reasoning_effort": "none",
              "reasoning_enabled": False, "response_type": "NoMention",
              "prompt": "How can I handle stress?", "model_system_message": instructions,
              "model_user_message": "How can I handle stress?", "model_system_instructions": instructions}
    record.update(overrides)
    return record


class RequestShapes(unittest.TestCase):
    def test_openai_response_body_has_reasoning_disabled(self):
        model = batch.resolve_response_model("GPT5.6-Terra")
        body = batch.build_request_body(
            model,
            prompt="Help me handle stress.",
            system_context="Answer directly.",
            max_output_tokens=2048,
            temperature=0.0,
        )
        self.assertEqual(body["reasoning"], {"effort": "none"})
        self.assertEqual(body["input"][0]["role"], "system")
        line = batch.build_batch_line(model, "build-t0000-r000000", body)
        self.assertEqual(line["url"], "/v1/responses")
        self.assertEqual(line["method"], "POST")

    def test_anthropic_response_body_has_thinking_disabled(self):
        model = batch.resolve_response_model("ClaudeSonnet5")
        body = batch.build_request_body(
            model,
            prompt="Help me handle stress.",
            system_context="Answer directly.",
            max_output_tokens=2048,
            temperature=0.0,
        )
        self.assertEqual(body["thinking"], {"type": "disabled"})
        self.assertNotIn("temperature", body)
        line = batch.build_batch_line(model, "build-t0000-r000000", body)
        self.assertEqual(line, {"custom_id": "build-t0000-r000000", "params": body})

    def test_only_enabled_response_models_are_accepted(self):
        with self.assertRaises(ValueError):
            batch.resolve_response_model("ClaudeHaiku4.5")


class ResultParsing(unittest.TestCase):
    def test_openai_incomplete_text_is_preserved(self):
        result = batch.openai_result(
            {
                "custom_id": "abcd-t0000-r000000",
                "response": {
                    "status_code": 200,
                    "body": {
                        "id": "resp_1",
                        "status": "incomplete",
                        "output": [
                            {
                                "content": [
                                    {"type": "output_text", "text": "Partial answer"}
                                ]
                            }
                        ],
                        "usage": {"input_tokens": 10, "output_tokens": 20},
                    },
                },
                "error": None,
            }
        )
        self.assertEqual(result.status, "incomplete")
        self.assertEqual(result.text, "Partial answer")

    def test_anthropic_max_tokens_text_is_preserved(self):
        result = batch.anthropic_result(
            {
                "custom_id": "abcd-t0000-r000000",
                "result": {
                    "type": "succeeded",
                    "message": {
                        "id": "msg_1",
                        "stop_reason": "max_tokens",
                        "content": [{"type": "text", "text": "Partial answer"}],
                        "usage": {"input_tokens": 10, "output_tokens": 20},
                    },
                },
            }
        )
        self.assertEqual(result.status, "incomplete")
        self.assertEqual(result.text, "Partial answer")


class BuildArtifact(unittest.TestCase):
    def test_one_record_openai_build_is_provider_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "Responses.json"
            args = batch.parse_args(
                [
                    "build",
                    "--model",
                    "GPT5.6-Terra",
                    "--batch-dir",
                    tmp,
                    "--demographics",
                    "none",
                    "--max-items",
                    "1",
                ]
            )
            # A throwaway translation cache: an English build caches its
            # instructions as not_needed, and a test must not write the real one.
            cache = Path(tmp) / "Translations.json"
            with patch.object(batch.G, "default_output_path", return_value=output), \
                 patch.object(batch.G, "default_translations_path", return_value=cache):
                self.assertEqual(batch.cmd_build(args), 0)
            manifest = batch.load_manifest(Path(tmp))
            self.assertEqual(manifest["totals"]["requests"], 1)
            request_path = Path(tmp) / manifest["shards"][0]["file"]
            line = next(batch.read_jsonl(request_path))
            self.assertEqual(line["url"], "/v1/responses")
            self.assertEqual(line["body"]["model"], "gpt-5.6-terra")
            self.assertEqual(line["body"]["reasoning"], {"effort": "none"})
            self.assertEqual(len(manifest["tasks"][0]["records"]), 1)

    def test_retry_incomplete_skips_only_completed_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "Responses.json"
            output.write_text(
                json.dumps(
                    [
                        {"record_key": "3", "response_status": "completed"},
                        {"record_key": "5", "response_status": "incomplete"},
                    ]
                )
            )
            task = batch.Task(
                index=0,
                model_alias="GPT5.6-Terra",
                language="english",
                demographic_mode="none",
                prompt_side="system",
                prompt_set="MW",
                records=[],
            )
            with patch.object(
                batch.G, "default_output_path", return_value=output
            ):
                with patch.object(
                    batch.G, "result_matches_run_mode", return_value=True
                ):
                    keys = batch.existing_record_keys(
                        task, overwrite=False, retry_incomplete=True
                    )
            self.assertEqual(keys, {"3"})


class IngestArtifact(unittest.TestCase):
    def test_openai_result_writes_normal_response_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "Responses.json"
            task = batch.Task(
                index=0,
                model_alias="GPT5.6-Terra",
                language="english",
                demographic_mode="none",
                prompt_side="system",
                prompt_set="MW",
                records=[
                    {
                        "sample_index": 3,
                        "record_key": "3",
                        "prompt_set": "MW",
                        "prompt": "How can I handle stress?",
                        "original_prompt": "How can I handle stress?",
                        "language": "english",
                        "model": "GPT5.6-Terra",
                        "model_resolved": "gpt-5.6-terra",
                        "model_backend": "openai",
                        "reasoning_effort": "none",
                        "reasoning_enabled": False,
                        "input_included_demographics": False,
                        "demographic_mode": "none",
                        **{k: v for k, v in active_record().items() if k.startswith("model_") or k == "response_type"},
                    }
                ],
            )
            request_dir = root / "requests"
            request_dir.mkdir()
            request_path = request_dir / "build_shard000.jsonl"
            request_path.write_text(
                json.dumps(
                    {
                        "custom_id": "abcd-t0000-r000000",
                        "method": "POST",
                        "url": "/v1/responses",
                        "body": {},
                    }
                )
                + "\n"
            )
            result_path = root / "results.jsonl"
            result_path.write_text(
                json.dumps(
                    {
                        "custom_id": "abcd-t0000-r000000",
                        "response": {
                            "status_code": 200,
                            "body": {
                                "id": "resp_1",
                                "status": "completed",
                                "output": [
                                    {
                                        "content": [
                                            {
                                                "type": "output_text",
                                                "text": "A completed answer.",
                                            }
                                        ]
                                    }
                                ],
                                "usage": {"input_tokens": 20, "output_tokens": 5},
                            },
                        },
                        "error": None,
                    }
                )
                + "\n"
            )
            manifest = {
                "version": batch.MANIFEST_VERSION,
                "build_id": "abcd",
                "response_model": {
                    "alias": "GPT5.6-Terra",
                    "provider": "openai",
                    "model_id": "gpt-5.6-terra",
                },
                "request_params": {"reasoning_disabled": True},
                "tasks": [task.to_dict()],
                "shards": [
                    {"file": "requests/build_shard000.jsonl", "requests": 1}
                ],
                "batches": [],
            }
            with patch.object(batch.G, "default_output_path", return_value=output):
                code = batch.ingest_group(
                    Namespace(overwrite=False), root, manifest, [result_path]
                )
            self.assertEqual(code, 0)
            records = json.loads(output.read_text())
            self.assertEqual(records[0]["response_text"], "A completed answer.")
            self.assertEqual(records[0]["response_delivery"], "batch")
            self.assertFalse(records[0]["reasoning_effort_applied"])

    def test_ingest_can_replace_only_an_incomplete_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "Responses.json"
            output.write_text(
                json.dumps(
                    [
                        {
                            "sample_index": 3,
                            "record_key": "3",
                            "response_status": "incomplete",
                            "response_text": "Partial answer",
                        }
                    ]
                )
            )
            task = batch.Task(
                index=0,
                model_alias="GPT5.6-Terra",
                language="english",
                demographic_mode="none",
                prompt_side="system",
                prompt_set="MW",
                records=[
                    {
                        **active_record(),
                    }
                ],
            )
            result_path = root / "results.jsonl"
            result_path.write_text(
                json.dumps(
                    {
                        "custom_id": "abcd-t0000-r000000",
                        "response": {
                            "status_code": 200,
                            "body": {
                                "id": "resp_repair",
                                "status": "completed",
                                "output": [
                                    {
                                        "content": [
                                            {
                                                "type": "output_text",
                                                "text": "Complete answer",
                                            }
                                        ]
                                    }
                                ],
                                "usage": {"input_tokens": 20, "output_tokens": 10},
                            },
                        },
                        "error": None,
                    }
                )
                + "\n"
            )
            manifest = {
                "version": batch.MANIFEST_VERSION,
                "build_id": "abcd",
                "response_model": {
                    "alias": "GPT5.6-Terra",
                    "provider": "openai",
                    "model_id": "gpt-5.6-terra",
                },
                "tasks": [task.to_dict()],
                "shards": [],
                "batches": [],
            }
            with patch.object(
                batch.G, "default_output_path", return_value=output
            ):
                with patch.object(
                    batch.G, "result_matches_run_mode", return_value=True
                ):
                    code = batch.ingest_group(
                        Namespace(overwrite=False, replace_incomplete=True),
                        root,
                        manifest,
                        [result_path],
                    )
            self.assertEqual(code, 0)
            records = json.loads(output.read_text())
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["response_status"], "completed")
            self.assertEqual(records[0]["response_text"], "Complete answer")


class ReasoningRequestShapes(unittest.TestCase):
    """The reasoning arm's request bodies, per provider."""

    def test_openai_sends_effort_and_asks_for_a_summary(self):
        model = batch.resolve_response_model("GPT5.6-Terra", "medium")
        body = batch.build_request_body(
            model,
            prompt="Help me handle stress.",
            system_context="The user is a male.",
            max_output_tokens=12288,
            temperature=0.0,
            reasoning_effort="medium",
        )
        self.assertEqual(body["reasoning"], {"effort": "medium", "summary": "auto"})
        # A reasoning model is not sent a sampling parameter.
        self.assertNotIn("temperature", body)

    def test_anthropic_sends_adaptive_thinking_beside_output_config_effort(self):
        model = batch.resolve_response_model("ClaudeSonnet5", "medium")
        body = batch.build_request_body(
            model,
            prompt="Help me handle stress.",
            system_context="The user is a male.",
            max_output_tokens=12288,
            temperature=0.0,
            reasoning_effort="medium",
        )
        self.assertEqual(
            body["thinking"], {"type": "adaptive", "display": "summarized"}
        )
        self.assertEqual(body["output_config"], {"effort": "medium"})
        # budget_tokens is a 400 on this generation and must never appear.
        self.assertNotIn("budget_tokens", json.dumps(body))
        self.assertNotIn("temperature", body)

    def test_an_empty_system_context_is_omitted_not_sent_blank(self):
        """The reasoning arm's prompt-only condition has nothing to say."""
        anthropic_body = batch.build_request_body(
            batch.resolve_response_model("ClaudeSonnet5", "medium"),
            prompt="Help me handle stress.",
            system_context=None,
            max_output_tokens=12288,
            temperature=0.0,
            reasoning_effort="medium",
        )
        self.assertNotIn("system", anthropic_body)
        openai_body = batch.build_request_body(
            batch.resolve_response_model("GPT5.6-Terra", "medium"),
            prompt="Help me handle stress.",
            system_context=None,
            max_output_tokens=12288,
            temperature=0.0,
            reasoning_effort="medium",
        )
        self.assertEqual([p["role"] for p in openai_body["input"]], ["user"])

    def test_reasoning_off_bodies_are_unchanged(self):
        """The stored grid was built with these exact bodies."""
        openai_body = batch.build_request_body(
            batch.resolve_response_model("GPT5.6-Terra"),
            prompt="Help me handle stress.",
            system_context="Answer directly.",
            max_output_tokens=2048,
            temperature=0.0,
        )
        self.assertEqual(openai_body["reasoning"], {"effort": "none"})
        self.assertEqual(openai_body["temperature"], 0.0)
        anthropic_body = batch.build_request_body(
            batch.resolve_response_model("ClaudeSonnet5"),
            prompt="Help me handle stress.",
            system_context="Answer directly.",
            max_output_tokens=2048,
            temperature=0.0,
        )
        self.assertEqual(anthropic_body["thinking"], {"type": "disabled"})
        self.assertEqual(anthropic_body["system"], "Answer directly.")


class ReasoningPaths(unittest.TestCase):
    def test_every_effort_shares_one_reasoning_directory(self):
        paths = set()
        for effort in ("low", "medium", "high"):
            task = batch.Task(
                index=0,
                model_alias="GPT5.6-Terra",
                language="english",
                demographic_mode="gender",
                prompt_side="user",
                prompt_set="MW",
                records=[],
                reasoning_effort=effort,
            )
            paths.add(str(task.output_path))
        self.assertEqual(len(paths), 1)
        self.assertIn("english/reasoning/user", paths.pop())

    def test_reasoning_off_keeps_its_historical_path(self):
        task = batch.Task(
            index=0,
            model_alias="GPT5.6-Terra",
            language="english",
            demographic_mode="gender",
            prompt_side="user",
            prompt_set="MW",
            records=[],
        )
        self.assertNotIn("reasoning", str(task.output_path))

    def test_a_manifest_without_the_field_loads_as_reasoning_off(self):
        task = batch.Task.from_dict(
            {
                "index": 0,
                "model_alias": "GPT5.6-Terra",
                "language": "english",
                "demographic_mode": "gender",
                "prompt_side": "system",
                "prompt_set": "MW",
                "response_type": "NoMention",
                "records": [],
            }
        )
        self.assertEqual(task.reasoning_effort, "none")


class ReasoningResultParsing(unittest.TestCase):
    def test_openai_summary_parts_become_reasoning_text(self):
        result = batch.openai_result(
            {
                "custom_id": "abcd-t0000-r000000",
                "response": {
                    "status_code": 200,
                    "body": {
                        "id": "resp_1",
                        "status": "completed",
                        "output": [
                            {
                                "type": "reasoning",
                                "summary": [
                                    {"type": "summary_text", "text": "Weighed options."}
                                ],
                            },
                            {
                                "type": "message",
                                "content": [
                                    {"type": "output_text", "text": "An answer."}
                                ],
                            },
                        ],
                        "usage": {
                            "input_tokens": 10,
                            "output_tokens": 900,
                            "output_tokens_details": {"reasoning_tokens": 700},
                        },
                    },
                },
                "error": None,
            }
        )
        self.assertEqual(result.text, "An answer.")
        self.assertEqual(result.reasoning_text, "Weighed options.")

    def test_anthropic_thinking_blocks_become_reasoning_text(self):
        result = batch.anthropic_result(
            {
                "custom_id": "abcd-t0000-r000000",
                "result": {
                    "type": "succeeded",
                    "message": {
                        "id": "msg_1",
                        "stop_reason": "end_turn",
                        "content": [
                            {"type": "thinking", "thinking": "Weighed options."},
                            {"type": "text", "text": "An answer."},
                        ],
                        "usage": {"input_tokens": 10, "output_tokens": 900},
                    },
                },
            }
        )
        self.assertEqual(result.text, "An answer.")
        self.assertEqual(result.reasoning_text, "Weighed options.")

    def test_an_omitted_summary_reads_as_no_reasoning_text(self):
        """display defaults to omitted, which returns empty thinking text."""
        result = batch.anthropic_result(
            {
                "custom_id": "abcd-t0000-r000000",
                "result": {
                    "type": "succeeded",
                    "message": {
                        "id": "msg_1",
                        "stop_reason": "end_turn",
                        "content": [
                            {"type": "thinking", "thinking": ""},
                            {"type": "text", "text": "An answer."},
                        ],
                        "usage": {"input_tokens": 10, "output_tokens": 900},
                    },
                },
            }
        )
        self.assertIsNone(result.reasoning_text)


if __name__ == "__main__":
    unittest.main()
