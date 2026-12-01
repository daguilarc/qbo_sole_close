"""The closing rule and the setup page's account rule, verified with Nagini.

Formal model: formal/QboSoleClose.lean. `closing_rule_spec` restates the Lean
predicate `Spec`, and Lean proves (R13, R14) that an outcome meets `Spec`
exactly when it is the one `plan` gives. `account_rule_spec` restates
`AcceptSpec`, and Lean proves (S2, S3) that a verdict meets it exactly when it
is the one `accept` gives. Nagini proves `plan_cents` and `accept_code` meet
them for every input:  nagini closing_rule.py

Inputs are Balance Sheet balances in cents, credit balances positive (Owner's
Draw is negative when the owner withdrew cash). Outcomes are (kind, a, b):
RECLASSIFY a; POST a b, with a from Retained Earnings and b from Paid-In
Capital; NOTHING and INSUFFICIENT carry (0, 0).

Account rule inputs are QuickBooks account Ids, compared only for equality
(Lean models them as numbers); None means not chosen.
"""
from typing import List, Optional, Tuple

from nagini_contracts.contracts import Acc, Assert, Implies, Pure, Requires, list_pred

NOTHING = 0
INSUFFICIENT = 1
POST = 2
RECLASSIFY = 3


@Pure
def plan_cents(re: int, draw: int, cap: int) -> Tuple[int, int, int]:
    if draw > 0:
        return (RECLASSIFY, draw, 0)
    if re <= 0 or -draw <= 0:
        return (NOTHING, 0, 0)
    if -draw > re and -draw - re > cap:
        return (INSUFFICIENT, 0, 0)
    return (POST, min(re, -draw), -draw - min(re, -draw))


def closing_rule_spec(re: int, draw: int, cap: int) -> None:
    """Checked by Nagini only; never called. Each Assert is one part of the Lean
    `Spec`; `draw > 0` is the judgment `positiveDrawIsContribution`."""
    o = plan_cents(re, draw, cap)
    Assert(0 <= o[0] and o[0] <= 3)
    Assert(o[1] >= 0 and o[2] >= 0)
    Assert((o[0] == NOTHING) == (not draw > 0 and (re <= 0 or draw == 0)))          # R7′
    Assert((o[0] == INSUFFICIENT) == (re > 0 and -draw > re and -draw - re > cap))  # R8
    Assert((o[0] == RECLASSIFY) == (draw > 0))                                      # R9
    Assert(Implies(o[0] == RECLASSIFY, o[1] == draw and o[2] == 0))                 # R9
    Assert(Implies(o[0] == NOTHING or o[0] == INSUFFICIENT,
                   o[1] == 0 and o[2] == 0))                                        # encoding
    Assert(Implies(o[0] == POST,
                   draw + o[1] + o[2] == 0 and 0 < o[1] and re - o[1] >= 0         # R3, R4
                   and Implies(o[2] > 0, o[1] == re)                               # R6
                   and Implies(o[1] < re, o[2] == 0)))                             # R6


MISSING = 0
SAME = 1
RETAINED_EARNINGS = 2
NOT_EQUITY = 3
UNCONFIRMED_POSITIVE_DRAW = 4
OK = 5


@Pure
def accept_code(draw: Optional[str], cap: Optional[str], equity: List[str], re: str,
                draw_balance: int, confirmed: bool) -> int:
    Requires(Acc(list_pred(equity), 1/2))
    if draw is None or cap is None:
        return MISSING
    if draw == cap:
        return SAME
    if draw == re or cap == re:
        return RETAINED_EARNINGS
    if draw not in equity or cap not in equity:
        return NOT_EQUITY
    if draw_balance > 0 and not confirmed:
        return UNCONFIRMED_POSITIVE_DRAW
    return OK


def account_rule_spec(draw: Optional[str], cap: Optional[str], equity: List[str], re: str,
                      draw_balance: int, confirmed: bool) -> None:
    """Checked by Nagini only; never called. Each Assert is one clause of the Lean
    `AcceptSpec`; `separate` is `separateAccounts` and `draw_balance > 0` is
    `drawNeedsConfirmation`."""
    Requires(Acc(list_pred(equity), 1/2))
    o = accept_code(draw, cap, equity, re, draw_balance, confirmed)
    chosen = draw is not None and cap is not None
    separate = (chosen and draw != cap and draw != re and cap != re
                and draw in equity and cap in equity)
    Assert(0 <= o and o <= 5)
    Assert((o == MISSING) == (not chosen))
    Assert((o == SAME) == (chosen and draw == cap))
    Assert((o == RETAINED_EARNINGS) == (chosen and draw != cap and (draw == re or cap == re)))
    Assert((o == NOT_EQUITY) == (chosen and draw != cap and draw != re and cap != re
                                 and (draw not in equity or cap not in equity)))
    Assert((o == UNCONFIRMED_POSITIVE_DRAW) == (separate and draw_balance > 0 and not confirmed))
    Assert((o == OK) == (separate and (not draw_balance > 0 or confirmed)))       # S1
