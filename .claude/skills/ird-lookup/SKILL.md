---
name: ird-lookup
description: Use when answering a Sri Lanka tax question, producing a tax estimate, or drafting filing data from this repository's IRD circulars, forms, and legislation, including finding which circular, form, or Act applies to an assessment year.
---

# IRD lookup

Find evidence through the index and text sidecars. The PDFs are the evidence; sidecars
(`X.pdf` -> `X.pdf.md`) are for finding only. Boundaries and privacy rules are in
[AGENTS.md](../../../AGENTS.md). Explaining the answer to a taxpayer is `tax-advisor`'s job;
preparing their return is `tax-filing`'s.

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
3. For any rule, rate, relief, or threshold, read the law, not only the circulars:
   the Act governs and a circular explains it; where they differ, the Act wins.
   Look the provision up in `data/ird/legislation/SECTIONS.md` (for example
   `s. 90`, `First Schedule`). Read it in the Inland Revenue Act, No. 24 of 2017,
   then in each amending Act listed for it, left to right (certification order).
   Apply an amendment only from its date of operation: check the Commencement
   column of the Legislation table in the index, and the amending Act's section 1
   and tables, against the year of assessment (1 April to 31 March). IRD's
   consolidated text is a navigation aid current to its stated date; it omits later
   Acts, and you cite the enacted Acts.
4. Search and read the shortlisted `*.pdf.md` sidecars. Grep across `data/ird/` for
   terms, then read by `## Page N` section. Page numbers in `SECTIONS.md` are those
   `## Page N` numbers.
5. For every rate, threshold, date, or formula used in the answer, open that page of
   the PDF and confirm it. OCR misreads digits.
6. Cite the PDF path, page number, and the source URL from the index; cite an Act by
   section number, and name the amending Act that last changed it. Every page reference
   names its file (`Asmt_IIT_004_2025_2026_E.pdf p.35`, not "the guide, p.35"), so each
   citation can be checked on its own. Never cite a sidecar as evidence.
7. If the index and sidecars do not cover the question, say the corpus lacks it. Do
   not fall back to memory.

## Already-curated evidence

Start here before searching; each entry cites its page, which you still open to confirm.

- Rates, reliefs, thresholds, credits, due dates: `data/rules/<YYYY-YYYY>.json`, each rule
  cited to the enacted Act and the IRD guide; an `unconfirmed` rule names what would settle
  it. Amounts of tax come from `scripts/calc_iit.py`, never from hand arithmetic.
- Return cages, labels, printed formulas and supporting documents:
  `data/forms/<YYYY-YYYY>/field_map.json`.
- Payment and filing dates with payment codes: the IRD tax calendar,
  `data/ird/forms/individual/general/tax-calendar/`, and page 4 of that year's return guide.
- Provisions of the Act: `data/ird/legislation/SECTIONS.md` (step 3).
- Readings where the law leaves a gap: lines marked "Our reading" in
  `.claude/skills/tax-filing/playbooks/`, and the warnings and notes `calc_iit.py` prints.
  Grep them for the topic. State such a conclusion as a reading, not as settled law, and
  keep its confirm-with-IRD step.

## Commands

```sh
grep -rniE "instalment|due date" data/ird --include='*.pdf.md'
grep -rniE "exempt from income tax" data/ird/legislation --include='*.pdf.md'
grep -E "^\| (s\. 90|First Schedule) \|" data/ird/legislation/SECTIONS.md
```

The `grep` terms are examples; use the terms of the actual question.
