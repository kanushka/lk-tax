import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import calc_iit  # noqa: E402

ACT11 = "data/ird/legislation/2026/Inland_Revenue_Amendment_Act_No_11_of_2026.pdf"
RULES = {y: json.loads((REPO / "data" / "rules" / f"{y.replace('/', '-')}.json").read_text())["rules"]
         for y in ("2025/2026", "2026/2027")}

# rule id -> (value or None for unconfirmed, the Act No. 11 of 2026 page that states the change,
#             the s.1(3) commencement-table page and quote, or None where the provision states its own date)
ACT11_RULES = {
    "motor_vehicle_gains_excluded": ({"excluded_from_other_income": True}, 5, (3, "2 8 01.04.2024")),
    "life_insurance_receipts_excluded": (None, 7, (3, "6 52A 01.04.2025")),
    "residence_investor_visa_not_resident": (True, 10, (4, "9 69(1)(d), (1A) and (2A) 01.04.2025")),
    "residence_foreign_employment_contract": (None, 11, (4, "9 69(1)(d), (1A) and (2A) 01.04.2025")),
    "residence_ship_crew_non_citizen": ({"taxed_as_resident_only_on": "ship_employment_income"}, 10,
                                        (4, "9 69(1)(d), (1A) and (2A) 01.04.2025")),
    "ait_deposit_interest_self_declaration": (None, 14, (4, "12(2)(c) 84(3)(f) 01.04.2025")),
    "qp_approved_charity_institution": (None, 44, (4, "40 Fifth Schedule 01.04.2025")),
    "return_not_required_apit_employee_small_interest": (None, 19, (4, "19 94(1) 01.04.2025")),
    "salary_arrears_tax_credit": (None, 21, (4, "21 96A 01.01.2024")),
    "return_accepted_at_120_percent": (None, 26, None),
    "exempt_gem_auction_proceeds": ({"exempt_only_if_in_ngja_monthly_return": True}, 43,
                                    (4, "38 Paragraphs (i)(ii), (s) and (ttt) of")),
}


def facts(year, **kw):
    return {"assessment_year": year, "residency": "resident", **kw}


def run(raw):
    return calc_iit.compute(raw, validate_rules=False)


def D(text):
    return Decimal(text)


class Act11RulesInBothYears(unittest.TestCase):
    def test_each_change_is_a_confirmed_rule_citing_the_act_and_its_commencement(self):
        for year, rules in RULES.items():
            for rule_id, (value, page, commencement) in ACT11_RULES.items():
                with self.subTest(year=year, rule=rule_id):
                    rule = rules[rule_id]
                    self.assertEqual(rule["status"], "confirmed")
                    if value is not None and year == "2026/2027":
                        self.assertEqual(rule["value"], value)
                    pages = {c["page"] for c in rule["citations"] if c["document"] == ACT11}
                    self.assertIn(page, pages)
                    if commencement:
                        self.assertTrue(any(c["document"] == ACT11 and (c["page"], c["quote"]) == commencement
                                            for c in rule["citations"]))

    def test_values_the_calculator_reads(self):
        for rules in RULES.values():
            self.assertEqual(rules["return_not_required_apit_employee_small_interest"]["value"]["interest_income_max"], "5000")
            self.assertEqual(rules["ait_deposit_interest_self_declaration"]["value"]["false_declaration_penalty_max"], "200000")
            self.assertEqual(rules["return_accepted_at_120_percent"]["value"]["min_ratio_to_preceding_year_tax"], "1.20")
            self.assertEqual(rules["salary_arrears_tax_credit"]["value"]["from"], "2024-01-01")
            self.assertEqual(rules["salary_arrears_prior_year_tax"]["status"], "unconfirmed")
            self.assertTrue(rules["qp_approved_charity_institution"]["value"]["minister_declaration_required"])
            self.assertEqual(rules["life_insurance_receipts_excluded"]["value"]["excluded_on"], ["death", "maturity", "surrender"])
        self.assertEqual(RULES["2025/2026"]["motor_vehicle_gains_excluded"]["value"]["return_cage"], "407")

    def test_senior_citizen_filing_cites_section_113_1d(self):
        cites = RULES["2025/2026"]["senior_citizen_manual_filing"]["citations"]
        self.assertTrue(any(c["document"] == ACT11 and c["page"] == 26 for c in cites))


