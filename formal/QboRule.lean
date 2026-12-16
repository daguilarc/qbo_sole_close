/-
The runnable part of the sole-proprietor year-end close: the closing rule, the
journal lines, the setup page's account rule and the amount-text parser. Lean core
only (no Mathlib, no Pacioli), so the compiled program stays small. The proofs about
these definitions, and the link from the journal lines to Pacioli's `Transaction`,
are in `QboSoleClose.lean`, which imports this file; the program and the proofs
therefore use the very same definitions.
-/
namespace QboSoleClose

/-- The three accounts the close touches. -/
inductive Acct where
  | retainedEarnings
  | paidInCapital
  | ownersDraw
  deriving DecidableEq

/-- Judgment: a credit balance in Owner's Draw is owner contributions and is
closed to Paid-In Capital. Ruled by the owner of this repo, 2026-11-15. -/
abbrev positiveDrawIsContribution (draw : Int) : Prop := draw > 0

/-- Judgment: Paid-In Capital cannot have a debit balance (below zero here, where credit
balances are positive). Every other equity account closes to it, so below zero would mean
the business potentially has working capital deficiencies, which a closing entry cannot fix. An axiom of this tool's accounting, not
something proved. Ruled by
the owner of this repo, 2026-12-15. The rule does not check the balance it is given:
`close_keeps_capital` proves that the close never breaks this. -/
abbrev capitalNotDebit (cap : Int) : Prop := 0 ≤ cap

/-- Judgment: a loss (negative Retained Earnings), or a draw when Retained Earnings is
zero, closes to Paid-In Capital. Ruled by the owner of this repo, 2026-12-15. -/
abbrev closesToCapital (re draw : Int) : Prop := re < 0 ∨ (re = 0 ∧ draw < 0)

inductive Outcome where
  | nothing                     -- post no entry
  | insufficient                -- error: Paid-In Capital would go below zero
  | post (fromRE fromCap : Nat)   -- post the closing entry
  | reclassify (amt : Nat)        -- post the reclassification entry
  | toCapital (loss : Nat) (draw : Int)   -- close the loss and the draw balance to Paid-In Capital
  deriving Repr

/-- The closing rule. -/
def plan (re draw cap : Int) : Outcome :=
  if re + draw < 0 ∧ ¬ capitalNotDebit (cap + re + draw) then .insufficient
  else if closesToCapital re draw then .toCapital (-re).toNat draw
  else if positiveDrawIsContribution draw then .reclassify draw.toNat
  else if draw = 0 then .nothing
  else .post (min re (-draw)).toNat (-draw - min re (-draw)).toNat

