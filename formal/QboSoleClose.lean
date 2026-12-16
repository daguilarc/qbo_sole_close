/-
Proofs about the sole-proprietor Owner's Draw close that `qbo_sole_close.py` runs through
the `qbo_rule` program.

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
so the Owner's Draw balance is negative when the owner withdrew cash). The program
refuses sub-cent input (`parseAmount` in `QboRule.lean`) rather than rounding, so
every value reaching this model is an exact number of cents. Outputs are Pacioli
magnitudes (`ℕ` cents).

The program `qbo_rule` runs the definitions in `QboRule.lean` (`plan`, `lines`,
`splitLines`, `accept`, `parseAmount`, `showCents`); this file imports that file and proves facts
about those same definitions, so no second copy exists. `Spec` (below) states what
R3–R6, R7′, R8, R9 and R18 say about one outcome; R13 and R14 prove an outcome meets
`Spec` exactly when it is `plan`'s, and R3–R9 are derived from that. The setup page's
account rule works the same way: `AcceptSpec` describes each verdict, and S2 and S3
prove a verdict meets it exactly when it is `accept`'s. L1–L5 prove the journal
lines are Pacioli's entries; AL1–AL6 prove that splitting them across sub-accounts
keeps every total and still balances; A0a–A4 prove the amount parser and the amount text.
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
`fromCap`, Cr Owner's Draw `fromRE + fromCap`. (The program's `lines` omit the
Paid-In Capital line when `fromCap = 0`; L3.) -/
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
the judgment `positiveDrawIsContribution`. `Spec` never mentions `plan`; R13 and
R14 tie the two together. -/
def Spec (re draw cap : Int) (o : Outcome) : Prop :=
  match o with
  | .nothing =>                                                   -- R7′
      re ≥ 0 ∧ draw = 0
  | .insufficient =>                                              -- R8
      re + draw < 0 ∧ ¬ capitalNotDebit (cap + re + draw)
  | .reclassify a =>                                              -- R9
      re ≥ 0 ∧ positiveDrawIsContribution draw ∧ (a : Int) = draw
  | .toCapital loss d =>                                          -- R18
      closesToCapital re draw ∧ (loss : Int) = -re ∧ d = draw ∧
        (re + draw < 0 → capitalNotDebit (cap + re + draw))
  | .post a b => Posting re draw cap a b

/-- R13: the rule meets its specification. -/
theorem plan_meets_spec (re draw cap : Int) : Spec re draw cap (plan re draw cap) := by
  -- `split_ifs` makes one goal per branch of `plan`; linear arithmetic (`omega`)
  -- proves each. The `.post` branch is a `Posting`, so each of its 5 fields is a goal.
  unfold plan
  split_ifs <;> simp only [Spec, positiveDrawIsContribution, capitalNotDebit, closesToCapital] at * <;>
    first
    | omega
    | exact ⟨by omega, by omega, trivial, fun _ => by omega⟩      -- `.toCapital`
    | exact ⟨by omega, by omega, by omega, by omega, by omega⟩   -- `.post`

/-- R14: only the rule meets it: any outcome satisfying `Spec` is the one `plan`
gives. -/
theorem spec_unique (re draw cap : Int) (o : Outcome) (h : Spec re draw cap o) :
    o = plan re draw cap := by
  unfold plan positiveDrawIsContribution capitalNotDebit closesToCapital
  cases o with
  | nothing => simp only [Spec] at h; split_ifs <;> first | rfl | omega
  | insufficient => simp only [Spec, capitalNotDebit] at h; split_ifs; rfl
  | reclassify a =>
    simp only [Spec, positiveDrawIsContribution] at h
    split_ifs <;> first | omega | (congr 1; omega)
  | toCapital loss d =>
    simp only [Spec, capitalNotDebit, closesToCapital] at h
    split_ifs <;> first | omega | (simp only [Outcome.toCapital.injEq]; constructor <;> omega)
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

