# IRD individual-tax forms: official source inventory

Retrieved: 16 December 2026 (live run of `scripts/download_ird_individual_forms.py`)
Official sources: [Forms and Returns page](https://www.ird.gov.lk/en/Downloads/SitePages/Forms.aspx?menuid=1603),
[Tax Calendar page](https://www.ird.gov.lk/en/publications/SitePages/Tax%20Calendar.aspx?menuid=1405)

## Scope

Documents an **individual** may need for an income-tax return, estimate or instalment,
registration, APIT/WHT declaration, refund, clearance, or dispute. The rule set lives in
`scripts/download_ird_individual_forms.py` (`FORMS_RULES`, the `Returns of Income`/`Estimates`
section rules) and is described in `data/ird/forms/README.md`. `manifest.json` is the
source of truth; this file is a reviewed snapshot of it.

## Findings at retrieval

- The Forms page lists individual return packs for **Y/A 2021/2022 to 2025/2026**. No
  `Returns of Income - Year of Assessment 2026/2027` section is listed yet; for 2026/2027 it
  lists only the instalment declarations (SEC/2026/SA/01 and /02) and the tax credit
  schedule (STCS) under `Estimates`. Do not reuse an earlier return for 2026/2027.
- The 2025/2026 return says electronic filing is mandatory and the return is due by
  30 November 2026. The PDFs are reference copies of the official forms, not confirmation
  that a paper submission is accepted.
- The Forms page links the SET (estimated tax) forms only for 2025/2026. IRD still serves the
  2023/2024 and 2021/2022 SET forms at predictable URLs; they are kept as
  `served, not linked`. No 2022/2023 or 2024/2025 SET form, and no online-filing guide for
  2021/2022 or 2022/2023, was served at the URL patterns tried; those gaps are recorded in the
  manifest's `unavailable` lists.
- The 2025/2026 Individuals group now also holds the online-filing guide for 2025/2026
  (`Guide_to_IIT_2526_E.pdf`) and an affidavit format under section 135 (`Asmt/IT/2026_01`).
- APIT/T.10 certificates are listed for 2019/2020, 2020/2021 and 2022/2023 to 2025/2026
  (2025/2026 in original and amended form). They are issued by the employer and serve as
  evidence of APIT credits in the individual's return.
- The senior-citizen AIT refund application (RFN/WHT/02) is listed for 2023/2024 and
  2024/2025 only; no 2025/2026 version was listed.
- The tax calendar is an official PDF (`Tax_Calendar_2026_E.pdf`, calendar year 2026) on
  the Tax Calendar page; it is kept under `general/tax-calendar/` and refreshed with the forms.
- The voluntary-disclosure form (TVD) is historical: it gives a 31 March 2022 submission
  deadline and does not apply to an ordinary current filing.

## Exclusions

- Employer, withholding-agent and other preparer statements (APIT annual statement, WHT/AIT
  annual and quarterly statements) and everything else under `Other Tax Returns`.
- Company, partnership, NGO, charity, club, executor/trustee returns and their registration
  forms; VAT, VAT on financial services, SVAT, stamp duty, SSCL, ESC, NBT, surcharge tax,
  liquor, betting and gaming, casino, TVRS, CbCR, privilege card, write-off-of-default-tax
  forms, and standalone CGT returns (a gain may still be reported through the individual
  return schedules; confirm a standalone CGT return applies before using one).

## Documents held

### Y/A 2026/2027 — `return_pack_not_published`

| Document | Local path | Source |
| --- | --- | --- |
| [Declaration of Tax Amount Payable / Not Payable in Installments - [SEC/2026/SA/01]](https://www.ird.gov.lk/en/Downloads/IT_SET_2021_Doc/SEC_2026_SA_01_E.pdf) | `2026-2027/estimated-tax/SEC_2026_SA_01_E.pdf` | listed |
| [Declaration of Tax Amount Payable / Not Payable in Installments - [SEC/2026/SA/02]](https://www.ird.gov.lk/en/Downloads/IT_SET_2021_Doc/SEC_2026_SA_02_E.pdf) | `2026-2027/estimated-tax/SEC_2026_SA_02_E.pdf` | listed |
| [Statement of Tax Credit Schedule - [STCS_E_2026]](https://www.ird.gov.lk/en/Downloads/IT_SET_2021_Doc/STCS_2026_E.pdf) | `2026-2027/estimated-tax/STCS_2026_E.pdf` | listed |

### Y/A 2025/2026 — `published`

| Document | Local path | Source |
| --- | --- | --- |
| [Return of Income - [Asmt_IIT_001_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_001_2025_2026_E.pdf) | `2025-2026/return-pack/Asmt_IIT_001_2025_2026_E.pdf` | listed |
| [Schedules to Return of Income - [Asmt_IIT_002_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_002_2025_2026_E.pdf) | `2025-2026/return-pack/Asmt_IIT_002_2025_2026_E.pdf` | listed |
| [Statement of Assets and Liabilities - [Asmt_IIT_003_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_003_2025_2026_E.pdf) | `2025-2026/return-pack/Asmt_IIT_003_2025_2026_E.pdf` | listed |
| [Guide to filling the Return & Schedules - [Asmt_IIT_004_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_004_2025_2026_E.pdf) | `2025-2026/return-pack/Asmt_IIT_004_2025_2026_E.pdf` | listed |
| [Format for Affidavit under Section 135 of the IR Act -[Asmt/IT/2026_01]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IT_2026_01_E.pdf) | `2025-2026/return-pack/Asmt_IT_2026_01_E.pdf` | listed |
| [Guide to File Individual Return of Income Online](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Guide_to_IIT_2526_E.pdf) | `2025-2026/return-pack/Guide_to_IIT_2526_E.pdf` | listed |
| [Certificate of Income Tax Deductions - 2025/2026 (Amended) - A.P.I.T. /T. 10 (2026-Amended)](https://www.ird.gov.lk/en/Downloads/Forms_APIT_Doc/APIT_T10_2526_AMD_EST.pdf) | `2025-2026/employment-credit/APIT_T10_2526_AMD_EST.pdf` | listed |
| [Certificate of Income Tax Deductions - 2025/2026 - (A.P.I.T/T.10/(2026))](https://www.ird.gov.lk/en/Downloads/Forms_APIT_Doc/APIT_T10_2526_EST.pdf) | `2025-2026/employment-credit/APIT_T10_2526_EST.pdf` | listed |
| [Statement of Estimated Income Tax Payable [Set_E]](https://www.ird.gov.lk/en/Downloads/IT_SET_Doc/SET_2025_2026_E.pdf) | `2025-2026/estimated-tax/SET_2025_2026_E.pdf` | listed |
| [Instructions for completion The Statement of Estimated Tax Payable and Payment of Quarterly Instalments [SET- E 2025/2026]](https://www.ird.gov.lk/en/Downloads/IT_SET_Doc/SET_25_26_Detail_Guide_E.pdf) | `2025-2026/estimated-tax/SET_25_26_Detail_Guide_E.pdf` | listed |
| [Statement of Estimated Tax (SET) - Credit Schedule](https://www.ird.gov.lk/en/Downloads/IT_SET_Doc/SET_Schedule_25_26%28Tax_Credit%29_E.pdf) | `2025-2026/estimated-tax/SET_Schedule_25_26(Tax_Credit)_E.pdf` | listed |

### Y/A 2024/2025 — `published`

| Document | Local path | Source |
| --- | --- | --- |
| [Return of Income - [Asmt_IIT_001_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_001_2024_2025_E.pdf) | `2024-2025/return-pack/Asmt_IIT_001_2024_2025_E.pdf` | listed |
| [Schedules to Return of Income - [Asmt_IIT_002_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_002_2024_2025_E.pdf) | `2024-2025/return-pack/Asmt_IIT_002_2024_2025_E.pdf` | listed |
| [Statement of Assets and Liabilities - [Asmt_IIT_003_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_003_2024_2025_E.pdf) | `2024-2025/return-pack/Asmt_IIT_003_2024_2025_E.pdf` | listed |
| [Guide to filling the Return & Schedules - [Asmt_IIT_004_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_004_2024_2025_E.pdf) | `2024-2025/return-pack/Asmt_IIT_004_2024_2025_E.pdf` | listed |
| [Guide to File Individual Return of Income Online](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Guide_to_IIT_2425_E.pdf) | `2024-2025/return-pack/Guide_to_IIT_2425_E.pdf` | listed |
| [Certificate of Income Tax Deductions - 2024/2025 - (A.P.I.T/T.10/D(New))](https://www.ird.gov.lk/en/Downloads/Forms_APIT_Doc/APIT_T10_2425_EST.pdf) | `2024-2025/employment-credit/APIT_T10_2425_EST.pdf` | listed |
| [Application for Refund of Advance Income Tax Deducted on Interest (Senior Citizens) - 2024/2025 - RFN/WHT/02-E](https://www.ird.gov.lk/en/Downloads/Forms_Se_Refund/RFN_WHT_02_2425_E.pdf) | `2024-2025/refunds/RFN_WHT_02_2425_E.pdf` | listed |
| estimated tax statement: not served (tried 3 official URL patterns) | — | unavailable |
| estimated tax credit schedule: not served (tried 1 official URL patterns) | — | unavailable |
| estimated tax guide: not served (tried 1 official URL patterns) | — | unavailable |

### Y/A 2023/2024 — `published`

| Document | Local path | Source |
| --- | --- | --- |
| [Return of Income - [Asmt_IIT_001_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_001_2023_2024_E.pdf) | `2023-2024/return-pack/Asmt_IIT_001_2023_2024_E.pdf` | listed |
| [Schedules to Return of Income - [Asmt_IIT_002_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_002_2023_2024_E.pdf) | `2023-2024/return-pack/Asmt_IIT_002_2023_2024_E.pdf` | listed |
| [Statement of Assets and Liabilities - [Asmt_IIT_003_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_003_2023_2024_E.pdf) | `2023-2024/return-pack/Asmt_IIT_003_2023_2024_E.pdf` | listed |
| [Guide to filling the Return & Schedules - [Asmt_IIT_004_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_004_2023_2024_E.pdf) | `2023-2024/return-pack/Asmt_IIT_004_2023_2024_E.pdf` | listed |
| [Guide to File Individual Return of Income Online](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Guide_to_IIT_2324.pdf) | `2023-2024/return-pack/Guide_to_IIT_2324.pdf` | listed |
| [Certificate of Income Tax Deductions - 2023/2024 - (A.P.I.T/T.10/D(New))](https://www.ird.gov.lk/en/Downloads/Forms_APIT_Doc/APIT_T10_2324_EST.pdf) | `2023-2024/employment-credit/APIT_T10_2324_EST.pdf` | listed |
| [Statement of Estimated Income Tax Payable [SET_E] - 2023/2024 (not linked on the Forms page)](https://www.ird.gov.lk/en/Downloads/IT_SET_Doc/SET_2324_E.pdf) | `2023-2024/estimated-tax/SET_2324_E.pdf` | served, not linked |
| [Instructions for completion of the Statement of Estimated Tax Payable - 2023/2024 (not linked on the Forms page)](https://www.ird.gov.lk/en/Downloads/IT_SET_Doc/SET_23_24_Detail_Guide_E.pdf) | `2023-2024/estimated-tax/SET_23_24_Detail_Guide_E.pdf` | served, not linked |
| [Statement of Estimated Tax (SET) - Credit Schedule - 2023/2024 (not linked on the Forms page)](https://www.ird.gov.lk/en/Downloads/IT_SET_Doc/SET_Schedule_23_24%28Tax_Credit%29_E.pdf) | `2023-2024/estimated-tax/SET_Schedule_23_24(Tax_Credit)_E.pdf` | served, not linked |
| [Application for Refund of Advance Income Tax Deducted on Interest (Senior Citizens) - 2023/2024 - RFN/WHT/02 – E](https://www.ird.gov.lk/en/Downloads/Forms_Se_Refund/RFN_WHT_02_E.pdf) | `2023-2024/refunds/RFN_WHT_02_E.pdf` | listed |

### Y/A 2022/2023 — `published`

| Document | Local path | Source |
| --- | --- | --- |
| [Return of Income - [Asmt_IIT_001_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_001_2022_2023_E.pdf) | `2022-2023/return-pack/Asmt_IIT_001_2022_2023_E.pdf` | listed |
| [Schedules to Return of Income - [Asmt_IIT_002_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_002_2022_2023_E.pdf) | `2022-2023/return-pack/Asmt_IIT_002_2022_2023_E.pdf` | listed |
| [Statement of Assets and Liabilities - [Asmt_IIT_003_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_003_2022_2023_E.pdf) | `2022-2023/return-pack/Asmt_IIT_003_2022_2023_E.pdf` | listed |
| [Guide to filling the Return & Schedules - [Asmt_IIT_004_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_004_2022_2023_E.pdf) | `2022-2023/return-pack/Asmt_IIT_004_2022_2023_E.pdf` | listed |
| [Certificate of Income Tax Deductions - 2022/2023 - (A.P.I.T/T.10/D(New))](https://www.ird.gov.lk/en/Downloads/Forms_APIT_Doc/APIT_T10_2223_EST.pdf) | `2022-2023/employment-credit/APIT_T10_2223_EST.pdf` | listed |
| estimated tax statement: not served (tried 3 official URL patterns) | — | unavailable |
| estimated tax credit schedule: not served (tried 1 official URL patterns) | — | unavailable |
| estimated tax guide: not served (tried 1 official URL patterns) | — | unavailable |
| online filing guide: not served (tried 2 official URL patterns) | — | unavailable |

### Y/A 2021/2022 — `published`

| Document | Local path | Source |
| --- | --- | --- |
| [Return of Income - [Asmt_IIT_001_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_001_2021_2022_E.pdf) | `2021-2022/return-pack/Asmt_IIT_001_2021_2022_E.pdf` | listed |
| [Schedules to Return of Income - [Asmt_IIT_002_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_002_2021_2022_E.pdf) | `2021-2022/return-pack/Asmt_IIT_002_2021_2022_E.pdf` | listed |
| [Statement of Assets and Liabilities - [Asmt_IIT_003_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_003_2021_2022_E.pdf) | `2021-2022/return-pack/Asmt_IIT_003_2021_2022_E.pdf` | listed |
| [Guide to filling the Return & Schedules - [Asmt_IIT_004_E]](https://www.ird.gov.lk/en/Downloads/IT_Individuals_Doc/Asmt_IIT_004_2021_2022_E.pdf) | `2021-2022/return-pack/Asmt_IIT_004_2021_2022_E.pdf` | listed |
| [Instructions for completion of the Statement of Estimated Tax Payable - 2021/2022 (not linked on the Forms page)](https://www.ird.gov.lk/en/Downloads/IT_SET_Doc/SET_21_22_Detail_Guide_E.pdf) | `2021-2022/estimated-tax/SET_21_22_Detail_Guide_E.pdf` | served, not linked |
| [Statement of Estimated Income Tax Payable [SET_E] - 2021/2022 (not linked on the Forms page)](https://www.ird.gov.lk/en/Downloads/IT_SET_Doc/SET_21_22_E.pdf) | `2021-2022/estimated-tax/SET_21_22_E.pdf` | served, not linked |
| [Statement of Estimated Tax (SET) - Credit Schedule - 2021/2022 (not linked on the Forms page)](https://www.ird.gov.lk/en/Downloads/IT_SET_Doc/SET_Schedule_21_22%28Tax_Credit%29_E.pdf) | `2021-2022/estimated-tax/SET_Schedule_21_22(Tax_Credit)_E.pdf` | served, not linked |
| online filing guide: not served (tried 2 official URL patterns) | — | unavailable |

### Y/A 2020/2021 — `no_return_pack_listed`

| Document | Local path | Source |
| --- | --- | --- |
| [Certificate of Income Tax Deductions - 2020/2021 - (A.P.I.T/T.10/D)](https://www.ird.gov.lk/en/Downloads/Forms_APIT_Doc/APIT_T10_2021.pdf) | `2020-2021/employment-credit/APIT_T10_2021.pdf` | listed |

### Y/A 2019/2020 — `no_return_pack_listed`

| Document | Local path | Source |
| --- | --- | --- |
| [Certificate of Income Tax Deductions - 2019/2020 - (P.A.Y.E./T.10 (new))](https://www.ird.gov.lk/en/Downloads/Forms_APIT_Doc/PAYE_T10_New_1920.pdf) | `2019-2020/employment-credit/PAYE_T10_New_1920.pdf` | listed |

### Year-independent — `year_independent`

| Document | Local path | Source |
| --- | --- | --- |
| [Application For Tax Residency Certificate (TRC)](https://www.ird.gov.lk/en/Downloads/Forms_Clearances/CLR_TRC_2026_E.pdf) | `general/clearances/CLR_TRC_2026_E.pdf` | listed |
| [Application for Income Tax Clearance Certificate for Migration Allowances](https://www.ird.gov.lk/en/Downloads/Forms_Clearances/Form_App_Clearance_Certificate.pdf) | `general/clearances/Form_App_Clearance_Certificate.pdf` | listed |
| [Application Form for Tax Clearance (Outward Remittances)](https://www.ird.gov.lk/en/Downloads/Forms_Clearances/Form_App_Clearance_Outward.pdf) | `general/clearances/Form_App_Clearance_Outward.pdf` | listed |
| [Application form for an Appeal](https://www.ird.gov.lk/en/Downloads/Apl_Obj_Docs/APL_001_E.pdf) | `general/disputes/APL_001_E.pdf` | listed |
| [Application form for Administrative Review Request to Commissioner General of Inland Revenue](https://www.ird.gov.lk/en/Downloads/Apl_Obj_Docs/AR_001_E.pdf) | `general/disputes/AR_001_E.pdf` | listed |
| [Application form Objection for Tax in Default / Demanding Payment](https://www.ird.gov.lk/en/Downloads/Apl_Obj_Docs/OBJ_001_E.pdf) | `general/disputes/OBJ_001_E.pdf` | listed |
| [Primary Employment Declaration - (APIT_001_EST)](https://www.ird.gov.lk/en/Downloads/Forms_APIT_Doc/APIT_001_EST.pdf) | `general/employment/APIT_001_EST.pdf` | listed |
| [Secondary Employment Declaration - Resident - (APIT_002_EST)](https://www.ird.gov.lk/en/Downloads/Forms_APIT_Doc/APIT_002_EST.pdf) | `general/employment/APIT_002_EST.pdf` | listed |
| [Application form for Bank Information Registration for Refunds](https://www.ird.gov.lk/en/Downloads/Forms_Rfn/RFN_Bank_Infor_Reg_01_E.pdf) | `general/refunds/RFN_Bank_Infor_Reg_01_E.pdf` | listed |
| [Registration Form for Senior Citizen Refunds on Interest - RFN/WHT/01 – E](https://www.ird.gov.lk/en/Downloads/Forms_Se_Refund/RFN_WHT_01_E.pdf) | `general/refunds/RFN_WHT_01_E.pdf` | listed |
| [Application Form for Taxpayer Registration (For Individual)](https://www.ird.gov.lk/en/Downloads/TaxpayerRegistrationDocs/TPR_002_E-R2.0.pdf) | `general/registration/TPR_002_E-R2.0.pdf` | listed |
| [Application for Tax Type Registration](https://www.ird.gov.lk/en/Downloads/TaxpayerRegistrationDocs/TPR_005_E.pdf) | `general/registration/TPR_005_E.pdf` | listed |
| [Application Form for Change Taxpayer Registration Details (For Individual and Proprietorship)](https://www.ird.gov.lk/en/Downloads/TaxpayerRegistrationDocs/TPR_009_E.pdf) | `general/registration/TPR_009_E.pdf` | listed |
| [Tax Calendar 2026](https://www.ird.gov.lk/en/publications/Tax%20Calendar_Documents/Tax_Calendar_2026_E.pdf) | `general/tax-calendar/Tax_Calendar_2026_E.pdf` | listed |
| [Application for Release of Terminal Benefits](https://www.ird.gov.lk/en/Downloads/Forms_Directions/PAYE_Term_Ben_E.pdf) | `general/terminal-benefits/PAYE_Term_Ben_E.pdf` | listed |
| [Guide to Release of Terminal Benefits](https://www.ird.gov.lk/en/Downloads/Forms_Directions/PAYE_Term_Ben_Guide_E.pdf) | `general/terminal-benefits/PAYE_Term_Ben_Guide_E.pdf` | listed |
| [Tax on Voluntary Disclosure Form - Individual](https://www.ird.gov.lk/en/Downloads/Forms_TVD/TVD_IND_E.pdf) | `general/voluntary-disclosure/TVD_IND_E.pdf` | listed |
| [Declaration of Non-Taxable Status by a Resident Individual - (ISD/WHT/01-E)](https://www.ird.gov.lk/en/Downloads/Forms_WHT_AIT/ISD_WHT_01-E.pdf) | `general/withholding/ISD_WHT_01-E.pdf` | listed |
| [Declaration of Non-Taxable Status by a Resident Individual - 2026 - (ISD/WHT/02-E)](https://www.ird.gov.lk/en/Downloads/Forms_WHT_AIT/ISD_WHT_02_2026_E.pdf) | `general/withholding/ISD_WHT_02_2026_E.pdf` | listed |
| [Form for Declaration by Senior Citizens to the Financial Institutions](https://www.ird.gov.lk/en/publications/Unit%20Profiles_Tax%20Payer%20Service%20Unit/WHT_Senior_Citizens_Deaclaration_E.pdf) | `general/withholding/WHT_Senior_Citizens_Deaclaration_E.pdf` | listed |