/-- Debit or credit (Pacioli's `EntryType`, which this file cannot import). -/
inductive Side where
  | debit
  | credit

/-- One journal line: account, side, cents. -/
structure Line where
  acct : Acct
  side : Side
  cents : Nat

/-- The line for a net amount: a debit when positive, a credit when negative, none for zero. -/
def netLine (acct : Acct) (net : Int) : List Line :=
  if net = 0 then [] else [⟨acct, if 0 < net then .debit else .credit, net.natAbs⟩]

/-- The journal lines of an outcome. Same as `closingEntries` and `reclassEntries`
(defined in `QboSoleClose.lean`, from Pacioli's entries), except that a zero Paid-In Capital line is left out of the closing
entry (`qbo_sole_close.py` always did). -/
def lines : Outcome → List Line
  | .nothing | .insufficient => []
  | .reclassify a => [⟨.ownersDraw, .debit, a⟩, ⟨.paidInCapital, .credit, a⟩]
  | .post a b =>
    if b = 0 then [⟨.retainedEarnings, .debit, a⟩, ⟨.ownersDraw, .credit, a + b⟩]
    else [⟨.retainedEarnings, .debit, a⟩, ⟨.paidInCapital, .debit, b⟩,
          ⟨.ownersDraw, .credit, a + b⟩]
  | .toCapital loss draw =>
    netLine .paidInCapital (loss - draw) ++ netLine .retainedEarnings (-loss) ++
      netLine .ownersDraw draw

/-! ## Splitting a line across an account and its sub-accounts -/

/-- One account of a selection: its QuickBooks Id and its own balance in cents, not
counting its sub-accounts. A selection lists the picked account first. -/
structure Share where
  id : Nat
  cents : Int

/-- Judgment: an amount is split across the picked account and its sub-accounts in
proportion to their balances. Ruled by the owner of this repo, 2026-12-15. This is a
default, not an accounting standard: to split another way, change this function.

Splits `n` over the balances, whose total is `t`, given that those before them add up to
`before`. Each part is the difference of two rounded running totals, so the parts add up
to exactly `n`. -/
def allocate (n t before : Int) : List Int → List Int
  | [] => []
  | s :: rest => (n * (before + s) / t - n * before / t) :: allocate n t (before + s) rest

/-- A journal line for one QuickBooks account. -/
structure AccountLine where
  acct : Acct
  id : Nat
  side : Side
  cents : Nat

def Side.other : Side → Side
  | .debit => .credit
  | .credit => .debit

/-- The line for one part: none for zero, and on the other side when negative. -/
def partLine (acct : Acct) (side : Side) (id : Nat) (part : Int) : List AccountLine :=
  if part = 0 then []
  else if 0 < part then [⟨acct, id, side, part.natAbs⟩]
  else [⟨acct, id, side.other, part.natAbs⟩]

def partLines (acct : Acct) (side : Side) : List Nat → List Int → List AccountLine
  | id :: ids, p :: ps => partLine acct side id p ++ partLines acct side ids ps
  | _, _ => []

/-- The total of a selection. -/
def total (shares : List Share) : Int := (shares.map Share.cents).sum

/-- A line split across its selection. Judgment: when there is no proportion to follow (no
sub-accounts, or a Paid-In Capital total that is zero or negative), the picked account,
first in the list, takes the whole line. Ruled by the owner of this repo, 2026-12-15.
`none` only for an empty selection. -/
def splitLine (l : Line) : List Share → Option (List AccountLine)
  | [] => none
  | picked :: subs =>
    let shares := picked :: subs
    if subs.isEmpty ∨ total shares = 0 ∨ (l.acct = .paidInCapital ∧ ¬ capitalNotDebit (total shares)) then
      some [⟨l.acct, picked.id, l.side, l.cents⟩]
    else some (partLines l.acct l.side (shares.map Share.id)
      (allocate l.cents (total shares) 0 (shares.map Share.cents)))

/-- Every line of an entry split across the selections `sel`. -/
def splitLines (sel : Acct → List Share) : List Line → Option (List AccountLine)
  | [] => some []
  | l :: ls =>
    match splitLine l (sel l.acct), splitLines sel ls with
    | some a, some b => some (a ++ b)
    | _, _ => none

/-! ## Setup page: which accounts may be saved -/

/-- Judgment: an Owner's Draw account with a positive (credit) balance must be
confirmed before it is saved, since a positive balance is unusual for a draw
account and suggests the wrong account was picked. Ruled by the owner of this
repo, 2026-11-15. -/
abbrev drawNeedsConfirmation (bal : Int) : Prop := bal > 0

inductive Problem where
  | ok | missing | same | retainedEarnings | notEquity | unconfirmedPositiveDraw

/-- What the setup page says about a selection, checked in this order. -/
def accept (draw cap : Option Nat) (equity : List Nat) (re : Nat) (drawBal : Int)
    (confirmed : Bool) : Problem :=
  match draw, cap with
  | some d, some c =>
    if d = c then .same
    else if d = re ∨ c = re then .retainedEarnings
    else if d ∉ equity ∨ c ∉ equity then .notEquity
    else if drawNeedsConfirmation drawBal ∧ confirmed = false then .unconfirmedPositiveDraw
    else .ok
  | _, _ => .missing

/-! ## Amount text -/

/-- Why an amount text is refused: more than two decimals (sub-cent precision), or
anything else. -/
inductive AmountError where
  | subCent
  | format

/-- An ASCII digit `0`–`9` and nothing else (no other script's digits). -/
def isDigit (c : Char) : Bool := decide (48 ≤ c.toNat ∧ c.toNat ≤ 57)

/-- The number a digit string spells. -/
def digitsVal (ds : List Char) : Nat :=
  ds.foldl (fun acc c => acc * 10 + (c.toNat - 48)) 0

/-- A nonempty string of ASCII digits. -/
def Digits (ds : List Char) : Prop := ds ≠ [] ∧ ∀ c ∈ ds, isDigit c = true

instance (ds : List Char) : Decidable (Digits ds) := by unfold Digits; infer_instance

/-- Splits at the first non-digit: the leading digits, and what follows them. -/
def splitDigits (cs : List Char) : List Char × List Char :=
  (cs.takeWhile isDigit, cs.dropWhile isDigit)

/-- The cents of an amount text without its sign: `digits`, or `digits.d`, or
`digits.dd`. -/
def parseMagnitude (cs : List Char) : Except AmountError Nat :=
  let p := splitDigits cs
  if p.1 = [] then .error .format
  else match p.2 with
    | [] => .ok (digitsVal p.1 * 100)
    | '.' :: d =>
      if Digits d then
        if d.length ≤ 2 then .ok (digitsVal p.1 * 100 + digitsVal d * (if d.length = 1 then 10 else 1))
        else .error .subCent
      else .error .format
    | _ => .error .format

/-- Balance Sheet amount text to signed whole cents. Blank is 0. Nothing is rounded
or guessed. -/
def parseAmount (cs : List Char) : Except AmountError Int :=
  match cs with
  | [] => .ok 0
  | '-' :: rest => (parseMagnitude rest).map fun n => -(n : Int)
  | _ => (parseMagnitude cs).map fun n => (n : Int)

/-! ## Amount display text -/

/-- The digit character for `n % 10`. -/
def digitChar (n : Nat) : Char :=
  Nat.digitChar (n % 10)

/-- The decimal digits of `n`, most significant first (never empty). -/
def natDigits (n : Nat) : List Char :=
  if n < 10 then [digitChar n] else natDigits (n / 10) ++ [digitChar n]
termination_by n
decreasing_by omega

/-- Cents as the text the page and the messages show: `-` if negative, the whole
dollars, `.`, and two digits (`-5` is `-0.05`). `parseAmount` reads it back to the
same cents (`showCents_parses`). -/
def showCents (v : Int) : List Char :=
  (if v < 0 then ['-'] else []) ++ natDigits (v.natAbs / 100) ++
    ['.', digitChar (v.natAbs % 100 / 10), digitChar v.natAbs]

end QboSoleClose
