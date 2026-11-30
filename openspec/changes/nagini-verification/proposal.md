# Verify the Python closing rule with Nagini, from the Lean theorems

## Why
The Python rule is tied to the proved Lean model only by a 1,000-case grid.
A deviation between grid points goes unseen. The owner wants the grid
replaced by proof (ruled 2026-11-29): keep the Lean rule theorems R3–R10 and
use them to verify the Python through Nagini.

## What Changes
- Lean: a predicate `Spec re draw cap o` bundling the statements of R3, R4,
  R6, R7′, R8 and R9 for one outcome; theorem R13 `plan_meets_spec` (`plan`
  satisfies `Spec`, from those theorems) and R14 `spec_unique` (any outcome
  satisfying `Spec` equals `plan`). Together: meeting `Spec` is the same as
  being `plan`.
- Python: new module `closing_rule.py` with a Nagini `@Pure` function
  `plan_cents(re, draw, cap)` over whole cents, and a function
  `closing_rule_spec` whose `Assert`s transcribe `Spec`. Nagini verifies them
  for every integer input.
- `plan_closing_entry` keeps its signature and errors; it converts to cents,
  calls `plan_cents`, and builds the entry lines.
- `qbo_sole_close.py` stays standard-library only: when `nagini_contracts` is
  not installed it registers a no-op stand-in before importing
  `closing_rule`.
- Remove the closing-rule grid: `formal/Cases.lean`, `formal/cases.jsonl`,
  the `cases` exe and `test_python_matches_model`. The setup-page grid stays.
- Tests: one test runs Nagini on `closing_rule.py` (skips when Nagini is
  absent, fails when `REQUIRE_NAGINI` is set).
- CI: install Java 21 and Nagini 1.3.1; run the tests with `REQUIRE_NAGINI=1`.
- Docs: README, essay, Lean header, module docstring describe the new link.

## Impact
`formal/QboSoleClose.lean`, `formal/Cases.lean` (deleted),
`formal/cases.jsonl` (deleted), `formal/lakefile.toml`, `closing_rule.py`
(new), `qbo_sole_close.py`, `test_qbo_sole_close.py`,
`.github/workflows/ci.yml`, `.gitignore`, `README.md`, `essay.md`.

## Supersedes
`openspec/changes/reclassify-positive-draw` requires the Python rule to match
the model "on every grid case", and `openspec/changes/add-setup-page` checks
that `cases.jsonl` stays unchanged. This change replaces the closing-rule
grid with the Nagini proof; those changes' files stay as their record.

## Non-goals
Changing what the rule posts. Verifying the setup-page rule (S1) with
Nagini. Verifying `to_cents`, the line builder or anything touching
QuickBooks.
