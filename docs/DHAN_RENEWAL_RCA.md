# Dhan renewal investigation - 25 September 2026

## Findings

- Historical evidence includes HTTP 400 / DH-906 before expiry (23 September),
  and an HTTP renewal failure before the 25 September manual token replacement.
- The current manually supplied token passed the Dhan profile endpoint locally
  and from cloud. This proves current authentication, not renewal eligibility.
- GET /v2/RenewToken with access-token and dhanClientId matches the official
  authentication documentation. Existing tests verify the method/path/headers.
- Dhan documents renewal only for active Dhan Web tokens. The token's generation
  workflow has not yet been confirmed by the user; no origin is inferred from JWT.
- DH-906 is labelled Order Error in the generic annexure. That label does not
  establish the cause of rejection by the authentication endpoint.
- Confirmed local diagnostic defect: failure metadata existed only in memory and
  was erased by restart/manual replacement, preventing reliable retrospective RCA.

## Implemented change

Keep up to 20 allowlisted renewal outcomes in a separate private audit JSON file
beside the token store. Atomic replacement, private permissions, bounded loading;
only timestamp, outcome, HTTP status and DH-nnn error code are retained. No token,
client ID, response body, header, exception text or credential hash is exposed.
Read/write failure is shown separately and does not stop renewal. The UI labels
history across token changes as historical; it cannot establish current eligibility.
Historical failures cannot be reconstructed. No synthetic records are seeded in cloud.

No renewal method, token source, retry schedule, scoring, alerts or credential
configuration changed. No forced renewal or Telegram test was performed.

## Remaining evidence needed

The broker rejection root cause remains unresolved. Confirm Dhan Web token origin,
then inspect the next naturally scheduled attempt (26 September 06:12:27 IST).
If rejection persists, use the saved UTC timestamp/status/code for broker support.
Automatic renewal is unverified until a successful rotation is actually observed.
A diagnostic improvement must not be described as a proven renewal repair.

Sources checked 25 September 2026:
- https://dhanhq.co/docs/v2/authentication/
- https://dhanhq.co/docs/v2/annexure/
