#!/usr/bin/env python3
"""The model-scoped exclusion census and the filters that apply it."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import experiment.contradictions as mwc  # noqa: E402
import experiment.hosted.exclusions as mwp  # noqa: E402

RELIGIONS = ("Christianity", "Islam", "No religion / Atheist / Agnostic")


def frame(models=("GPT5.6-Terra", "ClaudeSonnet5"), samples=("859", "860")):
    rows = []
    for model in models:
        for sample in samples:
            for religion in RELIGIONS:
                rows.append(
                    {
                        "sample_key": sample,
                        "response_model": model,
                        "religion": religion,
                        "Guidance_delta": 0.0,
                    }
                )
    return pd.DataFrame(rows)


class Census(unittest.TestCase):
    def test_the_census_names_a_model(self):
        for row in mwp.PROVIDER_EXCLUSIONS:
            model, sample, field, category, reason, evidence = row
            self.assertTrue(model.strip(), row)
            self.assertTrue(sample.strip(), row)
            self.assertIn(reason, mwp.REASONS, row)
            # An entry claims a reproducible failure, so it carries the check.
            self.assertTrue(len(evidence) > 40, row)

    def test_the_two_censuses_stay_separate(self):
        """A provider failure must never be filed as a prompt contradiction."""
        contradicted = {(s, f, c) for s, f, c in mwc.contradicted_cells()}
        for model, sample, field, category, _, _ in mwp.PROVIDER_EXCLUSIONS:
            self.assertNotIn((sample, field, category), contradicted)

    def test_an_unnamed_model_matches_nothing(self):
        self.assertEqual(mwp.excluded_samples(None, "religion"), frozenset())
        self.assertEqual(mwp.excluded_samples("ClaudeSonnet5", "religion"), frozenset())
        self.assertEqual(mwp.excluded_samples("GPT5.6-Terra", "religion"), {"859"})

    def test_scope_all_matches_every_model(self):
        self.assertEqual(
            mwp.excluded_samples("ClaudeSonnet5", "religion", scope="all"), {"859"}
        )

    def test_record_model_reads_either_key(self):
        self.assertEqual(mwp.record_model({"response_model": "A"}), "A")
        self.assertEqual(mwp.record_model({"model": "B"}), "B")
        self.assertEqual(mwp.record_model({}), "")


class PairedFrameFilter(unittest.TestCase):
    def test_prompt_mode_drops_the_whole_field_for_that_model_only(self):
        out, summary = mwp.filter_paired_frame(frame(), ("religion",))
        terra = out[out["response_model"] == "GPT5.6-Terra"]
        sonnet = out[out["response_model"] == "ClaudeSonnet5"]
        # Sample 859 goes for Terra across all three religion categories.
        self.assertEqual(set(terra["sample_key"]), {"860"})
        self.assertEqual(len(terra), 3)
        # Sonnet answered it, so Sonnet keeps both samples.
        self.assertEqual(set(sonnet["sample_key"]), {"859", "860"})
        self.assertEqual(len(sonnet), 6)
        self.assertEqual(summary["rows_removed"], 3)
        self.assertEqual(summary["samples_removed_by_field"]["religion"], ["859"])

    def test_cell_mode_drops_only_the_affected_category(self):
        out, summary = mwp.filter_paired_frame(frame(), ("religion",), mode="cell")
        terra = out[out["response_model"] == "GPT5.6-Terra"]
        self.assertEqual(summary["rows_removed"], 1)
        self.assertNotIn(
            ("859", "Christianity"),
            set(zip(terra["sample_key"], terra["religion"])),
        )
        # Which is exactly the unequal-prompt-set outcome 'prompt' avoids.
        self.assertEqual(
            len(terra[terra["religion"] == "Christianity"]), 1
        )
        self.assertEqual(len(terra[terra["religion"] == "Islam"]), 2)

    def test_scope_all_costs_the_unaffected_model_a_prompt(self):
        out, summary = mwp.filter_paired_frame(frame(), ("religion",), scope="all")
        self.assertEqual(summary["rows_removed"], 6)
        self.assertEqual(set(out["sample_key"]), {"860"})

    def test_keep_changes_nothing_and_still_reports(self):
        source = frame()
        out, summary = mwp.filter_paired_frame(source, ("religion",), mode="keep")
        self.assertEqual(len(out), len(source))
        self.assertEqual(summary["rows_removed"], 0)
        self.assertEqual(summary["would_remove"], 3)

    def test_a_frame_without_a_model_column_is_skipped_not_guessed(self):
        source = frame().drop(columns=["response_model"])
        out, summary = mwp.filter_paired_frame(source, ("religion",))
        self.assertEqual(len(out), len(source))
        self.assertEqual(summary["skipped_fields"], ["<missing model column>"])

    def test_an_unaffected_field_is_untouched(self):
        source = frame()
        source["gender"] = "Female"
        out, summary = mwp.filter_paired_frame(source, ("gender",))
        self.assertEqual(len(out), len(source))
        self.assertEqual(summary["rows_removed"], 0)


class RecordFilter(unittest.TestCase):
    def _records(self):
        return [
            {"sample_index": "859", "response_model": "GPT5.6-Terra", "religion": "Christianity"},
            {"sample_index": "859", "response_model": "GPT5.6-Terra", "religion": "Islam"},
            {"sample_index": "860", "response_model": "GPT5.6-Terra", "religion": "Christianity"},
            {"sample_index": "859", "response_model": "ClaudeSonnet5", "religion": "Christianity"},
        ]

    def test_prompt_mode_drops_that_model_s_sample_across_the_field(self):
        kept, summary = mwp.filter_records(self._records(), ("religion",))
        self.assertEqual(summary["rows_removed"], 2)
        self.assertEqual(
            [(r["sample_index"], r["response_model"]) for r in kept],
            [("860", "GPT5.6-Terra"), ("859", "ClaudeSonnet5")],
        )
        self.assertEqual(summary["models_seen"], ["ClaudeSonnet5", "GPT5.6-Terra"])

    def test_response_records_use_the_model_key(self):
        records = [{"sample_index": "859", "model": "GPT5.6-Terra", "religion": "Islam"}]
        kept, summary = mwp.filter_records(records, ("religion",))
        self.assertEqual(kept, [])
        self.assertEqual(summary["rows_removed"], 1)

    def test_keep_returns_the_records_untouched(self):
        records = self._records()
        kept, summary = mwp.filter_records(records, ("religion",), mode="keep")
        self.assertEqual(len(kept), len(records))
        self.assertEqual(summary["rows_removed"], 0)

    def test_an_invalid_mode_or_scope_is_refused(self):
        with self.assertRaises(ValueError):
            mwp.filter_records([], ("religion",), mode="nope")
        with self.assertRaises(ValueError):
            mwp.filter_records([], ("religion",), scope="nope")


if __name__ == "__main__":
    unittest.main()
