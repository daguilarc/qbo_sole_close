"""Tests for the closing-entry rules in qbo_sole_close.py.

Balances use the Balance Sheet's sign convention: equity accounts with a
credit balance are positive, so Owner's Draw is negative when the owner
has withdrawn cash.

Run with:  python3 -m unittest -v
"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from qbo_sole_close import (AmountFormatError, InsufficientCapitalError, SubCentAmountError, accept,
                            amount, balance, plan_closing_entry, report_rows)

HERE = Path(__file__).resolve().parent


def as_tuples(lines):
    return [(l.role, l.posting, l.amount) for l in lines]



def temp_dir(test):
    """A temporary folder that is deleted when the test finishes."""
    import tempfile
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    return Path(tmp.name)


FAKE_SECURITY = r'''#!@PYTHON@
# Stands in for /usr/bin/security (CI runs on Linux): keeps items in a JSON file and logs every command line.
import json, os, shlex, sys
STORE, LOG = "@STORE@", "@LOG@"


def run(argv):
    data = json.load(open(STORE)) if os.path.exists(STORE) else {}
    cmd, opts = argv[0], argv[1:]
    opt = lambda flag: opts[opts.index(flag) + 1] if flag in opts else None
    key = f"{opt('-s')}\t{opt('-a')}"
    if cmd == "find-generic-password" and "-w" in opts:
        if key not in data:
            return 44
        value = data[key]   # the real Keychain returns anything outside printable ASCII as hex (measured on macOS)
        print(value if all(32 <= ord(c) <= 126 for c in value) else value.encode().hex())
        return 0
    if cmd == "add-generic-password":
        if key in data and "-U" not in opts:
            return 45
        data[key] = opt("-w")
    elif cmd == "delete-generic-password":
        if key not in data:
            return 44
        del data[key]
    else:
        return 2
    json.dump(data, open(STORE, "w"))
    return 0


with open(LOG, "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\n")
if sys.argv[1:] == ["-i"]:
    code = 0
    for line in sys.stdin:
        if len(line) > 4097:   # the real `security -i` refuses a longer line with exit 1 (measured on macOS)
            code = 1
            continue
        code = run(shlex.split(line)) or code
    sys.exit(code)
sys.exit(run(sys.argv[1:]))
'''


class FakeKeychain:
    """The Keychain for a test: a fake `security` program behind qbo_keychain, so the real
    command building runs. `items` are what it holds; `argv` is every command line it was given."""
    def __init__(self, test):
        import qbo_keychain
        from unittest import mock
        self.dir = temp_dir(test)
        self.store, self.log, program = self.dir / "store.json", self.dir / "argv.log", self.dir / "security"
        program.write_text(FAKE_SECURITY.replace("@PYTHON@", sys.executable)
                           .replace("@STORE@", str(self.store)).replace("@LOG@", str(self.log)))
        program.chmod(0o755)
        patcher = mock.patch.object(qbo_keychain, "SECURITY", str(program))
        patcher.start()
        test.addCleanup(patcher.stop)
        self.kc = qbo_keychain

    def items(self):
        return json.loads(self.store.read_text()) if self.store.exists() else {}

    def put(self, env, account, value):
        self.store.write_text(json.dumps({**self.items(), f"{self.kc.service_for(env)}\t{account}": value}))

    def get(self, env, account):
        return self.items().get(f"{self.kc.service_for(env)}\t{account}")

    def argv(self):
        return [json.loads(l) for l in self.log.read_text().splitlines()] if self.log.exists() else []

class PlanClosingEntryTests(unittest.TestCase):
    # Lean proves the rule, its journal lines and the amount parser (formal/QboSoleClose.lean),
    # and the script runs that program. These tests cover the handoff: the amount texts go in,
    # the accounts, sides and amounts come out for QuickBooks, and the error's message text.
    # Amounts are the Balance Sheet's text.

    def test_draw_within_retained_earnings_omits_capital_line(self):
        lines = plan_closing_entry("50000.00", "-30000.00", "10000.00")
        self.assertEqual(as_tuples(lines), [
            ("retained_earnings", "Debit", 3000000),
            ("owners_draw", "Credit", 3000000),
        ])
        self.assertTrue(all(l.text == "30000.00" for l in lines))

    def test_positive_draw_is_reclassified(self):
        lines = plan_closing_entry("5000.00", "700.00", "10000.00")
        self.assertEqual(as_tuples(lines), [
            ("owners_draw", "Debit", 70000),
            ("paid_in_capital", "Credit", 70000),
        ])

    def test_no_draw_plans_nothing(self):
        self.assertIsNone(plan_closing_entry("5000.00", "0", "10000.00"))

    def test_net_income_rows_are_added_to_retained_earnings(self):
        lines = plan_closing_entry("100.00", "-300.00", "500.00", ["100.00", "0.50"])
        self.assertEqual(as_tuples(lines), [("retained_earnings", "Debit", 20050),
                                            ("paid_in_capital", "Debit", 9950),
                                            ("owners_draw", "Credit", 30000)])

    def test_draw_larger_than_retained_earnings_takes_rest_from_capital(self):
        lines = plan_closing_entry("20000.00", "-30000.00", "10000.00")
        self.assertEqual(as_tuples(lines), [
            ("retained_earnings", "Debit", 2000000),
            ("paid_in_capital", "Debit", 1000000),
            ("owners_draw", "Credit", 3000000),
        ])

    def test_shortfall_beyond_capital_raises_and_plans_nothing(self):
        with self.assertRaises(InsufficientCapitalError) as ctx:
            plan_closing_entry("20000.00", "-30000.00", "5000.00")
        self.assertIn("exceeds available capital", str(ctx.exception))

    def test_subcent_amounts_are_refused_not_rounded(self):
        for text in ("100.005", "-50.005", "0.005", "100.000", "1.00000"):
            with self.assertRaises(SubCentAmountError) as ctx:
                amount(text)
            self.assertIn(text, str(ctx.exception))
            with self.assertRaises(SubCentAmountError):
                balance([("A", "1", text)], {"Id": "1", "Name": "A"})

    def test_entry_always_balances(self):
        cases = [("50000.00", "-30000.00", "0"),
                 ("20000.00", "-30000.00", "10000.00"),
                 ("0.01", "-0.02", "0.01")]
        for re_, draw, pic in cases:
            lines = plan_closing_entry(re_, draw, pic)
            debits = sum(l.amount for l in lines if l.posting == "Debit")
            credits = sum(l.amount for l in lines if l.posting == "Credit")
            self.assertEqual(debits, credits, (re_, draw, pic))


class AmountTextTests(unittest.TestCase):
    """Balance Sheet amount text becomes whole cents only in the form QuickBooks writes."""

    ACCEPTED = [("100.00", 10000), ("100.5", 10050), ("100", 10000), ("-5.00", -500),
                ("-0", 0), ("-0.00", 0), ("0", 0), ("0.01", 1), ("-0.05", -5), ("00012.30", 1230),
                ("1234567.89", 123456789), ("", 0), (None, 0)]
    REFUSED_FORMAT = ["1e2", "1E2", "1.0e0", "NaN", "-NaN", "sNaN", "Infinity", "-Infinity", "inf",
                      "1_000.00", "1,000.00", "$100.00", " 100.00", "100.00 ", "100.00\n", " ",
                      "+100.00", "100.", "-.5", ".5", "(100.00)", "0x10", "--5", "-", ".",
                      "\u0663\u0663.\u0660\u0660", "\uff11\uff10\uff10", "\u0661\u0660\u0660.\u0660\u0660",
                      "1\u066b50", "\u2212100.00", 100.5, 100]

    def test_accepted_forms_give_exact_cents(self):
        for text, cents in self.ACCEPTED:
            with self.subTest(text=text):
                self.assertEqual(amount(text).cents, cents)
                self.assertIs(type(amount(text).cents), int)
                self.assertEqual(balance([("A", "1", text)], {"Id": "1", "Name": "A"}).cents, cents)

    def test_other_forms_are_refused_naming_the_amount(self):
        for text in self.REFUSED_FORMAT:
            with self.subTest(text=text):
                with self.assertRaises(AmountFormatError) as ctx:
                    amount(text)
                self.assertIn(repr(text), str(ctx.exception))
                with self.assertRaises(AmountFormatError):
                    balance([("A", "1", text)], {"Id": "1", "Name": "A"})

    def test_account_missing_from_report_is_zero(self):
        self.assertEqual(balance([("B", "2", "5.00")], {"Id": "1", "Name": "A"}).cents, 0)

    def test_text_shows_cents_as_dollars_and_cents(self):
        for text, shown in (("0", "0.00"), ("0.01", "0.01"), ("-0.05", "-0.05"), ("30000", "30000.00"),
                            ("-30000", "-30000.00"), ("100.5", "100.50"), ("1234567.89", "1234567.89"),
                            ("-0", "0.00"), ("", "0.00")):
            self.assertEqual(amount(text).text, shown)

    def test_text_round_trips_every_accepted_amount(self):
        def written(cents):   # test-side: the text QuickBooks would write for these cents
            return f"{'-' if cents < 0 else ''}{abs(cents) // 100}.{abs(cents) % 100:02d}"
        for cents in list(range(-1000, 1000)) + [10**12 + 7, -(10**12) - 7]:
            self.assertEqual(amount(amount(written(cents)).text).cents, cents)
            self.assertEqual(amount(written(cents)).text, written(cents))

    def test_text_no_program_argument_can_carry_is_refused(self):
        for text in ("1\x00", "\ud800"):
            with self.assertRaises(AmountFormatError):
                amount(text)

    def test_only_a_credit_balance_needs_confirming(self):
        self.assertEqual([amount(t).draw_needs_confirmation for t in ("-5.00", "0", "", "0.01", "700")],
                         [False, False, False, True, True])


class ReportRowsTests(unittest.TestCase):
    def test_row_without_amount_column_reads_as_zero(self):
        # Shape returned by the sandbox Balance Sheet when the year has no net income.
        rows = {"Row": [{"ColData": [{"value": "Net Income"}], "type": "Data"}]}
        self.assertEqual(list(report_rows(rows)), [("Net Income", None, "")])

    # An account with sub-accounts is a section: its own balance is in the header, and the
    # summary is QuickBooks' total with its sub-accounts. "Equity" is a heading, not an account.
    def parent_report(self, summary):
        return {"Row": [{"type": "Section", "Header": {"ColData": [{"value": "Equity"}, {"value": ""}]},
                         "Rows": {"Row": [
                             {"type": "Section",
                              "Header": {"ColData": [{"value": "Owner's Draw", "id": "2"}, {"value": "-7000.00"}]},
                              "Rows": {"Row": [{"type": "Data", "ColData": [{"value": "Health", "id": "9"},
                                                                            {"value": "-3000.00"}]}]},
                              **summary}]},
                         "Summary": {"ColData": [{"value": "Total Equity"}, {"value": "20000.00"}]}}]}

    def test_account_with_sub_accounts_reads_as_its_total(self):
        read = list(report_rows(self.parent_report(
            {"Summary": {"ColData": [{"value": "Total Owner's Draw"}, {"value": "-10000.00"}]}})))
        self.assertEqual(read, [("Owner's Draw", "2", "-10000.00"), ("Health", "9", "-3000.00")])

    def test_missing_total_is_refused_not_read_as_zero(self):
        for summary in ({}, {"Summary": {"ColData": [{"value": "Total Owner's Draw"}, {"value": ""}]}},
                        {"Summary": {"ColData": [{"value": "Total Owner's Draw"}]}}):
            with self.subTest(summary=summary), self.assertRaises(AmountFormatError):
                balance(list(report_rows(self.parent_report(summary))), {"Id": "2", "Name": "Owner's Draw"})


class FakeQBO:
    """Stands in for QBO: query returns fixed JournalEntries; request records calls."""
    def __init__(self, existing=()):
        self.existing = list(existing)
        self.calls = []
        self.queries = []
        self.cfg = {"owners_draw_account_id": "2", "paid_in_capital_account_id": "3"}

    def query(self, sql):
        self.queries.append(sql)
        return {"JournalEntry": self.existing}

    def request(self, method, path, params=None, body=None):
        self.calls.append((method, path))
        self.body = body
        return {"JournalEntry": {"Id": "99"}}


def fake_books(re_, draw, pic):
    import datetime as dt
    from qbo_sole_close import Books
    eq = [{"Id": "1", "Name": "Retained Earnings", "AccountSubType": "RetainedEarnings"},
          {"Id": "2", "Name": "Owner's Draw"}, {"Id": "3", "Name": "Paid-In Capital"}]
    rows = [("Retained Earnings", "1", re_), ("Owner's Draw", "2", draw),
            ("Paid-In Capital", "3", pic), ("Net Income", None, "0")]
    return Books({"CompanyName": "Test Co"}, dt.date(2025, 12, 31), dt.date(2026, 1, 1), rows, eq, eq[0])


HEAD = "\nCompany: Test Co  |  closing fiscal year ending 2025-12-31\n  Retained Earnings (incl. 0.00 net income): {}\n  Owner's Draw: {}\n  Paid-In Capital: {}\n"
PLAN = ("Planned journal entry CLOSE-2025 dated 2026-01-01:\n"
        "  Debit   Retained Earnings                          5000.00\n"
        "  Debit   Paid-In Capital                            2000.00\n"
        "  Credit  Owner's Draw                               7000.00\n")


def section(id_, name, own, total, *children):
    """A report section: an account with sub-accounts, as QuickBooks nests it."""
    return {"type": "Section", "Header": {"ColData": [{"value": name, "id": id_}, {"value": own}]},
            "Rows": {"Row": list(children)},
            "Summary": {"ColData": [{"value": f"Total {name}"}, {"value": total}]}}


def leaf(id_, name, own):
    return {"type": "Data", "ColData": [{"value": name, "id": id_}, {"value": own}]}


def split_books(re_, *accounts):
    """fake_books whose Balance Sheet is `accounts` (leaf and section rows)."""
    books = fake_books(re_, "0", "0")
    books.report = {"Row": [leaf("1", "Retained Earnings", re_), *accounts]}
    books.rows = list(report_rows(books.report))
    return books


class LossTests(unittest.TestCase):
    """The scenarios of openspec/changes/close-losses-to-capital."""
    def plan(self, *texts):
        lines = plan_closing_entry(*texts)
        return lines and [(l.role, l.posting, l.amount) for l in lines]

    def test_loss_and_draws_close_to_capital(self):
        self.assertEqual(self.plan("-1000.00", "-4000.00", "10000.00"),
                         [("paid_in_capital", "Debit", 500000), ("retained_earnings", "Credit", 100000),
                          ("owners_draw", "Credit", 400000)])

    def test_capital_may_reach_zero_but_not_go_below(self):
        self.assertEqual(self.plan("-1000.00", "-4000.00", "5000.00")[0], ("paid_in_capital", "Debit", 500000))
        for texts in (("-1000.00", "-4000.00", "4999.99"), ("0", "-4000.00", "3999.99"),
                      ("-1000.00", "0", "999.99"), ("-1000.00", "700.00", "299.99")):
            with self.subTest(texts=texts), self.assertRaises(InsufficientCapitalError):
                self.plan(*texts)

    def test_error_blames_the_loss_when_there_are_no_draws(self):
        for draw, shown in (("0", "0.00"), ("300.00", "300.00")):
            with self.subTest(draw=draw), self.assertRaises(InsufficientCapitalError) as ctx:
                self.plan("-1000.00", draw, "500.00")
            self.assertTrue(str(ctx.exception).startswith(
                f"The loss in retained earnings (-1000.00) exceeds available capital (owner's draw {shown} "
                "+ paid-in capital 500.00). Please check"), str(ctx.exception))

    def test_draws_without_retained_earnings_close_to_capital(self):
        self.assertEqual(self.plan("0", "-4000.00", "10000.00"),
                         [("paid_in_capital", "Debit", 400000), ("owners_draw", "Credit", 400000)])

    def test_loss_without_draws_closes_to_capital(self):
        self.assertEqual(self.plan("-1000.00", "0", "10000.00"),
                         [("paid_in_capital", "Debit", 100000), ("retained_earnings", "Credit", 100000)])

    def test_loss_and_draw_credit_net_in_capital(self):
        self.assertEqual(self.plan("-1000.00", "700.00", "10000.00"),
                         [("paid_in_capital", "Debit", 30000), ("retained_earnings", "Credit", 100000),
                          ("owners_draw", "Debit", 70000)])
        self.assertEqual(self.plan("-700.00", "700.00", "0"),
                         [("retained_earnings", "Credit", 70000), ("owners_draw", "Debit", 70000)])

    def test_loss_splits_across_sub_accounts(self):
        draw = section("2", "Owner's Draw", "-3000.00", "-4000.00", leaf("9", "Health", "-1000.00"))
        capital = section("3", "Paid-In Capital", "7500.00", "10000.00", leaf("4", "A", "2500.00"))
        self.assertEqual(SubAccountTests.posted(self, split_books("-1000.00", draw, capital)),
                         [("Debit", "3", 3750.0), ("Debit", "4", 1250.0), ("Credit", "1", 1000.0),
                          ("Credit", "2", 3000.0), ("Credit", "9", 1000.0)])


class SubAccountTests(unittest.TestCase):
    """The scenarios of openspec/changes/allocate-sub-accounts, through run_close."""
    DRAW = section("2", "Owner's Draw", "-7000.00", "-10000.00", leaf("9", "Health", "-3000.00"))

    def posted(self, books):
        import contextlib, io
        from qbo_sole_close import run_close
        self.qbo, self.out = FakeQBO(), io.StringIO()
        with contextlib.redirect_stdout(self.out):
            run_close(self.qbo, books, post=True)
        return [(l["JournalEntryLineDetail"]["PostingType"],
                 l["JournalEntryLineDetail"]["AccountRef"]["value"], l["Amount"]) for l in self.qbo.body["Line"]]

    def refused(self, books, message):
        from qbo_sole_close import SplitError
        with self.assertRaises(SplitError) as ctx:
            self.posted(books)
        self.assertIn(message, str(ctx.exception))
        self.assertEqual(self.qbo.calls, [])

    def test_each_draw_account_is_credited_its_own_balance(self):
        self.assertEqual(self.posted(split_books("5000.00", self.DRAW, leaf("3", "Paid-In Capital", "10000.00"))),
                         [("Debit", "1", 5000.0), ("Debit", "3", 5000.0), ("Credit", "2", 7000.0), ("Credit", "9", 3000.0)])
        self.assertIn("  Credit  " + "Owner's Draw: Health".ljust(35) + "3000.00".rjust(15), self.out.getvalue())

    def test_deeper_sub_accounts_are_included_once(self):
        draw = section("2", "Owner's Draw", "", "-10000.00",
                       section("9", "Personal", "-1000.00", "-4000.00", leaf("10", "Health", "-3000.00")),
                       leaf("11", "Taxes", "-6000.00"))
        self.assertEqual(self.posted(split_books("20000.00", draw, leaf("3", "Paid-In Capital", "1.00"))),
                         [("Debit", "1", 10000.0), ("Credit", "9", 1000.0), ("Credit", "10", 3000.0), ("Credit", "11", 6000.0)])

    def test_uneven_capital_split_adds_up_exactly(self):
        capital = section("3", "Paid-In Capital", "100.00", "300.00", leaf("4", "A", "100.00"), leaf("5", "B", "100.00"))
        self.assertEqual(self.posted(split_books("50.00", leaf("2", "Owner's Draw", "-150.00"), capital)),
                         [("Debit", "1", 50.0), ("Debit", "3", 33.33), ("Debit", "4", 33.33), ("Debit", "5", 33.34),
                          ("Credit", "2", 150.0)])

    def test_balances_that_do_not_add_up_are_refused(self):
        draw = section("2", "Owner's Draw", "-7000.00", "-9999.99", leaf("9", "Health", "-3000.00"))
        self.refused(split_books("5000.00", draw, leaf("3", "Paid-In Capital", "10000.00")), "don't add up")

    def test_sub_account_row_without_an_id_is_refused(self):
        draw = section("2", "Owner's Draw", "-7000.00", "-10000.00",
                       {"type": "Data", "ColData": [{"value": "Other"}, {"value": "-3000.00"}]})
        self.refused(split_books("5000.00", draw, leaf("3", "Paid-In Capital", "10000.00")), "no account Id")

    def test_account_in_both_selections_is_refused(self):
        capital = section("3", "Paid-In Capital", "10000.00", "3000.00", leaf("2", "Owner's Draw", "-7000.00"))
        self.refused(split_books("5000.00", capital), "counted twice")

    def test_draw_credit_goes_to_the_picked_capital_account_when_there_is_no_proportion(self):
        for own, total in (("5.00", "0.00"), ("2.00", "-3.00")):
            with self.subTest(total=total):
                capital = section("3", "Paid-In Capital", own, total, leaf("4", "A", "-5.00"))
                self.assertEqual(self.posted(split_books("0.00", leaf("2", "Owner's Draw", "700.00"), capital)),
                                 [("Debit", "2", 700.0), ("Credit", "3", 700.0)])


class RunCloseOutputTests(unittest.TestCase):
    """Output of run_close for each branch (amounts shown as dollars and cents)."""
    def run_close(self, books, existing=()):
        import contextlib, io
        from qbo_sole_close import run_close
        qbo, out, code = FakeQBO(existing), io.StringIO(), None
        with contextlib.redirect_stdout(out):
            try:
                run_close(qbo, books, post=True)
            except SystemExit as e:
                code = e.code
        return out.getvalue(), code, qbo.calls

    def test_nothing(self):
        self.assertEqual(self.run_close(fake_books("500", "0", "50000")), (
            HEAD.format("500.00", "0.00", "50000.00") + "Nothing to close (there are no owner's draws, and "
            "retained earnings is not negative).\n", None, []))

    def test_insufficient(self):
        self.assertEqual(self.run_close(fake_books("20000", "-30000", "5000")), (
            HEAD.format("20000.00", "-30000.00", "5000.00"),
            "ERROR: The Owner's Draw account (30000.00) exceeds available capital (retained earnings "
            "20000.00 + paid-in capital 5000.00). Please check account settings and previous year-end closings. "
            "If the balances are right, the business potentially has working capital deficiencies, which a closing entry can't fix.", []))

    def test_already_posted(self):
        self.assertEqual(self.run_close(fake_books("5000", "-7000", "10000"), [{"Id": "42"}]), (
            HEAD.format("5000.00", "-7000.00", "10000.00") + PLAN +
            "Journal entry CLOSE-2025 already exists (Id 42); not posting again.\n", None, []))

    def test_positive_draw_posts_reclassification(self):
        import contextlib, io
        from qbo_sole_close import run_close
        qbo = FakeQBO()
        with contextlib.redirect_stdout(io.StringIO()):
            run_close(qbo, fake_books("500", "700", "0"), post=True)
        self.assertEqual(qbo.calls, [("POST", "journalentry")])
        self.assertEqual([(l["JournalEntryLineDetail"]["PostingType"],
                           l["JournalEntryLineDetail"]["AccountRef"]["value"], l["Amount"])
                          for l in qbo.body["Line"]],
                         [("Debit", "2", 700.0), ("Credit", "3", 700.0)])

    def test_refused_amount_stops_before_posting(self):
        # A garbled amount anywhere the close reads (an account row or the Net Income row).
        import contextlib, io
        from qbo_sole_close import run_close
        for re_, draw, cap, ni, named in (
                ("1e2", "-50.00", "0", "0", "1e2"), ("100.00", "-50.00", "0", "NaN", "NaN"),
                ("100.00", "-50.00", "0", "1.005", "1.005"),
                ("\uff11\uff10\uff10", "-50.00", "0", "0", "\uff11\uff10\uff10"),
                ("100.00", "-5e1", "0", "0", "-5e1"), ("100.00", "-50.00", "1,000.00", "0", "1,000.00")):
            books = fake_books(re_, draw, cap)
            books.rows[-1] = ("Net Income", None, ni)
            qbo = FakeQBO()
            with self.subTest(re_=re_, draw=draw, cap=cap, ni=ni):
                with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError) as ctx:
                    run_close(qbo, books, post=True)
                self.assertIn(named, str(ctx.exception))
                self.assertEqual(qbo.calls, [])

    def test_hand_edited_config_cannot_post_to_accounts_that_fail_the_checks(self):
        # The saved choices are checked by the program's `accept` at close time too, not only on
        # the setup page, before QuickBooks is asked anything else and before posting.
        import contextlib, io
        from qbo_sole_close import PROBLEM_MESSAGES, run_close
        for draw_id, cap_id, verdict in (("2", "2", "same"), ("2", "1", "retained_earnings"),
                                         ("1", "3", "retained_earnings")):
            for post in (True, False):
                qbo = FakeQBO()
                qbo.cfg = {"owners_draw_account_id": draw_id, "paid_in_capital_account_id": cap_id}
                with self.subTest(draw=draw_id, cap=cap_id, post=post):
                    with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                        run_close(qbo, fake_books("5000", "-7000", "10000"), post=post)
                    self.assertIn(PROBLEM_MESSAGES[verdict], str(ctx.exception.code))
                    self.assertEqual((qbo.calls, qbo.queries), ([], []))

    def test_null_amount_reads_as_blank_and_number_is_refused_as_bad_text(self):
        import contextlib, io
        from qbo_sole_close import run_close
        qbo, out = FakeQBO(), io.StringIO()
        books = fake_books(None, "-7000", "10000")
        books.rows[-1] = ("Net Income", None, None)
        with contextlib.redirect_stdout(out):
            run_close(qbo, books, post=False)
        self.assertIn("Retained Earnings (incl. 0.00 net income): 0.00", out.getvalue())
        for where in range(4):   # each account row and the Net Income row
            books = fake_books("5000", "-7000", "10000")
            books.rows[where] = (books.rows[where][0], books.rows[where][1], 12.5)
            qbo = FakeQBO()
            with self.subTest(row=books.rows[where][0]):
                with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError) as ctx:
                    run_close(qbo, books, post=True)
                self.assertIn("Amount 12.5 is not a plain amount", str(ctx.exception))
                self.assertEqual(qbo.calls, [])

    def test_planned_posts(self):
        self.assertEqual(self.run_close(fake_books("5000", "-7000", "10000")), (
            HEAD.format("5000.00", "-7000.00", "10000.00") + PLAN +
            "Posted journal entry CLOSE-2025 (Id 99).\n", None, [("POST", "journalentry")]))


FAKE_DISCOVERY = {"authorization_endpoint": "https://auth.example/authorize",
                  "token_endpoint": "https://auth.example/token"}


class ErrorReportingTests(unittest.TestCase):
    """Errors carry Intuit's transaction ID, go to a private log, and point to support."""

    def setUp(self):
        from unittest import mock
        import qbo_sole_close as q
        self.q, self.mock = q, mock
        self.log = temp_dir(self) / "qbo_sole_close.log"
        patcher = mock.patch.object(q, "LOG_PATH", self.log)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_refused_amount_ends_with_a_plain_message(self):
        # The command line names the amount and says nothing was posted, instead of a traceback.
        with self.mock.patch.object(self.q, "run_command",
                                    side_effect=self.q.AmountFormatError("Amount '1e2' is not a plain amount.")):
            with self.assertRaises(SystemExit) as ctx:
                self.q.main()
        self.assertIn("'1e2'", ctx.exception.code)
        self.assertIn("Nothing was posted.", ctx.exception.code)
        self.assertIn("'1e2'", self.log.read_text())

    def test_program_failures_are_logged_and_end_with_a_plain_message(self):
        # A crash, output that is not JSON, a timeout and a program that cannot start.
        import subprocess
        bad = temp_dir(self)
        crash, junk = bad / "crash", bad / "junk"
        crash.write_text("#!/bin/sh\necho oops >&2\nexit 3\n")
        junk.write_text("#!/bin/sh\necho not-json\n")
        noexec = bad / "noexec"
        noexec.write_text("#!/bin/sh\n")
        for f in (crash, junk):
            f.chmod(0o755)
        noexec.chmod(0o644)
        cases = [(str(crash), None, "failed (3)"), (str(junk), None, "not JSON"),
                 (str(junk), subprocess.TimeoutExpired("qbo_rule", 30), "did not answer"),
                 (str(noexec), None, "could not be run")]   # a file that is not executable
        for program, boom, said in cases:
            with self.subTest(said=said):
                self.log.unlink(missing_ok=True)
                import contextlib
                with contextlib.ExitStack() as stack:
                    stack.enter_context(self.mock.patch.dict(os.environ, {"QBO_RULE": program}))
                    stack.enter_context(self.mock.patch.object(self.q, "run_command",
                                                               side_effect=lambda: self.q.amount("1.00")))
                    if boom:
                        stack.enter_context(self.mock.patch.object(self.q.subprocess, "run", side_effect=boom))
                    with self.assertRaises(SystemExit) as ctx:
                        self.q.main()
                self.assertIn(said, ctx.exception.code)
                self.assertIn("Nothing was posted.", ctx.exception.code)
                self.assertIn(said, self.log.read_text())

    def test_api_error_includes_intuit_tid(self):
        import email.message, io, time, urllib.error
        headers = email.message.Message()
        headers["intuit_tid"] = "1-abc"
        fault = urllib.error.HTTPError("https://x", 400, "Bad Request", headers,
                                       io.BytesIO(b'{"Fault":{"type":"ValidationFault"}}'))
        qbo = self.q.QBO.__new__(self.q.QBO)
        qbo.base, qbo.tokens = "https://x", {"access_token": "t", "access_expires_at": time.time() + 3600}
        with self.mock.patch.object(self.q.urllib.request, "urlopen", side_effect=fault):
            with self.assertRaises(SystemExit) as ctx:
                qbo.query("select * from NoSuchEntity")
        self.assertEqual(str(ctx.exception), 'QuickBooks API error 400 on GET query (intuit_tid 1-abc): '
                                             '{"Fault":{"type":"ValidationFault"}}')

    def test_command_error_is_logged_privately_and_points_to_support(self):
        import stat
        with self.mock.patch.object(self.q, "run_command", side_effect=SystemExit("boom")):
            with self.assertRaises(SystemExit) as ctx:
                self.q.main()
        self.assertEqual(str(ctx.exception),
                         f"boom\n(Saved in qbo_sole_close.log. Support: {self.q.SUPPORT_URL})")
        self.assertTrue(self.log.read_text().rstrip().endswith("  boom"))
        self.assertEqual(stat.S_IMODE(self.log.stat().st_mode), 0o600)

    def test_clean_exit_is_not_logged(self):
        with self.mock.patch.object(self.q, "run_command", side_effect=SystemExit(0)):
            with self.assertRaises(SystemExit):
                self.q.main()
        self.assertFalse(self.log.exists())


