# Sri Lanka Individual Tax Knowledge Base

An open, source-traceable evidence base for Sri Lanka individual income tax (IIT): the
Inland Revenue Act and its amending Acts, official Inland Revenue Department (IRD)
circulars and individual forms, cited rules for each year of assessment, and a
calculator that applies them. Every file has a checksummed manifest entry and the
scripts that refresh it. Built for AI tax-advisor agents and for anyone who wants IRD
material in one auditable place.

> **Disclaimer:** Not legal or tax advice, and not affiliated with or endorsed by the
> IRD. Documents are copies of public IRD and Parliament publications; always confirm
> against [ird.gov.lk](https://www.ird.gov.lk) before relying on them.

## Quick start: ask a question

Open this repository in an agent that reads `.claude/skills/` (for example Claude Code)
and ask in plain language, naming the year of assessment:

> I'm a resident with a salary, rent and fixed-deposit interest for 2025/2026. What do I
> declare, and roughly how much tax is left to pay after APIT and AIT?

- `tax-filing` prepares your return: an interview about every income, tax withheld,
  relief and payment for one year, then a cage-by-cage draft of the return and its
  schedules with the documents to collect, what it could not fill, deadlines and what
  needs a professional. Your figures stay in the git-ignored `private/<YYYY-YYYY>/`.
- `tax-advisor` answers questions about filing, paying or amending through the IRD
  e-Services portal: what to declare, which form or schedule, deadlines, an estimate.
- `ird-lookup` finds the evidence behind any answer: the Act as amended for that year,
  then circulars and forms, each figure confirmed on the PDF page.

> Prepare my 2025/2026 return. I have a salary from two employers, rent, fixed-deposit
> interest and some dividends.

Behind the skills, from the repository root:

```sh
python3 scripts/calc_iit.py data/rules/examples/facts-2025-2026.json      # estimate
python3 scripts/draft_return.py data/rules/examples/facts-2025-2026.json  # draft in private/2025-2026/
```

Every figure comes from the calculator; the draft generator checks it against the totals
printed on the form. Drafts are available for years whose return pack is mapped (2025/2026).
2026/2027 gets a calculator estimate from the enacted Acts, labelled as such, and no draft.

Answers cite the local file, page and official URL, state their assumptions, and send
disputed facts, cross-border matters and legal interpretation to a qualified Sri Lankan
tax professional or IRD. Keep personal figures in the chat or in the git-ignored
`private/` directory: this repository is public ([AGENTS.md](AGENTS.md), Privacy).

## Purpose

The knowledge base supports:

- source-backed guidance on Sri Lanka individual income tax;
- estimated income-tax and quarterly-instalment calculations;
- APIT, AIT/WHT, employment, interest, rent, foreign-income and senior-citizen
  scenarios where the official sources cover them; and
- draft return data that a taxpayer reviews before filing through IRD systems.

It is not a substitute for a current legal determination, professional advice, or
submission to IRD. Every answer and calculation names its year of assessment and the
official material behind it.

## Source collections

| Collection | Contents | Source of truth |
| --- | --- | --- |
| `data/ird/circulars/` | IRD circular PDFs, grouped by document year | `manifest.json` |
| `data/ird/forms/individual/` | Individual filing forms grouped by assessment year | `manifest.json` |
| `data/ird/legislation/` | Acts of Parliament grouped by year of the Act | `manifest.json` |
| `data/rules/` | Cited rules per year of assessment | `check_rules.py` against the manifests |
| `data/forms/` | Cage-by-cage map of each year's return and schedules | `check_field_map.py` against the manifests |
| `evals/` | Test cases and results for the skills | `evals.py validate` |
| `research/` | Notes on the official source pages and retrieval | individual notes |
| `scripts/` | Collectors, text extraction, index, checks, calculator, draft generator, eval scorer | script help |
| `.claude/skills/` | `tax-filing`, `tax-advisor` and `ird-lookup` agent skills | `SKILL.md` |

The original official URL, retrieval timestamp, file size, and SHA-256 digest are
recorded in each collection manifest. PDFs are evidence snapshots, not proof that
a historical rule remains in force.

## Current coverage

- Circulars: 69 official IRD circulars from 2008–2026 (latest: SEC/2026/E/07).
- Individual forms (65 files): return packs for Y/A 2021/2022 to 2025/2026,
  estimated-tax forms, APIT/T.10 certificates from 2019/2020, year-independent individual
  forms (registration, APIT/WHT declarations, refunds, clearances, appeals) and the IRD
  tax calendar, all discovered from the official Forms and Tax Calendar pages. See
  [data/ird/forms/README.md](data/ird/forms/README.md).
- 2026/2027 return forms: not yet published by IRD. The directory holds the 2026/2027
  instalment declarations and a pending marker that the collector replaces when IRD
  lists the return pack.
- Legislation: the Inland Revenue Act, No. 24 of 2017, all six amending Acts the IRD
  Acts page lists (No. 10 of 2021, 45 of 2022, 4 and 14 of 2023, 2 of 2025, 11 of
  2026), IRD's consolidated text to 31 March 2025 (a navigation copy; it omits Act
  No. 11 of 2026), and the Colombo Port City Economic Commission Act, No. 11 of 2021
  with its (Amendment) Act, No. 1 of 2026. `data/ird/legislation/SECTIONS.md` maps each
  section and schedule to its pages in the Act, the consolidated text and every
  amending Act. The Act governs; circulars explain it.
