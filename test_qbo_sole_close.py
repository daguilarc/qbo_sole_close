"""Tests for the closing-entry rules in qbo_sole_close.py.

Balances use the Balance Sheet's sign convention: equity accounts with a
credit balance are positive, so Owner's Draw is negative when the owner
has withdrawn cash.

Run with:  python3 -m unittest -v
"""
import json
import os
import shutil
import subprocess
import sys
import unittest
from decimal import Decimal as D
from pathlib import Path

from qbo_sole_close import (InsufficientCapitalError, SubCentAmountError, accept,
                            plan_closing_entry, report_rows)

HERE = Path(__file__).resolve().parent


def as_tuples(lines):
    return [(l.role, l.posting, l.amount) for l in lines]


class PlanClosingEntryTests(unittest.TestCase):
    # Nagini proves the rule itself (plan_cents in closing_rule.py) for every input in
    # cents. These tests cover the edge Nagini does not see: converting amounts to cents
    # and back, building the entry lines, the error's message text, and sub-cent handling.

    def test_draw_within_retained_earnings_omits_capital_line(self):
        lines = plan_closing_entry(D("50000.00"), D("-30000.00"), D("10000.00"))
        self.assertEqual(as_tuples(lines), [
            ("retained_earnings", "Debit", D("30000.00")),
            ("owners_draw", "Credit", D("30000.00")),
        ])
        self.assertTrue(all(str(l.amount).endswith(".00") for l in lines))

    def test_positive_draw_is_reclassified(self):
        lines = plan_closing_entry(D("5000.00"), D("700.00"), D("10000.00"))
        self.assertEqual(as_tuples(lines), [
            ("owners_draw", "Debit", D("700.00")),
            ("paid_in_capital", "Credit", D("700.00")),
        ])

    def test_no_draw_plans_nothing(self):
        self.assertIsNone(plan_closing_entry(D("5000.00"), D("0.00"), D("10000.00")))

    def test_runs_without_nagini(self):
        # The user's Mac has no Nagini: the script must fall back to its stand-in.
        code = ("import sys; sys.modules['nagini_contracts'] = None\n"
                "from decimal import Decimal as D\n"
                "import qbo_sole_close as q\n"
                "assert not hasattr(sys.modules['nagini_contracts.contracts'], '__file__')\n"
                "print([(l.role, l.posting, str(l.amount)) for l in "
                "q.plan_closing_entry(D('20000.00'), D('-30000.00'), D('10000.00'))])")
        out = subprocess.run([sys.executable, "-c", code], cwd=HERE, capture_output=True,
                             text=True, check=True).stdout
        self.assertEqual(out.strip(), "[('retained_earnings', 'Debit', '20000.00'), "
                         "('paid_in_capital', 'Debit', '10000.00'), "
                         "('owners_draw', 'Credit', '30000.00')]")

    def test_draw_larger_than_retained_earnings_takes_rest_from_capital(self):
        lines = plan_closing_entry(D("20000.00"), D("-30000.00"), D("10000.00"))
        self.assertEqual(as_tuples(lines), [
            ("retained_earnings", "Debit", D("20000.00")),
            ("paid_in_capital", "Debit", D("10000.00")),
            ("owners_draw", "Credit", D("30000.00")),
        ])

    def test_shortfall_beyond_capital_raises_and_plans_nothing(self):
        with self.assertRaises(InsufficientCapitalError) as ctx:
            plan_closing_entry(D("20000.00"), D("-30000.00"), D("5000.00"))
        self.assertIn("exceeds available capital", str(ctx.exception))

    def test_subcent_amounts_are_refused_not_rounded(self):
        for args in ((D("100.005"), D("-50.00"), D("0.00")),
                     (D("100.00"), D("-50.005"), D("0.00")),
                     (D("100.00"), D("-50.00"), D("0.005"))):
            with self.assertRaises(SubCentAmountError):
                plan_closing_entry(*args)

    def test_entry_always_balances(self):
        cases = [(D("50000"), D("-30000"), D("0")),
                 (D("20000"), D("-30000"), D("10000")),
                 (D("0.01"), D("-0.02"), D("0.01"))]
        for re_, draw, pic in cases:
            lines = plan_closing_entry(re_, draw, pic)
            debits = sum(l.amount for l in lines if l.posting == "Debit")
            credits = sum(l.amount for l in lines if l.posting == "Credit")
            self.assertEqual(debits, credits, (re_, draw, pic))


