# Form field maps

`<YYYY-YYYY>/field_map.json` maps one year's official individual return pack, cage by cage:
the return of income (`Asmt_IIT_001`), every schedule (`Asmt_IIT_002`) and, by section, the
statement of assets and liabilities (`Asmt_IIT_003`). Cage numbers and labels were read on
the rendered PDF pages; text extraction scrambles these layouts.

- `forms`: each form PDF with its manifest sha256 and source URL.
- `documents`: kinds of supporting document a taxpayer collects, each cited to the page that
  asks for it.
- `fields[]`: `id` (unique; the printed cage, or a dotted id where the form prints none, with
  `S1-`/`S2-` where a schedule reuses a return cage number), `cage` (as printed), `form`,
  `schedule`, `part`, `label` (verbatim), `kind` (`amount`, `column` with `rows`,
  `text_column`, `checkbox`, `text`, `rate`, `section` with `cages`, `loss_table`),
  `formula` (printed total or "enter amount in cage" transfer), `compute: false` where the
  draft must not fill the formula itself, `documents`, `note`, `citations`.

Formulas: terms joined by `+` and `-`; a term is a field id, `sum(<column>)` over its rows, or
`max0(...)` ("if positive, else nil"). `scripts/form_map.py` parses and evaluates them.

```sh
python3 scripts/check_field_map.py
```

The check (run in CI) fails when a form PDF is replaced (sha256 differs from the manifest),
a field or document kind lacks a valid citation, a field's first citation is not its own
form, its cage number is not on the cited page, or a formula names an unknown field or forms
a cycle. A new year's pack needs a new map read from its rendered pages.
