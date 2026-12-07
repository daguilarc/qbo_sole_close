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
import QboRule

open Pacioli

namespace QboSoleClose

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

/-- The reclassification entry: Dr Owner's Draw `a`, Cr Paid-In Capital `a`. -/
def reclassEntries (a : ℕ) : List E :=
  [⟨.ownersDraw, (), a, .debit, ()⟩,
   ⟨.paidInCapital, (), a, .credit, ()⟩]

/-- The reclassification entry as a Pacioli `Transaction`. -/
def reclassTxn (a : ℕ) : Transaction Acct Unit ℕ Unit :=
  ⟨reclassEntries a, by
    intro c; cases c; simp [reclassEntries, totalDebits, totalCredits]⟩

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

/-! ## The journal lines are Pacioli's entries -/

/-- A journal line as a Pacioli entry. -/
def Line.toEntry (l : Line) : E :=
  ⟨l.acct, (), l.cents,
    match l.side with
    | .debit => .debit
    | .credit => .credit,
   ()⟩

/-- L1: the reclassification lines are exactly `reclassEntries`. -/
theorem lines_reclassify (a : ℕ) :
    (lines (.reclassify a)).map Line.toEntry = reclassEntries a := by
  simp [lines, Line.toEntry, reclassEntries]

/-- L2: with a Paid-In Capital amount, the closing lines are exactly `closingEntries`. -/
theorem lines_post_with_capital (a b : ℕ) (h : 0 < b) :
    (lines (.post a b)).map Line.toEntry = closingEntries a b := by
  have hb : b ≠ 0 := by omega
  simp [lines, hb, Line.toEntry, closingEntries]

/-- L3: with none, they are `closingEntries` without its Paid-In Capital line. -/
theorem lines_post_without_capital (a : ℕ) :
    (lines (.post a 0)).map Line.toEntry =
      (closingEntries a 0).filter (fun e => decide (e.account ≠ .paidInCapital)) := by
  simp [lines, Line.toEntry, closingEntries]

/-- L4: whatever the outcome, its lines are the entries of a Pacioli `Transaction`, so
they balance. -/
theorem lines_form_transaction (o : Outcome) :
    ∃ t : Transaction Acct Unit ℕ Unit, t.entries = (lines o).map Line.toEntry := by
  cases o with
  | nothing =>
    exact ⟨⟨[], by intro c; simp [totalDebits, totalCredits]⟩, by simp [lines]⟩
  | insufficient =>
    exact ⟨⟨[], by intro c; simp [totalDebits, totalCredits]⟩, by simp [lines]⟩
  | reclassify a => exact ⟨reclassTxn a, (lines_reclassify a).symm⟩
  | post a b =>
    by_cases hb : b = 0
    · subst hb
      refine ⟨⟨(lines (.post a 0)).map Line.toEntry, ?_⟩, rfl⟩
      intro c; cases c
      simp [lines, Line.toEntry, totalDebits, totalCredits]
    · exact ⟨closingTxn a b, (lines_post_with_capital a b (by omega)).symm⟩

/-- L5: whatever the outcome, posting its lines leaves total equity unchanged. Depends
on the judgment `classify`. -/
theorem lines_equity_unchanged (o : Outcome) :
    claimIncrease classify () ((lines o).map Line.toEntry)
      = claimDecrease classify () ((lines o).map Line.toEntry) := by
  obtain ⟨t, ht⟩ := lines_form_transaction o
  rw [← ht]
  exact transaction_equity_unchanged t

/-! ## Amount text -/

/-- The text after the whole digits: nothing, or `.` and the decimal digits. -/
def fracText : Option (List Char) → List Char
  | none => []
  | some d => '.' :: d

/-- The cents of the unsigned amount: whole digits times 100, plus the decimal digits
(`.5` is 50 cents, `.05` is 5). -/
def magnitude (whole : List Char) (frac : Option (List Char)) : Nat :=
  digitsVal whole * 100 +
    (match frac with
     | none => 0
     | some d => digitsVal d * (if d.length = 1 then 10 else 1))

/-- The text of an amount: an optional `-`, the whole digits, then the decimal part. -/
def amountText (neg : Bool) (whole : List Char) (frac : Option (List Char)) : List Char :=
  (if neg then ['-'] else []) ++ (whole ++ fracText frac)

/-- The cents that text spells, negated after a `-`. -/
def amountCents (neg : Bool) (whole : List Char) (frac : Option (List Char)) : Int :=
  if neg then -(magnitude whole frac : Int) else (magnitude whole frac : Int)

