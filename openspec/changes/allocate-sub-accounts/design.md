# Design

## Owner's rulings (2026-12-15)
- AS-1: use the total of the picked account and its sub-accounts.
- AS-2: split each amount in proportion to each account's share of that total.
- AS-3: the overall rules do not change and must hold for the totals.
- AS-4: anyone who wants another split can change the open-source code.
- AS-5: Paid-In Capital can't be a sub-account of Owner's Draw.
- AS-6: when there is no proportion to follow (the Paid-In Capital total is zero or
  negative), the whole amount goes to the picked account.
- AS-7: Paid-In Capital cannot have a debit balance; an axiom of accounting judgment.
  Named `capitalNotDebit`; R15 proves the close preserves it. Not a new refusal (AS-3).

## Shares
`account_shares` walks the report. A section with an id is an account with
sub-accounts: its own balance is the amount in its header (blank is zero), then its
children follow, recursively. A data row is an account with none. The program refuses
unless the shares add up to QuickBooks' total (the section's summary).

## Allocation
To split `n` cents over shares with total `T`, with running sums `C_i`:
`part_i = n * C_i / T - n * C_(i-1) / T` (Lean `Int` division). A negative part goes on
the opposite side; a zero part has no line. An account without sub-accounts takes the
whole amount, whatever its balance, as before.

`AccountLine` is a new type beside `Line`: the `Acct`, the account Id, side and cents.
`Acct`, `Line`, `lines`, `plan`, `Spec` and every existing theorem statement stay. A
sub-account is classified as its picked account is.

Lines follow the order of `lines`, then report order within each account.

Theorems:
- AL1: the parts add up to `n` (`T ≠ 0`).
- AL2: each part is less than a cent from its exact share.
- AL3: closing the whole total gives each account its own balance, so it ends at zero.
- AL4: taking `n ≤ T` from Paid-In Capital leaves every account between zero and where
  it was. No account with a positive balance is taken below zero, and one already below
  zero moves toward zero.
- AL5: the allocated lines form a Pacioli `Transaction`, so they balance, and leave
  total equity unchanged.
- AL6: per picked account, debits less credits of the allocated lines equal those of
  `lines`, so R3-R6 and R10 hold for the totals (AS-3).

## Refusals, all before anything is posted
- shares that do not add up to the total;
- an account in both selections (it would be counted twice).

A draw total of zero posts nothing even if sub-accounts offset each other (AS-3).

## Interface
`plan RE DRAW CAP [NET_INCOME ...] [draw ID AMOUNT ... cap ID AMOUNT ...]`. With shares,
the answer gains `"allocated"`: objects with `account`, `id`, `side`, `cents`, `text`.
New errors: `shares_total`, `shared_account`. Python posts `allocated`.
`entry_digest` covers every line's account Id.
