# Sri Lanka Individual Tax Knowledge Base

An open, source-traceable archive of official Sri Lanka **Inland Revenue Department
(IRD)** circulars and individual income-tax forms, plus the Acts of Parliament those
documents do not reproduce, with checksummed manifests and scripts to refresh them. Built as an evidence base for AI tax-advisor agents and for
anyone who wants IRD material in one auditable place.

> **Disclaimer:** Not legal or tax advice, and not affiliated with or endorsed by the
> IRD. Documents are copies of public IRD publications; always confirm against
> [ird.gov.lk](https://www.ird.gov.lk) before relying on them.

## Purpose

The knowledge base supports:

- source-backed guidance on Sri Lanka individual income tax;
- estimated income-tax and quarterly-instalment calculations;
- APIT, AIT/WHT, employment income, interest-income, and senior-citizen refund
  scenarios where the official sources cover them; and
- draft return data that a taxpayer can review before filing through IRD systems.

It is not a substitute for a current legal determination, professional advice, or
submission to IRD. Every answer and calculation must identify its assessment year
and the official material supporting it.

## Source collections

| Collection | Contents | Source of truth |
| --- | --- | --- |
| `data/ird/circulars/` | IRD circular PDFs, grouped by document year | `manifest.json` |
| `data/ird/forms/individual/` | Individual filing forms grouped by assessment year | `manifest.json` |
| `data/ird/legislation/` | Acts of Parliament grouped by year of the Act | `manifest.json` |
| `research/` | Official-source inventories and retrieval notes | individual inventory files |
| `scripts/` | Repeatable download/verification collectors | script help and manifests |

The original official URL, retrieval timestamp, file size, and SHA-256 digest are
recorded in each collection manifest. PDFs are evidence snapshots, not proof that
a historical rule remains in force.

## Current coverage

- Circulars: 69 official IRD circulars from 2008–2026 (latest: SEC/2026/E/07).
- Individual forms: return packs for Y/A 2021/2022 to 2025/2026, estimated-tax forms,
  APIT/T.10 certificates from 2019/2020, and year-independent individual forms
  (registration, APIT/WHT declarations, refunds, clearances, appeals) plus the IRD tax
  calendar, all discovered from the official Forms and Tax Calendar pages. See
  [data/ird/forms/README.md](data/ird/forms/README.md).
- 2026/2027 individual return forms: not yet published on the official forms page;
  the directory holds only the 2026/2027 instalment declarations and a pending marker
  that the collector replaces when IRD lists the return pack.
- Legislation: the Inland Revenue Act, No. 24 of 2017, all six amending Acts the IRD
  Acts page lists (No. 10 of 2021, 45 of 2022, 4 and 14 of 2023, 2 of 2025, 11 of
  2026), IRD's consolidated text to 31 March 2025, and the Colombo Port City Economic
  Commission Act, No. 11 of 2021 with its (Amendment) Act, No. 1 of 2026.
  `data/ird/legislation/SECTIONS.md` maps each section and schedule to its pages in
  the Act, the consolidated text, and every amending Act. The Act governs; circulars
  explain it.

## Refreshing collections

Run from the repository root:

```sh
python3 scripts/download_ird_circulars.py
python3 scripts/download_ird_circulars.py --verify
python3 scripts/download_ird_individual_forms.py
python3 scripts/download_ird_individual_forms.py --verify
python3 scripts/download_legislation.py
python3 scripts/download_legislation.py --verify
```

The legislation downloader reads the Inland Revenue Act and its amending Acts from
the IRD Acts page, so a newly listed amendment arrives with the weekly refresh; Acts
IRD does not list (Port City) are a fixed list of Parliament URLs in
`scripts/download_legislation.py`. Existing files that still match the manifest are
not fetched again, and an Act IRD stops listing stays with `listed: false`.

A GitHub Actions workflow (`.github/workflows/refresh-ird.yml`) runs this refresh
weekly. When IRD publishes new or changed documents it opens a pull request from
`bot/ird-refresh` that lists the circulars whose metadata is still pending
(`python3 scripts/build_index.py --pending`).

After a refresh, inspect each manifest for failed downloads and update the source
inventory if IRD changed the page structure or published a new assessment-year pack.
The forms collector fails rather than writing an empty manifest when the Forms page no
longer parses, keeps forms that leave the page (flagged `missing_since_utc`), and keeps
the previous copy of a form whose bytes change under `superseded/`.

## Text sidecars and index

Most circular PDFs are scans with no text layer, so each PDF has a text sidecar
beside it: `X.pdf` -> `X.pdf.md`, with source metadata in front matter and one
`## Page N` section per page (OCR where needed). Sidecars are for finding; the PDFs
remain the evidence, and OCR can misread digits.

- `data/ird/circulars/metadata.json` holds curated per-circular years, topics, and
  revision links; `data/ird/legislation/metadata.json` holds each Act's summary and
  commencement (date of operation) notes. An entry counts as reviewed when `reviewed` is `true` and
  `reviewed_sha256` equals the manifest `sha256` of the PDF that was checked.
- `data/ird/INDEX.md` and `data/ird/legislation/SECTIONS.md` are generated from the
  manifests, metadata, and sidecars; do not edit them.

```sh
python3 scripts/extract_text.py   # write/refresh sidecars (--check verifies coverage)
python3 scripts/build_index.py    # rebuild INDEX.md (--check verifies it is current)
```

Extraction needs `poppler` and `tesseract` installed locally (for example
`brew install poppler tesseract`).

## Rules and calculator

`data/rules/<YYYY-YYYY>.json` holds the tax rules for one year of assessment (reliefs,
rates, WHT/AIT, instalments, due dates), each value cited to a PDF page with its
manifest sha256, or recorded as unconfirmed with the document that would settle it.
`scripts/calc_iit.py` computes an estimate from a facts file and refuses when a rule it
needs is unconfirmed. Input, output and coverage are in
[data/rules/README.md](data/rules/README.md).

```sh
python3 scripts/check_rules.py
python3 scripts/calc_iit.py data/rules/examples/facts-2025-2026.json
```

## Working with an advisor agent

Read [AGENTS.md](AGENTS.md) before using this repository to answer a tax question,
perform a calculation, or extend the corpus. It defines the evidence workflow,
assessment-year discipline, and safe hand-off rules for the future agent.

## License

Scripts, manifests, and notes are [MIT-licensed](LICENSE). PDFs under `data/ird/`
are official IRD and Parliament of Sri Lanka publications, reproduced for reference,
and are not covered by that license.
