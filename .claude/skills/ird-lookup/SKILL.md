---
name: ird-lookup
description: Use when answering a Sri Lanka tax question, producing a tax estimate, or drafting filing data from this repository's IRD circulars, forms, and legislation, including finding which circular, form, or Act applies to an assessment year.
---

# IRD lookup

Find evidence through the index and text sidecars. The PDFs are the evidence; sidecars
(`X.pdf` -> `X.pdf.md`) are for finding only. Boundaries and privacy rules are in
[AGENTS.md](../../../AGENTS.md).

## Steps

1. Fix the assessment year. If it is missing and changes the rule or form, ask the
   user before searching.
2. Read `data/ird/INDEX.md`. Shortlist rows by Topics and Date. Use Years only to
   include a row, never to exclude one: a blank Years cell means the document names no
   year of assessment, and Years is not an end date, so a circular stays applicable to
   later years until a later one revises it. When a row says
   `revised by <circular_no>` (with `(<revision>)` when the later one is a revision),
   follow it to the latest version. Treat
   `metadata pending` rows as unknown relevance and include them in the shortlist.
   For a statutory rule (an exemption, a section of an Act), also check the
   Legislation table: follow its Amends column so an amending Act is read with the
   Act it amends, and compare the amending Act's commencement and transition
   provisions with the assessment year.
3. Search and read the shortlisted `*.pdf.md` sidecars. Grep across `data/ird/` for
   terms, then read by `## Page N` section.
4. For every rate, threshold, date, or formula used in the answer, open that page of
   the PDF and confirm it. OCR misreads digits.
5. Cite the PDF path, page number, and the source URL from the index; cite an Act by
   section number as well. Never cite a sidecar as evidence.
6. If the index and sidecars do not cover the question, say the corpus lacks it. Do
   not fall back to memory. The principal Inland Revenue Act, No. 24 of 2017 is not
   in the corpus; an amending Act shows only the text it inserts or replaces.

## Commands

```sh
grep -rniE "instalment|due date" data/ird --include='*.pdf.md'
grep -rniE "exempt from income tax" data/ird/legislation --include='*.pdf.md'
```

The `grep` terms are examples; use the terms of the actual question.
