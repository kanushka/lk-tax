import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


import build_index  # noqa: E402

STUB = {
    "circular_no": None,
    "revision": None,
    "date": None,
    "subject": None,
    "summary": None,
    "tax_types": [],
    "topics": [],
    "assessment_years": None,
    "revises": [],
    "revised_by": [],
    "relevant_to_individuals": None,
    "reviewed": False,
    "reviewed_sha256": None,
}


def entry(path, title="T", sha="sha-"):
    return {"local_path": path, "title": title, "source_url": f"https://example.test/{path}", "status": "downloaded",
            "sha256": sha + path}


def manifest(*entries):
    return {"entries": list(entries)}


def meta(**overrides):
    return {**STUB, **overrides}


EMPTY_FORMS = {"entries": []}


class ParseTitleTests(unittest.TestCase):
    def test_parse_title_modern(self):
        title = "Circular to Taxpayers - Quarterly - Circular No: SEC/2026/E/06 (Re-Revised) [12 August 2026]"
        self.assertEqual(
            build_index.parse_title(title),
            {"circular_no": "SEC/2026/E/06", "revision": "Re-Revised", "date": "2026-08-12"},
        )

    def test_parse_title_no_space_before_bracket(self):
        result = build_index.parse_title("Circular to Withholding Agents - Circular No: SEC/2026/E/04[08 June 2026]")
        self.assertEqual(result["circular_no"], "SEC/2026/E/04")
        self.assertIsNone(result["revision"])
        self.assertEqual(result["date"], "2026-06-08")

    def test_parse_title_abbreviated_month(self):
        result = build_index.parse_title("Circular to VAT Registered Persons -Circular No. 2011/07 [09 Sep 2011] Illustrations to VAT Return")
        self.assertEqual(result["date"], "2011-09-09")
        self.assertEqual(result["circular_no"], "2011/07")

    def test_parse_title_unrecognised_returns_nulls(self):
        self.assertEqual(
            build_index.parse_title("Some notice with no number"),
            {"circular_no": None, "revision": None, "date": None},
        )
        result = build_index.parse_title("Implementation of VAT on Special Projects. Sec/2008/03. [05 Aug 2008]")
        self.assertEqual(result["date"], "2008-08-05")
        self.assertIn(result["circular_no"], (None, "SEC/2008/03"))

    def test_parse_title_odd_date_forms(self):
        self.assertEqual(build_index.parse_title("X - Circular No. SEC/2025/E/06 [19.11.2025]")["date"], "2025-11-19")
        self.assertEqual(build_index.parse_title("X - Circular No. SEC/2024/E/01 [04 January2023]")["date"], "2023-01-04")
        self.assertEqual(build_index.parse_title("X - Circular No: SEC/2022/E/06(Revised) [17 March 2023]")["revision"], "Revised")


