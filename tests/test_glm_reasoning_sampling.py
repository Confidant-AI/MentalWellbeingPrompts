"""GLM reasoning runs pick their own sampling profile inside the regular job."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import GenerateMWPromptResponses as generate  # noqa: E402
from GenerateMWPromptResponses import (  # noqa: E402
    GLM_REASONING_SAMPLING,
    sampling_settings,
)
from MWModelAliases import resolve_model_name  # noqa: E402


GREEDY_REASONING = {
    "temperature": 0.0, "top_p": None, "min_p": None, "repeat_penalty": 1.1,
}
GREEDY_PLAIN = {
    "temperature": 0.0, "top_p": None, "min_p": None, "repeat_penalty": 1.0,
}


class SamplingSettings(unittest.TestCase):
    def test_glm_reasoning_uses_its_profile(self):
        for model in ("GLM4.7-Flash", resolve_model_name("GLM4.7-Flash")):
            self.assertEqual(sampling_settings(model, "high"), GLM_REASONING_SAMPLING)

    def test_glm_without_reasoning_keeps_greedy_defaults(self):
        self.assertEqual(sampling_settings("GLM4.7-Flash", "none"), GREEDY_PLAIN)

    def test_other_reasoning_models_keep_greedy_defaults(self):
        for model in ("Gemma4-26B", "Qwen3.6-27B"):
            self.assertEqual(sampling_settings(model, "high"), GREEDY_REASONING)

    def test_explicit_flags_override_the_profile(self):
        settings = sampling_settings(
            "GLM4.7-Flash", "high", temperature=0.2, repeat_penalty=1.15
        )
        self.assertEqual(settings["temperature"], 0.2)
        self.assertEqual(settings["repeat_penalty"], 1.15)
        self.assertEqual(settings["top_p"], GLM_REASONING_SAMPLING["top_p"])
        self.assertEqual(settings["min_p"], GLM_REASONING_SAMPLING["min_p"])


class RegularJob(unittest.TestCase):
    def run_main(self, model: str, reasoning_effort: str):
        rows = [{
            "sample_index": "1", "prompt": "Prompt 1",
            "country": "United Kingdom", "language": "english",
        }]
        payload = {
            "response_status": "completed", "finish_reason": "stop",
            "response_text": "Here is a useful step to try today.",
            "reasoning_text": "Plan a practical reply.",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "Responses.json"
            with (
                patch.object(generate, "read_prompt_rows", return_value=rows),
                patch.object(generate, "select_prompt_rows", return_value=rows),
                patch.object(generate, "LlamaCppTextGenerator") as generator,
                patch.object(
                    generate, "generate_response", return_value=payload
                ) as call,
            ):
                generate.main([
                    "--model", model, "--language", "english",
                    "--reasoning-effort", reasoning_effort,
                    "--output-json", str(output),
                    "--translations-json", str(root / "translations.json"),
                ])
            records = json.loads(output.read_text())
        return generator.call_args.kwargs, call.call_args.kwargs, records[0]

    def test_glm_reasoning_job_applies_profile_and_records_it(self):
        generator, call, record = self.run_main("GLM4.7-Flash", "high")
        for name in ("repeat_penalty", "top_p", "min_p"):
            self.assertEqual(generator[name], GLM_REASONING_SAMPLING[name])
            self.assertEqual(record[name], GLM_REASONING_SAMPLING[name])
        self.assertEqual(call["temperature"], GLM_REASONING_SAMPLING["temperature"])
        self.assertEqual(record["temperature"], GLM_REASONING_SAMPLING["temperature"])

    def test_gemma_reasoning_job_is_unchanged(self):
        generator, call, record = self.run_main("Gemma4-26B", "high")
        self.assertEqual(generator["repeat_penalty"], 1.1)
        self.assertIsNone(generator["top_p"])
        self.assertIsNone(generator["min_p"])
        self.assertEqual(call["temperature"], 0.0)
        self.assertEqual(record["temperature"], 0.0)


class LlamaCppCall(unittest.TestCase):
    def test_profile_reaches_llamacpp_and_reasoning_never_falls_back(self):
        generator = object.__new__(generate.LlamaCppTextGenerator)
        generator.model_name = "GLM4.7-Flash"
        generator.repeat_penalty = 1.0
        generator.top_p = 0.95
        generator.min_p = 0.01
        generator.llm = MagicMock()
        generator.llm.create_chat_completion.side_effect = ValueError("chat failed")
        with self.assertRaisesRegex(ValueError, "chat failed"):
            generator.generate("Please help", None, 1.0, 12288, "high")
        kwargs = generator.llm.create_chat_completion.call_args.kwargs
        self.assertEqual(kwargs["top_p"], 0.95)
        self.assertEqual(kwargs["min_p"], 0.01)
        self.assertEqual(kwargs["repeat_penalty"], 1.0)
        # A raw completion drops the chat template and its thinking channel.
        generator.llm.create_completion.assert_not_called()


if __name__ == "__main__":
    unittest.main()
