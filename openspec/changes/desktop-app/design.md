# Design

## Data folder
`DATA_DIR = Path.home()/"Library/Application Support/qbo_sole_close"` when
`getattr(sys, "frozen", False)` (PyInstaller sets it), else `HERE`.
`CONFIG_PATH`, `TOKENS_PATH`, `LOG_PATH` derive from `DATA_DIR`; the app
creates the folder (`700`) on start.

## Config without keys
`setup_config()`: the saved config if `config.json` exists (parsed as
`load_config` does), else `{"environment": "sandbox", "redirect_uri":
"http://localhost:8080/callback"}`. `has_keys(cfg)`: both `client_id` and
`client_secret` present and not starting with `PASTE-`.
`run_command` uses `setup(setup_config())` for setup/connect/accounts.

## Keys form (`render_keys`, POST `/keys`)
Shown by `render()` before anything else when `not has_keys(self.server.cfg)`,
and by POST `/keys-form` ("Change app keys" button). Fields: client_id,
client_secret (blank on change = keep), environment (sandbox|production),
redirect_uri (default as above). Validation, first failure shown:
missing ID or secret → "Enter both the client ID and the client secret.";
environment not in `API_BASE` → "Choose sandbox or production.";
redirect not starting `http://` or `https://` → "The redirect address must
start with http:// or https://.". On success: merge into the saved config,
`write_private(CONFIG_PATH, cfg)`, `self.server.cfg = cfg`,
`self.server.public_host = <new netloc>`; then render the normal page. Text
under the form says where to get keys and which redirect address to register.

## Close the year (`render_close`, POST `/post`)
Below the account form, when both saved account Ids resolve
(`chosen_account`-style lookup without exiting): `close_summary` with the
saved accounts; show `summary_text`. If `status == "planned"`: a form with a
checkbox `post_confirm` whose value is the doc number and a **Post close**
button. POST `/post` (form token checked as today): recompute the summary; if
`status == "planned"` and `form["post_confirm"] == s.doc_number`, call
`post_entry(qbo, s)` and show "Posted journal entry CLOSE-YYYY (Id N)."; if
not ticked, "Tick the box to confirm you checked the entry."; otherwise show
the summary (already posted / nothing / error) and post nothing.
`post_entry(qbo, s)` is the request block now inside `run_close`, which calls
it too.

## Tunnel
As the reverted 2026-11-29 patch: `local_port(cfg)`; bind `("localhost",
port)`; `expected_host` local, `public_host` redirect netloc; `host_ok`
accepts either; `setup` says "in use" only for `EADDRINUSE`.

## App
`app.py`: create `DATA_DIR`, then `sys.argv = [sys.argv[0], "setup"]` and
`qbo_sole_close.main()`. Build: `pyinstaller --windowed --name "QBO Sole Close"
--target-arch universal2 app.py` in a build venv; zip with `ditto -c -k
--keepParent`.

## Revision after the 2026-11-29 audits (supersedes the sections above where they differ)
- Tick value: `entry_digest(s)` (a fingerprint of the entry's lines, date and balances), not
  the doc number. A different digest at post time gives "The books changed since you checked
  the entry. Check it again below." Posting holds `server.post_lock` from re-reading the books
  to posting, and re-runs `accept()` on the saved accounts, needing the positive-draw tick.
- Keys: the secret is never written into a page; `/keys` requires the running server's
  callback path, and a localhost redirect must equal the page's address; new client ID, secret
  or environment delete the saved connection (the link target, keeping a symbolic link).
- `write_private` creates the file `600`, writes a temp file and renames it over the link's
  target. `setup(*setup_config())` passes a start-up problem to show on the page.
- Tunnel: the public host reaches only the callback; callback pages link back to the local page
  and never show the sign-in link; every callback retires the `state` value.
- `/ping` answers without QuickBooks calls; `app.py` probes it at the page's own address,
  shows errors in a dialog, and sets the folder to `700` only for the app.
- The page stops after `IDLE_SECONDS` (30 minutes) without a request.
