#!/usr/bin/env python3
"""Sync circular metadata stubs and regenerate the corpus INDEX.md."""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus import sidecar_path  # noqa: E402

TAX_TYPES = ("income_tax", "apit", "wht_ait", "vat", "svat", "sscl", "other")
TOPICS = (
    "instalments",
    "employment",
    "withholding",
    "returns_filing",
    "tin_registration",
    "reliefs_exemptions",
    "interest_dividends",
    "foreign_income",
    "penalties_interest",
    "administration",
    "indirect_tax",
    "other",
)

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
PARSED_FIELDS = ("circular_no", "revision", "date")

MONTHS = {m: i for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), start=1)}

NUMBER_AFTER_LABEL = re.compile(r"Circular\s+No[:.]?\s*:?\s*([A-Za-z0-9][A-Za-z0-9/\-]*)", re.IGNORECASE)
NUMBER_BARE = re.compile(r"\b(?:SEC|CGIR)\b[\s./]*(\d{4}(?:/[A-Za-z0-9\-]+)+)", re.IGNORECASE)
REVISION = re.compile(r"\(\s*(Re-Revised|Revised)\s*\)", re.IGNORECASE)
BRACKET = re.compile(r"\[([^\[\]]*)\]")
DATE_WORDS = re.compile(r"(\d{1,2})[\s.]*([A-Za-z]{3,})[\s.]*(\d{4})")
DATE_NUMERIC = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")


def _parse_date(text: str) -> str | None:
    numeric = DATE_NUMERIC.search(text)
    if numeric:
        day, month, year = (int(g) for g in numeric.groups())
        return f"{year:04d}-{month:02d}-{day:02d}"
    words = DATE_WORDS.search(text)
    if words and words.group(2)[:3].lower() in MONTHS:
        month = MONTHS[words.group(2)[:3].lower()]
        return f"{int(words.group(3)):04d}-{month:02d}-{int(words.group(1)):02d}"
    return None


def parse_title(title: str) -> dict:
    number = None
    labelled = NUMBER_AFTER_LABEL.search(title)
    if labelled:
        number = labelled.group(1).upper()
    else:
        bare = NUMBER_BARE.search(title)
        if bare:
            number = "SEC/" + bare.group(1).upper()
    revision_match = REVISION.search(title)
    brackets = BRACKET.findall(title)
    return {
        "circular_no": number,
        "revision": revision_match.group(1).title() if revision_match else None,
        "date": _parse_date(brackets[-1]) if brackets else None,
    }


def sync_metadata(manifest: dict, metadata: dict) -> dict:
    result: dict = {}
    paths = {e["local_path"] for e in manifest.get("entries", [])}
    for entry in manifest.get("entries", []):
        path = entry["local_path"]
        if path in metadata:
            current = dict(metadata[path])
        else:
            current = copy.deepcopy(STUB)
        current.setdefault("reviewed_sha256", None)
        parsed = parse_title(entry.get("title", ""))
        for field in PARSED_FIELDS:
            if current.get(field) is None:
                current[field] = parsed[field]
        result[path] = current
    for path, value in metadata.items():
        if path not in paths:
            result[path] = value
    return result


YEARS = re.compile(r"^(\d{4})/(\d{4})$")


def _valid_year(value) -> bool:
    match = YEARS.match(value) if isinstance(value, str) else None
    return bool(match) and int(match.group(2)) == int(match.group(1)) + 1


def validate_metadata(metadata: dict, manifest: dict) -> list[str]:
    known = {e["local_path"] for e in manifest.get("entries", [])} | set(metadata)
    errors = []
    for path, item in metadata.items():
        for field, allowed in (("tax_types", TAX_TYPES), ("topics", TOPICS)):
            values = item.get(field, [])
            if not isinstance(values, list):
                errors.append(f"{path}: {field} must be a list")
                continue
            for value in values:
                if value not in allowed:
                    errors.append(f"{path}: unknown {field[:-1]} {value!r}")
        for field in ("revises", "revised_by"):
            values = item.get(field, [])
            if not isinstance(values, list):
                errors.append(f"{path}: {field} must be a list")
                continue
            for value in values:
                if value not in known:
                    errors.append(f"{path}: {field} {value!r} is not a manifest local_path or metadata key")
        years = item.get("assessment_years")
        if years is not None:
            if not isinstance(years, list):
                errors.append(f"{path}: assessment_years must be null or a list")
            else:
                for value in years:
                    if not _valid_year(value):
                        errors.append(f"{path}: invalid assessment year {value!r}")
    return errors


