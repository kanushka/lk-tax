import contextlib
import copy
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import calc_iit  # noqa: E402
import draft_return  # noqa: E402
import form_map  # noqa: E402

EXAMPLE = REPO / "data" / "rules" / "examples" / "facts-2025-2026.json"


def facts(**kw):
    return {"assessment_year": "2025/2026", "residency": "resident", **kw}


def build(raw, **kw):
    return draft_return.build(raw, validate_rules=False, **kw)


def cages(draft):
    return {c["id"]: c["value"] for c in draft["cages"]}


def quiet_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = draft_return.main(argv)
    return code, out.getvalue(), err.getvalue()


class ReturnGuideIllustrations(unittest.TestCase):
    """Figures stated in the 2025/2026 return guide (Asmt_IIT_004_2025_2026_E.pdf), placed in their cages."""

    def assertCages(self, draft, expected):
        got = cages(draft)
        self.assertEqual({k: got.get(k) for k in expected}, expected)

    def test_p4_business_income_only_fills_cages_20_and_50(self):
        d = build(facts(income={"business": [{"amount": "26585000"}]}))
        got = cages(d)
        self.assertEqual((got["20"], got["50"]), ("26585000.00", "26585000.00"))
        for blank in ("10", "30", "40"):
            self.assertNotIn(blank, got)

    def test_example_1_yohani_p39(self):
        d = build(facts(income={"employment": [{"amount": "2880000", "tax_withheld": "74400"}],
                                "interest": [{"amount": "140000", "tax_withheld": "14000"}]}))
        self.assertCages(d, {"10": "2880000.00", "30": "140000.00", "50": "3020000.00", "80": "1800000.00",
                             "120": "1220000.00", "150": "99600.00", "903A": "74400.00", "908": "14000.00",
                             "180": "88400.00", "190": "11200.00"})
        self.assertEqual(d["schedules"], ["Schedule 1", "Schedule 3", "Schedule 7", "Schedule 8", "Schedule 9"])

    def test_example_2_chatura_p40(self):
        d = build(facts(income={"business": [
            {"amount": "9000000", "source": "foreign_remitted", "foreign_tax_paid": "1800000"},
            {"amount": "5000000", "tax_withheld": "250000"}]}, instalments_paid="400000"))
        self.assertCages(d, {"20": "14000000.00", "120": "12200000.00", "809B.3": "1350000.00",
                             "809A.3": "672000.00", "901": "1350000.00", "908": "250000.00", "932": "400000.00",
                             "190": "22000.00"})

    def test_example_3_amith_p42(self):
        d = build(facts(income={"business": [
            {"amount": "10760000"}, {"amount": "28840000"},
            {"amount": "33360000", "source": "foreign_remitted"}, {"amount": "49920000", "source": "foreign_remitted"},
            {"amount": "890000", "tax_withheld": "44500"}]},
            qualifying_payments={"government_donation": "2500000"}, instalments_paid="8160000"))
        self.assertCages(d, {"50": "123770000.00", "5E.A": "2500000.00", "503.2": "2500000.00", "100": "2500000.00",
                             "809B.1": "83280000.00", "809A.1": "36190000.00", "809B.3": "12492000.00",
                             "170": "25040400.00", "190": "16835900.00"})

    def test_example_4_renuka_p44(self):
        d = build(facts(income={
            "employment": [{"amount": "7500000", "tax_withheld": "1571316"}],
            "business": [{"amount": "11500000"}, {"amount": "240000"}],
            "interest": [{"amount": "8000000", "tax_withheld": "800000"}],
            "rent": [{"amount": "1900000", "tax_withheld": "190000"}]},
            reliefs={"solar_panel_unrelieved_cost": "200000"},
            qualifying_payments={"government_donation": "1000000", "samurdhi_shop": "800000"}))
        self.assertCages(d, {"50": "29140000.00", "316": "475000.00", "60": "475000.00", "512": "200000.00",
                             "70": "200000.00", "503.4": "800000.00", "100": "1800000.00", "120": "24865000.00",
                             "170": "8471400.00", "908": "990000.00", "190": "5910084.00"})

    def test_example_5_dimithri_p46(self):
        d = build(facts(income={
            "employment": [{"amount": "9000000", "tax_withheld": "3912000"}, {"amount": "5000000"}],
            "business": [{"amount": "360000"}],
            "rent": [{"amount": "1800000", "tax_withheld": "180000"}],
            "interest": [{"amount": "4500000", "tax_withheld": "450000"}],
            "dividends": [{"amount": "500000", "tax_withheld": "75000"}]},
            reliefs={"solar_panel_unrelieved_cost": "400000"},
            qualifying_payments={"approved_charity": "200000", "government_donation": "250000"},
            instalments_paid="800000"))
        self.assertCages(d, {"101.1": "A", "104.1": "9000000.00", "101.4": "B", "104.4": "5000000.00",
                             "105": "14000000.00", "50": "20660000.00", "503.1": "75000.00", "604.1": "500000.00",
                             "605.1": "75000.00", "120": "17685000.00", "170": "5886600.00", "190": "544600.00"})
        self.assertNotIn("160", cages(d))

    def test_example_6_hasitha_p48(self):
        d = build(facts(income={
            "employment": [{"amount": "16380000", "source": "foreign_remitted", "tax_withheld": "2142000",
                            "remitted_amount": "16380000"}],
            "interest": [{"amount": "3600000", "tax_withheld": "360000"}],
            "rent": [{"amount": "1080000"}]},
            qualifying_payments={"approved_charity": "200000"}, instalments_paid="365000"))
        self.assertCages(d, {"10": "16380000.00", "405.a": "16380000.00", "406.e": "16380000.00",
                             "210A": "16380000.00", "120": "18915000.00", "809A.1": "2535000.00",
                             "809B.3": "2457000.00", "170": "2889600.00", "190": "22600.00"})


