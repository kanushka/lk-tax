"""Validate the form field maps in data/forms/ against the corpus.

Every field and every supporting-document kind must carry a citation that check_rules accepts
(manifest PDF, sha256 of file, manifest and citation agree, page exists, quote on that page).
A field's citation must be its own form's PDF, and its printed cage number must appear on the
cited page. Formulas must parse and name fields that exist.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import check_rules
import form_map

KINDS = {"amount", "column", "text_column", "checkbox", "text", "rate", "section", "loss_table"}
ROW_KINDS = {"column", "text_column", "loss_table"}
REQUIRED = ("id", "cage", "form", "schedule", "part", "label", "kind", "citations")


def cage_on_page(cage: str, page_text: str) -> bool:
    digits = re.match(r"\d+", cage).group(0)
    return re.search(rf"(?<![\d.]){digits}(?!\d)", page_text) is not None


def check_field_map(data: object, corpus: check_rules.Corpus, expected_year: str | None = None) -> list[str]:
    if not isinstance(data, dict):
        return ["field map must be a JSON object"]
    errors: list[str] = []
    if data.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    year = data.get("assessment_year")
    if expected_year and year != expected_year:
        errors.append(f"assessment_year {year!r} does not match the directory ({expected_year})")
    forms = data.get("forms")
    if not isinstance(forms, dict) or not forms:
        return errors + ["forms must be a non-empty object"]
    for code, form in forms.items():
        doc = corpus.documents.get(form.get("document"))
        if doc is None:
            errors.append(f"forms.{code}: {form.get('document')} is not a downloaded document in any corpus manifest")
            continue
        if form.get("sha256") != doc.sha256:
            errors.append(f"forms.{code}: sha256 no longer matches the manifest; re-read the form and update the map")
        elif corpus.file_sha256(form["document"]) != doc.sha256:
            errors.append(f"forms.{code}: {form['document']} on disk does not match its manifest sha256")
        if form.get("source_url") != doc.source_url:
            errors.append(f"forms.{code}: source_url differs from the manifest ({doc.source_url})")
        if doc.assessment_year and year and doc.assessment_year.replace("-", "/") != year:
            errors.append(f"forms.{code}: {form['document']} belongs to {doc.assessment_year}, not {year}")

    documents = data.get("documents", {})
    if not isinstance(documents, dict):
        errors.append("documents must be an object")
        documents = {}
    for key, entry in documents.items():
        where = f"documents.{key}"
        if not isinstance(entry, dict) or not str(entry.get("description", "")).strip():
            errors.append(f"{where}: description is required")
            continue
        citations = entry.get("citations") or []
        if not citations:
            errors.append(f"{where}: needs at least one citation")
        for i, citation in enumerate(citations):
            errors.extend(check_rules.check_citation(f"{where}.citations[{i}]", citation, corpus))

    fields = data.get("fields")
    if not isinstance(fields, list) or not fields:
        return errors + ["fields must be a non-empty list"]
    seen: dict[str, dict] = {}
    for n, field in enumerate(fields):
        where = f"fields[{n}]"
        if not isinstance(field, dict):
            errors.append(f"{where}: must be an object")
            continue
        missing = [k for k in REQUIRED if k not in field]
        if missing:
            errors.append(f"{where}: lacks {missing}")
            continue
        fid = field["id"]
        where = f"fields.{fid}"
        if fid in seen:
            errors.append(f"{where}: duplicate id")
        seen[fid] = field
        if field["kind"] not in KINDS:
            errors.append(f"{where}: kind must be one of {sorted(KINDS)}")
        if field["kind"] in ROW_KINDS and not field.get("rows"):
            errors.append(f"{where}: a {field['kind']} needs rows")
        if field["kind"] == "section" and not isinstance(field.get("cages"), list):
            errors.append(f"{where}: a section lists its cages")
        if not str(field["label"]).strip():
            errors.append(f"{where}: label is required")
        form = forms.get(field["form"])
        if form is None:
            errors.append(f"{where}: form {field['form']!r} is not in forms")
        for key in field.get("documents", []):
            if key not in documents:
                errors.append(f"{where}: document kind {key!r} is not in documents")
        citations = field["citations"]
        if not isinstance(citations, list) or not citations:
            errors.append(f"{where}: needs at least one citation")
            continue
        for i, citation in enumerate(citations):
            cwhere = f"{where}.citations[{i}]"
            problems = check_rules.check_citation(cwhere, citation, corpus)
            errors.extend(problems)
            if problems or form is None or i:
                continue
            if citation["document"] != form["document"]:
                errors.append(f"{cwhere}: the first citation must be the field's own form {form['document']}")
                continue
            page_text = corpus.sidecar(citation["document"]).pages.get(citation["page"], "")
            cages = [field["cage"]] if field["cage"] else field.get("cages", [])
            for cage in cages:
                if not cage_on_page(cage, page_text):
                    errors.append(f"{cwhere}: cage {cage} does not appear on page {citation['page']}")

    for fid, field in seen.items():
        if "formula" not in field:
            continue
        try:
            terms = form_map.parse(field["formula"])
        except form_map.FormulaError as exc:
            errors.append(f"fields.{fid}: {exc}")
            continue
        for kind, ref in form_map.references(terms):
            target = seen.get(ref)
            if target is None:
                errors.append(f"fields.{fid}: formula names unknown field {ref!r}")
            elif kind == "sum" and target["kind"] not in ROW_KINDS:
                errors.append(f"fields.{fid}: sum({ref}) needs a field with rows")
    try:
        form_map.formula_order({k: v for k, v in seen.items() if "formula" not in v or _formula_ok(v, seen)})
    except form_map.FormulaError as exc:
        errors.append(str(exc))
    return errors


def _formula_ok(field: dict, seen: dict) -> bool:
    try:
        return all(ref in seen for _, ref in form_map.references(form_map.parse(field["formula"])))
    except form_map.FormulaError:
        return False


def check_forms_dir(forms_dir: Path = form_map.FORMS_DIR, corpus: check_rules.Corpus | None = None) -> dict[str, list[str]]:
    corpus = corpus or check_rules.Corpus()
    results = {}
    for path in sorted(forms_dir.glob("*/field_map.json")):
        rel = path.relative_to(forms_dir).as_posix()
        try:
            data = form_map.load(path)
        except (OSError, ValueError) as exc:
            results[rel] = [f"cannot read: {exc}"]
            continue
        results[rel] = check_field_map(data, corpus, path.parent.name.replace("-", "/"))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--forms-dir", type=Path, default=form_map.FORMS_DIR)
    args = parser.parse_args(argv)
    results = check_forms_dir(args.forms_dir)
    if not results:
        print(f"no field maps in {args.forms_dir}", file=sys.stderr)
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