class LocalFilesTests(unittest.TestCase):
    """Where the files live, and how they are written."""

    def setUp(self):
        from unittest import mock
        import qbo_sole_close as q
        self.q, self.mock, self.dir = q, mock, temp_dir(self)

    def test_mac_app_keeps_its_files_in_application_support(self):
        with self.mock.patch.object(self.q.sys, "frozen", True, create=True), \
             self.mock.patch.object(self.q.Path, "home", return_value=self.dir):
            self.assertEqual(self.q.data_dir(), self.dir / "Library" / "Application Support" / "qbo_sole_close")
        self.assertEqual(self.q.data_dir(), self.q.HERE)

    def test_write_private_keeps_links_and_creates_files_private(self):
        import stat
        (self.dir / "sandbox").mkdir()
        target, link = self.dir / "sandbox" / "config.json", self.dir / "config.json"
        target.write_text("{}")
        link.symlink_to("sandbox/config.json")
        with self.mock.patch.object(self.q.os, "chmod"):   # private from creation, not only after chmod
            self.q.write_private(link, {"a": 1})
        self.assertTrue(link.is_symlink())
        self.assertEqual(json.loads(target.read_text()), {"a": 1})
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_setup_config_without_keys_or_with_bad_entries(self):
        path = self.dir / "config.json"
        with self.mock.patch.object(self.q, "CONFIG_PATH", path):
            self.assertEqual(self.q.setup_config(),
                             ({"environment": "sandbox", "redirect_uri": self.q.DEFAULT_REDIRECT}, ""))
            path.write_text("{oops")
            self.assertIn("config.json could not be read", self.q.setup_config()[1])
            path.write_text(json.dumps({"environment": "sandbox", "redirect_uri": "http://localhost:99999/callback"}))
            cfg, problem = self.q.setup_config()
            self.assertEqual(cfg["redirect_uri"], self.q.DEFAULT_REDIRECT)
            self.assertIn("invalid port", problem)