class ReportRowsTests(unittest.TestCase):
    def test_row_without_amount_column_reads_as_zero(self):
        # Shape returned by the sandbox Balance Sheet when the year has no net income.
        rows = {"Row": [{"ColData": [{"value": "Net Income"}], "type": "Data"}]}
        self.assertEqual(list(report_rows(rows)), [("Net Income", None, "")])


class FakeQBO:
    """Stands in for QBO: query returns fixed JournalEntries; request records calls."""
    def __init__(self, existing=()):
        self.existing = list(existing)
        self.calls = []
        self.cfg = {"owners_draw_account_id": "2", "paid_in_capital_account_id": "3"}

    def query(self, sql):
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


HEAD = "\nCompany: Test Co  |  closing fiscal year ending 2025-12-31\n  Retained Earnings (incl. 0 net income): {}\n  Owner's Draw: {}\n  Paid-In Capital: {}\n"
PLAN = ("Planned journal entry CLOSE-2025 dated 2026-01-01:\n"
        "  Debit   Retained Earnings                          5000.00\n"
        "  Debit   Paid-In Capital                            2000.00\n"
        "  Credit  Owner's Draw                               7000.00\n")


class RunCloseOutputTests(unittest.TestCase):
    """Output of run_close for each branch, as printed before the setup-page change."""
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
        self.assertEqual(self.run_close(fake_books("0", "-30000", "50000")), (
            HEAD.format("0", "-30000", "50000") + "Nothing to close (retained earnings is zero or "
            "negative, or there are no owner's draws).\n", None, []))

    def test_insufficient(self):
        self.assertEqual(self.run_close(fake_books("20000", "-30000", "5000")), (
            HEAD.format("20000", "-30000", "5000"),
            "ERROR: The Owner's Draw account (30000.00) exceeds available capital (retained earnings "
            "20000.00 + paid-in capital 5000.00). Please check account settings and previous year-end closings.", []))

    def test_already_posted(self):
        self.assertEqual(self.run_close(fake_books("5000", "-7000", "10000"), [{"Id": "42"}]), (
            HEAD.format("5000", "-7000", "10000") + PLAN +
            "Journal entry CLOSE-2025 already exists (Id 42); not posting again.\n", None, []))

    def test_positive_draw_posts_reclassification(self):
        import contextlib, io
        from qbo_sole_close import run_close
        qbo = FakeQBO()
        with contextlib.redirect_stdout(io.StringIO()):
            run_close(qbo, fake_books("-500", "700", "0"), post=True)
        self.assertEqual(qbo.calls, [("POST", "journalentry")])
        self.assertEqual([(l["JournalEntryLineDetail"]["PostingType"],
                           l["JournalEntryLineDetail"]["AccountRef"]["value"], l["Amount"])
                          for l in qbo.body["Line"]],
                         [("Debit", "2", 700.0), ("Credit", "3", 700.0)])

    def test_planned_posts(self):
        self.assertEqual(self.run_close(fake_books("5000", "-7000", "10000")), (
            HEAD.format("5000", "-7000", "10000") + PLAN +
            "Posted journal entry CLOSE-2025 (Id 99).\n", None, [("POST", "journalentry")]))


FAKE_DISCOVERY = {"authorization_endpoint": "https://auth.example/authorize",
                  "token_endpoint": "https://auth.example/token"}


class ErrorReportingTests(unittest.TestCase):
    """Errors carry Intuit's transaction ID, go to a private log, and point to support."""

    def setUp(self):
        import tempfile
        from unittest import mock
        import qbo_sole_close as q
        self.q, self.mock = q, mock
        self.log = Path(tempfile.mkdtemp()) / "qbo_sole_close.log"
        patcher = mock.patch.object(q, "LOG_PATH", self.log)
        patcher.start()
        self.addCleanup(patcher.stop)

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


