/-
The program the script runs: raw amount text in, JSON out (Lean core only). It runs the
definitions in `QboRule.lean` that `QboSoleClose.lean` proves facts about. This file is the
wrapper around them and is not proved: it reads the command line, adds the Net Income rows
to retained earnings, checks account ids, picks the names of lines and fields, and prints
the JSON.

  qbo_rule amount TEXT
  qbo_rule plan RE DRAW CAP [NET_INCOME ...] [re ID draw ID AMOUNT ... cap ID AMOUNT ...]
  qbo_rule accept DRAW CAP RE_ID DRAW_BALANCE CONFIRMED [EQUITY_ID ...]

With the last part, `plan` also splits each line across the picked account and its
sub-accounts (`splitLines`) and answers `"allocated"`: the lines to post, each with its
account `"id"`. DRAW and CAP are then totals, and each ID AMOUNT pair is one account's own
balance, the picked account first. It refuses, with `"error"`, in this order:
`shares_total` (a selection's balances do not add up to its total; field `draw` or `cap`)
and `shared_account` (an account is in two selections; text is its id).

Amounts are the raw Balance Sheet text (blank is zero). `plan` adds the Net Income
texts to RE before applying the rule. Account ids are plain
decimal numbers (no leading zeros). Each equity id is its own argument, so no id can be split;
an equity id or RE_ID that is not a plain id is `bad_id`. DRAW and CAP are the setup page's
choices: empty text means no account chosen, and any other text that is not a plain id is
an account that is not equity (never an error), found by comparing the texts, so `01` is not
`1`. CONFIRMED is `true` or `false`; any other value is a `format` error (field `confirmed`). Every answer is one JSON
object on one line. Every amount is given as `{"cents":N,"text":"D.CC"}`, the text being
`showCents` (which `showCents_parses` proves reads back to N). `amount` also gives
`"draw_needs_confirmation"` (`drawNeedsConfirmation` of the amount). `plan` also gives the
balances it used: `net_income` (the sum of the NET_INCOME texts), `retained` (RE plus that),
`draw`, `cap`, `drawn` (minus the draw), `has_draws` (the draw is below zero) and `draw_needs_confirmation`; each journal line
also has `"text"`. A refused amount is
`{"error":"sub_cent"|"format","field":NAME,"text":THE_TEXT}` and an unusable id is
`{"error":"bad_id","field":NAME,"text":THE_TEXT}`; the first refusal wins, in this
order: the NET_INCOME texts, then RE, DRAW, CAP. `accept` refuses in this order: the
EQUITY_ids (`bad_id`), RE_ID (`bad_id`), DRAW_BALANCE (`sub_cent`/`format`), CONFIRMED (`format`);
then its verdict is the first that applies of `missing` (DRAW or CAP empty), `same`,
`retained_earnings`, `not_equity`, `unconfirmed_positive_draw`, else `ok`. A wrong command line prints a message on stderr and exits with 2.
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
        "\\u00" ++ String.singleton (Nat.digitChar (c.toNat / 16)) ++
          String.singleton (Nat.digitChar (c.toNat % 16))
      else String.singleton c)) "" ++ "\""

/-- The `cents` and `text` fields of an amount (no braces). -/
def amountFields (v : Int) : String :=
  "\"cents\":" ++ toString v ++ ",\"text\":" ++ jsonStr (showAmount v)

def amountJson (v : Int) : String := "{" ++ amountFields v ++ "}"

def lineJson (l : Line) : String :=
  "{\"account\":\"" ++ acctName l.acct ++ "\",\"side\":\"" ++ sideName l.side ++
    "\",\"cents\":" ++ toString l.cents ++ ",\"text\":" ++ jsonStr (showAmount l.cents) ++ "}"

def linesJson (o : Outcome) : String :=
  "[" ++ ",".intercalate ((lines o).map lineJson) ++ "]"

/-- The fields of an outcome's JSON object (no braces). -/
def outcomeFields (o : Outcome) : String :=
  "\"outcome\":\"" ++
  (match o with
   | .nothing => "nothing\""
   | .insufficient => "insufficient\""
   | .post a b => "post\",\"from_re\":" ++ toString a ++ ",\"from_cap\":" ++ toString b
   | .reclassify a => "reclassify\",\"amount\":" ++ toString a
   | .toCapital loss _ => "to_capital\",\"loss\":" ++ toString loss) ++
  ",\"lines\":" ++ linesJson o

def errJson (kind field text : String) : String :=
  "{\"error\":\"" ++ kind ++ "\",\"field\":\"" ++ field ++ "\",\"text\":" ++ jsonStr text ++ "}"

/-- Parses the raw text of the named field. -/
def amount (field text : String) : Except String Int :=
  match parseAmount text.toList with
  | .ok v => .ok v
  | .error e => .error (errJson (errName e) field text)

