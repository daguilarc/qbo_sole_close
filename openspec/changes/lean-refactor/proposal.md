# Lean model refactor: the owner's brief (2026-12-01, verbatim)

Original model for every equivalence proof: `formal/QboSoleClose.lean` at commit f3ffb8c.
Steps 1–2 are done on main at 3dc3b3b (both judgments are `abbrev`s; S2 re-proved).

Refactor QboSoleClose.lean for simplicity and proof reuse
Objective
Refactor `formal/QboSoleClose.lean` to reduce unnecessary complexity, repetitive proofs, and redundant logical constraints while preserving all existing accounting behavior and formal guarantees.
Repository: https://github.com/daguilarc/qbo_sole_close
The resulting code should be easier to understand and maintain for someone learning Lean 4 who has experience with Python and accounting but is relatively new to dependent type theory.
Prioritize:

* General mathematical results over repeated special-case proofs.
* Readable, idiomatic Lean 4.
* Independent declarative specifications.
* Explicit traceability to accounting requirements.
* Machine-checked equivalence between the original and refactored models.

Do not pursue brevity at the expense of comprehensibility or verification rigor.
1. Establish a baseline
Before modifying anything:

* Inspect the entire Lean file, its imports, the pinned Lean toolchain, and the Pacioli dependency.
* Inspect the corresponding Python implementation and Nagini specifications.
* Build the existing Lean project and establish that all existing proofs compile.
* Run the existing Python tests and verification commands where the environment supports them.
* Record the original definitions, theorem statements, and requirement identifiers.
* Record the original total line count and non-comment, nonblank line count.

Do not upgrade Lean or Pacioli merely to facilitate this refactor.
2. Simplify decidability declarations
Investigate replacing the definitions of `positiveDrawIsContribution` and `drawNeedsConfirmation`, together with their explicit `Decidable` instances, with reducible abbreviations.
For example:

```
abbrev positiveDrawIsContribution (draw : Int) : Prop :=
  draw > 0
```

Determine whether Lean's type class inference can then synthesize the required decidability instances automatically.

3. Consolidate transaction invariants
Review R1 and R12.
These balance guarantees are already carried by Pacioli's `Transaction` type. Avoid reproving invariants that are available through existing structure projections.
Preserve the named requirement theorems as lightweight wrappers where useful for traceability or compatibility.
Generalize R2 and R11 into a single reusable theorem establishing that any balanced transaction involving the modeled `Acct` type preserves total equity under the existing `classify` function.
Use Pacioli's existing accounting equation theorem rather than independently recreating its accounting logic.
The generalized theorem should apply to arbitrary transactions of the appropriate type, not merely `closingTxn` and `reclassTxn`.
Derive the original R2 and R11 guarantees from this general theorem.
4. Consolidate R3–R6
The existing posting-property proofs repeatedly unfold `plan`, split its conditional branches, simplify hypotheses, and solve arithmetic goals.
Replace this repeated reasoning with one shared theorem establishing the substantive properties of a posted outcome:

* Owner's Draw is zeroed.
* The amount allocated from retained earnings is positive.
* Retained earnings are not reduced below zero.
* Paid-in capital is not reduced below zero when capital is used.
* Retained earnings are exhausted before paid-in capital is used.

Use explicit integer coercions where necessary to make arithmetic types unambiguous.
Retain the original named theorems as simple corollaries or projections of the combined result, rather than repeating the original proof scripts.
Consider introducing a named proposition or structure for the posting properties if it improves readability and avoids deeply nested `.1` and `.2` projections.
Do not introduce an abstraction solely to save a few lines.
5. Eliminate redundant logical constraints
Review R6, which expresses the allocation priority in two directions:

```lean
(b > 0 → (a : Int) = re) ∧
((a : Int) < re → b = 0)
```