class SyncTests(unittest.TestCase):
    def test_sync_adds_stub_and_keeps_curated_fields(self):
        existing = meta(subject="X", reviewed=True)
        mf = manifest(
            entry("a.pdf", "T - Circular No: SEC/2026/E/06 (Re-Revised) [12 August 2026]"),
            entry("b.pdf", "T - Circular No: SEC/2026/E/06 (Re-Revised) [12 August 2026]"),
        )
        result = build_index.sync_metadata(mf, {"a.pdf": existing})
        self.assertEqual(result["a.pdf"]["subject"], "X")
        self.assertTrue(result["a.pdf"]["reviewed"])
        self.assertEqual(result["a.pdf"]["circular_no"], "SEC/2026/E/06")
        self.assertEqual(
            result["b.pdf"],
            meta(circular_no="SEC/2026/E/06", revision="Re-Revised", date="2026-08-12"),
        )
        self.assertEqual(list(result["b.pdf"]), list(STUB))

    def test_sync_does_not_overwrite_filled_parsed_fields(self):
        mf = manifest(entry("a.pdf", "T - Circular No: SEC/2026/E/06 [12 August 2026]"))
        result = build_index.sync_metadata(mf, {"a.pdf": meta(circular_no="MANUAL")})
        self.assertEqual(result["a.pdf"]["circular_no"], "MANUAL")
        self.assertEqual(result["a.pdf"]["date"], "2026-08-12")

    def test_sync_adds_reviewed_sha_key_without_touching_other_fields(self):
        old = {k: v for k, v in meta(subject="X", reviewed=True).items() if k != "reviewed_sha256"}
        result = build_index.sync_metadata(manifest(entry("a.pdf")), {"a.pdf": old})
        self.assertIsNone(result["a.pdf"]["reviewed_sha256"])
        self.assertTrue(result["a.pdf"]["reviewed"])
        self.assertEqual(result["a.pdf"]["subject"], "X")

    def test_sync_keeps_existing_reviewed_sha(self):
        result = build_index.sync_metadata(
            manifest(entry("a.pdf")), {"a.pdf": meta(reviewed=True, reviewed_sha256="old")})
        self.assertEqual(result["a.pdf"]["reviewed_sha256"], "old")
        self.assertTrue(result["a.pdf"]["reviewed"])

    def test_sync_keeps_orphans(self):
        result = build_index.sync_metadata(manifest(entry("a.pdf")), {"gone.pdf": meta(subject="old")})
        self.assertEqual(result["gone.pdf"]["subject"], "old")
        self.assertEqual(list(result), ["a.pdf", "gone.pdf"])


class ValidateTests(unittest.TestCase):
    def test_validate_rejects_unknown_topic_and_bad_revision_path(self):
        mf = manifest(entry("a.pdf"))
        errors = build_index.validate_metadata(
            {"a.pdf": meta(topics=["nonsense"], tax_types=["vat"], revised_by=["missing.pdf"])},
            mf,
        )
        self.assertEqual(len(errors), 2)

    def test_validate_accepts_known_values(self):
        mf = manifest(entry("a.pdf"), entry("b.pdf"))
        metadata = {"a.pdf": meta(topics=["employment"], tax_types=["apit"], revises=["b.pdf"]), "b.pdf": meta()}
        self.assertEqual(build_index.validate_metadata(metadata, mf), [])


    def test_validate_accepts_orphaned_metadata_key_as_revision_target(self):
        mf = manifest(entry("a.pdf"))
        metadata = {"a.pdf": meta(revised_by=["gone.pdf"]), "gone.pdf": meta()}
        self.assertEqual(build_index.validate_metadata(metadata, mf), [])

    def test_validate_rejects_path_that_is_neither_manifest_nor_metadata(self):
        mf = manifest(entry("a.pdf"))
        errors = build_index.validate_metadata({"a.pdf": meta(revises=["nowhere.pdf"])}, mf)
        self.assertEqual(len(errors), 1)

    def test_validate_rejects_non_list_fields(self):
        mf = manifest(entry("a.pdf"))
        for field in ("tax_types", "topics", "revises", "revised_by"):
            for bad in (None, "vat"):
                errors = build_index.validate_metadata({"a.pdf": meta(**{field: bad})}, mf)
                self.assertEqual(len(errors), 1, (field, bad))

    def test_validate_assessment_years(self):
        mf = manifest(entry("a.pdf"))
        for good in (None, [], ["2023/2024", "2025/2026"]):
            self.assertEqual(build_index.validate_metadata({"a.pdf": meta(assessment_years=good)}, mf), [])
        for bad in ("2023/2024", ["2023-2024"], ["2023/2025"], [2023], ["2023/2024 "]):
            errors = build_index.validate_metadata({"a.pdf": meta(assessment_years=bad)}, mf)
            self.assertEqual(len(errors), 1, bad)


