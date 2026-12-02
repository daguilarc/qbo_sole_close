# QuickBooks Online: Owner's Draw year-end close

Once a year, `qbo_sole_close.py` closes a sole proprietor's **Owner's Draw** account in
QuickBooks Online. This is the most basic adjusting entry a sole proprietor needs at year end.

The rule that decides the entry sits in its own small file, `closing_rule.py`, because
Nagini, the tool that proves the Python code always does what a written specification of
the rule says, can only read short, plainly typed code. The script imports the rule from
that file, so every entry it posts comes from the formally verified code.

Read more: the [privacy policy](PRIVACY.md) and the [end-user license agreement](EULA.md).

Users who want the macOS app should read [The automated journal entry](#the-automated-journal-entry), [Error reporting](#error-reporting) and [Getting the Mac app without Terminal](#getting-the-mac-app-without-terminal). People using Terminal also read the Commands section and Parts A–C. The sections on proofs, files and tests are for developers.

## The automated journal entry

Intended to be run at the beginning of the new fiscal year, after all other year-end
adjustments, this script reads the Balance Sheet on the last day of the fiscal year that just
ended. "Retained earnings" below is the balance of the Retained Earnings account, including
the previous year's net income, which QuickBooks rolls into Retained Earnings on the first
day of the new year. The close then subtracts the owner's draw (in a corporation, these
distributions would be dividends), so the year's increase in Retained Earnings is net income
less the draw.

Paid-In Capital is the equity account representing the money the owner invested into the
business. Your chart of accounts may use another name for it.

In this section, **draw** means the amount the owner withdrew. The QuickBooks Balance Sheet
shows that amount as a negative Owner's Draw balance; a positive Owner's Draw balance is a
credit balance.

Read the table from top to bottom. The first row that matches decides the entry.

| Situation | Journal entry |
| --- | --- |
| Owner's Draw has a credit (positive) balance | **Dr** Owner's Draw, **Cr** Paid-In Capital, both for that balance, whatever retained earnings is |
| Owner's Draw has a debit balance (the owner withdrew cash) and retained earnings is zero or negative | nothing. Owner's Draw keeps its balance, and that balance carries into the next year. If the draw is larger than Paid-In Capital, there is still no error. |
| No owner's draws (draw balance is zero) | nothing. Owner's Draw keeps its balance. |
| Draw ≤ retained earnings | **Dr** Retained Earnings, **Cr** Owner's Draw, both for the draw amount. Whatever retained earnings is left stays there. |
| Draw > retained earnings + Paid-In Capital | Error: *"The Owner's Draw account exceeds available capital… Please check account settings and previous year-end closings."* Nothing is posted. |
| Draw > retained earnings, and the part above retained earnings is no more than Paid-In Capital | **Dr** Retained Earnings (all of it), **Dr** Paid-In Capital (the rest), **Cr** Owner's Draw (the full draw) |

A **credit (positive) Owner's Draw balance** means money was put into the business and recorded
in Owner's Draw—for example, the owner may have refunded a draw in excess of the original
transaction amount. The close moves that balance to Paid-In Capital. The setup page asks you to tick a box
confirming this account choice (see Part A, Step 3).

Taking the shortfall from Paid-In Capital only after retained earnings is used up is the
basic accounting judgment this script implements as a rule. This is an arbitrary choice
intended to help sole proprietors, not an accounting standard per se.

The journal entry is dated the **first day of the new fiscal year** and gets the journal number
`CLOSE-<year>`. It uses the fiscal year start month set in your QuickBooks company settings, so a fiscal year that isn't the calendar year works too. For a fiscal year that ends December 31, 2025, the entry is dated January 1,
2026 and numbered `CLOSE-2025`. If you run it again for the same year, it sees
that entry and stops instead of posting it again.

Balance amounts are whole cents. An amount with sub-cent precision (more than two
decimal places) raises an error instead of being rounded — the closing rule and its
proofs are defined over whole cents, so such an amount means bad data, not a rounding
decision.

Each year it posts at most one entry, numbered `CLOSE-<year>`. It changes nothing else in
your books.

A scheduled run posts without asking. The setup page's **Post close** button posts only
after you tick a box. To see the entry before you post, run `dry-run` in Terminal or click
**Preview** on the setup page; both show the same entry.

