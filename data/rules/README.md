# Rules and calculator

Structured, cited rules for Sri Lanka individual income tax, one file per year of
assessment, and a deterministic calculator that applies them. This is an estimate
tool, not a binding opinion; [AGENTS.md](../../AGENTS.md) still governs its use.

- `data/rules/<YYYY-YYYY>.json`: rules for one year of assessment.
- `scripts/check_rules.py`: validates every rules file against the corpus (CI runs it).
- `scripts/calc_iit.py`: computes tax from a facts file.
- `scripts/draft_return.py`: turns the same facts into a cage-by-cage draft return.
- `examples/facts-2025-2026.json`: placeholder facts (round numbers, no real taxpayer).

```sh
python3 scripts/check_rules.py
python3 scripts/calc_iit.py data/rules/examples/facts-2025-2026.json
```

## Rules file

```json
{
  "schema_version": 1,
  "assessment_year": "2025/2026",
  "currency": "LKR",
  "rules": {
    "personal_relief": {
      "status": "confirmed",
      "description": "Personal relief for the year ...",
      "value": "1800000",
      "citations": [{
        "document": "data/ird/forms/individual/2025-2026/return-pack/Asmt_IIT_004_2025_2026_E.pdf",
        "page": 29,
        "sha256": "<manifest sha256 of the PDF when the page was reviewed>",
        "source_url": "<manifest source URL>",
        "quote": "Rs. 1,800,000 for the year of assessment up to the aggregate assessable income"
      }]
    },
    "rounding_mode": {
      "status": "unconfirmed",
      "description": "How an amount with a fraction of a cent is rounded.",
      "value": null,
      "note": "Which document would settle it."
    }
  }
}
```

- Money and rates are decimal strings (`"0.06"`, `"1800000"`), never floats.
- `confirmed`: `value` is set and at least one citation backs it. Each figure was read
  on the rendered PDF page, not only in the text sidecar.
- `unconfirmed`: `value` is `null` and `note` names the document that would settle it.
  A rule the corpus does not cover is recorded this way, never filled from memory.
- `note` may also explain how a confirmed value was derived (for example from worked
  examples).
- `ocr_mismatch: true` on a citation allows a quote that the OCR sidecar garbles, but
  only on an OCR page.

`check_rules.py` fails when a confirmed rule lacks a citation, a cited document is not
a downloaded manifest entry, the page does not exist, the quote is over 15 words or not
on that page of the sidecar, the source URL differs from the manifest, or the sha256 in
the citation, the manifest and the file on disk disagree. A replaced PDF therefore
fails the check until someone re-reads the page and updates the citation.

### Coverage

Rules cite the enacted Acts (Inland Revenue Act, No. 24 of 2017 read with each amending
Act from its date of operation) beside the IRD guides and circulars that apply them.

2025/2026 has a full return pack, so most rules are confirmed. Still unconfirmed, each
with a note on why the Act does not settle it: `rounding_mode` (no rounding provision),
`special_rate_relief_allocation` and `qualifying_payments_against_investment_asset_gains`
(the Act does not say which part of taxable income deductions reduce when parts are taxed
at flat rates). Where the Act and a guide read differently (the approved-charity limit),
the rule follows the Act and its note records the guide's reading.

Act No. 11 of 2026 (certified 3 June 2026) changed several rules for 2025/2026 with
backdated effect; each is a rule citing the Act's text and its s.1(3) date of operation:
motor-vehicle gains, life insurance receipts, residence (Investor Category Residence Visa,
employment abroad, ship crew), no AIT on deposit interest under a self-declaration, the
approved-charity definition, no return for APIT employees with interest up to Rs. 5,000,
the salary-arrears credit (its "C" stays unconfirmed, so the calculator refuses arrears),
acceptance of a return declaring 120% of the preceding year's tax, and gem-auction proceeds.
The senior citizens' quarterly AIT refund caps follow Act No. 2 of 2025 (Rs. 45,000 a
quarter, Rs. 180,000 a year) over circular SEC/2023/E/06 (Rs. 25,000, left standing by
SEC/2023/E/06-1); the rule records the date Act No. 11 of 2026 s.27 replaced that proviso
(3 June 2026). That no quarterly claim is open for 2025/2026 from then is a reading, stated
as such; for 2026/2027 the route is unavailable.

