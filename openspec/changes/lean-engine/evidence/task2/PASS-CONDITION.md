# Task 2 invariant comparison: pass condition (written before the run, 2026-12-06)

Consumer: every user of the script (it must post the same entry, refuse the same inputs, give the
setup page the same verdicts). Decision waiting: whether closing_rule.py, to_cents and the Nagini
test may be deleted.

Old side: closing_rule.py (plan_cents, entry_count, entry_line, accept_code) and to_cents /
plan_closing_entry / accept in qbo_sole_close.py, run with /usr/bin/python3 (Nagini stand-in).
New side: formal/.lake/build/bin/qbo_rule (commit 10b39c2 build), called by subprocess.

PASS only if ALL hold, with 0 mismatches and each group's count printed and non-zero:
 P1 amount: for every input of AmountTextTests.ACCEPTED, REFUSED_FORMAT (text ones), the
    SUBCENT strings in the tests, and 20000 seeded random strings: program `amount` gives cents
    equal to to_cents, or error sub_cent/format equal to SubCentAmountError/AmountFormatError.
 P2 plan: for every (re, draw, cap) in a grid of cents values around each boundary (0, +-1,
    draw = -re, -re-cap, -re-cap-1, positive draws, big values) and every split of re into
    re_text + NI rows (0, 1, 2 rows, incl. negative NI): the program's outcome and journal lines
    equal plan_closing_entry's lines ((role, Debit/Credit, cents) in order), None <-> "nothing",
    InsufficientCapitalError <-> "insufficient"; for reclassify/post the from_re/from_cap/amount
    equal plan_cents' a, b.
 P3 refusals through plan: for bad texts placed in each of NI, RE, DRAW, CAP (and several bad at
    once), the old path's first refusal (order NI, RE, DRAW, CAP) and its class equal the
    program's {"error","field"}.
 P4 accept: for every combination of draw/cap in {None, ids}, equity lists, re id, draw balance
    in {-500,0,1,500}, confirmed in {True, False}: program verdict equals accept()'s verdict.
    Ids are plain digits without leading zeros (the form QuickBooks writes, and the fixtures').
Anything else, including a program crash, an unparseable line, or a group with count 0, is FAIL.
Red check: the same script, run against a deliberately broken copy of the program (a shell
wrapper that alters one answer), must FAIL; shown once.
