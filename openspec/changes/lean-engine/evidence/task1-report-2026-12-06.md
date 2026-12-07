Task 1 is finished and the final tree builds. Nothing is committed, no Python file was touched, and the manifest and toolchain hashes match the "before" values. omni-rule.md read in full; it binds this report.

**What now stands**
- **Build:** `lake build` completed successfully (662 jobs). `lake build qbo_rule` completed successfully (6 jobs).
- **`sorry`:** `grep -c sorry` gives 0 in all three Lean files.
- **Pacioli pin and toolchain:** unchanged.
- **Machine and limits:** Lean 4.32.0, arm64. I ran one build at a time, ran no `lake update` and installed nothing.

**Files, all in /Users/diegoaguilar-canabal/Desktop/qbo-closing-entry/formal/**
- `QboRule.lean` (new, Lean core only, 138 lines) holds:
  - `Acct`, `positiveDrawIsContribution`, `Outcome`, `plan`, `Side`, `Line`, `lines`, `drawNeedsConfirmation`, `Problem`, `accept`;
  - the parser: `AmountError`, `isDigit`, `digitsVal`, `Digits`, `splitDigits`, `parseMagnitude`, `parseAmount`.
  - The moved definitions and their ruling comments are verbatim, except `ℕ` is written `Nat`.
- `QboSoleClose.lean` (669 lines) now imports `QboRule`, with those definitions removed, and has the new theorems.
- `Main.lean` (109 lines) is the program.
- `lakefile.toml`: appended `lean_lib QboRule` and `lean_exe qbo_rule` (root `Main`). No minimum-macOS flag, per LE-6.
- `Main.lean` now follows the proposal's revision section:
  - `plan RE DRAW CAP [NET_INCOME ...]` parses every net-income text in Lean and adds them to RE.
  - The first bad amount is named in this order: the net-income rows, then RE, DRAW, CAP.
  - Other commands: `amount TEXT` and `accept DRAW|- CAP|- EQUITY_CSV RE_ID DRAWBAL CONFIRMED`.
  - Account ids must be plain ASCII digits without leading zeros, otherwise `{"error":"bad_id"}`.
  - Wrong usage prints to stderr and exits 2.

**New theorem statements (written before the proofs; first compiled with `sorry`)**
Statement files are saved as `QboSoleClose.statements-with-sorry.lean` and `QboSoleClose.statements-typechecked.lean` in `/private/tmp/claude-501/-Users-diegoaguilar-canabal-Desktop/9361cfdc-e77f-4aa9-b6d0-4dbb073f2664/scratchpad/t1/` (all later paths below are relative to that directory, `$S`). The `#check @` output is in `checknew.txt`.

Journal lines are Pacioli's entries (`Line.toEntry` maps a line to a Pacioli `Entry`):
- L1 `lines_reclassify (a : ℕ) : (lines (.reclassify a)).map Line.toEntry = reclassEntries a`
- L2 `lines_post_with_capital (a b : ℕ) (h : 0 < b) : (lines (.post a b)).map Line.toEntry = closingEntries a b`
- L3 `lines_post_without_capital (a : ℕ) : (lines (.post a 0)).map Line.toEntry = (closingEntries a 0).filter (fun e => decide (e.account ≠ .paidInCapital))`
- L4 `lines_form_transaction (o : Outcome) : ∃ t : Transaction Acct Unit ℕ Unit, t.entries = (lines o).map Line.toEntry`, so the posted lines balance.
- L5 `lines_equity_unchanged (o : Outcome) : claimIncrease classify () ((lines o).map Line.toEntry) = claimDecrease classify () ((lines o).map Line.toEntry)`. It depends on the judgment `classify`.

Amount text. `PlainAmount cs v` means `cs = []` with `v = 0`, or an optional `-`, whole digits, then nothing or `.` and 1 or 2 digits. `v` is the value in cents, with `.5` meaning 50 cents and `.05` meaning 5. `SubCentAmount cs` is the same shape with 3 or more decimal digits.
- A1 `parseAmount_ok_iff (cs) (v : Int) : parseAmount cs = .ok v ↔ PlainAmount cs v`
- A2 `parseAmount_subCent_iff (cs) : parseAmount cs = .error .subCent ↔ SubCentAmount cs`
- A3 `parseAmount_format_iff (cs) : parseAmount cs = .error .format ↔ ((¬ ∃ v, PlainAmount cs v) ∧ ¬ SubCentAmount cs)`

Two theorems I added, which the plan did not list:
- A0a `isDigit_iff (c : Char) : isDigit c = true ↔ ('0' ≤ c ∧ c ≤ '9')`
- A0b `digitsVal_cons (c) (ds) : digitsVal (c :: ds) = (c.toNat - 48) * 10 ^ ds.length + digitsVal ds`

Why I added them: a first red run, changing the digit range `≤ 57` to `≤ 58`, did not fail the build. A1 to A3 were stated in terms of the implementation's own `isDigit` and `digitsVal`, so the claim "ASCII digits only, exact value" was not covered. With A0a and A0b, that same break now fails (see R8 and R9 below). The helper lemmas `splitDigits_spec`, `splitDigits_append`, `fracText_head`, `parseMagnitude_ok_iff` and `parseMagnitude_subCent_iff` carry A1 and A2.

**Existing theorems: statements unchanged**
- `$S/Check.lean` runs `#check @` and `#print axioms` on all 20 existing theorems, plus `#print` of `Acct`, `Outcome`, `Problem`, `plan`, `accept`, `Spec`, `Posting`, `AcceptSpec`, `separateAccounts`, `closingEntries`, `reclassEntries`, `positiveDrawIsContribution` and `drawNeedsConfirmation`.
- Before and after outputs are `check-before.txt` and `check-after.txt`, both 142 lines. The comparison command was `diff check-before.txt check-after.txt`, and it printed nothing, so the files are identical. That includes the `#print` of the moved definitions.
- Existing axioms are unchanged:
  - `[propext, Quot.sound]` for `transaction_equity_unchanged`, `balances`, `reclass_balances`, `equity_unchanged`, `reclass_equity_unchanged`, `accept_ok_iff`, `accept_meets_spec` and `acceptSpec_unique`.
  - `[propext, Classical.choice, Quot.sound]` for `plan_meets_spec`, `spec_unique`, `spec_iff_plan`, `posting_of_plan`, `draw_zeroed`, `re_stays_nonneg`, `capital_stays_nonneg`, `capital_only_after_re`, `nothing_iff`, `insufficient_iff`, `reclassify_iff` and `reclass_zeroes_draw`.
  - No `sorryAx` anywhere.
- Axioms of the new theorems:

| theorem | axioms |
|---|---|
| `lines_reclassify` | `[propext]` |
| `lines_post_with_capital`, `lines_post_without_capital`, `lines_form_transaction`, `lines_equity_unchanged` | `[propext, Quot.sound]` |
| `parseAmount_ok_iff`, `parseAmount_subCent_iff`, `parseAmount_format_iff` | `[propext, Quot.sound]` |

- A0a and A0b were added after that listing, and I did not run `#print axioms` on them. I did not re-run `Check.lean` after adding them either. The final `lake build` passed with them in place, and `grep -c sorry` is 0.

**Red runs.** Each was a temporary edit to a definition the theorem covers, then `lake build QboSoleClose`, with the file restored afterwards. After the last restore the shasums matched the good copies and the build passed (662 jobs). Raw outputs are in `$S/red-R*.txt`.

| run | edit | theorems that went red |
|---|---|---|
| R1, `QboRule.lean` | `.ownersDraw, .debit, a` → `.credit` in the reclassify lines | L1 (`lines_reclassify`): "unsolved goals" at 313:67 |
| R2, `QboRule.lean` | `.paidInCapital, .debit, b` → `.credit` | L2 (`lines_post_with_capital`): "unsolved goals" at 318:65 |
| R3, `QboRule.lean` | `.ownersDraw, .credit, a + b` → `a + 1` in the no-capital case | L3 (`lines_post_without_capital`) at 325:84 and L4 (`lines_form_transaction`) at 340:4, both "unsolved goals" |
| R8, `QboRule.lean` | digit range `≤ 57` → `≤ 58` | A0a `isDigit_iff`: "Type mismatch" at 396:2 |
| R9, `QboRule.lean` | `digitsVal` step `acc * 10` → `acc * 11` | A0b `digitsVal_cons` ("Type mismatch: After simplification" at 416:2); the helper `digitsVal_foldl` also fails |
| R10, `QboRule.lean` | `parseAmount [] = .ok 0` → `.error .format` | A1 (`parseAmount_ok_iff`) at 566:6 ("No goals to be solved") and 587:6 (`rfl` failed) |
| R11, `QboSoleClose.lean` | in `PlainAmount`, `d.length ≤ 2` → `≤ 3` | A1 at 576:47, 584:48 and 589:26, "Application type mismatch" |
| R12, `QboSoleClose.lean` | in `SubCentAmount`, `2 < d.length` → `1 < d.length` | A2 (`parseAmount_subCent_iff`) at 623:41, 631:42 and 633:94, "Application type mismatch" |
| R13, `QboSoleClose.lean` | in `amountCents`, drop the negation after `-` | A1 at 577:12 (unsolved goals) and 604:8 (`rfl` failed) |

- Earlier parser breaks (R4 `d.length = 2` → `= 3`, R5 drop negation in `parseAmount`, R6 wrong error for non-`.` text, R7 `Digits d` → `d ≠ []`) also failed the build, but in the helper lemmas `parseMagnitude_ok_iff`, `parseMagnitude_subCent_iff` and `parseAmount_neg`, not directly in A1 or A2.
- **L5 has no independent red.** Its proof is `lines_form_transaction` plus the existing `transaction_equity_unchanged`. A break that unbalances the lines fails L4, and L5 only fails if L4's statement does.
- **A3 has no independent red.** Its proof uses only A1, A2 and the fact that `parseAmount` returns `ok`, `subCent` or `format`, so it holds whenever A1 and A2 do. Any parser break that makes A3's statement false already fails A1 or A2.

**Program checks (`$S/cmp.py` runs both; the program is `.lake/build/bin/qbo_rule`)**
- **Python comparison:** every input in `AmountTextTests.ACCEPTED` (13) and `REFUSED_FORMAT` (30 strings) was run through the program's `amount` command and Python's `to_cents`, comparing cents, `sub_cent` or `format`. There were 0 mismatches, including the zero-width, Arabic-Indic and full-width digit cases and `100.00\n`. The program's cents also equal the test's expected cents for all 13 accepted inputs.
- **Extra sub-cent and malformed inputs:** 11 more (`1.234`, `-0.001`, `0.000`, `00.123`, `1.`, `1.2.3`, `1.2e3`, `١.23` and others) all matched.
- **Random fuzz:** 6000 random strings (seed 20261206) gave 0 mismatches. They split into 2248 accepted, 12 sub-cent and 3740 format. Only 12 sub-cent cases is a thin sample for that branch.
- **Not testable:** the two non-string entries in `REFUSED_FORMAT` (`100.5` and `100` as floats and ints) cannot be passed to a program. Python must keep refusing non-text itself.
- **Sample JSON, the exact output:**
```
amount 100.5       {"cents":10050}
amount -0.05       {"cents":-5}
amount 1.234       {"error":"sub_cent","field":"amount"}
amount 1e2         {"error":"format","field":"amount"}
plan 100 -30 50    {"outcome":"post","from_re":3000,"from_cap":0,"lines":[{"account":"retained_earnings","side":"Debit","cents":3000},{"account":"owners_draw","side":"Credit","cents":3000}]}
plan 100 -300 50   {"outcome":"insufficient","lines":[]}
plan 100 20 5      {"outcome":"reclassify","amount":2000,"lines":[{"account":"owners_draw","side":"Debit","cents":2000},{"account":"paid_in_capital","side":"Credit","cents":2000}]}
plan 0 -30 50      {"outcome":"nothing","lines":[]}
plan 60 -30 50 40 0.5      -> post 3000 (net income 40 and 0.5 added to RE, so RE is 100.50)
plan 100 -30 50 1.234      {"error":"sub_cent","field":"net_income"}
plan 100 x 5 1.234         {"error":"sub_cent","field":"net_income"}   (net income named before the bad draw)
plan 100 -30 5x            {"error":"format","field":"cap"}
accept 1 2 1,2,3 9 -5 false   {"verdict":"ok"}
accept 1 2 1,2,3 9 5 false    {"verdict":"unconfirmed_positive_draw"}
accept 1 2 1,2,3 9 5 true     {"verdict":"ok"}
accept - 2 1,2,3 9 5 false    {"verdict":"missing"}
accept 1 1 1 9 5 false        {"verdict":"same"}
accept 9 2 1,2 9 5 false      {"verdict":"retained_earnings"}
accept 3 2 1,2 9 5 false      {"verdict":"not_equity"}
accept 01 2 1,2 9 5 false     {"error":"bad_id","field":"draw"}
accept 1 2 1,2 9 5 maybe      {"error":"format","field":"confirmed"}
bogus                         usage on stderr, exit 2
```
- **Program size:** `ls -l` gives 2,301,984 bytes. `gzip -c | wc -c` gives 622,846, and `ditto` zip gives 623,203. `file` says Mach-O 64-bit executable arm64, and `otool -L` shows only libc++ and libSystem. The Mathlib-linked 106 MB figure does not apply, since `Main.lean` imports `QboRule` only.
- **Timing:** I did not re-measure it. The earlier measurement for a program of the same shape was about 3.5 ms per call.

**Failures Diego or a later reader would hit**
1. **Proofs about the digit and number meaning rest on two definitions.** A1 to A3 say "plain" in terms of `Digits` and `digitsVal`, not raw characters. A0a and A0b tie those to ASCII `0` to `9` and place value. Without them R8 and R9 passed. Anyone who changes `isDigit` or `digitsVal` should expect A0a or A0b to fail first.
2. **A shell test pitfall.** In my first sample loop an empty argument was dropped by zsh, which looked like `amount ""` exiting with usage. That was the shell, not the program. The Python comparison passes `""` explicitly and it gives 0.
3. **Account ids are numbers in the proof but text from QuickBooks.** The program refuses ids that are not plain digits without leading zeros; I only tested `01`. Task 2's fixtures need to confirm real QuickBooks ids pass.
4. **The `QboSoleClose.lean` header comment is now partly false.** It still says `to_cents`, `closing_rule.py` and Nagini. That is a task 4 item and I left it.
5. **`Main.lean` signals "usage" through a string match** on `.error "usage"`. A JSON error never equals that string, so it works, but it is fragile if someone edits the messages.
6. **Intel and older macOS are untested.** Everything ran on macOS 27, arm64. `otool -l` was not re-run on this build for its minimum-macOS stamp, so the figure in `measure-core-exe-2026-12-06.md` (99.0 by default) is the last evidence.
7. **L5 and A3 pass whenever their dependencies do.** A reader should not count them as separate checks of `lines` or `parseAmount`.
