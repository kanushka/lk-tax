import contextlib
import io
import json
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import calc_iit  # noqa: E402
import check_rules  # noqa: E402

GUIDE = "Asmt_IIT_004_2025_2026_E.pdf"
SET_GUIDE = "SET_25_26_Detail_Guide_E.pdf"
INSTALMENT_CIRCULAR = "SEC_2026_E_06_ReRiv_E.pdf"
NON_RESIDENT_CIRCULAR = "SEC_2025_E_08_E.pdf"


def facts(year="2025/2026", **kw):
    return {"assessment_year": year, "residency": "resident", **kw}


def run(raw, **kw):
    return calc_iit.compute(raw, validate_rules=False, **kw)


def D(text):
    return Decimal(text)


class OfficialReturnGuideExamples(unittest.TestCase):
    """Worked examples in the 2025/2026 return guide (Asmt_IIT_004_2025_2026_E.pdf, pp. 39-49)."""

    def test_example_1_yohani_p39(self):
        r = run(facts(income={
            "employment": [{"amount": "2880000", "tax_withheld": "74400"}],
            "interest": [{"amount": "140000", "tax_withheld": "14000"}],
        }))
        self.assertEqual(r["assessable_income"]["total"], "3020000.00")
        self.assertEqual(r["taxable_income"]["total"], "1220000.00")
        self.assertEqual(r["tax"]["total"], "99600.00")
        self.assertEqual(r["credits"]["apit"], "74400.00")
        self.assertEqual(r["credits"]["ait_wht"]["interest"], "14000.00")
        self.assertEqual(r["balance_payable"], "11200.00")

    def test_example_2_chatura_foreign_lecturing_p40(self):
        r = run(facts(income={"business": [
            {"label": "foreign lecturing", "amount": "9000000", "source": "foreign_remitted", "foreign_tax_paid": "1800000"},
            {"label": "local lecturing", "amount": "5000000", "tax_withheld": "250000"},
        ]}, instalments_paid="400000"))
        self.assertEqual(r["taxable_income"]["total"], "12200000.00")
        self.assertEqual(r["tax"]["balance_taxable_income"]["foreign_remitted"]["tax"], "1350000.00")
        self.assertEqual(r["tax"]["balance_taxable_income"]["local"]["tax"], "672000.00")
        self.assertEqual(r["credits"]["foreign_tax_credit"]["total"], "1350000.00")
        self.assertEqual(r["credits"]["ait_wht"]["business"], "250000.00")
        self.assertEqual(r["balance_payable"], "22000.00")
        self.assertTrue(any("Foreign-source income" in w for w in r["warnings"]))

    def test_example_3_amith_youtuber_p42(self):
        r = run(facts(income={"business": [
            {"amount": "10760000"}, {"amount": "28840000"},
            {"amount": "33360000", "source": "foreign_remitted"}, {"amount": "49920000", "source": "foreign_remitted"},
            {"label": "guest lecturing", "amount": "890000", "tax_withheld": "44500"},
        ]}, qualifying_payments={"government_donation": "2500000"}, instalments_paid="8160000"))
        self.assertEqual(r["assessable_income"]["total"], "123770000.00")
        self.assertEqual(r["taxable_income"]["foreign_remitted"], "83280000.00")
        self.assertEqual(r["taxable_income"]["local"], "36190000.00")
        self.assertEqual(r["tax"]["balance_taxable_income"]["foreign_remitted"]["tax"], "12492000.00")
        self.assertEqual(r["tax"]["total"], "25040400.00")
        self.assertEqual(r["balance_payable"], "16835900.00")

    def test_example_4_renuka_reliefs_and_qp_p44(self):
        r = run(facts(income={
            "employment": [{"amount": "7500000", "tax_withheld": "1571316"}],
            "business": [{"amount": "11500000"}, {"label": "solar electricity", "amount": "240000"}],
            "interest": [{"amount": "8000000", "tax_withheld": "800000"}],
            "rent": [{"amount": "1900000", "tax_withheld": "190000"}],
        }, reliefs={"solar_panel_unrelieved_cost": "200000"},
            qualifying_payments={"government_donation": "1000000", "samurdhi_shop": "800000"}))
        self.assertEqual(r["assessable_income"]["total"], "29140000.00")
        self.assertEqual(r["reliefs"]["deducted"]["rent_relief"], "475000.00")
        self.assertEqual(r["reliefs"]["deducted"]["solar_panel_relief"], "200000.00")
        self.assertEqual(r["taxable_income"]["total"], "24865000.00")
        self.assertEqual(r["tax"]["total"], "8471400.00")
        self.assertEqual(r["balance_payable"], "5910084.00")

    def test_example_5_dimithri_charity_cap_and_final_dividend_p46(self):
        r = run(facts(income={
            "employment": [{"label": "primary", "amount": "9000000", "tax_withheld": "3912000"},
                           {"label": "secondary", "amount": "5000000"}],
            "business": [{"label": "solar electricity", "amount": "360000"}],
            "rent": [{"amount": "1800000", "tax_withheld": "180000"}],
            "interest": [{"amount": "4500000", "tax_withheld": "450000"}],
            "dividends": [{"amount": "500000", "tax_withheld": "75000"}],
        }, reliefs={"solar_panel_unrelieved_cost": "400000"},
            qualifying_payments={"approved_charity": "200000", "government_donation": "250000"},
            instalments_paid="800000"))
        self.assertEqual(r["assessable_income"]["total"], "20660000.00")
        self.assertEqual(r["qualifying_payments"]["deducted"]["approved_charity"], "75000.00")
        self.assertEqual(r["taxable_income"]["total"], "17685000.00")
        self.assertEqual(r["tax"]["total"], "5886600.00")
        self.assertEqual(r["tax"]["final_wht_not_deducted"]["tax"], "0.00")
        self.assertEqual(r["balance_payable"], "544600.00")

    def test_example_6_hasitha_foreign_employment_p48(self):
        r = run(facts(income={
            "employment": [{"amount": "16380000", "source": "foreign_remitted", "tax_withheld": "2142000"}],
            "interest": [{"amount": "3600000", "tax_withheld": "360000"}],
            "rent": [{"amount": "1080000"}],
        }, qualifying_payments={"approved_charity": "200000"}, instalments_paid="365000"))
        self.assertEqual(r["taxable_income"]["total"], "18915000.00")
        self.assertEqual(r["taxable_income"]["local"], "2535000.00")
        self.assertEqual(r["tax"]["balance_taxable_income"]["foreign_remitted"]["tax"], "2457000.00")
        self.assertEqual(r["tax"]["total"], "2889600.00")
        self.assertEqual(r["balance_payable"], "22600.00")


