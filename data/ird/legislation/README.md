# Sri Lanka legislation

Acts of Parliament that individual-tax answers depend on. The Act governs; IRD
circulars explain it.

- Inland Revenue Act, No. 24 of 2017 and every Inland Revenue (Amendment) Act the
  [IRD Acts page](https://www.ird.gov.lk/en/publications/sitepages/Acts.aspx?menuid=1601)
  lists, grouped by the year of the Act. At the last refresh that page listed no
  amending Act for 2017-2020 or 2024.
- `consolidated/`: IRD's consolidated text of the 2017 Act. It is a convenience copy
  current to its stated date, not enacted text, and omits later amending Acts.
- Colombo Port City Economic Commission Act, No. 11 of 2021 and its (Amendment) Act,
  No. 1 of 2026, from [Parliament](https://www.parliament.lk) (section 35:
  employment-income exemption).

Files:

- `manifest.json`: kind (principal, amendment, consolidated, other), title, Act
  number, certification date, amended Act, publisher, official source URL, local path,
  retrieval time, status, size, and SHA-256.
- `metadata.json`: curated summary, commencement (date of operation, with PDF pages),
  and operation dates; reviewed against the PDF named by `reviewed_sha256`.
- `SECTIONS.md`: generated map from each section and schedule to its PDF pages in the
  Act, the consolidated text, and each amending Act.

Reading an amended section: start from `SECTIONS.md`, read the 2017 text, then each
amending Act in certification order, and apply each change only from its date of
operation (section 1 of the amending Act and its tables). The year of assessment runs
1 April to 31 March. Act No. 4 of 2023 (section 23) replaces the commencement tables
of Act No. 45 of 2022.

```sh
python3 scripts/download_legislation.py          # read the IRD Acts page, fetch new or missing Acts
python3 scripts/download_legislation.py --verify # check local PDFs against the manifest
```