class RenderTests(unittest.TestCase):
    def test_render_status_values(self):
        mf = manifest(entry("a.pdf"), entry("b.pdf"), entry("c.pdf"))
        metadata = {
            "a.pdf": meta(),
            "b.pdf": meta(reviewed=True, reviewed_sha256="sha-b.pdf", revised_by=["a.pdf"]),
            "c.pdf": meta(reviewed=True, reviewed_sha256="sha-c.pdf"),
        }
        metadata["a.pdf"]["circular_no"] = "SEC/2026/E/06"
        metadata["a.pdf"]["revision"] = "Re-Revised"
        out = build_index.render_index(mf, metadata, EMPTY_FORMS)
        self.assertIn("metadata pending", out)
        self.assertIn("latest in corpus", out)
        self.assertIn("revised by SEC/2026/E/06 (Re-Revised)", out)

    def test_render_status_requires_matching_reviewed_sha(self):
        mf = manifest(entry("a.pdf"), entry("b.pdf"), entry("c.pdf"))
        metadata = {
            "a.pdf": meta(reviewed=True, reviewed_sha256="sha-a.pdf"),
            "b.pdf": meta(reviewed=True, reviewed_sha256="different"),
            "c.pdf": meta(reviewed=True, reviewed_sha256=None),
        }
        rows = build_index.render_index(mf, metadata, EMPTY_FORMS).splitlines()
        rows = [r for r in rows if "circulars/" in r]
        self.assertIn("latest in corpus", next(r for r in rows if "circulars/a.pdf)" in r))
        self.assertIn("metadata pending", next(r for r in rows if "circulars/b.pdf)" in r))
        self.assertIn("metadata pending", next(r for r in rows if "circulars/c.pdf)" in r))

    def test_render_revised_by_without_revision_has_no_parenthetical(self):
        mf = manifest(entry("a.pdf"), entry("b.pdf"))
        metadata = {
            "a.pdf": meta(circular_no="SEC/2026/E/01"),
            "b.pdf": meta(reviewed=True, reviewed_sha256="sha-b.pdf", revised_by=["a.pdf"]),
        }
        out = build_index.render_index(mf, metadata, EMPTY_FORMS)
        self.assertIn("revised by SEC/2026/E/01 |", out)
        self.assertNotIn("(original)", out)

    def test_render_how_to_use_says_years_never_exclude(self):
        out = build_index.render_index(manifest(), {}, EMPTY_FORMS)
        self.assertIn("Use Years only to include a row, never to exclude one.", out)
        self.assertIn("A blank Years cell means the document names no year of assessment.", out)

    def test_render_escapes_pipe_and_encodes_links(self):
        mf = manifest(entry("estimated-tax/SET_Schedule_25_26(Tax_Credit)_E.pdf", "A | B"))
        out = build_index.render_index(mf, {}, EMPTY_FORMS)
        self.assertIn("A \\| B", out)
        self.assertIn("circulars/estimated-tax/SET_Schedule_25_26%28Tax_Credit%29_E.pdf", out)
        self.assertIn("%28Tax_Credit%29_E.pdf.md", out)

    def test_render_lists_orphans_and_pending_form_year(self):
        forms = {"entries": [{"assessment_year": "2026-2027", "status": "pending", "documents": []}]}
        out = build_index.render_index(manifest(), {"orphan.pdf": meta()}, forms)
        self.assertIn("## Orphaned metadata", out)
        self.assertIn("orphan.pdf", out)
        self.assertIn("not published on source page", out)

    def test_render_omits_orphans_section_when_empty(self):
        self.assertNotIn("Orphaned", build_index.render_index(manifest(entry("a.pdf")), {"a.pdf": meta()}, EMPTY_FORMS))

    def test_render_form_documents_link_into_year_directory(self):
        forms = {"entries": [{"assessment_year": "2025-2026", "documents": [
            {"title": "Return", "url": "https://example.test/r.pdf", "local_path": "return-pack/r.pdf", "status": "downloaded"}]}]}
        out = build_index.render_index(manifest(), {}, forms)
        self.assertIn("forms/individual/2025-2026/return-pack/r.pdf.md", out)

    def test_render_is_deterministic(self):
        mf = manifest(entry("a.pdf"))
        mf["entries"][0]["retrieved_at_utc"] = "2026-11-27T07:57:48+00:00"
        first = build_index.render_index(mf, {"a.pdf": meta()}, EMPTY_FORMS)
        self.assertEqual(first, build_index.render_index(mf, {"a.pdf": meta()}, EMPTY_FORMS))
        self.assertNotIn("2026-11-27T07", first)

    def test_render_legislation_links_and_amends(self):
        legislation = {"entries": [
            {"id": "base", "title": "Base Act, No. 1 of 2021", "certified_date": "2021-05-27", "amends": [],
             "source_url": "https://example.test/base.pdf", "local_path": "2021/base.pdf", "status": "downloaded"},
            {"id": "amd", "title": "Base (Amendment) Act", "certified_date": "2026-01-20",
             "amends": ["base", "Other Act, No. 24 of 2017"],
             "source_url": "https://example.test/amd.pdf", "local_path": "2026/amd.pdf", "status": "downloaded"},
            {"id": "gone", "title": "Missing Act", "amends": [],
             "source_url": "https://example.test/gone.pdf", "local_path": "2026/gone.pdf", "status": "failed"},
        ]}
        out = build_index.render_index(manifest(), {}, EMPTY_FORMS, legislation)
        self.assertIn("## Legislation", out)
        self.assertIn("[text](legislation/2021/base.pdf.md)", out)
        self.assertIn("| Base (Amendment) Act | other | 2026-01-20 | Base Act, No. 1 of 2021, Other Act, No. 24 of 2017 |"
                      "  | metadata pending |", out)
        gone = next(line for line in out.splitlines() if line.startswith("| Missing Act"))
        self.assertIn("download failed", gone)
        self.assertNotIn("legislation/2026/gone.pdf", out)

    def test_render_without_legislation_has_empty_section(self):
        out = build_index.render_index(manifest(), {}, EMPTY_FORMS)
        self.assertTrue(out.rstrip().endswith("| --- | --- | --- | --- | --- | --- | --- | --- | --- |"))

    def test_render_legislation_orders_acts_and_shows_reviewed_commencement(self):
        legislation = {"entries": [
            leg("cons", "consolidated", consolidated_to="2025-03-31", consolidates=["ira"]),
            leg("amd2", "amendment", certified_date="2025-03-20", amends=["ira"]),
            leg("ira", "principal", certified_date="2017-10-24"),
            leg("amd1", "amendment", certified_date="2021-05-13", amends=["ira"], listed=False),
        ]}
        metadata = {"2021/amd1.pdf": {**build_index.LEGISLATION_STUB, "commencement": "From 1 April 2021.",
                                      "reviewed": True, "reviewed_sha256": "sha-amd1"}}
        out = build_index.render_index(manifest(), {}, EMPTY_FORMS, legislation, metadata)
        rows = [line.split(" | ")[0] for line in out.splitlines() if line.startswith("| Act ") and not line.startswith("| Act |")]
        self.assertEqual(rows, ["| Act ira", "| Act amd1", "| Act amd2", "| Act cons"])
        self.assertIn("| Act amd1 | amendment (no longer listed at source) | 2021-05-13 | Act ira | From 1 April 2021. | "
                      "reviewed |", out)
        self.assertIn("| Act amd2 | amendment | 2025-03-20 | Act ira |  | metadata pending |", out)
        self.assertIn("| Act cons | consolidated | 2025-03-31 | Act ira |", out)


