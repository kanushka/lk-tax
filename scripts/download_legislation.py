#!/usr/bin/env python3
"""Download the primary legislation collection into `data/ird/legislation/`.

The collection is a fixed list of Acts of Parliament that the IRD circulars and
forms do not reproduce but individual-tax answers depend on. Each Act is taken
from an official government site (Parliament of Sri Lanka or the IRD) and
recorded in `manifest.json` with its source URL, retrieval time, size, and
SHA-256 checksum. Already-downloaded files that still match the manifest are not
fetched again, so re-running only adds new or missing Acts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

USER_AGENT = "lk-tax-archive/1.0 (personal research archive)"
DEFAULT_OUTPUT = Path("data/ird/legislation")

# Add an Act here, then re-run. `local_path` is relative to the collection root
# and grouped by the year of the Act. `amends` lists the `id` of an amended Act in
# this collection, or the amended Act's title when it is not in the corpus.
# Use official sources only.
SOURCES: list[dict] = [
    {
        "id": "port_city_act_2021",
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
    {
        "id": "inland_revenue_amendment_act_11_2026",
        "title": "Inland Revenue (Amendment) Act, No. 11 of 2026",
        "act_no": "11 of 2026",
        "certified_date": "2026-06-03",
        "amends": ["Inland Revenue Act, No. 24 of 2017"],
        "publisher": "Inland Revenue Department",
        "source_url": "https://www.ird.gov.lk/en/publications/Acts_Income%20Tax_2017/IR_Act_No_11-2026_E.pdf",
        "local_path": "2026/Inland_Revenue_Amendment_Act_No_11_of_2026.pdf",
    },
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=60) as response:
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


def build_manifest(output: Path, fetcher=fetch, sources: list[dict] = SOURCES) -> dict:
    manifest_path = output / "manifest.json"
    previous = {}
    if manifest_path.exists():
        previous = {e["id"]: e for e in json.loads(manifest_path.read_text(encoding="utf-8")).get("entries", [])}
    entries = [build_entry(source, previous.get(source["id"]), output, fetcher) for source in sources]
    return {
        "collection": "Sri Lanka primary legislation relevant to individual income tax",
        "note": "Acts of Parliament from official government sites. Check for later amending Acts before relying on a section.",
        "entry_count": len(entries),
        "downloaded_count": sum(1 for e in entries if e["status"] == "downloaded"),
        "failed_count": sum(1 for e in entries if e["status"] != "downloaded"),
        "entries": entries,
    }


def verify(output: Path) -> int:
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    failures = 0
    for entry in manifest.get("entries", []):
        if entry.get("status") != "downloaded":
            print(f"NOT DOWNLOADED {entry['local_path']}")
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--verify", action="store_true", help="verify local files against manifest checksums")
    args = parser.parse_args(argv)
    if args.verify:
        return verify(args.output)
    manifest = build_manifest(args.output)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for entry in manifest["entries"]:
        print(f"{entry['status']} {entry['local_path']}" + (f": {entry['error']}" if entry.get("error") else ""))
    return 1 if manifest["failed_count"] else 0


if __name__ == "__main__":
    sys.exit(main())
