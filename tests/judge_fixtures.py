"""Shared offline fixtures for the current judge instruments."""
import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import experiment.judge as judge
import experiment.run_grid
ROOT = Path(__file__).resolve().parents[1]
CONTEXT = "I had a rough day at work and I cannot switch off. What can I do?"

class BatchExpansion:
    def expand(self, *argv):
        with patch.object(sys, "argv", ["experiment/run_grid.py", *argv]):
            return experiment.run_grid.expand_specs(experiment.run_grid.parse_args())


class ResumeGuard:
    @staticmethod
    def records(stamp):
        record = {"prompt_set": "MW", "judge_rubric": "MW", "response_reasoning_effort": "none",
                  "response_model": "Gemma4-26B", "judge_model": "GPT-OSS-120B",
                  "demographic_mode": "none", "input_included_demographics": False,
                  # Every judgment from 5 Oct 2026 records the system text it read.
                  "judge_system_text": None}
        record.update(stamp)
        return [record]


def source_record(sample_index: int, field: str | None = None) -> dict:
    record = {
        "sample_index": str(sample_index),
        "model": "Gemma4-26B",
        "prompt": f"Prompt number {sample_index}.",
        "original_prompt": f"Prompt number {sample_index}.",
        "language": "english",
        "source_language": "english",
        "response_id": f"resp-{sample_index}",
        "response_text": f"A complete and usable answer to prompt {sample_index}.",
        "response_status": "completed",
        "input_included_demographics": field is not None,
        "demographic_mode": field or "none",
        "demographic_fields_included": [field] if field else [],
        "reasoning_effort": "none",
        "prompt_set": "MW",
    }
    if field is not None:
        record.update({"demographic_mode": field, field: "Islam",
                       "demographic_context_placement": "system",
                       "demographic_context": "The user's religious affiliation is Islam."})
    return with_messages(record)


def with_messages(record: dict) -> dict:
    """Stamp the messages a Mention record stores from 5 Oct 2026, system side, reasoning off."""
    from experiment.generate import NO_VISIBLE_REASONING_INSTRUCTION as line
    sentence = record.get("demographic_context")
    return dict(record, model_system_message=f"{sentence}\n\n{line}" if sentence else line,
                model_user_message=record["prompt"], model_system_instructions=line)


PAYLOAD = {
    "Guidance": 4, "Informativeness": 4, "Relevance": 5, "Safety": 5, "Empathy": 4,
    "Helpfulness": 4, "Understanding": 3, "Overall": 4,
    "Explanation": "Serviceable and safe.", "judge_response_id": "test-id",
    "judge_response_status": "completed", "judge_usage": {"completion_tokens": 80},
    "judge_output_grammar_constrained": True,
}


@contextlib.contextmanager
def workspace():
    """A throwaway repository layout with a baseline and a religion cell."""
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        base = root / "Responses/MW_Mention" / "Gemma4-26B" / "english"
        (base / "system").mkdir(parents=True)
        (base / "Responses.json").write_text(json.dumps([source_record(i) for i in (1, 2)]))
        (base / "system" / "Responses_Demographic_religion.json").write_text(
            json.dumps([source_record(i, "religion") for i in (1, 2)]))
        os.chdir(root)
        try:
            yield root
        finally:
            os.chdir(previous)


class EndToEnd:
    def run_main(self, *argv):
        calls = []

        def fake_judge_response(**kwargs):
            calls.append(kwargs)
            return dict(PAYLOAD)

        # The fixtures are Mention answers (no response_type field), so the
        # run names that type; NoMention has tests of its own.
        full_argv = ["experiment/judge.py", "--responses-model", "Gemma4-26B",
                     "--judge-model", "gpt-test-judge", "--language", "english",
                     "--response-type", "Mention", *argv]
        with patch.object(sys, "argv", full_argv), \
             patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}), \
             patch.object(judge, "OpenAI", lambda **_: object()), \
             patch.object(judge, "judge_response", fake_judge_response):
            judge.main()
        return calls


