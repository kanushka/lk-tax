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
import legislation_sections  # noqa: E402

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
LEGISLATION_STUB = {
    "summary": None,
    "commencement": None,
    "operation_dates": [],
    "reviewed": False,
    "reviewed_sha256": None,
}
KIND_ORDER = {"principal": 0, "amendment": 1, "consolidated": 2}
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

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


def render_index(circulars: dict, metadata: dict, forms: dict, legislation: dict | None = None,
                 legislation_metadata: dict | None = None) -> str:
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
    lines += _legislation_section(legislation or {"entries": []}, legislation_metadata)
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


def sync_legislation_metadata(legislation: dict, metadata: dict) -> dict:
    result: dict = {}
    for entry in legislation.get("entries", []):
        if entry.get("status") != "downloaded":
            continue
        current = dict(metadata.get(entry["local_path"]) or copy.deepcopy(LEGISLATION_STUB))
        for field, value in LEGISLATION_STUB.items():
            current.setdefault(field, copy.deepcopy(value))
        result[entry["local_path"]] = current
    for path, value in metadata.items():
        result.setdefault(path, value)
    return result


def validate_legislation_metadata(metadata: dict) -> list[str]:
    errors = []
    for path, item in metadata.items():
        dates = item.get("operation_dates", [])
        if not isinstance(dates, list) or not all(isinstance(d, str) and ISO_DATE.match(d) for d in dates):
            errors.append(f"legislation/{path}: operation_dates must be a list of YYYY-MM-DD dates")
        if item.get("reviewed") and not item.get("commencement"):
            errors.append(f"legislation/{path}: reviewed entry needs commencement")
    return errors


def pending_legislation(legislation: dict, metadata: dict) -> list[dict]:
    return [e for e in legislation.get("entries", []) if e.get("status") == "downloaded"
            and _is_pending(metadata.get(e["local_path"], {}), e.get("sha256"))]


def ordered_legislation(legislation: dict) -> list[dict]:
    """Inland Revenue Act first, then its amending Acts by certification date, then the rest."""
    def key(entry: dict) -> tuple:
        dated = entry.get("certified_date") or entry.get("consolidated_to") or ""
        return (KIND_ORDER.get(entry.get("kind"), 3), not dated, dated)
    return sorted(legislation.get("entries", []), key=key)