class OfficialSetGuideExamples(unittest.TestCase):
    """Worked examples in the 2025/2026 SET guide (SET_25_26_Detail_Guide_E.pdf, pp. 10-15)."""

    def test_example_1_jason_estimated_tax_p10(self):
        r = run(facts(income={
            "employment": [{"amount": "30000000", "tax_withheld": "9672000"}],
            "interest": [{"amount": "4000000", "tax_withheld": "400000"}],
            "business": [{"amount": "5000000"}, {"label": "solar", "amount": "200000"},
                         {"label": "foreign consultancy", "amount": "3000000", "source": "foreign_remitted"}],
        }, reliefs={"solar_panel_unrelieved_cost": "2350000"}, qualifying_payments={"government_donation": "1550000"}))
        self.assertEqual(r["taxable_income"]["total"], "38250000.00")
        self.assertEqual(r["tax"]["total"], "12660000.00")
        estimated_tax_payable = D(r["tax"]["total"]) - D(r["credits"]["apit"])
        self.assertEqual(estimated_tax_payable, D("2988000"))
        first = calc_iit.instalment_schedule(estimated_tax_payable, D("400000"), [4, 3, 2, 1])[0]
        self.assertEqual(first["E"], D("647000"))

    def test_example_1_apit_table_01_consistent_with_slabs_p11(self):
        rules = check_rules.load_rules_file(check_rules.rules_path("2025/2026"))
        slabs = rules["rules"]["progressive_slabs"]["value"]
        annual = calc_iit.total(calc_iit.band_tax(D("0"), D("30000000") - D("1800000"), slabs))
        self.assertEqual(annual / 12, D("806000"))
        self.assertEqual(D("2500000") * D("0.36") - D("94000"), D("806000"))

    def test_example_2_aruna_partner_p14(self):
        # The guide prints the business share as 27,000,000 but its total (46,400,000) and the
        # partnership share table (p.14) both use 32,000,000; the test follows the totals.
        r = run(facts(income={
            "business": [{"amount": "32000000"}],
            "interest": [{"amount": "11750000"}],
            "rent": [{"amount": "2650000", "claim_rent_relief": False}],
        }, qualifying_payments={"approved_charity": "100000"}))
        self.assertEqual(r["taxable_income"]["total"], "44525000.00")
        self.assertEqual(r["tax"]["total"], "15549000.00")
        rows = calc_iit.instalment_schedule(D("15549000"), D("1440000"), [4, 3, 2, 1])
        self.assertEqual([row["E"] for row in rows], [D("3527250")] * 4)
        self.assertEqual([row["C"] for row in rows], [D("1440000"), D("4967250"), D("8494500"), D("12021750")])

    def test_example_2_partnership_instalments_p13(self):
        rows = calc_iit.instalment_schedule(D("5130000"), D("2280000"), [4, 3, 2, 1])
        self.assertEqual([row["E"] for row in rows], [D("712500")] * 4)
        self.assertEqual([row["C"] for row in rows], [D("2280000"), D("2992500"), D("3705000"), D("4417500")])