**To undo it,** delete the `CLOSE-<year>` journal entry in QuickBooks. If you run `close`
again after that, it posts a new one.

## Error reporting

The script stops and prints error messages, but also saves the message, with the date and
time, to `qbo_sole_close.log` in its folder, or in `~/Library/Application Support/qbo_sole_close/` for the Mac app (readable only by you; nothing sends it anywhere). A line can include account names and
amounts, so read it before you post it anywhere public. When
QuickBooks itself returns the error, the message includes Intuit's transaction ID
(`intuit_tid`), a reference code that Intuit support uses to find the request. For help, open an issue at
<https://github.com/daguilarc/qbo_sole_close/issues> and include the line from the log, with any account names or amounts removed. The
setup page shows the same link at the bottom.

## The script's lifecycle, beginning to end

1. **Read.** It reads the Balance Sheet as of the last day of the fiscal year. That report
   shows the year's net income on its own line; the script adds it to Retained Earnings.
2. **Decide.** It applies the rule in the table above to three balances: Owner's Draw,
   Retained Earnings, and Paid-In Capital. The rule picks one entry, or none.
3. **Post once.** It posts that entry, dated the first day of the new fiscal year and
   numbered `CLOSE-<year>`.
4. **Refuse a second post.** Before posting, it looks for a `CLOSE-<year>` entry. If one
   exists, it stops.

```mermaid
flowchart TD
    A[Read the year-end Balance Sheet] --> B{Owner's Draw has a credit balance?}
    B -- yes --> R[Reclassify that balance to Paid-In Capital]
    B -- no --> C{Owner's Draw is a withdrawal and Retained Earnings is above zero?}
    C -- no --> N[Nothing to close]
    C -- yes --> D{Draw more than Retained Earnings, and the rest more than Paid-In Capital?}
    D -- yes --> E[Error: post nothing]
    D -- no --> F[Closing entry]
    R --> G{CLOSE-year already posted?}
    F --> G
    G -- yes --> S[Stop: post nothing]
    G -- no --> P[Post one journal entry dated the first day of the new fiscal year]
```

## Why bother with proofs?

"Formal verification" uses a mathematical proof to show that a program, or a rule inside
it, does what a precise written specification says for every possible input, instead of
testing some inputs and hoping no unforeseen edge cases ruin the party. Here the rule is
written in Lean, a programming language for proofs: each claim about the rule is a theorem,
and Lean accepts the file only if every step of every proof checks.

Lean and Nagini split the work the way a policy and an audit do. Lean writes the policy:
a specification that says, for any set of year-end balances, which entry is the right one,
and a proof that exactly one entry ever meets it. Nagini audits the Python rule the script
actually runs and proves that, for any balances, its answer meets that same specification.
Since only one answer can meet it, the Python always posts the entry the proofs pick.

The Lean library the model is built on, [Pacioli](https://github.com/agpalindrome/pacioli), guarantees two things for any entry built with
it. Every entry balances: debits equal credits. And an entry that touches no asset account
leaves total claims on the business (liabilities plus equity) unchanged. Add this
repository's judgment that all three accounts are equity, and that means total equity is
unchanged. Those guarantees do not show that the amounts are right. An entry can balance
and still take the wrong amount from the wrong account.

Pacioli knows nothing about this rule. It supplies the form of a journal entry and the two
guarantees above, which theorems R1, R2, R11 and R12 apply to this tool's two kinds of
entry. The other theorems are this repository's own and are about the amounts the rule
picks. Lean proves them by arithmetic on the three balances, without using Pacioli:

- The close credits Owner's Draw with the full draw, so the account ends at zero (R3).
- The close takes from Retained Earnings first and never takes it below zero (R4, R6).
- The close takes from Paid-In Capital only after Retained Earnings runs out, and never
  takes it below zero (R5, R6).
- The close posts nothing exactly when the draw is not a contribution and either retained
  earnings is zero or below or there are no draws (R7′). It raises the error exactly when
  retained earnings is above zero, the draw exceeds it, and the rest exceeds Paid-In
  Capital (R8). A negative capital balance alone does not raise the error.
- The close moves a positive draw balance to Paid-In Capital for exactly that amount, which
  zeroes the draw (R9, R10).
- Each reclassification entry balances (R12) and leaves total equity unchanged (R11).
- `plan`'s outcome meets `Spec`, the specification that states, for each kind of outcome,
  when it is the right one: R7′, R8 and R9 for no entry, the error and a reclassification,
  and R3–R6 for a closing entry (R13). Any outcome that meets `Spec` is the one `plan` gives (R14).
- The setup page saves your two accounts only when they are different equity accounts,
  neither is Retained Earnings, and any credit balance in Owner's Draw was confirmed (S1).
  For every other choice it gives the matching reason (S2, S3).

Human judgment is required for several definitions in the Lean file:

- `classify` treats all three accounts as equity, with Owner's Draw as contra-equity
  (ruled 2026-11-11). R2 and R11 use it.
- `positiveDrawIsContribution` treats a credit balance in Owner's Draw as owner
  contributions (ruled 2026-11-15). R7′, R9 and R10 state it as a condition. R3 to R6 and
  R8 depend on it through the rule itself, without stating it. The specification `Spec` (R13, R14) names it.
- `separateAccounts` and `drawNeedsConfirmation` are the setup page's account rules (ruled
  2026-11-15). They are used by S1, the theorem that the setup page saves your account
  choices only when the two accounts are different equity accounts, neither is Retained
  Earnings, and any positive Owner's Draw balance has been confirmed.