def _cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def _link(label: str, relative: str) -> str:
    return f"[{label}]({quote(relative, safe='/:%?=&~')})"


def _doc_links(relative: str, source_url: str) -> tuple[str, str, str]:
    text = sidecar_path(Path(relative)).as_posix()
    return _link("text", text), _link("pdf", relative), _link("source", source_url)


def _is_pending(item: dict, manifest_sha: str | None) -> bool:
    return not item.get("reviewed") or not manifest_sha or item.get("reviewed_sha256") != manifest_sha


def pending_circulars(circulars: dict, metadata: dict) -> list[dict]:
    return [e for e in circulars.get("entries", [])
            if _is_pending(metadata.get(e["local_path"], {}), e.get("sha256"))]


def _status(item: dict, by_path: dict, manifest_sha: str | None) -> str:
    if _is_pending(item, manifest_sha):
        return "metadata pending"
    revised_by = item.get("revised_by") or []
    if revised_by:
        later = by_path.get(revised_by[0], {})
        label = later.get("circular_no") or revised_by[0]
        return f"revised by {label} ({later['revision']})" if later.get("revision") else f"revised by {label}"
    return "latest in corpus"


def render_index(circulars: dict, metadata: dict, forms: dict, legislation: dict | None = None) -> str:
    entries = circulars.get("entries", [])
    manifest_paths = {e["local_path"] for e in entries}
    lines = [
        "# IRD corpus index",
        "",
        "Generated by `scripts/build_index.py`; do not edit. Curated fields live in "
        "`data/ird/circulars/metadata.json`. To find the documents that apply to an assessment year, "
        "use the lookup skill: read this index, pick rows by Topics and Date, then open the Text "
        "sidecar and confirm figures against the PDF. Use Years only to include a row, never to exclude one. "
        "A blank Years cell means the document names no year of assessment.",
        "",
        "Topics: " + ", ".join(f"`{t}`" for t in TOPICS),
        "",
        "Tax types: " + ", ".join(f"`{t}`" for t in TAX_TYPES),
        "",
        "## Circulars",
        "",
        "| Circular | Date | Subject | Years | Topics | Status | Text | PDF | Source |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in entries:
        path = entry["local_path"]
        item = metadata.get(path, {})
        relative = f"circulars/{path}"
        text, pdf, source = _doc_links(relative, entry["source_url"])
        number = item.get("circular_no") or ""
        if item.get("revision"):
            number = f"{number} ({item['revision']})"
        years = item.get("assessment_years")
        row = [
            number,
            item.get("date") or "",
            item.get("subject") or entry.get("title", ""),
            ", ".join(years) if years else "",
            ", ".join(item.get("topics", [])),
            _status(item, metadata, entry.get("sha256")),
        ]
        lines.append("| " + " | ".join([*(_cell(c) for c in row), text, pdf, source]) + " |")
    lines += _forms_section(forms)
    lines += _legislation_section(legislation or {"entries": []})
    orphans = [p for p in metadata if p not in manifest_paths]
    if orphans:
        lines += ["", "## Orphaned metadata", "", "Metadata entries with no matching manifest document:", ""]
        lines += [f"- `{p}`" for p in orphans]
    return "\n".join(lines) + "\n"


FORM_YEAR_STATUS = {
    "return_pack_not_published": "Return of income pack not published on source page yet; do not substitute "
                                 "an earlier year's return.",
    "return_pack_delisted": "Return of income pack no longer listed on the source page; the copies below are kept "
                            "as evidence.",
    "no_return_pack_listed": "No return of income pack listed on the source page for this year.",
}


def _form_status(doc: dict) -> str:
    if doc.get("status") != "downloaded":
        return f"download {doc.get('status', 'pending')}"
    if doc.get("missing_since_utc"):
        return f"missing from source since {doc['missing_since_utc'][:10]}"
    if doc.get("source") == "url_pattern":
        return "served by IRD, not linked on page"
    return "listed"


def _form_rows(directory: str, doc: dict) -> list[str]:
    rows = []
    if doc.get("status") == "downloaded":
        text, pdf, source = _doc_links(f"forms/individual/{directory}/{doc['local_path']}", doc["url"])
    else:
        text, pdf, source = "", "", _link("source", doc["url"])
    cells = [doc.get("purpose", ""), doc.get("title", ""), _form_status(doc)]
    rows.append("| " + " | ".join([*(_cell(c) for c in cells), text, pdf, source]) + " |")
    for old in doc.get("superseded", []):
        text, pdf, _ = _doc_links(f"forms/individual/{directory}/{old['local_path']}", doc["url"])
        cells = [doc.get("purpose", ""), doc.get("title", ""), f"superseded {old['superseded_at_utc'][:10]}"]
        rows.append("| " + " | ".join([*(_cell(c) for c in cells), text, pdf, source]) + " |")
    return rows


def _forms_section(forms: dict) -> list[str]:
    lines = [
        "",
        "## Individual forms",
        "",
        "Pick the assessment year first and use only that year's forms. Year-independent forms "
        "(registration, declarations, refunds, clearances, tax calendar) follow the year tables. "
        "\"Missing from source\" means IRD no longer lists the document; the copy is kept as evidence.",
    ]
    header = ["", "| Purpose | Document | Status | Text | PDF | Source |", "| --- | --- | --- | --- | --- | --- |"]
    for entry in forms.get("entries", []):
        year = entry.get("assessment_year")
        directory = entry.get("directory") or year
        lines += ["", f"### Y/A {year.replace('-', '/')}" if year else "### Year-independent forms"]
        status = FORM_YEAR_STATUS.get(entry.get("status", ""))
        documents = entry.get("documents", [])
        if status or not documents:
            lines += ["", status or "Return of income pack not published on source page."]
        if not documents and not entry.get("unavailable"):
            continue
        lines += header
        ordered = sorted(documents, key=lambda d: (not d["local_path"].startswith("return-pack/"), d["local_path"]))
        for doc in ordered:
            lines += _form_rows(directory, doc)
        for gap in entry.get("unavailable", []):
            kind = gap.get("kind", "").replace("_", " ")
            lines.append(f"| {_cell(kind)} | not served by ird.gov.lk at the URLs tried |  |  |  |  |")
    return lines


def _legislation_section(legislation: dict) -> list[str]:
    entries = legislation.get("entries", [])
    titles = {e["id"]: e.get("title", e["id"]) for e in entries if "id" in e}
    lines = [
        "",
        "## Legislation",
        "",
        "Acts of Parliament from official sources. An Act is evidence only for the sections it enacts; "
        "check later amending Acts (listed here or not yet in the corpus) before treating a section as in force.",
        "",
        "| Act | Certified | Amends | Text | PDF | Source |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for entry in entries:
        amends = ", ".join(titles.get(a, a) for a in entry.get("amends", []))
        if entry.get("status") != "downloaded":
            lines.append(f"| {_cell(entry.get('title', ''))} | {_cell(entry.get('certified_date') or '')} | "
                         f"{_cell(amends)} | download {_cell(entry.get('status', 'pending'))} |  | "
                         f"{_link('source', entry['source_url'])} |")
            continue
        text, pdf, source = _doc_links(f"legislation/{entry['local_path']}", entry["source_url"])
        row = [entry.get("title", ""), entry.get("certified_date") or "", amends]
        lines.append("| " + " | ".join([*(_cell(c) for c in row), text, pdf, source]) + " |")
    return lines


def _load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _dump(metadata: dict) -> str:
    return json.dumps(metadata, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-root", type=Path, default=Path("data/ird"))
    parser.add_argument("--check", action="store_true", help="fail if metadata.json or INDEX.md would change")
    parser.add_argument("--pending", action="store_true",
                        help="list circulars whose metadata is pending review, as markdown; writes nothing")
    args = parser.parse_args(argv)

    root: Path = args.data_root
    circulars = _load(root / "circulars" / "manifest.json", {"entries": []})
    forms = _load(root / "forms" / "individual" / "manifest.json", {"entries": []})
    legislation = _load(root / "legislation" / "manifest.json", {"entries": []})
    metadata_path = root / "circulars" / "metadata.json"
    index_path = root / "INDEX.md"

    metadata = sync_metadata(circulars, _load(metadata_path, {}))
    if args.pending:
        for entry in pending_circulars(circulars, metadata):
            print(f"- {_cell(entry.get('title', ''))}: `circulars/{entry['local_path']}`")
        return 0
    errors = validate_metadata(metadata, circulars)
    for error in errors:
        print(f"INVALID {error}")
    metadata_text = _dump(metadata)
    index_text = render_index(circulars, metadata, forms, legislation)

    outputs = ((metadata_path, metadata_text), (index_path, index_text))
    if args.check:
        stale = 0
        for path, text in outputs:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                print(f"stale {path}")
                stale += 1
        return 1 if errors or stale else 0

    for path, text in outputs:
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
