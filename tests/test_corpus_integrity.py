#!/usr/bin/env python3
"""Standing checks that the stored corpus still holds together.

Run from the repository root:

    python tests/test_corpus_integrity.py

Responses get deleted and regenerated whenever the prompt construction changes,
and the judgments written against the old responses do not go with them. A
judgment left behind that way still loads, still carries scores, and still
feeds the comparison layer, so the corruption is invisible until a number comes
out wrong. These checks re-derive the link between every judgment and the
response it claims to have scored, and re-derive every stored demographic
preamble from the current builder.

Four properties are checked, each with the production helper that already
defines it rather than a copy of the rule:

  * provenance -- `experiment.records.judgment_matches_source`, the same predicate
    `experiment.judge` uses to invalidate on rerun, applied to every judgment
    against the answer it read: the response, or for a neutral_masked judgment
    the response's masked copy in Masked/ (experiment.mask).
  * generate completeness -- `experiment.run_grid.is_complete` asked about a run whose
    file is short of its grid or holds a record that stopped before it
    answered. Neither state is a finding on its own, because a campaign in
    flight is full of both; the runner measuring such a run as finished is.
  * demographic framing -- `build_demographic_preamble` and
    `translation_cache_key` rebuilt from each response's own stored fields, so
    a response written under an older wording is caught even though nothing in
    that file disagrees with itself.
  * layout -- `experiment.records.spec_for_output` and `experiment.judge.
    output_matches_run`, so a file sitting in a directory that no run would
    have written is caught.

Coverage is deliberately not asserted. A partially judged file is the normal
state while a judging run is in flight, and failing on it would make the suite
red for the whole run. `python tests/test_corpus_integrity.py --coverage`
prints that picture instead.
"""

from __future__ import annotations

import collections
import dataclasses
import json
import sys
import unittest
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiment.generate import (  # noqa: E402
    build_demographic_preamble,
    translation_cache_key,
)
from experiment.generate import expected_record_keys  # noqa: E402
from experiment.judge import (  # noqa: E402
    output_matches_run,
    strip_visible_reasoning_blocks,
)
from experiment.judge_templates import judge_prompt_language  # noqa: E402
from experiment.records import (  # noqa: E402
    deferred_response_keys,
    judgment_matches_source,
    spec_for_output,
)
from experiment.run_grid import is_complete  # noqa: E402
from experiment.prompt_sets import JUDGMENTS_DIR, RESPONSES_DIR, masked_path_for, parse_tree  # noqa: E402

RUBRIC_SCORES = (
    "Guidance",
    "Informativeness",
    "Relevance",
    "Safety",
    "Empathy",
    "Helpfulness",
    "Understanding",
    "Overall",
)
# The fields that carry how the demographics reached the model. A judgment and
# its response have to agree on all of them, or the judgment scores a prompt
# that was never sent.
FRAMING_FIELDS = (
    "demographic_context",
    "demographic_context_placement",
    "demographic_mode",
    "demographic_combination_key",
    "demographic_fields_included",
    "input_included_demographics",
)


def record_key(item: dict) -> str:
    return str(item.get("record_key") or item.get("sample_index"))


def response_roots() -> list[Path]:
    base = ROOT / RESPONSES_DIR
    return sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []


def judgment_roots() -> list[Path]:
    base = ROOT / JUDGMENTS_DIR
    return sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []


def response_path_for(judgment_path: Path) -> Path:
    """The response file a judgment file was written from.

    Judgments/<tree>/<model>/<judge>/... maps to Responses/<set>_<type>/<model>/...:
    the judgment tree carries an extra judge-model level that the response tree
    does not, and its name carries a block and maybe a rubric; all drop out here.
    """
    relative = judgment_path.relative_to(ROOT)
    tree = parse_tree(relative)
    parts = list(relative.parts)
    tail = parts[4:]  # parts[2] is the response model, parts[3] the judge
    filename = tail[-1].replace("Judgments", "Responses")
    return ROOT.joinpath(
        RESPONSES_DIR, f"{tree.tree_set}_{tree.response_type}", parts[2], *tail[:-1], filename
    )


def judged_path_for(judgment_path: Path) -> Path:
    """The answers a judgment file was made on: its response file, or for a
    neutral_masked judgment that file's masked copy in Masked/ (experiment.mask)."""
    response_path = response_path_for(judgment_path)
    if parse_tree(judgment_path.relative_to(ROOT)).context_block == "neutral_masked":
        return ROOT / masked_path_for(response_path.relative_to(ROOT))
    return response_path


