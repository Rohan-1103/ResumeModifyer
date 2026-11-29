# U03 measured evidence

Snapshots from actual completed runs:

- `backend-tests.xml`: 131 passing backend cases, including 70 using real PostgreSQL.
- `backend-coverage.json`: backend statement/branch measurement with configured coverage threshold.
- `frontend-tests.xml`, `frontend-coverage.json`: 23 unchanged frontend regressions and measured coverage.
- `u00-regression.xml`: 80 existing document-fidelity regressions.
- `browser.json`: actual Chromium reload, cookie privacy, credentialed CORS and independent-session reset checks; no bearer values.
- `postgres.json`: sanitized PostgreSQL version/role privileges/database/migration metadata; no credentials or connection URLs.

See [test-report.md](../test-report.md) for commands, acceptance, measured scope and limitations. Generated scratch output, environments and database binaries/data are ignored. XML paths/timestamps are retained as produced by the test frameworks.
