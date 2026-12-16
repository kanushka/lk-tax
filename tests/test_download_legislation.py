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
        ids = [s["id"] for s in legislation.SOURCES]
        paths = [s["local_path"] for s in legislation.SOURCES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(paths), len(set(paths)))
        for source in legislation.SOURCES:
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


if __name__ == "__main__":
    unittest.main()