/-- An account id: ASCII digits, written the way `toString` writes the number. -/
def isId (text : String) : Bool :=
  decide (Digits text.toList ∧ toString (digitsVal text.toList) = text)

def accountId (field text : String) : Except String Nat :=
  if isId text then .ok (digitsVal text.toList) else .error (errJson "bad_id" field text)

/-- The setup page's choice as the number `accept` compares. Text that is no id is an account
that is in no list and equal to no id (as when the texts were compared): it gets a number
above every id in play, the same number for the same text. -/
def choiceNat (base : Nat) (draw text : String) : Option Nat :=
  if text = "" then none
  else if isId text then some (digitsVal text.toList)
  else some (if text = draw then base else base + 1)

def splitLineJson (l : AccountLine) : String :=
  "{\"account\":\"" ++ acctName l.acct ++ "\",\"id\":\"" ++ toString l.id ++ "\",\"side\":\"" ++
    sideName l.side ++ "\",\"cents\":" ++ toString l.cents ++ ",\"text\":" ++
    jsonStr (showAmount l.cents) ++ "}"

/-- The ID AMOUNT pairs of one selection. -/
def shareList (field : String) : List String → Except String (List Share)
  | [] => .ok []
  | id :: text :: rest => do
    return ⟨← accountId field id, ← amount field text⟩ :: (← shareList field rest)
  | _ => .error "usage"

/-- The `allocated` field for the part of the command line after the Net Income rows, or
nothing when that part is absent. -/
def allocatedField (o : Outcome) (d c : Int) : List String → Except String String
  | [] => .ok ""
  | "re" :: reId :: "draw" :: groups => do
    let r ← accountId "re" reId
    let ds ← shareList "draw" (groups.takeWhile (· != "cap"))
    let cs ← shareList "cap" ((groups.dropWhile (· != "cap")).drop 1)
    if total ds ≠ d then throw (errJson "shares_total" "draw" (showAmount d))
    if total cs ≠ c then throw (errJson "shares_total" "cap" (showAmount c))
    let ids := r :: (ds ++ cs).map Share.id
    match ids.find? (fun i => ids.count i > 1) with
    | some i => throw (errJson "shared_account" "cap" (toString i))
    | none => pure ()
    let sel : Acct → List Share
      | .retainedEarnings => [⟨r, 0⟩]   -- one account: it takes its whole line
      | .ownersDraw => ds
      | .paidInCapital => cs
    match splitLines sel (lines o) with
    | some out => return ",\"allocated\":[" ++ ",".intercalate (out.map splitLineJson) ++ "]"
    | none => throw "usage"   -- a selection with no account
  | _ => .error "usage"

def run : List String → Except String String
  | ["amount", t] => do
    let v ← amount "amount" t
    return "{" ++ amountFields v ++
      ",\"draw_needs_confirmation\":" ++ toString (decide (drawNeedsConfirmation v)) ++ "}"
  | "plan" :: re :: draw :: cap :: rest => do
    let netIncome := rest.takeWhile (· != "re")
    let ni ← netIncome.mapM (amount "net_income")
    let r ← amount "re" re
    let d ← amount "draw" draw
    let c ← amount "cap" cap
    let n := ni.foldl (· + ·) 0
    let split ← allocatedField (plan (r + n) d c) d c (rest.dropWhile (· != "re"))
    return "{" ++ outcomeFields (plan (r + n) d c) ++ split ++ ",\"net_income\":" ++ amountJson n ++
      ",\"retained\":" ++ amountJson (r + n) ++ ",\"draw\":" ++ amountJson d ++
      ",\"cap\":" ++ amountJson c ++ ",\"drawn\":" ++ amountJson (-d) ++
      ",\"has_draws\":" ++ toString (decide (d < 0)) ++
      ",\"draw_needs_confirmation\":" ++ toString (decide (drawNeedsConfirmation d)) ++ "}"
  | "accept" :: draw :: cap :: re :: bal :: confirmed :: equity => do
    let e ← equity.mapM (accountId "equity")
    let r ← accountId "re" re
    let b ← amount "draw_balance" bal
    let conf ← match confirmed with
      | "true" => pure true
      | "false" => pure false
      | _ => throw (errJson "format" "confirmed" confirmed)
    let base := (r :: e ++ ([draw, cap].filter isId).map (fun t => digitsVal t.toList)).foldl max 0 + 1
    let d := choiceNat base draw draw
    let c := choiceNat base draw cap
    return "{\"verdict\":\"" ++ problemName (accept d c e r b conf) ++ "\"}"
  | _ => .error "usage"

def main (args : List String) : IO UInt32 := do
  match run args with
  | .ok out => IO.println out; return 0
  | .error "usage" =>
    IO.eprintln "usage: qbo_rule amount TEXT | plan RE DRAW CAP [NI ...] [re ID draw ID AMT ... cap ID AMT ...] | accept DRAW CAP RE BAL CONFIRMED [EQUITY ...]"
    return 2
  | .error json => IO.println json; return 0
