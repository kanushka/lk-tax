---
name: tax-filing
description: Use when an individual wants their own Sri Lanka income tax return prepared for one year of assessment - an intake of every income, tax withheld, relief and payment, then a cage-by-cage draft with a document checklist and deadlines, especially with more than one income.
---

# Tax filing

Interview one taxpayer about one year of assessment, write their facts, run the calculator
and the draft generator, and present the draft return. The scripts do the tax arithmetic;
every figure you state comes from `draft.json`, and changing a figure means changing the
facts and running again. Evidence rules, escalation and privacy are in
[AGENTS.md](../../../AGENTS.md); questions about a rule go to `tax-advisor`, finding a
source goes to `ird-lookup`.

## Steps

1. **Year.** Ask for the year of assessment. A draft needs a form field map,
   `data/forms/<YYYY-YYYY>/field_map.json` (today: 2025/2026). For another year say that its
   return pack is not mapped and hand over to `tax-advisor`. For 2026/2027 IRD has not
   published the pack: `tax-advisor` gives an estimate through `scripts/calc_iit.py`, with no
   draft return.
2. **Intake.** Ask topic by topic, in this order, and record each answer in the facts shape
   of [data/rules/README.md](../../../data/rules/README.md) (calculator input). Ask for
   amounts as on the certificate or statement; when the taxpayer is unsure, record the
   question and keep going.

   | Topic | Ask | Facts |
   | --- | --- | --- |
   | Status | Resident in Sri Lanka for the year? Holds an Investor Category Residence Visa? Left for a job abroad under a contract of a year or more? Citizen? 60 or over during the year? | `residency`, `citizen`, `senior_citizen` |
   | Employment | Each employer: remuneration incl. benefits, APIT on the T.10, primary or secondary, foreign employer paid in foreign currency through a Sri Lankan bank? Arrears of salary for an earlier year? | `income.employment[]`, `employment_type`, `source`, `remitted_amount`, `salary_arrears` |
   | Terminal benefits | Gratuity, commuted pension, ETF/provident fund, compensation; tax deducted (T-13) | `income.terminal_benefits[]` or, outside Annexure 5, `employment` |
   | Interest | Each deposit or bond: gross interest, AIT deducted, self-declaration given to the bank so no AIT was deducted; foreign currency account interest is exempt | `income.interest[]`, `self_declaration`, `exempt[]` with `category: investment` |
   | Rent | Gross rent, WHT deducted, rent relief or actual expenses | `income.rent[]`, `claim_rent_relief` |
   | Dividends, lottery | Amount and final WHT deducted | `income.dividends[]`, `income.lottery_winnings[]` |
   | Business | Each business: net gains and profits; partnership or trust share | `income.business[]` |
   | Foreign income | Kind, amount, remitted through a licensed bank in foreign currency or not, foreign tax paid | `source`, `remitted_amount`, `foreign_tax_paid` |
   | Gains | Each investment asset realised: gain after Annexure 2 exemptions, tax paid | `income.investment_asset_gains[]` |
   | Other income, exempt amounts | Anything else received; life insurance on death, maturity or surrender; gain on selling a motor vehicle; exempt amounts and their schedule | `income.other[]`, `income.exempt[]` with `category` (life insurance `investment`, motor vehicle `other`) |
   | Reliefs, payments | Solar panels (unrelieved cost); approved charity (declared by the Minister, and caring for the sick or needy or, from 1 April 2025, a registered healthcare social service organisation); Government donation; Samurdhi shop | `reliefs`, `qualifying_payments` |
   | Payments | Each instalment and the final payment, in order | `instalments_paid` (list) |
   | Next year | Expected APIT, AIT/WHT and foreign tax credit | `next_year` |
   | Doubts | Anything the taxpayer and IRD may see differently | `disputed_facts` |

   Done when every topic has an answer or a recorded "none".
3. **Facts.** Write `private/<YYYY-YYYY>/facts.json` (git-ignored). Labels stay generic
   ("primary employer", "fixed deposit 1"); names, TINs, account numbers and addresses stay
   out (`tax-advisor`, Sensitive data). Read the facts back as a short list and get the
   taxpayer's yes. When the facts came from the intake questions, end that reply with the
   list and wait for the yes before step 4; correct the facts and read them back again if
   they change anything. Only when the taxpayer gave every topic in their own request and
   asked for the draft may you draft at once, with the facts list at the top to confirm.
4. **Draft.** Run `python3 scripts/draft_return.py private/<YYYY-YYYY>/facts.json` and act
   on the exit code:
   - 0: read `private/<YYYY-YYYY>/draft.md` and `draft.json`.
   - 2: the calculator needs a rule the corpus has not confirmed. Tell the taxpayer the
     evidence does not settle this: name the rule and its `note` from stderr, give no
     figure for it, and send that point to a qualified Sri Lankan tax professional or IRD.
   - 1: fix the facts when the message names a field; when it says "not implemented", the
     case is outside the calculator: say so and escalate.
   - 3: the draft failed reconciliation. Report the problems as a defect; leave the
     figures uncomputed.
5. **Playbooks.** Load every playbook whose combination the facts contain:
   - employment and interest: [playbooks/employment-interest.md](playbooks/employment-interest.md)
   - rent: [playbooks/rent.md](playbooks/rent.md)
   - foreign income: [playbooks/foreign-income.md](playbooks/foreign-income.md)
   - dividends: [playbooks/dividends.md](playbooks/dividends.md)
   - gain on an investment asset: [playbooks/investment-asset-gains.md](playbooks/investment-asset-gains.md)
   - senior citizen with interest: [playbooks/senior-citizen-interest.md](playbooks/senior-citizen-interest.md)
6. **Present**, in this order:
   1. Result: Cages 50, 120, 170, 180 and 190 or 200 with their labels, and the schedules to
      tick in Part E.
   2. Cage by cage per schedule: cage, label, value, where it came from, form page (from
      `draft.md`). Cite the form PDF path, page and the manifest source URL in `draft.json`.
   3. Documents to collect (`documents`), each with the cages it supports.
   4. Not filled (`unfilled`) with the reason, so the taxpayer knows what to enter.
   5. Deadlines: `due_dates` from the draft, with the payment codes on page 4 of the return
      guide and the IRD tax calendar
      (`data/ird/forms/individual/general/tax-calendar/Tax_Calendar_2026_E.pdf`). Compare
      with today's date: a passed return or payment date means penalties and interest
      (return guide pp. 5-6); the amount is a matter for IRD or a professional.
   6. Next year's instalments (`next_year_instalments`).
   7. Warnings, assumptions and the playbooks' mistakes to avoid.
   8. What needs a qualified Sri Lankan tax professional or IRD: every warning that says so,
      disputed facts, foreign or non-resident matters, late filing or penalties, losses,
      partnership or trust income, and anything the calculator refused.

   Done when every stated figure traces to `draft.json`, every unfilled cage and warning is
   listed, and every escalation is named.

The taxpayer reviews the draft and files it through the IRD e-Services portal; you prepare,
they submit.