There are several important parts that the proofs do not cover: the QuickBooks connection
(sign-in, reading reports, posting entries); the conversion from the Balance Sheet's decimal
amounts to whole cents, which uses Python's exact-decimal numbers that Nagini cannot read;
and the last step of each journal line, where the proved account and side numbers become
QuickBooks account names and "Debit" or "Credit". Unit tests cover those. Nagini proves the
journal lines themselves: each line's account, side and amount in cents is the Lean entry for
the rule's answer, and debits equal credits. Nagini also proves that the Python closing
rule meets `Spec`, and that the setup page's account rule meets `AcceptSpec`, for every
input. The one step no tool checks is the hand copy of those two Lean specifications into
Nagini's `Assert`s.

## Commands

```
python3 qbo_sole_close.py setup        open the setup page: connect, choose the two accounts, preview
python3 qbo_sole_close.py dry-run      show the balances and planned entry; post nothing
python3 qbo_sole_close.py close        post the closing entry (the year-end job)
python3 qbo_sole_close.py refresh      renew the connection only (the monthly job)
python3 qbo_sole_close.py dump-report  print the raw Balance Sheet data
```

## Getting the Mac app without Terminal

qbo_sole_close is free, open-source software under the MIT License. Each company uses its own Intuit app and its own keys. The author holds no production keys. Your keys, connection and log stay on your Mac.

To install it:

