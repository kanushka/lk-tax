"""Validate the per-year rules files in data/rules/ against the corpus.

Every confirmed rule must carry at least one citation; every citation must name a
manifest PDF whose sha256 still matches (file, manifest and citation), a page that
exists, the manifest source URL, and a verbatim quote of at most 15 words that
appears on that page of the text sidecar.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from corpus import Document, iter_documents, sidecar_path

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = REPO_ROOT / "data" / "ird"
RULES_DIR = REPO_ROOT / "data" / "rules"
SCHEMA_VERSION = 1
MAX_QUOTE_WORDS = 15
STATUSES = {"confirmed", "unconfirmed"}
YEAR_RE = re.compile(r"^(\d{4})/(\d{4})$")


@dataclass(frozen=True)
class Sidecar:
    pages: dict[int, str]
    page_count: int
    ocr_pages: frozenset[int]


def year_slug(assessment_year: str) -> str:
    return assessment_year.replace("/", "-")


def rules_path(assessment_year: str, rules_dir: Path = RULES_DIR) -> Path:
    return rules_dir / f"{year_slug(assessment_year)}.json"


def load_rules_file(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"), parse_float=Decimal)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = text.translate(str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"}))
    return " ".join(text.split())


def parse_sidecar(path: Path) -> Sidecar:
    text = path.read_text(encoding="utf-8")
    page_count = int(re.search(r"^pages:\s*(\d+)\s*$", text, re.M).group(1))
    ocr = re.search(r"^ocr_pages:\s*\[([^\]]*)\]\s*$", text, re.M)
    ocr_pages = frozenset(int(n) for n in re.findall(r"\d+", ocr.group(1))) if ocr else frozenset()
    pages: dict[int, str] = {}
    parts = re.split(r"^## Page (\d+)\s*$", text, flags=re.M)
    for number, body in zip(parts[1::2], parts[2::2]):
        pages[int(number)] = body
    return Sidecar(pages=pages, page_count=page_count, ocr_pages=ocr_pages)


class Corpus:
    def __init__(self, repo_root: Path = REPO_ROOT):
        self.repo_root = repo_root
        data_root = repo_root / "data" / "ird"
        self.documents: dict[str, Document] = {}
        for doc in iter_documents(data_root):
            self.documents[doc.pdf_path.resolve().relative_to(repo_root.resolve()).as_posix()] = doc
        self._file_sha: dict[str, str] = {}
        self._sidecars: dict[str, Sidecar] = {}

    def file_sha256(self, rel: str) -> str:
        if rel not in self._file_sha:
            self._file_sha[rel] = hashlib.sha256((self.repo_root / rel).read_bytes()).hexdigest()
        return self._file_sha[rel]

    def sidecar(self, rel: str) -> Sidecar | None:
        if rel not in self._sidecars:
            path = sidecar_path(self.repo_root / rel)
            if not path.exists():
                return None
            self._sidecars[rel] = parse_sidecar(path)
        return self._sidecars[rel]


def check_citation(where: str, citation: object, corpus: Corpus) -> list[str]:
    if not isinstance(citation, dict):
        return [f"{where}: citation must be an object"]
    errors = []
    for key in ("document", "page", "sha256", "source_url", "quote"):
        if key not in citation:
            errors.append(f"{where}: citation lacks {key!r}")
    if errors:
        return errors
    rel, page, quote = citation["document"], citation["page"], citation["quote"]
    doc = corpus.documents.get(rel)
    if doc is None:
        return [f"{where}: {rel} is not a downloaded document in any corpus manifest"]
    if not (corpus.repo_root / rel).exists():
        return [f"{where}: {rel} does not exist"]
    if citation["sha256"] != doc.sha256:
        errors.append(f"{where}: {rel} sha256 in citation no longer matches the manifest; re-review the page")
    if corpus.file_sha256(rel) != doc.sha256:
        errors.append(f"{where}: {rel} on disk does not match its manifest sha256")
    if citation["source_url"] != doc.source_url:
        errors.append(f"{where}: source_url differs from the manifest ({doc.source_url})")
    sidecar = corpus.sidecar(rel)
    if sidecar is None:
        errors.append(f"{where}: {rel} has no text sidecar")
        return errors
    if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= sidecar.page_count:
        errors.append(f"{where}: page {page!r} is outside 1..{sidecar.page_count} of {rel}")
        return errors
    if not isinstance(quote, str) or not quote.strip():
        errors.append(f"{where}: quote must be a non-empty string")
        return errors
    if len(quote.split()) > MAX_QUOTE_WORDS:
        errors.append(f"{where}: quote has more than {MAX_QUOTE_WORDS} words")
    if normalize(quote) not in normalize(sidecar.pages.get(page, "")):
        if not (citation.get("ocr_mismatch") is True and page in sidecar.ocr_pages):
            errors.append(f"{where}: quote not found on page {page} of the sidecar of {rel}")
    return errors


def check_rules(data: object, corpus: Corpus, expected_year: str | None = None) -> list[str]:
    if not isinstance(data, dict):
        return ["rules file must be a JSON object"]
    errors = []
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION}")
    year = data.get("assessment_year")
    match = YEAR_RE.match(year) if isinstance(year, str) else None
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        errors.append(f"assessment_year {year!r} must look like 2025/2026")
    elif expected_year and year != expected_year:
        errors.append(f"assessment_year {year} does not match file name ({expected_year})")
    if data.get("currency") != "LKR":
        errors.append("currency must be LKR")
    rules = data.get("rules")
    if not isinstance(rules, dict) or not rules:
        return errors + ["rules must be a non-empty object"]
    for rule_id, rule in rules.items():
        where = f"rules.{rule_id}"
        if not re.fullmatch(r"[a-z][a-z0-9_]*", rule_id):
            errors.append(f"{where}: rule id must be snake_case")
        if not isinstance(rule, dict):
            errors.append(f"{where}: must be an object")
            continue
        status = rule.get("status")
        if status not in STATUSES:
            errors.append(f"{where}: status must be one of {sorted(STATUSES)}")
            continue
        if not isinstance(rule.get("description"), str) or not rule["description"].strip():
            errors.append(f"{where}: description is required")
        if "value" not in rule:
            errors.append(f"{where}: value is required (null when unconfirmed)")
        citations = rule.get("citations", [])
        if not isinstance(citations, list):
            errors.append(f"{where}: citations must be a list")
            citations = []
        if status == "confirmed":
            if rule.get("value") is None:
                errors.append(f"{where}: a confirmed rule needs a value")
            if not citations:
                errors.append(f"{where}: a confirmed rule needs at least one citation")
        else:
            if rule.get("value") is not None:
                errors.append(f"{where}: an unconfirmed rule must have value null")
            if not isinstance(rule.get("note"), str) or not rule["note"].strip():
                errors.append(f"{where}: an unconfirmed rule needs a note naming the document that would settle it")
        for i, citation in enumerate(citations):
            errors.extend(check_citation(f"{where}.citations[{i}]", citation, corpus))
    return errors


def check_rules_dir(rules_dir: Path = RULES_DIR, corpus: Corpus | None = None) -> dict[str, list[str]]:
    corpus = corpus or Corpus()
    results = {}
    for path in sorted(rules_dir.glob("*.json")):
        expected = path.stem.replace("-", "/")
        try:
            data = load_rules_file(path)
        except (OSError, json.JSONDecodeError) as exc:
            results[path.name] = [f"cannot read: {exc}"]
            continue
        results[path.name] = check_rules(data, corpus, expected)
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rules-dir", type=Path, default=RULES_DIR)
    args = parser.parse_args(argv)
    results = check_rules_dir(args.rules_dir)
    if not results:
        print(f"no rules files in {args.rules_dir}", file=sys.stderr)
        return 1
    failed = False
    for name, errors in results.items():
        if errors:
            failed = True
            print(f"{name}: {len(errors)} problem(s)")
            for error in errors:
                print(f"  - {error}")
        else:
            print(f"{name}: ok")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
