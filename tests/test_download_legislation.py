import contextlib
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path


SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "download_legislation.py"
SPEC = importlib.util.spec_from_file_location("download_legislation", SCRIPT_PATH)
legislation = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(legislation)

PDF = b"%PDF-1.4 test"
SOURCES = [
    {"id": "a", "title": "A Act", "amends": [], "source_url": "https://example.test/a.pdf", "local_path": "2026/a.pdf"},
    {"id": "b", "title": "B Act", "amends": ["a"], "source_url": "https://example.test/b.pdf", "local_path": "2026/b.pdf"},
]


class Fetcher:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        response = self.responses[url]
        if isinstance(response, Exception):
            raise response
        return response


class BuildManifestTests(unittest.TestCase):
    def test_sources_are_official_and_unique(self):
        ids = [s["id"] for s in legislation.FIXED_SOURCES]
        paths = [s["local_path"] for s in legislation.FIXED_SOURCES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(paths), len(set(paths)))
        for source in legislation.FIXED_SOURCES:
            self.assertRegex(source["source_url"], r"^https://www\.(parliament\.lk|ird\.gov\.lk)/")
            self.assertTrue(source["local_path"].endswith(".pdf"))
            for amended in source["amends"]:
                self.assertTrue(amended in ids or " of " in amended, amended)

    def test_downloads_records_checksum_and_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            fetch = Fetcher({"https://example.test/a.pdf": PDF, "https://example.test/b.pdf": OSError("down")})
            manifest = legislation.build_manifest(out, fetch, SOURCES)
            a, b = manifest["entries"]
            self.assertEqual(a["status"], "downloaded")
            self.assertEqual(a["sha256"], hashlib.sha256(PDF).hexdigest())
            self.assertEqual(a["bytes"], len(PDF))
            self.assertEqual((out / "2026" / "a.pdf").read_bytes(), PDF)
            self.assertEqual(b["status"], "failed")
            self.assertIn("down", b["error"])
            self.assertEqual((manifest["downloaded_count"], manifest["failed_count"]), (1, 1))

    def test_rejects_non_pdf_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            fetch = Fetcher({"https://example.test/a.pdf": b"<html>", "https://example.test/b.pdf": PDF})
            manifest = legislation.build_manifest(Path(tmp), fetch, SOURCES)
            self.assertEqual(manifest["entries"][0]["status"], "failed")
            self.assertFalse((Path(tmp) / "2026" / "a.pdf").exists())

    def test_rerun_skips_matching_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            first = Fetcher({s["source_url"]: PDF for s in SOURCES})
            manifest = legislation.build_manifest(out, first, SOURCES)
            (out / "manifest.json").write_text(json.dumps(manifest))
            second = Fetcher({})
            again = legislation.build_manifest(out, second, SOURCES)
            self.assertEqual(second.calls, [])
            self.assertEqual(again["entries"], manifest["entries"])

    def test_verify_detects_checksum_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            manifest = legislation.build_manifest(out, Fetcher({s["source_url"]: PDF for s in SOURCES}), SOURCES)
            (out / "manifest.json").write_text(json.dumps(manifest))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(legislation.verify(out), 0)
                (out / "2026" / "a.pdf").write_bytes(b"%PDF changed")
                self.assertEqual(legislation.verify(out), 1)

    def test_unlisted_previous_entry_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            manifest = legislation.build_manifest(out, Fetcher({s["source_url"]: PDF for s in SOURCES}), SOURCES)
            (out / "manifest.json").write_text(json.dumps(manifest))
            again = legislation.build_manifest(out, Fetcher({}), SOURCES[1:])
            kept = next(e for e in again["entries"] if e["id"] == "a")
            self.assertIs(kept["listed"], False)
            self.assertEqual(kept["sha256"], hashlib.sha256(PDF).hexdigest())
            self.assertEqual(again["downloaded_count"], 2)