def _legislation_section(legislation: dict, metadata: dict | None = None) -> list[str]:
    metadata = metadata or {}
    entries = ordered_legislation(legislation)
    titles = {e["id"]: e.get("title", e["id"]) for e in entries if "id" in e}
    lines = [
        "",
        "## Legislation",
        "",
        "Acts of Parliament from official sources. The Act governs; a circular explains it. Read the Inland "
        "Revenue Act with each amending Act in certification order, and match each amending section's date of "
        "operation (its section 1 and tables) to the year of assessment, which runs 1 April to 31 March. "
        "The consolidated text is IRD's convenience copy: use it to navigate, cite the enacted Acts. "
        "Curated fields live in `data/ird/legislation/metadata.json`; "
        "[SECTIONS.md](legislation/SECTIONS.md) maps each section and schedule to its PDF pages.",
        "",
        "| Act | Kind | Certified | Amends | Commencement | Status | Text | PDF | Source |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in entries:
        amends = ", ".join(titles.get(a, a) for a in entry.get("amends", []) + entry.get("consolidates", []))
        kind = entry.get("kind", "other")
        if entry.get("listed") is False:
            kind += " (no longer listed at source)"
        dated = entry.get("certified_date") or entry.get("consolidated_to") or ""
        if entry.get("status") != "downloaded":
            row = [entry.get("title", ""), kind, dated, amends, "", f"download {entry.get('status', 'pending')}"]
            lines.append("| " + " | ".join(_cell(c) for c in row) + f" |  |  | {_link('source', entry['source_url'])} |")
            continue
        item = metadata.get(entry["local_path"], {})
        status = "metadata pending" if _is_pending(item, entry.get("sha256")) else "reviewed"
        text, pdf, source = _doc_links(f"legislation/{entry['local_path']}", entry["source_url"])
        row = [entry.get("title", ""), kind, dated, amends, item.get("commencement") or "", status]
        lines.append("| " + " | ".join([*(_cell(c) for c in row), text, pdf, source]) + " |")
    return lines


def _page_link(path: str, page: int | None) -> str:
    if page is None:
        return ""
    return f"[{page}]({quote(path, safe='/')}#page={page})"


def _short_act(entry: dict) -> str:
    return f"No. {entry['act_no'].replace(' of ', '/')}" if entry.get("act_no") else entry.get("title", "")


def render_sections(legislation: dict, root: Path) -> str | None:
    """Section-to-page map of the Inland Revenue Act across the principal, amending and consolidated texts."""
    entries = [e for e in ordered_legislation(legislation) if e.get("status") == "downloaded"]
    principal = next((e for e in entries if e.get("kind") == "principal"), None)
    if principal is None:
        return None
    amendments = [e for e in entries if e.get("kind") == "amendment" and principal["id"] in e.get("amends", [])]
    consolidated = max((e for e in entries if e.get("kind") == "consolidated"),
                       key=lambda e: e.get("consolidated_to", ""), default=None)

    def pages_of(entry: dict | None) -> list[tuple[int, str]]:
        if entry is None:
            return []
        sidecar = sidecar_path(root / "legislation" / entry["local_path"])
        return legislation_sections.split_pages(sidecar.read_text(encoding="utf-8")) if sidecar.exists() else []

    principal_pages, consolidated_pages = pages_of(principal), pages_of(consolidated)
    principal_toc = legislation_sections.parse_toc(principal_pages)
    consolidated_toc = legislation_sections.parse_toc(consolidated_pages)
    located = legislation_sections.locate_sections(principal_pages, principal_toc)
    located.update(legislation_sections.locate_schedules(principal_pages))
    located_consolidated = legislation_sections.locate_sections(consolidated_pages, consolidated_toc)
    located_consolidated.update(legislation_sections.locate_schedules(consolidated_pages))
    amended = [legislation_sections.amended_provisions(pages_of(e)) for e in amendments]
    titles = dict(consolidated_toc)
    titles.update(principal_toc)

    sections = set(titles) | {k for found in amended for k in found if not k.endswith("Schedule")}
    schedules = sorted({k for k in located if k.endswith("Schedule")} | {k for found in amended for k in found
                       if k.endswith("Schedule")} | {k for k in located_consolidated if k.endswith("Schedule")},
                       key=lambda k: legislation_sections.SCHEDULES.index(k.split()[0].upper()))
    rows = sorted(sections, key=legislation_sections.sort_key) + schedules

    principal_path = principal["local_path"]
    consolidated_path = consolidated["local_path"] if consolidated else ""
    header = ["Provision", "Title", f"Act {_short_act(principal)}"]
    if consolidated:
        header.append(f"Consolidated to {consolidated.get('consolidated_to', '')}")
    header += [_short_act(e) for e in amendments]
    lines = [
        "# Inland Revenue Act section map",
        "",
        "Generated by `scripts/build_index.py` from the text sidecars; do not edit. Numbers are PDF pages "
        "(the `## Page N` headings in each `.pdf.md` sidecar), not the printed page numbers. A number under an "
        "amending Act is a page on which that Act names or inserts the provision; it may only cross-refer to it, "
        "so read the page. Read the principal Act, then each amending Act left to right (certification order), "
        "and check each amendment's date of operation against the year of assessment "
        "(see the Legislation table in [INDEX.md](../INDEX.md)). The consolidated text is IRD's convenience copy, "
        "current to its stated date; cite the enacted Acts. A blank principal-Act cell means the provision was "
        "inserted later or the locator missed it: search the sidecar.",
        "",
        "Files: " + ", ".join(f"{_short_act(e) if e.get('kind') != 'consolidated' else 'consolidated'}: "
                              f"[{Path(e['local_path']).name}]({quote(e['local_path'], safe='/')})"
                              for e in [principal, *([consolidated] if consolidated else []), *amendments]),
        "",
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for key in rows:
        label = key if key.endswith("Schedule") else f"s. {key}"
        cells = [label, _cell(titles.get(key, "")), _page_link(principal_path, located.get(key))]
        if consolidated:
            cells.append(_page_link(consolidated_path, located_consolidated.get(key)))
        for entry, found in zip(amendments, amended):
            cells.append(", ".join(_page_link(entry["local_path"], p) for p in found.get(key, [])))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _load(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _dump(metadata: dict) -> str:
    return json.dumps(metadata, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data-root", type=Path, default=Path("data/ird"))
    parser.add_argument("--check", action="store_true", help="fail if metadata.json or INDEX.md would change")
    parser.add_argument("--pending", action="store_true",
                        help="list circulars and Acts whose metadata is pending review, as markdown; writes nothing")
    args = parser.parse_args(argv)

    root: Path = args.data_root
    circulars = _load(root / "circulars" / "manifest.json", {"entries": []})
    forms = _load(root / "forms" / "individual" / "manifest.json", {"entries": []})
    legislation = _load(root / "legislation" / "manifest.json", {"entries": []})
    metadata_path = root / "circulars" / "metadata.json"
    legislation_metadata_path = root / "legislation" / "metadata.json"
    sections_path = root / "legislation" / "SECTIONS.md"
    index_path = root / "INDEX.md"

    metadata = sync_metadata(circulars, _load(metadata_path, {}))
    legislation_metadata = sync_legislation_metadata(legislation, _load(legislation_metadata_path, {}))
    if args.pending:
        for entry in pending_circulars(circulars, metadata):
            print(f"- {_cell(entry.get('title', ''))}: `circulars/{entry['local_path']}`")
        for entry in pending_legislation(legislation, legislation_metadata):
            print(f"- {_cell(entry.get('title', ''))}: `legislation/{entry['local_path']}`")
        return 0
    errors = validate_metadata(metadata, circulars) + validate_legislation_metadata(legislation_metadata)
    for error in errors:
        print(f"INVALID {error}")
    index_text = render_index(circulars, metadata, forms, legislation, legislation_metadata)

    outputs = [(metadata_path, _dump(metadata)), (index_path, index_text)]
    if legislation_metadata:
        outputs.append((legislation_metadata_path, _dump(legislation_metadata)))
    sections_text = render_sections(legislation, root)
    if sections_text is not None:
        outputs.append((sections_path, sections_text))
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
