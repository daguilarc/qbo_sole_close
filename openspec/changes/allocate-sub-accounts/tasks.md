# Tasks

1. Lean: `allocate` in `QboRule.lean`; AL1-AL6 in `QboSoleClose.lean`.
   Check: `lake build` with no `sorry`; R1-R14, S1-S3, L1-L5 statements unchanged.
   Red: divide each share separately instead of the running sums; AL1 must fail.
2. `Main.lean`: `plan` takes each picked account's total and shares, checks the sum,
   and returns lines naming the account Id. Check: every spec scenario.
3. Python: read own balances and totals; one posted line per returned line; digest
   covers account Ids. Check: every scenario through `run_close`; for
   accounts without sub-accounts the printed output and posted body are unchanged.
   Red: drop the sum check; the fourth scenario's test must fail.
4. README: proportional default, the rounding rule, and that it is a choice users can
   change in `allocate`; replace the uncommitted text about posting the total to one
   account; R5 speaks of the Paid-In Capital total; add AL1-AL6 to the theorem list.
5. Sandbox (owner): a draw sub-account with a 2025 balance; `dry-run` shows a line for each.
