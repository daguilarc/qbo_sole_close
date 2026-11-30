# Proving a Bookkeeping Rule: From Property Rights to Machine-Checked Theorems

*How a 600-line QuickBooks script gets a Lean 4 model, fifteen theorems, and a Nagini proof of its Python rule — and why each piece is there.*

For how to run it, how to undo it, and what its errors mean, read the [README](index.html).

---

## The short version: what this does for an accountant

Through the year, a sole proprietor pays themselves by moving profits out of
the business — cash to personal accounts QuickBooks never sees. Those
withdrawals pile up in the **Owner's Draw account**, which sits at a negative
balance showing how much was taken. At year end the books get tidied. This tool
reads the year-end Balance Sheet and reaches one of five outcomes:

- It clears the withdrawn amount out of Owner's Draw, taking it from Retained
  Earnings first and from Paid-In Capital if Retained Earnings runs short.
- It reclassifies a credit (positive) Owner's Draw balance to Paid-In Capital.
- It posts nothing.
- It stops with an error when the draws exceed all the capital available.

When it posts, it writes one journal entry, dated the first day of the new
fiscal year (January 1 for a calendar year) and numbered `CLOSE-<year>`. If you
run it again for the same year, it does nothing.

The owner of this repository decides that capital may fund draws, and that is
this tool's rule. The owner also ruled that a credit balance is owner
contributions (`positiveDrawIsContribution`, 2026-11-15). The Lean file does not
yet name the capital rule as a ruled judgment.

The formal verification layer is what makes that one command trustworthy:
the rule that decides the entry is checked by formally verified mathematical
proof, guarding against signed-number errors and invalid entries. The proofs
cover the math of the entry — that debits equal credits, that only equity
accounts move, and that the rule takes the right amounts from the right
accounts; ordinary testing covers the plumbing — fetching the balances
from QuickBooks and posting the finished entry back.

The rest of this essay explains how those guarantees are made.

> **What the proofs are, in accountant terms**
>
> - **Lean** and **Nagini** are programs that check a rule against every possible set of balances, not just the cases a person tries. Lean checks the model of the rule. Nagini checks the Python rule itself.
> - **Pacioli** is a library of accounting definitions written for Lean. It is named after Luca Pacioli, whose 1494 treatise first codified double-entry bookkeeping (§1).

## How the close works, end to end, and what the proofs add

This is the most basic adjusting entry a sole proprietor needs at year end. It is small,
so the method stays easy to see.

The tool does four things. It reads the year-end Balance Sheet, as of the last day of the
fiscal year. It applies the rule in §2 to three balances: Owner's Draw, Retained Earnings,
and Paid-In Capital. It posts one journal entry, dated the first day of the new fiscal
year and numbered `CLOSE-<year>`, or nothing. Before posting, it looks for an existing `CLOSE-<year>` entry
and stops if it finds one.

The library underneath, Pacioli, guarantees two things for any entry you build with it:
every entry balances, and an entry that touches no asset account leaves total claims on the
business (liabilities plus equity) unchanged. With this repository's judgment that all three
accounts are equity, that means total equity is unchanged.
Those guarantees say nothing about whether the amounts are right. An entry can balance and
still take the wrong amount from the wrong account.

The repository's own theorems cover the amounts. They show that the draw account closes to
zero (R3), that the close never takes Retained Earnings or Paid-In Capital below zero (R4, R5), that
the close takes from Paid-In Capital only after Retained Earnings runs out (R6). They pin
down exactly when the close posts nothing (R7′) and exactly when it raises the error (R8). The reclassification of
a positive draw follows the same pattern (R9, R10).