class OfficialInstalmentCircularExamples(unittest.TestCase):
    """SEC/2026/E/06 (Re-Revised), instalments for 2026/2027 from 2025/2026 tax."""

    def test_example_1_mr_x_standard_basis_p3(self):
        r = run(facts(income={"business": [{"amount": "3800000"}]}))
        self.assertEqual(r["tax"]["total"], "270000.00")
        nxt = r["next_year_instalments"]
        self.assertEqual(nxt["status"], "computed")
        self.assertEqual(nxt["A"], "270000.00")
        self.assertEqual(nxt["instalments"][0], {"number": 1, "due_date": "2026-08-15", "B": 4, "C": "0.00", "amount": "67500.00"})
        self.assertEqual([i["amount"] for i in nxt["instalments"]], ["67500.00"] * 4)

    def test_example_2_formula_liqor_p4(self):
        self.assertEqual(calc_iit.instalment_schedule(D("742950000"), D("880000"), [4])[0]["E"], D("185517500"))

    def test_example_3_formula_abc_p6(self):
        self.assertEqual(calc_iit.instalment_schedule(D("143400000"), D("1200000"), [4])[0]["E"], D("35550000"))

    def test_example_6_mrs_p_credits_cover_tax_p10(self):
        r = run(facts(income={
            "employment": [{"amount": "5000000"}], "interest": [{"amount": "1000000"}],
        }, next_year={"expected_apit": "960000", "expected_ait_wht": "90000"}))
        self.assertEqual(r["tax"]["total"], "1032000.00")
        nxt = r["next_year_instalments"]
        self.assertEqual(nxt["A_gross_tax"], "1032000.00")
        self.assertEqual([i["amount"] for i in nxt["instalments"]], ["0.00"] * 4)


class OfficialNonResidentCitizenExamples(unittest.TestCase):
    """SEC/2025/E/08, non-resident Sri Lankan citizens, 2025/2026 (pp. 3-6)."""

    def nr(self, **kw):
        return facts(residency="non_resident", citizen=True, **kw)

    def test_example_1_upul_p3(self):
        r = run(self.nr(income={
            "employment": [{"label": "South Korea", "amount": "4932650", "source": "foreign_not_remitted"}],
            "interest": [{"amount": "990000", "tax_withheld": "99000"}],
            "exempt": [{"label": "FC deposit interest", "amount": "345600"}],
        }))
        self.assertEqual(r["assessable_income"]["total"], "990000.00")
        self.assertEqual(r["taxable_income"]["total"], "0.00")
        self.assertEqual(r["refund_claimable"], "99000.00")
        self.assertEqual(r["return_cages"]["210"], "345600.00")
        self.assertTrue(any("Non-resident" in w for w in r["warnings"]))

    def test_example_2_anuradhi_interest_beyond_headroom_is_final_p4(self):
        r = run(self.nr(income={
            "employment": [{"amount": "9852360", "source": "foreign_not_remitted"}],
            "interest": [{"amount": "2480000", "tax_withheld": "248000"},
                         {"label": "Australia", "amount": "650325", "source": "foreign_not_remitted"}],
            "rent": [{"label": "Australia", "amount": "3450680", "source": "foreign_not_remitted"}],
            "exempt": [{"amount": "965300"}],
        }))
        self.assertEqual(r["assessable_income"]["total"], "1800000.00")
        self.assertEqual(r["credits"]["ait_wht"]["interest"], "180000.00")
        self.assertEqual(r["tax"]["final_wht_not_deducted"]["tax"], "0.00")
        self.assertEqual(r["refund_claimable"], "180000.00")

    def test_example_3_suhail_rent_no_rent_relief_p5(self):
        r = run(self.nr(income={
            "rent": [{"amount": "4338000"}],
            "interest": [{"amount": "1325000", "tax_withheld": "132500"}],
        }))
        self.assertEqual(r["taxable_income"]["total"], "2538000.00")
        self.assertEqual(r["reliefs"]["deducted"]["rent_relief"], "0.00")
        self.assertEqual(r["tax"]["total"], "433680.00")
        self.assertEqual(r["credits"]["ait_wht"]["interest"], "0.00")
        self.assertEqual(r["balance_payable"], "433680.00")


