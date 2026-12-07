# Lean engine: the script runs the proved Lean code

Rulings: `rulings.md` (LE-1 to LE-7). Evidence: `evidence/` (sweep and two measurements,
2026-12-06). Time estimate: about 4–6 hours of agent time across tasks 1–5, plus the owner's
reviews.

## Need

Diego (LE-1, LE-3): the accounting the script runs must be the proved Lean code, with no
hand-written copy in Python and no unchecked translation step. Today the rule, the journal
lines and the account check run as Python in `closing_rule.py`, checked by Nagini against
asserts copied by hand from Lean, and the amount text is parsed in Python with no proof.

## Invariant (what must not change)

For every Balance Sheet the current script reads, the new script posts the same entry, refuses
the same inputs, and gives the setup page the same verdicts. Check: the current Python
functions (`plan_cents`, `entry_line`/`entry_count`, `accept_code`, `to_cents`) are run against
the Lean program on the same inputs before the Python copies are deleted (task 2), and every
existing behavioural test passes against the Lean program afterwards.

## Map

QuickBooks report (JSON text) → Python reads the three account rows and Net Income as raw
amount text → **Lean program**: parses the text into cents, computes retained earnings plus net
income, decides the outcome, builds the journal lines, or gives the account-check verdict →
prints the answer as JSON → Python maps account roles to the chosen QuickBooks account ids and
posts the lines unchanged.

Measured (evidence/measure-core-exe-2026-12-06.md): a Lean program whose code imports only
Lean core is 2.3 MB (0.6 MB zipped), needs no Lean installed, and answers in about 3.5 ms. The
proof file can import that module and prove facts about the very definitions the program runs
(shown by building it, with a red run). A program importing the proof file instead is 106 MB
(33 MB zipped), because Pacioli brings in Mathlib.

Consequence for LE-2: the program's journal lines are a plain Lean list, not Pacioli's
`Transaction` type at run time (that type would pull in Mathlib). The proof file proves those
lines are exactly the entries of the Pacioli `Transaction` (`closingTxn`, `reclassTxn`), so
Pacioli's guarantees (balanced, equity unchanged) apply to what is posted.

## Tasks, in order (for the owner's review, omni §5.8)

1. **Lean: split runnable code from proofs, add the parser.** New module `formal/QboRule.lean`
   (Lean core only): `Outcome`, `plan`, the journal lines, `Problem`, `accept`, and the
   amount-text parser. `QboSoleClose.lean` imports it; every existing theorem keeps its
   statement. New theorems: the lines equal the Pacioli entries; the parser accepts exactly
   the plain format (`-digits`, optional `.d` or `.dd`; blank is 0) and returns its value in
   cents, and refuses everything else, telling apart the two refusals the script reports today
   (more than two decimals; anything else). A small `formal/Main.lean` program reads raw amount
   text and prints JSON. Consumer: Diego, who gets the proved code as the running code.
   Needs: nothing.
2. **Python: call the Lean program; delete the copies.** `qbo_sole_close.py` passes raw text
   to the program and posts what it returns. Before deleting `closing_rule.py`, run the old
   Python and the Lean program on the same inputs and require identical answers (the
   invariant). Then delete `closing_rule.py`, the Nagini stand-in, `to_cents`, and the Nagini
   test; keep every behavioural test, pointed at the Lean program. If the program is missing,
   the script stops with a clear message. Consumer: every user of the script. Needs: task 1.
3. **CI and packaging.** CI builds the Lean program and runs the tests against it; Java,
   Nagini and `environment.yml` go. CI also builds the program on GitHub's Intel macOS runner
   (LE-5). The Mac app bundles the program; no minimum-macOS flag is set (LE-6), and the docs
   state the macOS it was tested on and the version its math library was built for. Measure
   whether building only the program still downloads Mathlib, and document the Terminal
   route from that (LE-7). Consumer: Mac-app and Terminal users. Needs: task 2.
4. **Docs and the hygiene list.** Resolve every mention in `evidence/sweep-lines-2026-12-06.txt`
   that the change makes false: README, the Lean header, `app.py`, `_config.yml`,
   `.gitignore`, the essay Word copy. OpenSpec records of past changes stay as history.
   Consumer: readers of the README and the code. Needs: tasks 1–3.
5. **One review round** from contexts that did not do the work: spec-versus-code, and
   attackers on the parser and on the Python–Lean handoff. Consumer: Diego, before main.
   Needs: tasks 1–4.
6. **Release** a new Mac app (public; asks the owner first).

## Questions answered (LE-5 to LE-7)

A. Intel Macs. The Lean toolchain here is Apple-silicon only, and an Intel build of the
   program cannot be made or tested on this Mac without installing something. Options: build
   the Intel copy on GitHub's Intel macOS runner in CI (untested until it runs there), or say
   the app needs an Apple-silicon Mac.
B. Oldest macOS. The program can be stamped for macOS 13, but its math library is built for
   macOS 15, and nothing older than 27 was tested here.
C. Terminal users. They download the prebuilt program from the release, or build it with Lean
   (elan plus the Lean build; whether Lake still downloads Mathlib to build only the program
   is unmeasured).

