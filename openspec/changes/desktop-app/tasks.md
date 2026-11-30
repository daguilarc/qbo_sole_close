# Tasks

Suite: `PATH=$HOME/.elan/bin:$PWD/.venv-nagini/bin:$PATH JAVA_HOME=/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home REQUIRE_LEAN_MODEL=1 REQUIRE_NAGINI=1 python3 -m unittest`.

1. Data folder, `setup_config`, `has_keys` as in design.md.
   Test: with `sys.frozen` patched True and `Path.home` patched to a temp dir,
   a fresh import-time computation gives `<tmp>/Library/Application Support/qbo_sole_close`
   (expose `data_dir()` used for the constant). Red: return HERE → fails.
2. Keys form. Tests: GET `/` with a keyless config shows "client ID" fields and
   no Connect button; POST `/keys` with both keys saves them (file mode 600,
   environment and redirect kept) and the next page shows Connect; missing
   secret → the exact message, config unchanged. Red: skip the write → fails.
3. Close the year. Tests (shared FakeQBO): saved accounts + planned → page
   shows "Post close"; POST `/post` without tick → message, no POST call;
   with tick → one ("POST", "journalentry") call and "Posted journal entry
   CLOSE-2025 (Id 99)."; with an existing CLOSE-2025 → no button, no call.
   `run_close` still posts the same body (existing `test_planned_posts`).
   Red: ignore the tick → the no-tick test fails.
4. Tunnel: restore the reverted tests `test_tunnel_redirect_listens_locally`
   and `test_other_start_errors_are_reported`. Reds as before.
5. `app.py`; build venv `.venv-build` with PyInstaller; build; smoke-run the
   built app against the sandbox data copied into a temp DATA_DIR? No — run
   it once with the real Application Support folder empty and confirm the
   keys form appears at http://localhost:8080/ (curl), then quit via Done.
6. Docs (README download/first run, BYO keys, own Intuit approval, owner holds
   no production keys; PRIVACY data folder; EULA license), LICENSE, Word doc
   (one copy), push, CI, release with the zip.
