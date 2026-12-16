"""Year-end close of Owner's Draw and any loss for a sole proprietor in QuickBooks Online.

  python3 qbo_sole_close.py setup        open the setup page: connect, choose the two accounts, preview
                                         (connect and accounts open the same page)
  python3 qbo_sole_close.py dry-run      show the balances and planned entry; post nothing
  python3 qbo_sole_close.py close        post the closing entry (the year-end job)
  python3 qbo_sole_close.py refresh      renew the connection only (the monthly job)
  python3 qbo_sole_close.py dump-report  print the raw Balance Sheet data

Rule (balances from the Balance Sheet on the last day of the fiscal year,
net income included in Retained Earnings; Owner's Draw is negative when the
owner withdrew cash):
  * Retained Earnings negative (a loss), or zero with draws -> Retained Earnings and
    Owner's Draw both go to zero; Paid-In Capital takes the net.
  * Otherwise, Owner's Draw positive (a credit balance) -> Dr Owner's Draw / Cr
    Paid-In Capital for that balance.
  * No draws and no loss -> post nothing.
  * Draw <= retained earnings -> Dr Retained Earnings / Cr Owner's Draw for the
    draw amount; the rest of Retained Earnings stays.
  * Draw > retained earnings  -> Dr Retained Earnings (all of it), Dr Paid-In
    Capital (the rest) / Cr Owner's Draw.
  * Any of these would take Paid-In Capital below zero -> error, nothing posted.

Amounts are whole cents (int) from the moment they are read. A Balance Sheet amount
is accepted only as plain text like -12, -12.3 or -12.34 (blank is zero); anything
else is refused (AmountFormatError, or SubCentAmountError for more than two decimals),
never rounded or guessed. The rule, the amount parser and the amount text shown are the Lean
program formal/QboRule.lean (built as `qbo_rule`), which this script runs; the proofs are in
formal/QboSoleClose.lean. Python reads the Balance Sheet, passes the amount text to the
program and posts what it returns.

The entry is dated the first day of the new fiscal year (QuickBooks moves last
year's net income into Retained Earnings that day) and numbered CLOSE-<year>;
a second run for the same year stops instead of posting twice.

Only the Python standard library is used, plus the `qbo_rule` program. Your Intuit app keys and the saved
QuickBooks connection live in the macOS Keychain (qbo_keychain.py), kept apart for sandbox and production;
config.json holds only the environment, the redirect address and the chosen accounts.
"""
import argparse
import base64
import datetime as dt
import errno
import hashlib
import hmac
import html
import http.client
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path

import qbo_keychain

HERE = Path(__file__).resolve().parent


def data_dir():
    """Where the config and the log live: next to the script, or, for the Mac app
    (PyInstaller sets sys.frozen), in the user's Application Support folder."""
    if getattr(sys, "frozen", False):
        return Path.home() / "Library" / "Application Support" / "qbo_sole_close"
    return HERE


DATA_DIR = data_dir()
CONFIG_PATH = DATA_DIR / "config.json"
LOG_PATH = DATA_DIR / "qbo_sole_close.log"
DEFAULT_REDIRECT = "http://localhost:8080/callback"
LOCAL_HOSTS = ("localhost", "127.0.0.1")
IDLE_SECONDS = 30 * 60   # the setup page stops after this long without a request
SUPPORT_URL = "https://github.com/daguilarc/qbo_sole_close/issues"

# Intuit's OAuth discovery documents list the current sign-in, token and revocation addresses.
DISCOVERY_URL = {"sandbox": "https://developer.api.intuit.com/.well-known/openid_sandbox_configuration",
                 "production": "https://developer.api.intuit.com/.well-known/openid_configuration"}
API_BASE = {"sandbox": "https://sandbox-quickbooks.api.intuit.com",
            "production": "https://quickbooks.api.intuit.com"}
MINOR_VERSION = "75"
SCOPE = "com.intuit.quickbooks.accounting"
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
ACCOUNT_ROLES = (("owners_draw", "Owner's Draw"), ("paid_in_capital", "Paid-In Capital"))


# ---------------------------------------------------------------- closing rule
# The rule, the amount parser and the amount text are the Lean program `qbo_rule`
# (formal/QboRule.lean). Python passes it the raw Balance Sheet text and uses its answers
# unchanged: it does no arithmetic and compares no amounts.

class InsufficientCapitalError(Exception):
    pass


@dataclass(frozen=True)
class EntryLine:
    role: str      # "retained_earnings" | "paid_in_capital" | "owners_draw"
    posting: str   # "Debit" | "Credit"
    amount: int    # whole cents
    text: str      # the amount as dollars and cents, from the program


@dataclass(frozen=True)
class Amount:
    """An amount as the program read it: whole cents, the text to show, and whether
    it would need confirming as an Owner's Draw balance (a credit balance)."""
    cents: int
    text: str
    draw_needs_confirmation: bool


class BadAmountError(ValueError):
    """A Balance Sheet amount the script refuses to read; nothing is posted."""


class SubCentAmountError(BadAmountError):
    pass


class AmountFormatError(BadAmountError):
    pass


class SplitError(BadAmountError):
    """The entry can't be split across the chosen accounts and their sub-accounts; nothing is posted."""


SPLIT_PROBLEMS = {
    "shares_total": "The {label} account and its sub-accounts don't add up to QuickBooks' total of {text}.",
    "shared_account": "QuickBooks account Id {text} is part of more than one of your chosen accounts, so it "
                      "would be counted twice. Choose accounts that don't contain each other.",
}


RULE_MISSING = ("The rule program qbo_rule was not found{where}. Build it with:\n"
                "  cd formal && lake build qbo_rule\n"
                "(Lean must be installed, see https://lean-lang.org/install/), "
                "or set QBO_RULE to the path of a built qbo_rule.")
RULE_MISSING_IN_APP = ("The rule program qbo_rule is missing from this app. Download QBO Sole Close "
                       "again from https://github.com/daguilarc/qbo_sole_close/releases/latest and "
                       "replace this copy.")
RULE_STALE = ("The rule program {path} is older than formal/QboRule.lean or formal/Main.lean, so it "
              "may not run the rule those files hold. Rebuild it with:\n"
              "  cd formal && lake build qbo_rule\n"
              "(If Lake then builds nothing, because only a comment changed, the program is current: "
              "run  touch formal/.lake/build/bin/qbo_rule )")


class RuleProgramUnavailable(SystemExit):
    """The qbo_rule program is missing or stale. Reconnecting to QuickBooks cannot fix it."""


class RuleProgramError(Exception):
    """The qbo_rule program crashed, timed out, could not be started or gave an answer that is not JSON."""