class Act11Calculator(unittest.TestCase):
    def test_self_declaration_without_taxable_income_is_noted(self):
        r = run(facts("2025/2026", income={"interest": [{"label": "FD", "amount": "500000", "self_declaration": True}]}))
        self.assertEqual(r["taxable_income"]["total"], "0.00")
        self.assertTrue(any("s.84(3)(f)" in n for n in r["notes"]))
        self.assertIn("ait_deposit_interest_self_declaration", {t["rule"] for t in r["trace"]})

    def test_self_declaration_with_taxable_income_warns_of_penalty(self):
        r = run(facts("2025/2026", income={"employment": [{"amount": "3000000"}],
                                           "interest": [{"label": "FD", "amount": "500000", "self_declaration": True}]}))
        self.assertTrue(any("s.178A" in w and "200,000" in w for w in r["warnings"]))

    def test_self_declaration_only_on_interest(self):
        with self.assertRaises(calc_iit.InputError):
            run(facts("2025/2026", income={"rent": [{"amount": "1", "self_declaration": True}]}))

    def test_salary_arrears_are_refused_in_both_years(self):
        for year in RULES:
            with self.subTest(year=year), self.assertRaises(calc_iit.RuleUnconfirmed) as ctx:
                run(facts(year, income={"employment": [{"amount": "3000000", "salary_arrears": "200000"}]}))
            self.assertEqual(ctx.exception.rule_id, "salary_arrears_prior_year_tax")
        with self.assertRaises(calc_iit.InputError):
            run(facts("2025/2026", income={"employment": [{"amount": "1", "salary_arrears": "2"}]}))

    def test_return_not_required_up_to_five_thousand_of_interest(self):
        def notes(interest):
            return run(facts("2025/2026", income={"employment": [{"amount": "3000000", "tax_withheld": "306000"}],
                                                  "interest": [{"amount": interest, "tax_withheld": "0"}]}))["notes"]
        self.assertTrue(any("s.94(1)(c),(d)" in n for n in notes("5000")))
        self.assertFalse(any("s.94(1)(c),(d)" in n for n in notes("5001")))
        r = run(facts("2025/2026", income={"employment": [{"amount": "3000000", "tax_withheld": "306000"}],
                                           "rent": [{"amount": "1000"}]}))
        self.assertFalse(any("s.94(1)(c),(d)" in n for n in r["notes"]))

    def test_return_exemption_needs_no_tax_payable_on_assessment(self):
        # Salary 3,000,000 less relief 1,800,000: 1,000,000 at 6% + 200,000 at 18% = 96,000.
        def result(apit, interest=None):
            income = {"employment": [{"amount": "3000000", "tax_withheld": apit}]}
            if interest:
                income["interest"] = [{"amount": interest, "tax_withheld": "0"}]
            return run(facts("2025/2026", income=income))

        def exempt(r):
            return any(n.startswith("A return may not be required") for n in r["notes"])

        def not_relied_on(r):
            return [n for n in r["notes"] if "should not be relied on" in n]

        underpaid = result("72000")
        self.assertEqual(D(underpaid["balance_payable"]), D("24000"))
        self.assertFalse(exempt(underpaid))
        self.assertEqual(len(not_relied_on(underpaid)), 1)
        self.assertNotIn("confirm with IRD", not_relied_on(underpaid)[0])

        interest_only = result("96000", "4000")
        self.assertEqual(D(interest_only["balance_payable"]), D("720"))
        self.assertFalse(exempt(interest_only))
        self.assertEqual(len(not_relied_on(interest_only)), 1)
        self.assertIn("confirm with IRD", not_relied_on(interest_only)[0])

        for apit in ("96000", "306000"):
            with self.subTest(apit=apit):
                r = result(apit)
                self.assertEqual(D(r["balance_payable"]), 0)
                self.assertTrue(exempt(r))
                self.assertFalse(not_relied_on(r))

    def test_approved_charity_records_which_institutions_qualify(self):
        r = run(facts("2025/2026", income={"employment": [{"amount": "3000000"}]},
                      qualifying_payments={"approved_charity": "10000"}))
        self.assertIn("qp_approved_charity_institution", {t["rule"] for t in r["trace"]})


