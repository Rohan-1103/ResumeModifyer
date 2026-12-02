# U07 evidence

Final local execution on 2026-11-30 (Asia/Calcutta): backend-tests.xml/backend-coverage.json, frontend-tests.xml/frontend-coverage.json, u00-regression.xml and postgres.json. XML contains framework-generated timestamps/paths and synthetic test identities. No credentials or connection URL is retained here. Scratch artifacts, generated inputs and test credentials remain ignored.

Final backend: 453 passed, zero failed/skipped, 107.38 seconds. Frontend: 23 passed, zero failed/skipped, 4.68 seconds. U00: 80 passed, zero failed/skipped, 60.28 seconds. Backend evidence is from the final post-fix run; the report separately explains the earlier upload timeout failure. Python coverage includes direct adapter tests; native child behavior is also tested through actual subprocesses, without claiming every child instruction was instrumented.

No Docker/Compose, POSIX deployment, hosted CI or arbitrary-document rendering result is claimed. PostgreSQL metadata is sanitized and records the actual disposable database and reused nonprivileged test role.