def rule_program():
    """The qbo_rule program: $QBO_RULE, else the copy bundled in the Mac app, else
    formal/.lake/build/bin/qbo_rule (refused when older than the Lean files beside it)."""
    given = os.environ.get("QBO_RULE")
    if given:
        if not Path(given).is_file():
            raise RuleProgramUnavailable(RULE_MISSING.format(where=f" at QBO_RULE={given}"))
        return given
    if getattr(sys, "frozen", False):   # PyInstaller unpacks the bundled files into sys._MEIPASS
        bundled = Path(sys._MEIPASS) / "qbo_rule"
        if not bundled.is_file():
            raise RuleProgramUnavailable(RULE_MISSING_IN_APP)
        return str(bundled)
    formal = HERE / "formal"
    built = formal / ".lake" / "build" / "bin" / "qbo_rule"
    if not built.is_file():
        raise RuleProgramUnavailable(RULE_MISSING.format(where=""))
    sources = [formal / "QboRule.lean", formal / "Main.lean"]
    if any(f.stat().st_mtime > built.stat().st_mtime for f in sources if f.is_file()):
        raise RuleProgramUnavailable(RULE_STALE.format(path=built))
    return str(built)


def _refused_amount(text, kind=None):
    if kind == "sub_cent":
        return SubCentAmountError(f"Amount {text} has sub-cent precision; expected at most 2 decimal places.")
    return AmountFormatError(f"Amount {text!r} is not a plain amount like 100.00 or -100.00.")


def run_rule(*args):
    """Run qbo_rule and return its one line of JSON. A null report value is blank; any other
    value that is not text, or that no program argument can carry, raises AmountFormatError. A
    refused amount raises the matching BadAmountError, naming the text; an unusable account id
    raises ValueError; a program that fails raises RuleProgramError."""
    args = ["" if a is None else a for a in args]
    for a in args:
        if not isinstance(a, str) or "\0" in a:
            raise _refused_amount(a)
        try:
            a.encode("utf-8")
        except UnicodeEncodeError:
            raise _refused_amount(a)
    program = rule_program()
    try:
        p = subprocess.run([program, *args], capture_output=True, encoding="utf-8", timeout=30)
    except subprocess.TimeoutExpired:
        raise RuleProgramError("The rule program qbo_rule did not answer within 30 seconds.")
    except OSError as e:
        raise RuleProgramError(f"The rule program {program} could not be run: {e}")
    if p.returncode != 0:
        raise RuleProgramError(f"The rule program qbo_rule failed ({p.returncode}): {p.stderr.strip()}")
    try:
        out = json.loads(p.stdout)
    except json.JSONDecodeError:
        raise RuleProgramError(f"The rule program qbo_rule's answer was not JSON: {p.stdout[:200]!r}")
    if "error" in out:
        if out["error"] == "bad_id":
            raise ValueError(f"{out['field']}: {out['text']!r} is not a QuickBooks account Id.")
        if out["error"] in SPLIT_PROBLEMS:
            label = "Owner's Draw" if out["field"] == "draw" else "Paid-In Capital"
            raise SplitError(SPLIT_PROBLEMS[out["error"]].format(label=label, text=out["text"]))
        raise _refused_amount(out["text"], out["error"])
    return out


def amount_of(a):
    return Amount(a["cents"], a["text"], a["draw_needs_confirmation"])


def amount(text):
    """Balance Sheet amount text as the program reads it (blank or None is zero). Only -?digits,
    -?digits.d and -?digits.dd are accepted (ASCII digits only); more decimals are refused as
    sub-cent precision, anything else (a number, say) as a malformed amount. Nothing is rounded or guessed."""
    return amount_of(run_rule("amount", text))


def rule_plan(retained_earnings, owners_draw, paid_in_capital, net_income_rows=(), split=()):
    """The program's answer for the raw amount texts of the three accounts and every Net
    Income row (it adds the Net Income rows to retained earnings). With `split`, the answer
    also has the lines to post, split across each account and its sub-accounts."""
    return run_rule("plan", retained_earnings, owners_draw, paid_in_capital, *net_income_rows, *split)


def closing_lines(plan):
    """The journal-entry lines of a program answer, or None when there is nothing to post."""
    if plan["outcome"] == "nothing":
        return None
    if plan["outcome"] == "insufficient":
        draw, retained, cap = plan["draw"]["text"], plan["retained"]["text"], plan["cap"]["text"]
        raise InsufficientCapitalError(
            (f"The Owner's Draw account ({plan['drawn']['text']}) exceeds available capital "
             f"(retained earnings {retained} + paid-in capital {cap}). " if plan["has_draws"] else
             f"The loss in retained earnings ({retained}) exceeds available capital "
             f"(owner's draw {draw} + paid-in capital {cap}). ") +
            "Please check account settings and previous year-end closings. "
            "If the balances are right, the business potentially has working capital deficiencies, which a closing entry can't fix.")
    return [EntryLine(l["account"], l["side"], l["cents"], l["text"]) for l in plan["lines"]]


def plan_closing_entry(retained_earnings, owners_draw, paid_in_capital, net_income_rows=()):
    """Return the journal-entry lines, or None when there is nothing to post. The arguments
    are the raw Balance Sheet amount texts (and the text of each Net Income row)."""
    return closing_lines(rule_plan(retained_earnings, owners_draw, paid_in_capital, net_income_rows))


def load_config():
    if not CONFIG_PATH.exists():
        sys.exit("config.json not found. Copy config.example.json to config.json.")
    try:
        cfg = json.loads(CONFIG_PATH.read_text())
    except json.JSONDecodeError as e:
        sys.exit(f"config.json has a typo on line {e.lineno}: {e.msg}.\n"
                 'Each value must be wrapped in straight double quotes, like  "environment": "sandbox",\n'
                 "Open it with:  open -e config.json")
    if cfg.get("environment") not in API_BASE:
        sys.exit('config.json: "environment" must be "sandbox" or "production".')
    return cfg


def write_private(path, data):
    """Write JSON readable only by you, atomically. A symbolic link (for example
    config.json -> sandbox/config.json) stays a link; its target gets the new contents."""
    target = path.resolve()
    tmp = target.with_name(target.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(data, indent=2) + "\n")
    os.chmod(tmp, 0o600)   # a leftover .tmp could have other permissions
    os.replace(tmp, target)


def redirect_problem(uri):
    """Why a redirect address can't be used, or "" when it can."""
    u = urllib.parse.urlparse(uri)
    if u.scheme not in ("http", "https") or not u.hostname:
        return "The redirect address must start with http:// or https:// and name a host."
    try:
        u.port
    except ValueError:
        return "The redirect address has an invalid port."
    if u.path in ("", "/"):
        return "The redirect address needs a path, such as /callback."
    return ""


KEY_ACCOUNTS = ("client_id", "client_secret")
TOKEN_ACCOUNT = "tokens"


def keychain_service(env):
    return qbo_keychain.service_for(env)


def key_commands(env):
    """The two Terminal commands that add this environment's keys; each asks for its value."""
    return "\n".join(f"  security add-generic-password -U -s {keychain_service(env)} -a {name} -w"
                     for name in KEY_ACCOUNTS)


def missing_keys_message(env):
    return (f"The Intuit app keys for {env} are not in your Mac's Keychain. Add them in Terminal; each "
            "command asks for its value, so it never shows on screen or in your shell history:\n"
            + key_commands(env))