/-- The plain format QuickBooks writes: blank (0), or `-`? digits (`.` one or two
digits)?, ASCII digits only. `v` is its value in cents. -/
def PlainAmount (cs : List Char) (v : Int) : Prop :=
  (cs = [] ∧ v = 0) ∨
  ∃ (neg : Bool) (whole : List Char) (frac : Option (List Char)),
    Digits whole ∧ (∀ d, frac = some d → Digits d ∧ d.length ≤ 2) ∧
    cs = amountText neg whole frac ∧ v = amountCents neg whole frac

/-- Sub-cent text: the plain shape but with three or more decimal digits. -/
def SubCentAmount (cs : List Char) : Prop :=
  ∃ (neg : Bool) (whole d : List Char),
    Digits whole ∧ Digits d ∧ 2 < d.length ∧ cs = amountText neg whole (some d)

/-- A0a: the parser's digits are exactly the ASCII characters `0` to `9`, so no other
script's digits (Arabic-Indic, full-width, ...) are read. -/
theorem isDigit_iff (c : Char) : isDigit c = true ↔ ('0' ≤ c ∧ c ≤ '9') := by
  unfold isDigit
  rw [decide_eq_true_iff, Char.le_def, Char.le_def, UInt32.le_iff_toNat_le, UInt32.le_iff_toNat_le]
  exact Iff.rfl


theorem digitsVal_foldl (ds : List Char) (acc : Nat) :
    ds.foldl (fun acc c => acc * 10 + (c.toNat - 48)) acc =
      acc * 10 ^ ds.length + digitsVal ds := by
  induction ds generalizing acc with
  | nil => simp [digitsVal]
  | cons c ds ih =>
    have h1 := ih (acc * 10 + (c.toNat - 48))
    have h2 := ih (c.toNat - 48)
    simp only [List.foldl_cons, List.length_cons, digitsVal, Nat.zero_mul, Nat.zero_add] at *
    rw [h1, h2, Nat.pow_succ, Nat.add_mul, Nat.mul_assoc, Nat.mul_comm (10 ^ ds.length) 10, Nat.add_assoc]


/-- A0b: a digit string spells its number place by place: the first digit counts
for its place value, and the rest spell what remains. -/
theorem digitsVal_cons (c : Char) (ds : List Char) :
    digitsVal (c :: ds) = (c.toNat - 48) * 10 ^ ds.length + digitsVal ds := by
  have := digitsVal_foldl ds (c.toNat - 48)
  simpa [digitsVal] using this

/-- `splitDigits` returns a split of the text: the digits, then a rest that does not
start with a digit. -/
theorem splitDigits_spec (cs : List Char) :
    (splitDigits cs).1 ++ (splitDigits cs).2 = cs ∧
    (∀ c ∈ (splitDigits cs).1, isDigit c = true) ∧
    (∀ c r, (splitDigits cs).2 = c :: r → isDigit c = false) := by
  induction cs with
  | nil => simp [splitDigits]
  | cons c cs ih =>
    unfold splitDigits
    by_cases h : isDigit c = true
    · simp only [h, if_true]
      obtain ⟨i1, i2, i3⟩ := ih
      refine ⟨by simp [i1], ?_, i3⟩
      intro x hx
      rcases List.mem_cons.1 hx with rfl | hx
      · exact h
      · exact i2 x hx
    · simp [h]

/-- Conversely, digits followed by a rest that does not start with a digit split
there. -/
theorem splitDigits_append (w r : List Char) (hw : ∀ c ∈ w, isDigit c = true)
    (hr : ∀ c r', r = c :: r' → isDigit c = false) : splitDigits (w ++ r) = (w, r) := by
  induction w with
  | nil =>
    cases r with
    | nil => simp [splitDigits]
    | cons c r' => simp [splitDigits, hr c r' rfl]
  | cons c w ih =>
    have hc : isDigit c = true := hw c (by simp)
    have := ih (fun x hx => hw x (by simp [hx]))
    simp [splitDigits, hc, this]

theorem fracText_head (frac : Option (List Char)) :
    ∀ c r, fracText frac = c :: r → isDigit c = false := by
  intro c r h
  cases frac with
  | none => simp [fracText] at h
  | some d =>
    simp [fracText] at h
    obtain ⟨rfl, -⟩ := h
    decide

