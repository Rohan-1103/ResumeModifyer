# U05 measured evidence

Actual completed local run snapshots:

- `backend-tests.xml`: 302 passing backend cases, including 114 real PostgreSQL integration cases.
- `backend-coverage.json`: thread/greenlet statement/branch measurement, including the new CDM package.
- `frontend-tests.xml`, `frontend-coverage.json`: 23 unchanged frontend regressions and measured coverage.
- `u00-regression.xml`: all 80 existing document-fidelity regressions.
- `postgres.json`: sanitized version, database, role privileges and unchanged migration head; no credentials/connection URL.

See [test-report.md](../test-report.md) for commands, acceptance, measured scope and limitations. The [schema artifact](../contracts/cdm-1.0.schema.json) and synthetic producer examples are contracts rather than extraction results. Large scratch files/environments/database contents remain ignored; framework XML paths/timestamps are retained as produced.