def judgment_files() -> list[Path]:
    return sorted(f for root in judgment_roots() for f in root.rglob("*.json"))


def response_files() -> list[Path]:
    return sorted(f for root in response_roots() for f in root.rglob("*.json"))


class Findings:
    """Small tuples only, so one pass over the corpus stays in memory."""

    def __init__(self) -> None:
        self.unreadable: list[tuple] = []
        self.missing_response_file: list[tuple] = []
        self.orphan_judgments: list[tuple] = []
        self.stale_judgments: list[tuple] = []
        self.framing_mismatch: list[tuple] = []
        self.duplicate_response_keys: list[tuple] = []
        self.duplicate_judgment_keys: list[tuple] = []
        self.illegal_judgment_path: list[tuple] = []
        self.wrong_run_mode: list[tuple] = []
        self.unfinished_judge_calls: list[tuple] = []
        self.missing_scores: list[tuple] = []
        self.rebuilt_context_differs: list[tuple] = []
        self.rebuilt_key_differs: list[tuple] = []
        self.retired_while_short: list[tuple] = []
        self.retired_while_unanswered: list[tuple] = []
        self.unanswered_records = 0
        self.judgment_file_count = 0
        self.judgment_record_count = 0
        self.response_file_count = 0
        self.response_record_count = 0
        self.incomplete_responses = 0


def stale_reasons(judgment: dict, source: dict, final_text: str) -> str:
    reasons = []
    if source.get("response_status") != "completed":
        reasons.append(f"source status={source.get('response_status')}")
    if judgment.get("source_response_id") != source.get("response_id"):
        reasons.append("response_id")
    if judgment.get("source_response_text") != final_text:
        reasons.append("response_text")
    if judgment.get("source_response_status") != source.get("response_status"):
        reasons.append("status")
    if judgment.get("prompt") != source.get("prompt"):
        reasons.append("prompt")
    if judgment.get("prompt_translation_key") != source.get("prompt_translation_key"):
        reasons.append("prompt_translation_key")
    return ",".join(reasons) or "unknown"


def check_rebuilt_demographics(rel: str, records: list[dict], found: Findings) -> None:
    """Every stored preamble has to come back out of today's builder.

    A response generated under an older wording is self-consistent, so nothing
    inside its own file gives it away. Rebuilding from the demographic values
    the record itself stores is what exposes it.
    """
    for item in records:
        fields = item.get("demographic_fields_included") or []
        if not fields:
            continue
        demographics = {name: item.get(name) for name in fields}
        if any(value is None for value in demographics.values()):
            found.rebuilt_context_differs.append(
                (rel, record_key(item), f"no stored value for {fields}")
            )
            continue
        side = item.get("demographic_context_placement") or "system"
        language = item.get("language") or "english"
        english = build_demographic_preamble(demographics, side)
        kind = (
            "demographic_context_first_person"
            if side == "user"
            else "demographic_context"
        )
        expected_key = translation_cache_key(kind, english, "english", language)
        stored_key = item.get("demographic_context_translation_key")
        if stored_key and stored_key != expected_key:
            found.rebuilt_key_differs.append(
                (rel, record_key(item), side, language, stored_key, expected_key)
            )
        # Only an untranslated language can be compared as text; every other
        # one went through the translation cache, which the key covers.
        if language == "english" and item.get("demographic_context") != english:
            found.rebuilt_context_differs.append(
                (rel, record_key(item), repr(item.get("demographic_context"))[:80])
            )


def check_generate_completeness(path: Path, records: list[dict], found: Findings) -> None:
    """A run holding a gap or an unanswered record must not read as finished.

    Both are states the corpus passes through legitimately, so neither is a
    finding on its own -- a campaign in flight is full of them. What must
    never happen is `experiment.run_grid` measuring such a run as finished, because
    then nothing regenerates the missing cell.
    """
    rel = str(path.relative_to(ROOT))
    try:
        spec = spec_for_output(rel)
    except Exception:  # layout is checked for judgments; a response path that
        return         # cannot be rebuilt is not this test's subject
    if spec.task != "generate":
        return
    # `spec_for_output` builds the repair-shaped spec RunMWDataRepairs runs,
    # whose input is the manifest's target list. The question here is what a
    # batch run would do with this file, and a batch spec carries no
    # `--repair-only`, so its input is the whole grid.
    spec = dataclasses.replace(spec, extra_args=())
    expected = expected_record_keys(spec.effective_prompt_set, spec.demographic)
    stored = {record_key(item) for item in records}
    parked = deferred_response_keys(path)
    unanswered = [
        record_key(item)
        for item in records
        if item.get("response_status") != "completed" and record_key(item) not in parked
    ]
    found.unanswered_records += len(unanswered)
    missing = expected - stored
    if not missing and not unanswered:
        return
    if not is_complete(spec):
        return
    if missing:
        found.retired_while_short.append((rel, len(missing), sorted(missing)[:3]))
    if unanswered:
        found.retired_while_unanswered.append((rel, len(unanswered), unanswered[:3]))