/-- R7′: nothing is posted exactly when Owner's Draw is zero and there is no loss. -/
theorem nothing_iff (re draw cap : Int) :
    plan re draw cap = .nothing ↔
      (re ≥ 0 ∧ draw = 0) :=
  (eq_comm.trans (spec_iff_plan re draw cap .nothing).symm)

/-- R8: the error fires exactly when retained earnings does not cover the draw and the
shortfall, with any loss, would take Paid-In Capital below zero. A negative capital balance
alone is not an error. Depends on the judgment `capitalNotDebit`. -/
theorem insufficient_iff (re draw cap : Int) :
    plan re draw cap = .insufficient ↔
      (re + draw < 0 ∧ ¬ capitalNotDebit (cap + re + draw)) :=
  (eq_comm.trans (spec_iff_plan re draw cap .insufficient).symm)

/-- R9: a reclassification is planned exactly when the draw is a contribution and there is
no loss, and its amount is the draw balance. -/
theorem reclassify_iff (re draw cap : Int) (a : ℕ) :
    plan re draw cap = .reclassify a ↔
      (re ≥ 0 ∧ positiveDrawIsContribution draw ∧ (a : Int) = draw) :=
  (eq_comm.trans (spec_iff_plan re draw cap (.reclassify a)).symm)

/-- R10: the reclassification zeroes Owner's Draw. -/
theorem reclass_zeroes_draw {re draw cap : Int} {a : ℕ}
    (h : plan re draw cap = .reclassify a) :
    positiveDrawIsContribution draw ∧ draw - (a : Int) = 0 := by
  have := (reclassify_iff re draw cap a).1 h
  exact ⟨this.2.1, by omega⟩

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

/-- Debits count up and credits count down. -/
def signed : Side → Nat → Int
  | .debit, c => c
  | .credit, c => -c

/-- Debits less credits that an entry's lines give the selection `k`. -/
def netLines (k : Acct) (ls : List Line) : Int :=
  (ls.map fun l => if l.acct = k then signed l.side l.cents else 0).sum

theorem netLines_append (k : Acct) (a b : List Line) :
    netLines k (a ++ b) = netLines k a + netLines k b := by simp [netLines]

theorem netLines_netLine (k acct : Acct) (net : Int) :
    netLines k (netLine acct net) = if acct = k then net else 0 := by
  unfold netLine
  split_ifs <;> simp_all [netLines, signed] <;> omega

theorem debits_sub_credits (ls : List Line) :
    ((totalDebits () (ls.map Line.toEntry) : ℕ) : Int) - ((totalCredits () (ls.map Line.toEntry) : ℕ) : Int)
      = netLines .retainedEarnings ls + netLines .paidInCapital ls + netLines .ownersDraw ls := by
  induction ls with
  | nil => simp [netLines, totalDebits, totalCredits]
  | cons l ls ih =>
    obtain ⟨acct, side, cents⟩ := l
    cases acct <;> cases side <;>
      simp_all [netLines, totalDebits, totalCredits, totalBy, Line.toEntry, signed] <;> omega

/-- What the close to Paid-In Capital gives each account, debits less credits. -/
theorem netLines_toCapital (loss : ℕ) (d : Int) :
    netLines .retainedEarnings (lines (.toCapital loss d)) = -loss ∧
    netLines .paidInCapital (lines (.toCapital loss d)) = loss - d ∧
    netLines .ownersDraw (lines (.toCapital loss d)) = d := by
  simp [lines, netLines_append, netLines_netLine]

/-- L4: whatever the outcome, its lines are the entries of a Pacioli `Transaction`, so
they balance. -/
theorem lines_form_transaction (o : Outcome) :
    ∃ t : Transaction Acct Unit ℕ Unit, t.entries = (lines o).map Line.toEntry := by
  cases o with
  | nothing | insufficient =>
    exact ⟨⟨[], by intro c; simp [totalDebits, totalCredits]⟩, by simp [lines]⟩
  | reclassify a => exact ⟨reclassTxn a, (lines_reclassify a).symm⟩
  | toCapital loss d =>
    refine ⟨⟨(lines (.toCapital loss d)).map Line.toEntry, ?_⟩, rfl⟩
    intro c; cases c
    have key := debits_sub_credits (lines (.toCapital loss d))
    obtain ⟨h1, h2, h3⟩ := netLines_toCapital loss d
    rw [h1, h2, h3] at key
    exact Int.ofNat.inj (Int.eq_of_sub_eq_zero (key.trans (by omega)))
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

