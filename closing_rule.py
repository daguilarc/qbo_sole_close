"""The closing rule over whole cents, verified with Nagini.

Formal model: formal/QboSoleClose.lean. `closing_rule_spec` restates the Lean
predicate `Spec`, and Lean proves (R13, R14) that an outcome meets `Spec`
exactly when it is the one `plan` gives. Nagini proves `plan_cents` meets it
for every integer input:  nagini closing_rule.py

Inputs are Balance Sheet balances in cents, credit balances positive (Owner's
Draw is negative when the owner withdrew cash). Outcomes are (kind, a, b):
RECLASSIFY a; POST a b, with a from Retained Earnings and b from Paid-In
Capital; NOTHING and INSUFFICIENT carry (0, 0).
"""
from typing import Tuple

from nagini_contracts.contracts import Assert, Implies, Pure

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