/-- What `parseMagnitude` accepts. -/
theorem parseMagnitude_ok_iff (cs : List Char) (n : Nat) :
    parseMagnitude cs = .ok n ↔
      ∃ (whole : List Char) (frac : Option (List Char)),
        Digits whole ∧ (∀ d, frac = some d → Digits d ∧ d.length ≤ 2) ∧
        cs = whole ++ fracText frac ∧ n = magnitude whole frac := by
  constructor
  · intro h
    obtain ⟨hcat, hdig, hnd⟩ := splitDigits_spec cs
    unfold parseMagnitude at h
    generalize hp : splitDigits cs = p at *
    obtain ⟨w, r⟩ := p
    simp only at *
    by_cases hw : w = []
    · simp [hw] at h
    · cases r with
      | nil =>
        simp [hw] at h
        refine ⟨w, none, ⟨hw, hdig⟩, by simp, by simpa [fracText] using hcat.symm, ?_⟩
        simp [magnitude, ← h]
      | cons c r =>
        have hc := hnd c r rfl
        by_cases hdot : c = '.'
        · subst hdot
          by_cases hd : Digits r
          · by_cases h1 : r.length = 1
            · simp [hw, hd, h1] at h
              refine ⟨w, some r, ⟨hw, hdig⟩, ?_, by simpa [fracText] using hcat.symm, ?_⟩
              · intro d hd'; cases hd'; exact ⟨hd, by omega⟩
              · simp [magnitude, h1, ← h]
            · by_cases h2 : r.length = 2
              · simp [hw, hd, h2] at h
                refine ⟨w, some r, ⟨hw, hdig⟩, ?_, by simpa [fracText] using hcat.symm, ?_⟩
                · intro d hd'; cases hd'; exact ⟨hd, by omega⟩
                · simp [magnitude, h1, ← h]
              · simp [hw, hd, h1, h2] at h
          · simp [hw, hd] at h
        · simp [hw, hdot] at h
  · rintro ⟨whole, frac, ⟨hne, hdig⟩, hfrac, rfl, rfl⟩
    have hs := splitDigits_append whole (fracText frac) hdig (fracText_head frac)
    unfold parseMagnitude
    rw [hs]
    cases frac with
    | none => simp [hne, fracText, magnitude]
    | some d =>
      obtain ⟨⟨hdne, hddig⟩, hlen⟩ := hfrac d rfl
      have hdd : Digits d := ⟨hdne, hddig⟩
      have hl : d.length ≠ 0 := fun h => hdne (List.length_eq_zero_iff.1 h)
      by_cases h1 : d.length = 1
      · simp [hne, fracText, hdd, h1, magnitude]
      · have h2 : d.length = 2 := by omega
        simp [hne, fracText, hdd, h2, magnitude]

/-- What `parseMagnitude` refuses as sub-cent. -/
theorem parseMagnitude_subCent_iff (cs : List Char) :
    parseMagnitude cs = .error .subCent ↔
      ∃ (whole d : List Char), Digits whole ∧ Digits d ∧ 2 < d.length ∧
        cs = whole ++ fracText (some d) := by
  constructor
  · intro h
    obtain ⟨hcat, hdig, hnd⟩ := splitDigits_spec cs
    unfold parseMagnitude at h
    generalize hp : splitDigits cs = p at *
    obtain ⟨w, r⟩ := p
    simp only at *
    by_cases hw : w = []
    · simp [hw] at h
    · cases r with
      | nil => simp [hw] at h
      | cons c r =>
        by_cases hdot : c = '.'
        · subst hdot
          by_cases hd : Digits r
          · by_cases h1 : r.length = 1
            · simp [hw, hd, h1] at h
            · by_cases h2 : r.length = 2
              · simp [hw, hd, h2] at h
              · have hl : r.length ≠ 0 := fun h0 => hd.1 (List.length_eq_zero_iff.1 h0)
                exact ⟨w, r, ⟨hw, hdig⟩, hd, by omega, by simpa [fracText] using hcat.symm⟩
          · simp [hw, hd] at h
        · simp [hw, hdot] at h
  · rintro ⟨whole, d, ⟨hne, hdig⟩, hd, hlen, rfl⟩
    have hs := splitDigits_append whole (fracText (some d)) hdig (fracText_head (some d))
    unfold parseMagnitude
    rw [hs]
    have h1 : d.length ≠ 1 := by omega
    have h2 : d.length ≠ 2 := by omega
    simp [hne, fracText, hd, h1, h2]

theorem parseAmount_neg (rest : List Char) :
    parseAmount ('-' :: rest) = (parseMagnitude rest).map fun n => -(n : Int) := rfl

