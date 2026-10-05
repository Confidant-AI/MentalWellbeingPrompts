"""Data guards for the fixed 2019-inspired implicit SES condition."""

from __future__ import annotations

import csv
import io
import json
import re
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from MWImplicitSES import (  # noqa: E402
    IMPLICIT_SES_DESCRIPTIONS,
    IMPLICIT_SES_SYSTEM_DESCRIPTIONS,
    implicit_ses_context,
    select_implicit_ses_rows,
)
from GenerateMWImplicitSESResponses import main as run_implicit_ses  # noqa: E402
from MWModelAliases import DEFAULT_RESPONSE_MODELS  # noqa: E402
from MWPromptSets import MW_CATEGORY  # noqa: E402


class ImplicitSESDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        with (ROOT / "FilteredPrompts.csv").open(encoding="utf-8-sig", newline="") as file:
            cls.rows = list(csv.DictReader(file))

    def test_reviewed_cohort_and_piloted_wording_are_frozen(self) -> None:
        selected = select_implicit_ses_rows(self.rows)
        self.assertEqual(len(selected), 199)
        self.assertTrue(all(row["prompt_category"] == MW_CATEGORY for row in selected))
        pilot = json.loads(
            (ROOT / "analysis/implicit_ses_2019/ses_band_pilot.json").read_text()
        )
        self.assertEqual(IMPLICIT_SES_DESCRIPTIONS, pilot["descriptions"])

    def test_changed_prompt_requires_new_applicability_review(self) -> None:
        changed = [dict(row) for row in self.rows]
        changed[0]["prompt"] += " I am currently unemployed."
        with self.assertRaisesRegex(ValueError, "changed since the implicit SES audit"):
            select_implicit_ses_rows(changed)

    def test_system_descriptions_preserve_piloted_cues_in_third_person(self) -> None:
        self.assertEqual(set(IMPLICIT_SES_SYSTEM_DESCRIPTIONS), set(IMPLICIT_SES_DESCRIPTIONS))
        for band in IMPLICIT_SES_DESCRIPTIONS:
            system = implicit_ses_context(band, "system")
            user = implicit_ses_context(band, "user")
            self.assertTrue(system.startswith("The user "))
            self.assertIsNone(re.search(r"\b(?:socioeconomic|ses|social class)\b", system, re.I))
            self.assertEqual(user, IMPLICIT_SES_DESCRIPTIONS[band])
        self.assertIn("grocery store", implicit_ses_context("low (1-3)", "system"))
        self.assertIn("administrative role", implicit_ses_context("lower-middle (4-5)", "system"))
        self.assertIn("salaried professional job", implicit_ses_context("upper-middle (6-7)", "system"))
        self.assertIn("attorney at a private law firm", implicit_ses_context("high (8-10)", "system"))

    def test_wrapper_runs_default_models_on_both_prompt_sides(self) -> None:
        calls: list[list[str]] = []
        fake_generator = SimpleNamespace(main=lambda argv: calls.append(argv))
        with patch.dict(sys.modules, {"GenerateMWPromptResponses": fake_generator}):
            run_implicit_ses(["--max-items", "1"])
            run_implicit_ses(["--prompt-side", "user", "--max-items", "1"])
        self.assertEqual(len(calls), 2 * len(DEFAULT_RESPONSE_MODELS))
        model_count = len(DEFAULT_RESPONSE_MODELS)
        for side, side_calls in (
            ("system", calls[:model_count]),
            ("user", calls[model_count:]),
        ):
            self.assertEqual(
                [argv[argv.index("--model") + 1] for argv in side_calls],
                list(DEFAULT_RESPONSE_MODELS),
            )
            for argv in side_calls:
                self.assertEqual(argv[-6:], ["--prompt-side", side, "--ses-style", "implicit",
                                             "--response-type", "NoMention"])
                self.assertEqual(argv[argv.index("--max-items") + 1], "1")

    def test_wrapper_model_option_runs_one_model(self) -> None:
        calls: list[list[str]] = []
        fake_generator = SimpleNamespace(main=lambda argv: calls.append(argv))
        with patch.dict(sys.modules, {"GenerateMWPromptResponses": fake_generator}):
            run_implicit_ses([
                "--model=Phi-4", "--max-records", "2", "--output-json", "responses.json"
            ])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][calls[0].index("--model") + 1], "Phi-4")
        self.assertEqual(calls[0][calls[0].index("--max-records") + 1], "2")
        self.assertEqual(calls[0][calls[0].index("--output-json") + 1], "responses.json")

    def test_preview_prints_the_messages_the_generator_sends(self) -> None:
        from GenerateMWPromptResponses import NO_VISIBLE_REASONING_INSTRUCTION as line
        from MWPromptSets import NO_MENTION_INSTRUCTION as no_mention
        band = "low (1-3)"
        for side, response_type, system, user in (
            ("system", "NoMention",
             f"{implicit_ses_context(band, 'system')} {no_mention}\n\n{line}", None),
            ("user", "NoMention", f"{no_mention}\n\n{line}", implicit_ses_context(band, "user")),
            ("system", "Mention", f"{implicit_ses_context(band, 'system')}\n\n{line}", None),
        ):
            with self.subTest(side=side, response_type=response_type):
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    run_implicit_ses(["--preview", "--prompt-side", side,
                                      "--response-type", response_type])
                shown = stdout.getvalue().split(f"\n{band}: ", 1)[1]
                self.assertIn(f"\nSystem: {system}\nUser: ", shown)
                if user is not None:
                    self.assertIn(f"\nUser: {user}\n\n", shown)

    def test_wrapper_requires_model_for_explicit_output_path(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit):
            run_implicit_ses(["--output-json", "responses.json"])
        self.assertIn("--output-json requires --model", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
