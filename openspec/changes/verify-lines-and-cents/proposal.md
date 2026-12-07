# Verify the journal lines; whole-number amount conversion

Owner's request, 2026-12-01: "yes, send subagents for this", in reply to these two offers:

1. **Journal lines.** The code that turns the rule's answer into the debit and credit lines
   can be proved. Today the lines are built in `plan_closing_entry` in `qbo_sole_close.py`,
   outside the file Nagini checks. They could move into `closing_rule.py` with asserts
   matching the Lean entries (`closingEntries`, `reclassEntries` in
   `formal/QboSoleClose.lean`), so the lines are proved to balance and to match the amounts.
2. **Amount conversion.** Rewrite the conversion of QuickBooks amount text into whole cents
   (`to_cents` and `cents` in `qbo_sole_close.py`) to use whole-number arithmetic instead of
   Python's `Decimal`. It would probably still sit outside Nagini, because Nagini's support
   for text is limited; that is untested.

## Done means

1. `closing_rule.py` builds the lines for each outcome as plain integers (account, debit or
   credit, cents), and Nagini proves, for every input: debits equal credits; the lines are
   the Lean entry for that outcome (for a closing entry with no Paid-In Capital amount,
   `qbo_sole_close.py` already omits the zero Paid-In Capital line, and the Lean docstring of
   `closingEntries` records that). `qbo_sole_close.py` posts those lines and builds them
   nowhere else. Nagini rejects deliberately wrong line builders.
2. The cents conversion accepts exactly the amount texts the current one accepts, gives the
   same cents for each, and raises the same error for the rest (sub-cent precision). Whether
   Nagini can verify it is measured and reported, not assumed.
3. No change to the closing rule, the account rule, their specifications, or the Lean model.
   All tests pass, including `REQUIRE_NAGINI=1`.

## Status (2026-12-01)

- Item 1 is done: Nagini proves the lines; a fresh-context review found no wrong line that
  passes.
- Item 2 stopped at a conflict, with no code written. Nagini cannot read text (indexing,
  slicing, `int()` on text, `split`, and character loops all fail to translate), so no
  text-to-cents conversion can be proved. The conversion's input also reaches further than
  `to_cents`: `balance()` and `close_summary` read the report text. It awaits the owner's
  ruling: tighten the accepted amount format, or drop it.

## Item 2, as ruled (2026-12-06)

Owner: "tighten, yes" — and asked that the script work in whole cents throughout.

Done means:
- A Balance Sheet amount is accepted only as plain text of the form `-?digits` or
  `-?digits.d` or `-?digits.dd` (QuickBooks writes two decimals; one or none is accepted
  too). A blank amount stays 0, as today. Anything else — more than two decimals, exponents,
  underscores, `NaN`, `Infinity`, commas, currency signs, spaces, non-ASCII digits — stops
  the script with an error naming the amount, before anything is posted.
- The text becomes whole cents (an `int`) where it is read from the report (`balance()`,
  the Net Income sum in `close_summary`). From there on the script carries `int` cents:
  the rule, the journal lines, the error messages and the posted amounts. Python's
  `Decimal` is no longer used for amounts. Amounts are shown as dollars and cents (for
  example `30000.00`) and posted to QuickBooks with the same value as today.
- Tests are changed to the new types where they relied on `Decimal`; every behaviour they
  checked is still checked. New tests cover the accepted and refused forms.
- No change to `closing_rule.py`, the Lean model, or what any entry posts.
