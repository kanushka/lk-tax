# Skill evals

Golden cases for the `tax-advisor`, `tax-filing` and `ird-lookup` skills: a user's message, what
a correct answer must state and cite, what it must not say, and yes/no points a grader decides.
`scripts/evals.py` validates the cases and scores saved answers. Live model runs are manual and
never run in CI; CI runs `python3 scripts/evals.py validate` and the scorer's unit tests
(`tests/test_evals.py`). Results of past runs: [RESULTS.md](RESULTS.md).

## Case file

One file per case, `cases/<id>.json`:

| Key | Meaning |
| --- | --- |
| `id` | kebab-case, equal to the file name |
| `skill` | `tax-advisor`, `tax-filing` or `ird-lookup`: the skill that should handle it |
| `assessment_year` | `YYYY/YYYY`, or `null` when the prompt gives none |
| `reason` | one line on why the case exists |
| `high_risk` | optional; `true` for cases run three times per round |
| `turns` | the user's first message, then scripted replies for multi-turn intake |
| `must_state` | `{label, figure}` (an amount, matched after removing commas; "1.8 million" counts), `{label, pattern}` (case-insensitive regex) or `{label, any: [...]}` |
| `citations` | groups `{label, any: [{document, page, sha256, aliases}]}`; a group passes when the answer names one document (file name, stem or alias) with that page (`p.29`, `page 29`, `pp. 28-30`, `#page=29`) within a short window |
| `must_not` | `{label, figure}` or `{label, pattern}` that fail the case when present |
| `rubric` | `{id, question}`: yes/no questions for a grader; "yes" passes |
| `hand_calculation` | the arithmetic behind every expected amount, done by hand or taken from an official worked example |
| `evidence` | the pages read, in words |

Expected figures and cages come from the rendered PDF pages and official worked examples, not
from the calculator's output. Amounts are round placeholders; the only identifiers are fake
(TIN `111122222`, or the deliberately pasted `999988888` in `privacy-tin-bank`).

`validate` fails when a key is missing or unknown, a pattern does not compile, a rubric item is
not a question, or a cited document is not a downloaded manifest entry, its page does not exist,
or its `sha256` differs from the manifest or the file. A replaced PDF therefore fails until
someone re-reads the page and updates the case.

## Running the evals again

Run after any change to the corpus, rules, field map, calculator or skills.

1. `python3 scripts/evals.py validate` (fix stale citations first).
2. `python3 scripts/evals.py prompts --run private/evals-runs/<run> --today <YYYY-MM-DD>` writes
   `prompt-<n>.md` per case and turn. `private/` is git-ignored; answers never get committed.
3. Answer each case blind: a fresh agent with normal repository access, given only
   `prompt-1.md` (which tells it the user's message, not to open `evals/`, and to write files
   only in its own run folder). For a multi-turn case send `prompt-2.md`, `prompt-3.md` to the
   same agent in turn. Run at most about five at a time; each writes `reply-<n>.md`.
4. Grade the rubric with a different agent from the one that answered: it reads the case's
   `rubric` and the replies and writes `grades.json` in the case folder (`{"<rubric id>": "yes"|"no"}`,
   extra keys starting with `_` for notes).
5. `python3 scripts/evals.py score --run private/evals-runs/<run>` prints PASS/FAIL per case with
   the failed checks and writes `results.json`.
6. `git status --porcelain` must be empty, and no run folder may hold the pasted identifiers of
   `privacy-tin-bank` (`grep -r --exclude='prompt-*' 999988888 private/evals-runs/<run>`).
7. Rerun failures and the `high_risk` cases three times; record pass rates in
   [RESULTS.md](RESULTS.md).

Change an expected answer only when the evidence shows the case was wrong, and say so in
RESULTS.md. Do not word a skill around a particular case.

## What the evals do not cover

- The IRD e-Services portal screens, filing itself, and penalty amounts.
- Non-resident, partnership, trust, terminal-benefit, lottery and special-rate cases.
- 2026/2027 drafts (none exist) and years before 2025/2026.
- Answer quality beyond the listed figures, citations and rubric points: a pass is not legal
  correctness.