Judgment sits in named definitions in the Lean file, each with a comment that says who ruled
it and when. `classify` treats all three accounts as equity (ruled 2026-11-11).
`positiveDrawIsContribution` treats a credit draw balance as owner contributions (ruled
2026-11-15). The two setup-page rules, `separateAccounts` and `drawNeedsConfirmation`, govern
which accounts may be saved (ruled 2026-11-15). R2 and R11 use `classify`. R3 to R10 depend on
`positiveDrawIsContribution`: R7′, R9 and R10 state it as a condition, and R3 to R6 and R8
depend on it through the rule itself. S1 uses the
setup-page rules. R13 and R14 use `Spec`, which names `positiveDrawIsContribution`.

Outside the proofs sit the QuickBooks connection, the conversion to cents, and the journal lines that `plan_closing_entry` builds. Nagini checks the rule itself, `plan_cents`, against the specification for every input. Unit tests cover the conversion and the lines, and a test checks the setup page's 2,400 choices against the model. That is testing, not proof. §5 explains how the pieces meet.

---

## 1. What accounting actually measures

Accounting is a measurement system for **stocks and flows of property rights
over a time domain**. A *stock* is a holding of property at an instant — cash
in a bank account, equipment on the books. A *flow* is a transfer of property
across a boundary of the time domain — a sale during April, a wage payment
during a fiscal year. The balance sheet reports stocks at the boundary; the
income statement reports the flows within the interval.

The basic accounting identity is axiomatic: economic property is equivalent
to property rights in it — economic value is fully measured by **claims** on
economic output. Everything else in double-entry bookkeeping is derived from
it, not proved from anything deeper:

$$
\underbrace{\text{Assets}}_{\text{property held}} \;=\;
\underbrace{\text{Liabilities}}_{\text{claims of others}} \;+\;
\underbrace{\text{Equity}}_{\text{claims of the owner}}
$$

Double-entry bookkeeping is what you get when you take that identity
seriously, and its algebra is surprisingly clean (D. Ellerman, *On
Double-Entry Bookkeeping: The Mathematical Treatment*, 2014, the paper this
project's model cites). Each account is a **T-account**. In plain terms, it is two totals kept apart:
its debits and its credits, each a positive number. Its balance is debits minus
credits. In symbols, a T-account is a pair of unsigned numbers,

$$
T = [\,\text{debits} \mathbin{/\!/} \text{credits}\,] = [d \mathbin{/\!/} c],
\qquad d, c \in \mathbb{N}
$$

Note what is *not* here: no negative numbers, no signed currencies. Magnitude
and direction are kept apart. The "balance" of an account is the difference
$d - c$, a member of the group of differences that Ellerman calls the
**Pacioli group** (after Luca Pacioli, whose 1494 treatise first codified the
method). A *transaction* is a finite set of T-terms, and it is **balanced**
exactly when its signed sum is the zero term:

$$
\sum_i (d_i - c_i) \;=\; 0
$$

Every correctness property of a journal entry —
the thing that actually gets written into someone's books — descends from it.

A worked example makes the algebra concrete. During the year the owner
withdraws \$500 of cash. Two T-terms are written — the accumulating
withdrawal, and the reduction of cash — and the **journal entry** is simply
their record, debits first:

| Account | Debit | Credit |
| --- | ---: | ---: |
| Owner's Draw | 500 | |
| Cash | | 500 |

In the algebra: $[500 \mathbin{/\mkern-6mu/} 0] + [0 \mathbin{/\mkern-6mu/} 500]$, and the
signed sum is $500 - 500 = 0$ — the entry balances, as every entry must.

Direction, however, is relative to **account class**: a debit increases an
asset, but also increases a contra-equity account; a credit increases equity.
So "Owner's Draw, debit 500" means the owner's *claims* have been reduced —
and on the Balance Sheet, where equity accounts carry credit balances as
positive, the draw account shows up as **−500**. That class-relative
direction is the single most error-prone fact in this domain, and §2 turns on
it.

---

## 2. The problem: closing an Owner's Draw account

`qbo-closing-entry` is a once-a-year
script: it closes a sole proprietor's **Owner's Draw** account in QuickBooks
Online. During the year the owner withdraws cash; those withdrawals accumulate
in a contra-equity account. At year end, the withdrawals are re-assigned to
the equity pools that funded them. Taking from Paid-In Capital only after Retained Earnings is used up is this tool's rule, set by the owner of this repository.

The rule looks simple. Read three balances from the year-end Balance Sheet —
Retained Earnings (including the year's net income, which QuickBooks rolls
into Retained Earnings on January 1), Owner's Draw (negative when the owner
withdrew), and Paid-In Capital — and decide among five cases:

| Situation | Journal entry |
| --- | --- |
| Owner's Draw has a *credit* (positive) balance | Dr Owner's Draw, Cr Paid-In Capital — the "draws" were contributions |
| Retained Earnings ≤ 0, or no draws | post nothing |
| Draw ≤ Retained Earnings | Dr Retained Earnings, Cr Owner's Draw |
| Draw > Retained Earnings | Dr Retained Earnings (all), Dr Paid-In Capital (rest), Cr Owner's Draw |
| Draw > RE + Paid-In Capital | **error — post nothing** |

Simple — and yet this is exactly the kind of rule where off-by-a-sign and
off-by-a-boundary bugs live. The traps:

- Owner's Draw is **negative when the owner withdrew cash** (credit balances
  are positive in the equity sign convention), but the *withdrawal amount* the
  entry needs is its negation.
- A **positive** draw balance flips the rule entirely: it was a contribution,
  and gets reclassified, whatever Retained Earnings says.
- Capital may be drawn **only after** Retained Earnings is exhausted, and
  never below zero.
- The year's net income sits on its own Balance Sheet line at fiscal
  year end and belongs to Retained Earnings the moment the year closes.

Concretely, here are the entries the program plans, in journal form. Suppose
the year-end Balance Sheet reads: Retained Earnings \$20,000 (with the year's
net income rolled in), Owner's Draw **−\$30,000** (the owner withdrew),
Paid-In Capital \$10,000. The draw exceeds retained earnings, so RE is
exhausted first and capital covers the rest:

**Case: draw > retained earnings** — `CLOSE-2026`, dated January 1, 2027:

| Account | Debit | Credit |
| --- | ---: | ---: |
| Retained Earnings | 20,000 | |
| Paid-In Capital | 10,000 | |
| Owner's Draw | | 30,000 |

Balance check: $20{,}000 + 10{,}000 = 30{,}000$. Afterwards the draw account
is zero, RE is zero, and Paid-In Capital absorbed exactly the overdraw — no
account driven below zero. The balancing itself is proved (R1, §4), and so is
the no-below-zero behavior (R4 and R5, §4). Nagini checks that the Python rule meets the same specification (§5).

If instead Retained Earnings were \$50,000, the entry is smaller — RE alone
covers the draw, keeps its remaining \$20,000, and Paid-In Capital is not
touched at all (its line is simply omitted):

| Account | Debit | Credit |
| --- | ---: | ---: |
| Retained Earnings | 30,000 | |
| Owner's Draw | | 30,000 |

And the odd case: if the owner had *contributed* during the year, Owner's
Draw carries a **credit** balance — say +\$700 — and the close reclassifies it
as the contribution it was, whatever Retained Earnings is:

| Account | Debit | Credit |
| --- | ---: | ---: |
| Owner's Draw | 700 | |
| Paid-In Capital | | 700 |

Every one of these is a Pacioli `Transaction` in the model — and §4 shows
that constructing such a transaction *requires* the machine to check the
balance column before the entry can exist.

A rule with five cases over three signed integers, each case with a
boundary someone will eventually hit exactly. This essay is about how such a
rule gets *verified* rather than merely tested.

---

## 3. Four parts, one system

The repository is made of four parts with distinct jobs:

