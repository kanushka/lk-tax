import copy
import sys
import unittest
from decimal import Decimal
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_field_map  # noqa: E402
import check_rules  # noqa: E402
import form_map  # noqa: E402

CORPUS = check_rules.Corpus()
REAL = form_map.load(form_map.field_map_path("2025/2026"))
FIELDS = form_map.by_id(REAL)


def errors_for(mutate):
    data = copy.deepcopy(REAL)
    mutate(data)
    return check_field_map.check_field_map(data, CORPUS, "2025/2026")


def field(data, fid):
    return next(f for f in data["fields"] if f["id"] == fid)


class CheckFieldMapTests(unittest.TestCase):
    def test_committed_field_map_passes(self):
        results = check_field_map.check_forms_dir(corpus=CORPUS)
        self.assertIn("2025-2026/field_map.json", results)
        self.assertEqual({k: v for k, v in results.items() if v}, {})

    def test_every_return_cage_and_schedule_total_is_mapped(self):
        return_cages = ["10", "20", "30", "40", "50", "60", "70", "80", "90", "100", "110", "120", "130", "140",
                        "150", "160", "170", "180", "190", "200", "210", "210A"]
        totals = ["111", "115", "215", "216", "216A", "315", "316", "317", "403", "406.e", "407", "504", "510",
                  "512", "523", "607", "614", "710", "721", "726", "805", "810", "811", "912", "925", "932", "934"]
        for cage in return_cages + totals:
            self.assertIn(cage, FIELDS, cage)
        self.assertEqual({FIELDS[c]["form"] for c in return_cages}, {"Asmt_IIT_001"})

    def test_assets_and_liabilities_mapped_by_section(self):
        cages = [c for f in REAL["fields"] if f["form"] == "Asmt_IIT_003" for c in f["cages"]]
        self.assertEqual(cages, [str(n) for n in range(1001, 1049)])

    def test_replaced_form_pdf_fails(self):
        errs = errors_for(lambda d: d["forms"]["Asmt_IIT_002"].update(sha256="0" * 64))
        self.assertTrue(any("forms.Asmt_IIT_002" in e and "re-read" in e for e in errs))
        errs = errors_for(lambda d: field(d, "105")["citations"][0].update(sha256="0" * 64))
        self.assertTrue(any("fields.105" in e and "re-review" in e for e in errs))

    def test_missing_citation_fails(self):
        errs = errors_for(lambda d: field(d, "903A").update(citations=[]))
        self.assertTrue(any("fields.903A: needs at least one citation" in e for e in errs))
        errs = errors_for(lambda d: d["documents"]["apit_t10_certificate"].update(citations=[]))
        self.assertTrue(any("documents.apit_t10_certificate" in e for e in errs))

    def test_quote_not_on_page_fails(self):
        errs = errors_for(lambda d: field(d, "10")["citations"][0].update(page=2))
        self.assertTrue(any("fields.10" in e and "quote not found" in e for e in errs))

    def test_citation_must_be_own_form_and_show_the_cage(self):
        guide = REAL["documents"]["apit_t10_certificate"]["citations"][0]
        errs = errors_for(lambda d: field(d, "903A").update(citations=[copy.deepcopy(guide)]))
        self.assertTrue(any("own form" in e for e in errs))
        errs = errors_for(lambda d: field(d, "105").update(cage="999"))
        self.assertTrue(any("cage 999 does not appear" in e for e in errs))

    def test_formula_problems_fail(self):
        errs = errors_for(lambda d: field(d, "50").update(formula="10+20+30+41"))
        self.assertTrue(any("unknown field '41'" in e for e in errs))
        errs = errors_for(lambda d: field(d, "50").update(formula="10+"))
        self.assertTrue(any("fields.50" in e for e in errs))
        errs = errors_for(lambda d: field(d, "10").update(formula="50"))
        self.assertTrue(any("cycle" in e for e in errs))
        errs = errors_for(lambda d: field(d, "105").update(formula="sum(105)"))
        self.assertTrue(any("needs a field with rows" in e for e in errs))

    def test_unknown_document_kind_fails(self):
        errs = errors_for(lambda d: field(d, "104").update(documents=["no_such_doc"]))
        self.assertTrue(any("'no_such_doc'" in e for e in errs))


class FormulaTests(unittest.TestCase):
    def test_evaluate_printed_formulas(self):
        values = {"104.1": Decimal(5), "104.4": Decimal(2), "170": Decimal(10), "180": Decimal(4)}
        self.assertEqual(form_map.evaluate(form_map.parse("sum(104)"), values, FIELDS), (Decimal(7), True))
        self.assertEqual(form_map.evaluate(form_map.parse("max0(170-180)"), values, FIELDS), (Decimal(6), True))
        self.assertEqual(form_map.evaluate(form_map.parse("max0(180-170)"), values, FIELDS), (Decimal(0), True))
        self.assertEqual(form_map.evaluate(form_map.parse("20+30"), values, FIELDS), (Decimal(0), False))

    def test_ids_with_letters_and_dashes(self):
        refs = form_map.references(form_map.parse("803a.3+809A.3-S2-213+5E.A+sum(S2-213)"))
        self.assertEqual(refs, [("id", "803a.3"), ("id", "809A.3"), ("id", "S2-213"), ("id", "5E.A"), ("sum", "S2-213")])


if __name__ == "__main__":
    unittest.main()