Because `b` is a natural number, investigate retaining only the first condition in the core specification and deriving the second as a corollary.
Formally prove that the retained condition implies the removed condition.
Similarly, review R9 and R10. Derive the reclassification zeroing guarantee directly from the established characterization of the reclassification amount.
Review the remainder of the file for comparable logical redundancies.
A requirement may be removed from the core specification only if its derivability from the remaining requirements is formally established.
Preserve the original externally meaningful guarantees.
6. Redesign the closing specification
Investigate replacing the existing conjunction of biconditionals and implications in `Spec` with a declarative specification defined by pattern matching on `Outcome`.
A possible design is:

```lean
def Spec (re draw cap : Int) (o : Outcome) : Prop :=
  match o with
  | .nothing =>
      draw ≤ 0 ∧ (re ≤ 0 ∨ draw = 0)

  | .insufficient =>
      re > 0 ∧ -draw > re ∧ -draw - re > cap

  | .reclassify a =>
      positiveDrawIsContribution draw ∧
      (a : Int) = draw

  | .post a b =>
      draw + (a : Int) + (b : Int) = 0 ∧
      0 < a ∧
      re - (a : Int) ≥ 0 ∧
      (b > 0 → cap - (b : Int) ≥ 0) ∧
      (b > 0 → (a : Int) = re)
```

This is a proposed design, not an authoritative replacement. Check it against the actual original specification and adjust it if necessary.
The objective is to attach each outcome's validity conditions directly to its constructor, avoiding unnecessary reasoning about why an outcome cannot simultaneously belong to another constructor.
Preserve the distinction between:

* `plan`: the executable accounting decision procedure.
* `Spec`: an independent mathematical description of valid outcomes.

Do not define `Spec` in terms of equality with `plan`, call `plan` from `Spec`, or otherwise make the correctness theorem tautological.
Do not simply reproduce the implementation's conditional decision tree under a different name.
7. Simplify correctness and uniqueness proofs
Refactor R13 and R14 to work with the redesigned specification if that design proves advantageous.
Preserve both guarantees:

1. The output of `plan` satisfies `Spec` for every possible input.
2. Any outcome satisfying `Spec` equals the output of `plan`.

Prefer straightforward constructor analysis, simplification, and linear arithmetic reasoning.
Use existing helper theorems rather than repeatedly deriving the same intermediate facts.
Consider exposing a combined characterization theorem of the form:

```lean
theorem spec_iff_plan
    (re draw cap : Int) (o : Outcome) :
    Spec re draw cap o ↔ o = plan re draw cap := by
  ...
```

The independent specification and its uniqueness guarantee are essential because the Python implementation is verified separately against corresponding Nagini contracts.
Do not eliminate uniqueness merely to shorten the file.
8. Simplify setup-page validation proofs
Review `separateAccounts`, `drawNeedsConfirmation`, `accept`, `AcceptSpec`, and S1–S3.
Preserve the existing validation behavior, including the precise priority of error outcomes when multiple invalid conditions are present.
Investigate defining `AcceptSpec` by pattern matching on `Problem`, analogous to the proposed closing specification.
Where appropriate:

* Establish the complete correctness theorem first.
* Derive the individual acceptance and rejection characterizations from it.
* Avoid duplicating exhaustive case analysis across S1 and S2.
* Factor out recurring account-selection conditions into named predicates if doing so improves readability.
* Preserve the uniqueness theorem S3.

If the existing biconditional specification yields a simpler and more maintainable overall proof architecture, retain it.
Do not force both specifications to use identical structures merely for stylistic consistency.
9. Preserve accounting behavior exactly
This is a structural refactor, not a revision of accounting policy.
Preserve:

* The existing credit-positive, debit-negative sign convention.
* Integer-cent arithmetic.
* Positive draw reclassification.
* The existing behavior for nonpositive retained earnings.
* Insufficient-capital detection.
* Retained-earnings-first allocation.
* Transaction balancing.
* Preservation of total equity.
* Setup-page validation and error precedence.

