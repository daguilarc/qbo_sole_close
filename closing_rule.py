"""The closing rule and the setup page's account rule, verified with Nagini.

Formal model: formal/QboSoleClose.lean. `closing_rule_spec` restates the Lean
predicate `Spec` and the structure `Posting`, one Assert per Lean condition, and
Lean proves (R13, R14) that an outcome meets `Spec` exactly when it is the one
`plan` gives. `account_rule_spec` restates
`AcceptSpec`, and Lean proves (S2, S3) that a verdict meets it exactly when it
is the one `accept` gives. Nagini proves `plan_cents` and `accept_code` meet
them for every input:  nagini closing_rule.py

Inputs are Balance Sheet balances in cents, credit balances positive (Owner's
Draw is negative when the owner withdrew cash). Outcomes are (kind, a, b):
RECLASSIFY a; POST a b, with a from Retained Earnings and b from Paid-In
Capital; NOTHING and INSUFFICIENT carry (0, 0).

The journal lines of an outcome are `entry_count` lines, `entry_line(.., i)` for
i = 0, 1, ... Each line is (account, side, cents). `entry_lines_spec` restates the Lean
entries `closingEntries` and `reclassEntries` and the balance of a `Transaction`;
Nagini proves `entry_count` and `entry_line` meet it for every input.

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
    """Checked by Nagini only; never called. Restates the Lean `Spec` (and the
    `Posting` structure it uses) for the outcome `o = plan_cents(...)`, one Assert
    per Lean condition, in Lean's order. `Spec` has one clause per `Outcome`
    constructor; each is an Implies on `o[0]`, the constructor tag. `draw > 0` is
    the judgment `positiveDrawIsContribution`. The four Asserts marked
    "encoding" have no Lean counterpart: Lean's `Outcome` type gives them for free
    and the Python tuple `(kind, a, b)` does not."""
    o = plan_cents(re, draw, cap)
    # encoding: o[0] is a constructor of `Outcome`
    Assert(0 <= o[0] and o[0] <= 3)
    # encoding: `a` and `b` are `ℕ` in Lean
    Assert(o[1] >= 0 and o[2] >= 0)
    # encoding: `.nothing` and `.insufficient` carry no amounts, `.reclassify` no `b`
    Assert(Implies(o[0] == NOTHING or o[0] == INSUFFICIENT, o[1] == 0 and o[2] == 0))
    Assert(Implies(o[0] == RECLASSIFY, o[2] == 0))
    # Spec, `.nothing` (R7′)
    Assert(Implies(o[0] == NOTHING, not draw > 0 and (re <= 0 or draw == 0)))
    # Spec, `.insufficient` (R8)
    Assert(Implies(o[0] == INSUFFICIENT, re > 0 and -draw > re and -draw - re > cap))
    # Spec, `.reclassify a` (R9), with a = o[1]
    Assert(Implies(o[0] == RECLASSIFY, draw > 0 and o[1] == draw))
    # Spec, `.post a b` is `Posting re draw cap a b`, with a = o[1], b = o[2]
    Assert(Implies(o[0] == POST, draw + o[1] + o[2] == 0))                  # draw_zeroed (R3)
    Assert(Implies(o[0] == POST, 0 < o[1]))                                 # re_amount_positive (R4)
    Assert(Implies(o[0] == POST, re - o[1] >= 0))                           # re_stays_nonneg (R4)
    Assert(Implies(o[0] == POST, Implies(o[2] > 0, cap - o[2] >= 0)))       # capital_stays_nonneg (R5)
    Assert(Implies(o[0] == POST, Implies(o[2] > 0, o[1] == re)))            # re_used_first (R6)


# The Lean `Acct` constructors and Pacioli's `EntryType` (debit, credit) as numbers.
# qbo_sole_close.py turns them back into QuickBooks names (ROLES, "Debit"/"Credit").
RETAINED_EARNINGS_ACCT = 0   # Acct.retainedEarnings
PAID_IN_CAPITAL_ACCT = 1     # Acct.paidInCapital
OWNERS_DRAW_ACCT = 2         # Acct.ownersDraw
DEBIT = 0                    # EntryType.debit
CREDIT = 1                   # EntryType.credit


@Pure
def entry_count(re: int, draw: int, cap: int) -> int:
    """How many journal lines the outcome posts: none for NOTHING and INSUFFICIENT, two for
    RECLASSIFY, three for POST. Lean's `closingEntries` always has a Paid-In Capital line;
    `qbo_sole_close.py` omits it when `fromCap = 0` and this keeps that."""
    if plan_cents(re, draw, cap)[0] == RECLASSIFY:
        return 2
    if plan_cents(re, draw, cap)[0] == POST:
        if plan_cents(re, draw, cap)[2] > 0:
            return 3
        return 2
    return 0


@Pure
def entry_line(re: int, draw: int, cap: int, i: int) -> Tuple[int, int, int]:
    """Journal line i (account, side, cents) of the outcome `plan_cents(re, draw, cap)`."""
    if plan_cents(re, draw, cap)[0] == RECLASSIFY:
        if i == 0:
            return (OWNERS_DRAW_ACCT, DEBIT, plan_cents(re, draw, cap)[1])
        return (PAID_IN_CAPITAL_ACCT, CREDIT, plan_cents(re, draw, cap)[1])
    if i == 0:
        return (RETAINED_EARNINGS_ACCT, DEBIT, plan_cents(re, draw, cap)[1])
    if i == 1 and plan_cents(re, draw, cap)[2] > 0:
        return (PAID_IN_CAPITAL_ACCT, DEBIT, plan_cents(re, draw, cap)[2])
    return (OWNERS_DRAW_ACCT, CREDIT, plan_cents(re, draw, cap)[1] + plan_cents(re, draw, cap)[2])


@Pure
def side_cents(re: int, draw: int, cap: int, side: int, i: int) -> int:
    """Cents of line i if it exists and is on `side`, else 0."""
    if i < entry_count(re, draw, cap):
        if entry_line(re, draw, cap, i)[1] == side:
            return entry_line(re, draw, cap, i)[2]
    return 0


def entry_lines_spec(re: int, draw: int, cap: int) -> None:
    """Checked by Nagini only; never called. Restates the Lean entries for the outcome
    `o = plan_cents(...)`, and `Transaction`'s proof that debits equal credits."""
    o = plan_cents(re, draw, cap)
    n = entry_count(re, draw, cap)
    Assert(Implies(o[0] == NOTHING or o[0] == INSUFFICIENT, n == 0))
    # `reclassEntries a`: Dr Owner's Draw a, Cr Paid-In Capital a
    Assert(Implies(o[0] == RECLASSIFY, n == 2
                   and entry_line(re, draw, cap, 0) == (OWNERS_DRAW_ACCT, DEBIT, o[1])
                   and entry_line(re, draw, cap, 1) == (PAID_IN_CAPITAL_ACCT, CREDIT, o[1])))
    # `closingEntries fromRE fromCap` without its zero Paid-In Capital line:
    # Dr Retained Earnings fromRE, Cr Owner's Draw fromRE + fromCap
    Assert(Implies(o[0] == POST and o[2] == 0, n == 2
                   and entry_line(re, draw, cap, 0) == (RETAINED_EARNINGS_ACCT, DEBIT, o[1])
                   and entry_line(re, draw, cap, 1) == (OWNERS_DRAW_ACCT, CREDIT, o[1] + o[2])))
    # `closingEntries fromRE fromCap`: Dr Retained Earnings fromRE, Dr Paid-In Capital fromCap,
    # Cr Owner's Draw fromRE + fromCap
    Assert(Implies(o[0] == POST and o[2] > 0, n == 3
                   and entry_line(re, draw, cap, 0) == (RETAINED_EARNINGS_ACCT, DEBIT, o[1])
                   and entry_line(re, draw, cap, 1) == (PAID_IN_CAPITAL_ACCT, DEBIT, o[2])
                   and entry_line(re, draw, cap, 2) == (OWNERS_DRAW_ACCT, CREDIT, o[1] + o[2])))
    # `Transaction.balanced`: debits equal credits (no entry has more than three lines)
    Assert(n <= 3)
    Assert(side_cents(re, draw, cap, DEBIT, 0) + side_cents(re, draw, cap, DEBIT, 1)
           + side_cents(re, draw, cap, DEBIT, 2)
           == side_cents(re, draw, cap, CREDIT, 0) + side_cents(re, draw, cap, CREDIT, 1)
           + side_cents(re, draw, cap, CREDIT, 2))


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
