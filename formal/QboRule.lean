/-
The runnable part of the sole-proprietor Owner's Draw close: the closing rule, the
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
  deriving DecidableEq, Repr

/-- Judgment: a credit balance in Owner's Draw is owner contributions and is
closed to Paid-In Capital. Ruled by the owner of this repo, 2026-11-15. -/
abbrev positiveDrawIsContribution (draw : Int) : Prop := draw > 0

inductive Outcome where
  | nothing                     -- post no entry
  | insufficient                -- error: draw exceeds available capital
  | post (fromRE fromCap : Nat)   -- post the closing entry
  | reclassify (amt : Nat)        -- post the reclassification entry
  deriving DecidableEq, Repr

/-- The closing rule. -/
def plan (re draw cap : Int) : Outcome :=
  if positiveDrawIsContribution draw then .reclassify draw.toNat
  else if re ≤ 0 ∨ -draw ≤ 0 then .nothing
  else if -draw > re ∧ -draw - re > cap then .insufficient
  else .post (min re (-draw)).toNat (-draw - min re (-draw)).toNat

/-- Debit or credit (Pacioli's `EntryType`, which this file cannot import). -/
inductive Side where
  | debit
  | credit
  deriving DecidableEq, Repr

/-- One journal line: account, side, cents. -/
structure Line where
  acct : Acct
  side : Side
  cents : Nat
  deriving DecidableEq, Repr

/-- The journal lines of an outcome. Same as Pacioli's `closingEntries` and
`reclassEntries`, except that a zero Paid-In Capital line is left out of the closing
entry (`qbo_sole_close.py` always did). -/
def lines : Outcome → List Line
  | .nothing => []
  | .insufficient => []
  | .reclassify a => [⟨.ownersDraw, .debit, a⟩, ⟨.paidInCapital, .credit, a⟩]
  | .post a b =>
    if b = 0 then [⟨.retainedEarnings, .debit, a⟩, ⟨.ownersDraw, .credit, a + b⟩]
    else [⟨.retainedEarnings, .debit, a⟩, ⟨.paidInCapital, .debit, b⟩,
          ⟨.ownersDraw, .credit, a + b⟩]

/-! ## Setup page: which accounts may be saved -/

/-- Judgment: an Owner's Draw account with a positive (credit) balance must be
confirmed before it is saved, since a positive balance is unusual for a draw
account and suggests the wrong account was picked. Ruled by the owner of this
repo, 2026-11-15. -/
abbrev drawNeedsConfirmation (bal : Int) : Prop := bal > 0

inductive Problem where
  | ok | missing | same | retainedEarnings | notEquity | unconfirmedPositiveDraw
  deriving DecidableEq, Repr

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
  deriving DecidableEq, Repr

/-- An ASCII digit `0`–`9` and nothing else (no other script's digits). -/
def isDigit (c : Char) : Bool := decide (48 ≤ c.toNat ∧ c.toNat ≤ 57)

/-- The number a digit string spells. -/
def digitsVal (ds : List Char) : Nat :=
  ds.foldl (fun acc c => acc * 10 + (c.toNat - 48)) 0

/-- A nonempty string of ASCII digits. -/
def Digits (ds : List Char) : Prop := ds ≠ [] ∧ ∀ c ∈ ds, isDigit c = true

instance (ds : List Char) : Decidable (Digits ds) := by unfold Digits; infer_instance

/-- Splits at the first non-digit: the leading digits, and what follows them. -/
def splitDigits : List Char → List Char × List Char
  | [] => ([], [])
  | c :: cs =>
    if isDigit c then
      let p := splitDigits cs
      (c :: p.1, p.2)
    else ([], c :: cs)

/-- The cents of an amount text without its sign: `digits`, or `digits.d`, or
`digits.dd`. -/
def parseMagnitude (cs : List Char) : Except AmountError Nat :=
  let p := splitDigits cs
  if p.1 = [] then .error .format
  else match p.2 with
    | [] => .ok (digitsVal p.1 * 100)
    | '.' :: d =>
      if Digits d then
        if d.length = 1 then .ok (digitsVal p.1 * 100 + digitsVal d * 10)
        else if d.length = 2 then .ok (digitsVal p.1 * 100 + digitsVal d)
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
  ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9'].getD (n % 10) '0'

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
