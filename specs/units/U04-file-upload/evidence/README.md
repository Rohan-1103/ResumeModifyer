# U04 measured evidence

Actual local run snapshots:

- `backend-tests.xml`: 203 passing backend cases; 99 use actual PostgreSQL, including private-disk/security/concurrency cases.
- `backend-coverage.json`: correctly configured thread/greenlet statement/branch measurement.
- `frontend-tests.xml`, `frontend-coverage.json`: 23 unchanged frontend regressions and measured coverage.
- `u00-regression.xml`: 80 document-fidelity regressions.
- `http-smoke.json`: real native API PDF/DOCX uploads, exact originals, failed replacement and reset; no bearers.
- `postgres.json`: sanitized version/role privileges/database/migration metadata, no credentials or connection URL.

See [test-report.md](../test-report.md) for commands, acceptance, coverage scope and limitations. Large scratch files, binaries, environments and database contents remain ignored. XML paths/timestamps are retained from their test frameworks.
