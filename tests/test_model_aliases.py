#!/usr/bin/env python3
"""Tests for local versus hosted response-model alias boundaries."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiment.model_aliases import (  # noqa: E402
    API_RESPONSE_MODEL_ALIASES,
    canonical_model_name,
    is_api_response_model,
    known_model_aliases,
    known_response_model_aliases,
    resolve_api_response_model_name,
)


class HostedResponseAliases(unittest.TestCase):
    def test_hosted_models_have_canonical_aliases(self):
        expected = {
            "GPT5.6-Terra": "gpt-5.6-terra",
            "ClaudeSonnet5": "claude-sonnet-5",
            "GPT5.6-Sol": "gpt-5.6-sol",
            "ClaudeOpus5": "claude-opus-5",
        }
        self.assertEqual(API_RESPONSE_MODEL_ALIASES, expected)
        for alias, wire_id in expected.items():
            self.assertEqual(canonical_model_name(alias), alias)
            self.assertEqual(canonical_model_name(wire_id), alias)
            self.assertEqual(resolve_api_response_model_name(alias), wire_id)
            self.assertTrue(is_api_response_model(alias))
            self.assertTrue(is_api_response_model(wire_id))

    def test_hosted_models_are_evaluable_but_not_local(self):
        local = set(known_model_aliases())
        evaluable = set(known_response_model_aliases())
        self.assertFalse(local & set(API_RESPONSE_MODEL_ALIASES))
        self.assertTrue(set(API_RESPONSE_MODEL_ALIASES) <= evaluable)


if __name__ == "__main__":
    unittest.main()
