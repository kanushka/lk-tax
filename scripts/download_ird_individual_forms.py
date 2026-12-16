#!/usr/bin/env python3
"""Archive the official IRD individual income-tax forms, discovered from the IRD Forms page.

The Forms page lists return packs under "Returns of Income - Year of Assessment YYYY/YYYY"
headings, estimate forms under "Estimates", and year-independent forms in groups under
"Forms". This script keeps only the individual-relevant documents (see the rule tables
below), files each under its assessment year or `general/`, and records every document in
`manifest.json`. A document that leaves the page is kept and flagged with
`missing_since_utc`; a document whose bytes change at the same URL has its previous copy
moved to `superseded/` and recorded under `superseded`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen


SOURCE_PAGE = "https://www.ird.gov.lk/en/Downloads/SitePages/Forms.aspx?menuid=1603"
TAX_CALENDAR_PAGE = "https://www.ird.gov.lk/en/publications/SitePages/Tax Calendar.aspx?menuid=1405"
PROBE_BASE = "https://www.ird.gov.lk/en/Downloads/"
USER_AGENT = "lk-tax-archive/1.0 (personal research archive)"
GENERAL = "general"

YEAR_PAIR = re.compile(r"\b(20\d{2})\s*/\s*(20\d{2})\b")
RETURNS_SECTION = re.compile(r"^Returns of Income\b", re.IGNORECASE)
ESTIMATES_SECTION = re.compile(r"^Estimates\b", re.IGNORECASE)
FORMS_SECTION = re.compile(r"^Forms\b", re.IGNORECASE)
INDIVIDUALS_GROUP = re.compile(r"^Individuals?\b", re.IGNORECASE)
ESTIMATES_DENY = re.compile(r"Value Added Tax|VAT|Financial Services", re.IGNORECASE)
CALENDAR_LINK = re.compile(r"/Tax[ _%20]*Calendar_Documents/[^/]+\.pdf$", re.IGNORECASE)

# Groups under the "Forms" heading that hold individual-relevant documents. A link is kept
# when its group matches and, if a title pattern is given, its title matches too. Anything
# else on the page (company, partnership, NGO, VAT, SVAT, stamp duty, liquor, TVRS,
# employer and withholding-agent statements in "Other Tax Returns") is excluded.
FORMS_RULES: tuple[tuple[str, str | None, str, str], ...] = (
    # group pattern, title pattern, year-independent category, assessment-year category
    (r"^Taxpayer Registration", r"\(For Individual|^Application for Tax Type Registration$",
     "registration", "registration"),
    (r"^Administrative Review", None, "disputes", "disputes"),
    (r"^Clearances", r"Migration|Outward Remittances|Tax Residency", "clearances", "clearances"),
    (r"^Terminal Benefits", None, "terminal-benefits", "terminal-benefits"),
    (r"^Advance Personal Income Tax", None, "employment", "employment-credit"),
    (r"^Withholding Tax", r"Individual", "withholding", "withholding"),
    (r"^Tax on Voluntary Disclosure", r"Individual", "voluntary-disclosure", "voluntary-disclosure"),
    (r"^Refunds$", None, "refunds", "refunds"),
    (r"^Senior Citizen Refund", None, "refunds", "refunds"),
    (r"^Other$", r"Senior Citizens", "withholding", "withholding"),
)

PURPOSES = {
    "return-pack": "Return of income pack",
    "estimated-tax": "Estimated tax and instalments",
    "employment-credit": "APIT deduction certificate (T.10)",
    "employment": "APIT employee declarations",
    "registration": "Taxpayer registration",
    "withholding": "WHT/AIT declarations",
    "refunds": "Refunds",
    "clearances": "Clearances and residency",
    "terminal-benefits": "Terminal benefits",
    "disputes": "Administrative review and appeal",
    "voluntary-disclosure": "Voluntary disclosure (historical)",
    "tax-calendar": "Tax calendar",
}

KINDS: tuple[tuple[str, str], ...] = (
    (r"^Asmt_IIT_001", "return_of_income"),
    (r"^Asmt_IIT_002", "return_schedules"),
    (r"^Asmt_IIT_003", "assets_and_liabilities"),
    (r"^Asmt_IIT_004", "return_completion_guide"),
    (r"^Guide_to_IIT", "online_filing_guide"),
    (r"^Asmt_IT_\d{4}_\d+", "affidavit_section_135"),
    (r"^SET_Schedule", "estimated_tax_credit_schedule"),
    (r"^SET_.*Detail_Guide", "estimated_tax_guide"),
    (r"^SET_", "estimated_tax_statement"),
    (r"^SEC_\d{4}_SA_", "instalment_declaration"),
    (r"^STCS", "instalment_tax_credit_schedule"),
    (r"^(APIT|PAYE)_T10", "apit_t10_certificate"),
    (r"^APIT_001", "primary_employment_declaration"),
    (r"^APIT_002", "secondary_employment_declaration"),
    (r"^TPR_002", "taxpayer_registration_individual"),
    (r"^TPR_005", "tax_type_registration"),
    (r"^TPR_009", "registration_change_individual"),
    (r"^ISD_WHT", "non_taxable_status_declaration"),
    (r"^WHT_Senior", "senior_citizen_declaration_to_bank"),
    (r"^RFN_WHT_01", "senior_citizen_refund_registration"),
    (r"^RFN_WHT_02", "senior_citizen_refund_application"),
    (r"^RFN_Bank", "refund_bank_registration"),
    (r"^AR_001", "administrative_review"),
    (r"^OBJ_001", "objection"),
    (r"^APL_001", "appeal"),
    (r"Clearance_Certificate", "migration_clearance"),
    (r"Clearance_Outward", "outward_remittance_clearance"),
    (r"^CLR_TRC", "tax_residency_certificate"),
    (r"^PAYE_Term_Ben_Guide", "terminal_benefits_guide"),
    (r"^PAYE_Term_Ben", "terminal_benefits_application"),
    (r"^TVD_IND", "voluntary_disclosure_individual"),
    (r"^Tax_Calendar", "tax_calendar"),
)

# Official documents IRD stopped linking but still serves at predictable URLs. They are
# probed only for years whose return pack is listed and whose page lists no such document.
PROBES: dict[str, tuple[str, tuple[str, ...]]] = {
    "estimated_tax_statement": ("estimated-tax", (
        "IT_SET_Doc/SET_{y1}_{y2}_E.pdf", "IT_SET_Doc/SET_{s1}{s2}_E.pdf", "IT_SET_Doc/SET_{s1}_{s2}_E.pdf")),
    "estimated_tax_credit_schedule": ("estimated-tax", ("IT_SET_Doc/SET_Schedule_{s1}_{s2}(Tax_Credit)_E.pdf",)),
    "estimated_tax_guide": ("estimated-tax", ("IT_SET_Doc/SET_{s1}_{s2}_Detail_Guide_E.pdf",)),
    "online_filing_guide": ("return-pack", (
        "IT_Individuals_Doc/Guide_to_IIT_{s1}{s2}_E.pdf", "IT_Individuals_Doc/Guide_to_IIT_{s1}{s2}.pdf")),
}

PROBE_TITLES = {
    "estimated_tax_statement": "Statement of Estimated Income Tax Payable [SET_E]",
    "estimated_tax_credit_schedule": "Statement of Estimated Tax (SET) - Credit Schedule",
    "estimated_tax_guide": "Instructions for completion of the Statement of Estimated Tax Payable",
    "online_filing_guide": "Guide to File Individual Return of Income Online",
}

RETURN_PACK_KINDS = {"return_of_income", "return_schedules", "assets_and_liabilities", "return_completion_guide"}


class PageStructureError(RuntimeError):
    pass


class NotServed(Exception):
    pass


def _clean(text: str) -> str:
    text = unescape(text).replace("​", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def normalize_url(page_url: str, href: str) -> str:
    parts = urlsplit(urljoin(page_url, href.strip()))
    return urlunsplit((parts.scheme, parts.netloc, unquote(parts.path), "", ""))


def request_url(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, quote(parts.path), parts.query, parts.fragment))


class FormsPageParser(HTMLParser):
    """Collect every PDF link with the nearest section (h3/h5) and group (h4) heading."""

    def __init__(self, page_url: str) -> None:
        super().__init__(convert_charrefs=False)
        self.page_url = page_url
        self.links: list[dict[str, str]] = []
        self.section = ""
        self.group = ""
        self._heading: str | None = None
        self._heading_text: list[str] = []
        self._href: str | None = None
        self._link_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("h3", "h4", "h5"):
            self._heading, self._heading_text = tag, []
        elif tag == "a":
            self._href, self._link_text = dict(attrs).get("href"), []

    def handle_data(self, data: str) -> None:
        if self._heading:
            self._heading_text.append(data)
        if self._href is not None:
            self._link_text.append(data)

    def handle_entityref(self, name: str) -> None:
        self.handle_data(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.handle_data(f"&#{name};")

    def handle_endtag(self, tag: str) -> None:
        if tag == self._heading:
            text = _clean("".join(self._heading_text))
            if tag == "h4":
                self.group = text
            else:
                self.section, self.group = text, ""
            self._heading = None
        elif tag == "a" and self._href is not None:
            href = self._href
            self._href = None
            if re.search(r"\.pdf(\?|#|$)", href.strip(), re.IGNORECASE):
                self.links.append({
                    "section": self.section,
                    "group": self.group,
                    "title": _clean("".join(self._link_text)),
                    "url": normalize_url(self.page_url, href),
                })


def parse_links(html: str, page_url: str) -> list[dict[str, str]]:
    parser = FormsPageParser(page_url)
    parser.feed(html)
    return parser.links


def assessment_year(*texts: str) -> str | None:
    for text in texts:
        for first, second in YEAR_PAIR.findall(text or ""):
            if int(second) == int(first) + 1:
                return f"{first}-{second}"
    return None


def document_kind(url: str) -> str:
    name = Path(urlsplit(url).path).name
    for pattern, kind in KINDS:
        if re.search(pattern, name, re.IGNORECASE):
            return kind
    return "other"


def classify(link: dict[str, str]) -> tuple[str | None, str] | None:
    """Return (assessment year or None, category) for an individual-relevant link, else None."""
    section, group, title = link["section"], link["group"], link["title"]
    if RETURNS_SECTION.search(section):
        year = assessment_year(section)
        if year and INDIVIDUALS_GROUP.search(group):
            return year, "return-pack"
        return None
    if ESTIMATES_SECTION.search(section):
        year = assessment_year(group, title)
        if year and not ESTIMATES_DENY.search(group):
            return year, "estimated-tax"
        return None
    if FORMS_SECTION.search(section):
        for group_pattern, title_pattern, general_category, year_category in FORMS_RULES:
            if not re.search(group_pattern, group, re.IGNORECASE):
                continue
            if title_pattern and not re.search(title_pattern, title, re.IGNORECASE):
                return None
            year = assessment_year(title)
            return (year, year_category) if year else (None, general_category)
    return None


def discover(forms_html: str, calendar_html: str | None = None,
             forms_url: str = SOURCE_PAGE, calendar_url: str = TAX_CALENDAR_PAGE) -> list[dict]:
    """Return the individual-relevant documents listed on the official pages, in page order."""
    links = parse_links(forms_html, forms_url)
    if not links:
        raise PageStructureError("no PDF links found on the IRD Forms page")
    found: list[dict] = []
    seen: set[str] = set()
    for link in links:
        result = classify(link)
        if result is None or link["url"] in seen:
            continue
        seen.add(link["url"])
        year, category = result
        found.append({**link, "assessment_year": year, "category": category, "source": "forms_page"})
    if not any(d["category"] == "return-pack" for d in found):
        raise PageStructureError("no 'Returns of Income - Year of Assessment' individual return pack found")
    if not any(d["assessment_year"] is None for d in found):
        raise PageStructureError("no year-independent individual forms found under the 'Forms' heading")
    if calendar_html is not None:
        calendars = [link for link in parse_links(calendar_html, calendar_url)
                     if CALENDAR_LINK.search(urlsplit(link["url"]).path)]
        if not calendars:
            raise PageStructureError("no tax calendar PDF found on the IRD Tax Calendar page")
        for link in calendars:
            if link["url"] not in seen:
                seen.add(link["url"])
                found.append({**link, "section": "Tax Calendar", "group": "", "assessment_year": None,
                              "category": "tax-calendar", "source": "tax_calendar_page"})
    return found


def probe_candidates(year: str) -> dict[str, list[str]]:
    y1, y2 = year.split("-")
    values = {"y1": y1, "y2": y2, "s1": y1[2:], "s2": y2[2:]}
    return {kind: [PROBE_BASE + template.format(**values) for template in templates]
            for kind, (_, templates) in PROBES.items()}


def source_filename(url: str) -> str:
    name = Path(urlsplit(url).path).name
    return re.sub(r"[^A-Za-z0-9._() -]+", "_", name).strip(" .") or "document.pdf"


def document_id(url: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", Path(source_filename(url)).stem.lower()).strip("_")


def fetch(url: str) -> bytes:
    request = Request(request_url(url), headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=90) as response:
            data = response.read()
            content_type = response.headers.get_content_type()
    except HTTPError as error:
        if error.code == 404:
            raise NotServed(url) from error
        raise
    if not data.startswith(b"%PDF"):
        raise ValueError(f"expected a PDF, received {content_type}")
    return data


def fetch_page(url: str) -> str:
    request = Request(request_url(url), headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=90) as response:
        return response.read().decode("utf-8", errors="replace")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _directory(entry: dict) -> str:
    return entry.get("directory") or entry["assessment_year"]


def _old_documents(manifest: dict) -> dict[str, tuple[str, dict]]:
    """Map each previously recorded document URL to (directory, record)."""
    result = {}
    for entry in manifest.get("entries", []):
        directory = _directory(entry)
        for document in entry.get("documents", []):
            result[document["url"]] = (directory, dict(document))
    return result


def _store(output: Path, directory: str, record: dict, data: bytes, now: str) -> None:
    """Write data for a record, preserving a previous copy whose bytes differ."""
    destination = output / directory / record["local_path"]
    digest = _sha(data)
    if record.get("status") == "downloaded" and record.get("sha256") == digest and destination.is_file():
        return
    if record.get("status") == "downloaded" and record.get("sha256") and destination.is_file():
        old_bytes = destination.read_bytes()
        local = Path(record["local_path"])
        kept = local.parent / "superseded" / f"{local.stem}.{record['sha256'][:12]}{local.suffix}"
        (output / directory / kept).parent.mkdir(parents=True, exist_ok=True)
        (output / directory / kept).write_bytes(old_bytes)
        record.setdefault("superseded", []).append({
            "local_path": kept.as_posix(),
            "sha256": _sha(old_bytes),
            "bytes": len(old_bytes),
            "first_retrieved_utc": record.get("first_retrieved_utc"),
            "superseded_at_utc": now,
        })
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    record.update(status="downloaded", bytes=len(data), sha256=digest, first_retrieved_utc=now)


def refresh(old_manifest: dict, discovered: list[dict], output: Path, fetcher: Callable[[str], bytes],
            now: str, probe: bool = True) -> tuple[dict, list[str]]:
    """Build the new manifest from discovered documents; returns (manifest, errors)."""
    old = _old_documents(old_manifest)
    documents: dict[str, list[dict]] = {}
    errors: list[str] = []
    listed: set[str] = set()

    def place(item: dict, directory: str) -> dict:
        previous_directory, record = old.get(item["url"], (directory, {}))
        if previous_directory != directory:
            record = {}
        local_path = record.get("local_path") or f"{item['category']}/{source_filename(item['url'])}"
        record.update(
            id=document_id(item["url"]),
            kind=document_kind(item["url"]),
            title=item["title"] or record.get("title", ""),
            purpose=PURPOSES.get(item["category"], item["category"]),
            url=item["url"],
            local_path=local_path,
            source=item["source"],
            listed_on_source_page=item["source"] != "url_pattern",
        )
        if item["source"] != "url_pattern":
            record["source_section"] = " / ".join(p for p in (item["section"], item["group"]) if p)
        record.pop("missing_since_utc", None)
        record.pop("error", None)
        return record

    def download(record: dict, directory: str) -> None:
        try:
            _store(output, directory, record, fetcher(record["url"]), now)
        except Exception as error:  # noqa: BLE001 - every failure is reported and fails the run
            record["error"] = str(error) or type(error).__name__
            record.setdefault("status", "failed")
            errors.append(f"{record['url']}: {record['error']}")

    for item in discovered:
        directory = item["assessment_year"] or GENERAL
        record = place(item, directory)
        download(record, directory)
        documents.setdefault(directory, []).append(record)
        listed.add(item["url"])

    unavailable: dict[str, list[dict]] = {}
    pack_years = sorted({d["assessment_year"] for d in discovered if d["category"] == "return-pack"})
    if probe:
        for year in pack_years:
            held = {document_kind(r["url"]) for r in documents.get(year, [])}
            for kind, urls in probe_candidates(year).items():
                if kind in held:
                    continue
                category = PROBES[kind][0]
                hit = None
                for url in urls:
                    try:
                        data = fetcher(url)
                    except NotServed:
                        continue
                    except Exception as error:  # noqa: BLE001
                        errors.append(f"{url}: {error}")
                        hit = "error"
                        for kept in urls:
                            if kept in old and kept not in listed:
                                documents.setdefault(year, []).append(old[kept][1])
                                listed.add(kept)
                        break
                    hit = url
                    year_label = year.replace("-", "/")
                    item = {"url": url, "title": f"{PROBE_TITLES[kind]} - {year_label} (not linked on the Forms page)",
                            "category": category, "source": "url_pattern", "section": "", "group": ""}
                    record = place(item, year)
                    _store(output, year, record, data, now)
                    documents.setdefault(year, []).append(record)
                    listed.add(url)
                    break
                if hit is None:
                    unavailable.setdefault(year, []).append(
                        {"kind": kind, "status": "not_available", "urls_tried": urls})

    for url, (directory, record) in old.items():
        if url in listed:
            continue
        record.setdefault("missing_since_utc", now)
        record.setdefault("kind", document_kind(url))
        record["listed_on_source_page"] = False
        documents.setdefault(directory, []).append(record)

    latest = pack_years[-1] if pack_years else None
    next_year = f"{int(latest[:4]) + 1}-{int(latest[:4]) + 2}" if latest else None
    directories = set(documents) | ({next_year} if next_year else set())
    entries = []
    for directory in sorted(directories - {GENERAL}, reverse=True):
        docs = sorted(documents.get(directory, []), key=lambda r: r["local_path"])
        has_listed_pack = any(r["kind"] in RETURN_PACK_KINDS and "missing_since_utc" not in r for r in docs)
        has_pack = any(r["kind"] in RETURN_PACK_KINDS for r in docs)
        if has_listed_pack:
            status = "published"
        elif has_pack:
            status = "return_pack_delisted"
        elif directory == next_year:
            status = "return_pack_not_published"
        else:
            status = "no_return_pack_listed"
        entry = {"assessment_year": directory, "status": status, "documents": docs}
        if unavailable.get(directory):
            entry["unavailable"] = unavailable[directory]
        entries.append(entry)
    if documents.get(GENERAL):
        entries.append({
            "assessment_year": None,
            "directory": GENERAL,
            "status": "year_independent",
            "documents": sorted(documents[GENERAL], key=lambda r: r["local_path"]),
        })

    manifest = {
        "collection": "Sri Lanka IRD individual income-tax forms",
        "source_page": SOURCE_PAGE,
        "tax_calendar_page": TAX_CALENDAR_PAGE,
        "source_page_checked_at_utc": now,
        "entries": entries,
    }
    return manifest, errors


def write_pending_notes(output: Path, manifest: dict) -> None:
    for entry in manifest["entries"]:
        note = output / _directory(entry) / "README.md"
        if entry["status"] != "return_pack_not_published":
            if note.is_file() and note.read_text(encoding="utf-8").startswith("# Assessment year") \
                    and "not published" in note.read_text(encoding="utf-8"):
                note.unlink()
            continue
        year = entry["assessment_year"].replace("-", "/")
        held = sorted({d["purpose"] for d in entry["documents"]})
        held_text = (" It holds only: " + "; ".join(held) + ".") if held else ""
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text(
            f"# Assessment year {year}\n\n"
            "The individual Return of Income pack for this assessment year is not published on the "
            "official IRD Forms page as at the check recorded in `../manifest.json`. "
            "`scripts/download_ird_individual_forms.py` replaces this note when IRD lists the pack."
            f"{held_text} Do not substitute an earlier year's return.\n",
            encoding="utf-8",
        )


def verify_archive(output: Path) -> int:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    failures: list[str] = []
    checked = 0
    for entry in manifest["entries"]:
        directory = output / _directory(entry)
        for document in entry.get("documents", []):
            versions = [document, *document.get("superseded", [])]
            if document.get("status") != "downloaded":
                failures.append(f"not downloaded: {_directory(entry)}/{document['local_path']}")
                versions = document.get("superseded", [])
            for version in versions:
                path = directory / version["local_path"]
                if not path.is_file():
                    failures.append(f"missing: {path}")
                elif _sha(path.read_bytes()) != version.get("sha256"):
                    failures.append(f"checksum mismatch: {path}")
                else:
                    checked += 1
    if failures:
        print("Forms archive verification failed:\n" + "\n".join(failures), file=sys.stderr)
        return 1
    print(f"Verified {checked} individual form files against manifest checksums.")
    return 0


def summarize(old: dict, new: dict) -> list[str]:
    before = {d["url"]: d.get("sha256") for e in old.get("entries", []) for d in e.get("documents", [])}
    lines = []
    for entry in new["entries"]:
        for document in entry["documents"]:
            label = f"{_directory(entry)}/{document['local_path']}"
            if document["url"] not in before:
                lines.append(f"new: {label}")
            elif document.get("sha256") != before[document["url"]] and document.get("superseded"):
                lines.append(f"changed: {label}")
            elif document.get("missing_since_utc"):
                lines.append(f"missing from source: {label}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=Path("data/ird/forms/individual"))
    parser.add_argument("--verify", action="store_true", help="verify local files against manifest checksums")
    parser.add_argument("--dry-run", action="store_true", help="list the documents found on the pages; write nothing")
    args = parser.parse_args(argv)

    if args.verify:
        return verify_archive(args.output)

    discovered = discover(fetch_page(SOURCE_PAGE), fetch_page(TAX_CALENDAR_PAGE))
    if args.dry_run:
        for item in discovered:
            print(f"{item['assessment_year'] or GENERAL}\t{item['category']}\t{item['title']}\t{item['url']}")
        return 0

    manifest_path = args.output / "manifest.json"
    old = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    now = datetime.now(timezone.utc).isoformat()
    manifest, errors = refresh(old, discovered, args.output, fetch, now)
    args.output.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_pending_notes(args.output, manifest)
    for line in summarize(old, manifest):
        print(line)
    held = sum(d.get("status") == "downloaded" for e in manifest["entries"] for d in e["documents"])
    print(f"Found {len(discovered)} listed individual documents; holding {held}; failed {len(errors)}.")
    for error in errors:
        print(f"FAILED: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
