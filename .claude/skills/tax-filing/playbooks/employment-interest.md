# Employment and interest (Y/A 2025/2026)

## Schedules and cages

- Schedule 1: one row per employer, type A for the primary employment and B for each
  secondary one [Asmt_IIT_004_2025_2026_E p.11 "Separate lines have been allocated to declare primary employment income"].
  Remuneration in Cage 104, total in Cage 105, then Cage 111 to Cage 10. Amounts are those
  received in the year [Asmt_IIT_004_2025_2026_E p.10 "report the following amounts on a cash"].
- Schedule 3: one row per deposit, gross interest in Cage 303; Cage 315 goes to Cage 30.
- Schedule 7A: AIT on interest, one row per certificate (Cage 706), claimed in Cage 710 and
  credited in Cage 908 [Asmt_IIT_004_2025_2026_E p.19 "Enter Total of Cage 706 - total of AIT/WHT deducted by WHT"].
- Schedule 9: APIT of the primary employer in Cage 903A [Asmt_IIT_004_2025_2026_E p.25 "Enter APIT deductions made by Primary Employer on Remunerations in"],
  each secondary employer separately in Cage 904A [Asmt_IIT_004_2025_2026_E p.25 "Enter APIT deductions made by each second employer on Remunerations"].
- Return: personal relief in Cage 80 [Asmt_IIT_004_2025_2026_E p.29 "Rs. 1,800,000 for the year of assessment up to the aggregate assessable income"];
  tax at progressive rates in Cage 809A.3, then Cage 150.
- Worked example: Ms Yohani, salary and interest [Asmt_IIT_004_2025_2026_E p.39 "She paid Rs.74,400 as APIT."].

## Collect

- APIT T.10 certificate from every employer.
- AIT certificate and interest statement from every bank; AIT on interest is 10%
  [Asmt_IIT_004_2025_2026_E p.35 "(f) Interest of discount paid 10%"].

## Mistakes the guide warns about

- Only employment and interest: the portal's simplified return is available
  [Asmt_IIT_004_2025_2026_E p.2 "Electronic fillers who have only employment and interest income"].
- Pre-filled employment and interest figures are the taxpayer's responsibility to check
  [Asmt_IIT_004_2025_2026_E p.10 "taxpayers are responsible for verifying the accuracy of the pre"].
- Interest on a foreign currency account is exempt: declare it in Cage 317, not Cage 303
  [Asmt_IIT_004_2025_2026_E p.33 "to his credit in foreign currency in any foreign currency account"].
- Leave unused cages empty rather than writing "not applicable" in them
  [Asmt_IIT_004_2025_2026_E p.3 "nothing should be typed in words such as"].

## Changes by Act No. 11 of 2026 that apply to 2025/2026

- No AIT on deposit interest for a resident with no taxable income for the year who gives the
  bank a self-declaration [Inland_Revenue_Amendment_Act_No_11_of_2026 p.14 "provides a self-declaration"];
  record `self_declaration: true` on that interest. The calculator warns when the year shows
  taxable income: a false or misleading declaration carries a penalty of up to Rs. 200,000
  [Inland_Revenue_Amendment_Act_No_11_of_2026 p.33 "of subsection (3) of section 84, with false or misleading"].
- No return is required when the tax relates only to employment income with APIT deducted,
  no tax is payable on assessment
  [Inland_Revenue_Amendment_Act_No_45_of_2022 p.14 "no tax shall be payable under paragraph (b) or (c) of subsection (2)"]
  and interest is not more than Rs. 5,000 for the year
  [Inland_Revenue_Amendment_Act_No_11_of_2026 p.19 "five thousand rupees."]; the calculator notes
  it only when the balance payable is nil. When a balance is payable it says the exemption should
  not be relied on: file and pay by the due dates. A refund is still claimed only through a return.
- Arrears of salary for an earlier year from the same employment earn a tax credit
  [Inland_Revenue_Amendment_Act_No_11_of_2026 p.21 "A=B–C"]; record `salary_arrears` on that
  employment. The calculator refuses: the credit needs the earlier years' tax, so escalate.
- Life insurance received on death, maturity or surrender is excluded from assessable income
  [Inland_Revenue_Amendment_Act_No_11_of_2026 p.7 "life insurance policy, whether as the policy"];
  record it in `exempt[]` with `category: investment`, which the draft places in Cage 317
  [Asmt_IIT_004_2025_2026_E p.14 "Cage 317 (Exempt / Excluded"]. Annuities, pensions and amounts that
  are employment or business income stay taxable
  [Inland_Revenue_Amendment_Act_No_11_of_2026 p.8 "any annuity, or any pension,"]. A large surrender
  payment goes to IRD or a qualified tax professional (rule `life_insurance_receipts_excluded`).