class EdgeCases(unittest.TestCase):
    def tax_on(self, taxable):
        r = run(facts(income={"business": [{"amount": str(D(taxable) + D("1800000"))}]}))
        return r["tax"]["total"]

    def test_income_below_personal_relief_refunds_ait(self):
        r = run(facts(senior_citizen=True, income={"interest": [{"amount": "1500000", "tax_withheld": "150000"}]}))
        self.assertEqual(r["taxable_income"]["total"], "0.00")
        self.assertEqual(r["reliefs"]["unused"], "300000.00")
        self.assertEqual(r["refund_claimable"], "150000.00")
        self.assertTrue(any("quarterly" in n for n in r["notes"]))

    def test_slab_boundaries(self):
        self.assertEqual(self.tax_on("1000000"), "60000.00")
        self.assertEqual(self.tax_on("1500000"), "150000.00")
        self.assertEqual(self.tax_on("2000000"), "270000.00")
        self.assertEqual(self.tax_on("2500000"), "420000.00")
        self.assertEqual(self.tax_on("2500100"), "420036.00")

    def test_foreign_income_alone_uses_6_percent_then_cap(self):
        r = run(facts(income={"employment": [{"amount": "4800000", "source": "foreign_remitted"}]}))
        rows = r["tax"]["balance_taxable_income"]["foreign_remitted"]["bands"]
        self.assertEqual([row["rate"] for row in rows], ["0.06", "0.15", "0.15", "0.15", "0.15"])
        self.assertEqual(r["tax"]["total"], "360000.00")

    def test_credits_exceeding_tax_give_refund(self):
        r = run(facts(income={"employment": [{"amount": "3000000", "tax_withheld": "200000"}]}))
        self.assertEqual(r["tax"]["total"], "96000.00")
        self.assertEqual(r["balance_payable"], "0.00")
        self.assertEqual(r["refund_claimable"], "104000.00")

    def test_foreign_tax_credit_never_exceeds_tax_on_foreign_income(self):
        r = run(facts(income={"business": [{"amount": "2000000", "source": "foreign_remitted", "foreign_tax_paid": "900000"}]}))
        self.assertEqual(r["credits"]["foreign_tax_credit"]["total"], r["tax"]["total"])
        self.assertEqual(r["refund_claimable"], "0.00")

    def test_investment_asset_gain_taxed_separately_without_personal_relief(self):
        r = run(facts(income={"investment_asset_gains": [{"amount": "1000000"}]}))
        self.assertEqual(r["taxable_income"]["total"], "1000000.00")
        self.assertEqual(r["tax"]["investment_asset_gains"]["tax"], "100000.00")
        nxt = r["next_year_instalments"]
        self.assertEqual(nxt["status"], "computed")
        self.assertEqual(nxt["A_gross_tax"], "0.00")
        self.assertEqual(nxt["A_includes"], {})

    def test_instalment_a_includes_terminal_benefit_tax_but_not_gains_tax(self):
        r = run(facts(income={"business": [{"amount": "3800000"}], "investment_asset_gains": [{"amount": "1000000"}],
                              "terminal_benefits": [{"amount": "15000000"}]}))
        nxt = r["next_year_instalments"]
        self.assertEqual(r["tax"]["terminal_benefits"]["tax"], "300000.00")
        self.assertEqual(nxt["A_includes"], {"terminal_benefits": "300000.00"})
        self.assertEqual(nxt["A_gross_tax"], "570000.00")

    def test_instalment_a_includes_final_wht_not_withheld(self):
        r = run(facts(income={"business": [{"amount": "3800000"}], "dividends": [{"amount": "100000"}]}))
        self.assertEqual(r["next_year_instalments"]["A_gross_tax"], "285000.00")

    def test_reliefs_beyond_other_income_are_not_set_against_terminal_benefits(self):
        r = run(facts(income={"employment": [{"amount": "1000000"}], "terminal_benefits": [{"amount": "12000000"}]},
                      qualifying_payments={"government_donation": "100000"}))
        self.assertEqual(r["reliefs"]["deducted"]["personal_relief"], "1000000.00")
        self.assertEqual(r["reliefs"]["unused"], "800000.00")
        self.assertEqual(r["qualifying_payments"]["unused"]["government_donation"], "100000.00")
        self.assertEqual(r["tax"]["terminal_benefits"]["tax"], "120000.00")
        self.assertEqual(r["tax"]["balance_taxable_income"]["tax"], "0.00")

    def test_charity_limited_to_a_third_of_taxable_income_after_the_donation(self):
        r = run(facts(income={"business": [{"amount": "2000000"}]}, qualifying_payments={"approved_charity": "75000"}))
        self.assertEqual(r["qualifying_payments"]["deducted"]["approved_charity"], "50000.00")
        self.assertEqual(r["taxable_income"]["total"], "150000.00")
        self.assertTrue(any("Rs. 50000.00" in w and "Rs. 75000.00" in w for w in r["warnings"]))

    def test_charity_limit_readings_agree_without_warning(self):
        r = run(facts(income={"business": [{"amount": "3000000"}]}, qualifying_payments={"approved_charity": "75000"}))
        self.assertEqual(r["qualifying_payments"]["deducted"]["approved_charity"], "75000.00")
        self.assertFalse(any("Approved-charity" in w for w in r["warnings"]))

    def test_charity_limit_counts_government_donations_first(self):
        r = run(facts(income={"business": [{"amount": "2200000"}]},
                      qualifying_payments={"approved_charity": "75000", "government_donation": "100000"}))
        self.assertEqual(r["qualifying_payments"]["deducted"]["approved_charity"], "75000.00")
        self.assertEqual(r["taxable_income"]["total"], "225000.00")

    def test_charity_limit_helper(self):
        self.assertEqual(calc_iit.charity_limit(D("200000"), D("0"), D("0")), D("50000"))
        self.assertEqual(calc_iit.charity_limit(D("100"), D("1000"), D("0")), D("0"))
        self.assertEqual(calc_iit.charity_limit(D("0"), D("0"), D("300000")), D("100000"))

    def test_foreign_income_not_remitted_taxed_at_ordinary_rates_without_cap(self):
        r = run(facts(income={"business": [{"amount": "5000000", "source": "foreign_not_remitted"}]}))
        self.assertEqual(r["taxable_income"]["foreign_remitted"], "0.00")
        self.assertEqual(r["taxable_income"]["total"], "3200000.00")
        self.assertEqual(r["tax"]["total"], "672000.00")
        self.assertIn("foreign_income_not_remitted", {t["rule"] for t in r["trace"]})

    def test_terminal_benefits_concessionary_bands(self):
        r = run(facts(income={"employment": [{"amount": "3000000"}], "terminal_benefits": [{"amount": "25000000"}]}))
        self.assertEqual(r["tax"]["terminal_benefits"]["tax"], "1200000.00")

    def test_final_wht_not_deducted_is_payable(self):
        r = run(facts(income={"dividends": [{"amount": "100000"}]}))
        self.assertEqual(r["return_cages"]["160"], "15000.00")
        self.assertEqual(r["balance_payable"], "15000.00")

    def test_fraction_of_a_cent_is_rounded_with_warning(self):
        r = run(facts(income={"business": [{"amount": "2800000.05"}]}))
        self.assertEqual(r["tax"]["total"], "60000.01")
        self.assertTrue(any("rounded half-up" in w for w in r["warnings"]))

    def test_disputed_fact_is_flagged(self):
        r = run(facts(income={"business": [{"amount": "100"}]}, disputed_facts=["residence for part of the year"]))
        self.assertTrue(any("Disputed fact" in w for w in r["warnings"]))

    def test_trace_cites_every_rule_used(self):
        r = run(facts(income={"employment": [{"amount": "3000000"}]}))
        used = {t["rule"] for t in r["trace"]}
        self.assertTrue({"personal_relief", "progressive_slabs"} <= used)
        self.assertNotIn("relief_allocation", used)
        for t in r["trace"]:
            self.assertTrue(t["citations"])
            for c in t["citations"]:
                self.assertTrue(c["document"].startswith("data/ird/"))