def leg(ident, kind, **fields):
    year = (fields.get("certified_date") or fields.get("consolidated_to") or "2000")[:4]
    return {"id": ident, "kind": kind, "title": f"Act {ident}", "source_url": f"https://example.test/{ident}.pdf",
            "local_path": f"{year}/{ident}.pdf", "status": "downloaded", "sha256": f"sha-{ident}", **fields}


class LegislationMetadataTests(unittest.TestCase):
    def test_sync_adds_stubs_for_downloaded_acts_and_keeps_curated(self):
        legislation = {"entries": [leg("a", "principal", certified_date="2017-10-24"),
                                   {**leg("b", "amendment"), "status": "failed"}]}
        curated = {"2017/a.pdf": {"summary": "kept"}, "old.pdf": {"summary": "orphan"}}
        synced = build_index.sync_legislation_metadata(legislation, curated)
        self.assertEqual(list(synced), ["2017/a.pdf", "old.pdf"])
        self.assertEqual(synced["2017/a.pdf"]["summary"], "kept")
        self.assertIs(synced["2017/a.pdf"]["reviewed"], False)

    def test_validate_rejects_bad_dates_and_reviewed_without_commencement(self):
        errors = build_index.validate_legislation_metadata({
            "a.pdf": {"operation_dates": ["01.04.2025"]},
            "b.pdf": {"operation_dates": [], "reviewed": True},
            "c.pdf": {"operation_dates": ["2025-04-01"], "reviewed": True, "commencement": "x"},
        })
        self.assertEqual(len(errors), 2)
        self.assertIn("legislation/a.pdf", errors[0])
        self.assertIn("legislation/b.pdf", errors[1])

    def test_pending_legislation_requires_matching_sha(self):
        legislation = {"entries": [leg("a", "principal", certified_date="2017-10-24")]}
        stale = {"2017/a.pdf": {"reviewed": True, "reviewed_sha256": "other"}}
        current = {"2017/a.pdf": {"reviewed": True, "reviewed_sha256": "sha-a"}}
        self.assertEqual(len(build_index.pending_legislation(legislation, stale)), 1)
        self.assertEqual(build_index.pending_legislation(legislation, current), [])


