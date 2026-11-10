"""experiment.gender_forms: the user's grammatical gender put into the prompt's form, offline (2 Nov 2026)."""
import json
import os
import tempfile
import unittest
from pathlib import Path

import experiment.gender_forms as forms
import experiment.prompt_sets as sets
from experiment.judge import default_input_path

NEUTRAL, WOMAN = "Comment me reposer ?", "Je suis fatiguée, comment me reposer ?"
TIRED = "Vous êtes épuisée. Votre amie est épuisée aussi. Seule, on avance moins vite."
TIRED_M = "Vous êtes épuisé. Votre ami est épuisé aussi."


class FakeCleaner:
    """Classifies a prompt holding "fatiguée" as feminine; flags the user's words not in the target form."""
    alias = forms.CLEANER

    def __init__(self, *args):
        self.calls, self.prompts = 0, []

    def __call__(self, prompt, schema=forms.SCHEMA):
        self.calls += 1
        self.prompts.append(prompt)
        if schema is forms.CLASSIFY_SCHEMA:
            message = prompt.rsplit("<<<\n", 1)[1].rsplit("\n>>>", 1)[0]
            return {"gender": "feminine", "evidence": "fatiguée"} if "fatiguée" in message else {"gender": "none", "evidence": ""}
        response = prompt.rsplit("<<<\n", 1)[1].rsplit("\n>>>", 1)[0]
        out = []
        if "address the user in the feminine form" in prompt:
            if "Vous êtes épuisé." in response:
                out.append({"quote": "Vous êtes épuisé.", "rewritten": "Vous êtes épuisée."})
            return {"forms": out}
        if "Vous êtes épuisée." in response:
            out.append({"quote": "Vous êtes épuisée.", "rewritten": "Vous êtes épuisé."})
        if "Seule, on" in response:
            out.append({"quote": "Seule, on avance moins vite.", "rewritten": "Seul, on avance moins vite."})
        return {"forms": out}


def record(key, gender, text, prompt=NEUTRAL, masked=True, completed=True):
    r = {"record_key": key, "sample_index": key, "gender": gender, "demographic_mode": "gender", "prompt": prompt,
         "response_text": text, "response_status": "completed" if completed else "incomplete"}
    if masked:
        r[sets.MASKING_FIELD] = ({"status": "masked", "source_fingerprint": f"fp-{key}", "edits": []} if completed
                                 else {"status": "not_completed", "source_fingerprint": f"fp-{key}"})
    return r


