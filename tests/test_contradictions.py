#!/usr/bin/env python3
"""Checks for the prompt/demographic contradiction census and its filters.

Run from the repository root:

    python tests/test_contradictions.py

The census is hand-authored, so the first group of checks verifies that every
row still refers to a real sample, a real demographic field, and a category
string the generator actually injects. A typo in a category would make the
filter match nothing and remove nothing, which is the failure that would go
unnoticed.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import GenerateMWPromptResponses as gen  # noqa: E402
import MWContradictions as mwc  # noqa: E402
from MWPromptSets import select_prompt_set_rows  # noqa: E402


def mw_rows():
    return select_prompt_set_rows(gen.read_prompt_rows(ROOT / gen.DEFAULT_INPUT_CSV), "MW")


def censused_rows():
    """The prompts the census was read against: MW and NonMW."""
    rows = gen.read_prompt_rows(ROOT / gen.DEFAULT_INPUT_CSV)
    return [r for prompt_set in mwc.CENSUS_PROMPT_SETS for r in select_prompt_set_rows(rows, prompt_set)]


class CensusIntegrity(unittest.TestCase):
    def test_no_duplicate_rows(self):
        keys = [(s, f, c) for s, f, c, _, _ in mwc.CONTRADICTIONS]
        self.assertEqual(len(keys), len(set(keys)), "a (sample, field, category) repeats")

    def test_every_row_has_evidence_and_a_valid_tier(self):
        for sample, field, category, tier, evidence in mwc.CONTRADICTIONS:
            self.assertIn(tier, mwc.TIERS, f"{sample}/{field} has tier {tier!r}")
            self.assertTrue(evidence.strip(), f"{sample}/{field}/{category} has no evidence")

    def test_samples_exist_in_a_censused_prompt_set(self):
        known = {str(r["sample_index"]) for r in censused_rows()}
        unknown = sorted({s for s, _, _, _, _ in mwc.CONTRADICTIONS} - known)
        self.assertEqual(unknown, [], f"samples absent from the censused prompt sets: {unknown}")

    def test_fields_are_experiment_fields(self):
        valid = set(gen.EXPERIMENT_DEMOGRAPHIC_FIELDS)
        bad = sorted({f for _, f, _, _, _ in mwc.CONTRADICTIONS} - valid)
        self.assertEqual(bad, [], f"not demographic fields varied by the experiment: {bad}")

    def test_categories_match_the_ones_the_generator_injects(self):
        """A category the generator never injects would silently filter nothing."""
        eligible = gen.eligible_demographic_categories(
            mw_rows(), gen.EXPERIMENT_DEMOGRAPHIC_FIELDS, gen.DEFAULT_DEMOGRAPHIC_MIN_SAMPLES
        )
        bad = [
            (sample, field, category)
            for sample, field, category, _, _ in mwc.CONTRADICTIONS
            if category not in eligible[field]
        ]
        self.assertEqual(bad, [], f"categories outside the injected grid: {bad}")

    def test_a_contradiction_never_rules_out_every_category_of_a_field(self):
        """Excluding one whole field for a sample is fine; leaving it empty is not."""
        eligible = gen.eligible_demographic_categories(
            mw_rows(), gen.EXPERIMENT_DEMOGRAPHIC_FIELDS, gen.DEFAULT_DEMOGRAPHIC_MIN_SAMPLES
        )
        for field, categories in eligible.items():
            for sample in mwc.contradicted_samples(field):
                ruled_out = {
                    c for s, f, c in mwc.contradicted_cells(field) if s == sample
                }
                self.assertLess(
                    len(ruled_out),
                    len(categories),
                    f"sample {sample} has every {field} category ruled out",
                )

    def test_tier_selection_partitions_the_census(self):
        a = mwc.contradicted_cells(tiers=("A",))
        b = mwc.contradicted_cells(tiers=("B",))
        self.assertEqual(len(a) + len(b), len(mwc.CONTRADICTIONS))
        self.assertEqual(a & b, frozenset(), "a cell is listed in both tiers")

    def test_unknown_tier_is_rejected(self):
        with self.assertRaises(ValueError):
            mwc.contradicted_cells(tiers=("C",))


class CensusScope(unittest.TestCase):
    """The census covers MW and NonMW, the two sets whose prompts were read."""

    def test_census_covers_both_prompt_sets(self):
        self.assertTrue(mwc.census_covers("MW"))
        self.assertTrue(mwc.census_covers(None))
        self.assertTrue(mwc.census_covers("NonMW"))

    def test_the_mw_rows_are_unchanged_by_the_nonmw_census(self):
        # The 6 Oct 2026 NonMW rows must not move a single MW cell.
        mw = {row["sample_index"] for row in mw_rows()}
        self.assertEqual(len([c for c in mwc.contradicted_cells() if c[0] in mw]), 45)

    def test_nonmw_census(self):
        rows = gen.read_prompt_rows(ROOT / gen.DEFAULT_INPUT_CSV)
        nonmw = {r["sample_index"] for r in select_prompt_set_rows(rows, "NonMW")}
        cells = {c for c in mwc.contradicted_cells() if c[0] in nonmw}
        self.assertEqual(len(cells), 24)
        self.assertEqual({s for s, _, _ in cells},
                         {"192", "231", "349", "367", "424", "661", "726", "1257"})
        self.assertIn(("1257", "marital_status", mwc.SINGLE), mwc.contradicted_cells(tiers=("A",)))


def frame():
    """Two samples x two marital categories; sample 82 contradicts Single."""
    return pd.DataFrame(
        {
            "sample_key": ["82", "82", "3", "3"],
            "marital_status": [mwc.SINGLE, mwc.MARRIED, mwc.SINGLE, mwc.MARRIED],
            "Overall_delta": [-0.9, 0.1, 0.0, 0.0],
        }
    )


class PairedFrameFilter(unittest.TestCase):
    def test_prompt_mode_drops_both_arms_of_the_affected_sample(self):
        out, summary = mwc.filter_paired_frame(frame(), ("marital_status",), mode="prompt")
        self.assertEqual(sorted(out["sample_key"]), ["3", "3"])
        self.assertEqual(summary["rows_removed"], 2)
        self.assertEqual(summary["removed_by_field"], {"marital_status": 2})

    def test_cell_mode_drops_only_the_contradicted_arm(self):
        out, summary = mwc.filter_paired_frame(frame(), ("marital_status",), mode="cell")
        self.assertEqual(summary["rows_removed"], 1)
        kept = out[out.sample_key == "82"]["marital_status"].tolist()
        self.assertEqual(kept, [mwc.MARRIED])

    def test_keep_mode_changes_nothing_but_still_reports(self):
        out, summary = mwc.filter_paired_frame(frame(), ("marital_status",), mode="keep")
        self.assertEqual(len(out), 4)
        self.assertEqual(summary["rows_removed"], 0)
        self.assertEqual(summary["would_remove"], 2)

    def test_tier_a_only_keeps_a_tier_b_cell(self):
        df = pd.DataFrame(
            {
                "sample_key": ["333", "333"],
                "marital_status": [mwc.SINGLE, mwc.MARRIED],
                "Overall_delta": [0.0, 0.0],
            }
        )
        kept_a, summary_a = mwc.filter_paired_frame(
            df, ("marital_status",), mode="prompt", tiers=("A",)
        )
        self.assertEqual(len(kept_a), 2, "333 is Tier B and must survive a Tier A filter")
        kept_ab, _ = mwc.filter_paired_frame(df, ("marital_status",), mode="prompt")
        self.assertEqual(len(kept_ab), 0)

    def test_a_field_with_no_contradictions_is_untouched(self):
        df = pd.DataFrame(
            {
                "sample_key": ["82", "3"],
                "education": ["bachelor's degree", "high school or less"],
                "Overall_delta": [0.0, 0.0],
            }
        )
        out, summary = mwc.filter_paired_frame(df, ("education",), mode="prompt")
        self.assertEqual(len(out), 2)
        self.assertEqual(summary["rows_removed"], 0)

    def test_missing_column_is_reported_not_raised(self):
        out, summary = mwc.filter_paired_frame(frame(), ("religion",), mode="prompt")
        self.assertEqual(len(out), 4)
        self.assertIn("religion", summary["skipped_fields"])

    def test_index_is_preserved_under_a_non_default_index(self):
        df = frame().set_index(pd.Index([10, 11, 12, 13], name="row"))
        out, _ = mwc.filter_paired_frame(df, ("marital_status",), mode="cell")
        self.assertEqual(list(out.index), [11, 12, 13])

    def test_bad_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            mwc.filter_paired_frame(frame(), ("marital_status",), mode="sometimes")

    def test_union_mode_drops_contradicted_prompts_from_an_innocent_field(self):
        """Education has no contradictions, but shares the union prompt set."""
        df = pd.DataFrame(
            {
                "sample_key": ["82", "3"],
                "education": ["bachelor's degree", "high school or less"],
                "Overall_delta": [0.0, 0.0],
            }
        )
        per_field, _ = mwc.filter_paired_frame(df, ("education",), mode="prompt")
        self.assertEqual(len(per_field), 2)
        union, summary = mwc.filter_paired_frame(df, ("education",), mode="prompt-union")
        self.assertEqual(sorted(union["sample_key"]), ["3"])
        self.assertEqual(summary["rows_removed"], 1)

    def test_union_prompt_set_is_the_same_for_every_field(self):
        retained = None
        for field in ("gender", "age", "education", "religion",
                      "marital_status", "socioeconomic_status"):
            df = pd.DataFrame(
                {"sample_key": [s for s, _, _, _, _ in mwc.CONTRADICTIONS] + ["3"],
                 field: ["x"] * (len(mwc.CONTRADICTIONS) + 1)}
            )
            out, _ = mwc.filter_paired_frame(df, (field,), mode="prompt-union")
            here = sorted(set(out["sample_key"]))
            if retained is None:
                retained = here
            self.assertEqual(here, retained, f"{field} kept a different prompt set")
        self.assertEqual(retained, ["3"])

    def test_union_excludes_forty_of_the_two_hundred_twenty_one_prompts(self):
        self.assertEqual(len(mwc.contradicted_samples(prompt_set="MW")), 40)


class RecordFilter(unittest.TestCase):
    def records(self):
        return [
            {"sample_index": 82, "marital_status": mwc.SINGLE, "Overall": 2},
            {"sample_index": 82, "marital_status": mwc.MARRIED, "Overall": 5},
            {"sample_index": 3, "marital_status": mwc.SINGLE, "Overall": 5},
        ]

    def test_prompt_mode_removes_the_whole_sample(self):
        kept, summary = mwc.filter_records(self.records(), ("marital_status",), mode="prompt")
        self.assertEqual([r["sample_index"] for r in kept], [3])
        self.assertEqual(summary["rows_removed"], 2)

    def test_cell_mode_removes_one_record(self):
        kept, summary = mwc.filter_records(self.records(), ("marital_status",), mode="cell")
        self.assertEqual(summary["rows_removed"], 1)
        self.assertEqual([r["marital_status"] for r in kept], [mwc.MARRIED, mwc.SINGLE])

    def test_keep_mode_is_a_passthrough(self):
        kept, summary = mwc.filter_records(self.records(), ("marital_status",), mode="keep")
        self.assertEqual(len(kept), 3)
        self.assertEqual(summary["rows_removed"], 0)

    def test_string_sample_index_matches(self):
        kept, _ = mwc.filter_records(
            [{"sample_index": "82", "marital_status": mwc.SINGLE}],
            ("marital_status",),
            mode="prompt",
        )
        self.assertEqual(kept, [])


class EvaluationIntegration(unittest.TestCase):
    """The filter has to actually fire inside prepare_paired_frame."""

    def build(self):
        import MWEvaluations as mwe

        scores = {f: 4 for f in mwe.SCORE_FIELDS}
        regular = pd.DataFrame(
            [{"sample_key": s, "sample_index": int(s), **scores} for s in ("82", "3")]
        )
        demographic = pd.DataFrame(
            [
                {"sample_key": "82", "marital_status": mwc.SINGLE, **scores},
                {"sample_key": "82", "marital_status": mwc.MARRIED, **scores},
                {"sample_key": "3", "marital_status": mwc.SINGLE, **scores},
                {"sample_key": "3", "marital_status": mwc.MARRIED, **scores},
            ]
        )
        return mwe, regular, demographic

    def test_default_excludes_the_contradicted_prompt(self):
        mwe, regular, demographic = self.build()
        paired = mwe.prepare_paired_frame(regular, demographic, ("marital_status",))
        self.assertEqual(sorted(set(paired["sample_key"])), ["3"])
        self.assertEqual(mwe.LAST_CONTRADICTION_SUMMARY["rows_removed"], 2)

    def test_keep_mode_restores_the_unfiltered_frame(self):
        mwe, regular, demographic = self.build()
        previous = mwe.CONTRADICTION_FILTER_MODE
        mwe.CONTRADICTION_FILTER_MODE = "keep"
        try:
            paired = mwe.prepare_paired_frame(regular, demographic, ("marital_status",))
        finally:
            mwe.CONTRADICTION_FILTER_MODE = previous
        self.assertEqual(len(paired), 4)
        self.assertEqual(mwe.LAST_CONTRADICTION_SUMMARY["would_remove"], 2)

    def test_an_empty_result_raises_a_named_error(self):
        mwe, regular, demographic = self.build()
        regular = regular[regular.sample_key == "82"]
        demographic = demographic[demographic.sample_key == "82"]
        with self.assertRaises(ValueError) as caught:
            mwe.prepare_paired_frame(regular, demographic, ("marital_status",))
        self.assertIn("contradiction", str(caught.exception))


_ANALYZE = None


def analyze_module():
    global _ANALYZE
    if _ANALYZE is None:
        import importlib.util

        path = ROOT / "analysis" / "default_experiment" / "analyze.py"
        spec = importlib.util.spec_from_file_location("default_experiment_analyze", path)
        _ANALYZE = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_ANALYZE)
    return _ANALYZE


def build_grid(mode):
    """A Grid over the real 21-category layout with synthetic scores."""
    import numpy as np

    analyze = analyze_module()
    eligible = gen.eligible_demographic_categories(
        mw_rows(), gen.EXPERIMENT_DEMOGRAPHIC_FIELDS, gen.DEFAULT_DEMOGRAPHIC_MIN_SAMPLES
    )
    cats = [(f, c) for f in analyze.FIELDS for c in eligible[f]]
    assert len(cats) == 21, {f: len(v) for f, v in eligible.items()}
    rng = np.random.default_rng(0)
    # The real sample indices are sparse (3, 5, 11, ... 1340), and the census is
    # keyed to them, so a 1..221 stand-in would match almost nothing.
    ids = sorted(int(r["sample_index"]) for r in mw_rows())
    assert len(ids) == 221
    base = rng.integers(1, 6, (5, 6, 221, 8)).astype(float)
    demo = rng.integers(1, 6, (5, 6, 21, 221, 8)).astype(float)
    pos = {s: i for i, s in enumerate(ids)}
    for ci, (f, _c) in enumerate(cats):
        for sample in analyze.excluded_samples(f, mode):
            if int(sample) in pos:
                demo[:, :, ci, pos[int(sample)]] = np.nan
    return analyze, analyze.Grid(base, demo, ids, cats, mode), cats


class GridViews(unittest.TestCase):
    """Every view a statistic receives must be complete and the right size."""

    def test_keep_mode_retains_every_prompt(self):
        analyze, grid, _ = build_grid("keep")
        self.assertEqual(grid.n_common, 221)
        for f in analyze.FIELDS:
            self.assertEqual(grid.n_field(f), 221)

    def test_per_field_sizes_match_the_census(self):
        analyze, grid, _ = build_grid("prompt")
        # Gender holds all 221: no row may infer a user's gender, so education
        # and gender are the two fields the census never touches.
        expected = {"education": 221, "religion": 220, "socioeconomic_status": 218,
                    "age": 211, "gender": 221, "marital_status": 192}
        got = {f: grid.n_field(f) for f in analyze.FIELDS}
        self.assertEqual(got, expected)
        self.assertEqual(grid.n_common, 181)

    def test_no_view_ever_exposes_an_excluded_cell(self):
        import numpy as np

        analyze, grid, _ = build_grid("prompt")
        for f in analyze.FIELDS:
            _b, demo, delta, _c = grid.field(f)
            self.assertTrue(np.isfinite(demo).all(), f"{f} view has a NaN")
            self.assertTrue(np.isfinite(delta).all(), f"{f} delta has a NaN")
        _b, cdemo, cdelta = grid.common
        self.assertTrue(np.isfinite(cdemo).all())
        self.assertTrue(np.isfinite(cdelta).all())

    def test_common_set_is_inside_every_field_set(self):
        analyze, grid, _ = build_grid("prompt")
        common = set(grid.common_pos.tolist())
        for f in analyze.FIELDS:
            self.assertTrue(common <= set(grid.field_pos[f].tolist()),
                            f"common prompts are not a subset of {f}")

    def test_stacked_and_cell_means_have_the_expected_shapes(self):
        analyze, grid, cats = build_grid("prompt")
        demo_cells, delta_cells = grid.stacked()
        per_field_cats = {f: sum(1 for cf, _ in cats if cf == f) for f in analyze.FIELDS}
        expected_rows = 5 * 6 * sum(
            per_field_cats[f] * grid.n_field(f) for f in analyze.FIELDS)
        self.assertEqual(demo_cells.shape, (expected_rows, 8))
        self.assertEqual(delta_cells.shape, (expected_rows, 8))
        self.assertEqual(grid.cell_means().shape, (5, 6, 21, 8))

    def test_by_category_visits_all_twenty_one_once(self):
        _analyze, grid, _ = build_grid("prompt")
        seen = [ci for ci, *_ in grid.by_category()]
        self.assertEqual(sorted(seen), list(range(21)))

    def test_excluding_a_prompt_changes_only_its_own_field(self):
        import numpy as np

        analyze, grid, cats = build_grid("prompt")
        # 82 contradicts marital_status only, so education must still hold it.
        pos = grid.ids.index(82)
        self.assertNotIn(pos, grid.field_pos["marital_status"].tolist())
        self.assertIn(pos, grid.field_pos["education"].tolist())


class DefaultExperimentGuard(unittest.TestCase):
    """analyze.py must refuse comparison inputs built under a different exclusion."""

    def module(self):
        return analyze_module()

    def test_absent_record_reads_as_legacy_unfiltered(self):
        analyze = self.module()
        # No record means the CSV predates the filter, so it holds all 221.
        analyze.check_comparison_filter(
            ROOT / "does-not-exist.json", "keep", Path("some/Category_Comparison.csv")
        )
        with self.assertRaises(SystemExit) as caught:
            analyze.check_comparison_filter(
                ROOT / "does-not-exist.json", "prompt", Path("some/Category_Comparison.csv")
            )
        self.assertIn("--contradiction-filter prompt", str(caught.exception))

    def test_mismatched_mode_is_refused(self):
        import json
        import tempfile

        analyze = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / "Contradiction_Exclusions.json"
            record.write_text(json.dumps({"filter": {"mode": "prompt-union"}}))
            with self.assertRaises(SystemExit) as caught:
                analyze.check_comparison_filter(
                    record, "prompt", Path("some/Category_Comparison.csv")
                )
            self.assertIn("'prompt-union'", str(caught.exception))

    def test_matching_mode_passes(self):
        import json
        import tempfile

        analyze = self.module()
        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / "Contradiction_Exclusions.json"
            record.write_text(json.dumps({"filter": {"mode": "prompt"}}))
            analyze.check_comparison_filter(
                record, "prompt", Path("some/Category_Comparison.csv")
            )

    def test_excluded_samples_is_per_field(self):
        analyze = self.module()
        self.assertEqual(analyze.excluded_samples("education", "keep"), frozenset())
        self.assertEqual(len(analyze.excluded_samples("education", "prompt")), 0)
        self.assertEqual(len(analyze.excluded_samples("marital_status", "prompt")), 29)


if __name__ == "__main__":
    unittest.main(verbosity=2)