class ForeignTaxCreditActCap(unittest.TestCase):
    """2,800,000 local employment + 1,000,000 remitted foreign business; relief 1,800,000 against local first.

    Taxable 2,000,000 (local 1,000,000 at 6% = 60,000; foreign 1,000,000 above it at min(band, 15%) = 150,000); tax 210,000,
    average rate 10.5% (s.81(4)); Act cap 10.5% x foreign income (s.81(1)(b)); guide method credits the 150,000 on the foreign slice.
    """

    def compute(self, business):
        return run(facts("2025/2026", income={"employment": [{"amount": "2800000"}], "business": business}))

    def test_act_cap_lowers_the_credit_and_warns_with_both_figures(self):
        r = self.compute([{"label": "overseas", "amount": "1000000", "source": "foreign_remitted", "foreign_tax_paid": "200000"}])
        self.assertEqual(r["tax"]["total"], "210000.00")
        item = r["credits"]["foreign_tax_credit"]["items"][0]
        self.assertEqual((item["sri_lanka_tax_attributable"], item["act_average_rate_cap"], item["credit"]),
                         ("150000.00", "105000.00", "105000.00"))
        self.assertEqual(r["balance_payable"], "105000.00")
        warning = next(w for w in r["warnings"] if w.startswith("Foreign tax credit on overseas"))
        for text in ("s.81(1)(b)", "Rs. 105000.00", "Rs. 150000.00", "confirm with IRD"):
            self.assertIn(text, warning)
        self.assertIn("foreign_tax_credit_average_rate_cap", {t["rule"] for t in r["trace"]})

    def test_limits_agree_no_warning(self):
        r = self.compute([{"label": "overseas", "amount": "1000000", "source": "foreign_remitted", "foreign_tax_paid": "50000"}])
        self.assertEqual(r["credits"]["foreign_tax_credit"]["total"], "50000.00")
        self.assertFalse(any(w.startswith("Foreign tax credit on") for w in r["warnings"]))

    def test_two_foreign_sources_capped_separately(self):
        r = self.compute([{"label": "A", "amount": "600000", "source": "foreign_remitted", "foreign_tax_paid": "150000"},
                          {"label": "B", "amount": "400000", "source": "foreign_remitted", "foreign_tax_paid": "10000"}])
        got = {i["label"]: (i["sri_lanka_tax_attributable"], i["act_average_rate_cap"], i["credit"])
               for i in r["credits"]["foreign_tax_credit"]["items"]}
        self.assertEqual(got, {"A": ("90000.00", "63000.00", "63000.00"), "B": ("60000.00", "42000.00", "10000.00")})
        self.assertEqual(r["credits"]["foreign_tax_credit"]["total"], "73000.00")
        self.assertEqual([w[:30] for w in r["warnings"] if w.startswith("Foreign tax credit on")], ["Foreign tax credit on A: the I"])

    def literal_reading_warnings(self, r):
        return [w for w in r["warnings"] if "s.2(3)(c)" in w]

    def test_other_credits_warn_that_the_literal_reading_could_lower_the_credit(self):
        business = [{"label": "overseas", "amount": "1000000", "source": "foreign_remitted", "foreign_tax_paid": "200000"}]
        without = self.compute(business)
        with_apit = run(facts("2025/2026", income={"employment": [{"amount": "2800000", "tax_withheld": "60000"}],
                                                   "business": business}))
        self.assertEqual(without["credits"]["foreign_tax_credit"]["total"], "105000.00")
        self.assertEqual(with_apit["credits"]["foreign_tax_credit"]["total"], "105000.00")
        self.assertEqual(self.literal_reading_warnings(without), [])
        [warning] = self.literal_reading_warnings(with_apit)
        for text in ("overseas", "s.81(4)", "does not reduce it", "Confirm with IRD"):
            self.assertIn(text, warning)
        self.assertNotIn("Rs.", warning)

    def test_no_literal_reading_warning_when_it_could_not_lower_the_credit(self):
        r = run(facts("2025/2026", income={"employment": [{"amount": "2800000", "tax_withheld": "60000"}], "business": [
            {"label": "overseas", "amount": "1000000", "source": "foreign_remitted", "foreign_tax_paid": "50000"}]}))
        self.assertEqual(r["credits"]["foreign_tax_credit"]["total"], "50000.00")
        self.assertEqual(self.literal_reading_warnings(r), [])

    def test_draft_cages_follow_the_capped_credit(self):
        import draft_return
        d = draft_return.build(facts("2025/2026", income={"employment": [{"amount": "2800000"}], "business": [
            {"label": "overseas", "amount": "1000000", "source": "foreign_remitted", "foreign_tax_paid": "200000",
             "remitted_amount": "1000000"}]}))
        got = {c["id"]: c["value"] for c in d["cages"]}
        self.assertEqual((got["901"], got["180"], got["190"]), ("105000.00", "105000.00", "105000.00"))
        self.assertTrue(d["reconciliation"]["calculator_cages_matched"])

    def test_2026_2027_still_refuses_the_credit(self):
        self.assertEqual(RULES["2026/2027"]["foreign_tax_credit"]["status"], "unconfirmed")
        self.assertIn("s.81(1)(b)", RULES["2026/2027"]["foreign_tax_credit"]["note"])