/-! ## Splitting across sub-accounts (AL1-AL6) -/

theorem allocate_sum_from (n t before : Int) (ss : List Int) :
    (allocate n t before ss).sum = n * (before + ss.sum) / t - n * before / t := by
  induction ss generalizing before with
  | nil => simp [allocate]
  | cons s rest ih =>
    simp only [allocate, List.sum_cons, ih, ← Int.add_assoc]
    grind

/-- AL1: the parts add up to exactly the amount split. -/
theorem allocate_sum (n : Int) (ss : List Int) (h : ss.sum ≠ 0) :
    (allocate n ss.sum 0 ss).sum = n := by
  rw [allocate_sum_from, Int.zero_add, Int.mul_ediv_cancel _ h]
  simp

/-- AL2: each part `p` is less than a cent from its exact share `n * s / t` (both sides
are multiplied by `t`, so nothing is rounded in the statement). -/
theorem allocate_near (n t before : Int) (ss : List Int) (h : t ≠ 0) :
    List.Forall₂ (fun s p => (p * t - n * s).natAbs < t.natAbs) ss (allocate n t before ss) := by
  induction ss generalizing before with
  | nil => exact .nil
  | cons s rest ih =>
    refine .cons ?_ (ih (before + s))
    have e1 := Int.mul_ediv_add_emod (n * (before + s)) t
    have e2 := Int.mul_ediv_add_emod (n * before) t
    have a1 := Int.emod_nonneg (n * (before + s)) h
    have a2 := Int.emod_nonneg (n * before) h
    have b1 := Int.emod_lt (n * (before + s)) h
    have b2 := Int.emod_lt (n * before) h
    have key : (n * (before + s) / t - n * before / t) * t - n * s
        = n * before % t - n * (before + s) % t := by grind
    rw [key]; omega

/-- AL3: closing a whole total gives each account exactly its own balance, so each ends
at zero. Owner's Draw with a debit balance is the case `n = -t`: the parts are the
negated balances. -/
theorem allocate_whole (t before : Int) (ss : List Int) (h : t ≠ 0) :
    allocate t t before ss = ss ∧ allocate (-t) t before ss = ss.map (fun s => -s) := by
  induction ss generalizing before with
  | nil => simp [allocate]
  | cons s rest ih =>
    have neg : ∀ x : Int, -t * x / t = -x := fun x => by
      rw [show -t * x = t * -x by grind, Int.mul_ediv_cancel_left _ h]
    simp only [allocate, (ih (before + s)).1, (ih (before + s)).2, List.map_cons,
      Int.mul_ediv_cancel_left _ h, neg]
    constructor <;> congr 1 <;> omega

/-- AL4: taking no more than the total leaves each account between zero and where it was:
a positive balance is not taken below zero, and a negative one moves toward zero. -/
theorem allocate_within (n t before : Int) (ss : List Int) (h0 : 0 ≤ n) (hn : n ≤ t)
    (ht : 0 < t) :
    List.Forall₂ (fun s p => (0 ≤ s → 0 ≤ p ∧ p ≤ s) ∧ (s ≤ 0 → s ≤ p ∧ p ≤ 0)) ss
      (allocate n t before ss) := by
  induction ss generalizing before with
  | nil => exact .nil
  | cons s rest ih =>
    refine .cons ?_ (ih (before + s))
    have up : ∀ a b : Int, a ≤ b → n * a / t ≤ n * b / t := fun a b hab =>
      Int.ediv_le_ediv ht (Int.mul_le_mul_of_nonneg_left hab h0)
    have cap : ∀ a b : Int, a ≤ b → n * b / t ≤ n * a / t + (b - a) := fun a b hab => by
      rw [← Int.add_mul_ediv_right _ _ (by omega : t ≠ 0)]
      have := Int.mul_le_mul_of_nonneg_right hn (by omega : 0 ≤ b - a)
      exact Int.ediv_le_ediv ht (by grind)
    constructor <;> intro hs
    · have := up before (before + s) (by omega)
      have := cap before (before + s) (by omega)
      constructor <;> omega
    · have := up (before + s) before (by omega)
      have := cap (before + s) before (by omega)
      constructor <;> omega

