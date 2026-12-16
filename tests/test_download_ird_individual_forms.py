import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).parents[1] / "scripts"
FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(SCRIPTS))

import corpus  # noqa: E402
import download_ird_individual_forms as forms  # noqa: E402

FORMS_HTML = (FIXTURES / "ird_forms_page.html").read_text(encoding="utf-8")
CALENDAR_HTML = (FIXTURES / "ird_tax_calendar_page.html").read_text(encoding="utf-8")
BASE = "https://www.ird.gov.lk/en/Downloads/"

NEW_YEAR_SECTION = """
<h5>Returns of Income - Year of Assessment 2026/2027&#8203;<br/></h5>
<h4><i class="fold open"></i>Individuals<br/></h4>
<a href="/en/Downloads/IT_Individuals_Doc/Asmt_IIT_001_2026_2027_E.pdf">Return of Income - [Asmt_IIT_001_E]</a>
<a href="/en/Downloads/IT_Individuals_Doc/Asmt_IIT_002_2026_2027_E.pdf">Schedules to Return of Income</a>
<h4>Partnerships</h4>
<a href="/en/Downloads/IT_Partnerships_Doc/Asmt_PIT_001_2026_2027_E.pdf">Return of Income - [Asmt_PIT_001_E]</a>
"""


def with_new_year(html):
    marker = "Returns of Income - Year of Assessment 2025/2026"
    position = html.index(marker)
    start = html.rindex("<h5", 0, position)
    return html[:start] + NEW_YEAR_SECTION + html[start:]


def item(url, year="2025-2026", category="return-pack", title="T"):
    return {"url": BASE + url, "title": title, "assessment_year": year, "category": category,
            "source": "forms_page", "section": "S", "group": "G"}


class FakeFetcher:
    def __init__(self, contents=None, missing=(), failing=()):
        self.contents = contents or {}
        self.missing = set(missing)
        self.failing = set(failing)
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        if url in self.failing:
            raise OSError("connection reset")
        if url in self.missing or url not in self.contents:
            raise forms.NotServed(url)
        return self.contents[url]


def pdf(text):
    return b"%PDF-1.4 " + text.encode()


def run(output, discovered, fetcher, now, old=None, probe=False):
    manifest_path = output / "manifest.json"
    if old is None and manifest_path.exists():
        old = json.loads(manifest_path.read_text())
    manifest, errors = forms.refresh(old or {}, discovered, output, fetcher, now, probe=probe)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    forms.write_pending_notes(output, manifest)
    return manifest, errors


def documents(manifest, directory):
    entry = next(e for e in manifest["entries"] if (e.get("directory") or e["assessment_year"]) == directory)
    return {d["url"].rsplit("/", 1)[-1]: d for d in entry["documents"]}


class YearDetectionTests(unittest.TestCase):
    def test_assessment_year_needs_consecutive_years(self):
        self.assertEqual(forms.assessment_year("Returns of Income - Year of Assessment 2025/2026"), "2025-2026")
        self.assertEqual(forms.assessment_year("Certificate - 2019/2020 - (P.A.Y.E./T.10)"), "2019-2020")
        self.assertIsNone(forms.assessment_year("Declaration - 2026 - (ISD/WHT/02-E)"))
        self.assertIsNone(forms.assessment_year("2025/2027"))

    def test_document_kind_from_filename(self):
        self.assertEqual(forms.document_kind(BASE + "IT_SET_Doc/SET_Schedule_25_26(Tax_Credit)_E.pdf"),
                         "estimated_tax_credit_schedule")
        self.assertEqual(forms.document_kind(BASE + "IT_SET_Doc/SET_25_26_Detail_Guide_E.pdf"), "estimated_tax_guide")
        self.assertEqual(forms.document_kind(BASE + "IT_SET_Doc/SET_2324_E.pdf"), "estimated_tax_statement")
        self.assertEqual(forms.document_kind(BASE + "x/Unknown.pdf"), "other")