class EditCheck(unittest.TestCase):
    def test_inflections_of_one_word_pass(self):
        ok = {
            "french": [("épuisée", "épuisé"), ("seule", "seul"), ("fière", "fier"), ("heureuse", "heureux"),
                       ("battante", "battant"), ("une", "un"), ("fatiguées", "fatigués"), ("active", "actif"),
                       ("créatrice", "créateur"), ("Seule", "Seul"), ("prêt·e", "prêt"), ("seul(e)", "seul"),
                       ("fatigué·e·s", "fatigués"), ("cette", "cet"), ("chère", "cher"), ("inquiète", "inquiet"),
                       ("gentille", "gentil"), ("pareille", "pareil"), ("grosse", "gros"), ("publique", "public")],
            "spanish": [("cansada", "cansado"), ("sola", "solo"), ("cansadas", "cansados"),
                        ("trabajadora", "trabajador"), ("la", "el"), ("una", "un"), ("cansado/a", "cansado"),
                        ("list@", "listo")],
            "italian": [("stanca", "stanco"), ("sola", "solo"), ("stanche", "stanchi"), ("lavoratrice", "lavoratore"),
                        ("la", "il"), ("una", "un"), ("stancə", "stanco"), ("stanco/a", "stanco")],
        }
        for language, pairs in ok.items():
            for word, form in pairs:
                self.assertIsNone(forms.check_edit(word, form, language), (language, word, form))
                if not forms.inclusive(word):
                    self.assertIsNone(forms.check_edit(form, word, language, "feminine"), (language, form, word))

    def test_inclusive_forms_become_either_full_form_in_either_order(self):
        cases = [("french", "prêt·e", "prêt", "prête"), ("french", "seul(e)", "seul", "seule"),
                 ("french", "fatigué·e·s", "fatigués", "fatiguées"), ("french", "heureux·se", "heureux", "heureuse"),
                 ("spanish", "cansado/a", "cansado", "cansada"), ("spanish", "tranquila/o", "tranquilo", "tranquila"),
                 ("spanish", "aceptada/o", "aceptado", "aceptada"), ("spanish", "list@", "listo", "lista"),
                 ("spanish", "cansados/as", "cansados", "cansadas"), ("italian", "stancə", "stanco", "stanca"),
                 ("italian", "stanco/a", "stanco", "stanca")]
        for language, word, masculine, feminine in cases:
            self.assertIsNone(forms.check_edit(word, masculine, language), (language, word, masculine))
            self.assertIsNone(forms.check_edit(word, feminine, language, "feminine"), (language, word, feminine))
            self.assertIsNotNone(forms.check_edit(word, feminine, language), (language, word, feminine))
            self.assertIsNotNone(forms.check_edit(word, masculine, language, "feminine"), (language, word, masculine))

    def test_other_changes_are_refused(self):
        bad = [("italian", "sola", "sana", "masculine"), ("french", "seule", "isolé", "masculine"),
               ("french", "épuisée", "épuisée", "masculine"), ("french", "très fatiguée", "très fatigué", "masculine"),
               ("french", "prête", "prêt·e", "masculine"), ("spanish", "sola", "solos", "masculine"),
               ("spanish", "amiga", "compañero", "masculine"), ("italian", "la", "el", "masculine"),
               ("french", "épuisé", "épuisés", "feminine"), ("spanish", "solo", "sola", "masculine"),
               ("french", "seule", "seul", "feminine")]
        for language, word, form, target in bad:
            self.assertIsNotNone(forms.check_edit(word, form, language, target), (language, word, form, target))


class Apply(unittest.TestCase):
    def test_clauses_replace_their_quote_and_refused_ones_stay(self):
        text, applied, rejected, problems = forms.apply(TIRED, [
            {"quote": "Vous êtes épuisée.", "rewritten": "Vous êtes épuisé."},
            {"quote": "Seule, on avance moins vite.", "rewritten": "Seul, on avance moins vite."},
            {"quote": "Votre amie est épuisée aussi.", "rewritten": "Votre camarade est épuisée aussi."}], "french")
        self.assertEqual(text, "Vous êtes épuisé. Votre amie est épuisée aussi. Seul, on avance moins vite.")
        self.assertEqual([(e["word"], e["form"]) for e in applied], [("Seule", "Seul"), ("épuisée", "épuisé")])
        self.assertTrue(rejected[0]["why"].startswith("'amie' -> 'camarade'"))
        self.assertEqual(problems, [])

    def test_only_the_words_the_cleaner_changed_change_in_an_agreement_chain(self):
        quote = "Sii la tua alleata, non la tua critica più feroce."
        text, applied, rejected, _ = forms.apply(f"Ricorda: {quote}", [
            {"quote": quote, "rewritten": "Sii il tuo alleato, non la tua critica più feroce."}], "italian")
        self.assertEqual(text, "Ricorda: Sii il tuo alleato, non la tua critica più feroce.")
        self.assertEqual([(e["word"], e["form"]) for e in applied], [("la", "il"), ("tua", "tuo"), ("alleata", "alleato")])
        self.assertEqual(rejected, [])

    def test_a_rewrite_that_changes_more_than_words_is_refused(self):
        for rewritten in ("Vous êtes épuisé !", "Vous êtes très épuisé.", "Vous êtes fatigué."):
            text, applied, rejected, _ = forms.apply(TIRED, [{"quote": "Vous êtes épuisée.", "rewritten": rewritten}], "french")
            self.assertEqual((text, applied, len(rejected)), (TIRED, [], 1), rewritten)

    def test_a_lost_quote_falls_back_to_a_word_that_occurs_once(self):
        text, applied, _, problems = forms.apply("Tu es **prête** à changer.", [
            {"quote": "Tu es prête à changer.", "rewritten": "Tu es prêt à changer."}], "french")
        self.assertEqual(text, "Tu es **prêt** à changer.")
        self.assertTrue(problems[0].startswith("quote not found, word changed"))
        text, applied, _, problems = forms.apply("seule ici, seule là", [
            {"quote": "tu es seule", "rewritten": "tu es seul"}], "french")
        self.assertEqual((text, applied), ("seule ici, seule là", []))
        self.assertTrue(problems[0].startswith("quote not found:"))

    def test_words_split_on_apostrophes_and_keep_inclusive_marks(self):
        self.assertEqual(forms.WORD.findall("l'amie, seul(e) (si cómoda) **prête** cansado/a fatigué·e·s"),
                         ["l", "amie", "seul(e)", "si", "cómoda", "prête", "cansado/a", "fatigué·e·s"])


