# Allocate the close across sub-accounts in proportion to their balances

## Why
An equity account the owner picks can have sub-accounts. The close handled only
the picked account, so draws recorded in sub-accounts stayed open with no
warning. Owner's rulings, 2026-12-15:
- the close uses the total of the picked account and its sub-accounts;
- each account's part of the entry is proportional to its share of that total;
- the overall rules do not change, and must hold for the totals of the equity
  accounts selected;
- a user who wants another split can change the open-source code.

## What Changes
- The closing rule gets the totals. `plan`, `Spec` and R1-R14 are unchanged.
- New proved function `allocate` splits a line's cents across the accounts.
- The journal entry has one line per account that gets a nonzero amount.
- The report reader gives each account's own balance as well as the total.
- README states the proportional default and that it is a choice, not a standard.

## Impact
`formal/QboRule.lean`, `formal/QboSoleClose.lean`, `formal/Main.lean`,
`qbo_sole_close.py`, `test_qbo_sole_close.py`, `README.md`.

## Non-goals
A setting for other splits. Sub-accounts of Retained Earnings. Paid-In Capital
recorded under Owner's Draw (owner, 2026-12-15: it can't be one).
