# Sri Lanka Individual Income Tax Helper

**Drafts your Sri Lanka income tax return, with sources, for you to check and file
yourself.**

It is for individuals, especially those with more than one income: salary, bank interest,
rent, dividends or foreign income. You answer questions in an AI agent such as Claude Code.
It works out the tax, drafts the return, and shows the official page behind each rule it uses.

It does not file anything for you. You check the draft, then file it through the Inland
Revenue Department (IRD) e-Services portal.

> **Disclaimer:** Not legal or tax advice, and not affiliated with or endorsed by the
> IRD. Documents are copies of public IRD and Parliament publications; always confirm
> against [ird.gov.lk](https://www.ird.gov.lk) before relying on them.

## Quick start

1. Download or clone this repository.
2. Open the folder in an AI agent that reads `.claude/skills/`, for example Claude Code. The
   computer also needs Python 3.
3. Ask in plain language, and name the tax year (year of assessment).

To prepare a return:

> Prepare my 2025/2026 return. I have a salary from two employers, rent, fixed-deposit
> interest and some dividends.

To ask a question:

> I'm a resident with a salary, rent and fixed-deposit interest for 2025/2026. What do I
> declare, and roughly how much tax is left to pay after APIT and AIT?

APIT is tax your employer already deducted from your salary. AIT is tax already deducted from
income such as bank interest.

> **Before you type your figures:** files the agent saves stay on your machine, but anything
> you type in the chat, and any file the agent reads, is sent to the company that runs the
> AI model (for example Anthropic, for Claude Code). See [Privacy](#privacy).

## What you get

- **A draft return**, box by box, with its schedules.
- **A checklist** of the documents to collect, and a list of the boxes it could not fill.
- **Deadlines**, and the points that need a tax professional.
- **Answers to questions** about what to declare, which form to use and when to pay.
- **Sources**: the document, page and official link behind the rules.

| Year of assessment | Tax estimate | Draft return |
| --- | --- | --- |
| 2025/2026 | Yes | Yes |
| 2026/2027 | Yes, as an estimate only | No: IRD has not published the return form yet |

The 2025/2026 return was due on 30 November 2026, so filing it now is late.

For other years it can look up the documents it holds, but it does not calculate tax or
draft a return.

## Privacy

- **On your machine:** your answers and drafts are saved in the `private/` folder. Git
  ignores that folder, so a normal commit does not include it.
- **Sent to the AI provider:** anything you type in the chat, and any file the agent reads,
  including files in `private/`. How long it is kept and how it is used depends on that
  provider's terms and your settings there.
- **Leave out** your TIN, NIC or passport number, bank account, passwords, name, address and
  employer names. The agent needs only the year, your residency, and the types and amounts of
  income, tax paid and reliefs.
- **This repository is public.** If you contribute, never commit personal tax data. The full
  rules are in [AGENTS.md](AGENTS.md).

## When to see a professional

Ask a qualified Sri Lankan tax professional or IRD about:

- foreign or cross-border income, or living outside Sri Lanka;
- facts or a legal reading that you and IRD may see differently;
- late filing, penalties or enforcement;
- a large or unusual transaction;
- anything the tool says the sources do not settle.

This is not a substitute for a current legal determination or professional advice.

## Known limits

The calculator stops instead of guessing when a rule is unconfirmed or a case is not built:

- both years: salary arrears from earlier years, income taxed at the special 45% rate, and
  qualifying payments that exceed ordinary income when there are gains on investment assets;
- both years: a foreign tax credit on foreign income that was not remitted to Sri Lanka;
- 2026/2027: foreign income remitted to Sri Lanka, the foreign tax credit, and interest of a
  non-resident citizen.

For 2025/2026 the foreign tax credit is the lower of the limits in the Act and the return
guide, with a warning when they differ; confirm it with IRD. The draft leaves losses,
partnership and trust income, turnover, and assets and liabilities for you to fill.

## For contributors and developers

Everything below is technical. You do not need it to use the tool.

Read [AGENTS.md](AGENTS.md) before using this repository to answer a tax question,
perform a calculation, or extend the corpus. It defines the evidence workflow,
assessment-year discipline, escalation and privacy rules.

### How it works

The repository holds the Inland Revenue Act and its amending Acts, official IRD circulars
and individual forms, cited rules for each year, and a calculator that applies them. Three
skills use them:

- `tax-filing` interviews the taxpayer about one year, then drafts the return cage by cage.
- `tax-advisor` answers questions about filing, paying or amending through the IRD
  e-Services portal.
- `ird-lookup` finds the evidence behind an answer: the Act as amended for that year, then
  circulars and forms, each figure confirmed on the PDF page.

Tax figures come from the calculator. The draft generator checks them against the totals
printed on the form. 2026/2027 estimates rest on the enacted Acts and IRD circulars. To run
the scripts from the repository root:

```sh
python3 scripts/calc_iit.py data/rules/examples/facts-2025-2026.json      # estimate
python3 scripts/draft_return.py data/rules/examples/facts-2025-2026.json  # draft in private/2025-2026/
```

### Source collections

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

### Current coverage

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

### Refreshing collections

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

### Text sidecars and index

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

### Rules and calculator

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

### Checks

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

### Evals

`evals/cases/` holds golden cases for the three skills (`ird-lookup`, `tax-advisor`,
`tax-filing`): a user prompt, the figures and cited pages the answer must state, what it
must not say, and yes/no rubric questions. CI checks only that each case still cites
current corpus pages. Running the cases needs blind agent runs and a separate grader; see
[evals/README.md](evals/README.md) for the steps and [evals/RESULTS.md](evals/RESULTS.md)
for the latest pass rates.

## License

Scripts, manifests, and notes are [MIT-licensed](LICENSE). PDFs under `data/ird/`
are official IRD and Parliament of Sri Lanka publications, reproduced for reference,
and are not covered by that license.
