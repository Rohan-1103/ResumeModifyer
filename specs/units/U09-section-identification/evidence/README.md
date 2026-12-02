# U09 verification evidence

Snapshots from the final native run on 2026-11-30 (Asia/Calcutta):

- `backend-tests.xml`: 552 cases, zero failures/errors/skips.
- `frontend-tests.xml`: 23 cases, zero failures/errors/skips.
- `u00-regression.xml`: 80 native document fidelity cases, zero failures/errors/skips.
- `backend-coverage.json`: complete application line/branch evidence from that backend run.
- `frontend-coverage.json`: Vitest measured coverage summary.
- `summary.json`: counts parsed from JUnit and section/backend coverage totals derived from coverage JSON.
- `postgres.json`: sanitized version, disposable database, restricted test-role flags and migration head, queried from the actual local database.
- `checks.json`: actual command outcomes for static/dependency/build/canary checks and owned-cluster shutdown.

Scratch artifacts, native temporary documents and test credentials remain ignored under artifacts/. No production resumes, personal data, passwords, model weights or API keys are retained here. Synthetic canaries are public fixed test strings, not credentials. These files do not establish hosted CI, Docker runtime, production deployment or universal semantic classification accuracy. See the adjacent test-report.md for exact commands, acceptance checks, corrections and limitations.
