# Adding foreign income (Y/A 2025/2026)

Cross-border treatment is a matter AGENTS.md sends to a qualified Sri Lankan tax
professional or IRD; the draft carries that warning.

## Residence first

Ask before treating anyone as resident (rules `residence_*` in `data/rules/2025-2026.json`):

- An Investor Category Residence Visa holder is not resident
  [Inland_Revenue_Amendment_Act_No_11_of_2026 p.10 "if the individual holds an Investor Category Residence Visa issued by"].
- Leaving for employment abroad under a contract of a year or more with an unassociated
  employer makes the individual non-resident from the first day of that year of assessment
  [Inland_Revenue_Amendment_Act_No_11_of_2026 p.11 "leaves Sri Lanka for an employment under"].

Both apply from 1 April 2025; set `residency` accordingly.

## Schedules and cages

- A resident declares worldwide income [Asmt_IIT_004_2025_2026_E p.3 "wherever the source arises"],
  each in its own schedule (Cage 104, Cage 203, Cage 303 or Cage 402).
- Foreign-source income remitted through a licensed bank in foreign currency is taxable from
  1 April 2025 [Asmt_IIT_004_2025_2026_E p.10 "Sri Lanka through a licenses bank in foreign currency is liable to"]
  at progressive rates capped at 15%
  [Asmt_IIT_004_2025_2026_E p.23 "The tax applicable to such income is subject to a maximum"]:
  Cage 809B.1 and Cage 809B.3.
- Schedule 4 summary: gain or profit by category in Cage 405.e, remitted amounts in
  Cage 406.e, carried to Cage 210A [Asmt_IIT_004_2025_2026_E p.15 "Enter amount in 406 e into cage 210A of the return"].
- Foreign tax credit in Cage 901, limited to the Sri Lankan tax on that income
  [Asmt_IIT_004_2025_2026_E p.24 "The credit claimed cannot exceed the amount of Sri Lankan"].
  The Act also caps the credit from each foreign source at the year's average rate of Sri
  Lankan tax applied to that income
  [Inland_Revenue_Act_No_24_of_2017 p.88 "shall not exceed the average rate of Sri Lankan income tax"]:
  the tax before any foreign tax credit as a share of taxable income
  [Inland_Revenue_Act_No_24_of_2017 p.89 "without any deduction for any foreign tax credit)"]. With
  little local income this cap is lower than the guide's figure. The draft takes the lower and
  warns with both; the taxpayer confirms with IRD or a professional before claiming more.
  With APIT, AIT/WHT or other credits as well, the Act leaves open whether they lower that
  average rate; the draft does not lower it and warns, so confirm with IRD.

## Collect

- Foreign tax certificates or assessments [Asmt_IIT_004_2025_2026_E p.24 "Taxpayers should retain supporting documents, such as foreign tax certificates"].
- Bank inward-remittance advices or foreign currency account statements for each remittance.
- For foreign employment, the APIT deducted under Tax Table 8
  [Asmt_IIT_004_2025_2026_E p.49 "APIT on foreign employment income is deductible as per Tax Table"].

## Mistakes the guide warns about

- Setting an excess foreign tax credit against other tax or expecting a refund
  [Asmt_IIT_004_2025_2026_E p.41 "It cannot be set off against any"],
  [Asmt_IIT_004_2025_2026_E p.24 "Any excess foreign tax paid cannot be refunded or carried"].
- Claiming VAT or other indirect taxes as foreign tax
  [Asmt_IIT_004_2025_2026_E p.24 "indirect taxes such as VAT or similar levies do not qualify."].
- Income not remitted through a bank is still taxable for a resident, at the ordinary rates
  without the 15% cap; the calculator refuses a foreign tax credit on it.
