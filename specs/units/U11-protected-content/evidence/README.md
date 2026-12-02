# U11 evidence

Final native verification snapshots, 2026-12-02 (Asia/Calcutta):

- `backend-tests.xml`: 688 passing cases, zero failures/errors/skips.
- `frontend-tests.xml`: 23 passing cases, zero failures/errors/skips.
- `u00-regression.xml`: final complete native document fidelity run, 80 passing cases, zero failures/errors/skips.
- `backend-coverage.json`: measured full-run application/branch coverage, including 100% protection component coverage.
- `protection-coverage.json`: independent 85-test run with enforced `--cov-fail-under=100`; 296/296 statements and 136/136 branches.
- `frontend-coverage.json`: actual Vitest coverage summary.
- `summary.json`: actual JUnit counts and full-run backend/protection coverage totals derived from those reports.
- `checksum-compatibility.json`: hashes computed using the committed U05 implementation and current U11 extraction for both original synthetic CDM fixtures; byte-for-byte checksum compatibility.
- `postgres.json`: sanitized actual server version, dedicated database, restricted-role flags and migration head.
- `checks.json`: observed static/dependency/build/canary/coverage/CI-parse results, browser configuration and owned-cluster shutdown.

Scratch data, original test credentials, native browser/Word temporary files and failed iteration artifacts remain ignored under artifacts/. No production resumes, personal data, API keys or passwords are included. Synthetic documents/canaries are authored test inputs, not credentials. Test counts exclude repeated component runs. The reports do not establish public mutation/approval APIs, factual validation, unrestricted document fidelity, Linux runtime, hosted CI or deployment. See adjacent test-report.md for commands, corrections, acceptance and limitations.