/-- The same for the split lines. -/
def netSplit (k : Acct) (ls : List AccountLine) : Int :=
  (ls.map fun l => if l.acct = k then signed l.side l.cents else 0).sum

/-- R16: unless the close stops with the error, Owner's Draw ends at zero, whatever the
balances. The balance afterwards is the balance before less the entry's net debit. -/
theorem close_zeroes_draw (re draw cap : Int) (h : plan re draw cap ≠ .insufficient) :
    draw - netLines .ownersDraw (lines (plan re draw cap)) = 0 := by
  have spec := plan_meets_spec re draw cap
  cases ho : plan re draw cap with
  | insufficient => exact absurd ho h
  | nothing => rw [ho] at spec; simp [Spec] at spec; simp [lines, netLines, spec.2]
  | reclassify a => rw [ho] at spec; simp only [Spec] at spec; simp [lines, netLines, signed]; omega
  | toCapital loss d =>
    rw [ho] at spec; simp only [Spec] at spec
    rw [(netLines_toCapital loss d).2.2]; omega
  | post a b =>
    have := draw_zeroed ho
    by_cases hb : b = 0 <;> simp [lines, netLines, signed, hb] at * <;> omega

/-- R17: unless the close stops with the error, Retained Earnings does not end below zero. -/
theorem close_keeps_retained (re draw cap : Int) (h : plan re draw cap ≠ .insufficient) :
    0 ≤ re - netLines .retainedEarnings (lines (plan re draw cap)) := by
  have spec := plan_meets_spec re draw cap
  cases ho : plan re draw cap with
  | insufficient => exact absurd ho h
  | nothing => rw [ho] at spec; simp [Spec] at spec; simp [lines, netLines]; omega
  | reclassify a => rw [ho] at spec; simp only [Spec] at spec; simp [lines, netLines]; omega
  | toCapital loss d =>
    rw [ho] at spec; simp only [Spec] at spec
    rw [(netLines_toCapital loss d).1]; omega
  | post a b =>
    have := re_stays_nonneg ho
    by_cases hb : b = 0 <;> simp [lines, netLines, signed, hb] at * <;> omega

/-- R18: a close to Paid-In Capital happens exactly when there is a loss, or a draw with no
retained earnings, that Paid-In Capital can absorb. Depends on the judgments
`closesToCapital` and `capitalNotDebit`. -/
theorem toCapital_iff (re draw cap : Int) (loss : ℕ) (d : Int) :
    plan re draw cap = .toCapital loss d ↔
      (closesToCapital re draw ∧ (loss : Int) = -re ∧ d = draw ∧
        (re + draw < 0 → capitalNotDebit (cap + re + draw))) :=
  (eq_comm.trans (spec_iff_plan re draw cap (.toCapital loss d)).symm)

/-- R18, amounts: it leaves Retained Earnings and Owner's Draw at zero, and Paid-In Capital
at the sum of all three balances. -/
theorem toCapital_balances {re draw cap : Int} {loss : ℕ} {d : Int}
    (h : plan re draw cap = .toCapital loss d) :
    re - netLines .retainedEarnings (lines (.toCapital loss d)) = 0 ∧
    draw - netLines .ownersDraw (lines (.toCapital loss d)) = 0 ∧
    cap - netLines .paidInCapital (lines (.toCapital loss d)) = cap + re + draw := by
  obtain ⟨_, hl, hd, _⟩ := (toCapital_iff re draw cap loss d).1 h
  obtain ⟨h1, h2, h3⟩ := netLines_toCapital loss d
  rw [h1, h2, h3]; omega

