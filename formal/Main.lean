/-
The program the script runs: raw amount text in, JSON out. It uses the definitions in
`QboRule.lean` that `QboSoleClose.lean` proves facts about, and nothing else
(Lean core only).

  qbo_rule amount TEXT
  qbo_rule plan RE DRAW CAP [NET_INCOME ...]
  qbo_rule accept DRAW|- CAP|- EQUITY_IDS RE_ID DRAW_BALANCE CONFIRMED

Amounts are the raw Balance Sheet text (blank is zero). `plan` adds the Net Income
texts to RE before applying the rule. Account ids are plain
decimal numbers (no leading zeros); EQUITY_IDS is comma-separated, empty for none; `-`
means no account chosen; CONFIRMED is `true` or `false`. Every answer is one JSON
object on one line. Every amount is given as `{"cents":N,"text":"D.CC"}`, the text being
`showCents` (which `showCents_parses` proves reads back to N). `amount` also gives
`"draw_needs_confirmation"` (`drawNeedsConfirmation` of the amount). `plan` also gives the
balances it used: `net_income` (the sum of the NET_INCOME texts), `retained` (RE plus that),
`draw`, `cap`, `drawn` (minus the draw) and `draw_needs_confirmation`; each journal line
also has `"text"`. A refused amount is
`{"error":"sub_cent"|"format","field":NAME,"text":THE_TEXT}` and an unusable id is
`{"error":"bad_id","field":NAME,"text":THE_TEXT}`; the first refusal wins, in this
order: the NET_INCOME texts, then RE, DRAW, CAP. A wrong command line prints a message on stderr and exits with 2.
-/
import QboRule

open QboSoleClose

def acctName : Acct → String
  | .retainedEarnings => "retained_earnings"
  | .paidInCapital => "paid_in_capital"
  | .ownersDraw => "owners_draw"

def sideName : Side → String
  | .debit => "Debit"
  | .credit => "Credit"

def problemName : Problem → String
  | .ok => "ok"
  | .missing => "missing"
  | .same => "same"
  | .retainedEarnings => "retained_earnings"
  | .notEquity => "not_equity"
  | .unconfirmedPositiveDraw => "unconfirmed_positive_draw"

def errName : AmountError → String
  | .subCent => "sub_cent"
  | .format => "format"

/-- Display text of cents, from the proved `showCents`. -/
def showAmount (v : Int) : String := String.ofList (showCents v)

/-- A JSON string literal: quote, backslash and control characters escaped. -/
def jsonStr (s : String) : String :=
  "\"" ++ s.foldl (fun acc c =>
    acc ++ (if c = '"' then "\\\""
      else if c = '\\' then "\\\\"
      else if c.toNat < 32 then
        "\\u00" ++ String.singleton (digitChar (c.toNat / 16)) ++ "" ++
          String.singleton (['0','1','2','3','4','5','6','7','8','9','a','b','c','d','e','f'].getD (c.toNat % 16) '0')
      else String.singleton c)) "" ++ "\""

def amountJson (v : Int) : String :=
  "{\"cents\":" ++ toString v ++ ",\"text\":" ++ jsonStr (showAmount v) ++ "}"

def lineJson (l : Line) : String :=
  "{\"account\":\"" ++ acctName l.acct ++ "\",\"side\":\"" ++ sideName l.side ++
    "\",\"cents\":" ++ toString l.cents ++ ",\"text\":" ++ jsonStr (showAmount l.cents) ++ "}"

def linesJson (o : Outcome) : String :=
  "[" ++ ",".intercalate ((lines o).map lineJson) ++ "]"

def outcomeJson (o : Outcome) : String :=
  match o with
  | .nothing => "{\"outcome\":\"nothing\",\"lines\":" ++ linesJson o ++ "}"
  | .insufficient => "{\"outcome\":\"insufficient\",\"lines\":" ++ linesJson o ++ "}"
  | .post a b =>
    "{\"outcome\":\"post\",\"from_re\":" ++ toString a ++ ",\"from_cap\":" ++ toString b ++
      ",\"lines\":" ++ linesJson o ++ "}"
  | .reclassify a =>
    "{\"outcome\":\"reclassify\",\"amount\":" ++ toString a ++ ",\"lines\":" ++ linesJson o ++ "}"

def errJson (kind field text : String) : String :=
  "{\"error\":\"" ++ kind ++ "\",\"field\":\"" ++ field ++ "\",\"text\":" ++ jsonStr text ++ "}"

/-- Parses the raw text of the named field. -/
def amount (field text : String) : Except String Int :=
  match parseAmount text.toList with
  | .ok v => .ok v
  | .error e => .error (errJson (errName e) field text)

/-- An account id: ASCII digits, written the way `toString` writes the number. -/
def accountId (field text : String) : Except String Nat :=
  let cs := text.toList
  if Digits cs ∧ toString (digitsVal cs) = text then .ok (digitsVal cs)
  else .error (errJson "bad_id" field text)

def optionalId (field text : String) : Except String (Option Nat) :=
  if text = "-" then .ok none else (some <$> accountId field text)

def ids (field text : String) : Except String (List Nat) :=
  if text = "" then .ok [] else (text.splitOn ",").mapM (accountId field)

def run : List String → Except String String
  | ["amount", t] => do
    let v ← amount "amount" t
    return "{\"cents\":" ++ toString v ++ ",\"text\":" ++ jsonStr (showAmount v) ++
      ",\"draw_needs_confirmation\":" ++ toString (decide (drawNeedsConfirmation v)) ++ "}"
  | "plan" :: re :: draw :: cap :: netIncome => do
    let ni ← netIncome.mapM (amount "net_income")
    let r ← amount "re" re
    let d ← amount "draw" draw
    let c ← amount "cap" cap
    let n := ni.foldl (· + ·) 0
    let body := outcomeJson (plan (r + n) d c)
    return (body.dropEnd 1).toString ++ ",\"net_income\":" ++ amountJson n ++
      ",\"retained\":" ++ amountJson (r + n) ++ ",\"draw\":" ++ amountJson d ++
      ",\"cap\":" ++ amountJson c ++ ",\"drawn\":" ++ amountJson (-d) ++
      ",\"draw_needs_confirmation\":" ++ toString (decide (drawNeedsConfirmation d)) ++ "}"
  | ["accept", draw, cap, equity, re, bal, confirmed] => do
    let d ← optionalId "draw" draw
    let c ← optionalId "cap" cap
    let e ← ids "equity" equity
    let r ← accountId "re" re
    let b ← amount "draw_balance" bal
    let conf ← match confirmed with
      | "true" => pure true
      | "false" => pure false
      | _ => throw (errJson "format" "confirmed" confirmed)
    return "{\"verdict\":\"" ++ problemName (accept d c e r b conf) ++ "\"}"
  | _ => .error "usage"

def main (args : List String) : IO UInt32 := do
  match run args with
  | .ok out => IO.println out; return 0
  | .error "usage" =>
    IO.eprintln "usage: qbo_rule amount TEXT | plan RE DRAW CAP [NI ...] | accept DRAW CAP EQUITY RE BAL CONFIRMED"
    return 2
  | .error json => IO.println json; return 0