class DiscoveryTests(unittest.TestCase):
    """OAuth addresses come from Intuit's discovery document, fetched once per run."""

    def setUp(self):
        from unittest import mock
        import qbo_sole_close as q
        self.q, self.mock = q, mock
        cache = mock.patch.dict(q._discovered, clear=True)
        cache.start()
        self.addCleanup(cache.stop)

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


class SetupPageTests(unittest.TestCase):
    """Drives the setup page over a real socket, with fake QuickBooks data and temp files."""
    def setUp(self):
        import tempfile, threading
        from unittest import mock
        import qbo_sole_close as q
        self.q = q
        self.dir = Path(tempfile.mkdtemp())
        self.config, self.tokens = self.dir / "config.json", self.dir / "tokens.json"
        self.config.write_text(json.dumps({"redirect_uri": "http://localhost:0/callback",
                                           "client_id": "id", "environment": "sandbox"}))
        self.log = self.dir / "qbo_sole_close.log"
        for name, value in (("CONFIG_PATH", self.config), ("TOKENS_PATH", self.tokens), ("LOG_PATH", self.log)):
            patcher = mock.patch.object(q, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        discovered = mock.patch.dict(q._discovered, {"sandbox": FAKE_DISCOVERY})
        discovered.start()
        self.addCleanup(discovered.stop)
        self.books = fake_books("5000", "-7000", "10000")
        self.read = lambda qbo: self.books
        cfg = json.loads(self.config.read_text())
        self.server = q.SetupServer(cfg, new_qbo=lambda: FakeQBO(), read=lambda qbo: self.read(qbo))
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
        self.tokens.write_text("{}")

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


FORMAL = HERE / "formal"
SELECTION_CASES = FORMAL / "selection_cases.jsonl"


class ClosingRuleVerifiedTests(unittest.TestCase):
    """Nagini proves closing_rule.py meets the Lean specification `Spec`."""

    def test_closing_rule_verifies_with_nagini(self):
        nagini = shutil.which("nagini") or shutil.which("nagini", path=str(HERE / ".venv-nagini" / "bin"))
        if nagini is None:
            if os.environ.get("REQUIRE_NAGINI"):
                self.fail("Nagini not installed, but REQUIRE_NAGINI is set")
            self.skipTest("Nagini not installed; cannot confirm closing_rule.py is verified")
        result = subprocess.run([nagini, "closing_rule.py"], cwd=HERE, capture_output=True, text=True)
        # Nagini exits 0 even when verification fails, so read its verdict. No verdict at
        # all means Nagini could not run (for example, no Java): skip unless required.
        if "Verification" not in result.stdout and not os.environ.get("REQUIRE_NAGINI"):
            self.skipTest("Nagini could not run: " + (result.stderr.strip().splitlines() or ["?"])[-1])
        self.assertIn("Verification successful", result.stdout, result.stdout + result.stderr)


class MatchesLeanModelTests(unittest.TestCase):
    """The setup page's accept must agree with the proved Lean model on every grid case."""

    def test_cases_file_is_current_with_model(self):
        lake = shutil.which("lake") or shutil.which("lake", path=str(Path.home() / ".elan" / "bin"))
        if lake is None or not (FORMAL / ".lake" / "packages" / "pacioli").exists():
            if os.environ.get("REQUIRE_LEAN_MODEL"):
                self.fail("Lean model not built, but REQUIRE_LEAN_MODEL is set")
            self.skipTest("Lean model not built (run `lake build` in formal/); "
                          "cannot confirm selection_cases.jsonl matches QboSoleClose.lean")
        fresh = subprocess.run([lake, "exe", "selection-cases"], cwd=FORMAL,
                               capture_output=True, text=True, check=True).stdout
        self.assertEqual(fresh, SELECTION_CASES.read_text(),
                         "Regenerate with `lake exe selection-cases > selection_cases.jsonl` in formal/")

    def test_python_accept_matches_model(self):
        rows = [json.loads(line) for line in SELECTION_CASES.read_text().splitlines()]
        self.assertEqual(len(rows), 2400)
        for r in rows:
            got = accept(r["draw"], r["capital"], r["equity"], r["re"], r["draw_balance"], r["confirmed"])
            self.assertEqual(got, r["result"], r)


if __name__ == "__main__":
    unittest.main()