/-- R15: if Paid-In Capital has no debit balance before the close, it has none after it,
whatever the outcome. Debits lower the balance, so the balance afterwards is `cap` less the
entry's net debit. Depends on the judgment `capitalNotDebit`. -/
theorem close_keeps_capital (re draw cap : Int) (h : capitalNotDebit cap) :
    capitalNotDebit (cap - netLines .paidInCapital (lines (plan re draw cap))) := by
  cases ho : plan re draw cap with
  | nothing | insufficient => simpa [lines, netLines] using h
  | reclassify a => simp [lines, netLines, signed, capitalNotDebit] at *; omega
  | toCapital loss d =>
    have spec := plan_meets_spec re draw cap
    rw [ho] at spec
    simp only [Spec, closesToCapital, capitalNotDebit] at *
    rw [(netLines_toCapital loss d).2.1]; omega
  | post a b =>
    have := capital_stays_nonneg ho
    by_cases hb : b = 0
    · simpa [lines, netLines, signed, hb] using h
    · simp [lines, netLines, signed, hb, capitalNotDebit] at *; omega

theorem netSplit_append (k : Acct) (a b : List AccountLine) :
    netSplit k (a ++ b) = netSplit k a + netSplit k b := by simp [netSplit]

theorem netSplit_partLine (k acct : Acct) (side : Side) (id : Nat) (p : Int) :
    netSplit k (partLine acct side id p) = if acct = k then signed side 1 * p else 0 := by
  unfold partLine
  split_ifs with h1 h2 h3 h4 <;> cases side <;>
    simp_all [netSplit, signed, Side.other] <;> omega

theorem netSplit_partLines (k acct : Acct) (side : Side) (ids : List Nat) (ps : List Int)
    (h : ids.length = ps.length) :
    netSplit k (partLines acct side ids ps) = if acct = k then signed side 1 * ps.sum else 0 := by
  induction ids generalizing ps with
  | nil => cases ps <;> simp_all [partLines, netSplit]
  | cons id ids ih =>
    cases ps with
    | nil => simp at h
    | cons p ps =>
      simp only [partLines, netSplit_append, netSplit_partLine, ih ps (by simpa using h),
        List.sum_cons]
      split_ifs <;> grind

theorem allocate_length (n t before : Int) (ss : List Int) :
    (allocate n t before ss).length = ss.length := by
  induction ss generalizing before with
  | nil => rfl
  | cons s rest ih => simp [allocate, ih]

theorem splitLine_net (k : Acct) (l : Line) (shares : List Share) (out : List AccountLine)
    (h : splitLine l shares = some out) : netSplit k out = netLines k [l] := by
  match shares, h with
  | picked :: subs, h =>
    simp only [splitLine] at h
    split_ifs at h with hz
    · simp only [Option.some.injEq] at h; subst h; simp [netSplit, netLines]
    simp only [Option.some.injEq] at h
    subst h
    have ht : ((picked :: subs).map Share.cents).sum ≠ 0 := fun h0 => hz (Or.inr (Or.inl h0))
    rw [netSplit_partLines _ _ _ _ _ (by simp [allocate_length])]
    unfold total
    rw [allocate_sum (l.cents : Int) _ ht]
    cases hside : l.side <;> simp [netLines, signed, hside]

/-- AL6: the split changes no total. For each selection, debits less credits of the split
lines equal those of the rule's own lines, so what R3-R6 and R10 say about the entry holds
for the totals of the selected accounts. -/
theorem splitLines_net (sel : Acct → List Share) (k : Acct) (ls : List Line)
    (out : List AccountLine) (h : splitLines sel ls = some out) :
    netSplit k out = netLines k ls := by
  induction ls generalizing out with
  | nil => simp only [splitLines, Option.some.injEq] at h; subst h; simp [netSplit, netLines]
  | cons l ls ih =>
    simp only [splitLines] at h
    split at h
    · rename_i a b ha hb
      simp only [Option.some.injEq] at h; subst h
      rw [netSplit_append, splitLine_net k l _ a ha, ih b hb]; simp [netLines]
    · simp at h