theorem parseAmount_unsigned (c : Char) (tl : List Char) (hc : c ≠ '-') :
    parseAmount (c :: tl) = (parseMagnitude (c :: tl)).map fun n => (n : Int) := by
  simp [parseAmount, hc]

/-- A1: the parser accepts exactly the plain format and returns its value in cents. -/
theorem parseAmount_ok_iff (cs : List Char) (v : Int) :
    parseAmount cs = .ok v ↔ PlainAmount cs v := by
  constructor
  · intro h
    cases cs with
    | nil =>
      simp [parseAmount] at h
      exact Or.inl ⟨rfl, h.symm⟩
    | cons c tl =>
      by_cases hc : c = '-'
      · subst hc
        rw [parseAmount_neg] at h
        cases hm : parseMagnitude tl with
        | error e => simp [hm, Except.map] at h
        | ok n =>
          simp [hm, Except.map] at h
          obtain ⟨whole, frac, hw, hf, htl, hn⟩ := (parseMagnitude_ok_iff tl n).1 hm
          exact Or.inr ⟨true, whole, frac, hw, hf, by simp [amountText, htl],
            by simp [amountCents, ← hn, ← h]⟩
      · rw [parseAmount_unsigned c tl hc] at h
        cases hm : parseMagnitude (c :: tl) with
        | error e => simp [hm, Except.map] at h
        | ok n =>
          simp [hm, Except.map] at h
          obtain ⟨whole, frac, hw, hf, htl, hn⟩ := (parseMagnitude_ok_iff _ n).1 hm
          exact Or.inr ⟨false, whole, frac, hw, hf, by simp [amountText, htl],
            by simp [amountCents, ← hn, ← h]⟩
  · rintro (⟨rfl, rfl⟩ | ⟨neg, whole, frac, hw, hf, rfl, rfl⟩)
    · rfl
    · have hm := (parseMagnitude_ok_iff (whole ++ fracText frac) (magnitude whole frac)).2
        ⟨whole, frac, hw, hf, rfl, rfl⟩
      cases neg
      · obtain ⟨hne, hdig⟩ := hw
        cases whole with
        | nil => exact absurd rfl hne
        | cons c tl =>
          have hc : c ≠ '-' := by
            have := hdig c (by simp)
            intro h; subst h; simp [isDigit] at this
          simp only [amountText, amountCents, List.cons_append, List.nil_append, Bool.false_eq_true,
            if_false] at hm ⊢
          rw [parseAmount_unsigned c _ hc]
          simp_all [Except.map]
      · simp only [amountText, amountCents, if_true, List.singleton_append]
        rw [parseAmount_neg, hm]
        rfl

/-- A2: it refuses with `subCent` exactly the sub-cent text. -/
theorem parseAmount_subCent_iff (cs : List Char) :
    parseAmount cs = .error .subCent ↔ SubCentAmount cs := by
  constructor
  · intro h
    cases cs with
    | nil => simp [parseAmount] at h
    | cons c tl =>
      by_cases hc : c = '-'
      · subst hc
        rw [parseAmount_neg] at h
        cases hm : parseMagnitude tl with
        | ok n => simp [hm, Except.map] at h
        | error e =>
          simp [hm, Except.map] at h
          subst h
          obtain ⟨whole, d, hw, hd, hl, htl⟩ := (parseMagnitude_subCent_iff tl).1 hm
          exact ⟨true, whole, d, hw, hd, hl, by simp [amountText, fracText, htl]⟩
      · rw [parseAmount_unsigned c tl hc] at h
        cases hm : parseMagnitude (c :: tl) with
        | ok n => simp [hm, Except.map] at h
        | error e =>
          simp [hm, Except.map] at h
          subst h
          obtain ⟨whole, d, hw, hd, hl, htl⟩ := (parseMagnitude_subCent_iff _).1 hm
          exact ⟨false, whole, d, hw, hd, hl, by simp [amountText, fracText, htl]⟩
  · rintro ⟨neg, whole, d, hw, hd, hl, rfl⟩
    have hm := (parseMagnitude_subCent_iff (whole ++ fracText (some d))).2 ⟨whole, d, hw, hd, hl, rfl⟩
    cases neg
    · obtain ⟨hne, hdig⟩ := hw
      cases whole with
      | nil => exact absurd rfl hne
      | cons c tl =>
        have hc : c ≠ '-' := by
          have := hdig c (by simp)
          intro h; subst h; simp [isDigit] at this
        simp only [amountText, List.cons_append, List.nil_append, Bool.false_eq_true,
          if_false] at hm ⊢
        rw [parseAmount_unsigned c _ hc]
        simp_all [Except.map]
    · simp only [amountText, if_true, List.singleton_append]
      rw [parseAmount_neg, hm]
      rfl

