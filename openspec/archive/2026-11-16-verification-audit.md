# Verification audit — 2026-11-16

Scope: the closing-rule formal layer (`formal/`), the implementation
(`qbo_sole_close.py`), and the correspondence between them, against
`omni-rule.md`. Every claim below was checked by running the command that
settles it; commands and results are recorded verbatim.

## Changes made in this audit

1. **Trimmed the formal layer to the core debit/credit invariants.** Removed
   theorems R3–R10 (`draw_zeroed`, `re_stays_nonneg`, `capital_stays_nonneg`,
   `capital_only_after_re`, `nothing_iff`, `insufficient_iff`,
   `reclassify_iff`, `reclass_zeroes_draw`) from `QboSoleClose.lean`; kept
   R1 (balance), R2 (equity unchanged), R3/R4 (reclassification balance and
   equity, renumbered from R12/R11), and S1 (setup-page acceptance) with its
   2,400-case grid, per decision of the repo owner. The rule's behavioral
   properties are pinned by the case grids and unit tests instead of
   theorems. README theorem list updated to match.
2. **Order-sensitive grid comparison.** `test_python_matches_model` now
   compares the ordered list of `(role, posting, amount)` tuples against the
   model on all 1,000 cases, instead of an order-blind dict. The exact
   journal entry posted is now pinned on every grid case.
3. **Sub-cent policy made explicit.** The silent `quantize` (banker's
   rounding) on all three input balances was replaced by `to_cents`, which
   refuses sub-cent input (`SubCentAmountError`) — the rule and its proofs
   are defined over whole cents, so sub-cent input is bad data, not a
   rounding decision. Seven hand-written unit tests duplicating grid-covered
   branches were removed; a refusal test was added. Documented in the script
   docstring, README, and the Lean header.

## Evidence (commands and results)

- `lake build` (formal/) — `Build completed successfully (661 jobs).`
- `lake exe cases` vs committed `formal/cases.jsonl` — byte-identical
  (1,000 cases). `lake exe selection-cases` vs
  `formal/selection_cases.jsonl` — byte-identical (2,400 cases).
- `python3 -m unittest` — `Ran 30 tests ... OK` (was 36: −7 redundant,
  +1 sub-cent refusal). Includes regeneration and diff of both grids and,
  in CI (`REQUIRE_LEAN_MODEL=1`), an axiom audit rejecting `sorry` and
  non-standard axioms.
- Live sandbox `dump-report` (exit 0): 9 amount strings found, 0 with
  sub-cent precision; report header `"Currency": "USD"`.

## Findings

- F1 (resolved): the only seam invisible to both proofs and grid was
  Decimal→cents conversion; closed by the explicit refusal policy (change 3).
- F2 (open, accepted): the grid is finite; a Python deviation at an
  off-grid input is caught only by unit tests. Optional upgrade on record:
  CI-generated random differential cases against the built Lean exe.
- F3 (open, accepted): QuickBooks integration (OAuth, report parsing,
  duplicate-post guard) is outside the proofs by design; its test is the
  sandbox procedure in the README.