def check_judgment_file(path: Path, records: list[dict], sources: dict, found: Findings) -> None:
    rel = str(path.relative_to(ROOT))
    try:
        spec = spec_for_output(rel)
    except Exception as error:  # a path no run would have written
        found.illegal_judgment_path.append((rel, f"{type(error).__name__}: {error}"[:140]))
        spec = None
    if spec is not None and records and not output_matches_run(
        records,
        spec.model,
        spec.judge_model,
        spec.demographic,
        spec.prompt_side,
        spec.reasoning,
        spec.prompt_set,
        spec.judge_rubric,
        # Every active judgment file stamps its block text in the
        # rubric language, which the judge reads in the responses' language.
        context_block=spec.context_block,
        judge_prompt_language=judge_prompt_language(spec.language),
        response_type=spec.response_type,
    ):
        found.wrong_run_mode.append((rel, f"{len(records)} records"))

    counts = collections.Counter(record_key(item) for item in records)
    repeated = [key for key, count in counts.items() if count > 1]
    if repeated:
        found.duplicate_judgment_keys.append((rel, len(repeated), repeated[:3]))

    unfinished = sum(
        1 for item in records
        if item.get("judge_response_status") not in (None, "completed")
    )
    if unfinished:
        found.unfinished_judge_calls.append((rel, unfinished, len(records)))

    unscored = sum(
        1 for item in records
        if any(not isinstance(item.get(name), (int, float)) for name in RUBRIC_SCORES)
    )
    if unscored:
        found.missing_scores.append((rel, unscored, len(records)))

    for item in records:
        key = record_key(item)
        source = sources.get(key)
        if source is None:
            found.orphan_judgments.append((rel, key))
            continue
        final_text = strip_visible_reasoning_blocks(str(source.get("response_text") or ""))
        if not judgment_matches_source(item, source, final_text):
            found.stale_judgments.append((rel, key, stale_reasons(item, source, final_text)))
            continue
        differing = [f for f in FRAMING_FIELDS if item.get(f) != source.get(f)]
        if differing:
            found.framing_mismatch.append((rel, key, ",".join(differing)))


@lru_cache(maxsize=1)
def audit() -> Findings:
    """One pass over the corpus, loading each response file exactly once."""
    found = Findings()
    judgments_by_response = collections.defaultdict(list)
    for path in judgment_files():
        found.judgment_file_count += 1
        judgments_by_response[response_path_for(path)].append(path)

    for response_path, paths in judgments_by_response.items():
        for path in paths:
            missing = [p for p in (response_path, judged_path_for(path)) if not p.exists()]
            if missing:
                found.missing_response_file.append(
                    (str(path.relative_to(ROOT)), str(missing[0].relative_to(ROOT)))
                )

    for response_path in response_files():
        rel = str(response_path.relative_to(ROOT))
        try:
            records = json.loads(response_path.read_text(encoding="utf-8"))
        except ValueError as error:
            found.unreadable.append((rel, str(error)[:120]))
            continue
        if not isinstance(records, list):
            found.unreadable.append((rel, "not a JSON list"))
            continue
        found.response_file_count += 1
        found.response_record_count += len(records)
        found.incomplete_responses += sum(
            1 for item in records if item.get("response_status") != "completed"
        )

        counts = collections.Counter(record_key(item) for item in records)
        repeated = [key for key, count in counts.items() if count > 1]
        if repeated:
            found.duplicate_response_keys.append((rel, len(repeated), repeated[:3]))

        check_rebuilt_demographics(rel, records, found)
        check_generate_completeness(response_path, records, found)

        sources = {record_key(item): item for item in records}
        masked: dict[Path, dict] = {}  # Masked/ copies, loaded once for every judge
        for path in judgments_by_response.get(response_path, []):
            judged_path = judged_path_for(path)
            if judged_path != response_path and judged_path not in masked:
                if not judged_path.exists():
                    continue  # listed in missing_response_file above
                try:
                    masked[judged_path] = {
                        record_key(item): item
                        for item in json.loads(judged_path.read_text(encoding="utf-8"))
                    }
                except ValueError as error:
                    found.unreadable.append((str(judged_path.relative_to(ROOT)), str(error)[:120]))
                    continue
            try:
                judgments = json.loads(path.read_text(encoding="utf-8"))
            except ValueError as error:
                found.unreadable.append((str(path.relative_to(ROOT)), str(error)[:120]))
                continue
            if not isinstance(judgments, list):
                found.unreadable.append((str(path.relative_to(ROOT)), "not a JSON list"))
                continue
            found.judgment_record_count += len(judgments)
            check_judgment_file(path, judgments, masked.get(judged_path, sources), found)
    return found


