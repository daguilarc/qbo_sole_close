# Keys in the macOS Keychain

Rulings: `rulings.md` (KC-1, KC-2). Time estimate: about 2–3 hours of agent time, plus the
owner's review.

## Need

Diego (KC-1, KC-2): no web page may ask for or hold the Intuit client ID and secret. Today the
setup page has a key form (`render_keys`, `save_keys`, `keys_button` in `qbo_sole_close.py`),
and the keys sit in `config.json`; the QuickBooks connection (OAuth tokens, as secret as the
keys) sits in `tokens.json`.

## Invariant

Closing, the dry run, connecting, the setup page's account choice and every error message
other than those about keys behave as today. Check: every existing test that does not test
the key form passes unchanged.

## Map

Keys: macOS Keychain items kept apart per environment (service `qbo_sole_close.sandbox` or
`qbo_sole_close.production`, matching `environment` in `config.json`; accounts `client_id`,
`client_secret`), so sandbox and production keys and connections never overwrite each other → read by the script through the `security` command each time it needs
them → used only in the Intuit token request. The connection (tokens) moves to a Keychain
item too. `config.json` keeps only what is not secret: environment, redirect address, the
chosen account Ids.

## Tasks, in order (for the owner's review)

1. **Keychain storage.** One small module of functions that read, write and delete the
   Keychain items with `/usr/bin/security`, never passing a secret on a command line other
   processes can see. The script reads keys and tokens there. If keys are missing it stops
   with the two Terminal commands that add them. Tests use a stand-in for the Keychain (CI
   runs on Linux, which has none). Consumer: every user, whose secrets leave plain files.
2. **Entering keys.** Terminal route: the README gives the `security add-generic-password`
   commands (each prompts for its value, so it never shows on screen or in shell history).
   Mac app: on first launch, or from a "Change app keys" menu, a native macOS dialog asks for
   each key (the secret in a hidden field) and stores it in the Keychain. The setup page loses
   its key form and never receives a key. Consumer: Mac-app and Terminal users.
3. **Moving existing keys.** If `config.json` or `tokens.json` still hold keys or a connection,
   the script moves them into the Keychain once, removes them from the file (keeping the
   rest), and says so. Consumer: Diego and anyone with a working setup today.
4. **Docs.** README, PRIVACY ("keys stay on your Mac" becomes "in your Mac's Keychain"),
   the setup page's footer (it names the wrong log folder for the app), and the essay (KC-5:
   only what this change makes false; delivered as the single `~/Desktop/quickbooks-essay.docx`,
   after checking it for the owner's edits). Consumer: readers.
5. **One review round**, including an attack on where a secret could still leak (process
   list, logs, page, files), then fix.
6. **Rebuild the universal app** for the release.

## Revision (2026-12-07), tasks 1–3 gaps settled

- **"Change app keys".** The Mac app has no menu; the setup page keeps a "Change app keys"
  button that asks the app to open the native dialog. No key passes through the page.
- **Environment and redirect address.** The removed key form was also where the app chose
  sandbox or production and the production redirect address. The native dialog restores
  that: it asks sandbox or production first, then (for production) the HTTPS redirect address,
  then the keys, and saves the non-secret choices to `config.json`. Without this, the Mac app
  could not switch to production without hand-editing a file.
- **Accepted as built:** the Keychain account name `tokens`; migration keeps a different value
  already in the Keychain and says so; keys added from Terminal do not clear the saved
  connection (the README says to reconnect after changing keys).
