# Rulings: lean-engine

| id | date | owner's words |
| --- | --- | --- |
| LE-1 | 2026-12-06 | "Yes, run Lean itself" (on: the script hands balances to a compiled Lean program built from `formal/QboSoleClose.lean` and posts what it returns; `closing_rule.py`, the hand-copied asserts and Nagini go away) |
| LE-2 | 2026-12-06 | "so wait, this would run ENTIRELY in lean? no pacioli?" / "i mean, no python?" — answered: Pacioli stays (the entry is a Pacioli `Transaction`); Python stays for Intuit sign-in, HTTPS, the setup page and the Mac app wrapper only |
| LE-3 | 2026-12-06 | "ok great. i like this. subagents please" (on: Python does no accounting or arithmetic; the amount-text parser moves into Lean with a proof) |
| LE-4 | 2026-12-06 | "follow omni rule" |
| LE-5 | 2026-12-06 | "sure, intel runner in CI is fine." (on: question A, Intel build) — together with the task order in proposal.md, which this reply accepts |
| LE-6 | 2026-12-06 | "why would you label it for older macos? you can just say what you tested it on and say what the library was built for, i dont understand why 13 is relevant here." (on: question B; no minimum-version flag; docs state the macOS it was tested on and what the math library was built for) |
| LE-7 | 2026-12-06 | "sure, check for C, whatever." (on: measure whether building only the program still downloads Mathlib, for Terminal users) |
| LE-8 | 2026-12-07 | "ok, 15mb is fine. we already have mathlib on here then who cares" (on: keep the runnable rule in a Mathlib-free module, so the app stays about 15 MB zipped) |