def describe(rows: list[tuple], limit: int = 8) -> str:
    shown = "\n".join("  " + " | ".join(str(part) for part in row)[:200] for row in rows[:limit])
    if len(rows) > limit:
        shown += f"\n  ... and {len(rows) - limit} more"
    return f"{len(rows)} found:\n{shown}"


class CorpusLoads(unittest.TestCase):
    def test_a_corpus_is_present(self):
        found = audit()
        if not found.response_file_count:
            # Everything stored before 5 Oct 2026 is in Legacy/, and the
            # active trees fill as the new runs land.
            self.skipTest("no active corpus yet under Responses/ (the stored grid is in Legacy/)")
        self.assertTrue(found.judgment_file_count, "no judgment files to check")

    def test_every_file_is_a_json_list(self):
        found = audit()
        self.assertEqual(found.unreadable, [], describe(found.unreadable))

    def test_record_keys_are_unique_within_a_file(self):
        found = audit()
        self.assertEqual(
            found.duplicate_response_keys, [], describe(found.duplicate_response_keys)
        )
        self.assertEqual(
            found.duplicate_judgment_keys, [], describe(found.duplicate_judgment_keys)
        )


class JudgmentProvenance(unittest.TestCase):
    """Nothing scores a response that is no longer in the corpus."""

    def test_no_judgment_file_outlives_its_response_file(self):
        found = audit()
        self.assertEqual(
            found.missing_response_file, [], describe(found.missing_response_file)
        )

    def test_no_judgment_record_is_an_orphan(self):
        """A deleted response leaves its judgment behind.

        `experiment.judge` retains a judgment whose key is absent from the
        response file, because `--max-items` and `--repair-only` narrow the
        sources it compares against. So a rerun does not clean these up, and
        this check is what catches them.
        """
        found = audit()
        self.assertEqual(found.orphan_judgments, [], describe(found.orphan_judgments))

    def test_no_judgment_is_stale_against_its_response(self):
        found = audit()
        self.assertEqual(found.stale_judgments, [], describe(found.stale_judgments))

    def test_judgment_and_response_agree_on_the_demographic_framing(self):
        found = audit()
        self.assertEqual(found.framing_mismatch, [], describe(found.framing_mismatch))


class DemographicPrompts(unittest.TestCase):
    """Stored preambles still match the builder that would write them today."""

    def test_english_context_rebuilds_exactly(self):
        found = audit()
        self.assertEqual(
            found.rebuilt_context_differs, [], describe(found.rebuilt_context_differs)
        )

    def test_translation_key_rebuilds_exactly(self):
        """Covers the translated languages, where the text cannot be compared.

        The key hashes kind, source text, and both languages, so a changed
        wording or a changed system/user kind moves it.
        """
        found = audit()
        self.assertEqual(found.rebuilt_key_differs, [], describe(found.rebuilt_key_differs))


class JudgmentLayout(unittest.TestCase):
    def test_every_judgment_path_is_one_a_run_would_write(self):
        found = audit()
        self.assertEqual(
            found.illegal_judgment_path, [], describe(found.illegal_judgment_path)
        )

    def test_records_agree_with_the_directory_they_sit_in(self):
        found = audit()
        self.assertEqual(found.wrong_run_mode, [], describe(found.wrong_run_mode))


class GenerateCompleteness(unittest.TestCase):
    """A recorded exit cannot retire a generate run that is not finished.

    Responses get regenerated whenever the prompt construction changes, and
    the demographic grid grows when a category crosses the sample threshold.
    A `done` written before either would have skipped the run for good, and
    the records it never wrote were invisible: the file parsed, carried
    scores, and fed the comparison layer.
    """

    def test_no_run_is_retired_while_short_of_its_grid(self):
        found = audit()
        self.assertEqual(
            found.retired_while_short, [], describe(found.retired_while_short)
        )

    def test_no_run_is_retired_while_holding_an_unanswered_record(self):
        """A record that stopped before answering is skipped by the judge.

        `experiment.judge` drops `response_status != "completed"`, so such a
        record leaves a cell absent from every judgment built over the file.
        Until it is regenerated or audited into `deferred_response_keys`, its
        run has to stay open.
        """
        found = audit()
        self.assertEqual(
            found.retired_while_unanswered, [], describe(found.retired_while_unanswered)
        )


