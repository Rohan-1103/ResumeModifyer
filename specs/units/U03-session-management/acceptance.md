# U03 acceptance

| ID | Assertion |
| --- | --- |
| U03-T01 | Tokens have 256 random bits, correct safe encoding, unique generated sessions |
| U03-T02 | Cookie restores same persisted session and active workspace references |
| U03-T03 | Missing, malformed, duplicate, unknown, injected tokens denied |
| U03-T04 | Inactivity/absolute/status expiration denied, including exact boundary |
| U03-T05 | Activity extends idle expiry without exceeding absolute cap or moving backward |
| U03-T06 | Only hash persists; JSON/logs exclude bearer/hash/credentials |
| U03-T07 | Cookie creation/refresh/deletion enforce security attributes and bounded lifetime |
| U03-T08 | Other-session IDs/resources inaccessible through middleware and repositories |
| U03-T09 | Reset invalidates token, cascades owned data, preserves demo/unrelated sessions |

Actual PostgreSQL API, concurrent restore/reset and failed-handler transaction tests are mandatory. Verify no new token on failed commit/storage error; production cookie prefix/config checks; CSRF/CORS preflight and rejected origins; health without database. Actual browser reload must restore same cookie session. Run full backend/frontend/U00 regressions and record coverage, lint/types and unavailable checks honestly.
