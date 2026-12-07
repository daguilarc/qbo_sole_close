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

## Amendment 2026-12-07 (written before the re-run, after the program gained display text)
The program now also returns text. The comparison (compare.py, v1 kept as compare-v1.py) keeps
P1-P4 and adds, with 0 mismatches and non-zero counts, against the OLD Python (dollars, to_cents,
sum, `> 0`), which is still on disk until this passes:
 E1 amount: "text" == dollars(to_cents(x)) for every accepted input of P1; "draw_needs_confirmation"
    == (cents > 0); every error answer has "text" == the input string exactly (all 20047 inputs,
    including quotes, backslashes, newlines and non-ASCII).
 E2 plan: net_income / retained / draw / cap "cents" equal old sum(NI), re+sum(NI), draw, cap and
    their "text" equals dollars() of it; "drawn" equals -draw (cents and dollars()); every line's
    "text" == dollars(line cents); "draw_needs_confirmation" == (draw > 0).
 E3 plan refusal: "text" == the first offending text in the order NI rows, RE, DRAW, CAP.
 E4 display round trip: for every cents c in -3000..3000 and 12 large values, the program's text
    for amount(dollars(c)) == dollars(c).
Red: the same script against a copy whose `plan` answer has retained text changed, must FAIL.
