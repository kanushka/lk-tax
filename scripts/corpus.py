"""Read the corpus manifests (circulars, forms, legislation) as a flat list of downloaded documents."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True)
class Document:
    collection: str
    local_path: str
    pdf_path: Path
    sha256: str
    source_url: str
    title: str
    assessment_year: str | None = None


def sidecar_path(pdf_path: Path) -> Path:
    return pdf_path.with_name(pdf_path.name + ".md")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def iter_documents(data_root: Path) -> Iterator[Document]:
    circulars_dir = data_root / "circulars"
    circulars_manifest = circulars_dir / "manifest.json"
    if circulars_manifest.exists():
        for entry in _load(circulars_manifest).get("entries", []):
            if entry.get("status") != "downloaded":
                continue
            yield Document(
                collection="circulars",
                local_path=entry["local_path"],
                pdf_path=circulars_dir / entry["local_path"],
                sha256=entry["sha256"],
                source_url=entry["source_url"],
                title=entry.get("title", ""),
            )

    forms_dir = data_root / "forms" / "individual"
    forms_manifest = forms_dir / "manifest.json"
    if forms_manifest.exists():
        for entry in _load(forms_manifest).get("entries", []):
            year = entry.get("assessment_year")
            directory = entry.get("directory") or year
            for item in entry.get("documents", []):
                versions = [item] if item.get("status") == "downloaded" else []
                versions += [
                    {**old, "title": f"{item.get('title', '')} (superseded {old['superseded_at_utc'][:10]})"}
                    for old in item.get("superseded", [])
                ]
                for version in versions:
                    yield Document(
                        collection="forms",
                        local_path=version["local_path"],
                        pdf_path=forms_dir / directory / version["local_path"],
                        sha256=version["sha256"],
                        source_url=item["url"],
                        title=version.get("title", ""),
                        assessment_year=year,
                    )

    legislation_dir = data_root / "legislation"
    legislation_manifest = legislation_dir / "manifest.json"
    if legislation_manifest.exists():
        for entry in _load(legislation_manifest).get("entries", []):
            if entry.get("status") != "downloaded":
                continue
            yield Document(
                collection="legislation",
                local_path=entry["local_path"],
                pdf_path=legislation_dir / entry["local_path"],
                sha256=entry["sha256"],
                source_url=entry["source_url"],
                title=entry.get("title", ""),
            )