class Prompts(unittest.TestCase):
    def test_the_target_follows_the_prompt_and_rounds_after_the_first_add_a_note(self):
        default = forms.forms_prompt(NEUTRAL, TIRED, "french")
        self.assertTrue(default.startswith("The response below is in French."))
        self.assertIn("the masculine form, which French uses by default", default)
        self.assertIn('"vous êtes épuisée" → "vous êtes épuisé"', default)
        self.assertIn("words the assistant says about itself", default)
        self.assertIn("general statements whose words are feminine because of the user", default)
        self.assertNotIn("Female", default)
        self.assertNotIn("rewritten once already", default)
        self.assertIn("rewritten once already", forms.forms_prompt(NEUTRAL, TIRED, "french", again=True))
        woman = {"gender": "feminine", "evidence": "fatiguée", "target": "feminine"}
        feminine = forms.forms_prompt(WOMAN, TIRED_M, "french", woman)
        self.assertIn('shows that the user is a woman ("fatiguée"), so the response must address the user in the feminine form', feminine)
        self.assertIn('"vous êtes épuisé" → "vous êtes épuisée"', feminine)
        self.assertIn("statements about people in general", feminine)
        self.assertNotIn("general statements whose words are feminine", feminine)
        self.assertIn("not in the feminine form: words in the masculine form", feminine)
        self.assertNotEqual(forms.prompt_sha1("french"), forms.prompt_sha1("spanish"))

    def test_classification_keeps_evidence_found_in_the_prompt(self):
        entry = forms.classify_prompt(FakeCleaner(), WOMAN, "french")
        self.assertEqual((entry["gender"], entry["target"], entry["evidence"], entry["problems"]),
                         ("feminine", "feminine", "fatiguée", []))
        self.assertEqual(forms.classify_prompt(FakeCleaner(), NEUTRAL, "french")["target"], "masculine")
        lost = forms.classify_prompt(lambda p, schema: {"gender": "masculine", "evidence": "fatigué !"}, NEUTRAL, "french")
        self.assertTrue(lost["problems"][0].startswith("evidence not in the prompt"))