class SeniorCitizenRefund(unittest.TestCase):
    SENIOR = {"senior_citizen": True, "income": {"interest": [{"amount": "1000000", "tax_withheld": "100000"}]}}

    def test_2025_2026_caps_follow_act_2_of_2025_with_the_replacement_date(self):
        rule = RULES["2025/2026"]["senior_citizen_quarterly_ait_refund"]
        self.assertEqual(rule["value"], {"max_per_quarter": "45000", "max_per_year": "180000",
                                         "proviso_replaced_from": "2026-06-03"})
        docs = {(c["document"].split("/")[-1], c["page"]) for c in rule["citations"]}
        self.assertTrue({("Inland_Revenue_Amendment_Act_No_2_of_2025.pdf", 3), ("Inland_Revenue_Amendment_Act_No_11_of_2026.pdf", 27),
                         ("SEC_2023_E_06_E.pdf", 1), ("SEC_2023_E_06-1_E.pdf", 1)} <= docs)
        self.assertIn("Our reading", rule["note"])

    def test_2025_2026_note_points_to_the_return_and_to_ird_for_earlier_claims(self):
        note = next(n for n in run(facts("2025/2026", **self.SENIOR))["notes"] if "Senior citizen: claim" in n)
        self.assertIn("through the return", note)
        self.assertIn("Rs. 180000", note)
        self.assertIn("2026-06-03", note)
        self.assertIn("confirm with IRD", note)
        self.assertNotIn("45000", note)

    def test_three_month_refund_rule_cites_the_enacted_text(self):
        for rules in RULES.values():
            rule = rules["refund_within_three_months_cap"]
            self.assertEqual(rule["value"]["max_per_year"], "180000")
            pages = {(c["document"].split("/")[-1], c["page"]) for c in rule["citations"]}
            self.assertTrue({("Inland_Revenue_Amendment_Act_No_4_of_2023.pdf", 10), ("Inland_Revenue_Amendment_Act_No_4_of_2023.pdf", 11),
                             ("Inland_Revenue_Amendment_Act_No_2_of_2025.pdf", 2)} <= pages)

    def test_2026_2027_has_no_quarterly_route(self):
        self.assertEqual(RULES["2026/2027"]["senior_citizen_quarterly_ait_refund"]["value"], {"available": False})
        note = next(n for n in run(facts("2026/2027", **self.SENIOR))["notes"] if "quarterly" in n)
        self.assertIn("not available", note)
        self.assertEqual(RULES["2026/2027"]["refund_within_three_months_cap"]["value"]["max_per_year"], "180000")


