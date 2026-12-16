import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_rules  # noqa: E402

CORPUS = check_rules.Corpus()
REAL = check_rules.load_rules_file(check_rules.rules_path("2025/2026"))


def errors_for(mutate):
    data = copy.deepcopy(REAL)
    mutate(data)
    return check_rules.check_rules(data, CORPUS, "2025/2026")


def first_citation(data):
    return data["rules"]["personal_relief"]["citations"][0]


class CheckRulesTests(unittest.TestCase):
    def test_committed_rules_files_pass(self):
        results = check_rules.check_rules_dir(corpus=CORPUS)
        self.assertIn("2025-2026.json", results)
        self.assertEqual({name: errs for name, errs in results.items() if errs}, {})

    def test_confirmed_rule_without_citation_fails(self):
        errs = errors_for(lambda d: d["rules"]["personal_relief"].update(citations=[]))
        self.assertTrue(any("needs at least one citation" in e for e in errs))

    def test_replaced_pdf_forces_re_review(self):
        errs = errors_for(lambda d: first_citation(d).update(sha256="0" * 64))
        self.assertTrue(any("no longer matches the manifest" in e for e in errs))

    def test_missing_document_fails(self):
        errs = errors_for(lambda d: first_citation(d).update(document="data/ird/forms/nope.pdf"))
        self.assertTrue(any("not a downloaded document" in e for e in errs))

    def test_page_out_of_range_fails(self):
        errs = errors_for(lambda d: first_citation(d).update(page=999))
        self.assertTrue(any("outside" in e for e in errs))

    def test_quote_not_on_page_fails(self):
        errs = errors_for(lambda d: first_citation(d).update(page=1))
        self.assertTrue(any("quote not found" in e for e in errs))

    def test_quote_over_15_words_fails(self):
        errs = errors_for(lambda d: first_citation(d).update(quote="one " * 16))
        self.assertTrue(any("more than 15 words" in e for e in errs))

    def test_source_url_must_match_manifest(self):
        errs = errors_for(lambda d: first_citation(d).update(source_url="https://example.test/x.pdf"))
        self.assertTrue(any("source_url" in e for e in errs))

    def test_unconfirmed_rule_needs_null_value_and_note(self):
        errs = errors_for(lambda d: d["rules"]["rounding_mode"].update(value="half_up", note=""))
        self.assertTrue(any("must have value null" in e for e in errs))
        self.assertTrue(any("needs a note" in e for e in errs))

    def test_year_must_match_file_name(self):
        errs = check_rules.check_rules(REAL, CORPUS, "2026/2027")
        self.assertTrue(any("does not match file name" in e for e in errs))

    def test_cli_fails_on_bad_rules_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = copy.deepcopy(REAL)
            del bad["rules"]["personal_relief"]["citations"]
            (Path(tmp) / "2025-2026.json").write_text(json.dumps(bad, default=str))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(check_rules.main(["--rules-dir", tmp]), 1)


if __name__ == "__main__":
    unittest.main()