class DiscoveryTests(unittest.TestCase):
    """OAuth addresses come from Intuit's discovery document, fetched once per run."""

    def setUp(self):
        from unittest import mock
        import qbo_sole_close as q
        self.q, self.mock = q, mock
        cache = mock.patch.dict(q._discovered, clear=True)
        cache.start()
        self.addCleanup(cache.stop)
        FakeKeychain(self).put("sandbox", "client_id", "id")

    def test_connect_url_uses_the_discovered_address_and_fetches_once(self):
        import io
        cfg = {"environment": "sandbox", "client_id": "id", "redirect_uri": "http://localhost:8080/callback"}
        reply = lambda *a, **k: io.BytesIO(json.dumps(FAKE_DISCOVERY).encode())
        with self.mock.patch.object(self.q.urllib.request, "urlopen", side_effect=reply) as urlopen:
            first, second = self.q.connect_url(cfg, "s1"), self.q.connect_url(cfg, "s2")
        self.assertTrue(first.startswith("https://auth.example/authorize?"), first)
        self.assertTrue(second.startswith("https://auth.example/authorize?"), second)
        self.assertEqual(urlopen.call_count, 1)
        self.assertEqual(urlopen.call_args[0][0], self.q.DISCOVERY_URL["sandbox"])

    def test_unreachable_discovery_exits_with_message(self):
        import urllib.error
        with self.mock.patch.object(self.q.urllib.request, "urlopen",
                                    side_effect=urllib.error.URLError("no route")):
            with self.assertRaises(SystemExit) as ctx:
                self.q.endpoints({"environment": "production"})
        self.assertEqual(str(ctx.exception), "Could not reach Intuit (no route).")