2026/2027 has no published return pack, so its rules cite the enacted Acts as amended for
that year (and IRD circulars), never the 2025/2026 forms. The file carries
`estimate_basis`, and the calculator labels its output `status: "estimate"` with that text
as the first warning; there is no draft return for the year. Still unconfirmed:
`money_precision`, `rounding_mode`, `relief_allocation` and
`foreign_remitted_income_band_order` (the Act caps remitted foreign income at 15% but does
not order the bands), `foreign_tax_credit` (the Act settles only the s.81(1)(b) average-rate cap, not the
attribution the 2025/2026 guide's method uses), `non_resident_citizen_interest`, the WHT rates on lottery
winnings and a non-resident's interest, and the 2025/2026 unconfirmed rules.

## Calculator input (facts file)

```json
{
  "assessment_year": "2025/2026",
  "residency": "resident",
  "citizen": true,
  "senior_citizen": false,
  "income": {
    "employment": [{"label": "primary employer", "amount": "6000000", "tax_withheld": "700000"}],
    "business":   [{"label": "overseas consulting", "amount": "2000000",
                    "source": "foreign_remitted", "foreign_tax_paid": "100000"}],
    "interest":   [{"amount": "1000000", "tax_withheld": "100000"}],
    "rent":       [{"amount": "1200000", "tax_withheld": "0", "claim_rent_relief": true}],
    "other":      [],
    "dividends":  [{"amount": "100000", "tax_withheld": "15000"}],
    "lottery_winnings": [],
    "investment_asset_gains": [{"amount": "0", "tax_withheld": "0"}],
    "terminal_benefits": [{"amount": "0", "tax_withheld": "0"}],
    "exempt":     [{"label": "foreign currency account interest", "amount": "50000"}]
  },
  "reliefs": {"solar_panel_unrelieved_cost": "0"},
  "qualifying_payments": {"approved_charity": "100000", "government_donation": "0", "samurdhi_shop": "0"},
  "instalments_paid": ["100000", "100000", "100000", "100000"],
  "next_year": {"expected_apit": "700000", "expected_ait_wht": "100000", "expected_foreign_tax_credit": "100000"},
  "disputed_facts": []
}
```

- Required: `assessment_year`, `residency` (`resident` or `non_resident`). Everything
  else is optional; unknown fields are rejected.
- Amounts are strings or integers in rupees (cents allowed); floats are rejected.
- Each income item: `amount` (required), `label`, `tax_withheld` (APIT for employment,
  AIT/WHT for the rest, final WHT for dividends and lottery winnings, tax paid for
  gains and terminal benefits), `source` (`local`, `foreign_remitted` for income
  received in foreign currency through a licensed bank, or `foreign_not_remitted`, taxed
  at the ordinary rates without the 15% cap),
  `foreign_tax_paid` (foreign items only), `claim_rent_relief` (rent only; set `false`
  when actual expenses are claimed and give the net amount).
- Give amounts net of exempt amounts and allowable expenses; list exempt amounts under
  `exempt` (reported in Cage 210 only).
- Form placement (optional; the calculator validates them but they do not change the tax;
  `scripts/draft_return.py` uses them to place figures on the return):
  - `employment_type`: `primary` or `secondary` on `employment` and `terminal_benefits` items
    (Schedule 1 rows A/B, APIT in Cage 903 or 904). Without it the first employment is
    taken as primary.
  - `remitted_amount`: on `foreign_remitted` items, the amount remitted through a licensed
    bank in the year (Schedule 4 Cage 406, return Cage 210A).
  - `category`: on `exempt` items, `employment`, `business`, `investment` or `other`
    (Cages 115, 216, 317, 407). Without it on every exempt item only Cage 210 is filled.
- `self_declaration`: `true` on an interest item when no AIT was deducted because the
  taxpayer gave the bank a self-declaration (s.84(3)(f)); the calculator warns if the year
  shows taxable income.
- `salary_arrears`: on an employment item, the part that is arrears of salary for an
  earlier year (s.96A credit); always refused, since the credit needs earlier years' tax.
- `realised_on`: on an `investment_asset_gains` item, the realisation date (`YYYY-MM-DD`);
  required in a year whose gain rate changes (2026/2027).
- `investment_asset_gains`: taxable gains after the exemptions in Annexure 2.
- `terminal_benefits`: only those in Annexure 5 (concessionary rates); others go in
  `employment`.
- `solar_panel_unrelieved_cost`: solar-panel expenditure (or loan repayments) not yet
  relieved in earlier years.
- `next_year`: expected APIT, AIT/WHT and foreign tax credit for the following year,
  used for its quarterly instalments; zero when absent.
- `disputed_facts`: free-text facts the taxpayer and IRD may disagree on; each becomes
  a warning.
- `special_rate_business` (45% income) is accepted as a type but always refused.

## Calculator output

All money is a string with two decimals.

| Key | Meaning |
| --- | --- |
| `status` | `computed`, or `estimate` when the rules file has `estimate_basis` (a year without a published return pack) |
| `period`, `currency`, `residency`, `citizen`, `senior_citizen` | Echo of the year and status |
| `income[]` | Each item with `assessable` amount and `in_scope` |
| `assessable_income` | By category (`employment`, `business`, `investment`, `other`) and `total` |
| `reliefs` | `claimed`, `deducted` (rent, solar, personal), `unused` |
| `qualifying_payments` | `deducted`, `unused`, `government_donation_carried_forward` |
| `taxable_income` | `total`, `local`, `foreign_remitted`, `investment_asset_gains`, `terminal_benefits` |
| `tax` | Terminal benefits, investment-asset gains, balance taxable income (local and foreign bands with rate and tax), unpaid final WHT, `total` |
| `credits` | `foreign_tax_credit` (per item), `apit`, `ait_wht` (by type), terminal and gains tax paid, `instalments`, `total` |
| `balance_payable`, `refund_claimable` | One of them is zero |
| `return_cages` | Amounts for Asmt_IIT_001 cages 10-210 |
| `next_year_instalments` | Following year's quarterly instalments (`status` `computed`, with `A_gross_tax` and the special components in `A_includes`, or `not_computed` with `reason` and `rule`) |
| `due_dates` | Instalment, final-payment and return due dates for the year |
| `warnings` | Cases AGENTS.md sends to a professional (foreign income, non-residence, disputed facts), rounding, assumptions that change the result |
| `notes`, `assumptions` | Information that does not change the result |
| `trace[]` | Every rule used: `rule`, `value`, `citations`, `used_for` |

Method, in order: assessable income by source; reliefs (rent 25%, solar, personal)
then qualifying payments (Samurdhi shop; approved charity capped at Rs. 75,000 and at
one-third of taxable income after the donation, with a warning when the return guide's
one-fourth-of-assessable-income reading differs; Government donations), set against local income (with foreign income not remitted)
first and then remitted foreign income, never against terminal benefits; progressive
rates on local taxable income, remitted foreign income placed above
it at the lower of the band rate and 15%; investment-asset gains at the year's rate (by
realisation date where it changes); terminal
benefits on the concessionary bands; unpaid final WHT; credits (foreign tax credit
limited to the Sri Lankan tax on that income in the bands and, per source, to the
average rate of Sri Lankan tax applied to it (s.81(1)(b); a warning names both when they differ), APIT, AIT/WHT, tax paid, instalments).
Rounding: exact decimals, rounded half-up to the cent at output, with a warning when a
figure changed (the corpus states no rounding rule).

