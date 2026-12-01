# Sri Lanka legislation

Acts of Parliament that individual-tax answers depend on but that the IRD circulars
and forms do not reproduce. Each PDF is the certified Act text from an official
government site, grouped by the year of the Act.

- `manifest.json`: title, Act number, certification date, amended Act, publisher,
  official source URL, local path, retrieval timestamp, download status, file size,
  and SHA-256 checksum.
- Sources: [Parliament of Sri Lanka](https://www.parliament.lk) and the
  [IRD](https://www.ird.gov.lk). The Government Printer's site
  (documents.gov.lk) was unreachable when the collection was built.

Run from the repository root:

```sh
python3 scripts/download_legislation.py          # fetch new or missing Acts
python3 scripts/download_legislation.py --verify # check local PDFs against the manifest
```

An Act is evidence only for the text it enacts. An amending Act shows only the
sections it inserts, replaces, or repeals; read it together with the Act it amends
and check for later amending Acts before treating a section as in force. The
principal Inland Revenue Act, No. 24 of 2017 is not yet in this collection.
