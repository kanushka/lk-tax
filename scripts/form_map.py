"""Load a form field map (data/forms/<YYYY-YYYY>/field_map.json) and evaluate the formulas printed on the form.

A formula is a sum of terms joined by + and -. A term is a field id, sum(<column id>) over the
column's rows, or max0(<formula>) for "if positive, else nil".
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FORMS_DIR = REPO_ROOT / "data" / "forms"
TOKEN_RE = re.compile(r"\s*(sum\(|max0\(|\)|\+|-|\d+[A-Za-z]?(?:\.[0-9A-Za-z]+)?|[A-Za-z][A-Za-z0-9.]*(?:-\d+)?)")


class FormulaError(ValueError):
    pass


@dataclass(frozen=True)
class Term:
    sign: int
    kind: str
    ref: object


def field_map_path(assessment_year: str, forms_dir: Path = FORMS_DIR) -> Path:
    return forms_dir / assessment_year.replace("/", "-") / "field_map.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def tokenize(text: str) -> list[str]:
    tokens, pos = [], 0
    text = text.strip()
    while pos < len(text):
        match = TOKEN_RE.match(text, pos)
        if not match or match.end() == pos:
            raise FormulaError(f"cannot read formula {text!r} at {text[pos:]!r}")
        tokens.append(match.group(1))
        pos = match.end()
    return tokens


def parse(text: str) -> list[Term]:
    tokens = tokenize(text)
    terms, pos = _parse_expr(tokens, 0)
    if pos != len(tokens):
        raise FormulaError(f"unexpected {tokens[pos]!r} in formula {text!r}")
    return terms


def _parse_expr(tokens: list[str], pos: int) -> tuple[list[Term], int]:
    terms: list[Term] = []
    sign = 1
    expect_term = True
    while pos < len(tokens):
        tok = tokens[pos]
        if expect_term:
            if tok == "sum(":
                if pos + 2 >= len(tokens) or tokens[pos + 2] != ")":
                    raise FormulaError("sum() takes one column id")
                terms.append(Term(sign, "sum", tokens[pos + 1]))
                pos += 3
            elif tok == "max0(":
                inner, pos = _parse_expr(tokens, pos + 1)
                if pos >= len(tokens) or tokens[pos] != ")":
                    raise FormulaError("max0( is not closed")
                terms.append(Term(sign, "max0", inner))
                pos += 1
            elif tok in {"+", "-", ")"}:
                raise FormulaError(f"expected a term, found {tok!r}")
            else:
                terms.append(Term(sign, "id", tok))
                pos += 1
            expect_term = False
        else:
            if tok == ")":
                break
            if tok not in {"+", "-"}:
                raise FormulaError(f"expected + or -, found {tok!r}")
            sign = 1 if tok == "+" else -1
            pos += 1
            expect_term = True
    if expect_term:
        raise FormulaError("formula ends without a term")
    return terms, pos


def references(terms: list[Term]) -> list[tuple[str, str]]:
    refs = []
    for t in terms:
        if t.kind == "max0":
            refs.extend(references(t.ref))
        else:
            refs.append((t.kind, t.ref))
    return refs


def evaluate(terms: list[Term], values: dict[str, Decimal], fields: dict[str, dict]) -> tuple[Decimal, bool]:
    """Value of the formula with absent fields as nil, and whether any operand was present."""
    total, present = Decimal(0), False
    for t in terms:
        if t.kind == "id":
            if t.ref in values:
                total += t.sign * values[t.ref]
                present = True
        elif t.kind == "sum":
            for key in row_keys(t.ref, values):
                total += t.sign * values[key]
                present = True
        else:
            inner, inner_present = evaluate(t.ref, values, fields)
            if inner_present:
                total += t.sign * max(Decimal(0), inner)
                present = True
    return total, present


def row_keys(column: str, values: dict) -> list[str]:
    """Filled rows of a column: the printed rows and any rows added when the form has too few."""
    return [k for k in values if k.startswith(column + ".")]


def field_for(key: str, fields: dict[str, dict]) -> dict | None:
    """The field map entry for a filled key: the field itself, or the column a row belongs to."""
    if key in fields:
        return fields[key]
    column = key.rsplit(".", 1)[0]
    field = fields.get(column)
    return field if field and field["kind"] in {"column", "text_column", "loss_table"} else None


def by_id(field_map: dict) -> dict[str, dict]:
    return {f["id"]: f for f in field_map["fields"]}


def formula_order(fields: dict[str, dict]) -> list[str]:
    """Ids of fields with a formula, each after every formula field it reads."""
    order: list[str] = []
    state: dict[str, int] = {}

    def visit(fid: str, path: tuple[str, ...]) -> None:
        if state.get(fid) == 2:
            return
        if state.get(fid) == 1:
            raise FormulaError(f"formula cycle: {' -> '.join(path + (fid,))}")
        state[fid] = 1
        for _, ref in references(parse(fields[fid]["formula"])):
            if ref in fields and "formula" in fields[ref]:
                visit(ref, path + (fid,))
        state[fid] = 2
        order.append(fid)

    for fid, field in fields.items():
        if "formula" in field:
            visit(fid, ())
    return order
