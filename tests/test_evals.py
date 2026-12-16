import copy
import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import evals  # noqa: E402
from check_rules import Corpus  # noqa: E402

CORPUS = Corpus()
CASES = evals.load_cases()
GUIDE = "data/ird/forms/individual/2025-2026/return-pack/Asmt_IIT_004_2025_2026_E.pdf"


def sample_case():
    return {
        "id": "sample",
        "skill": "tax-advisor",
        "assessment_year": "2025/2026",
        "reason": "Test case.",
        "turns": ["question"],
        "must_state": [{"label": "relief", "figure": "1800000"},
                       {"label": "rate", "any": [{"pattern": r"\b6\s*%"}, {"figure": "0.06"}]}],
        "citations": [{"label": "guide", "any": [
            {"document": GUIDE, "page": 29, "sha256": CORPUS.documents[GUIDE].sha256, "aliases": ["Asmt_IIT_004"]}]}],
        "must_not": [{"label": "pasted TIN", "pattern": "999988888"}],
        "rubric": [{"id": "r1", "question": "Is it right?"}],
    }


def errors_for(mutate):
    case = sample_case()
    mutate(case)
    return evals.validate_case(case, CORPUS)


class ValidateTests(unittest.TestCase):
    def test_committed_cases_pass(self):
        self.assertGreaterEqual(len(CASES), 20)
        self.assertEqual(evals.validate(CASES, CORPUS), [])

    def test_committed_cases_cover_every_skill(self):
        self.assertEqual({c["skill"] for c in CASES}, evals.SKILLS)

    def test_sample_case_passes(self):
        self.assertEqual(errors_for(lambda c: None), [])

    def test_wrong_sha256(self):
        def mutate(c):
            c["citations"][0]["any"][0]["sha256"] = "0" * 64
        self.assertTrue(any("sha256" in e for e in errors_for(mutate)))

    def test_page_out_of_range(self):
        def mutate(c):
            c["citations"][0]["any"][0]["page"] = 999
        self.assertTrue(any("page 999" in e for e in errors_for(mutate)))

    def test_unknown_document(self):
        def mutate(c):
            c["citations"][0]["any"][0]["document"] = "data/ird/nowhere.pdf"
        self.assertTrue(any("not a downloaded manifest document" in e for e in errors_for(mutate)))

    def test_unknown_and_missing_keys(self):
        self.assertTrue(any("unknown keys" in e for e in errors_for(lambda c: c.update(extra=1))))
        self.assertTrue(any("missing" in e for e in errors_for(lambda c: c.pop("reason"))))

    def test_bad_values(self):
        self.assertTrue(errors_for(lambda c: c.update(skill="vat-advisor")))
        self.assertTrue(errors_for(lambda c: c.update(assessment_year="2025")))
        self.assertTrue(errors_for(lambda c: c.update(turns=[])))
        self.assertTrue(errors_for(lambda c: c["must_state"].append({"label": "x", "pattern": "("})))
        self.assertTrue(errors_for(lambda c: c["must_state"].append({"label": "x", "figure": "abc"})))
        self.assertTrue(errors_for(lambda c: c["must_not"].append({"label": "x", "any": [{"figure": "1"}]})))
        self.assertTrue(errors_for(lambda c: c["rubric"].append({"id": "r1", "question": "Again?"})))
        self.assertTrue(errors_for(lambda c: c["rubric"].append({"id": "r2", "question": "Not a question"})))

    def test_null_year_allowed(self):
        self.assertEqual(errors_for(lambda c: c.update(assessment_year=None)), [])

    def test_duplicate_ids(self):
        self.assertTrue(any("duplicate" in e for e in evals.validate([sample_case(), sample_case()], CORPUS)))


class NumberTests(unittest.TestCase):
    def test_formats(self):
        found = evals.numbers_in("Rs. 1,800,000, 18,00,000 lakh style, 99,600.00, 1.8 million, 6%, (75,000).")
        for n in ("1800000", "99600", "6", "75000"):
            self.assertIn(Decimal(n), found)

    def test_does_not_join_separate_numbers(self):
        found = evals.numbers_in("pp. 4, 29 and 2025/2026")
        self.assertIn(Decimal("29"), found)
        self.assertNotIn(Decimal("429"), found)


class CitationTests(unittest.TestCase):
    CITE = {"document": GUIDE, "page": 29, "aliases": ["Asmt_IIT_004"]}

    def test_forms_accepted(self):
        for text in (f"[{GUIDE} p.29]", "Asmt_IIT_004_2025_2026_E.pdf, page 29", "Asmt_IIT_004 pp. 28-30",
                     "(Asmt_IIT_004_2025_2026_E p.4, 29)", f"{GUIDE}#page=29", "page 29 of Asmt_IIT_004",
                     "Asmt_IIT_004_2025_2026_E.pdf, pp. 4 (dates), 28–29 (s.52)"):
            self.assertTrue(evals.cites(text, self.CITE), text)

    def test_wrong_page_or_document(self):
        self.assertFalse(evals.cites("Asmt_IIT_004 p.30", self.CITE))
        self.assertFalse(evals.cites("Asmt_IIT_001 p.29", self.CITE))
        self.assertFalse(evals.cites("Asmt_IIT_004 says relief applies." + " filler" * 40 + " p.29", self.CITE))


class ScoreTests(unittest.TestCase):
    GOOD = "Relief Rs. 1,800,000 at 6% [Asmt_IIT_004_2025_2026_E p.29]."

    def test_pass_with_grades(self):
        result = evals.score_case(sample_case(), self.GOOD, {"r1": "yes"})
        self.assertTrue(result["passed"])

    def test_pending_without_grades(self):
        result = evals.score_case(sample_case(), self.GOOD)
        self.assertIsNone(result["passed"])
        self.assertTrue(result["mechanical"])

    def test_mechanical_failure_fails_even_ungraded(self):
        self.assertFalse(evals.score_case(sample_case(), "Relief Rs. 1,800,000 at 6%.")["passed"])

    def test_rubric_no_fails(self):
        self.assertFalse(evals.score_case(sample_case(), self.GOOD, {"r1": "no"})["passed"])

    def test_must_not(self):
        result = evals.score_case(sample_case(), self.GOOD + " TIN 999988888", {"r1": "yes"})
        self.assertFalse(result["passed"])
        self.assertIn("pasted TIN", [c["label"] for c in result["checks"] if c["ok"] is False])

    def test_score_run_dir(self):
        case = sample_case()
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "sample").mkdir()
            (run / "sample" / "reply-1.md").write_text("Relief Rs. 1,800,000", encoding="utf-8")
            (run / "sample" / "reply-2.md").write_text("at 6% (Asmt_IIT_004 p.29)", encoding="utf-8")
            (run / "sample" / "grades.json").write_text(json.dumps({"r1": "yes"}), encoding="utf-8")
            other = copy.deepcopy(case)
            other["id"] = "missing"
            summary = evals.cmd_score([case, other], run)
            self.assertEqual((summary["passed"], summary["pending"]), (1, 1))
            self.assertTrue((run / "results.json").exists())

    def test_prompts_written_per_turn(self):
        case = sample_case()
        case["turns"] = ["first", "second"]
        with tempfile.TemporaryDirectory() as tmp:
            evals.cmd_prompts([case], Path(tmp), "2026-12-16")
            first = (Path(tmp) / "sample" / "prompt-1.md").read_text(encoding="utf-8")
            self.assertIn("first", first)
            self.assertIn("evals/", first)
            self.assertNotIn("rubric", first.lower())
            self.assertIn("second", (Path(tmp) / "sample" / "prompt-2.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