```mermaid
flowchart LR
    subgraph Lean["Lean 4 (formal/QboSoleClose.lean)"]
        M["model: plan and Spec"]
        T["theorems R1–R14, S1"]
    end
    subgraph Nagini["Nagini (closing_rule.py)"]
        N["plan_cents and assertions restating Spec"]
    end
    subgraph Grid["the setup-page answer key (dev time only)"]
        C["SelectionCases.lean"]
        J["selection_cases.jsonl (2,400)"]
    end
    subgraph Python["qbo_sole_close.py (runtime)"]
        P["plan_closing_entry · accept"]
        Q["QuickBooks OAuth · reports · posting"]
    end
    T -.->|"machine-checked"| M
    M -->|"R13, R14; assertions transcribed by hand"| N
    N -->|"Nagini proves, every integer input"| P
    M -->|"lake exe (compiles the proved model)"| C --> J
    J -->|"every test run: Python must match"| P
    P --> Q
```

- **The Lean model** states the rule as a total function over the integers, carries
  machine-checked proofs of its structural properties, and states `Spec`, the rule's
  specification.
- **The Nagini check** (`closing_rule.py`) holds the rule over whole cents, `plan_cents`,
  and assertions that restate `Spec`. Nagini proves them for every integer input.
- **The setup-page grid** is the model's own verdicts, compiled to JSON by a program built
  *from the proved model* — the bridge for the setup page.
- **The Python** is the only thing that ever runs against QuickBooks.

The split exists because of a hard fact: **most of the Python cannot be proved.**
QuickBooks is a closed hosted service; the script talks to it over OAuth and
HTTPS, and none of that — network, JSON, HTML — is a thing a proof assistant
can meaningfully cover. So the verification budget is spent on the one part
that is pure mathematics (the posting decision), which Nagini checks in Python form,
and everything else gets ordinary engineering discipline.

## 4. Inside the model: balance by construction

The model is built on **Pacioli**, a Lean 4 library that formalizes the
Ellerman construction of §1. Its core type is a transaction that *carries its
own balance proof*:

```lean
/-- The closing entry: Dr Retained Earnings `fromRE`, Dr Paid-In Capital
`fromCap`, Cr Owner's Draw `fromRE + fromCap`. -/
def closingEntries (fromRE fromCap : ℕ) : List E :=
  [⟨.retainedEarnings, (), fromRE, .debit, ()⟩,
   ⟨.paidInCapital, (), fromCap, .debit, ()⟩,
   ⟨.ownersDraw, (), fromRE + fromCap, .credit, ()⟩]

/-- Constructing the Transaction requires the proof that debits
equal credits; this is where balance is enforced. -/
def closingTxn (fromRE fromCap : ℕ) : Transaction Acct Unit ℕ Unit :=
  ⟨closingEntries fromRE fromCap, by
    intro c; cases c
    simp [closingEntries, totalDebits, totalCredits]⟩
```

That anonymous proof after `by` is the machine checking $\sum_i (d_i - c_i) =
0$ for every currency — once, universally. A currency here is a separate unit of money, such as US dollars or euros. Pacioli checks that debits equal credits within each currency separately. This tool uses one currency, so its entries need one check. **An unbalanced closing entry is
not a bug you can write; it is a value you cannot construct.** This is the
design principle Pacioli calls "make illegal states unrepresentable first,
prove second," and it is where most of the safety comes from.

Four definitions in the model are deliberately *not* proved, because they are not
mathematics — they are **judgment calls**, and the model marks them as such. Here is one:

```lean
/-- Judgment: a credit balance in Owner's Draw is owner contributions and is
closed to Paid-In Capital. Ruled by the owner of this repo, 2026-11-15. -/
def positiveDrawIsContribution (draw : Int) : Prop := draw > 0
```

Every judgment is a named definition with a ruler and a date. The proof
assistant cannot tell you whether a credit draw balance *is* a contribution —
that is accounting policy, and it lives in a comment an auditor can read.

The rule itself is one total function:

```lean
def plan (re draw cap : Int) : Outcome :=
  if positiveDrawIsContribution draw then .reclassify draw.toNat
  else if re ≤ 0 ∨ -draw ≤ 0 then .nothing
  else if -draw > re ∧ -draw - re > cap then .insufficient
  else .post (min re (-draw)).toNat (-draw - min re (-draw)).toNat
```