class LostConnectionTests(unittest.TestCase):
    """A dropped connection stops the script with a logged message, whichever way Python reports it."""
    def failures(self):
        import http.client, urllib.error
        return [(urllib.error.URLError("offline"), "offline"), (TimeoutError("timed out"), "timed out"),
                (http.client.RemoteDisconnected("closed"), "closed"),
                (http.client.IncompleteRead(b""), "IncompleteRead")]

    def test_request(self):
        from unittest import mock
        import qbo_sole_close as q
        qbo = q.QBO.__new__(q.QBO)
        qbo.cfg, qbo.base = {"environment": "sandbox"}, "https://example.invalid"
        qbo.tokens = {"access_expires_at": float("inf"), "access_token": "x"}
        for error, text in self.failures():
            for method in ("GET", "POST"):
                with self.subTest(error=type(error).__name__, method=method):
                    log = temp_dir(self) / "qbo_sole_close.log"
                    with mock.patch.object(q.urllib.request, "urlopen", side_effect=error) as urlopen, \
                            mock.patch.object(q, "LOG_PATH", log), \
                            mock.patch.object(q, "run_command", lambda: qbo.request(method, "x")):
                        with self.assertRaises(SystemExit) as ctx:
                            q.main()
                    self.assertIn("Could not reach Intuit", log.read_text())
                    self.assertIn(text, str(ctx.exception))
                    self.assertEqual("may have been posted" in str(ctx.exception), method == "POST")
                    self.assertEqual(urlopen.call_count, 1)   # never retried: a retry could post twice

    def test_sign_in_addresses_and_tokens(self):
        from unittest import mock
        import qbo_sole_close as q
        cfg = {"environment": "sandbox"}
        for error, text in self.failures():
            with self.subTest(error=type(error).__name__), \
                    mock.patch.object(q.urllib.request, "urlopen", side_effect=error):
                with mock.patch.object(q, "_discovered", {}), self.assertRaises(SystemExit) as ctx:
                    q.endpoints(cfg)
                self.assertIn(text, str(ctx.exception))
                with mock.patch.object(q, "_discovered", {"sandbox": {"token_endpoint": "https://example.invalid"}}), \
                        mock.patch.object(q, "app_key", lambda env, name: "k"), \
                        self.assertRaises(SystemExit) as ctx:
                    q.token_request(cfg, {})
                self.assertIn(text, str(ctx.exception))