class Refusals(unittest.TestCase):
    def assertRefuses(self, raw, rule_id):
        with self.assertRaises(calc_iit.RuleUnconfirmed) as ctx:
            run(raw)
        self.assertEqual(ctx.exception.rule_id, rule_id)

    def test_2026_2027_relief_order_with_foreign_income_is_unsettled(self):
        self.assertRefuses(facts("2026/2027", income={"employment": [{"amount": "3000000"}],
                                                      "business": [{"amount": "100", "source": "foreign_remitted"}]}),
                           "relief_allocation")

    def test_foreign_tax_credit_on_income_not_remitted(self):
        with self.assertRaises(calc_iit.InputError):
            run(facts(income={"business": [{"amount": "1", "source": "foreign_not_remitted", "foreign_tax_paid": "1"}]}))

    def test_qualifying_payments_beyond_other_income_with_gains(self):
        self.assertRefuses(facts(income={"business": [{"amount": "10"}], "investment_asset_gains": [{"amount": "100"}]},
                                 qualifying_payments={"government_donation": "1000"}),
                           "qualifying_payments_against_investment_asset_gains")

    def test_non_resident_non_citizen(self):
        with self.assertRaises(calc_iit.InputError) as ctx:
            run(facts(residency="non_resident", citizen=False, income={"interest": [{"amount": "1"}]}))
        self.assertIn("88(1A)(b)", str(ctx.exception))

    def test_special_rate_income(self):
        self.assertRefuses(facts(income={"special_rate_business": [{"amount": "1"}]}), "special_rate_relief_allocation")

    def test_no_rules_file_for_year(self):
        with self.assertRaises(calc_iit.InputError):
            run(facts("2019/2020"))

    def test_rejects_float_and_unknown_fields(self):
        with self.assertRaises(calc_iit.InputError):
            run(facts(income={"employment": [{"amount": 1.5}]}))
        with self.assertRaises(calc_iit.InputError):
            run(facts(salary="1"))

    def test_form_placement_fields_accepted_and_ignored_in_the_computation(self):
        plain = run(facts(income={"employment": [{"amount": "3000000"}], "exempt": [{"amount": "100"}],
                                  "business": [{"amount": "500000", "source": "foreign_remitted"}]}))
        placed = run(facts(income={"employment": [{"amount": "3000000", "employment_type": "secondary"}],
                                   "exempt": [{"amount": "100", "category": "investment"}],
                                   "business": [{"amount": "500000", "source": "foreign_remitted",
                                                 "remitted_amount": "500000"}]}))
        self.assertEqual(plain["return_cages"], placed["return_cages"])

    def test_form_placement_fields_validated(self):
        bad = [{"employment": [{"amount": "1", "employment_type": "main"}]},
               {"interest": [{"amount": "1", "employment_type": "primary"}]},
               {"business": [{"amount": "1", "remitted_amount": "1"}]},
               {"business": [{"amount": "1", "source": "foreign_remitted", "remitted_amount": 1.5}]},
               {"exempt": [{"amount": "1", "category": "pension"}]},
               {"interest": [{"amount": "1", "category": "investment"}]}]
        for income in bad:
            with self.assertRaises(calc_iit.InputError, msg=str(income)):
                run(facts(income=income))

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "facts.json"
            path.write_text(json.dumps(facts(income={"employment": [{"amount": "1", "salary_arrears": "1"}]})))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = calc_iit.main([str(path)])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(err.getvalue())["error"]["rule"], "salary_arrears_prior_year_tax")
            path.write_text("{}")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(calc_iit.main([str(path)]), 1)


class PlaceholderExample(unittest.TestCase):
    def test_readme_example_runs_end_to_end_with_rules_validation(self):
        example = Path(__file__).parents[1] / "data" / "rules" / "examples" / "facts-2025-2026.json"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(calc_iit.main([str(example)]), 0)
        result = json.loads(out.getvalue())
        self.assertEqual(result["assessment_year"], "2025/2026")
        self.assertIn(result["next_year_instalments"]["status"], {"computed", "not_computed"})


if __name__ == "__main__":
    unittest.main()