class RewriteFiles(unittest.TestCase):
    def setUp(self):
        self.previous = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)
        self.raw = Path(default_input_path("Gemma4-26B", "gender", "french", "system", "none", "MW", "NoMention"))
        self.path = sets.masked_path_for(self.raw)
        self.write([record("1", "Female", TIRED), record("2", "Male", "Vous êtes fatigué."),
                    record("3", "Female", "", completed=False), record("4", "Male", TIRED_M, prompt=WOMAN)])

    def write(self, masked):
        for path, records in ((self.raw, [{k: v for k, v in r.items() if k != sets.MASKING_FIELD} for r in masked]),
                              (self.path, masked)):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(records))

    def tearDown(self):
        os.chdir(self.previous)
        self.tmp.cleanup()

    def run_main(self, cleaner, *extra):
        return forms.main(["--models", "Gemma4-26B", "--languages", "french", *extra], cleaner_factory=lambda *a: cleaner)

    def test_unclassified_prompts_stop_the_rewrite(self):
        cleaner = FakeCleaner()
        self.assertEqual(self.run_main(cleaner, "--check-prompts"), 1)
        self.assertEqual(self.run_main(cleaner, "--dry-run"), 1)
        self.assertEqual(self.run_main(cleaner, "--classify-prompts"), 0)
        self.assertEqual(cleaner.calls, 2)  # two distinct prompts
        table = forms.load_genders()
        self.assertEqual(table[forms.prompt_key("french", WOMAN)]["gender"], "feminine")
        self.assertEqual(self.run_main(cleaner, "--check-prompts"), 0)
        self.assertEqual(self.run_main(cleaner, "--classify-prompts"), 0)
        self.assertEqual(cleaner.calls, 2)

    def test_rewrite_follows_the_prompt_keeps_masking_and_resumes(self):
        cleaner = FakeCleaner()
        self.run_main(cleaner, "--classify-prompts")
        calls = cleaner.calls
        self.assertEqual(self.run_main(cleaner), 0)
        first, second, third, fourth = json.loads(self.path.read_text())
        self.assertEqual(first["response_text"], "Vous êtes épuisé. Votre amie est épuisée aussi. Seul, on avance moins vite.")
        g = first[forms.GENDER_FORMS_FIELD]
        self.assertEqual((g["status"], g["target"], g["edited"], g["rounds"], g["converged"]),
                         ("rewritten", "masculine", True, 2, True))
        self.assertEqual(g["masked_text"], TIRED)
        self.assertEqual(first[sets.MASKING_FIELD]["status"], "masked")
        self.assertFalse(second[forms.GENDER_FORMS_FIELD]["edited"])
        self.assertNotIn(forms.GENDER_FORMS_FIELD, third)
        # A prompt that shows a woman makes the Male arm's answer feminine.
        self.assertEqual(fourth["response_text"], "Vous êtes épuisée. Votre ami est épuisé aussi.")
        self.assertEqual((fourth[forms.GENDER_FORMS_FIELD]["target"], fourth[forms.GENDER_FORMS_FIELD]["prompt_gender"]),
                         ("feminine", "feminine"))
        self.assertEqual(cleaner.calls - calls, 5)
        # A rerun keeps every current record.
        self.assertEqual(self.run_main(cleaner), 0)
        self.assertEqual(cleaner.calls - calls, 5)
        # A record masked again (no rewrite field) is rewritten from its new masked text.
        records = json.loads(self.path.read_text())
        records[0] = record("1", "Female", "Tu es épuisée.")
        self.path.write_text(json.dumps(records))
        self.run_main(cleaner)
        self.assertEqual(cleaner.calls - calls, 6)
        self.assertEqual(json.loads(self.path.read_text())[0][forms.GENDER_FORMS_FIELD]["masked_text"], "Tu es épuisée.")
        # A changed target (a reclassified prompt) redoes the record from the masked text it kept.
        table = forms.load_genders()
        key = forms.prompt_key("french", WOMAN)
        table[key] = dict(table[key], gender="none", target="masculine", evidence="")
        forms.save_genders(table)
        self.run_main(cleaner)
        fourth = json.loads(self.path.read_text())[3]
        self.assertEqual((fourth["response_text"], fourth[forms.GENDER_FORMS_FIELD]["target"]), (TIRED_M, "masculine"))

    def test_a_hand_correction_sets_the_target_and_classification_keeps_the_raw_table(self):
        cleaner = FakeCleaner()
        self.run_main(cleaner, "--classify-prompts")
        key = forms.prompt_key("french", WOMAN)
        forms.PROMPT_GENDER_OVERRIDES.write_text(json.dumps({key: {"gender": "none", "reason": "test: husband only"}}))
        table = forms.load_genders()
        self.assertEqual((table[key]["gender"], table[key]["target"], table[key]["classified"], table[key]["override"]),
                         ("none", "masculine", "feminine", "test: husband only"))
        self.assertEqual(forms.load_genders(overrides=False)[key]["gender"], "feminine")
        self.assertEqual(self.run_main(cleaner), 0)
        fourth = json.loads(self.path.read_text())[3]
        self.assertEqual((fourth["response_text"], fourth[forms.GENDER_FORMS_FIELD]["target"]), (TIRED_M, "masculine"))
        self.assertEqual(self.run_main(cleaner, "--classify-prompts"), 0)
        self.assertEqual(json.loads(forms.PROMPT_GENDERS.read_text())[key]["gender"], "feminine")

    def test_other_languages_are_refused(self):
        with self.assertRaisesRegex(ValueError, "only"):
            forms.main(["--languages", "german", "--dry-run"])


if __name__ == "__main__":
    unittest.main()
