# QuickBooks Online: Owner's Draw year-end close

Once a year, `qbo_sole_close.py` closes a sole proprietor's **Owner's Draw** account in
QuickBooks Online. This is the most basic adjusting entry a sole proprietor needs at year end.

The script does not decide the entry itself. It reads the Balance Sheet from QuickBooks and
hands the amounts to a small program, `qbo_rule`, which holds the closing rule and returns
the entry. The rule is written in Lean, a programming language that also checks mathematical
proofs. `qbo_rule` is compiled from `formal/QboRule.lean`, and the theorems in
`formal/QboSoleClose.lean` are proved about the functions in that file. The script then posts
what the program returned. [Why bother with proofs?](#why-bother-with-proofs) says what the
proofs cover and what they do not.

Users who want the macOS app should read [The automated journal entry](#the-automated-journal-entry), [Error reporting](#error-reporting) and [Getting the Mac app without Terminal](#getting-the-mac-app-without-terminal). People using Terminal also read the Commands section and Parts A–C. The sections on proofs, files and tests are for developers.

See also: 
* [Privacy Policy](PRIVACY.md) 
* [End-User License Agreement](EULA.md)

## The automated journal entry

Intended to be run at the beginning of the new fiscal year, after all other year-end
adjustments, this script reads the Balance Sheet on the last day of the fiscal year that just
ended. "Retained earnings" below is the balance of the Retained Earnings account, including
the previous year's net income, which QuickBooks rolls into Retained Earnings on the first
day of the new year. The close then subtracts the owner's draw , so the year's increase in 
Retained Earnings is net income less the draw. (In a corporate setting, these distributions 
are typically called dividends.)

Paid-In Capital is the equity account representing the money the owner invested into the
business. Your chart of accounts may use another name for it.

In this section, **draw** means the amount the owner withdrew. The QuickBooks Balance Sheet
shows that amount as a negative Owner's Draw balance; a positive Owner's Draw balance is a
credit balance.

**Sub-accounts.** If an account you choose has sub-accounts, the table below uses
QuickBooks' total of that account and all its sub-accounts. Each amount is then split across
those accounts in proportion to each one's share of the total:

- **Owner's Draw:** each account's share is its own balance, so every one of them ends at
  zero. With 7,000 of draws in Owner's Draw itself and 3,000 in a sub-account, the close
  credits them 7,000 and 3,000.
- **Paid-In Capital:** taking 100.00 from three accounts that hold the same amount debits
  33.33, 33.33 and 33.34. The parts always add up to the whole, and each is within a cent of
  its exact share. A sub-account whose balance has the opposite sign gets its part on the
  opposite side of the entry.
- **No proportion to follow:** if the close adds to Paid-In Capital (a credit balance in
  Owner's Draw, less any loss) and the Paid-In Capital total is zero or negative, the whole amount goes to the Paid-In
  Capital account you chose.

Splitting in proportion is this tool's default, not an accounting standard. The code is open
source: if you prefer another split, change `allocate` in `formal/QboRule.lean` and rebuild.

The close stops and posts nothing if the separate balances don't add up to QuickBooks' total
or if one of your two accounts contains the other.

Read the table from top to bottom. The first row that matches decides the entry.

| Situation | Journal entry |
| --- | --- |
| The close would take Paid-In Capital below zero | Error: *"The Owner's Draw account exceeds available capital… Please check account settings and previous year-end closings."* With no draws, it names the loss in retained earnings instead. Nothing is posted. |
| Retained earnings is negative (a loss), or is zero and there are draws | Retained Earnings and Owner's Draw both go to zero, and Paid-In Capital takes the net. With a loss of 1,000 and draws of 4,000: **Dr** Paid-In Capital 5,000, **Cr** Retained Earnings 1,000, **Cr** Owner's Draw 4,000. |
| Owner's Draw has a credit (positive) balance | **Dr** Owner's Draw, **Cr** Paid-In Capital, both for that balance |
| No owner's draws (draw balance is zero) | nothing |
| Draw ≤ retained earnings | **Dr** Retained Earnings, **Cr** Owner's Draw, both for the draw amount. Whatever retained earnings is left stays there. |
| Draw > retained earnings | **Dr** Retained Earnings (all of it), **Dr** Paid-In Capital (the rest), **Cr** Owner's Draw (the full draw) |

A **credit (positive) Owner's Draw balance** means money was put into the business and recorded
in Owner's Draw—for example, the owner may have refunded a draw in excess of the original
transaction amount. The close moves that balance to Paid-In Capital. The setup page asks you to tick a box
confirming this account choice (see Part A, Step 3).

The basic accounting judgment this script implements is that every other equity account
closes to Paid-In Capital, and Paid-In Capital itself cannot go below zero. Retained earnings
covers the draw first, and Paid-In Capital covers the rest and any loss. If it can't, the
business potentially has working capital deficiencies, which no closing entry can fix, so the
close stops.
This is a choice intended to help sole proprietors, not an accounting standard per se.

**After a loss,** Retained Earnings starts the new year at zero, because the loss has moved to
Paid-In Capital. The loss still shows in that year's Profit and Loss report and in the
`CLOSE-<year>` entry.

The journal entry is dated the **first day of the new fiscal year** and gets the journal number
`CLOSE-<year>`. It uses the fiscal year start month set in your QuickBooks company settings, so a fiscal year that isn't the calendar year works too. For a fiscal year that ends December 31, 2025, the entry is dated January 1,
2026 and numbered `CLOSE-2025`. If you run it again for the same year, it sees
that entry and stops instead of posting it again.

Balance amounts are whole cents. A Balance Sheet amount is accepted only as plain text
like `-12`, `-12.3` or `-12.34` (a blank amount is zero). Anything else — more than two
decimal places, exponents such as `1e2`, `NaN`, `Infinity`, underscores, commas, currency
signs, spaces or non-ASCII digits — stops the script with an error naming the amount,
before anything is posted. Nothing is rounded or guessed: the closing rule and its proofs
are defined over whole cents, so such an amount means bad data, not a rounding decision.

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
amounts, so be sure to read it before you post it anywhere public. When
QuickBooks itself returns the error, the message includes Intuit's transaction ID
(`intuit_tid`), a reference code that Intuit support uses to find the request. For help, open an issue at
<https://github.com/daguilarc/qbo_sole_close/issues> and include the line from the log, with any account names or amounts removed. The
setup page shows the same link at the bottom.

## The script's lifecycle, beginning to end

1. **Read.** It reads the Balance Sheet dated the last day of the year being closed. On that
   report, QuickBooks still shows the year's net income on its own line; it moves it into
   Retained Earnings on the first day of the new year. The program adds the two, so the draw
   is closed against Retained Earnings as it stands on that first day.
2. **Decide.** It applies the rule in the table above to three balances: Owner's Draw,
   Retained Earnings, and Paid-In Capital. The rule picks one entry, or none.
3. **Post once.** It posts that entry, dated the first day of the new fiscal year and
   numbered `CLOSE-<year>`.
4. **Refuse a second post.** Before posting, it looks for a `CLOSE-<year>` entry. If one
   exists, it stops.

```mermaid
flowchart TD
    A[Read the year-end Balance Sheet] --> B{Would the close take Paid-In Capital below zero?}
    B -- yes --> E[Error: post nothing]
    B -- no --> C{A loss, or draws with no Retained Earnings?}
    C -- yes --> L[Close the loss and Owner's Draw to Paid-In Capital]
    C -- no --> D{Owner's Draw has a credit balance?}
    D -- yes --> R[Reclassify that balance to Paid-In Capital]
    D -- no --> H{Any draws?}
    H -- no --> N[Nothing to close]
    H -- yes --> F[Close the draw to Retained Earnings, then Paid-In Capital]
    L --> G{CLOSE-year already posted?}
    R --> G
    F --> G
    G -- yes --> S[Stop: post nothing]
    G -- no --> P[Post one journal entry dated the first day of the new fiscal year]
```

## Why bother with proofs?

A proof here is a mathematical argument, checked by a computer, that the closing rule does
what a precise written specification says for every possible set of year-end balances. Tests
try some balances; a proof covers all of them. Lean 4 is the language the proofs are written
in: each claim about the rule is a theorem, and Lean accepts the file only if every step of
every proof is correct.

**What is proved.** For any year-end balances, the program's answer (no entry, the error, a
reclassification, a closing entry, or a close to Paid-In Capital) is the one the written specification calls right, and
no other answer is. The journal lines the program returns are exactly the entries of a
Pacioli `Transaction` (a library of double-entry bookkeeping, described below), so they
balance and leave total equity unchanged. The program reads each Balance Sheet amount with a
proved reader: it accepts exactly plain amounts like `-12.34` and refuses everything else,
and the dollars-and-cents text the setup page shows for an amount reads back as the same
number of cents. The setup page's check of your two account choices is proved against its
written specification as well.

**The proofs check the code; they don't ship with it.** Of the Lean code, the app carries only the compiled
rule (`formal/QboRule.lean`). The proofs live in `formal/QboSoleClose.lean`, which proves
its facts about those same definitions, so there is no second copy of the rule that could
drift from the proved one. Like an audit, the proofs are done once and cover every possible
set of balances; running them again on your Mac would only re-confirm what already holds.
The checks run on GitHub on every change: if a change to the rule breaks a proof, the build
fails and that version never becomes the app.

The Lean library the model is built on, [Pacioli](https://github.com/agpalindrome/pacioli), guarantees two things for any entry built with
it: 

1. Every entry balances: debits equal credits.
2. An entry that touches no asset account leaves total claims on the business (liabilities plus equity) unchanged.

Add this repository's judgment that all three accounts in this adjustment are equity, and that means total equity is
unchanged. Those guarantees do not show that the amounts are right. An entry can balance and still take the wrong 
amount from the wrong account.

Pacioli does not touch the rule itself. It supplies the form of a journal entry and the two
guarantees above, which theorems R1, R2, R11 and R12 apply to the first two kinds of
entry; L4 and L5, in the same file, cover every kind. The other theorems are this repository's own and are about the amounts the rule
picks; Lean proves them by arithmetic on the three year-end balances. R3 to R6 are about a
closing entry against positive retained earnings, R9 to R12 about a reclassification, and R18
about a close to Paid-In Capital; R15 to R17 cover every case. In order:

- **R1.** Every closing entry balances: debits equal credits.
- **R2.** The closing entry moves amounts only between equity accounts, so total equity
  doesn't change.
- **R3.** The close credits Owner's Draw with the full draw, so Owner's Draw ends at zero.
- **R4.** The close takes a positive amount from Retained Earnings and never takes it
  below zero.
- **R5.** When the close takes from Paid-In Capital, it never takes the total below zero.
- **R6.** The close takes from Paid-In Capital only after it has used all of Retained
  Earnings. If any Retained Earnings is left over, Paid-In Capital is untouched.
- **R7′.** The close posts nothing exactly when Owner's Draw is zero and there is no loss.
- **R8.** The close stops with the insufficient-capital error exactly when retained earnings
  doesn't cover the draw and the shortfall, with any loss, would take Paid-In Capital below
  zero. A negative Paid-In Capital balance alone doesn't raise the error.
- **R9.** The close reclassifies Owner's Draw to Paid-In Capital exactly when Owner's Draw
  has a credit balance and there is no loss, and for exactly that amount.
- **R10.** The reclassification brings Owner's Draw to zero.
- **R11.** The reclassification moves an amount only between equity accounts, so total
  equity doesn't change.
- **R12.** Every reclassification entry balances: debits equal credits.
- **R13.** For any year-end balances, the close's answer (no entry, the error, a
  reclassification, a closing entry, or a close to Paid-In Capital) meets the written
  specification of when each answer is the right one. That specification is R7′, R8, R9,
  R3 to R6 for a closing entry, and R18 for a close to Paid-In Capital.
- **R14.** No other answer meets that specification. With R13, the specification and the
  rule agree on every possible set of balances.
- **R15.** If Paid-In Capital has no debit balance before the close, it has none after it.
- **R16.** Unless the close stops with the error, Owner's Draw always ends at zero.
- **R17.** Unless the close stops with the error, Retained Earnings never ends below zero.
- **R18.** The close to Paid-In Capital happens exactly when there is a loss, or a draw with no
  retained earnings, that Paid-In Capital can absorb. It takes Retained Earnings and Owner's
  Draw to zero and leaves Paid-In Capital at the sum of all three balances.
- **AL1.** When an amount is split across an account and its sub-accounts, the parts add up
  to exactly that amount.
- **AL2.** Each part is less than a cent from its exact proportional share.
- **AL3.** Closing a whole total gives each account exactly its own balance, so each one ends
  at zero.
- **AL4.** Taking no more than the Paid-In Capital total leaves each account between zero and
  where it was. No positive balance is taken below zero, and a negative one moves toward zero.
- **AL5.** The split entry still balances and leaves total equity unchanged.
- **AL6.** The split changes no total, so what R3 to R6, R10 and R15 to R18 say holds for the totals of
  the accounts you chose.
- **S1.** The setup page saves your two accounts exactly when they are different equity
  accounts, neither is Retained Earnings, and any credit balance in Owner's Draw has been
  confirmed with the tick box.
- **S2.** For every other choice, the setup page gives the matching reason: an account
  not chosen, the same account twice, Retained Earnings chosen, an account that isn't
  equity, or a credit balance in Owner's Draw that wasn't confirmed.
- **S3.** No other reason fits a given choice. With S2, the setup page's message always
  matches the specification.

Human judgment is required for several definitions in the Lean file:

- `allocate` splits an amount across sub-accounts in proportion to their balances, and
  `splitLine` gives the whole amount to the account you chose when there is no proportion to
  follow (both ruled 2026-12-15).
- `closesToCapital` closes a loss, or a draw with no retained earnings, to Paid-In Capital
  (ruled 2026-12-15). `Spec` and R18 name it.
- `capitalNotDebit` says Paid-In Capital cannot have a debit balance (ruled 2026-12-15).
  This is an axiom of accounting judgment, not something proved. R15 proves the close never
  breaks it. The close does not check that your books already follow it.
- `classify` treats all three accounts as equity, with Owner's Draw as contra-equity
  (ruled 2026-11-11). R2 and R11 use it.
- `positiveDrawIsContribution` treats a credit balance in Owner's Draw as owner
  contributions (ruled 2026-11-15). R9 and R10 state it as a condition. The specification `Spec` (R13, R14) names it.
- `separateAccounts` and `drawNeedsConfirmation` are the setup page's account rules (ruled
  2026-11-15). They are used by S1, the theorem that the setup page saves your account
  choices only when the two accounts are different equity accounts, neither is Retained
  Earnings, and any positive Owner's Draw balance has been confirmed.

**What is not proved.**

- **The QuickBooks side.** Python code signs in to Intuit, reads the Balance Sheet, finds
  the Retained Earnings, Owner's Draw, Paid-In Capital and Net Income rows and
  each sub-account's own balance, hands them to the program with their QuickBooks account Ids,
  and posts the lines it returns. No proof covers that code; unit tests do. Python does no
  arithmetic on amounts and compares none: it passes the amount text to the program and
  uses the program's answers as they come. The one conversion is in `post_entry`, which turns
  the program's amount text (such as `7000.00`) into a number, because QuickBooks' API takes
  the amount as a number.
- **The program's wrapper.** `Main.lean`, the part of `qbo_rule` around the proved code, is
  ordinary Lean code with no proof. Besides reading the command line and printing the answer
  as one line of JSON text, it adds the Net Income rows to retained earnings, checks that
  account Ids are plain numbers, checks that sub-account balances add up to QuickBooks' total
  and that no account is counted twice, and names the journal lines and JSON fields. The unit tests
  run the real program through it. The Lean compiler, which turns the proved code into the
  program, is trusted.
- **That the rule is the right accounting.** The proofs take the judgments listed above as
  given. They show the program follows them, not that they are correct.

## Commands

```
python3 qbo_sole_close.py setup        open the setup page: connect, choose the two accounts, preview
python3 qbo_sole_close.py dry-run      show the balances and planned entry; post nothing
python3 qbo_sole_close.py close        post the closing entry (the year-end job)
python3 qbo_sole_close.py refresh      renew the connection only (the monthly job)
python3 qbo_sole_close.py dump-report  print the raw Balance Sheet data
```

## Getting the Mac app without Terminal

qbo_sole_close is free, open-source software under the MIT License. Each company uses its own Intuit app and its own keys. The author holds no production keys. Your keys and connection stay in your Mac's Keychain, and your log stays on your Mac.

To install it:

1. Download `QBO-Sole-Close-mac.zip` from the [latest release](https://github.com/daguilarc/qbo_sole_close/releases/latest). Open the zip and drag **QBO Sole Close** into your Applications folder. The program as built on the author's Mac was tested on macOS 27.0.1 on an Apple-silicon Mac; the copy inside the app was not itself tested. Its math library (GMP) is built for macOS 15, and nothing older than macOS 27 was tested. The app opens on Intel Macs only when it is built with the Intel version of the program that GitHub's Intel Mac runner builds (`build_app.sh`); no run on an Intel Mac is recorded yet.
2. Open it for the first time. The app is not signed by Apple, so macOS blocks it. Double-click it once. Then open **System Settings → Privacy & Security**, scroll down, and click **Open Anyway** next to QBO Sole Close. After that it opens normally. Apple charges for signing, so the app stays unsigned; the release notes list the zip's SHA-256 fingerprint (an optional check), and the source code is public on GitHub.

Before the app can connect, create your own Intuit app:

1. Go to <https://developer.intuit.com> and create a free developer account.
2. Create an app with the QuickBooks Online Accounting scope.
3. On developer.intuit.com, go to **My Hub** → **App dashboard** → open your app → **Development settings** → **Redirect URIs**, and add the redirect URI `http://localhost:8080/callback`. It is the address Intuit sends you back to after you sign in, so type it exactly as shown.
4. On the **Keys & credentials** page, copy the client ID and the client secret. The client ID and client secret are the two codes that let this app use your QuickBooks, so treat the secret like a password.

The first time you open the app, it asks for your keys in dialog boxes: click **sandbox**, paste the client ID, then paste the client secret (the box hides what you paste). The app saves them in your Mac's Keychain. The setup page never receives your client secret or your QuickBooks connection. Your client ID does appear in the page, inside the "Connect to QuickBooks" link, because Intuit's sign-in needs it. If you close a dialog before you finish, the setup page shows an **Enter app keys** button; click it to start again. The app then opens the setup page in your browser. Then:

1. Click **Connect to QuickBooks** and sign in. Only a QuickBooks admin can connect.
2. Choose your **Owner's Draw** and **Paid-In Capital** accounts, then click **Preview** and then **Save** (the button under the account menus). The rule that decides the entry is in [The automated journal entry](#the-automated-journal-entry). Preview shows the entry, and Save only stores your account choices on your Mac; nothing changes in QuickBooks until you click **Post close**.
3. Under **Close the year**, check the entry. It always closes the most recent fiscal year that has ended, dated the first day of the next one, so run it after your year ends. The page shows the connected company's name at the top, so check that first. A sandbox company has Intuit's test-company name, such as "Sandbox Company US …", so you can tell it isn't your real company. You can skip Part C unless you want to use a real company. To post it, tick the box and click **Post close**, which writes one real journal entry into that company, with the memo "Automated year-end equity close for fiscal year ending …". To undo a posted entry, delete the `CLOSE-<year>` entry in QuickBooks.
4. Click **Done** to quit. The app also quits after 30 minutes without use. Saved keys and accounts stay; only choices you have not saved are lost. Open it again to bring the page back.

Intuit ends a connection that goes unused for about 100 days. Open the app now and then, or click **Reconnect to QuickBooks** when it asks. Posted entries are not affected, and Reconnect means signing in again.

Sandbox keys work right away, but they reach only Intuit's test company, never your real books. A real company needs production keys for your own app. Intuit releases those after you complete its free app assessment questionnaire. Production also needs a public HTTPS redirect address, which Part C covers. To change keys later, click **Change app keys** on the setup page. The dialogs ask again, and the saved connection ends, so click **Connect to QuickBooks** again afterward.

The app keeps its files in `~/Library/Application Support/qbo_sole_close/`. That folder holds your chosen accounts, the redirect address and the error log, and only you can open it. Your keys and your QuickBooks connection are in your Mac's Keychain, not in that folder. The rest of this README covers running the script from source in Terminal, which works the same way.

### Seeing and removing your keys in the Keychain

Your keys and connection are Keychain items. To see them:

1. Open **Keychain Access**: press Command-Space, type `Keychain Access`, and press Return.
2. Type `qbo_sole_close` in the search box at the top right.

Each item's **Name** is `qbo_sole_close.sandbox` or `qbo_sole_close.production`, the Intuit app it belongs to. The two never share an item. The **Account** column tells them apart:

| Account | What it holds |
| --- | --- |
| `client_id` | your Intuit app's client ID |
| `client_secret` | your Intuit app's client secret |
| `tokens` | your saved QuickBooks connection |

To remove one, click it, press the Delete key, and confirm. Remove the `tokens` item to disconnect from QuickBooks: the setup page then shows **Connect to QuickBooks** again. Remove `client_id` or `client_secret` to forget the keys: the app asks for them the next time you open it, and Terminal commands print the two commands that add them back.

## Where you run it (from source)

This is a script you run from the **Terminal** app on a Mac. macOS already has Python 3, and
the script uses only Python's built-in libraries. It also needs the `qbo_rule` program, which
you build once (step 4).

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
4. Build the rule program. Install Lean with elan (its official installer), then build only
   the program:
   ```
   curl https://elan.lean-lang.org/elan-init.sh -sSf | sh
   cd formal
   lake build qbo_rule
   cd ..
   ```
   elan reads `formal/lean-toolchain` and fetches Lean 4.32.0. If `lake` is not found, run
   `export PATH="$HOME/.elan/bin:$PATH"` and repeat the build. `lake build qbo_rule` runs
   6 build steps (one package setup step, two Lean files, two C compiles, one link) and does not build Mathlib, but it first downloads the source of every
   package named in `formal/lake-manifest.json`: about 711 MB, which took 43 seconds on the
   machine it was measured on, and it needs git and a network connection. The program lands
   in `formal/.lake/build/bin/qbo_rule`. The script looks for it there, or at the path in the
   `QBO_RULE` environment variable, and stops with a message if it finds neither.

Every command below is typed in that Terminal window, from this folder. If you close
Terminal, repeat step 2 above first.

## Part A: set up and test on the sandbox

**Before you start:** create your own free Intuit developer account at
<https://developer.intuit.com>, and your own app there. Use your own `client_id` and
`client_secret`, never someone else's. Your Mac's Keychain holds your keys and your
connection; `config.json` holds only your choices, and `.gitignore` keeps it out of git. The
proofs need no account or API key.

### Step 1. Register the callback address with Intuit (once)

When you click "Connect," Intuit sends you back to a small web page that the script runs
on your own Mac. Intuit only allows addresses you've registered.

1. Sign in at <https://developer.intuit.com> → **My Hub** → **App dashboard** → open your app.
2. Go to the **Development** settings and open **Redirect URIs**. It's under
   *Keys & credentials* or *Settings*, depending on the portal version.
3. Add exactly `http://localhost:8080/callback` and save.

### Step 2. Save your app keys (once)

1. In Terminal, run:
   ```
   cp config.example.json config.json
   chmod 600 config.json
   ```
   This makes your own copy of the settings file and sets it so only your Mac user account
   can read it. It names the sandbox and the redirect address from Step 1, so for the sandbox
   you don't edit it.
2. Add your **Development** client ID and client secret (from the app's *Keys & credentials*
   page) to your Keychain. Run the first command, and when Terminal asks for the value, paste
   the client ID and press Return. Nothing shows on screen as you paste. Terminal then asks
   you to retype it (`retype password for new item`): paste the same value again and press
   Return. Then run the second command and paste the client secret, twice the same way:
   ```
   security add-generic-password -U -s qbo_sole_close.sandbox -a client_id -w
   security add-generic-password -U -s qbo_sole_close.sandbox -a client_secret -w
   ```
   Run the same command again to replace a key. After you replace keys, remove the old
   connection so you connect again in Step 3:
   ```
   security delete-generic-password -s qbo_sole_close.sandbox -a tokens
   ```
   That command prints an error if no connection is saved yet; ignore it.

Your keys are now Keychain items, not file contents. See [Seeing and removing your keys in the Keychain](#seeing-and-removing-your-keys-in-the-keychain) for how to look at them or delete them.

### Step 3. Connect and choose your accounts (once)

```
python3 qbo_sole_close.py setup
```

Terminal prints the setup page's address, and the page opens in your browser.

1. Click **Connect to QuickBooks**. Sign in, choose your **sandbox company**, and click
   **Connect**. You come back to the setup page.
2. Choose your **Owner's Draw** account and your **Paid-In Capital** account from the two
   menus. Each one lists the company's equity accounts with their balances at last fiscal
   year end. If your draws are split into sub-accounts, choose the account above them: its
   balance includes theirs, and the close covers them all.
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

The connection is saved in your Keychain, in the `tokens` item. It's private, like a password. If it's lost or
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
sandbox; the proofs (R7′, R9 to R12) and the unit tests cover them.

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

Both jobs read your keys and connection from your login keychain, so they work only while you
are logged in to your Mac with that keychain unlocked. If it is
locked, a job ends with a message about the Keychain in `scheduled.log` and posts nothing.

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

On the setup page, click **Change app keys**. Dialogs ask for **production**, the `https://…/callback` address, the production client ID and the client secret. The app saves the keys in your Keychain, in items named `qbo_sole_close.production`, apart from your sandbox keys. New keys end the
old connection, so you connect again.

From source, you can do the same in Terminal. In `config.json`, set `"environment"` to
`"production"` and `"redirect_uri"` to your `https://…/callback` address (`"local_port"` sets a
port other than 8080). Then add the keys, pasting each value when Terminal asks. Terminal
asks twice for each (`retype password for new item`): paste the same value again and press Return.

```
security add-generic-password -U -s qbo_sole_close.production -a client_id -w
security add-generic-password -U -s qbo_sole_close.production -a client_secret -w
```

Replacing keys this way does not end the old connection. Remove it, then connect again:

```
security delete-generic-password -s qbo_sole_close.production -a tokens
```

### Step 4. Connect the real company

Connect the real company, choose its accounts, and check the entry before posting or
scheduling anything.

## Files

| File | What it is |
| --- | --- |
| `qbo_sole_close.py` | the app |
| `qbo_keychain.py` | reads, writes and deletes the Keychain items that hold your keys and connection |
| `PRIVACY.md`, `EULA.md` | privacy policy and end-user license agreement |
| `_config.yml`, `_layouts/` | GitHub Pages site settings and page layout |
| `scheduled.log` | what the scheduled jobs printed (Part B; created on the first run; private) |
| `qbo_sole_close.log` | error messages with date and time, for troubleshooting (created on the first error; private) |
| `app.py` | starts the Mac app (opens the setup page); PyInstaller bundles it with Python |
| `LICENSE` | the MIT License |
| `build_app.sh` | builds the Mac app with the `qbo_rule` program inside it |
| `config.example.json` | template for your `config.json` |
| `config.json` | the environment, the redirect address and your chosen accounts (you create it; private) |
| `formal/QboRule.lean` | the code the program runs: the closing rule, the journal lines, the setup page's account rule, the amount reader (Lean core only) |
| `formal/Main.lean` | the `qbo_rule` program: reads a command line, prints one line of JSON |
| `formal/QboSoleClose.lean` | the proofs about the code in `QboRule.lean`, built on Pacioli (see below) |
| `formal/lakefile.toml` | Lean build file; pins the Pacioli dependency and names the `qbo_rule` program |
| `test_qbo_sole_close.py` | tests |
| `.github/workflows/ci.yml` | checks the proofs and runs the tests on GitHub, and builds the program on an Intel Mac runner |

## For developers: tests and the formal model

Three Lean files in `formal/` hold the rule:

- `QboRule.lean` is the code that runs: `plan` (the closing rule), `lines` (the journal
  lines), `accept` (the setup page's account rule), `parseAmount` (the amount reader) and
  `showCents` (the amount text the page shows). It imports nothing but Lean core.
- `Main.lean` is the `qbo_rule` program. It has three commands, `amount`, `plan` and
  `accept`, and prints one line of JSON for each. Its header lists the arguments. A wrong
  command line prints a message and exits with 2.
- `QboSoleClose.lean` imports `QboRule.lean` and
  [Pacioli](https://github.com/agpalindrome/pacioli), a verified core of double-entry
  accounting mechanics in Lean 4, and proves the theorems. The closing entry is a Pacioli
  `Transaction`, which can't be constructed unless debits equal credits.

The program and the proofs import the same `QboRule.lean`, so there is no second copy of the
rule to drift apart. The theorems, R1 to R18 for the closing rule, AL1 to AL6 for the split across
sub-accounts and S1 to S3 for the setup page, are listed in order in plain English under
[Why bother with proofs?](#why-bother-with-proofs). In the file, R13 (`plan_meets_spec`)
and R14 (`spec_unique`) are proved first, and R3 to R9 are derived from them; S1
(`accept_ok_iff`) is the last clause of `AcceptSpec`, the specification that S2
(`accept_meets_spec`) and S3 (`acceptSpec_unique`) are about. L1 to L5 (`lines_reclassify`
to `lines_equity_unchanged`) prove the program's journal lines are Pacioli's entries. A0a
to A4 (`isDigit_iff` to `showCents_parses`) prove the amount reader and the amount text. The
program leaves out a closing line for zero Paid-In Capital, so L3 says its closing lines are
Pacioli's with that line removed.

**Where the proofs are checked:** on GitHub, by the workflow in `.github/workflows/ci.yml`,
on every push. The first job installs Lean 4.32.0 (from `formal/lean-toolchain`), fetches
Pacioli and Mathlib's prebuilt files, builds the proofs, and fails if any theorem depends on
`sorry` or an axiom outside Lean's standard three. It then builds `qbo_rule` and runs
`python -m unittest -v` against that program. A second job builds `qbo_rule` and runs the
same tests on GitHub's Intel Mac runner (`macos-15-intel`) and saves the Intel program as a
download for `build_app.sh`. Pacioli depends on Mathlib, a large library, so building the
proofs yourself downloads Mathlib's prebuilt files into `formal/.lake`:

```
curl https://elan.lean-lang.org/elan-init.sh -sSf | sh
cd formal
lake exe cache get
lake build
```

To run the tests locally, build the program as in step 4 of
[Where you run it](#where-you-run-it-from-source), then run `python3 -m unittest -v` from
the repository folder. The tests find the program the same way the script does.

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
