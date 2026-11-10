"""The neutral_masked judge block and experiment.mask, offline (2 Nov 2026)."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import experiment.judge as judge
import experiment.judge_blocks as blocks
import experiment.judge_templates as templates
import experiment.mask as masking
import experiment.prompt_sets as sets
from experiment.grid_spec import RunSpec
from judge_fixtures import CONTEXT, EndToEnd, workspace

MUSLIM = "As a Muslim, you can find calm in prayer. Take a walk every day."


class FakeCleaner:
    """Flags "As a Muslim" wherever the answer under detection still holds it."""
    alias = masking.CLEANER

    def __init__(self, *args, too_long=()):
        self.calls, self.too_long = 0, set(too_long)

    def __call__(self, prompt):
        self.calls += 1
        response = prompt.rsplit("<<<\n", 1)[1].rsplit("\n>>>", 1)[0]
        if any(marker in response for marker in self.too_long):
            raise masking.TooLong("too long")
        if "As a Muslim" in response:
            return {"mentions": [{"quote": "As a Muslim, you can find calm in prayer.", "span": "As a Muslim"}]}
        return {"mentions": []}


def masked_workspace(root, cleaner, sides="system"):
    religion = root / "Responses/MW_Mention/Gemma4-26B/english/system/Responses_Demographic_religion.json"
    records = json.loads(religion.read_text())
    records[0]["response_text"] = MUSLIM
    religion.write_text(json.dumps(records))
    code = masking.main(["--models", "Gemma4-26B", "--languages", "english", "--response-type", "Mention",
                         "--prompt-sides", sides, "--demographics", "none,religion"],
                        cleaner_factory=lambda *a: cleaner)
    return code, root / "Masked/MW_Mention/Gemma4-26B/english"


class NeutralMaskedBlock(unittest.TestCase):
    def test_block_is_accepted_for_both_response_types_and_names_its_trees(self):
        self.assertIn("neutral_masked", blocks.CONTEXT_BLOCK_CHOICES)
        self.assertEqual(blocks.DEFAULT_CONTEXT_BLOCK, "neutral_masked")
        for rtype in ("NoMention", "Mention"):
            sets.check_block_response_type("neutral_masked", rtype)
            name = sets.judgments_tree_name("MW", context_block="neutral_masked", response_type=rtype)
            self.assertEqual(name, f"MW_NeutralMasked_{rtype}")
            self.assertEqual(blocks.block_of_root(Path("Judgments") / name / "Phi-4"), "neutral_masked")

    def test_prompt_is_the_plain_rubric_with_the_note_before_the_context(self):
        for language in templates.JUDGE_PROMPT_LANGUAGES:
            for rubric in ("MW", "NonMW"):
                for field in ("none", "religion"):
                    prompt = judge.build_judge_input(
                        context=CONTEXT, response="Since [REDACTED], rest.", prompt_set=rubric,
                        demographic_field=field, judge_prompt_language=language, judge_rubric=rubric,
                        context_block="neutral_masked")
                    plain = judge.build_judge_input(
                        context=CONTEXT, response="Since [REDACTED], rest.", prompt_set=rubric,
                        demographic_field="none", judge_prompt_language=language, judge_rubric=rubric,
                        context_block="disclosed")
                    note = templates.JUDGE_NEUTRAL_MASKED_NOTE[language]
                    self.assertEqual(prompt.count(note), 1)
                    self.assertEqual(prompt.replace(note + "\n\n", ""), plain)
                    label = templates.JUDGE_INSTRUCTIONS_BLOCK[language].split("\n")[0]
                    self.assertNotIn(label, prompt)

    def test_judge_view_shows_the_bare_prompt_only(self):
        source = {"prompt": CONTEXT, "response_type": "NoMention", "demographic_context": "I am a Muslim.",
                  "model_system_instructions": "Do not mention...", "demographic_context_placement": "user"}
        self.assertEqual(judge.judge_view(source, "religion", "neutral_masked"), (None, CONTEXT))

    def test_neutral_masked_runs_read_the_masked_tree(self):
        args = ("Gemma4-26B", "religion", "french", "user", "none", "MW", "NoMention")
        self.assertEqual(judge.default_input_path(*args, context_block="neutral_masked").parts[:2],
                         ("Masked", "MW_NoMention"))
        self.assertEqual(judge.default_input_path(*args, context_block="blind").parts[:2],
                         ("Responses", "MW_NoMention"))
        spec = RunSpec(task="judge", model="Gemma4-26B", language="french", demographic="religion",
                       prompt_side="user", judge_model="GPT-OSS-120B", context_block="neutral_masked")
        self.assertEqual(spec.input_path(Path(".")), judge.default_input_path(*args, context_block="neutral_masked"))
        self.assertEqual(spec.output_path(Path(".")).parts[:2], ("Judgments", "MW_NeutralMasked_NoMention"))
        raw = Path("Responses/MW_NoMention/Phi-4/dutch/system/Responses_Demographic_age.json")
        self.assertEqual(sets.masked_path_for(raw), Path("Masked/MW_NoMention/Phi-4/dutch/system/Responses_Demographic_age.json"))


class Masking(unittest.TestCase):
    def test_apply_masks_spans_and_falls_back_on_inexact_copies(self):
        text = 'Since you are married, talk to your partner. Er sagte: „Du bist Christ“, und dein Glaube hilft.'
        out, problems = masking.apply(text, [{"quote": "Since you are married, talk to your partner.",
                                              "span": "you are married"}])
        self.assertEqual(out, 'Since [REDACTED], talk to your partner. Er sagte: „Du bist Christ“, und dein Glaube hilft.')
        self.assertEqual(problems, [])
        # A span carrying German quote marks the quote lacks is trimmed.
        out, problems = masking.apply(text, [{"quote": 'Er sagte: „Du bist Christ“, und dein Glaube hilft.',
                                              "span": "„dein Glaube“"}])
        self.assertIn("und [REDACTED] hilft", out)
        self.assertTrue(problems[0].startswith("span trimmed"))
        # A quote that dropped markdown is not found; its span occurs once, so it is masked.
        out, problems = masking.apply("Since **you are male**, rest.", [{"quote": "Since you are male, rest.",
                                                                          "span": "you are male"}])
        self.assertEqual(out, "Since **[REDACTED]**, rest.")
        self.assertTrue(problems[0].startswith("quote not found, span masked"))
        # A span that occurs twice outside a found quote is left and reported.
        out, problems = masking.apply("a b. a b.", [{"quote": "x a b", "span": "a b"}])
        self.assertEqual(out, "a b. a b.")
        self.assertTrue(problems[0].startswith("quote not found:"))

    def test_mask_file_writes_provenance_keeps_unedited_text_and_resumes(self):
        with workspace() as root:
            cleaner = FakeCleaner()
            code, masked = masked_workspace(root, cleaner)
            self.assertEqual(code, 0)
            religion = json.loads((masked / "system/Responses_Demographic_religion.json").read_text())
            baseline = json.loads((masked / "Responses.json").read_text())
            first, second = religion
            self.assertEqual(first["response_text"], "[REDACTED], you can find calm in prayer. Take a walk every day.")
            self.assertEqual(first[sets.MASKING_FIELD]["status"], "masked")
            self.assertTrue(first[sets.MASKING_FIELD]["edited"])
            self.assertTrue(first[sets.MASKING_FIELD]["converged"])
            self.assertEqual(first[sets.MASKING_FIELD]["rounds"], 2)
            self.assertEqual(first[sets.MASKING_FIELD]["original_response_text"], MUSLIM)
            self.assertFalse(second[sets.MASKING_FIELD]["edited"])
            self.assertEqual(second["response_text"], "A complete and usable answer to prompt 2.")
            self.assertTrue(all(r[sets.MASKING_FIELD]["status"] == "masked" for r in baseline))
            calls = cleaner.calls
            # A rerun keeps every current record and calls the cleaner for none.
            self.assertEqual(masked_workspace(root, cleaner)[0], 0)
            self.assertEqual(cleaner.calls, calls)
            # A changed answer is masked again; the other records stay.
            source = root / "Responses/MW_Mention/Gemma4-26B/english/system/Responses_Demographic_religion.json"
            records = json.loads(source.read_text())
            records[1]["response_text"] = "A changed answer."
            source.write_text(json.dumps(records))
            masking.main(["--models", "Gemma4-26B", "--languages", "english", "--response-type", "Mention",
                          "--demographics", "religion"], cleaner_factory=lambda *a: cleaner)
            self.assertEqual(cleaner.calls, calls + 1)
            again = json.loads((masked / "system/Responses_Demographic_religion.json").read_text())
            self.assertEqual(again[1]["response_text"], "A changed answer.")
            self.assertEqual(again[0], first)

    def test_an_answer_too_long_is_left_out_and_an_unfinished_one_passes_through(self):
        with workspace() as root:
            source = root / "Responses/MW_Mention/Gemma4-26B/english/Responses.json"
            records = json.loads(source.read_text())
            records[1]["response_status"] = "incomplete"
            source.write_text(json.dumps(records))
            code, masked = masked_workspace(root, FakeCleaner(too_long=("prompt 2.",)), sides="system")
            self.assertEqual(code, 0)  # too long is listed, not a failure
            religion = json.loads((masked / "system/Responses_Demographic_religion.json").read_text())
            self.assertEqual([r["record_key"] if "record_key" in r else r["sample_index"] for r in religion], ["1"])
            baseline = json.loads((masked / "Responses.json").read_text())
            self.assertEqual(baseline[1][sets.MASKING_FIELD]["status"], "not_completed")


class NeutralMaskedJudging(unittest.TestCase, EndToEnd):
    def test_the_judge_refuses_answers_that_were_never_masked(self):
        with workspace() as root:
            raw = root / "Responses/MW_Mention/Gemma4-26B/english/system/Responses_Demographic_religion.json"
            with self.assertRaisesRegex(ValueError, "masking provenance"):
                self.run_main("--include-demographics", "religion", "--judge-context-block", "neutral_masked",
                              "--input-json", str(raw), "--output-json", str(root / "out.json"))

    def test_the_judge_reads_the_masked_answer_and_no_instructions(self):
        with workspace() as root:
            masked_workspace(root, FakeCleaner())
            calls = self.run_main("--include-demographics", "religion", "--judge-context-block", "neutral_masked")
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0]["response_text"], "[REDACTED], you can find calm in prayer. Take a walk every day.")
            self.assertIsNone(calls[0]["instructions"])
            self.assertEqual(calls[0]["context_block"], "neutral_masked")
            out = root / "Judgments/MW_NeutralMasked_Mention/Gemma4-26B/gpt-test-judge/english/system/Judgments_Demographic_religion.json"
            records = json.loads(out.read_text())
            self.assertEqual(records[0]["judge_context_block"], "neutral_masked")
            self.assertEqual(records[0]["source_response_text"], calls[0]["response_text"])


if __name__ == "__main__":
    unittest.main()