Do not introduce new assumptions about the signs of input balances.
All guarantees must continue to hold over the original input domains, including unusual or negative balances.
Do not change the Python accounting algorithm or Nagini contracts merely to accommodate a simpler Lean proof.
10. Formally verify equivalence with the original model
Temporarily retain the original definitions under a separate namespace or in a separate verification module.
Prove that the refactored closing algorithm produces exactly the same outcome as the original algorithm for every possible input.
Prove that the original and refactored closing specifications are logically equivalent for every possible input and proposed outcome.
The intended equivalence theorem is schematically:

```lean
theorem spec_equivalent
    (re draw cap : Int) (o : Outcome) :
    Original.Spec re draw cap o ↔
    Refactored.Spec re draw cap o := by
  ...
```

Establish corresponding equivalence theorems for the setup algorithm and setup specification.
Use shared types or explicit mappings where necessary.
Where appropriate, use the original and refactored correctness and uniqueness theorems to establish specification equivalence, provided algorithm equivalence has already been established independently.
Do not rely solely on sampled inputs or regression tests to establish equivalence.
Check that every original requirement R1–R14 and S1–S3 remains provable.
After verification, remove unnecessary duplicated legacy definitions from the production module. Preserve the equivalence verification in a separate regression-proof module or other reproducible artifact so that it can be independently checked.
11. Code readability requirements
The intended maintainer is learning Lean.
Therefore:

* Use descriptive theorem and hypothesis names.
* Prefer straightforward proof steps over unnecessarily dense tactic chains.
* Avoid deeply nested anonymous conjunction projections where named fields or intermediate hypotheses would be clearer.
* Explain nonobvious tactics, coercions, and abstractions in concise comments.
* Distinguish Lean core definitions from Pacioli definitions and project-specific definitions where helpful.
* Preserve comments documenting accounting judgments and requirement identifiers.
* Avoid introducing custom tactics, macros, metaprogramming, or additional dependencies unless demonstrably necessary.
* Avoid unnecessary abstraction layers.

Do not replace a readable five-line proof with an inscrutable one-line proof merely to reduce line count.
12. Verification requirements
The completed refactor must:

* Compile using the repository's pinned Lean toolchain.
* Compile against the existing Pacioli dependency.
* Contain no `sorry`, `admit`, new axioms, or other unproved placeholders.
* Introduce no additional trusted assumptions.
* Preserve all original theorem guarantees.
* Pass the formal equivalence checks.
* Pass existing regression tests.
* Preserve compatibility with the existing Python and Nagini verification architecture.

Inspect the axiomatic dependencies of the principal correctness, uniqueness, and equivalence theorems using `#print axioms`.
Compare these dependencies against the original model. Do not mistake standard Lean logical axioms for newly introduced unproved assumptions.
If any verification command cannot be executed in the available environment, report that limitation explicitly rather than claiming verification succeeded.
13. Deliverables
Provide:

1. The refactored `formal/QboSoleClose.lean`.
2. The machine-checkable equivalence proofs.
3. A concise refactoring report containing:
   * Original and final line counts.
   * Original and final non-comment, nonblank line counts.
   * Definitions and proofs consolidated.
   * Redundant conditions removed and how their guarantees are recovered.
   * A mapping of R1–R14 and S1–S3 to their refactored proofs.
   * Build and verification results.
   * Any remaining complexities and why they were retained.
4. A beginner-oriented explanation of any new Lean concepts introduced by the refactor.

A reduction of approximately 25–35% in production-module length is a reasonable exploratory target, not a mandatory acceptance criterion. Report the size of any separate equivalence module independently.
The primary acceptance criterion is a simpler, more maintainable formal model with demonstrably equivalent accounting semantics and no reduction in verification rigor.
Implement the refactor incrementally, compiling after each major change. If a proposed simplification makes the proofs more complicated, retain the simpler original approach and explain why.