- Rules: 2025/2026 (64 rules, 60 confirmed) and 2026/2027 (64 rules, 55 confirmed).
  Each confirmed value is cited to a page of an enacted Act, an IRD guide or a circular.
- Form field map and draft return: 2025/2026 only.
- Evals: 29 cases for the three skills ([evals/RESULTS.md](evals/RESULTS.md)).

### Known limits

The calculator stops instead of guessing when a rule is unconfirmed or a case is not built:

- both years: salary arrears from earlier years, income taxed at the special 45% rate, and
  qualifying payments that exceed ordinary income when there are gains on investment assets;
- both years: a foreign tax credit on foreign income that was not remitted to Sri Lanka;
- 2026/2027: foreign income remitted to Sri Lanka, the foreign tax credit, and interest of a
  non-resident citizen.

For 2025/2026 the foreign tax credit is the lower of the limits in the Act and the return
guide, with a warning when they differ; confirm it with IRD. The draft leaves losses,
partnership and trust income, turnover, and assets and liabilities for the taxpayer to fill.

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
`bot/ird-refresh` that lists new and changed documents, forms that left the Forms page,
and the circulars and Acts whose metadata is still pending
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
python3 scripts/build_index.py    # rebuild INDEX.md and SECTIONS.md (--check verifies they are current)
```

Extraction needs `poppler` and `tesseract` installed locally (for example
`brew install poppler tesseract`).

## Rules and calculator

`data/rules/<YYYY-YYYY>.json` holds the tax rules for one year of assessment (reliefs,
rates, WHT/AIT, instalments, due dates), each value cited to a PDF page with its
manifest sha256, or recorded as unconfirmed with a note on why the sources do not
settle it. A replaced PDF fails the check until someone re-reads the page.
`scripts/calc_iit.py` computes an estimate from a facts file and refuses when a rule it
needs is unconfirmed. Input, output and coverage are in
[data/rules/README.md](data/rules/README.md).

`data/forms/<YYYY-YYYY>/field_map.json` maps every cage of that year's return
(`Asmt_IIT_001`) and schedules (`Asmt_IIT_002`), and the sections of the statement of
assets and liabilities (`Asmt_IIT_003`): label, printed formula, supporting documents and a
citation to the form page ([data/forms/README.md](data/forms/README.md)).
`scripts/draft_return.py` turns a facts file into a reconciled draft return under
`private/`.

```sh
python3 scripts/check_rules.py
python3 scripts/calc_iit.py data/rules/examples/facts-2025-2026.json
```

## Checks

CI (`.github/workflows/checks.yml`) runs on every pull request:

```sh
python3 -m unittest discover -s tests
python3 scripts/check_rules.py
python3 scripts/check_field_map.py
python3 scripts/download_ird_circulars.py --verify
python3 scripts/download_ird_individual_forms.py --verify
python3 scripts/download_legislation.py --verify
python3 scripts/extract_text.py --check
python3 scripts/build_index.py --check
python3 scripts/evals.py validate
```

## Evals

`evals/cases/` holds golden cases for the three skills (`ird-lookup`, `tax-advisor`,
`tax-filing`): a user prompt, the figures and cited pages the answer must state, what it
must not say, and yes/no rubric questions. CI checks only that each case still cites
current corpus pages. Running the cases needs blind agent runs and a separate grader; see
[evals/README.md](evals/README.md) for the steps and [evals/RESULTS.md](evals/RESULTS.md)
for the latest pass rates.

## Working with an advisor agent

Read [AGENTS.md](AGENTS.md) before using this repository to answer a tax question,
perform a calculation, or extend the corpus. It defines the evidence workflow,
assessment-year discipline, escalation and privacy rules.

## License

Scripts, manifests, and notes are [MIT-licensed](LICENSE). PDFs under `data/ird/`
are official IRD and Parliament of Sri Lanka publications, reproduced for reference,
and are not covered by that license.
