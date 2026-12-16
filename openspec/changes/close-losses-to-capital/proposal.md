# Close losses, and draws with no retained earnings, to Paid-In Capital

## Why
With Retained Earnings at zero or below, the close did nothing, so Owner's Draw
stayed open and an uncovered draw gave no error. Owner's rulings, 2026-12-15:
- CL-1: Paid-In Capital is the one account that can't go below zero. Every other
  equity account closes to it. Below zero, stop with an error and post nothing. The
  strongest claim to make there is that the business "potentially has working capital
  deficiencies", which a closing entry can't fix.
- CL-2: a negative Retained Earnings closes to Paid-In Capital, with or without draws.
- CL-3: with Retained Earnings at zero, the draw closes to Paid-In Capital.
These replace the November ruling to do nothing when Retained Earnings is zero or
negative. Positive Retained Earnings is unchanged: it covers the draw first and any
remainder stays.

## What Changes
- New outcome `toCapital loss draw`: Retained Earnings and Owner's Draw both go to zero
  and Paid-In Capital takes the net, as one line.
- The error fires exactly when `re + draw < 0` and `re + draw + cap < 0`. For positive
  Retained Earnings this is the old condition.
- `nothing` now means no draw balance and no loss.
- R7' and R9 gain `re >= 0`; R8 gets the single condition; R3-R6 statements stay.
- New theorems: R16, unless the close stops, Owner's Draw ends at zero; R17, unless it
  stops, Retained Earnings does not end below zero; R18, `toCapital` takes both to zero
  and leaves Paid-In Capital at `cap + re + draw`.

## Impact
`formal/*.lean`, `qbo_sole_close.py`, `test_qbo_sole_close.py`, `README.md`.

## Non-goals
Closing positive Retained Earnings. Refusing books whose Paid-In Capital is already
negative when the close would not lower it.