class Estimate2026(unittest.TestCase):
    """Hand-checked against the Acts as amended for 2026/2027 (Act No. 2 of 2025 slabs and relief, Act No. 11 of 2026 gain rates).

    Ordinary income 4,800,000 + 400,000 + 1,200,000 = 6,400,000; rent relief 25% x 1,200,000 = 300,000; personal relief
    1,800,000; approved charity 50,000 (under Rs. 75,000 and one-third of taxable income); Government donation 100,000.
    Balance taxable income 6,400,000 - 2,250,000 = 4,150,000: 60,000 + 90,000 + 120,000 + 150,000 + 36% x 1,650,000
    = 1,014,000. Gains: 10% x 1,000,000 (before 3 June 2026) + 15% x 2,000,000 = 400,000. Tax 1,414,000; credits APIT
    600,000 + AIT 40,000 + gains tax paid 100,000 = 740,000; balance 674,000.
    """

    FACTS = facts("2026/2027",
                  income={"employment": [{"amount": "4800000", "tax_withheld": "600000"}],
                          "interest": [{"amount": "400000", "tax_withheld": "40000"}],
                          "rent": [{"amount": "1200000"}],
                          "investment_asset_gains": [
                              {"label": "shares", "amount": "1000000", "tax_withheld": "100000", "realised_on": "2026-05-10"},
                              {"label": "land", "amount": "2000000", "realised_on": "2026-08-01"}]},
                  qualifying_payments={"approved_charity": "50000", "government_donation": "100000"})

    def test_estimate(self):
        r = run(self.FACTS)
        self.assertEqual(r["status"], "estimate")
        self.assertTrue(r["warnings"][0].startswith("Estimate:"))
        cages = r["return_cages"]
        self.assertEqual((cages["10"], cages["30"], cages["50"]), ("4800000.00", "4600000.00", "9400000.00"))
        self.assertEqual((cages["60"], cages["80"], cages["100"]), ("300000.00", "1800000.00", "150000.00"))
        self.assertEqual(r["taxable_income"]["local"], "4150000.00")
        self.assertEqual(r["taxable_income"]["total"], "7150000.00")
        self.assertEqual(r["tax"]["balance_taxable_income"]["tax"], "1014000.00")
        self.assertEqual(r["tax"]["investment_asset_gains"]["tax"], "400000.00")
        self.assertEqual(r["tax"]["total"], "1414000.00")
        self.assertEqual(r["credits"]["total"], "740000.00")
        self.assertEqual(r["balance_payable"], "674000.00")
        self.assertEqual(r["due_dates"]["final_payment_due_date"], "2027-09-30")
        self.assertEqual(r["due_dates"]["return_due_date"], "2027-11-30")
        self.assertEqual(r["next_year_instalments"]["status"], "not_computed")

    def test_every_rule_used_cites_law_or_circular_not_the_2025_2026_forms(self):
        for t in run(self.FACTS)["trace"]:
            self.assertEqual(t["assessment_year"], "2026/2027")
            for c in t["citations"]:
                self.assertTrue(c["document"].startswith(("data/ird/legislation/", "data/ird/circulars/")), (t["rule"], c))

    def test_confirmed_2026_rules_cite_no_2025_2026_form(self):
        for rule_id, rule in RULES["2026/2027"].items():
            for c in rule["citations"]:
                self.assertNotIn("2025-2026", c["document"], rule_id)

    def test_2025_2026_output_is_not_labelled_an_estimate(self):
        r = run(facts("2025/2026", income={"employment": [{"amount": "3000000"}]}))
        self.assertEqual(r["status"], "computed")

    def test_gain_rate_needs_the_realisation_date(self):
        with self.assertRaises(calc_iit.InputError):
            run(facts("2026/2027", income={"investment_asset_gains": [{"amount": "100"}]}))
        with self.assertRaises(calc_iit.InputError):
            run(facts("2026/2027", income={"investment_asset_gains": [{"amount": "100", "realised_on": "2027-04-01"}]}))
        with self.assertRaises(calc_iit.InputError):
            run(facts("2026/2027", income={"interest": [{"amount": "100", "realised_on": "2026-05-01"}]}))
        r = run(facts("2026/2027", income={"investment_asset_gains": [{"amount": "100", "realised_on": "2026-06-03"}]}))
        self.assertEqual(r["tax"]["investment_asset_gains"]["tax"], "15.00")

    def test_unsettled_rules_still_refuse(self):
        cases = [
            ({"business": [{"amount": "100", "source": "foreign_remitted"}]}, "relief_allocation"),
            ({"special_rate_business": [{"amount": "100"}]}, "special_rate_relief_allocation"),
        ]
        for income, rule_id in cases:
            with self.subTest(rule=rule_id), self.assertRaises(calc_iit.RuleUnconfirmed) as ctx:
                run(facts("2026/2027", income={"employment": [{"amount": "3000000"}], **income}))
            self.assertEqual(ctx.exception.rule_id, rule_id)
        with self.assertRaises(calc_iit.RuleUnconfirmed) as ctx:
            run({"assessment_year": "2026/2027", "residency": "non_resident", "citizen": True,
                 "income": {"interest": [{"amount": "100"}]}})
        self.assertEqual(ctx.exception.rule_id, "non_resident_citizen_interest")

    def test_dividends_final_wht(self):
        r = run(facts("2026/2027", income={"employment": [{"amount": "1000000"}],
                                           "dividends": [{"amount": "100000", "tax_withheld": "0"}]}))
        self.assertEqual(r["tax"]["final_wht_not_deducted"]["tax"], "15000.00")


if __name__ == "__main__":
    unittest.main()