/-- A split line as a Pacioli entry. A sub-account is classified as its picked account. -/
def AccountLine.toEntry (l : AccountLine) : E := Line.toEntry ⟨l.acct, l.side, l.cents⟩

theorem split_debits_sub_credits (ls : List AccountLine) :
    ((totalDebits () (ls.map AccountLine.toEntry) : ℕ) : Int)
        - ((totalCredits () (ls.map AccountLine.toEntry) : ℕ) : Int)
      = netSplit .retainedEarnings ls + netSplit .paidInCapital ls + netSplit .ownersDraw ls := by
  induction ls with
  | nil => simp [netSplit, totalDebits, totalCredits]
  | cons l ls ih =>
    obtain ⟨acct, id, side, cents⟩ := l
    cases acct <;> cases side <;>
      simp_all [netSplit, totalDebits, totalCredits, totalBy, AccountLine.toEntry, Line.toEntry,
        signed] <;> omega

/-- AL5: the split entry is still a Pacioli `Transaction`, so it balances. -/
theorem split_forms_transaction (sel : Acct → List Share) (o : Outcome)
    (out : List AccountLine) (h : splitLines sel (lines o) = some out) :
    ∃ t : Transaction Acct Unit ℕ Unit, t.entries = out.map AccountLine.toEntry := by
  refine ⟨⟨out.map AccountLine.toEntry, ?_⟩, rfl⟩
  intro c; cases c
  have key := split_debits_sub_credits out
  rw [splitLines_net sel _ _ _ h, splitLines_net sel _ _ _ h, splitLines_net sel _ _ _ h] at key
  have zero : netLines .retainedEarnings (lines o) + netLines .paidInCapital (lines o)
      + netLines .ownersDraw (lines o) = 0 := by
    cases o with
    | nothing | insufficient => simp [lines, netLines]
    | reclassify a => simp [lines, netLines, signed]
    | toCapital loss d =>
      obtain ⟨h1, h2, h3⟩ := netLines_toCapital loss d
      omega
    | post a b =>
      by_cases hb : b = 0
      · simp [lines, netLines, signed, hb]
      · simp [lines, netLines, signed, hb]
  exact Int.ofNat.inj (Int.eq_of_sub_eq_zero (key.trans zero))

/-- AL5, equity: posting the split entry leaves total equity unchanged. Depends on the
judgment `classify`. -/
theorem split_equity_unchanged (sel : Acct → List Share) (o : Outcome)
    (out : List AccountLine) (h : splitLines sel (lines o) = some out) :
    claimIncrease classify () (out.map AccountLine.toEntry)
      = claimDecrease classify () (out.map AccountLine.toEntry) := by
  obtain ⟨t, ht⟩ := split_forms_transaction sel o out h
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
  refine ⟨by simp [splitDigits], fun c hc => List.all_eq_true.1 List.all_takeWhile c hc, ?_⟩
  induction cs with
  | nil => simp [splitDigits]
  | cons x xs ih =>
    intro c r h
    by_cases hx : isDigit x = true
    · exact ih c r (by simpa [splitDigits, hx] using h)
    · simp [splitDigits, hx] at h
      simp [h.1] at hx; exact hx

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
    simp only [splitDigits, Prod.mk.injEq] at this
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
          · by_cases hl : r.length ≤ 2
            · simp [hw, hd, hl] at h
              refine ⟨w, some r, ⟨hw, hdig⟩, ?_, by simpa [fracText] using hcat.symm, ?_⟩
              · intro d hd'; cases hd'; exact ⟨hd, hl⟩
              · simp [magnitude, ← h]
            · simp [hw, hd, hl] at h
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
      simp [hne, fracText, hdd, hlen, magnitude]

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
          · by_cases hl : r.length ≤ 2
            · simp [hw, hd, hl] at h
            · exact ⟨w, r, ⟨hw, hdig⟩, hd, by omega, by simpa [fracText] using hcat.symm⟩
          · simp [hw, hd] at h
        · simp [hw, hdot] at h
  · rintro ⟨whole, d, ⟨hne, hdig⟩, hd, hlen, rfl⟩
    have hs := splitDigits_append whole (fracText (some d)) hdig (fracText_head (some d))
    unfold parseMagnitude
    rw [hs]
    have hl : ¬ d.length ≤ 2 := by omega
    simp [hne, fracText, hd, hl]

