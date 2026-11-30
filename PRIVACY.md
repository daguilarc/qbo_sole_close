---
title: Privacy policy
---

# Privacy policy

*qbo_sole_close · effective November 29, 2026*

qbo_sole_close is a script you run on your own computer. It has no server, no
account system and no analytics. The author never receives your data.

## What it reads from QuickBooks Online

When you run it, the script connects to the QuickBooks Online company you
authorize and reads:

- the company's name and fiscal year start month;
- the Balance Sheet on the last day of your most recent fiscal year;
- your active equity accounts;
- whether a journal entry numbered `CLOSE-<year>` already exists.

## What it writes to QuickBooks Online

Only when you run `close`, and only if no `CLOSE-<year>` entry exists, it posts
one journal entry closing Owner's Draw. It changes nothing else in your books.

## What it stores, and where

Two files in the script's folder on your computer, readable only by your user
account (file permissions `600`):

- `config.json`: your Intuit app's client ID and client secret, the
  environment (sandbox or production), the redirect address, and the Ids and
  names of the two accounts you chose.
- `tokens.json`: your QuickBooks company Id and the access and refresh tokens
  Intuit issued, with their expiry times.

The setup page runs on your own computer. Nothing it shows leaves your machine
except the requests to Intuit described above.

## Who receives your data

Only Intuit, through its QuickBooks Online API, under Intuit's own terms and
privacy policy. The script sends nothing to the author or to anyone else.

## Removing your data

Delete `config.json` and `tokens.json`, and disconnect the app from your
QuickBooks Online company's connected apps. The author holds no copy to
delete.

## Contact

Questions: open an issue at
<https://github.com/daguilarc/qbo_sole_close/issues>.