class DraftBehaviour(unittest.TestCase):
    def test_placeholder_example_reconciles_with_rule_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = quiet_main([str(EXAMPLE), "--out-dir", tmp])
            self.assertEqual(code, 0, err)
            draft = json.loads((Path(tmp) / "draft.json").read_text())
            self.assertTrue((Path(tmp) / "draft.md").read_text().startswith("# Draft return of income"))
        calc = calc_iit.compute(json.loads(EXAMPLE.read_text()))
        got = cages(draft)
        for cage, value in calc["return_cages"].items():
            if value != "0.00":
                self.assertEqual(got[cage], value, cage)
        self.assertEqual(draft["reconciliation"]["calculator_cages_matched"], 21)
        self.assertGreater(draft["reconciliation"]["printed_formulas_checked"], 30)
        self.assertEqual(got["210A"], "2000000.00")
        kinds = {d["kind"] for d in draft["documents"]}
        self.assertTrue({"apit_t10_certificate", "ait_wht_certificate", "foreign_tax_proof", "charity_receipt",
                         "final_wht_certificate", "foreign_remittance_record", "asset_records"} <= kinds)
        unfilled = {u["id"] for u in draft["unfilled"]}
        self.assertTrue({"header.tin", "103.1", "703.1", "Asmt_IIT_003", "declaration"} <= unfilled)
        self.assertEqual(draft["due_dates"]["return_due_date"], "2026-11-30")
        for c in draft["cages"]:
            self.assertTrue(c["citation"]["document"].endswith(".pdf"))

    def test_terminal_benefits_gains_lottery_and_secondary_employment(self):
        d = build(facts(income={
            "employment": [{"amount": "3000000", "tax_withheld": "100000", "employment_type": "secondary"},
                           {"amount": "5000000", "tax_withheld": "400000", "employment_type": "primary"}],
            "terminal_benefits": [{"amount": "15000000", "tax_withheld": "300000"}],
            "investment_asset_gains": [{"amount": "1000000", "tax_withheld": "100000"}],
            "lottery_winnings": [{"amount": "1000000", "tax_withheld": "70000"}],
            "exempt": [{"label": "ETF", "amount": "200000", "category": "employment"}]},
            instalments_paid=["50000", "50000", "50000", "50000", "25000"]))
        got = cages(d)
        self.assertEqual((got["101.1"], got["104.1"], got["101.4"], got["104.4"]), ("A", "5000000.00", "B", "3000000.00"))
        self.assertEqual((got["903A"], got["904A"]), ("400000.00", "100000.00"))
        self.assertEqual((got["S1-110"], got["111"], got["802.1"]), ("15000000.00", "23000000.00", "15000000.00"))
        self.assertEqual((got["803a.3"], got["803b.1"], got["803b.3"], got["805"], got["130"]),
                         ("0.00", "5000000.00", "300000.00", "300000.00", "300000.00"))
        self.assertEqual((got["806.1"], got["806.3"], got["140"], got["909"]),
                         ("1000000.00", "100000.00", "100000.00", "100000.00"))
        self.assertEqual((got["605.1"], got["612.1"], got["614"], got["811"], got["160"]),
                         ("70000.00", "70000.00", "70000.00", "70000.00", "70000.00"))
        self.assertEqual((got["931"], got["932"], got["114.1"], got["115"], got["210"]),
                         ("25000.00", "225000.00", "200000.00", "200000.00", "200000.00"))
        self.assertIn("933", {u["id"] for u in d["unfilled"]})

    def test_non_resident_citizen_reconciles(self):
        d = build({"assessment_year": "2025/2026", "residency": "non_resident", "citizen": True,
                   "income": {"interest": [{"amount": "3000000", "tax_withheld": "300000"}],
                              "employment": [{"amount": "1000000", "source": "foreign_remitted"}]}})
        got = cages(d)
        self.assertEqual(got["header.non_resident"], "✓")
        self.assertEqual((got["303.1"], got["604.1"], got["605.1"], got["706.1"], got["200"]),
                         ("1800000.00", "1200000.00", "120000.00", "180000.00", "180000.00"))
        self.assertTrue(any("outside the scope" in a for a in d["assumptions"]))

    def test_senior_citizen_and_missing_categories(self):
        d = build(facts(senior_citizen=True, income={
            "interest": [{"amount": "1500000", "tax_withheld": "150000"}],
            "exempt": [{"label": "FCA interest", "amount": "10000"}]}))
        got = cages(d)
        self.assertEqual((got["header.senior_citizen"], got["210"], got["200"]), ("Yes", "10000.00", "150000.00"))
        self.assertIn("317", {u["id"] for u in d["unfilled"]})

    def test_unpublished_return_pack_and_unconfirmed_rule_are_refused_and_nothing_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            facts_path = Path(tmp) / "facts.json"
            facts_path.write_text(json.dumps({"assessment_year": "2026/2027", "residency": "resident",
                                              "income": {"employment": [{"amount": "3000000"}]}}))
            out_dir = Path(tmp) / "out"
            code, _, err = quiet_main([str(facts_path), "--out-dir", str(out_dir)])
            self.assertEqual(code, 1)
            self.assertIn("calc_iit.py", json.loads(err)["error"]["message"])
            self.assertFalse(out_dir.exists())

            rules_dir = Path(tmp) / "rules"
            shutil.copytree(REPO / "data" / "rules", rules_dir)
            path = rules_dir / "2025-2026.json"
            data = json.loads(path.read_text())
            data["rules"]["rent_relief_rate"].update(status="unconfirmed", value=None, citations=[], note="test")
            path.write_text(json.dumps(data))
            code, _, err = quiet_main([str(EXAMPLE), "--out-dir", str(out_dir), "--rules-dir", str(rules_dir)])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(err)["error"]["rule"], "rent_relief_rate")
            self.assertFalse(out_dir.exists())

    def test_reconciliation_failure_exits_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            forms_dir = Path(tmp) / "forms"
            shutil.copytree(REPO / "data" / "forms", forms_dir)
            path = form_map.field_map_path("2025/2026", forms_dir)
            data = json.loads(path.read_text())
            next(f for f in data["fields"] if f["id"] == "50")["formula"] = "10+20"
            path.write_text(json.dumps(data))
            code, _, err = quiet_main([str(EXAMPLE), "--out-dir", str(Path(tmp) / "out"), "--forms-dir", str(forms_dir)])
            self.assertEqual(code, 3)
            self.assertTrue(any("Cage 50" in p for p in json.loads(err)["error"]["problems"]))
            self.assertFalse((Path(tmp) / "out").exists())

    def test_missing_field_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(draft_return.DraftError):
                build(json.loads(EXAMPLE.read_text()), forms_dir=Path(tmp))