/-- `parseAmount` reads an optional `-`, then the magnitude. -/
theorem parseAmount_split (c : Char) (tl : List Char) :
    ∃ (neg : Bool) (rest : List Char), c :: tl = (if neg then ['-'] else []) ++ rest ∧
      parseAmount (c :: tl) = (parseMagnitude rest).map fun n => if neg then -(n : Int) else (n : Int) := by
  by_cases hc : c = '-'
  · subst hc; exact ⟨true, tl, rfl, rfl⟩
  · exact ⟨false, c :: tl, rfl, by simp [parseAmount, hc]⟩

/-- The same for text built by `amountText`. -/
theorem parseAmount_amountText (neg : Bool) (whole : List Char) (frac : Option (List Char))
    (hw : Digits whole) :
    parseAmount (amountText neg whole frac) =
      (parseMagnitude (whole ++ fracText frac)).map fun n => if neg then -(n : Int) else (n : Int) := by
  cases neg
  · obtain ⟨hne, hdig⟩ := hw
    cases whole with
    | nil => exact absurd rfl hne
    | cons c tl =>
      have hc : c ≠ '-' := by
        have := hdig c (by simp)
        intro h; subst h; simp [isDigit] at this
      simp [amountText, parseAmount, hc]
  · rfl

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
      obtain ⟨neg, rest, hcs, hp⟩ := parseAmount_split c tl
      rw [hp] at h
      cases hm : parseMagnitude rest with
      | error e => simp [hm, Except.map] at h
      | ok n =>
        simp [hm, Except.map] at h
        obtain ⟨whole, frac, hw, hf, hrest, hn⟩ := (parseMagnitude_ok_iff rest n).1 hm
        exact Or.inr ⟨neg, whole, frac, hw, hf, by simp [amountText, ← hrest, hcs],
          by simp [amountCents, ← hn, ← h]⟩
  · rintro (⟨rfl, rfl⟩ | ⟨neg, whole, frac, hw, hf, rfl, rfl⟩)
    · rfl
    · rw [parseAmount_amountText neg whole frac hw,
        (parseMagnitude_ok_iff _ _).2 ⟨whole, frac, hw, hf, rfl, rfl⟩]
      cases neg <;> rfl

/-- A2: it refuses with `subCent` exactly the sub-cent text. -/
theorem parseAmount_subCent_iff (cs : List Char) :
    parseAmount cs = .error .subCent ↔ SubCentAmount cs := by
  constructor
  · intro h
    cases cs with
    | nil => simp [parseAmount] at h
    | cons c tl =>
      obtain ⟨neg, rest, hcs, hp⟩ := parseAmount_split c tl
      rw [hp] at h
      cases hm : parseMagnitude rest with
      | ok n => simp [hm, Except.map] at h
      | error e =>
        simp [hm, Except.map] at h
        subst h
        obtain ⟨whole, d, hw, hd, hl, hrest⟩ := (parseMagnitude_subCent_iff rest).1 hm
        exact ⟨neg, whole, d, hw, hd, hl, by simp [amountText, ← hrest, hcs]⟩
  · rintro ⟨neg, whole, d, hw, hd, hl, rfl⟩
    rw [parseAmount_amountText neg whole (some d) hw,
      (parseMagnitude_subCent_iff _).2 ⟨whole, d, hw, hd, hl, rfl⟩]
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
  have h : ∀ k, k < 10 → (Nat.digitChar k).toNat = 48 + k := by decide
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
    by_cases hv : v < 0 <;> simp [hv] <;> omega

end QboSoleClose
