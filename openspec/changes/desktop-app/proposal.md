# A double-click Mac app: keys, close and connect from the setup page

## Why
The owner is releasing the tool as MIT-licensed open source for each company
to run privately with its own Intuit app and keys (ruled 2026-11-29; no
hosted service, and the owner holds no production keys). Today a user must
edit `config.json` and type Terminal commands, and the setup page cannot start
with the public HTTPS redirect address production requires (measured
2026-11-29: `OSError [Errno 49] Can't assign requested address`).

## What Changes
- The setup page asks for the user's own Intuit client ID, client secret,
  environment and redirect address when `config.json` has no keys, saves them
  privately, and offers "Change app keys" later.
- The setup page gains a "Close the year" section: it shows the entry the
  saved accounts would post and a **Post close** button that needs a tick
  confirming the entry was checked. Posting reuses the code `close` uses.
- The setup page listens on `localhost`; a public redirect address (a tunnel)
  forwards to `local_port` (default 8080). Start-up errors other than a busy
  port are reported as they are.
- Data folder: run from source, files stay next to the script (as today);
  run as the Mac app, they live in `~/Library/Application Support/qbo_sole_close/`.
- `app.py` starts the setup page; PyInstaller builds `QBO Sole Close.app`
  (Python included), published as a zip on a GitHub release.
- Docs: download and first-run steps, bring-your-own-keys, each company's own
  Intuit approval for real books, MIT license.

## Impact
`qbo_sole_close.py`, new `app.py`, `test_qbo_sole_close.py`, `.gitignore`,
`README.md`, `PRIVACY.md`, `EULA.md`, new `LICENSE`.

## Non-goals
Code signing or notarization (costs money); scheduling the January 1 run from
the app; Windows builds; any hosted service.
