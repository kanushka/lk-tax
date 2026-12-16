"""Map Inland Revenue Act sections and schedules to sidecar pages.

Works on the `## Page N` text sidecars, so page numbers are PDF pages, not the
printed page numbers in the Act's arrangement of sections.
"""

from __future__ import annotations

import re

PAGE = re.compile(r"^## Page (\d+)\s*$", re.MULTILINE)
SCHEDULES = ("FIRST", "SECOND", "THIRD", "FOURTH", "FIFTH", "SIXTH", "SEVENTH", "EIGHTH")
TOC_ENTRY = re.compile(r"^\s*(\d{1,3})\s?([A-Z]{0,2})\.?\s{2,}(\S.*?)(?:\s{2,}(\d{1,3}))?\s*$")
BODY_START = re.compile(r"^\s*1\.\s+(?:\(1\)\s+)?This Act may be cited", re.MULTILINE)
SCHEDULE_HEADING = re.compile(r"^\s*(" + "|".join(SCHEDULES) + r")\s+SCHEDULE\b", re.MULTILINE)
SEARCH_PAGES = 25
TRAILING_PAGE = re.compile(r"\s{2,}\d{1,3}(?:\s*\([ivxl]+\))?\s*$")
AMENDED_SECTION = re.compile(
    r"\b[Ss]ections?\s+(\d{1,3}\s?[A-Z]{0,2})\s+of\s+(?:the\s+)?(?:principal\s+enactment|Inland\s+Revenue\s+Act)")
AMENDED_SCHEDULE = re.compile(
    r"\b(" + "|".join(s.title() for s in SCHEDULES) + r")\s+Schedule\s+to\s+the\s+(?:principal\s+enactment|Inland\s+Revenue\s+Act)",
    re.IGNORECASE)
INSERTED_SECTION = re.compile(r"shall\s+have\s+effect\s+as\s+section\s+(\d{1,3}\s?[A-Z]{1,2})\s+of")


def section_key(raw: str) -> str:
    return re.sub(r"\s+", "", raw).upper()


def sort_key(section: str) -> tuple[int, str]:
    match = re.match(r"(\d+)([A-Z]*)$", section)
    return (int(match.group(1)), match.group(2)) if match else (10**6, section)


def split_pages(sidecar: str) -> list[tuple[int, str]]:
    marks = list(PAGE.finditer(sidecar))
    return [
        (int(m.group(1)), sidecar[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(sidecar)])
        for i, m in enumerate(marks)
    ]


def _body_start(pages: list[tuple[int, str]]) -> int:
    for index, (_, text) in enumerate(pages):
        if BODY_START.search(text):
            return index
    return len(pages)


def parse_toc(pages: list[tuple[int, str]]) -> list[tuple[str, str]]:
    """Return (section, title) pairs from the arrangement of sections, in order."""
    entries: list[list[str]] = []
    for _, text in pages[:_body_start(pages)]:
        for line in text.splitlines():
            match = TOC_ENTRY.match(line)
            if match and (match.group(4) or match.group(3).rstrip().endswith(".") or not entries
                          or int(match.group(1)) >= int(re.match(r"\d+", entries[-1][0]).group())):
                number, suffix, title, _page = match.groups()
                if title.isupper():
                    continue
                entries.append([section_key(number + suffix), title.strip()])
                continue
            stripped = TRAILING_PAGE.sub("", line).strip()
            shouting = sum(1 for word in stripped.split() if len(word) > 2 and word.isupper())
            if (entries and stripped and not entries[-1][1].endswith(".") and not stripped.isupper() and shouting < 2
                    and not stripped.startswith(("Division", "PART", "CHAPTER")) and line.startswith(" " * 6)):
                entries[-1][1] = f"{entries[-1][1]} {stripped}"
    seen: set[str] = set()
    result = []
    for section, title in entries:
        if section not in seen:
            seen.add(section)
            result.append((section, title))
    return result


def _section_line(section: str) -> re.Pattern:
    number, suffix = re.match(r"(\d+)([A-Z]*)", section).groups()
    letters = r"\s?" + re.escape(suffix) if suffix else ""
    return re.compile(r"(?:^|\s{2,})" + number + letters + r"\.?\s+(?!Inland Revenue)(?:\(1\)\s+)?[A-Z“\"(‘']",
                      re.MULTILINE)


def locate_sections(pages: list[tuple[int, str]], toc: list[tuple[str, str]]) -> dict[str, int | None]:
    """Find the page on which each section of the arrangement starts, searching in order."""
    start = _body_start(pages)
    located: dict[str, int | None] = {}
    position = start
    for section, _ in toc:
        pattern = _section_line(section)
        found = None
        for index in range(position, min(position + SEARCH_PAGES, len(pages))):
            if pattern.search(pages[index][1]):
                found = index
                break
        if found is None:
            located[section] = None
            continue
        located[section] = pages[found][0]
        position = found
    return located


def locate_schedules(pages: list[tuple[int, str]]) -> dict[str, int]:
    located: dict[str, int] = {}
    for number, text in pages[_body_start(pages):]:
        for match in SCHEDULE_HEADING.finditer(text):
            name = f"{match.group(1).title()} Schedule"
            located.setdefault(name, number)
    return located


def amended_provisions(pages: list[tuple[int, str]]) -> dict[str, list[int]]:
    """Return the principal-Act sections and schedules an amending Act names or inserts, with their pages."""
    found: dict[str, list[int]] = {}

    def add(key: str, page: int) -> None:
        pages_for = found.setdefault(key, [])
        if page not in pages_for:
            pages_for.append(page)

    for number, text in pages:
        flat = re.sub(r"\s+", " ", text)
        for match in AMENDED_SECTION.finditer(flat):
            add(section_key(match.group(1)), number)
        for match in INSERTED_SECTION.finditer(flat):
            add(section_key(match.group(1)), number)
        for match in AMENDED_SCHEDULE.finditer(flat):
            add(f"{match.group(1).title()} Schedule", number)
    return found
