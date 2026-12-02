# Lean refactor, steps 3-13: report

**Update, 2026-12-01:** the equivalence check passed (and failed as expected on a deliberately broken rule), so the original-model copy and the check were deleted. Production line counts below are unchanged.

**Final state, 2026-12-01 (what is on main):** this report describes the executor's first version (398 lines). After review: `AcceptSpec` and S1–S3 went back to the biconditional form (the brief's step 8 escape clause; the rewrite had made S3 31 lines and put `Classical.choice` into S2); comments that repeated a theorem's docstring were cut to requirement tags; R13 is one case split; R13/R14 keep their original labels. Result: 347 lines, 181 non-comment (original 333 / 192). All 17 theorem statements are identical to f3ffb8c. R3, R7′ and R8 now inherit `Classical.choice` from R13/R14, which already used it. `closing_rule_spec` in closing_rule.py now restates the new `Spec` and `Posting` one Assert per Lean condition, plus four encoding Asserts; Nagini verifies it, and 17 wrong versions of `plan_cents` each fail it, including one that only the R6 Assert catches.

Nothing is committed or pushed. No Python file, Nagini contract, toolchain or Pacioli pin was touched.

## Headline

The refactored model is machine-checked equivalent to the original. `lake build` is clean and there is no `sorry` or new axiom. **It is not shorter.** The production module grew from 323 to 398 lines (184 to 216 non-comment lines). One case split of `plan` replaces the repeated proof scripts, but `Posting`, the per-clause comments and the explicit S3 case proofs cost more lines than that saved. The brief's 25-35% reduction target is missed, in the wrong direction. It was marked exploratory, so whether the trade is worth it is Diego's call.

## Files (all under `/Users/diegoaguilar-canabal/Desktop/qbo-closing-entry/formal/`)

| File | Role |
|---|---|
| `QboSoleClose.lean` | Production module, refactored. |
| `QboSoleCloseOriginal.lean` | The f3ffb8c model in namespace `QboSoleClose.Original`. |
| `QboSoleCloseEquivalence.lean` | Equivalence proofs, plus checks that R1-R14 and S1-S3 still hold with their original statements. |
| `lakefile.toml` | New `lean_lib` `QboSoleCloseEquivalence`, added to `defaultTargets` so `lake build` checks it. Toolchain and Pacioli pin unchanged. |

## Line counts

Non-comment means `/- -/` blocks (docstrings included) and `--` comments removed, then blank lines. I counted with a scratch script in the scratchpad, not in the repo.

| File | Total | Non-comment, nonblank |
|---|---|---|
| Original f3ffb8c | 333 | 192 |
| Production at 3dc3b3b (before this task) | 323 | 184 |
| Production final | 398 | 216 |
| `QboSoleCloseOriginal.lean` | 251 | 159 |
| `QboSoleCloseEquivalence.lean` | 118 | 69 |

Production vs f3ffb8c: +65 total (+20%), +24 non-comment (+12.5%).

## What was consolidated

- **R3-R6:** a structure `Posting` (fields `draw_zeroed`, `re_amount_positive`, `re_stays_nonneg`, `capital_stays_nonneg`, `re_used_first`) is the `.post` clause of `Spec`.
  - `plan_meets_spec` proves it once.
  - `posting_of_plan` extracts it from `plan = .post a b`.
  - R3-R6 are one-line projections with their original statements.
- **R7′, R8, R9:** each also repeated the split script. Each is now `eq_comm.trans (spec_iff_plan ..).symm` at one constructor. R10 was already derived from R9.
- **R2 and R11:** one theorem `transaction_equity_unchanged (t : Transaction Acct Unit ℕ Unit)`, using Pacioli's `accounting_equation_differential`. `equity_unchanged` and `reclass_equity_unchanged` are one-line applications of it.
- **`Spec`:** a `match` on `Outcome`, one condition per constructor, with no mention of `plan`.
- **`AcceptSpec`:** a `match` on `Problem`. S1 now derives from `acceptSpec_iff_accept` instead of being proved first by a four-way case split.

## Redundancies removed and how each guarantee is recovered

1. **R6 second half** (`a < re → b = 0`) is out of `Spec`. It is the second component of `capital_only_after_re`, derived from `re_used_first` and `b : ℕ`: if `b ≠ 0` then `b > 0`, so `a = re`, contradicting `a < re`.
2. **Old `Spec` cross-exclusions.** The old `Spec` had separate iff clauses saying a `.post` outcome is not `.nothing`, `.insufficient` or `.reclassify`. Those are now consequences that `spec_unique` derives with `omega`.
   - R5 (`capital_stays_nonneg`) had to become an explicit `Posting` field. The old `Spec` never stated it. It was implied by the `.insufficient` iff clause.
   - Control: deleting `cap_nonneg` in the `.post` branch of `spec_unique` fails at `QboSoleClose.lean:226:35` (`simp made no progress`).
