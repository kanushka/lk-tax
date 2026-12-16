# Sri Lanka IRD forms

Individual income-tax forms, kept apart from the circulars. Every file comes from
ird.gov.lk and is recorded in `individual/manifest.json` with its source URL, SHA-256
and the page section it was listed under.

```sh
python3 scripts/download_ird_individual_forms.py            # refresh from the official pages
python3 scripts/download_ird_individual_forms.py --verify   # check files against the manifest
python3 scripts/download_ird_individual_forms.py --dry-run  # list what the pages offer; write nothing
```

## How documents are found

The collector reads the official [Forms page](https://www.ird.gov.lk/en/Downloads/SitePages/Forms.aspx?menuid=1603)
and the [Tax Calendar page](https://www.ird.gov.lk/en/publications/SitePages/Tax%20Calendar.aspx?menuid=1405);
there is no hard-coded URL list.

- **Return packs**: every `Returns of Income - Year of Assessment YYYY/YYYY` section, group
  `Individuals` (return, schedules, assets and liabilities, completion guide, online-filing
  guide, affidavit format). A new year is picked up the week IRD lists it.
- **Estimates**: `Estimates` groups naming a year of assessment (SET forms, instalment
  declarations); VAT on financial services is excluded.
- **Year-independent forms**: an allow-list of groups under `Forms` (`FORMS_RULES` in the
  script): individual registration, APIT employee declarations, WHT/AIT non-taxable
  declarations, refunds, senior-citizen refunds, migration/outward-remittance clearance,
  tax residency certificate, terminal benefits, administrative review/objection/appeal,
  and the individual voluntary-disclosure form. A form in these groups that names a year
  (APIT/T.10 certificates, senior-citizen refund applications) goes under that year.
- **Excluded**: company, partnership, NGO and other entity returns and registrations;
  employer, withholding-agent and other "Other Tax Returns" statements; VAT, SVAT, stamp
  duty, liquor, betting and TVRS forms.
- **Unlinked prior-year documents**: for each year with a listed return pack, the collector
  also tries the predictable official URLs of the SET statement, its credit schedule and
  guide, and the online-filing guide when the page lists none. A served file is kept with
  `"source": "url_pattern"`; a miss is recorded under the year's `unavailable` list.

The run fails (non-zero exit) when any download fails, when the Forms page yields no
individual return pack or no year-independent forms, or when the Tax Calendar page yields
no calendar PDF.

## Layout

```
individual/
  <YYYY-YYYY>/return-pack/        return, schedules, assets statement, guides, affidavit
  <YYYY-YYYY>/estimated-tax/      SET statement, credit schedule, guide, instalment declarations
  <YYYY-YYYY>/employment-credit/  APIT/T.10 certificate for that year
  <YYYY-YYYY>/refunds/            year-bound senior-citizen refund application
  general/<category>/             year-independent forms and the tax calendar
  <category>/superseded/          earlier copies of a file IRD replaced at the same URL
```

Each manifest entry has a `status`: `published` (return pack listed), `return_pack_not_published`
(the year after the latest pack; its directory carries a `README.md` pending marker that the
collector removes once IRD lists the pack), `no_return_pack_listed` (only other year-bound
forms, e.g. old T.10 certificates), or `year_independent` (`general/`).

## History is never deleted

- A document that disappears from the page stays in the manifest and on disk with
  `listed_on_source_page: false` and `missing_since_utc`.
- When the bytes at a URL change, the previous file moves to `superseded/` and is listed
  under the document's `superseded` key with its checksum and date; both copies get text
  sidecars and appear in `data/ird/INDEX.md`.
