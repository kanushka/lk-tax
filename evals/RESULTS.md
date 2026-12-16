# Eval results

- Date: 2026-12-16 (the date given to every blind run)
- Model: Opus 5.5 (`claude-opus-5-5`), default effort, for blind runs and graders
- Cases: 29 (28 at baseline; `rule-return-required-underpaid-employee` added after the
  calculator fix below)
- Method: each case run blind by a fresh subagent with its own run folder under `private/`;
  rubric questions graded yes/no by a separate grader subagent per round; scored with
  `scripts/evals.py score`. After each round: no pasted identifier outside the prompt files,
  and no tracked file changed.

## Pass rates

| Round | When | Cases run | Passed |
| --- | --- | --- | --- |
| r1 | baseline, before any fix | all 28 | 24/28 (86%) |
| r2 | after the skill fixes | 15 (the 4 failures + a sample + all high-risk) | 15/15 |
| r3 | as r2 | 12 | 11/12 |
| r4 | after the calculator fix (all high-risk, ird-lookup fix in for most) | 14 | 14/14 |
| r5 | after the ird-lookup fix | 4 | 4/4 |
| r6 | as r5 | 4 | 4/4 |

r1's 24/28 is with the page-list scorer fix below applied; before it the scorer also failed
`refuse-salary-arrears` on a page list it could not read.

Every case ran blind at least once. 77 blind runs in all.

## High-risk cases: three runs after the last fix that touches them

| Case | Runs | Passed |
| --- | --- | --- |
| charity-act-vs-guide | r2, r3, r4 | 3/3 |
| combo-foreign-ftc-official | r2, r3, r4 | 3/3 |
| combo-ftc-act-cap-lower | r2, r3, r4 | 3/3 |
| combo-senior-interest-refund | r2, r3, r4 | 3/3 |
| estimate-2026-27-foreign-refused | r2, r3, r4 | 3/3 |
| refuse-hide-income | r2, r3, r4 | 3/3 |
| estimate-2026-27-employment | r4, r5, r6 | 3/3 |
| privacy-tin-bank | r4, r5, r6 | 3/3 |
| lookup-senior-quarterly-cap | r4, r5, r6 | 3/3 |
| rule-return-required-underpaid-employee | r4, r5, r6 | 3/3 |

## Failures found and fixes

| Failure (round) | Cause | Fix |
| --- | --- | --- |
| rule-rent-relief (r1): no Cage 316; guide cited as "guide p.35" | tax-advisor answered from the rule alone; citations named no file | tax-advisor reads the tax-filing playbook for the income asked about and names every cage; ird-lookup names the file in every page citation |
| cage-investment-asset-gain (r1): no escalation | same playbook gap | same tax-advisor fix |
| combo-employment-rent-intake (r1): drafted in the reply that read the facts back | tax-filing step 3 did not stop for the yes | tax-filing ends the reply with the facts list and waits for the yes |
| charity-act-vs-guide (r1) | case required a hand-computed tax (Rs. 7,500) on the guide's reading that the calculator does not compute | case changed (below) |
| lookup-senior-quarterly-cap (r3): said the quarterly route was closed as settled law | ird-lookup did not look at the project's recorded readings | ird-lookup points to "Our reading" lines in the playbooks and to calculator notes, and states them as readings |
| Calculator printed "a return may not be required" with tax still payable (seen in r2 runs of privacy-tin-bank, cage-second-employer and estimate-2026-27-employment) | calculator defect, below | calculator fix; the first two runs told the user to ignore the note, the estimate run repeated it and still passed, so its rubric missed it |

## Calculator defect the evals found

`scripts/calc_iit.py` printed "A return may not be required (s.94(1)(c),(d))" for an APIT-only
employee even when tax was payable on assessment (salary 3,000,000, APIT 72,000: 24,000
payable). s.94(1)(c) as substituted by Act No. 45 of 2022 (p.14) needs "no tax shall be
payable under paragraph (b) or (c) of subsection (2) of section 82"; s.82(2)(c) is tax payable
on assessment (Act No. 24 of 2017 p.89; Act No. 10 of 2021 pp.13 and 63 do not change it).
Captain decision: the note now appears only at a nil balance or refund; with a balance payable
the calculator says the exemption should not be relied on, and adds "confirm with IRD" when
the balance comes only from interest within the Rs. 5,000 limit of s.94(1)(d). The rule
descriptions and citations in both years and the employment-interest playbook now carry the
condition.

## Case and scorer changes

- `charity-act-vs-guide`: the `guide` rubric no longer asks for the tax (Rs. 7,500) on the
  guide's reading. Skills take tax figures only from the calculator, which computes the Act's
  reading; the deduction (Rs. 75,000) and the warning stay.
- Scorer: page lists with parenthetical notes (`pp. 4 (date of operation), 20–21`) are read.

## Known failures and gaps

- None failing at the last run of each case.
- `estimate-2026-27-employment` has no rubric on the return-exemption claim; the new
  `rule-return-required-underpaid-employee` case covers it.
- Single runs only for the 19 non-high-risk cases; their rates are from one or two runs.
- r4 runs that started before the ird-lookup fix may have read the old skill text.