3. **`AcceptSpec` cross-exclusions.** The old six iffs also said each condition is false for every other verdict. S3 now recovers this: each clause forces `accept` to give that verdict.
4. **Why removal is allowed.** `spec_equivalent` and `acceptSpec_equivalent` prove the new specs equivalent to the old ones, so every removed conjunct is implied by what remains.
5. **R9/R10:** nothing further to remove.

## Mapping R1-R14, S1-S3 (production names; statements of R1-R12 and S1 unchanged)

| Req | Theorem | Proof now |
|---|---|---|
| R1 | `balances` | `Transaction.balanced` projection (unchanged) |
| R2 | `equity_unchanged` | `transaction_equity_unchanged (closingTxn a b)` |
| R3 | `draw_zeroed` | `Posting` field via `posting_of_plan`, then `omega` for the cast |
| R4 | `re_stays_nonneg` | `Posting` fields |
| R5 | `capital_stays_nonneg` | `Posting` field |
| R6 | `capital_only_after_re` | `re_used_first`; second half derived |
| R7′ | `nothing_iff` | `spec_iff_plan` at `.nothing` |
| R8 | `insufficient_iff` | `spec_iff_plan` at `.insufficient` |
| R9 | `reclassify_iff` | `spec_iff_plan` at `.reclassify a` |
| R10 | `reclass_zeroes_draw` | from R9 (unchanged) |
| R11 | `reclass_equity_unchanged` | `transaction_equity_unchanged (reclassTxn a)` |
| R12 | `reclass_balances` | `Transaction.balanced` projection (unchanged) |
| R13 | `plan_meets_spec`, `spec_iff_plan` | `unfold plan`, three `split`s, `omega`; proved first, R3-R9 derive from it |
| R14 | `spec_unique` | cases on the outcome, `split_ifs`, `omega` |
| S1 | `accept_ok_iff` | `acceptSpec_iff_accept` at `.ok` |
| S2 | `accept_meets_spec` | cases on both options, `split_ifs`, `simp_all` |
| S3 | `acceptSpec_unique` | one explicit case per `Problem` |

## Equivalence (`QboSoleCloseEquivalence.lean`)

- `plan_equivalent` and `accept_equivalent` hold for all inputs, by `rfl`. I left the `plan` and `accept` bodies untouched.
- `spec_equivalent` and `acceptSpec_equivalent` are iffs for all inputs and outcomes/verdicts. They are proved from each model's correctness and uniqueness theorems plus the algorithm equality, the route the brief allows.
- **R1-R12 and S1:** `example : @Original.X = @X := rfl`. This type-checks only if the two statements are identical.
- **R13, R14, S2, S3:** the original statement is proved from the production theorems through the equivalence theorems.

## Build and verification (all run this session)

- **Build:** `lake build` in `formal/` (Lean v4.32.0, Pacioli rev 06b1e85b…) reports "Build completed successfully (664 jobs)" with no warnings. Baseline at 3dc3b3b: 661 jobs, success.
- **Placeholders:** `grep sorry|admit|axiom` over the three Lean files finds nothing.
- **`#print axioms`, original vs refactored:**
  - `plan_meets_spec` and `spec_unique`: [propext, Classical.choice, Quot.sound] in both.
  - `accept_meets_spec`: original [propext, Quot.sound]; refactored also has Classical.choice. That is a standard Lean axiom, not a new assumption.
  - `acceptSpec_unique`, `equity_unchanged`, `reclass_equity_unchanged`, `transaction_equity_unchanged`: [propext, Quot.sound] in both.
  - `plan_equivalent`: no axioms. `accept_equivalent`: [propext, Quot.sound]. `spec_equivalent` and `acceptSpec_equivalent`: [propext, Classical.choice, Quot.sound].
  - Only Lean's standard three appear.
- **Positive control:** I changed `drawNeedsConfirmation` from `bal > 0` to `bal > 1` in production. Production still built, and the Equivalence module went red (`Not a definitional equality` at `accept_equivalent`, `Type mismatch` at the S1 and S3 checks). I restored the file and rebuilt green.
- **Python:** `REQUIRE_NAGINI=1 python3 -m unittest test_qbo_sole_close` with the given JAVA_HOME/PATH gives "Ran 62 tests … OK", including Nagini verification. I ran it only after the Lean edits. `git status` shows only `formal/` and `openspec/` paths changed, so the result equals the pre-change one by construction.
- **Not Lean-verified:** the nine shared declarations (next section) match f3ffb8c by text comparison only (the `grep -A12` comparison, all SAME).

## Shared declarations (a choice the brief left open)

`QboSoleCloseOriginal.lean` is the f3ffb8c file with the namespace changed and nine declarations shared with production instead of repeated: `Acct`, `classify`, `E`, `closingEntries`, `closingTxn`, `reclassEntries`, `reclassTxn`, `Outcome`, `Problem`.

- **Reason:** the equivalence statements compare `Outcome` and `Problem` directly, with no mapping lemmas.
- **Cost:** Lean does not prove those nine equal to the originals; only the text check does. The alternative is a fully verbatim copy with its own types and an `Outcome`/`Problem` mapping. I did not build it because the brief does not ask for equivalence of the transaction objects.
- The rest of the Original module is f3ffb8c text, including the `def`-plus-`Decidable`-instance judgments. It compiles unmodified.

