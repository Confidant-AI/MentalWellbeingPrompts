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

import GenerateMWPromptResponsesBatch as batch  # noqa: E402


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
            batch.resolve_response_model("ClaudeOpus5")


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
            with patch.object(batch.G, "default_output_path", return_value=output):
                self.assertEqual(batch.cmd_build(args), 0)
            manifest = batch.load_manifest(Path(tmp))
            self.assertEqual(manifest["totals"]["requests"], 1)
            request_path = Path(tmp) / manifest["shards"][0]["file"]
            line = next(batch.read_jsonl(request_path))
            self.assertEqual(line["url"], "/v1/responses")
            self.assertEqual(line["body"]["model"], "gpt-5.6-terra")
            self.assertEqual(line["body"]["reasoning"], {"effort": "none"})
            self.assertEqual(len(manifest["tasks"][0]["records"]), 1)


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
                "version": 1,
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


if __name__ == "__main__":
    unittest.main()
