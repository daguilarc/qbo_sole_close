# Read Intuit's OAuth endpoints from its discovery document

## Why
Intuit's production questionnaire asks whether the app uses the Intuit
discovery document to get the OAuth 2.0 endpoints. The script hard-codes the
authorization and token addresses (`AUTHORIZE_URL`, `TOKEN_URL`). Fetched
2026-11-29, both documents
(`https://developer.api.intuit.com/.well-known/openid_sandbox_configuration`
and `.../openid_configuration`) list `authorization_endpoint`,
`token_endpoint` and `revocation_endpoint`; today's values equal the
hard-coded ones.

## What Changes
- New `endpoints(cfg)`: fetches the discovery document for
  `cfg["environment"]` once per run and returns it.
- `connect_url` uses `authorization_endpoint`; `token_request` uses
  `token_endpoint`. `AUTHORIZE_URL` and `TOKEN_URL` go.
- Unreachable-Intuit messages (with the missing-certificates hint) come from
  one helper used by `token_request` and `endpoints`.
- Tests stub the discovery fetch; new tests cover the discovered addresses,
  the one-fetch cache, and the unreachable message.

## Impact
`qbo_sole_close.py`, `test_qbo_sole_close.py`, `README.md` (questionnaire
facts, if mentioned).

## Non-goals
A `disconnect` command; changing the OAuth flow.