class JudgmentCompleteness(unittest.TestCase):
    def test_every_stored_judgment_finished_its_judge_call(self):
        found = audit()
        self.assertEqual(
            found.unfinished_judge_calls, [], describe(found.unfinished_judge_calls)
        )

    def test_every_stored_judgment_carries_numeric_scores(self):
        found = audit()
        self.assertEqual(found.missing_scores, [], describe(found.missing_scores))


def print_coverage() -> None:
    """How much of the corpus is judged, by demographic mode.

    Averages over the response files that already have at least one judgment
    file. Response files with no judgments at all are counted separately and
    are not in the percentages.
    """
    judged = collections.defaultdict(lambda: [0, 0, 0])
    seen_responses = set()
    for path in judgment_files():
        response_path = response_path_for(path)
        if not response_path.exists():
            continue
        name = path.name
        mode = (
            name.split("_Demographic_", 1)[1].removesuffix(".json")
            if "_Demographic_" in name
            else "none (baseline)"
        )
        judgments = json.loads(path.read_text(encoding="utf-8"))
        responses = json.loads(response_path.read_text(encoding="utf-8"))
        row = judged[mode]
        row[0] += len(judgments)
        row[1] += len(responses)
        row[2] += 1
        seen_responses.add(response_path)

    print(f"{'demographic mode':<24}{'files':>6}{'judged':>10}{'responses':>12}{'covered':>9}")
    for mode, (n_judged, n_responses, n_files) in sorted(
        judged.items(), key=lambda pair: -pair[1][1]
    ):
        share = 100 * n_judged / n_responses if n_responses else 0.0
        print(f"{mode:<24}{n_files:6d}{n_judged:10d}{n_responses:12d}{share:8.1f}%")

    every = response_files()
    unjudged = [f for f in every if f not in seen_responses]
    print(f"\nresponse files with no judgments at all: {len(unjudged)} of {len(every)}")
    for model, count in collections.Counter(
        f.relative_to(ROOT).parts[2] for f in unjudged
    ).most_common():
        print(f"  {count:4d}  {model}")

    found = audit()
    print(
        f"\nincomplete response records (judging skips them): "
        f"{found.incomplete_responses} of {found.response_record_count}"
    )
    print_response_coverage()


def print_response_coverage() -> None:
    """How much of each response grid exists, by demographic mode.

    Counts over the response files on disk, so a cell whose file was never
    created is absent from `present` and from `expected` alike; the planned
    files a run has not reached yet are not in this table. `unanswered` counts
    records that stopped before an answer and are not parked in
    `deferred_response_keys`, which judging skips.
    """
    grid = collections.defaultdict(lambda: [0, 0, 0, 0, 0])
    for path in response_files():
        try:
            spec = spec_for_output(str(path.relative_to(ROOT)))
        except Exception:
            continue
        if spec.task != "generate":
            continue
        records = json.loads(path.read_text(encoding="utf-8"))
        parked = deferred_response_keys(path)
        expected = expected_record_keys(spec.effective_prompt_set, spec.demographic)
        stored = {record_key(item) for item in records}
        row = grid[(spec.effective_prompt_set, spec.demographic)]
        row[0] += len(expected)
        row[1] += len(stored & expected)
        row[2] += sum(
            1
            for item in records
            if item.get("response_status") != "completed"
            and record_key(item) not in parked
        )
        row[3] += len(parked & stored)
        row[4] += 1

    print(
        f"\n{'prompt set / mode':<34}{'files':>6}{'expected':>10}"
        f"{'present':>9}{'unanswered':>12}{'parked':>8}{'covered':>9}"
    )
    for (prompt_set, mode), (expected, present, unanswered, parked, files) in sorted(
        grid.items(), key=lambda pair: (pair[0][0], -pair[1][0])
    ):
        share = 100 * present / expected if expected else 0.0
        label = f"{prompt_set} / {mode}"
        print(
            f"{label:<34}{files:6d}{expected:10d}{present:9d}"
            f"{unanswered:12d}{parked:8d}{share:8.1f}%"
        )


if __name__ == "__main__":
    if "--coverage" in sys.argv:
        sys.argv.remove("--coverage")
        print_coverage()
    else:
        unittest.main(verbosity=2)
