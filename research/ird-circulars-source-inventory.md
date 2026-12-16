# IRD Circulars: source notes

Official index: <https://www.ird.gov.lk/en/publications/sitepages/Circulars.aspx?menuid=1506>

The list of circulars, with each source URL, retrieval time and checksum, is
[`data/ird/circulars/manifest.json`](../data/ird/circulars/manifest.json); the curated
years, topics and revision links are in
[`data/ird/circulars/metadata.json`](../data/ird/circulars/metadata.json) and listed in
[`data/ird/INDEX.md`](../data/ird/INDEX.md). This note keeps only what those files do not
say about the source page.

## How the page presents circulars

- One unpaginated, newest-first list under the heading "List of Circulars", back to
  August 2008. There are no year or category filters and no next-page controls.
- No formal categories. Practical groups for individual income tax: individual income
  and instalments; employment and APIT; interest, AIT/WHT and refunds; tax clearance and
  outward remittances. Much of the list is VAT, SVAT, stamp duty, levies and
  sector-specific matters outside this corpus's scope but kept as evidence.
- All listed items link to PDFs under the `Circulars_Circulars` path.

## Interpretation constraints

- Keep revised and original documents together. The page lists original/revised pairs
  (for example 2026/E/06 with its Revised and Re-Revised versions, 2022/E/06, 2022/E/05,
  2020/E/03) and a 2025 update numbered 2023/E/06-1 beside 2023/E/06. Confirm from the
  document text that a later circular supersedes an earlier one before relying on it;
  record the relationship in `metadata.json`.
- The page's own "Last updated" stamp has lagged the documents it lists by years. Treat
  document dates and links as the evidence, and re-check the page before each refresh.
- Some titles and filenames disagree (for example the two May 2019 stamp-duty entries,
  `SEC_2019_02_E.pdf` and `SEC_2019_01_E.pdf`). Keep the official links; do not
  normalise them.
- A listed circular is not proof that it is still operative. The Inland Revenue Act,
  No. 24 of 2017 as amended governs (see `data/ird/legislation/`); a circular explains
  it and yields where they differ.
- Most circular PDFs are scans with no text layer; the `.pdf.md` sidecars hold OCR text.
  Confirm every figure on the PDF page.