## Refusal

- Exit 0: result on stdout (or `--output`).
- Exit 1: invalid input, no rules file for the year, or a rules file that fails the check.
- Exit 2: a rule the computation needs is unconfirmed. Stderr carries
  `{"error": {"kind": "rule_unconfirmed", "rule": "...", "message": "...", "note": "..."}}`.

The calculator refuses rather than guesses: for example remitted foreign income in
2026/2027 (relief order and band order unsettled), salary arrears, special-rate income, qualifying payments
exceeding other income when there are investment-asset gains. It exits 1
("not implemented") for a non-resident who is not a citizen (which payments were final
withholding payments is a question of fact) and for a foreign tax credit on foreign
income not remitted.

## Draft return

```sh
python3 scripts/draft_return.py private/2025-2026/facts.json
```

Runs the calculator, then fills the cages of `Asmt_IIT_001` and every schedule of
`Asmt_IIT_002` the facts touch, using the field map in
[data/forms/](../forms/README.md): leaf figures from the facts or the calculator, totals from
the formulas printed on the form. It fails (exit 3) unless every cage the calculator reports in
`return_cages` matches and every printed formula holds. `instalments_paid` as a list fills
Cages 927-931 in order (1st-4th instalment, final payment); a single total fills Cage 932.

Writes `draft.json` and `draft.md` to `private/<YYYY-YYYY>/` (or `--out-dir`) and refuses a
path git would track. The draft lists each cage with its label, value, the input or formula
that produced it and the form page; cages it could not fill and why; the supporting
documents to collect; due dates, next year's instalments, and the calculator's warnings,
notes and assumptions.

Exit codes: 0 written; 1 invalid input, no field map for the year, or a refused path; 2 the
calculator needs an unconfirmed rule (same stderr as the calculator); 3 does not reconcile.