class OutputLocation(unittest.TestCase):
    def git(self, cwd, *args):
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    def test_refuses_paths_git_would_track(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            (repo / "data").mkdir(parents=True)
            self.git(repo, "init", "-q")
            (repo / ".gitignore").write_text("private/\n")
            (repo / "data" / "draft.json").write_text("{}")
            self.git(repo, "add", ".")
            for path in (repo / "data" / "draft.json", repo / "data" / "new" / "draft.md", repo / "draft.json"):
                with self.assertRaises(draft_return.UnsafeOutput, msg=str(path)):
                    draft_return.ensure_untracked_location(path)
            draft_return.ensure_untracked_location(repo / "private" / "2025-2026" / "draft.json")
            draft_return.ensure_untracked_location(Path(tmp) / "elsewhere" / "draft.json")

    def test_this_repository(self):
        with self.assertRaises(draft_return.UnsafeOutput):
            draft_return.ensure_untracked_location(REPO / "data" / "rules" / "draft.json")
        draft_return.ensure_untracked_location(REPO / "private" / "2025-2026" / "draft.json")

    def test_cli_refuses_tracked_out_dir_and_writes_nothing(self):
        target = REPO / "data" / "rules" / "examples" / "draft-out"
        code, _, err = quiet_main([str(EXAMPLE), "--out-dir", str(target)])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(err)["error"]["kind"], "unsafe_output_path")
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