And on top of it, fifteen machine-checked theorems. R1, R2, R11 and R12 are the §1
invariants, taken from Pacioli. R3 to R10 say the rule picks the right amounts. R13 and R14 tie the rule to one written specification, `Spec`, which the Python rule is then checked against. S1 says which setup-page selections are saved. The table gives each theorem's source.

| # | Theorem (paraphrased) | Source |
|---|---|---|
| R1 | every closing entry balances: $\sum d = \sum c$ | Pacioli's `Transaction.balanced` |
| R2 | the close moves amounts only between equity accounts, so total equity is unchanged | Pacioli's `accounting_equation_differential` |
| R3 | the credit to Owner's Draw equals the draw, so the account closes to zero | case analysis |
| R4 | Retained Earnings is reduced by a positive amount and never goes below zero | case analysis |
| R5 | when Paid-In Capital is drawn down, it never goes below zero | case analysis |
| R6 | Paid-In Capital is touched only after Retained Earnings is used up | case analysis |
| R7′ | nothing is posted exactly when the draw is not a contribution and either Retained Earnings is at most zero or there are no draws | case analysis |
| R8 | the error fires exactly when Retained Earnings is above zero, the draw exceeds it, and the shortfall exceeds Paid-In Capital | case analysis |
| R9 | a reclassification is planned exactly when the draw is a contribution, for the amount of the draw balance | case analysis |
| R10 | the reclassification zeroes Owner's Draw | case analysis |
| R11 | the reclassification moves an amount only between equity accounts, so total equity is unchanged (as R2) | Pacioli's `accounting_equation_differential` |
| R12 | every reclassification entry balances (as R1) | Pacioli's `Transaction.balanced` |
| S1 | the setup page accepts a selection **iff** the accounts are distinct equity accounts, neither Retained Earnings, with any positive draw balance confirmed | case analysis |
| R13 | the rule meets `Spec`, the written specification: `plan`'s outcome satisfies every clause | from R3, R4, R6, R7′, R8 and R9 |
| R14 | any outcome that meets `Spec` is the one `plan` gives | case analysis |

R2 is the interesting one. From the accounting equation
$\text{Assets} = \text{Claims}$, a transaction touching no asset accounts
must change claims by exactly zero:

