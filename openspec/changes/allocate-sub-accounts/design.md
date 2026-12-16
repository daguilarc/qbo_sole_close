# Design

## Shares
For a picked account: its own balance first, then each sub-account at any depth,
in report order, as signed cents `s_1 ... s_k`. Their sum must equal QuickBooks'
total for the account. If it does not, refuse and post nothing: this catches a
report laid out differently from what the reader expects.

## Allocation (Lean, judgment `proportionalShares`, ruled 2026-12-15)
To split `n` cents over shares with total `T ≠ 0`, use running sums
`C_i = s_1 + ... + s_i`, `C_0 = 0`:

    part_i = (n * C_i) / T - (n * C_(i-1)) / T      (integer division)

Rounding the running sums, not each part, means the parts always add up to `n`.
A negative part goes on the opposite side of the entry; a zero part has no line.

Theorems (AL = allocation):
- AL1: the parts sum to `n`.
- AL2: each part is less than one cent from its exact share:
  `|part_i * T - n * s_i| < |T|`.
- AL3: closing the whole total (`n = |T|`) gives each account exactly its own
  balance, so every account ends at zero.
- AL4: if no share is negative, `T > 0` and `n ≤ T`, then `0 ≤ part_i ≤ s_i`: no
  Paid-In Capital account is taken below zero.
- AL5: the allocated lines still form a Pacioli `Transaction` (debits equal
  credits) and leave total equity unchanged.
- AL6: the rules hold for the totals. For any balances, adding up the allocated
  lines of each picked account gives exactly the amount `plan` chose for its total,
  so R3-R6 (draw total ends at zero, Retained Earnings and the Paid-In Capital total
  not taken below zero, Paid-In Capital used last) and R10 are true of the totals
  after posting. Follows from AL1 and the existing theorems, whose statements stay.

## When there is no proportion
A credit balance in Owner's Draw moves to Paid-In Capital. If the Paid-In Capital
total is zero or negative there is no meaningful share, so the whole amount goes to
the picked Paid-In Capital account (judgment, needs the owner's confirmation).

## Entry confirmation
`entry_digest` covers every line's account Id, so a tick never confirms an
allocation the owner did not see.
