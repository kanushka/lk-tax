#!/usr/bin/env python3
"""Download the primary legislation collection into `data/ird/legislation/`.

The Inland Revenue Act, No. 24 of 2017, its amending Acts and IRD's consolidated
text are read from the official IRD Acts page, so a newly listed amending Act is
picked up on the next run. Acts that IRD does not list come from a fixed list of
official Parliament of Sri Lanka URLs. Each file is recorded in `manifest.json`
with its source URL, retrieval time, size, and SHA-256 checksum. Files that still
match the manifest are not fetched again, and an entry IRD no longer lists is kept
with `listed: false` rather than dropped.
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
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

USER_AGENT = "lk-tax-archive/1.0 (personal research archive)"
DEFAULT_OUTPUT = Path("data/ird/legislation")
IRD_ACTS_PAGE = "https://www.ird.gov.lk/en/publications/sitepages/Acts.aspx?menuid=1601"
IRD_ACTS_FOLDER = "/Acts_Income Tax_2017/"
PRINCIPAL_ID = "inland_revenue_act_24_2017"
PRINCIPAL_TITLE = "Inland Revenue Act, No. 24 of 2017"
IRD = "Inland Revenue Department"

# Acts the IRD Acts page does not list. Official sources only.
FIXED_SOURCES: list[dict] = [
    {
        "id": "port_city_act_2021",
        "kind": "other",
        "title": "Colombo Port City Economic Commission Act, No. 11 of 2021",
        "act_no": "11 of 2021",
        "certified_date": "2021-05-27",
        "amends": [],
        "publisher": "Parliament of Sri Lanka",
        "source_url": "https://www.parliament.lk/uploads/acts/gbills/english/6218.pdf",
        "local_path": "2021/Colombo_Port_City_Economic_Commission_Act_No_11_of_2021.pdf",
    },
    {
        "id": "port_city_amendment_act_2026",
        "kind": "other",
        "title": "Colombo Port City Economic Commission (Amendment) Act, No. 1 of 2026",
        "act_no": "1 of 2026",
        "certified_date": "2026-01-20",
        "amends": ["port_city_act_2021"],
        "publisher": "Parliament of Sri Lanka",
        "source_url": "https://www.parliament.lk/uploads/bills/gbills/english/6411.pdf",
        "local_path": "2026/Colombo_Port_City_Economic_Commission_Amendment_Act_No_1_of_2026.pdf",
        "source_note": "Certified Act text (gazette supplement of 23 January 2026) served from the Parliament "
        "bills path; documents.gov.lk was unreachable at retrieval.",
    },
]

MONTHS = {m: i for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), start=1)}
DAY_MONTH_YEAR = r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([A-Za-z]+),?\s*(\d{4})"
ACT_LABEL = re.compile(
    r"^Inland Revenue\s*(\(Amendment\))?\s*Act,?\s*No\.?\s*0*(\d+)\s+of\s+(\d{4})"
    r"(?:.*?Certified on\s+(?:the\s+)?" + DAY_MONTH_YEAR + ")?",
    re.IGNORECASE,
)
CONSOLIDATED_LABEL = re.compile(
    r"^Consolidated Text of the Inland Revenue Act,?\s*No\.?\s*0*24\s+of\s+2017"
    r".*?up to\s+" + DAY_MONTH_YEAR,
    re.IGNORECASE,
)


def request_url(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, quote(unquote(parts.path)), parts.query, parts.fragment))


def _date(day: str, month: str, year: str) -> str | None:
    number = MONTHS.get(month[:3].lower())
    return f"{int(year):04d}-{number:02d}-{int(day):02d}" if number else None


class LinkParser(HTMLParser):
    def __init__(self, page_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.page_url = page_url
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a" and (href := dict(attrs).get("href")):
            self._href = urljoin(self.page_url, href)
            self._parts = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            label = re.sub(r"\s+", " ", unescape("".join(self._parts))).strip()
            self.links.append((self._href, label))
            self._href = None


def parse_ird_acts(html: str, page_url: str = IRD_ACTS_PAGE) -> tuple[list[dict], list[str]]:
    """Return the Inland Revenue Act sources on the IRD Acts page and the labels skipped."""
    parser = LinkParser(page_url)
    parser.feed(html)
    sources: list[dict] = []
    skipped: list[str] = []
    seen: set[str] = set()
    for href, label in parser.links:
        if IRD_ACTS_FOLDER not in unquote(href) or not href.lower().endswith(".pdf"):
            continue
        url = request_url(href)
        if url in seen:
            continue
        seen.add(url)
        source = _source_from_label(label, url)
        if source is None:
            skipped.append(label)
        else:
            sources.append(source)
    return sources, skipped


def _source_from_label(label: str, url: str) -> dict | None:
    consolidated = CONSOLIDATED_LABEL.match(label)
    if consolidated:
        to_date = _date(*consolidated.groups())
        return {
            "id": f"{PRINCIPAL_ID}_consolidated_{to_date}",
            "kind": "consolidated",
            "title": f"Consolidated Text of the {PRINCIPAL_TITLE} (amendments up to {to_date})",
            "consolidates": [PRINCIPAL_ID],
            "consolidated_to": to_date,
            "amends": [],
            "publisher": IRD,
            "listed_title": label,
            "source_url": url,
            "local_path": f"consolidated/Inland_Revenue_Act_No_24_of_2017_Consolidated_to_{to_date}.pdf",
        }
    act = ACT_LABEL.match(label)
    if not act:
        return None
    amendment, number, year, *certified = act.groups()
    number = str(int(number))
    certified_date = _date(*certified) if certified[0] else None
    if amendment:
        return {
            "id": f"inland_revenue_amendment_act_{number}_{year}",
            "kind": "amendment",
            "title": f"Inland Revenue (Amendment) Act, No. {number} of {year}",
            "act_no": f"{number} of {year}",
            "certified_date": certified_date,
            "amends": [PRINCIPAL_ID],
            "publisher": IRD,
            "listed_title": label,
            "source_url": url,
            "local_path": f"{year}/Inland_Revenue_Amendment_Act_No_{number}_of_{year}.pdf",
        }
    if (number, year) != ("24", "2017"):
        return None
    return {
        "id": PRINCIPAL_ID,
        "kind": "principal",
        "title": PRINCIPAL_TITLE,
        "act_no": "24 of 2017",
        "certified_date": certified_date,
        "amends": [],
        "publisher": IRD,
        "listed_title": label,
        "source_url": url,
        "local_path": "2017/Inland_Revenue_Act_No_24_of_2017.pdf",
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(url: str) -> bytes:
    request = Request(request_url(url), headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=120) as response:
        return response.read()


def build_entry(source: dict, previous: dict | None, output: Path, fetcher=fetch) -> dict:
    """Return the manifest entry for one source, downloading only when needed."""
    destination = output / source["local_path"]
    entry = {**source}
    if (
        previous
        and previous.get("status") == "downloaded"
        and previous.get("source_url") == source["source_url"]
        and destination.exists()
        and sha256_file(destination) == previous.get("sha256")
    ):
        for field in ("status", "retrieved_at_utc", "bytes", "sha256"):
            entry[field] = previous[field]
        return entry

    entry["retrieved_at_utc"] = datetime.now(timezone.utc).isoformat()
    try:
        data = fetcher(source["source_url"])
    except Exception as exc:  # network errors are recorded, not raised
        entry.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        return entry
    if not data.startswith(b"%PDF"):
        entry.update(status="failed", error="response is not a PDF")
        return entry
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    entry.update(status="downloaded", bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    return entry


def build_manifest(output: Path, fetcher=fetch, sources: list[dict] | None = None,
                   listing: dict | None = None) -> dict:
    sources = FIXED_SOURCES if sources is None else sources
    manifest_path = output / "manifest.json"
    previous_entries = []
    if manifest_path.exists():
        previous_entries = json.loads(manifest_path.read_text(encoding="utf-8")).get("entries", [])
    previous = {e["id"]: e for e in previous_entries}
    entries = [build_entry(source, previous.get(source["id"]), output, fetcher) for source in sources]
    current = {e["id"] for e in entries}
    for old in previous_entries:
        if old["id"] not in current and old.get("status") == "downloaded":
            entries.append({**old, "listed": False})
    manifest = {
        "collection": "Sri Lanka primary legislation relevant to individual income tax",
        "note": "Acts of Parliament from official government sites. Read an Act with every later amending "
        "Act; IRD's consolidated text is a convenience copy, not the enacted text.",
    }
    if listing:
        manifest["listing"] = listing
    manifest.update(
        entry_count=len(entries),
        downloaded_count=sum(1 for e in entries if e["status"] == "downloaded"),
        failed_count=sum(1 for e in entries if e["status"] != "downloaded"),
        entries=entries,
    )
    return manifest


def verify(output: Path) -> int:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    failures = 0
    for entry in manifest.get("entries", []):
        if entry.get("status") != "downloaded":
            print(f"NOT DOWNLOADED {entry['local_path']}: {entry.get('error', entry.get('status'))}")
            failures += 1
            continue
        path = output / entry["local_path"]
        if not path.exists():
            print(f"MISSING {path}")
            failures += 1
        elif sha256_file(path) != entry["sha256"]:
            print(f"CHECKSUM MISMATCH {path}")
            failures += 1
        else:
            print(f"ok {path}")
    return 1 if failures else 0


def main(argv: list[str] | None = None, fetcher=fetch) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--acts-page", default=IRD_ACTS_PAGE)
    parser.add_argument("--verify", action="store_true", help="verify local files against manifest checksums")
    args = parser.parse_args(argv)
    if args.verify:
        return verify(args.output)

    checked_at = datetime.now(timezone.utc).isoformat()
    try:
        html = fetcher(args.acts_page).decode("utf-8", errors="replace")
    except Exception as exc:
        print(f"FAILED {args.acts_page}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    ird_sources, skipped = parse_ird_acts(html, args.acts_page)
    if not any(s["kind"] == "principal" for s in ird_sources):
        print(f"FAILED {args.acts_page}: no Inland Revenue Act link found; manifest left unchanged", file=sys.stderr)
        return 1
    for label in skipped:
        print(f"skipped (not an Act) {label}")

    listing = {"url": args.acts_page, "source_page_checked_at_utc": checked_at, "skipped_labels": skipped}
    manifest = build_manifest(args.output, fetcher, ird_sources + FIXED_SOURCES, listing)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for entry in manifest["entries"]:
        print(f"{entry['status']} {entry['local_path']}" + (f": {entry['error']}" if entry.get("error") else ""))
    return 1 if manifest["failed_count"] else 0


if __name__ == "__main__":
    sys.exit(main())