$$
\Delta\,\text{claims} \;=\; \underbrace{\textstyle\sum \text{claim increases}}_{\text{Cr Owner's Draw}} \;-\; \underbrace{\textstyle\sum \text{claim decreases}}_{\text{Dr RE} + \text{Dr Cap}} \;=\; 0
$$

— derived by Pacioli's theorem, not asserted. The close re-shuffles *who owns
what* without changing *what is owned*. That is the accounting meaning of a
closing entry.

## 5. The bridge: from the proofs to the Python

The Python rule is not generated from the Lean model, so the link is made of three parts.

1. **Lean states the specification and proves it pins the rule down.** `Spec` gathers what
   R3, R4, R6, R7′, R8 and R9 say about one outcome. R13 proves that `plan`'s outcome meets
   `Spec`. R14 proves that any outcome meeting `Spec` is `plan`'s. So `Spec` describes the
   rule exactly.
2. **Nagini checks the Python rule against `Spec`.** `closing_rule.py` holds `plan_cents`, the
   rule over whole cents, and `closing_rule_spec`, which restates `Spec` as one Nagini `Assert`
   per clause. Nagini is a verifier for Python: it proves each `Assert` holds for `plan_cents`
   on every integer input. Its verdict on the file is `Verification successful`.
3. **Unit tests cover the rest.** `plan_closing_entry` in `qbo_sole_close.py` converts the
   Balance Sheet's decimal amounts to cents, calls `plan_cents`, and builds the journal lines.
   Nagini does not check those steps, so the unit tests do.

Part 2 has one step no tool checks: each `Assert` has to say what its clause of `Spec` says.
The design note in [`openspec/changes/nagini-verification/design.md`](https://github.com/daguilarc/qbo_sole_close/blob/main/openspec/changes/nagini-verification/design.md) maps each line to one clause.

The setup page works the same way on a smaller scale. `formal/SelectionCases.lean` prints the
model's verdict for each of the 2,400 combinations of account-selection inputs, and the Python
`accept` function must match. That is a test, not a proof:

$$
\forall\, c \in G_{\text{setup}} :\; \text{accept}_{\text{Lean}}(c) = \text{accept}_{\text{Python}}(c)
$$

where $G_{\text{setup}}$ is the set of those 2,400 inputs. That is a finite check, while
Nagini's check covers every integer input. **Universality is proved where it can be, and the
setup page is checked at every case where it could differ.**

Freshness is machine-enforced too. On every push, CI builds the model with an axiom audit that
fails if any theorem leans on `sorry` or a non-standard axiom. The test suite regenerates the
setup-page grid from the model and diffs it against the committed file, so a stale grid fails
a test.

## 6. The seam the proofs cannot see

One place the model cannot follow the Python is the very first line of it:
converting a Decimal amount from a Balance Sheet into integer cents. The
model's world is $\mathbb{Z}$ in whole cents; the Python's world is decimal
strings off an HTTPS response. Between them sits `to_cents`:

```python
def to_cents(amount):
    """Quantize to whole cents, refusing sub-cent input instead of silently
    rounding: Balance Sheet amounts are two-decimal strings, so sub-cent
    precision means bad data, and rounding could mis-post."""
    d = Decimal(amount)
    if d != d.quantize(CENT):
        raise SubCentAmountError(...)
    return d.quantize(CENT)
```

`to_cents` refuses any amount with more than two decimal places instead of rounding
it. The model and `closing_rule.py` work in whole cents, so neither can express a sub-cent
input, and no proof checks what a rounded value would post. The unit test
`test_subcent_amounts_are_refused_not_rounded` checks the refusal. Refusing
closes that gap. A Balance Sheet with sub-cent precision is an anomaly upstream, and
software that writes to books should stop, not round.

Is sub-cent input possible? That is a factual question, and it has a factual
answer. Running the script's report dump against the live QuickBooks sandbox:

```text
amount strings found: 9
sub-cent (3+ decimal places): 0
examples: ['-7000.00', '10000.00', '5000.00', '8000.00']
```

Every amount QuickBooks produced was exactly two decimal places. The strict
policy costs nothing on real data and turns an impossible-but-silent case
into a loud anomaly detector.

---

## 7. What was actually verified (run 2026-11-29)

What was run, and what came back:

| Check | Result |
| --- | --- |
| `lake build` in `formal/` | `Build completed successfully (661 jobs).` |
| `#print axioms` on R1–R12 and S1 | each depends only on `propext`, `Quot.sound`, and for some `Classical.choice`; no `sorryAx` |
| `#print axioms` on R13 and R14 | each depends only on `propext`, `Classical.choice`, `Quot.sound` |
| `nagini closing_rule.py` | `Verification successful` |
| Deliberately broken `plan_cents`: drops the capital amount | Nagini fails, on the Assert for that case |
| Deliberately broken `plan_cents`: errors one cent early | Nagini fails, on the Assert for that case |
| Deliberately broken `plan_cents`: nothing-case boundary | Nagini fails, on the Assert for that case |
| Deliberately broken `plan_cents`: reclassifies with a stray amount | Nagini fails, on the Assert for that case |
| Deliberately broken `plan_cents`: nothing-case carries stray amounts | Nagini fails, on the Assert for that case |
| `REQUIRE_LEAN_MODEL=1 REQUIRE_NAGINI=1 python3 -m unittest` | `Ran 34 tests ... OK` |
| Deliberately broken rule A: closing entry drops the Paid-In Capital amount | build fails in `draw_zeroed` (R3) and `spec_unique` (R14); R1 and R2 still pass |
| Deliberately broken rule B: error fires when shortfall ≥ capital instead of > | build fails in `insufficient_iff` (R8) and `spec_unique` (R14); R1 and R2 still pass |
| `lake exe selection-cases` vs `selection_cases.jsonl` (2,400) | ✔ byte-identical |
| live sandbox Balance Sheet precision (run 2026-11-16) | ✔ 9/9 amounts, 2 d.p. |

Both broken rules pass R1 and R2. Pacioli's guarantees alone do not catch a wrong rule.
The theorems about the amounts do.

## 8. What is *not* covered

- **The QuickBooks integration itself**: OAuth, token refresh, report
  parsing, the duplicate-post guard. The proofs say nothing about any of it;
  ordinary unit tests and the sandbox are its test. The balances the Python reads are
  only as good as the report they came from.
- **The judgment calls**: that a credit draw balance is a contribution; that
  Owner's Draw and Paid-In Capital are distinct equity accounts. These are
  policy, marked with ruler and date in the model, and changeable by a human
  without touching a proof.
- **The hand transcription**: `closing_rule_spec` is typed by hand from `Spec`. If an `Assert`
  says something other than its clause, Nagini still proves it, and no tool catches the
  difference.
- **The conversion and the lines**: the decimal-to-cents step and the journal lines in
  `plan_closing_entry` are outside Nagini's check. Unit tests cover them, for the cases they
  contain.
- **The setup page**: its choices are checked on the 2,400 cases in the grid, not proved for
  every input.

## 9. What it all buys

Back to §1. The accounting identity says value is measured by claims, and
double-entry bookkeeping enforces it with an algebra of unsigned naturals,
meaning ordinary counting numbers ($\mathbb{N}$), never negative, plus a
direction and a zero-sum condition. Pacioli turns
that algebra into a type system; this project turns a year-end close into a
total function over that type system. What comes out the other end:

1. The entry posted to someone's books **cannot be unbalanced** — not
   "tested against," cannot be constructed.
2. It **provably re-shuffles claims without changing property** — the
   accounting equation, machine-checked.
3. The rule the Python runs, `plan_cents`, meets the proved specification **for every
   integer input**. The CI workflow is set up to run that check on every push; it has not
   run on GitHub yet.

A year-end close is a small thing to point a proof assistant at. But the
pattern is general: a verified kernel, judgments marked as judgments,
machine-checked correspondence between the proof and the running code. The
part worth proving is small enough to prove completely, so that is what gets
proved.

---

*Artifacts: [`qbo_sole_close.py`](https://github.com/daguilarc/qbo_sole_close/blob/main/qbo_sole_close.py) (runtime) · [`formal/QboSoleClose.lean`](https://github.com/daguilarc/qbo_sole_close/blob/main/formal/QboSoleClose.lean) (model
+ theorems) · [`closing_rule.py`](https://github.com/daguilarc/qbo_sole_close/blob/main/closing_rule.py) (closing rule, checked by Nagini) ·
[`formal/SelectionCases.lean`](https://github.com/daguilarc/qbo_sole_close/blob/main/formal/SelectionCases.lean), [`formal/selection_cases.jsonl`](https://github.com/daguilarc/qbo_sole_close/blob/main/formal/selection_cases.jsonl) (setup grid) ·
[`test_qbo_sole_close.py`](https://github.com/daguilarc/qbo_sole_close/blob/main/test_qbo_sole_close.py) (correspondence + integration) ·
[`.github/workflows/ci.yml`](https://github.com/daguilarc/qbo_sole_close/blob/main/.github/workflows/ci.yml) (proof checking). Theory: D. Ellerman (2014),
*On Double-Entry Bookkeeping: The Mathematical Treatment* ·
[Pacioli](https://github.com/agpalindrome/pacioli), a verified core of
accounting mechanics in Lean 4 (Apache-2.0).*