BASE = "https://www.ird.gov.lk/en/publications/Acts_Income Tax_2017/"
ACTS_PAGE = f"""
<div>Income Tax (IT) - w.e.f. Y/A 2018/2019
<a href="{BASE}IR_Act_No_24_2017_E.pdf">Inland Revenue Act, No.24 of 2017 [Certified on 24th October,2017]</a>
<a href="{BASE}Guide to Inland Revenue Act.pdf">Guide to Inland Revenue Act (Draft)</a>
<a href="{BASE}IR_Act_No._04_2023_E.pdf">Inland Revenue (Amendment) Act, No.04 of 2023 [Certified on 08th May 2023]</a>
<a href="{BASE}IR_Act_No_02-2025_E.pdf">Inland Revenue (Amendment) Act, No.02 of 2025&nbsp; [Certified on 20th of March, 2025]</a>
<a href="{BASE}IRA_Cons_Act_-_2025_Changes.pdf">Consolidated Text of the Inland Revenue Act, No. 24 of 2017
 [Incorporating Amendments up to 31st March 2025]</a>
<a href="{BASE}IR_Act_No._04_2023_E.pdf">duplicate link</a>
<a href="https://www.ird.gov.lk/en/publications/Income Tax_Documents/IRAct 18_2013_E.pdf">Inland Revenue (Amendment) Act, No. 18 of 2013</a>
</div>"""


class ParseIrdActsTests(unittest.TestCase):
    def test_parses_principal_amendments_and_consolidated(self):
        sources, skipped = legislation.parse_ird_acts(ACTS_PAGE)
        by_id = {s["id"]: s for s in sources}
        self.assertEqual(skipped, ["Guide to Inland Revenue Act (Draft)"])
        self.assertEqual(list(by_id), [
            "inland_revenue_act_24_2017",
            "inland_revenue_amendment_act_4_2023",
            "inland_revenue_amendment_act_2_2025",
            "inland_revenue_act_24_2017_consolidated_2025-03-31",
        ])
        principal = by_id["inland_revenue_act_24_2017"]
        self.assertEqual((principal["kind"], principal["certified_date"]), ("principal", "2017-10-24"))
        self.assertEqual(principal["source_url"], BASE.replace(" ", "%20") + "IR_Act_No_24_2017_E.pdf")
        amendment = by_id["inland_revenue_amendment_act_2_2025"]
        self.assertEqual(amendment["title"], "Inland Revenue (Amendment) Act, No. 2 of 2025")
        self.assertEqual(amendment["certified_date"], "2025-03-20")
        self.assertEqual(amendment["amends"], ["inland_revenue_act_24_2017"])
        self.assertEqual(amendment["local_path"], "2025/Inland_Revenue_Amendment_Act_No_2_of_2025.pdf")
        consolidated = by_id["inland_revenue_act_24_2017_consolidated_2025-03-31"]
        self.assertEqual(consolidated["kind"], "consolidated")
        self.assertEqual(consolidated["consolidates"], ["inland_revenue_act_24_2017"])
        self.assertTrue(consolidated["local_path"].startswith("consolidated/"))

    def test_ird_sources_are_unique_and_official(self):
        sources, _ = legislation.parse_ird_acts(ACTS_PAGE)
        self.assertEqual(len({s["local_path"] for s in sources}), len(sources))
        for source in sources:
            self.assertRegex(source["source_url"], r"^https://www\.ird\.gov\.lk/[^ ]+\.pdf$")


class MainTests(unittest.TestCase):
    def test_main_writes_manifest_from_listing(self):
        sources, _ = legislation.parse_ird_acts(ACTS_PAGE)
        responses = {s["source_url"]: PDF for s in sources + legislation.FIXED_SOURCES}
        responses[legislation.IRD_ACTS_PAGE] = ACTS_PAGE.encode()
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                code = legislation.main(["--output", tmp], fetcher=Fetcher(responses))
            manifest = json.loads((Path(tmp) / "manifest.json").read_text())
        self.assertEqual(code, 0)
        self.assertEqual(manifest["entry_count"], len(sources) + len(legislation.FIXED_SOURCES))
        self.assertEqual(manifest["listing"]["skipped_labels"], ["Guide to Inland Revenue Act (Draft)"])

    def test_main_leaves_manifest_when_listing_has_no_act(self):
        with tempfile.TemporaryDirectory() as tmp:
            fetch = Fetcher({legislation.IRD_ACTS_PAGE: b"<html>maintenance</html>"})
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(legislation.main(["--output", tmp], fetcher=fetch), 1)
            self.assertFalse((Path(tmp) / "manifest.json").exists())
            self.assertEqual(fetch.calls, [legislation.IRD_ACTS_PAGE])

    def test_main_fails_when_listing_unreachable(self):
        with tempfile.TemporaryDirectory() as tmp:
            fetch = Fetcher({legislation.IRD_ACTS_PAGE: OSError("down")})
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(legislation.main(["--output", tmp], fetcher=fetch), 1)


if __name__ == "__main__":
    unittest.main()