## Where I did not follow the brief

- **R1/R12 (step 3):** left as they were. They are already one-line `.balanced ()` projections. I built a general `transaction_balances` with wrappers, found it added lines and removed none, and removed it.
- **Step 8, named predicate for the account-selection conditions:** not done. `∃ d c, draw = some d ∧ cap = some c ∧ …` repeats in four `AcceptSpec` clauses. Naming it would hide the `Option` unpacking a learner needs, and `separateAccounts` already names the shared judgment.
- **`Spec` sketch:** the `.nothing` clause uses `¬ positiveDrawIsContribution draw` instead of `draw ≤ 0`, so the ruled judgment appears by name (omni 3.1).

## Remaining complexity

- `plan` and `accept` are unchanged, because they are the executable procedures the Python mirrors.
- `plan_meets_spec` still needs a nested `split` over `plan`'s if-chain. It is now the only place that does.
- `omega` and `simp` need `positiveDrawIsContribution` and `drawNeedsConfirmation` named explicitly, even though both are `abbrev`s.

## Failures Diego, as a reader learning Lean, would still hit

1. Dense tactic lines remain: S2 `cases draw <;> cases cap <;> simp only [accept] <;> (try split_ifs) <;> simp_all […]` and `split_ifs <;> first | rfl | omega` in `spec_unique`. A failing branch is reported against the combined goal, not by branch.
2. `omega` does not see through the two `abbrev` judgments. It reports "could not prove the goal" with a counterexample that ignores the judgment until he unfolds it. I hit this twice.
3. `nothing_iff`, `insufficient_iff` and `reclassify_iff` are terms `eq_comm.trans (spec_iff_plan ..).symm`. They typecheck only because Lean unfolds the `match` in `Spec` by definitional equality. If that stops working, the error is a long "type mismatch".
4. `▸` (in `spec_iff_plan` and the Equivalence file) and `rfl` proving whole-theorem equality by proof irrelevance (`@Original.X = @X := rfl`) are not obvious from Python.
5. S3's ok-case ends in `simp only […]` then a bare `simp`. A non-terminal bare `simp` can break on a Lean or Mathlib upgrade.
6. Inside `QboSoleClose.Original` the outer namespace is open implicitly, so a bare `plan` or `Spec` means the innermost definition. Reading it beside the production `Spec` needs care.
7. The file is longer. The gain is one proof of each posting property, not fewer lines.

## Unforeseen by the brief

- **The new `Spec` is not a transcription of Python `closing_rule_spec`.**
  - It states R5, which the old `Spec` and the Nagini asserts lack.
  - It derives R6's second half, which `closing_rule.py:54` still asserts.
  - Nagini stays sound because `spec_equivalent` ties the old and new `Spec`.
  - The `closing_rule.py` docstring ("each Assert is one part of the Lean `Spec`") and `README.md:137` ("gathers R3, R4, R6, R7′, R8 and R9") are now loosely worded. I changed neither.
  - **Open question for Diego:** reword those two sentences or leave them?
- **CI axiom-audit gap.** `.github/workflows/ci.yml` sets `axiom-audit-root: QboSoleClose`, so the CI axiom audit does not cover the Equivalence module. CI still builds it, since it is a default target. I ran `#print axioms` on it by hand. Editing `ci.yml` was outside the brief.
- **The brief's `Spec` sketch silently needs R5 for uniqueness** (see redundancy item 2).
- **`lakefile.toml` had to change** to build the extra modules. The brief did not say how a "separate module" should be wired in.
- **The positive-control and line-count scripts live only in the session scratchpad.**

## Beginner explanations of new Lean concepts

- **`structure … : Prop` (`Posting`):** a named bundle of facts, like a Python dataclass whose fields are proofs. Access a field with `h.re_used_first`. It replaces the nested `.1`/`.2` of an anonymous `A ∧ B ∧ C`.
- **`def Spec … := match o with | .nothing => …`:** a proposition defined by cases on an enum, like a Python `match` returning a boolean. Lean unfolds it automatically once `o` is a known constructor.
- **`rfl`:** proof that two things are equal because they compute to the same term. `plan_equivalent` is `rfl` because both `plan`s are the same `if` chain. `@Original.X = @X := rfl` works only if the two theorems state the same thing, since any two proofs of one statement are equal (proof irrelevance).
- **`h ▸ e`:** use the equation `h : x = y` to rewrite the type of `e`.
- **`eq_comm.trans (…).symm`:** chains two logical equivalences. `.symm` flips one and `.trans` joins them. Here it turns `Spec o ↔ o = plan` into `plan = o ↔ Spec o`.
- **`abbrev` vs `def`:** an `abbrev` unfolds freely, so Lean finds `Decidable` instances through it. `omega` and `simp` still need the name listed to look inside.
- **`namespace A.B`:** names from `A` stay visible inside, and a new definition in `B` shadows an outer one of the same name.
- **Lake `lean_lib` with `roots`:** a build target made of several files. `lake build` compiles every default target, which is how the Equivalence module gets checked.
