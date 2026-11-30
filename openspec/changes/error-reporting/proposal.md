# Report errors with Intuit's transaction ID, a log file and a support link

## Why
Intuit's production questionnaire asks whether the app captures `intuit_tid`
from response headers, keeps shareable error logs, and offers support contact
from within the app. Checked 2026-11-29: the script does none of these. Errors
go to Terminal only (a real sandbox validation error printed QuickBooks' fault
body and stopped, with no transaction ID).

## What Changes
- `QBO.request` and `token_request` add the response's `intuit_tid` header to
  their error messages.
- New `log_error(message)`: appends a timestamped line to
  `qbo_sole_close.log` in the script's folder, created private (`600`).
- `main` wraps the command: an exit with a message is logged, and the message
  gains the log file's name and the support link
  (`https://github.com/daguilarc/qbo_sole_close/issues`).
- The setup page logs the errors it shows and has a support link at the bottom.
- `.gitignore` ignores the log.

## Impact
`qbo_sole_close.py` (`QBO.request`, `token_request`, `main`, `SetupHandler.render`,
`PAGE`, new `log_error`), `test_qbo_sole_close.py`, `.gitignore`, `README.md`,
`PRIVACY.md` (the log is stored data).

## Non-goals
Logging successful requests; sending logs anywhere.
