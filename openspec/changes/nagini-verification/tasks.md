# Tasks

Lean: `~/.elan/bin/lake build` in `formal/`. Nagini:
`JAVA_HOME=/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home .venv-nagini/bin/nagini closing_rule.py`.
Tests: `PATH=$HOME/.elan/bin:.venv-nagini/bin:$PATH REQUIRE_LEAN_MODEL=1 REQUIRE_NAGINI=1 python3 -m unittest`
(with JAVA_HOME as above).

1. Lean: append `Spec`, R13, R14 as in design.md.
   Check: `lake build` succeeds; `#print axioms` on R13 and R14 lists no `sorryAx`.
   Red: change the last line of `plan` to `.post (min re (-draw)).toNat 0`;
   `lake build` must fail in `draw_zeroed`; restore.
2. `closing_rule.py` exactly as in design.md.
   Check: Nagini prints `Verification successful`.
   Reds (restore after each; Nagini must fail on the named Assert):
   A `(POST, min(re, -draw), 0)` → POST; B `>= cap` → INSUFFICIENT;
   C `re <= 0 or -draw <= 0` → `re < 0 or -draw <= 0` → NOTHING;
   D `(RECLASSIFY, draw, 0)` → `(RECLASSIFY, draw, 4)` → RECLASSIFY;
   E `(NOTHING, 0, 0)` → `(NOTHING, 5, 7)` → encoding Assert.
3. `qbo_sole_close.py`: stand-in, import and `plan_closing_entry` as in
   design.md; module docstring's rule section points to closing_rule.py.
   Check: from the repo folder, `python3 -c "import qbo_sole_close, sys;
   print(hasattr(sys.modules['nagini_contracts.contracts'], '__file__'))"`
   prints `False` with the system Python (stand-in used) and `True` with
   `.venv-nagini/bin/python` (real package). Not `-I`: isolated mode drops the
   script's folder from the import path, so `closing_rule` would not be found.
4. Remove `formal/Cases.lean`, `formal/cases.jsonl`, the `cases` `[[lean_exe]]`
   in `formal/lakefile.toml`, `CASES` and `test_python_matches_model`; the
   freshness test checks `selection-cases` only. The comment above the
   closing-rule section in `qbo_sole_close.py` names `closing_rule.py`.
5. Tests: `PlanClosingEntryTests` comment says Nagini proves the rule and these
   tests cover the Decimal edge. Add:
   - `plan_closing_entry(D("50000.00"), D("-30000.00"), D("10000.00"))` →
     `[("retained_earnings","Debit",D("30000.00")), ("owners_draw","Credit",D("30000.00"))]`
   - `plan_closing_entry(D("5000.00"), D("700.00"), D("10000.00"))` →
     `[("owners_draw","Debit",D("700.00")), ("paid_in_capital","Credit",D("700.00"))]`
   - `plan_closing_entry(D("5000.00"), D("0.00"), D("10000.00"))` → `None`
   - every amount in the first case has exponent -2 (`str` ends in `.00`).
   - `test_runs_without_nagini`: a subprocess sets
     `sys.modules["nagini_contracts"] = None` (import then fails), imports
     `qbo_sole_close`, and plans `(20000.00, -30000.00, 10000.00)`; asserts the
     three lines and that the stand-in was used.
   - `test_closing_rule_verifies_with_nagini`: runs `nagini closing_rule.py`
     (from PATH or `.venv-nagini/bin`), asserts `Verification successful` in
     stdout; skips when absent unless `REQUIRE_NAGINI` is set, then fails.
   Check: full suite passes. Red: break `plan_cents` as in 2A; the Nagini test
   must fail; restore.
6. CI (`.github/workflows/ci.yml`), before the Python tests: `actions/setup-python`
   3.13, `actions/setup-java` temurin 21, `pip install nagini==1.3.1`; Python
   tests get `REQUIRE_NAGINI: "1"`. The comment above the Python tests step no
   longer mentions the 1,000 cases. `.gitignore`: add `.venv-nagini/`.
   Check: not runnable locally; reported as unverified until a push runs it.
7. Docs: README, essay.md, Lean header and `Cases.lean` mentions describe the
   chain (R13, R14, Nagini) and drop the closing-rule grid.
   Check: grep for `cases.jsonl`, `Cases.lean`, `lake exe cases`, `1,000`
   across the repo (excluding `.lake`, `.git`, `openspec/archive`, this change's
   own files) finds only `openspec/changes/reclassify-positive-draw`, whose
   grid requirement this change supersedes (stated in proposal.md).
8. After tasks 1–7 are delivered (owner, 2026-11-29): add `environment.yml`
   for the verification tools (Python, OpenJDK, Nagini with jpype1 and
   z3-solver via pip), pinned to the versions the finished project verified
   with (`.venv-nagini/bin/pip freeze`, `java -version`). README additions:
   - before Part 1's first step: create your own free Intuit developer account
     and app; use your own client_id/client_secret, never someone else's
     (`config.json` and `tokens.json` are private and gitignored); the proofs
     need no API key, since Lean and Nagini run offline;
   - in "Tests and the formal model": install Lean with elan, then the
     existing `lake` steps;
   - create and activate the environment from `environment.yml`; Lean stays a
     separate elan install (conda doesn't provide it); running the close needs
     no environment (standard library only).
   Check: a fresh `conda env create -f environment.yml` and Nagini run on
   `closing_rule.py` prints `Verification successful`, if conda is installed;
   otherwise reported as not run.