PRINCIPAL_SIDECAR = """---
source: 2017/ira.pdf
---

## Page 1

                    ARRANGEMENT OF SECTIONS
  1.     Short title and the effective date of the Act.          1
  2.     Charging provision.                                     1
 90.     Payment of tax by quarterly instalment.                 2
 91.     Statement of estimated tax payable and other             3
         particulars.

## Page 2

  1. This Act may be cited as the Inland Revenue Act,      Short title
  2. (1) Income tax shall be payable for each year of      Charging

## Page 3

2  Inland Revenue Act, No. 24 of 2017
  90. (1) A person who is an "instalment payer" shall pay  Payment of tax

## Page 4

   91 (1) Every person who is an instalment payer for a    Statement of

## Page 5

                     FIRST SCHEDULE                   (Section 2)
"""

AMENDMENT_SIDECAR = """---
source: 2025/amd.pdf
---

## Page 1

  2. Section 90 of the Inland Revenue Act, No. 24 of 2017   Amendment of
(hereinafter referred to as the "principal enactment") is hereby amended

## Page 2

  3. The following new section is hereby inserted immediately after section 91 of the principal enactment,
and shall have effect as section 91A of that enactment: -
  4. The First Schedule to the principal
enactment is hereby amended
"""


class SectionsTests(unittest.TestCase):
    def write(self, root, relative, text):
        path = root / "legislation" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%PDF")
        path.with_name(path.name + ".md").write_text(text, encoding="utf-8")

    def test_render_sections_maps_principal_and_amending_pages(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root, "2017/ira.pdf", PRINCIPAL_SIDECAR)
            self.write(root, "2025/amd.pdf", AMENDMENT_SIDECAR)
            legislation = {"entries": [
                {**leg("ira", "principal", certified_date="2017-10-24"), "act_no": "24 of 2017"},
                {**leg("amd", "amendment", certified_date="2025-03-20", amends=["ira"]), "act_no": "2 of 2025"},
            ]}
            out = build_index.render_sections(legislation, root)
        self.assertIn("| Provision | Title | Act No. 24/2017 | No. 2/2025 |", out)
        self.assertIn("| s. 90 | Payment of tax by quarterly instalment. | [3](2017/ira.pdf#page=3) | "
                      "[1](2025/amd.pdf#page=1) |", out)
        self.assertIn("| s. 91 | Statement of estimated tax payable and other particulars. | [4](2017/ira.pdf#page=4) |"
                      " [2](2025/amd.pdf#page=2) |", out)
        self.assertIn("| s. 91A |  |  | [2](2025/amd.pdf#page=2) |", out)
        self.assertIn("| First Schedule |  | [5](2017/ira.pdf#page=5) | [2](2025/amd.pdf#page=2) |", out)

    def test_render_sections_without_principal_is_none(self):
        self.assertIsNone(build_index.render_sections({"entries": [leg("a", "other")]}, Path(".")))


