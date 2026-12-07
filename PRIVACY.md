---
title: Privacy policy
---

# Privacy policy

*qbo_sole_close · effective November 29, 2026*

qbo_sole_close is a script you run on your own computer. It has no hosted service, no
account system and no analytics. The author never receives your data.

## What it reads from QuickBooks Online

When you run it, the script connects to the QuickBooks Online company you
authorize and reads:

- the company information record (`CompanyInfo`). It uses only the company name and the
  fiscal year start month;
- the Balance Sheet on the last day of your most recent fiscal year;
- your active equity accounts;
- whether a journal entry numbered `CLOSE-<year>` already exists.

The setup page is a small web page that the script runs on your own computer
(localhost). You sign in to Intuit through your browser. `dry-run` and `dump-report`
only read your QuickBooks data (they may save a renewed sign-in pass to your Keychain). `dump-report` prints the whole Balance Sheet in Terminal.

## What it writes to QuickBooks Online

Only when you run `close` or click **Post close** on the setup page (after ticking
the box that you checked the entry), and only if no `CLOSE-<year>` entry exists, it posts
one journal entry closing Owner's Draw. It changes nothing else in your books.

## What it stores, and where

Your Intuit app's keys and your QuickBooks connection are stored in your Mac's Keychain,
not in files. The script keeps them in separate Keychain items for sandbox and for
production (`qbo_sole_close.sandbox` and `qbo_sole_close.production`):

- `client_id` and `client_secret`: your Intuit app's client ID and client secret
  (password-like keys that let this script act on your books).
- `tokens`: your QuickBooks company Id and the access token and refresh token
  Intuit issued, with their expiry times. These are saved sign-in passes: the access
  token lets the script call QuickBooks, and the refresh token gets a new access token
  when the old one expires.

The setup page never receives your client secret or your QuickBooks connection. Your
client ID does appear in the page, inside the link that sends you to Intuit's sign-in,
because Intuit's sign-in requires it. A dialog on your Mac asks for the keys, or you add
them in Terminal. The script reads them from the Keychain each time it needs them.

It also stores two files on your computer, in the script's folder, or, for the Mac app, in
`~/Library/Application Support/qbo_sole_close/` (a folder only you can open). The script sets their file
permissions to `600` each time it writes one, so only your user account can read
them. The README tells you to do the same for `config.json` when you create it.

- `config.json`: the environment (sandbox or production), the redirect address, and
  the Ids and names of the two accounts you chose.
- `qbo_sole_close.log`: the date, time and text of each error the script hits,
  including QuickBooks' error details and Intuit's transaction ID. The script creates
  it, readable only by you, on the first error.

If `config.json` holds keys, or a `tokens.json` file holds a connection, the script moves
them into the Keychain and removes them from the file.

The setup page runs on your own computer. Nothing it shows leaves your machine
except the requests to Intuit described above.


## Who receives your data

Only Intuit, through its QuickBooks Online API, under Intuit's own terms and
privacy policy. The script sends nothing to the author or to anyone else.

## Removing your data

Delete `config.json` and `qbo_sole_close.log`, delete the `qbo_sole_close.sandbox` and
`qbo_sole_close.production` items in the Keychain Access app (the README says how), and
disconnect the app from your QuickBooks Online company's connected apps. The author holds
no copy to delete.

Deleting these does not remove a posted `CLOSE-<year>` journal entry. That
entry stays in QuickBooks until you delete it there.

## Contact

Questions: open an issue at
<https://github.com/daguilarc/qbo_sole_close/issues>.
