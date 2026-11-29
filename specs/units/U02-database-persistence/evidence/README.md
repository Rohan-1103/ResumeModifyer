# U02 measured evidence

These files are snapshots from actual completed local runs, not fabricated sample results:

- `backend-tests.xml`: 78 passing cases, including 44 using real PostgreSQL.
- `backend-coverage.json`: final explicit backend branch-coverage configuration.
- `frontend-tests.xml`, `frontend-coverage.json`: 23 unchanged frontend regressions and measured coverage.
- `u00-regression.xml`: all 80 document-fidelity regressions.
- `postgres.json`: sanitized PostgreSQL version, final database-owner privileges, migration version and verified archive provenance; no credentials.

Large scratch output, database binaries/data, environment files and generated coverage working files remain ignored. See [test-report.md](../test-report.md) for commands, scope, acceptance and limitations. XML durations and local source paths are retained as produced by the test frameworks.
