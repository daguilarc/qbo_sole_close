/-
Formal model of the sole-proprietor Owner's Draw close in `qbo_sole_close.py`.

Built on **Pacioli** — "A verified core of accounting mechanics in Lean 4"
  https://github.com/agpalindrome/pacioli  (commit 06b1e85bd0339fe572dda5793dd7b8be53de7d54)
  Copyright 2026 Otto Hermann, licensed under the Apache License, Version 2.0.
Pacioli is used unmodified as a Lake dependency (see lakefile.toml); none of its
source is copied here. From it this model uses:
  * `Entry` / `EntryType`: an entry is a nonnegative magnitude plus a direction;
  * `Transaction`: entries bundled with a proof that debits equal credits, so an
    unbalanced closing entry cannot be constructed at all;
  * `AccountClass` / `accounting_equation_differential`: the accounting equation,
    used to show the close leaves total equity unchanged.

Background: the bookkeeping Pacioli encodes is the construction described in
D. Ellerman, "On Double-Entry Bookkeeping: The Mathematical Treatment",
Accounting Education 23(5):483–501, 2014 (doi:10.1080/09639284.2014.949803;
preprint arXiv:1407.1898). There a T-account is a pair of unsigned numbers
[debits // credits], the pairs form a group of differences (the "Pacioli
group"), and a transaction balances when its T-terms sum to a zero-term. Each
Pacioli `Entry` is a T-term with one side zero, and `Transaction.balanced`
(debits equal credits) is that zero-term condition. The paper's vector form
corresponds to Pacioli checking balance separately for every currency. This
model uses one currency and does not build the group itself.

Inputs are Balance Sheet balances in whole cents (`Int`, credit balances positive,
so the Owner's Draw balance is negative when the owner withdrew cash). The
implementation refuses sub-cent input (`to_cents` in `qbo_sole_close.py`) rather
than rounding, so every value reaching this model is an exact number of cents.
Outputs are Pacioli magnitudes (`ℕ` cents).

The Python implementation is not generated from this model. `Spec` (below)
states what R3–R6, R7′, R8 and R9 say about one outcome; R13 and R14 prove an
outcome meets `Spec` exactly when it is `plan`'s, and R3–R9 are derived from
that. `closing_rule.py` restates the same conditions as Nagini `Assert`s, and
Nagini proves the Python rule `plan_cents` meets them for every input
(`nagini closing_rule.py`, run by test_qbo_sole_close.py). The setup page's
account rule works the same way: `AcceptSpec` describes each verdict, S2 and S3
prove a verdict meets it exactly when it is `accept`'s, and Nagini proves the
Python `accept_code` meets it.
-/
import Pacioli

open Pacioli

namespace QboSoleClose

/-- The three accounts the close touches. -/
inductive Acct where
  | retainedEarnings
  | paidInCapital
  | ownersDraw
  deriving DecidableEq, Repr

/-- Chart-of-accounts judgment (Pacioli's `classify` seam): all three are equity.
Owner's Draw is a contra-equity account; under Pacioli's net-pool semantics it
is assigned to the pool it reduces. Ruled by the owner of this repo, 2026-11-11.
`transaction_equity_unchanged` (and so R2 and R11) depends on this judgment. -/
def classify : Acct → AccountClass := fun _ => .claim .equity

/-- Entries in one currency (`Unit`), cents (`ℕ`), with no timestamp (`Unit`). -/
abbrev E := Entry Acct Unit ℕ Unit

/-- The closing entry: Dr Retained Earnings `fromRE`, Dr Paid-In Capital
`fromCap`, Cr Owner's Draw `fromRE + fromCap`. (`qbo_sole_close.py` omits the
Paid-In Capital line when `fromCap = 0`.) -/
def closingEntries (fromRE fromCap : ℕ) : List E :=
  [⟨.retainedEarnings, (), fromRE, .debit, ()⟩,
   ⟨.paidInCapital, (), fromCap, .debit, ()⟩,
   ⟨.ownersDraw, (), fromRE + fromCap, .credit, ()⟩]

/-- The closing entry as a Pacioli `Transaction`. Constructing it requires the
proof that debits equal credits; this is where balance is enforced. -/
def closingTxn (fromRE fromCap : ℕ) : Transaction Acct Unit ℕ Unit :=
  ⟨closingEntries fromRE fromCap, by
    intro c; cases c; simp [closingEntries, totalDebits, totalCredits]⟩

/-- Judgment: a credit balance in Owner's Draw is owner contributions and is
closed to Paid-In Capital. Ruled by the owner of this repo, 2026-11-15. -/
abbrev positiveDrawIsContribution (draw : Int) : Prop := draw > 0

/-- The reclassification entry: Dr Owner's Draw `a`, Cr Paid-In Capital `a`. -/
def reclassEntries (a : ℕ) : List E :=
  [⟨.ownersDraw, (), a, .debit, ()⟩,
   ⟨.paidInCapital, (), a, .credit, ()⟩]

/-- The reclassification entry as a Pacioli `Transaction`. -/
def reclassTxn (a : ℕ) : Transaction Acct Unit ℕ Unit :=
  ⟨reclassEntries a, by
    intro c; cases c; simp [reclassEntries, totalDebits, totalCredits]⟩

inductive Outcome where
  | nothing                     -- post no entry
  | insufficient                -- error: draw exceeds available capital
  | post (fromRE fromCap : ℕ)   -- post `closingTxn fromRE fromCap`
  | reclassify (amt : ℕ)        -- post `reclassTxn amt`
  deriving DecidableEq, Repr

/-- The closing rule. -/
def plan (re draw cap : Int) : Outcome :=
  if positiveDrawIsContribution draw then .reclassify draw.toNat
  else if re ≤ 0 ∨ -draw ≤ 0 then .nothing
  else if -draw > re ∧ -draw - re > cap then .insufficient
  else .post (min re (-draw)).toNat (-draw - min re (-draw)).toNat

/-! ## Transactions: balance and equity (R1, R12, R2, R11) -/

/-- Every Pacioli `Transaction` on `Acct` leaves total equity unchanged: equity
increases exactly as much as it decreases. Pacioli's
`accounting_equation_differential` says asset change = claim change; `classify`
makes every `Acct` account a claim, so no asset entry exists and the asset change
is zero. Depends on the judgment `classify`. -/
theorem transaction_equity_unchanged (t : Transaction Acct Unit ℕ Unit) :
    claimIncrease classify () t.entries = claimDecrease classify () t.entries := by
  have h := accounting_equation_differential classify t ()
  have no_assets : assetEntries classify t.entries = [] := by
    simp [assetEntries, classify, AccountClass.isAsset]
  simp only [assetIncrease, assetDecrease, no_assets, totalBy_nil, zero_add, add_zero] at h
  exact h.symm

/-- R1: every closing entry balances (debits = credits). This is Pacioli's
`Transaction.balanced` invariant, which holds by construction. -/
theorem balances (a b : ℕ) :
    totalDebits () (closingTxn a b).entries = totalCredits () (closingTxn a b).entries :=
  (closingTxn a b).balanced ()

/-- R12: every reclassification entry balances (debits = credits), by
Pacioli's `Transaction.balanced` invariant, as R1 for the closing entry. -/
theorem reclass_balances (a : ℕ) :
    totalDebits () (reclassTxn a).entries = totalCredits () (reclassTxn a).entries :=
  (reclassTxn a).balanced ()

/-- R2: the close only moves amounts between equity accounts, so total equity is
unchanged. Depends on the judgment `classify`. -/
theorem equity_unchanged (a b : ℕ) :
    claimIncrease classify () (closingTxn a b).entries
      = claimDecrease classify () (closingTxn a b).entries :=
  transaction_equity_unchanged (closingTxn a b)

/-- R11: the reclassification only moves an amount between equity accounts, so
total equity is unchanged (as R2). Depends on the judgment `classify`. -/
theorem reclass_equity_unchanged (a : ℕ) :
    claimIncrease classify () (reclassTxn a).entries
      = claimDecrease classify () (reclassTxn a).entries :=
  transaction_equity_unchanged (reclassTxn a)

/-! ## The closing rule's specification -/

/-- What a posted outcome `.post a b` promises (R3–R6). `a` is taken from
Retained Earnings and `b` from Paid-In Capital, both in cents. -/
structure Posting (re draw cap : Int) (a b : ℕ) : Prop where
  /-- R3 -/
  draw_zeroed : draw + (a : Int) + (b : Int) = 0
  /-- R4 -/
  re_amount_positive : 0 < a
  /-- R4 -/
  re_stays_nonneg : re - (a : Int) ≥ 0
  /-- R5 -/
  capital_stays_nonneg : b > 0 → cap - (b : Int) ≥ 0
  /-- R6 -/
  re_used_first : b > 0 → (a : Int) = re

/-- What the closing rule must do with the balances `re draw cap`: the condition
under which each kind of outcome is valid, one clause per constructor. It names
the judgment `positiveDrawIsContribution`. `closing_rule.py` transcribes the
same conditions as the `Assert`s in `closing_rule_spec`, which Nagini proves
`plan_cents` meets for every input. `Spec` never mentions `plan`. -/
def Spec (re draw cap : Int) (o : Outcome) : Prop :=
  match o with
  | .nothing =>                                                   -- R7′
      ¬ positiveDrawIsContribution draw ∧ (re ≤ 0 ∨ draw = 0)
  | .insufficient =>                                              -- R8
      re > 0 ∧ -draw > re ∧ -draw - re > cap
  | .reclassify a =>                                              -- R9
      positiveDrawIsContribution draw ∧ (a : Int) = draw
  | .post a b => Posting re draw cap a b

/-- R13: the rule meets its specification. -/
theorem plan_meets_spec (re draw cap : Int) : Spec re draw cap (plan re draw cap) := by
  -- `split_ifs` makes one goal per branch of `plan`; linear arithmetic (`omega`)
  -- proves each. The `.post` branch is a `Posting`, so each of its 5 fields is a goal.
  unfold plan
  split_ifs <;> simp only [Spec, positiveDrawIsContribution] at * <;>
    first | omega | exact ⟨by omega, by omega, by omega, by omega, by omega⟩

/-- R14: only the rule meets it: any outcome satisfying `Spec` is the one `plan`
gives. -/
theorem spec_unique (re draw cap : Int) (o : Outcome) (h : Spec re draw cap o) :
    o = plan re draw cap := by
  unfold plan
  cases o with
  | nothing => simp only [Spec, positiveDrawIsContribution] at h; split_ifs <;> first | rfl | omega
  | insufficient => simp only [Spec] at h; split_ifs <;> first | rfl | omega
  | reclassify a =>
    simp only [Spec, positiveDrawIsContribution] at h
    split_ifs <;> (congr 1; omega)
  | post a b =>
    obtain ⟨draw_zeroed, re_positive, re_nonneg, cap_nonneg, re_first⟩ := h
    split_ifs <;> first | omega | (simp only [Outcome.post.injEq]; constructor <;> omega)

/-- R13 and R14 together. -/
theorem spec_iff_plan (re draw cap : Int) (o : Outcome) :
    Spec re draw cap o ↔ o = plan re draw cap :=
  ⟨spec_unique re draw cap o, fun h => h ▸ plan_meets_spec re draw cap⟩

/-! ## The closing rule's requirements, derived from `Spec` -/

/-- A posted outcome's full list of promises, from `plan_meets_spec`. -/
theorem posting_of_plan {re draw cap : Int} {a b : ℕ} (h : plan re draw cap = .post a b) :
    Posting re draw cap a b := by
  have meets_spec := plan_meets_spec re draw cap
  rwa [h] at meets_spec   -- `Spec … (.post a b)` unfolds to `Posting … a b`

/-- R3: the credit to Owner's Draw equals the draw, so the account closes to zero. -/
theorem draw_zeroed {re draw cap : Int} {a b : ℕ} (h : plan re draw cap = .post a b) :
    draw + ((a + b : ℕ) : Int) = 0 := by
  have := (posting_of_plan h).draw_zeroed
  omega

/-- R4: Retained Earnings is reduced by a positive amount and never below zero. -/
theorem re_stays_nonneg {re draw cap : Int} {a b : ℕ} (h : plan re draw cap = .post a b) :
    0 < a ∧ re - a ≥ 0 :=
  ⟨(posting_of_plan h).re_amount_positive, (posting_of_plan h).re_stays_nonneg⟩

/-- R5: when Paid-In Capital is drawn down, it never goes below zero. -/
theorem capital_stays_nonneg {re draw cap : Int} {a b : ℕ} (h : plan re draw cap = .post a b) :
    b > 0 → cap - b ≥ 0 :=
  (posting_of_plan h).capital_stays_nonneg

/-- R6: capital is touched only after Retained Earnings is used up; otherwise the
remainder of Retained Earnings stays where it is. `Posting` states only the first
half. The second follows because `b` is a natural number: if `a < re`, then `b > 0`
would force `a = re`, so `b = 0`. -/
theorem capital_only_after_re {re draw cap : Int} {a b : ℕ} (h : plan re draw cap = .post a b) :
    (b > 0 → (a : Int) = re) ∧ ((a : Int) < re → b = 0) := by
  have re_used_first := (posting_of_plan h).re_used_first
  refine ⟨re_used_first, fun a_below_re => ?_⟩
  by_contra b_ne_zero
  have := re_used_first (Nat.pos_of_ne_zero b_ne_zero)
  omega

/-- R7′: nothing is posted exactly when the draw is not a contribution and
retained earnings ≤ 0 or there are no draws. -/
theorem nothing_iff (re draw cap : Int) :
    plan re draw cap = .nothing ↔
      (¬ positiveDrawIsContribution draw ∧ (re ≤ 0 ∨ draw = 0)) :=
  (eq_comm.trans (spec_iff_plan re draw cap .nothing).symm)

/-- R8: the error fires exactly when retained earnings is positive, the draw exceeds
it, and the shortfall exceeds Paid-In Capital. A negative capital balance alone is not an error. -/
theorem insufficient_iff (re draw cap : Int) :
    plan re draw cap = .insufficient ↔ (re > 0 ∧ -draw > re ∧ -draw - re > cap) :=
  (eq_comm.trans (spec_iff_plan re draw cap .insufficient).symm)

/-- R9: a reclassification is planned exactly when the draw is a contribution,
and its amount is the draw balance. -/
theorem reclassify_iff (re draw cap : Int) (a : ℕ) :
    plan re draw cap = .reclassify a ↔
      (positiveDrawIsContribution draw ∧ (a : Int) = draw) :=
  (eq_comm.trans (spec_iff_plan re draw cap (.reclassify a)).symm)

/-- R10: the reclassification zeroes Owner's Draw. -/
theorem reclass_zeroes_draw {re draw cap : Int} {a : ℕ}
    (h : plan re draw cap = .reclassify a) :
    positiveDrawIsContribution draw ∧ draw - (a : Int) = 0 := by
  have := (reclassify_iff re draw cap a).1 h
  exact ⟨this.1, by omega⟩

/-! ## Setup page: which accounts may be saved -/

/-- Judgment: Owner's Draw and Paid-In Capital are two different equity
accounts, neither of them Retained Earnings. Ruled by the owner of this repo,
2026-11-15. Accounts are QuickBooks account Ids; `none` means not chosen. -/
def separateAccounts (draw cap : Option ℕ) (equity : List ℕ) (re : ℕ) : Prop :=
  ∃ d c, draw = some d ∧ cap = some c ∧ d ≠ c ∧ d ≠ re ∧ c ≠ re ∧ d ∈ equity ∧ c ∈ equity

/-- Judgment: an Owner's Draw account with a positive (credit) balance must be
confirmed before it is saved, since a positive balance is unusual for a draw
account and suggests the wrong account was picked. Ruled by the owner of this
repo, 2026-11-15. -/
abbrev drawNeedsConfirmation (bal : Int) : Prop := bal > 0

inductive Problem where
  | ok | missing | same | retainedEarnings | notEquity | unconfirmedPositiveDraw
  deriving DecidableEq, Repr

/-- What the setup page says about a selection, checked in this order. -/
def accept (draw cap : Option ℕ) (equity : List ℕ) (re : ℕ) (drawBal : Int)
    (confirmed : Bool) : Problem :=
  match draw, cap with
  | some d, some c =>
    if d = c then .same
    else if d = re ∨ c = re then .retainedEarnings
    else if d ∉ equity ∨ c ∉ equity then .notEquity
    else if drawNeedsConfirmation drawBal ∧ confirmed = false then .unconfirmedPositiveDraw
    else .ok
  | _, _ => .missing

/-- S1: a selection is saved exactly when the accounts are separate equity
accounts and any positive draw balance has been confirmed. -/
theorem accept_ok_iff (draw cap : Option ℕ) (equity : List ℕ) (re : ℕ) (drawBal : Int)
    (confirmed : Bool) :
    accept draw cap equity re drawBal confirmed = .ok ↔
      separateAccounts draw cap equity re ∧ (¬ drawNeedsConfirmation drawBal ∨ confirmed = true) := by
  cases draw <;> cases cap <;> simp [accept, separateAccounts]
  rename_i d c
  by_cases h1 : d = c <;> by_cases h2 : d = re ∨ c = re <;>
    by_cases h3 : d ∉ equity ∨ c ∉ equity <;> cases confirmed <;> simp_all <;> tauto

/-- What each setup-page verdict means, one clause per `Problem`. The last clause
is S1. -/
def AcceptSpec (draw cap : Option ℕ) (equity : List ℕ) (re : ℕ) (drawBal : Int)
    (confirmed : Bool) (p : Problem) : Prop :=
  (p = .missing ↔ (draw = none ∨ cap = none)) ∧
  (p = .same ↔ ∃ d c, draw = some d ∧ cap = some c ∧ d = c) ∧
  (p = .retainedEarnings ↔ ∃ d c, draw = some d ∧ cap = some c ∧ d ≠ c ∧ (d = re ∨ c = re)) ∧
  (p = .notEquity ↔ ∃ d c, draw = some d ∧ cap = some c ∧ d ≠ c ∧ d ≠ re ∧ c ≠ re ∧
      (d ∉ equity ∨ c ∉ equity)) ∧
  (p = .unconfirmedPositiveDraw ↔
      separateAccounts draw cap equity re ∧ drawNeedsConfirmation drawBal ∧ confirmed = false) ∧
  (p = .ok ↔
      separateAccounts draw cap equity re ∧ (¬ drawNeedsConfirmation drawBal ∨ confirmed = true))

/-- S2: the setup page's verdict meets `AcceptSpec`. -/
theorem accept_meets_spec (draw cap : Option ℕ) (equity : List ℕ) (re : ℕ) (drawBal : Int)
    (confirmed : Bool) : AcceptSpec draw cap equity re drawBal confirmed
      (accept draw cap equity re drawBal confirmed) := by
  refine ⟨?_, ?_, ?_, ?_, ?_, accept_ok_iff draw cap equity re drawBal confirmed⟩ <;>
  cases draw <;> cases cap <;> simp only [accept] <;> (try split_ifs) <;>
    simp_all [separateAccounts] <;> tauto

/-- S3: only the setup page's verdict meets it. With S2, a verdict meets
`AcceptSpec` exactly when it is the one `accept` gives. -/
theorem acceptSpec_unique (draw cap : Option ℕ) (equity : List ℕ) (re : ℕ) (drawBal : Int)
    (confirmed : Bool) (p : Problem) (h : AcceptSpec draw cap equity re drawBal confirmed p) :
    p = accept draw cap equity re drawBal confirmed := by
  obtain ⟨m1, s1, r1, n1, u1, o1⟩ := h
  obtain ⟨m2, s2, r2, n2, u2, o2⟩ := accept_meets_spec draw cap equity re drawBal confirmed
  cases p
  · exact (o2.2 (o1.1 rfl)).symm
  · exact (m2.2 (m1.1 rfl)).symm
  · exact (s2.2 (s1.1 rfl)).symm
  · exact (r2.2 (r1.1 rfl)).symm
  · exact (n2.2 (n1.1 rfl)).symm
  · exact (u2.2 (u1.1 rfl)).symm

end QboSoleClose