1. Download `QBO-Sole-Close-mac.zip` from the [latest release](https://github.com/daguilarc/qbo_sole_close/releases/latest). Open the zip and drag **QBO Sole Close** into your Applications folder. It runs on Apple-silicon and Intel Macs.
2. Open it for the first time. The app is not signed by Apple, so macOS blocks it. Double-click it once. Then open **System Settings → Privacy & Security**, scroll down, and click **Open Anyway** next to QBO Sole Close. After that it opens normally. Apple charges for signing, so the app stays unsigned; the release notes list the zip's SHA-256 fingerprint (an optional check), and the source code is public on GitHub.

Before the app can connect, create your own Intuit app:

1. Go to <https://developer.intuit.com> and create a free developer account.
2. Create an app with the QuickBooks Online Accounting scope.
3. On developer.intuit.com, go to **My Hub** → **App dashboard** → open your app → **Development settings** → **Redirect URIs**, and add the redirect URI `http://localhost:8080/callback`. It is the address Intuit sends you back to after you sign in, so type it exactly as shown.
4. On the **Keys & credentials** page, copy the client ID and the client secret. The client ID and client secret are the two codes that let this app use your QuickBooks, so treat the secret like a password.

The app opens the setup page in your browser. If no keys are saved, the first screen asks for them. Then:

1. Paste the client ID and the client secret, keep **sandbox** selected, and click **Save keys**.
2. Click **Connect to QuickBooks** and sign in. Only a QuickBooks admin can connect.
3. Choose your **Owner's Draw** and **Paid-In Capital** accounts, then click **Preview** and then **Save** (the button under the account menus, not **Save keys**). The rule that decides the entry is in [The automated journal entry](#the-automated-journal-entry). Preview shows the entry, and Save only stores your account choices on your Mac; nothing changes in QuickBooks until you click **Post close**.
4. Under **Close the year**, check the entry. It always closes the most recent fiscal year that has ended, dated the first day of the next one, so run it after your year ends. The page shows the connected company's name at the top, so check that first. A sandbox company has Intuit's test-company name, such as "Sandbox Company US …", so you can tell it isn't your real company. You can skip Part C unless you want to use a real company. To post it, tick the box and click **Post close**, which writes one real journal entry into that company, with the memo "Automated Owner's Draw close for fiscal year ending …". To undo a posted entry, delete the `CLOSE-<year>` entry in QuickBooks.
5. Click **Done** to quit. The app also quits after 30 minutes without use. Saved keys and accounts stay; only choices you have not saved are lost. Open it again to bring the page back.

Intuit ends a connection that goes unused for about 100 days. Open the app now and then, or click **Reconnect to QuickBooks** when it asks. Posted entries are not affected, and Reconnect means signing in again.

Sandbox keys work right away, but they reach only Intuit's test company, never your real books. A real company needs production keys for your own app. Intuit releases those after you complete its free app assessment questionnaire. Production also needs a public HTTPS redirect address, which Part C covers. To change keys later, click **Change app keys** on the setup page.

The app keeps its files in `~/Library/Application Support/qbo_sole_close/`. That folder holds your keys, your QuickBooks connection and the error log, and only you can open it. The rest of this README covers running the script from source in Terminal, which works the same way.

## Where you run it (from source)

This is a script you run from the **Terminal** app on a Mac. Nothing needs installing: macOS
already has Python 3, and the script uses only Python's built-in libraries.

1. Get the folder. At the top of the [project page](https://github.com/daguilarc/qbo_sole_close),
   click the green **Code** button and choose **Download ZIP**. Unzip the file, rename the
   unzipped folder `qbo-closing-entry`, and move it to your home folder (in Finder, choose
   **Go → Home**). Not the Desktop: macOS stops scheduled jobs (Part B) from reading the
   Desktop, Documents and Downloads folders. (If you use git, run
   `git clone https://github.com/daguilarc/qbo_sole_close.git ~/qbo-closing-entry` instead.)
2. Open the **Terminal** app (in **Applications → Utilities**), type the line below, and
   press Return to go to the folder:
   ```
   cd ~/qbo-closing-entry
   ```
3. Check that Python is there:
   ```
   python3 --version
   ```
   It should print `Python 3.x.x`.

Every command below is typed in that Terminal window, from this folder. If you close
Terminal, repeat step 2 above first.

## Part A: set up and test on the sandbox

**Before you start:** create your own free Intuit developer account at
<https://developer.intuit.com>, and your own app there. Use your own `client_id` and
`client_secret`, never someone else's. `config.json` and `tokens.json` hold your keys and
your connection; keep them private (`.gitignore` keeps them out of git). The proofs need no
account or API key: Lean and Nagini run offline.

### Step 1. Register the callback address with Intuit (once)

When you click "Connect," Intuit sends you back to a small web page that the script runs
on your own Mac. Intuit only allows addresses you've registered.

1. Sign in at <https://developer.intuit.com> → **My Hub** → **App dashboard** → open your app.
2. Go to the **Development** settings and open **Redirect URIs**. It's under
   *Keys & credentials* or *Settings*, depending on the portal version.
3. Add exactly `http://localhost:8080/callback` and save.

### Step 2. Put your app keys in `config.json` (once)

1. In Terminal, run:
   ```
   cp config.example.json config.json
   chmod 600 config.json
   open -e config.json
   ```
   This makes your own copy, sets the file so only your Mac user account can read it,
   and opens it in TextEdit.
2. Paste your **Development** `client_id` and `client_secret` (from the app's
   *Keys & credentials* page) between the quotation marks. Leave `environment` as
   `"sandbox"`.
3. Save and close TextEdit.

`config.json` holds your app secret. Don't email it or put it online.

### Step 3. Connect and choose your accounts (once)

```
python3 qbo_sole_close.py setup
```

Terminal prints the setup page's address, and the page opens in your browser.

1. Click **Connect to QuickBooks**. Sign in, choose your **sandbox company**, and click
   **Connect**. You come back to the setup page.
2. Choose your **Owner's Draw** account and your **Paid-In Capital** account from the two
   menus. Each one lists the company's equity accounts with their balances at last fiscal
   year end.
   - Retained Earnings isn't in the menus, because the script finds it automatically.
   - The two accounts must be different.
   - If the Owner's Draw account has a positive (credit) balance, the close will
     reclassify that balance to Paid-In Capital. Tick the box to confirm it really is your
     Owner's Draw account.
   - If an account you need isn't listed, create it in QuickBooks as an **Equity**
     account, then reload the page.
3. Click **Preview** to see the balances and the entry the close would post. Nothing is
   saved or posted.
4. Click **Save**. Your choices are saved to `config.json` by QuickBooks account ID, so
   renaming an account later doesn't break anything.
5. Click **Done**, or press Ctrl+C in Terminal, to stop the page.

If QuickBooks reports an error, for example because the connection expired, the page shows
it with a **Reconnect to QuickBooks** button.

The connection is saved in `tokens.json`. It's private, like a password. If it's lost or
expires, run `setup` again and click **Reconnect to QuickBooks**.

To change the accounts later, run `python3 qbo_sole_close.py setup` again.

The same page has a **Close the year** section. It shows the entry for your saved accounts;
to post it from the page instead of with `close`, tick the box confirming you checked it and
click **Post close**.

### Step 4. Set up test balances in the sandbox

The sample sandbox company may not have owner's draws in last year. In the sandbox, add a
few **journal entries dated last year**, for example:
- Owner withdrew cash: Dr Owner's Draw / Cr Checking
- Owner invested: Dr Checking / Cr Paid-In Capital
- Some income, so there's net income: Dr Checking / Cr Sales

### Step 5. Dry run (posts nothing)

```
python3 qbo_sole_close.py dry-run
```

Compare the balances it prints with the sandbox's **Balance Sheet** as of last year's last
day. If something looks off, `python3 qbo_sole_close.py dump-report` prints the raw report
data to share with whoever is helping you. That output is your whole Balance Sheet, so share it only
with someone you trust with your books.

### Step 6. Post for real (in the sandbox)

```
python3 qbo_sole_close.py close
```

Then in the sandbox, check:
- **Reports → Journal**: there's an entry `CLOSE-<year>` dated the first day of the year.
- **Balance Sheet** as of that day: Owner's Draw is 0, and Retained Earnings / Paid-In
  Capital changed as the table above says.

Run `close` again and it should say the entry already exists and post nothing. To try
another scenario, delete the `CLOSE-<year>` entry in the sandbox, change your test
entries, and repeat steps 5–6.

### Tested in the sandbox (November 29, 2026)

On November 29, 2026, the owner ran this version against an Intuit sandbox company, starting
from Retained Earnings 5,000.00 (all net income), Owner's Draw −7,000.00 and Paid-In Capital
10,000.00:

| Test | Result |
| --- | --- |
| `close` | posted `CLOSE-2025`: Dr Retained Earnings 5,000.00, Dr Paid-In Capital 2,000.00, Cr Owner's Draw 7,000.00; reading it back from QuickBooks showed the same lines |
| `close` again | found `CLOSE-2025` and posted nothing |
| `dry-run` with the draw at −3,000.00 | planned Dr Retained Earnings 3,000.00, Cr Owner's Draw 3,000.00, with no Paid-In Capital line |
| `dry-run` with the draw at −16,000.00 | stopped with the insufficient-capital error and posted nothing |
| setup page | connected, listed both equity accounts with their balances |
| disconnect, then `dry-run` | revoking the connection through Intuit's revocation address made `dry-run` stop with "If the connection expired, run: python3 qbo_sole_close.py setup" |
| reconnect | **Reconnect to QuickBooks** on the setup page signed in again; `dry-run` worked |

The positive-draw reclassification and the "nothing to close" cases did not run in the
sandbox; Nagini proves them along with the rest of the rule.

## Part B: run it automatically (Terminal route)

Two jobs keep the close running without you:

| When | Command | Why |
| --- | --- | --- |
| Once a year, in the new fiscal year, after your year-end adjustments are done | `python3 qbo_sole_close.py close` | posts the close |
| Once a month | `python3 qbo_sole_close.py refresh` | Intuit disconnects an app that goes unused for 100 days, so a once-a-year job alone would be disconnected by the next close |

`close` always closes the most recent fiscal year that has ended, so it can run any day of
the new year. It uses the Balance Sheet as it stands when it runs, so schedule it for a day
after you usually finish your year-end adjustments. A scheduled run never asks questions. If
the accounts were never chosen, or one was deleted, it stops, posts nothing, and says to run
`setup`.

These steps use macOS's built-in scheduler (launchd). The Mac has to be on or asleep, not
shut down, at those times; a job missed while the Mac slept runs when it wakes. Finish
Part A first, and keep the folder in your home folder (see [Where you run it](#where-you-run-it-from-source)).

### Step 1. Schedule the yearly close

Copy all of the lines below into Terminal and press Return. This example runs on January 15
at 9:00. For another date, change the numbers after `Month` and `Day` before pressing Return.

```
mkdir -p ~/Library/LaunchAgents
cat > ~/Library/LaunchAgents/qbo-sole-close.close.plist <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>qbo-sole-close.close</string>
  <key>ProgramArguments</key><array>
    <string>/usr/bin/python3</string>
    <string>$HOME/qbo-closing-entry/qbo_sole_close.py</string>
    <string>close</string>
  </array>
  <key>StartCalendarInterval</key><dict>
    <key>Month</key><integer>1</integer>
    <key>Day</key><integer>15</integer>
    <key>Hour</key><integer>9</integer>
  </dict>
  <key>StandardOutPath</key><string>$HOME/qbo-closing-entry/scheduled.log</string>
  <key>StandardErrorPath</key><string>$HOME/qbo-closing-entry/scheduled.log</string>
</dict></plist>
EOF
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/qbo-sole-close.close.plist
```

### Step 2. Schedule the monthly refresh

Same as Step 1, for the first day of every month at 9:00:

```
cat > ~/Library/LaunchAgents/qbo-sole-close.refresh.plist <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>qbo-sole-close.refresh</string>
  <key>ProgramArguments</key><array>
    <string>/usr/bin/python3</string>
    <string>$HOME/qbo-closing-entry/qbo_sole_close.py</string>
    <string>refresh</string>
  </array>
  <key>StartCalendarInterval</key><dict>
    <key>Day</key><integer>1</integer>
    <key>Hour</key><integer>9</integer>
  </dict>
  <key>StandardOutPath</key><string>$HOME/qbo-closing-entry/scheduled.log</string>
  <key>StandardErrorPath</key><string>$HOME/qbo-closing-entry/scheduled.log</string>
</dict></plist>
EOF
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/qbo-sole-close.refresh.plist
```

### Step 3. Check the jobs

```
launchctl list | grep qbo-sole-close
```

It should print two lines, one per job. After a job runs, `scheduled.log` in the folder
shows what it printed. To stop a job, run
`launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/qbo-sole-close.close.plist` (or
`.refresh.plist`) and delete that file.

The Mac app does not schedule anything. With the app, open it after your fiscal year ends
to post the close, and open it now and then so the connection doesn't lapse.

## Part C: going live (production)

You only need this part to use a real company; sandbox testing doesn't need it. This part has not been run on a real company yet.

- **Client ID and client secret:** the app's password-like keys from Intuit.
- **Redirect URI:** the address Intuit sends you back to after you sign in.
- **Tunnel:** a service, such as ngrok, that gives your Mac a temporary public web address.

### Step 1. Get production keys

In the developer portal, complete your own app's **production** settings and the **app
assessment** questionnaire to get production keys. Each company does this for its own
app; the author holds no production keys.

### Step 2. Give Intuit a public return address

Production rejects `http://localhost` redirect addresses; it needs a public **HTTPS**
one, but only for the one-time connect step. Start a tunnel such as ngrok to port 8080
(`ngrok http 8080`), and register `https://<id>.ngrok-free.app/callback` as the app's
production redirect URI. The setup page keeps running on your Mac at
`http://localhost:8080/`; through the tunnel it answers only Intuit's sign-in return,
nothing else. Don't use ngrok's `--host-header=rewrite` option: it would make tunnel
requests look local. After connecting, the saved connection works without the tunnel.

### Step 3. Enter the production keys

On the setup page, click **Change app keys**: paste the production client ID and secret,
choose **production**, and enter the `https://…/callback` address. (From source, the same
values go in `config.json`; `"local_port"` sets a port other than 8080.) New keys end the
old connection, so you connect again.

### Step 4. Connect the real company

Connect the real company, choose its accounts, and check the entry before posting or
scheduling anything.

## Files

| File | What it is |
| --- | --- |
| `qbo_sole_close.py` | the app |
| `PRIVACY.md`, `EULA.md` | privacy policy and end-user license agreement |
| `_config.yml`, `_layouts/` | GitHub Pages site settings and page layout |
| `scheduled.log` | what the scheduled jobs printed (Part B; created on the first run; private) |
| `qbo_sole_close.log` | error messages with date and time, for troubleshooting (created on the first error; private) |
| `app.py` | starts the Mac app (opens the setup page); PyInstaller bundles it with Python |
| `LICENSE` | the MIT License |
| `environment.yml` | conda environment for the verification tools (Python, Java, Nagini); not needed to run the close |
| `closing_rule.py` | the closing rule, its journal lines and the setup page's account rule, with the Nagini assertions that restate `Spec`, the Lean entries and `AcceptSpec` |
| `config.example.json` | template for your `config.json` |
| `config.json` | your app keys and chosen accounts (you create it; private) |
| `tokens.json` | the saved QuickBooks connection (created when you connect on the setup page; private) |
| `formal/QboSoleClose.lean` | formal model of the closing rule and the setup page's account rule, built on Pacioli (see below) |
| `formal/lakefile.toml` | Lean build file; pins the Pacioli dependency |
| `test_qbo_sole_close.py` | tests |
| `.github/workflows/ci.yml` | checks the proofs and runs the tests on GitHub |

## For developers: tests and the formal model

`formal/QboSoleClose.lean` is a Lean 4 model of the closing rule, built on
[Pacioli](https://github.com/agpalindrome/pacioli), a verified core of double-entry
accounting mechanics in Lean 4. The closing entry is a Pacioli `Transaction`, which can't be
constructed unless debits equal credits. Machine-checked proofs show that:

1. R1: every closing entry balances (debits equal credits). This is Pacioli's built-in invariant.
2. R2: the closing entry moves amounts only between equity accounts, so total equity is
   unchanged (from Pacioli's accounting-equation theorem).
3. R3: the credit to Owner's Draw equals the draw, so the account closes to zero.
4. R4: Retained Earnings is reduced by a positive amount and never goes below zero.
5. R5: when Paid-In Capital is drawn down, it never goes below zero.
6. R6: Paid-In Capital is touched only after Retained Earnings is used up.
7. R7′: nothing is posted exactly when the draw is not a contribution and either retained
   earnings is zero or below, or there are no draws.
8. R8: the error fires exactly when retained earnings is above zero, the draw exceeds it,
   and the shortfall exceeds Paid-In Capital.
9. R9: a reclassification is planned exactly when the draw is a contribution, for the amount
   of the draw balance.
10. R10: the reclassification zeroes Owner's Draw.
11. R11: the reclassification moves an amount only between equity accounts, so total equity is
    unchanged (as R2).
12. R12: every reclassification entry balances (as R1).
13. S1: the setup page saves a selection exactly when the two accounts are separate equity
    accounts, neither is Retained Earnings, and any positive Owner's Draw balance has been
    confirmed.
14. R13: `plan`'s outcome meets `Spec`, which states for each kind of outcome when it is
    the right one (R7′, R8, R9, and R3–R6 for a closing entry). `Spec` names the
    contribution judgment. R3–R9 are derived from R13 and R14 instead of proved one by one.
15. R14: any outcome that meets `Spec` is the outcome `plan` gives, so `Spec` describes the
    rule exactly.
16. S2: the setup page's verdict meets `AcceptSpec`, which says when each verdict applies
    (accounts missing, the same account twice, Retained Earnings chosen, an account that
    isn't equity, a positive draw not confirmed, or saved). Its last clause is S1.
17. S3: any verdict that meets `AcceptSpec` is the one `accept` gives.

**The Python rules, checked by Nagini.** Nagini is a verifier for Python. `closing_rule.py`
holds both rules the script runs, each with a function that restates its Lean
specification as one Nagini `Assert` per clause:

- `plan_cents`, the closing rule over whole cents, and `closing_rule_spec`, which restates
  `Spec` one Assert per Lean condition, plus four Asserts for the Python tuple that
  stores an outcome (Lean's `Outcome` type needs none). With R13 and R14, Nagini's proof shows `plan_cents` gives the same outcome as
  `plan` on every input.
- `entry_count` and `entry_line`, the journal lines for that outcome as whole numbers
  (account, debit or credit, cents), and `entry_lines_spec`, which restates the Lean
  entries `closingEntries` and `reclassEntries` and checks that debits equal credits.
  `qbo_sole_close.py` posts only these lines, turning the account and side numbers into
  QuickBooks names; unit tests cover that last step.
- `accept_code`, the setup page's account rule, and `account_rule_spec`, which restates
  `AcceptSpec`. With S2 and S3, Nagini's proof shows `accept_code` gives the same verdict
  as `accept` on every input. QuickBooks account Ids are text in Python and numbers in
  Lean; the rule only compares them for equality, so that difference doesn't matter.

The one step no tool checks is the hand transcription of each specification into the
`Assert`s.

**Where the proofs are checked:** on GitHub, by the workflow in `.github/workflows/ci.yml`,
on every push. That workflow builds the Lean model, installs Java and Nagini 1.3.1, and runs
the tests with `REQUIRE_NAGINI=1`, which turns a missing Nagini into a failure instead of
a skipped test. Pacioli depends on Mathlib, which is several gigabytes, so the Lean build
runs on GitHub's machines instead of yours. Locally, `python3 -m unittest -v` runs the
Python tests and skips the Nagini check when Nagini is missing.

To build the model locally anyway, install Lean with elan (its official installer; it reads
`formal/lean-toolchain` and fetches Lean 4.32.0), then build. The build downloads Mathlib's
prebuilt files into `formal/.lake`:

```
curl https://elan.lean-lang.org/elan-init.sh -sSf | sh
cd formal
lake exe cache get
lake build
```

To run the Nagini check yourself, create the verification environment from
`environment.yml` once, with conda. It holds Python, Java and Nagini at the versions that
verified this repository. Lean is not in it; install Lean with elan as above. Running the
close itself needs no environment: `qbo_sole_close.py` uses only the Python standard library.

```
conda env create -f environment.yml
conda activate qbo-verify
nagini closing_rule.py
```

A passing run prints `Verification successful`. Without Nagini, or when Nagini can't start
(for example, no Java), the test `test_closing_rule_verifies_with_nagini` skips. The test
finds `nagini` on your PATH or in a `.venv-nagini` folder inside the repository.

The QuickBooks connection itself isn't covered by these tests; the sandbox steps above are
its test.

## Credits and licenses

qbo_sole_close itself is released under the [MIT License](LICENSE).

The Mac app bundles third-party software, each under its own license: the Python runtime
(Python Software Foundation License), the `certifi` certificate list (Mozilla Public License
2.0, source at <https://github.com/certifi/python-certifi>), and PyInstaller's launcher (GPL
with an exception that allows bundling into any app).

The bookkeeping Pacioli encodes is the construction in D. Ellerman, "On Double-Entry
Bookkeeping: The Mathematical Treatment", *Accounting Education* 23(5):483–501, 2014
([doi:10.1080/09639284.2014.949803](https://doi.org/10.1080/09639284.2014.949803);
[arXiv:1407.1898](https://arxiv.org/abs/1407.1898)). `formal/QboSoleClose.lean`
explains the correspondence in its header. The paper is cited, not copied.

- **Pacioli**: https://github.com/agpalindrome/pacioli, Copyright 2026 Otto Hermann,
  Apache License 2.0. Used unmodified as a Lake dependency, pinned to commit
  `06b1e85bd0339fe572dda5793dd7b8be53de7d54`; no Pacioli source is copied into this
  repository.
- **Mathlib**: https://github.com/leanprover-community/mathlib4, Apache License 2.0.
  Pacioli's dependency, fetched at build time.