## Revision (2026-12-06), task 1 gaps settled as conventions

Raised by the task 1 executor; settled by Claude as conventions under LE-1 and LE-3.
- **Program interface.** Commands `amount TEXT`, `plan …`, `accept …`, one line of JSON each,
  as the executor wrote them in `formal/Main.lean`. Wrong usage exits 2.
- **Net income.** `plan RE DRAW CAP [NET_INCOME …]` takes the raw text of every Net Income
  row; Lean parses them and adds them to retained earnings. Python does no arithmetic (LE-3).
- **Which bad amount is named.** When several amounts are bad, the program names the first in
  this order: the Net Income rows, then retained earnings, draw, capital (the script's order
  today).
- **Account ids.** QuickBooks account Ids are passed as text; the program accepts only plain
  ASCII digits without leading zeros (how QuickBooks writes them) and refuses anything else.
  Task 2's comparison runs on the Ids in the test fixtures.
- **A closing entry with no Paid-In Capital amount** has no zero Paid-In Capital line, so its
  lines equal the Pacioli entries with that line filtered out (theorem L3).

## Revision (2026-12-07), task 2 gaps settled under LE-3

Raised by the task 2 executor (its comparison passed; evidence/task2/). Settled by Claude as
conventions that keep LE-3 ("Python does no accounting or arithmetic") whole:
- **Every number Python shows or acts on comes from the program.** `plan` also returns the
  parsed balances (Net Income total; retained earnings including Net Income; draw; capital),
  each as cents and as display text, plus whether the draw needs confirmation. `amount` returns
  cents and display text. Errors carry the offending text. The display text is produced in
  `QboRule.lean`, and a theorem proves that parsing it gives back the same cents. Python
  formats the page layout and compares nothing numerically.
- **Finding the program.** In order: the `QBO_RULE` environment variable; the copy bundled in
  the Mac app (task 3); `formal/.lake/build/bin/qbo_rule`. If none exists, the script stops
  with a message saying how to build or download it.
- **`plan_closing_entry`** takes the raw texts (retained earnings, draw, capital, Net Income rows).
- **Tests.** Tests that called `to_cents` call the program through the script's own wrapper.
  `test_runs_without_nagini` and the Nagini test go with what they test; a test that a missing
  program gives the clear message replaces them. The round-trip test may take its ~7 s.

## Revision (2026-12-07), task 3 settled

- **App build.** `build_app.sh` (added by the task 3 executor) builds the app and bundles the
  program; given the Intel program from CI it builds a universal app. Accepted as the
  mechanism task 3 needed.
- **Terminal route (LE-7, measured: evidence/task3).** Building only the program compiles
  6 files and no Mathlib, but Lake clones every package's source (about 711 MB, 43 s; needs git
  and network). The docs offer two routes: download the prebuilt program from the release, or
  build it with `lake build qbo_rule`, stating that size and time.
- **Fixes held for after the review round:** the app's missing-program message tells app
  users to build with Lean; a non-digit account id from a hand-edited setup form now raises
  instead of giving "not an equity account".

## Revision (2026-12-07), review round findings to fix before push

Three reviews (spec-versus-code, handoff attack, executability) found no wrong entry from this
change. Fixes, settled by Claude:
1. **README truth.** Name the program's unproved wrapper code exactly: it adds the Net Income
   rows to retained earnings, checks account Ids, and names lines and fields, besides reading
   the command line and printing JSON; drop "nothing else" from `Main.lean`. "6 Lean files"
   becomes "6 build steps (one package setup step, two Lean files, two C compiles, one link)"
   (corrected: the first wording added up to 5). The app sentence says
   the program built here was tested on macOS 27.0.1, not the copy inside the app. Note that
   `post_entry` turns the program's text into a number for QuickBooks.
2. **The year-end job checks the accounts.** `run_close` (used by `close` and `dry-run`) runs
   the proved account check (`accept`, with the confirmation the setup page already required
   at save) and stops on any verdict other than ok, before reading or posting anything else.
   Today only the setup page runs it, so a hand-edited `config.json` can post to the same
   account twice or to Retained Earnings.
3. **Non-digit account Ids** for the draw or capital choice give the verdict "not an equity
   account" (as before) instead of an error; an Id with a comma can no longer split.
4. **A null or numeric amount in the report** is read as blank (null) or refused as bad text
   (number), with the same plain message and log line as other bad amounts, not a traceback.
5. **A stale program** built from older Lean files is refused when running from source, with
   a message to rebuild.
6. **Errors from the program** (crash, bad output, timeout) are written to the log like other
   errors. In the Mac app, a missing program says to reinstall the app, not to build with
   Lean, and the setup page shows no Reconnect button for it.
7. **`build_app.sh`** checks every prerequisite before deleting the old build, and after
   building runs the bundled program once and stops if it does not answer. The Intel job's
   inspection step cannot fail the run on its own.
8. **Plan wording.** Task 2's comparison used invented digit Ids, not the fixtures' Ids, and
   covered the rule, the parser, the display text and the verdict; the report reading,
   account mapping and posting are covered by the unit tests only.