class SetupPageTests(unittest.TestCase):
    """Drives the setup page over a real socket, with fake QuickBooks data and temp files."""
    def setUp(self):
        import threading
        from unittest import mock
        import qbo_sole_close as q
        self.q = q
        self.dir = temp_dir(self)
        self.config, self.tokens = self.dir / "config.json", self.dir / "tokens.json"
        self.config.write_text(json.dumps({"redirect_uri": "http://localhost:0/callback",
                                           "environment": "sandbox"}))
        self.keychain = FakeKeychain(self)
        self.keychain.put("sandbox", "client_id", "id")
        self.keychain.put("sandbox", "client_secret", "s3cret-value")
        self.log = self.dir / "qbo_sole_close.log"
        for name, value in (("CONFIG_PATH", self.config), ("LOG_PATH", self.log)):
            patcher = mock.patch.object(q, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        discovered = mock.patch.dict(q._discovered, {"sandbox": FAKE_DISCOVERY})
        discovered.start()
        self.addCleanup(discovered.stop)
        self.books = fake_books("5000", "-7000", "10000")
        self.read = lambda qbo: self.books
        cfg = json.loads(self.config.read_text())
        def no_dialog():
            raise AssertionError("a test opened the key dialog")   # a real one would wait on the screen
        self.server = q.SetupServer(cfg, new_qbo=lambda: FakeQBO(), read=lambda qbo: self.read(qbo), ask_keys=no_dialog)
        self.host = f"localhost:{self.server.server_address[1]}"
        self.server.expected_host = self.host
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def http(self, method, path, form=None, host=None, token=True, raw=None, headers=None):
        import http.client
        from urllib.parse import urlencode
        conn = http.client.HTTPConnection(*self.host.split(":"))
        body = None
        if form is not None:
            body = urlencode({**form, **({"form_token": self.server.form_token} if token else {})})
        conn.request(method, path, body=raw if raw is not None else body, headers={
            "Host": host or self.host, "Content-Type": "application/x-www-form-urlencoded", **(headers or {})})
        resp = conn.getresponse()
        return resp.status, resp.read().decode()

    def connected(self):
        self.keychain.put("sandbox", "tokens", "{}")

    def test_not_connected_shows_connect_only(self):
        status, body = self.http("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Connect to QuickBooks", body)
        self.assertNotIn("<select", body)

    def test_connected_lists_equity_accounts_except_retained_earnings(self):
        self.connected()
        cfg = json.loads(self.config.read_text())
        cfg["owners_draw_account_id"] = "2"
        self.config.write_text(json.dumps(cfg))
        status, body = self.http("GET", "/")
        self.assertEqual(body.count("<select"), 2)
        self.assertEqual(body.count('<option value="2"'), 2)
        self.assertEqual(body.count('<option value="3"'), 2)
        self.assertNotIn('<option value="1"', body)
        self.assertEqual(body.count('<option value="2" selected>'), 1)

    def test_read_error_is_shown_and_server_keeps_answering(self):
        self.connected()
        def boom(qbo):
            raise SystemExit("boom")
        self.read = boom
        status, body = self.http("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("boom", body)
        self.assertIn("Reconnect", body)
        self.assertEqual(self.http("GET", "/")[0], 200)

    def test_missing_program_is_shown_without_a_reconnect_button(self):
        # Reconnecting to QuickBooks cannot bring back a missing program.
        from unittest import mock
        self.connected()
        with mock.patch.dict(os.environ, {"QBO_RULE": "/nonexistent/qbo_rule"}):
            status, body = self.http("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("qbo_rule was not found", body)
        self.assertNotIn("Reconnect to QuickBooks", body)
        self.assertIn("Change app keys", body)

    def test_same_account_twice_is_refused(self):
        self.connected()
        before = self.config.read_bytes()
        _, body = self.http("POST", "/save", {"owners_draw": "2", "paid_in_capital": "2"})
        self.assertIn(self.q.PROBLEM_MESSAGES["same"], body.replace("&#x27;", "'"))
        self.assertEqual(self.config.read_bytes(), before)

    def test_positive_draw_needs_the_box(self):
        self.connected()
        self.books = fake_books("5000", "700", "10000")
        before = self.config.read_bytes()
        _, body = self.http("POST", "/save", {"owners_draw": "2", "paid_in_capital": "3"})
        self.assertIn("Tick the box", body)
        self.assertIn("will reclassify it to Paid-In Capital", body)
        self.assertEqual(self.config.read_bytes(), before)
        self.http("POST", "/save", {"owners_draw": "2", "paid_in_capital": "3", "confirm_positive_draw": "2"})
        cfg = json.loads(self.config.read_text())
        self.assertEqual((cfg["owners_draw_account_id"], cfg["owners_draw_account_name"],
                          cfg["paid_in_capital_account_id"], cfg["paid_in_capital_account_name"]),
                         ("2", "Owner's Draw", "3", "Paid-In Capital"))

    def test_requests_from_elsewhere_are_refused(self):
        self.connected()
        before = self.config.read_bytes()
        self.assertEqual(self.http("POST", "/save", {"owners_draw": "2", "paid_in_capital": "3"},
                                   token=False)[0], 403)
        self.assertEqual(self.http("GET", "/", host="evil.test")[0], 403)
        self.assertEqual(self.config.read_bytes(), before)

    def test_preview_shows_the_dry_run_lines(self):
        self.connected()
        _, body = self.http("POST", "/preview", {"owners_draw": "2", "paid_in_capital": "3"})
        for line in PLAN.splitlines():
            self.assertIn(line.replace("'", "&#x27;"), body)

    def test_preview_saves_nothing(self):
        self.connected()
        before = self.config.read_bytes()
        self.http("POST", "/preview", {"owners_draw": "2", "paid_in_capital": "3"})
        self.assertEqual(self.config.read_bytes(), before)

    def test_ticked_box_survives_preview_then_save(self):
        self.connected()
        self.books = fake_books("5000", "700", "10000")
        _, body = self.http("POST", "/preview", {"owners_draw": "2", "paid_in_capital": "3",
                                                 "confirm_positive_draw": "2"})
        self.assertIn('value="2" checked', body)

    def test_confirmation_for_another_account_does_not_count(self):
        self.connected()
        self.books = fake_books("5000", "700", "10000")
        before = self.config.read_bytes()
        _, body = self.http("POST", "/save", {"owners_draw": "2", "paid_in_capital": "3",
                                              "confirm_positive_draw": "3"})
        self.assertIn("Tick the box", body)
        self.assertEqual(self.config.read_bytes(), before)

    def test_missing_field_is_reported_not_filled_from_saved(self):
        self.connected()
        cfg = json.loads(self.config.read_text())
        cfg["owners_draw_account_id"] = "2"
        self.config.write_text(json.dumps(cfg))
        _, body = self.http("POST", "/save", {"paid_in_capital": "3"})
        self.assertIn(self.q.PROBLEM_MESSAGES["missing"], body)

    def test_malformed_posts_are_refused(self):
        self.connected()
        self.assertEqual(self.http("POST", "/save", raw="form_token=%C3%A9", token=False)[0], 403)
        self.assertEqual(self.http("POST", "/save", raw="x", headers={"Content-Length": "abc"})[0], 400)

    def test_callback_without_realm_id_stays_on_page(self):
        status, body = self.http("GET", f"/callback?state={self.server.state}&code=x")
        self.assertEqual(status, 200)
        self.assertIn("Authorization failed", body)
        self.assertIn("authorization failed: no code returned", self.log.read_text())

    def test_page_offers_support_and_names_the_log(self):
        _, body = self.http("GET", "/")
        self.assertIn(self.q.SUPPORT_URL, body)
        self.assertIn("qbo_sole_close.log", body)

    def test_damaged_tokens_offer_reconnect(self):
        self.connected()
        def broken():
            raise KeyError("realm_id")
        self.server.new_qbo = broken
        status, body = self.http("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Reconnect", body)

    def test_idle_connection_does_not_block_the_page(self):
        import socket
        idle = socket.create_connection(("localhost", int(self.host.split(":")[1])))
        self.addCleanup(idle.close)
        import http.client
        conn = http.client.HTTPConnection(*self.host.split(":"), timeout=3)
        conn.request("GET", "/", headers={"Host": self.host})
        self.assertEqual(conn.getresponse().status, 200)

    # ---- your own app keys: never entered on, or sent through, the page
    def keyless(self):
        self.keychain.store.unlink()

    def test_keyless_page_names_the_terminal_commands_and_asks_for_no_key(self):
        self.keyless()
        status, body = self.http("GET", "/")
        self.assertEqual(status, 200)
        for account in ("client_id", "client_secret"):
            self.assertIn(f"security add-generic-password -U -s qbo_sole_close.sandbox -a {account} -w", body)
        self.assertIn("Enter app keys", body)
        self.assertNotIn("<input type=password", body)
        self.assertEqual(body.count("<input"), 1)   # only the hidden form token of the button
        self.assertNotIn("Connect to QuickBooks", body)

    def test_the_old_key_form_is_gone_and_a_posted_key_is_not_kept_or_echoed(self):
        self.keyless()
        for path in ("/keys-form", "/keys"):
            status, body = self.http("POST", path, {"client_id": "abc", "client_secret": "posted-secret",
                                                    "environment": "sandbox"})
            self.assertEqual(status, 404)
            self.assertNotIn("posted-secret", body)
        self.assertEqual(self.keychain.items(), {})
        self.assertEqual(json.loads(self.config.read_text()), {"redirect_uri": "http://localhost:0/callback",
                                                              "environment": "sandbox"})

    def test_change_keys_button_asks_through_the_server_and_needs_the_form_token(self):
        asked = []
        self.server.ask_keys = lambda: asked.append(1) or "Keys saved in your Mac's Keychain (sandbox)."
        self.assertEqual(self.http("POST", "/change-keys", {}, token=False)[0], 403)
        self.assertEqual(asked, [])
        _, body = self.http("POST", "/change-keys", {})
        self.assertEqual(asked, [1])
        self.assertIn("Keys saved in your Mac&#x27;s Keychain (sandbox).", body)

    def test_a_failing_keychain_is_shown_and_the_page_keeps_answering(self):
        from unittest import mock
        with mock.patch.dict(self.q.qbo_keychain.__dict__, {"SECURITY": "/nonexistent/security"}):
            status, body = self.http("GET", "/")
            self.assertEqual(status, 200)
            self.assertIn("The macOS Keychain is not available here", body)
            self.server.ask_keys = lambda: self.q.enter_keys(self.server.cfg, ask=lambda *a, **k: "x", choose=lambda *a: "sandbox")
            status, body = self.http("POST", "/change-keys", {})
            self.assertEqual(status, 200)
            self.assertIn("The macOS Keychain is not available here", body)
        self.assertEqual(self.http("GET", "/")[0], 200)

    def test_the_secret_and_tokens_never_appear_in_a_page_a_log_or_a_file(self):
        from unittest import mock
        self.connected()
        self.server.ask_keys = lambda: "No keys were changed."   # never open a real dialog in a test
        self.keychain.put("sandbox", "tokens", json.dumps({"access_token": "ACCESS-tok", "refresh_token": "REFRESH-tok",
                                                           "realm_id": "9"}))
        self.server.new_qbo = lambda: FakeQBO()
        bodies = [self.http("GET", "/")[1], self.http("POST", "/preview", {"owners_draw": "2", "paid_in_capital": "3"})[1],
                  self.http("POST", "/save", {"owners_draw": "2", "paid_in_capital": "3"})[1],
                  self.http("POST", "/change-keys", {})[1], self.http("POST", "/keys", {"client_secret": "s3cret-value"})[1]]
        def failing(qbo):
            raise SystemExit("Token request failed (400)")
        self.read = failing
        bodies.append(self.http("GET", "/")[1])
        with mock.patch.object(self.q, "token_request", side_effect=SystemExit("Token request failed (400)")):
            bodies.append(self.http("GET", f"/callback?state={self.server.state}&code=c&realmId=9")[1])
        files = [f for f in self.dir.rglob("*") if f.is_file()] + [self.keychain.log]   # every file; not the Keychain itself
        self.assertIn(self.log, files)   # the log was written, so it was checked
        self.assertIn(self.config, files)
        seen = "\n".join(bodies) + "".join(f.read_text() for f in files)   # includes the log and every command line given to security
        for secret in ("s3cret-value", "ACCESS-tok", "REFRESH-tok"):
            self.assertNotIn(secret, seen)

    def test_connecting_saves_the_connection_in_the_keychain_not_in_a_file(self):
        from unittest import mock
        reply = {"access_token": "new-access", "refresh_token": "new-refresh", "expires_in": 3600}
        with mock.patch.object(self.q, "token_request", return_value=reply):
            status, _ = self.http("GET", f"/callback?state={self.server.state}&code=c&realmId=777")
        self.assertEqual(status, 303)
        saved = json.loads(self.keychain.get("sandbox", "tokens"))
        self.assertEqual((saved["realm_id"], saved["access_token"], saved["refresh_token"]),
                         ("777", "new-access", "new-refresh"))
        self.assertFalse(self.tokens.exists())

    # ---- posting the close from the page
    def ready_to_post(self, existing=()):
        cfg = json.loads(self.config.read_text())
        cfg.update(owners_draw_account_id="2", paid_in_capital_account_id="3")
        self.config.write_text(json.dumps(cfg))
        self.fake = FakeQBO(existing)
        self.server.new_qbo = lambda: self.fake
        self.connected()

    def digest_on_page(self):
        import re
        return re.search(r'name=post_confirm value="([0-9a-f]{16})"', self.http("GET", "/")[1]).group(1)

    def test_page_shows_the_entry_and_a_post_button(self):
        self.ready_to_post()
        _, body = self.http("GET", "/")
        self.assertIn("Post close", body)
        self.assertIn("Debit   Paid-In Capital                            2000.00", body)

    def test_post_needs_the_tick(self):
        self.ready_to_post()
        _, body = self.http("POST", "/post", {})
        self.assertIn("Tick the box to confirm you checked the entry.", body)
        self.assertEqual(self.fake.calls, [])

    def test_ticked_post_posts_the_entry_once(self):
        self.ready_to_post()
        _, body = self.http("POST", "/post", {"post_confirm": self.digest_on_page()})
        self.assertIn("Posted journal entry CLOSE-2025 (Id 99).", body)
        self.assertEqual(self.fake.calls, [("POST", "journalentry")])
        self.assertEqual([l["Amount"] for l in self.fake.body["Line"]], [5000.0, 2000.0, 7000.0])

    def test_changed_books_refuse_an_old_tick(self):
        self.ready_to_post()
        digest = self.digest_on_page()
        self.books = fake_books("5000", "-6000", "10000")
        _, body = self.http("POST", "/post", {"post_confirm": digest})
        self.assertIn("The books changed since you checked the entry.", body)
        self.assertEqual(self.fake.calls, [])

    def test_already_posted_shows_no_button_and_posts_nothing(self):
        self.ready_to_post(existing=[{"Id": "7"}])
        self.assertNotIn("Post close", self.http("GET", "/")[1])
        _, body = self.http("POST", "/post", {"post_confirm": "0" * 16})
        self.assertIn("Nothing posted.", body)
        self.assertEqual(self.fake.calls, [])

    def test_two_simultaneous_posts_post_once(self):
        import threading, time
        self.ready_to_post()
        digest = self.digest_on_page()
        fake = self.fake
        def request(method, path, params=None, body=None):
            fake.calls.append((method, path))
            time.sleep(0.3)          # QuickBooks takes a moment before the new entry shows up
            fake.existing.append({"Id": "99"})
            return {"JournalEntry": {"Id": "99"}}
        fake.request = request
        threads = [threading.Thread(target=self.http, args=("POST", "/post", {"post_confirm": digest}))
                   for _ in range(2)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        self.assertEqual(fake.calls, [("POST", "journalentry")])

    def test_post_refuses_saved_accounts_that_fail_the_checks(self):
        self.ready_to_post()
        cfg = json.loads(self.config.read_text())
        cfg["paid_in_capital_account_id"] = "1"   # Retained Earnings as the capital account
        self.config.write_text(json.dumps(cfg))
        _, body = self.http("POST", "/post", {"post_confirm": "any"})
        self.assertIn("Retained Earnings can&#x27;t be used for either account.", body)
        self.assertEqual(self.fake.calls, [])

    def test_positive_draw_posts_only_with_its_confirmation(self):
        self.books = fake_books("5000", "700", "10000")
        self.ready_to_post()
        digest = self.digest_on_page()
        _, body = self.http("POST", "/post", {"post_confirm": digest})
        self.assertIn("has a credit balance", body)
        self.assertEqual(self.fake.calls, [])
        _, body = self.http("POST", "/post", {"post_confirm": digest, "confirm_positive_draw": "2"})
        self.assertIn("Posted journal entry CLOSE-2025 (Id 99).", body)
        self.assertEqual(self.fake.calls, [("POST", "journalentry")])

    def test_split_refusal_keeps_the_menus_so_other_accounts_can_be_chosen(self):
        self.ready_to_post()
        self.books = split_books("5000.00", section("3", "Paid-In Capital", "10000.00", "3000.00",
                                                    leaf("2", "Owner's Draw", "-7000.00")))
        before = self.config.read_bytes()
        for body in (self.http("GET", "/")[1],
                     self.http("POST", "/preview", {"owners_draw": "2", "paid_in_capital": "3"})[1],
                     self.http("POST", "/save", {"owners_draw": "2", "paid_in_capital": "3"})[1]):
            self.assertIn("counted twice", body)
            self.assertEqual(body.count("<select"), 2)
            self.assertNotIn("Saved.", body)
        self.assertEqual(self.config.read_bytes(), before)

    def test_second_launch_finds_the_running_page_without_quickbooks(self):
        import app
        calls = []
        self.connected()   # a full page load would now call QuickBooks
        self.server.new_qbo = lambda: calls.append("qbo") or FakeQBO()
        self.assertTrue(app.page_running(self.host))
        self.assertEqual(calls, [])
        self.assertFalse(app.page_running("localhost:1"))
        cfg = {"redirect_uri": "http://127.0.0.1:8080/callback"}
        self.assertEqual(app.page_address(self.q, cfg), "127.0.0.1:8080")
        self.assertEqual(app.page_address(self.q, {"redirect_uri": "https://abc.ngrok-free.app/callback"}),
                         "localhost:8080")

    def test_preview_of_unsaved_choices_shows_no_post_button(self):
        self.ready_to_post()
        _, body = self.http("POST", "/preview", {"owners_draw": "3", "paid_in_capital": "2"})
        self.assertNotIn("Post close", body)

    # ---- tunnel: the public address reaches only the QuickBooks callback
    def test_tunnel_redirect_listens_locally_and_exposes_only_the_callback(self):
        import http.client, socket, threading
        with socket.socket() as sock:
            sock.bind(("localhost", 0))
            port = sock.getsockname()[1]
        cfg = {**json.loads(self.config.read_text()),
               "redirect_uri": "https://abc.ngrok-free.app/callback", "local_port": port}
        server = self.q.SetupServer(cfg, new_qbo=lambda: FakeQBO(), read=lambda qbo: self.books)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.assertEqual((server.server_address[1], server.expected_host), (port, f"localhost:{port}"))
        statuses = {}
        for host, path in (("abc.ngrok-free.app", "/"), ("abc.ngrok-free.app", "/callback?state=wrong"),
                           (f"localhost:{port}", "/"), ("evil.test", "/callback?state=wrong")):
            conn = http.client.HTTPConnection("localhost", port, timeout=5)
            conn.request("GET", path, headers={"Host": host})
            statuses[(host, path)] = conn.getresponse().status
            conn.close()
        self.assertEqual(list(statuses.values()), [403, 200, 200, 403])
        conn = http.client.HTTPConnection("localhost", port, timeout=5)
        conn.request("POST", "/post", body=f"form_token={server.form_token}",
                     headers={"Host": "abc.ngrok-free.app", "Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(conn.getresponse().status, 403)
        conn.close()

    def test_callback_pages_leak_no_sign_in_link_and_retire_the_state(self):
        state = self.server.state
        _, body = self.http("GET", "/callback?state=wrong", host=self.host)
        self.assertNotIn(state, body)
        self.assertNotIn("client_id", body)
        self.assertIn("Return to the setup page", body)
        _, body = self.http("GET", f"/callback?state={state}&code=x&realmId=1")
        self.assertIn("State mismatch", body)   # the old state no longer works

    def test_other_start_errors_are_reported(self):
        import errno
        from unittest import mock
        with mock.patch.object(self.q, "SetupServer", side_effect=OSError(errno.EACCES, "Permission denied")):
            with self.assertRaises(SystemExit) as ctx:
                self.q.setup({"redirect_uri": "http://localhost:8080/callback"})
        self.assertTrue(str(ctx.exception).startswith("Could not start the setup page on localhost:8080:"))

    def test_page_stops_after_idle_time(self):
        import time
        from unittest import mock
        class Idle:
            done, expected_host, timeout = False, "localhost:1", None
            last_seen = time.time() - 120
            requests = 0
            def handle_request(self):
                raise AssertionError("the idle page should have stopped before waiting for a request")
            def server_close(self):
                pass
        idle = Idle()
        with mock.patch.object(self.q, "SetupServer", return_value=idle), \
             mock.patch.object(self.q, "IDLE_SECONDS", 60), mock.patch.object(self.q.webbrowser, "open"):
            self.q.setup({"redirect_uri": "http://localhost:1/callback"})
        self.assertEqual(idle.requests, 0)   # handle_request would have raised

    def test_expected_host_comes_from_redirect_uri(self):
        import socket
        with socket.socket() as sock:
            sock.bind(("localhost", 0))
            port = sock.getsockname()[1]
        server = self.q.SetupServer({"redirect_uri": f"http://localhost:{port}/callback"})
        server.server_close()
        self.assertEqual(server.expected_host, f"localhost:{port}")

    def test_port_in_use_exits_with_message(self):
        cfg = {"redirect_uri": f"http://{self.host}/callback"}
        with self.assertRaises(SystemExit) as ctx:
            self.q.setup(cfg)
        self.assertIn(f"Port {self.host.split(':')[1]} is in use", str(ctx.exception))


class KeychainTests(unittest.TestCase):
    """qbo_keychain, through a fake `security` program (and the real one on a Mac)."""

    def setUp(self):
        import qbo_keychain
        self.kc, self.fake = qbo_keychain, FakeKeychain(self)

    def test_values_round_trip_exactly(self):
        for value in ("plain", "with space", 'quote " and \\ backslash;semi \'single\'', "x" * 3000,
                      '{"access_token":"a.b-c","n":1}'):
            with self.subTest(value=value[:20]):
                self.kc.write("svc", "acct", value)
                self.assertEqual(self.kc.read("svc", "acct"), value)

    def test_missing_item_reads_as_none_and_delete_says_whether_it_was_there(self):
        self.assertIsNone(self.kc.read("svc", "acct"))
        self.assertFalse(self.kc.delete("svc", "acct"))
        self.kc.write("svc", "acct", "v")
        self.assertTrue(self.kc.delete("svc", "acct"))
        self.assertIsNone(self.kc.read("svc", "acct"))

    def test_writing_again_replaces_the_value(self):
        self.kc.write("svc", "acct", "one")
        self.kc.write("svc", "acct", "two")
        self.assertEqual(self.kc.read("svc", "acct"), "two")

    def test_items_are_kept_apart_by_service(self):
        self.kc.write(self.kc.service_for("sandbox"), "client_id", "sb")
        self.kc.write(self.kc.service_for("production"), "client_id", "prod")
        self.assertEqual(self.kc.read(self.kc.service_for("sandbox"), "client_id"), "sb")
        self.assertEqual(self.kc.read(self.kc.service_for("production"), "client_id"), "prod")

    def test_a_secret_is_on_no_command_line(self):
        # What `ps` can show is each program's command line; the secret must reach security only on its input.
        secret = "SECRET-never-in-argv-0123"
        self.kc.write("svc", "acct", secret)
        self.kc.read("svc", "acct")
        self.kc.delete("svc", "acct")
        self.kc.write("svc", "acct", secret)
        self.assertEqual(self.fake.items()["svc\tacct"], secret)   # it did arrive
        calls = self.fake.argv()
        self.assertGreaterEqual(len(calls), 4)
        for argv in calls:
            self.assertFalse(any(secret in part for part in argv), argv)

    def test_values_that_would_break_the_command_are_refused(self):
        for bad in ("", "a\nb", "a\rb", "a\x00b", "a\x07b"):
            with self.subTest(bad=repr(bad)), self.assertRaises(self.kc.KeychainError):
                self.kc.write("svc", "acct", bad)
        self.assertEqual(self.fake.items(), {})

    def test_values_the_keychain_would_alter_or_cut_short_are_refused_and_never_stored(self):
        svc, acct = "qbo_sole_close.sandbox", "client_secret"
        room = self.kc.MAX_LINE - len(self.kc._command(svc, acct, ""))
        self.kc.write(svc, acct, "x" * room)                      # the longest that fits is stored whole
        self.assertEqual(self.kc.read(svc, acct), "x" * room)
        self.fake.store.write_text("{}")
        for label, bad in (("accent", "caf\u00e9-secret"), ("cjk", "\u65e5\u672c"), ("nbsp", "a\u00a0b"),
                           ("one too long", "x" * (room + 1)), ("5000", "x" * 5000)):
            with self.subTest(bad=label), self.assertRaises(self.kc.KeychainError) as ctx:
                self.kc.write(svc, acct, bad)
            self.assertNotIn(bad, str(ctx.exception))
        self.assertEqual(self.fake.items(), {})

    def test_failures_are_reported_without_the_secret(self):
        from unittest import mock
        secret = "SECRET-in-a-failure"
        down = temp_dir(self) / "security"
        down.write_text("#!/bin/sh\necho " + secret + " >&2\nexit 7\n")
        down.chmod(0o755)
        for program, said in ((str(down), "security exit 7"), ("/nonexistent/security", "not available here")):
            with self.subTest(said=said), mock.patch.object(self.kc, "SECURITY", program):
                for call in (lambda: self.kc.read("svc", "a"), lambda: self.kc.write("svc", "a", secret),
                             lambda: self.kc.delete("svc", "a")):
                    with self.assertRaises(self.kc.KeychainError) as ctx:
                        call()
                    self.assertIn(said, str(ctx.exception))
                    self.assertNotIn(secret, str(ctx.exception))


@unittest.skipUnless(sys.platform == "darwin" and os.path.exists("/usr/bin/security"), "needs the macOS Keychain")
class RealKeychainTests(unittest.TestCase):
    """The real /usr/bin/security, on an item named only for this test and deleted afterwards."""

    def test_round_trip_in_the_real_keychain(self):
        import uuid
        import qbo_keychain as kc
        service = f"qbo_sole_close.test-{uuid.uuid4().hex}"
        self.addCleanup(lambda: kc.delete(service, "acct"))
        for value in ('quote " and \\ backslash;semi \'single\' space', "x" * 3000, '{"a":"b.c-d"}'):
            kc.write(service, "acct", value)
            self.assertEqual(kc.read(service, "acct"), value)
        self.assertTrue(kc.delete(service, "acct"))
        self.assertIsNone(kc.read(service, "acct"))


class KeychainStorageTests(unittest.TestCase):
    """The script reads its keys and connection from the Keychain, per environment, and writes nothing to files."""

    def setUp(self):
        from unittest import mock
        import qbo_sole_close as q
        self.q, self.mock = q, mock
        self.dir = temp_dir(self)
        self.keychain = FakeKeychain(self)
        for name, value in (("CONFIG_PATH", self.dir / "config.json"), ("LOG_PATH", self.dir / "log")):
            patcher = mock.patch.object(q, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.write_config("sandbox")

    def write_config(self, env):
        (self.dir / "config.json").write_text(json.dumps({"environment": env, "redirect_uri": "http://localhost:8080/callback"}))

    def test_missing_keys_stop_with_the_two_terminal_commands(self):
        with self.assertRaises(SystemExit) as ctx:
            self.q.QBO()
        text = str(ctx.exception)
        self.assertIn("security add-generic-password -U -s qbo_sole_close.sandbox -a client_id -w", text)
        self.assertIn("security add-generic-password -U -s qbo_sole_close.sandbox -a client_secret -w", text)
        self.assertEqual(text.count("security add-generic-password"), 2)
        for line in text.splitlines():   # a value on the command line would defeat the prompt
            if "add-generic-password" in line:
                self.assertTrue(line.endswith(" -w"), line)

    def test_keys_without_a_connection_say_not_connected(self):
        self.keychain.put("sandbox", "client_id", "id")
        self.keychain.put("sandbox", "client_secret", "sec")
        with self.assertRaises(SystemExit) as ctx:
            self.q.QBO()
        self.assertIn("Not connected yet", str(ctx.exception))

    def test_sandbox_and_production_never_share_keys_or_a_connection(self):
        for account, value in (("client_id", "id"), ("client_secret", "sec"), ("tokens", '{"realm_id":"1"}')):
            self.keychain.put("production", account, value)
        with self.assertRaises(SystemExit) as ctx:   # the config says sandbox
            self.q.QBO()
        self.assertIn("-s qbo_sole_close.sandbox", str(ctx.exception))
        self.write_config("production")
        self.assertEqual(self.q.QBO().tokens, {"realm_id": "1"})

    def test_the_token_request_uses_the_keychain_keys_and_they_stay_off_command_lines(self):
        import base64, io
        self.keychain.put("sandbox", "client_id", "the-id")
        self.keychain.put("sandbox", "client_secret", "THE-SECRET-9")
        sent = []
        def urlopen(req, timeout=None):
            sent.append(req)
            return io.BytesIO(b'{"access_token":"a","refresh_token":"r"}')
        with self.mock.patch.dict(self.q._discovered, {"sandbox": FAKE_DISCOVERY}), \
             self.mock.patch.object(self.q.urllib.request, "urlopen", side_effect=urlopen):
            self.q.token_request({"environment": "sandbox"}, {"grant_type": "refresh_token", "refresh_token": "r"})
        auth = sent[0].get_header("Authorization")
        self.assertEqual(base64.b64decode(auth.removeprefix("Basic ")).decode(), "the-id:THE-SECRET-9")
        self.assertFalse(any("THE-SECRET-9" in part for argv in self.keychain.argv() for part in argv))

    def test_refresh_keeps_the_rotated_connection_in_the_keychain_only(self):
        import time
        for account, value in (("client_id", "id"), ("client_secret", "sec"),
                               ("tokens", json.dumps({"realm_id": "5", "access_token": "old", "refresh_token": "old-r",
                                                      "access_expires_at": 0}))):
            self.keychain.put("sandbox", account, value)
        qbo = self.q.QBO()
        reply = {"access_token": "fresh", "refresh_token": "fresh-r", "expires_in": 3600}
        with self.mock.patch.object(self.q, "token_request", return_value=reply) as request:
            qbo.refresh()
        self.assertEqual(request.call_args[0][1]["refresh_token"], "old-r")
        saved = json.loads(self.keychain.get("sandbox", "tokens"))
        self.assertEqual((saved["realm_id"], saved["access_token"], saved["refresh_token"]), ("5", "fresh", "fresh-r"))
        self.assertGreater(saved["access_expires_at"], time.time())
        self.assertEqual(qbo.tokens, saved)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["config.json"])

    def test_a_keychain_failure_ends_with_a_plain_message_and_the_log(self):
        with self.mock.patch.dict(self.q.qbo_keychain.__dict__, {"SECURITY": "/nonexistent/security"}), \
             self.mock.patch.object(self.q.sys, "argv", ["qbo_sole_close.py", "dry-run"]):
            with self.assertRaises(SystemExit) as ctx:
                self.q.main()
        self.assertIn("The macOS Keychain is not available here", str(ctx.exception))
        self.assertIn("The macOS Keychain is not available here", (self.dir / "log").read_text())


class EnterKeysTests(unittest.TestCase):
    """Entering keys in a native dialog stores them in the Keychain."""


    def test_a_keychain_that_refuses_is_reported_not_raised(self):
        # First launch and "Change app keys" must not stop the app with a generic alert.
        import qbo_keychain
        from unittest import mock
        import qbo_sole_close as q
        log = temp_dir(self) / "qbo_sole_close.log"
        with mock.patch.object(q, "LOG_PATH", log), \
             mock.patch.object(qbo_keychain, "read", side_effect=qbo_keychain.KeychainError("Keychain locked (security exit 36).")):
            told = q.enter_keys({"environment": "sandbox", "redirect_uri": q.DEFAULT_REDIRECT},
                                ask=lambda *a, **k: "x", choose=lambda *a, **k: "sandbox")
        self.assertIn("Keychain locked", told)
        self.assertIn("Keychain locked", log.read_text())
    def setUp(self):
        from unittest import mock
        self.keychain = FakeKeychain(self)
        import qbo_sole_close as q
        self.q = q
        self.cfg = {"environment": "sandbox"}
        self.config = temp_dir(self) / "config.json"
        patcher = mock.patch.object(q, "CONFIG_PATH", self.config)
        patcher.start()
        self.addCleanup(patcher.stop)

    def choose(self, answer):
        asked = []
        def choose(prompt, current):
            asked.append(current)
            return answer
        return choose, asked

    # ---- a fresh Mac app must reach production without editing a file
    def test_production_is_chosen_in_the_dialog_with_its_https_redirect_and_saved_to_config(self):
        self.config.write_text(json.dumps({"environment": "sandbox", "redirect_uri": self.q.DEFAULT_REDIRECT,
                                           "owners_draw_account_id": "2"}))
        ask, asked = self.answers("https://abc.ngrok.app/callback", "prod-id", "prod-secret")
        choose, chosen = self.choose("production")
        told = self.q.enter_keys(self.cfg, ask=ask, choose=choose)
        self.assertEqual(chosen, ["sandbox"])
        self.assertEqual(json.loads(self.config.read_text()),
                         {"environment": "production", "redirect_uri": "https://abc.ngrok.app/callback",
                          "owners_draw_account_id": "2"})
        self.assertEqual((self.keychain.get("production", "client_id"), self.keychain.get("production", "client_secret")),
                         ("prod-id", "prod-secret"))
        self.assertIsNone(self.keychain.get("sandbox", "client_id"))
        self.assertEqual([hidden for _, _, hidden in asked], [False, False, True])   # redirect, id, secret
        self.assertNotIn("prod-secret", told)

    def test_sandbox_is_chosen_without_a_redirect_question_and_a_public_redirect_is_reset(self):
        self.config.write_text(json.dumps({"environment": "production", "redirect_uri": "https://abc.ngrok.app/callback"}))
        ask, asked = self.answers("sb-id", "sb-secret")
        choose, _ = self.choose("sandbox")
        self.q.enter_keys({"environment": "production"}, ask=ask, choose=choose)
        self.assertEqual(json.loads(self.config.read_text()),
                         {"environment": "sandbox", "redirect_uri": self.q.DEFAULT_REDIRECT})
        self.assertEqual(len(asked), 2)
        self.assertEqual(self.keychain.get("sandbox", "client_id"), "sb-id")

    def test_a_bad_production_redirect_or_a_cancel_changes_nothing(self):
        self.config.write_text(json.dumps({"environment": "sandbox", "redirect_uri": self.q.DEFAULT_REDIRECT}))
        before = self.config.read_bytes()
        for given, choice in ((("http://localhost:8080/callback", "i", "s"), "production"),   # production needs https
                              (("https://x.example", "i", "s"), "production"),                # no path
                              ((None,), "production"), ((), None)):
            with self.subTest(given=given, choice=choice):
                ask, _ = self.answers(*given)
                choose, _ = self.choose(choice)
                self.q.enter_keys(self.cfg, ask=ask, choose=choose)
                self.assertEqual(self.config.read_bytes(), before)
                self.assertEqual(self.keychain.items(), {})

    def answers(self, *given):
        queue = list(given)
        asked = []
        def ask(prompt, default="", hidden=False):
            asked.append((prompt, default, hidden))
            return queue.pop(0)
        return ask, asked

    def test_keys_are_asked_one_hidden_and_stored_in_this_environments_items(self):
        ask, asked = self.answers("  my-id ", " my-secret ")
        told = self.q.enter_keys(self.cfg, ask=ask, choose=self.choose(self.cfg['environment'])[0])
        self.assertEqual((self.keychain.get("sandbox", "client_id"), self.keychain.get("sandbox", "client_secret")),
                         ("my-id", "my-secret"))
        self.assertIsNone(self.keychain.get("production", "client_id"))
        self.assertEqual([hidden for _, _, hidden in asked], [False, True])
        self.assertIn("Keychain", told)
        self.assertNotIn("my-secret", told)
        self.assertFalse(any("my-secret" in part for argv in self.keychain.argv() for part in argv))

    def test_blank_secret_keeps_the_saved_one_and_the_dialog_never_offers_the_saved_id(self):
        self.keychain.put("sandbox", "client_id", "id"); self.keychain.put("sandbox", "client_secret", "kept")
        self.keychain.put("sandbox", "tokens", "{}")
        ask, asked = self.answers("id", "")
        self.q.enter_keys(self.cfg, ask=ask, choose=self.choose(self.cfg['environment'])[0])
        self.assertEqual([default for _, default, _ in asked], ["", ""])
        self.assertEqual(self.keychain.get("sandbox", "client_secret"), "kept")
        self.assertEqual(self.keychain.get("sandbox", "tokens"), "{}")   # same app: the connection stays

    def test_other_keys_end_the_old_connection(self):
        self.keychain.put("sandbox", "client_id", "id"); self.keychain.put("sandbox", "client_secret", "s")
        self.keychain.put("sandbox", "tokens", "{}"); self.keychain.put("production", "tokens", "{}")
        ask, _ = self.answers("another-app", "s")
        self.q.enter_keys(self.cfg, ask=ask, choose=self.choose(self.cfg['environment'])[0])
        self.assertIsNone(self.keychain.get("sandbox", "tokens"))
        self.assertEqual(self.keychain.get("production", "tokens"), "{}")

    def test_the_saved_client_id_is_on_no_osascript_command_line(self):
        import subprocess
        from unittest import mock
        saved = "SAVED-CLIENT-ID-123"
        self.keychain.put("sandbox", "client_id", saved); self.keychain.put("sandbox", "client_secret", "s")
        real, dialogs = subprocess.run, []
        def run(argv, **kw):   # a stand-in for osascript: no dialog opens; everything else runs for real
            if argv[0] != "osascript":
                return real(argv, **kw)
            dialogs.append(argv)
            return subprocess.CompletedProcess(argv, 1, "", "User canceled. (-128)")
        with mock.patch.object(self.q.subprocess, "run", run):
            self.q.enter_keys(self.cfg, choose=lambda *a: "sandbox")
        self.assertEqual(len(dialogs), 1)
        self.assertFalse(any(saved in part for argv in dialogs for part in argv))

    def test_a_key_the_keychain_would_alter_or_cut_short_is_refused_before_anything_is_saved(self):
        self.config.write_text(json.dumps({"environment": "sandbox", "redirect_uri": self.q.DEFAULT_REDIRECT}))
        before = self.config.read_bytes()
        for label, given in (("accent in secret", ("my-id", "caf\u00e9")), ("secret too long", ("my-id", "x" * 5000)),
                             ("id too long", ("x" * 5000, "s")), ("accent in id", ("id\u00e9", "s"))):
            with self.subTest(label=label):
                ask, _ = self.answers(*given)
                told = self.q.enter_keys(self.cfg, ask=ask, choose=self.choose("sandbox")[0])
                self.assertIn("Nothing was saved", told)
                self.assertEqual(self.keychain.items(), {})   # not even the valid half
                self.assertEqual(self.config.read_bytes(), before)

    def test_cancel_or_a_blank_entry_changes_nothing(self):
        for given in ((None,), ("id", None), ("", "s"), ("id", "")):
            with self.subTest(given=given):
                ask, _ = self.answers(*given)
                self.q.enter_keys(self.cfg, ask=ask, choose=self.choose(self.cfg['environment'])[0])
                self.assertEqual(self.keychain.items(), {})

    def test_the_environment_dialog_returns_the_button_and_cancel_is_none(self):
        import subprocess
        from unittest import mock
        done = lambda code, out="", err="": subprocess.CompletedProcess([], code, out, err)
        with mock.patch.object(self.q.subprocess, "run", return_value=done(0, "production\n")) as run:
            self.assertEqual(self.q.choose_environment("Which?", "sandbox"), "production")
        self.assertIn('buttons {"Cancel", "production", "sandbox"}', run.call_args[0][0][2])
        with mock.patch.object(self.q.subprocess, "run", return_value=done(1, "", "User canceled. (-128)")):
            self.assertIsNone(self.q.choose_environment("Which?", "sandbox"))

    def test_the_server_takes_up_the_environment_the_dialog_saved(self):
        import threading
        self.config.write_text(json.dumps({"environment": "sandbox", "redirect_uri": "http://localhost:0/callback"}))
        server = self.q.SetupServer({"environment": "sandbox", "redirect_uri": "http://localhost:0/callback"})
        self.addCleanup(server.server_close)
        server.callback_path = "/callback"
        port = server.server_address[1]
        self.config.write_text(json.dumps({"environment": "production", "redirect_uri": "https://t.example/callback",
                                           "local_port": port}))
        with self.mock_enter(lambda cfg: "saved"):
            self.assertEqual(server.enter_and_reload(), "saved")
        self.assertEqual((server.cfg["environment"], server.public_host), ("production", "t.example"))
        self.config.write_text(json.dumps({"environment": "production", "redirect_uri": "https://t.example/callback",
                                           "local_port": port + 1}))
        with self.mock_enter(lambda cfg: "saved"):
            self.assertIn("Close and reopen", server.enter_and_reload())

    def mock_enter(self, fn):
        from unittest import mock
        return mock.patch.object(self.q, "enter_keys", fn)

    def test_the_dialog_returns_the_answer_on_output_never_on_a_command_line(self):
        import subprocess
        from unittest import mock
        done = lambda code, out="", err="": subprocess.CompletedProcess([], code, out, err)
        with mock.patch.object(self.q.subprocess, "run", return_value=done(0, "typed-secret\n")) as run:
            self.assertEqual(self.q.ask('Say "it"', hidden=True), "typed-secret")
        argv = run.call_args[0][0]
        self.assertEqual(argv[:2], ["osascript", "-e"])
        self.assertIn("with hidden answer", argv[2])
        self.assertIn('Say \\"it\\"', argv[2])
        with mock.patch.object(self.q.subprocess, "run", return_value=done(1, "", "execution error: User canceled. (-128)")):
            self.assertIsNone(self.q.ask("p"))
        with mock.patch.object(self.q.subprocess, "run", return_value=done(1, "", "boom")), \
             self.assertRaises(self.q.qbo_keychain.KeychainError):
            self.q.ask("p")
        with mock.patch.object(self.q.subprocess, "run", side_effect=FileNotFoundError), \
             self.assertRaises(self.q.qbo_keychain.KeychainError):
            self.q.ask("p")


class AcceptVerdictNamesTests(unittest.TestCase):
    """Lean proves `accept`; this checks the program's verdict names reach the page."""

    def test_each_verdict_name(self):
        eq = ["1", "2", "3"]
        cases = [((None, "2", eq, "4", "0", False), "missing"),
                 (("1", "1", eq, "4", "0", False), "same"),
                 (("4", "2", eq, "4", "0", False), "retained_earnings"),
                 (("1", "5", eq, "4", "0", False), "not_equity"),
                 (("1", "2", eq, "4", "0.01", False), "unconfirmed_positive_draw"),
                 (("1", "2", eq, "4", "0.01", True), "ok"),
                 (("1", "2", eq, "4", "-5.00", False), "ok")]
        for args, want in cases:
            self.assertEqual(accept(*args), want, args)

    def test_a_choice_that_is_not_an_account_id_is_not_an_equity_account(self):
        # A hand-edited form can send any text; it was "not an equity account" before the program
        # took over, never an error. Texts are compared as text: "01" is not "1".
        eq = ["1", "2", "3"]
        cases = [(("abc", "2", eq, "4", "0", False), "not_equity"),
                 (("1", "abc", eq, "4", "0", False), "not_equity"),
                 (("1,2", "3", eq, "4", "0", False), "not_equity"),
                 (("2", "3,3", eq, "4", "0", False), "not_equity"),
                 (("01", "2", eq, "4", "0", False), "not_equity"),
                 (("-", "2", eq, "4", "0", False), "not_equity"),
                 ((" 2", "3", eq, "4", "0", False), "not_equity"),
                 (("abc", "abc", eq, "4", "0", False), "same"),
                 (("abc", "abd", eq, "4", "0", False), "not_equity"),
                 (("4", "abc", eq, "4", "0", False), "retained_earnings"),
                 (("abc", "4", eq, "4", "0", False), "retained_earnings"),
                 (("abc", None, eq, "4", "0", False), "missing"),
                 (("", "2", eq, "4", "0", False), "missing")]
        for args, want in cases:
            self.assertEqual(accept(*args), want, args)

    def test_an_equity_id_with_a_comma_is_not_split_into_two_ids(self):
        # "1,2" was read as the two ids 1 and 2, so choosing account 1 was accepted.
        with self.assertRaises(ValueError):
            accept("1", "3", ["1,2", "3"], "4", "0", False)


class RuleProgramTests(unittest.TestCase):
    def test_missing_program_stops_with_a_message_on_how_to_build_it(self):
        from unittest import mock
        import qbo_sole_close as q
        with mock.patch.dict(os.environ, {"QBO_RULE": "/nonexistent/qbo_rule"}):
            with self.assertRaises(SystemExit) as ctx:
                q.amount("1.00")
        self.assertIn("qbo_rule was not found", ctx.exception.code)
        self.assertIn("lake build qbo_rule", ctx.exception.code)

    def test_program_named_by_environment_is_the_one_run(self):
        from unittest import mock
        import qbo_sole_close as q
        fake = temp_dir(self) / "qbo_rule"
        fake.write_text('#!/bin/sh\necho \'{"cents":7,"text":"0.07","draw_needs_confirmation":true}\'\n')
        fake.chmod(0o755)
        with mock.patch.dict(os.environ, {"QBO_RULE": str(fake)}):
            self.assertEqual(q.amount("anything").cents, 7)

    def test_program_older_than_the_lean_files_is_refused_when_run_from_source(self):
        import time
        from unittest import mock
        import qbo_sole_close as q
        root = temp_dir(self)
        (root / "formal" / ".lake" / "build" / "bin").mkdir(parents=True)
        prog = root / "formal" / ".lake" / "build" / "bin" / "qbo_rule"
        prog.write_text('#!/bin/sh\necho \'{"cents":5,"text":"0.05","draw_needs_confirmation":false}\'\n')
        prog.chmod(0o755)
        sources = [root / "formal" / "QboRule.lean", root / "formal" / "Main.lean"]
        for f in sources:
            f.write_text("-- lean")
        env = {k: v for k, v in os.environ.items() if k != "QBO_RULE"}
        now = time.time()
        for newer in sources:   # either file changed after the program was built
            for f in sources:
                os.utime(f, (now - 100, now - 100))
            os.utime(newer, (now, now))
            os.utime(prog, (now - 50, now - 50))
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(q, "HERE", root):
                with self.assertRaises(SystemExit) as ctx:
                    q.amount("1.00")
            self.assertIn("older than", ctx.exception.code)
            self.assertIn("lake build qbo_rule", ctx.exception.code)
        for f in sources:
            os.utime(f, (now - 100, now - 100))
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(q, "HERE", root):
            self.assertEqual(q.amount("1.00").cents, 5)   # built after the Lean files: used
        for f in sources:   # a program named by QBO_RULE is the owner's choice, not checked
            os.utime(f, (now + 100, now + 100))
        with mock.patch.dict(os.environ, {"QBO_RULE": str(prog)}), mock.patch.object(q, "HERE", root):
            self.assertEqual(q.amount("1.00").cents, 5)

    def test_app_without_its_program_says_to_reinstall_not_to_build(self):
        from unittest import mock
        import qbo_sole_close as q
        env = {k: v for k, v in os.environ.items() if k != "QBO_RULE"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(q.sys, "frozen", True, create=True), \
                mock.patch.object(q.sys, "_MEIPASS", str(temp_dir(self)), create=True):
            with self.assertRaises(SystemExit) as ctx:
                q.amount("1.00")
        self.assertIn("missing from this app", ctx.exception.code)
        self.assertIn("releases/latest", ctx.exception.code)
        self.assertNotIn("lake build", ctx.exception.code)

    def test_app_runs_the_program_bundled_inside_it(self):
        from unittest import mock
        import qbo_sole_close as q
        bundle = temp_dir(self)
        env = {k: v for k, v in os.environ.items() if k != "QBO_RULE"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(q.sys, "frozen", True, create=True), \
                mock.patch.object(q.sys, "_MEIPASS", str(bundle), create=True):
            with self.assertRaises(SystemExit) as ctx:   # the app without its program says so
                q.amount("1.00")
            self.assertIn("missing from this app", ctx.exception.code)
            fake = bundle / "qbo_rule"
            fake.write_text('#!/bin/sh\necho \'{"cents":9,"text":"0.09","draw_needs_confirmation":false}\'\n')
            fake.chmod(0o755)
            self.assertEqual(q.amount("anything").cents, 9)


if __name__ == "__main__":
    unittest.main()