def has_keys(cfg):
    return all(qbo_keychain.read(keychain_service(cfg["environment"]), name) for name in KEY_ACCOUNTS)


def app_key(env, name):
    """One of your Intuit app's keys, read from the Keychain at the moment it is needed."""
    value = qbo_keychain.read(keychain_service(env), name)
    if not value:
        sys.exit(missing_keys_message(env))
    return value


def has_tokens(env):
    return qbo_keychain.read(keychain_service(env), TOKEN_ACCOUNT) is not None


def load_tokens(env):
    """The saved QuickBooks connection for this environment, or None."""
    text = qbo_keychain.read(keychain_service(env), TOKEN_ACCOUNT)
    return None if text is None else json.loads(text)


def applescript_text(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def ask(prompt, default="", hidden=False):
    """Ask in a native macOS dialog; the answer comes back on osascript's output, never its
    command line. None when the dialog was cancelled."""
    script = (f"text returned of (display dialog {applescript_text(prompt)} default answer "
              f'{applescript_text(default)} with title "QBO Sole Close"{" with hidden answer" if hidden else ""})')
    try:
        done = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    except FileNotFoundError:
        raise qbo_keychain.KeychainError("Keys can be entered in a dialog only on a Mac.") from None
    if done.returncode != 0:
        if "-128" in done.stderr:   # the Cancel button
            return None
        raise qbo_keychain.KeychainError(f"The key dialog failed (osascript exit {done.returncode}).")
    return done.stdout.removesuffix("\n")


def choose_environment(prompt, current):
    """Ask sandbox or production with two buttons; None when cancelled."""
    script = (f"button returned of (display dialog {applescript_text(prompt)} with title \"QBO Sole Close\" "
              f'buttons {{"Cancel", "production", "sandbox"}} default button {applescript_text(current)} '
              'cancel button "Cancel")')
    try:
        done = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    except FileNotFoundError:
        raise qbo_keychain.KeychainError("Keys can be entered in a dialog only on a Mac.") from None
    if done.returncode != 0:
        if "-128" in done.stderr:
            return None
        raise qbo_keychain.KeychainError(f"The key dialog failed (osascript exit {done.returncode}).")
    return done.stdout.strip()


def enter_keys(cfg, ask=ask, choose=choose_environment):
    """Run the key dialog (`ask_and_save_keys`); a Keychain that refuses a read or write is
    reported, not raised, so the Mac app and the setup page keep running."""
    try:
        return ask_and_save_keys(cfg, ask, choose)
    except qbo_keychain.KeychainError as e:
        log_error(str(e))
        return f"{e} Open the app keys again to check what was saved."


def ask_and_save_keys(cfg, ask, choose):
    """Ask in native dialogs which environment (sandbox or production), for production its HTTPS
    redirect address, then that environment's app keys. The keys go to the Keychain; the
    environment and redirect address go to config.json. Nothing is saved until every answer is
    in and valid. Returns what to tell the user. A blank secret keeps the saved one; new keys
    end the old connection, which belongs to the old app."""
    env = choose("Which Intuit app are these keys for?", cfg["environment"])
    if env is None:
        return "No keys were changed."
    if env not in API_BASE:
        return "Choose sandbox or production. Nothing was saved."
    try:
        saved_cfg = json.loads(CONFIG_PATH.read_text())
    except (OSError, json.JSONDecodeError):
        saved_cfg = {}
    redirect = saved_cfg.get("redirect_uri") or cfg.get("redirect_uri") or DEFAULT_REDIRECT
    if env == "production":
        redirect = ask("The HTTPS redirect address registered on your production Intuit app "
                       "(a tunnel such as ngrok; it must end in the same path, /callback by default):",
                       default=redirect if redirect.startswith("https://") else "https://")
        if redirect is None:
            return "No keys were changed."
        redirect = redirect.strip()
        problem = redirect_problem(redirect) or ("" if redirect.startswith("https://")
                                                 else "A production redirect address must start with https://.")
        if problem:
            return f"{problem} Nothing was saved."
    elif urllib.parse.urlparse(redirect).hostname not in LOCAL_HOSTS:   # a production tunnel address
        redirect = DEFAULT_REDIRECT
    svc = keychain_service(env)
    old = {name: qbo_keychain.read(svc, name) or "" for name in KEY_ACCOUNTS}
    cid = ask(f"Client ID of your Intuit app ({env} keys, from developer.intuit.com):")   # no pre-fill: it would show in `ps`
    if cid is None:
        return "No keys were changed."
    secret = ask(f"Client secret of the same app ({env})." + (" Leave blank to keep the saved one." if old["client_secret"] else ""),
                 hidden=True)
    if secret is None:
        return "No keys were changed."
    new = {"client_id": cid.strip(), "client_secret": secret.strip() or old["client_secret"]}
    if not all(new.values()):
        return "Both the client ID and the client secret are needed. Nothing was saved."
    for name in KEY_ACCOUNTS:
        problem = new[name] != old[name] and qbo_keychain.value_problem(svc, name, new[name])
        if problem:
            return f"The {name.replace('_', ' ')}: {problem} Nothing was saved."
    if (env, redirect) != (saved_cfg.get("environment"), saved_cfg.get("redirect_uri")):
        write_private(CONFIG_PATH, {**saved_cfg, "environment": env, "redirect_uri": redirect})
    if new == old:
        return f"Saved the {env} choice; these keys were already in the Keychain."
    for name in KEY_ACCOUNTS:
        qbo_keychain.write(svc, name, new[name])
    qbo_keychain.delete(svc, TOKEN_ACCOUNT)   # a connection made with other keys must not reach this app's company
    return f"Keys saved in your Mac's Keychain ({env}). Connect to QuickBooks next."


def setup_config():
    """The setup page's config and a problem to show (or ""): the saved config.json,
    or a starting one (sandbox, the default redirect address)."""
    cfg = {"environment": "sandbox", "redirect_uri": DEFAULT_REDIRECT}
    if not CONFIG_PATH.exists():
        return cfg, ""
    try:
        cfg.update(json.loads(CONFIG_PATH.read_text()))
    except (json.JSONDecodeError, OSError) as e:
        return cfg, f"config.json could not be read ({e})."
    if cfg.get("environment") not in API_BASE:
        cfg["environment"] = "sandbox"
        return cfg, 'The saved environment was not "sandbox" or "production"; check config.json.'
    problem = redirect_problem(cfg.get("redirect_uri", ""))
    if problem:
        cfg["redirect_uri"] = DEFAULT_REDIRECT
        return cfg, f"{problem} The setup page uses {DEFAULT_REDIRECT} until you change it."
    return cfg, ""


def log_error(message):
    """Append an error to qbo_sole_close.log (created private to you) for troubleshooting."""
    fd = os.open(LOG_PATH, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a") as log:
        log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {message}\n")


def intuit_tid(e):
    """Intuit's transaction ID for a failed response, which its support team asks for."""
    tid = e.headers.get("intuit_tid") if e.headers else None
    return f" (intuit_tid {tid})" if tid else ""


# Every way Python reports a connection that failed, timed out or was cut off mid-answer.
CONNECTION_ERRORS = (OSError, http.client.HTTPException)


def unreachable(e):
    """The message for a network failure reaching Intuit."""
    reason = getattr(e, "reason", None) or str(e) or type(e).__name__
    hint = ("\nThis Python has no root certificates. Run it with /usr/bin/python3, "
            "or run 'Install Certificates.command' in your Python folder."
            if "CERTIFICATE_VERIFY_FAILED" in str(reason) else "")
    return f"Could not reach Intuit ({reason}).{hint}"


_discovered = {}


def endpoints(cfg):
    """Intuit's discovery document for this environment, fetched once per run."""
    env = cfg["environment"]
    if env not in _discovered:
        try:
            with urllib.request.urlopen(DISCOVERY_URL[env], timeout=30) as resp:
                _discovered[env] = json.load(resp)
        except CONNECTION_ERRORS as e:
            sys.exit(unreachable(e))
    return _discovered[env]


def token_request(cfg, form):
    """POST to Intuit's token endpoint (authorization_code or refresh_token grant)."""
    env = cfg["environment"]
    basic = base64.b64encode(f"{app_key(env, 'client_id')}:{app_key(env, 'client_secret')}".encode()).decode()
    req = urllib.request.Request(
        endpoints(cfg)["token_endpoint"], data=urllib.parse.urlencode(form).encode(), method="POST",
        headers={"Authorization": f"Basic {basic}", "Accept": "application/json",
                 "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"Token request failed ({e.code}){intuit_tid(e)}: {e.read().decode()}\n"
                 "If the connection expired, run:  python3 qbo_sole_close.py setup")
    except CONNECTION_ERRORS as e:
        sys.exit(unreachable(e))


def save_tokens(env, tok, realm_id):
    """Save the connection in this environment's Keychain item; returns what was saved."""
    saved = {
        "realm_id": realm_id,
        "access_token": tok["access_token"],
        "refresh_token": tok["refresh_token"],
        "access_expires_at": time.time() + int(tok.get("expires_in", 3600)) - 60,
        "refresh_expires_in": tok.get("x_refresh_token_expires_in"),
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    qbo_keychain.write(keychain_service(env), TOKEN_ACCOUNT,
                       json.dumps(saved, sort_keys=True, separators=(",", ":")))
    return saved


class QBO:
    def __init__(self):
        self.cfg = load_config()
        env = self.cfg["environment"]
        if not has_keys(self.cfg):
            sys.exit(missing_keys_message(env))
        self.tokens = load_tokens(env)
        if self.tokens is None:
            sys.exit("Not connected yet. Run:  python3 qbo_sole_close.py setup")
        self.base = f"{API_BASE[env]}/v3/company/{self.tokens['realm_id']}"

    def refresh(self):
        """New access token. Intuit rotates the refresh token, so the new one is always saved."""
        tok = token_request(self.cfg, {"grant_type": "refresh_token",
                                       "refresh_token": self.tokens["refresh_token"]})
        self.tokens = save_tokens(self.cfg["environment"], tok, self.tokens["realm_id"])

    def request(self, method, path, params=None, body=None):
        if time.time() >= self.tokens.get("access_expires_at", 0):
            self.refresh()
        url = f"{self.base}/{path}?{urllib.parse.urlencode({**(params or {}), 'minorversion': MINOR_VERSION})}"
        for attempt in (1, 2):
            req = urllib.request.Request(
                url, method=method, data=json.dumps(body).encode() if body is not None else None,
                headers={"Authorization": f"Bearer {self.tokens['access_token']}",
                         "Accept": "application/json", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    return json.load(resp)
            except urllib.error.HTTPError as e:
                if e.code == 401 and attempt == 1:
                    self.refresh()
                    continue
                sys.exit(f"QuickBooks API error {e.code} on {method} {path}{intuit_tid(e)}: {e.read().decode()}")
            except CONNECTION_ERRORS as e:
                sys.exit(unreachable(e) + (
                    "\nThe connection failed while posting, so the entry may have been posted. Check QuickBooks, "
                    "or run the close again: it looks for the entry first and won't post it twice."
                    if method == "POST" else ""))

    def query(self, sql):
        return self.request("GET", "query", {"query": sql}).get("QueryResponse", {})


# ---------------------------------------------------------------- reading the books

def last_closed_fiscal_year(fy_start_month, today):
    """Return (fiscal year end date, first day of the next fiscal year)."""
    start = dt.date(today.year, fy_start_month, 1)
    if start > today:
        start = dt.date(today.year - 1, fy_start_month, 1)
    return start - dt.timedelta(days=1), start


def report_rows(rows):
    """Yield (name, account id or None, amount) for every account and data row, at any nesting
    depth. An account with sub-accounts is a section; its amount is the section's summary,
    QuickBooks' own total of the account and its sub-accounts. A section whose header has no
    id ("Equity") is only a heading."""
    for row in rows.get("Row", []):
        header = row.get("Header", {}).get("ColData", [])
        if "ColData" in row:
            cols = row["ColData"]
            # A row with no amount column (e.g. Net Income in a year with no activity) is zero.
            amount = cols[-1].get("value", "") if len(cols) > 1 else ""
            yield cols[0].get("value", ""), cols[0].get("id"), amount
        elif header and header[0].get("id"):
            total = row.get("Summary", {}).get("ColData", [])
            # A blank would be read as zero, so a missing total becomes text the program refuses.
            amount = (total[-1].get("value") if len(total) > 1 else None) or "(no total in the report)"
            yield header[0].get("value", ""), header[0]["id"], amount
        if "Rows" in row:
            yield from report_rows(row["Rows"])


def account_shares(rows, account_id):
    """[(id, name, own balance text)] for an account with sub-accounts and everything under it,
    the account first, or [] when the report has no such section. The account's own balance is
    in the section's header; the program checks that the shares add up to QuickBooks' total."""
    for row in rows.get("Row", []):
        header = row.get("Header", {}).get("ColData", [])
        if header and header[0].get("id") == account_id:
            return list(own_balances(row))
        found = account_shares(row.get("Rows", {}), account_id)
        if found:
            return found
    return []


def own_balances(row):
    """Yield (id, name, own balance text) for a report row and every account under it."""
    cols = row.get("ColData") or row.get("Header", {}).get("ColData", [])
    if cols:
        yield cols[0].get("id"), cols[0].get("value", ""), cols[-1].get("value", "") if len(cols) > 1 else ""
    for child in row.get("Rows", {}).get("Row", []):
        yield from own_balances(child)


def balance_text(rows, account):
    """Balance Sheet amount text for an account; accounts with no balance are omitted from the report."""
    for name, acct_id, text in rows:
        if acct_id == account["Id"] or (acct_id is None and name == account["Name"]):
            return text
    return ""


def balance(rows, account):
    """The program's reading of an account's Balance Sheet amount."""
    return amount(balance_text(rows, account))


@dataclass
class Books:
    company: dict
    fy_end: dt.date
    entry_date: dt.date
    rows: list
    equity: list     # active equity accounts
    re_acct: dict
    report: dict = field(default_factory=dict)   # the Balance Sheet's rows as QuickBooks sent them


def read_books(qbo):
    company = qbo.query("select * from CompanyInfo")["CompanyInfo"][0]
    fy_month = MONTHS.index(company.get("FiscalYearStartMonth", "January")) + 1
    fy_end, entry_date = last_closed_fiscal_year(fy_month, dt.date.today())
    report = qbo.request("GET", "reports/BalanceSheet",
                         {"start_date": fy_end.isoformat(), "end_date": fy_end.isoformat()})
    equity = qbo.query("select * from Account where AccountType = 'Equity' maxresults 1000").get("Account", [])
    equity = [a for a in equity if a.get("Active", True)]
    re_accts = [a for a in equity if a.get("AccountSubType") == "RetainedEarnings"]
    if len(re_accts) != 1:
        sys.exit(f"Expected one Retained Earnings account, found {len(re_accts)}.")
    tree = report.get("Rows", {})
    return Books(company, fy_end, entry_date, list(report_rows(tree)), equity, re_accts[0], tree)


def chosen_account(books, cfg, role, label):
    acct_id = cfg.get(f"{role}_account_id")
    match = [a for a in books.equity if a["Id"] == acct_id]
    if not match:
        sys.exit(f"The {label} account isn't set, or no longer exists as an active equity account.\n"
                 "Run:  python3 qbo_sole_close.py setup")
    return match[0]


def accept(draw_id, capital_id, equity_ids, re_id, draw_balance, confirmed):
    """Verdict on a setup-page selection, from the program (`accept` in formal/QboRule.lean,
    which Lean proves meets `AcceptSpec`). Judgments (ruled by the owner, 2026-11-15): the two
    accounts are separate equity accounts other than Retained Earnings; a positive Owner's
    Draw balance, unusual for a draw account, is confirmed so a wrong pick is caught.
    `draw_balance` is the Balance Sheet amount text ("" for none). A chosen id that is not an
    account id (a hand-edited form) is not an equity account, as when Python compared the text."""
    return run_rule("accept", draw_id or "", capital_id or "", re_id, draw_balance,
                    "true" if confirmed else "false", *equity_ids)["verdict"]


PROBLEM_MESSAGES = {
    "missing": "Choose both accounts.",
    "same": "Owner's Draw and Paid-In Capital must be two different accounts.",
    "retained_earnings": "Retained Earnings can't be used for either account.",
    "not_equity": "Both accounts must be active equity accounts.",
    "unconfirmed_positive_draw": "This Owner's Draw account has a credit balance. Tick the box to "
                                 "confirm it really is your Owner's Draw account.",
}


# ---------------------------------------------------------------- setup page

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>qbo_sole_close setup</title>
<style>body{{font:16px system-ui;max-width:720px;margin:2em auto;padding:0 16px}}
label{{display:block;margin:1em 0 .3em;font-weight:600}}select{{font-size:16px;width:100%}}
pre{{background:#f4f4f4;padding:1em;overflow-x:auto}}.err{{color:#b00020}}.ok{{color:#0a6b2d}}
button{{font-size:16px;margin:1em .5em 0 0}}</style></head><body>
<h1>Owner's Draw close: setup</h1>{body}
<p style="margin-top:3em;color:#666">Need help? <a href="https://github.com/daguilarc/qbo_sole_close/issues">Open an issue on GitHub</a>.
Errors are saved in qbo_sole_close.log in the script's folder, or in ~/Library/Application Support/qbo_sole_close/ for the Mac app.</p></body></html>"""


def esc(text):
    return html.escape(str(text), quote=True)


def account_label(a):
    return a.get("FullyQualifiedName", a["Name"])


def connect_url(cfg, state):
    return endpoints(cfg)["authorization_endpoint"] + "?" + urllib.parse.urlencode({
        "client_id": app_key(cfg["environment"], "client_id"), "response_type": "code", "scope": SCOPE,
        "redirect_uri": cfg["redirect_uri"], "state": state})


def local_port(cfg):
    """The port the setup page listens on, always on this Mac. A localhost redirect address
    names it; a public one (a tunnel such as ngrok, which production needs) forwards to
    `local_port` in config.json, 8080 unless set."""
    redirect = urllib.parse.urlparse(cfg["redirect_uri"])
    if redirect.hostname in LOCAL_HOSTS:
        return 80 if redirect.port is None else redirect.port
    return int(cfg.get("local_port", 8080))


class SetupServer(ThreadingHTTPServer):
    """Serves the setup page. `new_qbo`, `read` and `ask_keys` are swappable for tests."""
    def __init__(self, cfg, new_qbo=None, read=None, problem="", ask_keys=None):
        redirect = urllib.parse.urlparse(cfg["redirect_uri"])
        port = local_port(cfg)
        self.cfg, self.callback_path, self.problem = cfg, redirect.path, problem
        # The page and its forms answer only to the local address. Through a tunnel, the
        # public address reaches the QuickBooks callback and nothing else.
        self.expected_host = redirect.netloc if redirect.hostname in LOCAL_HOSTS else f"localhost:{port}"
        self.public_host = redirect.netloc
        self.form_token, self.state = secrets.token_urlsafe(24), secrets.token_urlsafe(16)
        self.new_qbo, self.read = new_qbo or QBO, read or read_books
        self.ask_keys = ask_keys or self.enter_and_reload
        self.post_lock = threading.Lock()   # one post at a time: never two CLOSE entries
        self.done, self.last_seen = False, time.time()
        self.daemon_threads = True
        super().__init__(("localhost", port), SetupHandler)


    def enter_and_reload(self):
        """Run the key dialog, then take up the environment and redirect address it saved."""
        told = enter_keys(self.cfg)
        cfg, _ = setup_config()
        redirect = urllib.parse.urlparse(cfg["redirect_uri"])
        if local_port(cfg) != self.server_address[1] or redirect.path != self.callback_path:
            return told + " Close and reopen QBO Sole Close for the new redirect address to take effect."
        self.cfg, self.public_host = cfg, redirect.netloc
        return told


class SetupHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_page(self, body, status=200):
        data = PAGE.format(body=body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def host_ok(self, callback=False):
        self.server.last_seen = time.time()
        host = self.headers.get("Host")
        if host == self.server.expected_host or (callback and host == self.server.public_host):
            return True
        self.send_page("<p class=err>Forbidden.</p>", 403)
        return False

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if not self.host_ok(callback=(url.path == self.server.callback_path)):
            return
        if url.path == self.server.callback_path:
            return self.callback(dict(urllib.parse.parse_qsl(url.query)))
        if url.path == "/ping":   # lets a second launch of the app find this page without QuickBooks calls
            return self.send_page("<p>Running.</p>")
        if url.path != "/":
            return self.send_page("<p>Not found.</p>", 404)
        self.send_page(self.render())

    def do_POST(self):
        if not self.host_ok():
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            form = dict(urllib.parse.parse_qsl(self.rfile.read(length).decode("utf-8")))
        except (ValueError, UnicodeDecodeError):
            return self.send_page("<p class=err>Bad request.</p>", 400)
        if not hmac.compare_digest(form.get("form_token", "").encode(), self.server.form_token.encode()):
            return self.send_page("<p class=err>Forbidden.</p>", 403)
        path = urllib.parse.urlparse(self.path).path
        if path == "/done":
            self.server.done = True
            return self.send_page("<p>Setup closed. You can close this tab.</p>")
        if path in ("/preview", "/save"):
            return self.send_page(self.render(form, save=(path == "/save")))
        if path == "/change-keys":   # asks in a Mac dialog; no key ever passes through this page
            try:
                told = self.server.ask_keys()
            except qbo_keychain.KeychainError as e:
                log_error(str(e))
                told = str(e)
            return self.send_page(f"<p>{esc(told)}</p>" + self.render())
        if path == "/post":
            return self.send_page(self.post_close(form))
        self.send_page("<p>Not found.</p>", 404)

    def callback(self, q):
        """Intuit's sign-in return. It may arrive through a public tunnel, so its pages never
        carry the sign-in link or form token, and every attempt retires the state value."""
        expected, self.server.state = self.server.state, secrets.token_urlsafe(16)
        back = (f'<p><a href="http://{esc(self.server.expected_host)}/">Return to the setup page</a> '
                "on this Mac to connect again.</p>")
        if not hmac.compare_digest(q.get("state", "").encode(), expected.encode()):
            log_error("Setup page: state mismatch on the QuickBooks callback (possible CSRF); asked to connect again.")
            return self.send_page("<p class=err>State mismatch. Please connect again.</p>" + back)
        if "code" not in q or "realmId" not in q:
            log_error(f"Setup page: authorization failed: {q.get('error', 'no code returned')}")
            return self.send_page(f"<p class=err>Authorization failed: {esc(q.get('error', 'no code returned'))}</p>"
                                  + back)
        try:
            tok = token_request(self.server.cfg, {"grant_type": "authorization_code", "code": q["code"],
                                                  "redirect_uri": self.server.cfg["redirect_uri"]})
            save_tokens(self.server.cfg["environment"], tok, q["realmId"])
        except SystemExit as e:
            log_error(e.code)
            return self.send_page(f"<p class=err>{esc(e.code)}</p>" + back)
        except qbo_keychain.KeychainError as e:
            log_error(str(e))
            return self.send_page(f"<p class=err>{esc(e)}</p>" + back)
        self.send_response(303)
        self.send_header("Location", f"http://{self.server.expected_host}/")   # back to the local page
        self.end_headers()

    def connect_html(self, again=False):
        word = "Reconnect" if again else "Connect"
        return (f'<p><a href="{esc(connect_url(self.server.cfg, self.server.state))}">'
                f"<button type=button>{word} to QuickBooks</button></a></p>")

    def keys_button(self, label="Change app keys"):
        return (f'<form method=post action="/change-keys">{self.token_input()}'
                f"<button>{label}</button></form>")

    def token_input(self):
        return f'<input type=hidden name=form_token value="{esc(self.server.form_token)}">'

    def render(self, form=None, save=False):
        note = f"<p class=err>{esc(self.server.problem)}</p>" if self.server.problem else ""
        self.server.problem = ""
        env = self.server.cfg["environment"]
        try:
            keys = has_keys(self.server.cfg)
            connected = keys and has_tokens(env)
        except qbo_keychain.KeychainError as e:
            log_error(f"{type(e).__name__}: {e}")
            return note + f"<p class=err>{esc(e)}</p>" + self.keys_button()
        if not keys:
            return (note + f"<p>No Intuit app keys are saved for {esc(env)} yet. Click the button to enter "
                    "them in a Mac dialog, or add them in Terminal (each command asks for its value, so it "
                    f"never shows on screen or in your shell history):</p><pre>{esc(key_commands(env))}</pre>"
                    + self.keys_button("Enter app keys"))
        if not connected:
            return note + "<p>Not connected to QuickBooks yet.</p>" + self.connect_html() + self.keys_button()
        try:
            qbo = self.server.new_qbo()
            books = self.server.read(qbo)
            page = self.render_form(qbo, books, form, save)
            if form is None or save:   # after a Preview of unsaved choices, show no Post button
                page += self.render_close(qbo, books)
            return note + page + self.keys_button()
        except RuleProgramUnavailable as e:   # reconnecting would not bring the program back
            log_error(e.code)
            return note + f"<p class=err>{esc(e.code)}</p>" + self.keys_button()
        except SystemExit as e:
            log_error(e.code)
            return note + f"<p class=err>{esc(e.code)}</p>" + self.connect_html(again=True) + self.keys_button()
        except BadAmountError as e:   # bad data in the report; reconnecting would not help
            log_error(str(e))
            return note + f"<p class=err>{esc(e)} Nothing was posted.</p>" + self.keys_button()
        except Exception as e:  # e.g. a damaged saved connection; keep the page up and offer Reconnect
            log_error(f"{type(e).__name__}: {e}")
            return (note + f"<p class=err>{esc(type(e).__name__)}: {esc(e)}</p>"
                    + self.connect_html(again=True) + self.keys_button())

    def saved_pair(self, books):
        cfg = json.loads(CONFIG_PATH.read_text())
        return saved_account(books, cfg, "owners_draw"), saved_account(books, cfg, "paid_in_capital")

    def render_close(self, qbo, books):
        """The year's entry for the saved accounts, with a Post button when there is one to post."""
        head = "<h2>Close the year</h2>"
        draw, capital = self.saved_pair(books)
        if not draw or not capital:
            return head + "<p>Choose and save your two accounts above before posting.</p>"
        verdict = accept(draw["Id"], capital["Id"], [a["Id"] for a in books.equity], books.re_acct["Id"],
                         balance_text(books.rows, draw), True)
        if verdict != "ok":
            return head + f"<p class=err>{esc(PROBLEM_MESSAGES[verdict])}</p>"
        try:
            s = close_summary(qbo, books, draw, capital)
        except SplitError as e:   # keep the menus above, so other accounts can be chosen
            log_error(str(e))
            return head + f"<p class=err>{esc(e)} Nothing was posted.</p>"
        text = summary_text(s) + ([f"ERROR: {s.message}"] if s.status == "insufficient" else [])
        page = head + "<pre>" + esc("\n".join(text)) + "</pre>"
        if s.status != "planned":
            return page
        box = ""
        if balance(books.rows, draw).draw_needs_confirmation:
            box = (f'<p><label><input type=checkbox name=confirm_positive_draw value="{esc(draw["Id"])}"> '
                   f"{esc(account_label(draw))} has a credit balance; tick to confirm it is your Owner's Draw "
                   "account.</label></p>")
        return (page + f'<form method=post action="/post">{self.token_input()}{box}'
                f'<p><label><input type=checkbox name=post_confirm value="{entry_digest(s)}"> '
                f"I checked this entry. Post {esc(s.doc_number)} to QuickBooks.</label></p>"
                "<button>Post close</button></form>"
                f"<p>To reverse a posted entry, delete {esc(s.doc_number)} in QuickBooks.</p>")

    def post_close(self, form):
        """Post the year's entry, once, only for the exact entry the user ticked."""
        with self.server.post_lock:
            try:
                qbo = self.server.new_qbo()
                books = self.server.read(qbo)
                draw, capital = self.saved_pair(books)
                if not draw or not capital:
                    msg = "<p class=err>Choose and save your two accounts above before posting.</p>"
                else:
                    confirmed = form.get("confirm_positive_draw") == draw["Id"]
                    verdict = accept(draw["Id"], capital["Id"], [a["Id"] for a in books.equity],
                                     books.re_acct["Id"], balance_text(books.rows, draw), confirmed)
                    s = close_summary(qbo, books, draw, capital) if verdict == "ok" else None
                    if s is None:
                        msg = f"<p class=err>{esc(PROBLEM_MESSAGES[verdict])}</p>"
                    elif s.status != "planned":
                        msg = "<p class=err>Nothing posted.</p>"
                    elif not form.get("post_confirm"):
                        msg = "<p class=err>Tick the box to confirm you checked the entry.</p>"
                    elif form["post_confirm"] != entry_digest(s):
                        msg = "<p class=err>The books changed since you checked the entry. Check it again below.</p>"
                    else:
                        created = post_entry(qbo, s)
                        msg = f"<p class=ok>Posted journal entry {esc(s.doc_number)} (Id {esc(created['Id'])}).</p>"
            except SystemExit as e:
                log_error(e.code)
                msg = f"<p class=err>{esc(e.code)}</p>"
            except Exception as e:
                log_error(f"{type(e).__name__}: {e}")
                msg = f"<p class=err>{esc(type(e).__name__)}: {esc(e)}</p>"
        return msg + self.render()

    def render_form(self, qbo, books, form, save):
        choices = [a for a in books.equity if a["Id"] != books.re_acct["Id"]]
        head = (f"<p>Company: <b>{esc(books.company.get('CompanyName'))}</b> · balances at fiscal year end "
                f"{books.fy_end}</p>")
        if len(choices) < 2:
            return head + ("<p class=err>This company needs at least two equity accounts besides Retained "
                           "Earnings (Owner's Draw and Paid-In Capital). Create them in QuickBooks, then "
                           "reload this page.</p>") + self.connect_html(again=True)
        cfg = json.loads(CONFIG_PATH.read_text())
        if form is None:
            current = {role: cfg.get(f"{role}_account_id") for role, _ in ACCOUNT_ROLES}
        else:
            current = {role: form.get(role, "") for role, _ in ACCOUNT_ROLES}
        # The box confirms one specific account: its value is that account's Id.
        confirmed = form is not None and form.get("confirm_positive_draw") == current["owners_draw"]
        by_id = {a["Id"]: a for a in choices}
        msg = ""
        if form is not None:
            draw = by_id.get(current["owners_draw"])
            verdict = accept(current["owners_draw"] or None, current["paid_in_capital"] or None,
                             [a["Id"] for a in books.equity], books.re_acct["Id"],
                             balance_text(books.rows, draw) if draw else "", confirmed)
            problem = PROBLEM_MESSAGES.get(verdict, "")
            if verdict == "ok":
                capital = by_id[current["paid_in_capital"]]
                try:
                    s = close_summary(qbo, books, draw, capital)
                except SplitError as e:
                    log_error(str(e))
                    problem = f"{e} Nothing was saved or posted."
            if problem:
                msg = f"<p class=err>{esc(problem)}</p>"
            else:
                text = summary_text(s) + ([f"ERROR: {s.message}"] if s.status == "insufficient" else [])
                msg = "<pre>" + esc("\n".join(text)) + "</pre>"
                if save:
                    for role, acct in (("owners_draw", draw), ("paid_in_capital", capital)):
                        cfg[f"{role}_account_id"] = acct["Id"]
                        cfg[f"{role}_account_name"] = account_label(acct)
                    write_private(CONFIG_PATH, cfg)
                    msg = "<p class=ok>Saved.</p>" + msg
        menus = ""
        for role, label in ACCOUNT_ROLES:
            opts = '<option value="">Choose…</option>' + "".join(
                f'<option value="{esc(a["Id"])}"{" selected" if a["Id"] == current[role] else ""}>'
                f"{esc(account_label(a))} ({balance(books.rows, a).text})</option>" for a in choices)
            menus += f'<label for="{role}">{label}</label><select id="{role}" name="{role}">{opts}</select>'
        draw = by_id.get(current["owners_draw"])
        box = ""
        if draw and balance(books.rows, draw).draw_needs_confirmation:
            box = (f'<p><label><input type=checkbox name=confirm_positive_draw value="{esc(draw["Id"])}"'
                   f'{" checked" if confirmed else ""}> '
                   f"{esc(account_label(draw))} has a credit balance of {balance(books.rows, draw).text}. The close "
                   "will reclassify it to Paid-In Capital. Tick to confirm this is your Owner's Draw account."
                   "</label></p>")
        token = f'<input type=hidden name=form_token value="{esc(self.server.form_token)}">'
        return (head + msg + f'<form method=post action="/preview">{token}{menus}{box}'
                "<button>Preview</button><button formaction=/save>Save</button></form>"
                f'<form method=post action="/done">{token}<button>Done</button></form>'
                + self.connect_html(again=True))


def setup(cfg, problem=""):
    try:
        server = SetupServer(cfg, problem=problem)
    except OSError as e:
        port = local_port(cfg)
        if e.errno == errno.EADDRINUSE:
            sys.exit(f"Port {port} is in use; close the other program or change redirect_uri.")
        sys.exit(f"Could not start the setup page on localhost:{port}: {e}")
    url = f"http://{server.expected_host}/"
    print(f"Setup page: {url}  (press Ctrl+C or click Done to stop)")
    webbrowser.open(url)
    server.timeout = 60   # wake up each minute to check for idleness
    try:
        while not server.done and time.time() - server.last_seen < IDLE_SECONDS:
            server.handle_request()
    except KeyboardInterrupt:
        pass
    server.server_close()


# ---------------------------------------------------------------- commands

@dataclass
class CloseSummary:
    company: str
    fy_end: dt.date
    entry_date: dt.date
    doc_number: str
    net_income: str         # amount text
    balances: list          # (label, amount text) for Retained Earnings, Owner's Draw, Paid-In Capital
    status: str             # "nothing", "insufficient", "already_posted" or "planned"
    message: str = ""       # error text when insufficient
    existing_id: str = ""   # Id of the CLOSE-<year> entry when already posted
    lines: list = None      # [(posting, account name, amount text, account Id)] when planned or already posted


def close_summary(qbo, books, draw_acct, capital_acct):
    """Everything the close would do, without posting. Used by Terminal and the setup page."""
    re_acct = books.re_acct
    doc_number = f"CLOSE-{books.fy_end.year}"
    # On the fiscal-year-end Balance Sheet the year's profit is still on its own
    # "Net Income" line; QuickBooks adds it to Retained Earnings the next day.
    net_income_rows = [a for n, i, a in books.rows if i is None and n == "Net Income"]
    names, split = {re_acct["Id"]: re_acct["Name"]}, ["re", re_acct["Id"]]
    for word, acct in (("draw", draw_acct), ("cap", capital_acct)):
        shares = (account_shares(books.report, acct["Id"])
                  or [(acct["Id"], acct["Name"], balance_text(books.rows, acct))])
        split.append(word)
        for acct_id, name, text in shares:
            if not acct_id:
                raise SplitError(f"QuickBooks' report has a line under {acct['Name']} ({name or 'unnamed'}) "
                                 "with no account Id, so its share can't be posted.")
            names[acct_id] = acct["Name"] if acct_id == acct["Id"] else f"{acct['Name']}: {name}"
            split += [acct_id, text]
    plan = rule_plan(balance_text(books.rows, re_acct), balance_text(books.rows, draw_acct),
                     balance_text(books.rows, capital_acct), net_income_rows, split)
    s = CloseSummary(books.company.get("CompanyName"), books.fy_end, books.entry_date, doc_number,
                     plan["net_income"]["text"],
                     [(f"Retained Earnings (incl. {plan['net_income']['text']} net income)", plan["retained"]["text"]),
                      (draw_acct["Name"], plan["draw"]["text"]), (capital_acct["Name"], plan["cap"]["text"])],
                     "nothing")
    try:
        lines = closing_lines(plan)
    except InsufficientCapitalError as e:
        s.status, s.message = "insufficient", str(e)
        return s
    if lines is None:
        return s
    s.lines = [(l["side"], names[l["id"]], l["text"], l["id"]) for l in plan["allocated"]]
    existing = qbo.query(f"select * from JournalEntry where DocNumber = '{doc_number}'").get("JournalEntry", [])
    if existing:
        s.status, s.existing_id = "already_posted", existing[0]["Id"]
    else:
        s.status = "planned"
    return s


def summary_text(s):
    """The lines Terminal prints for a summary (also shown on the setup page)."""
    out = [f"Company: {s.company}  |  closing fiscal year ending {s.fy_end}"]
    out += [f"  {label}: {text}" for label, text in s.balances]
    if s.status == "nothing":
        out.append("Nothing to close (there are no owner's draws, and retained earnings is not negative).")
    if s.lines:
        out.append(f"Planned journal entry {s.doc_number} dated {s.entry_date}:")
        out += [f"  {posting:6}  {name:<35} {text:>14}" for posting, name, text, _ in s.lines]
    if s.status == "already_posted":
        out.append(f"Journal entry {s.doc_number} already exists (Id {s.existing_id}); not posting again.")
    return out


def run_close(qbo, books, post):
    draw_acct = chosen_account(books, qbo.cfg, "owners_draw", "Owner's Draw")
    capital_acct = chosen_account(books, qbo.cfg, "paid_in_capital", "Paid-In Capital")
    # The setup page checks the saved choices when it saves them; config.json can be edited by
    # hand afterwards. The ticks the page asked for were given when it saved.
    verdict = accept(draw_acct["Id"], capital_acct["Id"], [a["Id"] for a in books.equity],
                     books.re_acct["Id"], balance_text(books.rows, draw_acct), True)
    if verdict != "ok":
        sys.exit(f"The saved accounts can't be used: {PROBLEM_MESSAGES[verdict]}\n"
                 "Run:  python3 qbo_sole_close.py setup")
    s = close_summary(qbo, books, draw_acct, capital_acct)
    print("\n" + "\n".join(summary_text(s)))
    if s.status == "insufficient":
        sys.exit(f"ERROR: {s.message}")
    if s.status != "planned":
        return
    if not post:
        print("Dry run: nothing posted.")
        return
    created = post_entry(qbo, s)
    print(f"Posted journal entry {s.doc_number} (Id {created['Id']}).")


def post_entry(qbo, s):
    """Post the planned closing entry in summary `s`; returns QuickBooks' JournalEntry."""
    return qbo.request("POST", "journalentry", body={
        "TxnDate": s.entry_date.isoformat(),
        "DocNumber": s.doc_number,
        "PrivateNote": f"Automated year-end equity close for fiscal year ending {s.fy_end}.",
        "Line": [{
            "Amount": float(text),
            "DetailType": "JournalEntryLineDetail",
            "Description": f"Year-end equity close for fiscal year ending {s.fy_end}",
            "JournalEntryLineDetail": {"PostingType": posting,
                                       "AccountRef": {"value": acct_id}},
        } for posting, _, text, acct_id in s.lines],
    })["JournalEntry"]


def entry_digest(s):
    """A short fingerprint of exactly what a summary would post, so a confirmation
    tick only counts for the entry the user saw."""
    seen = [s.doc_number, str(s.entry_date), [list(line) for line in s.lines], list(s.balances)]
    return hashlib.sha256(json.dumps(seen).encode()).hexdigest()[:16]


def saved_account(books, cfg, role):
    """The saved account for `role` if it is still an active equity account, else None."""
    return next((a for a in books.equity if a["Id"] == cfg.get(f"{role}_account_id")), None)


def main():
    """Run one command. An error is saved to the log and shown with where to get help."""
    try:
        run_command()
    except BadAmountError as e:   # bad data in the report, not a crash: say so plainly
        log_error(str(e))
        sys.exit(f"{e} Nothing was posted.\n(Saved in {LOG_PATH.name}. Support: {SUPPORT_URL})")
    except qbo_keychain.KeychainError as e:   # the Keychain failed: say so, with no secret in the text
        log_error(str(e))
        sys.exit(f"{e}\n(Saved in {LOG_PATH.name}. Support: {SUPPORT_URL})")
    except RuleProgramError as e:   # the program failed, not the books: say so plainly
        log_error(str(e))
        sys.exit(f"{e} Nothing was posted.\n(Saved in {LOG_PATH.name}. Support: {SUPPORT_URL})")
    except SystemExit as e:
        if isinstance(e.code, str):
            log_error(e.code)
            sys.exit(f"{e.code}\n(Saved in {LOG_PATH.name}. Support: {SUPPORT_URL})")
        raise


def run_command():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["setup", "connect", "accounts", "dry-run", "close", "refresh", "dump-report"])
    cmd = ap.parse_args().command
    if cmd in ("setup", "connect", "accounts"):
        setup(*setup_config())
        return
    qbo = QBO()
    if cmd == "refresh":
        qbo.refresh()
        print("Connection renewed.")
        return
    if cmd == "dump-report":
        books = read_books(qbo)
        print(json.dumps(qbo.request("GET", "reports/BalanceSheet",
                                     {"start_date": books.fy_end.isoformat(),
                                      "end_date": books.fy_end.isoformat()}), indent=2))
        return

    books = read_books(qbo)
    run_close(qbo, books, post=(cmd == "close"))


if __name__ == "__main__":
    main()