class PageParsingTests(unittest.TestCase):
    def setUp(self):
        self.found = forms.discover(FORMS_HTML, CALENDAR_HTML)
        self.by_name = {d["url"].rsplit("/", 1)[-1]: d for d in self.found}

    def test_return_packs_found_for_every_listed_year(self):
        years = {d["assessment_year"] for d in self.found if d["category"] == "return-pack"}
        self.assertEqual(years, {"2021-2022", "2022-2023", "2023-2024", "2024-2025", "2025-2026"})
        self.assertEqual(self.by_name["Asmt_IIT_001_2024_2025_E.pdf"]["url"],
                         BASE + "IT_Individuals_Doc/Asmt_IIT_001_2024_2025_E.pdf")

    def test_year_independent_and_year_bound_forms(self):
        self.assertIsNone(self.by_name["TPR_002_E-R2.0.pdf"]["assessment_year"])
        self.assertEqual(self.by_name["TPR_002_E-R2.0.pdf"]["category"], "registration")
        self.assertIsNone(self.by_name["ISD_WHT_02_2026_E.pdf"]["assessment_year"])
        self.assertEqual(self.by_name["APIT_T10_2324_EST.pdf"]["assessment_year"], "2023-2024")
        self.assertEqual(self.by_name["APIT_T10_2324_EST.pdf"]["category"], "employment-credit")
        self.assertEqual(self.by_name["RFN_WHT_02_2425_E.pdf"]["assessment_year"], "2024-2025")
        self.assertEqual(self.by_name["SEC_2026_SA_01_E.pdf"]["assessment_year"], "2026-2027")
        self.assertEqual(self.by_name["SEC_2026_SA_01_E.pdf"]["category"], "estimated-tax")

    def test_non_individual_documents_are_excluded(self):
        for name in ("TPR_001_E.pdf", "Asmt_PIT_001_2025_2026_E.pdf", "Asmt_CIT_001_2025_2026_E.pdf",
                     "ASMT_WHT_001_2025_2026_E.pdf", "Asmt_APIT_001_2025_2026_E.pdf", "Asmt_VAT_001_E.pdf",
                     "Asmt_VATFS_003_E.pdf", "TVD_Entity_E.pdf", "CLR_002_2024_STE.pdf", "Taxpayer_Charter_Final.pdf"):
            self.assertNotIn(name, self.by_name)

    def test_tax_calendar_found(self):
        calendar = self.by_name["Tax_Calendar_2026_E.pdf"]
        self.assertEqual((calendar["category"], calendar["source"]), ("tax-calendar", "tax_calendar_page"))

    def test_new_assessment_year_section_is_picked_up(self):
        found = forms.discover(with_new_year(FORMS_HTML), CALENDAR_HTML)
        names = {d["url"].rsplit("/", 1)[-1]: d for d in found}
        self.assertEqual(names["Asmt_IIT_001_2026_2027_E.pdf"]["assessment_year"], "2026-2027")
        self.assertEqual(names["Asmt_IIT_001_2026_2027_E.pdf"]["category"], "return-pack")
        self.assertNotIn("Asmt_PIT_001_2026_2027_E.pdf", names)

    def test_unparseable_pages_are_errors(self):
        with self.assertRaises(forms.PageStructureError):
            forms.discover("<html><body>maintenance</body></html>")
        without_returns = FORMS_HTML.replace("Returns of Income", "Returns")
        with self.assertRaises(forms.PageStructureError):
            forms.discover(without_returns)
        with self.assertRaises(forms.PageStructureError):
            forms.discover(FORMS_HTML, "<html><a href='/x.pdf'>x</a></html>")


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "ird"
        self.output = self.root / "forms" / "individual"
        self.output.mkdir(parents=True)
        self.discovered = [
            item("IT_Individuals_Doc/Asmt_IIT_001_2025_2026_E.pdf"),
            item("IT_Individuals_Doc/Guide_to_IIT_2526_E.pdf"),
            item("TaxpayerRegistrationDocs/TPR_002_E-R2.0.pdf", year=None, category="registration"),
        ]
        self.fetcher = FakeFetcher({d["url"]: pdf(d["url"]) for d in self.discovered})

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_run_downloads_and_files_by_year(self):
        manifest, errors = run(self.output, self.discovered, self.fetcher, "t1")
        self.assertEqual(errors, [])
        doc = documents(manifest, "2025-2026")["Asmt_IIT_001_2025_2026_E.pdf"]
        self.assertEqual(doc["local_path"], "return-pack/Asmt_IIT_001_2025_2026_E.pdf")
        self.assertEqual(doc["kind"], "return_of_income")
        self.assertTrue((self.output / "2025-2026/return-pack/Asmt_IIT_001_2025_2026_E.pdf").is_file())
        self.assertTrue((self.output / "general/registration/TPR_002_E-R2.0.pdf").is_file())
        self.assertEqual(manifest["entries"][-1]["directory"], "general")
        self.assertIsNone(manifest["entries"][-1]["assessment_year"])

    def test_next_year_gets_pending_marker_until_published(self):
        manifest, _ = run(self.output, self.discovered, self.fetcher, "t1")
        statuses = {e["assessment_year"]: e["status"] for e in manifest["entries"]}
        self.assertEqual(statuses["2026-2027"], "return_pack_not_published")
        self.assertEqual(statuses["2025-2026"], "published")
        note = self.output / "2026-2027" / "README.md"
        self.assertIn("not published", note.read_text())

        new = item("IT_Individuals_Doc/Asmt_IIT_001_2026_2027_E.pdf", year="2026-2027")
        self.fetcher.contents[new["url"]] = pdf("new")
        manifest, _ = run(self.output, [*self.discovered, new], self.fetcher, "t2")
        statuses = {e["assessment_year"]: e["status"] for e in manifest["entries"]}
        self.assertEqual(statuses["2026-2027"], "published")
        self.assertEqual(statuses["2027-2028"], "return_pack_not_published")
        self.assertFalse(note.exists())
        self.assertTrue((self.output / "2027-2028" / "README.md").exists())

    def test_second_run_changes_only_timestamp(self):
        first, _ = run(self.output, self.discovered, self.fetcher, "t1")
        second, errors = run(self.output, self.discovered, self.fetcher, "t2")
        self.assertEqual(errors, [])
        first["source_page_checked_at_utc"] = second["source_page_checked_at_utc"]
        self.assertEqual(first, second)

    def test_disappeared_document_is_kept_and_flagged(self):
        run(self.output, self.discovered, self.fetcher, "t1")
        manifest, errors = run(self.output, self.discovered[1:], self.fetcher, "t2")
        self.assertEqual(errors, [])
        doc = documents(manifest, "2025-2026")["Asmt_IIT_001_2025_2026_E.pdf"]
        self.assertEqual(doc["missing_since_utc"], "t2")
        self.assertFalse(doc["listed_on_source_page"])
        self.assertEqual(doc["status"], "downloaded")
        self.assertTrue((self.output / "2025-2026" / doc["local_path"]).is_file())

        manifest, _ = run(self.output, self.discovered[1:], self.fetcher, "t3")
        self.assertEqual(documents(manifest, "2025-2026")["Asmt_IIT_001_2025_2026_E.pdf"]["missing_since_utc"], "t2")

        manifest, _ = run(self.output, self.discovered, self.fetcher, "t4")
        doc = documents(manifest, "2025-2026")["Asmt_IIT_001_2025_2026_E.pdf"]
        self.assertNotIn("missing_since_utc", doc)
        self.assertTrue(doc["listed_on_source_page"])

    def test_changed_bytes_preserve_superseded_copy(self):
        first, _ = run(self.output, self.discovered, self.fetcher, "t1")
        url = self.discovered[0]["url"]
        old_sha = documents(first, "2025-2026")["Asmt_IIT_001_2025_2026_E.pdf"]["sha256"]
        self.fetcher.contents[url] = pdf("revised")
        manifest, errors = run(self.output, self.discovered, self.fetcher, "t2")
        self.assertEqual(errors, [])
        doc = documents(manifest, "2025-2026")["Asmt_IIT_001_2025_2026_E.pdf"]
        self.assertNotEqual(doc["sha256"], old_sha)
        [old] = doc["superseded"]
        self.assertEqual(old["sha256"], old_sha)
        self.assertEqual(old["superseded_at_utc"], "t2")
        self.assertEqual(old["local_path"], f"return-pack/superseded/Asmt_IIT_001_2025_2026_E.{old_sha[:12]}.pdf")
        self.assertEqual((self.output / "2025-2026" / old["local_path"]).read_bytes(), pdf(url))
        self.assertEqual((self.output / "2025-2026" / doc["local_path"]).read_bytes(), pdf("revised"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(forms.verify_archive(self.output), 0)

    def test_superseded_versions_are_corpus_documents(self):
        run(self.output, self.discovered, self.fetcher, "t1")
        self.fetcher.contents[self.discovered[0]["url"]] = pdf("revised")
        run(self.output, self.discovered, self.fetcher, "2026-12-16T00:00:00+00:00")
        root = self.root
        docs = [d for d in corpus.iter_documents(root) if "Asmt_IIT_001" in d.local_path]
        self.assertEqual(len(docs), 2)
        self.assertTrue(any("(superseded 2026-12-16)" in d.title for d in docs))
        self.assertTrue(all(d.pdf_path.is_file() for d in docs))
        general = [d for d in corpus.iter_documents(root) if "TPR_002" in d.local_path]
        self.assertIsNone(general[0].assessment_year)
        self.assertEqual(general[0].pdf_path, self.output / "general/registration/TPR_002_E-R2.0.pdf")

    def test_download_failure_is_reported_and_keeps_previous_copy(self):
        run(self.output, self.discovered, self.fetcher, "t1")
        self.fetcher.failing.add(self.discovered[0]["url"])
        manifest, errors = run(self.output, self.discovered, self.fetcher, "t2")
        self.assertEqual(len(errors), 1)
        doc = documents(manifest, "2025-2026")["Asmt_IIT_001_2025_2026_E.pdf"]
        self.assertEqual(doc["status"], "downloaded")
        self.assertIn("connection reset", doc["error"])

    def test_first_download_failure_is_recorded_as_failed(self):
        self.fetcher.failing.add(self.discovered[0]["url"])
        manifest, errors = run(self.output, self.discovered, self.fetcher, "t1")
        self.assertEqual(len(errors), 1)
        self.assertEqual(documents(manifest, "2025-2026")["Asmt_IIT_001_2025_2026_E.pdf"]["status"], "failed")

    def test_probes_add_served_documents_and_record_unavailable_ones(self):
        served = BASE + "IT_SET_Doc/SET_2025_2026_E.pdf"
        self.fetcher.contents[served] = pdf("set")
        manifest, errors = run(self.output, self.discovered, self.fetcher, "t1", probe=True)
        self.assertEqual(errors, [])
        doc = documents(manifest, "2025-2026")["SET_2025_2026_E.pdf"]
        self.assertEqual((doc["source"], doc["listed_on_source_page"]), ("url_pattern", False))
        self.assertEqual(doc["local_path"], "estimated-tax/SET_2025_2026_E.pdf")
        entry = next(e for e in manifest["entries"] if e["assessment_year"] == "2025-2026")
        gaps = {g["kind"] for g in entry["unavailable"]}
        self.assertEqual(gaps, {"estimated_tax_credit_schedule", "estimated_tax_guide"})
        self.assertNotIn(BASE + "IT_Individuals_Doc/Guide_to_IIT_2526_E.pdf",
                         [u for u in self.fetcher.calls[len(self.discovered):]])

    def test_probe_network_error_is_an_error_and_keeps_probed_copy(self):
        served = BASE + "IT_SET_Doc/SET_2025_2026_E.pdf"
        self.fetcher.contents[served] = pdf("set")
        run(self.output, self.discovered, self.fetcher, "t1", probe=True)
        self.fetcher.failing.add(served)
        manifest, errors = run(self.output, self.discovered, self.fetcher, "t2", probe=True)
        self.assertEqual(len(errors), 1)
        self.assertNotIn("missing_since_utc", documents(manifest, "2025-2026")["SET_2025_2026_E.pdf"])

    def test_verify_detects_checksum_mismatch(self):
        manifest, _ = run(self.output, self.discovered, self.fetcher, "t1")
        (self.output / "2025-2026/return-pack/Asmt_IIT_001_2025_2026_E.pdf").write_bytes(b"%PDF tampered")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(forms.verify_archive(self.output), 1)
        self.assertIn("checksum mismatch", err.getvalue())


if __name__ == "__main__":
    unittest.main()