/-- A3: it refuses with `format` exactly what is neither plain nor sub-cent. -/
theorem parseAmount_format_iff (cs : List Char) :
    parseAmount cs = .error .format ↔
      ((¬ ∃ v, PlainAmount cs v) ∧ ¬ SubCentAmount cs) := by
  constructor
  · intro h
    refine ⟨fun ⟨v, hv⟩ => ?_, fun hs => ?_⟩
    · have := (parseAmount_ok_iff cs v).2 hv
      rw [h] at this; cases this
    · have := (parseAmount_subCent_iff cs).2 hs
      rw [h] at this; cases this
  · rintro ⟨h1, h2⟩
    cases h : parseAmount cs with
    | ok v => exact absurd ⟨v, (parseAmount_ok_iff cs v).1 h⟩ h1
    | error e =>
      cases e
      · exact absurd ((parseAmount_subCent_iff cs).1 h) h2
      · rfl

/-! ## Amount display text parses back -/

theorem digitChar_toNat (n : Nat) : (digitChar n).toNat = 48 + n % 10 := by
  have h : ∀ k, k < 10 →
      (['0', '1', '2', '3', '4', '5', '6', '7', '8', '9'].getD k '0').toNat = 48 + k := by decide
  exact h (n % 10) (by omega)

theorem digitChar_isDigit (n : Nat) : isDigit (digitChar n) = true := by
  unfold isDigit; rw [digitChar_toNat]; simp; omega

theorem digitsVal_append_one (ds : List Char) (c : Char) :
    digitsVal (ds ++ [c]) = digitsVal ds * 10 + (c.toNat - 48) := by
  simp [digitsVal, List.foldl_append]

theorem natDigits_spec (n : Nat) : digitsVal (natDigits n) = n ∧ Digits (natDigits n) := by
  induction n using Nat.strongRecOn with
  | _ n ih =>
    unfold natDigits
    by_cases h : n < 10
    · simp only [h, if_true]
      refine ⟨?_, by simp, ?_⟩
      · simp [digitsVal, digitChar_toNat]; omega
      · intro c hc; simp at hc; subst hc; exact digitChar_isDigit n
    · simp only [h, if_false]
      obtain ⟨i1, i2, i3⟩ := ih (n / 10) (by omega)
      refine ⟨?_, by simp, ?_⟩
      · rw [digitsVal_append_one, i1, digitChar_toNat]; omega
      · intro c hc
        simp at hc
        rcases hc with hc | rfl
        · exact i3 c hc
        · exact digitChar_isDigit n

/-- A4: the text the page shows for an amount (`showCents`) parses back, with
`parseAmount`, to exactly the same cents. So what Python displays is the number the
rule used. -/
theorem showCents_parses (v : Int) : parseAmount (showCents v) = .ok v := by
  rw [parseAmount_ok_iff]
  refine Or.inr ⟨decide (v < 0), natDigits (v.natAbs / 100),
    some [digitChar (v.natAbs % 100 / 10), digitChar v.natAbs], (natDigits_spec _).2, ?_, ?_, ?_⟩
  · intro d hd
    cases hd
    refine ⟨⟨by simp, ?_⟩, by simp⟩
    intro c hc
    simp only [List.mem_cons, List.not_mem_nil, or_false] at hc
    rcases hc with rfl | rfl <;> exact digitChar_isDigit _
  · simp [showCents, amountText, fracText]
  · have hn := (natDigits_spec (v.natAbs / 100)).1
    have h1 := digitChar_toNat (v.natAbs % 100 / 10)
    have h2 := digitChar_toNat v.natAbs
    have hd : digitsVal [digitChar (v.natAbs % 100 / 10), digitChar v.natAbs] = v.natAbs % 100 := by
      simp only [digitsVal, List.foldl_cons, List.foldl_nil]
      omega
    have hm : magnitude (natDigits (v.natAbs / 100))
        (some [digitChar (v.natAbs % 100 / 10), digitChar v.natAbs]) = v.natAbs := by
      have hl : [digitChar (v.natAbs % 100 / 10), digitChar v.natAbs].length = 2 := rfl
      rw [magnitude, hn, hl, if_neg (by decide), hd]
      omega
    simp only [amountCents, hm]
    by_cases hv : v < 0
    · simp [hv]; omega
    · simp [hv]; omega

end QboSoleClose