class MainTests(unittest.TestCase):
    def test_check_fails_on_invalid_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "circulars").mkdir()
            (root / "forms" / "individual").mkdir(parents=True)
            (root / "circulars" / "manifest.json").write_text(json.dumps(manifest(entry("a.pdf"))), encoding="utf-8")
            (root / "forms" / "individual" / "manifest.json").write_text(json.dumps(EMPTY_FORMS), encoding="utf-8")
            (root / "circulars" / "metadata.json").write_text(
                json.dumps({"a.pdf": meta(topics=["nonsense"])}), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build_index.main(["--data-root", str(root), "--check"]), 1)

    def test_check_detects_stale_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "circulars").mkdir()
            (root / "forms" / "individual").mkdir(parents=True)
            (root / "circulars" / "manifest.json").write_text(
                json.dumps(manifest(entry("2026/a.pdf", "T - Circular No: SEC/2026/E/01 [23 March 2026]"))), encoding="utf-8")
            (root / "forms" / "individual" / "manifest.json").write_text(json.dumps(EMPTY_FORMS), encoding="utf-8")
            args = ["--data-root", str(root)]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build_index.main(args), 0)
                self.assertEqual(build_index.main(args + ["--check"]), 0)
                index = root / "INDEX.md"
                index.write_text(index.read_text(encoding="utf-8") + "\nedit\n", encoding="utf-8")
                self.assertEqual(build_index.main(args + ["--check"]), 1)

    def test_pending_lists_only_unreviewed_or_replaced_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "circulars").mkdir()
            (root / "forms" / "individual").mkdir(parents=True)
            (root / "circulars" / "manifest.json").write_text(
                json.dumps(manifest(entry("a.pdf", "New | one"), entry("b.pdf", "Done"), entry("c.pdf", "Replaced"))),
                encoding="utf-8")
            (root / "circulars" / "metadata.json").write_text(json.dumps({
                "b.pdf": meta(reviewed=True, reviewed_sha256="sha-b.pdf"),
                "c.pdf": meta(reviewed=True, reviewed_sha256="old"),
            }), encoding="utf-8")
            before = (root / "circulars" / "metadata.json").read_text(encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(build_index.main(["--data-root", str(root), "--pending"]), 0)
            self.assertEqual(out.getvalue().splitlines(),
                             ["- New \\| one: `circulars/a.pdf`", "- Replaced: `circulars/c.pdf`"])
            self.assertEqual((root / "circulars" / "metadata.json").read_text(encoding="utf-8"), before)
            self.assertFalse((root / "INDEX.md").exists())

    def test_main_reads_legislation_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "legislation").mkdir()
            (root / "legislation" / "manifest.json").write_text(json.dumps({"entries": [
                {"id": "a", "title": "An Act", "amends": [], "source_url": "https://example.test/a.pdf",
                 "local_path": "2026/a.pdf", "status": "downloaded"}]}), encoding="utf-8")
            (root / "circulars").mkdir()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build_index.main(["--data-root", str(root)]), 0)
            self.assertIn("[pdf](legislation/2026/a.pdf)", (root / "INDEX.md").read_text(encoding="utf-8"))
            self.assertIn("2026/a.pdf", json.loads((root / "legislation" / "metadata.json").read_text()))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(build_index.main(["--data-root", str(root), "--pending"]), 0)
            self.assertIn("`legislation/2026/a.pdf`", out.getvalue())
            self.assertEqual(build_index.main(["--data-root", str(root), "--check"]), 0)


if __name__ == "__main__":
    unittest.main()
