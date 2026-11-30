# Design

## The chain
1. Lean R13 `plan_meets_spec`: `Spec re draw cap (plan re draw cap)`.
2. Lean R14 `spec_unique`: `Spec re draw cap o → o = plan re draw cap`.
3. Nagini: for all integers, `plan_cents(re, draw, cap)` satisfies the
   `Assert`s in `closing_rule_spec`, which transcribe `Spec` under the outcome
   encoding below.
So `plan_cents` computes `plan` on every input. The one hand-made link is the
transcription of `Spec` into the `Assert`s: each `Spec` conjunct has its
`Assert`, and the remaining `Assert`s state the outcome encoding (kind range,
non-negative amounts, zero payloads).

Outcome encoding: `(kind, a, b)` with NOTHING=0, INSUFFICIENT=1, POST=2,
RECLASSIFY=3. `.nothing` ↔ (0, 0, 0); `.insufficient` ↔ (1, 0, 0);
`.post a b` ↔ (2, a, b); `.reclassify a` ↔ (3, a, 0). Python and Lean
integers are both unbounded; a, b ≥ 0 stands for Lean's ℕ.

## Why `@Pure` plus an `Assert` harness, not `Ensures`
Measured 2026-11-29: `Ensures(Result()[0] ...)` verifies, but the contract
line runs at runtime, where Nagini's `Result()` returns `None`, and raises
`TypeError: 'NoneType' object is not subscriptable`. A `@Pure` body holds no
contract lines; `closing_rule_spec` is never called at runtime.

## Why a stand-in module
Nagini rejects a guarded import with local fallbacks (mypy `no-redef`), and a
fallback module is translated as ordinary code. So `closing_rule.py` imports
`nagini_contracts.contracts` plainly, and `qbo_sole_close.py` registers a
no-op stand-in in `sys.modules` when the real package is missing. The real
`Pure` is a no-op decorator (`nagini_contracts/contracts.py`, `def Pure`).

## Lean (append after R12 in `formal/QboSoleClose.lean`)
```lean
/-! ## The rule's full specification -/

/-- What R3, R4, R6, R7′, R8 and R9 say about one outcome `o` for the balances
`re draw cap`. It names the judgment `positiveDrawIsContribution`.
`closing_rule.py` transcribes it as the `Assert`s in `closing_rule_spec`. -/
def Spec (re draw cap : Int) (o : Outcome) : Prop :=
  (o = .nothing ↔ (¬ positiveDrawIsContribution draw ∧ (re ≤ 0 ∨ draw = 0))) ∧
  (o = .insufficient ↔ (re > 0 ∧ -draw > re ∧ -draw - re > cap)) ∧
  (∀ a : ℕ, o = .reclassify a ↔ (positiveDrawIsContribution draw ∧ (a : Int) = draw)) ∧
  (∀ a b : ℕ, o = .post a b →
     draw + ((a + b : ℕ) : Int) = 0 ∧ 0 < a ∧ re - a ≥ 0 ∧
     (b > 0 → (a : Int) = re) ∧ ((a : Int) < re → b = 0))

/-- R13: the rule meets its specification (from R3, R4, R6, R7′, R8, R9). -/
theorem plan_meets_spec (re draw cap : Int) : Spec re draw cap (plan re draw cap) := ...

/-- R14: only the rule meets it: any outcome satisfying `Spec` is `plan`'s. -/
theorem spec_unique (re draw cap : Int) (o : Outcome) (h : Spec re draw cap o) :
    o = plan re draw cap := ...
```
Proofs: those of the scratch prototype `Unique.lean` (both check with
`lake env lean`; axioms propext, Classical.choice, Quot.sound), copied into
the Lean file in task 1.

## `closing_rule.py` (new)
```python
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
    """Checked by Nagini only; never called. One Assert per conjunct of `Spec`."""
    o = plan_cents(re, draw, cap)
    Assert(0 <= o[0] and o[0] <= 3)
    Assert(o[1] >= 0 and o[2] >= 0)
    Assert((o[0] == NOTHING) == (not draw > 0 and (re <= 0 or draw == 0)))      # R7′
    Assert((o[0] == INSUFFICIENT) == (re > 0 and -draw > re and -draw - re > cap))  # R8
    Assert((o[0] == RECLASSIFY) == (draw > 0))                                  # R9
    Assert(Implies(o[0] == RECLASSIFY, o[1] == draw and o[2] == 0))             # R9 + encoding
    Assert(Implies(o[0] == NOTHING or o[0] == INSUFFICIENT,
                   o[1] == 0 and o[2] == 0))                                    # encoding
    Assert(Implies(o[0] == POST,
                   draw + o[1] + o[2] == 0 and 0 < o[1] and re - o[1] >= 0     # R3, R4
                   and Implies(o[2] > 0, o[1] == re)                           # R6
                   and Implies(o[1] < re, o[2] == 0)))                         # R6
```
`draw > 0` is the judgment `positiveDrawIsContribution`.

## `qbo_sole_close.py`
Before the closing-rule section, after the imports:
```python
try:
    import nagini_contracts.contracts  # noqa: F401  (installed only where Nagini runs)
except ImportError:
    # closing_rule.py imports Nagini's contract names, which do nothing at run
    # time. Register a stand-in so this script needs only the standard library.
    import types
    _contracts = types.ModuleType("nagini_contracts.contracts")
    _contracts.Pure = lambda func: func
    _contracts.Assert = _contracts.Implies = lambda *args: None
    sys.modules["nagini_contracts"] = types.ModuleType("nagini_contracts")
    sys.modules["nagini_contracts.contracts"] = _contracts
from closing_rule import INSUFFICIENT, NOTHING, RECLASSIFY, plan_cents
```
`plan_closing_entry` becomes:
```python
def plan_closing_entry(retained_earnings, owners_draw, paid_in_capital):
    """Return the journal-entry lines, or None when there is nothing to post."""
    re_ = to_cents(retained_earnings)
    owners = to_cents(owners_draw)
    capital = to_cents(paid_in_capital)
    kind, a, b = plan_cents(cents(re_), cents(owners), cents(capital))
    if kind == RECLASSIFY:
        return [EntryLine("owners_draw", "Debit", dollars(a)),
                EntryLine("paid_in_capital", "Credit", dollars(a))]
    if kind == NOTHING:
        return None
    if kind == INSUFFICIENT:
        draw = -owners
        raise InsufficientCapitalError(
            f"The Owner's Draw account ({draw}) exceeds available capital "
            f"(retained earnings {re_} + paid-in capital {capital}). "
            "Please check account settings and previous year-end closings.")
    lines = [EntryLine("retained_earnings", "Debit", dollars(a))]
    if b:
        lines.append(EntryLine("paid_in_capital", "Debit", dollars(b)))
    lines.append(EntryLine("owners_draw", "Credit", dollars(a + b)))
    return lines
```
with `cents(d) = int(d * 100)` (exact: `to_cents` already refused sub-cent
input) and `dollars(n) = Decimal(n).scaleb(-2)` (two decimal places, so
`Decimal(30000)` prints as `300.00`).
